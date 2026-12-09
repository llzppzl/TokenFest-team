#!/usr/bin/env python3
"""Local, deterministic OpenAI-compatible demo provider; no external calls."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/v1/models":
            self.reply(200, {"object": "list", "data": [{"id": "gpt-4o", "object": "model", "created": 0, "owned_by": "mock"}]})
        else:
            self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return self.reply(404, {"error": "Not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            if not isinstance(body, dict) or body.get("model") != "gpt-4o" or body.get("stream"):
                return self.reply(400, {"error": "Mock supports non-streaming gpt-4o only"})
        except (ValueError, TypeError):
            return self.reply(400, {"error": "Invalid JSON"})
        self.reply(200, {"id": "chatcmpl-demo", "object": "chat.completion", "created": 0, "model": "gpt-4o", "choices": [{"index": 0, "message": {"role": "assistant", "content": "Hello! Your request was successfully processed through TokenFest."}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}})

if __name__ == "__main__":
    print("Mock provider listening on http://127.0.0.1:8001/v1", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8001), Handler).serve_forever()
