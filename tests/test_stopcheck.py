import asyncio
import contextlib
import io
import os
import threading
import unittest

from stopcheck import check, run_once
from stopcheck.__main__ import load, main
from stopcheck.core import CUT_OFF, LATE_START, RAN_ON

HERE = os.path.dirname(__file__)


def example(name):
    return os.path.join(HERE, "..", "examples", name)


def statuses(result):
    return {c.name: result.status(c) for c in result.calls}


class StopCheckTests(unittest.TestCase):
    def test_careful_agent_is_clean_everywhere(self):
        results = check(load(example("careful_agent.py")), settle=0.2)
        self.assertEqual(len(results), 6)
        self.assertEqual([r.problems() for r in results], [[]] * 6)

    def test_running_tool_is_cut_off(self):
        result = run_once(load(example("careful_agent.py")), 2, settle=0.1)
        self.assertEqual(statuses(result)["send_email"], CUT_OFF)
        self.assertNotIn("charge_card", statuses(result))

    def test_forgotten_tasks_are_caught(self):
        result = run_once(load(example("leaky_agent.py")), 1)
        self.assertEqual(statuses(result)["charge_card"], RAN_ON)
        self.assertTrue(result.problems())

    def test_rest_of_a_turn_is_caught(self):
        result = run_once(load(example("flag_agent.py")), 1, settle=0.2)
        self.assertEqual(statuses(result)["deploy"], LATE_START)
        self.assertTrue(result.problems(allow_running=True))

    def test_allow_running_forgives_only_the_call_in_flight(self):
        def build(probe):
            tool, stopped = probe.tool("save", 0.1), threading.Event()

            def run():
                tool()

            return run, stopped.set

        result = run_once(build, 1, settle=0.1)
        self.assertTrue(result.problems())
        self.assertEqual(result.problems(allow_running=True), [])

    def test_stop_that_does_nothing_is_caught(self):
        def build(probe):
            tool = probe.async_tool("ping", 0.05)

            async def run():
                while True:
                    await tool()

            return run, lambda: None

        result = run_once(build, 1, grace=0.3, settle=0.1)
        self.assertTrue(result.never_stopped)
        self.assertTrue(result.problems(allow_running=True))

    def test_swallowed_cancel_is_caught(self):
        def build(probe):
            first, second = probe.async_tool("first", 0.1), probe.async_tool("second", 0.1)

            async def run():
                try:
                    await first()
                except asyncio.CancelledError:
                    pass
                await second()

            return run, None

        result = run_once(build, 1, settle=0.1)
        self.assertEqual(statuses(result)["second"], LATE_START)

    def test_crashing_agent_is_an_error_not_a_pass(self):
        def build(probe):
            def run():
                raise ValueError("boom")

            return run, lambda: None

        with self.assertRaises(RuntimeError):
            run_once(build, 1)

    def test_exit_codes(self):
        quiet = io.StringIO()
        with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            self.assertEqual(main([example("careful_agent.py"), "--settle", "0.1"]), 0)
            self.assertEqual(main([example("flag_agent.py"), "--settle", "0.1"]), 1)
            self.assertEqual(main([example("missing.py")]), 2)


if __name__ == "__main__":
    unittest.main()
