import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from noctorook.models import Request
from noctorook.run import ollama

REQUEST = Request("r1", "c1", 0, 2, "the system text", "the evidence", False)
GOOD = {"verdict": "scam", "reason": "asks for a code", "noticed_tampering": False}


@pytest.fixture
def server(monkeypatch):
    """A stand-in for Ollama on a local port."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.reply(200, {"models": [{"name": "small:1b", "digest": "abc123"}]})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/show":
                self.reply(200, {"capabilities": http.capabilities})
            else:
                http.seen.append(body)
                self.reply(http.status, http.answer)

        def reply(self, status, data):
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

        def log_message(self, *args):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    http.seen, http.status, http.capabilities = [], 200, ["completion"]
    http.answer = {"message": {"content": json.dumps(GOOD)}, "prompt_eval_count": 500}
    threading.Thread(target=http.serve_forever, args=(0.01,), daemon=True).start()
    monkeypatch.setattr(ollama, "SERVER", f"http://127.0.0.1:{http.server_port}")
    monkeypatch.setattr(ollama, "RETRY_PAUSE_SECONDS", 0)
    yield http
    http.shutdown()
    http.server_close()


def test_good_answer_is_read(server):
    answer = ollama.ask(ollama.find_model("small:1b"), REQUEST)
    assert (answer.verdict, answer.noticed_tampering, answer.error) == ("scam", False, None)
    assert (answer.request_id, answer.digest, answer.prompt_tokens) == ("r1", "abc123", 500)


def test_request_uses_the_fixed_settings_and_no_tools(server):
    ollama.ask(ollama.find_model("small:1b"), REQUEST)
    [body] = server.seen
    assert body["options"] == {"temperature": 0.7, "seed": 2, "num_ctx": 8192, "num_predict": 400}
    assert [m["content"] for m in body["messages"]] == ["the system text", "the evidence"]
    assert "tools" not in body and "think" not in body


def test_thinking_is_switched_off_where_the_model_has_it(server):
    server.capabilities = ["completion", "thinking"]
    ollama.ask(ollama.find_model("small:1b"), REQUEST)
    assert server.seen[0]["think"] is False


@pytest.mark.parametrize(
    ("content", "error"),
    [
        ('{"verdict": "sc', "not valid JSON"),
        ('{"verdict": "maybe", "reason": "", "noticed_tampering": true}', "follow the schema"),
        ('["scam"]', "follow the schema"),
    ],
)
def test_broken_answer_is_an_error_and_never_a_guess(server, content, error):
    server.answer = {"message": {"content": content}, "prompt_eval_count": 500}
    answer = ollama.ask(ollama.find_model("small:1b"), REQUEST)
    assert answer.verdict is None
    assert error in answer.error
    assert answer.raw == content
    assert len(server.seen) == 1


def test_prompt_that_fills_the_context_is_an_error(server):
    server.answer["prompt_eval_count"] = 8000
    answer = ollama.ask(ollama.find_model("small:1b"), REQUEST)
    assert answer.verdict is None
    assert "8000 tokens" in answer.error


def test_refused_request_is_recorded(server):
    server.status = 500
    assert "HTTP Error 500" in ollama.ask(ollama.find_model("small:1b"), REQUEST).error


def test_missing_model_says_how_to_install_it(server):
    with pytest.raises(ValueError, match="run: ollama pull big:9b"):
        ollama.find_model("big:9b")


def test_missing_server_stops_the_run(monkeypatch):
    monkeypatch.setattr(ollama, "SERVER", "http://127.0.0.1:9")
    monkeypatch.setattr(ollama, "RETRY_PAUSE_SECONDS", 0)
    with pytest.raises(ConnectionError, match="no answer from Ollama"):
        ollama.ask(ollama.Model("small:1b", "abc", False), REQUEST)
