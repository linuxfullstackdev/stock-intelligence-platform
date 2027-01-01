"""Formula tests for splits and bonuses (SIP-24 / C4). All numbers are invented.

Expected values come from the working in docs/tasks/corporate-actions.md, not from the code.
"""

import json
import unittest
from datetime import date
from decimal import Decimal as D
from fractions import Fraction as F

from sip_platform.core.exceptions import ValidationError
from sip_platform.domains.market_data.adapters.upstox_corporate_actions import _read
from sip_platform.domains.market_data.adjustments import (
    CheckState,
    DayPrices,
    adjust_price,
    adjust_volume,
    bonus_factor,
    check_by_gap,
    check_by_rewrite,
    factor_for_day,
    find_jumps,
    is_rewritten,
    parse_ratio,
    split_factor,
)
from sip_platform.domains.market_data.contracts import CorporateActionKind
from sip_platform.domains.market_data.errors import ProviderError

MARCH, JUNE = date(2026, 3, 11), date(2026, 6, 10)


class TestFormulas(unittest.TestCase):
    def test_split_10_to_2(self) -> None:
        factor = split_factor(D(2), D(10))  # 2 / 10 = 1/5
        self.assertEqual(factor, F(1, 5))
        self.assertEqual(adjust_price(D(500), factor), D(100))  # 500 x 1 / 5
        self.assertEqual(adjust_volume(1000, factor), 5000)  # 1,000 x 5

    def test_bonus_2_for_1(self) -> None:
        factor = bonus_factor(D(2), D(1))  # 1 / (2 + 1)
        self.assertEqual(factor, F(1, 3))
        self.assertEqual(adjust_price(D(300), factor), D(100))  # Exact: 300 / 3
        self.assertEqual(adjust_volume(100, factor), 300)

    def test_bonus_2_for_5_and_volume_rounding(self) -> None:
        factor = bonus_factor(D(2), D(5))  # 5 / (2 + 5)
        self.assertEqual(factor, F(5, 7))
        self.assertEqual(adjust_price(D(140), factor), D(100))  # 140 x 5 / 7
        self.assertEqual(adjust_volume(500, factor), 700)  # 500 x 7 / 5
        self.assertEqual(adjust_volume(3, factor), 4)  # 4.2
        self.assertEqual(adjust_volume(4, factor), 6)  # 5.6
        self.assertEqual(adjust_volume(0, factor), 0)
        self.assertEqual(adjust_volume(5, F(2, 1)), 3)  # 2.5 goes up.

    def test_events_on_one_day_and_on_two_days(self) -> None:
        both = split_factor(D(2), D(10)) * bonus_factor(D(2), D(1))
        self.assertEqual(both, F(1, 15))  # 1/5 x 1/3
        self.assertEqual(adjust_price(D(1500), both), D(100))
        events = {MARCH: F(1, 2), JUNE: F(1, 5)}
        february, april = date(2026, 2, 2), date(2026, 4, 1)
        self.assertEqual(adjust_price(D(1000), factor_for_day(events, february)), D(100))
        self.assertEqual(adjust_price(D(500), factor_for_day(events, april)), D(100))

    def test_a_bar_on_the_ex_date_is_not_changed_and_the_day_before_is(self) -> None:
        self.assertEqual(factor_for_day({MARCH: F(1, 2)}, MARCH), 1)
        self.assertEqual(factor_for_day({MARCH: F(1, 2)}, date(2026, 3, 10)), F(1, 2))

    def test_consolidation(self) -> None:
        factor = split_factor(D(10), D(1))
        self.assertEqual(adjust_price(D(5), factor), D(50))
        self.assertEqual(adjust_volume(1000, factor), 100)

    def test_no_event_returns_the_stored_value(self) -> None:
        self.assertEqual(str(adjust_price(D("100.10"), F(1))), "100.10")

    def test_ratios_need_two_numbers_above_zero(self) -> None:
        for top, bottom in ((D(0), D(1)), (D(1), D(0)), (D(-1), D(1)), (D("NaN"), D(1))):
            for formula in (split_factor, bonus_factor):
                with self.subTest(top=top, bottom=bottom), self.assertRaises(ValidationError):
                    formula(top, bottom)


