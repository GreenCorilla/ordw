from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, TypeVar

from .models import ChunkRecord, PageRecord

T = TypeVar("T", PageRecord, ChunkRecord)


@dataclass
class DeltaStore:
    pages_path: Path
    chunks_path: Path

    def write_pages(self, pages: Iterable[PageRecord], mode: str = "overwrite") -> int:
        return _write_records(self.pages_path, pages, mode=mode)

    def write_chunks(self, chunks: Iterable[ChunkRecord], mode: str = "overwrite") -> int:
        return _write_records(self.chunks_path, chunks, mode=mode)

    def read_chunks(self) -> list[ChunkRecord]:
        try:
            from deltalake import DeltaTable
        except ImportError as exc:
            raise RuntimeError("Install deltalake to read Delta tables.") from exc

        table = DeltaTable(str(self.chunks_path))
        rows = table.to_pyarrow_table().to_pylist()
        return [
            ChunkRecord(
                id=str(row["id"]),
                page_id=str(row["page_id"]),
                title=str(row["title"]),
                chunk_index=int(row["chunk_index"]),
                text=str(row["text"]),
                source_url=row.get("source_url"),
                section_name=row.get("section_name"),
                notebook_name=row.get("notebook_name"),
                last_modified_at=row.get("last_modified_at"),
            )
            for row in rows
        ]


def _write_records(path: Path, records: Iterable[T], mode: str) -> int:
    rows = [record.to_dict() for record in records]
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return 0

    try:
        import pyarrow as pa
        from deltalake import write_deltalake
    except ImportError as exc:
        raise RuntimeError("Install pyarrow and deltalake to write Delta tables.") from exc

    table = pa.Table.from_pylist(rows)
    write_deltalake(str(path), table, mode=mode)
    return len(rows)
