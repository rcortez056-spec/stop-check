"""Run every setup for the frameworks that are installed and print one table.

    python examples/frameworks/run_all.py
"""

import importlib.metadata
import itertools
import logging
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

from stopcheck.__main__ import load  # noqa: E402
from stopcheck.core import LATE_START, RAN_ON, check  # noqa: E402

TOOLS, ORDER = ("async", "blocking"), ("one", "together")
SUITES = [
    ("langgraph", "langgraph_agent.py", ("task",), ORDER),
    ("openai-agents", "openai_agents_agent.py", ("task", "immediate", "after_turn"), ORDER),
    ("crewai", "crewai_agent.py", ("akickoff", "kickoff_async"), ("one",)),
]


def main():
    logging.disable(logging.WARNING)
    print("| Framework | Stop | Tools | Per turn | Clean stop points "
          "| New tool after Stop | Tool finished after Stop |")
    print("|---|---|---|---|---|---|---|")
    for package, filename, stops, orders in SUITES:
        try:
            version = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            print(f"{package} is not installed, skipped", file=sys.stderr)
            continue
        build = load(os.path.join(HERE, filename))
        for stop, tools, order in itertools.product(stops, TOOLS, orders):
            os.environ.update(STOPCHECK_STOP=stop, STOPCHECK_TOOLS=tools, STOPCHECK_ORDER=order)
            results = check(build)
            clean = sum(not r.problems() for r in results)
            seen = {r.status(c) for r in results for c in r.calls}
            print(f"| {package} {version} | {stop} | {tools} | {order} | {clean} of {len(results)} "
                  f"| {'yes' if LATE_START in seen else 'no'} | {'yes' if RAN_ON in seen else 'no'} |",
                  flush=True)


if __name__ == "__main__":
    main()
