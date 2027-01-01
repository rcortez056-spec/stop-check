import argparse
import importlib.util
import sys

from . import report
from .core import check


def load(path):
    spec = importlib.util.spec_from_file_location("stopcheck_agent", path)
    if spec is None:
        raise SystemExit(f"stop-check: {path} is not a Python file")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if not hasattr(module, "build"):
        raise SystemExit(f"stop-check: {path} has no build(probe) function")
    return module.build


def main(argv=None):
    parser = argparse.ArgumentParser(prog="stopcheck", description="Does your agent really stop when you press Stop?")
    parser.add_argument("agent", help="Python file with a build(probe) function")
    parser.add_argument("--max-calls", type=int, default=20)
    parser.add_argument("--grace", type=float, default=2.0, help="seconds the agent gets to stop")
    parser.add_argument("--settle", type=float, default=0.5, help="seconds to keep watching afterwards")
    parser.add_argument("--allow-running", action="store_true",
                        help="a tool already running may finish; only new calls fail")
    parser.add_argument("--html", metavar="FILE", help="also write an HTML timeline")
    args = parser.parse_args(argv)

    try:
        results = check(load(args.agent), args.max_calls, args.grace, args.settle)
    except (OSError, TypeError, RuntimeError) as error:
        print(f"stop-check: {error}", file=sys.stderr)
        return 2
    if not results:
        print("stop-check: the agent made no calls to probe tools, so nothing was tested", file=sys.stderr)
        return 2
    print(report.text(results, args.allow_running))
    if args.html:
        with open(args.html, "w", encoding="utf-8") as handle:
            handle.write(report.page([(args.agent, results)]))
    return 1 if any(r.problems(args.allow_running) for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
