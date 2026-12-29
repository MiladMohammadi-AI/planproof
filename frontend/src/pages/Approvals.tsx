import { useState } from "react";
import { TimeControls } from "../components/TimeControls";
import { Badge, Loading, Page, Panel, Verdict, WORKFLOW_NAMES } from "../components/ui";
import { type Receipt, type Requests, type Workflow, type WorkflowKey, propose, useApi } from "../lib/api";
import { words } from "../lib/format";

const REVIEW: Record<WorkflowKey, { waiting: string; yes: string; no: string; reviewers: string[] }> = {
  refund: { waiting: "pending", yes: "approve", no: "reject", reviewers: ["reviewer"] },
  access: { waiting: "pending", yes: "approve", no: "reject", reviewers: ["manager", "security"] },
  operations: { waiting: "requested", yes: "authorize", no: "refuse", reviewers: ["supervisor"] },
};

function Queue({ workflow }: { workflow: Workflow }) {
  const { waiting, yes, no, reviewers } = REVIEW[workflow.key];
  const people = Object.entries(workflow.principals).filter(([, role]) => reviewers.includes(role));
  const [reviewer, setReviewer] = useState(people[0]?.[0] ?? "");
  const [last, setLast] = useState<{ request: string; receipt: Receipt } | null>(null);
  const { data, error, reload } = useApi<Requests>(`/workflows/${workflow.key}/requests`);
  const open = data?.requests.filter((r) => r.state.status === waiting) ?? [];
  const decide = async (action: string, request: string, version: number) => {
    const receipt = await propose(workflow.key, { action, actor: reviewer, request, expected_version: version });
    setLast({ request, receipt });
    reload();
  };
  return (
    <Panel
      title={WORKFLOW_NAMES[workflow.key]}
      aside={
        <label className="flex items-center gap-2 text-sm text-dim">
          Reviewing as
          <select className="field w-auto" value={reviewer} onChange={(e) => setReviewer(e.target.value)}>
            {people.map(([name, role]) => <option key={name} value={name}>{name} ({role})</option>)}
          </select>
        </label>
      }
    >
      {!data ? <Loading error={error} /> : (
        <ul className="divide-y divide-line/60">
          {open.map(({ state, version }) => {
            const id = String(state.id);
            return (
              <li key={id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                <div>
                  <p className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-medium">{id}</span>
                    {state.restricted === true && <Badge tone="wait">restricted</Badge>}
                    <span className="text-sm text-dim">version {version}, {Math.ceil(Number(state.ttl) / 60)} min left</span>
                  </p>
                  <p className="mt-0.5">
                    {workflow.argument_fields.map((f) => `${words(f)} ${String(state[f])}`).join(", ")}
                    {state.requester !== undefined && <span className="text-dim"> requested by {String(state.requester)}</span>}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button type="button" className="button button-main" onClick={() => decide(yes, id, version)}>{words(yes).replace(/^./, (c) => c.toUpperCase())}</button>
                  <button type="button" className="button" onClick={() => decide(no, id, version)}>{words(no).replace(/^./, (c) => c.toUpperCase())}</button>
                </div>
              </li>
            );
          })}
          {open.length === 0 && <li className="px-4 py-3 text-dim">Nothing is waiting for a review.</li>}
        </ul>
      )}
      {last && (
        <p role="status" className="flex flex-wrap items-center gap-2 border-t border-line px-4 py-2.5">
          <Verdict allowed={last.receipt.decision.allowed} />
          <span className="font-mono text-sm">{last.request}</span> {last.receipt.decision.explanation}
        </p>
      )}
    </Panel>
  );
}

export function Approvals() {
  const { data, error } = useApi<Workflow[]>("/workflows");
  const [turn, setTurn] = useState(0);
  return (
    <Page
      title="Human approvals"
      intro="Reviewers are checked like everybody else: right role, not your own request, and only the version you are looking at."
      tools={<TimeControls onChange={() => setTurn((n) => n + 1)} />}
    >
      {data ? (
        <div className="space-y-6">{data.map((w) => <Queue key={`${w.key}-${turn}`} workflow={w} />)}</div>
      ) : (
        <Loading error={error} />
      )}
    </Page>
  );
}
