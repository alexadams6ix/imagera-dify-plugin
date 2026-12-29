"""Starts the plugin with a stand-in for the paid half of the API.

Models and schemas are the live ones (public, no key needed). Keys, prices, runs and files are made up here, so a test spends
nothing. Every request the plugin sends is written to the file named in STAND_IN_LOG.

The key picks the account ("good", "poor"; anything else is refused) and a word in the prompt picks how a run goes ("slow", "big",
"fails", "foreign") and where the line drops ("lost start", "no start", "lost look", "no look", "lost file").
"""

import io
import json
import os
import pathlib
import runpy
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from email.message import Message
from typing import Any
from urllib.parse import urlsplit

import httpx

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIVE = "https://api.imagera.ai"
KEPT = pathlib.Path(tempfile.gettempdir()) / "imagera-plugin-live"
PIXEL = b"\x89PNG\r\n\x1a\n" + b"\0" * 32
runs: dict[str, str] = {}
keys: dict[str, str] = {}
looks: dict[str, int] = {}


def live(path: str) -> bytes:
    """A public answer of the real API, kept for an hour."""
    kept = KEPT / path.strip("/").replace("/", "_")
    if not kept.exists() or time.time() - kept.stat().st_mtime > 3600:
        KEPT.mkdir(exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(LIVE + path, headers={"User-Agent": "imagera-dify-plugin-test"}), timeout=30) as answer:
            kept.write_bytes(answer.read())
    return kept.read_bytes()


def problem(status: int, code: str, detail: str, **more: Any) -> tuple[int, bytes]:
    return status, json.dumps({"type": "about:blank", "title": code, "status": status, "code": code, "detail": detail, **more}).encode()


def refusal(model: str, body: dict[str, Any]) -> tuple[int, bytes] | None:
    """What the API would refuse: a field the model does not have, a value it does not take, a field that is missing."""
    schema = json.loads(live(f"/v1/models/{model}"))["input_schema"]
    errors = [{"path": f"/{f}", "message": "is not a field of this model"} for f in body if f not in schema["properties"]]
    errors += [
        {"path": f"/{f}", "message": "is not one of the allowed values"}
        for f, value in body.items()
        if "enum" in schema["properties"].get(f, {}) and value not in schema["properties"][f]["enum"]
    ]
    errors += [{"path": f"/{f}", "message": "is required"} for f in schema.get("required", []) if f not in body]
    return problem(422, "invalid_request", "One or more fields were rejected.", errors=errors) if errors else None


