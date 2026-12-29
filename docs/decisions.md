# Architecture decisions

**1. Model the workflow, not the agent.** A language model has no useful formal semantics. The agent is an
adversary in the model, so results do not depend on its behaviour. *Cost:* nothing is said about whether
its proposals make sense.

**2. Three descriptions of each policy.** TLA+ for design and liveness, Z3 for enforcement and proofs, plain
Python as an independent baseline. *Cost:* a rule change touches three files. *Benefit:* a mistake in one of
them shows up as a disagreement.

**3. Evidence variables.** Executions store what justified them, and invariants read only this evidence.
*Alternative:* invariants that repeat the guards, which would hold trivially.

**4. Approvals are bound to arguments, not to requests.** *Alternative:* resetting the approval on every
change. Binding is simpler to state, survives a harmless change back, and is what the reviewer saw.

**5. Countdown in the model, timestamps at runtime.** Absolute time makes the state space infinite. At
runtime the remaining lifetime is rounded down, so an approval can end up to a second early and never late.

**6. The budget stays reserved after a failure.** Nobody knows whether money moved. *Cost:* failed refunds
consume budget until a person resolves them outside this system.

**7. SQLite with `BEGIN IMMEDIATE`.** The write lock is taken before reading, so there is no gap between check
and use. *Alternative:* optimistic locking on a server database, which scales better and needs more
argument. Full synchronisation stays on, although it costs latency.

**8. Tool calls after commit, at most once.** *Alternative:* at-least-once with an idempotent tool. A payment
that is missing can be repaired by a person; one that happened twice is worse.

**9. Fail closed.** Unknown actions, malformed values, solver timeouts and exceptions are denials.

**10. A denial is HTTP 200.** The API answered the question. Errors stay reserved for broken requests.

**11. Z3 although plain rules are faster.** One definition is executed *and* proved. The measured price is on
the [results page](results.md), and for many systems hand-written rules with good tests are enough.

**12. Checked-in results.** The dashboard and the documentation read the saved output of real runs. The test suite
fails if a configuration has no saved result or an unexpected one.
