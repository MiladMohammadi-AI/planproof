## What changes and why

## Checks

- [ ] `pytest`, `ruff check .` and `mypy src benchmarks` pass
- [ ] If a rule changed: the TLA+ module, the Z3 definition and `evaluation/rules.py` changed together
- [ ] If a rule changed: `planproof check`, `planproof prove`, `planproof conform` and `planproof trace-matrix` were run
- [ ] New properties have a test with `@pytest.mark.property` and, where possible, a faulty variant that violates them
- [ ] Claims in the documentation name the model, bounds or measurement they rest on
