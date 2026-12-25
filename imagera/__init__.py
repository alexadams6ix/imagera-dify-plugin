"""Official Python client for the Imagera API.

    from imagera import Imagera

    imagera = Imagera()                      # reads IMAGERA_API_KEY
    result = imagera.subscribe(
        "nano-banana-2",
        {"prompt": "a lighthouse at dusk, long exposure"},
    )
    print(result["images"][0]["url"])

Submissions are asynchronous: ``queue.submit`` returns as soon as the job is
accepted, and ``subscribe`` is the convenience that submits and then polls until
the request reaches a terminal state.

Standard library only: no dependencies.
"""

from .client import Imagera
from .errors import ImageraAPIError, ImageraTimeoutError
from .contract import API_ERROR_CODES, CONTRACT, QUEUE_STATUSES, SDK_VERSION, is_terminal
from .webhooks import verify_standard_webhook_signature, verify_webhook_signature

__all__ = [
    "API_ERROR_CODES",
    "SDK_VERSION",
    "Imagera",
    "ImageraAPIError",
    "ImageraTimeoutError",
    "CONTRACT",
    "QUEUE_STATUSES",
    "is_terminal",
    "verify_standard_webhook_signature",
    "verify_webhook_signature",
]

__version__ = SDK_VERSION
