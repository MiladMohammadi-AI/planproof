import { useState } from "react";
import { TimeControls } from "../components/TimeControls";
import { MachineLegend, StateMachine } from "../components/StateMachine";
import { Badge, Loading, Page, Panel, StateDiff, Verdict, WorkflowPicker } from "../components/ui";
import {
  type LoggedDecision, type Option, type Receipt, type Requests, type Workflow, type WorkflowKey, propose, useApi,
} from "../lib/api";
import { words } from "../lib/format";

export function Explorer() {
  const [key, setKey] = useState<WorkflowKey>("refund");
  const [chosen, setChosen] = useState<string | null>(null);
  const [last, setLast] = useState<Receipt | null>(null);
  const workflows = useApi<Workflow[]>("/workflows");
  const list = useApi<Requests>(`/workflows/${key}/requests`);
  const workflow = workflows.data?.find((w) => w.key === key);
  const items = list.data?.requests ?? [];
  const open = items.find((r) => !workflow?.terminal.includes(String(r.state.status)));
  const selected = items.find((r) => r.state.id === chosen) ?? open ?? items[0];
  const id = selected ? String(selected.state.id) : null;
  const options = useApi<Option[]>(id && `/workflows/${key}/requests/${id}/options`);
  const history = useApi<LoggedDecision[]>(id && `/decisions?workflow=${key}&request=${id}&limit=100`);

  const reload = () => {
    list.reload();
    options.reload();
    history.reload();
  };
  const take = async (option: Option) => {
    if (!selected || !id) return;
    setLast(
      await propose(key, {
        action: option.action, actor: option.actor, request: id, expected_version: selected.version,
      }),
    );
    reload();
  };

  const status = selected ? String(selected.state.status) : "none";
  const allowed = options.data?.filter((o) => o.allowed) ?? [];
  const enabled = (workflow?.actions ?? [])
    .filter((a) => allowed.some((o) => o.action === a.name))
    .flatMap((a) => a.edges.filter(([from]) => from === status));
  const visited = (history.data ?? [])
    .filter((d) => d.allowed && d.before && d.after)
    .map((d): [string, string] => [String(d.before?.status), String(d.after?.status)]);
  const fromHere = workflow?.actions.filter((a) => !a.system && a.edges.some(([from]) => from === status)) ?? [];

  return (
    <Page
      title="Workflow explorer"
      intro="Follow a request through its lifecycle. The monitor answers for every person and every action; nothing here is precomputed."
      tools={
        <WorkflowPicker value={key} onChange={(k) => { setKey(k); setChosen(null); setLast(null); }} />
      }
    >
      {!workflow || !list.data ? (
        <Loading error={workflows.error ?? list.error} />
      ) : (
        <div className="space-y-6">
          <Panel
            title={id ? `Request ${id}` : "No request yet"}
            aside={
              <select
                aria-label="Request" className="field w-auto font-mono text-sm" value={id ?? ""}
                onChange={(e) => { setChosen(e.target.value); setLast(null); }}
              >
                {items.map((r) => (
                  <option key={String(r.state.id)} value={String(r.state.id)}>
                    {String(r.state.id)}: {words(String(r.state.status))}
                  </option>
                ))}
              </select>
            }
          >
            <StateMachine workflow={workflow} current={status} enabled={options.data ? enabled : undefined} visited={visited} />
            <MachineLegend live />
          </Panel>
          {last && (
            <p role="status" className="flex items-center gap-3 rounded-lg border border-line bg-panel px-4 py-3">
              <Verdict allowed={last.decision.allowed} /> {last.decision.explanation}
            </p>
          )}
          <div className="grid gap-6 xl:grid-cols-2">
            <Panel title="Who can do what now">
              {workflow.terminal.includes(status) ? (
                <p className="p-4 text-dim">
                  “{words(status)}” is a terminal state. The lifecycle ends here on purpose; it is not a deadlock.
                </p>
              ) : (
                <ul className="divide-y divide-line/60">
                  {fromHere.map((action) => {
                    const answers = options.data?.filter((o) => o.action === action.name) ?? [];
                    const yes = answers.filter((o) => o.allowed);
                    return (
                      <li key={action.name} className="px-4 py-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-medium">{words(action.name)}</span>
                          {action.protected && <Badge tone="plain">protected</Badge>}
                          {action.needs_version && <Badge tone="plain">needs review</Badge>}
                        </div>
                        <p className="text-sm text-dim">{action.description}</p>
                        {action.params.length > 0 ? (
                          <p className="mt-1 text-sm text-dim">Needs arguments. Try it in the playground.</p>
                        ) : (
                          <div className="mt-2 flex flex-wrap gap-2">
                            {yes.map((o) => (
                              <button key={o.actor} type="button" className="button text-sm" onClick={() => take(o)}>
                                as {o.actor}
                              </button>
                            ))}
                            {answers.length > 0 && yes.length === 0 && (
                              <p className="text-sm text-no">
                                Nobody. {answers.toSorted((a, b) => a.violated.length - b.violated.length)[0]?.explanation}
                              </p>
                            )}
                          </div>
                        )}
                      </li>
                    );
                  })}
                  {fromHere.length === 0 && <li className="p-4 text-dim">Only the engine acts in this state.</li>}
                </ul>
              )}
            </Panel>
            <Panel title="State of this request">
              <StateDiff before={null} after={selected?.state ?? null} />
              {Object.keys(list.data.shared).length > 0 && (
                <>
                  <h3 className="border-t border-line px-4 py-2 font-medium">Shared by all requests</h3>
                  <StateDiff before={null} after={list.data.shared} />
                </>
              )}
            </Panel>
          </div>
          <TimeControls onChange={reload} />
        </div>
      )}
    </Page>
  );
}
