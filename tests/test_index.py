from engine.database import Database
from engine.index import IndexManager, PrimaryKeyIndex
from engine.storage import JsonStorage, Table
from engine.types import Column

CREATE_STUDENTS = (
    "CREATE TABLE students "
    "(id INTEGER PRIMARY KEY, name TEXT, gpa FLOAT, active BOOLEAN);"
)

INSERT_STUDENTS = (
    "INSERT INTO students (name, gpa, active) VALUES "
    "('ananya', 9.1, TRUE), ('rahul', 7.5, FALSE), ('meera', 8.8, TRUE);"
)


def seeded_db(tmp_path) -> Database:
    db = Database.from_data_dir(tmp_path)
    db.execute(CREATE_STUDENTS)
    db.execute(INSERT_STUDENTS)
    return db


def test_primary_key_index_builds_positions():
    table = Table(
        name="students",
        columns=(Column("id", "INTEGER", True), Column("name", "TEXT")),
        rows=[
            {"id": 1, "name": "a"},
            {"id": 2, "name": "b"},
        ],
    )

    index = PrimaryKeyIndex(table)

    assert index.column == "id"
    assert index.lookup(1) == 0
    assert index.lookup(2) == 1
    assert index.lookup(99) is None
    assert len(index) == 2


def test_index_manager_rebuilds_from_storage(tmp_path):
    storage = JsonStorage(tmp_path)
    storage.create_table(
        "students",
        (Column("id", "INTEGER", True), Column("name", "TEXT")),
    )
    table = storage.load_table("students")
    table.rows = [{"id": 5, "name": "a"}]
    storage.save_table(table)

    manager = IndexManager(storage)
    manager.rebuild_all()

    assert manager.get("students").lookup(5) == 0


def test_select_by_primary_key_uses_index(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute("SELECT name FROM students WHERE id = 2;")

    assert result.rows == [{"name": "rahul"}]
    assert result.execution.index_used == "PRIMARY KEY (id)"
    assert result.execution.rows_scanned == 1
    assert "primary key lookup on 'id'" in result.execution.plan_steps


def test_primary_key_lookup_with_no_match(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute("SELECT * FROM students WHERE id = 99;")

    assert result.rows == []
    assert result.execution.index_used == "PRIMARY KEY (id)"
    assert result.execution.rows_scanned == 0


def test_index_lookup_then_extra_filter(tmp_path):
    db = seeded_db(tmp_path)

    matched = db.execute("SELECT name FROM students WHERE id = 1 AND gpa > 9.0;")
    missed = db.execute("SELECT name FROM students WHERE id = 1 AND gpa > 9.5;")

    assert matched.rows == [{"name": "ananya"}]
    assert missed.rows == []
    assert matched.execution.index_used == "PRIMARY KEY (id)"
    assert missed.execution.index_used == "PRIMARY KEY (id)"


def test_or_filter_falls_back_to_full_scan(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute(
        "SELECT name FROM students WHERE id = 1 OR name = 'rahul';"
    )

    assert result.execution.index_used is None
    assert result.execution.rows_scanned == 3
    assert [row["name"] for row in result.rows] == ["ananya", "rahul"]


def test_non_primary_key_filter_uses_full_scan(tmp_path):
    db = seeded_db(tmp_path)

    result = db.execute("SELECT name FROM students WHERE name = 'meera';")

    assert result.rows == [{"name": "meera"}]
    assert result.execution.index_used is None
    assert result.execution.rows_scanned == 3


def test_index_refreshes_after_insert(tmp_path):
    db = seeded_db(tmp_path)

    db.execute(
        "INSERT INTO students (name, gpa, active) VALUES ('new', 6.0, FALSE);"
    )
    result = db.execute("SELECT name FROM students WHERE id = 4;")

    assert result.rows == [{"name": "new"}]
    assert result.execution.index_used == "PRIMARY KEY (id)"


def test_delete_by_primary_key_uses_index_and_refreshes(tmp_path):
    db = seeded_db(tmp_path)

    deleted = db.execute("DELETE FROM students WHERE id = 2;")
    lookup = db.execute("SELECT * FROM students WHERE id = 2;")

    assert deleted.row_count == 1
    assert deleted.execution.index_used == "PRIMARY KEY (id)"
    assert deleted.execution.rows_scanned == 1
    assert lookup.rows == []


def test_update_by_primary_key_uses_index(tmp_path):
    db = seeded_db(tmp_path)

    updated = db.execute("UPDATE students SET gpa = 1.0 WHERE id = 3;")
    lookup = db.execute("SELECT gpa FROM students WHERE id = 3;")

    assert updated.row_count == 1
    assert updated.execution.index_used == "PRIMARY KEY (id)"
    assert updated.execution.rows_scanned == 1
    assert lookup.rows == [{"gpa": 1.0}]


def test_index_rebuilds_when_database_starts(tmp_path):
    seeded_db(tmp_path)

    reopened = Database.from_data_dir(tmp_path)
    result = reopened.execute("SELECT name FROM students WHERE id = 2;")

    assert result.rows == [{"name": "rahul"}]
    assert result.execution.index_used == "PRIMARY KEY (id)"


def test_index_follows_primary_key_updates(tmp_path):
    db = seeded_db(tmp_path)

    db.execute("UPDATE students SET id = 20 WHERE id = 1;")

    new_key = db.execute("SELECT name FROM students WHERE id = 20;")
    old_key = db.execute("SELECT * FROM students WHERE id = 1;")

    assert new_key.rows == [{"name": "ananya"}]
    assert old_key.rows == []
