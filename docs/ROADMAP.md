# Roadmap

## Done in 1.0

Three model-checked workflows, the counterexample laboratory, the Z3 monitor with inductive proofs, conformance with TLC, the
experiment, the dashboard and the documentation.

## Possible next steps

| Idea | Why |
|---|---|
| Recovery for requests stuck in `executing` | The most important gap for real use |
| Authenticated principals | The demo trusts the caller's name |
| A rework loop after a failed inspection | Makes the maintenance model more realistic |
| Trace validation: check recorded runs against the TLA+ module | Would strengthen the link between code and model |
| Generate the finite TLA+ domain from the Z3 schema, or the reverse | Fewer places to change |
| Apalache for symbolic checks of the TLA+ modules | Inductive proofs directly on the specification |
| Attacks written by somebody else | Removes the largest threat to validity |
