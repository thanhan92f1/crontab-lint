import os
from pathlib import Path

import pytest

from crontab_lint import RULES, Options, Severity, lint_text

FIX = Path(__file__).parent / "fixtures"


def codes(text: str, **kw: object) -> list[str]:
    return [f.code for f in lint_text(text, "t", Options(**kw))]  # type: ignore[arg-type]


def test_good_file_is_clean() -> None:
    assert lint_text((FIX / "good.crontab").read_text(), "good.crontab") == []


def test_bad_file() -> None:
    found = {(f.line, f.code) for f in lint_text((FIX / "bad.crontab").read_text(), "bad")}
    expected = {
        (2, "CL201"),
        (3, "CL103"),
        (4, "CL004"),
        (5, "CL102"),
        (6, "CL101"),
        (7, "CL105"),
        (8, "CL106"),
        (9, "CL002"),
        (10, "CL003"),
        (11, "CL001"),
        (12, "CL104"),
        (13, "CL105"),
        (13, "CL109"),
    }
    assert expected <= found
    # MAILTO="" and no redirection on every command line
    assert (2, "CL203") in found


def test_system_cron_d() -> None:
    path = FIX / "cron.d" / "app-jobs"
    findings = lint_text(path.read_text(), str(path))
    assert [(f.line, f.code) for f in findings] == [(4, "CL005")]


def test_cron_d_name_ignored_by_run_parts() -> None:
    path = FIX / "cron.d" / "app.disabled"
    findings = lint_text(path.read_text(), str(path))
    assert [f.code for f in findings] == ["CL108"]


def test_missing_trailing_newline() -> None:
    assert codes((FIX / "no-newline.crontab").read_text()) == ["CL006"]
    assert codes("0 1 * * * /bin/true\n") == []


def test_explicit_format_overrides_guess() -> None:
    assert codes("0 1 * * * root /bin/true\n", system=True) == []
    assert codes("0 1 * * * /bin/true\n", system=True) == ["CL005"]
    assert "CL005" in codes("@daily\n", system=True)


def test_path_hint() -> None:
    assert codes("0 1 * * * backup.sh\n") == ["CL202"]
    assert codes("PATH=/usr/bin:/bin\n0 1 * * * backup.sh\n") == []
    assert codes("0 1 * * * cd /tmp && /bin/true\n") == []
    assert codes("0 1 * * * FOO=1 /bin/true\n") == []


def test_escaped_percent_ok() -> None:
    assert codes("0 1 * * * /bin/date +\\%F > /tmp/d\n") == []


def test_never_runs_variants() -> None:
    assert "CL004" in codes("0 0 31 4,6,9,11 * /bin/true\n")
    assert "CL004" in codes("0 0 30,31 feb * /bin/true\n")
    assert "CL004" not in codes("0 0 29 2 * /bin/true\n")  # leap years
    assert "CL004" not in codes("0 0 31 2 1 /bin/true\n")  # OR with day-of-week


def test_dom_dow_star_step_is_and() -> None:
    assert "CL102" not in codes("0 0 */2 * 1 /bin/true\n")


def test_unbalanced_quote_env() -> None:
    assert codes('MAILTO="oops\n') == ["CL007"]


@pytest.mark.skipif(os.name != "posix", reason="cron command paths are POSIX paths")
def test_check_commands(tmp_path: Path) -> None:
    script = tmp_path / "job"
    script.write_text("#!/bin/sh\n")
    script.chmod(0o644)
    text = f"0 1 * * * {script}\n0 2 * * * {tmp_path / 'nope'}\n"
    found = [f.message for f in lint_text(text, "t", Options(check_commands=True))]
    assert any("not executable" in m for m in found)
    assert any("does not exist" in m for m in found)


def test_rules_catalogue() -> None:
    assert all(code.startswith("CL") for code in RULES)
    assert RULES["CL004"][0] is Severity.ERROR


def test_finding_str_and_dict() -> None:
    (f,) = lint_text("@nope /bin/true\n", "x.cron")
    assert str(f).startswith("x.cron:1: CL003 error:")
    assert f.to_dict()["severity"] == "error"


@pytest.mark.parametrize("line", ["", "# comment", "   ", "\r"])
def test_blank_and_comment(line: str) -> None:
    assert codes(line + "\n") == []
