# B5 Sign-in limits and security log (`SIP-63`)

Jira: https://linuxfullstackdev.atlassian.net/browse/SIP-63
Requirements: `REQ-052`, `REQ-053` (audit logs), `REQ-069`, `REQ-070`, `REQ-072` (audit-log retention only).
Builds on B4. The lead writes all of this module because it is authentication.

## Settings approved by the owner (2026-12-28)
| Setting | Value |
|---|---|
| Wrong passwords | 5 for one account within 15 minutes, then sign-in to it is blocked for 15 minutes |
| Sign-in attempts | 20 per network address every 15 minutes |
| New accounts | 5 per network address per hour |
| Session renewals | 30 per network address every 15 minutes |
| Redis down | Sign-in still works; the API counts in its own memory |
| Log contents | Sign-ins, failures, sign-outs, new accounts, admin changes to roles or status |
| Log access | Admins only |
| Log retention | 1 year (365 days), then deleted automatically |

## Limits
- Over a limit, the answer is HTTP 429 with `Retry-After`. Refused requests are not counted, so they
  do not make the wait longer.
- Windows slide. Checking and counting is one atomic step (a Lua script in Redis).
- An attempt is counted for its account before the password is checked, so parallel guesses cannot
  pass the limit. A correct password clears the account's count.
- During a block even the correct password is refused. Unknown accounts are limited the same way, so
  a block does not reveal which accounts exist.
- Redis holds a SHA-256 of the email address, never the address. Network addresses are held only for
  the length of the window. IPv6 addresses are counted per /64 network.
- After a Redis failure the API uses its own memory for 30 seconds before trying Redis again. Counts
  are not copied between the two. Local memory holds at most 10,000 keys. When all are
  active, new callers get 429 until one expires; active limits are never dropped.

## Security log
- Table `audit_events`: event, user if known, admin who made the change, roles before and after, and
  UTC time. No passwords, tokens, email addresses or network addresses.
- An entry is saved in the same transaction as its action. If it cannot be saved, the action fails.
- A failed sign-in to an unknown account has no user. Requests refused with 429 are not logged, so
  nobody can flood the log. Changes that change nothing are not logged.
- `GET /api/v1/accounts_ops/admin/audit-events`, newest first, filtered by event or user.
- The general worker deletes entries older than 365 days, every hour.

## Also fixed
Two simultaneous uses of one refresh token could both succeed. The token row is now locked.

## Known limits
- Someone who knows an email address can keep its account blocked. Accepted by the owner.
- In Docker on one machine, all browsers can appear as one address and share the address limits.
- Behind a reverse proxy the API sees the proxy's address, unless uvicorn's `FORWARDED_ALLOW_IPS`
  names that proxy. Set this at deployment, and never to `*`.
- Local memory is per process, and is lost on restart.
- A correct password given while Redis is down cannot clear a block that Redis holds. When Redis
  returns, that block applies again for the rest of its original 15 minutes.
- Redis must keep `maxmemory-policy noeviction`, as `docker-compose.yml` sets. Otherwise it could
  drop active limits. A full Redis returns an error, and local memory takes over.
- `docker-compose.yml` publishes Redis without a password. Close that port before any deployment.

## Acceptance
From `backend/`, with `SIP_TEST_POSTGRES_URL` and `SIP_TEST_REDIS_URL` set: `pytest`,
`ruff check src tests`, `ruff format --check src tests` and `mypy src` pass.

## Out of scope
Password reset, two-factor sign-in, CAPTCHA, alerts, and any screen.
