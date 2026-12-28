"""Sign-in limits and security log (SIP-63 / B5)."""

import os
import threading
import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr
from redis import Redis
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from sip_platform.api.app import create_app
from sip_platform.core import rate_limit
from sip_platform.core.config import Settings
from sip_platform.core.exceptions import AuthenticationError, RateLimitedError
from sip_platform.core.rate_limit import RateLimit, RateLimiter
from sip_platform.domains.accounts_ops import audit
from sip_platform.domains.accounts_ops.contracts import AdminUserUpdateRequest, AuditEvent, UserRole
from sip_platform.domains.accounts_ops.limits import account_key, get_client_address
from sip_platform.domains.accounts_ops.models import (
    AuditEventModel,
    RefreshTokenModel,
    UserModel,
)
from sip_platform.domains.accounts_ops.security import hash_refresh_token
from sip_platform.domains.accounts_ops.service import AccountsOpsService
from sip_platform.workers.celery_app import AUDIT_TASK, create_celery_app
from tests.instrument_fixtures import build_session_factory
from tests.postgres_case import PostgresTestCase

_PASSWORD = "Correct-Horse-Battery-Staple-99"
_AUTH = "/api/v1/accounts_ops/auth"
_LOG = "/api/v1/accounts_ops/admin/audit-events"
_SETTINGS = Settings(
    environment="test",
    database_url="sqlite+pysqlite:///:memory:",
    jwt_secret_key=SecretStr("test-only-jwt-secret-key-with-at-least-32-bytes"),
    allow_public_registration=True,
    redis_url=None,
)


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class LimiterRules:
    """The same rules must hold in Redis and in local memory."""

    limiter: RateLimiter

    def allowed(self, rule: RateLimit, key: str) -> bool:
        try:
            self.limiter.hit(rule, key)
        except RateLimitedError:
            return False
        return True

    def test_limit_is_exact_and_per_key(self) -> None:
        rule, key = RateLimit("exact", 3, 60), uuid4().hex
        self.assertEqual([self.allowed(rule, key) for _ in range(5)], [True] * 3 + [False] * 2)
        self.assertTrue(self.allowed(rule, uuid4().hex))
        self.assertTrue(self.allowed(RateLimit("other", 3, 60), key))
        with self.assertRaises(RateLimitedError) as caught:
            self.limiter.hit(rule, key)
        self.assertIn(caught.exception.retry_after_seconds, (59, 60))

    def test_block_starts_with_the_last_attempt_and_can_be_cleared(self) -> None:
        rule, key = RateLimit("block", 2, 60, block_seconds=600), uuid4().hex
        self.assertEqual([self.allowed(rule, key) for _ in range(3)], [True, True, False])
        with self.assertRaises(RateLimitedError) as caught:
            self.limiter.hit(rule, key)
        self.assertIn(caught.exception.retry_after_seconds, (599, 600))
        self.limiter.clear(rule, key)
        self.assertTrue(self.allowed(rule, key))

    def test_parallel_requests_cannot_pass_the_limit(self) -> None:
        rule, key, results = RateLimit("race", 5, 60, block_seconds=60), uuid4().hex, []
        barrier = threading.Barrier(20)

        def attempt() -> None:
            barrier.wait()
            results.append(self.allowed(rule, key))

        threads = [threading.Thread(target=attempt) for _ in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual((results.count(True), len(results)), (5, 20))


class TestLocalLimiter(LimiterRules, unittest.TestCase):
    def setUp(self) -> None:
        self.clock = Clock()
        self.limiter = RateLimiter(None, clock=self.clock)

    def test_window_slides(self) -> None:
        rule = RateLimit("slide", 2, 60)
        self.assertTrue(self.allowed(rule, "a"))  # Second 0.
        self.clock.now += 50
        self.assertTrue(self.allowed(rule, "a"))  # Second 50.
        self.clock.now += 9
        self.assertFalse(self.allowed(rule, "a"))  # Second 59: both still count.
        self.clock.now += 1
        self.assertTrue(self.allowed(rule, "a"))  # Second 60: the first has left.
        self.assertFalse(self.allowed(rule, "a"))

    def test_block_is_not_extended_by_more_attempts(self) -> None:
        rule = RateLimit("block", 1, 60, block_seconds=600)
        self.assertTrue(self.allowed(rule, "a"))
        self.clock.now += 599
        self.assertFalse(self.allowed(rule, "a"))
        self.clock.now += 1
        self.assertTrue(self.allowed(rule, "a"))

    def test_full_memory_refuses_new_keys_and_keeps_active_ones(self) -> None:
        original = rate_limit.MAX_LOCAL_KEYS
        self.addCleanup(setattr, rate_limit, "MAX_LOCAL_KEYS", original)
        rate_limit.MAX_LOCAL_KEYS = 3
        block, count = RateLimit("b", 1, 60, block_seconds=600), RateLimit("c", 2, 60)
        self.assertTrue(self.allowed(block, "victim"))
        self.assertTrue(self.allowed(count, "x"))
        self.assertTrue(self.allowed(count, "y"))
        self.assertFalse(self.allowed(count, "new"))
        self.assertFalse(self.allowed(block, "victim"))  # Still blocked.
        self.assertTrue(self.allowed(count, "x"))  # A known key keeps its remaining attempt.
        self.clock.now += 60
        self.assertTrue(self.allowed(count, "new"))  # Room again once others expire.
        self.assertFalse(self.allowed(block, "victim"))

    def test_redis_down_still_limits_and_is_not_retried_every_time(self) -> None:
        self.limiter = RateLimiter("redis://127.0.0.1:1/0", clock=self.clock)
        rule = RateLimit("down", 2, 60)
        with self.assertLogs("sip_platform.core.rate_limit", "WARNING") as logs:
            self.assertEqual([self.allowed(rule, "a") for _ in range(3)], [True, True, False])
        self.assertEqual(len(logs.output), 1)
        self.clock.now += rate_limit.REDIS_PAUSE_SECONDS
        with self.assertLogs("sip_platform.core.rate_limit", "WARNING"):  # It tries again.
            self.allowed(rule, "a")


@unittest.skipUnless(os.environ.get("SIP_TEST_REDIS_URL"), "SIP_TEST_REDIS_URL is not set")
class TestRedisLimiter(LimiterRules, unittest.TestCase):
    def setUp(self) -> None:
        self.url = os.environ["SIP_TEST_REDIS_URL"]
        self.limiter = RateLimiter(self.url)
        # A silent switch to local memory would make these tests meaningless.
        self.addCleanup(lambda: self.assertLess(self.limiter._redis_paused_until, 0))
        self.addCleanup(lambda: self.assertEqual(self.limiter._expires, {}))

    def test_counts_are_shared_and_expire(self) -> None:
        key, name = uuid4().hex, "shared"
        self.limiter.hit(RateLimit(name, 2, 60), key)
        RateLimiter(self.url).hit(RateLimit(name, 2, 60), key)
        self.assertFalse(self.allowed(RateLimit(name, 2, 60), key))
        client = Redis.from_url(self.url)
        self.addCleanup(client.close)
        self.assertLessEqual(client.pttl(f"sip:limit:{name}:{key}"), 60_000)
        self.assertGreater(client.pttl(f"sip:limit:{name}:{key}"), 50_000)

    def test_it_returns_to_redis_after_a_failure(self) -> None:
        clock, rule, key = Clock(), RateLimit("back", 1, 60), uuid4().hex
        limiter = RateLimiter(self.url, clock=clock)
        limiter.hit(rule, key)
        working, limiter._redis = limiter._redis, Redis.from_url("redis://127.0.0.1:1/0")
        with self.assertLogs("sip_platform.core.rate_limit", "WARNING"):
            limiter.hit(rule, key)  # Counted separately in local memory.
        limiter._redis = working
        clock.now += rate_limit.REDIS_PAUSE_SECONDS
        limiter.hit(rule, uuid4().hex)
        self.assertEqual(len(limiter._expires), 1)  # The new key went to Redis.
        with self.assertRaises(RateLimitedError):
            limiter.hit(rule, key)


class TestAuthLimitsAndLog(unittest.TestCase):
    def setUp(self) -> None:
        self.factory = build_session_factory()
        app = create_app(settings=_SETTINGS, session_factory=self.factory)
        self.clock = Clock()
        app.state.rate_limiter = RateLimiter(None, clock=self.clock)
        self.app, self.client = app, TestClient(app)
        self.owner = self.register("owner@example.com").json()
        self.owner_id = UUID(self.owner["user"]["user_id"])
        self.admin = {"Authorization": f"Bearer {self.owner['tokens']['access_token']}"}

    def register(self, email: str):  # type: ignore[no-untyped-def]
        body = {"email": email, "display_name": "T", "password": _PASSWORD}
        return self.client.post(f"{_AUTH}/register", json=body)

    def login(self, password: str = _PASSWORD, email: str = "owner@example.com"):  # type: ignore[no-untyped-def]
        body = {"email": email, "password": password}
        return self.client.post(f"{_AUTH}/login", json=body)

    def events(self) -> list[tuple[str, UUID | None]]:
        with self.factory() as session:
            rows = session.scalars(
                select(AuditEventModel).order_by(AuditEventModel.occurred_at_utc)
            )
            return [(row.event, row.user_id) for row in rows]

    def test_five_wrong_passwords_block_the_account_for_15_minutes(self) -> None:
        self.assertEqual([self.login("wrong").status_code for _ in range(5)], [401] * 5)
        blocked = self.login()  # Even the right password has to wait.
        self.assertEqual((blocked.status_code, blocked.json()["error"]), (429, "rate_limited"))
        self.assertEqual(blocked.headers["Retry-After"], "900")
        self.clock.now += 15 * 60
        self.assertEqual(self.login().status_code, 200)

    def test_a_correct_password_resets_the_count(self) -> None:
        for _ in range(2):
            self.assertEqual([self.login("wrong").status_code for _ in range(4)], [401] * 4)
            self.assertEqual(self.login().status_code, 200)

    def test_unknown_accounts_behave_the_same(self) -> None:
        codes = [self.login("wrong", "nobody@example.com").status_code for _ in range(6)]
        self.assertEqual(codes, [401] * 5 + [429])
        self.assertEqual(self.login().status_code, 200)

    def test_address_limits(self) -> None:
        codes = [self.login("wrong", f"u{n}@example.com").status_code for n in range(21)]
        self.assertEqual(codes, [401] * 20 + [429])
        # setUp used 1 of the 5 registrations.
        codes = [self.register(f"n{n}@example.com").status_code for n in range(5)]
        self.assertEqual(codes, [201] * 4 + [429])
        token = {"refresh_token": "x" * 32}
        codes = [self.client.post(f"{_AUTH}/refresh", json=token).status_code for _ in range(31)]
        self.assertEqual(codes, [401] * 30 + [429])

    def test_client_addresses(self) -> None:
        def key(host: str | None) -> str:
            client = SimpleNamespace(host=host) if host else None
            return get_client_address(SimpleNamespace(client=client))  # type: ignore[arg-type]

        self.assertEqual(key("10.0.0.7"), "10.0.0.7")
        self.assertEqual(key("::ffff:10.0.0.7"), "10.0.0.7")
        self.assertEqual(key("2001:db8:1:2:aaaa::1"), key("2001:db8:1:2:bbbb::9"))
        self.assertNotEqual(key("2001:db8:1:2::1"), key("2001:db8:1:3::1"))
        self.assertEqual(key(None), "unknown")
        self.assertNotIn("owner", account_key("owner@example.com"))

    def test_every_event_is_logged_once_without_secrets(self) -> None:
        member = self.register("member@example.com").json()
        member_id = UUID(member["user"]["user_id"])
        self.login("wrong-password-text")
        self.login("wrong", "nobody@example.com")
        tokens = self.login().json()["tokens"]
        for _ in range(2):  # Signing out twice is one event.
            self.client.post(f"{_AUTH}/logout", json={"refresh_token": tokens["refresh_token"]})
        url = f"/api/v1/accounts_ops/admin/users/{member_id}/roles"
        for change in (
            {"roles": ["learner"]},
            {"roles": ["learner"]},  # No change, no event.
            {"is_active": False},
            {"is_active": True},
        ):
            self.assertEqual(
                self.client.patch(url, json=change, headers=self.admin).status_code, 200
            )
        self.assertEqual(
            self.events(),
            [
                ("REGISTERED", self.owner_id),
                ("REGISTERED", member_id),
                ("SIGN_IN_FAILED", self.owner_id),
                ("SIGN_IN_FAILED", None),
                ("SIGN_IN_SUCCEEDED", self.owner_id),
                ("SIGNED_OUT", self.owner_id),
                ("ROLES_CHANGED", member_id),
                ("ACCOUNT_DEACTIVATED", member_id),
                ("ACCOUNT_ACTIVATED", member_id),
            ],
        )
        page = self.client.get(_LOG, headers=self.admin)
        self.assertEqual((page.status_code, page.json()["total"]), (200, 9))
        for secret in ("wrong-password-text", _PASSWORD, "example.com", *tokens.values()):
            if isinstance(secret, str) and secret != "bearer":
                self.assertNotIn(secret, page.text)
        changed = self.client.get(f"{_LOG}?event=ROLES_CHANGED", headers=self.admin).json()
        item = changed["items"][0]
        self.assertEqual(item["actor_user_id"], str(self.owner_id))
        self.assertEqual(item["roles_before"], ["investor_trader", "learner"])
        self.assertEqual(item["roles_after"], ["learner"])
        mine = self.client.get(f"{_LOG}?user_id={member_id}&limit=2", headers=self.admin).json()
        self.assertEqual((mine["total"], len(mine["items"])), (4, 2))
        self.assertEqual(mine["items"][0]["event"], "ACCOUNT_ACTIVATED")

    def test_only_admins_read_the_log(self) -> None:
        member = self.register("member@example.com").json()["tokens"]["access_token"]
        self.assertEqual(self.client.get(_LOG).status_code, 401)
        headers = {"Authorization": f"Bearer {member}"}
        self.assertEqual(self.client.get(_LOG, headers=headers).status_code, 403)
        self.assertEqual(self.client.get(f"{_LOG}?limit=201", headers=self.admin).status_code, 422)

    def test_no_sign_in_without_a_log_entry(self) -> None:
        AuditEventModel.__table__.drop(self.factory.kw["bind"])
        with self.assertRaises(OperationalError):
            self.login()
        with self.factory() as session:
            self.assertEqual(len(session.scalars(select(RefreshTokenModel)).all()), 1)  # setUp's.

    def test_entries_are_deleted_after_365_days(self) -> None:
        now = datetime(2026, 12, 28, tzinfo=UTC)
        with self.factory() as session:
            for age in (timedelta(days=365), timedelta(days=365, seconds=1)):
                session.add(AuditEventModel(event="SIGNED_OUT", occurred_at_utc=now - age))
            session.commit()
            self.assertEqual(audit.delete_expired(session, now), 1)
            page = audit.list_events(session, event=AuditEvent.SIGNED_OUT)
        self.assertEqual([x.occurred_at_utc for x in page.items], [now - timedelta(days=365)])

    def test_cleanup_is_scheduled(self) -> None:
        app = create_celery_app(Settings(environment="test"))
        if app is None:
            self.skipTest("celery is not installed")
        self.assertIn(AUDIT_TASK, app.tasks)
        self.assertEqual(app.conf.beat_schedule["delete-old-audit-events"]["task"], AUDIT_TASK)


class TestRefreshTokenRace(PostgresTestCase):
    def test_a_token_used_twice_at_once_works_once(self) -> None:
        factory = sessionmaker(bind=self.engine, expire_on_commit=False)
        user_id, raw, outcome = uuid4(), "synthetic-" + uuid4().hex, []
        now = datetime.now(tz=UTC)
        with factory() as session:
            session.add(
                UserModel(
                    user_id=user_id,
                    email=f"{user_id}@example.com",
                    display_name="T",
                    password_hash="not-a-real-hash",
                    roles=["learner"],
                )
            )
            session.flush()
            session.add(
                RefreshTokenModel(
                    user_id=user_id,
                    token_hash=hash_refresh_token(raw),
                    expires_at_utc=now + timedelta(days=1),
                )
            )
            session.commit()

        def second_use() -> None:
            with factory() as session:
                try:
                    AccountsOpsService().refresh_session(session, raw, _SETTINGS)
                    outcome.append("accepted")
                except AuthenticationError:
                    outcome.append("refused")

        with factory() as first:
            record = first.scalar(
                select(RefreshTokenModel)
                .where(RefreshTokenModel.token_hash == hash_refresh_token(raw))
                .with_for_update()
            )
            assert record is not None
            record.revoked_at_utc = now
            first.flush()
            thread = threading.Thread(target=second_use)
            thread.start()
            thread.join(timeout=1)
            self.assertEqual(outcome, [])  # It waits for the first use to finish.
            first.commit()
        thread.join(timeout=10)
        self.assertEqual(outcome, ["refused"])

    def test_simultaneous_role_changes_are_logged_correctly(self) -> None:
        factory = sessionmaker(bind=self.engine, expire_on_commit=False)
        user_id, errors = uuid4(), []
        with factory() as session:
            session.add(
                UserModel(
                    user_id=user_id,
                    email=f"{user_id}@example.com",
                    display_name="T",
                    password_hash="not-a-real-hash",
                    roles=["learner"],
                )
            )
            session.commit()

        def second_change() -> None:
            with factory() as session:
                try:
                    AccountsOpsService().admin_update_user(
                        session,
                        actor_user_id=uuid4(),
                        target_user_id=user_id,
                        payload=AdminUserUpdateRequest(roles=(UserRole.INVESTOR_TRADER,)),
                        settings=_SETTINGS,
                    )
                except Exception as exc:
                    errors.append(exc)

        with factory() as first:
            user = first.get_one(UserModel, user_id, with_for_update=True)
            user.roles = ["author_editor"]
            first.flush()
            thread = threading.Thread(target=second_change)
            thread.start()
            thread.join(timeout=1)
            self.assertTrue(thread.is_alive())  # It waits for the first change.
            first.commit()
        thread.join(timeout=10)
        self.assertEqual(errors, [])
        with factory() as session:
            items = audit.list_events(session, user_id=user_id).items
        self.assertEqual(
            [(x.roles_before, x.roles_after) for x in items],
            [(("author_editor",), ("investor_trader",))],
        )


if __name__ == "__main__":
    unittest.main()
