import re
from dataclasses import dataclass


@dataclass
class Token:
    type: str
    value: str


KEYWORDS = {
    "SELECT",
    "FROM",
    "WHERE",
    "CREATE",
    "TABLE",
    "INSERT",
    "INTO",
    "VALUES",
    "UPDATE",
    "SET",
    "DELETE",
    "INTEGER",
    "FLOAT",
    "TEXT",
    "BOOLEAN",
    "PRIMARY",
    "KEY",
    "AND",
    "OR",
    "NOT",
    "ORDER",
    "BY",
    "ASC",
    "DESC",
    "LIMIT",
    "TRUE",
    "FALSE",
}


def tokenize(sql: str) -> list[Token]:
    tokens = []
    position = 0

    while position < len(sql):
        # skip whitespace
        if sql[position].isspace():
            position += 1
            continue

        # recognise quoted strings
        if sql[position] in ("'", '"'):
            quote = sql[position]
            start = position
            position += 1

            while position < len(sql):
                if sql[position] == quote:
                    if position + 1 < len(sql) and sql[position + 1] == quote:
                        position += 2
                        continue

                    position += 1
                    break

                position += 1
            else:
                raise ValueError("unterminated string")

            tokens.append(Token("STRING", sql[start:position]))
            continue

        # recognise numbers
        if sql[position].isdigit():
            match = re.match(r"\d+(\.\d+)?", sql[position:])
            value = match.group()

            # reject malformed decimal numbers
            end = position + len(value)
            if end < len(sql) and sql[end] == ".":
                raise ValueError("invalid number")

            token_type = "FLOAT" if "." in value else "NUMBER"
            tokens.append(Token(token_type, value))
            position += len(value)
            continue

        # recognise words
        if sql[position].isalpha() or sql[position] == "_":
            match = re.match(r"[a-zA-Z_][a-zA-Z0-9_]*", sql[position:])
            value = match.group()

            token_type = "KEYWORD" if value.upper() in KEYWORDS else "IDENTIFIER"

            tokens.append(Token(token_type, value))
            position += len(value)
            continue

        # recognise operators
        operator = next(
            (
                op
                for op in (">=", "<=", "!=", "<>", "=", ">", "<")
                if sql.startswith(op, position)
            ),
            None,
        )

        if operator:
            tokens.append(Token("OPERATOR", operator))
            position += len(operator)
            continue

        # recognise symbols
        if sql[position] in ",();*":
            tokens.append(Token("SYMBOL", sql[position]))
            position += 1
            continue

        raise ValueError(f"unexpected character: {sql[position]}")

    return tokens
