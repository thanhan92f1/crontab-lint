"""Parsing of the five cron time fields (Vixie cron / cronie semantics)."""

from __future__ import annotations

from dataclasses import dataclass

MONTH_NAMES = {
    name: i + 1
    for i, name in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    )
}
DOW_NAMES = {name: i for i, name in enumerate(["sun", "mon", "tue", "wed", "thu", "fri", "sat"])}


@dataclass(frozen=True)
class FieldSpec:
    name: str
    low: int
    high: int
    names: dict[str, int]


FIELDS = (
    FieldSpec("minute", 0, 59, {}),
    FieldSpec("hour", 0, 23, {}),
    FieldSpec("day-of-month", 1, 31, {}),
    FieldSpec("month", 1, 12, MONTH_NAMES),
    FieldSpec("day-of-week", 0, 7, DOW_NAMES),
)

SPECIAL = {
    "@reboot": None,
    "@yearly": ("0", "0", "1", "1", "*"),
    "@annually": ("0", "0", "1", "1", "*"),
    "@monthly": ("0", "0", "1", "*", "*"),
    "@weekly": ("0", "0", "*", "*", "0"),
    "@daily": ("0", "0", "*", "*", "*"),
    "@midnight": ("0", "0", "*", "*", "*"),
    "@hourly": ("0", "*", "*", "*", "*"),
}


class FieldError(ValueError):
    """A cron field could not be parsed."""


@dataclass(frozen=True)
class Field:
    """A parsed field: the set of matching values and whether it was ``*``."""

    spec: FieldSpec
    text: str
    values: frozenset[int]
    star: bool  # the field starts with "*" (unrestricted, possibly stepped)

    @property
    def unrestricted(self) -> bool:
        """True when every value of the range matches."""
        full = set(range(self.spec.low, self.spec.high + 1))
        if self.spec.name == "day-of-week":
            return set(self.values) | {0, 7} >= full and (0 in self.values or 7 in self.values)
        return set(self.values) >= full


def _number(token: str, spec: FieldSpec) -> int:
    low = token.lower()
    if low in spec.names:
        return spec.names[low]
    if not token.isdigit():
        raise FieldError(f"{spec.name}: {token!r} is not a number")
    value = int(token)
    if not spec.low <= value <= spec.high:
        raise FieldError(f"{spec.name}: {value} is outside {spec.low}-{spec.high}")
    return value


def parse_field(text: str, spec: FieldSpec) -> Field:
    """Parse one field such as ``*/15``, ``1-5`` or ``mon,wed,fri``."""
    if text == "":
        raise FieldError(f"{spec.name}: empty field")
    values: set[int] = set()
    for part in text.split(","):
        if part == "":
            raise FieldError(f"{spec.name}: empty list element in {text!r}")
        rng, slash, step_text = part.partition("/")
        if slash:
            if not step_text.isdigit():
                raise FieldError(f"{spec.name}: bad step {step_text!r}")
            step = int(step_text)
            if step == 0:
                raise FieldError(f"{spec.name}: step must not be 0")
        else:
            step = 1
        if rng == "*":
            start, end = spec.low, spec.high
        elif "-" in rng:
            a, _, b = rng.partition("-")
            start, end = _number(a, spec), _number(b, spec)
            if start > end:
                raise FieldError(f"{spec.name}: range {rng!r} is reversed")
        else:
            start = _number(rng, spec)
            # "5/10" means "5-max/10" in cronie; plain "5" is just 5.
            end = spec.high if slash else start
        values.update(range(start, end + 1, step))
    return Field(spec=spec, text=text, values=frozenset(values), star=text.startswith("*"))


def parse_schedule(parts: tuple[str, ...] | list[str]) -> tuple[Field, ...]:
    """Parse the five time fields."""
    if len(parts) != 5:
        raise FieldError(f"expected 5 time fields, got {len(parts)}")
    return tuple(parse_field(p, s) for p, s in zip(parts, FIELDS, strict=True))
