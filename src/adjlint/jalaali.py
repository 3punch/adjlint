"""Jalaali (Persian) calendar conversion, standard library only.

The algorithm is Kazimierz M. Borkowski's *The Persian calendar for 3000 years*
(Experimental Astronomy, 1996),
https://www.astro.uni.torun.pl/~kb/Papers/EMP/PersianC-EMP.htm, transcribed from
``jalaali-js`` 2.0.1 (MIT, https://github.com/jalaali/jalaali-js) rather than
rewritten from memory: the whole value of this module is that its leap table is
not somebody's recollection.

Two transcription traps decide leap years, so they are named here.

**``div`` truncates toward zero, and ``mod`` follows it.** The original
``div(a, b)`` is ``~~(a / b)`` and ``mod(a, b)`` is ``a - ~~(a / b) * b``, which
is C semantics: ``mod(-1, 4)`` is ``-1``, not Python's ``3``. The upstream
docstring for ``mod`` claims it "always returns a non-negative result when b is
positive (matches Python's % semantics, not JavaScript's)" -- that comment is
wrong about its own function, and ``leapFromCycle`` then compensates for the
real behaviour with ``if (leap === -1) leap = 4``. A port that reads the
docstring and reaches for Python's ``//`` and ``%`` shifts leap years. ``_div``
and ``_mod`` below keep the truncated pair.

Supported range is Jalaali ``-61 .. 3177`` inclusive, roughly Gregorian
560..3798; outside it the functions raise rather than returning something
plausible.

Why the flag is opt-in and never auto-detected
----------------------------------------------
``io._DATE_PATTERNS`` already accepts ``%Y/%m/%d``, so an unconverted Jalaali
``1403/01/01`` parses happily today as 1 January 1403 Gregorian and flows through
the pipeline without a complaint. A feed cannot be probed for its era either:
``1390/05/11`` is a legal date in both calendars. Guessing would move every
session by about 621 years and still report success, which is strictly worse than
the parse error it replaces.

Relationship to ``Intl``
------------------------
This table and the Persian leap rule used by ECMA-402
``Intl.DateTimeFormat("...-u-ca-persian")`` (ICU) were compared day by day over
1800-01-01..2300-12-31: they agree everywhere except from **2124-03-20** onward,
where ICU puts Farvardin 1 of 1503 one day earlier. Note that this is earlier
than the "1800 .. 2256" window upstream documents in two places. Every vector in
``tests/test_jalaali.py`` sits inside the measured agreement window, so the
pinned table cannot drift with the choice of algorithm, and the boundary itself
is asserted separately.
"""

from __future__ import annotations

from datetime import date as _date
from typing import NamedTuple

__all__ = [
    "MAX_JALAALI_YEAR",
    "MIN_JALAALI_YEAR",
    "InvalidJalaaliDate",
    "JalaaliDate",
    "JalaaliRangeError",
    "from_jalaali",
    "is_jalaali_leap_year",
    "is_valid_jalaali_date",
    "jalaali_month_length",
    "to_jalaali",
]

#: Jalaali years that open a new leap cycle, per Borkowski's table.
_BREAKS = (
    -61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181,
    1210, 1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178,
)

#: Supported Jalaali years, inclusive at both ends.
MIN_JALAALI_YEAR = _BREAKS[0]
MAX_JALAALI_YEAR = _BREAKS[-1] - 1


class JalaaliRangeError(ValueError):
    """A year or Julian day outside the supported Jalaali range."""


class InvalidJalaaliDate(ValueError):
    """A Jalaali month or day that does not exist, e.g. Esfand 30 of a common year."""


def _div(a: int, b: int) -> int:
    """Integer division truncating toward zero, matching the original ``~~(a / b)``.

    Not ``a // b``: floor division differs on the negative operands the algorithm
    actually uses, and the difference lands on leap years.
    """
    quotient = abs(a) // abs(b)
    return quotient if (a < 0) == (b < 0) else -quotient


def _mod(a: int, b: int) -> int:
    """Remainder whose sign follows the dividend, i.e. ``a - _div(a, b) * b``.

    ``_div`` and ``_mod`` have to move together; see the module docstring on the
    upstream comment that gets this wrong.
    """
    return a - _div(a, b) * b


def _g2d(gy: int, gm: int, gd: int) -> int:
    """Gregorian date to Julian Day number."""
    day = (
        _div((gy + _div(gm - 8, 6) + 100100) * 1461, 4)
        + _div(153 * _mod(gm + 9, 12) + 2, 5)
        + gd
        - 34840408
    )
    return day - _div(_div(gy + 100100 + _div(gm - 8, 6), 100) * 3, 4) + 752


