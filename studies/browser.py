"""Check navigation, score cutoffs, individual rankings and saved links."""

import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser()
p.add_argument(
    "--url",
    default=(Path(__file__).resolve().parents[1] / "docs" / "index.html").as_uri(),
)
p.add_argument("--capture", action="store_true")
args = p.parse_args()
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in [1380, 1024, 860, 720, 390, 320]:
        tab = browser.new_page(viewport={"width": width, "height": 815})
        tab.set_default_timeout(13000)
        errors = []
        tab.on("pageerror", lambda exc: errors.append(str(exc)))
        tab.on(
            "response",
            lambda resp: errors.append(resp.url) if resp.status >= 400 else None,
        )
        at = tab.locator
        tab.goto(args.url, timeout=45000)
        tab.evaluate("document.fonts.ready")
        assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert at("#dots i").count() == 900
        assert at(".project").count() == 6
        assert at("#total").inner_text() == "292"
        if args.capture and width == 1380:
            tab.screenshot(path="docs/assets/preview.png")
        at("#all").click()
        assert at("#total").inner_text() == "601"
        at(".read").click()
        at("#question").wait_for()
        assert at("#question").input_value() == "q325"
        assert "+172" in at("#pairs").inner_text()
        at("#limit").press("End")
        assert at("#total").inner_text() == "601"
        assert at("#hiddenCount").inner_text() == "0"
        at("#reset").click()
        assert at("#limit").input_value() == "10"
        at("#question").select_option("q900")
        at("#next").click()
        assert tab.url.endswith("#q001")
        tab.reload(timeout=45000)
        assert at("#question").input_value() == "q001"
        at("#prev").click()
        assert at("#question").input_value() == "q900"
        assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        print("Passed", width)
        tab.close()
    browser.close()
