import json

import pytest

from engine.errors import (
    DuplicatePrimaryKeyError,
    InvalidIdentifierError,
    SchemaError,
    StorageError,
    TableExistsError,
    TableNotFoundError,
    TypeMismatchError,
)
from engine.storage import JsonStorage
from engine.types import Column, validate_identifier

STUDENTS = (
    Column("id", "INTEGER", True),
    Column("name", "TEXT"),
    Column("gpa", "FLOAT"),
    Column("active", "BOOLEAN"),
)


def build_storage(tmp_path):
    return JsonStorage(tmp_path)


def create_students(storage):
    return storage.create_table("students", STUDENTS)


def test_create_table_writes_schema_and_empty_rows(tmp_path):
    storage = build_storage(tmp_path)

    create_students(storage)

    path = tmp_path / "students.json"
    payload = json.loads(path.read_text(encoding="utf-8"))

    assert path.exists()
    assert payload["rows"] == []
    assert payload["schema"]["columns"][0] == {
        "name": "id",
        "type": "INTEGER",
        "primary_key": True,
    }


def test_create_existing_table_raises(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)

    with pytest.raises(TableExistsError, match="already exists"):
        create_students(storage)


def test_invalid_table_name_is_rejected(tmp_path):
    storage = build_storage(tmp_path)

    with pytest.raises(InvalidIdentifierError):
        storage.create_table("bad name", STUDENTS)


def test_invalid_column_name_is_rejected(tmp_path):
    storage = build_storage(tmp_path)

    with pytest.raises(InvalidIdentifierError):
        storage.create_table("students", (Column("bad name", "TEXT"),))


def test_duplicate_column_names_are_rejected(tmp_path):
    storage = build_storage(tmp_path)
    columns = (
        Column("id", "INTEGER", True),
        Column("id", "TEXT"),
    )

    with pytest.raises(SchemaError, match="duplicate column"):
        storage.create_table("students", columns)


def test_table_requires_a_primary_key(tmp_path):
    storage = build_storage(tmp_path)
    columns = (Column("name", "TEXT"),)

    with pytest.raises(SchemaError, match="exactly one primary key"):
        storage.create_table("students", columns)


def test_table_allows_only_one_primary_key(tmp_path):
    storage = build_storage(tmp_path)
    columns = (
        Column("id", "INTEGER", True),
        Column("other_id", "INTEGER", True),
    )

    with pytest.raises(SchemaError, match="exactly one primary key"):
        storage.create_table("students", columns)


def test_primary_key_must_be_integer(tmp_path):
    storage = build_storage(tmp_path)
    columns = (Column("id", "TEXT", True),)

    with pytest.raises(SchemaError, match="primary key column must be INTEGER"):
        storage.create_table("students", columns)


def test_unknown_data_type_is_rejected(tmp_path):
    storage = build_storage(tmp_path)
    columns = (
        Column("id", "INTEGER", True),
        Column("name", "VARCHAR"),
    )

    with pytest.raises(SchemaError, match="unknown type"):
        storage.create_table("students", columns)


def test_load_missing_table_raises(tmp_path):
    storage = build_storage(tmp_path)

    with pytest.raises(TableNotFoundError, match="does not exist"):
        storage.load_table("students")


def test_save_and_reload_persists_rows(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)

    table = storage.load_table("students")
    table.rows = [{"id": 1, "name": "ananya", "gpa": 9.1, "active": True}]
    storage.save_table(table)

    reloaded = build_storage(tmp_path).load_table("students")

    assert reloaded.rows == [{"id": 1, "name": "ananya", "gpa": 9.1, "active": True}]


def test_float_column_converts_integers(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)
    table = storage.load_table("students")

    table.rows = [{"id": 1, "name": "a", "gpa": 9, "active": True}]
    storage.save_table(table)

    value = storage.load_table("students").rows[0]["gpa"]
    assert value == 9.0
    assert isinstance(value, float)


