# crontab-lint

[![CI](https://github.com/thanhan92f1/crontab-lint/actions/workflows/ci.yml/badge.svg)](https://github.com/thanhan92f1/crontab-lint/actions/workflows/ci.yml)

Lint crontab files before cron silently does something you did not mean:
an entry that can never run, a `%` that truncates your command, a job that
fires sixty times an hour, or a last line cron ignores because it has no
newline.

Works on user crontabs (`crontab -l`), `/etc/crontab` and `/etc/cron.d/*`
(system format with a user field), follows Vixie cron / cronie semantics and
has no runtime dependencies.

```console
$ crontab-lint backups.cron
backups.cron:3: CL103 warning: minute is '*' and hour is '3': this runs every minute of those hours; use '0' to run once per hour
backups.cron:4: CL004 error: day-of-month '31' never occurs in month(s) '2'; this entry will never run
backups.cron:6: CL101 warning: unescaped '%' is turned into a newline by cron and the rest becomes stdin; write '\%' (e.g. date +\%F)
1 error(s), 2 warning(s), 0 info
```

## Install

Python 3.10 or newer:

```sh
pipx install git+https://github.com/thanhan92f1/crontab-lint@v0.1.0
# or download the wheel from the releases page and
pip install crontab_lint-0.1.0-py3-none-any.whl
```

## Usage

```sh
crontab -l | crontab-lint                 # your own crontab, from stdin
crontab-lint /etc/crontab /etc/cron.d     # system files; directories are expanded
crontab-lint --system jobs.cron           # force system format (user field)
crontab-lint --format json deploy/cron/*  # machine readable
crontab-lint --fail-on error ...          # only errors fail the run
crontab-lint --ignore CL202,CL203 ...     # silence rules
crontab-lint --check-commands /etc/cron.d # also check that absolute commands exist and are executable
crontab-lint --list-rules
```

The format is guessed from the path: `/etc/crontab` and files in a `cron.d`
directory are system format, everything else user format.

Exit status: `0` nothing at or above `--fail-on` (default `warning`),
`1` findings, `2` usage or I/O error.

## Rules

| Code | Severity | Check |
| --- | --- | --- |
| CL001 | error | wrong number of fields / missing command |
| CL002 | error | invalid time field (out of range, reversed range, step 0, bad name) |
| CL003 | error | unknown `@keyword` (only `@reboot`, `@yearly`, `@annually`, `@monthly`, `@weekly`, `@daily`, `@midnight`, `@hourly`) |
| CL004 | error | schedule can never run (`0 0 31 2 *`, `30 feb`, 31st in 30-day months) |
| CL005 | error | system crontab line without a user field |
| CL006 | error | last line has no trailing newline (cron ignores it) |
| CL007 | error | malformed environment assignment |
| CL101 | warning | unescaped `%` in the command (cron turns it into a newline) |
| CL102 | warning | day-of-month and day-of-week both restricted: cron runs when **either** matches |
| CL103 | warning | minute is `*` while the hour is restricted (`* 3 * * *` runs 60 times) |
| CL104 | warning | step larger than the field range (`*/90` minutes only matches minute 0) |
| CL105 | warning | relative command path (cron runs from the home directory) |
| CL106 | warning | `sudo`/`doas` in a crontab |
| CL107 | warning | absolute command missing or not executable (`--check-commands`) |
| CL108 | warning | cron.d file name with a dot or other characters run-parts/cron ignore |
| CL109 | warning | duplicate schedule and command |
| CL201 | info | runs every minute |
| CL202 | info | no `PATH=` and the command is not an absolute path |
| CL203 | info | `MAILTO=""` and output not redirected: failures vanish |

## Library

```python
from crontab_lint import lint_text, Options

for finding in lint_text(open("/etc/crontab").read(), "/etc/crontab", Options()):
    print(finding.line, finding.code, finding.severity.value, finding.message)
```

## License

[MIT](LICENSE)
