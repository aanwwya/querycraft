# SQL reference

QueryCraft implements a deliberately small SQL dialect. This page documents exactly what the parser and executor accept, with copy-pasteable examples.

## Dialect at a glance

| Category | Supported |
| --- | --- |
| Statements | `CREATE TABLE`, `INSERT`, `SELECT`, `UPDATE`, `DELETE` |
| Types | `INTEGER`, `FLOAT`, `TEXT`, `BOOLEAN` |
| `SELECT` clauses | column list or `*`, `WHERE`, single-column `ORDER BY`, `LIMIT` |
| Boolean logic | `AND`, `OR`, `NOT`, parentheses |
| Comparisons | `=`, `!=`, `<>`, `<`, `<=`, `>`, `>=` |
| Index usage | equality on an `INTEGER PRIMARY KEY` inside an `AND` chain |
| Multi-statement | No, exactly one statement per request |

## Lexical rules

**Keywords** are case-insensitive: `select`, `SELECT` and `SeLeCt` are the same keyword. They are reserved and cannot be used as table or column names:

```
SELECT FROM WHERE CREATE TABLE INSERT INTO VALUES UPDATE SET DELETE
INTEGER FLOAT TEXT BOOLEAN PRIMARY KEY AND OR NOT ORDER BY ASC DESC LIMIT TRUE FALSE
```

**Identifiers** (table and column names) use `[A-Za-z_][A-Za-z0-9_]*`, are at most 64 characters, and are case-sensitive when referenced later:

```sql
CREATE TABLE students (id INTEGER PRIMARY KEY, Name TEXT);
SELECT Name FROM students;   -- works
SELECT name FROM students;   -- UNKNOWN_COLUMN
```

Duplicate column names are rejected case-insensitively, so `id` and `ID` cannot coexist in one table.

**String literals** use single or double quotes. A doubled quote escapes the delimiter. There are no backslash escapes:

```sql
INSERT INTO notes (id, body) VALUES (1, 'Ada''s notes');
INSERT INTO notes (id, body) VALUES (2, "Grace said ""hello""");
```

**Numeric literals** contain digits and an optional decimal part. Leading signs and exponents are not supported:

```sql
42       -- INTEGER literal
3.92     -- FLOAT literal
```

`1.` and `.5` are invalid, and `-1` is not a valid literal in this dialect.

**Semicolons** are optional, but text after the first statement is rejected.

**Comments** are not supported.

## Data types

Types are strict and checked when data enters the engine.

| Type | Accepted literal | Stored as | Notes |
| --- | --- | --- | --- |
| `INTEGER` | `42` | Python `int` | `BOOLEAN` values are not accepted as integers. |
| `FLOAT` | `42` or `3.92` | Python `float` | Integer literals are coerced to floats. |
| `TEXT` | `'hello'` | Python `str` | Quote style may be `'` or `"`. |
| `BOOLEAN` | `TRUE` or `FALSE` | Python `bool` | Case-insensitive keywords. |

Every column is non-null. There is no `NULL` literal and no way to store a missing value.

A table must contain **exactly one primary key**, and it must be an `INTEGER` with values `>= 1`.

## `CREATE TABLE`

```sql
CREATE TABLE students (
  id INTEGER PRIMARY KEY,
  name TEXT,
  gpa FLOAT,
  active BOOLEAN
);
```

Rules:

- The table must not already exist (`TABLE_EXISTS`).
- At least one column is required.
- Exactly one column must be declared `PRIMARY KEY`, and its type must be `INTEGER`.
- Column names must match the identifier rules and must be unique ignoring case.
- `IF NOT EXISTS`, defaults, `NOT NULL`, `AUTOINCREMENT`, constraints and indexes are not supported.

There is no `DROP TABLE`, `ALTER TABLE` or `TRUNCATE`.

## `INSERT`

Two forms are supported.

**All columns, in declaration order:**

```sql
INSERT INTO students VALUES (1, 'Ada Lovelace', 3.92, TRUE);
```

