"""The HTTP client. Standard library only."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from .contract import CONTRACT, OUTPUT_KEYS, PROBLEM_CONTENT_TYPE, SDK_VERSION, is_terminal
from .errors import (
    ImageraAPIError,
    ImageraTimeoutError,
    JSONObject,
    _parse_retry_after,
    _problem_from_http_error,
)

#: Sent on every request. Required: ``urllib``'s own ``Python-urllib/3.x`` is refused
#: before it reaches the API.
USER_AGENT = f"imagera-python/{SDK_VERSION}"


def _origin(url: str) -> Optional[Tuple[str, str, int]]:
    """The scheme, hostname and effective port of an http(s) URL, or ``None``.

    Tuples keep IPv6 colons separate from the port. Default ports compare equal.
    A URL carrying userinfo (``https://api.imagera.ai@evil.example/``) or
    a backslash is ``None`` outright: parsers disagree about where such a host
    ends, and the one deciding where the socket connects is not this one.
    """
    if "\\" in url:
        return None
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https") or not parts.hostname or "@" in parts.netloc:
        return None
    default_port = 443 if scheme == "https" else 80
    return scheme, parts.hostname.lower(), port if port is not None else default_port


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect, so the credential cannot follow one either.

    urllib's stock handler copies every ordinary header onto the redirected
    request — ``Authorization`` included, cross-origin and onto ``http://``
    alike. The API does not issue redirects, so a 3xx means something between
    here and the API is steering the request elsewhere. Returning ``None``
    makes urllib raise the 3xx as an ``HTTPError``, which ``_request`` turns
    into a non-retryable ``ImageraAPIError``.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102, ARG002
        return None


def _segment(value: str, name: str = "id") -> str:
    """Percent-encode one path segment.

    A model given as a dict, or an id that is ``None``, is named here, before
    anything is sent.

    ``safe=""`` is the whole point: ``urllib.parse.quote`` defaults to
    ``safe="/"``, so an id containing a slash would be spliced into the URL as a
    PATH SEPARATOR and address a different route — ``req/9`` would become
    ``/v1/queue/requests/req/9/status``, which matches nothing and 404s with a
    confusing message. The JS client's ``encodeURIComponent`` already encodes
    ``/``; this is the same behaviour, spelled out because the default here is
    the unsafe one.
    """
    if not isinstance(value, str) or not value.strip():
        got = "an empty string" if isinstance(value, str) else type(value).__name__
        raise TypeError(
            "The first argument is the model's id, for example 'nano-banana-2', "
            f"and the second its input; got {got}."
            if name == "model"
            else f"This call needs an id, such as the request_id of a submit; got {got}."
        )
    return urllib.parse.quote(value, safe="")


class _Namespace:
    """Attribute access over the parent client, so `imagera.models.list()` reads well."""

    def __init__(self, client: "Imagera") -> None:
        self._client = client


class _Models(_Namespace):
    def list(self) -> List[JSONObject]:
        """Every callable model. Prices here are live server state, not cached."""
        page = self._client._request("GET", CONTRACT["endpoints"]["list_models"])
        return list(page.get("data", []))

    def get(self, model: str) -> JSONObject:
        """One model, with the input schema it validates against and its price table."""
        return self._client._request(
            "GET", CONTRACT["endpoints"]["get_model"].format(model=_segment(model, "model"))
        )


class _Pricing(_Namespace):
    def quote(self, model: str, input: Optional[JSONObject] = None) -> JSONObject:
        """What this exact body would cost, without running it.

        In credits, and in dollars where the key pays in dollars. Priced by the
        same calculator that charges.
        """
        return self._client._request(
            "POST",
            CONTRACT["endpoints"]["quote"],
            body={"model": model, "parameters": input or {}},
        )

    def estimate(self, model: str, input: Optional[JSONObject] = None) -> JSONObject:
        """The dollar price of the request you would submit, without running it.

        Returns ``usd``, ``credits`` and ``billing``. Nothing is charged.
        """
        return self._client._request(
            "POST",
            CONTRACT["endpoints"]["estimate"].format(model=_segment(model, "model")),
            body=input or {},
        )


class _Account(_Namespace):
    def get(self) -> JSONObject:
        """Who pays for this key: for a dollar-billed key, its balance, tier and limits."""
        return self._client._request("GET", CONTRACT["endpoints"]["account"])

    def usage(self, days: Optional[int] = None, group_by: Optional[str] = None) -> JSONObject:
        """Settled dollar spend by day and model for the last ``days`` days (1-90, default 30).

        ``group_by="key"`` adds each row's key; ``group_by="tag"`` gives one row per ``Imagera-Tags`` tag (a
        request with two tags counts under both; untagged requests come back with ``tag`` None).
        """
        if group_by is not None and group_by not in ("key", "tag"):
            raise ValueError('group_by must be "key" or "tag"')
        path = CONTRACT["endpoints"]["usage"]
        query = []
        if days is not None:
            query.append(f"days={int(days)}")
        if group_by is not None:
            query.append(f"group_by={group_by}")
        if query:
            path = f"{path}?{'&'.join(query)}"
        return self._client._request("GET", path)


class _Queue(_Namespace):
    def submit(
        self,
        model: str,
        input: JSONObject,
        idempotency_key: Optional[str] = None,
        webhook_url: Optional[str] = None,
        tags: Optional[Sequence[str]] = None,
    ) -> JSONObject:
        """Submit a generation. Returns when it is ACCEPTED, not when it is done.

        ``idempotency_key`` makes the submit safe to retry: the same key with the
        same body replays the original response and charges once.
        ``webhook_url`` sends this request's events to any page on the site of an
        endpoint you registered (``webhooks.register``), signed with that endpoint's
        secret. An address on another site is refused with ``webhook_not_configured``.
        ``tags`` labels the request (``Imagera-Tags``; up to 10, lowercase letters and
        digits first, then also ``_ . : -``). Recorded on keys billed from the API
        balance and answered back as ``tags``; read spend by tag with
        ``GET /v1/usage?group_by=tag``. The server refuses a malformed tag with 400.
        """
        path = CONTRACT["endpoints"]["submit"].format(model=_segment(model, "model"))
        if webhook_url:
            path = f"{path}?{CONTRACT['webhooks']['url_param']}={urllib.parse.quote(webhook_url, safe='')}"
        headers: Dict[str, str] = {}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        if tags:
            headers["Imagera-Tags"] = ",".join(tags)
        return self._client._request("POST", path, body=input, headers=headers or None)

    def status(self, request_id_or_url: str) -> JSONObject:
        """Current state. Pass the ``status_url`` from a submit when you have it."""
        return self._client._request("GET", self._resolve(request_id_or_url, "status"))

    def result(self, request_id_or_url: str, max_retries: Optional[int] = None) -> JSONObject:
        """The finished result.

        Raises ``ImageraAPIError`` with ``code='request_not_ready'`` while it is
        still running, so "not yet" cannot be mistaken for "no media".

        ``max_retries=0`` asks exactly once — used when the status has already
        reported a terminal failure and this call is only collecting the reason.
        """
        return self._client._request(
            "GET", self._resolve(request_id_or_url, "result"), max_retries=max_retries
        )

    def wait(
        self,
        request_id_or_url: str,
        on_status: Optional[Callable[[JSONObject], None]] = None,
        poll_interval: float = 2.0,
        timeout: float = 600.0,
    ) -> JSONObject:
        """Poll a submitted request until it is finished, and return its result.

        On timeout it raises ``ImageraTimeoutError`` carrying the request id: the
        generation is still running and can be collected later. It is NOT
        cancelled, because "I stopped waiting" and "throw the work away" are
        different intentions and only the caller knows which one this is.
        """
        deadline = time.monotonic() + timeout

        while True:
            status = self.status(request_id_or_url)
            if on_status:
                on_status(status)
            state = status.get("status", "")

            if is_terminal(state):
                # The result endpoint carries the sanitised reason and the
                # machine code for a failure, so it is asked either way.
                try:
                    # ``max_retries=0`` on a terminal failure: a failed
                    # generation answers 502 ``provider_error``, which the retry
                    # policy reads as transient and repeats — three calls for a
                    # verdict that cannot change. The status already told us the
                    # outcome; this call only collects the reason.
                    return self.result(
                        request_id_or_url, max_retries=None if state == "COMPLETED" else 0
                    )
                except ImageraAPIError as error:
                    # Status and result are two reads of a system that just
                    # changed state, so COMPLETED can briefly meet a 202
                    # ``request_not_ready``. The work IS done; one more poll
                    # costs nothing and raising here would be wrong.
                    if error.code != "request_not_ready":
                        raise

            if time.monotonic() >= deadline:
                request_id = status.get("request_id") or request_id_or_url
                raise ImageraTimeoutError(
                    f"Request {request_id} finished, but its result was still not ready after "
                    "the timeout. Poll its request_id to collect it."
                    if state == "COMPLETED"
                    else f"Request {request_id} was still {state} after the timeout. "
                    "It is still running — poll its request_id to collect it.",
                    request_id,
                )
            time.sleep(poll_interval)

    def cancel(self, request_id_or_url: str) -> JSONObject:
        """Cancel a queued request. Work already finished cannot be un-charged."""
        return self._client._request("PUT", self._resolve(request_id_or_url, "cancel"))

    @staticmethod
    def _resolve(request_id_or_url: str, endpoint: str) -> str:
        # An absolute URL is accepted here but NOT trusted: ``_request`` still
        # refuses one outside ``base_url``'s origin before attaching the key.
        if isinstance(request_id_or_url, str) and request_id_or_url.lower().startswith(
            ("http://", "https://")
        ):
            return request_id_or_url
        return CONTRACT["endpoints"][endpoint].format(id=_segment(request_id_or_url))


class _Webhooks(_Namespace):
    def list(self) -> List[JSONObject]:
        """Your registered endpoints. Signing secrets are not readable here."""
        page = self._client._request("GET", CONTRACT["endpoints"]["webhook_endpoints"])
        return list(page.get("data", []))

    def register(self, url: str) -> JSONObject:
        """Register an endpoint. The signing secret is returned ONCE — store it now."""
        return self._client._request(
            "POST", CONTRACT["endpoints"]["webhook_endpoints"], body={"url": url}
        )

    def rotate(self, endpoint_id: str) -> JSONObject:
        """Rotate a signing secret. The previous one verifies during an overlap window."""
        return self._client._request(
            "POST",
            CONTRACT["endpoints"]["webhook_endpoint_rotate"].format(id=_segment(endpoint_id)),
        )

    def disable(self, endpoint_id: str) -> JSONObject:
        """Stop delivering to an endpoint."""
        return self._client._request(
            "DELETE",
            CONTRACT["endpoints"]["webhook_endpoint"].format(id=_segment(endpoint_id)),
        )


class Imagera:
    """The Imagera API client.

    :param api_key: defaults to ``$IMAGERA_API_KEY``. Keys are created at
        https://platform.imagera.ai/keys.
    :param base_url: override for a non-production environment.
    :param timeout: per-request socket timeout in seconds.
    :param max_retries: automatic retries for a request that is SAFE to repeat.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: float = 60.0,
        max_retries: int = 2,
        opener: Optional[Callable[..., Any]] = None,
    ) -> None:
        key = api_key or os.environ.get(CONTRACT["auth"]["env_var"])
        if not key:
            raise ValueError(
                "No API key. Pass api_key=... or set "
                f"{CONTRACT['auth']['env_var']}. "
                "Keys are created at https://platform.imagera.ai/keys."
            )
        self._api_key = key
        self.base_url = (base_url or CONTRACT["base_url"]).rstrip("/")
        origin = _origin(self.base_url)
        if origin is None:
            raise ValueError(f"base_url must be an absolute http(s) URL; got {self.base_url!r}.")
        #: The only origin this client sends the key to. See ``_credential_safe_url``.
        self._origin = origin
        self._timeout = timeout
        self._max_retries = max_retries
        # Injectable transport so the tests can drive every branch without a
        # socket. Defaults to an opener that refuses redirects (see
        # ``_RefuseRedirects``).
        self._opener = opener or urllib.request.build_opener(_RefuseRedirects()).open

        self.models = _Models(self)
        self.pricing = _Pricing(self)
        self.account = _Account(self)
        self.queue = _Queue(self)
        self.webhooks = _Webhooks(self)

    # ── Transport ─────────────────────────────────────────────────────────

    def _credential_safe_url(self, path_or_url: str) -> str:
        """The URL to call — only ever on ``base_url``'s origin.

        The queue methods accept absolute URLs, and those arrive from places
        this client does not control: a stored ``status_url``, a webhook
        payload, a command-line argument. Sending ``Authorization`` to whatever
        URL was passed handed the caller's key to any host that could get its
        URL into one of those, and an ``http://`` URL put it on the wire in
        clear text. So scheme, host and port must equal ``base_url``'s. Custom
        proxies may receive origin URLs; pass the request id to poll through
        the configured proxy. Raises before any network I/O.
        """
        if path_or_url.startswith("/"):
            return f"{self.base_url}{path_or_url}"
        origin = _origin(path_or_url)
        if origin != self._origin:
            raise ValueError(
                f"Refusing to send the API key to {origin or repr(path_or_url)}: this client "
                f"only talks to {self._origin}. Pass the request id, or set base_url to the "
                "environment that issued this URL."
            )
        return path_or_url

    def _should_retry(
        self,
        error: ImageraAPIError,
        attempt: int,
        method: str,
        idempotent: bool,
        max_retries: int,
    ) -> bool:
        """Is this attempt safe to repeat?

        GET is idempotent by definition. A POST is only repeatable when the
        caller supplied an ``Idempotency-Key``, which is what lets the server
        replay the first response instead of running — and charging for — a
        second generation. A submit without one is never retried, however
        retryable the status looks: a 429 can be returned after the work was
        already queued.
        """
        if attempt >= max_retries:
            return False
        if not error.retryable:
            return False
        return method in ("GET", "HEAD") or idempotent

    def _request(
        self,
        method: str,
        path_or_url: str,
        body: Optional[JSONObject] = None,
        headers: Optional[Dict[str, str]] = None,
        max_retries: Optional[int] = None,
    ) -> JSONObject:
        url = self._credential_safe_url(path_or_url)
        idempotent = bool(headers and headers.get("Idempotency-Key"))
        retry_budget = self._max_retries if max_retries is None else max_retries
        payload = json.dumps(body).encode("utf-8") if body is not None else None

        attempt = 0
        while True:
            request = urllib.request.Request(url, data=payload, method=method)
            for name, value in (headers or {}).items():
                request.add_header(name, value)
            request.add_header("User-Agent", USER_AGENT)
            if payload is not None:
                request.add_header("Content-Type", "application/json")
            # Added last so nothing above can replace the credential, and as
            # an UNREDIRECTED header: urllib never copies those onto a
            # redirected request, so even a caller-supplied opener with the
            # stock redirect handler cannot carry the key to another host.
            request.add_unredirected_header(
                CONTRACT["auth"]["header"],
                f"{CONTRACT['auth']['scheme']} {self._api_key}",
            )

            try:
                with self._opener(request, timeout=self._timeout) as response:
                    raw = response.read()
                    if not raw:
                        return {}
                    # A 2xx IS NOT ALWAYS A SUCCESS. ``request_not_ready`` is
                    # HTTP 202, and urllib only raises for >= 400, so keying on
                    # "did it raise" returned the PROBLEM DOCUMENT as if it were
                    # a result — ``result["images"]`` simply missing, no error.
                    # RFC 9457 says the media type is the authority.
                    content_type = ""
                    response_headers = getattr(response, "headers", None)
                    if response_headers is not None:
                        content_type = (
                            response_headers.get("Content-Type")
                            or response_headers.get("content-type")
                            or ""
                        )
                    if PROBLEM_CONTENT_TYPE in content_type:
                        raise ImageraAPIError(
                            json.loads(raw.decode("utf-8")),
                            retry_after_seconds=_parse_retry_after(response_headers),
                        )
                    return json.loads(raw.decode("utf-8"))
            except urllib.error.HTTPError as http_error:
                error = _problem_from_http_error(http_error)
                if not self._should_retry(error, attempt, method, idempotent, retry_budget):
                    raise error from None
                # The server's own Retry-After beats any backoff we would
                # invent — it is the only party that knows when the window
                # rolls — but it is CAPPED. Honouring it unbounded means a
                # ``Retry-After: 3600`` turns a library call into a one-hour
                # block with no output and no way to tell it from a hang. Past
                # the cap the wait is not something to sit through, so the
                # refusal is handed back and the caller decides.
                max_backoff = 30.0
                server_wait = error.retry_after_seconds
                if server_wait is not None and server_wait > max_backoff:
                    raise error from None
                delay = server_wait if server_wait is not None else min(8.0, 0.5 * (2**attempt))
                time.sleep(delay)
                attempt += 1

    # ── The convenience most callers want ─────────────────────────────────

    def subscribe(
        self,
        model: str,
        input: JSONObject,
        on_status: Optional[Callable[[JSONObject], None]] = None,
        poll_interval: float = 2.0,
        timeout: float = 600.0,
        idempotency_key: Optional[str] = None,
    ) -> JSONObject:
        """Submit, then wait for the result.

        Polls the returned request id through the configured base_url, including
        when a custom proxy receives foreign origin URLs.

        On timeout it raises ``ImageraTimeoutError``; ``queue.wait`` says what
        that means and collects the request later.
        """
        job = self.queue.submit(model, input, idempotency_key=idempotency_key)
        return self.queue.wait(
            job["request_id"], on_status=on_status, poll_interval=poll_interval, timeout=timeout
        )

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def files(result: JSONObject) -> Sequence[JSONObject]:
        """The media a result carries, whatever key it arrived under.

        Media sits at the TOP LEVEL of the result under the model's output key
        (``images`` for an image model, ``videos`` for a video one). There is no
        ``data`` field on this shape — that belongs to the webhook envelope only.
        """
        for key in OUTPUT_KEYS:
            value = result.get(key)
            if isinstance(value, list):
                return value
        return []

    @staticmethod
    def urls(result: JSONObject) -> Iterable[str]:
        """Just the download URLs, in order."""
        return [item["url"] for item in Imagera.files(result) if isinstance(item, dict) and "url" in item]
