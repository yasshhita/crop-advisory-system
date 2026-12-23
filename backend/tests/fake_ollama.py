"""Stand-in for Ollama's OpenAI-compatible endpoint, for tests only. Not an LLM."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

GOOD = {"recommended_crop": "Chickpea", "summary": "Chickpea suits this field.", "why": ["Black soil fits", "Low water need"],
        "action_plan": ["Treat the seed", "Sow on time", "Watch for pod borer"], "watch_out": ["Pod borer"]}


class FakeOllama:
    """Replies with each queued item in turn, repeating the last one."""

    def __init__(self, replies, port=0):
        self.requests = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                item = replies[min(len(fake.requests), len(replies) - 1)]
                fake.requests.append(body)
                content = item if isinstance(item, str) else json.dumps(item)
                data = json.dumps({"id": "x", "object": "chat.completion", "created": 1, "model": body["model"],
                                   "choices": [{"index": 0, "finish_reason": "stop",
                                                "message": {"role": "assistant", "content": content}}],
                                   "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        Thread(target=self.server.serve_forever, daemon=True).start()
