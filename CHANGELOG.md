# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-28

### Added

- Parser for the five cron time fields with Vixie cron / cronie semantics:
  lists, ranges, steps, month and weekday names, `@` keywords.
- 19 rules (CL001-CL203): syntax and range errors, never-running schedules,
  missing user field and missing trailing newline, unescaped `%`, the
  day-of-month/day-of-week OR pitfall, `* <hour>` schedules, oversized steps,
  relative commands, `sudo`, duplicates, cron.d file names, every-minute jobs,
  PATH and MAILTO hints, optional command existence checks.
- `crontab-lint` CLI with text and JSON output, `--fail-on`, `--min-severity`,
  `--ignore`, `--system`/`--user` and directory expansion.

[Unreleased]: https://github.com/thanhan92f1/crontab-lint/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/thanhan92f1/crontab-lint/releases/tag/v0.1.0
