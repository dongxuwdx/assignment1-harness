"""run_viewer.html [details] Codex CLI[details]

    uv run python dev_tests/viewer_server.py          # Ctrl+C [details]
    VIEWER_MODEL=gpt-6-luna uv run python dev_tests/viewer_server.py

[details] viewer_token.js[details]
"""

import json
import os
import secrets
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cs329z_hw1.codex_cli import complete  # noqa: E402
sys.path.insert(0, str(ROOT / "dev_tests"))
import viewer_app as app  # noqa: E402

PORT = 8765
MODEL = os.environ.get("VIEWER_MODEL", "gpt-6-sol")
TOKEN = secrets.token_hex(16)
TOKEN_FILE = ROOT / "dev_tests" / "viewer_token.js"
SOURCES = ["agent/loop.py", "agent/tools.py", "agent/memory.py", "agent/terminal.py",
           "agent/compaction.py", "codex_cli.py"]

TUTOR = """[details] agent [details]
[details]
1. [details]
2. [details]
3. [details]
4. [details]
5. [details] 250 [details]
6. [details]“[details]”[details]
7. codex_cli.py [details] agent [details] "Never execute tools or access files"[details]agent [details]
[details]"""


def system_prompt() -> str:
    parts = [TUTOR, "\n[details] agent [details]"]
    for name in SOURCES:
        parts.append(f"\n### {name}\n" + (ROOT / "cs329z_hw1" / name).read_text(encoding="utf-8"))
    return "\n".join(parts)


def answer(payload: dict) -> str:
    messages = [
        {"role": "system", "content": system_prompt()},
        {"role": "user", "content": "[details]\n" + payload["record"]},
    ]
    messages += [{"role": m["role"], "content": m["content"]} for m in payload["history"]]
    reply, _ = complete(messages, MODEL, "medium")
    return reply


def chat(body: dict) -> dict:
    reply = answer(body)
    app.record_talk(body.get("persona", ""), body.get("kind", "[details]"), body["history"][-1]["content"], reply)
    return {"reply": reply}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict | None = None):
        data = json.dumps(body or {}, ensure_ascii=False).encode()
        self.send_response(code)
        # [details] file:// [details]Origin [details] null[details]
        self.send_header("Access-Control-Allow-Origin", "null")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Viewer-Token")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self._send(200)

    def do_GET(self):
        if self.headers.get("X-Viewer-Token") != TOKEN:
            return self._send(403, {"error": "[details]"})
        url = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        routes = {
            "/file": lambda: app.read_file(query.get("name", "")),
            "/diff": lambda: {"diff": app.diff()},
            "/matrix": app.matrix,
            "/job": app.status,
            "/logs": app.logs,
            "/talks": lambda: app.talks(query.get("persona", "")),
        }
        if url.path in routes:
            return self._call(routes[url.path])
        runs = sorted(p.name for p in (ROOT / "runs").glob("sim-*") if any(p.glob("*.json")))
        if url.path == "/runs":
            return self._send(200, {"runs": runs})
        name = parse_qs(url.query).get("run", [""])[0]
        if url.path != "/records" or name not in runs:
            return self._send(404, {"error": "[details]"})
        files = sorted((ROOT / "runs" / name).glob("*.json"))
        self._send(200, {"records": [json.loads(f.read_text(encoding="utf-8")) for f in files]})

    def do_POST(self):
        if self.headers.get("X-Viewer-Token") != TOKEN:
            return self._send(403, {"error": "[details]"})
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        routes = {
            "/chat": lambda: chat(body),
            "/import": lambda: app.import_chat(body["persona"], body["source"], body["history"]),
            "/save": lambda: app.save_file(body["name"], body["text"], body["version"]),
            "/undo": lambda: app.undo(body["name"]),
            "/test": app.run_tests,
            "/run": lambda: app.start(body["kind"], body.get("personas", []), body.get("run", "")),
            "/stop": app.stop,
        }
        if self.path not in routes:
            return self._send(404, {"error": "[details]"})
        self._call(routes[self.path])

    def _call(self, fn):
        try:
            self._send(200, fn())
        except Exception as exc:  # [details]
            self._send(500, {"error": str(exc)})

    def log_message(self, *args):  # [details]
        pass


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    TOKEN_FILE.write_text(f'window.VIEWER_TOKEN="{TOKEN}";\n', encoding="utf-8")
    print(f"[details] {MODEL}[details] run_viewer.html[details]Ctrl+C [details]")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # [details] kill [details]
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.stop()
        TOKEN_FILE.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
