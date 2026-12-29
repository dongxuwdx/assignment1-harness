"""Code editing and evaluation runner helpers for the viewer, called by viewer_server.py."""

import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EDITABLE = ["agent/loop.py", "agent/tools.py", "agent/memory.py", "agent/terminal.py"]
RUN_MODEL, JUDGE_MODEL = "gpt-6-luna", "gpt-6-sol"
LOG_DIR = ROOT / "runs" / "viewer_logs"
TALK_DIR = ROOT / "runs" / "codex_logs"  # append-only log of Q&A with Codex, grouped by task

backups: dict[str, list[str]] = {}
job = {"running": False, "title": "", "log": [], "run": "", "proc": None, "stop": False}


def _path(name: str) -> Path:
    if name not in EDITABLE:
        raise ValueError(f"Only these files can be edited: {', '.join(EDITABLE)}")
    return ROOT / "cs329z_hw1" / name


def _digest(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()


def read_file(name: str) -> dict:
    text = _path(name).read_text(encoding="utf-8")
    return {"text": text, "version": _digest(text), "path": str(_path(name)), "undo": bool(backups.get(name))}


def _write(path: Path, text: str):
    compile(text, str(path), "exec")  # do not write to disk on syntax error
    path.write_text(text, encoding="utf-8")


def save_file(name: str, text: str, version: str) -> dict:
    path = _path(name)
    old = path.read_text(encoding="utf-8")
    if _digest(old) != version:
        raise ValueError("File was modified elsewhere (e.g. VS Code). Click 'Reload' and edit again.")
    try:
        _write(path, text)
    except SyntaxError as exc:
        raise ValueError(f"Syntax error, not saved: line {exc.lineno}: {exc.msg}")
    backups.setdefault(name, []).append(old)
    return read_file(name)


def undo(name: str) -> dict:
    if not backups.get(name):
        raise ValueError("No saved revision to undo.")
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
    """Pass/fail matrix for each task across runs."""
    out = []
    for directory in sorted((ROOT / "runs").glob("sim-*")):
        results = {}
        for path in directory.glob("*.json"):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                results[record["persona_id"]] = bool(record["success"])
            except (ValueError, KeyError):
                pass  # file is still being written; read on next poll
        if results:
            out.append({"run": directory.name, "results": results})
    return {"runs": out}


def _commands(kind: str, personas: list[str], run: str) -> list[tuple[str, list[str], str]]:
    base = [sys.executable, "-u", "-m", "cs329z_hw1.simulation"]
    out = ["--out", f"runs/{run}"]
    if kind == "rescore":
        return [(f"Re-score {run} with {JUDGE_MODEL}", [*base, "--rescore", f"runs/{run}"], JUDGE_MODEL)]
    if kind == "all":
        return [("All scenarios", [*base, *out], RUN_MODEL)]
    if kind == "slice":
        return [("First 3 scenarios", [*base, "--slice", "3", *out], RUN_MODEL)]
    return [(p, [*base, "--only", p, *out], RUN_MODEL) for p in personas]


def logs() -> dict:
    """Output for each run, newest first. Runs before this feature only have summary.txt."""
    out, covered = [], set()
    for path in LOG_DIR.glob("*.log"):
        text = path.read_text(encoding="utf-8", errors="replace")
        covered.update(path.stem.split("__")[1:])
        if not (job["running"] and path == job["file"]):  # active run is shown at the top
            out.append({"name": path.stem.replace("__", " -> "), "key": path.stem, "text": text[-20000:]})
    for path in (ROOT / "runs").glob("sim-*/summary.txt"):
        run = path.parent.name
        if run not in covered:
            out.append({"name": f"{run[4:]} -> {run} (summary only)", "key": run[4:],
                        "text": path.read_text(encoding="utf-8", errors="replace")[-20000:]})
    return {"logs": sorted(out, key=lambda item: item["key"], reverse=True)}


def _talk_file(persona: str) -> Path:
    return TALK_DIR / (re.sub(r"[^\w-]", "_", persona or "unspecified") + ".jsonl")


def talks(persona: str) -> dict:
    path = _talk_file(persona)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return {"talks": [json.loads(line) for line in lines if line.strip()]}


def record_talk(persona: str, kind: str, asked: str, reply: str, source: str = ""):
    TALK_DIR.mkdir(parents=True, exist_ok=True)
    entry = {"time": time.strftime("%m-%d %H:%M:%S"), "kind": kind, "asked": asked, "reply": reply, "source": source}
    with _talk_file(persona).open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def import_chat(persona: str, source: str, history: list) -> dict:
    """Backfill discussions previously stored only in the browser; skip duplicates."""
    seen = {(t["asked"], t["reply"]) for t in talks(persona)["talks"]}
    added = 0
    for question, reply in zip(history[::2], history[1::2]):
        if (question["content"], reply["content"]) not in seen:
            record_talk(persona, "imported discussion", question["content"], reply["content"], source)
            added += 1
    return {"added": added}


def _log(line: str):
    job["log"].append(line)
    with job["file"].open("a", encoding="utf-8") as f:  # stream to disk so logs survive early stop
        f.write(line + "\n")


def _work(commands):
    for index, (label, command, model) in enumerate(commands, start=1):
        if job["stop"]:
            break
        _log(f"===== [{index}/{len(commands)}] {label} ({model})")
        proc = subprocess.Popen(
            command, cwd=ROOT, env={**os.environ, "CS329Z_CODEX_MODEL": model},
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True,
        )
        job["proc"] = proc
        for line in proc.stdout:
            _log(line.rstrip())
        proc.wait()
    _log("===== Stopped" if job["stop"] else "===== Done")
    job["running"] = False


def start(kind: str, personas: list[str], run: str = "") -> dict:
    if job["running"]:
        raise ValueError("A job is already running.")
    if kind == "rescore":
        if run not in {r["run"] for r in matrix()["runs"]}:
            raise ValueError("Select an existing run directory first.")
    else:
        if kind == "only" and not personas:
            raise ValueError("No scenarios selected.")
        run = time.strftime("sim-%Y%m%d-%H%M%S")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    file = LOG_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}__{run}.log"
    job.update(running=True, stop=False, log=[], run=run, title=kind, proc=None, file=file)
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
