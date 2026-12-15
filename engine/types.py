from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from engine.errors import (
    DuplicatePrimaryKeyError,
    InvalidIdentifierError,
    SchemaError,
    TypeMismatchError,
)

DATA_TYPES = ("INTEGER", "FLOAT", "TEXT", "BOOLEAN")
MAX_IDENTIFIER_LENGTH = 64

_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class Column:
    name: str
    data_type: str
    primary_key: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "type": self.data_type,
            "primary_key": self.primary_key,
        }


def validate_identifier(kind: str, name: object) -> None:
    if (
        not isinstance(name, str)
        or len(name) > MAX_IDENTIFIER_LENGTH
        or not _IDENTIFIER_PATTERN.match(name)
    ):
        raise InvalidIdentifierError(kind, name)


def validate_schema(columns: Sequence[Column]) -> None:
    if not columns:
        raise SchemaError("a table needs at least one column")

    seen_names: set[str] = set()
    primary_keys: list[Column] = []

    for column in columns:
        validate_identifier("column", column.name)
        if column.data_type not in DATA_TYPES:
            raise SchemaError(
                f"column '{column.name}' has unknown type '{column.data_type}'"
            )

        normalised = column.name.lower()
        if normalised in seen_names:
            raise SchemaError(f"duplicate column name '{column.name}'")
        seen_names.add(normalised)

        if column.primary_key:
            primary_keys.append(column)

    if len(primary_keys) != 1:
        raise SchemaError("a table must have exactly one primary key")

    if primary_keys[0].data_type != "INTEGER":
        raise SchemaError("a primary key column must be INTEGER")


def coerce_value(column: Column, value: object) -> object:
    data_type = column.data_type

    if data_type == "INTEGER":
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeMismatchError(column.name, "INTEGER", value)
        if column.primary_key and value < 1:
            raise TypeMismatchError(
                column.name, "a positive INTEGER primary key", value
            )
        return value

    if data_type == "FLOAT":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeMismatchError(column.name, "FLOAT", value)
        return float(value)

    if data_type == "TEXT":
        if not isinstance(value, str):
            raise TypeMismatchError(column.name, "TEXT", value)
        return value

    if data_type == "BOOLEAN":
        if not isinstance(value, bool):
            raise TypeMismatchError(column.name, "BOOLEAN", value)
        return value

    raise SchemaError(f"column '{column.name}' has unknown type '{data_type}'")


def normalize_row(
    columns: Sequence[Column], row: dict[str, object]
) -> dict[str, object]:
    expected = {column.name for column in columns}

    unknown = set(row) - expected
    if unknown:
        raise SchemaError(f"row has unknown column(s): {', '.join(sorted(unknown))}")

    missing = expected - set(row)
    if missing:
        raise SchemaError(f"row is missing column(s): {', '.join(sorted(missing))}")

    return {column.name: coerce_value(column, row[column.name]) for column in columns}


def check_primary_keys(
    columns: Sequence[Column], rows: Sequence[dict[str, object]]
) -> None:
    primary_key = next(column for column in columns if column.primary_key)
    seen: set[object] = set()

    for row in rows:
        value = row[primary_key.name]
        if value in seen:
            raise DuplicatePrimaryKeyError(primary_key.name, value)
        seen.add(value)
