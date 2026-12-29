import { useState } from "react";
import { Badge, Loading, Page, Panel, WORKFLOW_NAMES } from "../components/ui";
import { type TlcResult, useApi } from "../lib/api";
import { number } from "../lib/format";

export function ModelChecking() {
  const { data, error } = useApi<TlcResult[]>("/model-checks");
  const [name, setName] = useState<string | null>(null);
  const selected = data?.find((r) => r.config === name) ?? data?.[0];
  return (
    <Page
      title="Model checking"
      intro="Saved TLC runs of the reference models. TLC visits every reachable state of a finite model, so each result holds for exactly these bounds."
    >
      {!data ? <Loading error={error} /> : (
        <div className="space-y-6">
          <Panel className="overflow-x-auto">
            <table className="grid-table">
              <thead>
                <tr>
                  <th>Configuration</th><th>Workflow</th><th>Result</th><th className="text-right">Distinct states</th>
                  <th className="text-right">Generated</th><th className="text-right">Depth</th><th className="text-right">Duration</th>
                </tr>
              </thead>
              <tbody className="tabular-nums">
                {data.map((r) => (
                  <tr key={r.config} className={r.config === selected?.config ? "bg-raised" : "hover:bg-raised/60"}>
                    <td><button type="button" className="font-mono hover:underline" onClick={() => setName(r.config)}>{r.config}</button></td>
                    <td className="text-dim">{WORKFLOW_NAMES[r.workflow]}</td>
                    <td><Badge tone={r.status === "passed" ? "ok" : "no"}>{r.status}</Badge></td>
                    <td className="text-right">{number(r.distinct_states)}</td>
                    <td className="text-right">{number(r.states_generated)}</td>
                    <td className="text-right">{number(r.depth)}</td>
                    <td className="text-right">{r.duration_seconds.toFixed(1)} s</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
          {selected && (
            <div className="grid items-start gap-6 lg:grid-cols-2">
              <Panel title={`Checked in ${selected.config}`}>
                <ul className="grid grid-cols-[repeat(auto-fill,minmax(300px,1fr))] gap-x-4 gap-y-1.5 p-4">
                  {selected.checked.map((p) => (
                    <li key={p} className="flex items-center gap-2 font-mono text-sm"><Badge tone="ok">holds</Badge>{p}</li>
                  ))}
                </ul>
                <p className="border-t border-line px-4 py-2.5 text-sm text-dim">
                  {selected.deadlock_checked ? "Deadlock check: on, none found." : "Deadlock check: off."} States left
                  on the queue: {number(selected.states_left)}. {selected.tlc_version}.
                </p>
              </Panel>
              <Panel title="Bounds" aside={selected.has_log && <a className="text-sm text-violet hover:underline" href={`/api/model-checks/${selected.config}/log`}>TLC log</a>}>
                <ul className="p-4 font-mono text-sm leading-6">
                  {selected.constants.map((c) => <li key={c}>{c}</li>)}
                </ul>
                <p className="border-t border-line px-4 py-2.5 text-sm text-dim">
                  Larger amounts, longer lifetimes or more requests are not covered by this run.
                  The Z3 proofs cover safety without these bounds, but not liveness.
                </p>
              </Panel>
            </div>
          )}
        </div>
      )}
    </Page>
  );
}
