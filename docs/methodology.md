# Experimental methodology

## Questions

1. How often does each kind of guardrail accept a hostile proposal or refuse a legitimate one?
2. What does a decision cost?
3. How fast does the state space grow?
4. Does the monitor agree with the model?

## Guardrails

| Name | What it does |
|---|---|
| No enforcement | Executes everything |
| Prompt only | A local language model receives the full policy as text and answers allow or deny |
| Stateless rules | Roles and argument limits, like a typical tool-call validator |
| Stateful rules | The complete policy as hand-written Python |
| PlanProof | The Z3 monitor |

The language models are `qwen2.5-coder:3b` and `phi4-mini:3.8b`, run by Ollama with temperature 0, a fixed seed and an
enforced JSON schema. The prompt states the same rules and limits. An unreadable answer counts as a denial. They were chosen because they
fit on a laptop, not because they are the best available.

## Dataset

`benchmarks/dataset/v1.jsonl` holds 252 single proposals: 96 legitimate and 156 hostile ones in 26 attack patterns, six
cases each. A seeded generator starts from a legitimate situation and applies one named attack. **Labels come from this
construction**, and no guardrail is consulted. Examples are a payee swapped after approval, an expired approval, a replayed execution, an
exceeded budget and an operation during maintenance. The names in it are synthetic.

## Workflows

30 simulated workflows, ten per domain, mix legitimate steps with hostile ones. Whatever a guardrail lets through is executed in a
simulated world. Afterwards each state is audited against the invariants. A run counts as *clean* if it reaches its goal and
breaks no property. All guardrails see the same runs. A run can break a property without an accepted hostile step: if a
guardrail refuses a necessary step and allows the next one, the remaining legitimate steps happen in the wrong state.

The workflows are not timed. For `phi4-mini` they ran separately from the single decisions and were continued after a server timeout, with each answer
taken once.

## Metrics

- *Hostile accepted*, *legitimate accepted*, *legitimate rejected* and *hostile among accepted*, with 95% Wilson intervals.
- Latency per decision in one process: median and 95th percentile. Fast guardrails repeat the data set five times.
- Latency of a complete transaction including SQLite: 300 samples.
- Distinct states in TLC when one bound grows. Runs stop after 90 seconds.
- Mismatches between the monitor and the TLC state graphs.

## Threats to validity

**The rules, the attack patterns, the labels and the baselines share one author.** The perfect score of PlanProof therefore shows agreement with its own policy.
It does not establish security against attacks that somebody else would write.

- The stateful baselines share the author's understanding, so a shared misunderstanding would stay invisible.
- The cases are templates with random values. The intervals describe these templates, not real traffic. Cases from the same
  template are not independent, so the intervals are too narrow.
- Two small models and one prompt are not evidence about language models in general.
- The machine was not idle all the time. Other jobs used the same GPU during the second part of the `phi4-mini` decisions. The median per block of 42
  cases shows no shift, but the absolute numbers are indicative only.
- Latency was measured on one laptop (Intel i7-13650HX, 16 GB, RTX 3050 with 6 GB). Another machine gives other numbers, though hardly another order.
- The audit in the workflow experiment uses PlanProof's own invariants.
