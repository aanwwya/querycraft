# QueryCraft

[![CI](https://github.com/aanwwya/querycraft/actions/workflows/ci.yml/badge.svg)](https://github.com/aanwwya/querycraft/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![React 18](https://img.shields.io/badge/react-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A SQL database engine written from scratch in Python, with a FastAPI service and a React + Monaco workbench.

QueryCraft is not a wrapper around SQLite or Postgres. It tokenizes SQL, builds a typed AST, validates and plans the statement, executes it against JSON-backed tables, and reports a real execution plan with timing, rows scanned and index usage.

![QueryCraft overview](docs/screenshots/app-overview.png)

## Highlights

- Hand-written tokenizer and recursive-descent parser with a typed AST.
- Strict schema and type validation with structured error codes.
- JSON storage with atomic writes (`tempfile` + `os.replace` + `fsync`).
- Query planner with primary-key index lookups and full-scan fallbacks.
- Execution details surfaced in the API and the UI: duration, plan steps, rows scanned, index used.
- FastAPI backend with query, schema, rows and health endpoints.
- React + TypeScript workbench with a locally bundled Monaco SQL editor, table explorer, results grid and execution tab.
- 111 Python tests, 21 frontend unit tests and 3 Playwright end-to-end tests.

## Architecture

```
SQL text
   |
   |  POST /api/query
   v
tokenizer --> parser --> planner --> executor --> QueryResult
                |           |            |
                |           |            +--> storage   (data/*.json, atomic writes)
                |           |            +--> indexes   (in-memory primary-key maps)
                |           +--> loads the table, validates, picks an access path
                +--> typed AST
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for module responsibilities, the request lifecycle, storage format, index design, tradeoffs and testing strategy.

## Requirements

- Python 3.12+
- Node.js 20.19+ (Node 22 or 24 recommended)
- npm

## Run it

Start the backend in one terminal:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

On macOS or Linux, activate with `source .venv/bin/activate` instead.

Start the frontend in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open <http://127.0.0.1:5173>. The Vite dev server proxies `/api` to `http://127.0.0.1:8000`.

Tables are stored as JSON files in `data/`. Set `QUERYCRAFT_DATA_DIR` to use a different directory.

### Production-style preview

```powershell
cd frontend
npm run build
npm run preview
```

Open <http://127.0.0.1:4173>.

## Try it

Paste this into the editor and press `Ctrl+Enter` (or click **Run query**):

```sql
CREATE TABLE students (
  id INTEGER PRIMARY KEY,
  name TEXT,
  gpa FLOAT,
  active BOOLEAN
);
```

```sql
INSERT INTO students (id, name, gpa, active) VALUES
  (1, 'Ada Lovelace', 3.92, TRUE),
  (2, 'Grace Hopper', 3.88, TRUE),
  (3, 'Alan Turing', 3.75, FALSE);
```

```sql
SELECT id, name, gpa
FROM students
WHERE active = TRUE
ORDER BY gpa DESC
LIMIT 2;
```

```sql
SELECT * FROM students WHERE id = 2;
```

The last query reports `Index: PRIMARY KEY (id)` and `Rows scanned: 1` in the Execution tab.

![Execution details](docs/screenshots/execution-plan.png)

## Supported SQL

Statements: `CREATE TABLE`, `INSERT`, `SELECT`, `UPDATE`, `DELETE`.

Supported in `SELECT`: column lists or `*`, `WHERE` with `AND` / `OR` / `NOT` and parentheses, a single-column `ORDER BY ... [ASC|DESC]`, and `LIMIT`.

The full grammar, literal rules, type coercion, auto-increment behavior, error codes and limitations are documented in [docs/SQL.md](docs/SQL.md).

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | `{ "status": "ok", "tables": 2 }` |
| `POST` | `/api/query` | Run one SQL statement. Body: `{ "sql": "SELECT ...;" }` |
| `GET` | `/api/tables` | Table summaries: name, row count, column count |
| `GET` | `/api/tables/{name}` | Schema and row count |
| `GET` | `/api/tables/{name}/rows` | Paginated rows (`limit` 1-1000, `offset` >= 0) |

Successful queries return:

```json
{
  "ok": true,
  "statement_type": "SELECT",
  "columns": ["id", "name"],
  "rows": [{ "id": 2, "name": "Grace Hopper" }],
  "row_count": 1,
  "message": "1 row(s) returned",
  "execution": {
    "duration_ms": 0.03,
    "plan_steps": ["validate statement", "load table 'students'", "primary key lookup on 'id'", "apply filter", "project columns"],
    "rows_scanned": 1,
    "index_used": "PRIMARY KEY (id)"
  }
}
```

Engine errors return HTTP 400:

```json
{
  "ok": false,
  "error": { "code": "TABLE_NOT_FOUND", "message": "table 'missing' does not exist" }
}
```

The REST table endpoints return HTTP 404 for unknown tables.

## Quality checks

Install the development tools once:

```powershell
pip install -r requirements-dev.txt
cd frontend
npm install
```

Backend lint, format and tests:

```powershell
ruff check .
ruff format --check .
python -m pytest tests -q
# 111 passed
```

Frontend lint, format, unit tests and build:

```powershell
cd frontend
npm run lint
npm run format:check
npm test
# 21 passed
npm run build
```

End-to-end tests (Playwright starts uvicorn and a preview build automatically):

```powershell
cd frontend
npx playwright install chromium
npm run test:e2e
# 3 passed; the screenshot spec is skipped unless CAPTURE_SCREENSHOTS=1
```

Regenerate the documentation screenshots:

```powershell
cd frontend
$env:CAPTURE_SCREENSHOTS="1"
npm run test:e2e -- e2e/screenshots.spec.ts
```

## Project layout

```
backend/          FastAPI app, Pydantic schemas, service wrapper
engine/           tokenizer, AST, parser, planner, executor, storage, index, types, errors
frontend/         Vite + React + TypeScript workbench
  src/api/        typed API client
  src/components/ editor, explorer, results, execution, status bar
  e2e/            Playwright specs and screenshot capture
tests/            pytest suite for the engine and API
docs/             architecture, SQL reference, screenshots
notes.md          what/why/how log for each issue
data/             JSON tables (gitignored)
```

## Key decisions

- The engine is built from scratch for learning and reviewability, not to compete with a production database.
- The planner is intentionally small and explicit; execution details are produced by the real code path rather than hard-coded.
- Indexes are in-memory and rebuilt from disk at startup, so JSON files remain the source of truth.
- Identifiers are case-sensitive and types are strict; invalid data is rejected at the boundary.
- Monaco is bundled locally (works offline) but lazy-loaded so the initial bundle stays small.

The tradeoffs behind these choices are covered in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Limitations

- One statement per request; no transactions, rollback or isolation levels.
- No joins, subqueries, aggregates, `GROUP BY`, `HAVING`, `DISTINCT` or `UNION`.
- No `NULL`, no functions, no arithmetic, no `LIKE` / `IN` / `BETWEEN` / `CASE`.
- Only primary-key equality uses an index; `OR` and range predicates fall back to a full scan.
- No secondary or range indexes.
- Each query loads the whole table from JSON into memory; there is no page-level storage.
- No concurrency control or file locking; the engine assumes a single process.
- No `DROP TABLE`, `ALTER TABLE`, `TRUNCATE`, `IF NOT EXISTS` or comments.
- No negative numeric literals, exponents or date/time types.
- No authentication, users or multiple databases.
- `duration_ms` measures executor time only (parsing and planning are excluded), and plan steps are descriptive rather than cost-based.

## License

MIT. See [LICENSE](LICENSE).
