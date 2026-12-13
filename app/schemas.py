import re
import time
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Service = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.-]{1,64}$")]
EventId = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.:-]{1,96}$")]
TraceId = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
SpanId = Annotated[str, Field(pattern=r"^[a-f0-9]{16}$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Account(Strict):
    email: str = Field(
        min_length=3, max_length=200, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    )
    password: str = Field(min_length=12, max_length=128)


class Name(Strict):
    name: str = Field(min_length=1, max_length=60, pattern=r"^[\w .-]+$")


class Run(Strict):
    scenario: Literal["latency", "errors", "backpressure", "deadline"]
    target: Literal["inventory", "payments", "shipping"]
    intensity: int = Field(default=2, ge=1, le=3)
    duration: int = Field(default=20, ge=5, le=60)


class Event(Strict):
    service: Service
    ts: float

    @field_validator("ts")
    @classmethod
    def recent(cls, value):
        if not time.time() - 86400 <= value <= time.time() + 30:
            raise ValueError(
                "Timestamp must be within the last day and at most 30 seconds ahead"
            )
        return value


class Span(Event):
    trace_id: TraceId
    span_id: SpanId
    parent_id: SpanId | None = None
    duration_ms: float = Field(ge=0, le=3600000)
    status: int = Field(ge=100, le=599)


class Metric(Event):
    eid: EventId
    name: Service
    value: float
    unit: str = Field(default="", max_length=16)


class Log(Event):
    eid: EventId
    trace_id: TraceId | None = None
    level: Literal["DEBUG", "INFO", "WARN", "ERROR"]
    message: str = Field(min_length=1, max_length=512)

    @field_validator("message")
    @classmethod
    def clean(cls, value):
        value = re.sub(r"[\x00-\x1f\x7f]", " ", value)
        value = re.sub(r"(?i)bearer\s+\S+", "Bearer [redacted]", value)
        return re.sub(
            r"(?i)(password|token|secret|api[_-]?key)\s*[:=]\s*\S+",
            r"\1=[redacted]",
            value,
        )


class Deployment(Event):
    eid: EventId
    version: Service


class Status(Strict):
    state: Literal["investigating", "acknowledged", "resolved"]
