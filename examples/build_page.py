"""Rebuild docs/index.html from real runs of the three example agents."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from stopcheck import check, report  # noqa: E402
from stopcheck.__main__ import load  # noqa: E402

AGENTS = [
    ("leaky_agent.py", "Starts tools side by side and forgets them"),
    ("flag_agent.py", "Only checks its stop flag between turns"),
    ("careful_agent.py", "Stops properly"),
]

sections = [(title, check(load(str(ROOT / "examples" / name)))) for name, title in AGENTS]
(ROOT / "docs" / "index.html").write_text(
    report.page(sections, "stop-check: does your agent really stop?"), encoding="utf-8")
