# Learning guide

Work through the parts in order. Each one ends with a checkpoint. Try it before you open the answer.

## 1. Propositional logic

Statements are true or false and are combined with and, or, not and implies. `A => B` is false only if A is true and B is false.
`ApprovalRequired` is an implication: *needed approval* implies *has an approver*. For a refund of 45 the left side is false, so the
implication holds without saying anything about approvals.

## 2. Predicate logic

Quantifiers range over things: `\A r \in Requests : P(r)` and `\E a \in Actors : Q(a)`. TLC evaluates them over finite sets. Z3 reasons about
unbounded integers, and PlanProof avoids quantifiers there by proving a statement for one arbitrary request `i` and one arbitrary other
request `j`.

## 3. State machines

A state machine has states, an initial state and transitions. The lifecycle graph shows only `status`. The real state also contains amounts,
approvals and lifetimes, so one box in the diagram stands for many states.

## 4. Temporal logic

`[]P`: always. `<>P`: at some point. `P ~> Q`: whenever P, then Q now or later. A formula is judged on a whole behaviour.

**Checkpoint: safety or liveness?** "An approval is never used after it expired" and "every request ends".

??? success "Answer"
    The first is safety: one bad step refutes it. The second is liveness: no finite prefix refutes it, because the request might still end.

## 5. Specifications

A specification says which behaviours are allowed. `Init` describes the start and `Next` every step. It is not a program: there is no order inside
an action, and each variable needs a new value or `UNCHANGED`.

## 6. Invariants

An invariant holds in each reachable state. An **inductive** invariant is stronger: it holds initially, and each step from *any* state that satisfies it
leads to a state that satisfies it. TLC needs only the first kind, Z3 needs the second.

**Checkpoint: write an invariant.** "A completed refund was executed." Write it in TLA+ and in the Python definition.

??? success "Answer"
    TLA+: `CompletedWasExecuted == \A r \in Requests : status[r] = "completed" => exec[r].count = 1`

    Python: `Invariant("completed_was_executed", lambda s, c: implies(s.status == STATUS.completed, s.exec_count == 1), "...")`

    Is it inductive? Together with the existing lemma about the execution counter, yes. Run `planproof prove` to check.

## 7. Model checking

TLC visits every reachable state of a finite instance. The result is complete for that instance and silent about every other one.

**Checkpoint: predict a counterexample.** In a copy of the refund model, let `Amend` also copy the new arguments into `approval[r].args`. Which property
fails, and how long is the trace?

??? success "Answer"
    None of the existing invariants fails! The evidence then claims that the reviewer approved the new arguments, so `ApprovalBinding` compares two
    equal values. The lesson: invariants trust the evidence. An additional property is needed, for example that `approval` changes only in an `Approve`
    step: `[][\A r \in Requests : approval'[r] # approval[r] => status[r] = "pending" /\ status'[r] = "approved"]_vars`

**Checkpoint: modify a transition.** Remove `/\ a = tech[w]` from `StartWork` in a copy of the maintenance model. Does a property fail?

??? success "Answer"
    No. The technician named in the order is still the one who is compared with the inspector, although somebody else now does the work. The
    guard serves a rule that no property expresses. The guard ablation reports such guards as "not individually necessary".

## 8. State-space explosion

Each additional request multiplies the number of states. The [measured growth](results.md) shows it. Countermeasures: fewer values, smaller bounds,
symmetry, abstraction, or a proof by induction that does not enumerate states.

## 9. Fairness

Weak fairness of A: if A stays enabled forever, it is eventually taken. `WF_vars(Tick)` says that time passes. Always ask whether the assumption is
believable. "The engine keeps running" is; "the reviewer always answers" is not.

## 10. SMT solving

SAT solvers handle true and false. SMT solvers such as Z3 add theories, for example integers. PlanProof uses integers, Booleans and equality.

**SAT and UNSAT.** The meaning depends on the question.

| Question to the solver | SAT | UNSAT |
|---|---|---|
| Can this action happen in this state? | Yes, and here is the next state | No, a guard is false |
| Can this action break an invariant? | Yes: a counterexample | No: proved |

**Checkpoint: interpret solver output.** Query 1 returns `sat` and query 2 returns `unknown`. What does the monitor do?

??? success "Answer"
    It denies with the outcome `solver_unknown`. "No answer" is not evidence of safety.

**Checkpoint: modify a Z3 constraint.** In `workflows/refund.py`, change `s.ttl > 0` to `s.ttl >= 0` in the guard `approval_fresh`. What do `planproof prove`
and `planproof conform` report?

??? success "Answer"
    The proof `step(begin_execute)` is refuted, with an execution at lifetime 0 as counterexample.

    `MCRefund_small` then has 4 mismatches in 20,046 decisions, fewer than most people expect. For sensitive refunds the second query still
    denies the step, because the invariant `expired_approval_never_used` would break. The mismatches are refunds that were amended to a small
    amount after the approval. Small amounts need no approval, so no invariant objects, but the model does not allow the step.
    The two kinds of checks find different things.

