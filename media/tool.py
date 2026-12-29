"""The steps every tool of this plugin takes: choose the model, fill in its fields, check the price, run it, hand the files over."""

import json
import time
import uuid
from collections.abc import Generator
from http.client import HTTPException
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities import I18nObject, ParameterOption
from dify_plugin.entities.tool import ToolInvokeMessage
from imagera import Imagera, ImageraAPIError, ImageraTimeoutError

from media import catalog, files, inputs

Given = dict[str, Any]
Messages = Generator[ToolInvokeMessage, None, None]

#: How long a tool waits before it hands back the request id. Dify itself ends a call after ten minutes.
WAIT_SECONDS = 300
LONGEST_WAIT = 540
#: The line dropped, or something between here and the API answered in its place.
LOST = (OSError, HTTPException, json.JSONDecodeError)
#: Errors of the server after which certainly nothing was started.
NOT_STARTED = ("provider_error", "price_unavailable", "wallet_unavailable")
#: With no model picked, this many are tried, lowest starting price first.
MOST_TRIES = 12


def connect(credentials: dict[str, Any]) -> Imagera:
    return Imagera(api_key=str(credentials.get("api_key") or "").strip() or "missing")


def readable(error: ImageraAPIError) -> str:
    """The API's own words, with every field it refused and the page that helps."""
    fields = [f"{e.get('path', '').strip('/')}: {e.get('message', '')}".strip(": ") for e in error.validation_errors]
    page = error.problem.get("top_up_url")
    return " ".join([error.detail, *fields, *([f"Add funds: {page}"] if page and page not in error.detail else [])])


class ApiTool(Tool):
    """A tool that asks the API something."""

    #: The jobs whose models stand in the menu.
    jobs: tuple[str, ...] = ()

    def answer(self, given: Given) -> Messages:
        raise NotImplementedError

    @property
    def client(self) -> Imagera:
        return connect(self.runtime.credentials)

    def _invoke(self, tool_parameters: Given) -> Messages:
        try:
            yield from self.answer(tool_parameters)
        except ImageraAPIError as error:
            raise ValueError(readable(error)) from None

    def _fetch_parameter_options(self, parameter: str) -> list[ParameterOption]:
        if parameter != "model":
            return []
        models = catalog.for_jobs(catalog.list_models(self.client), self.jobs)
        return [
            ParameterOption(value=m["id"], label=I18nObject(en_US=catalog.menu_label(m, self.jobs)))
            for m in sorted(models, key=lambda m: str(m["name"]).lower())
        ]

    # ── Steps ────────────────────────────────────────────────────────────

    def prepare(self, given: Given, *names: str, jobs: tuple[str, ...] = ()) -> tuple[catalog.Model, dict[str, Any]]:
        """The model and the body for it. Files are uploaded last, so a setting the model does not take costs no upload."""
        asked = {name: given[name] for name in names if given.get(name) not in (None, "")}
        asked |= files.by_kind(given.get("files"))
        settings = inputs.read_settings(given.get("settings"))
        picked = str(given.get("model") or "").strip()
        if picked:
            model = self.client.models.get(picked)
            body = inputs.build(model["name"], model["input_schema"], asked, settings)
        else:
            model, body = self._cheapest(jobs or self.jobs, asked, settings)
        return model, files.upload_all(self.client, body)

    def _cheapest(self, jobs: tuple[str, ...], asked: dict[str, Any], settings: dict[str, Any]) -> tuple[catalog.Model, dict[str, Any]]:
        """The model with the lowest starting price that takes exactly what was given."""
        reason: inputs.InputError | None = None
        for listed in catalog.by_price(catalog.for_jobs(catalog.list_models(self.client), jobs))[:MOST_TRIES]:
            model = self.client.models.get(listed["id"])
            try:
                return model, inputs.build(model["name"], model["input_schema"], asked, settings)
            except inputs.InputError as error:
                reason = reason or error
        raise inputs.InputError(f"Pick a model for this: none of the lowest-priced ones takes it. {reason or ''}".strip())

    def run(self, model: catalog.Model, body: dict[str, Any], given: Given) -> Messages:
        """Runs the model. Above the price limit nothing is sent."""
        limit = given.get("max_price_usd")
        if limit not in (None, ""):
            most = catalog.most_usd(self.client.pricing.estimate(model["id"], body))
            if most > float(limit):
                raise inputs.InputError(
                    f"This run can cost {catalog.dollars(most)}, more than your limit of {catalog.dollars(float(limit))}. Nothing was run."
                )
        yield from self.collect(self.start(model["id"], body), given, started=True)

    def start(self, model: str, body: dict[str, Any]) -> str:
        """The request id of the new run. Without an answer the same key goes out again: it runs and is charged once."""
        key = str(uuid.uuid4())
        for pause in (1, 3, 9, 0):
            try:
                return str(self.client.queue.submit(model, body, idempotency_key=key, tags=["dify"])["request_id"])
            except ImageraAPIError as error:
                # A conflict: the first try is still being accepted.
                unclear = error.status >= 500 and error.code not in NOT_STARTED
                if not unclear and error.code != "idempotency_conflict":
                    raise
            except LOST:
                pass
            time.sleep(pause)
        raise ValueError(
            "Imagera did not answer, and the run may have started. Look at https://platform.imagera.ai/requests before you run it again."
        )

    def collect(self, request_id: str, given: Given, started: bool = False) -> Messages:
        """Waits for a run and hands its files over, or its request id when it takes longer or the line drops."""
        asked = given.get("wait_seconds")
        until = time.monotonic() + min(max(float(WAIT_SECONDS if asked in (None, "") else asked), 0), LONGEST_WAIT)
        seen: list[dict[str, Any]] = []
        while True:
            left = max(until - time.monotonic(), 0)
            try:
                result = self.client.queue.wait(request_id, on_status=seen.append, timeout=left)
                break
            except ImageraTimeoutError:
                left = 0
            except ImageraAPIError as error:
                if not error.retryable or (seen and seen[-1]["status"] in ("FAILED", "CANCELLED")):
                    raise
            except LOST:
                pass
            if left:
                time.sleep(min(left, 2))
                continue
            if not (seen or started):
                raise ValueError("Imagera cannot be reached. Call this again in a minute.")
            # Done, but its files did not arrive: for the workflow it still runs.
            status = "IN_PROGRESS" if seen and seen[-1]["status"] == "COMPLETED" else str(seen[-1]["status"]) if seen else "IN_QUEUE"
            text = f'Still running. Call "Get result" with the request id {request_id} in a minute.'
            yield from self.say(text, request_id=request_id, status=status, links=[])
            return
        made = Imagera.files(result)
        usd = (seen[-1].get("cost") or {}).get("usd")
        text = f"{result.get('model', 'The model')} made {len(made)} file{'' if len(made) == 1 else 's'}"
        text += f" for {catalog.dollars(float(usd))}." if usd is not None else "."
        yield from self.say(text, request_id=request_id, status="COMPLETED", price_usd=usd, links=[str(item["url"]) for item in made])
        for item in made:
            file = files.download(item)
            if file is None:
                yield self.create_link_message(str(item["url"]))
            else:
                yield self.create_blob_message(blob=file[0], meta=file[1])

    def say(self, text: str, **facts: Any) -> Messages:
        """One sentence for people and agents, the same facts as data, and each fact as a variable of the workflow."""
        known = {name: value for name, value in facts.items() if value is not None}
        yield self.create_text_message(text)
        yield self.create_json_message(known)
        for name, value in known.items():
            yield self.create_variable_message(name, value)