def _d2g(jdn: int) -> tuple[int, int, int]:
    """Julian Day number to ``(gregorian_year, month, day)``."""
    j = 4 * jdn + 139361631
    j = j + _div(_div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908
    i = _div(_mod(j, 1461), 4) * 5 + 308
    gd = _div(_mod(i, 153), 5) + 1
    gm = _mod(_div(i, 153), 12) + 1
    gy = _div(j, 1461) - 100100 + _div(8 - gm, 6)
    return gy, gm, gd


def _check_year(jy: int) -> None:
    if isinstance(jy, bool) or not isinstance(jy, int):
        raise JalaaliRangeError(f"a Jalaali year must be an int, got {jy!r}")
    if jy < MIN_JALAALI_YEAR or jy > MAX_JALAALI_YEAR:
        raise JalaaliRangeError(
            f"Jalaali year {jy} is outside the supported range "
            f"{MIN_JALAALI_YEAR}..{MAX_JALAALI_YEAR}"
        )


def _jal_cycle(jy: int) -> tuple[int, int]:
    """Return ``(jump, n)``: the length of jy's leap cycle and jy's offset in it."""
    jp = _BREAKS[0]
    jump = 0
    for limit in _BREAKS[1:]:
        jump = limit - jp
        if jy < limit:
            break
        jp = limit
    return jump, jy - jp


def _leap_from_cycle(jump: int, n: int) -> int:
    """Years since the last leap year, ``0..4``; ``0`` means jy itself is leap."""
    adjusted = n
    if jump - n < 6:
        adjusted = n - jump + _div(jump + 4, 33) * 33
    leap = _mod(_mod(adjusted + 1, 33) - 1, 4)
    return 4 if leap == -1 else leap


def _jal_core(jy: int) -> tuple[int, int, int, int]:
    """Return ``(gregorian_year, march_day, jump, n)`` for the start of jy."""
    _check_year(jy)
    gy = jy + 621
    leap_j = -14
    jp = _BREAKS[0]
    jump = 0
    for limit in _BREAKS[1:]:
        jump = limit - jp
        if jy < limit:
            break
        leap_j += _div(jump, 33) * 8 + _div(_mod(jump, 33), 4)
        jp = limit
    n = jy - jp
    leap_j += _div(n, 33) * 8 + _div(_mod(n, 33) + 3, 4)
    if _mod(jump, 33) == 4 and jump - n == 4:
        leap_j += 1
    leap_g = _div(gy, 4) - _div((_div(gy, 100) + 1) * 3, 4) - 150
    return gy, 20 + leap_j - leap_g, jump, n


def _j2d(jy: int, jm: int, jd: int) -> int:
    gy, march, _jump, _n = _jal_core(jy)
    return _g2d(gy, 3, march) + (jm - 1) * 31 - _div(jm, 7) * (jm - 7) + jd - 1


def _d2j(jdn: int) -> JalaaliDate:
    if jdn < _FIRST_JDN or jdn > _LAST_JDN:
        raise JalaaliRangeError(
            f"Julian day {jdn} is outside the supported Jalaali range "
            f"{MIN_JALAALI_YEAR}..{MAX_JALAALI_YEAR}"
        )
    gy = _d2g(jdn)[0]
    # Near the top of the range the Gregorian year runs a year ahead of the
    # Jalaali one, so gy - 621 can land on MAX + 1; the day arithmetic below
    # still resolves correctly once jy is clamped.
    jy = min(gy - 621, MAX_JALAALI_YEAR)
    _gy, march, jump, n = _jal_core(jy)
    leap = _leap_from_cycle(jump, n)
    k = jdn - _g2d(_gy, 3, march)
    if k >= 0:
        if k <= 185:
            # The first six months are 31 days each.
            return JalaaliDate(jy, 1 + _div(k, 31), _mod(k, 31) + 1)
        k -= 186
    else:
        # The day belongs to the previous Jalaali year.
        jy -= 1
        k += 179
        if leap == 1:
            k += 1
    return JalaaliDate(jy, 7 + _div(k, 30), _mod(k, 30) + 1)


class JalaaliDate(NamedTuple):
    """A date in the Jalaali calendar, usable anywhere a 3-tuple is."""

    year: int
    month: int
    day: int


def is_jalaali_leap_year(jy: int) -> bool:
    """Whether the Jalaali year jy has 30 Esfand."""
    _check_year(jy)
    return _leap_from_cycle(*_jal_cycle(jy)) == 0


def jalaali_month_length(jy: int, jm: int) -> int:
    """Days in month ``jm`` of Jalaali year ``jy``."""
    if jm < 1 or jm > 12:
        raise InvalidJalaaliDate(f"Jalaali month must be 1..12, got {jm!r}")
    if jm <= 6:
        return 31
    if jm <= 11:
        return 30
    return 30 if is_jalaali_leap_year(jy) else 29


def is_valid_jalaali_date(jy: int, jm: int, jd: int) -> bool:
    """Whether the triple is a real Jalaali date, without raising."""
    try:
        _check_year(jy)
        return 1 <= jm <= 12 and 1 <= jd <= jalaali_month_length(jy, jm)
    except ValueError:
        return False


def to_jalaali(gy: int, gm: int, gd: int) -> JalaaliDate:
    """Convert a Gregorian calendar date to its Jalaali equivalent."""
    return _d2j(_g2d(gy, gm, gd))


def from_jalaali(jy: int, jm: int, jd: int) -> _date:
    """Convert a Jalaali date to a real :class:`datetime.date`."""
    length = jalaali_month_length(jy, jm)
    if not 1 <= jd <= length:
        raise InvalidJalaaliDate(
            f"Jalaali {jy}-{jm}-{jd} is not a date: month {jm} of {jy} has {length} days"
        )
    gy, gm, gd = _d2g(_j2d(jy, jm, jd))
    try:
        return _date(gy, gm, gd)
    except ValueError:
        raise JalaaliRangeError(f"Jalaali {jy}-{jm}-{jd} falls outside the Gregorian range") from None


#: Julian Day span of the supported Jalaali range; ``_d2j`` bounds itself with these.
_FIRST_JDN = _j2d(MIN_JALAALI_YEAR, 1, 1)
_LAST_JDN = _j2d(MAX_JALAALI_YEAR, 12, jalaali_month_length(MAX_JALAALI_YEAR, 12))
