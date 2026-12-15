from __future__ import annotations

import time
from dataclasses import dataclass

from engine.ast_nodes import (
    Comparison,
    CreateTable,
    Delete,
    Expression,
    Insert,
    Logical,
    Not,
    Select,
    Update,
)
from engine.errors import SchemaError
from engine.index import IndexManager
from engine.planner import QueryPlan
from engine.storage import Storage, Table
from engine.types import Column, coerce_value


@dataclass(frozen=True)
class ExecutionDetails:
    duration_ms: float
    plan_steps: tuple[str, ...]
    rows_scanned: int
    index_used: str | None


@dataclass
class QueryResult:
    statement_type: str
    columns: list[str]
    rows: list[dict[str, object]]
    row_count: int
    message: str
    execution: ExecutionDetails


def execute_plan(
    plan: QueryPlan, storage: Storage, indexes: IndexManager
) -> QueryResult:
    started = time.perf_counter()
    statement = plan.statement

    if isinstance(statement, CreateTable):
        outcome = _execute_create_table(statement, storage)
    elif isinstance(statement, Insert):
        outcome = _execute_insert(plan, storage)
    elif isinstance(statement, Select):
        outcome = _execute_select(plan, indexes)
    elif isinstance(statement, Update):
        outcome = _execute_update(plan, storage, indexes)
    elif isinstance(statement, Delete):
        outcome = _execute_delete(plan, storage, indexes)
    else:
        raise SchemaError("unsupported statement")

    statement_type, columns, rows, row_count, message, rows_scanned = outcome
    duration_ms = round((time.perf_counter() - started) * 1000, 3)

    return QueryResult(
        statement_type=statement_type,
        columns=columns,
        rows=rows,
        row_count=row_count,
        message=message,
        execution=ExecutionDetails(
            duration_ms=duration_ms,
            plan_steps=plan.steps,
            rows_scanned=rows_scanned,
            index_used=plan.index_used,
        ),
    )


def _execute_create_table(statement: CreateTable, storage: Storage) -> tuple:
    storage.create_table(
        statement.table,
        [
            Column(column.name, column.data_type, column.primary_key)
            for column in statement.columns
        ],
    )
    return (
        "CREATE",
        [],
        [],
        0,
        f"table '{statement.table}' created",
        0,
    )


def _execute_insert(plan: QueryPlan, storage: Storage) -> tuple:
    table = _require_table(plan)
    statement = plan.statement
    assert isinstance(statement, Insert)

    primary_key = _primary_key(table)
    next_key = max((row[primary_key.name] for row in table.rows), default=0) + 1
    inserted: list[dict[str, object]] = []

    for values in statement.rows:
        if statement.columns is None:
            row = {
                column.name: literal.value
                for column, literal in zip(table.columns, values)
            }
        else:
            row = {
                name: literal.value
                for name, literal in zip(statement.columns, values)
            }
            if primary_key.name not in row:
                row[primary_key.name] = next_key
                next_key += 1
        inserted.append(row)

    table.rows.extend(inserted)
    storage.save_table(table)
    count = len(inserted)
    return ("INSERT", [], [], count, f"{count} row(s) inserted", 0)


def _execute_select(plan: QueryPlan, indexes: IndexManager) -> tuple:
    table = _require_table(plan)
    statement = plan.statement
    assert isinstance(statement, Select)

    columns = _columns_by_name(table)

    if plan.access_path == "primary key lookup" and plan.index_value is not None:
        position = indexes.get(table.name).lookup(plan.index_value)
        if position is None:
            rows = []
            rows_scanned = 0
        else:
            rows = [table.rows[position]]
            rows_scanned = 1
    else:
        rows = list(table.rows)
        rows_scanned = len(rows)

    if statement.where is not None:
        rows = [row for row in rows if _matches(statement.where, row, columns)]

    if statement.order_by is not None:
        order = statement.order_by
        rows.sort(key=lambda row: row[order.column], reverse=order.descending)

    if statement.limit is not None:
        rows = rows[: statement.limit]

    selected = _selected_columns(statement, table)
    projected = [{name: row[name] for name in selected} for row in rows]

    return (
        "SELECT",
        list(selected),
        projected,
        len(projected),
        f"{len(projected)} row(s) returned",
        rows_scanned,
    )


