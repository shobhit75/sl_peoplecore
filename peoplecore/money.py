"""Exact INR arithmetic. Amounts are integer paise; floats are never used."""

from __future__ import annotations

import re

from .errors import ValidationError

_INR_RE = re.compile(r"^(0|[1-9]\d*)(\.\d{1,2})?$")


def parse_inr(value: str) -> int:
    """Parse a non-negative INR decimal string such as ``"184265.50"`` into paise."""
    if not isinstance(value, str) or not _INR_RE.fullmatch(value):
        raise ValidationError("Expected a non-negative INR decimal string with at most 2 decimals")
    rupees, _, fraction = value.partition(".")
    return int(rupees) * 100 + int((fraction + "00")[:2])


def _group_indian(n: int) -> str:
    digits = str(n)
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    parts: list[str] = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


def format_inr(paise: int, *, symbol: bool = True, decimals: bool = True) -> str:
    """Format paise using Indian digit grouping, e.g. ``₹1,84,26,500.00``."""
    _check_paise(paise)
    rupees, fraction = divmod(paise, 100)
    text = _group_indian(rupees)
    if decimals:
        text += f".{fraction:02d}"
    return ("₹" if symbol else "") + text


def _check_paise(amount: object) -> None:
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise ValidationError("Money must be a non-negative integer number of paise")


def add_money(*amounts: int) -> int:
    total = 0
    for amount in amounts:
        _check_paise(amount)
        total += amount
    return total


def percent_of(paise: int, basis_points: int) -> int:
    """``basis_points`` of ``paise`` (100 bp = 1%), rounded half-up to the nearest paisa."""
    _check_paise(paise)
    _check_paise(basis_points)
    return (paise * basis_points + 5000) // 10000
