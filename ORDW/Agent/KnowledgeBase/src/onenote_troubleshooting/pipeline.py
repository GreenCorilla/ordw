from __future__ import annotations

import json
from dataclasses import dataclass

from .auth import GraphTokenProvider
from .chunking import chunk_pages
from .config import Settings
from .delta_store import DeltaStore
from .graph import GraphClient
from .index import RetrievalIndex
from .markdown import html_to_clean_markdown, markdown_to_plain_text
from .models import PageRecord, utc_now_iso
from .onenote import OneNoteReader


@dataclass
class IngestResult:
    pages_written: int
    chunks_written: int
    site_id: str


@dataclass
class IndexResult:
    chunks_indexed: int
    index_path: str


class OneNotePipeline:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        token_provider = GraphTokenProvider(settings)
        self.graph = GraphClient(token_provider=token_provider, base_url=settings.graph_base_url)
        self.reader = OneNoteReader(
            self.graph,
            sharepoint_url=settings.sharepoint_url,
            page_batch_size=settings.page_batch_size,
        )
        self.store = DeltaStore(settings.delta_pages_path, settings.delta_chunks_path)
        self.index = RetrievalIndex(settings.retrieval_index_path)

    def ingest(
        self,
        *,
        modified_since: str | None = None,
        limit: int | None = None,
        mode: str = "overwrite",
    ) -> IngestResult:
        pages: list[PageRecord] = []
        ingested_at = utc_now_iso()
        site_id = self.reader.site_id

        for page_html in self.reader.fetch_page_html(modified_since=modified_since, limit=limit):
            page = page_html.page
            markdown = html_to_clean_markdown(page_html.html, title=page.title)
            pages.append(
                PageRecord(
                    id=page.id,
                    page_id=page.id,
                    title=page.title,
                    markdown=markdown,
                    plain_text=markdown_to_plain_text(markdown),
                    source_url=page.source_url,
                    content_url=page.content_url,
                    site_id=site_id,
                    section_name=page.section_name,
                    notebook_name=page.notebook_name,
                    created_at=page.created_at,
                    last_modified_at=page.last_modified_at,
                    ingested_at=ingested_at,
                    source_doc_id=self.reader.target.source_doc_id,
                    metadata_json=json.dumps(page.raw, default=str),
                )
            )

        chunks = chunk_pages(
            pages,
            max_chars=self.settings.chunk_max_chars,
            overlap_chars=self.settings.chunk_overlap_chars,
        )

        pages_written = self.store.write_pages(pages, mode=mode)
        chunks_written = self.store.write_chunks(chunks, mode=mode)
        return IngestResult(pages_written=pages_written, chunks_written=chunks_written, site_id=site_id)

    def build_index(self) -> IndexResult:
        chunks = self.store.read_chunks()
        indexed = self.index.build(chunks)
        return IndexResult(chunks_indexed=indexed, index_path=str(self.settings.retrieval_index_path))

    def run_all(
        self,
        *,
        modified_since: str | None = None,
        limit: int | None = None,
        mode: str = "overwrite",
    ) -> tuple[IngestResult, IndexResult]:
        ingest_result = self.ingest(modified_since=modified_since, limit=limit, mode=mode)
        index_result = self.build_index()
        return ingest_result, index_result