**Explicit column list:**

```sql
INSERT INTO students (name, gpa, active) VALUES
  ('Grace Hopper', 3.88, TRUE),
  ('Alan Turing', 3.75, FALSE);
```

Rules:

- With no column list, values must match the table's columns in order and the count must be exact. The primary key must be provided.
- With a column list, the primary key may be omitted. It is then generated as `max(existing key) + 1`, incrementing once per row in the statement.
- Omitted non-primary-key columns are errors; there are no defaults.
- Duplicate names in the column list are errors, as are unknown columns.
- Each row's value count must match the column list.
- Values are type-checked against the column definitions.
- Primary keys must be positive and unique. A duplicate aborts the statement (`DUPLICATE_PRIMARY_KEY`).
- A failed insert leaves the stored table unchanged.

Auto-increment example:

```sql
CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT);
INSERT INTO notes (body) VALUES ('first'), ('second'), ('third');
SELECT * FROM notes;
```

Result: ids `1`, `2`, `3`. The next key is always derived from the current maximum, so deleting the highest row allows its value to be reused.

## `SELECT`

```sql
SELECT id, name, gpa
FROM students
WHERE active = TRUE AND gpa >= 3.8
ORDER BY gpa DESC
LIMIT 2;
```

Syntax:

```
SELECT (* | column [, column ...])
FROM table
[WHERE expression]
[ORDER BY column [ASC | DESC]]
[LIMIT integer];
```

Clauses are evaluated in this order:

1. Access path (primary-key lookup or full scan).
2. `WHERE` filter.
3. `ORDER BY` sort.
4. `LIMIT`.
5. Column projection.

Details:

- `*` returns every column in declaration order.
- A column list may repeat a column; output follows the list.
- `ORDER BY` supports one column, `ASC` by default. Sorting is stable and uses native value ordering: numbers ascending, `TEXT` lexicographically and case-sensitively, `FALSE` before `TRUE`.
- `LIMIT` takes a non-negative integer. `LIMIT 0` returns no rows. There is no `OFFSET` in SQL; the REST rows endpoint supports `offset` separately.
- Unknown columns in the select list, `WHERE` or `ORDER BY` raise `UNKNOWN_COLUMN`.
- There are no aliases, expressions, aggregates, `DISTINCT`, `GROUP BY`, `HAVING` or joins.

## `UPDATE`

```sql
UPDATE students
SET gpa = 4.0, active = TRUE
WHERE id = 3;
```

Rules:

- Only literals may appear on the right side of `=`; arithmetic and column references are not supported.
- Multiple assignments are separated by commas. Assigning the same column twice is an error.
- Without `WHERE`, every row is updated.
- Values are type-checked against the column.
- Updating a primary key to an existing value aborts the statement with `DUPLICATE_PRIMARY_KEY`.
- The result message reports how many rows were updated.

## `DELETE`

```sql
DELETE FROM students WHERE id = 5;
```

Rules:

- Without `WHERE`, every row is deleted; the table and its schema remain.
- The result message reports how many rows were deleted.
- There is no `TRUNCATE` and no `DROP TABLE`.

## Expressions

Grammar:

```
expression := or
or          := and (OR and)*
and         := not (AND not)*
not         := NOT not | primary
primary     := '(' expression ')' | comparison
comparison  := column operator literal
operator    := '=' | '!=' | '<>' | '<' | '<=' | '>' | '>='
```

Notes:

- `NOT` binds tighter than `AND`, which binds tighter than `OR`. Use parentheses for clarity.
- The column must exist in the table, and the literal must coerce to that column's type.
- The column is always on the left and the literal on the right. `2 = id` and `id = other_column` are not supported.
- `AND` and `OR` short-circuit in the executor.
- No `NULL`, `IS NULL`, `LIKE`, `IN`, `BETWEEN`, `CASE`, casts or functions.

## Index eligibility

