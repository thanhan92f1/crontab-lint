"""Crontab linting."""

from __future__ import annotations

import os
import re
import shlex
from collections.abc import Callable
from dataclasses import asdict, dataclass
from enum import Enum

from .fields import FIELDS, SPECIAL, Field, FieldError, parse_schedule


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

    @property
    def rank(self) -> int:
        return {"error": 3, "warning": 2, "info": 1}[self.value]


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    code: str
    severity: Severity
    message: str

    def to_dict(self) -> dict[str, object]:
        d = asdict(self)
        d["severity"] = self.severity.value
        return d

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.code} {self.severity.value}: {self.message}"


# Rule catalogue: code -> (severity, short title). Used by --list-rules and docs.
RULES: dict[str, tuple[Severity, str]] = {
    "CL001": (Severity.ERROR, "wrong number of fields"),
    "CL002": (Severity.ERROR, "invalid time field"),
    "CL003": (Severity.ERROR, "unknown @keyword"),
    "CL004": (Severity.ERROR, "schedule can never run"),
    "CL005": (Severity.ERROR, "missing user field in a system crontab"),
    "CL006": (Severity.ERROR, "last line has no trailing newline and is ignored by cron"),
    "CL007": (Severity.ERROR, "malformed environment assignment"),
    "CL101": (Severity.WARNING, "unescaped % in command"),
    "CL102": (Severity.WARNING, "day-of-month and day-of-week both restricted (OR semantics)"),
    "CL103": (Severity.WARNING, "minute field is * while the hour is restricted"),
    "CL104": (Severity.WARNING, "step larger than the field range"),
    "CL105": (Severity.WARNING, "relative command path"),
    "CL106": (Severity.WARNING, "command uses sudo"),
    "CL107": (Severity.WARNING, "command not found or not executable"),
    "CL108": (Severity.WARNING, "file name ignored by run-parts in cron.d"),
    "CL109": (Severity.WARNING, "duplicate entry"),
    "CL201": (Severity.INFO, "runs every minute"),
    "CL202": (Severity.INFO, "PATH not set and command is not absolute"),
    "CL203": (Severity.INFO, "output is neither redirected nor mailed"),
}

_ENV_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
_USER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*\$?$|^[0-9]+$")
_RUNPARTS_OK = re.compile(r"^[A-Za-z0-9_-]+$")
_DAYS_IN_MONTH = {
    1: 31,
    2: 29,
    3: 31,
    4: 30,
    5: 31,
    6: 30,
    7: 31,
    8: 31,
    9: 30,
    10: 31,
    11: 30,
    12: 31,
}
Add = Callable[[int, str, str], None]

_SHELL_BUILTINS = {
    "cd", "test", "[", "true", "false", "echo", "printf", "exec", "export", "set", "if",
    "for", "while", "case", "{", "(", "!", ":", ".", "source", "umask", "ulimit", "sleep",
}  # fmt: skip


@dataclass
class Options:
    system: bool | None = None  # None: guess from the file name
    check_commands: bool = False
    cron_d_name_check: bool = True


def _is_system_path(path: str) -> bool:
    norm = path.replace("\\", "/")
    return norm.endswith("/etc/crontab") or "/cron.d/" in norm or norm == "/etc/crontab"


def _unescaped_percent(cmd: str) -> bool:
    i = 0
    while i < len(cmd):
        if cmd[i] == "\\":
            i += 2
            continue
        if cmd[i] == "%":
            return True
        i += 1
    return False


def _first_word(cmd: str) -> str:
    try:
        words = shlex.split(cmd.replace("%", " "), comments=False, posix=True)
    except ValueError:
        words = cmd.split()
    # skip leading VAR=value assignments
    for w in words:
        if _ENV_RE.match(w) and "=" in w and not w.startswith("="):
            continue
        return w
    return ""


def _has_redirect(cmd: str) -> bool:
    return bool(re.search(r"(^|[^<])>|\|", cmd)) or "logger" in cmd or "systemd-cat" in cmd


def _never_runs(fields: tuple[Field, ...]) -> bool:
    """True when the day-of-month can never fall in the selected months.

    Cron only ANDs day-of-month with day-of-week when one of them starts with
    '*'; when both are restricted either may match, so the entry can run.
    """
    dom, month, dow = fields[2], fields[3], fields[4]
    if dom.star or not dow.star:
        return False
    return not any(d <= _DAYS_IN_MONTH[m] for m in month.values for d in dom.values)


