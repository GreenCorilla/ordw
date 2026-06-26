from __future__ import annotations

import base64
from dataclasses import dataclass
from urllib.parse import parse_qs, unquote, urlparse


@dataclass(frozen=True)
class SharePointTarget:
    original_url: str
    hostname: str
    site_path: str
    web_path: str
    source_doc_id: str | None = None


def parse_sharepoint_url(url: str) -> SharePointTarget:
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError(f"Expected an absolute SharePoint URL, got: {url}")

    path_parts = [part for part in parsed.path.split("/") if part]
    site_path = ""
    for marker in ("sites", "teams"):
        if marker in path_parts:
            idx = path_parts.index(marker)
            if len(path_parts) > idx + 1:
                site_path = "/" + "/".join(path_parts[idx : idx + 2])
                break

    query = parse_qs(parsed.query)
    source_doc_id = None
    if query.get("sourcedoc"):
        source_doc_id = unquote(query["sourcedoc"][0]).strip("{}")

    return SharePointTarget(
        original_url=url,
        hostname=parsed.netloc,
        site_path=site_path,
        web_path=parsed.path,
        source_doc_id=source_doc_id,
    )


def share_url_to_graph_share_id(url: str) -> str:
    """Convert a sharing URL into the Microsoft Graph /shares/{id} token."""

    encoded = base64.urlsafe_b64encode(url.encode("utf-8")).decode("ascii").rstrip("=")
    return f"u!{encoded}"
