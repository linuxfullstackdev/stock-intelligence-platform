"""Normal, boundary, invalid-input, and failure tests for shared_finance primitives."""

from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
import unittest

from pydantic import ValidationError as PydanticValidationError

from sip_platform.core.exceptions import MixedFreshnessTierError, ProvenanceError, ValidationError
from sip_platform.shared_finance.decimals import round_decimal, safe_divide, to_decimal
from sip_platform.shared_finance.provenance import (
    FreshnessTier,
    MissingReason,
    ProvenanceStamp,
    assert_single_freshness_tier,
)
from sip_platform.shared_finance.timezones import ensure_utc, format_ist_iso, to_ist


class TestSharedFinanceDecimals(unittest.TestCase):
    """Decimal safety and null-preservation checks (REQ-016, REQ-060)."""

    def test_to_decimal_normal_and_boundary_inputs(self) -> None:
        self.assertEqual(to_decimal(Decimal("1234.56")), Decimal("1234.56"))
        self.assertEqual(to_decimal(0), Decimal("0"))
        self.assertEqual(to_decimal(-42), Decimal("-42"))
        self.assertEqual(to_decimal("  9876543.2100 "), Decimal("9876543.2100"))

    def test_to_decimal_rejects_float_bool_empty_and_non_finite(self) -> None:
        for invalid in (0.1, 12.34, True, False, "", "   ", "abc", "NaN", "Infinity", "-inf"):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                to_decimal(invalid)  # type: ignore[arg-type]

    def test_round_decimal_half_up_and_invalid_places(self) -> None:
        self.assertEqual(round_decimal(Decimal("12.345"), places=2), Decimal("12.35"))
        self.assertEqual(round_decimal(Decimal("-12.345"), places=2), Decimal("-12.35"))
        self.assertEqual(round_decimal(Decimal("99.9"), places=0), Decimal("100"))
        with self.assertRaises(ValidationError):
            round_decimal(Decimal("10.0"), places=-1)

    def test_safe_divide_preserves_missing_and_zero_denominator_without_coercion(self) -> None:
        self.assertEqual(safe_divide(Decimal("10"), Decimal("4")), (Decimal("2.5000"), None))
        self.assertEqual(safe_divide(None, Decimal("4")), (None, MissingReason.NOT_REPORTED))
        self.assertEqual(safe_divide(Decimal("10"), None), (None, MissingReason.NOT_REPORTED))
        self.assertEqual(
            safe_divide(Decimal("10"), Decimal("0")),
            (None, MissingReason.ZERO_DENOMINATOR),
        )


class TestSharedFinanceTimezonesAndProvenance(unittest.TestCase):
    """Timezone and freshness isolation checks (ADR-004, REQ-056, REQ-102)."""

    def test_utc_to_ist_market_open_conversion(self) -> None:
        utc_open = datetime(2026, 12, 4, 3, 45, tzinfo=UTC)
        ist_open = to_ist(utc_open)
        self.assertEqual(ist_open.hour, 9)
        self.assertEqual(ist_open.minute, 15)
        self.assertEqual(format_ist_iso(utc_open), "2026-12-04T09:15:00+05:30")

        ist_offset = timezone(timedelta(hours=5, minutes=30))
        ist_plus_530 = datetime(2026, 12, 4, 15, 30, tzinfo=ist_offset)
        self.assertEqual(ensure_utc(ist_plus_530), datetime(2026, 12, 4, 10, 0, tzinfo=UTC))

    def test_naive_datetime_rejected(self) -> None:
        naive = datetime(2026, 12, 4, 9, 15)
        with self.assertRaises(ValidationError):
            to_ist(naive)
        with self.assertRaises(ValidationError):
            ensure_utc(naive)

    def test_freshness_tier_isolation_and_failure_cases(self) -> None:
        ts = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)
        eod_a = ProvenanceStamp(
            source_id="nse_bhavcopy",
            freshness_tier=FreshnessTier.EOD,
            source_timestamp=ts,
            ingestion_timestamp=ts,
            adjustment_basis="SPLIT_BONUS_ADJUSTED",
        )
        eod_b = ProvenanceStamp(
            source_id="nse_bhavcopy",
            freshness_tier=FreshnessTier.EOD,
            source_timestamp=ts,
            ingestion_timestamp=ts,
        )
        delayed = ProvenanceStamp(
            source_id="personal_broker_delayed",
            freshness_tier=FreshnessTier.DELAYED_15M,
            source_timestamp=ts,
            ingestion_timestamp=ts,
        )
        synthetic = ProvenanceStamp(
            source_id="synthetic_dev_fixture",
            freshness_tier=FreshnessTier.SYNTHETIC,
            source_timestamp=ts,
            ingestion_timestamp=ts,
        )

        self.assertEqual(assert_single_freshness_tier([eod_a, eod_b]), FreshnessTier.EOD)

        with self.assertRaises(MixedFreshnessTierError):
            assert_single_freshness_tier([eod_a, delayed])

        with self.assertRaises(MixedFreshnessTierError):
            assert_single_freshness_tier([eod_a, synthetic])

        with self.assertRaises(ProvenanceError):
            assert_single_freshness_tier([])

        with self.assertRaises(PydanticValidationError):
            ProvenanceStamp(
                source_id="nse_bhavcopy",
                freshness_tier=FreshnessTier.EOD,
                source_timestamp=datetime(2026, 12, 4, 15, 30),
                ingestion_timestamp=ts,
            )


if __name__ == "__main__":
    unittest.main()
