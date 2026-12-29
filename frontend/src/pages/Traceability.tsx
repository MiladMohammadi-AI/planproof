import { useState } from "react";
import { Badge, Loading, Page, Panel, WorkflowPicker } from "../components/ui";
import { type TraceRow, type WorkflowKey, useApi } from "../lib/api";
import { number } from "../lib/format";

interface Proofs { obligations: { workflow: string; name: string; result: string }[]; ablations: { workflow: string; broken: string[] }[] }
interface Conformance {
  reports: { config: string; workflow: string; states_in_graph: number; states_compared: number; exhaustive: boolean; decisions: number; allowed: number; mismatches: unknown[] }[];
}

const List = ({ items }: { items: string[] }) =>
  items.length ? <ul className="space-y-0.5">{items.map((i) => <li key={i}>{i}</li>)}</ul> : <span className="text-dim">none</span>;

export function Traceability() {
  const [key, setKey] = useState<WorkflowKey>("refund");
  const rows = useApi<TraceRow[]>("/evidence/traceability");
  const proofs = useApi<Proofs>("/evidence/proofs");
  const conformance = useApi<Conformance>("/evidence/conformance");
  const own = proofs.data?.obligations.filter((o) => o.workflow === key) ?? [];
  const guards = proofs.data?.ablations.filter((a) => a.workflow === key) ?? [];
  return (
    <Page
      title="Model-to-code traceability"
      intro="Where each formal property lives in the model, in the Z3 constraints, in the code and in the tests. The table is generated from the sources."
      tools={<WorkflowPicker value={key} onChange={setKey} />}
    >
      {!rows.data ? <Loading error={rows.error} /> : (
        <div className="space-y-6">
          <Panel className="overflow-x-auto">
            <table className="grid-table min-w-[1000px]">
              <thead><tr><th>Property</th><th>TLA+ and code</th><th>Z3 invariant</th><th>Guards that protect it</th><th>Tests</th><th>Faulty models</th></tr></thead>
              <tbody>
                {rows.data.filter((r) => r.workflow === key).map((r) => (
                  <tr key={r.property}>
                    <td className="max-w-60">
                      <p className="font-mono font-medium">{r.property}</p>
                      <p className="my-1"><Badge tone="plain">{r.kind}</Badge></p>
                      <p className="text-dim">{r.description}</p>
                    </td>
                    <td className="font-mono text-xs"><List items={[r.tla, r.python].filter(Boolean).map((p) => p.replace("#L", ":").split("/").slice(-1)[0] ?? p)} /></td>
                    <td className="font-mono text-xs"><List items={r.invariants} /></td>
                    <td className="font-mono text-xs">{r.guards.length ? <List items={r.guards} /> : <span className="font-sans text-sm text-dim">{r.notes}</span>}</td>
                    <td className="font-mono text-xs"><List items={r.tests.map((t) => t.split("::test_")[1] ?? t)} /></td>
                    <td className="font-mono text-xs"><List items={r.lab} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
          <div className="grid items-start gap-6 lg:grid-cols-2">
            <Panel title="Proofs about the constraints">
              <p className="p-4">
                {own.filter((o) => o.result === "proved").length} of {own.length} obligations proved. Removing one guard at a
                time breaks a proof for {guards.filter((g) => g.broken.length).length} of {guards.length} guards; the others are
                redundant for these invariants or serve another rule.
              </p>
            </Panel>
            <Panel title="Monitor against the TLC state graph">
              <table className="grid-table">
                <thead><tr><th>Model</th><th className="text-right">States compared</th><th className="text-right">Decisions</th><th className="text-right">Mismatches</th></tr></thead>
                <tbody className="tabular-nums">
                  {conformance.data?.reports.filter((r) => r.workflow === key).map((r) => (
                    <tr key={r.config}>
                      <td className="font-mono">{r.config}</td>
                      <td className="text-right">{r.exhaustive ? `all ${number(r.states_compared)}` : `${number(r.states_compared)} of ${number(r.states_in_graph)}`}</td>
                      <td className="text-right">{number(r.decisions)}</td>
                      <td className="text-right">{r.mismatches.length}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="px-4 py-2.5 text-sm text-dim">This tests the monitor on these states. It does not prove the Python code correct.</p>
            </Panel>
          </div>
        </div>
      )}
    </Page>
  );
}
