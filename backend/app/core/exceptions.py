from __future__ import annotations

from fastapi import status


class DataBridgeError(Exception):
    """Base structured domain exception mapped cleanly to HTTP responses without leaking secrets."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code: str = "internal_error"

    def __init__(self, message: str, *, error_code: str | None = None, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        if error_code:
            self.error_code = error_code
        if status_code:
            self.status_code = status_code


class InvalidMongoUriError(DataBridgeError):
    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "invalid_connection_uri"


class MongoAuthenticationError(DataBridgeError):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "authentication_failed"


class MongoServerUnavailableError(DataBridgeError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "server_unavailable"


class MongoNetworkTimeoutError(DataBridgeError):
    status_code = status.HTTP_504_GATEWAY_TIMEOUT
    error_code = "network_timeout"


class MongoInsufficientPermissionsError(DataBridgeError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "insufficient_permissions"


class MongoUnsupportedConfigError(DataBridgeError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    error_code = "unsupported_configuration"
