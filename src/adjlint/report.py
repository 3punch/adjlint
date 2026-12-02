"""Render findings as text, Markdown, JSON or GitHub workflow commands.

The text report is what you read in a terminal, Markdown is what you paste into
a PR comment, JSON is what CI consumes, and ``github`` is what Actions turns
into annotations.  All four are derived from the same finding list, so a gate
and a human can never disagree about the counts.
"""

import json
from collections import Counter

from .model import Severity
from .version import VERSION

__all__ = [
    "FORMATS",
    "counts",
    "render",
    "render_github",
    "render_json",
    "render_markdown",
    "render_text",
]

_ORDER = (Severity.ERROR, Severity.WARNING, Severity.INFO)
FORMATS = ("text", "md", "markdown", "json", "github")

# Workflow commands the runner actually annotates. ``info`` has no command of
# its own; ``notice`` is the informational one.
_GITHUB_COMMAND = {
    Severity.ERROR: "error",
    Severity.WARNING: "warning",
    Severity.INFO: "notice",
}


def counts(findings) -> dict[str, int]:
    """Severity tally, always in ``error, warning, info`` order."""
    tally = Counter(f.severity.value for f in findings)
    return {s.value: tally.get(s.value, 0) for s in _ORDER}


def _meta_line(meta: dict | None, sep: str = " | ") -> str:
    meta = meta or {}
    parts = [f"adjlint {meta.get('version', VERSION)}"]
    # Keyed explicitly rather than iterated, so the line stays stable and an
    # unexpected meta entry cannot reorder a pinned report.  "dates" is set only
    # when --dates is not the default, keeping the documented summary identical.
    for key in ("profile", "calendar", "dates", "symbols", "bars", "events", "band-limit"):
        value = meta.get(key)
        if value is not None:
            parts.append(f"{key}={value}")
    return sep.join(parts)


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def render_text(findings, meta: dict | None = None) -> str:
    lines = [_meta_line(meta), ""]
    if not findings:
        lines.append("clean - no findings")
        return "\n".join(lines) + "\n"
    width = max(len(f.code) + len(f.rule) + 1 for f in findings)
    for f in findings:
        stamp = f.on.isoformat() if f.on else "-"
        heading = f"{f.code} {f.rule}"
        lines.append(f"  {f.severity.value:<7} {f.symbol or '-':<8} {stamp:<10} {heading:<{width}}")
        lines.append(f"          {f.message}")
        for key, value in f.details.items():
            lines.append(f"            {key}={value}")
    tally = counts(findings)
    lines.append("")
    lines.append(", ".join(_plural(tally[s.value], s.value) for s in _ORDER if tally[s.value]))
    return "\n".join(lines) + "\n"


def render_markdown(findings, meta: dict | None = None) -> str:
    tally = counts(findings)
    lines = ["# adjlint report", "", _meta_line(meta, sep=" &middot; "), ""]
    lines.append(
        "**"
        + ", ".join(_plural(tally[s.value], s.value) for s in _ORDER)
        + "**"
    )
    lines.append("")
    if not findings:
        lines.append("No findings. The price series survives every enabled rule.")
        return "\n".join(lines) + "\n"
    lines.append("| Severity | Symbol | Date | Code | Rule | Message |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for f in findings:
        stamp = f.on.isoformat() if f.on else ""
        detail = " ".join(f"`{k}={v}`" for k, v in f.details.items())
        message = f.message if not detail else f"{f.message} ({detail})"
        cells = [f.severity.value, f.symbol or "", stamp, f.code, f"`{f.rule}`", message]
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
    return "\n".join(lines) + "\n"


def _escape_github_data(value: str) -> str:
    """Percent-encode a workflow-command message.

    ``%`` is replaced first so the ``%0D`` / ``%0A`` encodings are not encoded
    a second time. ``:`` and ``,`` are ordinary message text.
    """
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_github_property(value: str) -> str:
    """Percent-encode a workflow-command property value.

    Properties are split on ``:`` and ``,`` as well, so those two are encoded
    on top of the message rules. Same order as ``@actions/core`` ``command.ts``.
    """
    return _escape_github_data(value).replace(":", "%3A").replace(",", "%2C")


def _github_body(finding) -> str:
    parts = []
    if finding.symbol:
        parts.append(finding.symbol)
    if finding.on is not None:
        parts.append(finding.on.isoformat())
    parts.append(finding.message)
    body = " ".join(parts)
    if finding.details:
        detail = " ".join(f"{key}={value}" for key, value in finding.details.items())
        body = f"{body} ({detail})"
    return body


def render_github(findings, source_file: str | None = None) -> str:
    """One workflow command per finding, or ``""`` when there is nothing to annotate.

    ``source_file`` is written to the ``file`` property. ``line`` is left unset:
    which row a finding belongs on is the caller's mapping, not this reporter's.
    """
    if not findings:
        return ""
    lines = []
    for finding in findings:
        properties = []
        if source_file:
            properties.append(f"file={_escape_github_property(source_file)}")
        title = _escape_github_property(f"{finding.code} {finding.rule}")
        properties.append(f"title={title}")
        command = _GITHUB_COMMAND[finding.severity]
        message = _escape_github_data(_github_body(finding))
        lines.append(f"::{command} {','.join(properties)}::{message}")
    return "\n".join(lines) + "\n"


def render_json(findings, meta: dict | None = None) -> str:
    payload = {
        "adjlint": (meta or {}).get("version", VERSION),
        "meta": meta or {},
        "summary": counts(findings),
        "findings": [f.as_dict() for f in findings],
    }
    return json.dumps(payload, indent=2, sort_keys=False, ensure_ascii=False) + "\n"


def render(
    findings,
    fmt: str = "text",
    meta: dict | None = None,
    *,
    source_file: str | None = None,
) -> str:
    """Render ``findings``. ``source_file`` is used only by the ``github`` format."""
    if fmt == "json":
        return render_json(findings, meta)
    if fmt in ("md", "markdown"):
        return render_markdown(findings, meta)
    if fmt == "github":
        return render_github(findings, source_file)
    if fmt == "text":
        return render_text(findings, meta)
    raise ValueError(f"unknown format {fmt!r}; expected one of {', '.join(FORMATS)}")

