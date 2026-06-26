from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import quote

from .graph import GraphClient
from .sharepoint import SharePointTarget, parse_sharepoint_url, share_url_to_graph_share_id


@dataclass
class OneNotePage:
    id: str
    title: str
    created_at: str | None
    last_modified_at: str | None
    content_url: str | None
    source_url: str | None
    section_name: str | None
    notebook_name: str | None
    raw: dict[str, object]


@dataclass
class OneNotePageHtml:
    page: OneNotePage
    html: str


class OneNoteReader:
    def __init__(self, graph: GraphClient, sharepoint_url: str, page_batch_size: int = 100) -> None:
        self.graph = graph
        self.target: SharePointTarget = parse_sharepoint_url(sharepoint_url)
        self.page_batch_size = page_batch_size
        self._site_id: str | None = None

    @property
    def site_id(self) -> str:
        if self._site_id is None:
            self._site_id = self.resolve_site_id()
        return self._site_id

    def resolve_site_id(self) -> str:
        if not self.target.site_path:
            raise ValueError(
                "Could not infer a SharePoint site path from the URL. "
                "Expected a path like /sites/<name> or /teams/<name>."
            )
        site = self.graph.get_json(f"sites/{self.target.hostname}:{self.target.site_path}")
        site_id = site.get("id")
        if not isinstance(site_id, str):
            raise RuntimeError(f"Graph site response did not include an id: {site}")
        return site_id

    def resolve_drive_item_from_link(self) -> dict[str, object] | None:
        """Best-effort resolver for the original Doc.aspx link."""

        share_id = share_url_to_graph_share_id(self.target.original_url)
        try:
            return self.graph.get_json(f"shares/{quote(share_id, safe='')}/driveItem")
        except RuntimeError:
            return None

    def list_pages(self, modified_since: str | None = None, limit: int | None = None) -> Iterable[OneNotePage]:
        params: dict[str, object] = {
            "$top": self.page_batch_size,
            "$select": "id,title,createdDateTime,lastModifiedDateTime,contentUrl,links,parentSection,parentNotebook,self",
            "$expand": "parentSection,parentNotebook",
            "$orderby": "lastModifiedDateTime desc",
        }
        if modified_since:
            params["$filter"] = f"lastModifiedDateTime ge {modified_since}"

        count = 0
        endpoint = f"sites/{self.site_id}/onenote/pages"
        for item in self.graph.get_paged(endpoint, params=params):
            yield self._page_from_graph_item(item)
            count += 1
            if limit is not None and count >= limit:
                return

    def get_page_html(self, page_id: str) -> str:
        encoded_page_id = quote(page_id, safe="")
        endpoint = f"sites/{self.site_id}/onenote/pages/{encoded_page_id}/content"
        return self.graph.get_text(endpoint, headers={"Accept": "text/html"})

    def fetch_page_html(
        self,
        modified_since: str | None = None,
        limit: int | None = None,
    ) -> Iterable[OneNotePageHtml]:
        for page in self.list_pages(modified_since=modified_since, limit=limit):
            yield OneNotePageHtml(page=page, html=self.get_page_html(page.id))

    def _page_from_graph_item(self, item: dict[str, object]) -> OneNotePage:
        links = item.get("links") if isinstance(item.get("links"), dict) else {}
        one_note_web_url = None
        if isinstance(links, dict):
            one_note_client_url = links.get("oneNoteWebUrl")
            if isinstance(one_note_client_url, dict):
                raw_href = one_note_client_url.get("href")
                one_note_web_url = raw_href if isinstance(raw_href, str) else None

        section = item.get("parentSection") if isinstance(item.get("parentSection"), dict) else {}
        notebook = item.get("parentNotebook") if isinstance(item.get("parentNotebook"), dict) else {}

        return OneNotePage(
            id=str(item["id"]),
            title=str(item.get("title") or "Untitled OneNote page"),
            created_at=_as_optional_str(item.get("createdDateTime")),
            last_modified_at=_as_optional_str(item.get("lastModifiedDateTime")),
            content_url=_as_optional_str(item.get("contentUrl")),
            source_url=one_note_web_url,
            section_name=_as_optional_str(section.get("displayName") if isinstance(section, dict) else None),
            notebook_name=_as_optional_str(notebook.get("displayName") if isinstance(notebook, dict) else None),
            raw=json.loads(json.dumps(item, default=str)),
        )


def _as_optional_str(value: object) -> str | None:
    return value if isinstance(value, str) and value else None
