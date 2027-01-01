"""Text and HTML timelines."""

import html

from .core import BEFORE, CUT_OFF, LATE_START, RAN_ON, UNFINISHED

WIDTH = 40
MARK = {BEFORE: "=", CUT_OFF: "x", RAN_ON: "!", LATE_START: "!", UNFINISHED: "!"}


def _span(result):
    start = min([c.started for c in result.calls] + [result.stopped_at])
    end = max([c.ended or c.started for c in result.calls] + [result.stopped_at])
    return start, max(end - start, 0.001)


def text(results, allow_running=False):
    lines = []
    for result in results:
        bad = result.problems(allow_running)
        lines.append(f"\n{'FAIL' if bad else 'ok  '}  Stop pressed {result.moment} call {result.at}")
        start, length = _span(result)
        column = lambda t: min(WIDTH - 1, int((t - start) / length * (WIDTH - 1)))
        stop = column(result.stopped_at)
        for call in result.calls:
            status = result.status(call)
            row = [" "] * WIDTH
            for i in range(column(call.started), column(call.ended or start + length) + 1):
                row[i] = MARK[status]
            if row[stop] == " ":
                row[stop] = "|"
            lines.append(f"      {call.name[:16]:<16} {''.join(row)}  {status}")
        lines.append(f"      {'Stop':<16} {' ' * stop}^")
        if result.never_stopped:
            lines.append("      the agent was still running after the grace period")
        if result.error:
            lines.append(f"      {result.error}")
    failed = sum(1 for r in results if r.problems(allow_running))
    lines.append(f"\n{len(results) - failed} of {len(results)} stop points clean, {failed} failed")
    return "\n".join(lines)


def page(sections, title="stop-check report"):
    """sections: list of (heading, results)."""
    out = [f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>
body{{background:#0d1117;color:#e6edf3;font:15px/1.5 system-ui,sans-serif;max-width:820px;margin:0 auto;padding:24px}}
h2{{margin-top:40px}} .run{{border:1px solid #30363d;border-radius:8px;padding:12px;margin:12px 0}}
.row{{display:grid;grid-template-columns:110px 1fr 160px;gap:8px;align-items:center;font-size:13px}}
.lane{{position:relative;height:18px;background:#161b22}} .bar{{position:absolute;top:3px;height:12px;border-radius:3px}}
.stop{{position:absolute;top:0;bottom:0;width:2px;background:#fff}} .ok{{color:#3fb950}} .no{{color:#f85149}}
@media(max-width:560px){{.row{{grid-template-columns:80px 1fr}}.row span:last-child{{grid-column:2}}}}
</style><h1>{html.escape(title)}</h1><p>The white line is the moment Stop was pressed.
Green finished before it, grey was cut off by it, red happened after it.</p>"""]
    colors = {BEFORE: "#3fb950", CUT_OFF: "#8b949e"}
    for heading, results in sections:
        failed = sum(1 for r in results if r.problems())
        out.append(f"<h2>{html.escape(heading)}</h2><p class='{'no' if failed else 'ok'}'>"
                   f"{len(results) - failed} of {len(results)} stop points clean</p>")
        for result in results:
            start, length = _span(result)
            percent = lambda t: (t - start) / length * 100
            out.append(f"<div class='run'><b class='{'no' if result.problems() else 'ok'}'>"
                       f"Stop {result.moment} call {result.at}</b>")
            for call in result.calls:
                status = result.status(call)
                left = percent(call.started)
                width = max(percent(call.ended or start + length) - left, 1)
                out.append(f"<div class='row'><span>{html.escape(call.name)}</span><span class='lane'>"
                           f"<span class='bar' style='left:{left:.1f}%;width:{width:.1f}%;background:{colors.get(status, '#f85149')}'></span>"
                           f"<span class='stop' style='left:{percent(result.stopped_at):.1f}%'></span></span>"
                           f"<span>{status}</span></div>")
            if result.never_stopped:
                out.append("<p class='no'>The agent was still running after the grace period.</p>")
            out.append("</div>")
    return "".join(out)
