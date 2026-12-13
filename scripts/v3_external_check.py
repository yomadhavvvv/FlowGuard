"""Check the recorded HTTP-status feature contract in two additional public cases."""

import hashlib
import json
from pathlib import Path
import duckdb
import httpx
from scripts.public_benchmark import BASE


def main():
    items = []
    folder = Path("runtime/rcaeval")
    folder.mkdir(parents=True, exist_ok=True)
    for case in ("re2tt_ts-auth-service_cpu_1", "re3tt_ts-auth-service_f1_1"):
        path = folder / (case + ".parquet")
        if not path.exists():
            response = httpx.get(
                f"{BASE}/{case}/traces.parquet", follow_redirects=True, timeout=90
            )
            response.raise_for_status()
            path.write_bytes(response.content)
        counts = (
            duckdb.connect()
            .execute(
                "select statusCode,count(*) from read_parquet(?) group by all",
                [str(path)],
            )
            .fetchall()
        )
        items.append(
            dict(
                case=case,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                status_counts=counts,
            )
        )
    Path("artifacts/v3_external.json").write_text(
        json.dumps(dict(source=BASE, cases=items), indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
