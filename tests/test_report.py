"""Reporters. The GitHub format is a workflow command, so the bytes are the contract."""

from datetime import date

from adjlint import Finding, Severity, render


def test_github_format_percent_encodes_workflow_command_reserved_characters():
    # Grammar from actions/toolkit command.ts, which matches the runner:
    # message data encodes % CR LF; property values also encode : and ,.
    # % is encoded first, so the encodings themselves are not encoded again.
    # : and , inside the message stay literal -- they are not delimiters there.
    findings = [
        Finding(
            code="AL001",
            rule="band-limit-breach",
            severity=Severity.ERROR,
            message="daily move 18.42%\r\nacross: a comma, here",
            symbol="WEBM",
            on=date(2026, 3, 4),
            details={"band": "5.00%"},
        ),
        Finding(
            code="AL003",
            rule="unclassified-gap",
            severity=Severity.WARNING,
            message="no reference price",
            symbol="WEBM",
            on=date(2026, 6, 1),
        ),
        Finding(
            code="AL009",
            rule="frozen-price-streak",
            severity=Severity.INFO,
            message="feed stopped updating",
            symbol="WEBM",
            on=date(2026, 6, 2),
        ),
    ]
    text = render(findings, "github", source_file="prices,odd:name%.csv\r\n")
    assert text == (
        "::error file=prices%2Codd%3Aname%25.csv%0D%0A,title=AL001 band-limit-breach"
        "::WEBM 2026-03-04 daily move 18.42%25%0D%0Aacross: a comma, here (band=5.00%25)\n"
        "::warning file=prices%2Codd%3Aname%25.csv%0D%0A,title=AL003 unclassified-gap"
        "::WEBM 2026-06-01 no reference price\n"
        "::notice file=prices%2Codd%3Aname%25.csv%0D%0A,title=AL009 frozen-price-streak"
        "::WEBM 2026-06-02 feed stopped updating\n"
    )


def test_github_format_omits_file_without_a_source_file_and_prints_nothing_when_clean():
    finding = Finding(
        code="AL001",
        rule="band-limit-breach",
        severity=Severity.ERROR,
        message="daily move 18.42%",
        symbol="WEBM",
        on=date(2026, 3, 4),
    )
    assert render([finding], "github") == (
        "::error title=AL001 band-limit-breach::WEBM 2026-03-04 daily move 18.42%25\n"
    )
    assert render([], "github") == ""
