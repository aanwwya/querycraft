from __future__ import annotations

from dataclasses import dataclass

from engine.ast_nodes import (
    Comparison,
    CreateTable,
    Delete,
    Expression,
    Insert,
    Literal,
    Logical,
    Not,
    Select,
    Statement,
    Update,
)
from engine.errors import SchemaError, TableExistsError, UnknownColumnError
from engine.storage import Storage, Table
from engine.types import Column, coerce_value, validate_schema


@dataclass(frozen=True)
class QueryPlan:
    statement: Statement
    table: Table | None
    steps: tuple[str, ...]
    access_path: str
    index_used: str | None = None
    index_value: object | None = None


def plan_statement(statement: Statement, storage: Storage) -> QueryPlan:
    if isinstance(statement, CreateTable):
        return _plan_create_table(statement, storage)
    if isinstance(statement, Insert):
        return _plan_insert(statement, storage)
    if isinstance(statement, Select):
        return _plan_select(statement, storage)
    if isinstance(statement, Update):
        return _plan_update(statement, storage)
    if isinstance(statement, Delete):
        return _plan_delete(statement, storage)
    raise SchemaError("unsupported statement")


def _plan_create_table(statement: CreateTable, storage: Storage) -> QueryPlan:
    if storage.table_exists(statement.table):
        raise TableExistsError(statement.table)

    validate_schema(
        [
            Column(column.name, column.data_type, column.primary_key)
            for column in statement.columns
        ]
    )

    return QueryPlan(
        statement=statement,
        table=None,
        steps=("validate schema", f"create table '{statement.table}'"),
        access_path="create table",
    )


def _plan_insert(statement: Insert, storage: Storage) -> QueryPlan:
    table = storage.load_table(statement.table)
    columns = _columns_by_name(table)

    if statement.columns is None:
        for values in statement.rows:
            if len(values) != len(table.columns):
                raise SchemaError(
                    f"expected {len(table.columns)} values per row "
                    f"but got {len(values)}"
                )
            for column, literal in zip(table.columns, values):
                coerce_value(column, literal.value)
    else:
        if len(set(statement.columns)) != len(statement.columns):
            raise SchemaError("insert column list contains duplicates")
        for name in statement.columns:
            if name not in columns:
                raise UnknownColumnError(name, table.name)
        for values in statement.rows:
            if len(values) != len(statement.columns):
                raise SchemaError(
                    f"expected {len(statement.columns)} values per row "
                    f"but got {len(values)}"
                )
            for name, literal in zip(statement.columns, values):
                coerce_value(columns[name], literal.value)

    return QueryPlan(
        statement=statement,
        table=table,
        steps=(
            "validate statement",
            f"load table '{table.name}'",
            f"insert {len(statement.rows)} row(s)",
        ),
        access_path="insert",
    )


def _plan_select(statement: Select, storage: Storage) -> QueryPlan:
    table = storage.load_table(statement.table)
    columns = _columns_by_name(table)

    if statement.columns != ("*",):
        for name in statement.columns:
            if name not in columns:
                raise UnknownColumnError(name, table.name)

    if statement.where is not None:
        _validate_expression(statement.where, table)

    if statement.order_by is not None and statement.order_by.column not in columns:
        raise UnknownColumnError(statement.order_by.column, table.name)

    access_path, index_used, index_value, access_step = _plan_access(
        statement.where, table
    )

    steps = ["validate statement", f"load table '{table.name}'", access_step]
    if statement.where is not None:
        steps.append("apply filter")
    if statement.order_by is not None:
        direction = "DESC" if statement.order_by.descending else "ASC"
        steps.append(f"sort by {statement.order_by.column} {direction}")
    if statement.limit is not None:
        steps.append(f"limit {statement.limit}")
    steps.append("project columns")

    return QueryPlan(
        statement=statement,
        table=table,
        steps=tuple(steps),
        access_path=access_path,
        index_used=index_used,
        index_value=index_value,
    )


def _plan_update(statement: Update, storage: Storage) -> QueryPlan:
    table = storage.load_table(statement.table)
    columns = _columns_by_name(table)

    assigned: set[str] = set()
    for assignment in statement.assignments:
        if assignment.column not in columns:
            raise UnknownColumnError(assignment.column, table.name)
        if assignment.column in assigned:
            raise SchemaError(
                f"column '{assignment.column}' is assigned more than once"
            )
        assigned.add(assignment.column)
        coerce_value(columns[assignment.column], assignment.value.value)

    if statement.where is not None:
        _validate_expression(statement.where, table)

    access_path, index_used, index_value, access_step = _plan_access(
        statement.where, table
    )

    steps = ["validate statement", f"load table '{table.name}'", access_step]
    if statement.where is not None:
        steps.append("apply filter")
    steps.append(f"update {len(statement.assignments)} column(s)")

    return QueryPlan(
        statement=statement,
        table=table,
        steps=tuple(steps),
        access_path=access_path,
        index_used=index_used,
        index_value=index_value,
    )


def _plan_delete(statement: Delete, storage: Storage) -> QueryPlan:
    table = storage.load_table(statement.table)

    if statement.where is not None:
        _validate_expression(statement.where, table)

    access_path, index_used, index_value, access_step = _plan_access(
        statement.where, table
    )

    steps = ["validate statement", f"load table '{table.name}'", access_step]
    if statement.where is not None:
        steps.append("apply filter")
    steps.append("delete matching rows")

    return QueryPlan(
        statement=statement,
        table=table,
        steps=tuple(steps),
        access_path=access_path,
        index_used=index_used,
        index_value=index_value,
    )


def _plan_access(
    where: Expression | None, table: Table
) -> tuple[str, str | None, object | None, str]:
    if where is not None:
        primary_key = _primary_key(table)
        literal = _find_primary_key_literal(where, primary_key.name)
        if literal is not None:
            coerce_value(primary_key, literal.value)
            return (
                "primary key lookup",
                f"PRIMARY KEY ({primary_key.name})",
                literal.value,
                f"primary key lookup on '{primary_key.name}'",
            )
    return ("full scan", None, None, "full scan")


def _find_primary_key_literal(
    expression: Expression, column_name: str
) -> Literal | None:
    if isinstance(expression, Comparison):
        if expression.column == column_name and expression.operator == "=":
            return expression.value
        return None

    if isinstance(expression, Logical) and expression.operator == "AND":
        left = _find_primary_key_literal(expression.left, column_name)
        if left is not None:
            return left
        return _find_primary_key_literal(expression.right, column_name)

    return None


def _columns_by_name(table: Table) -> dict[str, Column]:
    return {column.name: column for column in table.columns}


def _primary_key(table: Table) -> Column:
    return next(column for column in table.columns if column.primary_key)


def _validate_expression(expression: Expression, table: Table) -> None:
    if isinstance(expression, Comparison):
        column = _require_column(table, expression.column)
        coerce_value(column, expression.value.value)
    elif isinstance(expression, Logical):
        _validate_expression(expression.left, table)
        _validate_expression(expression.right, table)
    elif isinstance(expression, Not):
        _validate_expression(expression.operand, table)
    else:
        raise SchemaError("unsupported expression")


def _require_column(table: Table, name: str) -> Column:
    for column in table.columns:
        if column.name == name:
            return column
    raise UnknownColumnError(name, table.name)
