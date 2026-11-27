"""Automated web search for company products, services, and latest engineering/AI work."""

from __future__ import annotations

from dataclasses import dataclass

from ddgs import DDGS


@dataclass
class SearchSnippet:
    title: str
    body: str
    url: str


def search_company_work(company_name: str, role_title: str = "", max_results: int = 8) -> list[SearchSnippet]:
    """Search the web for a company's latest products, engineering work, and announcements."""
    if not company_name.strip():
        return []

    queries = [
        f'"{company_name}" latest product launch OR announcement OR engineering blog',
        f'"{company_name}" AI OR platform OR technology stack {role_title}'.strip(),
    ]

    seen_urls: set[str] = set()
    snippets: list[SearchSnippet] = []

    try:
        with DDGS() as ddgs:
            for query in queries:
                results = ddgs.text(query, max_results=max(3, max_results // 2))
                for item in results or []:
                    url = item.get("href") or item.get("link") or ""
                    if not url or url in seen_urls:
                        continue
                    seen_urls.add(url)
                    snippets.append(
                        SearchSnippet(
                            title=item.get("title", "").strip(),
                            body=item.get("body", "").strip(),
                            url=url,
                        )
                    )
                    if len(snippets) >= max_results:
                        return snippets
    except Exception:
        # Web search is best-effort; if offline or rate-limited, return whatever was gathered.
        return snippets

    return snippets


def format_search_snippets(snippets: list[SearchSnippet]) -> str:
    """Format search snippets into a compact prompt context block."""
    if not snippets:
        return "No live web search results were retrieved. Rely on any company details present in the Job Description."

    lines: list[str] = []
    for idx, s in enumerate(snippets, start=1):
        lines.append(f"[{idx}] {s.title}\nURL: {s.url}\nSummary: {s.body}")
    return "\n\n".join(lines)
