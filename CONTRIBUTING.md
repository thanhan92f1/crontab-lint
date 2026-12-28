# Contributing

Thanks for your interest in improving crontab-lint!

* Open an issue first for larger changes.
* Rule codes are stable; never reuse a retired code.
* Every new rule needs a fixture line and a test, and an entry in the README
  table and `RULES`. Cite cron(8)/crontab(5) behaviour when relevant.

## Development

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check .
mypy
pytest --cov
```
