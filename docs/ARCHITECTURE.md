# Architecture

QueryCraft is a small, complete SQL stack: a from-scratch engine, an HTTP service and a browser workbench. This document explains how the pieces fit together, why they are built this way, and what the tradeoffs cost.

## Goals and non-goals

Goals:

- Show the full lifecycle of a query: lex, parse, plan, execute, report.
- Keep each stage independently testable and easy to read.
- Produce real execution details instead of decorative metrics.
- Provide a usable UI that makes storage and indexing behavior visible.

Non-goals:

- Competing with a production database on features, concurrency or durability.
- Distributed execution, replication or transactions.
- Full SQL compatibility.

## System overview

```
Browser (React + Monaco)
   |
   |  fetch /api/*
   v
Vite proxy  -->  FastAPI (backend/)
                   |
                   |  Database.execute(sql)
                   v
             tokenize --> parse --> plan --> execute
                   |         |        |        |
                   |         |        |        +--> JsonStorage (data/*.json)
                   |         |        |        +--> IndexManager (in-memory)
                   |         |        +--> loads table, validates, chooses access path
                   |         +--> typed AST (engine/ast_nodes.py)
                   +--> tokens
```

## Module map

| Module | Responsibility |
| --- | --- |
| `engine/tokenizer.py` | Converts SQL text into tokens: keywords, identifiers, numbers, strings, operators and symbols. |
| `engine/ast_nodes.py` | Frozen dataclasses for statements and expressions. |
| `engine/parser.py` | Recursive-descent parser that produces a typed AST and reports syntax errors with context. |
| `engine/types.py` | Column model, identifier rules, schema validation, strict type coercion, row normalization and primary-key checks. |
| `engine/errors.py` | `EngineError(code, message)` and the concrete engine error types. |
| `engine/storage.py` | `Table` model plus the `Storage` interface and `JsonStorage` implementation. |
| `engine/index.py` | `PrimaryKeyIndex` and `IndexManager`, which rebuild indexes from storage and refresh them after writes. |
| `engine/planner.py` | Validates a statement, loads its table, builds `QueryPlan` steps and selects an access path. |
| `engine/executor.py` | Executes a plan, applies filters, sorting and limits, and returns `QueryResult` with `ExecutionDetails`. |
| `engine/database.py` | Public facade over parse, plan, execute and index refresh, plus table introspection. |
| `backend/main.py` | FastAPI app factory, routes, CORS and the engine-error handler. |
| `backend/schemas.py` | Pydantic request and response models. |
| `backend/service.py` | Thin adapter between the API models and `Database`. |
| `frontend/src/api/client.ts` | Typed `fetch` wrapper and `ApiError` mapping. |
| `frontend/src/App.tsx` | Loads database metadata, owns query state and wires the UI together. |
| `frontend/src/components/` | Editor, explorer, results, execution details, status bar, error banner and top bar. |

## Request lifecycle

A `SELECT * FROM students WHERE id = 2;` request travels through these steps:

1. `POST /api/query` validates the body with Pydantic and calls `DatabaseService.execute`.
2. `Database.execute` tokenizes and parses the SQL. Parse failures become `SqlSyntaxError` with code `SYNTAX_ERROR`.
3. `plan_statement` loads the table from storage, validates every referenced column and every literal, and builds the plan. The plan holds the loaded `Table` so the executor does not read the same file twice.
4. The planner inspects the `WHERE` tree for a primary-key equality inside an `AND` chain. If it finds one, the access path becomes a primary-key lookup. Otherwise it is a full scan.
5. `execute_plan` performs the access, applies the remaining filter, sorts, limits and projects. It records executor duration, plan steps, rows scanned and the index label.
6. After a write (`CREATE`, `INSERT`, `UPDATE`, `DELETE`), `Database` refreshes the table's in-memory index.
7. `DatabaseService` converts the result into `QueryResponse`; the frontend renders rows and execution details.

## Storage

Tables live in `data/<table>.json` by default. Each file has this shape:

```json
{
  "schema": {
    "columns": [
      { "name": "id", "type": "INTEGER", "primary_key": true },
      { "name": "name", "type": "TEXT", "primary_key": false }
    ]
  },
  "rows": [
    { "id": 1, "name": "Ada Lovelace" }
  ]
}
```

Durability properties:

- Writes go to a temporary file in the same directory, are flushed and `fsync`-ed, then moved into place with `os.replace`, so readers never see a half-written file.
- Every load re-validates the schema and normalizes every row, so corrupt or hand-edited files fail with a structured engine error instead of leaking invalid data into results.
- Table names are validated identifiers, so path traversal is not possible through the SQL surface.
- JSON is human-readable and git-friendly, which is useful for a demo repository.

There is no locking. The engine assumes a single writer process.

## Planning and indexes

`IndexManager` holds one `PrimaryKeyIndex` per table: a dictionary from primary-key value to row position. Indexes are derived data:

- `Database.__init__` calls `rebuild_all()`, scanning the data directory once.
- Every successful write triggers `refresh(table)` for that table.
- `get(table)` can lazily rebuild a missing index.

The planner only uses an index for equality on the primary key, for example `id = 2` or `active = TRUE AND id = 2`. The detection walks through nested `AND` nodes. `OR`, `NOT` and range comparisons do not select an index because the simple index cannot prove the result set without scanning anyway.

