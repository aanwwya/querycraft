from __future__ import annotations

from dataclasses import dataclass
from typing import Union


@dataclass(frozen=True)
class Literal:
    value: object
    kind: str


@dataclass(frozen=True)
class Comparison:
    column: str
    operator: str
    value: Literal


@dataclass(frozen=True)
class Logical:
    operator: str
    left: Expression
    right: Expression


@dataclass(frozen=True)
class Not:
    operand: Expression


Expression = Union[Comparison, Logical, Not]


@dataclass(frozen=True)
class ColumnDefinition:
    name: str
    data_type: str
    primary_key: bool = False


@dataclass(frozen=True)
class OrderBy:
    column: str
    descending: bool = False


@dataclass(frozen=True)
class CreateTable:
    table: str
    columns: tuple[ColumnDefinition, ...]


@dataclass(frozen=True)
class Insert:
    table: str
    columns: tuple[str, ...] | None
    rows: tuple[tuple[Literal, ...], ...]


@dataclass(frozen=True)
class Select:
    table: str
    columns: tuple[str, ...]
    where: Expression | None = None
    order_by: OrderBy | None = None
    limit: int | None = None


@dataclass(frozen=True)
class Assignment:
    column: str
    value: Literal


@dataclass(frozen=True)
class Update:
    table: str
    assignments: tuple[Assignment, ...]
    where: Expression | None = None


@dataclass(frozen=True)
class Delete:
    table: str
    where: Expression | None = None


Statement = Union[CreateTable, Insert, Select, Update, Delete]
