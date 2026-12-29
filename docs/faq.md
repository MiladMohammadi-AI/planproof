# FAQ

**Does this verify a language model?**
No. It constrains what happens to the proposals of any agent, whatever model it uses.

**Do I need an API key or a paid service?**
No. Everything runs locally. The optional language model baseline uses Ollama.

**Why TLA+ and Z3? Would one be enough?**
They answer different questions. TLC explores the order of events, including liveness and races. Z3 proves single steps for
all values and can also decide at runtime.

**Why not just write `if` statements?**
Often that is the right choice. Hand-written stateful rules are as accurate in the [evaluation](results.md) and much
faster. PlanProof is worth its price when you want proofs about the rules you run and an explanation for every denial.

**How long does a decision take?**
A few milliseconds. The current numbers are on the [results page](results.md).

**Can an agent change its request after the approval?**
It can change it, but the approval no longer matches, so the execution is refused.

**What happens if no reviewer answers?**
The request expires.

**What happens if Z3 times out?**
The proposal is denied.

**How do I add my own workflow?**
Write the TLA+ module and its configurations, add an entry to `specs/registry.toml`, and define the same rules in
`src/planproof/workflows/`. Then follow [Contributing](contributing.md).

**Can I use it in production?**
It is a reference implementation. Read [the limitations](limitations.md) first; authentication and crash recovery are
missing.

**Why is one faulty variant not refuted?**
`MaskedRevival` contains a real mistake that a second guard makes unreachable. It is kept to show that redundant guards
can hide defects.
