from __future__ import annotations

import hashlib
import re
from typing import Iterable

from .models import ChunkRecord, PageRecord


def chunk_page(
    page: PageRecord,
    *,
    max_chars: int = 1400,
    overlap_chars: int = 180,
) -> list[ChunkRecord]:
    blocks = _markdown_blocks(page.markdown)
    chunks: list[str] = []
    current = ""

    for block in blocks:
        candidate = f"{current}\n\n{block}".strip() if current else block
        if len(candidate) <= max_chars:
            current = candidate
            continue

        if current:
            chunks.append(current)
        current = block

        while len(current) > max_chars:
            chunks.append(current[:max_chars].strip())
            current = current[max(0, max_chars - overlap_chars) :].strip()

    if current:
        chunks.append(current)

    records: list[ChunkRecord] = []
    for idx, text in enumerate(chunks):
        clean_text = re.sub(r"\s+", " ", text).strip()
        if not clean_text:
            continue
        chunk_id = _chunk_id(page.page_id, idx, clean_text)
        records.append(
            ChunkRecord(
                id=chunk_id,
                page_id=page.page_id,
                title=page.title,
                chunk_index=idx,
                text=clean_text,
                source_url=page.source_url,
                section_name=page.section_name,
                notebook_name=page.notebook_name,
                last_modified_at=page.last_modified_at,
            )
        )
    return records


def chunk_pages(
    pages: Iterable[PageRecord],
    *,
    max_chars: int = 1400,
    overlap_chars: int = 180,
) -> list[ChunkRecord]:
    chunks: list[ChunkRecord] = []
    for page in pages:
        chunks.extend(chunk_page(page, max_chars=max_chars, overlap_chars=overlap_chars))
    return chunks


def _markdown_blocks(markdown: str) -> list[str]:
    rough_blocks = re.split(r"\n(?=#{1,6}\s)|\n{2,}", markdown)
    return [block.strip() for block in rough_blocks if block.strip()]


def _chunk_id(page_id: str, index: int, text: str) -> str:
    digest = hashlib.sha256(f"{page_id}:{index}:{text}".encode("utf-8")).hexdigest()[:24]
    return f"{page_id}:{index}:{digest}"
