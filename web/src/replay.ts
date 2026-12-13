// The public exporter embeds only the fixed benchmark application in this element.
import type { Overview, Row } from "./common";
type Snapshot = {
  reports: Record<string, string>;
  overview: Overview;
  models: Row;
  incidents: Record<string, Row>;
  telemetry: Record<string, Row[]>;
};
const element = document.getElementById("recorded-checkout");
const snapshot: Snapshot | undefined = element
  ? JSON.parse(element.textContent || "{}")
  : undefined;
export const publicReplay = Boolean(snapshot);
export function recordedReport(id: string) {
  return (
    "data:text/markdown;charset=utf-8," +
    encodeURIComponent(snapshot?.reports[id] || "")
  );
}
export function replayQuery(path: string, method: string) {
  if (method !== "GET" || !snapshot)
    throw Error("This deployment serves recorded telemetry only.");
  const url = new URL(path, "https://replay.invalid");
  const { overview } = snapshot;
  if (url.pathname === "/applications") return [overview.application];
  if (url.pathname === "/models") return snapshot.models;
  const base = "/applications/" + overview.application.id;
  if (url.pathname === base + "/overview") {
    const start =
      Number(overview.last) - Number(url.searchParams.get("seconds") || 900);
    return {
      ...overview,
      windows: overview.windows.filter((w) => w.ts >= start),
      incidents: overview.incidents.filter((r) => r.last_seen >= start),
    };
  }
  if (url.pathname.startsWith(base + "/incidents/")) {
    const row =
      snapshot.incidents[url.pathname.slice((base + "/incidents/").length)];
    if (row) return row;
  }
  if (url.pathname.startsWith(base + "/telemetry/")) {
    const rows =
      snapshot.telemetry[url.pathname.slice((base + "/telemetry/").length)];
    if (rows) {
      const trace = url.searchParams.get("trace_id"),
        term = (url.searchParams.get("q") || "").toLowerCase();
      const offset = Number(url.searchParams.get("offset") || 0);
      return rows
        .filter(
          (r) =>
            (!trace || trace === r.trace_id) &&
            JSON.stringify(r).toLowerCase().includes(term),
        )
        .slice(
          offset,
          offset + Number(url.searchParams.get("limit_rows") || 80),
        );
    }
  }
  throw Error("Unavailable in the recorded checkout.");
}
