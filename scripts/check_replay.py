"""Verify the exported portfolio locally, with HTTP access limited to its two static documents."""

import os
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright, expect


def main():
    with (
        ThreadingHTTPServer(
            ("127.0.0.1", 0),
            partial(SimpleHTTPRequestHandler, directory="runtime/public-site"),
        ) as server,
        sync_playwright() as p,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        b = p.chromium.launch(
            executable_path=os.getenv("CHROME_BIN") or None, args=["--no-sandbox"]
        )
        tab = b.new_page()
        requests = []
        tab.on(
            "request",
            lambda r: (
                requests.append(r.url)
                if r.url.startswith(("http://", "https://"))
                else None
            ),
        )
        tab.goto(base + "/index.html")
        tab.get_by_role("link", name="Explore recorded checkout").click()
        expect(tab.get_by_role("heading", name="System overview")).to_be_visible()
        tab.get_by_role("button", name="Investigate recorded incidents").click()
        tab.locator(".rowlink").first.click()
        expect(tab.get_by_role("heading", name="Candidate evidence")).to_be_visible()
        with tab.expect_download() as result:
            tab.get_by_role("link", name="Export report").click()
        assert "Ranked evidence" in Path(result.value.path()).read_text()
        tab.get_by_role("button", name="View trace").first.click()
        expect(tab.locator(".waterfall").first).to_be_visible()
        tab.get_by_role("button", name="Logs", exact=True).click()
        tab.get_by_role("textbox", name="Search telemetry").fill("no-such-log")
        tab.get_by_role("button", name="Find").click()
        expect(tab.get_by_text("No matching telemetry")).to_be_visible()
        tab.get_by_role("button", name="Model evaluation", exact=True).click()
        expect(
            tab.get_by_role("heading", name="Independent checkout challenge")
        ).to_be_visible()
        assert {url.split("#")[0] for url in requests} == {
            base + "/index.html",
            base + "/replay.html",
        }, requests
        assert tab.get_by_role("button", name="Failure lab", exact=True).count() == 0
        b.close()
        print("Static replay passed using only the two exported HTML documents.")


if __name__ == "__main__":
    main()
