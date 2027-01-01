"""An agent that stops properly: one task, cancelled as a whole."""


def build(probe):
    tools = [probe.async_tool("search", 0.1), probe.async_tool("send_email", 0.2),
             probe.async_tool("charge_card", 0.2)]

    async def run():
        for tool in tools:
            await tool()

    return run, None
