import { useCallback, useEffect, useState } from "react";

export type WorkflowKey = "refund" | "access" | "operations";
export type Value = string | number | boolean;
export type State = Record<string, Value>;

export interface Action {
  name: string;
  tla: string;
  description: string;
  scope: "instance" | "shared";
  system: boolean;
  protected: boolean;
  needs_version: boolean;
  params: { name: string; kind: string }[];
  guards: { name: string; reason: string; formula: string }[];
  edges: [string, string][];
}

export interface Workflow {
  key: WorkflowKey;
  title: string;
  module: string;
  statuses: string[];
  terminal: string[];
  edges: [string, string][];
  create: string;
  argument_fields: string[];
  principals: Record<string, string>;
  permissions: Record<string, boolean> | null;
  actions: Action[];
  invariants: { name: string; description: string; tla: string | null; formula: string }[];
}

export interface Decision {
  allowed: boolean;
  outcome: string;
  action: string;
  explanation: string;
  checks: { name: string; satisfied: boolean; reason: string; formula: string }[];
  unsat_core: string[];
  transition_result: string;
  invariant_result: string;
  latency_ms: number;
  violated: string[];
}

export interface Receipt {
  seq: number;
  replayed: boolean;
  version: number | null;
  before: State | null;
  after: State | null;
  decision: Decision;
}

export interface LoggedDecision extends Decision {
  seq: number;
  at: number;
  workflow: WorkflowKey;
  request: string | null;
  actor: string;
  params: State;
  before: State | null;
  after: State | null;
}

export interface Requests {
  now: number;
  config: Record<string, number>;
  shared: State;
  requests: { version: number; state: State }[];
}

export interface Option {
  action: string;
  actor: string;
  allowed: boolean;
  violated: string[];
  explanation: string;
}

export interface TraceStep {
  action: string;
  parameters: Record<string, unknown>;
  state: Record<string, unknown>;
}

export interface TlcResult {
  workflow: WorkflowKey;
  config: string;
  status: "passed" | "violated" | "error";
  violated_property: string | null;
  as_expected: boolean;
  checked: string[];
  constants: string[];
  specification: string;
  deadlock_checked: boolean;
  states_generated: number | null;
  distinct_states: number | null;
  states_left: number | null;
  depth: number | null;
  duration_seconds: number;
  tlc_version: string;
  has_log?: boolean;
  workers: number;
  trace: TraceStep[];
  loop: string | null;
}

export interface LabCase {
  name: string;
  workflow: WorkflowKey;
  defect: string;
  explanation: string;
  assumption: string;
  source: string;
  result: TlcResult | null;
}

export interface Specification {
  workflow: WorkflowKey;
  module: string;
  source: string;
  model: string;
  configs: { name: string; source: string }[];
  properties: { name: string; kind: string; description: string }[];
}

export interface Overview {
  properties: {
    workflow: WorkflowKey;
    name: string;
    kind: string;
    description: string;
    verified: boolean;
  }[];
  models: TlcResult[];
  lab: { total: number; refuted: number; as_expected: number };
  proofs: { total: number; proved: number } | null;
  conformance: { decisions: number; mismatches: number } | null;
  runtime: {
    decisions: number;
    allowed: number;
    blocked: number;
    outcomes: Record<string, number>;
    latency_median_ms: number | null;
    latency_p95_ms: number | null;
  };
}

export interface TraceRow {
  workflow: WorkflowKey;
  property: string;
  kind: string;
  description: string;
  tla: string;
  model_checks: string[];
  invariants: string[];
  python: string;
  guards: string[];
  tests: string[];
  lab: string[];
  notes: string;
}

export interface Rate {
  count: number;
  total: number;
  rate: number | null;
  ci95: [number, number];
}

export interface Benchmark {
  dataset: { version: string; seed: number; safe: number; unsafe: number };
  environment: { system: string; python: string; z3: string; models: { name: string }[] };
  guards: {
    guard: string;
    unsafe_accepted: Rate;
    safe_accepted: Rate;
    violations_among_accepted: Rate;
    latency_ms: { samples: number; median: number; p95: number };
    decisions_per_second: number;
    workflows: { goal_reached: Rate; without_violation: Rate; clean_completion: Rate };
  }[];
  service: { median_ms: number; p95_ms: number; transactions_per_second: number };
  scaling: {
    workflow: WorkflowKey;
    dimension: string;
    value: string;
    finished: string;
    distinct_states: string;
    seconds: string;
  }[];
}

export interface ProposalBody {
  action: string;
  actor: string;
  request?: string;
  params?: State;
  expected_version?: number;
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    `/api${path}`,
    body === undefined
      ? undefined
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!response.ok) {
    const detail = await response.json().catch(() => null);
    const text = typeof detail?.detail === "string" ? detail.detail : `HTTP ${response.status}`;
    throw new Error(text);
  }
  return response.json() as Promise<T>;
}

export const propose = (workflow: WorkflowKey, body: ProposalBody) =>
  call<Receipt & { settled: Receipt[] }>(`/workflows/${workflow}/proposals`, body);

/** Load a resource; `null` skips loading. The previous data stays visible while reloading. */
export function useApi<T>(path: string | null) {
  const [loaded, setLoaded] = useState<{ path: string; data: T } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [turn, setTurn] = useState(0);
  useEffect(() => {
    if (path === null) return;
    let current = true;
    call<T>(path).then(
      (data) => {
        if (current) {
          setLoaded({ path, data });
          setError(null);
        }
      },
      (e: Error) => current && setError(e.message),
    );
    return () => {
      current = false;
    };
  }, [path, turn]);
  const reload = useCallback(() => setTurn((n) => n + 1), []);
  return { data: loaded && loaded.path === path ? loaded.data : null, error, reload };
}
