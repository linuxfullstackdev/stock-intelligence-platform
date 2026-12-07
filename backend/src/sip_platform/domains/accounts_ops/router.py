"""Accounts & Operations FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.accounts_ops.service import AccountsOpsService

router = build_domain_status_router("accounts_ops", AccountsOpsService)
