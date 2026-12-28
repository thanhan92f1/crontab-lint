import io
import json
from pathlib import Path

import pytest

from crontab_lint import __version__
from crontab_lint.cli import main

FIX = Path(__file__).parent / "fixtures"


def test_clean_exit_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(FIX / "good.crontab")]) == 0
    assert capsys.readouterr().out == ""


def test_bad_exit_one(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(FIX / "bad.crontab")]) == 1
    out = capsys.readouterr()
    assert "CL004 error" in out.out
    assert "error(s)" in out.err


def test_fail_on_and_ignore() -> None:
    assert main(["--fail-on", "never", str(FIX / "bad.crontab")]) == 0
    assert main(["--user", "--fail-on", "info", str(FIX / "no-newline.crontab")]) == 1
    assert main(["--ignore", "CL006", str(FIX / "no-newline.crontab")]) == 0


def test_json(capsys: pytest.CaptureFixture[str]) -> None:
    main(["--format", "json", "--min-severity", "error", str(FIX / "bad.crontab")])
    data = json.loads(capsys.readouterr().out)
    assert data["version"] == __version__
    assert {f["severity"] for f in data["findings"]} == {"error"}


def test_directory_and_stdin(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert main([str(FIX / "cron.d")]) == 1
    assert "CL108" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", io.StringIO("0 1 * * * /bin/true\n"))
    assert main([]) == 0


def test_missing_file(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(FIX / "does-not-exist")]) == 2


def test_list_rules(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--list-rules"]) == 0
    assert "CL101" in capsys.readouterr().out


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out
