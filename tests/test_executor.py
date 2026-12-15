import pytest

from engine.database import Database
from engine.errors import (
    DuplicatePrimaryKeyError,
    SchemaError,
    SqlSyntaxError,
    TableNotFoundError,
    TypeMismatchError,
    UnknownColumnError,
)

CREATE_STUDENTS = (
    "CREATE TABLE students "
    "(id INTEGER PRIMARY KEY, name TEXT, gpa FLOAT, active BOOLEAN);"
)

INSERT_STUDENTS = (
    "INSERT INTO students (name, gpa, active) VALUES "
    "('ananya', 9.1, TRUE), ('rahul', 7.5, FALSE), ('meera', 8.8, TRUE);"
)


def build_db(tmp_path) -> Database:
    return Database.from_data_dir(tmp_path)


def seeded_db(tmp_path) -> Database:
    db = build_db(tmp_path)
    db.execute(CREATE_STUDENTS)
    db.execute(INSERT_STUDENTS)
    return db


def test_create_table(tmp_path):
    db = build_db(tmp_path)

    result = db.execute(CREATE_STUDENTS)

    assert result.statement_type == "CREATE"
    assert result.row_count == 0
    assert result.message == "table 'students' created"
    assert db.list_tables() == [
        {"name": "students", "row_count": 0, "column_count": 4}
    ]


def test_insert_auto_increments_primary_key(tmp_path):
    db = build_db(tmp_path)
    db.execute(CREATE_STUDENTS)

    result = db.execute(INSERT_STUDENTS)

    assert result.statement_type == "INSERT"
    assert result.row_count == 3
    rows = db.execute("SELECT * FROM students;").rows
    assert [row["id"] for row in rows] == [1, 2, 3]
    assert rows[0]["name"] == "ananya"


def test_insert_with_explicit_primary_key(tmp_path):
    db = build_db(tmp_path)
    db.execute(CREATE_STUDENTS)

    db.execute("INSERT INTO students VALUES (10, 'x', 8.0, TRUE);")

    assert db.execute("SELECT id FROM students;").rows == [{"id": 10}]


def test_auto_increment_continues_after_existing_rows(tmp_path):
    db = seeded_db(tmp_path)

    db.execute("INSERT INTO students (name, gpa, active) VALUES ('new', 6.0, FALSE);")

    ids = [row["id"] for row in db.execute("SELECT id FROM students;").rows]
    assert ids == [1, 2, 3, 4]


def test_select_columns_with_filter_and_order(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute(
        "SELECT name, gpa FROM students WHERE gpa >= 8.0 ORDER BY gpa DESC;"
    )

    assert result.columns == ["name", "gpa"]
    assert result.rows == [
        {"name": "ananya", "gpa": 9.1},
        {"name": "meera", "gpa": 8.8},
    ]


def test_where_supports_and_or_not(tmp_path):
    db = seeded_db(tmp_path)

    assert db.execute(
        "SELECT name FROM students WHERE active = TRUE AND gpa > 8.0;"
    ).rows == [{"name": "ananya"}, {"name": "meera"}]

    assert db.execute(
        "SELECT name FROM students WHERE name = 'rahul' OR name = 'meera';"
    ).rows == [{"name": "rahul"}, {"name": "meera"}]

    assert db.execute(
        "SELECT name FROM students WHERE NOT active = TRUE;"
    ).rows == [{"name": "rahul"}]


def test_order_by_and_limit(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute("SELECT name FROM students ORDER BY name DESC LIMIT 2;")

    assert [row["name"] for row in result.rows] == ["rahul", "meera"]


def test_update_with_where(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute("UPDATE students SET gpa = 8.0 WHERE name = 'rahul';")

    assert result.statement_type == "UPDATE"
    assert result.row_count == 1
    assert db.execute(
        "SELECT gpa FROM students WHERE name = 'rahul';"
    ).rows == [{"gpa": 8.0}]


def test_update_without_where_updates_all_rows(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute("UPDATE students SET active = FALSE;")

    assert result.row_count == 3
    assert db.execute(
        "SELECT name FROM students WHERE active = TRUE;"
    ).rows == []


def test_delete_with_where(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute("DELETE FROM students WHERE active = FALSE;")

    assert result.statement_type == "DELETE"
    assert result.row_count == 1
    assert db.execute("SELECT name FROM students;").row_count == 2


def test_delete_without_where_removes_all_rows(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute("DELETE FROM students;")

    assert result.row_count == 3
    assert db.execute("SELECT * FROM students;").row_count == 0


def test_data_persists_across_database_instances(tmp_path):
    seeded_db(tmp_path)

    reopened = build_db(tmp_path)

    assert reopened.execute("SELECT * FROM students;").row_count == 3


def test_execution_details_are_populated(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute("SELECT name FROM students WHERE gpa > 8;")

    assert result.execution.rows_scanned == 3
    assert result.execution.index_used is None
    assert result.execution.duration_ms >= 0
    assert result.execution.plan_steps[0] == "validate statement"
    assert "full scan" in result.execution.plan_steps
    assert "apply filter" in result.execution.plan_steps


def test_get_schema_and_rows(tmp_path):
    db = seeded_db(tmp_path)

    schema = db.get_schema("students")
    assert schema["name"] == "students"
    assert schema["row_count"] == 3
    assert schema["columns"][0] == {
        "name": "id",
        "type": "INTEGER",
        "primary_key": True,
    }

    page = db.get_rows("students", limit=2, offset=1)
    assert page["total"] == 3
    assert page["limit"] == 2
    assert page["offset"] == 1
    assert page["columns"] == ["id", "name", "gpa", "active"]
    assert [row["name"] for row in page["rows"]] == ["rahul", "meera"]


def test_missing_table_raises(tmp_path):
    db = build_db(tmp_path)

    with pytest.raises(TableNotFoundError):
        db.execute("SELECT * FROM missing;")


def test_unknown_column_raises(tmp_path):
    db = seeded_db(tmp_path)

    with pytest.raises(UnknownColumnError):
        db.execute("SELECT nope FROM students;")


def test_syntax_error_is_wrapped(tmp_path):
    db = build_db(tmp_path)

    with pytest.raises(SqlSyntaxError) as error:
        db.execute("SELECT")

    assert error.value.code == "SYNTAX_ERROR"


def test_type_mismatch_raises(tmp_path):
    db = build_db(tmp_path)
    db.execute(CREATE_STUDENTS)

    with pytest.raises(TypeMismatchError):
        db.execute("INSERT INTO students VALUES ('x', 'a', 1.0, TRUE);")


def test_duplicate_primary_key_raises(tmp_path):
    db = seeded_db(tmp_path)

    with pytest.raises(DuplicatePrimaryKeyError):
        db.execute("INSERT INTO students VALUES (1, 'copy', 8.0, TRUE);")


def test_insert_value_count_must_match_schema(tmp_path):
    db = build_db(tmp_path)
    db.execute(CREATE_STUDENTS)

    with pytest.raises(SchemaError, match="values per row"):
        db.execute("INSERT INTO students VALUES (1, 'a');")


def test_update_unknown_column_raises(tmp_path):
    db = seeded_db(tmp_path)

    with pytest.raises(UnknownColumnError):
        db.execute("UPDATE students SET nope = 1;")


def test_order_by_unknown_column_raises(tmp_path):
    db = seeded_db(tmp_path)

    with pytest.raises(UnknownColumnError):
        db.execute("SELECT * FROM students ORDER BY nope;")
