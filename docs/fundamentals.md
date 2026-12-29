# Formal methods fundamentals

Everything on this page is explained with the refund workflow: an agent proposes refunds, large ones
need a human reviewer, and there is a budget.

## The vocabulary

**State variable.** One piece of information that can change. `status[r]`, `spent` and `ttl[r]` are
state variables. A *state* gives every variable one value.

**Action.** A possible step, written as a formula about the state before and the state after. The
prime mark means "after": `spent' = spent + 3`. An action has *guards* (conditions on the state
before) and *effects* (the new values).

**Specification.** The initial states plus all allowed steps. It describes every behaviour the system
may have, not one run.

**Invariant.** A statement that is true in every reachable state. "The total never exceeds the
budget" is an invariant.

**Safety.** Something bad never happens. If a safety property is violated, a finite trace shows it.
Invariants are the most common safety properties. `ValidTransitions` is one that looks at pairs of
states.

**Liveness.** Something good eventually happens. "Every created refund reaches a terminal state." No
finite trace can refute it, because the good thing might still come. A counterexample is an endless
behaviour, usually a loop or a standstill.

**Fairness.** An assumption that a step which stays possible is eventually taken. Without it, "nothing
ever happens again" is a legal behaviour, and almost no liveness property holds. Fairness is a claim
about the environment and has to be justified.

**Temporal property.** A statement about whole behaviours. `[]P` means "always P". `P ~> Q` means
"whenever P holds, Q holds then or later".

**State space.** All reachable states and the steps between them. TLC builds it breadth first.
*State-space explosion* is the reason why models are small: each additional concurrent request
multiplies the number of states.

**Counterexample.** A concrete behaviour that breaks a property. It is the most useful output of a
model checker, because it can be read and argued about.

**SAT and UNSAT.** An SMT solver such as Z3 searches for values that make a formula true. SAT means
such values exist, UNSAT means none exist, and *unknown* means that the solver gave up. To prove a
statement, ask for a violation and hope for UNSAT.

**Runtime verification.** Checking the running system instead of a model, one step at a time.
PlanProof checks *before* the step, so it can prevent it.

## How to formally verify an AI agent workflow

1. **Separate the agent from the workflow.** You cannot specify what a language model will say. You can
   specify what happens to its proposals. PlanProof treats the agent as an adversary that may propose
   any action at any time.
2. **List what must never happen**, in one sentence each, before writing any model. Those sentences
   become the invariants.
3. **Model states and actions.** Include the unpleasant ones: rejection, expiry, failure, changed
   arguments, two requests at once.
4. **Store evidence.** At the moment of a protected action, copy what justified it. Invariants then
   judge the evidence, so a wrong guard cannot hide itself.
5. **Check a small model completely.** Two requests and four possible arguments already expose races,
   replays and swapped arguments.
6. **Break the model on purpose.** A property that never fails may be vacuous. See the
   [counterexample laboratory](counterexamples.md).
7. **Enforce the same rules at runtime**, at the only place that can cause the effect.
8. **Connect the two.** Compare the enforcement with the model, step by step, and write down
   [what remains unproved](limitations.md).

## Four different claims

They are easy to confuse, and only the first three are made here.

| Claim | How PlanProof supports it |
|---|---|
| *The formal model is verified* | TLC explored all states of finite configurations; Z3 proves the safety invariants of the runtime encoding inductively |
| *The runtime monitor is tested* | Unit tests, random operation sequences, concurrency tests |
| *Implementation and model correspond* | Traceability matrix and an edge-by-edge comparison with TLC's graph |
| *The implementation is formally proved* | **Not claimed.** This would need a verified implementation, for example in Dafny or Coq, including the database layer |
