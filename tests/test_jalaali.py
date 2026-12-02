"""Jalaali conversion: published vectors, range guards and the port's traps.

The vector table is the one posted on issue #5, cross-checked there against two
independent implementations -- ICU 78.2 (Unicode 17.0) and jalaali-js 2.0.1,
which agree on every date below. Keeping them as data rather than as hand-written
assertions means a wrong leap table fails on many rows at once and says which.
"""

from datetime import date

import pytest

from adjlint.cli import main
from adjlint.io import DataError, parse_date
from adjlint.jalaali import (
    MAX_JALAALI_YEAR,
    MIN_JALAALI_YEAR,
    InvalidJalaaliDate,
    JalaaliRangeError,
    from_jalaali,
    is_jalaali_leap_year,
    is_valid_jalaali_date,
    jalaali_month_length,
    to_jalaali,
)

# (gregorian, jalaali) pairs. Every row is exercised in both directions, so a
# single table pins to_jalaali and from_jalaali against the same evidence.
VECTORS = [
    # Farvardin 1 for a run of years: 20 March and 21 March both occur in the
    # modern range, so the Nowruz boundary is tested in each state.
    ((2011, 3, 21), (1390, 1, 1)),
    ((2012, 3, 20), (1391, 1, 1)),
    ((2013, 3, 21), (1392, 1, 1)),
    ((2014, 3, 21), (1393, 1, 1)),
    ((2015, 3, 21), (1394, 1, 1)),
    ((2016, 3, 20), (1395, 1, 1)),
    ((2017, 3, 21), (1396, 1, 1)),
    ((2018, 3, 21), (1397, 1, 1)),
    ((2019, 3, 21), (1398, 1, 1)),
    ((2020, 3, 20), (1399, 1, 1)),
    ((2021, 3, 21), (1400, 1, 1)),
    ((2022, 3, 21), (1401, 1, 1)),
    ((2023, 3, 21), (1402, 1, 1)),
    ((2024, 3, 20), (1403, 1, 1)),
    ((2025, 3, 21), (1404, 1, 1)),
    ((2026, 3, 21), (1405, 1, 1)),
    ((2027, 3, 21), (1406, 1, 1)),
    ((2028, 3, 20), (1407, 1, 1)),
    ((2029, 3, 20), (1408, 1, 1)),
    ((2030, 3, 21), (1409, 1, 1)),
    ((2031, 3, 21), (1410, 1, 1)),
    # Last day of the year: Esfand 30 only in a leap year, so these pin the
    # leap rule from the other side of the boundary.
    ((2021, 3, 20), (1399, 12, 30)),
    ((2022, 3, 20), (1400, 12, 29)),
    ((2023, 3, 20), (1401, 12, 29)),
    ((2024, 3, 19), (1402, 12, 29)),
    ((2025, 3, 20), (1403, 12, 30)),
    ((2026, 3, 20), (1404, 12, 29)),
    ((2027, 3, 20), (1405, 12, 29)),
    ((2028, 3, 19), (1406, 12, 29)),
    ((2029, 3, 19), (1407, 12, 29)),
    ((2030, 3, 20), (1408, 12, 30)),
    # Interior dates, including the sample the issue names as a TSE export form.
    ((2011, 8, 2), (1390, 5, 11)),
    ((2016, 4, 11), (1395, 1, 23)),
]


@pytest.mark.parametrize("gregorian,jalaali", VECTORS)
def test_a_gregorian_day_maps_to_its_published_jalaali_day(gregorian, jalaali):
    assert to_jalaali(*gregorian) == jalaali


@pytest.mark.parametrize("gregorian,jalaali", VECTORS)
def test_a_jalaali_day_maps_back_to_its_published_gregorian_day(gregorian, jalaali):
    assert from_jalaali(*jalaali) == date(*gregorian)


def test_the_vector_table_is_wide_enough_to_catch_a_shifted_leap_table():
    # A one-day error in one year's Farvardin 1 would break the neighbouring
    # Esfand rows; assert the table spans enough years and both Nowruz states.
    years = {jalaali[0] for _, jalaali in VECTORS}
    assert len(years) >= 20
    nowruz_days = {gregorian[2] for gregorian, jalaali in VECTORS if jalaali[1:] == (1, 1)}
    assert nowruz_days == {20, 21}


