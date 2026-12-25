from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError
from imagera import CONTRACT, ImageraAPIError

from media.tool import connect, readable


class ImageraProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        """Asks for the key's last request. Every kind of key may do that, and it costs nothing."""
        try:
            connect(credentials)._request("GET", f"{CONTRACT['endpoints']['requests']}?limit=1")
        except ImageraAPIError as error:
            raise ToolProviderCredentialValidationError(readable(error)) from None
        except OSError as error:
            raise ToolProviderCredentialValidationError(f"The Imagera API could not be reached: {error}") from None