def _execute_update(
    plan: QueryPlan, storage: Storage, indexes: IndexManager
) -> tuple:
    table = _require_table(plan)
    statement = plan.statement
    assert isinstance(statement, Update)

    columns = _columns_by_name(table)

    if plan.access_path == "primary key lookup" and plan.index_value is not None:
        position = indexes.get(table.name).lookup(plan.index_value)
        positions = [] if position is None else [position]
        rows_scanned = 1 if position is not None else 0
    else:
        positions = range(len(table.rows))
        rows_scanned = len(table.rows)

    updated = 0

    for position in positions:
        row = table.rows[position]
        if statement.where is None or _matches(statement.where, row, columns):
            for assignment in statement.assignments:
                row[assignment.column] = assignment.value.value
            updated += 1

    storage.save_table(table)
    return ("UPDATE", [], [], updated, f"{updated} row(s) updated", rows_scanned)


def _execute_delete(
    plan: QueryPlan, storage: Storage, indexes: IndexManager
) -> tuple:
    table = _require_table(plan)
    statement = plan.statement
    assert isinstance(statement, Delete)

    if plan.access_path == "primary key lookup" and plan.index_value is not None:
        position = indexes.get(table.name).lookup(plan.index_value)
        rows_scanned = 1 if position is not None else 0
        if position is not None:
            columns = _columns_by_name(table)
            row = table.rows[position]
            if statement.where is None or _matches(statement.where, row, columns):
                del table.rows[position]
                removed = 1
            else:
                removed = 0
        else:
            removed = 0
    else:
        rows_scanned = len(table.rows)
        if statement.where is None:
            removed = len(table.rows)
            table.rows = []
        else:
            columns = _columns_by_name(table)
            kept = [
                row
                for row in table.rows
                if not _matches(statement.where, row, columns)
            ]
            removed = len(table.rows) - len(kept)
            table.rows = kept

    storage.save_table(table)
    return ("DELETE", [], [], removed, f"{removed} row(s) deleted", rows_scanned)


def _require_table(plan: QueryPlan) -> Table:
    if plan.table is None:
        raise SchemaError("statement requires a table")
    return plan.table


def _columns_by_name(table: Table) -> dict[str, Column]:
    return {column.name: column for column in table.columns}


def _primary_key(table: Table) -> Column:
    return next(column for column in table.columns if column.primary_key)


def _selected_columns(statement: Select, table: Table) -> tuple[str, ...]:
    if statement.columns == ("*",):
        return tuple(column.name for column in table.columns)
    return statement.columns


def _matches(
    expression: Expression, row: dict[str, object], columns: dict[str, Column]
) -> bool:
    if isinstance(expression, Logical):
        if expression.operator == "AND":
            return _matches(expression.left, row, columns) and _matches(
                expression.right, row, columns
            )
        return _matches(expression.left, row, columns) or _matches(
            expression.right, row, columns
        )

    if isinstance(expression, Not):
        return not _matches(expression.operand, row, columns)

    if isinstance(expression, Comparison):
        column = columns[expression.column]
        left = row[expression.column]
        right = coerce_value(column, expression.value.value)
        return _compare(left, expression.operator, right)

    raise SchemaError("unsupported expression")


def _compare(left: object, operator: str, right: object) -> bool:
    if operator == "=":
        return left == right
    if operator in ("!=", "<>"):
        return left != right
    if operator == "<":
        return left < right
    if operator == "<=":
        return left <= right
    if operator == ">":
        return left > right
    if operator == ">=":
        return left >= right
    raise SchemaError(f"unsupported operator '{operator}'")
