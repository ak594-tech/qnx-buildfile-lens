"""Conservative, read-only checks for documented QNX SDP 8.0 buildfile syntax.

This module intentionally does not implement mkifs, resolve QNX SDK paths, or
claim to validate a complete buildfile. It only reports checks supported by the
public QNX documentation cited in the accompanying README.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
import shlex
from typing import Iterable

SYNTAX_URL = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/"
    "topic/buildfiles/buildfile_syntax.html"
)
BOOTSTRAP_URL = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/"
    "topic/buildfiles/nto_bootstrap.html"
)


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    message: str
    line: int
    column: int = 1
    help_uri: str = SYNTAX_URL

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class InlineFile:
    filename: str
    line: int
    attributes: list[str]
    body: list[tuple[int, str]]


@dataclass
class Review:
    source: str
    findings: list[Finding]
    architecture: dict[str, str] | None
    inline_files: list[dict[str, object]]
    bootstrap: dict[str, object] | None

    @property
    def error_count(self) -> int:
        return sum(item.severity == "error" for item in self.findings)

    @property
    def warning_count(self) -> int:
        return sum(item.severity == "warning" for item in self.findings)

    @property
    def info_count(self) -> int:
        return sum(item.severity == "info" for item in self.findings)

    def to_dict(self) -> dict[str, object]:
        return {
            "tool": "QNX Buildfile Lens",
            "review_mode": "static-documentation-based; no QNX tools invoked",
            "source": self.source,
            "summary": {
                "errors": self.error_count,
                "warnings": self.warning_count,
                "info": self.info_count,
            },
            "target_architecture": self.architecture,
            "inline_files": self.inline_files,
            "bootstrap_summary": self.bootstrap,
            "findings": [item.to_dict() for item in self.findings],
            "limitations": [
                "This is a partial static reviewer, not a complete mkifs parser.",
                "No QNX SDK, mkifs, qcc, QNX image, or target was used.",
                "It does not resolve host paths or prove that an image builds or boots.",
            ],
        }


@dataclass(frozen=True)
class _Group:
    start: int
    end: int
    content: str


def _strip_comment(line: str) -> str:
    """Drop a buildfile trailing comment outside quotes, honoring the space rule."""
    quote: str | None = None
    escaped = False
    for index, char in enumerate(line):
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if quote:
            if char == quote:
                quote = None
            continue
        if char in ('"', "'"):
            quote = char
            continue
        if char == "#" and (index == 0 or line[index - 1].isspace()):
            return line[:index]
    return line


def _groups(line: str) -> tuple[list[_Group], list[tuple[str, int]]]:
    """Return bracket groups and bracket syntax problems outside quoted text."""
    found: list[_Group] = []
    problems: list[tuple[str, int]] = []
    quote: str | None = None
    escaped = False
    opening: int | None = None
    for index, char in enumerate(line):
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if quote:
            if char == quote:
                quote = None
            continue
        if char in ('"', "'"):
            quote = char
            continue
        if char == "[":
            if opening is not None:
                problems.append(("nested '[' inside an attribute group", index + 1))
            else:
                opening = index
        elif char == "]":
            if opening is None:
                problems.append(("closing ']' has no matching '['", index + 1))
            else:
                found.append(_Group(opening, index + 1, line[opening + 1:index]))
                opening = None
    if opening is not None:
        problems.append(("attribute group is missing a closing ']'", opening + 1))
    return found, problems


def _attribute_tokens(content: str) -> list[str]:
    # Attribute names and values are whitespace separated in the documented form.
    return [part for part in re.split(r"\s+", content.strip()) if part]


def _attribute_values(groups: Iterable[_Group]) -> list[tuple[str, str]]:
    values: list[tuple[str, str]] = []
    for group in groups:
        for token in _attribute_tokens(group.content):
            match = re.match(r"^[+-]?([A-Za-z_][A-Za-z0-9_-]*)(?:=(.*))?$", token)
            if match and "=" in token:
                values.append((match.group(1), token.split("=", 1)[1]))
    return values


def _find_unescaped_brace(line: str) -> int | None:
    """Return first unescaped brace column, using backslash parity."""
    for index, char in enumerate(line):
        if char not in "{}":
            continue
        preceding = 0
        cursor = index - 1
        while cursor >= 0 and line[cursor] == "\\":
            preceding += 1
            cursor -= 1
        if preceding % 2 == 0:
            return index + 1
    return None


def _find_inline_assignment(line: str) -> tuple[int, int] | None:
    """Find an unquoted ``= {`` marker outside attribute groups."""
    quote: str | None = None
    escaped = False
    bracket_depth = 0
    for index, char in enumerate(line):
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if quote:
            if char == quote:
                quote = None
            continue
        if char in ('"', "'"):
            quote = char
            continue
        if char == "[":
            bracket_depth += 1
            continue
        if char == "]":
            bracket_depth = max(0, bracket_depth - 1)
            continue
        if char == "=" and bracket_depth == 0:
            brace_index = index + 1
            while brace_index < len(line) and line[brace_index].isspace():
                brace_index += 1
            if brace_index < len(line) and line[brace_index] == "{":
                return index, brace_index
    return None


def _parse_inline_filename(line: str, groups: list[_Group], eq_index: int) -> str:
    prefix_end = groups[-1].end if groups and groups[-1].end < eq_index else 0
    candidate = line[prefix_end:eq_index].strip()
    if not candidate and groups:
        # A standalone attribute line is not an inline file declaration.
        return ""
    if not candidate:
        return "<unknown>"
    try:
        words = shlex.split(candidate, posix=True)
    except ValueError:
        words = candidate.split()
    return words[0] if words else "<unknown>"


def _append_finding(
    findings: list[Finding], rule_id: str, severity: str, message: str,
    line: int, column: int = 1, help_uri: str = SYNTAX_URL,
) -> None:
    findings.append(Finding(rule_id, severity, message, line, column, help_uri))


def lint_text(text: str, source: str = "<stdin>") -> Review:
    findings: list[Finding] = []
    inline_files: list[InlineFile] = []
    declared_virtual: list[tuple[int, str]] = []
    open_inline: InlineFile | None = None

    for line_number, raw in enumerate(text.splitlines(), start=1):
        if open_inline is not None:
            stripped = raw.strip()
            if re.fullmatch(r"\}\s*(?:#.*)?", stripped):
                inline_files.append(open_inline)
                open_inline = None
                continue
            # QNX documents escaping literal {, }, and backslash characters in
            # inline contents. Do not inspect the contents as buildfile syntax.
            brace_column = _find_unescaped_brace(raw)
            if brace_column is not None:
                _append_finding(
                    findings,
                    "QBL-INLINE-UNESCAPED-BRACE",
                    "warning",
                    "Inline content contains an unescaped brace; QNX documents escaping literal braces in inline files. Verify this line manually.",
                    line_number,
                    brace_column,
                )
            open_inline.body.append((line_number, raw))
            continue

        line = _strip_comment(raw).rstrip()
        if not line.strip():
            continue

        groups, bracket_problems = _groups(line)
        for message, column in bracket_problems:
            _append_finding(
                findings, "QBL-ATTRIBUTE-BRACKETS", "error", message,
                line_number, column,
            )

        for name, value in _attribute_values(groups):
            if name.lower() == "virtual":
                declared_virtual.append((line_number, value))

        for group in groups:
            for match in re.finditer(r"\s+=|=\s+", group.content):
                _append_finding(
                    findings,
                    "QBL-ATTRIBUTE-EQUALS-SPACING",
                    "error",
                    "QNX buildfile value attributes must not contain spaces around '='.",
                    line_number,
                    group.start + 2 + match.start(),
                )

        for previous, current in zip(groups, groups[1:]):
            if not line[previous.end:current.start].strip():
                _append_finding(
                    findings,
                    "QBL-ATTRIBUTE-GROUPING",
                    "error",
                    "Adjacent attribute groups appear before one filename; combine the attributes inside a single square-bracket group.",
                    line_number,
                    current.start + 1,
                )
                break

        # The documented inline form has a filename followed by '= {' and the
        # body starts on the next line. Keep a conservative detector.
        inline_assignment = _find_inline_assignment(line)
        if inline_assignment:
            eq_index, brace_index = inline_assignment
            trailing = line[brace_index + 1:].strip()
            if trailing:
                _append_finding(
                    findings,
                    "QBL-INLINE-SAME-LINE-CONTENT",
                    "error",
                    "Inline-file contents must begin on the line after the opening brace.",
                    line_number,
                    brace_index + 2,
                )
            filename = _parse_inline_filename(line, groups, eq_index)
            attributes = [token for group in groups for token in _attribute_tokens(group.content)]
            open_inline = InlineFile(filename, line_number, attributes, [])

    if open_inline is not None:
        _append_finding(
            findings,
            "QBL-INLINE-UNTERMINATED",
            "error",
            f"Inline file {open_inline.filename!r} opened here but no closing brace was found before end of file.",
            open_inline.line,
        )
        inline_files.append(open_inline)

    architecture: dict[str, str] | None = None
    if declared_virtual:
        virtual_line, value = declared_virtual[-1]
        match = re.fullmatch(r"([^,\s]+),(elf|bin)", value)
        if match:
            architecture = {"processor": match.group(1), "ifs_layout": match.group(2)}
        else:
            _append_finding(
                findings,
                    "QBL-VIRTUAL-ATTRIBUTE-REVIEW",
                    "warning",
                    "Could not interpret the virtual attribute as the documented processor,elf-or-bin form; confirm it with the QNX 8.0 documentation and mkifs in an authorized environment.",
                virtual_line,
                help_uri=BOOTSTRAP_URL,
            )
    else:
        _append_finding(
            findings,
            "QBL-ARCHITECTURE-IMPLICIT",
            "info",
            "No virtual attribute was found. QNX documents that mkifs may use PROCESSOR or its documented x86_64 default; this tool cannot determine the build environment's effective target.",
            1,
            help_uri=BOOTSTRAP_URL,
        )

    bootstrap_inline = next(
        (
            item for item in inline_files
            if item.filename in (".boot", ".bootstrap")
            or any(token.startswith("virtual=") for token in item.attributes)
        ),
        None,
    )
    bootstrap: dict[str, object] | None = None
    if bootstrap_inline is not None:
        candidate: tuple[int, str] | None = None
        procnto: tuple[int, str] | None = None
        for body_line, content in bootstrap_inline.body:
            stripped = content.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if candidate is None and "=" not in stripped.split()[0]:
                candidate = (body_line, stripped.split()[0])
            if re.match(r"^procnto(?:[-A-Za-z0-9_.]*)?(?:\s|$)", stripped):
                procnto = (body_line, stripped)
        bootstrap = {
            "inline_filename": bootstrap_inline.filename,
            "opening_line": bootstrap_inline.line,
            "startup_candidate": (
                {"line": candidate[0], "command": candidate[1]} if candidate else None
            ),
            "procnto_candidate": (
                {"line": procnto[0], "text": procnto[1]} if procnto else None
            ),
            "note": "Candidates are extracted from documented bootstrap examples; presence is not a bootability check.",
        }
        details: list[str] = []
        if candidate:
            details.append(f"startup candidate {candidate[1]!r} on line {candidate[0]}")
        else:
            details.append("no startup command candidate detected")
        if procnto:
            details.append(f"procnto candidate on line {procnto[0]}")
        _append_finding(
            findings,
            "QBL-BOOTSTRAP-SUMMARY",
            "info",
            "Recognized bootstrap-like inline file: " + "; ".join(details) + ". This is an inventory only, not a validity or safety assessment.",
            bootstrap_inline.line,
            help_uri=BOOTSTRAP_URL,
        )

    return Review(
        source=source,
        findings=findings,
        architecture=architecture,
        inline_files=[
            {"filename": item.filename, "opening_line": item.line, "body_line_count": len(item.body)}
            for item in inline_files
        ],
        bootstrap=bootstrap,
    )


def lint_file(path: Path) -> Review:
    text = path.read_text(encoding="utf-8")
    return lint_text(text, source=str(path))
