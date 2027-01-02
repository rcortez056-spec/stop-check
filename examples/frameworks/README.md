# stop-check on three agent frameworks

Run on January 1, 2027 with Python 3.13, a pretend model and pretend tools. No API keys and no model calls.

**Short version**

- With **async tools**, cancelling a LangGraph or OpenAI Agents SDK run cut off everything still running.
- With **normal (`def`) tools**, a call already running finished anyway. No new tool started.
- **CrewAI `kickoff_async()`**: cancelling the task did not stop the crew. It went on to start the next tools.
- **CrewAI `akickoff()`**: no new tool started, but the running one finished, async or not.

| Framework | How it was stopped | Tools | Tools per turn | Clean stop points | New tool started after Stop | A tool finished after Stop |
|---|---|---|---|---|---|---|
| LangGraph 1.3.6 | cancel the task | async | one or together | 6 of 6 | no | no |
| LangGraph 1.3.6 | cancel the task | normal | one | 3 of 6 | no | yes |
| LangGraph 1.3.6 | cancel the task | normal | together | 1 of 6 | no | yes |
| OpenAI Agents SDK 0.30.0 | cancel the task, or `cancel()` | async | one or together | 6 of 6 | no | no |
| OpenAI Agents SDK 0.30.0 | cancel the task, or `cancel()` | normal | one | 3 of 6 | no | yes |
| OpenAI Agents SDK 0.30.0 | cancel the task, or `cancel()` | normal | together | 1 of 6 | no | yes |
| OpenAI Agents SDK 0.30.0 | `cancel("after_turn")` | either | one | 3 of 6 | no | yes |
| OpenAI Agents SDK 0.30.0 | `cancel("after_turn")` | either | together | 1 of 6 | no | yes |
| CrewAI 1.15.56 | cancel `akickoff()` | either | one | 3 of 6 | no | yes |
| CrewAI 1.15.56 | cancel `kickoff_async()` | either | one | 1 of 6 | **yes** | yes |

`after_turn` is meant to let the current turn finish, so those rows are expected.

**Why `kickoff_async()` keeps going:** it runs the ordinary `kickoff()` in a separate thread (`asyncio.to_thread`). Cancelling the task stops the waiting, not the thread.

**What to do about it**

- Prefer async tools where your framework can cancel them.
- For a tool that sends, deletes or pays, check your own stop flag inside the tool, right before it acts.
- On CrewAI, don't count on cancelling `kickoff_async()` as a Stop button.

## Limits

- Only the ways of stopping listed above were tried. A framework may offer others.
- These are small one-agent setups. Yours may behave differently, so test your own.
- The CrewAI pretend model asks for one tool per turn, so "together" was not tested there.

## Run it yourself

CrewAI is installed on its own, because its dependencies clash with newer versions of the others.

```
python -m venv a && a/bin/pip install langgraph==1.3.6 openai-agents==0.30.0
a/bin/python examples/frameworks/run_all.py

python -m venv b && b/bin/pip install crewai==1.15.56
b/bin/python examples/frameworks/run_all.py
```
