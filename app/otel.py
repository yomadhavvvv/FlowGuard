"""Adapter for OpenTelemetry OTLP/HTTP JSON traces with HTTP status attributes."""

from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError
from .schemas import Span


class Attribute(BaseModel):
    key: str = Field(max_length=128)
    value: dict


class Resource(BaseModel):
    attributes: list[Attribute] = Field(default_factory=list, max_length=128)


class WireSpan(BaseModel):
    traceId: str
    spanId: str
    parentSpanId: str | None = None
    startTimeUnixNano: int = Field(gt=0)
    endTimeUnixNano: int = Field(gt=0)
    attributes: list[Attribute] = Field(default_factory=list, max_length=128)


class Scope(BaseModel):
    spans: list[WireSpan] = Field(max_length=256)


class ResourceSpans(BaseModel):
    resource: Resource
    scopeSpans: list[Scope] = Field(max_length=32)


class Export(BaseModel):
    resourceSpans: list[ResourceSpans] = Field(min_length=1, max_length=32)


def convert(export):
    result = []
    for resource in export.resourceSpans:
        attrs = {a.key: a.value for a in resource.resource.attributes}
        name = attrs.get("service.name", {}).get("stringValue")
        for scope in resource.scopeSpans:
            for s in scope.spans:
                attrs = {a.key: a.value for a in s.attributes}
                http = attrs.get(
                    "http.response.status_code", attrs.get("http.status_code", {})
                )
                if not name or "intValue" not in http:
                    raise HTTPException(
                        422,
                        "Expected service.name and HTTP response status on each span",
                    )
                try:
                    result.append(
                        Span(
                            service=name,
                            ts=s.startTimeUnixNano / 1e9,
                            trace_id=s.traceId,
                            span_id=s.spanId,
                            parent_id=s.parentSpanId or None,
                            status=http["intValue"],
                            duration_ms=(s.endTimeUnixNano - s.startTimeUnixNano) / 1e6,
                        )
                    )
                except ValidationError:
                    raise HTTPException(
                        422, "Invalid HTTP span measurement or identifier"
                    )
                if len(result) > 256:
                    raise HTTPException(413, "Export at most 256 spans per batch")
    if not result:
        raise HTTPException(422, "No HTTP spans supplied")
    return result
