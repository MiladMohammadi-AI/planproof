import { useState } from "react";
import { DecisionDetail, Loading, Page, Panel, StateDiff, Verdict, WORKFLOW_NAMES } from "../components/ui";
import { type LoggedDecision, type WorkflowKey, useApi } from "../lib/api";
import { ms, words } from "../lib/format";

export function Monitor() {
  const [workflow, setWorkflow] = useState("");
  const [allowed, setAllowed] = useState("");
  const [seq, setSeq] = useState<number | null>(null);
  const query = new URLSearchParams({ limit: "200", ...(workflow && { workflow }), ...(allowed && { allowed }) });
  const { data, error } = useApi<LoggedDecision[]>(`/decisions?${query}`);
  const selected = data?.find((d) => d.seq === seq) ?? data?.find((d) => !d.allowed) ?? data?.[0];
  return (
    <Page
      title="Runtime monitor"
      intro="Every proposal and every engine step, with the constraints that decided it. Denied proposals are logged and change nothing."
      tools={
        <div className="flex gap-2">
          <select aria-label="Workflow" className="field w-auto" value={workflow} onChange={(e) => setWorkflow(e.target.value)}>
            <option value="">All workflows</option>
            {Object.entries(WORKFLOW_NAMES).map(([k, n]) => <option key={k} value={k}>{n}</option>)}
          </select>
          <select aria-label="Decision" className="field w-auto" value={allowed} onChange={(e) => setAllowed(e.target.value)}>
            <option value="">Allowed and denied</option>
            <option value="true">Allowed</option>
            <option value="false">Denied</option>
          </select>
        </div>
      }
    >
      {!data ? <Loading error={error} /> : (
        <div className="grid items-start gap-6 xl:grid-cols-[1fr_1fr]">
          <Panel className="max-h-[78vh] overflow-auto">
            <table className="grid-table">
              <thead className="sticky top-0 bg-panel">
                <tr><th>No.</th><th>Decision</th><th>Actor and action</th><th>Request</th><th className="text-right">Time</th></tr>
              </thead>
              <tbody>
                {data.map((d) => (
                  <tr key={d.seq} className={d.seq === selected?.seq ? "bg-raised" : "hover:bg-raised/60"}>
                    <td className="tabular-nums text-dim">{d.seq}</td>
                    <td><Verdict allowed={d.allowed} /></td>
                    <td>
                      <button type="button" className="text-left hover:underline" onClick={() => setSeq(d.seq)}>
                        <span className="text-dim">{d.actor}</span> {words(d.action)}
                      </button>
                    </td>
                    <td className="font-mono">{d.request ?? "rig"}</td>
                    <td className="text-right whitespace-nowrap tabular-nums">{ms(d.latency_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {data.length === 0 && <p className="p-4 text-dim">No decision matches this filter.</p>}
          </Panel>
          {selected && (
            <div className="space-y-6">
              <Panel title={`No. ${selected.seq}: ${words(selected.action)} by ${selected.actor}`} aside={<span className="text-sm text-dim">{WORKFLOW_NAMES[selected.workflow as WorkflowKey]}</span>}>
                {Object.keys(selected.params).length > 0 && (
                  <p className="border-b border-line px-4 py-2 font-mono text-sm text-dim">
                    {Object.entries(selected.params).map(([k, v]) => `${k} = ${String(v)}`).join(", ")}
                  </p>
                )}
                <DecisionDetail decision={selected} />
              </Panel>
              {selected.before && (
                <Panel title={selected.allowed ? "State change" : "State, unchanged"}>
                  <StateDiff before={selected.before} after={selected.after} onlyChanges={selected.allowed} />
                </Panel>
              )}
            </div>
          )}
        </div>
      )}
    </Page>
  );
}
