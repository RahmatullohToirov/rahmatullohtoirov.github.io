"""Print the same local findings page, with its hyperlinks, as a one-page handout."""

from pathlib import Path
from playwright.sync_api import sync_playwright

docs = Path(__file__).resolve().parents[1] / "docs"
with sync_playwright() as engine:
    browser = engine.chromium.launch()
    page = browser.new_page(
        viewport={"width": 794, "height": 1122}, java_script_enabled=False
    )
    page.emulate_media(media="print")
    page.goto((docs / "findings.html").as_uri())
    page.evaluate("document.fonts.ready")
    page.locator("article h2 a").evaluate_all("""links => {
        const canonical = document.querySelector("link[rel=canonical]").href;
        for (const link of links) link.href = canonical + link.hash;
    }""")
    assert page.locator("footer").bounding_box()["y"] < 1090
    for entry in page.locator(".finding").all():
        assert entry.evaluate("e=>e.scrollHeight<=e.clientHeight+1")
    page.pdf(
        path=docs / "rahmatulloh-toirov-research.pdf",
        prefer_css_page_size=True,
        print_background=True,
        tagged=True,
    )
    browser.close()
