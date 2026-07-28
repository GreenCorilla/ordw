from onenote_troubleshooting.export_ingest import payload_to_page_record


def test_payload_to_page_record_converts_html_to_markdown():
    payload = {
        "pageId": "page-1",
        "title": "Refresh Fix",
        "html": "<html><body><h2>Steps</h2><p>Restart the failed activity.</p></body></html>",
        "sourceUrl": "https://example.test/page",
        "sectionName": "Ops",
    }

    record = payload_to_page_record(
        payload,
        ingested_at="2026-07-28T00:00:00Z",
        default_site_id="riotinto.sharepoint.com:/sites/ORDW",
        default_source_doc_id="doc-1",
    )

    assert record.page_id == "page-1"
    assert record.title == "Refresh Fix"
    assert record.section_name == "Ops"
    assert "Restart the failed activity" in record.markdown
    assert record.source_doc_id == "doc-1"
