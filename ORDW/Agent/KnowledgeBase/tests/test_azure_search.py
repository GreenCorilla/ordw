from onenote_troubleshooting.azure_search import _chunk_to_search_document
from onenote_troubleshooting.models import ChunkRecord


def test_chunk_to_search_document_keeps_original_chunk_id_and_safe_key():
    chunk = ChunkRecord(
        id="page-1:0:abc123",
        page_id="page-1",
        title="Troubleshooting",
        chunk_index=0,
        text="Restart the failed activity.",
        source_url="https://example.test/page",
        section_name="Ops",
        notebook_name="ORDW",
        last_modified_at="2026-07-28T00:00:00Z",
    )

    document = _chunk_to_search_document(chunk)

    assert document["id"] != chunk.id
    assert ":" not in document["id"]
    assert document["chunk_id"] == chunk.id
    assert document["content"] == "Restart the failed activity."