class TestWhetherTheProviderAdjusted(unittest.TestCase):
    def test_by_gap(self) -> None:
        third = F(1, 3)
        for close, opened, factor, expected in (
            (D(300), D(104), third, CheckState.NOT_ADJUSTED),  # r 0.3467, u 1.040, a 2.885
            (D(100), D(104), third, CheckState.ADJUSTED),  # a 1.040, u 3.120
            (D(100), D(95), F(10, 11), CheckState.UNCLEAR),  # 1.0526 / 1.0450 = 1.007
            (D(100), D(120), third, CheckState.ADJUSTED),  # a is exactly 1.20.
            (D(100), D("120.01"), third, CheckState.UNCLEAR),
            (D(100), D(100), F(10, 11), CheckState.ADJUSTED),  # u is exactly 1.10 times a.
            (D(100), D("99.99"), F(10, 11), CheckState.UNCLEAR),
            (D(200), D(100), F(95, 100), CheckState.UNCLEAR),  # Exactly 5% from 1.
            (None, D(100), third, CheckState.NO_BARS),
            (D(100), None, third, CheckState.NO_BARS),
            (D(0), D(100), third, CheckState.UNCLEAR),
            (D(100), D(-1), third, CheckState.UNCLEAR),
        ):
            with self.subTest(close=close, opened=opened, factor=factor):
                self.assertIs(check_by_gap(close, opened, factor), expected)

    def test_by_rewrite(self) -> None:
        half = F(1, 2)
        for name, pairs, factor, expected in (
            ("halved", [(D(200), D(100))] * 3, half, CheckState.ADJUSTED),
            ("unchanged", [(D(200), D(200))] * 3, half, CheckState.NOT_ADJUSTED),
            ("2% above half", [(D(200), D(102))] * 3, half, CheckState.ADJUSTED),
            ("more than 2% above", [(D(200), D("102.1"))] * 3, half, None),
            ("two days only", [(D(200), D(100))] * 2, half, None),
            ("a zero", [(D(200), D(100))] * 3 + [(D(200), D(0))], half, CheckState.UNCLEAR),
            ("bonus 1:24", [(D(200), D(192))] * 3, F(24, 25), CheckState.UNCLEAR),
            # One odd day does not decide: the middle value does.
            (
                "odd day",
                [(D(200), D(100)), (D(200), D(200)), (D(200), D(100))],
                half,
                CheckState.ADJUSTED,
            ),
        ):
            with self.subTest(name):
                self.assertIs(check_by_rewrite(pairs, factor), expected)

    def test_jumps(self) -> None:
        def jumps(close: str, opened: str) -> int:
            days = [
                DayPrices(date(2026, 3, 9), D(1), D(close)),
                DayPrices(date(2026, 3, 30), D(opened), D(1)),  # A long halt changes nothing.
            ]
            return len(find_jumps(days))

        self.assertEqual([jumps("100", "80"), jumps("100", "125")], [0, 0])  # Exactly allowed.
        self.assertEqual([jumps("100", "79.99"), jumps("100", "125.01")], [1, 1])
        self.assertEqual(find_jumps([]), ())

    def test_rewritten_history(self) -> None:
        def changes(*new: str) -> dict[date, tuple[D, D]]:
            return {date(2026, 3, 2 + n): (D(200), D(value)) for n, value in enumerate(new)}

        self.assertTrue(is_rewritten(changes("100", "100.5", "100"), {}))
        self.assertFalse(is_rewritten(changes("100", "100"), {}))  # Two days are not enough.
        self.assertFalse(is_rewritten(changes("100", "150", "180"), {}))  # No common ratio.
        self.assertFalse(is_rewritten(changes("197", "197", "197"), {}))  # Small corrections.
        # One day is enough when it changed by the factor of a known later event.
        self.assertTrue(is_rewritten(changes("100"), {MARCH: F(1, 2)}))
        self.assertFalse(is_rewritten(changes("100"), {MARCH: F(1, 5)}))
        self.assertFalse(is_rewritten(changes("100"), {date(2026, 3, 1): F(1, 2)}))


def event(name: str, ratio: object, **details: str) -> dict[str, object]:
    return {
        "name": name,
        "expiry_date": "11 Mar 2026",
        "amount": 0.0,
        "ratio": ratio,
        "event_details": [
            {"name": key.replace("_", " "), "value": value} for key, value in details.items()
        ],
    }


def answer(*events: object) -> str:
    return json.dumps({"status": "success", "data": list(events)})


class TestProviderRecords(unittest.TestCase):
    def test_usable_ratios(self) -> None:
        for item, expected in (
            (event("Split", "2:10", Old_face_value="10.0", New_face_value="2.0"), F(1, 5)),
            (event("Bonus", "2:1", Ratio="2:1"), F(1, 3)),
            (event("Bonus", "2:5"), F(5, 7)),
        ):
            with self.subTest(item=item):
                (found,) = _read(answer(item))
                self.assertEqual((found.factor, found.ex_date), (expected, MARCH))

    def test_unusable_ratios_are_kept_without_a_factor(self) -> None:
        for item in (
            event("Split", None),
            event("Split", "1/5"),
            event("Split", "0:5"),
            event("Bonus", "-1:5"),
            event("Bonus", "1:1", Ratio="2:1"),
            event("Split", "2:10", Old_face_value="5.0", New_face_value="2.0"),
            event("Split", "2:10", New_face_value="2.0"),
            event("Split", "10:1"),  # A consolidation: the owner records the first one.
        ):
            with self.subTest(item=item):
                (found,) = _read(answer(item))
                self.assertIsNone(found.factor)

    def test_other_events_never_get_a_factor(self) -> None:
        dividend = {**event("Dividend", None), "amount": 5.5}
        rights, unknown = event("Rights Issue", "1:1"), event("Merger", "1:1")
        found = _read(answer(dividend, rights, unknown, dividend))  # An exact repeat counts once.
        self.assertEqual(
            [(item.kind, item.factor, item.amount) for item in found],
            [
                (CorporateActionKind.DIVIDEND, None, D("5.5")),
                (CorporateActionKind.RIGHTS, None, None),
                (CorporateActionKind.OTHER, None, None),
            ],
        )

    def test_an_unusable_answer_is_refused_as_a_whole(self) -> None:
        for body in (
            "not json",
            "[]",
            '{"status": "error", "data": []}',
            '{"status": "success", "data": null}',
            answer("text"),
            answer({"name": None}),
            answer({**event("Split", "1:5"), "expiry_date": None}),
            answer(event("Split", "1:5"), {**event("Bonus", "1:1"), "expiry_date": "2026-03-11"}),
        ):
            with self.subTest(body=body[:50]), self.assertRaises(ProviderError):
                _read(body)
        self.assertEqual(_read(answer()), ())

    def test_ratio_text(self) -> None:
        self.assertEqual(parse_ratio(" 2:1 "), (D(2), D(1)))
        for value in ("", "2", "2:", "2:1:1", "1e3:1", "٢:1:", None, 2):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                parse_ratio(value)


if __name__ == "__main__":
    unittest.main()
