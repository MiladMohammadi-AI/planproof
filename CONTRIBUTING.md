# Contributing

## Set up

```
python -m venv .venv
.venv\Scripts\activate            # Linux and macOS: source .venv/bin/activate
pip install -c constraints.txt -e ".[dev]"
planproof setup-tools             # TLC, and a Java runtime if none is found
cd frontend && npm ci && npm run build
```

## Change a rule

A rule exists in three places on purpose. Two of them check the third.

1. The TLA+ module in `specs/`.
2. The Z3 definition in `src/planproof/workflows/`.
3. The plain Python version in `src/planproof/evaluation/rules.py`, written without looking at the second.

Then run:

```
planproof check          # TLC on all models, including those that must fail
planproof prove          # Z3 proofs about the rules
planproof conform        # monitor against the TLC state graphs, one to two minutes
planproof trace-matrix   # regenerate docs/TRACEABILITY.md
pytest -n 4
```

## Add a property

Add it to the module, to the configurations and to `specs/registry.toml`. Give it a test with
`@pytest.mark.property("workflow.Name")`. Then break the model on purpose in `counterexamples/` and make
sure that TLC notices. A property that no faulty model violates may be vacuous.

## Style

`ruff` and `mypy --strict` for Python, `oxlint` and `tsc` for the dashboard. Commits follow
[Conventional Commits](https://www.conventionalcommits.org). Write claims so that a reader can check them.
