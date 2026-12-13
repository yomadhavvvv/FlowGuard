"""One leased analyzer; transactions atomically claim and persist connected windows."""

import logging
import time
from demo.checkout import Checkout
from .db import db, migrate
from .pipeline import analyze, record_demo

log = logging.getLogger("flowguard.worker")


def connected(c):
    # A 10-second event-time bucket closes after a five-second grace period.
    row = c.execute(
        """SELECT app,floor(ts/10)*10 AS lo FROM telemetry
        WHERE kind='traces' AND NOT processed AND ts < floor((%s-5)/10)*10
        ORDER BY ts LIMIT 1""",
        (time.time(),),
    ).fetchone()
    if not row:
        return
    records = c.execute(
        """SELECT eid,body FROM telemetry WHERE app=%s AND kind='traces'
        AND NOT processed AND ts >= %s AND ts < %s ORDER BY ts LIMIT 2048 FOR UPDATE""",
        (row["app"], row["lo"], row["lo"] + 10),
    ).fetchall()
    watermark = c.execute(
        "SELECT last_bucket FROM watermarks WHERE app=%s", (row["app"],)
    ).fetchone()
    if not watermark or row["lo"] > watermark["last_bucket"]:
        analyze(c, row["app"], [r["body"] for r in records])
        c.execute(
            """INSERT INTO watermarks VALUES(%s,%s) ON CONFLICT(app) DO UPDATE SET last_bucket=excluded.last_bucket""",
            (row["app"], row["lo"]),
        )
    c.execute(
        "UPDATE telemetry SET processed=true WHERE app=%s AND kind='traces' AND eid=ANY(%s)",
        (row["app"], [r["eid"] for r in records]),
    )


def main():
    logging.basicConfig(level=logging.INFO)
    migrate()
    with db() as lease, Checkout() as checkout:
        if not lease.execute(
            "SELECT pg_try_advisory_lock(3487103) AS acquired"
        ).fetchone()["acquired"]:
            raise RuntimeError("An analyzer already holds the lease")
        lease.commit()
        last_cleanup = 0
        while True:
            # Losing the session also loses the advisory lock. Exit for supervisor restart.
            lease.execute("SELECT 1")
            lease.commit()
            try:
                now = time.time()
                with db() as c:
                    c.execute(
                        "UPDATE runs SET state='expired' WHERE state='running' AND expires<=%s",
                        (now,),
                    )
                    # Continue measuring recovery for a brief period after each run.
                    run = c.execute(
                        """SELECT * FROM runs WHERE state='running' OR
                        (state IN ('expired','stopped') AND expires>%s) ORDER BY (state='running') DESC,started DESC LIMIT 1""",
                        (now - 12,),
                    ).fetchone()
                    connected(c)
                    if now - last_cleanup > 60:
                        c.execute("DELETE FROM sessions WHERE expires<now()")
                        c.execute(
                            "DELETE FROM users WHERE guest AND created<now()-interval '2 hours'"
                        )
                        for table, col in [
                            ("telemetry", "ts"),
                            ("windows", "ts"),
                            ("incidents", "last_seen"),
                            ("runs", "expires"),
                        ]:
                            c.execute(
                                f"DELETE FROM {table} WHERE app IN (SELECT id FROM applications WHERE mode<>'replay') AND {col}<%s",
                                (now - 7 * 86400,),
                            )
                        last_cleanup = now
                checkout.fault = None
                if run:
                    if run["state"] == "running" and run["expires"] > time.time():
                        checkout.set_fault(
                            run["scenario"],
                            run["target"],
                            run["intensity"],
                            max(0.001, min(120, run["expires"] - time.time())),
                        )
                    spans = checkout.window()
                    with db() as c:
                        state = c.execute(
                            "SELECT state FROM runs WHERE id=%s FOR SHARE", (run["id"],)
                        ).fetchone()
                        if state and state["state"] != "reset":
                            record_demo(c, run["app"], spans)
            except Exception:
                log.exception("Analysis cycle failed")
            time.sleep(1)


if __name__ == "__main__":
    main()
