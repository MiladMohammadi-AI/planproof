import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState } from "react";
import { MachineLegend, StateMachine } from "../components/StateMachine";
import { Badge, Loading, Page, Panel, StateDiff, WORKFLOW_NAMES } from "../components/ui";
import { type LabCase, type TraceStep, type Workflow, useApi } from "../lib/api";
import { show } from "../lib/format";
import { highlight } from "../lib/tla";

const statuses = (step: TraceStep | undefined) => (step?.state.status ?? {}) as Record<string, string>;

/** The request that a step changed; steps such as Tick keep the last one in view. */
function subject(steps: TraceStep[], index: number): string {
  for (let i = index; i > 0; i--) {
    const p = steps[i]?.parameters;
    const name = p?.r ?? p?.w;
    if (typeof name === "string") return name;
  }
  return Object.keys(statuses(steps[0]))[0] ?? "";
}

const describe = (step: TraceStep) =>
  step.action === "Init" ? "Initial state" : `${step.action}(${Object.values(step.parameters).map(show).join(", ")})`.replace("()", "");

export function Counterexamples() {
  const lab = useApi<LabCase[]>("/lab");
  const workflows = useApi<Workflow[]>("/workflows");
  const [name, setName] = useState("UnboundApproval");
  const [index, setIndex] = useState<number | null>(null);
  const item = lab.data?.find((c) => c.name === name);
  const workflow = workflows.data?.find((w) => w.key === item?.workflow);
  const steps = item?.result?.trace ?? [];
  const last = steps.length - 1;
  const at = Math.min(index ?? last, last);
  const step = steps[at];
  const who = subject(steps, at);
  const from = statuses(steps[at - 1])[who];
  const to = statuses(step)[who];
  const violated = item?.result?.violated_property;
  const final = at === last;
  const visited = steps.slice(1, at + 1).map((s, i): [string, string] => [
    statuses(steps[i])[who] ?? "none", statuses(s)[who] ?? "none",
  ]);
  return (
    <Page
      title="Counterexample explorer"
      intro="Models that are wrong on purpose. TLC finds the shortest way into trouble; step through what it found."
    >
      {!lab.data || !workflow || !item ? <Loading error={lab.error ?? workflows.error} /> : (
        <div className="grid items-start gap-6 xl:grid-cols-[250px_1fr]">
          <nav aria-label="Faulty models" className="space-y-4">
            {Object.entries(WORKFLOW_NAMES).map(([key, title]) => (
              <div key={key}>
                <p className="mb-1 text-sm text-dim">{title}</p>
                <ul>
                  {lab.data?.filter((c) => c.workflow === key).map((c) => (
                    <li key={c.name}>
                      <button
                        type="button" aria-current={c.name === name}
                        onClick={() => { setName(c.name); setIndex(null); }}
                        className={`w-full rounded-md px-2 py-1 text-left font-mono text-sm break-words ${c.name === name ? "bg-raised text-ink" : "text-dim hover:text-ink"}`}
                      >
                        {c.name}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>
          <div className="min-w-0 space-y-6">
            <Panel>
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-4 py-3">
                <div className="min-w-0">
                  <h2 className="text-lg font-medium">{item.defect}</h2>
                  <p className="text-dim">{item.explanation}</p>
                </div>
                {violated ? <Badge tone="no">{violated} violated</Badge> : <Badge tone="wait">No violation: masked</Badge>}
              </div>
              {step ? (
                <>
                  <div className="flex items-center gap-3 px-4 py-3">
                    <button type="button" className="button px-2" aria-label="Previous step" disabled={at === 0} onClick={() => setIndex(at - 1)}><ChevronLeft size={18} /></button>
                    <input
                      type="range" min={0} max={last} value={at} aria-label="Step" className="flex-1 accent-violet"
                      aria-valuetext={`Step ${at + 1} of ${steps.length}: ${describe(step)}`}
                      onChange={(e) => setIndex(Number(e.target.value))}
                    />
                    <button type="button" className="button px-2" aria-label="Next step" disabled={final} onClick={() => setIndex(at + 1)}><ChevronRight size={18} /></button>
                    <span className="text-sm whitespace-nowrap tabular-nums text-dim">State {at + 1} of {steps.length}</span>
                  </div>
                  <StateMachine
                    workflow={workflow} current={to} visited={visited}
                    highlight={from && to ? { edge: [from, to], bad: final && Boolean(violated) } : undefined}
                  />
                  <MachineLegend />
                </>
              ) : (
                <p className="p-4">
                  TLC explored all {item.result?.distinct_states ?? "?"} states and found nothing wrong, although the guard
                  is faulty. A second guard hides the defect.
                </p>
              )}
            </Panel>
            <div className="grid items-start gap-6 2xl:grid-cols-2">
              {step && (
                <Panel title={describe(step)} aside={<span className="font-mono text-sm text-dim">{who}</span>}>
                  <StateDiff before={steps[at - 1]?.state ?? null} after={step.state} onlyChanges={at > 0} />
                  {final && violated && (
                    <p role="note" className="border-t border-no/40 bg-no/10 px-4 py-3">
                      {item.result?.loop
                        ? `From here the behaviour never reaches the goal (${item.result.loop}), so ${violated} fails.`
                        : `This state violates ${violated}.`}
                    </p>
                  )}
                </Panel>
              )}
              <Panel title="The faulty model">
                <p className="border-b border-line px-4 py-3 text-dim">{item.assumption}</p>
                <pre className="overflow-x-auto p-4 font-mono text-[13px] leading-5">{highlight(item.source)}</pre>
              </Panel>
            </div>
          </div>
        </div>
      )}
    </Page>
  );
}