Execution details are intentionally concrete:

| Field | Meaning |
| --- | --- |
| `duration_ms` | Time spent inside `execute_plan`, rounded to three decimals. Parsing and planning are excluded. |
| `plan_steps` | The ordered, human-readable steps produced by the planner. |
| `rows_scanned` | Rows examined before filtering: `1` for a found index probe, `0` when the key is absent, and the table row count for a full scan. `CREATE` and `INSERT` report `0`. |
| `index_used` | `"PRIMARY KEY (column)"` for an index probe, otherwise `null`. |

A primary-key lookup still applies the rest of the `WHERE` clause. For example, `id = 2 AND gpa > 3.9` scans one row and filters it.

## Error model

All engine failures derive from `EngineError` and carry a stable `code` and a human-readable `message`:

| Code | Raised when |
| --- | --- |
| `SYNTAX_ERROR` | Tokenizer or parser cannot understand the statement. |
| `TABLE_NOT_FOUND` | A statement or REST call references a missing table. |
| `TABLE_EXISTS` | `CREATE TABLE` targets an existing table. |
| `INVALID_IDENTIFIER` | A table or column name breaks the identifier rules. |
| `SCHEMA_ERROR` | Invalid schema, duplicate columns, malformed row or unsupported operation. |
| `UNKNOWN_COLUMN` | A statement references a column the table does not have. |
| `TYPE_MISMATCH` | A literal does not match the column type, or a primary key is not positive. |
| `DUPLICATE_PRIMARY_KEY` | A write would create two rows with the same primary key. |
| `STORAGE_ERROR` | A table file is missing data or contains invalid JSON. |

The API maps `EngineError` to HTTP 400 with `{ "ok": false, "error": { "code", "message" } }`. The REST schema and row endpoints return HTTP 404 for unknown tables, and Pydantic returns HTTP 422 for an invalid request body.

## Frontend

The UI is deliberately small and typed:

- `QueryState` is a discriminated union: `idle`, `loading`, `success`, `empty` or `error`. Impossible combinations (for example, an error with rows) cannot be represented.
- `api/client.ts` centralizes fetch, JSON parsing and error mapping. Components never handle raw HTTP.
- Monaco is bundled locally with only the SQL language and a local editor worker. `SqlEditor` is lazy-loaded, so the initial JS bundle is about 152 kB and Monaco loads as a separate chunk.
- On startup `App` calls `/api/health`, then `/api/tables`, then one schema request per table. Writes trigger a metadata refresh; reads do not.
- `Ctrl+Enter` runs the current query.
- Vite binds to `127.0.0.1` and proxies `/api` to the backend in both dev and preview.

## Key decisions and tradeoffs

| Decision | Why | Cost |
| --- | --- | --- |
| Custom engine instead of SQLite | The point is to demonstrate parsing, planning, execution and indexing end to end. | Far fewer features and no production hardening. |
| JSON files with atomic replace | Transparent, portable, easy to inspect and test. | Whole-table rewrites, no partial updates, no concurrent writers. |
| In-memory indexes rebuilt at startup | Keeps JSON as the single source of truth and avoids a second file format. | Startup cost grows with database size; memory grows with rows. |
| Load a table per query | Simple and correct for a demo-sized dataset. | No page-level I/O, predicate pushdown or column pruning. |
| Strict typing and one integer primary key | Makes validation, indexing and auto-increment predictable. | No nullable columns, composite keys or flexible schemas. |
| Case-sensitive identifiers | Column lookups are direct dictionary keys; behavior is explicit. | Users must match the declared case exactly. |
| Single statement per request | Keeps the parser and the API contract simple. | No scripts, transactions or multi-statement tools. |
| Execution metrics from the real path | The UI shows what actually happened, not a mock. | Metrics are limited to what this executor can observe. |
| Monaco bundled locally | Works offline and avoids a CDN dependency. | A large lazy chunk that must be downloaded on first editor use. |

## Testing strategy

- **Engine and API tests** (`tests/`): tokenizer, parser, storage, executor, index and FastAPI behavior, including error codes and HTTP status mapping. 111 tests.
- **Frontend unit and component tests** (`frontend/src/**/*.test.tsx`): API client error mapping, explorer states, results/execution rendering, and `App` flows such as run, refresh, Ctrl+Enter and offline handling. 21 tests.
- **End-to-end tests** (`frontend/e2e/querycraft.spec.ts`): Playwright drives a real browser against uvicorn plus a production preview build. It covers create/insert/select, primary-key index usage and engine error display. 3 tests.
- **Screenshot capture** (`frontend/e2e/screenshots.spec.ts`) is opt-in via `CAPTURE_SCREENSHOTS=1` and regenerates the images in `docs/screenshots/`.

Not covered: concurrent writers, crash injection during writes, very large datasets, cross-browser rendering and automated accessibility audits.

## Extensibility roadmap

1. Statement splitting and transactions on top of the existing `Storage` interface.
2. Secondary and range indexes, plus planner rules for them.
3. Joins and aggregates: new AST nodes, planner stages and executor operators.
4. Column pruning and predicate pushdown before loading full tables.
5. A write-ahead log or an embedded store as an alternative `Storage` implementation.
6. Authentication and multiple named databases.
7. Virtualized result tables for large outputs.
