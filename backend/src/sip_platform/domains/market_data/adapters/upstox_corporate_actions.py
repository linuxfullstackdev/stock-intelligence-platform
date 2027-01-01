"""Corporate-action records from Upstox (SIP-24 / C4). They reach back about a year only."""

import json
import re
from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from typing import Any

from sip_platform.core.exceptions import ValidationError
from sip_platform.domains.market_data.adapters.base import ActionRecord
from sip_platform.domains.market_data.adapters.upstox import UpstoxClient
from sip_platform.domains.market_data.adjustments import bonus_factor, parse_ratio, split_factor
from sip_platform.domains.market_data.contracts import CorporateActionKind
from sip_platform.domains.market_data.errors import ProviderError

_URL = "https://api.upstox.com/v2/fundamentals/{isin}/corporate-actions"
_KINDS = {
    "split": CorporateActionKind.SPLIT,
    "bonus": CorporateActionKind.BONUS,
    "dividend": CorporateActionKind.DIVIDEND,
    "rights issue": CorporateActionKind.RIGHTS,
    "rights": CorporateActionKind.RIGHTS,
}


class UpstoxCorporateActionsAdapter(UpstoxClient):
    """Ask for one security. An unusable answer is refused as a whole."""

    required_fields = frozenset({"name", "ex_date", "ratio", "amount", "details"})

    def fetch(self, isin: str) -> tuple[ActionRecord, ...]:
        return _read(self._get(_URL.format(isin=isin)))


def _read(body: str) -> tuple[ActionRecord, ...]:
    try:
        # Numbers stay text, so the stored record is exactly what was sent.
        payload = json.loads(body, parse_float=str, parse_int=str, parse_constant=str)
    except ValueError:
        raise ProviderError("Upstox returned corporate actions that are not valid JSON.") from None
    if not isinstance(payload, dict) or payload.get("status") != "success":
        raise ProviderError("Upstox did not report success for the corporate actions.")
    data = payload.get("data")
    if not isinstance(data, list):
        raise ProviderError("Upstox returned no list of corporate actions.")
    found: dict[str, ActionRecord] = {}
    for item in data:
        record = _to_record(item)
        found[record.record_sha256] = record  # An exact repeat is the same record.
    return tuple(found.values())


def _to_record(item: Any) -> ActionRecord:
    if not isinstance(item, dict) or not isinstance(item.get("name"), str):
        raise ProviderError("Upstox returned a corporate action without a name.")
    try:
        ex_date = datetime.strptime(str(item.get("expiry_date")), "%d %b %Y").date()
    except ValueError:
        raise ProviderError("Upstox returned a corporate action without an ex-date.") from None
    kind = _KINDS.get(item["name"].strip().lower(), CorporateActionKind.OTHER)
    ratio = item.get("ratio")
    amount = _number(item.get("amount"))
    return ActionRecord(
        kind=kind,
        ex_date=ex_date,
        ratio=ratio[:32] if isinstance(ratio, str) else None,
        factor=_factor(kind, ratio, _details(item)),
        amount=amount if kind is CorporateActionKind.DIVIDEND and amount else None,
        record=item,
        record_sha256=sha256(json.dumps(item, sort_keys=True).encode()).hexdigest(),
    )


def _details(item: dict[str, Any]) -> dict[str, str]:
    details = item.get("event_details")
    if not isinstance(details, list):
        return {}
    return {
        str(entry.get("name")).strip().lower(): str(entry.get("value")).strip()
        for entry in details
        if isinstance(entry, dict)
    }


def _factor(kind: CorporateActionKind, ratio: Any, details: Mapping[str, str]) -> Fraction | None:
    """None when the ratio is missing, malformed, or disagrees with the record's own details."""
    if kind not in (CorporateActionKind.SPLIT, CorporateActionKind.BONUS):
        return None
    try:
        first, second = parse_ratio(ratio)
        if "ratio" in details and parse_ratio(details["ratio"]) != (first, second):
            return None
        if kind is CorporateActionKind.BONUS:
            return bonus_factor(first, second)
        factor = split_factor(first, second)
        faces = _number(details.get("new face value")), _number(details.get("old face value"))
        if faces != (None, None) and (
            faces[0] is None or faces[1] is None or split_factor(faces[0], faces[1]) != factor
        ):
            return None
    except ValidationError:
        return None
    # A consolidation has not been seen yet, so the owner must record the first one.
    return factor if factor < 1 else None


def _number(value: Any) -> Decimal | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{1,12}(?:\.\d{1,9})?", value):
        return None
    return Decimal(value) or None
