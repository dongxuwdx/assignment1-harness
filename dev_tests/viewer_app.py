"""[details] viewer_server.py [details]"""

import hashlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EDITABLE = ["agent/loop.py", "agent/tools.py", "agent/memory.py", "agent/terminal.py"]
RUN_MODEL, JUDGE_MODEL = "gpt-6-luna", "gpt-6-sol"

backups: dict[str, list[str]] = {}
job = {"running": False, "title": "", "log": [], "run": "", "proc": None, "stop": False}


def _path(name: str) -> Path:
    if name not in EDITABLE:
        raise ValueError(f"[details]{', '.join(EDITABLE)}")
    return ROOT / "cs329z_hw1" / name


def _digest(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()


def read_file(name: str) -> dict:
    text = _path(name).read_text(encoding="utf-8")
    return {"text": text, "version": _digest(text), "path": str(_path(name)), "undo": bool(backups.get(name))}


def _write(path: Path, text: str):
    compile(text, str(path), "exec")  # [details]
    path.write_text(text, encoding="utf-8")


def save_file(name: str, text: str, version: str) -> dict:
    path = _path(name)
    old = path.read_text(encoding="utf-8")
    if _digest(old) != version:
        raise ValueError("[details] VS Code[details]“[details]”[details]")
    try:
        _write(path, text)
    except SyntaxError as exc:
        raise ValueError(f"[details] {exc.lineno} [details] {exc.msg}")
    backups.setdefault(name, []).append(old)
    return read_file(name)


def undo(name: str) -> dict:
    if not backups.get(name):
        raise ValueError("[details]")
    _write(_path(name), backups[name].pop())
    return read_file(name)


def diff() -> str:
    paths = [f"cs329z_hw1/{n}" for n in EDITABLE]
    return subprocess.run(["git", "diff", "--", *paths], cwd=ROOT, capture_output=True, text=True).stdout


def run_tests() -> dict:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-m", "not live", "-p", "no:cacheprovider"],
        cwd=ROOT, capture_output=True, text=True, timeout=300,
    )
    return {"ok": result.returncode == 0, "output": (result.stdout + result.stderr)[-4000:]}


def matrix() -> dict:
    """[details]"""
    out = []
    for directory in sorted((ROOT / "runs").glob("sim-*")):
        results = {}
        for path in directory.glob("*.json"):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                results[record["persona_id"]] = bool(record["success"])
            except (ValueError, KeyError):
                pass  # [details]
        if results:
            out.append({"run": directory.name, "results": results})
    return {"runs": out}


def _commands(kind: str, personas: list[str], run: str) -> list[tuple[str, list[str], str]]:
    base = [sys.executable, "-u", "-m", "cs329z_hw1.simulation"]
    out = ["--out", f"runs/{run}"]
    if kind == "rescore":
        return [(f"[details] {JUDGE_MODEL} [details] {run}", [*base, "--rescore", f"runs/{run}"], JUDGE_MODEL)]
    if kind == "all":
        return [("[details]", [*base, *out], RUN_MODEL)]
    if kind == "slice":
        return [("[details] 3 [details]", [*base, "--slice", "3", *out], RUN_MODEL)]
    return [(p, [*base, "--only", p, *out], RUN_MODEL) for p in personas]


def _work(commands):
    for index, (label, command, model) in enumerate(commands, start=1):
        if job["stop"]:
            break
        job["log"].append(f"===== [{index}/{len(commands)}] {label}[details]{model}[details]")
        proc = subprocess.Popen(
            command, cwd=ROOT, env={**os.environ, "CS329Z_CODEX_MODEL": model},
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True,
        )
        job["proc"] = proc
        for line in proc.stdout:
            job["log"].append(line.rstrip())
        proc.wait()
    job["log"].append("===== [details]" if job["stop"] else "===== [details]")
    job["running"] = False


def start(kind: str, personas: list[str], run: str = "") -> dict:
    if job["running"]:
        raise ValueError("[details]")
    if kind == "rescore":
        if run not in {r["run"] for r in matrix()["runs"]}:
            raise ValueError("[details]")
    else:
        if kind == "only" and not personas:
            raise ValueError("[details]")
        run = time.strftime("sim-%Y%m%d-%H%M%S")
    job.update(running=True, stop=False, log=[], run=run, title=kind, proc=None)
    threading.Thread(target=_work, args=(_commands(kind, personas, run),), daemon=True).start()
    return status()


def stop() -> dict:
    job["stop"] = True
    proc = job["proc"]
    if proc and proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
    return status()


def status() -> dict:
    return {"running": job["running"], "run": job["run"], "log": "\n".join(job["log"][-300:])}
