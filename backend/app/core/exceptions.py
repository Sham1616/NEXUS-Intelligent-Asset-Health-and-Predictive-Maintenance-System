from typing import Any, Dict, Optional


class NexusError(Exception):
    """Base domain exception with HTTP status code and structured detail."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: str = "BAD_REQUEST",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}


class NotFoundError(NexusError):
    def __init__(self, message: str = "Resource not found", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message, status_code=404, error_code="NOT_FOUND", details=details)


class ConflictError(NexusError):
    def __init__(self, message: str = "Resource conflict", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message, status_code=409, error_code="CONFLICT", details=details)


class ValidationError(NexusError):
    def __init__(self, message: str = "Validation failed", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message, status_code=422, error_code="VALIDATION_ERROR", details=details)


class ForbiddenError(NexusError):
    def __init__(self, message: str = "Permission denied", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message, status_code=403, error_code="FORBIDDEN", details=details)


class UnauthorizedError(NexusError):
    def __init__(self, message: str = "Authentication required", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message, status_code=401, error_code="UNAUTHORIZED", details=details)
