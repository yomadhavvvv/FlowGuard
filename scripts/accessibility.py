"""Inspect a running console using the project's pinned axe-core development dependency."""

import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.getenv("CHROME_BIN") or None, args=["--no-sandbox"]
        )
        results = []
        for width in (1440, 390):
            tab = b.new_page(viewport={"width": width, "height": 900})
            tab.goto(
                os.getenv("FLOWGUARD_URL", "http://127.0.0.1:3000"),
                wait_until="networkidle",
            )
            tab.add_script_tag(path="web/node_modules/axe-core/axe.min.js")
            result = tab.evaluate(
                """async () => {const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}});return {passed:r.passes.length,issues:r.violations.map(v=>({id:v.id,impact:v.impact,elements:v.nodes.map(n=>n.target)}))}}"""
            )
            results.append(dict(width=width, **result))
            tab.close()
        b.close()
    Path("artifacts/accessibility.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )
    print(json.dumps(results))


if __name__ == "__main__":
    main()
