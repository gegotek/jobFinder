from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, Field, PlainSerializer, WithJsonSchema


def _utf8(value: str) -> str:
    value.encode("utf-8")
    return value


def _z(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


Utf8Str = Annotated[str, AfterValidator(_utf8)]
DbInt = Annotated[int, Field(ge=-(2**63), le=2**63 - 1)]
ApiDateTime = Annotated[
    datetime,
    PlainSerializer(_z, return_type=str, when_used="json"),
    WithJsonSchema({"type": "string", "format": "date-time"}),
]
