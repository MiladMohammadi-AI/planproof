"""Command line interface."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from planproof import __version__


def _setup_tools(_: argparse.Namespace) -> int:
    from planproof.tlc.toolchain import setup

    print("\n".join(setup()))
    return 0


def _check(args: argparse.Namespace) -> int:
    """Run TLC.  Succeeds only if every run ends the way the registry says it must."""
    from planproof.registry import load_registry
    from planproof.tlc.runner import run_many

    registry = load_registry()
    if args.names:
        configs = [registry.find(name) for name in args.names]
    else:
        configs = [
            *(registry.configs() if args.which in {"models", "all"} else []),
            *(registry.lab_configs() if args.which in {"lab", "all"} else []),
        ]
    results = run_many(configs, parallel=args.parallel)
    print(f"{'configuration':<28}{'result':<10}{'property':<28}{'distinct':>10}{'s':>8}  expected")
    for r in results:
        print(
            f"{r.config:<28}{r.status:<10}{r.violated_property or '-':<28}"
            f"{r.distinct_states or 0:>10}{r.duration_seconds:>8.1f}  "
            f"{'yes' if r.as_expected else 'NO'}"
        )
    return 0 if all(r.as_expected for r in results) else 1


def _prove(_: argparse.Namespace) -> int:
    from planproof.evaluation.proofs import run_proofs

    return run_proofs()


def _conform(_: argparse.Namespace) -> int:
    from planproof.evaluation.conformance import run_conformance

    return run_conformance()


def _trace(_: argparse.Namespace) -> int:
    from planproof.evaluation.traceability import write_matrix

    return write_matrix()


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("planproof.api.app:create_app", factory=True, host=args.host, port=args.port)
    return 0


def _reset(_: argparse.Namespace) -> int:
    from planproof.runtime.demo import reset_demo

    print(reset_demo())
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="planproof", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(required=True, metavar="command")

    def add(
        name: str, run: Callable[[argparse.Namespace], int], text: str
    ) -> argparse.ArgumentParser:
        command = commands.add_parser(name, help=text, description=text)
        command.set_defaults(run=run)
        return command

    add("setup-tools", _setup_tools, "Install the pinned TLC and, if needed, a pinned JRE.")
    check = add("check", _check, "Run the TLC model checker.")
    check.add_argument("which", nargs="?", choices=["models", "lab", "all"], default="all")
    check.add_argument("--only", dest="names", nargs="+", help="names of single configurations")
    check.add_argument("--parallel", type=int, default=3, help="TLC processes side by side")
    add("prove", _prove, "Prove with Z3 that the runtime rules preserve their invariants.")
    add("conform", _conform, "Compare the monitor with every transition of the TLC state graphs.")
    add("trace-matrix", _trace, "Regenerate the traceability matrix.")
    serve = add("serve", _serve, "Start the API and the dashboard.")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    add("reset", _reset, "Delete the synthetic demo data and create it again.")
    args = parser.parse_args(argv)
    result: int = args.run(args)
    return result


if __name__ == "__main__":
    sys.exit(main())