def answer(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, bytes]:
    path, key = urlsplit(url).path, headers.get("Authorization", "").removeprefix("Key ")
    sent = json.loads(body) if body and headers.get("Content-type") == "application/json" else None
    with open(os.environ["STAND_IN_LOG"], "a", encoding="utf-8") as log:
        log.write(json.dumps({"method": method, "url": url, "body": sent, "headers": headers, "size": len(body or b"")}) + "\n")
    if "lost-file" in path:
        raise httpx.ReadTimeout("the line dropped")
    if not url.startswith(LIVE):
        return 200, b"\0" * (31 << 20) if "big" in path else PIXEL if method == "GET" else b""
    if key not in ("good", "poor"):
        return problem(401, "unauthorized", "A valid Imagera API key is required.")
    if path.startswith("/v1/models"):
        return 200, live(path)
    if path == "/v1/requests":
        return 200, b'{"data": [], "next_cursor": null}'
    if path == "/v1/files":
        place = "https://media.imagera.ai/upload/file/a.png"
        return 200, json.dumps({"url": "https://media.imagera.ai/a.png", "upload_url": place, "method": "PUT", "headers": {"Content-Type": sent["content_type"]}, "max_bytes": 50_000_000}).encode()
    if path.startswith("/v1/estimate/"):
        return refusal(path.split("/")[-1], sent) or (200, json.dumps({"model": path.split("/")[-1], "usd": 0.25, **({} if "one price" in str(sent) else {"held_usd": 0.4}), "currency": "usd", "credits": 9}).encode())
    if path.startswith("/v1/queue/requests/"):
        run = path.split("/")[4]
        how = runs.get(run, "")
        done = "slow" not in how
        looks[run] = looks.get(run, 0) + 1
        if "no look" in how or ("lost look" in how and looks[run] == 1):
            raise urllib.error.URLError("the line dropped")
        if path.endswith("/status"):
            state = "FAILED" if "fails" in how else "COMPLETED" if done else "IN_PROGRESS"
            return 200, json.dumps({"request_id": run, "status": state, "cost": {"usd": 0.25, "currency": "usd", "status": "settled" if done else "held"}}).encode()
        if "fails" in how:
            return problem(502, "provider_error", "The model could not make this. Nothing was charged.", retryable=False)
        name = "big.png" if "big" in how else "lost-file.png" if "lost file" in how else "one.png"
        host = "cdn.example.com" if "foreign" in how else "cdn.imagera.ai"
        return 200, json.dumps({"request_id": run, "status": "COMPLETED", "model": "stand-in", "images": [{"url": f"https://{host}/{name}", "file_name": name, "content_type": "image/png"}]}).encode()
    if path.startswith("/v1/queue/"):
        if key == "poor":
            return problem(402, "insufficient_balance", "This run costs $0.25 and the balance is $0.00.", top_up_url="https://platform.imagera.ai/billing")
        if refused := refusal(path.split("/")[-1], sent):
            return refused
        how, once = str(sent.get("prompt") or sent.get("text") or ""), headers["Idempotency-key"]
        if "still being accepted" in how and once not in keys:
            keys[once] = ""
            return problem(409, "idempotency_conflict", "A request with this key is still being accepted.")
        again = bool(keys.get(once))
        run = keys.get(once) or f"run-{len(runs) + 1}"
        keys[once], runs[run] = run, how
        if "no start" in how or ("lost start" in how and not again):
            raise urllib.error.URLError("the line dropped")
        return 202, json.dumps({"request_id": run, "status": "IN_QUEUE"}).encode()
    return problem(404, "not_found", path)


class Answer(io.BytesIO):
    headers = {"Content-Type": "application/json"}


class Opener:
    def open(self, request: urllib.request.Request, timeout: float | None = None) -> Answer:
        status, body = answer(request.get_method(), request.full_url, dict(request.header_items()), request.data)
        if status >= 400:
            headers = Message()
            headers["Content-Type"] = "application/problem+json"
            raise urllib.error.HTTPError(request.full_url, status, "refused", headers, io.BytesIO(body))
        return Answer(body)


class Stored:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def raise_for_status(self) -> None: ...

    def iter_bytes(self) -> list[bytes]:
        return [self.body[i : i + (1 << 20)] for i in range(0, len(self.body), 1 << 20)]


class Storage:
    """The two calls of httpx that `media.files` makes."""

    HTTPError = httpx.HTTPError

    @staticmethod
    def put(url: str, content: bytes, headers: dict[str, str], timeout: Any) -> Stored:
        return Stored(answer("PUT", url, headers, content)[1])

    @staticmethod
    @contextmanager
    def stream(method: str, url: str, timeout: Any) -> Any:
        yield Stored(answer(method, url, {}, None)[1])


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    import imagera.client
    import media.files
    import media.tool

    class Library:
        """urllib.request for the client, with our opener."""

        Request = urllib.request.Request

        @staticmethod
        def build_opener(*_: Any) -> Opener:
            return Opener()

    imagera.client.urllib = type("urllib", (), {"request": Library, "error": urllib.error, "parse": urllib.parse})
    media.files.httpx = Storage
    media.tool.time = type("time", (), {"monotonic": time.monotonic, "sleep": lambda seconds: time.sleep(seconds / 50)})
    runpy.run_path(str(ROOT / "main.py"), run_name="__main__")
