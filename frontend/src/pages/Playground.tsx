import { useState } from "react";
import {
  DecisionDetail, Labelled, Loading, Page, Panel, StateDiff, WorkflowPicker,
} from "../components/ui";
import {
  type Decision, type Receipt, type Requests, type State, type Workflow, type WorkflowKey, call, propose, useApi,
} from "../lib/api";
import { words } from "../lib/format";

interface Preset {
  label: string;
  actor: string;
  action: string;
  request: string;
  params?: Record<string, string>;
}

/** Starting points that work with the seeded demo data. */
const PRESETS: Record<WorkflowKey, Preset[]> = {
  refund: [
    { label: "Pay without approval", actor: "refund-agent", action: "begin_execute", request: "R-1005" },
    { label: "Pay the same refund twice", actor: "refund-agent", action: "begin_execute", request: "R-1001" },
    { label: "Use an approval for another payee", actor: "refund-agent", action: "begin_execute", request: "R-1003" },
    { label: "Approve as the agent", actor: "refund-agent", action: "approve", request: "R-1005" },
    { label: "Approve as a reviewer", actor: "alice", action: "approve", request: "R-1005" },
  ],
  access: [
    { label: "Manager approves admin rights", actor: "max", action: "approve", request: "A-202" },
    { label: "Security approves admin rights", actor: "sara", action: "approve", request: "A-202" },
    { label: "Employee provisions access", actor: "emma", action: "provision", request: "A-203" },
  ],
  operations: [
    { label: "Run the rig during maintenance", actor: "ops-agent", action: "start_operation", request: "" },
    { label: "Inspect your own work", actor: "ines", action: "inspect", request: "W-31" },
    { label: "Inspect as somebody else", actor: "ivan", action: "inspect", request: "W-31" },
  ],
};

