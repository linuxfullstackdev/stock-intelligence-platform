"""Known-answer tests for stable instrument IDs and snapshot reconciliation (SIP-21 / C1)."""

import unittest
from datetime import date
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from sip_platform.domains.instruments.contracts import (
    ConflictReason,
    InstrumentSnapshot,
    InstrumentSnapshotRow,
    ListingStatus,
    ReconciliationReport,
    SecurityType,
)
from sip_platform.domains.instruments.isin import is_valid_isin
from sip_platform.domains.instruments.models import (
    InstrumentIsinModel,
    InstrumentListingModel,
    InstrumentModel,
    InstrumentNameModel,
    InstrumentSnapshotModel,
)
from sip_platform.domains.instruments.reconciliation import reconcile_snapshot
from sip_platform.shared_finance.provenance import FreshnessTier
from tests.instrument_fixtures import (
    DAY_1,
    DAY_2,
    DAY_3,
    ISIN_A,
    ISIN_A2,
    ISIN_B,
    ISIN_C,
    build_session_factory,
    index_row,
    row,
    snapshot,
)


class TestIsinValidation(unittest.TestCase):
    """ISO 6166 layout and check digit."""

    def test_check_digit(self) -> None:
        # US0378331005 is a widely published worked example. INE000A01004 by hand: letters expand
        # to 18 23 14 000 10 0100 4; doubling every second digit from the right gives a total of 30.
        self.assertTrue(is_valid_isin("US0378331005"))
        self.assertTrue(is_valid_isin(ISIN_A))
        for invalid in ("US0378331006", "INE000A0100", "INE000A010044", "1NE000A01004", ""):
            self.assertFalse(is_valid_isin(invalid), invalid)

    def test_rows_normalize_and_reject_bad_input(self) -> None:
        clean = row(" abc ", f" {ISIN_A.lower()} ", name="  Synthetic   A  Ltd ", series=" eq ")
        self.assertEqual(
            (clean.symbol, clean.isin, clean.name, clean.series),
            ("ABC", ISIN_A, "Synthetic A Ltd", "EQ"),
        )
        for symbol, isin in ((" ", ISIN_A), ("ABC", "INE000A01005"), ("X" * 33, ISIN_A)):
            with self.assertRaises(ValidationError):
                row(symbol, isin)
        with self.assertRaises(ValidationError):
            snapshot(DAY_1)


