from __future__ import annotations

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    sql: str = Field(min_length=1)


class ExecutionDetailsResponse(BaseModel):
    duration_ms: float
    plan_steps: list[str]
    rows_scanned: int
    index_used: str | None


class QueryResponse(BaseModel):
    ok: bool = True
    statement_type: str
    columns: list[str]
    rows: list[dict]
    row_count: int
    message: str
    execution: ExecutionDetailsResponse


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    ok: bool = False
    error: ErrorDetail


class TableSummaryResponse(BaseModel):
    name: str
    row_count: int
    column_count: int


class ColumnResponse(BaseModel):
    name: str
    type: str
    primary_key: bool


class TableSchemaResponse(BaseModel):
    name: str
    columns: list[ColumnResponse]
    row_count: int


class TableRowsResponse(BaseModel):
    name: str
    columns: list[str]
    rows: list[dict]
    total: int
    limit: int
    offset: int


class HealthResponse(BaseModel):
    status: str
    tables: int
