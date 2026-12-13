"""Export only the unauthenticated fixed checkout benchmark, through a local API."""

import argparse
import base64
import json
from pathlib import Path
import re
from urllib.request import ProxyHandler, build_opener

REPLAY = "0a000000-0000-4000-8000-000000000001"


def export(port, output):
    dist = Path("web/dist")
    opener = build_opener(ProxyHandler({}))

    def get(path):
        with opener.open(f"http://127.0.0.1:{port}/api/v1" + path, timeout=15) as r:
            return r.read().decode()

    base = "/applications/" + REPLAY
    overview = json.loads(get(base + "/overview?seconds=604800"))
    assert (
        overview["application"]["id"] == REPLAY
        and overview["application"]["mode"] == "replay"
    )
    snapshot = dict(
        overview=overview,
        models=json.loads(get("/models")),
        incidents={},
        reports={},
        telemetry={},
    )
    for r in overview["incidents"]:
        path = base + "/incidents/" + str(int(r["id"]))
        detail = json.loads(get(path))
        assert detail["app"] == REPLAY and not detail["notes"]
        snapshot["incidents"][r["id"]] = detail
        snapshot["reports"][r["id"]] = get(path + "/report")
    for kind in ("metrics", "traces", "logs"):
        rows = []
        for offset in range(0, 10001, 250):
            part = json.loads(
                get(f"{base}/telemetry/{kind}?limit_rows=250&offset={offset}")
            )
            rows.extend(part)
            if len(part) < 250:
                break
        snapshot["telemetry"][kind] = rows

    def uri(path, mime):
        return (
            "data:" + mime + ";base64," + base64.b64encode(path.read_bytes()).decode()
        )

    logo = uri(dist / "signal.svg", "image/svg+xml")
    html = (dist / "index.html").read_text()
    css = re.search(r'<link rel="stylesheet"[^>]*href="/(assets/[^"]+)"[^>]*>', html)
    js = re.search(
        r'<script type="module"[^>]*src="/(assets/[^"]+)"[^>]*></script>', html
    )
    html = html.replace(css[0], "<style>" + (dist / css[1]).read_text() + "</style>")
    source = (
        (dist / js[1])
        .read_text()
        .replace("/signal.svg", logo)
        .replace("</script", "<\\/script")
    )
    payload = json.dumps(snapshot, separators=(",", ":")).replace("<", "\\u003c")
    html = html.replace(
        js[0],
        '<script id="recorded-checkout" type="application/json">'
        + payload
        + '</script>\n<script type="module">'
        + source
        + "</script>",
    ).replace("/signal.svg", logo)
    landing = (
        (dist / "welcome.html")
        .read_text()
        .replace("/signal.svg", logo)
        .replace(
            "/checkout-preview.png", uri(dist / "checkout-preview.png", "image/png")
        )
        .replace('href="/#Overview"', 'href="replay.html#Overview"')
        .replace("Launch interactive demo", "Explore recorded checkout")
        .replace(
            'href="/docs">API reference',
            'href="replay.html#Model%20evaluation">Model evaluation',
        )
    )
    output.mkdir(parents=True, exist_ok=True)
    if set(p.name for p in output.iterdir()) - {"index.html", "replay.html"}:
        raise ValueError("Choose a dedicated export directory")
    (output / "index.html").write_text(landing)
    (output / "replay.html").write_text(html)
    print(
        {k: len(v) for k, v in snapshot["telemetry"].items()},
        len(snapshot["incidents"]),
        "incidents",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=3000)
    parser.add_argument("--output", type=Path, default=Path("runtime/public-site"))
    args = parser.parse_args()
    export(args.port, args.output)
