import pytest

from engine.tokenizer import Token, tokenize


def test_tokenize_simple_select():
    sql = "SELECT name FROM students;"

    expected = [
        Token("KEYWORD", "SELECT"),
        Token("IDENTIFIER", "name"),
        Token("KEYWORD", "FROM"),
        Token("IDENTIFIER", "students"),
        Token("SYMBOL", ";"),
    ]

    assert tokenize(sql) == expected


def test_tokenize_numbers():
    sql = "SELECT 25, 3.14;"

    expected = [
        Token("KEYWORD", "SELECT"),
        Token("NUMBER", "25"),
        Token("SYMBOL", ","),
        Token("FLOAT", "3.14"),
        Token("SYMBOL", ";"),
    ]

    assert tokenize(sql) == expected


def test_tokenize_strings():
    sql = "INSERT INTO students VALUES ('ananya');"

    expected = [
        Token("KEYWORD", "INSERT"),
        Token("KEYWORD", "INTO"),
        Token("IDENTIFIER", "students"),
        Token("KEYWORD", "VALUES"),
        Token("SYMBOL", "("),
        Token("STRING", "'ananya'"),
        Token("SYMBOL", ")"),
        Token("SYMBOL", ";"),
    ]

    assert tokenize(sql) == expected


def test_tokenize_operators():
    sql = "SELECT age FROM students WHERE age >= 18;"

    expected = [
        Token("KEYWORD", "SELECT"),
        Token("IDENTIFIER", "age"),
        Token("KEYWORD", "FROM"),
        Token("IDENTIFIER", "students"),
        Token("KEYWORD", "WHERE"),
        Token("IDENTIFIER", "age"),
        Token("OPERATOR", ">="),
        Token("NUMBER", "18"),
        Token("SYMBOL", ";"),
    ]

    assert tokenize(sql) == expected


def test_tokenize_whitespace():
    sql = "  SELECT   name\nFROM students;"

    assert [token.value for token in tokenize(sql)] == [
        "SELECT",
        "name",
        "FROM",
        "students",
        ";",
    ]


def test_unterminated_string():
    with pytest.raises(ValueError, match="unterminated string"):
        tokenize("SELECT 'ananya")


def test_invalid_character():
    with pytest.raises(ValueError, match="unexpected character"):
        tokenize("SELECT @")


def test_tokenize_string_with_escaped_quote():
    sql = "INSERT INTO students VALUES ('ananya''s book');"

    tokens = tokenize(sql)

    assert tokens[5] == Token("STRING", "'ananya''s book'")


def test_invalid_number():
    with pytest.raises(ValueError, match="invalid number"):
        tokenize("SELECT 12.3.4;")


def test_tokenize_order_limit_and_star():
    sql = "SELECT * FROM students ORDER BY name DESC LIMIT 5;"

    expected = [
        Token("KEYWORD", "SELECT"),
        Token("SYMBOL", "*"),
        Token("KEYWORD", "FROM"),
        Token("IDENTIFIER", "students"),
        Token("KEYWORD", "ORDER"),
        Token("KEYWORD", "BY"),
        Token("IDENTIFIER", "name"),
        Token("KEYWORD", "DESC"),
        Token("KEYWORD", "LIMIT"),
        Token("NUMBER", "5"),
        Token("SYMBOL", ";"),
    ]

    assert tokenize(sql) == expected
