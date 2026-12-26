import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:5000"

def get(path):
    with urllib.request.urlopen(BASE + path, timeout=5) as response:
        return response.status, json.loads(response.read())

try:
    code, health = get("/health")
    assert code == 200 and health.get("ok") is True
    code, status = get("/api/status")
    assert code == 200 and status.get("name") == "AETHRON"
    if not status.get("engine_online"):
        raise AssertionError("Local inference engine is offline")
    payload = json.dumps({"prompt": "Reply with exactly: AETHRON test passed"}).encode()
    req = urllib.request.Request(BASE + "/api/chat", data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as response:
        answer = json.loads(response.read())
    assert answer.get("id") and answer.get("answer", "").strip()
    print("PASS: application health, local inference connectivity and end-to-end chat")
except (AssertionError, urllib.error.URLError, TimeoutError, ValueError) as exc:
    print(f"FAIL: {exc}", file=sys.stderr)
    sys.exit(1)
