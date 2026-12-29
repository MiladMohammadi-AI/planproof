# Interview guide

## 30 seconds

"AI agents propose actions, and sometimes the wrong ones. PlanProof does not try to verify the language model. It verifies the
workflow around it. I modelled three workflows in TLA+, checked them exhaustively with TLC, and proved with Z3 that the runtime rules
keep their safety invariants. Then I compared the running monitor with the model, state by state. If an agent changes the payee after a
human approved a refund, the action is refused, and the system can say which rule was violated."

## 2 minutes

1. **Problem.** A prompt is a request, not an enforcement mechanism. The risky part is the moment when a proposal becomes an effect.
2. **Model.** The agent is an adversary that may propose anything in any order. The model covers approvals, expiry, a shared budget, repeated
   execution and changed arguments.
3. **Checks.** TLC explores all states of small instances. I also built 17 faulty variants, because a property that never fails might be
   empty. TLC refutes 16. The last one hides behind a second guard, and I documented why.
4. **Enforcement.** Z3 answers two questions per proposal: is the step possible, and could it break an invariant? The decision, the new state and
   the log share one database transaction.
5. **Honest result.** Hand-written stateful rules are as accurate on my data set and faster. The advantage of the approach is the evidence about
   the rules, not a better score.

## 5 minutes, for a research audience

- **Question.** Which guarantees about an agentic system are possible if the agent is a black box?
- **Approach.** Shift the specification from the agent to the interface where proposals become effects. Safety becomes enforceable by refusal
  (Schneider's enforceable policies). Liveness is checked only in the model, with explicit fairness and without any assumption about human
  reviewers.
- **Three layers.** Explicit-state checking of bounded instances. Inductive proofs over an unbounded number of requests, split into a step and an
  interference obligation. Conformance between the monitor and the explored graph.
- **Two methodological points.** Invariants read recorded evidence and never reuse guards. Guard ablation shows which guard is necessary for which
  property, and it exposes guards that no property needs.
- **Threats.** Synthetic workflows, one author for rules and attacks, two small language models, and no proof about the Python code.
- **Not new.** Runtime enforcement for agents and verified policies exist in the literature. The contribution is a small, complete and reproducible
  example that shows where each guarantee ends.

## Discussion points for a PhD interview

1. How much of the gap between model and code could trace validation close, compared with a verified implementation?
2. Can properties be derived from policy documents, and who checks that the translation is right?
3. Symbolic model checking with Apalache would allow inductive proofs on the TLA+ side. What would then be left for the Z3 encoding?
4. How should a monitor treat information flow, for example an instruction hidden in a customer message? The current policy sees only structured
   proposals.
5. What is the right notion of liveness when a human is part of the loop?
6. How can a benchmark for guardrails avoid sharing its author's blind spots?

## Questions to expect, with short answers

**Why not only unit tests?** Tests sample orders of events. TLC enumerates them for the small model.

**Why not only TLC?** It cannot decide about real values at runtime, and it covers only finite instances.

**What was a mistake you found?** The first version of one faulty variant did not fail, because rejecting a refund also clears its lifetime. The
defect was real and masked. I kept both versions as an example.

**What would break it?** Direct access of the agent to the tool, a wrong policy, or a bug outside the formulas.
