from __future__ import annotations

from engine.ast_nodes import (
    Assignment,
    ColumnDefinition,
    Comparison,
    CreateTable,
    Delete,
    Expression,
    Insert,
    Literal,
    Logical,
    Not,
    OrderBy,
    Select,
    Statement,
    Update,
)
from engine.tokenizer import Token, tokenize

DATA_TYPES = {"INTEGER", "FLOAT", "TEXT", "BOOLEAN"}
COMPARISON_OPERATORS = {"=", "!=", "<>", "<", "<=", ">", ">="}
BOOLEAN_LITERALS = {"TRUE", "FALSE"}


class ParseError(ValueError):
    pass


class Parser:
    def __init__(self, tokens: list[Token]):
        self._tokens = tokens
        self._position = 0

    def parse(self) -> Statement:
        statement = self._parse_statement()
        self._match_symbol(";")
        if not self._at_end():
            raise self._unexpected("unexpected text after the statement")
        return statement

    def _parse_statement(self) -> Statement:
        if self._check_keyword("CREATE"):
            return self._parse_create_table()
        if self._check_keyword("INSERT"):
            return self._parse_insert()
        if self._check_keyword("SELECT"):
            return self._parse_select()
        if self._check_keyword("UPDATE"):
            return self._parse_update()
        if self._check_keyword("DELETE"):
            return self._parse_delete()
        raise self._unexpected("expected a supported statement")

    def _parse_create_table(self) -> CreateTable:
        self._expect_keyword("CREATE")
        self._expect_keyword("TABLE")
        table = self._expect_identifier("table name")
        self._expect_symbol("(")
        columns = [self._parse_column_definition()]
        while self._match_symbol(","):
            columns.append(self._parse_column_definition())
        self._expect_symbol(")")
        return CreateTable(table=table, columns=tuple(columns))

    def _parse_column_definition(self) -> ColumnDefinition:
        name = self._expect_identifier("column name")
        data_type = self._parse_data_type()
        primary_key = False
        if self._match_keyword("PRIMARY"):
            self._expect_keyword("KEY")
            primary_key = True
        return ColumnDefinition(name=name, data_type=data_type, primary_key=primary_key)

    def _parse_data_type(self) -> str:
        if self._at_end():
            raise ParseError("expected a data type but reached the end of the query")
        token = self._peek()
        if token.type != "KEYWORD" or token.value.upper() not in DATA_TYPES:
            raise self._unexpected(
                "expected a data type (INTEGER, FLOAT, TEXT or BOOLEAN)"
            )
        self._position += 1
        return token.value.upper()

    def _parse_insert(self) -> Insert:
        self._expect_keyword("INSERT")
        self._expect_keyword("INTO")
        table = self._expect_identifier("table name")
        columns = None
        if self._match_symbol("("):
            columns = [self._expect_identifier("column name")]
            while self._match_symbol(","):
                columns.append(self._expect_identifier("column name"))
            self._expect_symbol(")")
        self._expect_keyword("VALUES")
        rows = [self._parse_value_tuple()]
        while self._match_symbol(","):
            rows.append(self._parse_value_tuple())
        return Insert(
            table=table,
            columns=tuple(columns) if columns is not None else None,
            rows=tuple(rows),
        )

    def _parse_value_tuple(self) -> tuple[Literal, ...]:
        self._expect_symbol("(")
        values = [self._parse_literal()]
        while self._match_symbol(","):
            values.append(self._parse_literal())
        self._expect_symbol(")")
        return tuple(values)

    def _parse_select(self) -> Select:
        self._expect_keyword("SELECT")
        columns = self._parse_select_columns()
        self._expect_keyword("FROM")
        table = self._expect_identifier("table name")
        where = None
        if self._match_keyword("WHERE"):
            where = self._parse_expression()
        order_by = None
        if self._match_keyword("ORDER"):
            self._expect_keyword("BY")
            column = self._expect_identifier("column name")
            descending = False
            if self._match_keyword("DESC"):
                descending = True
            else:
                self._match_keyword("ASC")
            order_by = OrderBy(column=column, descending=descending)
        limit = None
        if self._match_keyword("LIMIT"):
            limit = self._parse_limit()
        return Select(
            table=table,
            columns=tuple(columns),
            where=where,
            order_by=order_by,
            limit=limit,
        )

    def _parse_select_columns(self) -> list[str]:
        if self._match_symbol("*"):
            return ["*"]
        columns = [self._expect_identifier("column name")]
        while self._match_symbol(","):
            columns.append(self._expect_identifier("column name"))
        return columns

    def _parse_limit(self) -> int:
        if self._at_end():
            raise ParseError("expected a number after LIMIT")
        token = self._peek()
        if token.type != "NUMBER":
            raise self._unexpected("expected a whole number after LIMIT")
        self._position += 1
        return int(token.value)

    def _parse_update(self) -> Update:
        self._expect_keyword("UPDATE")
        table = self._expect_identifier("table name")
        self._expect_keyword("SET")
        assignments = [self._parse_assignment()]
        while self._match_symbol(","):
            assignments.append(self._parse_assignment())
        where = None
        if self._match_keyword("WHERE"):
            where = self._parse_expression()
        return Update(
            table=table,
            assignments=tuple(assignments),
            where=where,
        )

    def _parse_assignment(self) -> Assignment:
        column = self._expect_identifier("column name")
        self._expect_equals()
        value = self._parse_literal()
        return Assignment(column=column, value=value)

    def _parse_delete(self) -> Delete:
        self._expect_keyword("DELETE")
        self._expect_keyword("FROM")
        table = self._expect_identifier("table name")
        where = None
        if self._match_keyword("WHERE"):
            where = self._parse_expression()
        return Delete(table=table, where=where)

    def _parse_expression(self) -> Expression:
        return self._parse_or()

    def _parse_or(self) -> Expression:
        expression = self._parse_and()
        while self._match_keyword("OR"):
            expression = Logical("OR", expression, self._parse_and())
        return expression

    def _parse_and(self) -> Expression:
        expression = self._parse_not()
        while self._match_keyword("AND"):
            expression = Logical("AND", expression, self._parse_not())
        return expression

    def _parse_not(self) -> Expression:
        if self._match_keyword("NOT"):
            return Not(self._parse_not())
        return self._parse_primary()

    def _parse_primary(self) -> Expression:
        if self._match_symbol("("):
            expression = self._parse_expression()
            self._expect_symbol(")")
            return expression
        return self._parse_comparison()

    def _parse_comparison(self) -> Comparison:
        column = self._expect_identifier("column name")
        if self._at_end():
            raise ParseError(
                "expected a comparison operator but reached the end of the query"
            )
        token = self._peek()
        if token.type != "OPERATOR" or token.value not in COMPARISON_OPERATORS:
            raise self._unexpected("expected a comparison operator")
        self._position += 1
        value = self._parse_literal()
        return Comparison(column=column, operator=token.value, value=value)

    def _parse_literal(self) -> Literal:
        if self._at_end():
            raise ParseError("expected a value but reached the end of the query")
        token = self._peek()
        if token.type == "NUMBER":
            self._position += 1
            return Literal(int(token.value), "INTEGER")
        if token.type == "FLOAT":
            self._position += 1
            return Literal(float(token.value), "FLOAT")
        if token.type == "STRING":
            self._position += 1
            quote = token.value[0]
            value = token.value[1:-1].replace(quote * 2, quote)
            return Literal(value, "TEXT")
        if token.type == "KEYWORD" and token.value.upper() in BOOLEAN_LITERALS:
            self._position += 1
            return Literal(token.value.upper() == "TRUE", "BOOLEAN")
        raise self._unexpected("expected a value")

    def _at_end(self) -> bool:
        return self._position >= len(self._tokens)

    def _peek(self) -> Token:
        if self._at_end():
            raise ParseError("unexpected end of query")
        return self._tokens[self._position]

    def _check_keyword(self, *words: str) -> bool:
        if self._at_end():
            return False
        token = self._tokens[self._position]
        return token.type == "KEYWORD" and token.value.upper() in words

    def _match_keyword(self, *words: str) -> bool:
        if self._check_keyword(*words):
            self._position += 1
            return True
        return False

    def _expect_keyword(self, word: str) -> None:
        if not self._match_keyword(word):
            raise self._unexpected(f"expected keyword {word}")

    def _check_symbol(self, symbol: str) -> bool:
        if self._at_end():
            return False
        token = self._tokens[self._position]
        return token.type == "SYMBOL" and token.value == symbol

    def _match_symbol(self, symbol: str) -> bool:
        if self._check_symbol(symbol):
            self._position += 1
            return True
        return False

    def _expect_symbol(self, symbol: str) -> None:
        if not self._match_symbol(symbol):
            raise self._unexpected(f"expected {symbol!r}")

    def _expect_identifier(self, what: str) -> str:
        if self._at_end():
            raise ParseError(f"expected {what} but reached the end of the query")
        token = self._peek()
        if token.type != "IDENTIFIER":
            raise self._unexpected(f"expected {what}")
        self._position += 1
        return token.value

    def _expect_equals(self) -> None:
        if self._at_end():
            raise ParseError("expected '=' but reached the end of the query")
        token = self._peek()
        if token.type != "OPERATOR" or token.value != "=":
            raise self._unexpected("expected '='")
        self._position += 1

    def _unexpected(self, message: str) -> ParseError:
        if self._at_end():
            return ParseError(f"{message} but reached the end of the query")
        token = self._peek()
        return ParseError(f"{message} near {token.value!r}")


def parse(sql: str) -> Statement:
    return Parser(tokenize(sql)).parse()
