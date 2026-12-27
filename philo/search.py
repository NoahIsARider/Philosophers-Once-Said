"""Web search, normalised into small structured hits.

The old version returned one big blob of scraped text and then stuffed it into
the dialogue history as a fake user/assistant turn.  That polluted the context:
the model started to believe the user had sent the search results.  Hits are now
first-class values, rendered into a single, disposable context block.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence
from urllib.parse import quote

from bs4 import BeautifulSoup


@dataclass(frozen=True)
class SearchHit:
    title: str
    url: str = ""
    snippet: str = ""


def parse_baidu_html(html: str, limit: int = 5) -> list[SearchHit]:
    """Extract results from a Baidu SERP.  Pure function, easy to test."""
    if not html or limit <= 0:
        return []

    soup = BeautifulSoup(html, "html.parser")
    hits: list[SearchHit] = []
    for container in soup.select(".c-container")[:limit]:
        title_el = container.select_one("h3")
        title = title_el.get_text(" ", strip=True) if title_el else ""

        link_el = container.select_one("h3 a[href]") or container.select_one("a[href]")
        url = (link_el.get("href") or "").strip() if link_el else ""

        snippet_el = (
            container.select_one(".content-right_8Zs40")
            or container.select_one(".content-right")
            or container.select_one("[class*=content-right]")
        )
        if snippet_el is not None:
            snippet = snippet_el.get_text(" ", strip=True)
        else:
            snippet = container.get_text(" ", strip=True)[:200]

        if title or snippet:
            hits.append(SearchHit(title=title, url=url, snippet=snippet))
    return hits


def build_context_block(hits: Sequence[SearchHit]) -> str:
    """Render hits as one system message.  Returns '' when there is nothing."""
    if not hits:
        return ""
    lines = ["以下是检索到的资料，只作参考，不必逐字引用，也不要把它们当成用户说过的话："]
    for index, hit in enumerate(hits, start=1):
        head = f"[{index}] {hit.title}".rstrip()
        if hit.url:
            head = f"{head} — {hit.url}"
        lines.append(head)
        if hit.snippet:
            lines.append(hit.snippet)
        lines.append("")
    return "\n".join(lines).strip()


def format_hits(hits: Iterable[SearchHit]) -> str:
    """Human-readable rendering for the GUI."""
    blocks = []
    for index, hit in enumerate(hits, start=1):
        block = f"[{index}] {hit.title}"
        if hit.url:
            block += f"\n    {hit.url}"
        if hit.snippet:
            block += f"\n    {hit.snippet}"
        blocks.append(block)
    return "\n\n".join(blocks)


class PlaywrightSearcher:
    """Scrape Baidu with a real browser, then parse with :func:`parse_baidu_html`."""

    def __init__(self, headless: bool = True, timeout_ms: int = 20000) -> None:
        self.headless = headless
        self.timeout_ms = timeout_ms

    def search(self, query: str, limit: int = 5) -> list[SearchHit]:
        from playwright.sync_api import sync_playwright  # imported lazily: heavy

        url = f"https://www.baidu.com/s?wd={quote(query)}"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=self.headless)
            try:
                page = browser.new_page()
                page.goto(url, timeout=self.timeout_ms)
                page.wait_for_timeout(1500)
                return parse_baidu_html(page.content(), limit=limit)
            finally:
                browser.close()


class TavilySearcher:
    """Structured search API — no browser, no selector breakage."""

    endpoint = "https://api.tavily.com/search"

    def __init__(self, api_key: str, timeout: float = 20.0) -> None:
        if not api_key:
            raise ValueError("TavilySearcher 需要一个 API key")
        self.api_key = api_key
        self.timeout = timeout

    def search(self, query: str, limit: int = 5) -> list[SearchHit]:
        import requests

        response = requests.post(
            self.endpoint,
            json={"api_key": self.api_key, "query": query, "max_results": limit},
            timeout=self.timeout,
        )
        response.raise_for_status()
        payload = response.json()
        return [
            SearchHit(
                title=(item.get("title") or "").strip(),
                url=(item.get("url") or "").strip(),
                snippet=(item.get("content") or "").strip(),
            )
            for item in payload.get("results", [])[:limit]
        ]


def build_searcher(settings) -> object | None:
    """Pick a search backend from settings; ``None`` disables search."""
    if settings.search_provider == "playwright":
        return PlaywrightSearcher()
    if settings.search_provider == "tavily":
        return TavilySearcher(settings.tavily_api_key or "")
    return None
