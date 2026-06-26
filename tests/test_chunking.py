from onenote_troubleshooting.chunking import chunk_page
from onenote_troubleshooting.models import PageRecord


def test_chunk_page_preserves_lineage():
    page = PageRecord(
        id="page-1",
        page_id="page-1",
        title="Troubleshooting",
        markdown="# Troubleshooting\n\nRestart the job.\n\nCheck the logs.",
        plain_text="Troubleshooting Restart the job. Check the logs.",
        source_url="https://example.test/page",
        content_url=None,
        site_id="site-1",
        section_name="Ops",
        notebook_name="Runbooks",
        created_at=None,
        last_modified_at="2026-06-26T00:00:00Z",
        ingested_at="2026-06-26T00:00:00Z",
        source_doc_id="doc-1",
        metadata_json="{}",
    )

    chunks = chunk_page(page, max_chars=80, overlap_chars=10)

    assert chunks
    assert chunks[0].page_id == "page-1"
    assert chunks[0].section_name == "Ops"
    assert "Restart" in chunks[0].text
