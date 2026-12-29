# Getting started

You need Python 3.12 or newer. The dashboard needs Node.js 26 to build. TLC needs Java, and
`planproof setup-tools` downloads a pinned Java runtime into `.tools/` if you have none.

## Install

### Windows (PowerShell)

```powershell
git clone https://github.com/MiladMohammadi-AI/planproof
cd planproof
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -c constraints.txt -e ".[dev]"
planproof setup-tools
```

### Linux and macOS

```bash
git clone https://github.com/MiladMohammadi-AI/planproof
cd planproof
python3.12 -m venv .venv
source .venv/bin/activate
pip install -c constraints.txt -e ".[dev]"
planproof setup-tools
```

`setup-tools` checks every download against a pinned SHA-256 sum. On macOS, install a Java runtime
(version 11 or newer) yourself; the pinned runtime covers Windows x64 and Linux x64.

## Start the dashboard

```
cd frontend
npm ci
npm run build
cd ..
planproof serve
```

Open <http://127.0.0.1:8000>. The first start fills a local SQLite file with synthetic data.

## With Docker

```
docker compose up --build
```

The container publishes the port on the loopback address only.

## Commands

| Task | Command |
|---|---|
| Start the application | `planproof serve` |
| Run all model checks | `planproof check` |
| Run the reference models only | `planproof check models` |
| Run the faulty variants only | `planproof check lab` |
| Run one configuration | `planproof check --only MCRefund_small` |
| Prove the runtime rules | `planproof prove` |
| Compare monitor and model | `planproof conform` |
| Regenerate the traceability matrix | `planproof trace-matrix` |
| Run the tests | `pytest -n 4` |
| Run the dashboard tests | `npm test` in `frontend/` |
| Run an example | `python examples/refund-agent/run.py` |
| Run the experiment | `python -m benchmarks.run guards`, then the other parts below |
| Draw the charts | `python -m benchmarks.plot` (needs `pip install -c constraints.txt -e ".[bench]"`) |
| Reset the demo data | `planproof reset` |

`planproof check` ends with exit code 0 only if every reference model passes **and** every faulty
variant fails with the predicted property.

## Repeat the experiment

```
python -m benchmarks.build_dataset
python -m benchmarks.run guards
python -m benchmarks.run service
python -m benchmarks.run llm qwen2.5-coder:3b    # optional, needs Ollama and the model
python -m benchmarks.run scaling
python -m benchmarks.run summary
python -m benchmarks.plot
python scripts/generate_docs.py
```

Run the timing parts alone on an idle machine.