class TestReconciliation(unittest.TestCase):
    """Identity must survive every attribute change, and nothing may be guessed."""

    def setUp(self) -> None:
        self.session = build_session_factory()()
        self.addCleanup(self.session.close)

    def _run(
        self,
        as_of: date,
        *rows: InstrumentSnapshotRow,
        exchange: str = "NSE",
        tier: FreshnessTier = FreshnessTier.SYNTHETIC,
    ) -> ReconciliationReport:
        snap: InstrumentSnapshot = snapshot(as_of, *rows, exchange=exchange, tier=tier)
        report = reconcile_snapshot(self.session, snap)
        self.session.commit()
        return report

    def _id(self, isin: str) -> UUID:
        return self.session.scalars(
            select(InstrumentIsinModel.instrument_id).where(InstrumentIsinModel.isin == isin)
        ).one()

    def _listings(self, instrument_id: UUID) -> list[tuple[str, str, str, date, date | None]]:
        found = self.session.scalars(
            select(InstrumentListingModel)
            .where(InstrumentListingModel.instrument_id == instrument_id)
            .order_by(InstrumentListingModel.valid_from, InstrumentListingModel.series)
        )
        return [(x.symbol, x.series, x.status, x.valid_from, x.valid_to) for x in found]

    def _assert_counts(
        self, report: ReconciliationReport, created: int, updated: int, unchanged: int
    ) -> None:
        self.assertEqual(
            (report.created, report.updated, report.unchanged), (created, updated, unchanged)
        )

    def _reasons(self, report: ReconciliationReport) -> list[tuple[str, ConflictReason]]:
        return [(c.symbol, c.reason) for c in report.conflicts]

    def test_first_load_then_identical_rerun_is_idempotent(self) -> None:
        rows = (row("AAA", ISIN_A), row("BBB", ISIN_B), index_row("SYN 50"))
        self._assert_counts(self._run(DAY_1, *rows), 3, 0, 0)
        for as_of in (DAY_1, DAY_2):
            report = self._run(as_of, *rows)
            self._assert_counts(report, 0, 0, 3)
            self.assertEqual((report.conflicts, report.missing), ((), ()))
        for model, expected in (
            (InstrumentModel, 3),
            (InstrumentIsinModel, 2),
            (InstrumentNameModel, 3),
            (InstrumentListingModel, 3),
        ):
            self.assertEqual(self.session.scalar(select(func.count()).select_from(model)), expected)

    def test_symbol_and_name_change_keeps_id_and_history(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A, name="Synthetic Old Ltd"))
        original = self._id(ISIN_A)
        report = self._run(DAY_2, row("NEW", ISIN_A, name="Synthetic New Ltd"))
        self._assert_counts(report, 0, 1, 0)
        self.assertEqual(report.missing, ())
        self.assertEqual(self._id(ISIN_A), original)
        self.assertEqual(
            self._listings(original),
            [("AAA", "EQ", "ACTIVE", DAY_1, DAY_2), ("NEW", "EQ", "ACTIVE", DAY_2, None)],
        )
        names = self.session.scalars(
            select(InstrumentNameModel).order_by(InstrumentNameModel.valid_from)
        ).all()
        self.assertEqual(
            [(n.name, n.valid_to) for n in names],
            [("Synthetic Old Ltd", DAY_2), ("Synthetic New Ltd", None)],
        )

    def test_name_only_change_does_not_version_listing(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A, name="Synthetic Old Ltd"))
        self._run(DAY_2, row("AAA", ISIN_A, name="Synthetic New Ltd"))
        self.assertEqual(len(self._listings(self._id(ISIN_A))), 1)

    def test_delisting_then_symbol_reuse_creates_a_new_instrument(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A))
        self._run(DAY_2, row("AAA", ISIN_A, status=ListingStatus.DELISTED))
        report = self._run(DAY_3, row("AAA", ISIN_B))
        self._assert_counts(report, 1, 0, 0)
        self.assertNotEqual(self._id(ISIN_A), self._id(ISIN_B))
        self.assertEqual(
            self._listings(self._id(ISIN_A))[-1], ("AAA", "EQ", "DELISTED", DAY_2, None)
        )
        both = (row("AAA", ISIN_B), row("OLD", ISIN_A, status=ListingStatus.DELISTED))
        self.assertEqual(self._run(date(2026, 4, 5), *both).conflicts, ())

    def test_symbol_freed_by_a_rename_can_be_reused_later(self) -> None:
        # A different ISIN proves the new holder is another security, so nothing is guessed.
        self._run(DAY_1, row("AAA", ISIN_A))
        self._run(DAY_2, row("NEW", ISIN_A))
        report = self._run(DAY_3, row("NEW", ISIN_A), row("AAA", ISIN_B))
        self._assert_counts(report, 1, 0, 1)
        self.assertEqual(report.conflicts, ())
        self.assertNotEqual(self._id(ISIN_A), self._id(ISIN_B))
        self.assertEqual(self._listings(self._id(ISIN_A))[0][-2:], (DAY_1, DAY_2))

    def test_delisting_another_symbol_does_not_delist_the_current_one(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A))
        self._run(DAY_2, row("NEW", ISIN_A))
        for symbol in ("AAA", "UNKNOWN"):  # Its old symbol, and one it never had.
            report = self._run(DAY_3, row(symbol, ISIN_A, status=ListingStatus.DELISTED))
            self.assertEqual(
                self._reasons(report), [(symbol, ConflictReason.DELISTED_SYMBOL_MISMATCH)]
            )
        self.assertEqual(self._listings(self._id(ISIN_A))[-1], ("NEW", "EQ", "ACTIVE", DAY_2, None))
        gone = row("NEW", ISIN_A, status=ListingStatus.DELISTED)
        self._assert_counts(self._run(DAY_3, gone), 0, 1, 0)

    def test_delisted_row_cannot_add_a_listing_on_a_symbol_held_by_another(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A), exchange="BSE")
        self._run(DAY_1, row("AAA", ISIN_B))
        report = self._run(DAY_2, row("AAA", ISIN_A, status=ListingStatus.DELISTED))
        self.assertEqual(self._reasons(report), [("AAA", ConflictReason.DELISTED_SYMBOL_MISMATCH)])
        self.assertEqual(len(self._listings(self._id(ISIN_A))), 1)

    def test_symbol_chain_resolves_in_any_row_order(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A), row("BBB", ISIN_B))
        report = self._run(DAY_2, row("BBB", ISIN_A), row("CCC", ISIN_B))
        self._assert_counts(report, 0, 2, 0)
        self.assertEqual(report.conflicts, ())

    def test_symbol_swap_is_reported_and_leaves_data_unchanged(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A), row("BBB", ISIN_B))
        report = self._run(DAY_2, row("BBB", ISIN_A), row("AAA", ISIN_B))
        self.assertEqual(
            self._reasons(report),
            [("BBB", ConflictReason.SYMBOL_IN_USE), ("AAA", ConflictReason.SYMBOL_IN_USE)],
        )
        self.assertEqual(len(self._listings(self._id(ISIN_A))), 1)

    def test_new_isin_on_known_symbol_is_never_guessed(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A))
        report = self._run(DAY_2, row("AAA", ISIN_A2))
        self.assertEqual(self._reasons(report), [("AAA", ConflictReason.ISIN_CHANGED)])
        self.assertEqual(report.conflicts[0].instrument_id, self._id(ISIN_A))
        self.assertEqual(self.session.scalar(select(func.count()).select_from(InstrumentModel)), 1)

    def test_row_level_conflicts_do_not_block_other_rows(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A))
        report = self._run(
            DAY_2,
            row("AAA", ISIN_A, security_type=SecurityType.ETF),
            row("NOISIN", None),
            row("DUP", ISIN_C),
            row("DUP", ISIN_A2),
            row("BBB", ISIN_B),
        )
        self._assert_counts(report, 1, 0, 0)
        self.assertCountEqual(
            self._reasons(report),
            [
                ("AAA", ConflictReason.SECURITY_TYPE_CHANGED),
                ("NOISIN", ConflictReason.MISSING_ISIN),
                ("DUP", ConflictReason.DUPLICATE_ROW),
                ("DUP", ConflictReason.DUPLICATE_ROW),
            ],
        )

    def test_synthetic_and_real_data_never_mix(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A))
        report = self._run(DAY_2, row("NEW", ISIN_A), tier=FreshnessTier.EOD)
        self.assertEqual(self._reasons(report), [("NEW", ConflictReason.SYNTHETIC_MIX)])
        self.assertEqual(report.missing, ())
        self.assertEqual(len(self._listings(self._id(ISIN_A))), 1)

    def test_older_or_same_day_change_is_stale(self) -> None:
        self._run(DAY_2, row("AAA", ISIN_A))
        for as_of in (DAY_1, DAY_2):
            report = self._run(as_of, row("NEW", ISIN_A))
            self.assertEqual(self._reasons(report), [("NEW", ConflictReason.STALE_SNAPSHOT)])
        self.assertEqual(self._listings(self._id(ISIN_A)), [("AAA", "EQ", "ACTIVE", DAY_2, None)])

    def test_backdated_row_cannot_overlap_a_past_symbol_holder(self) -> None:
        # A held AAA over [DAY_1, DAY_3), so nobody else can have held it from DAY_2.
        self._run(DAY_1, row("AAA", ISIN_A), row("BBB", ISIN_B))
        self._run(DAY_3, row("AAA", ISIN_A, status=ListingStatus.DELISTED))
        report = self._run(DAY_2, row("AAA", ISIN_C))
        self.assertEqual(self._reasons(report), [("AAA", ConflictReason.STALE_SNAPSHOT)])
        report = self._run(DAY_2, row("AAA", ISIN_B))
        self.assertEqual(self._reasons(report), [("AAA", ConflictReason.STALE_SNAPSHOT)])
        self._assert_counts(self._run(DAY_3, row("AAA", ISIN_C)), 1, 0, 0)

    def test_same_day_symbol_reuse_applies_in_any_row_order(self) -> None:
        delisted = row("AAA", ISIN_A, status=ListingStatus.DELISTED)
        renamed = row("ZZZ", ISIN_A)
        newcomer = row("AAA", ISIN_C)
        for rows in (
            (delisted, newcomer),
            (newcomer, delisted),
            (renamed, newcomer),
            (newcomer, renamed),
        ):
            with self.subTest(rows=[(r.symbol, r.isin) for r in rows]):
                self.session = build_session_factory()()
                self.addCleanup(self.session.close)
                self._run(DAY_1, row("AAA", ISIN_A))
                report = self._run(DAY_2, *rows)
                self.assertEqual(report.conflicts, ())
                self._assert_counts(report, 1, 1, 0)
                self._assert_counts(self._run(DAY_3, *rows), 0, 0, 2)

    def test_first_load_with_delisted_and_new_holder_in_any_row_order(self) -> None:
        rows = (row("AAA", ISIN_C), row("AAA", ISIN_A, status=ListingStatus.DELISTED))
        for ordered in (rows, rows[::-1]):
            with self.subTest(first=ordered[0].isin):
                self.session = build_session_factory()()
                self.addCleanup(self.session.close)
                self._assert_counts(self._run(DAY_1, *ordered), 2, 0, 0)

    def test_index_listed_twice_is_a_duplicate_even_if_one_is_delisted(self) -> None:
        report = self._run(
            DAY_1, index_row("SYN 50"), index_row("SYN 50", status=ListingStatus.DELISTED)
        )
        self.assertEqual(self._reasons(report), [("SYN 50", ConflictReason.DUPLICATE_ROW)] * 2)

    def test_contradictory_rows_for_one_isin_are_not_applied(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A, name="Synthetic Old Ltd"))
        for other in (
            row("AAA", ISIN_A, name="Synthetic Two Ltd", series="BL"),
            row(
                "AAA", ISIN_A, name="Synthetic One Ltd", series="BL", security_type=SecurityType.ETF
            ),
        ):
            report = self._run(DAY_2, row("AAA", ISIN_A, name="Synthetic One Ltd"), other)
            self.assertEqual(self._reasons(report), [("AAA", ConflictReason.INCONSISTENT_ROWS)] * 2)
        names = self.session.scalars(select(InstrumentNameModel.name)).all()
        self.assertEqual(names, ["Synthetic Old Ltd"])

    def test_database_rejects_unknown_security_type(self) -> None:
        self.session.add(InstrumentModel(security_type="STOCK", is_synthetic=True))
        with self.assertRaises(IntegrityError):
            self.session.flush()
        self.session.rollback()

    def test_late_snapshot_cannot_override_a_newer_confirmation(self) -> None:
        # DAY_3 confirms AAA unchanged, so a DAY_2 file arriving late must not rename it.
        self._run(DAY_1, row("AAA", ISIN_A))
        self._run(DAY_3, row("AAA", ISIN_A))
        for exchange in ("NSE", "BSE"):  # Names are shared, so the rule spans exchanges.
            report = self._run(DAY_2, row("BBB", ISIN_A, name="Late Ltd"), exchange=exchange)
            self.assertEqual(self._reasons(report), [("BBB", ConflictReason.STALE_SNAPSHOT)])
            self.assertEqual(report.missing, ())
        self.assertEqual(self._listings(self._id(ISIN_A)), [("AAA", "EQ", "ACTIVE", DAY_1, None)])
        self.assertEqual(len(self.session.scalars(select(InstrumentNameModel)).all()), 1)

    def test_each_applied_snapshot_leaves_evidence(self) -> None:
        self._run(DAY_2, row("AAA", ISIN_A), row("BBB", ISIN_B))
        self._run(DAY_3, row("NEW", ISIN_A), row("NOISIN", None))
        self._run(DAY_1, row("AAA", ISIN_A))
        runs = self.session.scalars(
            select(InstrumentSnapshotModel).order_by(InstrumentSnapshotModel.as_of)
        ).all()
        self.assertEqual(
            [(r.as_of, r.created, r.updated, r.unchanged, r.conflicts, r.missing) for r in runs],
            [(DAY_2, 2, 0, 0, 0, 0), (DAY_3, 0, 1, 0, 1, 1)],
        )
        self.assertEqual((runs[0].exchange, runs[0].source_id), ("NSE", "synthetic_dev_fixture"))

    def test_fully_rejected_snapshot_does_not_make_later_ones_stale(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A))
        rejected = self._run(DAY_3, row("DUP", ISIN_B), row("DUP", ISIN_C))
        self.assertEqual(len(rejected.conflicts), 2)
        self._assert_counts(self._run(DAY_2, row("NEW", ISIN_A)), 0, 1, 0)

    def test_replay_adds_no_evidence_but_a_same_day_correction_does(self) -> None:
        def runs() -> int | None:
            return self.session.scalar(select(func.count()).select_from(InstrumentSnapshotModel))

        rows = (row("AAA", ISIN_A), row("NOISIN", None))
        self._run(DAY_1, *rows)
        self._run(DAY_1, *rows)
        self.assertEqual(runs(), 1)
        self._run(DAY_1, *rows, row("BBB", ISIN_B))  # Adds an instrument.
        self.assertEqual(runs(), 2)
        self._run(DAY_1, row("AAA", ISIN_A))  # BBB is now missing.
        self.assertEqual(runs(), 3)
        self._run(DAY_1, row("AAA", ISIN_A), row("OTHER", None))  # Same counts as the first.
        self.assertEqual(runs(), 4)
        self._run(DAY_1, row("OTHER", None), row("AAA", ISIN_A))  # Only the order differs.
        self.assertEqual(runs(), 4)
        self._run(DAY_2, *rows, row("BBB", ISIN_B))  # A new day is new evidence.
        self.assertEqual(runs(), 5)

    def test_snapshot_dated_after_its_ingestion_is_rejected(self) -> None:
        # A wrong future date would make every later snapshot look stale.
        good = snapshot(DAY_1, row("AAA", ISIN_A))
        with self.assertRaises(ValidationError):
            InstrumentSnapshot(
                exchange="NSE", as_of=DAY_2, provenance=good.provenance, rows=good.rows
            )

    def test_absence_is_reported_and_not_treated_as_delisting(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A), row("BBB", ISIN_B))
        self._run(DAY_1, row("AAA", ISIN_A), exchange="BSE")
        report = self._run(DAY_2, row("AAA", ISIN_A))
        self.assertEqual([(m.exchange, m.symbol) for m in report.missing], [("NSE", "BBB")])
        self.assertEqual(self._listings(self._id(ISIN_B)), [("BBB", "EQ", "ACTIVE", DAY_1, None)])

    def test_one_isin_on_two_exchanges_and_series_is_one_instrument(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A), row("AAA", ISIN_A, series="BL"))
        self._run(DAY_1, row("500001", ISIN_A, series="A"), exchange="BSE")
        self.assertEqual(self.session.scalar(select(func.count()).select_from(InstrumentModel)), 1)
        self.assertEqual(len(self._listings(self._id(ISIN_A))), 3)

    def test_index_with_an_isin_is_reported_and_not_stored(self) -> None:
        # Indices are identified by symbol, so an ISIN here means the source row is wrong.
        report = self._run(
            DAY_1,
            row("SYN 50", ISIN_A, series="", security_type=SecurityType.INDEX),
            row("BBB", ISIN_B),
        )
        self.assertEqual(self._reasons(report), [("SYN 50", ConflictReason.UNEXPECTED_ISIN)])
        self._assert_counts(report, 1, 0, 0)
        self.assertEqual(self.session.scalars(select(InstrumentIsinModel.isin)).all(), [ISIN_B])

    def test_discontinued_index_stays_idempotent(self) -> None:
        self._run(DAY_1, index_row("SYN 50"))
        gone = index_row("SYN 50", status=ListingStatus.DELISTED)
        self._assert_counts(self._run(DAY_2, gone), 0, 1, 0)
        self._assert_counts(self._run(DAY_3, gone), 0, 0, 1)

    def test_index_symbol_seen_again_after_delisting_is_never_guessed(self) -> None:
        self._run(DAY_1, index_row("SYN 50"))
        self._run(DAY_2, index_row("SYN 50", status=ListingStatus.DELISTED))
        original = self.session.scalars(select(InstrumentModel.instrument_id)).one()
        report = self._run(DAY_3, index_row("SYN 50"))
        self.assertEqual(self._reasons(report), [("SYN 50", ConflictReason.SYMBOL_REUSED)])
        self.assertEqual(report.conflicts[0].instrument_id, original)
        self.assertEqual(self._listings(original)[-1], ("SYN 50", "", "DELISTED", DAY_2, None))

    def test_delisted_index_symbol_can_pass_to_a_security_in_any_row_order(self) -> None:
        gone = index_row("SYN", status=ListingStatus.DELISTED)
        newcomer = row("SYN", ISIN_A, series="")
        for seen_before in (True, False):
            for rows in ((gone, newcomer), (newcomer, gone)):
                with self.subTest(seen_before=seen_before, first=rows[0].security_type):
                    self.session = build_session_factory()()
                    self.addCleanup(self.session.close)
                    if seen_before:
                        self._run(DAY_1, index_row("SYN"))
                    report = self._run(DAY_2, *rows)
                    self.assertEqual(report.conflicts, ())
                    self.assertEqual(report.created + report.updated, 2)
                    self._assert_counts(self._run(DAY_3, *rows), 0, 0, 2)

    def test_index_cannot_take_a_symbol_held_by_a_security(self) -> None:
        self._run(DAY_1, row("SYN", ISIN_A, series=""))
        for status in (ListingStatus.ACTIVE, ListingStatus.DELISTED):
            report = self._run(DAY_2, index_row("SYN", status=status))
            self.assertEqual(self._reasons(report), [("SYN", ConflictReason.SYMBOL_IN_USE)])

    def test_provenance_is_stored_with_each_version(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A))
        listing = self.session.scalars(select(InstrumentListingModel)).one()
        self.assertEqual(listing.source_id, "synthetic_dev_fixture")
        self.assertEqual(listing.source_timestamp_utc.hour, 12)
        self.assertEqual(listing.ingested_at_utc.hour, 13)

    def test_database_rejects_two_open_holders_of_one_symbol(self) -> None:
        self._run(DAY_1, row("AAA", ISIN_A), row("BBB", ISIN_B))
        listing = self.session.scalars(
            select(InstrumentListingModel).where(InstrumentListingModel.symbol == "BBB")
        ).one()
        listing.symbol = "AAA"
        with self.assertRaises(IntegrityError):
            self.session.flush()
        self.session.rollback()


if __name__ == "__main__":
    unittest.main()
