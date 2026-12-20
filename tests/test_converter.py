from src.converter import compute_content_hash, html_to_markdown
from src.models import Article


def make_article(body_html: str) -> Article:
    return Article(
        article_id=123,
        title="Sample Article",
        slug="sample-article",
        html_url="https://support.optisigns.com/hc/en-us/articles/123-sample-article",
        body_html=body_html,
        updated_at="2026-01-01T00:00:00Z",
    )


def test_html_to_markdown_keeps_heading_code_and_relative_link():
    html = """
    <h2>Steps</h2>
    <p>See <a href="/hc/en-us/articles/360016981853">relative guide</a>.</p>
    <pre><code>line 1
line 2</code></pre>
    <script>console.log('x')</script>
    """
    md_text = html_to_markdown(make_article(html), base_url="https://support.optisigns.com")

    assert "# Sample Article" in md_text
    assert "Article URL: https://support.optisigns.com/hc/en-us/articles/123-sample-article" in md_text
    assert "## Steps" in md_text
    assert "[relative guide](/hc/en-us/articles/360016981853)" in md_text
    assert "line 1" in md_text
    assert "console.log" not in md_text


def test_html_to_markdown_removes_nav_noise_and_collapses_blank_lines():
    html = """
    <div class="nav">Menu</div>
    <p>Hello</p>
    <p></p>
    <p></p>
    <p></p>
    <div id="footer">Footer</div>
    <p>World</p>
    """
    md_text = html_to_markdown(make_article(html), base_url="https://support.optisigns.com")

    assert "Menu" not in md_text
    assert "Footer" not in md_text
    assert "Hello" in md_text
    assert "World" in md_text
    assert "\n\n\n\n" not in md_text


def test_content_hash_is_stable_for_equivalent_content():
    a = compute_content_hash("hello\nworld\n")
    b = compute_content_hash("hello\r\nworld\r\n")
    c = compute_content_hash("hello\nworld")
    assert a == b == c
