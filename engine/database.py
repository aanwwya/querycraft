from __future__ import annotations

from pathlib import Path

from engine.ast_nodes import CreateTable, Delete, Insert, Update
from engine.errors import SqlSyntaxError
from engine.executor import QueryResult, execute_plan
from engine.index import IndexManager
from engine.parser import ParseError, parse
from engine.planner import plan_statement
from engine.storage import JsonStorage, Storage, Table


class Database:
    def __init__(self, storage: Storage) -> None:
        self._storage = storage
        self._indexes = IndexManager(storage)
        self._indexes.rebuild_all()

    @classmethod
    def from_data_dir(cls, data_dir: str | Path) -> Database:
        return cls(JsonStorage(data_dir))

    @property
    def storage(self) -> Storage:
        return self._storage

    def execute(self, sql: str) -> QueryResult:
        try:
            statement = parse(sql)
        except (ParseError, ValueError) as error:
            raise SqlSyntaxError(str(error)) from error

        plan = plan_statement(statement, self._storage)
        result = execute_plan(plan, self._storage, self._indexes)

        if isinstance(statement, (CreateTable, Insert, Update, Delete)):
            self._indexes.refresh(statement.table)

        return result

    def list_tables(self) -> list[dict[str, object]]:
        summary: list[dict[str, object]] = []
        for name in self._storage.list_tables():
            table = self._storage.load_table(name)
            summary.append(
                {
                    "name": name,
                    "row_count": len(table.rows),
                    "column_count": len(table.columns),
                }
            )
        return summary

    def get_table(self, name: str) -> Table:
        return self._storage.load_table(name)

    def get_schema(self, name: str) -> dict[str, object]:
        table = self._storage.load_table(name)
        return {
            "name": table.name,
            "columns": [column.to_dict() for column in table.columns],
            "row_count": len(table.rows),
        }

    def get_rows(
        self, name: str, limit: int = 100, offset: int = 0
    ) -> dict[str, object]:
        table = self._storage.load_table(name)
        rows = table.rows[offset : offset + limit]
        return {
            "name": table.name,
            "columns": [column.name for column in table.columns],
            "rows": rows,
            "total": len(table.rows),
            "limit": limit,
            "offset": offset,
        }
