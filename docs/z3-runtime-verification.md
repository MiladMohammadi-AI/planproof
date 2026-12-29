# Z3 runtime verification: how to enforce safety invariants

The runtime monitor answers one question: may this proposal become an action, in exactly this state?

```python
from planproof.engine.monitor import Monitor
from planproof.workflows import REFUND

state = {
    **REFUND.full.defaults(),
    "id": "R-1",
    "status": "approved",
    "amount": 280,
    "payee": "mallory",
    "requester": "refund-agent",
    "approver": "bob",
    "approver_role": "reviewer",
    "approved_amount": 280,
    "approved_payee": "customer-31",
    "ttl": 600,
}

decision = Monitor(REFUND).decide(
    state, "begin_execute", {"actor": "refund-agent", "role": "agent"}, REFUND.config_defaults
)
print(decision.allowed)  # False
print(decision.explanation)  # The approval was given for different arguments.
```

## Two queries per decision

All values of the state, the parameters and the limits are fixed first. Then the solver is asked twice.

| Query | SAT | UNSAT | Unknown |
|---|---|---|---|
| 1. state facts, invariants before, guards, transition | The step is possible, and the model contains the next state | A guard is false, or the stored state is already corrupt | Denied |
| 2. query 1 and *some invariant is false afterwards* | The step would break an invariant | Every invariant still holds | Denied |

An action is allowed only if the first answer is **SAT** and the second is **UNSAT**. Everything else is a
denial, including exceptions, timeouts and values that do not fit the schema.

The second query looks redundant, because the invariants are already proved to be preserved. It is defence
in depth: if somebody changes a guard and forgets to rerun the proofs, the monitor still refuses a
step into a bad state.

With all values fixed, this problem does not need a powerful solver, and
[plain Python rules are far faster](results.md). Z3 is used because **one definition** serves both
purposes: deciding at runtime and proving for all values.

## Detecting invalid state transitions

Every action lists the statuses it may start from, and every status change must follow an edge of the
lifecycle. The proof `edges(action)` shows that no action can leave that graph. At runtime an invalid
transition fails the `status` guard, and the explanation names the expected status.

## Inductive proofs

`planproof prove` asks Z3 about *arbitrary* states instead of one concrete state:

- `init`: the initial state satisfies the invariants.
- `step(A)`: if the invariants hold and A happens, they hold afterwards.
- `interference(A)`: A on one request does not break the invariants of any other request.
- `edges(A)`: A follows the lifecycle.
- `enabled(A)`: A is possible in at least one state that satisfies the invariants. Without this check the
  other proofs could be empty.
- `time`: letting time pass is harmless.

Each one is proved by asking for a violation and getting UNSAT. Together they show by induction that the
invariants hold after any number of steps, for any amounts, limits and number of requests.

Some invariants are *lemmas*. They are uninteresting on their own, but without them the solver starts
from states that can never occur and reports a false alarm.

## Which guard protects what?

The same command removes one guard at a time and repeats the proofs. If a proof fails, that guard is
necessary for that property. The result feeds the [traceability matrix](TRACEABILITY.md).

## The enforcement point

A correct decision is worthless if the state changes in between. `Service.propose` therefore does
everything inside one SQLite transaction that takes the write lock **before** reading:

1. read the state, the role of the actor and the limits;
2. decide;
3. write the state that the solver computed, and the log entry;
4. commit;
5. only then call the tool.

Consequence: a tool is called **at most once** per request. If the process dies between step 4 and step 5,
the request stays in `executing` and a person has to look at it. The alternative, retrying, could pay
twice.
