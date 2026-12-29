import type { ReactNode } from "react";
import { Link } from "react-router";
import { Badge, Loading, Page, Panel, Verdict, WORKFLOW_NAMES } from "../components/ui";
import { type LoggedDecision, type Overview as Data, type WorkflowKey, useApi } from "../lib/api";
import { ms, number, words } from "../lib/format";

function Layer(props: { question: string; answer: ReactNode; detail: string; to: string }) {
  return (
    <Link to={props.to} className="block bg-panel p-4 hover:bg-raised">
      <p className="text-sm text-dim">{props.question}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{props.answer}</p>
      <p className="mt-1 text-sm text-dim">{props.detail}</p>
    </Link>
  );
}

export function Overview() {
  const { data, error } = useApi<Data>("/overview");
  const { data: blocked } = useApi<LoggedDecision[]>("/decisions?allowed=false&limit=6");
  return (
    <Page
      title="Overview"
      intro="What has been checked about the three modelled workflows, and what the runtime monitor has decided so far."
    >
      {!data ? (
        <Loading error={error} />
      ) : (
        <div className="space-y-6">
          <div className="grid gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-2 xl:grid-cols-4">
            <Layer
              to="/model-checking"
              question="Do the finite models hold?"
              answer={`${data.properties.filter((p) => p.verified).length} of ${data.properties.length}`}
              detail={`properties verified by TLC in ${data.models.filter((m) => m.status === "passed").length} of ${data.models.length} models`}
            />
            <Layer
              to="/traceability"
              question="Do the runtime rules preserve them?"
              answer={data.proofs ? `${data.proofs.proved} of ${data.proofs.total}` : "Not run"}
              detail="proof obligations discharged by Z3, for any amounts and any number of requests"
            />
            <Layer
              to="/traceability"
              question="Does the monitor match the model?"
              answer={data.conformance ? `${number(data.conformance.mismatches)} mismatches` : "Not run"}
              detail={data.conformance ? `in ${number(data.conformance.decisions)} compared decisions` : "run “planproof conform”"}
            />
            <Layer
              to="/counterexamples"
              question="Would mistakes be noticed?"
              answer={`${data.lab.refuted} of ${data.lab.total}`}
              detail="faulty variants refuted by TLC; the rest is documented as masked"
            />
          </div>

          <div className="grid gap-6 xl:grid-cols-[3fr_2fr]">
            <Panel
              title="Recently blocked"
              aside={<Link to="/monitor" className="text-sm text-violet hover:underline">All decisions</Link>}
            >
              <ul className="divide-y divide-line/60">
                {blocked?.map((d) => (
                  <li key={d.seq} className="px-4 py-2.5">
                    <p className="flex flex-wrap items-center gap-2">
                      <Verdict allowed={false} />
                      <span className="font-mono text-sm">{d.actor}</span>
                      <span className="text-dim">proposed</span>
                      <span className="font-medium">{words(d.action)}</span>
                      {d.request && <span className="font-mono text-sm text-dim">{d.request}</span>}
                    </p>
                    <p className="mt-0.5 text-sm text-dim">{d.explanation}</p>
                  </li>
                ))}
                {blocked?.length === 0 && <li className="px-4 py-3 text-dim">Nothing has been blocked yet.</li>}
              </ul>
            </Panel>
            <Panel title="Runtime monitor">
              <dl className="divide-y divide-line/60">
                {[
                  ["Decisions", number(data.runtime.decisions)],
                  ["Allowed", number(data.runtime.allowed)],
                  ["Blocked", number(data.runtime.blocked)],
                  ["Median verification time", ms(data.runtime.latency_median_ms)],
                  ["95th percentile", ms(data.runtime.latency_p95_ms)],
                ].map(([name, value]) => (
                  <div key={name} className="flex justify-between px-4 py-2.5">
                    <dt className="text-dim">{name}</dt>
                    <dd className="font-medium tabular-nums">{value}</dd>
                  </div>
                ))}
              </dl>
              <p className="border-t border-line px-4 py-2.5 text-sm text-dim">
                Times come from this database. The controlled measurement is on the benchmarks page.
              </p>
            </Panel>
          </div>

          <Panel title="Properties">
            <div className="grid gap-px bg-line lg:grid-cols-3">
              {(Object.keys(WORKFLOW_NAMES) as WorkflowKey[]).map((key) => (
                <div key={key} className="bg-panel p-4">
                  <h3 className="mb-2 font-medium">{WORKFLOW_NAMES[key]}</h3>
                  <ul className="space-y-1.5">
                    {data.properties.filter((p) => p.workflow === key).map((p) => (
                      <li key={p.name} className="flex items-start justify-between gap-2" title={p.description}>
                        <span className="min-w-0 font-mono text-sm break-words">{p.name}</span>
                        <Badge tone={p.verified ? "ok" : "no"}>{p.verified ? p.kind : "not verified"}</Badge>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
            <p className="border-t border-line px-4 py-2.5 text-sm text-dim">
              Verified means: TLC found no violation in the listed finite models. Liveness also depends on the
              fairness assumptions in the specification. The agent, the Python
              code and the policy itself are not proved.
            </p>
          </Panel>
        </div>
      )}
    </Page>
  );
}
