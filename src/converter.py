from __future__ import annotations

import hashlib
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from markdownify import markdownify as md

from .models import Article


def html_to_markdown(article: Article, base_url: str) -> str:
    """Convert a Zendesk article HTML body to clean Markdown.

    Keeps headings, code blocks, and links. Removes script/style/nav-like noise.
    Relative links are preserved; image/src links are resolved to absolute URLs so
    they remain usable in local markdown files.
    """
    soup = BeautifulSoup(article.body_html or "", "html.parser")

    # Remove obvious non-content/noise tags if present.
    for tag in soup.find_all(["script", "style", "noscript", "iframe"]):
        tag.decompose()
    for tag in soup.find_all(attrs={"class": re.compile(r"(nav|footer|sidebar|breadcrumb|ads?|promo)", re.I)}):
        tag.decompose()
    for tag in soup.find_all(attrs={"id": re.compile(r"(nav|footer|sidebar|breadcrumb|ads?)", re.I)}):
        tag.decompose()

    # Resolve image sources to absolute URLs for portability.
    for img in soup.find_all("img"):
        src = (img.get("src") or "").strip()
        if src:
            img["src"] = urljoin(base_url.rstrip("/") + "/", src)

    # Keep anchor hrefs as-is (including relative links) to satisfy assignment.
    # But normalize empty/whitespace-only links.
    for a in soup.find_all("a"):
        href = a.get("href")
        if isinstance(href, str):
            a["href"] = href.strip()

    markdown_body = md(
        str(soup),
        heading_style="ATX",
        bullets="-",
        code_language="",
        escape_asterisks=False,
        escape_underscores=False,
    )
    markdown_body = _clean_markdown(markdown_body)

    header = _build_header(article)
    footer = _build_footer(article)
    return f"{header}\n\n{markdown_body}\n\n{footer}\n"


def _build_header(article: Article) -> str:
    # Include "Article URL:" prominently so Gemini answers can cite it naturally.
    lines = [
        f"# {article.title}",
        "",
        f"Article URL: {article.html_url}",
        f"Article ID: {article.article_id}",
        f"Updated At: {article.updated_at}",
    ]
    return "\n".join(lines)


def _build_footer(article: Article) -> str:
    # Repeat citation line at the end so retrieved chunks near the bottom still carry the URL.
    return "\n".join(
        [
            "---",
            f"Source: {article.title}",
            f"Article URL: {article.html_url}",
        ]
    )


def _clean_markdown(text: str) -> str:
    # Normalize line endings and trim trailing spaces.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]

    # Collapse excessive blank lines (max 2 in a row).
    cleaned: list[str] = []
    blank_count = 0
    for line in lines:
        if line.strip() == "":
            blank_count += 1
            if blank_count > 2:
                continue
        else:
            blank_count = 0
        cleaned.append(line)

    # Remove common Zendesk UI artifacts if they leak into body.
    filtered: list[str] = []
    for line in cleaned:
        stripped = line.strip()
        if stripped.lower() in {"was this article helpful?", "yes no"}:
            continue
        filtered.append(line)

    return "\n".join(filtered).strip()


def compute_content_hash(markdown_content: str) -> str:
    normalized = markdown_content.replace("\r\n", "\n").replace("\r", "\n").strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def markdown_filename(slug: str) -> str:
    safe = slug.strip() or "article"
    return f"{safe}.md"
