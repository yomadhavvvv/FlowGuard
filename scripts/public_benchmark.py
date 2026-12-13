"""Independent latency-only baseline on three RCAEval cases. Requires duckdb and httpx."""

import hashlib
import json
from pathlib import Path
import duckdb
import httpx
import numpy as np

REVISION = "8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
BASE = f"https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/{REVISION}"
ROOT = Path("runtime/rcaeval")


def main():
    result = []
    for repeat in (1, 2, 3):
        case = f"re2ob_checkoutservice_delay_{repeat}"
        folder = ROOT / case
        folder.mkdir(parents=True, exist_ok=True)
        hashes = {}
        for name in ("metrics.parquet", "inject_time.txt"):
            path = folder / name
            if not path.exists():
                res = httpx.get(
                    f"{BASE}/{case}/{name}", follow_redirects=True, timeout=40
                )
                res.raise_for_status()
                path.write_bytes(res.content)
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        injection = float((folder / "inject_time.txt").read_text())
        relation = duckdb.read_parquet(str(folder / "metrics.parquet"))
        data = relation.fetchnumpy()
        times = np.array(data["time"])
        before = (times < injection) & (times >= injection - 300)
        after = (times >= injection) & (times < injection + 300)
        if not before.any() or not after.any():
            raise ValueError("Missing pre/post interval")
        scores = {}
        for name in sorted(data):
            if not name.endswith("_latency-90"):
                continue
            x = np.ma.filled(data[name], np.nan)
            ref = np.nanmedian(x[before])
            observed = np.nanmedian(x[after])
            if np.isfinite(observed) and np.isfinite(ref) and ref > 0:
                scores[name.split("_")[0]] = float(observed / ref)
        ranked = sorted(scores, key=scores.get, reverse=True)
        result.append(
            dict(
                case=case,
                rows=len(times),
                columns=len(relation.columns),
                samples_before=int(before.sum()),
                samples_after=int(after.sum()),
                root_rank=ranked.index("checkoutservice") + 1,
                ratios={n: scores[n] for n in ranked},
                sha256=hashes,
            )
        )
    out = {
        "source": BASE,
        "license": "MIT (dataset card)",
        "method": "Post/pre five-minute median ratio of per-service p90 latency",
        "cases": result,
        "top1": float(np.mean([r["root_rank"] == 1 for r in result])),
        "top3": float(np.mean([r["root_rank"] <= 3 for r in result])),
    }
    Path("artifacts/rcaeval.json").write_text(json.dumps(out, indent=2) + "\n")
    print([(r["case"], r["root_rank"]) for r in result])


if __name__ == "__main__":
    main()
