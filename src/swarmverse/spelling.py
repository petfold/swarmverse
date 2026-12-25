"""Ranges as people write them (docs/DESIGN.md, section 7.9).

The store keeps one exact spelling of a range, in which 3.5m is 7/2m and a
range from nought starts with the two dots. People read `3m..3.5m` more
easily, so the text views show that."""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction

from .place import Position

_NUMBER = r"-?\d+(?:/\d+)?"
_SPAN = re.compile(rf"({_NUMBER})?([a-z]*)\.\.({_NUMBER})([a-z]+)")


def plain(span: str) -> str:
    """A range as people write it. Where a fraction is an exact decimal it
    is shown as one; a third of a metre stays 1/3m. What is no range of
    lengths, such as a rectangle on the Earth, is shown as it is."""
    match = _SPAN.fullmatch(span)
    if match is None:
        return span
    low, low_unit, high, unit = match.groups()
    return f"{_decimal(low or '0')}{low_unit or unit}..{_decimal(high)}{unit}"


def spot(position: Position | None) -> str:
    """A position as a phrase, such as " at east 1m..2m, north 0m..1m"; the
    empty string where there is none."""
    if not position:
        return ""
    return " at " + ", ".join(f"{axis} {plain(span)}" for axis, span in position)


def metres(span: str) -> tuple[Fraction, Fraction] | None:
    """The two ends of a range of lengths in metres, or None if `span` is
    not spelt in metres."""
    match = _SPAN.fullmatch(span)
    if match is None:
        return None
    low, low_unit, high, unit = match.groups()
    if unit != "m" or (low_unit or unit) != "m":
        return None
    return Fraction(low or "0"), Fraction(high)


def _decimal(number: str) -> str:
    value = Fraction(number)
    rest = value.denominator
    for prime in (2, 5):
        while rest % prime == 0:
            rest //= prime
    if rest != 1 or value.denominator > 10**12:
        return number
    text = format(Decimal(value.numerator) / Decimal(value.denominator), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text
