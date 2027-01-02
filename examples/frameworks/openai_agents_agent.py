"""OpenAI Agents SDK agent with a pretend model. No API key, no network.

STOPCHECK_TOOLS = async or blocking. STOPCHECK_ORDER = one or together.
STOPCHECK_STOP  = task (cancel the asyncio task of Runner.run),
                  immediate or after_turn (result.cancel() on Runner.run_streamed).
"""

import asyncio
import os

from agents import Agent, Model, ModelResponse, Runner, Usage, function_tool, set_tracing_disabled
from openai.types.responses import (Response, ResponseCompletedEvent, ResponseFunctionToolCall,
                                    ResponseOutputMessage, ResponseOutputText)

set_tracing_disabled(True)
SECONDS = {"search": 0.1, "send_email": 0.25, "charge_card": 0.4}  # different, so they never tie


class Scripted(Model):
    def __init__(self, turns):
        self.turns, self.asked = turns, 0

    def next(self):
        names = self.turns[self.asked] if self.asked < len(self.turns) else []
        self.asked += 1
        if names:
            return [ResponseFunctionToolCall(type="function_call", name=n, arguments="{}", call_id=n)
                    for n in names]
        text = ResponseOutputText(type="output_text", text="done", annotations=[])
        return [ResponseOutputMessage(id="m", type="message", role="assistant",
                                      status="completed", content=[text])]

    async def get_response(self, *args, **kwargs):
        return ModelResponse(output=self.next(), usage=Usage(), response_id=None)

    async def stream_response(self, *args, **kwargs):
        response = Response(id="r", created_at=0, model="scripted", object="response",
                            output=self.next(), parallel_tool_calls=True, tool_choice="auto", tools=[])
        yield ResponseCompletedEvent(type="response.completed", response=response, sequence_number=0)


def wrap(pretend):
    """A tool with no parameters around a pretend async tool."""
    async def call() -> str:
        return await pretend()

    return call


def build(probe):
    blocking = os.environ.get("STOPCHECK_TOOLS") == "blocking"
    together = os.environ.get("STOPCHECK_ORDER") == "together"
    how = os.environ.get("STOPCHECK_STOP", "task")

    tools = []
    for name, seconds in SECONDS.items():
        if blocking:
            pretend = probe.tool(name, seconds)

            def call(pretend=pretend) -> str:
                return pretend()

            tools.append(function_tool(call, name_override=name))
        else:
            pretend = probe.async_tool(name, seconds)

            tools.append(function_tool(wrap(pretend), name_override=name))

    names = list(SECONDS)
    turns = [names] if together else [[n] for n in names]
    agent = Agent(name="tester", tools=tools, model=Scripted(turns))

    if how == "task":
        async def run():
            await Runner.run(agent, "go")

        return run, None

    state = {}

    async def run():
        result = Runner.run_streamed(agent, "go")
        state["loop"], state["result"] = asyncio.get_running_loop(), result
        async for _ in result.stream_events():
            pass

    def stop():
        state["loop"].call_soon_threadsafe(state["result"].cancel, how)

    return run, stop
