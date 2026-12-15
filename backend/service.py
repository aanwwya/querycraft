from __future__ import annotations

from backend.schemas import ExecutionDetailsResponse, QueryResponse
from engine.database import Database


class DatabaseService:
    def __init__(self, database: Database) -> None:
        self._database = database

    def execute(self, sql: str) -> QueryResponse:
        result = self._database.execute(sql)
        return QueryResponse(
            statement_type=result.statement_type,
            columns=result.columns,
            rows=result.rows,
            row_count=result.row_count,
            message=result.message,
            execution=ExecutionDetailsResponse(
                duration_ms=result.execution.duration_ms,
                plan_steps=list(result.execution.plan_steps),
                rows_scanned=result.execution.rows_scanned,
                index_used=result.execution.index_used,
            ),
        )

    def list_tables(self) -> list[dict[str, object]]:
        return self._database.list_tables()

    def get_schema(self, name: str) -> dict[str, object]:
        return self._database.get_schema(name)

    def get_rows(self, name: str, limit: int, offset: int) -> dict[str, object]:
        return self._database.get_rows(name, limit=limit, offset=offset)

    def table_exists(self, name: str) -> bool:
        return self._database.storage.table_exists(name)