def test_integer_column_rejects_booleans(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)
    table = storage.load_table("students")

    table.rows = [{"id": True, "name": "a", "gpa": 9.0, "active": True}]

    with pytest.raises(TypeMismatchError, match="INTEGER"):
        storage.save_table(table)


def test_boolean_column_rejects_integers(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)
    table = storage.load_table("students")

    table.rows = [{"id": 1, "name": "a", "gpa": 9.0, "active": 1}]

    with pytest.raises(TypeMismatchError, match="BOOLEAN"):
        storage.save_table(table)


def test_text_column_rejects_numbers(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)
    table = storage.load_table("students")

    table.rows = [{"id": 1, "name": 123, "gpa": 9.0, "active": True}]

    with pytest.raises(TypeMismatchError, match="TEXT"):
        storage.save_table(table)


def test_duplicate_primary_keys_are_rejected(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)
    table = storage.load_table("students")

    table.rows = [
        {"id": 1, "name": "a", "gpa": 9.0, "active": True},
        {"id": 1, "name": "b", "gpa": 8.0, "active": False},
    ]

    with pytest.raises(DuplicatePrimaryKeyError, match="duplicate primary key"):
        storage.save_table(table)


def test_row_with_missing_column_is_rejected(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)
    table = storage.load_table("students")

    table.rows = [{"id": 1, "name": "a", "gpa": 9.0}]

    with pytest.raises(SchemaError, match="missing column"):
        storage.save_table(table)


def test_row_with_unknown_column_is_rejected(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)
    table = storage.load_table("students")

    table.rows = [{"id": 1, "name": "a", "gpa": 9.0, "active": True, "extra": 1}]

    with pytest.raises(SchemaError, match="unknown column"):
        storage.save_table(table)


def test_drop_table_removes_the_file(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)

    storage.drop_table("students")

    assert storage.list_tables() == []
    assert not (tmp_path / "students.json").exists()


def test_drop_missing_table_raises(tmp_path):
    storage = build_storage(tmp_path)

    with pytest.raises(TableNotFoundError):
        storage.drop_table("students")


def test_list_tables_is_sorted(tmp_path):
    storage = build_storage(tmp_path)
    columns = (Column("id", "INTEGER", True),)

    storage.create_table("bravo", columns)
    storage.create_table("alpha", columns)

    assert storage.list_tables() == ["alpha", "bravo"]


def test_table_exists(tmp_path):
    storage = build_storage(tmp_path)

    assert storage.table_exists("students") is False

    create_students(storage)

    assert storage.table_exists("students") is True


def test_invalid_json_is_reported(tmp_path):
    storage = build_storage(tmp_path)
    (tmp_path / "broken.json").write_text("not json", encoding="utf-8")

    with pytest.raises(StorageError, match="invalid json"):
        storage.load_table("broken")


def test_malformed_schema_is_reported(tmp_path):
    storage = build_storage(tmp_path)
    (tmp_path / "broken.json").write_text(
        json.dumps({"rows": []}), encoding="utf-8"
    )

    with pytest.raises(StorageError, match="malformed"):
        storage.load_table("broken")


def test_failed_save_keeps_the_previous_file(tmp_path):
    storage = build_storage(tmp_path)
    create_students(storage)
    table = storage.load_table("students")
    table.rows = [{"id": 1, "name": "a", "gpa": 9.0, "active": True}]
    storage.save_table(table)

    path = tmp_path / "students.json"
    before = path.read_text(encoding="utf-8")

    table.rows = [{"id": 2, "name": 123, "gpa": 9.0, "active": True}]
    with pytest.raises(TypeMismatchError):
        storage.save_table(table)

    assert path.read_text(encoding="utf-8") == before


@pytest.mark.parametrize("name", ["students", "_internal", "a1", "A_1"])
def test_valid_identifiers(name):
    validate_identifier("table", name)


@pytest.mark.parametrize("name", ["", "1abc", "has space", "x-y", "a" * 65, None])
def test_invalid_identifiers(name):
    with pytest.raises(InvalidIdentifierError):
        validate_identifier("table", name)
