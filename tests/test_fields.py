import pytest

from crontab_lint import FieldError, parse_field, parse_schedule
from crontab_lint.fields import FIELDS

MINUTE, HOUR, DOM, MONTH, DOW = FIELDS


@pytest.mark.parametrize(
    ("text", "spec", "expected"),
    [
        ("*", HOUR, set(range(24))),
        ("*/15", MINUTE, {0, 15, 30, 45}),
        ("1-5", DOW, {1, 2, 3, 4, 5}),
        ("mon-fri", DOW, {1, 2, 3, 4, 5}),
        ("SUN,sat", DOW, {0, 6}),
        ("jan,jul-sep", MONTH, {1, 7, 8, 9}),
        ("10-20/5", MINUTE, {10, 15, 20}),
        ("5/20", MINUTE, {5, 25, 45}),
        ("7", DOW, {7}),
    ],
)
def test_parse_field(text: str, spec: object, expected: set[int]) -> None:
    assert set(parse_field(text, spec).values) == expected  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("text", "spec", "msg"),
    [
        ("60", MINUTE, "outside 0-59"),
        ("0", DOM, "outside 1-31"),
        ("5-1", HOUR, "reversed"),
        ("*/0", MINUTE, "step must not be 0"),
        ("*/x", MINUTE, "bad step"),
        ("1,,2", MINUTE, "empty list element"),
        ("", MINUTE, "empty field"),
        ("foo", MONTH, "not a number"),
    ],
)
def test_parse_field_errors(text: str, spec: object, msg: str) -> None:
    with pytest.raises(FieldError, match=msg):
        parse_field(text, spec)  # type: ignore[arg-type]


def test_unrestricted() -> None:
    assert parse_field("*", DOW).unrestricted
    assert parse_field("0-6", DOW).unrestricted
    assert not parse_field("1-5", DOW).unrestricted
    assert parse_field("*/1", MINUTE).unrestricted


def test_parse_schedule_length() -> None:
    with pytest.raises(FieldError, match="expected 5"):
        parse_schedule(["*", "*"])
