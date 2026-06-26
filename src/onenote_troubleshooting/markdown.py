from __future__ import annotations

import re
from html.parser import HTMLParser


def html_to_clean_markdown(html: str, title: str | None = None) -> str:
    """Convert OneNote HTML into compact markdown suitable for retrieval."""

    try:
        from bs4 import BeautifulSoup
        from markdownify import markdownify as md
    except ImportError:
        markdown = _fallback_html_to_text(html)
    else:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "meta", "object"]):
            tag.decompose()
        for element in soup.find_all(True):
            for attr in list(element.attrs):
                if attr.startswith("data-") or attr in {"style", "lang"}:
                    del element.attrs[attr]
        body = soup.body or soup
        markdown = md(
            str(body),
            heading_style="ATX",
            bullets="-",
            strip=["span"],
        )

    markdown = _normalize_markdown(markdown)
    if title:
        heading = f"# {title.strip()}"
        if not markdown.lstrip().startswith("# "):
            markdown = f"{heading}\n\n{markdown}".strip()
    return markdown.strip() + "\n"


def markdown_to_plain_text(markdown: str) -> str:
    text = re.sub(r"```.*?```", " ", markdown, flags=re.DOTALL)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"^[#>*\-\d. ]+", "", text, flags=re.MULTILINE)
    return re.sub(r"\s+", " ", text).strip()


def _normalize_markdown(markdown: str) -> str:
    markdown = markdown.replace("\xa0", " ")
    markdown = re.sub(r"\r\n?", "\n", markdown)
    markdown = re.sub(r"data:image/[^)\s]+", "", markdown)
    markdown = re.sub(r"[ \t]+\n", "\n", markdown)
    markdown = re.sub(r"\n{3,}", "\n\n", markdown)
    markdown = "\n".join(line.rstrip() for line in markdown.splitlines())
    return markdown.strip()


class _TextExtractor(HTMLParser):
    block_tags = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = int(tag[1])
            self.parts.append("\n" + ("#" * level) + " ")
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in self.block_tags:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.parts.append(data)

    def text(self) -> str:
        return "".join(self.parts)


def _fallback_html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    return parser.text()