Indexes cover the primary key only. The planner uses an index when it finds a primary-key equality inside a chain of `AND` expressions:

```sql
SELECT * FROM students WHERE id = 2;                 -- primary key lookup
SELECT * FROM students WHERE active = TRUE AND id = 2; -- primary key lookup
SELECT * FROM students WHERE (gpa > 3.5 AND (id = 2)); -- primary key lookup
```

These do not use the index:

```sql
SELECT * FROM students WHERE id != 2;      -- comparison is not equality
SELECT * FROM students WHERE id = 1 OR id = 2;  -- OR falls back to a full scan
SELECT * FROM students WHERE id > 2;       -- range predicate
```

A primary-key lookup still applies the complete `WHERE` clause. If the row exists but fails another condition, the result is empty.

## Execution details

Each query response includes an `execution` object:

| Field | Meaning |
| --- | --- |
| `duration_ms` | Executor time, rounded to three decimals. Parsing and planning are excluded. |
| `plan_steps` | Human-readable steps the planner produced. |
| `rows_scanned` | Rows examined before filtering. `1` for a found primary-key probe, `0` if the key is absent, and the table row count for a full scan. `CREATE` and `INSERT` report `0`. |
| `index_used` | `"PRIMARY KEY (column)"` for an index probe, otherwise `null`. |

## Errors

Engine errors surface in the API as HTTP 400 with `{ "ok": false, "error": { "code", "message" } }`.

| Code | Example situation |
| --- | --- |
| `SYNTAX_ERROR` | `SELEC * FROM students;` |
| `TABLE_NOT_FOUND` | `SELECT * FROM missing;` |
| `TABLE_EXISTS` | Creating `students` twice. |
| `INVALID_IDENTIFIER` | A table or column name longer than 64 characters. |
| `SCHEMA_ERROR` | No primary key, two primary keys, duplicate columns or a missing insert value. |
| `UNKNOWN_COLUMN` | `SELECT salary FROM students;` |
| `TYPE_MISMATCH` | `INSERT INTO students (id, name) VALUES ('one', 'Ada');` |
| `DUPLICATE_PRIMARY_KEY` | Inserting `id = 1` twice. |
| `STORAGE_ERROR` | A malformed table file on disk. |

## Worked example

```sql
CREATE TABLE students (
  id INTEGER PRIMARY KEY,
  name TEXT,
  gpa FLOAT,
  active BOOLEAN
);

INSERT INTO students (name, gpa, active) VALUES
  ('Ada Lovelace', 3.92, TRUE),
  ('Grace Hopper', 3.88, TRUE),
  ('Alan Turing', 3.75, FALSE);

SELECT name, gpa FROM students
WHERE active = TRUE
ORDER BY gpa DESC
LIMIT 2;

UPDATE students SET gpa = 4.0 WHERE name = 'Ada Lovelace';

DELETE FROM students WHERE id = 3;

SELECT * FROM students WHERE id = 1;
```

The final query reports a primary-key lookup, `rows_scanned` of `1`, and `index_used` of `PRIMARY KEY (id)`.

## Limitations

- Exactly one statement per request; no transactions or rollback across statements.
- No `DROP TABLE`, `ALTER TABLE`, `TRUNCATE`, `IF NOT EXISTS` or comments.
- No `NULL`, negative or exponent numeric literals, date/time types, or binary data.
- No joins, subqueries, aggregates, `GROUP BY`, `HAVING`, `DISTINCT` or `UNION`.
- No `LIKE`, `IN`, `BETWEEN`, `CASE`, functions, casts or arithmetic.
- No `INSERT ... SELECT` or `RETURNING`.
- No `OFFSET` keyword in SQL; use the REST rows endpoint for pagination.
- No secondary indexes, composite keys or range indexes.
- No aliases, multi-column `ORDER BY` or `ORDER BY` expressions.
- Identifiers are case-sensitive and cannot be reserved keywords.
- Single-process engine without file locking or concurrent write protection.
