import { Check, CircleDashed, X } from "lucide-react";
import type { ReactNode } from "react";
import type { Decision, WorkflowKey } from "../lib/api";
import { flatten, ms, words } from "../lib/format";

export const WORKFLOW_NAMES: Record<WorkflowKey, string> = {
  refund: "Refunds",
  access: "Access requests",
  operations: "Rig maintenance",
};

export function Page(props: { title: string; intro: string; tools?: ReactNode; children: ReactNode }) {
  return (
    <main className="mx-auto max-w-7xl px-4 py-7 sm:px-8">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{props.title}</h1>
          <p className="mt-1 max-w-[68ch] text-dim">{props.intro}</p>
        </div>
        {props.tools}
      </header>
      {props.children}
    </main>
  );
}

export function Panel(props: { title?: string; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`min-w-0 rounded-lg border border-line bg-panel ${props.className ?? ""}`}>
      {props.title && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5">
          <h2 className="font-medium">{props.title}</h2>
          {props.aside}
        </div>
      )}
      {props.children}
    </section>
  );
}

export function Loading({ error }: { error: string | null }) {
  return error ? (
    <p role="alert" className="rounded-lg border border-no/50 bg-panel p-4 text-no">
      Could not load this: {error}. Is the API running? Start it with “planproof serve”.
    </p>
  ) : (
    <p className="p-4 text-dim">Loading…</p>
  );
}

const TONES = {
  ok: "border-ok/40 text-ok",
  no: "border-no/40 text-no",
  wait: "border-wait/40 text-wait",
  plain: "border-line text-dim",
};

export function Badge({ tone, children }: { tone: keyof typeof TONES; children: ReactNode }) {
  const Icon = { ok: Check, no: X, wait: CircleDashed, plain: null }[tone];
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-xs font-medium whitespace-nowrap ${TONES[tone]}`}
    >
      {Icon && <Icon size={12} aria-hidden />}
      {children}
    </span>
  );
}

export const Verdict = ({ allowed }: { allowed: boolean }) => (
  <Badge tone={allowed ? "ok" : "no"}>{allowed ? "Allowed" : "Denied"}</Badge>
);

export function WorkflowPicker(props: { value: WorkflowKey; onChange: (key: WorkflowKey) => void }) {
  return (
    <div role="group" aria-label="Workflow" className="flex rounded-md border border-line bg-panel p-0.5">
      {(Object.keys(WORKFLOW_NAMES) as WorkflowKey[]).map((key) => (
        <button
          key={key}
          type="button"
          aria-pressed={props.value === key}
          onClick={() => props.onChange(key)}
          className={`rounded px-3 py-1 text-sm font-medium ${props.value === key ? "bg-raised text-ink" : "text-dim hover:text-ink"}`}
        >
          {WORKFLOW_NAMES[key]}
        </button>
      ))}
    </div>
  );
}

export function Labelled({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm text-dim">{label}</span>
      {children}
    </label>
  );
}

/** Show variables, with changed ones first and marked. */
export function StateDiff(props: {
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  onlyChanges?: boolean;
}) {
  const before = props.before ? flatten(props.before) : {};
  const after = props.after ? flatten(props.after) : before;
  const names = Object.keys({ ...before, ...after });
  const changed = names.filter((n) => props.before && before[n] !== after[n]);
  const rest = props.onlyChanges ? [] : names.filter((n) => !changed.includes(n));
  if (changed.length + rest.length === 0) return <p className="px-4 py-3 text-dim">No variable changes.</p>;
  return (
    <div className="overflow-x-auto">
      <table className="grid-table font-mono">
        <tbody>
          {[...changed, ...rest].map((name) => (
            <tr key={name} className={changed.includes(name) ? "bg-violet/10" : ""}>
              <td className="text-dim">{name}</td>
              <td>
                {changed.includes(name) && <span className="text-dim line-through">{before[name]}</span>}{" "}
                <span className={changed.includes(name) ? "text-ink" : "text-dim"}>{after[name]}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const QUERY = {
  sat: "satisfiable",
  unsat: "unsatisfiable",
  unknown: "no answer",
  not_run: "not needed",
} as Record<string, string>;

export function DecisionDetail({ decision }: { decision: Decision }) {
  return (
    <div>
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3">
        <Verdict allowed={decision.allowed} />
        <p className="min-w-0 flex-1">{decision.explanation}</p>
        <span className="font-mono text-sm text-dim">{ms(decision.latency_ms)}</span>
      </div>
      <dl className="grid gap-px border-b border-line bg-line sm:grid-cols-2">
        {[
          ["1. Is the transition enabled?", decision.transition_result, "sat"],
          ["2. Can the result break an invariant?", decision.invariant_result, "unsat"],
        ].map(([question, answer, good]) => (
          <div key={question} className="bg-panel px-4 py-2.5">
            <dt className="text-sm text-dim">{question}</dt>
            <dd className="font-mono">
              <span className={answer === good ? "text-ok" : answer === "not_run" ? "text-dim" : "text-no"}>
                {QUERY[answer ?? ""] ?? answer}
              </span>
            </dd>
          </div>
        ))}
      </dl>
      {decision.checks.length > 0 && (
        <ul className="divide-y divide-line/60">
          {decision.checks.map((c) => (
            <li key={c.name} className="flex gap-3 px-4 py-2">
              {c.satisfied ? (
                <Check size={17} className="mt-0.5 shrink-0 text-ok" aria-label="holds" />
              ) : (
                <X size={17} className="mt-0.5 shrink-0 text-no" aria-label="violated" />
              )}
              <div className="min-w-0">
                <p className={c.satisfied ? "text-dim" : "text-ink"}>
                  {c.satisfied ? words(c.name) : c.reason}
                </p>
                <code className="block text-xs break-words text-dim">{c.formula}</code>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
