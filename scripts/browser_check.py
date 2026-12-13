import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE = os.getenv("FLOWGUARD_URL", "http://127.0.0.1:3000")
OUT = Path("docs/screenshots")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.getenv("CHROME_BIN") or None, args=["--no-sandbox"]
        )
        page = browser.new_page(
            viewport={"width": 1440, "height": 980}, reduced_motion="reduce"
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE + "/welcome.html", wait_until="networkidle")
        expect(page.get_by_role("heading", level=1)).to_be_visible()
        page.screenshot(path=str(OUT / "landing.png"), full_page=True)
        page.get_by_role("link", name="Launch interactive demo").click()
        expect(page.get_by_role("heading", name="System overview")).to_be_visible()
        expect(page.locator(".rowlink").first).to_be_visible()
        for width in (1440, 768, 390):
            page.set_viewport_size(
                {"width": width, "height": 980 if width == 1440 else 844}
            )
            assert page.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            )
            page.screenshot(path=str(OUT / f"overview-{width}.png"), full_page=True)
            if width < 790:
                page.get_by_role("button", name="Navigation", exact=True).click()
                expect(
                    page.get_by_role("button", name="Metrics", exact=True)
                ).to_be_visible()
                page.get_by_role("button", name="Overview", exact=True).click()
        page.set_viewport_size({"width": 1440, "height": 980})
        page.locator(".rowlink").first.click()
        expect(page.get_by_role("heading", name="Candidate evidence")).to_be_visible()
        page.screenshot(path=str(OUT / "investigation.png"), full_page=True)
        page.get_by_role("button", name="View trace").first.click()
        expect(page.locator(".waterfall").first).to_be_visible()
        for title, heading in [
            ("Settings", "Account"),
            ("Traces", "Recent spans"),
            ("Incidents", "Incidents"),
            ("Metrics", "Metric samples"),
            ("Logs", "Log stream"),
            ("Service topology", "Caller → callee"),
            ("Model evaluation", "Detector comparison"),
        ]:
            page.get_by_role("button", name=title, exact=True).click()
            expect(
                page.get_by_role("heading", name=heading, exact=True)
            ).to_be_visible()
        page.screenshot(path=str(OUT / "model-evaluation.png"), full_page=True)
        page.get_by_role("button", name="Failure lab", exact=True).click()
        page.get_by_role("combobox", name="Duration", exact=True).select_option("5")
        page.get_by_role("button", name="Start scenario").click()
        expect(page.locator(".run").first).to_be_visible(timeout=20000)
        expect(page.locator(".rowlink").first).to_be_visible(timeout=25000)
        expect(page.locator(".run .badge").first).to_have_text("expired", timeout=20000)
        expect(page.locator("tbody .badge.resolved").first).to_be_visible(timeout=25000)
        page.screenshot(path=str(OUT / "laboratory.png"), full_page=True)
        page.locator(".rowlink").first.click()
        expect(page.get_by_role("heading", name="Candidate evidence")).to_be_visible()
        expect(page.get_by_text("checkout-v3", exact=True)).to_be_visible()
        page.screenshot(path=str(OUT / "v3-live-investigation.png"), full_page=True)
        with page.expect_download() as d:
            page.get_by_role("link", name="Export report").click()
        assert d.value.suggested_filename.endswith(".md")
        assert not errors, errors
        browser.close()
        print(
            "Passed three widths, navigation, replay, trace waterfall, live fault, incident, expiry, recovery and export."
        )


if __name__ == "__main__":
    main()