def test_a_leap_year_is_exactly_the_year_with_thirty_esfand():
    # Two independent expressions of the same rule: if these ever disagree the
    # leap table has been edited in one place only.
    for jy in range(1380, 1420):
        assert is_jalaali_leap_year(jy) is (jalaali_month_length(jy, 12) == 30)
    assert [jy for jy in range(1390, 1411) if is_jalaali_leap_year(jy)] == [1391, 1395, 1399, 1403, 1408]


def test_the_first_six_months_are_31_days_and_the_next_five_are_30():
    for month in range(1, 7):
        assert jalaali_month_length(1403, month) == 31
    for month in range(7, 12):
        assert jalaali_month_length(1403, month) == 30


def test_esfand_30_of_a_common_year_is_refused_rather_than_rolled_over():
    assert not is_jalaali_leap_year(1400)
    assert not is_valid_jalaali_date(1400, 12, 30)
    with pytest.raises(InvalidJalaaliDate, match="has 29 days"):
        from_jalaali(1400, 12, 30)


def test_years_outside_the_published_table_raise_instead_of_extrapolating():
    for jy in (MIN_JALAALI_YEAR - 1, MAX_JALAALI_YEAR + 1, 9999):
        with pytest.raises(JalaaliRangeError, match="outside the supported range"):
            from_jalaali(jy, 1, 1)
        with pytest.raises(JalaaliRangeError, match="outside the supported range"):
            is_jalaali_leap_year(jy)


def test_a_jalaali_month_outside_1_to_12_is_refused():
    assert not is_valid_jalaali_date(1403, 13, 1)
    with pytest.raises(InvalidJalaaliDate, match=r"month must be 1\.\.12"):
        jalaali_month_length(1403, 13)


def test_a_non_integer_year_is_refused_rather_than_truncated():
    # 1403.5 would otherwise sail past a range check and truncate inside the
    # arithmetic into a year nobody asked about.
    with pytest.raises(JalaaliRangeError, match="must be an int"):
        from_jalaali(1403.0, 1, 1)
    with pytest.raises(JalaaliRangeError, match="must be an int"):
        from_jalaali(True, 1, 1)


def test_division_and_remainder_truncate_toward_zero_like_the_original():
    # The single most dangerous line in the port. jalaali-js computes div() as
    # ~~(a/b) and mod() as a - ~~(a/b)*b, which is C semantics: the remainder
    # keeps the dividend's sign. Python's // and % floor instead, and swapping
    # them in moves leap years. jalaali-js' own docstring for mod claims Python
    # behaviour, so this test is written against the code, not the comment.
    from adjlint.jalaali import _div, _mod

    assert _div(-1, 4) == 0 and -1 // 4 == -1
    assert _mod(-1, 4) == -1 and -1 % 4 == 3
    assert _mod(-37, 33) == -4
    assert _div(-37, 33) == -1
    for a in range(-40, 41):
        for b in (1, 4, 7, 33):
            assert _div(a, b) == int(a / b)
            assert _mod(a, b) == a - _div(a, b) * b


def test_round_trip_holds_for_every_day_of_a_decade():
    # A cheap machine check rather than a hand-picked date: the two directions
    # must be exact inverses on every single day, including each Nowruz.
    start = date(2020, 1, 1)
    for offset in range((date(2030, 12, 31) - start).days + 1):
        day = start.toordinal() + offset
        greg = date.fromordinal(day)
        assert from_jalaali(*to_jalaali(greg.year, greg.month, greg.day)) == greg


def test_the_first_date_where_the_two_public_calendars_part_ways_is_pinned():
    # Measured over 1800-01-01..2300-12-31 against ICU 78.2 / Unicode 17.0, this
    # table and the Intl Persian calendar agree on every day except from
    # 2124-03-20 onward, where Intl starts Farvardin 1 of 1503 one day earlier.
    # Pinning the answer here means a future dependency or table change that
    # quietly moves it shows up as a failure instead of a different audit result.
    assert to_jalaali(2124, 3, 19) == (1502, 12, 29)
    assert to_jalaali(2124, 3, 20) == (1502, 12, 30)
    assert to_jalaali(2124, 3, 21) == (1503, 1, 1)


def test_the_issue_example_parses_as_the_day_it_names():
    # "a date column format like 1390/05/11" from the report on issue #5.
    assert parse_date("1390/05/11", calendar="jalaali") == date(2011, 8, 2)


