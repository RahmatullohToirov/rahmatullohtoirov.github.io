"""Check both pages, including motion preferences, layout, navigation and scoring."""

import argparse
from base64 import b64decode
from pathlib import Path

from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"


def validate_page(page):
    page.evaluate("document.fonts.ready")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("Array.from(document.images).every(img=>img.naturalWidth>0)")
    assert page.locator("#contact .linkset a").count() == 3
    for link in page.locator("a[href^='#']").all():
        assert page.locator(link.get_attribute("href")).count() == 1


def motion(page):
    canvas = page.locator("canvas")
    button = page.locator("#animate")
    assert button.get_attribute("aria-label") == "Play rotation"
    before = canvas.screenshot()
    canvas.press("ArrowRight")
    after = canvas.screenshot()
    assert before != after
    box = canvas.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 50, y - 20, steps=3)
    page.mouse.up()
    assert canvas.screenshot() != after
    button.click()
    assert button.get_attribute("aria-label") == "Pause rotation"
    # The playback control overlays the canvas and transitions on hover.
    # Compare the artwork itself, independently of the button's appearance.
    stationary = """async c => {
        const image = c.toDataURL();
        for(let i=0; i<12; i++) await new Promise(resolve=>requestAnimationFrame(resolve));
        return c.toDataURL()===image;
    }"""
    assert not canvas.evaluate(stationary)
    button.click()
    assert canvas.evaluate(stationary)
    assert button.get_attribute("aria-label") == "Play rotation"


def check(browser, url, width):
    page = browser.new_page(
        viewport={"width": width, "height": 815}, reduced_motion="reduce"
    )
    page.set_default_timeout(13000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on(
        "response", lambda resp: errors.append(resp.url) if resp.status >= 400 else None
    )
    at = page.locator
    page.goto(url, timeout=45000)
    validate_page(page)
    assert at(".project").count() == 6
    assert at(".project .cover img").count() == 6
    assert at(".papers a[href$='.pdf']").count() == 4
    assert at(".shelf a[href*='/collections/']").count() == 3
    assert at("#dots i").count() == 900
    assert at("#total").inner_text() == "292"
    if width in (1380, 390):
        motion(page)
    at("#theme").click()
    assert at("html").get_attribute("data-theme") == "dark"
    at("#theme").click()
    assert at("html").get_attribute("data-theme") == "light"
    at(".primary").click()
    assert page.url.endswith("#work")
    at("[data-view=list]").click()
    assert at(".studies.compact").count() == 1
    assert at(".project h3 a:visible").count() == 6
    validate_page(page)
    at("[data-view=grid]").click()
    assert at(".project .cover:visible").count() == 6

    at("#all").click()
    assert at("#total").inner_text() == "601"
    at(".read").click()
    at("#question").wait_for()
    validate_page(page)
    assert at("#question").input_value() == "q325"
    assert "+172" in at("#pairs").inner_text()
    at("#limit").press("End")
    assert at("#total").inner_text() == "601"
    assert at("#hiddenCount").inner_text() == "0"
    at("#reset").click()
    assert at("#limit").input_value() == "10"
    at("#question").select_option("q900")
    at("#next").click()
    assert page.url.endswith("#q001")
    page.reload(timeout=45000)
    assert at("#question").input_value() == "q001"
    at("#prev").click()
    assert at("#question").input_value() == "q900"
    assert not errors, errors
    page.close()
    print("Passed", width)


def static_page(browser, url):
    page = browser.new_page(
        java_script_enabled=False, viewport={"width": 390, "height": 815}
    )
    page.goto(url, timeout=45000)
    assert page.locator(".still").is_visible()
    assert page.locator(".still").evaluate("img=>img.naturalWidth > 0")
    assert page.locator("#animate").is_hidden()
    assert page.locator(".project h3 a:visible").count() == 6
    page.locator(".read").click()
    assert page.locator("#pairs").is_visible()
    assert page.locator(".browse").is_hidden()
    page.close()
    print("Passed without JavaScript")


def capture(browser):
    """Render the local static fallback and both social cards from the source pages."""
    page = browser.new_page(
        viewport={"width": 1200, "height": 630}, reduced_motion="reduce"
    )
    assets = DOCS / "assets"
    page.goto((DOCS / "index.html").as_uri())
    page.evaluate("document.fonts.ready")
    data = page.locator("canvas").evaluate("""canvas=>{
        const thumb=document.createElement("canvas");
        thumb.width=568;
        thumb.height=510;
        thumb.getContext("2d").drawImage(canvas,0,0,568,510);
        return thumb.toDataURL('image/webp',0.91).split(',')[1];
    }""")
    (assets / "knot.webp").write_bytes(b64decode(data))
    page.screenshot(path=assets / "preview.png")
    page.goto((DOCS / "marks.html").as_uri())
    page.evaluate("document.fonts.ready")
    page.locator(".note .hero").evaluate("section=>section.scrollIntoView()")
    page.screenshot(path=assets / "study.png")
    page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=(DOCS / "index.html").as_uri())
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        if args.capture:
            capture(browser)
        for width in [1380, 1024, 860, 720, 390, 320]:
            check(browser, args.url, width)
        static_page(browser, args.url)
        browser.close()
