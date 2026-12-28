"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from ._version import __version__
from .lint import RULES, Finding, Options, Severity, lint_text

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2

_FAIL_ON = {"error": 3, "warning": 2, "info": 1, "never": 99}


def _collect(paths: Sequence[str]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            files.extend(sorted(c for c in path.iterdir() if c.is_file()))
        else:
            files.append(path)
    return files


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="crontab-lint",
        description="Lint crontab files (user crontabs, /etc/crontab and cron.d).",
        epilog="Exit status: 0 clean, 1 findings at or above --fail-on, 2 usage or I/O error.",
    )
    ap.add_argument("paths", nargs="*", help="files or directories (default: standard input)")
    fmt = ap.add_mutually_exclusive_group()
    fmt.add_argument(
        "--system",
        dest="system",
        action="store_true",
        default=None,
        help="treat input as system format (user field before the command)",
    )
    fmt.add_argument(
        "--user",
        dest="system",
        action="store_false",
        help="treat input as user crontab format (no user field)",
    )
    ap.add_argument("--format", choices=["text", "json"], default="text")
    ap.add_argument(
        "--fail-on",
        choices=list(_FAIL_ON),
        default="warning",
        help="lowest severity that makes the exit status 1 (default: warning)",
    )
    ap.add_argument(
        "--min-severity",
        choices=["error", "warning", "info"],
        default="info",
        help="hide findings below this severity",
    )
    ap.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="CODE",
        help="ignore a rule code (repeatable, comma separated)",
    )
    ap.add_argument(
        "--check-commands",
        action="store_true",
        help="check that absolute command paths exist and are executable on this host",
    )
    ap.add_argument("--list-rules", action="store_true", help="print the rule catalogue and exit")
    ap.add_argument("--version", action="version", version=f"crontab-lint {__version__}")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.list_rules:
        for code, (sev, title) in RULES.items():
            print(f"{code}  {sev.value:<7}  {title}")
        return EXIT_OK

    ignored = {c.strip().upper() for item in args.ignore for c in item.split(",") if c.strip()}
    opt = Options(system=args.system, check_commands=args.check_commands)
    findings: list[Finding] = []
    if not args.paths:
        findings += lint_text(sys.stdin.read(), "<stdin>", opt)
    else:
        for path in _collect(args.paths):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                print(f"crontab-lint: {exc}", file=sys.stderr)
                return EXIT_USAGE
            findings += lint_text(text, str(path), opt)

    floor = Severity(args.min_severity).rank
    shown = [f for f in findings if f.code not in ignored and f.severity.rank >= floor]
    if args.format == "json":
        json.dump(
            {"version": __version__, "findings": [f.to_dict() for f in shown]}, sys.stdout, indent=2
        )
        sys.stdout.write("\n")
    else:
        for f in shown:
            print(f)
        if shown:
            counts = {s: sum(1 for f in shown if f.severity is s) for s in Severity}
            print(
                f"{counts[Severity.ERROR]} error(s), {counts[Severity.WARNING]} warning(s), "
                f"{counts[Severity.INFO]} info",
                file=sys.stderr,
            )
    worst = max((f.severity.rank for f in shown), default=0)
    return EXIT_FINDINGS if worst >= _FAIL_ON[args.fail_on] else EXIT_OK
