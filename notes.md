- projectname - querycraft
- used pw commandsto create
- git repo initialize kia and named the default branch to main
- opened it in vsc by code . in powershell
- created readme.md and notes
- staged both be4 commit

## phase 0 - repo and issue setup (2026-12-15)

### what
- pushed `feature/sql-tokenizer` and merged PR #3 into `main`.
- issue #2 closed automatically when the PR merged.
- reset `feature/sql-parser` to the new `main` so parser work starts clean.
- created the issue backlog from #4 to #13.

### why
- finish the tokenizer as a reviewable PR before starting new code.
- keep `main` clean and branch every new issue from it.
- one issue per chat keeps each change small and easy to review.

### how
- ran `python -m pytest tests/test_tokenizer.py -q` (9 passed) before pushing.
- opened PR #3 and squash-merged it with `gh pr merge 3 --squash --delete-branch`.
- github shares numbering between issues and prs, so the pr took #3 and the issues became #4 to #13; retitled each issue to match its real number.
- backlog: #4 parser, #5 storage, #6 planner/executor, #7 indexing, #8 api, #9 ui shell, #10 ui integration, #11 frontend tests/e2e, #12 docs, #13 ci.

## issue #4 - sql parser and ast (2026-12-15)

### what
- added `engine/ast_nodes.py` with typed dataclasses for statements, expressions and literals.
- added `engine/parser.py` with a recursive-descent parser and a public `parse(sql)` function.
- extended tokenizer keywords (`ORDER`, `BY`, `ASC`, `DESC`, `LIMIT`, `TRUE`, `FALSE`) and the `*` symbol.
- added 22 parser and tokenizer tests.

### why
- the planner and executor need a typed tree instead of loose dicts, so they can be written safely.
- precedence (`NOT` > `AND` > `OR`) and parentheses belong in one place: the parser.
- rejecting invalid syntax here keeps the rest of the engine simpler.

### how
- one `Parser` class walks the token list with small `_expect_*` and `_match_*` helpers.
- `WHERE` uses `_parse_or -> _parse_and -> _parse_not -> _parse_primary -> _parse_comparison`.
- literals keep a `kind` (`INTEGER`, `FLOAT`, `TEXT`, `BOOLEAN`) so later type checks are easy.
- `python -m pytest tests -q` -> 31 passed.

## issue #5 - storage, types and errors (2026-12-15)

### what
- added `engine/errors.py` with `EngineError(code, message)` and specific errors.
- added `engine/types.py` with `Column`, identifier and schema validation, value coercion and primary-key checks.
- added `engine/storage.py` with a `Storage` interface, a `Table` model and a `JsonStorage` implementation.
- saves are atomic (temporary file plus `os.replace`).
- added 35 storage tests.

### why
- one error model keeps the api and ui consistent later.
- type checks live in one place, so the executor will not duplicate them.
- the storage interface lets the engine ignore file details and lets tests use temporary folders.
- atomic writes prevent half-written table files.

### how
- each table is stored as `data/<table>.json` with `schema` and `rows`.
- `Table.validate()` checks the schema, normalises row values and rejects duplicate primary keys.
- identifiers must match `[A-Za-z_][A-Za-z0-9_]*` and be at most 64 characters.
- a table must have exactly one `INTEGER` primary key.
- `python -m pytest tests -q` -> 66 passed.

## issue #6 - planner, executor and database facade (2026-12-15)

### what
- added `engine/planner.py` that validates a statement and builds a `QueryPlan` with steps and an access path.
- added `engine/executor.py` that runs the plan and returns rows, counts, messages and execution details.
- added `engine/database.py` as the public facade (`execute`, `list_tables`, `get_schema`, `get_rows`).
- added `SqlSyntaxError` and `UnknownColumnError`.
- added 22 executor tests.

### why
- keeping planning separate from execution makes execution details real and leaves room for indexes.
- one facade keeps the api and ui away from engine internals.
- syntax and validation errors become structured engine errors instead of raw exceptions.

### how
- every read uses a full scan for now; the indexing issue changes this.
- insert auto-increments `INTEGER PRIMARY KEY` when the column list omits it.
- `UPDATE` and `DELETE` reuse the same filter logic and validate through storage before saving.
- `python -m pytest tests -q` -> 88 passed.

## issue #7 - primary-key indexing (2026-12-15)

### what
- added `engine/index.py` with `PrimaryKeyIndex` and `IndexManager`.
- the planner now detects a primary-key equality in `WHERE` and picks an index lookup.
- the executor uses the index for `SELECT`, `UPDATE` and `DELETE`.
- `Database` rebuilds indexes at startup and refreshes them after writes.
- added 12 index tests.

### why
- equality on the primary key should not scan the whole table.
- in-memory indexes rebuilt from json stay correct and need no extra files.
- execution details now show a real access path instead of a hard-coded one.

