import { publicReplay } from "./replay";
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Box,
  ChevronRight,
  ChevronsUpDown,
  CircuitBoard,
  Clock3,
  FlaskConical,
  GitBranch,
  Layers3,
  LayoutDashboard,
  List,
  Menu,
  Network as NetIcon,
  Radio,
  Settings2,
  ShieldAlert,
  X,
} from "lucide-react";
import {
  AppInfo,
  Badge,
  Cards,
  Chart,
  Empty,
  IncidentList,
  Network,
  Overview,
  Row,
  api,
  clock,
  fmt,
  nice,
  useData,
} from "./common";
import { Explore, Investigation, Lab, Models, Settings } from "./pages";
import "./style.css";

const groups = [
  [
    "Workspace",
    [
      ["Overview", LayoutDashboard],
      ["Incidents", ShieldAlert],
      ["Service topology", NetIcon],
    ],
  ],
  [
    "Telemetry",
    [
      ["Metrics", Activity],
      ["Logs", List],
      ["Traces", GitBranch],
    ],
  ],
  [
    "Intelligence",
    [
      ["Failure lab", FlaskConical],
      ["Model evaluation", CircuitBoard],
    ],
  ],
] as const;
const replay = "0a000000-0000-4000-8000-000000000001";
const pageFromHash = () => {
  try {
    const page = decodeURIComponent(location.hash.slice(1) || "Overview");
    return publicReplay && ["Settings", "Failure lab"].includes(page)
      ? "Overview"
      : page;
  } catch {
    return "Overview";
  }
};
function Console() {
  const [page, setPage] = useState(pageFromHash),
    [aid, setAid] = useState(
      publicReplay ? replay : localStorage.getItem("fg-application") || replay,
    ),
    [rev, revision] = useState(0),
    [range, setRange] = useState(900),
    [mobile, setMobile] = useState(false),
    [metric, setMetric] = useState("p95_ms");
  const refresh = () => revision((n) => n + 1);
  const apps = useData<AppInfo[]>("/applications", rev),
    o = useData<Overview>(
      "/applications/" + aid + "/overview?seconds=" + range,
      rev,
    );
  const current = apps.data?.find((a) => a.id === aid);
  const go = (p: string) => {
    location.hash = encodeURIComponent(p);
    setMobile(false);
  };
  const select = (id: string) => {
    setAid(id);
    localStorage.setItem("fg-application", id);
    refresh();
  };
  useEffect(() => {
    const h = () => {
      setPage(pageFromHash());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", h);
    return () => window.removeEventListener("hashchange", h);
  }, []);
  useEffect(() => {
    if (o.error === "Application unavailable" && aid !== replay) select(replay);
  }, [o.error, aid]);
  useEffect(() => {
    if (!current || current.mode === "replay") return;
    const es = new EventSource("/api/v1/applications/" + aid + "/events");
    es.onmessage = refresh;
    const t = setInterval(refresh, 6000);
    return () => {
      es.close();
      clearInterval(t);
    };
  }, [aid, current?.mode]);
  const title = page.startsWith("Incident/")
    ? "Incident investigation"
    : page.startsWith("Trace/")
      ? "Trace detail"
      : page;
  const isReplay = current?.mode === "replay",
    overview = o.data;
  const texts: Record<string, string> = {
    Overview: "Request health, service dependencies and recent incidents.",
    Incidents:
      "Investigate correlated anomalies and their supporting evidence.",
    "Service topology": "Dependencies observed in distributed traces.",
    "Failure lab":
      "Run a controlled fault against the isolated checkout application.",
    "Model evaluation": "Held-out measurements from the checkout benchmark.",
    Metrics: "Inspect individual measurements reported by your services.",
    Logs: "Search structured records and follow their traces.",
    Traces: "Follow requests across service boundaries.",
    Settings: "Manage your account, connected applications and ingestion keys.",
  };
  return (
    <div className="shell">
      {mobile && (
        <button
          className="scrim"
          aria-label="Close navigation"
          onClick={() => setMobile(false)}
        />
      )}
      <aside className={mobile ? "show" : ""}>
        <a
          className="brand"
          href={publicReplay ? "#Overview" : "/welcome.html"}
          aria-label="About FlowGuard"
        >
          <img src="/signal.svg" alt="" />
          FlowGuard
        </a>
        <div className="app-switch">
          <div className="appicon">
            <Box size={18} />
          </div>
          <div>
            <small>Application</small>
            <b>{current?.name || "Checkout replay"}</b>
          </div>
          <ChevronsUpDown size={14} />
          <select
            aria-label="Select application"
            value={aid}
            onChange={(e) => select(e.target.value)}
          >
            {(apps.data || [{ id: replay, name: "Checkout replay" }]).map(
              (a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ),
            )}
          </select>
        </div>
        <nav>
          {groups.map(([g, items]) => (
            <section key={g}>
              <label>{g}</label>
              {items
                .filter(([p]) => !publicReplay || p !== "Failure lab")
                .map(([p, Icon]) => (
                  <button
                    key={p}
                    className={
                      title === p ||
                      (p === "Incidents" && page.startsWith("Incident/"))
                        ? "active"
                        : ""
                    }
                    onClick={() => go(p)}
                  >
                    <Icon size={17} />
                    {p}
                    {p === "Overview" && title === p && <i />}
                  </button>
                ))}
            </section>
          ))}
        </nav>
        <div className="navfoot">
          {!publicReplay && (
            <button onClick={() => go("Settings")}>
              <Settings2 size={17} />
              Settings
            </button>
          )}
          {!publicReplay && (
            <a href="/docs" target="_blank" rel="noreferrer">
              <BookOpen size={16} />
              API reference
              <ArrowUpRight size={13} />
            </a>
          )}
        </div>
      </aside>
      <main>
        <header>
          <div>
            <button
              className="menu iconbutton"
              aria-label="Navigation"
              onClick={() => setMobile(!mobile)}
            >
              <Menu />
            </button>
            <Layers3 size={15} />
            <span>Workspace</span>
            <ChevronRight size={13} />
            <b>{title}</b>
          </div>
          <span className="connection">
            <i />
            {isReplay
              ? "Benchmark replay"
              : current?.mode === "demo"
                ? "Private lab"
                : "Connected workspace"}
          </span>
        </header>
        <div className="content">
          <div className="pageheading">
            <div>
              <div className="eyebrow">
                <span />
                {isReplay
                  ? "Recorded checkout environment"
                  : current?.mode === "demo"
                    ? "Isolated checkout environment"
                    : "Application environment"}
              </div>
              <h1>{title === "Overview" ? "System overview" : title}</h1>
              <p>{texts[title]}</p>
            </div>
            {title === "Overview" && (
              <button
                className="primary"
                onClick={() => go(publicReplay ? "Incidents" : "Failure lab")}
              >
                <FlaskConical size={16} />
                {publicReplay
                  ? "Investigate recorded incidents"
                  : "Launch failure lab"}
                <ArrowRight size={15} />
              </button>
            )}
          </div>
          {o.error ? (
            <Empty text={o.error} />
          ) : !overview ? (
            <div className="empty" role="status">
              Loading telemetry…
            </div>
          ) : title === "Overview" ? (
            <>
              <div className="viewbar">
                <h2>
                  <i className="dot" />
                  Health snapshot
                </h2>
                <label>
                  <Clock3 size={14} />
                  <select
                    aria-label="Time range"
                    value={range}
                    onChange={(e) => setRange(+e.target.value)}
                  >
                    <option value={5}>Last 5 seconds</option>
                    <option value={60}>Last minute</option>
                    <option value={900}>Last 15 minutes</option>
                    <option value={86400}>Last 24 hours</option>
                  </select>
                </label>
              </div>
              <Cards o={overview} />
              <div className="graphs">
                <section className="panel">
                  <div className="panelhead">
                    <div>
                      <span className="kicker">Performance</span>
                      <h2>Request signal</h2>
                    </div>
                    <select
                      aria-label="Chart measure"
                      value={metric}
                      onChange={(e) => setMetric(e.target.value)}
                    >
                      <option value="p95_ms">p95 latency</option>
                      <option value="errors">Failed requests</option>
                      <option value="requests">Requests</option>
                    </select>
                  </div>
                  <Chart rows={overview.windows} field={metric} />
                  <div className="legend">
                    <i />
                    {metric === "p95_ms"
                      ? "p95 duration (ms)"
                      : metric === "errors"
                        ? "Failed requests"
                        : "Requests"}
                    <span>UTC</span>
                  </div>
                </section>
                <section className="panel topology">
                  <div className="panelhead">
                    <div>
                      <span className="kicker">Dependencies</span>
                      <h2>Service map</h2>
                    </div>
                    <button
                      className="iconbutton"
                      aria-label="Explore service topology"
                      onClick={() => go("Service topology")}
                    >
                      <ArrowUpRight size={16} />
                    </button>
                  </div>
                  <Network rows={overview.windows} />
                  <div className="mapfoot">
                    <GitBranch size={13} />
                    Caller → callee
                  </div>
                </section>
              </div>
              <section className="panel">
                <div className="panelhead">
                  <div>
                    <span className="kicker">Investigation</span>
                    <h2>Recent incidents</h2>
                  </div>
                  <button className="link" onClick={() => go("Incidents")}>
                    View all <ArrowRight size={14} />
                  </button>
                </div>
                <IncidentList
                  rows={overview.incidents.slice(0, 5)}
                  open={(id) => go("Incident/" + id)}
                />
              </section>
            </>
          ) : title === "Incidents" ? (
            <section className="panel">
              <IncidentList
                rows={overview.incidents}
                open={(id) => go("Incident/" + id)}
              />
            </section>
          ) : title === "Incident investigation" ? (
            <Investigation
              aid={aid}
              id={page.split("/")[1]}
              rev={rev}
              refresh={refresh}
              go={go}
              readonly={!!isReplay}
            />
          ) : title === "Service topology" ? (
            <section className="panel">
              <div className="panelhead">
                <h2>Caller → callee</h2>
              </div>
              <Network rows={overview.windows} large />
              <div className="tablewrap">
                <table>
                  <thead>
                    <tr>
                      <th>Caller</th>
                      <th>Callee</th>
                      <th>Calls · latest window</th>
                      <th>p95 duration</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.windows.at(-1)?.summary.edges.map((e: Row) => (
                      <tr key={e.caller + e.callee}>
                        <td>{e.caller}</td>
                        <td>{e.callee}</td>
                        <td>{e.calls}</td>
                        <td>{fmt(e.p95_ms)} ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : title === "Failure lab" ? (
            <Lab
              app={current}
              select={select}
              rev={rev}
              refresh={refresh}
              go={go}
              incidents={overview.incidents}
            />
          ) : title === "Model evaluation" ? (
            <Models />
          ) : title === "Settings" ? (
            <Settings app={current} select={select} refresh={refresh} />
          ) : ["Traces", "Trace detail", "Logs", "Metrics"].includes(title) ? (
            <Explore
              key={page + aid}
              aid={aid}
              kind={title === "Trace detail" ? "traces" : title.toLowerCase()}
              trace={page.startsWith("Trace/") ? page.split("/")[1] : ""}
              go={go}
              rev={rev}
            />
          ) : (
            <Empty text="Page unavailable" />
          )}
          <footer>
            <img src="/signal.svg" alt="" /> FlowGuard <span>·</span>{" "}
            Observability console
          </footer>
        </div>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<Console />);
