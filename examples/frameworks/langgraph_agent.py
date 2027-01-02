"""LangGraph agent with a pretend model. Stop = cancel the asyncio task.

Pick the setup with STOPCHECK_TOOLS (async or blocking) and STOPCHECK_ORDER
(one = one tool per turn, together = all tools in one turn).
"""

import os

from langchain_core.messages import AIMessage
from langchain_core.tools import StructuredTool
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

SECONDS = {"search": 0.1, "send_email": 0.25, "charge_card": 0.4}  # different, so they never tie
NAMES = list(SECONDS)


def build(probe):
    blocking = os.environ.get("STOPCHECK_TOOLS") == "blocking"
    together = os.environ.get("STOPCHECK_ORDER") == "together"

    tools = []
    for name in NAMES:
        if blocking:
            pretend = probe.tool(name, SECONDS[name])

            def call(pretend=pretend):
                return pretend()

            tools.append(StructuredTool.from_function(func=call, name=name, description=name))
        else:
            pretend = probe.async_tool(name, SECONDS[name])

            async def acall(pretend=pretend):
                return await pretend()

            tools.append(StructuredTool.from_function(coroutine=acall, name=name, description=name))

    def ask(names):
        return AIMessage("", tool_calls=[{"name": n, "args": {}, "id": n} for n in names])

    turns = [ask(NAMES)] if together else [ask([n]) for n in NAMES]

    def model(state):
        asked = sum(isinstance(m, AIMessage) for m in state["messages"])
        return {"messages": [turns[asked] if asked < len(turns) else AIMessage("done")]}

    graph = StateGraph(MessagesState)
    graph.add_node("model", model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", tools_condition)
    graph.add_edge("tools", "model")
    app = graph.compile()

    async def run():
        await app.ainvoke({"messages": [("user", "go")]})

    return run, None
