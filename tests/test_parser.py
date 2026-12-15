import pytest

from engine.ast_nodes import (
    Assignment,
    ColumnDefinition,
    Comparison,
    CreateTable,
    Delete,
    Insert,
    Literal,
    Logical,
    Not,
    OrderBy,
    Select,
    Update,
)
from engine.parser import ParseError, parse


def test_parse_create_table():
    sql = (
        "CREATE TABLE students "
        "(id INTEGER PRIMARY KEY, name TEXT, gpa FLOAT, active BOOLEAN);"
    )

    expected = CreateTable(
        table="students",
        columns=(
            ColumnDefinition("id", "INTEGER", True),
            ColumnDefinition("name", "TEXT", False),
            ColumnDefinition("gpa", "FLOAT", False),
            ColumnDefinition("active", "BOOLEAN", False),
        ),
    )

    assert parse(sql) == expected


def test_parse_insert_without_columns():
    sql = "INSERT INTO students VALUES (1, 'ananya', 9.1, TRUE);"

    expected = Insert(
        table="students",
        columns=None,
        rows=(
            (
                Literal(1, "INTEGER"),
                Literal("ananya", "TEXT"),
                Literal(9.1, "FLOAT"),
                Literal(True, "BOOLEAN"),
            ),
        ),
    )

    assert parse(sql) == expected


def test_parse_insert_with_columns_and_multiple_rows():
    sql = "INSERT INTO students (id, name) VALUES (1, 'a'), (2, 'b');"

    expected = Insert(
        table="students",
        columns=("id", "name"),
        rows=(
            (Literal(1, "INTEGER"), Literal("a", "TEXT")),
            (Literal(2, "INTEGER"), Literal("b", "TEXT")),
        ),
    )

    assert parse(sql) == expected


def test_parse_select_star():
    expected = Select(table="students", columns=("*",))

    assert parse("SELECT * FROM students;") == expected


def test_parse_select_with_where_order_and_limit():
    sql = (
        "SELECT name, gpa FROM students "
        "WHERE gpa >= 8.0 ORDER BY gpa DESC LIMIT 10;"
    )

    expected = Select(
        table="students",
        columns=("name", "gpa"),
        where=Comparison("gpa", ">=", Literal(8.0, "FLOAT")),
        order_by=OrderBy("gpa", True),
        limit=10,
    )

    assert parse(sql) == expected


def test_parse_where_respects_and_or_precedence():
    sql = "SELECT * FROM t WHERE a = 1 OR b = 2 AND c = 3;"

    expected = Select(
        table="t",
        columns=("*",),
        where=Logical(
            "OR",
            Comparison("a", "=", Literal(1, "INTEGER")),
            Logical(
                "AND",
                Comparison("b", "=", Literal(2, "INTEGER")),
                Comparison("c", "=", Literal(3, "INTEGER")),
            ),
        ),
    )

    assert parse(sql) == expected


def test_parse_where_respects_parentheses():
    sql = "SELECT * FROM t WHERE (a = 1 OR b = 2) AND c = 3;"

    expected = Select(
        table="t",
        columns=("*",),
        where=Logical(
            "AND",
            Logical(
                "OR",
                Comparison("a", "=", Literal(1, "INTEGER")),
                Comparison("b", "=", Literal(2, "INTEGER")),
            ),
            Comparison("c", "=", Literal(3, "INTEGER")),
        ),
    )

    assert parse(sql) == expected


def test_parse_where_not():
    sql = "SELECT * FROM t WHERE NOT active = TRUE;"

    expected = Select(
        table="t",
        columns=("*",),
        where=Not(Comparison("active", "=", Literal(True, "BOOLEAN"))),
    )

    assert parse(sql) == expected


def test_parse_order_by_defaults_to_ascending():
    expected = Select(
        table="t",
        columns=("*",),
        order_by=OrderBy("name", False),
    )

    assert parse("SELECT * FROM t ORDER BY name;") == expected


def test_parse_update():
    sql = "UPDATE students SET name = 'bob', gpa = 8.5 WHERE id = 1;"

    expected = Update(
        table="students",
        assignments=(
            Assignment("name", Literal("bob", "TEXT")),
            Assignment("gpa", Literal(8.5, "FLOAT")),
        ),
        where=Comparison("id", "=", Literal(1, "INTEGER")),
    )

    assert parse(sql) == expected


def test_parse_delete_with_where():
    expected = Delete(
        table="students",
        where=Comparison("id", "=", Literal(1, "INTEGER")),
    )

    assert parse("DELETE FROM students WHERE id = 1;") == expected


def test_parse_delete_without_where():
    assert parse("DELETE FROM students;") == Delete(table="students", where=None)


def test_parse_string_with_escaped_quote():
    expected = Insert(
        table="t",
        columns=None,
        rows=((Literal("it's fine", "TEXT"),),),
    )

    assert parse("INSERT INTO t VALUES ('it''s fine');") == expected


def test_semicolon_is_optional():
    assert parse("SELECT * FROM t") == Select(table="t", columns=("*",))


def test_empty_query_is_rejected():
    with pytest.raises(ParseError, match="supported statement"):
        parse("   ")


def test_select_requires_from():
    with pytest.raises(ParseError, match="expected keyword FROM"):
        parse("SELECT name students;")


def test_unknown_data_type_is_rejected():
    with pytest.raises(ParseError, match="data type"):
        parse("CREATE TABLE t (id VARCHAR);")


def test_trailing_statement_is_rejected():
    with pytest.raises(ParseError, match="after the statement"):
        parse("SELECT * FROM t; SELECT * FROM t;")


def test_limit_must_be_whole_number():
    with pytest.raises(ParseError, match="whole number"):
        parse("SELECT * FROM t LIMIT 1.5;")


def test_comparison_requires_operator():
    with pytest.raises(ParseError, match="comparison operator"):
        parse("SELECT * FROM t WHERE a;")


def test_insert_requires_values():
    with pytest.raises(ParseError):
        parse("INSERT INTO t VALUES;")