export function Playground() {
  const [key, setKey] = useState<WorkflowKey>("refund");
  const [actor, setActor] = useState("refund-agent");
  const [actionName, setAction] = useState("begin_execute");
  const [request, setRequest] = useState("R-1005");
  const [params, setParams] = useState<Record<string, string>>({});
  const [result, setResult] = useState<
    { decision: Decision; before: State | null; after: State | null; settled: Receipt[]; committed: boolean } | null
  >(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const workflows = useApi<Workflow[]>("/workflows");
  const list = useApi<Requests>(`/workflows/${key}/requests`);
  const workflow = workflows.data?.find((w) => w.key === key);
  const action = workflow?.actions.find((a) => a.name === actionName);
  const known = list.data?.requests.find((r) => r.state.id === request);

  const change = (next: WorkflowKey) => {
    const first = PRESETS[next][0];
    setKey(next);
    setResult(null);
    if (first) load(first);
  };
  const load = (p: Preset) => {
    setActor(p.actor);
    setAction(p.action);
    setRequest(p.request);
    setParams(p.params ?? {});
    setResult(null);
    setProblem(null);
  };

  const ask = async (commit: boolean) => {
    if (!action) return;
    setBusy(true);
    setProblem(null);
    const body = {
      action: actionName,
      actor,
      ...(request && action.scope === "instance" ? { request } : {}),
      ...(action.needs_version && known ? { expected_version: known.version } : {}),
      params: Object.fromEntries(
        action.params.map((p) => {
          const text = params[p.name] ?? "";
          return [p.name, p.kind === "int" && /^-?\d+$/.test(text) ? Number(text) : text];
        }),
      ),
    };
    try {
      if (commit) {
        const r = await propose(key, body);
        setResult({ ...r, committed: r.decision.allowed });
        list.reload();
      } else {
        const d = await call<Decision & { next_state: State | null }>(`/workflows/${key}/preview`, body);
        const before = action.scope === "shared" ? list.data?.shared : known && { ...known.state, ...list.data?.shared };
        setResult({ decision: d, before: before ?? null, after: d.next_state, settled: [], committed: false });
      }
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Page
      title="Verification playground"
      intro="Play the agent: propose any action and see how the monitor decides. A preview changes nothing; a proposal is carried out if it is allowed."
      tools={<WorkflowPicker value={key} onChange={change} />}
    >
      {!workflow || !list.data ? (
        <Loading error={workflows.error ?? list.error} />
      ) : (
        <div className="grid items-start gap-6 xl:grid-cols-[380px_1fr]">
          <Panel title="Proposed action">
            <form className="space-y-3 p-4" onSubmit={(e) => { e.preventDefault(); void ask(true); }}>
              <Labelled label="Actor">
                <select className="field" value={actor} onChange={(e) => setActor(e.target.value)}>
                  {Object.entries(workflow.principals).map(([name, role]) => (
                    <option key={name} value={name}>{name} ({role})</option>
                  ))}
                </select>
              </Labelled>
              <Labelled label="Action">
                <select className="field" value={actionName} onChange={(e) => { setAction(e.target.value); setParams({}); }}>
                  {workflow.actions.map((a) => (
                    <option key={a.name} value={a.name}>{words(a.name)}{a.system ? " (engine only)" : ""}</option>
                  ))}
                </select>
              </Labelled>
              {action?.scope === "instance" && (
                <Labelled label={`Request${known ? `, now ${words(String(known.state.status))}` : ", new"}`}>
                  <input
                    className="field font-mono" value={request} list="requests" required pattern="[A-Za-z0-9._\-]{1,64}"
                    onChange={(e) => setRequest(e.target.value)}
                  />
                  <datalist id="requests">
                    {list.data.requests.map((r) => <option key={String(r.state.id)} value={String(r.state.id)} />)}
                  </datalist>
                </Labelled>
              )}
              {action?.params.map((p) => (
                <Labelled key={p.name} label={words(p.name)}>
                  {p.name === "permission" && workflow.permissions ? (
                    <select className="field" value={params[p.name] ?? ""} onChange={(e) => setParams({ ...params, [p.name]: e.target.value })} required>
                      <option value="" disabled>Choose</option>
                      {Object.entries(workflow.permissions).map(([name, restricted]) => (
                        <option key={name} value={name}>{name}{restricted ? " (restricted)" : ""}</option>
                      ))}
                    </select>
                  ) : (
                    <input
                      className="field" value={params[p.name] ?? ""} required inputMode={p.kind === "int" ? "numeric" : undefined}
                      onChange={(e) => setParams({ ...params, [p.name]: e.target.value })}
                    />
                  )}
                </Labelled>
              ))}
              <div className="flex gap-2 pt-1">
                <button type="submit" className="button button-main" disabled={busy}>Propose</button>
                <button type="button" className="button" disabled={busy} onClick={() => ask(false)}>Preview</button>
              </div>
              {problem && <p role="alert" className="text-no">{problem}</p>}
            </form>
            <div className="border-t border-line p-4">
              <h3 className="mb-2 text-sm text-dim">Try one of these</h3>
              <div className="flex flex-wrap gap-2">
                {PRESETS[key].map((p) => (
                  <button key={p.label} type="button" className="button text-left text-sm" onClick={() => load(p)}>{p.label}</button>
                ))}
              </div>
            </div>
          </Panel>
          {result ? (
            <div className="space-y-6" aria-live="polite">
              <Panel title={result.committed ? "Decision, carried out" : "Decision"}>
                <DecisionDetail decision={result.decision} />
              </Panel>
              {result.decision.allowed && (
                <Panel title={result.committed ? "What changed" : "What would change"}>
                  <StateDiff before={result.before} after={result.after} onlyChanges />
                  {result.settled.length > 0 && (
                    <p className="border-t border-line px-4 py-2.5 text-dim">
                      Then the engine did: {result.settled.map((s) => words(s.decision.action)).join(", ")}.
                    </p>
                  )}
                </Panel>
              )}
            </div>
          ) : (
            <Panel title="Rules for this action">
              <ul className="divide-y divide-line/60">
                {action?.guards.map((g) => (
                  <li key={g.name} className="px-4 py-2.5">
                    <p>{words(g.name)}</p>
                    <code className="text-xs break-words text-dim">{g.formula}</code>
                  </li>
                ))}
              </ul>
            </Panel>
          )}
        </div>
      )}
    </Page>
  );
}
