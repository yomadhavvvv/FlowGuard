import { publicReplay, recordedReport } from "./replay";
import React, { useEffect, useState } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Braces,
  Check,
  Clock3,
  Download,
  FlaskConical,
  GitBranch,
  KeyRound,
  Play,
  RotateCcw,
  ScanLine,
  Search,
  ShieldCheck,
  Square,
  Timer,
  TriangleAlert,
  Zap,
} from "lucide-react";
import {
  AppInfo,
  Badge,
  Empty,
  IncidentList,
  Row,
  api,
  clock,
  fmt,
  nice,
  useData,
} from "./common";

type Go = (p: string) => void;
export function Explore({
  aid,
  kind,
  trace,
  go,
  rev,
}: {
  aid: string;
  kind: string;
  trace: string;
  go: Go;
  rev: number;
}) {
  const [q, query] = useState(""),
    [search, setSearch] = useState(""),
    [offset, setOffset] = useState(0);
  const path =
    "/applications/" +
    aid +
    "/telemetry/" +
    kind +
    "?q=" +
    encodeURIComponent(search) +
    "&trace_id=" +
    trace +
    "&offset=" +
    offset +
    "&limit_rows=50";
  const { data, error } = useData<Row[]>(path, rev);
  const start = data?.length ? Math.min(...data.map((r) => r.ts)) : 0,
    end = data?.length
      ? Math.max(...data.map((r) => r.ts + (r.duration_ms || 0) / 1000))
      : 0;
  const list = trace ? data?.slice().sort((a, b) => a.ts - b.ts) : data;
  return (
    <section className="panel">
      <div className="panelhead">
        <div>
          <span className="kicker">{trace ? "Waterfall" : "Explorer"}</span>
          <h2>
            {trace
              ? "Request spans"
              : kind === "logs"
                ? "Log stream"
                : kind === "metrics"
                  ? "Metric samples"
                  : "Recent spans"}
          </h2>
        </div>
        {!trace && (
          <form
            className="search"
            onSubmit={(e) => {
              e.preventDefault();
              setSearch(q);
              setOffset(0);
            }}
          >
            <Search size={15} />
            <input
              placeholder="Search telemetry"
              aria-label="Search telemetry"
              value={q}
              onChange={(e) => query(e.target.value)}
            />
            <button>Find</button>
          </form>
        )}
      </div>
      {trace && <p className="inset mono break">{trace}</p>}
      {error ? (
        <Empty text={error} />
      ) : !list ? (
        <Empty text="Loading signals…" />
      ) : !list.length ? (
        <Empty text="No matching telemetry" />
      ) : (
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                <th>Time · UTC</th>
                <th>Service</th>
                {kind === "metrics" ? (
                  <>
                    <th>Metric</th>
                    <th>Value</th>
                  </>
                ) : kind === "logs" ? (
                  <>
                    <th>Level</th>
                    <th>Message</th>
                    <th>Trace</th>
                  </>
                ) : (
                  <>
                    <th>Status</th>
                    <th>Duration</th>
                    <th>{trace ? "Relative start" : "Trace"}</th>
                  </>
                )}
              </tr>
            </thead>
            <tbody>
              {list.map((r) => (
                <tr key={r.eid || r.span_id}>
                  <td className="mono">{clock(r.ts)}</td>
                  <td>
                    <span className="svc">{r.service}</span>
                  </td>
                  {kind === "metrics" ? (
                    <>
                      <td>{r.name}</td>
                      <td>
                        {fmt(r.value)} {r.unit}
                      </td>
                    </>
                  ) : kind === "logs" ? (
                    <>
                      <td>
                        <Badge value={r.level} />
                      </td>
                      <td>{r.message}</td>
                      <td>
                        {r.trace_id && (
                          <button
                            className="link"
                            onClick={() => go("Trace/" + r.trace_id)}
                          >
                            Open <ArrowUpRight size={12} />
                          </button>
                        )}
                      </td>
                    </>
                  ) : (
                    <>
                      <td>
                        <span className={r.status >= 400 ? "warn" : "good"}>
                          {r.status}
                        </span>
                      </td>
                      <td>{fmt(r.duration_ms)} ms</td>
                      <td>
                        {trace ? (
                          <div className="waterfall">
                            <i
                              style={{
                                left:
                                  ((r.ts - start) / (end - start || 1)) * 100 +
                                  "%",
                                width:
                                  Math.min(
                                    100,
                                    (r.duration_ms /
                                      1000 /
                                      (end - start || 1)) *
                                      100,
                                  ) + "%",
                              }}
                            />
                          </div>
                        ) : (
                          <button
                            className="link mono"
                            onClick={() => go("Trace/" + r.trace_id)}
                          >
                            {r.trace_id.slice(0, 8)} <ArrowUpRight size={12} />
                          </button>
                        )}
                      </td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!trace && (
        <div className="pager">
          <button
            disabled={!offset}
            onClick={() => setOffset(Math.max(0, offset - 50))}
          >
            Previous
          </button>
          <span>Page {1 + offset / 50}</span>
          <button
            disabled={data?.length !== 50}
            onClick={() => setOffset(offset + 50)}
          >
            Next
          </button>
        </div>
      )}
    </section>
  );
}
export function Investigation({
  aid,
  id,
  rev,
  refresh,
  go,
  readonly,
}: {
  aid: string;
  id: string;
  rev: number;
  refresh: () => void;
  go: Go;
  readonly: boolean;
}) {
  const path = "/applications/" + aid + "/incidents/" + id;
  const { data: r, error } = useData<Row>(path, rev),
    [message, setMessage] = useState("");
  if (!r) return <Empty text={error || "Loading incident…"} />;
  const top = r.candidates[0];
  async function mark(state: string) {
    try {
      await api(path, "PATCH", { state });
      refresh();
    } catch (e) {
      setMessage((e as Error).message);
    }
  }
  return (
    <>
      <div className="toolbar">
        <h2>
          FG-{String(id).padStart(4, "0")} · {nice(r.category)}
        </h2>
        <Badge value={r.state} />
        <span className="svc">{r.severity} severity</span>
        <a
          className="secondary"
          download={"FG-" + id + ".md"}
          href={
            publicReplay ? recordedReport(id) : "/api/v1" + path + "/report"
          }
        >
          <Download size={15} />
          Export report
        </a>
      </div>
      <div className="callout">
        <ScanLine size={22} />
        <div>
          <h3>{r.root} leads the evidence ranking</h3>
          <p>{top.recommendation}</p>
        </div>
      </div>
      <section className="panel">
        <div className="panelhead">
          <div>
            <span className="kicker">Root cause analysis</span>
            <h2>Candidate evidence</h2>
          </div>
        </div>
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                <th>Rank · service</th>
                <th>Evidence score</th>
                <th>Exclusive p95</th>
                <th>Error rate</th>
                <th>Supporting trace</th>
              </tr>
            </thead>
            <tbody>
              {r.candidates.map((c: Row, i: number) => (
                <tr key={c.service}>
                  <td>
                    {i + 1} · {c.service}
                  </td>
                  <td>{c.score.toFixed(3)}</td>
                  <td>{fmt(c.evidence.exclusive_p95_ms)} ms</td>
                  <td>{fmt(c.evidence.error_fraction * 100)}%</td>
                  <td>
                    <button
                      className="link"
                      onClick={() => go("Trace/" + c.trace_id)}
                    >
                      View trace <ArrowUpRight size={13} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="inset muted">
          {top.model_version === "checkout-v3"
            ? "Scores combine direct errors, exclusive latency relative to peers, and workload-adjusted exclusive latency."
            : "Scores combine local errors, exclusive latency and anomaly severity."}
          Missing child spans can inflate local latency.
        </p>
      </section>
      <section className="panel">
        <div className="panelhead">
          <div>
            <span className="kicker">{top.model_version}</span>
            <h2>
              {top.category === "unknown"
                ? "Classifier abstained"
                : "Why the classifier chose " +
                  nice(top.category).toLowerCase()}
            </h2>
          </div>
        </div>
        <div className="inset">
          {Object.entries(top.explanation || {})
            .sort((a, b) => Math.abs(Number(b[1])) - Math.abs(Number(a[1])))
            .map(([k, v]) => (
              <div className="kv" key={k}>
                <span>{k}</span>
                <b className="mono">
                  {Number(v) > 0 ? "+" : ""}
                  {Number(v).toFixed(3)}
                </b>
              </div>
            ))}
          <p className="muted">
            {top.explanation_kind === "probability_replacement" ? (
              "Change in leading-class probability when replacing one feature with its development median. These values are non-additive."
            ) : (
              <>
                TreeSHAP contributions to the{" "}
                {top.leading_class || top.category !== "unknown"
                  ? nice(top.leading_class || top.category).toLowerCase()
                  : "highest-scoring"}{" "}
                class margin. Positive values raise that class score.
              </>
            )}
          </p>
        </div>
      </section>
      <section className="panel">
        <div className="panelhead">
          <h2>Incident timeline</h2>
        </div>
        {r.timeline.map((e: Row, i: number) => (
          <div className="timeline" key={i}>
            <i />
            <span className="mono">{clock(e.ts)}</span>
            {e.event}
          </div>
        ))}
      </section>
      <section className="panel">
        <div className="panelhead">
          <h2>Supporting logs</h2>
        </div>
        {r.logs?.length ? (
          r.logs.map((l: Row) => (
            <div className="timeline" key={l.eid}>
              <span className="mono">{clock(l.ts)}</span>
              <Badge value={l.level} />
              {l.message}
            </div>
          ))
        ) : (
          <Empty text="No matching service logs" />
        )}
      </section>
      <section className="panel">
        <div className="panelhead">
          <h2>Investigation notes</h2>
        </div>
        {r.notes?.map((n: Row) => (
          <p key={n.id} className="inset">
            {n.body}
          </p>
        ))}
        {!readonly ? (
          <form
            className="inset toolbar"
            onSubmit={async (e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const body = new FormData(form).get("note");
              try {
                await api(path + "/notes", "POST", { body });
                form.reset();
                refresh();
              } catch (err) {
                setMessage((err as Error).message);
              }
            }}
          >
            <input
              aria-label="Investigation note"
              name="note"
              maxLength={1200}
              required
            />
            <button>Add note</button>
          </form>
        ) : (
          <p className="inset muted">The recorded benchmark is read-only.</p>
        )}
      </section>
      {!readonly && r.state !== "resolved" && (
        <div className="toolbar">
          {r.state === "open" && (
            <button onClick={() => mark("investigating")}>Investigate</button>
          )}
          {r.state === "open" && (
            <button onClick={() => mark("acknowledged")}>Acknowledge</button>
          )}
          <button onClick={() => mark("resolved")}>Resolve incident</button>
        </div>
      )}
      {message && <p role="alert">{message}</p>}
    </>
  );
}
const faults = [
  ["latency", "Elevated latency", "Add bounded processing delay.", Clock3],
  [
    "errors",
    "HTTP error spike",
    "Return intermittent HTTP 503 responses.",
    TriangleAlert,
  ],
  [
    "backpressure",
    "Request throttling",
    "Reject requests with HTTP 429.",
    Activity,
  ],
  [
    "deadline",
    "Deadline exceeded",
    "Delay a response and return HTTP 504.",
    Timer,
  ],
] as const;
export function Lab({
  app,
  select,
  rev,
  refresh,
  go,
  incidents,
}: {
  app?: AppInfo;
  select: (s: string) => void;
  rev: number;
  refresh: () => void;
  go: Go;
  incidents: Row[];
}) {
  const [scenario, setScenario] = useState("latency"),
    [target, setTarget] = useState("inventory"),
    [duration, setDuration] = useState(15),
    [level, setLevel] = useState(2),
    [busy, pending] = useState(false),
    [msg, setMsg] = useState("");
  const isLab = app?.mode === "demo";
  const result = useData<any>(
    isLab ? "/demo/sessions/" + app!.id + "/runs" : "/demo/scenarios",
    rev,
  );
  const runs: Row[] = isLab && Array.isArray(result.data) ? result.data : [],
    active = runs.find((r) => r.state === "running");
  async function act(action: string) {
    pending(true);
    setMsg("");
    try {
      const lab = isLab ? app! : await api("/demo/sessions", "POST");
      if (
        action === "reset" &&
        !confirm("Clear telemetry and incidents from your private lab?")
      )
        return;
      await api(
        "/demo/sessions/" + lab.id + "/" + action,
        "POST",
        action === "runs"
          ? { scenario, target, intensity: level, duration }
          : undefined,
      );
      if (!isLab) select(lab.id);
      refresh();
      setMsg(
        action === "runs"
          ? "Scenario started. Measured windows will appear below."
          : action === "stop"
            ? "Stopped. Recovery monitoring continues for 12 seconds."
            : "Lab data cleared.",
      );
    } catch (e) {
      setMsg((e as Error).message);
    } finally {
      pending(false);
    }
  }
  return (
    <>
      <div className="labgrid">
        <section className="panel">
          <div className="panelhead">
            <div>
              <span className="kicker">Fault controls</span>
              <h2>Configure scenario</h2>
            </div>
            <FlaskConical className="accent" size={21} />
          </div>
          <div className="formbody">
            <div className="faults">
              {faults.map(([id, label, desc, Icon]) => (
                <button
                  key={id}
                  aria-pressed={scenario === id}
                  className={scenario === id ? "chosen" : ""}
                  onClick={() => setScenario(id)}
                >
                  <Icon size={18} />
                  <b>{label}</b>
                  <small>{desc}</small>
                </button>
              ))}
            </div>
            <div className="fields">
              <label>
                Target service
                <select
                  value={target}
                  onChange={(e) => setTarget(e.target.value)}
                >
                  {["inventory", "payments", "shipping"].map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </label>
              <label>
                Intensity
                <select
                  value={level}
                  onChange={(e) => setLevel(+e.target.value)}
                >
                  {[1, 2, 3].map((v) => (
                    <option key={v} value={v}>
                      {["Low", "Medium", "High"][v - 1]}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Duration
                <select
                  value={duration}
                  onChange={(e) => setDuration(+e.target.value)}
                >
                  {[5, 15, 30, 60].map((v) => (
                    <option key={v} value={v}>
                      {v} seconds
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="toolbar">
              <button
                className="primary"
                disabled={busy || !!active}
                onClick={() => act("runs")}
              >
                <Play size={14} />
                Start scenario
              </button>
              <button disabled={busy || !active} onClick={() => act("stop")}>
                <Square size={13} />
                Stop
              </button>
              {isLab && (
                <button disabled={busy} onClick={() => act("reset")}>
                  <RotateCcw size={14} />
                  Reset
                </button>
              )}
            </div>
            <p role="status">{msg || result.error}</p>
          </div>
        </section>
        <section className="panel">
          <div className="panelhead">
            <div>
              <span className="kicker">Execution</span>
              <h2>Run history</h2>
            </div>
          </div>
          {runs.length ? (
            runs.slice(0, 6).map((r) => (
              <div className="run" key={r.id}>
                <Badge value={r.state} />
                <h3>{nice(r.scenario)}</h3>
                <p>
                  {r.target} · {clock(r.started)} UTC
                </p>
              </div>
            ))
          ) : (
            <Empty text="No runs in this session" />
          )}
          <div className="inset muted">
            <ShieldCheck size={16} /> One isolated run at a time. Faults expire
            automatically.
          </div>
        </section>
      </div>
      <section className="panel">
        <div className="panelhead">
          <h2>Lab incidents</h2>
        </div>
        <IncidentList
          rows={isLab ? incidents : []}
          open={(id) => go("Incident/" + id)}
        />
      </section>
    </>
  );
}
export function Models() {
  const { data: e, error } = useData<Row>("/models");
  if (!e) return <Empty text={error || "Loading evaluation…"} />;
  return (
    <>
      {e.v3 && (
        <section className="panel">
          <div className="panelhead">
            <div>
              <span className="kicker">
                Frozen V3 policy · {e.v3.manifest.final.runs} fresh runs
              </span>
              <h2>Prospective evaluation</h2>
            </div>
          </div>
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Same final observations</th>
                  <th>Historical policy</th>
                  <th>V3</th>
                </tr>
              </thead>
              <tbody>
                {[
                  [
                    "Detector F1",
                    e.v3.detectors.legacy_forest.f1,
                    e.v3.detectors.v3.f1,
                  ],
                  [
                    "Known-class macro F1",
                    e.v3.classifiers.legacy.forced_known["macro avg"][
                      "f1-score"
                    ],
                    e.v3.classifiers.v3.forced_known["macro avg"]["f1-score"],
                  ],
                  [
                    "Root cause Top-1",
                    e.v3.rankers.legacy.top1,
                    e.v3.rankers.v3.top1,
                  ],
                  [
                    "Root cause Top-3",
                    e.v3.rankers.legacy.top3,
                    e.v3.rankers.v3.top3,
                  ],
                  [
                    "Mean reciprocal rank",
                    e.v3.rankers.legacy.mrr,
                    e.v3.rankers.v3.mrr,
                  ],
                  [
                    "Median investigation (ms)",
                    e.v3.investigation_ms.legacy.p50,
                    e.v3.investigation_ms.v3.p50,
                  ],
                ].map(([k, a, b]) => (
                  <tr key={k}>
                    <td>{k}</td>
                    <td>{Number(a).toFixed(3)}</td>
                    <td>{Number(b).toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="inset muted">
            Validation on {e.v3.manifest.validation.runs} independent runs
            selected robust deviation, XGBoost and peer-relative evidence. The
            fixed-limit detector scored{" "}
            {e.v3.detectors.original_fixed.f1.toFixed(3)} F1 on the same final
            capture. These are controlled HTTP checkout workloads.
          </p>
          <details className="inset">
            <summary>V3 classification confusion matrix</summary>
            <div className="tablewrap">
              <table>
                <thead>
                  <tr>
                    <th>Actual / predicted</th>
                    {e.v3.classes.map((c: string) => (
                      <th key={c}>{c}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {e.v3.classifiers.v3.confusion.map(
                    (row: number[], i: number) => (
                      <tr key={i}>
                        <th>{e.v3.classes[i]}</th>
                        {row.map((v, j) => (
                          <td key={j}>{v}</td>
                        ))}
                      </tr>
                    ),
                  )}
                </tbody>
              </table>
            </div>
          </details>
        </section>
      )}
      <div className="cards">
        {[
          ["Anomaly F1", e.anomaly.f1],
          ["Classifier macro F1", e.classifier["macro avg"]["f1-score"]],
          ["Top-1 root cause", e.rca.top1],
          ["Mean reciprocal rank", e.rca.mrr],
        ].map(([k, v]) => (
          <div className="card" key={k}>
            <div className="klabel">{k}</div>
            <strong>{Number(v).toFixed(3)}</strong>
            <small>Historical original benchmark</small>
          </div>
        ))}
      </div>
      {e.challenge && (
        <section className="panel">
          <div className="panelhead">
            <div>
              <span className="kicker">Later workload · frozen models</span>
              <h2>Independent checkout challenge</h2>
            </div>
          </div>
          <div className="inset">
            <p>
              Across {e.challenge.runs} fresh runs, detector F1 fell from{" "}
              {e.anomaly.f1.toFixed(3)} to{" "}
              {e.challenge.detectors.forest.f1.toFixed(3)}. Fixed limits reached{" "}
              {e.challenge.detectors.static.f1.toFixed(3)} under the same
              workload.
            </p>
            <div className="kv">
              <span>Root cause ranked first</span>
              <b>
                {Math.round(
                  e.challenge.rankers.matched_parent.top1 * e.challenge.runs,
                )}{" "}
                / {e.challenge.runs}
              </b>
            </div>
            <div className="kv">
              <span>Novel-class windows labeled unknown</span>
              <b>
                {e.challenge.novel_abstentions} / {e.challenge.novel_windows}
              </b>
            </div>
          </div>
        </section>
      )}
      <div className="graphs">
        <section className="panel">
          <div className="panelhead">
            <div>
              <span className="kicker">Anomaly detection</span>
              <h2>Detector comparison</h2>
            </div>
          </div>
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Method</th>
                  <th>Precision</th>
                  <th>Recall</th>
                  <th>F1</th>
                </tr>
              </thead>
              <tbody>
                {[
                  ["Isolation Forest", e.anomaly],
                  ["Static limits", e.static],
                  ["Robust deviation", e.robust],
                ].map(([n, v]) => (
                  <tr key={n}>
                    <td>{n}</td>
                    {["precision", "recall", "f1"].map((k) => (
                      <td key={k}>{v[k].toFixed(3)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <section className="panel">
          <div className="panelhead">
            <div>
              <span className="kicker">Methodology</span>
              <h2>Experiment split</h2>
            </div>
          </div>
          <div className="inset">
            {["Training", "Validation", "Held-out test"].map((n, i) => (
              <div className="kv" key={n}>
                <span>{n}</span>
                <b>{e.runs[i]} runs</b>
              </div>
            ))}
          </div>
        </section>
      </div>
      <section className="panel">
        <div className="panelhead">
          <h2>Failure classification</h2>
        </div>
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                <th>Fault class</th>
                <th>Precision</th>
                <th>Recall</th>
                <th>F1</th>
                <th>Root windows</th>
              </tr>
            </thead>
            <tbody>
              {e.classes.map((n: string) => (
                <tr key={n}>
                  <td>{nice(n)}</td>
                  {["precision", "recall", "f1-score", "support"].map((k) => (
                    <td key={k}>{fmt(e.classifier[n][k])}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="inset">
          <h3>Global XGBoost feature importance</h3>
          {e.features.map((name: string, i: number) => (
            <div className="kv" key={name}>
              <span>{name}</span>
              <b>{(100 * e.importance[i]).toFixed(1)}%</b>
            </div>
          ))}
        </div>
        <p className="inset muted">
          These measurements cover the instrumented checkout workload.
          Classification uses known fault windows at the injected service.
        </p>
      </section>
    </>
  );
}
export function Settings({
  app,
  select,
  refresh,
}: {
  app?: AppInfo;
  select: (s: string) => void;
  refresh: () => void;
}) {
  const [tick, setTick] = useState(0),
    [msg, setMsg] = useState(""),
    [key, setKey] = useState(""),
    [signup, reg] = useState(true),
    [email, setEmail] = useState(""),
    [password, setPass] = useState(""),
    [name, setName] = useState("");
  const who = useData<Row>("/auth/me", tick),
    keys = useData<Row[]>(
      app?.mode === "connected"
        ? "/applications/" + app.id + "/api-keys"
        : "/applications",
      tick,
    );
  useEffect(() => setKey(""), [app?.id]);
  async function execute(fn: () => Promise<unknown>) {
    try {
      setMsg("");
      await fn();
      refresh();
      setTick((x) => x + 1);
    } catch (e) {
      setMsg((e as Error).message);
    }
  }
  return (
    <>
      <section className="panel">
        <div className="panelhead">
          <h2>Account</h2>
        </div>
        <div className="formbody">
          {who.data?.user && !who.data.user.guest ? (
            <div className="toolbar">
              <b>{who.data.user.email}</b>
              <button
                onClick={() =>
                  execute(async () => {
                    await api("/auth/logout", "POST");
                    select("0a000000-0000-4000-8000-000000000001");
                  })
                }
              >
                Sign out
              </button>
            </div>
          ) : (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                execute(async () => {
                  await api(
                    "/auth/" + (signup ? "register" : "login"),
                    "POST",
                    { email, password },
                  );
                  setPass("");
                });
              }}
            >
              <div className="fields">
                <label>
                  Email
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </label>
                <label>
                  Password · 12+ characters
                  <input
                    type="password"
                    required
                    minLength={12}
                    value={password}
                    onChange={(e) => setPass(e.target.value)}
                  />
                </label>
              </div>
              <div className="toolbar">
                <button className="primary">
                  {signup ? "Create account" : "Sign in"}
                </button>
                <button type="button" onClick={() => reg(!signup)}>
                  {signup ? "Use existing account" : "Register instead"}
                </button>
              </div>
            </form>
          )}
        </div>
      </section>
      {who.data?.user && !who.data.user.guest && (
        <section className="panel">
          <div className="panelhead">
            <h2>Connect an application</h2>
          </div>
          <form
            className="formbody"
            onSubmit={(e) => {
              e.preventDefault();
              execute(async () => {
                const a = await api("/applications", "POST", { name });
                select(a.id);
                setName("");
              });
            }}
          >
            <label>
              Application name
              <input
                required
                maxLength={60}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
            <button className="primary">Register application</button>
          </form>
        </section>
      )}
      {app?.mode === "connected" && (
        <section className="panel">
          <div className="panelhead">
            <h2>Ingestion keys</h2>
            <button
              onClick={() =>
                execute(async () => {
                  const r = await api(
                    "/applications/" + app.id + "/api-keys",
                    "POST",
                  );
                  setKey(r.key);
                })
              }
            >
              <KeyRound size={15} />
              Issue key
            </button>
          </div>
          <div className="inset">
            {key && (
              <div className="callout">
                <div>
                  <b>Copy this key now</b>
                  <p className="mono break">{key}</p>
                </div>
              </div>
            )}
            {keys.data
              ?.filter((k) => k.prefix)
              .map((k) => (
                <div className="kv" key={k.id}>
                  <span>{k.prefix}…</span>
                  <button
                    onClick={() => {
                      if (confirm("Revoke this ingestion key?"))
                        execute(async () => {
                          await api(
                            "/applications/" + app.id + "/api-keys/" + k.id,
                            "DELETE",
                          );
                          setKey("");
                        });
                    }}
                  >
                    Revoke
                  </button>
                </div>
              ))}
          </div>
        </section>
      )}
      <p role="status">{msg}</p>
    </>
  );
}