### how
- a primary-key equality inside an `AND` chain can use the index; `OR` falls back to a full scan.
- rows scanned is 1 for an index probe and the table length for a full scan.
- indexes refresh after create, insert, update and delete.
- `python -m pytest tests -q` -> 100 passed.

## issue #8 - fastapi backend (2026-12-15)

### what
- added `backend/main.py` with query, tables, schema, rows and health endpoints.
- added `backend/schemas.py` with pydantic request and response models.
- added `backend/service.py` as a thin wrapper over `Database`.
- added `requirements.txt`.
- added 11 api tests.

### why
- the frontend needs a stable http contract instead of calling the engine directly.
- structured success and error shapes keep the ui simple.
- a thin service layer keeps sql logic inside the engine.

### how
- `POST /api/query` runs sql and returns rows, counts and execution details.
- `EngineError` maps to http 400 with `{ok: false, error: {code, message}}`.
- rest endpoints return 404 for unknown tables.
- cors allows the local vite origins.
- `python -m pytest tests -q` -> 111 passed.

## issue #9/#10 - react ui shell and backend integration (2026-12-15)

### what
- added the vite + typescript + react scaffold with a locally bundled monaco sql editor.
- added a typed api client, result models and a query state union.
- added the explorer sidebar, results table, execution details, status bar and error banner.
- wired run query, refresh, `ctrl+enter` and table selection to the fastapi backend.

### why
- one typed client keeps http and view concerns apart and gives uniform error handling.
- an explicit idle/loading/success/empty/error union removes impossible ui states.
- monaco is lazy-loaded so the first paint does not wait on a 2 MB editor.

### how
- vite proxies `/api` to `127.0.0.1:8000` for both dev and preview.
- only the sql language and a local editor worker are imported, not every monaco language.
- non-select statements refresh the table explorer automatically.
- `npm run build` -> 152 kB initial js with monaco in a lazy chunk.
- `npm audit` -> 0 vulnerabilities; `npm run build` (tsc + vite) passes.

## issue #11 - frontend unit and end-to-end tests (2026-12-15)

### what
- added 21 vitest tests for the api client, explorer, results panel and app flows.
- added a playwright suite that drives the real ui against a real uvicorn backend.
- added playwright config with a dedicated e2e data directory and preview server.

### why
- unit tests pin the http contract and the ui state transitions.
- e2e proves the proxy, lazy monaco chunk, engine and ui work together.
- testing the preview build catches bundling problems that the dev server hides.

### how
- vitest is scoped to `src/**/*.{test,spec}.tsx` so it does not pick up playwright specs.
- playwright starts uvicorn with `QUERYCRAFT_DATA_DIR` and vite preview on `127.0.0.1`.
- global setup clears e2e tables without deleting the storage directory the server holds.
- `npm test` -> 21 passed; `npm run test:e2e` -> 3 passed; `python -m pytest tests -q` -> 111 passed.

## issue #12 - architecture, sql and usage docs (2026-12-15)

### what
- added `README.md` with overview, quickstart, sql summary, api, tests and limitations.
- added `docs/ARCHITECTURE.md` covering modules, lifecycle, storage, indexes, errors, frontend, tradeoffs and tests.
- added `docs/SQL.md` with the full dialect, auto-increment, index rules, errors and limitations.
- added app and execution screenshots plus an opt-in capture spec.

### why
- a reviewer should understand and run the project without reading the source first.
- the docs state what the engine actually does and where the sharp edges are.
- screenshots make the workbench visible directly in the repository.

### how
- screenshots come from `CAPTURE_SCREENSHOTS=1 npm run test:e2e -- e2e/screenshots.spec.ts`.
- every claim was checked against the parser, planner, executor and api code while writing.
- the screenshot spec is skipped during normal e2e runs.

## issue #13 - ci, lint, license and release polish (2026-12-15)

### what
- added `pyproject.toml` ruff config and `requirements-dev.txt`; linted and formatted all python.
- added eslint 10 flat config and prettier configs with scripts for the frontend.
- added a github actions workflow that runs backend and frontend checks, including e2e.
- added the mit license, readme badges and a `v1.0.0` release tag.

### why
- automated checks keep `main` green and make the repository trustworthy.
- one formatter per language removes review noise.
- a license and badges make the repository publish-ready.

### how
- ruff targets py312 with 88 columns and selects E/F/W/I/UP; the frontend uses eslint + prettier.
- `react-hooks/set-state-in-effect` is disabled for `App.tsx` because mount-time fetching is intentional.
- ci runs ruff, pytest, eslint, prettier, vitest, the build and playwright against uvicorn.
- local verification: ruff clean, 111 pytest, eslint clean, prettier clean, 21 vitest, build and 3 e2e passed.
