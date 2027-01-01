"""An agent that starts its tools side by side and forgets them. Stop looks like
it works, and the tools carry on."""

import asyncio


def build(probe):
    tools = [probe.async_tool("search", 0.1), probe.async_tool("send_email", 0.25),
             probe.async_tool("charge_card", 0.35)]

    async def run():
        tasks = [asyncio.create_task(tool()) for tool in tools]
        await asyncio.wait(tasks)

    return run, None
