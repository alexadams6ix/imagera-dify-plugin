"""Files in and out.

In: Dify's own file links may only open inside Dify, so the bytes go to the account's storage at Imagera and the model gets that
link. Out: a finished file is handed to Dify as a file. Both ways only addresses of Imagera are ever called.
"""

import mimetypes
from typing import Any
from urllib.parse import urlsplit

import httpx
from dify_plugin.file.file import File
from imagera import CONTRACT, Imagera

from media.inputs import InputError

#: What every version of Dify takes from a plugin, agents included; a larger file is handed over as a link.
LARGEST_BYTES = 30 * 1024 * 1024
TIMEOUT = httpx.Timeout(300, connect=20)

#: The parameter of `media.inputs` a kind of file belongs to.
PARAMETERS = {"image": "pictures", "video": "videos", "audio": "sounds"}


def by_kind(attached: list[File] | None) -> dict[str, list[File]]:
    """The attached files under "pictures", "videos" and "sounds"."""
    kinds: dict[str, list[File]] = {}
    for file in attached or []:
        parameter = PARAMETERS.get(_type_of(file).split("/")[0])
        if parameter is None:
            raise InputError(f"{file.filename or 'This file'} is not a picture, a video or a sound.")
        kinds.setdefault(parameter, []).append(file)
    return kinds


def upload_all(client: Imagera, body: dict[str, Any]) -> dict[str, Any]:
    """The same body with a link in the place of every file."""

    def link(value: Any) -> Any:
        if isinstance(value, File):
            return _upload(client, value)
        return [link(one) for one in value] if isinstance(value, list) else value

    return {field: link(value) for field, value in body.items()}


def download(item: dict[str, Any]) -> tuple[bytes, dict[str, str]] | None:
    """The bytes of a finished file and what Dify wants to know about them, or None when only its link can be handed over."""
    blob, url = bytearray(), _ours(item["url"])
    try:
        with httpx.stream("GET", url, timeout=TIMEOUT) as answer:
            answer.raise_for_status()
            for chunk in answer.iter_bytes():
                blob += chunk
                if len(blob) > LARGEST_BYTES:
                    return None
    except httpx.HTTPError:
        return None  # The run is paid. An error here would make an agent run it again.
    return bytes(blob), {"mime_type": item["content_type"], "filename": item["file_name"]}


def _upload(client: Imagera, file: File) -> str:
    place = client._request("POST", CONTRACT["endpoints"]["create_file"], body={"content_type": _type_of(file)})
    size, most = len(file.blob), int(place["max_bytes"])
    if size > most:
        raise InputError(f"{file.filename or 'The file'} has {size / 1e6:.0f} MB; at most {most / 1e6:.0f} MB fit.")
    httpx.put(_ours(place["upload_url"]), content=file.blob, headers=place["headers"], timeout=TIMEOUT).raise_for_status()
    return place["url"]


def _type_of(file: File) -> str:
    kind = (file.mime_type or "").split(";")[0].strip().lower()
    return kind or mimetypes.guess_type(file.filename or f"file{file.extension or ''}")[0] or ""


def _ours(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "https" or not (parts.hostname or "").endswith(".imagera.ai"):
        raise ValueError("The API answered with an address outside imagera.ai; it was not opened.")
    return url
