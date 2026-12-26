"""What requests must look like. FastAPI answers 422 when they don't match."""

from typing import Annotated, Any
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

# Text that is trimmed, not empty and not huge.
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Step(BaseModel):
    tool: str
    inputs: Any = None
    result: Any = None
    error: str | None = None
    duration_ms: float | None = None


class Run(BaseModel):
    id: UUID
    agent: str
    question: Any = None
    steps: list[Step] = []
    answer: Any = None
    error: str | None = None
    started_at: AwareDatetime  # must include a time zone
    duration_ms: float = Field(ge=0, allow_inf_nan=False)


class NewProject(BaseModel):
    name: ShortText


class NewRule(BaseModel):
    tool: ShortText
    field: ShortText


class NewTest(BaseModel):
    expected: list[ShortText] = Field(min_length=1, max_length=20)


class Replay(BaseModel):
    """What the agent did when the Python package replayed a test."""

    steps: list[Step] = []
    answer: Any = None
    error: str | None = None
