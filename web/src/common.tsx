import { publicReplay, replayQuery } from "./replay";
import React, { useEffect, useId, useState } from "react";
import {
  Activity,
  ArrowUpRight,
  CheckCircle2,
  Clock3,
  GitBranch,
  Layers3,
  Radio,
  Server,
  TriangleAlert,
} from "lucide-react";

export type AppInfo = { id: string; name: string; mode: string };
export type Row = Record<string, any>;
export type Overview = {
  application: AppInfo;
  windows: Row[];
  incidents: Row[];
  last: number | null;
};
export async function api<T = any>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  if (publicReplay) return replayQuery(path, method) as T;
  const res = await fetch("/api/v1" + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      "X-FlowGuard-Request": "console",
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const r = await res.json().catch(() => ({}));
    throw Error(
      typeof r.detail === "string"
        ? r.detail
        : "Request failed (" + res.status + ")",
    );
  }
  return res.json();
}
export function useData<T>(
  path: string,
  revision = 0,
): { data?: T; error?: string } {
  const [state, set] = useState<{ path: string; data?: T; error?: string }>({
    path: "",
  });
  useEffect(() => {
    let current = true;
    api<T>(path)
      .then((data) => current && set({ path, data }))
      .catch((e) => current && set({ path, error: String(e.message) }));
    return () => {
      current = false;
    };
  }, [path, revision]);
  return state.path === path ? state : {};
}
export const clock = (s: number) =>
  new Date(s * 1000).toLocaleTimeString("en-GB", {
    timeZone: "UTC",
    hour12: false,
  });
export const fmt = (v: number) =>
  v.toLocaleString("en-US", { maximumFractionDigits: 1 });
export const nice = (s: string) =>
  ({
    latency: "Elevated latency",
    errors: "HTTP error spike",
    backpressure: "Request throttling",
    deadline: "Deadline exceeded",
    unknown: "Unclassified failure",
  })[s] || s;
export function Badge({ value }: { value: string }) {
  return (
    <span className={"badge " + value}>
      <i />
      {value}
    </span>
  );
}
export function Empty({ text }: { text: string }) {
  return (
    <div className="empty">
      <Radio size={21} />
      <span>{text}</span>
    </div>
  );
}
export function Chart({
  rows,
  field = "p95_ms",
}: {
  rows: Row[];
  field?: string;
}) {
  const id = useId().replace(/:/g, "");
  const [focus, setFocus] = useState<number | null>(null);
  if (!rows.length) return <Empty text="Waiting for measured windows" />;
  const values = rows.map((r) => Number(r.summary[field])),
    max = Math.max(1, ...values) * 1.08;
  const w = 720,
    h = 174,
    l = 43,
    r = 13,
    t = 14,
    b = 25,
    inner = w - l - r,
    high = h - t - b;
  const first = rows[0].ts,
    last = rows.at(-1)!.ts;
  const x = (i: number) =>
      l + (last > first ? (rows[i].ts - first) / (last - first) : 0.5) * inner,
    y = (i: number) => t + (1 - values[i] / max) * high;
  const path = values
    .map((_, i) => (i ? "L" : "M") + x(i).toFixed(2) + " " + y(i).toFixed(2))
    .join(" ");
  const f = focus === null ? null : Math.min(focus, rows.length - 1);
  return (
    <div className="chart">
      <svg
        viewBox={"0 0 " + w + " " + h}
        role="img"
        aria-label={field + " across " + rows.length + " measured windows"}
        onMouseLeave={() => setFocus(null)}
        onMouseMove={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const target =
            ((((e.clientX - rect.left) / rect.width) * w - l) / inner) *
              (last - first) +
            first;
          setFocus(
            rows.reduce(
              (best, row, i) =>
                Math.abs(row.ts - target) < Math.abs(rows[best].ts - target)
                  ? i
                  : best,
              0,
            ),
          );
        }}
      >
        <defs>
          <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
            <stop stopColor="#69e4bc" stopOpacity=".28" />
            <stop offset="1" stopColor="#69e4bc" stopOpacity=".01" />
          </linearGradient>
        </defs>
        {[0, 1, 2, 3].map((i) => (
          <g key={i}>
            <line
              x1={l}
              x2={w - r}
              y1={t + (i * high) / 3}
              y2={t + (i * high) / 3}
              stroke="#303e48"
              strokeDasharray="3 5"
            />
            <text x={l - 8} y={t + (i * high) / 3 + 4} textAnchor="end">
              {Math.round(max * (1 - i / 3))}
            </text>
          </g>
        ))}
        <path
          d={
            path +
            " L" +
            x(values.length - 1) +
            " " +
            (h - b) +
            " L" +
            x(0) +
            " " +
            (h - b) +
            " Z"
          }
          fill={"url(#" + id + ")"}
        />
        <path
          d={path}
          fill="none"
          stroke="#6feac2"
          strokeWidth="2.6"
          strokeLinejoin="round"
        />
        {[0, 0.33, 0.66, 1].map((v, i) => (
          <text
            key={i}
            x={l + v * inner}
            y={h - 3}
            textAnchor={i === 0 ? "start" : i === 3 ? "end" : "middle"}
          >
            {clock(first + v * (last - first))}
          </text>
        ))}
        {f !== null && (
          <g>
            <line x1={x(f)} x2={x(f)} y1={t} y2={h - b} stroke="#a7b7bd" />
            <circle cx={x(f)} cy={y(f)} r="4" fill="#76f4c9" />
          </g>
        )}
      </svg>
      <span className="chart-read">
        {f !== null
          ? clock(rows[f].ts) +
            " UTC · " +
            fmt(values[f]) +
            (field === "p95_ms" ? " ms" : "")
          : ""}
      </span>
    </div>
  );
}

