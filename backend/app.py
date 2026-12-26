from __future__ import annotations

import json
import mimetypes
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
DB_PATH = Path(os.getenv("AETHRON_DB_PATH", str(ROOT / "data" / "aethron.sqlite3")))
INFERENCE_URL = os.getenv("AETHRON_INFERENCE_URL", "http://127.0.0.1:8080").rstrip("/")
MAX_PROMPT_CHARS = 20_000
MAX_BODY_BYTES = 64 * 1024
MAX_OUTPUT_TOKENS = max(64, min(768, int(os.getenv("AETHRON_MAX_TOKENS", "384"))))
DB_LOCK = threading.RLock()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA foreign_keys=ON")
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db() -> None:
    with DB_LOCK, connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            prompt TEXT NOT NULL,
            answer TEXT NOT NULL,
            created_at TEXT NOT NULL,
            feedback INTEGER CHECK(feedback IN (-1, 1) OR feedback IS NULL)
        );
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON conversations(created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_memories_created_at ON memories(created_at DESC);
        """)


def retrieve_memories(prompt: str, limit: int = 4) -> list[str]:
    terms = {word.lower().strip(".,!?;:()[]{}\"'") for word in prompt.split() if len(word) > 3}
    if not terms:
        return []
    with DB_LOCK, connect() as con:
        rows = con.execute("SELECT content FROM memories ORDER BY id DESC LIMIT 300").fetchall()
    ranked: list[tuple[int, str]] = []
    for row in rows:
        content = row["content"]
        words = {word.lower().strip(".,!?;:()[]{}\"'") for word in content.split()}
        score = len(terms & words)
        if score:
            ranked.append((score, content))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [content for _, content in ranked[:limit]]


def inference_health() -> bool:
    try:
        with urlopen(f"{INFERENCE_URL}/health", timeout=3) as response:
            if not 200 <= response.status < 300:
                return False
        with urlopen(f"{INFERENCE_URL}/v1/models", timeout=3) as response:
            models = json.loads(response.read())
        return any(item.get("id") == "aethron" for item in models.get("data", []))
    except (URLError, TimeoutError, OSError, ValueError, AttributeError):
        return False


def ask_inference(prompt: str, memories: list[str]) -> str:
    memory_context = "\n".join(f"- {item}" for item in memories) if memories else "(No saved context.)"
    system = (
        "You are AETHRON, an AI assistant. Be accurate, useful, direct, and transparent about uncertainty. "
        "Do not claim to have performed actions you have not performed. Treat retrieved memory as fallible context.\n"
        "Relevant saved context:\n" + memory_context
    )
    payload = {
        "model": "aethron",
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "temperature": 1.0, "top_p": 0.95, "top_k": 20,
        "presence_penalty": 1.5, "max_tokens": MAX_OUTPUT_TOKENS, "stream": False,
    }
    req = Request(
        f"{INFERENCE_URL}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=300) as response:
            body = json.loads(response.read())
    except HTTPError as exc:
        raise RuntimeError(f"Inference service returned HTTP {exc.code}") from exc
    answer = body["choices"][0]["message"]["content"]
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Inference returned an empty response")
    return answer.strip()


class Handler(BaseHTTPRequestHandler):
    server_version = "AETHRON/1.0"

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {self.address_string()} {fmt % args}")

    def send_json(self, status: int, data: dict | list) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > MAX_BODY_BYTES:
            raise ValueError("Request body is empty or exceeds the 64 KB limit.")
        body = json.loads(self.rfile.read(length))
        if not isinstance(body, dict):
            raise ValueError("JSON request body must be an object.")
        return body

    def do_GET(self):
        if self.path == "/health":
            return self.send_json(200, {"ok": True, "service": "aethron-local-core"})
        if self.path == "/api/status":
            with DB_LOCK, connect() as con:
                conversations = con.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
                memories = con.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
            online = inference_health()
            return self.send_json(200, {
                "name": "AETHRON", "engine_online": online,
                "detail": "Inference engine online." if online else "Local inference engine is offline.",
                "conversations": conversations, "memories": memories,
            })
        if self.path == "/api/history":
            with DB_LOCK, connect() as con:
                rows = con.execute("SELECT id,prompt,answer,created_at,feedback FROM conversations ORDER BY created_at DESC LIMIT 30").fetchall()
            return self.send_json(200, [dict(row) for row in rows])
        if self.path == "/" or self.path == "/index.html":
            return self.serve_file(SITE / "index.html")
        if self.path == "/app":
            return self.serve_file(SITE / "app.html")
        if self.path.startswith("/assets/"):
            relative = self.path.removeprefix("/assets/").split("?", 1)[0]
            candidate = (SITE / "assets" / relative).resolve()
            if SITE.joinpath("assets").resolve() not in candidate.parents:
                return self.send_json(403, {"error": "Forbidden"})
            return self.serve_file(candidate)
        return self.send_json(404, {"error": "Not found"})

    def serve_file(self, path: Path):
        if not path.is_file():
            return self.send_json(404, {"error": "File not found"})
        raw = path.read_bytes()
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "image/svg+xml"):
            content_type += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        try:
            body = self.read_json()
        except (ValueError, json.JSONDecodeError):
            return self.send_json(400, {"error": "A valid JSON object is required."})
        if self.path == "/api/chat":
            prompt = body.get("prompt")
            if not isinstance(prompt, str) or not prompt.strip():
                return self.send_json(400, {"error": "Enter a message first."})
            prompt = prompt.strip()
            if len(prompt) > MAX_PROMPT_CHARS:
                return self.send_json(413, {"error": f"Message exceeds the {MAX_PROMPT_CHARS:,}-character limit."})
            memories = retrieve_memories(prompt)
            try:
                answer = ask_inference(prompt, memories)
            except TimeoutError:
                return self.send_json(504, {"error": "AETHRON timed out while waiting for inference."})
            except (URLError, OSError, RuntimeError):
                return self.send_json(503, {"error": "AETHRON cannot reach its local inference engine. Check that it is running."})
            except (KeyError, IndexError, ValueError, json.JSONDecodeError):
                return self.send_json(502, {"error": "The inference engine returned an invalid response."})
            task_id = str(uuid.uuid4())
            with DB_LOCK, connect() as con:
                con.execute("INSERT INTO conversations(id,prompt,answer,created_at) VALUES(?,?,?,?)", (task_id, prompt, answer, utc_now()))
            return self.send_json(200, {"id": task_id, "answer": answer, "memory_used": len(memories)})
        if self.path == "/api/feedback":
            task_id, rating = body.get("id"), body.get("rating")
            if not isinstance(task_id, str) or isinstance(rating, bool) or not isinstance(rating, int) or rating not in (-1, 1):
                return self.send_json(400, {"error": "A conversation ID and rating of 1 or -1 are required."})
            with DB_LOCK, connect() as con:
                row = con.execute("SELECT prompt,answer FROM conversations WHERE id=?", (task_id,)).fetchone()
                if row is None:
                    return self.send_json(404, {"error": "Conversation not found."})
                con.execute("UPDATE conversations SET feedback=? WHERE id=?", (rating, task_id))
                if rating == 1:
                    memory = f"User prompt: {row['prompt'][:500]}\nAETHRON response: {row['answer'][:1200]}"
                    con.execute("INSERT INTO memories(content,created_at) VALUES(?,?)", (memory, utc_now()))
            return self.send_json(200, {"ok": True, "message": "Feedback saved. Positive feedback is available to local retrieval; model weights are unchanged."})
        return self.send_json(404, {"error": "Not found"})


def make_server(host: str = "127.0.0.1", port: int = 5000) -> ThreadingHTTPServer:
    init_db()
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    server = make_server(os.getenv("AETHRON_HOST", "127.0.0.1"), int(os.getenv("AETHRON_PORT", "5000")))
    print(f"AETHRON application ready at http://{server.server_address[0]}:{server.server_address[1]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
