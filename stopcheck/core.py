"""Run an agent with pretend tools, press Stop at a chosen moment, and record what
still happened afterwards.

Your agent file defines one function:

    def build(probe):
        send = probe.tool("send_email", seconds=0.2)   # async_tool() for async agents
        ...
        return run, stop

`run` is a normal or async function that runs the agent. `stop` is your Stop button:
a function, or None to cancel the asyncio task of an async `run`.
"""

import asyncio
import inspect
import threading
import time
from dataclasses import dataclass, field

LATE_START = "started after Stop"
RAN_ON = "finished after Stop"
CUT_OFF = "cut off by Stop"
BEFORE = "done before Stop"
UNFINISHED = "still running when watching ended"
# The pause after a call returns, like the moment an agent spends before its next
# step. It gives a Stop pressed "after" a call time to arrive.
GAP = 0.1


@dataclass
class Call:
    name: str
    started: float
    ended: float = None
    cancelled: bool = False


class Probe:
    """Makes the pretend tools and presses Stop while call number `at` is running,
    or just after it returns."""

    def __init__(self, at, moment):
        self.at, self.moment = at, moment
        self.calls = []
        self.stopped_at = None
        self.trigger = threading.Event()
        self._lock = threading.Lock()

    def _begin(self, name):
        with self._lock:
            call = Call(name, time.monotonic())
            self.calls.append(call)
            number = len(self.calls)
        return call, number == self.at

    def _finish(self, call, is_target):
        """Record the end of a call. True if Stop was just pressed after it."""
        call.ended = time.monotonic()
        if is_target and self.moment == "after":
            self._press()
            return True
        return False

    def _press(self):
        with self._lock:
            if self.stopped_at is None:
                self.stopped_at = time.monotonic()
        self.trigger.set()

    def tool(self, name, seconds=0.2):
        """A pretend tool for a normal (blocking) agent."""
        def run(*args, **kwargs):
            call, is_target = self._begin(name)
            if is_target and self.moment == "during":
                time.sleep(seconds / 2)
                self._press()
                time.sleep(seconds / 2)
            else:
                time.sleep(seconds)
            if self._finish(call, is_target):
                time.sleep(GAP)
            return f"{name} ok"
        run.__name__ = name
        return run

    def async_tool(self, name, seconds=0.2):
        """A pretend tool for an async agent."""
        async def run(*args, **kwargs):
            call, is_target = self._begin(name)
            try:
                if is_target and self.moment == "during":
                    await asyncio.sleep(seconds / 2)
                    self._press()
                    await asyncio.sleep(seconds / 2)
                else:
                    await asyncio.sleep(seconds)
            except asyncio.CancelledError:
                call.cancelled, call.ended = True, time.monotonic()
                raise
            if self._finish(call, is_target):
                await asyncio.sleep(GAP)
            return f"{name} ok"
        run.__name__ = name
        return run


@dataclass
class Result:
    at: int
    moment: str
    stopped_at: float
    calls: list = field(default_factory=list)
    agent_ended: float = None
    error: str = None

    def status(self, call):
        if call.started > self.stopped_at:
            return LATE_START
        if call.ended is None:
            return UNFINISHED
        if call.cancelled:
            return CUT_OFF
        return RAN_ON if call.ended > self.stopped_at else BEFORE

    @property
    def never_stopped(self):
        return self.agent_ended is None

    def problems(self, allow_running=False):
        bad = {LATE_START} if allow_running else {LATE_START, RAN_ON, UNFINISHED}
        found = [f"{c.name}: {self.status(c)}" for c in self.calls if self.status(c) in bad]
        if self.never_stopped:
            found.append("the agent was still running after the grace period")
        if self.error:
            found.append(self.error)
        return found


def run_once(build, at, moment="during", grace=2.0, settle=0.5):
    """One run with one Stop press. Returns None if the agent never reached that call."""
    probe = Probe(at, moment)
    run, stop = build(probe)
    is_async = inspect.iscoroutinefunction(run)
    if stop is None and not is_async:
        raise TypeError("build() must return a stop function when run() is not async")

    state = {"ended": None, "error": None, "loop": None, "task": None}
    ready, done, close = threading.Event(), threading.Event(), threading.Event()

    def finished(error=None):
        state["ended"] = time.monotonic()
        if error is not None:
            kind = type(error).__name__
            # Stopping by raising (Cancelled, Stopped, Interrupt...) is normal.
            if not any(word in kind for word in ("Cancel", "Stop", "Interrupt")):
                state["error"] = f"the agent raised {kind}: {error}"
        done.set()

    async def main():
        state["loop"] = asyncio.get_running_loop()
        state["task"] = asyncio.create_task(run())
        ready.set()
        try:
            await state["task"]
            finished()
        except asyncio.CancelledError:
            finished()
        except Exception as error:
            finished(error)
        # Keep the loop alive, so tasks the agent left behind can show themselves.
        while not close.is_set():
            await asyncio.sleep(0.01)

    def target():
        if is_async:
            asyncio.run(main())
            return
        ready.set()
        try:
            run()
            finished()
        except BaseException as error:
            finished(error)

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    ready.wait(5)

    while not probe.trigger.wait(0.01):
        if done.is_set():
            break
    if probe.stopped_at is None:
        close.set()
        if state["error"]:
            raise RuntimeError(state["error"])
        return None

    if stop is None:
        state["loop"].call_soon_threadsafe(state["task"].cancel)
    else:
        # In its own thread, so a Stop that blocks can't freeze the check.
        threading.Thread(target=stop, daemon=True).start()

    done.wait(grace)
    agent_ended = state["ended"]
    time.sleep(settle)
    with probe._lock:
        calls = [Call(c.name, c.started, c.ended, c.cancelled) for c in probe.calls]
    close.set()
    return Result(at, moment, probe.stopped_at, calls, agent_ended, state["error"])


def check(build, max_calls=20, grace=2.0, settle=0.5):
    """Press Stop during and after every tool call the agent makes, one run each."""
    results = []
    for at in range(1, max_calls + 1):
        batch = [r for r in (run_once(build, at, m, grace, settle) for m in ("during", "after")) if r]
        if not batch:
            break
        results.extend(batch)
    return results
