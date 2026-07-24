"""One error shape for the whole API: {"error": {"code", "message", "details"}}."""

from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.views import exception_handler as drf_exception_handler


class DomainError(APIException):
    """A business rule said no. Subclasses set the HTTP status and a stable code."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "domain_error"
    default_detail = "The request could not be completed."

    def __init__(self, detail=None, *, code=None, **details):
        super().__init__(detail=detail, code=code)
        self.code = code or self.default_code
        self.details = details


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, DomainError):
        code, message, details = exc.code, str(exc.detail), exc.details
    elif isinstance(exc, ValidationError):
        code, message, details = "validation_error", "Some fields are not valid.", response.data
    else:
        detail = response.data.get("detail", "") if isinstance(response.data, dict) else ""
        code, message, details = getattr(detail, "code", "error"), str(detail), {}

    response.data = {"error": {"code": code, "message": message, "details": details}}
    return response
