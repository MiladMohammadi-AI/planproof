# Security

## Reporting a problem

Please use GitHub's private vulnerability reporting ("Security" tab, "Report a vulnerability").
Do not open a public issue for something that lets a proposal bypass the monitor.

A report is most useful with the proposal, the state before and after, and the property that broke.

## What the design relies on

| Assumption | If it does not hold |
|---|---|
| Every side effect goes through `Executor` | An agent that can reach the tool directly is not constrained at all |
| The actor of a proposal is authenticated by the caller | The demo API lets the caller **choose** the actor. It is a local demo, not an access boundary |
| The principals table, the limits and the permission catalogue are correct | A person with a wrong role gets that role's rights |
| The database file is writable only by PlanProof | Edited state is trusted, unless it breaks an invariant, in which case every action is denied |
| The Z3 solver and SQLite work as documented | They are part of the trusted base, like Python and the operating system |
| The clock moves forward at a normal rate | It never runs backwards inside PlanProof, but a clock that is set far ahead expires approvals early |

## Built-in precautions

- Unknown actions, principals and requests, malformed values, solver errors and timeouts are denials.
- The API binds to the loopback address and accepts only known host names.
- Roles come from the database and never from the proposal.
- TLC and the Java runtime are downloaded from pinned URLs and checked against SHA-256 sums.
- GitHub Actions are pinned to commits; the workflows have read-only permissions.

## Known advisory

`CVE-2026-137940` affects Pillow 13.0.0, and no fixed release existed on 2026-12-29. It needs
`ImageMath` on a crafted TIFF file. Pillow is only installed through matplotlib, which draws charts
from our own measurements, so the audit ignores this one identifier. Remove the exception in
`.github/workflows/ci.yml` as soon as a fix is available.
