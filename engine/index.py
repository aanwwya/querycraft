from __future__ import annotations

from engine.storage import Storage, Table


class PrimaryKeyIndex:
    def __init__(self, table: Table) -> None:
        primary_key = next(
            column for column in table.columns if column.primary_key
        )
        self.column = primary_key.name
        self._positions = {
            row[primary_key.name]: position
            for position, row in enumerate(table.rows)
        }

    def lookup(self, value: object) -> int | None:
        return self._positions.get(value)

    def __len__(self) -> int:
        return len(self._positions)


class IndexManager:
    def __init__(self, storage: Storage) -> None:
        self._storage = storage
        self._indexes: dict[str, PrimaryKeyIndex] = {}

    def rebuild_all(self) -> None:
        self._indexes.clear()
        for name in self._storage.list_tables():
            self.refresh(name)

    def get(self, name: str) -> PrimaryKeyIndex:
        index = self._indexes.get(name)
        if index is None:
            self.refresh(name)
            index = self._indexes[name]
        return index

    def refresh(self, name: str) -> None:
        table = self._storage.load_table(name)
        self._indexes[name] = PrimaryKeyIndex(table)
