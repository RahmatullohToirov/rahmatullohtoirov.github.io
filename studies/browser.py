"""Check all three pages, including motion preferences, layout, navigation and scoring."""

import argparse
import csv
from base64 import b64decode
from pathlib import Path

from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"


def follow(link, destination):
    """Wait for the new document and its styles, including on fragment navigation."""
    link.click()
    link.page.wait_for_url("**/" + destination, wait_until="load", timeout=45000)


def validate_page(page):
    page.wait_for_load_state("load", timeout=45000)
    page.evaluate("document.fonts.ready")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("Array.from(document.images).every(img=>img.naturalWidth>0)")
    assert page.locator("footer .linkset a").count() == 3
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


def check_thresholds(page):
    with (DOCS / "assets/thresholds.csv").open() as handle:
        panel = list(csv.DictReader(handle))
    assert len(panel) == 32
    at = page.locator
    current = None
    for row in panel:
        group = tuple(row[field] for field in ("agent", "control", "plan"))
        if group != current:
            for field, value in zip(("agent", "control", "plan"), group):
                at(f"select[name={field}]").select_option(value)
            current = group
        minimum = row["minimum"]
        at(f'.choices input[value="{minimum}"] + span').click()
        assert at("#before").inner_text() == row["standard"]
        assert at("#after").inner_text() == row["workflow"]
        assert at("#explorer").evaluate("a=>a.hash") == "#" + "/".join(group)
        cells = at(".threshold-table [aria-current=true] td").all_inner_texts()
        assert cells[:4] == [row[k] for k in ("standard", "workflow", "gained", "lost")]
        assert int(cells[-1]) == int(row["gained"]) - int(row["lost"])
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_findings(page, width):
    at = page.locator
    links = at(".project-meta a").evaluate_all("links=>links.map(a=>a.hash)")
    assert len(set(links)) == len(links) == 6
    assert (
        at(".brief-links a[download]").get_attribute("href")
        == "rahmatulloh-toirov-research.pdf"
    )
    follow(at(".project-meta a").nth(2), "findings.html#agents")
    at("#agents").wait_for()
    validate_page(page)
    assert at(".finding").count() == 6
    for link in links:
        assert at(f"{link} .evidence a:not(.adjust)").count() == 3
    # A missing multiplication by 100 makes all bars effectively invisible.
    # Compare rendered widths to the displayed counts at each viewport.
    maxima = (
        [96] * 4 + [288] * 3 + [456, 456, 114, 114] + [297] * 3 + [96] * 3 + [247] * 3
    )
    marks = at(".metric-row").evaluate_all("""rows=>rows.map(r=>[
        parseInt(r.querySelector('b').textContent),
        r.querySelector('.track').getBoundingClientRect().width,
        r.querySelector('i').getBoundingClientRect().width
    ])""")
    for (value, track, fill), maximum in zip(marks, maxima, strict=True):
        assert track > 0 and abs(fill - track * value / maximum) < 0.1, (
            value,
            track,
            fill,
        )
    at("#agents summary").click()
    assert at("#agents details p").is_visible()
    at("#agents .adjust").click()
    assert at(".choices label").evaluate_all(
        "labels=>new Set(labels.map(l=>l.getBoundingClientRect().y)).size===1"
    )
    assert page.url.endswith("#thresholds")
    assert at("#before").inner_text() == at("#after").inner_text() == "78"
    at('input[value="3"]').press("ArrowRight")
    assert at("#after").inner_text() == "58"
    if width in (1380, 320):
        check_thresholds(page)
    if width == 1380:
        with page.expect_download() as download:
            at(".tools a[download]").click()
        assert (
            download.value.path().read_bytes()
            == (DOCS / "rahmatulloh-toirov-research.pdf").read_bytes()
        )
    follow(at("footer .prev"), "index.html#work")
    at(".project").first.wait_for()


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

    check_findings(page, width)
    at("#all").click()
    assert at("#total").inner_text() == "601"
    follow(at(".read"), "marks.html*")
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
        java_script_enabled=False,
        reduced_motion="reduce",
        viewport={"width": 390, "height": 815},
    )
    page.goto(url, timeout=45000)
    assert page.locator(".still").is_visible()
    assert page.locator(".still").evaluate("img=>img.naturalWidth > 0")
    assert page.locator("#animate").is_hidden()
    assert page.locator(".project h3 a:visible").count() == 6
    follow(page.locator(".brief-links a").first, "findings.html")
    assert page.locator(".filters").is_hidden()
    assert page.locator(".threshold-table tbody tr").count() == 4
    follow(page.locator(".prev"), "index.html#work")
    follow(page.locator(".read"), "marks.html")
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
