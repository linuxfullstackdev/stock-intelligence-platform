"""ISIN format and check-digit validation (ISO 6166)."""

import re

_ISIN_PATTERN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


def is_valid_isin(value: str) -> bool:
    """Check the ISIN layout and its Luhn check digit (letters expand to A=10 ... Z=35)."""
    if not _ISIN_PATTERN.match(value):
        return False
    digits = "".join(str(int(char, 36)) for char in value)
    total = 0
    for position, char in enumerate(reversed(digits)):
        number = int(char) * (2 if position % 2 else 1)
        total += number // 10 + number % 10
    return total % 10 == 0


def normalize_isin(value: str) -> str:
    """Trim and upper-case an ISIN, raising ValueError when it is not valid."""
    cleaned = value.strip().upper()
    if not is_valid_isin(cleaned):
        raise ValueError("Invalid ISIN format or check digit.")
    return cleaned
