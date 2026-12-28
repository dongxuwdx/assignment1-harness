import itertools
from pathlib import Path

from cs329z_hw1 import sandbox

_counter = itertools.count(1)


def _format(result) -> str:
    if result.rejected:
        return result.reason
    parts = [result.reason if result.timed_out else f"exit code: {result.exit_code}"]
    if result.stdout:
        parts.append(f"stdout:\n{result.stdout}")
    if result.stderr:
        parts.append(f"stderr:\n{result.stderr}")
    return "\n".join(parts)


def _shorten(text: str, config, full: str = "") -> str:
    limit = min(2000, config.context_budget // 6) * 4
    if len(text) <= limit:
        return text

    workspace = Path(config.workspace or sandbox.default_workspace())
    name = f"output_{next(_counter)}.txt"
    while (workspace / name).exists():
        name = f"output_{next(_counter)}.txt"
    (workspace / name).write_text(full or text, encoding="utf-8")

    note = (
        f"\n\n[... output truncated: {len(text)} characters in total. "
        f"The full output is in the file {name}; search it with grep, sed or python3. ...]\n\n"
    )

    half = (limit - len(note)) // 2
    return text[:half] + note + text[-half:]


def run_command(cmd: str, config) -> str:
    result = sandbox.run_terminal(
        cmd, workspace=config.workspace, timeout=config.terminal_timeout
    )
    shown = _shorten(_format(result), config, result.stdout)
    if result.rejected or result.timed_out or result.exit_code != 0:
        raise RuntimeError(shown)
    return shown
