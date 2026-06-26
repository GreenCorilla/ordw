from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Iterable

from .auth import GraphTokenProvider


@dataclass
class GraphClient:
    token_provider: GraphTokenProvider
    base_url: str = "https://graph.microsoft.com/v1.0"
    timeout_seconds: float = 60.0
    max_retries: int = 4

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, object] | None = None,
        headers: dict[str, str] | None = None,
        absolute: bool = False,
    ):
        try:
            import httpx
        except ImportError as exc:
            raise RuntimeError("Install httpx to call Microsoft Graph.") from exc

        url = path if absolute else f"{self.base_url.rstrip('/')}/{path.lstrip('/')}"
        request_headers = {
            "Authorization": f"Bearer {self.token_provider.get_token()}",
            "Accept": "application/json",
        }
        if headers:
            request_headers.update(headers)

        last_response = None
        with httpx.Client(timeout=self.timeout_seconds, follow_redirects=True) as client:
            for attempt in range(self.max_retries + 1):
                response = client.request(
                    method,
                    url,
                    params=params if not absolute else None,
                    headers=request_headers,
                )
                last_response = response
                if response.status_code not in (429, 500, 502, 503, 504):
                    break
                retry_after = response.headers.get("Retry-After")
                sleep_seconds = float(retry_after) if retry_after else min(2**attempt, 20)
                time.sleep(sleep_seconds)

        assert last_response is not None
        if last_response.is_error:
            raise RuntimeError(
                f"Graph {method} {url} failed with {last_response.status_code}: "
                f"{last_response.text[:1000]}"
            )
        return last_response

    def get_json(self, path: str, params: dict[str, object] | None = None) -> dict[str, object]:
        return self.request("GET", path, params=params).json()

    def get_text(
        self,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        absolute: bool = False,
    ) -> str:
        response = self.request("GET", path, headers=headers, absolute=absolute)
        return response.text

    def get_paged(
        self,
        path: str,
        *,
        params: dict[str, object] | None = None,
    ) -> Iterable[dict[str, object]]:
        page = self.get_json(path, params=params)
        while True:
            values = page.get("value", [])
            if not isinstance(values, list):
                raise RuntimeError(f"Graph page response did not contain a list value: {page}")
            for item in values:
                if isinstance(item, dict):
                    yield item

            next_link = page.get("@odata.nextLink")
            if not next_link:
                return
            page = self.request("GET", str(next_link), absolute=True).json()
