import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { StateDiff } from "./components/ui";
import { flatten, ms, percent } from "./lib/format";
import { highlight } from "./lib/tla";

const workflow = {
  key: "refund", title: "Refunds", module: "Refund", statuses: ["none", "pending", "approved", "rejected"],
  terminal: ["rejected"], edges: [["none", "pending"], ["pending", "approved"], ["pending", "rejected"]],
  create: "create", argument_fields: ["amount"], principals: { alice: "reviewer", "refund-agent": "agent" },
  permissions: null, invariants: [],
  actions: [
    { name: "approve", tla: "Approve", description: "", scope: "instance", system: false, protected: false, needs_version: true, params: [], guards: [], edges: [["pending", "approved"]] },
    { name: "begin_execute", tla: "BeginExecute", description: "", scope: "instance", system: false, protected: true, needs_version: false, params: [], guards: [{ name: "g", reason: "r", formula: "f" }], edges: [] },
  ],
};
const denied = {
  allowed: false, outcome: "guard_violated", action: "begin_execute", explanation: "This amount needs an approval first.",
  checks: [{ name: "approval_present", satisfied: false, reason: "This amount needs an approval first.", formula: "x" }],
  unsat_core: [], transition_result: "unsat", invariant_result: "not_run", latency_ms: 2, violated: ["approval_present"],
};
const lab = {
  name: "UnboundApproval", workflow: "refund", defect: "Swapped arguments.", explanation: "", assumption: "", source: "X == 1",
  result: {
    violated_property: "ApprovalBinding", loop: null, distinct_states: 3,
    trace: [
      { action: "Init", parameters: {}, state: { status: { r1: "none" }, spent: 0 } },
      { action: "Create", parameters: { r: "r1" }, state: { status: { r1: "pending" }, spent: 0 } },
      { action: "BeginExecute", parameters: { r: "r1" }, state: { status: { r1: "approved" }, spent: 3 } },
    ],
  },
};

const answers: Record<string, unknown> = {
  "/api/workflows": [workflow],
  "/api/workflows/refund/requests": {
    now: 0, config: {}, shared: {}, requests: [{ version: 4, state: { id: "R-1005", status: "pending", amount: 150, ttl: 60, requester: "refund-agent" } }],
  },
  "/api/workflows/refund/proposals": { seq: 1, replayed: false, version: 4, before: null, after: null, decision: denied, settled: [] },
  "/api/lab": [lab],
};
let sent: { path: string; body: unknown }[] = [];

beforeEach(() => {
  sent = [];
  vi.stubGlobal("fetch", vi.fn(async (path: string, init?: RequestInit) => {
    if (init?.body) sent.push({ path, body: JSON.parse(String(init.body)) });
    const found = answers[path];
    return new Response(JSON.stringify(found ?? { detail: "missing" }), { status: found ? 200 : 503 });
  }));
});
afterEach(cleanup);

const open = (path: string) => render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);

describe("pages", () => {
  it("shows why the monitor denied a proposal", async () => {
    open("/playground");
    fireEvent.click(await screen.findByRole("button", { name: "Propose" }));
    expect(await screen.findByText("Denied")).toBeTruthy();
    expect(screen.getAllByText("This amount needs an approval first.").length).toBeGreaterThan(0);
    expect(sent).toEqual([
      { path: "/api/workflows/refund/proposals", body: { action: "begin_execute", actor: "refund-agent", request: "R-1005", params: {} } },
    ]);
  });

  it("sends the reviewed version with an approval", async () => {
    open("/approvals");
    fireEvent.click(await screen.findByRole("button", { name: "Approve" }));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]?.body).toEqual({ action: "approve", actor: "alice", request: "R-1005", expected_version: 4 });
  });

  it("steps through a counterexample and marks the violation only at the end", async () => {
    open("/counterexamples");
    expect(await screen.findByText("This state violates ApprovalBinding.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Previous step" }));
    expect(screen.queryByText("This state violates ApprovalBinding.")).toBeNull();
    expect(screen.getByText("State 2 of 3")).toBeTruthy();
  });

  it("reports an unreachable API instead of showing empty numbers", async () => {
    open("/");
    expect((await screen.findByRole("alert")).textContent).toContain("Could not load this");
  });
});

describe("helpers", () => {
  it("highlights without changing the source", () => {
    const source = 'A(r) == /\\ x\' = "s" \\* note\n(* block *) \\E y \\in S : TRUE';
    const { container } = render(<pre>{highlight(source)}</pre>);
    expect(container.textContent).toBe(source);
  });
  it("lists only changed variables", () => {
    render(<StateDiff before={{ a: 1, b: { r1: "x" } }} after={{ a: 1, b: { r1: "y" } }} onlyChanges />);
    expect(screen.getByText("b[r1]")).toBeTruthy();
    expect(screen.queryByText("a")).toBeNull();
  });
  it("formats values", () => {
    expect(flatten({ s: { r1: { by: "al" } }, n: 2 })).toEqual({ "s[r1]": "by: al", n: "2" });
    expect([ms(0.004), ms(2.34), ms(1500), ms(null)]).toEqual(["0.0040 ms", "2.3 ms", "1.5 s", "–"]);
    expect(percent(0.5)).toBe("50.0%");
  });
});
