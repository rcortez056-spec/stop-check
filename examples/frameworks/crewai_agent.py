"""CrewAI agent with a pretend model. No API key, no network.

STOPCHECK_TOOLS = async or blocking.
STOPCHECK_STOP  = akickoff or kickoff_async (cancel the asyncio task running it).
The pretend model asks for one tool per turn.
"""

import os

os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"
os.environ["CREWAI_TRACING_ENABLED"] = "false"

from crewai import Agent, BaseLLM, Crew, Task
from crewai.tools import tool

SECONDS = {"search": 0.1, "send_email": 0.25, "charge_card": 0.4}


class Scripted(BaseLLM):
    asked: int = 0

    def call(self, messages, *args, **kwargs):
        names = list(SECONDS)
        turn, self.asked = self.asked, self.asked + 1
        if turn < len(names):
            return f"Thought: next step\nAction: {names[turn]}\nAction Input: {{}}"
        return "Thought: I now know the final answer\nFinal Answer: done"

    async def acall(self, messages, *args, **kwargs):
        return self.call(messages)

    def supports_function_calling(self):
        return False


def make(name, pretend, blocking):
    if blocking:
        def run() -> str:
            return pretend()
    else:
        async def run() -> str:
            return await pretend()
    run.__name__, run.__doc__ = name, f"Pretend {name}."
    return tool(name)(run)


def build(probe):
    blocking = os.environ.get("STOPCHECK_TOOLS") == "blocking"
    how = os.environ.get("STOPCHECK_STOP", "akickoff")
    tools = [make(n, (probe.tool if blocking else probe.async_tool)(n, s), blocking)
             for n, s in SECONDS.items()]
    agent = Agent(role="tester", goal="run the tools", backstory="test agent",
                  llm=Scripted(model="scripted"), tools=tools, cache=False, verbose=False)
    task = Task(description="Run the tools.", expected_output="done", agent=agent)
    crew = Crew(agents=[agent], tasks=[task], cache=False, verbose=False)

    async def run():
        await getattr(crew, how)()

    return run, None