def test_the_same_string_means_a_different_day_under_each_calendar():
    # This is the whole reason the flag cannot be auto-detected: both readings
    # are legal dates, so a guess is always a 621-year silent relocation.
    assert parse_date("1390/05/11") == date(1390, 5, 11)
    assert parse_date("1390/05/11", calendar="jalaali") == date(2011, 8, 2)


def test_persian_digits_still_normalise_before_the_jalaali_parse():
    # Escapes rather than literals, matching test_io.py: a test about digit
    # normalisation should not itself depend on which glyphs survived the editor.
    assert parse_date("\u06f1\u06f3\u06f9\u06f0/\u06f0\u06f5/\u06f1\u06f1", calendar="jalaali") == date(
        2011, 8, 2
    )


def test_other_separators_the_reader_already_accepts_still_work():
    for text in ("1403-01-01", "1403/01/01", "1403.01.01"):
        assert parse_date(text, calendar="jalaali") == date(2024, 3, 20), text


def test_a_timestamp_is_refused_rather_than_half_converted():
    # Flooring an instant to a session is a Gregorian notion; rebuilding an
    # instant from Jalaali fields only to discard them is a second guess.
    for stamp in ("1403-01-01T22:30:00+03:30", "1403-01-01 22:30:00"):
        with pytest.raises(DataError, match="carries a time or offset"):
            parse_date(stamp, calendar="jalaali")


def test_an_impossible_jalaali_day_names_the_day_it_cannot_find():
    with pytest.raises(DataError, match="has 29 days"):
        parse_date("1400-12-30", calendar="jalaali")


def test_a_date_nobody_could_mean_is_reported_as_such():
    with pytest.raises(DataError, match="unrecognised Jalaali date"):
        parse_date("not a date", calendar="jalaali")
    with pytest.raises(DataError, match="empty date cell"):
        parse_date("--", calendar="jalaali")


def test_an_unknown_calendar_name_is_an_error_not_a_silent_default():
    with pytest.raises(DataError, match="unknown calendar 'shamsi'"):
        parse_date("1403-01-01", calendar="shamsi")


def test_a_python_date_object_cannot_smuggle_itself_past_the_flag():
    # A datetime.date is already Gregorian, so returning it unchanged under
    # calendar="jalaali" would be the silent pass-through this flag exists to
    # prevent.
    with pytest.raises(DataError, match="already Gregorian"):
        parse_date(date(1403, 1, 1), calendar="jalaali")


def test_the_dates_flag_moves_every_input_together(tmp_path, capsys):
    # The session calendar is read in the same calendar as the feeds.  If only
    # the prices feed honoured the flag, these three Jalaali sessions would be
    # checked against a calendar claiming Gregorian year 1403 and AL006/AL010
    # would drown the report; a clean audit is the proof they line up.
    prices = tmp_path / "p.csv"
    prices.write_text(
        "symbol,date,close\n"
        "WEBM,1403-01-01,1000\n"
        "WEBM,1403-01-02,1000\n"
        "WEBM,1403-01-03,1005\n",
        encoding="utf-8",
    )
    calendar = tmp_path / "c.csv"
    calendar.write_text("date\n1403-01-01\n1403-01-02\n1403-01-03\n", encoding="utf-8")

    assert main(
        [
            "audit",
            "--prices", str(prices),
            "--calendar", str(calendar),
            "--profile", "generic",
            "--dates", "jalaali",
        ]
    ) == 0
    out = capsys.readouterr().out
    assert "dates=jalaali" in out
    assert "no findings" in out


def test_the_flag_relocates_the_reported_sessions_to_real_days(tmp_path, capsys):
    # Without the flag these cells would be audited as Gregorian year 1403 and
    # the report would say so; with it, 1403-01-03 is the day it really is.
    prices = tmp_path / "p.csv"
    prices.write_text(
        "symbol,date,close\nWEBM,1403-01-01,1000\nWEBM,1403-01-02,1600\n", encoding="utf-8"
    )
    assert main(["audit", "--prices", str(prices), "--profile", "generic", "--dates", "jalaali"]) == 1
    out = capsys.readouterr().out
    # The breach is reported against the real day, not Gregorian year 1403.
    assert "2024-03-21" in out
    assert "1403-" not in out
    assert "dates=jalaali" in out


def test_the_default_report_is_untouched_by_the_new_field(capsys):
    from adjlint.cli import main

    assert main(["audit", "--prices", "examples/prices.csv", "--profile", "tse"]) in (0, 1)
    assert "dates=" not in capsys.readouterr().out
