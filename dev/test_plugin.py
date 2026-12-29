"""Runs the whole plugin the way Dify does and checks what comes out.

    python -m unittest dev/test_plugin.py

Each test starts from a tool call in Dify's own protocol. See stand_in.py for what is real and what is not.
"""

import base64
import http.server
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
PICTURE = b"\x89PNG\r\n\x1a\n picture"


class Dify(http.server.BaseHTTPRequestHandler):
    """Dify's file server: the only place an attached file can be read from."""

    def do_GET(self) -> None:
        self.send_response(200)
        self.end_headers()
        self.wfile.write(PICTURE)

    def log_message(self, *_: Any) -> None: ...


class PluginTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.log = pathlib.Path(tempfile.mkdtemp()) / "sent.jsonl"
        cls.log.touch()
        cls.files = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Dify)
        threading.Thread(target=cls.files.serve_forever, daemon=True).start()
        env = {**os.environ, "STAND_IN_LOG": str(cls.log), "INSTALL_METHOD": "local", "PYTHONDONTWRITEBYTECODE": "1"}
        cls.plugin = subprocess.Popen([sys.executable, str(ROOT / "dev/stand_in.py")], cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        cls.calls = 0

    @classmethod
    def tearDownClass(cls) -> None:
        cls.plugin.kill()
        cls.plugin.communicate()
        cls.files.shutdown()
        cls.files.server_close()

    # ── Speaking Dify's protocol ─────────────────────────────────────────

    def ask(self, **data: Any) -> tuple[list[dict[str, Any]], str | None]:
        """Everything the plugin answers to one request, and its error if there is one."""
        type(self).calls += 1
        session = f"s{self.calls}"
        self.plugin.stdin.write(json.dumps({"event": "request", "session_id": session, "data": {"user_id": "u", **data}}) + "\n")
        self.plugin.stdin.flush()
        got: list[dict[str, Any]] = []
        for line in self.plugin.stdout:
            message = json.loads(line) if line.startswith("{") else {}
            if message.get("event") == "error":
                self.fail(line)
            if message.get("session_id") != session:
                continue
            if message["data"]["type"] == "stream":
                got.append(message["data"]["data"])
            if message["data"]["type"] == "error":
                return got, json.dumps(message["data"]["data"], ensure_ascii=False)
            if message["data"]["type"] == "end":
                return got, None
        self.fail("The plugin stopped.")

    def call(self, tool: str, key: str = "good", **given: Any) -> dict[str, Any]:
        """One tool call, sorted: text, data, variables, files, links, error, and what was sent to the API."""
        before = len(self.log.read_text().splitlines())
        messages, error = self.ask(type="tool", action="invoke_tool", provider="imagera", tool=tool, credentials={"api_key": key}, tool_parameters=given)
        out: dict[str, Any] = {"text": "", "variables": {}, "files": [], "links": [], "error": error, "data": None}
        chunks: dict[str, bytes] = {}
        for m in messages:
            body = m["message"]
            if m["type"] == "text":
                out["text"] += body["text"]
            elif m["type"] == "json":
                out["data"] = body["json_object"]
            elif m["type"] == "variable":
                out["variables"][body["variable_name"]] = body["variable_value"]
            elif m["type"] == "link":
                out["links"].append(body["text"])
            elif m["type"] == "blob":
                out["files"].append((base64.b64decode(body["blob"]), m["meta"]))
            elif m["type"] == "blob_chunk":
                chunks[body["id"]] = chunks.get(body["id"], b"") + base64.b64decode(body["blob"])
                if body["end"]:
                    out["files"].append((chunks[body["id"]], m["meta"]))
        out["sent"] = [json.loads(line) for line in self.log.read_text().splitlines()[before:]]
        return out

    def picture(self, name: str = "cat.png", kind: str = "image", mime: str = "image/png") -> dict[str, Any]:
        url = f"http://127.0.0.1:{self.files.server_port}/{name}"
        return {"dify_model_identity": "__dify__file__", "url": url, "mime_type": mime, "filename": name, "extension": pathlib.Path(name).suffix, "size": len(PICTURE), "type": kind}

    @staticmethod
    def runs(out: dict[str, Any]) -> list[dict[str, Any]]:
        return [s for s in out["sent"] if s["method"] == "POST" and "/v1/queue/" in s["url"]]

    # ── The key ──────────────────────────────────────────────────────────

    def test_key_is_checked(self) -> None:
        for key, good in (("good", True), ("wrong", False), ("", False)):
            _, error = self.ask(type="tool", action="validate_tool_credentials", provider="imagera", credentials={"api_key": key})
            self.assertEqual(error is None, good, error)
        self.assertIn("A valid Imagera API key is required", error)

    # ── The model menu ───────────────────────────────────────────────────

    def test_menu_is_the_live_list(self) -> None:
        got, error = self.ask(type="dynamic_parameter", action="fetch_parameter_options", provider="imagera", provider_action="generate_video", credentials={"api_key": "good"}, parameter="model")
        self.assertIsNone(error)
        labels = [option["label"]["en_US"] for option in got[0]["options"]]
        self.assertGreater(len(labels), 40)
        self.assertEqual(labels, sorted(labels, key=lambda x: x.split(" · ")[0].lower()))
        self.assertTrue(all(" · from " in label and "$" in label or "price depends" in label for label in labels), labels[:5])

    # ── Runs ─────────────────────────────────────────────────────────────

    def test_picture_from_text(self) -> None:
        out = self.call("generate_image", prompt="a red cup", aspect_ratio="16:9")
        self.assertIsNone(out["error"])
        (run,) = self.runs(out)
        self.assertEqual((run["body"]["prompt"], run["body"]["aspect_ratio"]), ("a red cup", "16:9"))
        self.assertEqual(run["headers"]["Imagera-tags"], "dify")
        self.assertTrue(run["headers"]["Idempotency-key"])
        self.assertEqual(out["variables"], {"request_id": out["data"]["request_id"], "status": "COMPLETED", "price_usd": 0.25, "links": ["https://cdn.imagera.ai/one.png"]})
        ((blob, meta),) = out["files"]
        self.assertTrue(blob.startswith(b"\x89PNG"))
        self.assertEqual((meta["mime_type"], meta["filename"]), ("image/png", "one.png"))
        self.assertIn("made 1 file for $0.25.", out["text"])

    def test_no_model_picked_takes_the_lowest_price_that_fits(self) -> None:
        """The lowest-priced "image to image" models take no prompt; an edit must not land on one of them."""
        out = self.call("edit_image", prompt="make it blue", files=[self.picture()])
        self.assertIsNone(out["error"])
        (run,) = self.runs(out)
        self.assertEqual(run["body"], {"prompt": "make it blue", "image_urls": ["https://media.imagera.ai/a.png"]})
        (stored,) = [s for s in out["sent"] if s["method"] == "PUT"]
        self.assertEqual((stored["size"], stored["headers"]), (len(PICTURE), {"Content-Type": "image/png"}))

    def test_video_numbers_and_spelling(self) -> None:
        """Dify hands over 5.0; the model wants 5. A person writes 720P; the model wants 720p."""
        out = self.call("generate_video", model="happywan", prompt="waves", duration=5.0, resolution="720P")
        self.assertIsNone(out["error"])
        self.assertEqual(self.runs(out)[0]["body"], {"prompt": "waves", "duration": 5, "resolution": "720p"})

    def test_video_from_a_picture_uses_a_model_that_takes_one(self) -> None:
        out = self.call("generate_video", prompt="it waves", files=[self.picture()])
        self.assertIsNone(out["error"])
        self.assertIn("image_urls", self.runs(out)[0]["body"])

    def test_speech_and_music(self) -> None:
        self.assertEqual(self.runs(self.call("generate_speech", text="Hello"))[0]["body"], {"text": "Hello"})
        self.assertEqual(self.runs(self.call("generate_music", prompt="slow piano", settings="{}", wait_seconds=0))[0]["body"], {"prompt": "slow piano"})

    def test_any_model_with_its_own_settings(self) -> None:
        out = self.call("run_model", model="seedream-5-5", prompt="a cup", settings='{"size": "2k"}')
        self.assertEqual(self.runs(out)[0]["body"], {"prompt": "a cup", "size": "2K"})

    # ── Money ────────────────────────────────────────────────────────────

    def test_limit_stops_a_run_that_can_cost_more(self) -> None:
        """The price is $0.25 but it can reach $0.40; a limit of $0.30 must hold."""
        out = self.call("generate_image", prompt="a cup", max_price_usd=0.3)
        self.assertIn("can cost $0.40, more than your limit of $0.30. Nothing was run.", out["error"])
        self.assertEqual(self.runs(out), [])
        self.assertIsNone(self.call("generate_image", prompt="a cup", max_price_usd=0.4)["error"])

    def test_price_check_runs_nothing(self) -> None:
        out = self.call("estimate_price", model="z-image", prompt="a cup")
        self.assertEqual((out["variables"]["price_usd"], out["variables"]["most_usd"], self.runs(out)), (0.25, 0.4, []))
        self.assertIn("would cost $0.25, or up to $0.40 if a backup server finishes it. Nothing was run.", out["text"])
        out = self.call("estimate_price", model="z-image", prompt="one price")
        self.assertIn("would cost $0.25. Nothing was run.", out["text"])

    def test_empty_balance_says_where_to_add_funds(self) -> None:
        self.assertIn("Add funds: https://platform.imagera.ai/billing", self.call("generate_image", key="poor", prompt="a cup")["error"])

    # ── Waiting ──────────────────────────────────────────────────────────

    def test_a_long_run_can_be_collected_later(self) -> None:
        out = self.call("generate_video", prompt="slow", wait_seconds=0)
        self.assertIsNone(out["error"])
        self.assertEqual((out["variables"]["status"], out["files"]), ("IN_PROGRESS", []))
        self.assertIn(out["variables"]["request_id"], out["text"])
        first = self.call("generate_image", prompt="a cup")
        again = self.call("get_result", request_id=f" {first['variables']['request_id']} ")
        self.assertEqual((len(again["files"]), self.runs(again)), (1, []))

    def test_a_failed_run_says_why(self) -> None:
        self.assertIn("The model could not make this. Nothing was charged.", self.call("generate_image", prompt="fails")["error"])

    def test_a_lost_answer_never_starts_a_second_run(self) -> None:
        for prompt in ("lost start", "still being accepted"):
            with self.subTest(prompt):
                out = self.call("generate_image", prompt=prompt)
                self.assertIsNone(out["error"])
                sent = self.runs(out)
                self.assertEqual((len(sent), len({one["headers"]["Idempotency-key"] for one in sent})), (2, 1))
                self.assertEqual((out["variables"]["status"], len(out["files"])), ("COMPLETED", 1))
        out = self.call("generate_image", prompt="no start")
        self.assertIn("the run may have started. Look at https://platform.imagera.ai/requests before you run it again.", out["error"])
        self.assertEqual(len({one["headers"]["Idempotency-key"] for one in self.runs(out)}), 1)

    def test_a_line_that_drops_while_waiting_does_not_lose_the_run(self) -> None:
        out = self.call("generate_image", prompt="lost look")
        self.assertEqual((out["error"], out["variables"]["status"], len(self.runs(out))), (None, "COMPLETED", 1))
        out = self.call("generate_image", prompt="no look", wait_seconds=1)
        self.assertEqual((out["error"], out["variables"]["status"]), (None, "IN_QUEUE"))
        self.assertIn(f'Call "Get result" with the request id {out["variables"]["request_id"]}', out["text"])
        out = self.call("get_result", request_id=out["variables"]["request_id"], wait_seconds=0)
        self.assertIn("Imagera cannot be reached. Call this again in a minute.", out["error"])

    def test_a_file_that_cannot_be_fetched_comes_as_a_link(self) -> None:
        out = self.call("generate_image", prompt="lost file")
        self.assertEqual((out["error"], out["files"], out["links"]), (None, [], ["https://cdn.imagera.ai/lost-file.png"]))
        self.assertEqual(out["variables"]["status"], "COMPLETED")

    def test_a_file_too_large_for_dify_comes_as_a_link(self) -> None:
        out = self.call("generate_image", prompt="big")
        self.assertEqual((out["files"], out["links"]), ([], ["https://cdn.imagera.ai/big.png"]))

    def test_only_addresses_of_imagera_are_opened(self) -> None:
        out = self.call("generate_image", prompt="foreign")
        self.assertIn("outside imagera.ai; it was not opened", out["error"])
        self.assertEqual([s for s in out["sent"] if "example.com" in s["url"]], [])

    # ── Mistakes stop before anything is sent ────────────────────────────

    def test_mistakes(self) -> None:
        cases = [
            (dict(tool="generate_image", model="z-image", prompt="a", settings='{"sed": 7}'), 'has no setting called \\"sed\\". It takes: '),
            (dict(tool="generate_image", prompt="a", settings="seed=7"), "More settings must be JSON"),
            (dict(tool="generate_image", prompt="a", settings="[7]"), "More settings must be one JSON object"),
            (dict(tool="generate_image", model="seedream-5-5", prompt="a", settings='{"nsfw_checker": false}'), "the content filter stays on"),
            (dict(tool="generate_video", model="happywan", prompt="a", duration=999), "duration can be 2, 3, 4"),
            (dict(tool="generate_video", model="happywan", prompt="a", files=[self.picture()]), "takes no picture"),
            (dict(tool="run_model", model="seedream-5-5-edit", prompt="a"), "also needs: image_urls"),
            (dict(tool="generate_video", model="boogu-image-edit", prompt="a", files=[self.picture(), self.picture()]), "takes at most 1 file in image_urls, not 2"),
            (dict(tool="edit_image", prompt="a", files=[self.picture("a.pdf", "document", "application/pdf")]), "a.pdf is not a picture, a video or a sound"),
        ]
        for given, words in cases:
            with self.subTest(words):
                out = self.call(**given)
                self.assertIn(words, out["error"] or "no error")
                self.assertEqual([s for s in out["sent"] if s["method"] != "GET"], [])

    # ── Finding models ───────────────────────────────────────────────────

    def test_find_models(self) -> None:
        some = self.call("find_models", query="lip sync", kind="video")["variables"]["models"]
        self.assertTrue(some and all(m["makes"] == "video" for m in some))
        every = self.call("find_models")
        prices = [m["from_usd"] for m in every["variables"]["models"]]
        self.assertEqual((len(prices), prices), (20, sorted(prices)))
        self.assertIn("models found; these are the 20 with the lowest starting price.", every["text"])
        (one,) = self.call("find_models", query="seedream-5-5")["variables"]["models"]
        self.assertIn("size", one["settings"])
        self.assertNotIn("nsfw_checker", one["settings"])


if __name__ == "__main__":
    unittest.main()
