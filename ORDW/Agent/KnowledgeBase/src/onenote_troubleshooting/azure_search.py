from __future__ import annotations

from dataclasses import dataclass

from .config import Settings
from .delta_store import DeltaStore
from .index import SearchResult
from .models import ChunkRecord


@dataclass
class SearchPushResult:
    documents_uploaded: int
    index_name: str


class AzureSearchIndexer:
    """Push normalized retrieval chunks into Azure AI Search."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def ensure_index(self) -> None:
        endpoint = self._require_endpoint()
        index_name = self._require_index_name()

        try:
            from azure.core.credentials import AzureKeyCredential
            from azure.search.documents.indexes import SearchIndexClient
            from azure.search.documents.indexes.models import (
                CorsOptions,
                SearchableField,
                SearchFieldDataType,
                SearchIndex,
                SimpleField,
            )
        except ImportError as exc:
            raise RuntimeError("Install azure-search-documents to manage Azure AI Search indexes.") from exc

        client = SearchIndexClient(endpoint=endpoint, credential=AzureKeyCredential(self._require_key()))
        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String, key=True, filterable=True),
            SimpleField(name="chunk_id", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="page_id", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="title", type=SearchFieldDataType.String, filterable=True, sortable=True),
            SearchableField(name="content", type=SearchFieldDataType.String),
            SimpleField(name="source_url", type=SearchFieldDataType.String, filterable=False),
            SimpleField(name="section_name", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="notebook_name", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="last_modified_at", type=SearchFieldDataType.String, filterable=True, sortable=True),
        ]
        index = SearchIndex(
            name=index_name,
            fields=fields,
            cors_options=CorsOptions(allowed_origins=["*"], max_age_in_seconds=300),
        )
        client.create_or_update_index(index)

    def push_delta_chunks(self) -> SearchPushResult:
        self.ensure_index()
        chunks = DeltaStore(self.settings.delta_pages_path, self.settings.delta_chunks_path).read_chunks()
        return self.push_chunks(chunks)

    def push_chunks(self, chunks: list[ChunkRecord]) -> SearchPushResult:
        endpoint = self._require_endpoint()
        index_name = self._require_index_name()

        try:
            from azure.core.credentials import AzureKeyCredential
            from azure.search.documents import SearchClient
        except ImportError as exc:
            raise RuntimeError("Install azure-search-documents to upload Azure AI Search documents.") from exc

        client = SearchClient(
            endpoint=endpoint,
            index_name=index_name,
            credential=AzureKeyCredential(self._require_key()),
        )
        documents = [_chunk_to_search_document(chunk) for chunk in chunks]
        for batch_start in range(0, len(documents), 1000):
            client.upload_documents(documents[batch_start : batch_start + 1000])
        return SearchPushResult(documents_uploaded=len(documents), index_name=index_name)

    def search(self, query: str, top_k: int = 5) -> list[SearchResult]:
        endpoint = self._require_endpoint()
        index_name = self._require_index_name()

        try:
            from azure.core.credentials import AzureKeyCredential
            from azure.search.documents import SearchClient
        except ImportError as exc:
            raise RuntimeError("Install azure-search-documents to query Azure AI Search.") from exc

        client = SearchClient(
            endpoint=endpoint,
            index_name=index_name,
            credential=AzureKeyCredential(self._require_query_key()),
        )
        results: list[SearchResult] = []
        for document in client.search(search_text=query, top=top_k):
            chunk = ChunkRecord(
                id=str(document.get("chunk_id") or document["id"]),
                page_id=str(document.get("page_id") or ""),
                title=str(document.get("title") or "Untitled OneNote page"),
                chunk_index=0,
                text=str(document.get("content") or ""),
                source_url=document.get("source_url"),
                section_name=document.get("section_name"),
                notebook_name=document.get("notebook_name"),
                last_modified_at=document.get("last_modified_at"),
            )
            results.append(SearchResult(chunk=chunk, score=float(document.get("@search.score") or 0.0)))
        return results

    def _require_endpoint(self) -> str:
        endpoint = self.settings.azure_search_endpoint
        if not endpoint:
            raise ValueError("AZURE_SEARCH_ENDPOINT is required.")
        return endpoint.rstrip("/")

    def _require_index_name(self) -> str:
        index_name = self.settings.azure_search_index_name
        if not index_name:
            raise ValueError("AZURE_SEARCH_INDEX_NAME is required.")
        return index_name

    def _require_key(self) -> str:
        key = self.settings.azure_search_admin_key
        if key is None or not key.get_secret_value():
            raise ValueError("AZURE_SEARCH_ADMIN_KEY is required.")
        return key.get_secret_value()

    def _require_query_key(self) -> str:
        query_key = self.settings.azure_search_query_key
        if query_key is not None and query_key.get_secret_value():
            return query_key.get_secret_value()
        return self._require_key()


def _chunk_to_search_document(chunk: ChunkRecord) -> dict[str, object]:
    document = {
        "id": _sanitize_key(chunk.id),
        "chunk_id": chunk.id,
        "page_id": chunk.page_id,
        "title": chunk.title,
        "content": chunk.text,
        "source_url": chunk.source_url,
        "section_name": chunk.section_name,
        "notebook_name": chunk.notebook_name,
        "last_modified_at": chunk.last_modified_at,
    }
    return {key: value for key, value in document.items() if value is not None}


def _sanitize_key(value: str) -> str:
    import base64

    return base64.urlsafe_b64encode(value.encode("utf-8")).decode("ascii").rstrip("=")
