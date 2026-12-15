from __future__ import annotations


class EngineError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class SqlSyntaxError(EngineError):
    def __init__(self, message: str) -> None:
        super().__init__("SYNTAX_ERROR", message)


class TableNotFoundError(EngineError):
    def __init__(self, table: str) -> None:
        super().__init__("TABLE_NOT_FOUND", f"table '{table}' does not exist")


class TableExistsError(EngineError):
    def __init__(self, table: str) -> None:
        super().__init__("TABLE_EXISTS", f"table '{table}' already exists")


class InvalidIdentifierError(EngineError):
    def __init__(self, kind: str, name: object) -> None:
        super().__init__(
            "INVALID_IDENTIFIER",
            (
                f"invalid {kind} name {name!r}: use letters, digits and underscores, "
                "starting with a letter or underscore"
            ),
        )


class SchemaError(EngineError):
    def __init__(self, message: str) -> None:
        super().__init__("SCHEMA_ERROR", message)


class UnknownColumnError(EngineError):
    def __init__(self, column: str, table: str) -> None:
        super().__init__(
            "UNKNOWN_COLUMN",
            f"column '{column}' does not exist in table '{table}'",
        )


class TypeMismatchError(EngineError):
    def __init__(self, column: str, expected: str, value: object) -> None:
        super().__init__(
            "TYPE_MISMATCH",
            (
                f"column '{column}' expects {expected} "
                f"but got {type(value).__name__} ({value!r})"
            ),
        )


class DuplicatePrimaryKeyError(EngineError):
    def __init__(self, column: str, value: object) -> None:
        super().__init__(
            "DUPLICATE_PRIMARY_KEY",
            f"duplicate primary key value {value!r} for column '{column}'",
        )


class StorageError(EngineError):
    def __init__(self, message: str) -> None:
        super().__init__("STORAGE_ERROR", message)
