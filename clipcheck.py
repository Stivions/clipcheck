#!/usr/bin/env python3
"""Read-only SRT checks for short-form video."""
from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

TIMESTAMP = r"([0-9]{2,}):([0-5][0-9]):([0-5][0-9]),([0-9]{3})"
TIMING = re.compile(
    rf"^{TIMESTAMP}\s*-->\s*{TIMESTAMP}(?:\s+X1:[0-9]+\s+X2:[0-9]+\s+Y1:[0-9]+\s+Y2:[0-9]+)?$"
)
TAG = re.compile(r"</?(?:b|i|u|s|font)(?:\s+[^<>]*)?>", re.IGNORECASE)
INDEX = re.compile(r"^[0-9]+$")


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    line: int
    cue: int | None
    message: str


def milliseconds(parts: tuple[str, ...]) -> int:
    h, m, s, ms = map(int, parts)
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def blocks(source: str):
    current = []
    for number, line in enumerate(source.splitlines(), 1):
        if line.strip():
            current.append((number, line.strip()))
        elif current:
            yield current
            current = []
    if current:
        yield current


def inspect(source: str, *, max_cps: float = 20, max_line: int = 32,
            max_lines: int = 2, max_duration: float = 7) -> tuple[int, list[Finding]]:
    findings: list[Finding] = []
    intervals: list[tuple[int, int, int, int]] = []
    previous_start: int | None = None
    count = 0

    def add(code: str, severity: str, line: int, cue: int | None, message: str):
        findings.append(Finding(code, severity, line, cue, message))

    for block in blocks(source):
        count += 1
        line, index = block[0]
        number = count
        if not INDEX.fullmatch(index) or len(index) > 12:
            add("bad_index", "error", line, number, "Expected a numeric SRT cue index.")
        elif int(index) != number:
            add("index_sequence", "warning", line, number, f"Expected cue index {number}, got {index}.")

        timing_line, timing = block[1] if len(block) > 1 else (line, "")
        match = TIMING.fullmatch(timing)
        if match is None or any(len(match.group(i)) > 6 for i in (1, 5)):
            add("bad_timestamp", "error", timing_line, number, "Expected HH:MM:SS,mmm --> HH:MM:SS,mmm.")
            continue

        start = milliseconds(match.groups()[:4])
        end = milliseconds(match.groups()[4:])
        if previous_start is not None and start < previous_start:
            add("out_of_order", "error", timing_line, number, "Cue starts before the previous cue starts.")
        previous_start = start
        duration = (end - start) / 1000
        if duration <= 0:
            add("nonpositive_duration", "error", timing_line, number, "End time must come after start time.")
        else:
            intervals.append((start, end, timing_line, number))
            if duration > max_duration:
                add("long_duration", "warning", timing_line, number, f"Cue lasts {duration:.2f} s (limit: {max_duration:g} s).")

        body = block[2:]
        if any(INDEX.fullmatch(body[i][1]) and TIMING.fullmatch(body[i + 1][1])
               for i in range(len(body) - 1)):
            add("missing_separator", "error", timing_line, number, "A second cue appears inside this cue; insert a blank line.")
        plain = [(n, unicodedata.normalize("NFC", html.unescape(TAG.sub("", t))).strip())
                 for n, t in body]
        if not any(t for _, t in plain):
            add("missing_text", "error", timing_line, number, "Cue has no visible text.")
        if len(plain) > max_lines:
            add("too_many_lines", "warning", timing_line, number, f"Cue has {len(plain)} lines (limit: {max_lines}).")
        for n, t in plain:
            if len(t) > max_line:
                add("line_too_long", "warning", n, number, f"Line has {len(t)} characters (limit: {max_line}).")
        if duration > 0:
            cps = len(" ".join(t for _, t in plain if t)) / duration
            if cps > max_cps:
                add("fast_reading", "warning", timing_line, number, f"Cue requires {cps:.1f} characters/s (limit: {max_cps:g}).")

    if not count:
        add("empty_file", "error", 1, None, "No cues found.")
    active: tuple[int, int, int, int] | None = None
    for start, end, line, number in sorted(intervals, key=lambda item: (item[0], item[3])):
        if active is not None and start < active[1]:
            add("overlap", "error", line, number, f"Cue overlaps cue {active[3]} by {min(end, active[1]) - start} ms.")
        if active is None or end > active[1]:
            active = (start, end, line, number)
    return count, sorted(findings, key=lambda item: (item.line, item.code))


def positive(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than zero")
    return number


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be an integer greater than zero")
    return number


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="UTF-8 SubRip (.srt) file")
    parser.add_argument("--json", action="store_true", help="write a versioned JSON report to stdout")
    parser.add_argument("--max-cps", type=positive, default=20, help="characters per second (default: 20)")
    parser.add_argument("--max-line", type=positive_int, default=32, help="characters per line (default: 32)")
    parser.add_argument("--max-lines", type=positive_int, default=2, help="lines per cue (default: 2)")
    parser.add_argument("--max-duration", type=positive, default=7, help="seconds per cue (default: 7)")
    args = parser.parse_args(argv)
    try:
        source = args.file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        print(f"clipcheck: {exc}", file=sys.stderr)
        return 2

    count, findings = inspect(source, max_cps=args.max_cps, max_line=args.max_line,
                              max_lines=args.max_lines, max_duration=args.max_duration)
    errors = sum(f.severity == "error" for f in findings)
    warnings = len(findings) - errors
    if args.json:
        print(json.dumps({"schema_version": 1, "file": str(args.file), "cues": count,
                          "errors": errors, "warnings": warnings,
                          "findings": [asdict(f) for f in findings]}, indent=2))
    else:
        for f in findings:
            print(f"{args.file}:{f.line}: {f.severity} {f.code}: {f.message}")
        print(f"{count} cue(s), {errors} error(s), {warnings} warning(s).")
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