## 11. Counterexamples

Read from the end: which property is false in the last state, which step caused it, and which assumption allowed that step?
See the [analysis of all 17 variants](counterexamples.md).

## 12. Runtime verification

A monitor sees one execution. It cannot find a design error in advance, but it applies to the real values. Safety can be enforced by refusing a step. Liveness
cannot be enforced this way.

**Checkpoint: the gap.** All TLC runs pass, all proofs pass, and a refund is still paid twice. Name three possible reasons.

??? success "Answer"
    A bug outside the formulas, for example in the transaction code. A tool that pays twice for one call. An agent with direct access to the payment
    provider. All of them lie outside the verified model.

---

## 40 interview questions

### Basics

**1. What does PlanProof verify?** Selected safety and liveness properties of three workflow models, and the safety of the runtime rules. Not the agent.

**2. Why is the agent modelled as an adversary?** Its behaviour cannot be specified. If the properties hold for every order of proposals, they hold for this
agent as well.

**3. What is a state?** One value for every variable, including amounts, approvals and lifetimes.

**4. What is the difference between a guard and an invariant?** A guard decides whether a step may happen. An invariant is a claim about all reachable states.

**5. Why do the invariants not use the guard operators?** A faulty guard would then weaken its own check.

**6. What is evidence in this model?** A copy of actor, arguments, approval and lifetime, taken when the protected action happens.

**7. What is safety, and what is liveness?** Nothing bad ever happens; something good eventually happens. A finite trace can refute only the first.

**8. What does `UNCHANGED` do?** It fixes the next value of a variable. Without it, that value would be arbitrary.

### TLA+ and TLC

**9. What does `[][Next]_vars` mean?** Every step is a `Next` step or leaves all variables unchanged.

**10. Why allow steps that change nothing?** They make specifications composable and are the reason why liveness needs fairness.

**11. What is weak fairness?** If an action stays enabled, it eventually happens.

**12. Why is there no fairness for reviewers?** People may never answer. Assuming otherwise would prove something false about the real process.

**13. How do requests terminate anyway?** The window expires, because time passes and the engine runs.

**14. How do you know that TLC explored everything?** The log shows zero states left on the queue.

**15. Why are the models so small?** The state space multiplies with each request. Many design errors need only one or two.

**16. What is the `Terminated` action for?** It marks intended ends, so that every other dead end is reported as a deadlock.

**17. Why count down instead of storing timestamps?** Timestamps grow forever and make the state space infinite.

**18. What does the variant `MaskedRevival` teach?** A redundant guard can hide a defect. No counterexample does not mean no mistake.

**19. Which defect can only a liveness property find?** `ForgottenLapse`. Every single state is acceptable, but access never ends.

**20. What is a vacuous property?** One that holds because its condition never occurs. The laboratory and the `enabled` obligations guard against it.

### Z3 and proofs

**21. Why two queries?** The first shows that the step is possible and computes the next state. The second shows that it is harmless.

**22. What happens on `unknown`?** Denial.

**23. What is an inductive invariant?** It holds at the start, and every step preserves it, from any state that satisfies it.

**24. Why are lemmas needed?** Induction starts from arbitrary states. Lemmas exclude those that can never occur.

**25. What is the interference obligation?** An action on one request must not break the invariants of another. It covers any number of requests.

**26. Why is that enough for any number?** The invariants speak about single requests and the shared total. Two arbitrary representatives cover each pair.

**27. What does TLC show that the proofs do not?** Liveness, and that `spent` equals the sum of all executed amounts.

**28. What do the proofs show that TLC does not?** Safety for all amounts, limits and numbers of requests.

**29. What is guard ablation?** Remove one guard, repeat the proofs, and see what breaks. It links guards to properties.

**30. Is Z3 overkill for the runtime check?** For the decision alone, yes. Hand-written rules are as accurate here and faster. The gain is one definition that is
both executed and proved.

### Runtime

**31. How are races prevented?** The write lock is taken before the state is read, and it is held until the result is committed.

**32. Why does the tool run after the commit?** Otherwise a crash could leave a payment without a record, and a retry would pay twice.

**33. What does at most once cost?** A crash between commit and tool leaves an unfinished request that needs a person.

**34. Why must a reviewer send a version?** So that the approval covers what they saw, and not what the request became.

**35. What if the clock is set back?** The store remembers the highest time it has seen, so expired approvals stay expired.

**36. How is the monitor compared with the model?** For each compared state, every action with every parameter must be allowed exactly when TLC has that step, with the same
result.

### Judgement

**37. Is the implementation formally proved?** No. The rules are proved, and their connection to the model is tested. The Python code, SQLite and Z3 are trusted.

**38. What is the weakest point of the evaluation?** One person wrote the rules, the attacks and the baselines.

**39. When would you not use this approach?** For simple rules without shared state or timing, or when nobody can state the properties.

**40. What would you do next?** Crash recovery, authentication, and validating recorded runs against the TLA+ module.
