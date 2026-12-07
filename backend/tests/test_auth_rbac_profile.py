"""Authentication, Argon2id/JWT security, RBAC, and profile tests (SIP-20 / B4)."""

import unittest
from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.api.app import create_app
from sip_platform.core.config import Settings
from sip_platform.core.database import Base, create_db_engine
from sip_platform.domains.accounts_ops import models as _accounts_models  # noqa: F401
from sip_platform.domains.accounts_ops.models import UserModel

_STRONG_SECRET = "test-only-jwt-secret-key-with-at-least-32-bytes"
_STRONG_PASSWORD = "Correct-Horse-Battery-Staple-99"


def _build_test_client(
    *,
    allow_public_registration: bool = False,
    jwt_secret: str | None = _STRONG_SECRET,
) -> tuple[TestClient, sessionmaker[Session], Settings]:
    engine = create_db_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    settings = Settings(
        environment="test",
        database_url="sqlite+pysqlite:///:memory:",
        jwt_secret_key=SecretStr(jwt_secret) if jwt_secret is not None else None,
        allow_public_registration=allow_public_registration,
    )
    app = create_app(settings=settings, session_factory=factory)
    return TestClient(app), factory, settings


class TestAccountsAuthAndProfile(unittest.TestCase):
    """Normal, boundary, invalid-input, privilege-escalation, and failure auth tests."""

    def test_unconfigured_database_fails_closed_503(self) -> None:
        settings = Settings(database_url=None, jwt_secret_key=SecretStr(_STRONG_SECRET))
        client = TestClient(create_app(settings=settings))
        resp = client.get("/api/v1/accounts_ops/me")
        self.assertEqual(resp.status_code, 503)

    def test_weak_or_missing_jwt_secret_fails_without_persisting_user(self) -> None:
        client, factory, _ = _build_test_client(jwt_secret="too-short")
        resp = client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "owner@example.com",
                "display_name": "Owner",
                "password": _STRONG_PASSWORD,
            },
        )
        self.assertEqual(resp.status_code, 422)
        with factory() as session:
            count = session.scalar(select(func.count()).select_from(UserModel))
        self.assertEqual(count, 0)

    def test_bootstrap_registration_personal_mode_and_argon2id_storage(self) -> None:
        client, factory, _ = _build_test_client(allow_public_registration=False)

        # First user bootstraps as ADMIN + INVESTOR_TRADER with fail-closed AI opt-in False
        resp = client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "  Owner@Example.COM ",
                "display_name": "Platform Owner",
                "password": _STRONG_PASSWORD,
            },
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        user = data["user"]
        self.assertEqual(user["email"], "owner@example.com")
        self.assertEqual(user["roles"], ["admin", "investor_trader"])
        self.assertFalse(user["ai_private_data_opt_in"])
        self.assertTrue(user["created_at_ist"].endswith("+05:30"))
        self.assertNotIn("password_hash", resp.text)
        self.assertNotIn(_STRONG_PASSWORD, resp.text)

        with factory() as session:
            db_user = session.scalar(
                select(UserModel).where(UserModel.email == "owner@example.com")
            )
            self.assertIsNotNone(db_user)
            assert db_user is not None
            self.assertTrue(db_user.password_hash.startswith("$argon2id$"))

        # Second registration blocked when allow_public_registration is False
        second = client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "stranger@example.com",
                "display_name": "Stranger",
                "password": _STRONG_PASSWORD,
            },
        )
        self.assertEqual(second.status_code, 403)

    def test_public_registration_least_privilege_duplicate_and_validation(self) -> None:
        client, _, _ = _build_test_client(allow_public_registration=True)

        client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "owner@example.com",
                "display_name": "Owner",
                "password": _STRONG_PASSWORD,
            },
        )

        # Mass-assignment injection of roles is rejected
        injected = client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "attacker@example.com",
                "display_name": "Attacker",
                "password": _STRONG_PASSWORD,
                "roles": ["admin"],
            },
        )
        self.assertEqual(injected.status_code, 422)

        # Normal second user gets only least-privilege roles
        second = client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "investor@example.com",
                "display_name": "Investor",
                "password": _STRONG_PASSWORD,
            },
        )
        self.assertEqual(second.status_code, 201)
        self.assertEqual(second.json()["user"]["roles"], ["investor_trader", "learner"])

        # Duplicate email fails 409 even with differing case
        dup = client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "INVESTOR@example.com",
                "display_name": "Dup",
                "password": _STRONG_PASSWORD,
            },
        )
        self.assertEqual(dup.status_code, 409)

        # Weak password & invalid email fail 422
        for bad_payload in (
            {"email": "bad-email", "display_name": "X", "password": _STRONG_PASSWORD},
            {"email": "valid@example.com", "display_name": "X", "password": "short"},
            {"email": "valid@example.com", "display_name": "X", "password": " " * 16},
        ):
            with self.subTest(bad_payload=bad_payload):
                r = client.post("/api/v1/accounts_ops/auth/register", json=bad_payload)
                self.assertEqual(r.status_code, 422)

    def test_login_refresh_rotation_logout_and_invalid_tokens(self) -> None:
        client, _, settings = _build_test_client(allow_public_registration=False)
        reg = client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "owner@example.com",
                "display_name": "Owner",
                "password": _STRONG_PASSWORD,
            },
        )
        user_id = reg.json()["user"]["user_id"]

        # Wrong password & unknown email return identical 401
        bad_pw = client.post(
            "/api/v1/accounts_ops/auth/login",
            json={"email": "owner@example.com", "password": "wrong-password-123"},
        )
        unknown = client.post(
            "/api/v1/accounts_ops/auth/login",
            json={"email": "nobody@example.com", "password": _STRONG_PASSWORD},
        )
        self.assertEqual(bad_pw.status_code, 401)
        self.assertEqual(unknown.status_code, 401)
        self.assertEqual(bad_pw.json(), unknown.json())

        # Valid login + refresh rotation
        login_resp = client.post(
            "/api/v1/accounts_ops/auth/login",
            json={"email": "owner@example.com", "password": _STRONG_PASSWORD},
        )
        self.assertEqual(login_resp.status_code, 200)
        tokens_1 = login_resp.json()["tokens"]

        refreshed = client.post(
            "/api/v1/accounts_ops/auth/refresh",
            json={"refresh_token": tokens_1["refresh_token"]},
        )
        self.assertEqual(refreshed.status_code, 200)
        tokens_2 = refreshed.json()
        self.assertNotEqual(tokens_2["refresh_token"], tokens_1["refresh_token"])

        # Replaying rotated old refresh token is rejected
        replay = client.post(
            "/api/v1/accounts_ops/auth/refresh",
            json={"refresh_token": tokens_1["refresh_token"]},
        )
        self.assertEqual(replay.status_code, 401)

        # Logout revokes current refresh token
        out = client.post(
            "/api/v1/accounts_ops/auth/logout",
            json={"refresh_token": tokens_2["refresh_token"]},
        )
        self.assertEqual(out.status_code, 204)
        after_logout = client.post(
            "/api/v1/accounts_ops/auth/refresh",
            json={"refresh_token": tokens_2["refresh_token"]},
        )
        self.assertEqual(after_logout.status_code, 401)

        # Tampered or expired JWT rejected on /me
        expired_jwt = jwt.encode(
            {
                "sub": user_id,
                "roles": ["admin"],
                "iss": settings.jwt_issuer,
                "jti": "expired-test",
                "token_type": "access",
                "iat": int((datetime.now(tz=UTC) - timedelta(hours=2)).timestamp()),
                "exp": int((datetime.now(tz=UTC) - timedelta(hours=1)).timestamp()),
            },
            _STRONG_SECRET,
            algorithm="HS256",
        )
        for bad_header in (
            None,
            {"Authorization": "Bearer not-a-jwt"},
            {"Authorization": f"Bearer {expired_jwt}"},
        ):
            r = client.get("/api/v1/accounts_ops/me", headers=bad_header or {})
            self.assertEqual(r.status_code, 401)

    def test_profile_update_rbac_enforcement_and_user_deactivation(self) -> None:
        client, _, _ = _build_test_client(allow_public_registration=True)

        admin_reg = client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "admin@example.com",
                "display_name": "Admin User",
                "password": _STRONG_PASSWORD,
            },
        ).json()
        member_reg = client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "member@example.com",
                "display_name": "Member User",
                "password": _STRONG_PASSWORD,
            },
        ).json()

        admin_headers = {"Authorization": f"Bearer {admin_reg['tokens']['access_token']}"}
        member_headers = {"Authorization": f"Bearer {member_reg['tokens']['access_token']}"}
        member_id = member_reg["user"]["user_id"]
        admin_id = admin_reg["user"]["user_id"]

        # Self profile update works; mass-assignment of roles rejected
        updated = client.patch(
            "/api/v1/accounts_ops/me",
            headers=member_headers,
            json={
                "display_name": "Updated Member",
                "default_statement_basis": "STANDALONE",
                "ai_private_data_opt_in": True,
            },
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["display_name"], "Updated Member")
        self.assertEqual(updated.json()["default_statement_basis"], "STANDALONE")
        self.assertTrue(updated.json()["ai_private_data_opt_in"])

        escalate = client.patch(
            "/api/v1/accounts_ops/me",
            headers=member_headers,
            json={"roles": ["admin"]},
        )
        self.assertEqual(escalate.status_code, 422)

        # Non-admin denied admin endpoints
        self.assertEqual(
            client.get("/api/v1/accounts_ops/admin/users", headers=member_headers).status_code,
            403,
        )
        self.assertEqual(
            client.patch(
                f"/api/v1/accounts_ops/admin/users/{member_id}/roles",
                headers=member_headers,
                json={"roles": ["admin"]},
            ).status_code,
            403,
        )

        # Admin lists users and cannot accidentally revoke own admin role or deactivate self
        listed = client.get("/api/v1/accounts_ops/admin/users", headers=admin_headers)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.json()), 2)

        self_demote = client.patch(
            f"/api/v1/accounts_ops/admin/users/{admin_id}/roles",
            headers=admin_headers,
            json={"roles": ["learner"]},
        )
        self.assertEqual(self_demote.status_code, 409)

        # Unknown target user fails 404
        missing = client.patch(
            "/api/v1/accounts_ops/admin/users/00000000-0000-0000-0000-000000000999/roles",
            headers=admin_headers,
            json={"roles": ["author_editor"]},
        )
        self.assertEqual(missing.status_code, 404)

        # Admin grants author_editor, then deactivates member -> immediate token invalidation
        promoted = client.patch(
            f"/api/v1/accounts_ops/admin/users/{member_id}/roles",
            headers=admin_headers,
            json={"roles": ["investor_trader", "author_editor"]},
        )
        self.assertEqual(promoted.status_code, 200)
        self.assertEqual(promoted.json()["roles"], ["investor_trader", "author_editor"])

        deactivated = client.patch(
            f"/api/v1/accounts_ops/admin/users/{member_id}/roles",
            headers=admin_headers,
            json={"is_active": False},
        )
        self.assertEqual(deactivated.status_code, 200)
        self.assertFalse(deactivated.json()["is_active"])

        # Member access token, refresh token, and login all fail closed after deactivation
        self.assertEqual(
            client.get("/api/v1/accounts_ops/me", headers=member_headers).status_code,
            401,
        )
        self.assertEqual(
            client.post(
                "/api/v1/accounts_ops/auth/refresh",
                json={"refresh_token": member_reg["tokens"]["refresh_token"]},
            ).status_code,
            401,
        )
        self.assertEqual(
            client.post(
                "/api/v1/accounts_ops/auth/login",
                json={"email": "member@example.com", "password": _STRONG_PASSWORD},
            ).status_code,
            401,
        )


if __name__ == "__main__":
    unittest.main()
