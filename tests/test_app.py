import json
import os
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen
from urllib.error import URLError
from unittest.mock import patch

from backend import app as service


class AethronTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.handle, cls.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(cls.handle)
        service.DB_PATH = service.Path(cls.db_path)
        cls.server = service.make_server("127.0.0.1", 0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        os.unlink(cls.db_path)

    def get(self, path):
        with urlopen(self.base + path, timeout=5) as response:
            return response.status, response.headers, response.read()

    def post(self, path, data):
        req = Request(self.base + path, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
        try:
            response = urlopen(req, timeout=5)
        except Exception as exc:
            if hasattr(exc, "code"):
                return exc.code, exc.read()
            raise
        with response:
            return response.status, response.read()

    def test_health_and_frontend(self):
        status, _, body = self.get("/health")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["ok"])
        status, headers, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("Content-Type", ""))
        self.assertIn(b"AETHRON", body)
        status, _, body = self.get("/app")
        self.assertEqual(status, 200)
        self.assertIn(b"Message AETHRON", body)

    def test_static_assets(self):
        status, _, body = self.get("/assets/app.js")
        self.assertEqual(status, 200)
        self.assertIn(b"sendMessage", body)

    def test_empty_prompt_rejected(self):
        status, body = self.post("/api/chat", {"prompt": " "})
        self.assertEqual(status, 400)
        self.assertIn(b"Enter a message", body)

    @patch.object(service, "ask_inference", return_value="Test response")
    def test_chat_and_history(self, mocked):
        status, body = self.post("/api/chat", {"prompt": "Hello AETHRON"})
        self.assertEqual(status, 200)
        task = json.loads(body)
        self.assertEqual(task["answer"], "Test response")
        status, _, body = self.get("/api/history")
        history = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(history[0]["prompt"], "Hello AETHRON")

    @patch.object(service, "ask_inference", return_value="Helpful answer")
    def test_positive_feedback_stores_memory(self, mocked):
        _, body = self.post("/api/chat", {"prompt": "Remember this important fact"})
        task_id = json.loads(body)["id"]
        status, body = self.post("/api/feedback", {"id": task_id, "rating": 1})
        self.assertEqual(status, 200)
        self.assertIn(b"weights are unchanged", body)
        self.assertGreaterEqual(len(service.retrieve_memories("important fact")), 1)

    def test_invalid_feedback(self):
        self.assertEqual(self.post("/api/feedback", {"id": "x", "rating": 0})[0], 400)
        self.assertEqual(self.post("/api/feedback", {"id": "x", "rating": 1})[0], 404)

    def test_prompt_limit(self):
        status, body = self.post("/api/chat", {"prompt": "x" * (service.MAX_PROMPT_CHARS + 1)})
        self.assertEqual(status, 413)
        self.assertIn(b"character limit", body)

    @patch.object(service, "ask_inference", side_effect=URLError("offline"))
    def test_inference_unavailable(self, mocked):
        status, body = self.post("/api/chat", {"prompt": "Hello"})
        self.assertEqual(status, 503)
        self.assertIn(b"local inference engine", body)

    def test_payload_uses_aethron_alias_and_low_token_limit(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self):
                return json.dumps({"choices": [{"message": {"content": "AETHRON reply"}}]}).encode()
        with patch.object(service, "urlopen", return_value=FakeResponse()) as mocked:
            answer = service.ask_inference("test prompt", [])
        self.assertEqual(answer, "AETHRON reply")
        payload = json.loads(mocked.call_args.args[0].data)
        self.assertEqual(payload["model"], "aethron")
        self.assertLessEqual(payload["max_tokens"], 768)


if __name__ == "__main__":
    unittest.main()
