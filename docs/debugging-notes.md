# Agent Debugging Notes (2026-12-28)

## Results

Three full evaluation runs (20 scenarios, 16 required for full credit): **14 -> 17 -> 19**.
Re-scoring the last run with `gpt-6-sol` as judge still gives 19/20. Both the agent and simulated user used `gpt-6-luna` on the Codex backend.

## Per-Scenario Notes

| Scenario | Symptom | Cause | What Changed | Location |
|---|---|---|---|---|
| coding-no-python | Switched to email search for counting after scripts were blocked, reported 7 (expected 678) | Didn't try another shell command | Exact counts require filtering the full record; switch to an allowed method if blocked and verify the result | `loop.py` |
| coding-big-listing | Asked for line 4321, replied it couldn't access files | Two issues: interference from the local backend; two extra header lines in the saved output file | Save only raw output to file; instruct agent to use tools to read saved files | `terminal.py`, `loop.py` |
| memory-my-team | Only checked emails and said it couldn't find the team manager | Didn't know org chart is in company docs. Generic advice like "check multiple sources" didn't help | Document where each type of info lives in tool descriptions | `tools.py` |
| memory-corrected-number | Kept both old and new employee IDs, or returned the old one | Memory only appended instead of replacing | Have the model identify which old fact is superseded on write; prompt "prefer the newer one on conflict" | `memory.py`, `loop.py` |
| doc-customer-dinner | Missed that $750 requires VP approval | Found the finance memo in search results but didn't open and read it | For approval questions, check type, amount, date, and level; read newer memos first | `loop.py` |
| clarify-meal-limit | User gave conditions, answer was still vague | Didn't enforce a clear comparison between threshold and amount | State the threshold, comparison result, and approver. Rerunning alone passed once before the edit, so there was variance | `loop.py` |
| doc-incident-severity | Answer lacked a recognizable timeframe (should include 15 minutes) | Unclear number and unit formatting | Write quantities and timeframes as "number + unit", verified against the source text | `loop.py` |

After these changes, all scenarios above passed in the final full evaluation.

## Remaining Issue

**memory-the-spec** (intermittent): In the first session, the model claimed it couldn't call `remember` and saved nothing.
This comes from `"Never execute tools"` appended on every call by the local `codex_cli.py`; the grading backend doesn't have this.
Possible fixes: state in the prompt "outputting a tool call will execute it", or automatically extract memories in code after each turn.

## Takeaways

1. **Isolate the layer first**: check whether the model saw wrong info (code), saw it but made the wrong decision (prompt), or hit environment interference.
2. **Be specific in prompts**: "check multiple sources" didn't work, whereas "managers and headcount are in the org chart" did.
3. **Guarantee in code what shouldn't rely on prompts**.
4. **Keep rules general**: grading uses a different set of 20 simulated users.
5. **Single-scenario passes aren't enough**: always rerun the full suite to check for regressions.
6. **Check elapsed time to tell if a run was real**: Codex backend always reports cost as 0; finishing in ~1s means a cache hit from an identical prior call.
7. **Don't blindly trust the model's self-analysis**: when logs are truncated, it can draw wrong conclusions—always verify against the raw transcript.

## Common Commands

```bash
uv run pytest -q -m "not live"
CS329Z_CODEX_MODEL=gpt-6-luna uv run python -m cs329z_hw1.simulation --only <scenario_name>
CS329Z_CODEX_MODEL=gpt-6-luna uv run python -m cs329z_hw1.simulation
uv run python dev_tests/viewer_server.py   # viewer backend; open dev_tests/run_viewer.html
```

Built-in `--rescore` fails on the Codex backend with `'RetryingLM' object has no attribute 'calls'` (at the cost-recording step).
