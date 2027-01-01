"""An agent that only looks at its stop flag between turns, so the rest of a turn
still runs after Stop."""

import threading


def build(probe):
    turns = [[probe.tool("read_file", 0.1), probe.tool("write_file", 0.1), probe.tool("deploy", 0.1)]]
    stopped = threading.Event()

    def run():
        for turn in turns:
            if stopped.is_set():
                return
            for tool in turn:
                tool()

    return run, stopped.set
