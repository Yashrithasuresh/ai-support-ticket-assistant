from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Status = Literal["Open", "In progress", "Waiting", "Resolved", "Closed"]
Priority = Literal["Low", "Medium", "High", "Urgent"]
Category = Literal["General", "Account", "Billing", "Technical", "Access"]
STATUSES = list(Status.__args__)
PRIORITIES = list(Priority.__args__)
CATEGORIES = list(Category.__args__)


class ValidatedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CreateTicket(ValidatedModel):
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=10, max_length=8000)
    requester: str = Field(min_length=2, max_length=100)
    priority: Priority = "Medium"
    category: Category = "General"


class UpdateTicket(ValidatedModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, min_length=10, max_length=8000)
    requester: str | None = Field(default=None, min_length=2, max_length=100)
    priority: Priority | None = None
    category: Category | None = None
    status: Status | None = None

    @field_validator("title", "description", "requester", "priority", "category", "status", mode="before")
    @classmethod
    def no_explicit_null(cls, value):
        if value is None:
            raise ValueError("Supply a value or omit this field.")
        return value


class GetTicket(ValidatedModel):
    reference: str = Field(pattern=r"^TKT-[A-Fa-f0-9]{8}$")


class UpdateArgs(GetTicket):
    changes: UpdateTicket
    expected_version: int | None = Field(default=None, ge=1)


class ListArgs(ValidatedModel):
    query: str = Field(default="", max_length=160)
    status: Status | None = None
    priority: Priority | None = None
    limit: int = Field(default=10, ge=1, le=25)