def lint_text(
    text: str, filename: str = "<stdin>", options: Options | None = None
) -> list[Finding]:
    """Lint the contents of one crontab file."""
    opt = options or Options()
    system = opt.system if opt.system is not None else _is_system_path(filename)
    out: list[Finding] = []

    def add(line: int, code: str, message: str) -> None:
        out.append(Finding(filename, line, code, RULES[code][0], message))

    if opt.cron_d_name_check and "/cron.d/" in filename.replace("\\", "/"):
        base = os.path.basename(filename)
        if not _RUNPARTS_OK.match(base):
            add(
                0,
                "CL108",
                f"cron ignores files in cron.d whose names contain other characters "
                f"than letters, digits, '_' and '-' (such as {base!r})",
            )

    env: dict[str, str] = {}
    seen: dict[str, int] = {}
    lines = text.split("\n")
    has_trailing_newline = text.endswith("\n") or text == ""
    for idx, raw in enumerate(lines, start=1):
        line = raw.rstrip("\r")
        stripped = line.strip()
        if idx == len(lines) and stripped == "":
            break
        if not stripped or stripped.startswith("#"):
            continue
        if idx == len(lines) and not has_trailing_newline:
            add(idx, "CL006", "cron ignores the last line when it does not end with a newline")
        m = _ENV_RE.match(line)
        first = stripped.split()[0]
        if m and not first[0].isdigit() and not first.startswith(("*", "@")):
            value = m.group(2).strip()
            if len(value) >= 2 and value[0] in "'\"" and value[-1] == value[0]:
                value = value[1:-1]
            elif value[:1] in "'\"":
                add(idx, "CL007", f"unbalanced quote in assignment of {m.group(1)}")
            env[m.group(1)] = value
            continue

        parts = stripped.split(None, 6 if system else 5)
        if first.startswith("@"):
            kw = first.lower()
            if kw not in SPECIAL:
                add(idx, "CL003", f"unknown keyword {first!r} (known: {', '.join(SPECIAL)})")
                continue
            parts = stripped.split(None, 2 if system else 1)
            sched = SPECIAL[kw]
            rest = parts[1:]
            fields: tuple[Field, ...] | None = parse_schedule(list(sched)) if sched else None
        else:
            if len(parts) < 6 + (1 if system else 0):
                if system and len(parts) == 6:
                    add(
                        idx,
                        "CL005",
                        "system crontabs need a user name between the schedule and the command",
                    )
                else:
                    add(
                        idx,
                        "CL001",
                        f"expected 5 time fields{', a user' if system else ''} and a "
                        f"command, found {len(parts)} column(s)",
                    )
                continue
            try:
                fields = parse_schedule(parts[:5])
            except FieldError as exc:
                add(idx, "CL002", str(exc))
                continue
            rest = parts[5:]

        if system:
            user = rest[0] if rest else ""
            if not _USER_RE.match(user) or len(rest) < 2:
                add(
                    idx,
                    "CL005",
                    f"system crontabs need a user field; {user!r} does not look like a user name",
                )
                continue
            command = rest[1]
        else:
            if not rest:
                add(idx, "CL001", "missing command")
                continue
            command = rest[0]

        key = " ".join(parts[:5] if not first.startswith("@") else [first]) + " " + command
        if key in seen:
            add(idx, "CL109", f"same schedule and command as line {seen[key]}")
        else:
            seen[key] = idx

        if fields is not None:
            _check_schedule(idx, fields, parts[:5] if not first.startswith("@") else [], add)
        _check_command(idx, command, env, opt, add)
    return out


def _check_schedule(idx: int, fields: tuple[Field, ...], raw: list[str], add: Add) -> None:
    minute, hour, dom, _month, dow = fields
    for f, text in zip(fields, raw, strict=False):
        for part in text.split(","):
            _, slash, step = part.partition("/")
            if slash and step.isdigit() and int(step) > f.spec.high - f.spec.low:
                add(
                    idx,
                    "CL104",
                    f"{f.spec.name} step /{step} is larger than the range "
                    f"{f.spec.low}-{f.spec.high}: it only matches {min(f.values)}",
                )
    if _never_runs(fields):
        add(
            idx,
            "CL004",
            f"day-of-month {dom.text!r} never occurs in month(s) "
            f"{fields[3].text!r}; this entry will never run",
        )
    if not dom.star and not dow.star:
        add(
            idx,
            "CL102",
            f"day-of-month {dom.text!r} and day-of-week {dow.text!r} are both set: "
            "cron runs when EITHER matches, not both",
        )
    if minute.unrestricted and not hour.unrestricted and minute.text == "*":
        add(
            idx,
            "CL103",
            f"minute is '*' and hour is {hour.text!r}: this runs every minute of "
            "those hours; use '0' to run once per hour",
        )
    if all(f.unrestricted for f in fields) and minute.text == "*":
        add(
            idx, "CL201", "runs every minute; make sure that is intended and the job cannot overlap"
        )


def _check_command(idx: int, command: str, env: dict[str, str], opt: Options, add: Add) -> None:
    if _unescaped_percent(command):
        add(
            idx,
            "CL101",
            "unescaped '%' is turned into a newline by cron and the rest becomes "
            "stdin; write '\\%' (e.g. date +\\%F)",
        )
    word = _first_word(command)
    if word in ("sudo", "doas"):
        add(
            idx,
            "CL106",
            f"{word} in a crontab usually prompts or fails; install the entry in the "
            "target user's crontab instead",
        )
    if word and not word.startswith(("/", "$", "~")) and ("/" in word):
        add(
            idx,
            "CL105",
            f"{word!r} is relative; cron runs commands from the user's home "
            "directory, use an absolute path",
        )
    if word and "/" not in word and word not in _SHELL_BUILTINS and "PATH" not in env:
        add(
            idx,
            "CL202",
            f"{word!r} relies on cron's minimal default PATH (/usr/bin:/bin); "
            "set PATH= or use an absolute path",
        )
    if not _has_redirect(command) and env.get("MAILTO") == "":
        add(
            idx,
            "CL203",
            "MAILTO is empty and output is not redirected: errors from this job "
            "are silently discarded",
        )
    if opt.check_commands and word.startswith("/"):
        if not os.path.exists(word):
            add(idx, "CL107", f"{word} does not exist on this host")
        elif not os.access(word, os.X_OK):
            add(idx, "CL107", f"{word} is not executable")


def fields_catalogue() -> list[str]:
    return [f"{f.name} {f.low}-{f.high}" for f in FIELDS]
