# stop-check

[![tests](https://github.com/rcortez056-spec/stop-check/actions/workflows/tests.yml/badge.svg)](https://github.com/rcortez056-spec/stop-check/actions/workflows/tests.yml)

**You press Stop. Does your agent really stop?**

An agent can look stopped while an email still goes out or a card still gets charged. stop-check runs your agent with pretend tools, presses Stop during and after each tool call, and shows what still happened.

![stop-check results: each bar is a tool call, the white line is when Stop was pressed, red ran after it](docs/stop-check.png)

## Try it

Python 3.10 or newer, nothing else to install.

```
python -m stopcheck examples/flag_agent.py
```

This agent only checks its stop flag between turns:

```
FAIL  Stop pressed during call 1
      read_file        !!!!!!!!!!!!!!                            finished after Stop
      write_file             |      !!!!!!!!!!!!!!               started after Stop
      deploy                 |                   !!!!!!!!!!!!!!  started after Stop
      Stop                   ^
```

You pressed Stop while it was reading a file. It wrote the file and deployed anyway.

| Example | What it does | Clean stop points |
|---|---|---|
| `leaky_agent.py` | Starts tools side by side and forgets them | 1 of 6 |
| `flag_agent.py` | Checks a stop flag only between turns | 1 of 6 |
| `careful_agent.py` | Runs as one task and is cancelled as a whole | 6 of 6 |

## Real frameworks

Tried on LangGraph 1.3.6, the OpenAI Agents SDK 0.30.0 and CrewAI 1.15.56 with pretend models and tools. Cancelling CrewAI's `kickoff_async()` did not stop it: the next tools still started. In the other runs no new tool started after Stop, though some already running finished. [Full table and how to reproduce](examples/frameworks/README.md).

## Check your own agent

Write a file with one function. Give your agent the pretend tools, and hand back how to run it and how to stop it.

```python
def build(probe):
    send = probe.tool("send_email", seconds=0.2)   # probe.async_tool() for async agents
    agent = MyAgent(tools=[send], model=my_scripted_model)
    return agent.run, agent.stop                   # None cancels an async run's task
```

`MyAgent` and `my_scripted_model` stand for your own code. Use a scripted model that asks for the same tools every time, so each run is the same and costs nothing.

```
python -m stopcheck my_agent.py --html report.html
```

| Option | What it does |
|---|---|
| `--allow-running` | A tool already running may finish. Only new calls fail. |
| `--grace` | Seconds the agent gets to stop (default 2) |
| `--settle` | Seconds to keep watching after that (default 0.5) |
| `--max-calls` | Highest tool call to press Stop on (default 20) |

Exit code: `0` clean, `1` something ran after Stop, `2` nothing could be tested.

## What to know

- It only sees the pretend tools you give the agent. Anything else the agent does is invisible to it.
- It tests Python agents in the same process. It does not test a remote service or a separate worker.
- A blocking tool already running in a thread can't be interrupted by Python. Use `--allow-running` if that is acceptable to you.
- It is timing based: a tool that starts later than `--grace` plus `--settle` after Stop is not seen.
- It has been tried on LangGraph, the OpenAI Agents SDK and CrewAI in small setups. See the results below.

## Tests

```
python -m unittest
```

Shared as is. I don't offer free support.

MIT license. © 2027 Ramon Cortez
