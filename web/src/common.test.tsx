// @vitest-environment jsdom
import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Cards, Chart, IncidentList, Network } from "./common";

afterEach(cleanup);
describe("observability views", () => {
  it("explains an empty trace window", () => {
    render(<Chart rows={[]} />);
    expect(screen.getByText("Waiting for measured windows")).toBeTruthy();
  });
  it("opens the selected incident", () => {
    const open = vi.fn();
    render(<IncidentList rows={[{id: 81, category: "deadline", root: "inventory", state: "open", last_seen: 1710000000}]} open={open} />);
    fireEvent.click(screen.getByRole("button", {name: "Open incident 81"}));
    expect(open).toHaveBeenCalledWith(81);
  });
  it("uses observed direction in the service graph", () => {
    render(<Network rows={[{summary:{services:{front:1,store:1},edges:[{caller:"front",callee:"store"}]}}]} />);
    expect(screen.getByRole("img").getAttribute("aria-label")).toContain("front to store");
  });
  it("displays measured request and error totals", () => {
    render(<Cards o={{application:{id:"1",name:"Checkout",mode:"demo"},last:1,incidents:[],windows:[{summary:{requests:8,errors:2,p95_ms:20,services:{front:8}}}]}} />);
    expect(screen.getByText("25%")).toBeTruthy();
    expect(screen.getByText("20 ms")).toBeTruthy();
  });
});
