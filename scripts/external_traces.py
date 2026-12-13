"""Case-level external trace localization without assuming HTTP status semantics."""

import hashlib
import json
from pathlib import Path
import duckdb
import httpx
from scripts.public_benchmark import BASE

SQL = """
WITH spans AS (
 SELECT traceID,spanID,parentSpanID,serviceName,startTime AS t,duration AS d,
 CASE WHEN startTime < $onset THEN 'before' ELSE 'after' END AS phase
 FROM read_parquet($path)
 WHERE startTime BETWEEN $onset-120000000 AND $onset+120000000 AND duration>0
), intervals AS (
 SELECT p.traceID,p.spanID,greatest(p.t,c.t) a,least(p.t+p.d,c.t+c.d) b
 FROM spans p JOIN spans c ON c.traceID=p.traceID AND c.parentSpanID=p.spanID
 WHERE c.t<p.t+p.d AND c.t+c.d>p.t
), ordered AS (
 SELECT *,max(b) OVER(PARTITION BY traceID,spanID ORDER BY a,b ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) prev FROM intervals
), occupied AS (
 SELECT traceID,spanID,sum(greatest(0,b-greatest(a,coalesce(prev,a)))) covered FROM ordered GROUP BY ALL
)
SELECT serviceName,phase,count(*),quantile_cont(d,.95),quantile_cont(greatest(0,d-coalesce(covered,0)),.95)
FROM spans LEFT JOIN occupied USING(traceID,spanID) GROUP BY ALL HAVING count(*)>=4
"""


def main():
    results = []
    folder = Path("runtime/rcaeval")
    folder.mkdir(parents=True, exist_ok=True)
    with (
        httpx.Client(follow_redirects=True, timeout=120) as client,
        duckdb.connect() as db,
    ):
        db.execute("SET threads=2")
        for root in ("checkoutservice", "currencyservice", "emailservice"):
            for repeat in (1, 2, 3):
                case = f"re2ob_{root}_delay_{repeat}"
                path = folder / "traces.parquet"
                res = client.get(f"{BASE}/{case}/traces.parquet")
                res.raise_for_status()
                path.write_bytes(res.content)
                inj = client.get(f"{BASE}/{case}/inject_time.txt")
                inj.raise_for_status()
                onset = int(inj.text.strip()) * 1000000
                rows = db.execute(SQL, dict(onset=onset, path=str(path))).fetchall()
                stats = {}
                for name, phase, n, total, own in rows:
                    stats.setdefault(name, {})[phase] = (n, total, own)
                ranks = {}
                for i, label in [(1, "total_p95"), (2, "exclusive_p95")]:
                    ratios = {
                        name: s["after"][i] / s["before"][i]
                        for name, s in stats.items()
                        if len(s) == 2 and s["before"][i] > 0
                    }
                    names = sorted(ratios, key=lambda n: (-ratios[n], n))
                    ranks[label] = names.index(root) + 1 if root in names else None
                statuses = db.execute(
                    "SELECT statusCode,count(*) FROM read_parquet(?) GROUP BY ALL",
                    [str(path)],
                ).fetchall()
                results.append(
                    dict(
                        case=case,
                        root=root,
                        ranks=ranks,
                        stats=stats,
                        statuses=statuses,
                        sha256=hashlib.sha256(res.content).hexdigest(),
                    )
                )
    out = {"source": BASE, "cases": results, "summary": {}}
    for label in ("total_p95", "exclusive_p95"):
        ranks = [c["ranks"][label] for c in results]
        n = len(ranks)
        out["summary"][label] = dict(
            top1=sum(r == 1 for r in ranks) / n,
            top3=sum(bool(r and r <= 3) for r in ranks) / n,
            mrr=sum(1 / r for r in ranks if r) / n,
            coverage=sum(r is not None for r in ranks) / n,
        )
    Path("artifacts/external_traces.json").write_text(json.dumps(out, indent=2) + "\n")
    print(out["summary"])


if __name__ == "__main__":
    main()
