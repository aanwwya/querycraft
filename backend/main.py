from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.schemas import (
    ColumnResponse,
    ErrorDetail,
    ErrorResponse,
    HealthResponse,
    QueryRequest,
    QueryResponse,
    TableRowsResponse,
    TableSchemaResponse,
    TableSummaryResponse,
)
from backend.service import DatabaseService
from engine.database import Database
from engine.errors import EngineError


def create_app(data_dir: str | Path | None = None) -> FastAPI:
    location = data_dir or os.environ.get("QUERYCRAFT_DATA_DIR", "data")
    service = DatabaseService(Database.from_data_dir(location))

    app = FastAPI(title="QueryCraft API", version="0.1.0")
    app.state.service = service

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(EngineError)
    async def handle_engine_error(request: Request, error: EngineError) -> JSONResponse:
        payload = ErrorResponse(
            error=ErrorDetail(code=error.code, message=error.message)
        )
        return JSONResponse(status_code=400, content=payload.model_dump())

    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok", tables=len(service.list_tables()))

    @app.post("/api/query", response_model=QueryResponse)
    def run_query(request: QueryRequest) -> QueryResponse:
        return service.execute(request.sql)

    @app.get("/api/tables", response_model=list[TableSummaryResponse])
    def list_tables() -> list[TableSummaryResponse]:
        return [TableSummaryResponse(**table) for table in service.list_tables()]

    @app.get("/api/tables/{name}", response_model=TableSchemaResponse)
    def get_schema(name: str) -> TableSchemaResponse:
        if not service.table_exists(name):
            raise HTTPException(
                status_code=404, detail=f"table '{name}' does not exist"
            )
        schema = service.get_schema(name)
        return TableSchemaResponse(
            name=schema["name"],
            columns=[ColumnResponse(**column) for column in schema["columns"]],
            row_count=schema["row_count"],
        )

    @app.get("/api/tables/{name}/rows", response_model=TableRowsResponse)
    def get_rows(
        name: str,
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
    ) -> TableRowsResponse:
        if not service.table_exists(name):
            raise HTTPException(
                status_code=404, detail=f"table '{name}' does not exist"
            )
        rows = service.get_rows(name, limit=limit, offset=offset)
        return TableRowsResponse(
            name=rows["name"],
            columns=rows["columns"],
            rows=rows["rows"],
            total=rows["total"],
            limit=rows["limit"],
            offset=rows["offset"],
        )

    return app


app = create_app()