export function Network({
  rows,
  large = false,
}: {
  rows: Row[];
  large?: boolean;
}) {
  const edges: Row[] = rows.flatMap((r) => r.summary.edges);
  const services = [
    ...new Set(rows.flatMap((r) => Object.keys(r.summary.services))),
  ];
  if (!services.length) return <Empty text="No service calls observed" />;
  const incoming = new Set(edges.map((e) => e.callee)),
    root = services.find((s) => !incoming.has(s)) || services[0];
  const others = services.filter((s) => s !== root).slice(0, 10);
  const nodes = [root, ...others],
    height = Math.max(154, others.length * 47 + 10);
  const pos = (s: string) =>
    s === root
      ? [74, height / 2]
      : [
          247,
          20 +
            ((others.indexOf(s) + 0.5) * (height - 40)) /
              Math.max(1, others.length),
        ];
  const pairs = new Map(edges.map((e) => [e.caller + "|" + e.callee, e]));
  return (
    <svg
      className={"network " + (large ? "large" : "")}
      role="img"
      aria-label={
        "Observed service dependencies: " +
        [...pairs.values()].map((e) => e.caller + " to " + e.callee).join(", ")
      }
      viewBox={"0 0 325 " + height}
    >
      <defs>
        <pattern id="dots" width="13" height="13" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r=".8" fill="#30404a" />
        </pattern>
      </defs>
      <rect width="325" height={height} fill="url(#dots)" />
      {[...pairs.values()]
        .filter((e) => nodes.includes(e.caller) && nodes.includes(e.callee))
        .map((e) => {
          const [a, b] = pos(e.caller),
            [x, y] = pos(e.callee);
          return (
            <g key={e.caller + e.callee}>
              <path
                d={`M${a + 48} ${b} C${a + 90} ${b},${x - 90} ${y},${x - 51} ${y}`}
                fill="none"
                stroke="#59877e"
                strokeWidth="1.5"
              />
              <path
                d={`m${x - 55} ${y - 3} 4 3 -4 3`}
                fill="none"
                stroke="#8dd9c0"
              />
            </g>
          );
        })}
      {nodes.map((s) => {
        const [x, y] = pos(s);
        return (
          <g key={s}>
            <rect
              x={x - 49}
              y={y - 14}
              width="98"
              height="28"
              rx="6"
              fill={s === root ? "#19352f" : "#19242e"}
              stroke={s === root ? "#427665" : "#3b4b58"}
            />
            <circle
              cx={x - 36}
              cy={y}
              r="3"
              fill={s === root ? "#76edc3" : "#97afd5"}
            />
            <text x={x + 4} y={y + 4} textAnchor="middle">
              {s.length > 12 ? s.slice(0, 11) + "…" : s}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
export function IncidentList({
  rows,
  open,
}: {
  rows: Row[];
  open: (n: number) => void;
}) {
  return rows.length ? (
    <div className="tablewrap">
      <table>
        <thead>
          <tr>
            <th>Incident</th>
            <th>Leading service</th>
            <th>Status</th>
            <th>Last seen · UTC</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {rows.map((item) => (
            <tr key={item.id}>
              <td>
                <button className="rowlink" onClick={() => open(item.id)}>
                  <span className="incident-icon">
                    <TriangleAlert size={15} />
                  </span>
                  <span>
                    {nice(item.category)}
                    <small>FG-{String(item.id).padStart(4, "0")}</small>
                  </span>
                </button>
              </td>
              <td>
                <span className="svc">{item.root}</span>
              </td>
              <td>
                <Badge value={item.state} />
              </td>
              <td className="mono">{clock(item.last_seen)}</td>
              <td>
                <button
                  className="iconbutton"
                  aria-label={"Open incident " + item.id}
                  onClick={() => open(item.id)}
                >
                  <ArrowUpRight size={15} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty text="No incidents in this interval" />
  );
}
export function Cards({ o }: { o: Overview }) {
  const w = o.windows.map((r) => r.summary),
    requests = w.reduce((n, r) => n + r.requests, 0),
    errors = w.reduce((n, r) => n + r.errors, 0);
  const nodes = new Set(w.flatMap((r) => Object.keys(r.services)));
  const data = [
    [Activity, "Requests", fmt(requests), "Root spans in view"],
    [
      Clock3,
      "Latest p95",
      w.length ? fmt(w.at(-1)!.p95_ms) + " ms" : "—",
      "End-to-end latency",
    ],
    [
      GitBranch,
      "Error rate",
      requests ? fmt((errors / requests) * 100) + "%" : "—",
      "Failed root spans",
    ],
    [Layers3, "Services", String(nodes.size), "Observed in traces"],
  ] as const;
  return (
    <div className="cards">
      {data.map(([Icon, title, value, sub]) => (
        <div className="card" key={title}>
          <div className="klabel">
            <Icon size={15} />
            {title}
          </div>
          <strong>{value}</strong>
          <small>{sub}</small>
        </div>
      ))}
    </div>
  );
}
