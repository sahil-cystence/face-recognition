"""API-wide conventions: pagination, one error shape, and its documentation."""

from django.http import Http404
from rest_framework import exceptions, filters
from rest_framework.pagination import PageNumberPagination
from rest_framework.views import exception_handler as drf_exception_handler


class Pagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 200


class SearchFilter(filters.SearchFilter):
    """Documents `search` only on the lists that support it."""

    def get_schema_operation_parameters(self, view):
        if not getattr(view, "search_fields", None):
            return []
        return super().get_schema_operation_parameters(view)


def _flatten(detail, prefix=""):
    """Turn nested serializer errors into {"field.child": ["message"]}."""
    if isinstance(detail, dict):
        flat = {}
        for key, value in detail.items():
            flat.update(_flatten(value, f"{prefix}.{key}" if prefix else str(key)))
        return flat
    if isinstance(detail, list) and any(isinstance(item, (dict, list)) for item in detail):
        flat = {}
        for index, item in enumerate(detail):
            flat.update(_flatten(item, f"{prefix}.{index}" if prefix else str(index)))
        return flat
    messages = detail if isinstance(detail, list) else [detail]
    return {prefix or "non_field_errors": [str(message) for message in messages]}


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, exceptions.ValidationError):
        response.data = {
            "code": "validation_error",
            "message": "The request is invalid.",
            "errors": _flatten(exc.detail),
        }
        return response
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    detail = getattr(exc, "detail", None)
    if isinstance(detail, dict):  # simplejwt raises {"detail": ..., "code": ..., "messages": ...}
        code, message = detail.get("code", "error"), detail.get("detail", "")
    else:
        code = getattr(detail, "code", "permission_denied")
        message = detail or "You do not have permission to perform this action."
    response.data = {"code": str(code), "message": str(message), "errors": {}}
    return response


_ERRORS = {
    "400": "Validation failed; `errors` maps each field to its messages.",
    "401": "Missing, invalid or expired access token.",
    "403": "The signed-in role is not allowed to do this.",
    "404": "Not found.",
    "409": "The request conflicts with the current state.",
    "429": "Too many attempts; retry later.",
}


def document_error_responses(result, generator, request, public):
    """drf-spectacular hook: every operation documents its error responses the same way."""
    result["components"]["schemas"]["Error"] = {
        "type": "object",
        "required": ["code", "message", "errors"],
        "properties": {
            "code": {"type": "string", "example": "validation_error"},
            "message": {"type": "string", "example": "The request is invalid."},
            "errors": {
                "type": "object",
                "additionalProperties": {"type": "array", "items": {"type": "string"}},
                "example": {"employee_code": ["This field must be unique."]},
            },
        },
    }
    for path, operations in result["paths"].items():
        for method, operation in operations.items():
            is_auth = path.startswith("/api/v1/auth/login") or path.startswith(
                "/api/v1/auth/refresh"
            )
            codes = {"401"}
            if not is_auth:
                codes.add("403")
            if path.endswith("/login/"):
                codes.add("429")
            if method in {"post", "put", "patch"} or operation.get("parameters"):
                codes.add("400")
            if "{" in path:
                codes.add("404")
            for code in sorted(codes):  # A stable order keeps openapi.yaml diffs clean.
                operation["responses"].setdefault(
                    code,
                    {
                        "description": _ERRORS[code],
                        "content": {
                            "application/json": {"schema": {"$ref": "#/components/schemas/Error"}}
                        },
                    },
                )
    return result


class Conflict(exceptions.APIException):
    status_code = 409
    default_code = "conflict"
    default_detail = "The request conflicts with the current state."
