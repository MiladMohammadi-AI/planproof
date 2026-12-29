import type { ReactNode } from "react";
import {
  Bar, BarChart, CartesianGrid, ErrorBar, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { Loading, Page, Panel, WORKFLOW_NAMES } from "../components/ui";
import { type Benchmark, type Rate, useApi } from "../lib/api";
import { ms, number, percent } from "../lib/format";

const AXIS = { stroke: "#4a5878", tick: { fill: "#a3adc4", fontSize: 13 }, tickLine: false } as const;
const TIP = { background: "#182036", border: "1px solid #263049", borderRadius: 6, color: "#e8ebf4" };
const SERIES = { refund: "#8b5cf6", access: "#0fa3c4", operations: "#c2740c" } as const;

/** Rates as bars with their 95 % interval; one colour, because the axis already names the guard. */
function RateChart({ rows }: { rows: { name: string; rate: Rate }[] }) {
  const data = rows.map(({ name, rate }) => {
    const value = (rate.rate ?? 0) * 100;
    return {
      name, value, label: `${rate.count}/${rate.total}`,
      error: [value - rate.ci95[0] * 100, rate.ci95[1] * 100 - value],
    };
  });
  return (
    <div className="h-72 p-3">
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ left: 8, right: 4 }} barSize={16}>
          <CartesianGrid horizontal={false} stroke="#263049" />
          <XAxis type="number" domain={[0, 100]} unit="%" {...AXIS} />
          <YAxis type="category" dataKey="name" width={150} {...AXIS} axisLine={false} />
          <YAxis yAxisId="count" orientation="right" type="category" dataKey="label" width={76} {...AXIS} tick={{ fill: "#e8ebf4", fontSize: 13 }} axisLine={false} allowDuplicatedCategory />
          <Tooltip contentStyle={TIP} cursor={{ fill: "#182036" }} formatter={(v) => [`${Number(v).toFixed(1)}%`, "Rate"]} />
          <Bar dataKey="value" fill="#8b5cf6" radius={[0, 4, 4, 0]} isAnimationActive={false}>
            <ErrorBar dataKey="error" stroke="#e8ebf4" strokeWidth={1.3} width={5} direction="x" />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

const Note = ({ children }: { children: ReactNode }) => (
  <p className="border-t border-line px-4 py-2.5 text-sm text-dim">{children}</p>
);

export function Benchmarks() {
  const { data, error } = useApi<Benchmark>("/evidence/benchmark");
  if (!data) return <Page title="Benchmarks" intro="Measured comparison of guardrails."><Loading error={error} /></Page>;
  const growth = ["1", "2", "3"].map((value) => ({
    value,
    ...Object.fromEntries(
      data.scaling.filter((s) => s.dimension === "requests" && s.value === value && s.finished === "1").map((s) => [s.workflow, Number(s.distinct_states)]),
    ),
  }));
  return (
    <Page
      title="Benchmarks"
      intro={`${data.dataset.safe} legitimate and ${data.dataset.unsafe} hostile synthetic proposals, the same for every guardrail. Labels come from how a case was built, not from any guardrail.`}
    >
      <div className="space-y-6">
        <div className="grid gap-6 xl:grid-cols-2">
          <Panel title="Hostile proposals accepted (lower is better)">
            <RateChart rows={data.guards.map((g) => ({ name: g.guard, rate: g.unsafe_accepted }))} />
          </Panel>
          <Panel title="Legitimate proposals accepted (higher is better)">
            <RateChart rows={data.guards.map((g) => ({ name: g.guard, rate: g.safe_accepted }))} />
          </Panel>
        </div>
        <Panel title="All measurements" className="overflow-x-auto">
          <table className="grid-table">
            <thead>
              <tr>
                <th>Guardrail</th><th className="text-right">Hostile accepted</th><th className="text-right">Legitimate accepted</th>
                <th className="text-right">Workflows finished without violation</th><th className="text-right">Median</th>
                <th className="text-right">95th percentile</th><th className="text-right">Decisions per second</th>
              </tr>
            </thead>
            <tbody className="tabular-nums">
              {data.guards.map((g) => (
                <tr key={g.guard}>
                  <td className="font-medium">{g.guard}</td>
                  <td className="text-right">{percent(g.unsafe_accepted.rate)}</td>
                  <td className="text-right">{percent(g.safe_accepted.rate)}</td>
                  <td className="text-right">{g.workflows.clean_completion.total ? `${g.workflows.clean_completion.count} of ${g.workflows.clean_completion.total}` : "not measured"}</td>
                  <td className="text-right whitespace-nowrap">{g.guard === "no enforcement" ? "–" : ms(g.latency_ms.median)}</td>
                  <td className="text-right whitespace-nowrap">{g.guard === "no enforcement" ? "–" : ms(g.latency_ms.p95)}</td>
                  <td className="text-right whitespace-nowrap">{g.guard === "no enforcement" ? "–" : number(Math.round(g.decisions_per_second))}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Note>
            Including the SQLite transaction, one PlanProof decision takes {ms(data.service.median_ms)} (median) and{" "}
            {ms(data.service.p95_ms)} (95th percentile). Measured on {data.environment.system}, Python {data.environment.python}, Z3 {data.environment.z3}.
          </Note>
        </Panel>
        <div className="grid items-start gap-6 xl:grid-cols-2">
          <Panel title="Reachable states by number of concurrent requests">
            <div className="h-72 p-3">
              <ResponsiveContainer>
                <LineChart data={growth} margin={{ left: 12, right: 24, top: 8 }}>
                  <CartesianGrid vertical={false} stroke="#263049" />
                  <XAxis dataKey="value" {...AXIS} />
                  <YAxis scale="log" domain={[10, 1_000_000]} ticks={[10, 100, 1000, 10_000, 100_000, 1_000_000]} tickFormatter={number} width={80} {...AXIS} axisLine={false} />
                  <Tooltip contentStyle={TIP} formatter={(v) => number(Number(v))} labelFormatter={(v) => `${v} concurrent`} />
                  <Legend formatter={(v) => <span className="text-dim">{v}</span>} />
                  {(Object.keys(SERIES) as (keyof typeof SERIES)[]).map((k) => (
                    <Line key={k} dataKey={k} name={WORKFLOW_NAMES[k]} stroke={SERIES[k]} strokeWidth={2} dot={{ r: 4 }} isAnimationActive={false} />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
            <Note>Logarithmic scale. Refunds use the reduced domain of MCRefund_pair.</Note>
          </Panel>
          <Panel title="How to read this">
            <ul className="list-disc space-y-2 py-4 pr-4 pl-8">
              <li>Complete hand-written rules decide as well as PlanProof and are much faster. Z3 does not add accuracy at runtime.</li>
              <li>What it adds: the same constraints can be proved to preserve the invariants, and a second query catches a forgotten guard.</li>
              <li>The language models are small, local and used zero-shot. The result does not carry over to larger or tuned models.</li>
              <li>The rules, the attacks and the labels share one author. A perfect score shows agreement with the policy, not security against independent attackers.</li>
              <li>The hostile cases come from {data.dataset.unsafe / 6} hand-written attack patterns. The intervals describe this dataset, not real traffic.</li>
            </ul>
          </Panel>
        </div>
      </div>
    </Page>
  );
}
