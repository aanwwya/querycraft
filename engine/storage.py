from __future__ import annotations

import json
import os
import tempfile
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from engine.errors import StorageError, TableExistsError, TableNotFoundError
from engine.types import (
    Column,
    check_primary_keys,
    normalize_row,
    validate_identifier,
    validate_schema,
)


@dataclass
class Table:
    name: str
    columns: tuple[Column, ...]
    rows: list[dict[str, object]] = field(default_factory=list)

    def validate(self) -> None:
        validate_identifier("table", self.name)
        validate_schema(self.columns)
        self.rows = [normalize_row(self.columns, row) for row in self.rows]
        check_primary_keys(self.columns, self.rows)

    def to_dict(self) -> dict[str, object]:
        return {
            "schema": {"columns": [column.to_dict() for column in self.columns]},
            "rows": self.rows,
        }

    @classmethod
    def from_dict(cls, name: str, payload: dict) -> Table:
        try:
            schema = payload["schema"]
            columns = tuple(
                Column(
                    name=column["name"],
                    data_type=column["type"],
                    primary_key=column.get("primary_key", False),
                )
                for column in schema["columns"]
            )
            rows = list(payload["rows"])
        except (KeyError, TypeError) as error:
            raise StorageError(f"table '{name}' is malformed: {error}") from error

        table = cls(name=name, columns=columns, rows=rows)
        table.validate()
        return table


class Storage(ABC):
    @abstractmethod
    def list_tables(self) -> list[str]: ...

    @abstractmethod
    def table_exists(self, name: str) -> bool: ...

    @abstractmethod
    def create_table(self, name: str, columns: Sequence[Column]) -> Table: ...

    @abstractmethod
    def drop_table(self, name: str) -> None: ...

    @abstractmethod
    def load_table(self, name: str) -> Table: ...

    @abstractmethod
    def save_table(self, table: Table) -> None: ...


class JsonStorage(Storage):
    def __init__(self, data_dir: str | Path) -> None:
        self._data_dir = Path(data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)

    @property
    def data_dir(self) -> Path:
        return self._data_dir

    def list_tables(self) -> list[str]:
        return sorted(path.stem for path in self._data_dir.glob("*.json"))

    def table_exists(self, name: str) -> bool:
        return self._path(name).exists()

    def create_table(self, name: str, columns: Sequence[Column]) -> Table:
        if self._path(name).exists():
            raise TableExistsError(name)
        table = Table(name=name, columns=tuple(columns), rows=[])
        self.save_table(table)
        return table

    def drop_table(self, name: str) -> None:
        path = self._path(name)
        if not path.exists():
            raise TableNotFoundError(name)
        path.unlink()

    def load_table(self, name: str) -> Table:
        path = self._path(name)
        if not path.exists():
            raise TableNotFoundError(name)

        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise StorageError(f"table '{name}' contains invalid json") from error

        return Table.from_dict(name, payload)

    def save_table(self, table: Table) -> None:
        table.validate()
        self._write_json(self._path(table.name), table.to_dict())

    def _path(self, name: str) -> Path:
        validate_identifier("table", name)
        return self._data_dir / f"{name}.json"

    def _write_json(self, path: Path, payload: object) -> None:
        handle, temporary = tempfile.mkstemp(
            dir=self._data_dir, prefix=f".{path.stem}-", suffix=".tmp"
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                json.dump(payload, file, indent=2)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, path)
        except BaseException:
            if os.path.exists(temporary):
                os.unlink(temporary)
            raise
