from rest_framework import status
from rest_framework.response import Response

from core.message_bag import MessageBag


def invalid(field: str) -> Response:
    return Response(
        {"_message": MessageBag.DATA_IS_INVALID.format(data=field)},
        status=status.HTTP_422_UNPROCESSABLE_ENTITY,
    )


def not_found(what: str = "Guest") -> Response:
    return Response(
        {"_message": MessageBag.DATA_NOT_FOUND.format(data=what)},
        status=status.HTTP_404_NOT_FOUND,
    )


def invalid_data(serializer) -> Response:
    field = next(iter(serializer.errors))
    return Response(
        {"_message": MessageBag.DATA_IS_INVALID.format(data=field), **serializer.errors},
        status=status.HTTP_422_UNPROCESSABLE_ENTITY,
    )
