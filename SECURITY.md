# Security policy

## Supported versions

Only the latest released version receives fixes.

## Reporting a vulnerability

Please do **not** open a public issue for security problems.
Report them privately through GitHub's
[private vulnerability reporting](https://github.com/thanhan92f1/crontab-lint/security/advisories/new)
("Security" tab, "Report a vulnerability").

You can expect an initial answer within a week. Please include the crontab
(redacted as needed), the command line and the output.

crontab-lint only reads files. A crash or hang on crafted input, or a check
that silently passes a broken crontab, is considered a security issue.
