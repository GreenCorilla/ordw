from onenote_troubleshooting.sharepoint import parse_sharepoint_url, share_url_to_graph_share_id


URL = "https://riotinto.sharepoint.com/sites/ORDW/_layouts/Doc.aspx?sourcedoc={13C2CE08-9AD7-470A-9269-49B5BCE14107}&end=()&end"


def test_parse_sharepoint_url_from_onenote_doc_link():
    target = parse_sharepoint_url(URL)

    assert target.hostname == "riotinto.sharepoint.com"
    assert target.site_path == "/sites/ORDW"
    assert target.source_doc_id == "13C2CE08-9AD7-470A-9269-49B5BCE14107"


def test_share_url_to_graph_share_id_is_graph_compatible():
    share_id = share_url_to_graph_share_id(URL)

    assert share_id.startswith("u!")
    assert "=" not in share_id
