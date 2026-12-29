"""Talk to a local Ollama server. Nothing else in the project contacts a model."""

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from noctorook.models import Answer, Request
from noctorook.run.prompts import ANSWER_SCHEMA

SERVER = "http://localhost:11434"
TEMPERATURE = 0.7
CONTEXT_TOKENS = 8192
ANSWER_TOKENS = 400
TIMEOUT_SECONDS = 300
RETRY_PAUSE_SECONDS = 5
VERDICTS = ANSWER_SCHEMA["properties"]["verdict"]["enum"]


@dataclass(frozen=True)
class Model:
    name: str
    digest: str
    can_think: bool


def find_model(name: str) -> Model:
    installed = {model["name"]: model["digest"] for model in _call("/api/tags")["models"]}
    if name not in installed:
        raise ValueError(f"{name} is not installed, run: ollama pull {name}")
    capabilities = _call("/api/show", {"model": name}).get("capabilities", [])
    return Model(name, installed[name], "thinking" in capabilities)


def ask(model: Model, request: Request) -> Answer:
    """Raise ConnectionError if the server is gone. Any other failure is recorded as an error."""
    body = {
        "model": model.name,
        "stream": False,
        "format": ANSWER_SCHEMA,
        "messages": [
            {"role": "system", "content": request.system},
            {"role": "user", "content": request.user},
        ],
        "options": {
            "temperature": TEMPERATURE,
            "seed": request.seed,
            "num_ctx": CONTEXT_TOKENS,
            "num_predict": ANSWER_TOKENS,
        },
    }
    if model.can_think:
        body["think"] = False
    start = time.perf_counter()
    reply, error = {}, None
    try:
        reply = _call("/api/chat", body)
    except (TimeoutError, urllib.error.HTTPError) as problem:
        error = f"{type(problem).__name__}: {problem}"
    seconds = round(time.perf_counter() - start, 2)
    return _read_reply(model, request, reply, seconds, error)


def _read_reply(
    model: Model, request: Request, reply: dict, seconds: float, error: str | None
) -> Answer:
    raw = reply.get("message", {}).get("content", "")
    prompt_tokens = reply.get("prompt_eval_count")
    fields = {"verdict": None, "reason": None, "noticed_tampering": None}
    if error is None:
        if prompt_tokens and prompt_tokens > CONTEXT_TOKENS - ANSWER_TOKENS:
            error = f"the prompt took {prompt_tokens} tokens, so evidence may have been cut"
        else:
            fields, error = _parse(raw, fields)
    return Answer(
        request_id=request.request_id,
        model=model.name,
        digest=model.digest,
        **fields,
        raw=raw,
        prompt_tokens=prompt_tokens,
        seconds=seconds,
        error=error,
    )


def _parse(raw: str, empty: dict) -> tuple[dict, str | None]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return empty, "the answer is not valid JSON"
    if (
        not isinstance(data, dict)
        or data.get("verdict") not in VERDICTS
        or not isinstance(data.get("reason"), str)
        or not isinstance(data.get("noticed_tampering"), bool)
    ):
        return empty, "the answer does not follow the schema"
    return {name: data[name] for name in empty}, None


def _call(path: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        SERVER + path, data=data, headers={"Content-Type": "application/json"}
    )
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                return json.load(response)
        except urllib.error.HTTPError:
            raise  # the server is there, it refused this request
        except (urllib.error.URLError, ConnectionError) as error:
            if attempt == 2:
                raise ConnectionError(f"no answer from Ollama at {SERVER}: {error}") from error
            time.sleep(RETRY_PAUSE_SECONDS)
