from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models import UserRole

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def _clean_text(value: str) -> str:
    if not isinstance(value, str):
        return value
    value = value.strip()
    if _CONTROL_RE.search(value):
        raise ValueError("must not contain control characters")
    return value


def _normalize_email(value: str) -> str:
    if not isinstance(value, str):
        return value
    return value.strip().lower()


_MULTILINE_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def _clean_multiline(value: str) -> str:
    if not isinstance(value, str):
        return value
    value = value.strip()
    if _MULTILINE_CONTROL_RE.search(value):
        raise ValueError("must not contain control characters")
    return value


def _optional_text(value):
    if value is None:
        return None
    v = _clean_text(value)
    return v or None


def _optional_multiline(value):
    if value is None:
        return None
    v = _clean_multiline(value)
    return v or None


def _blank_to_none(value):
    return None if value in (None, "") else value


def _clean_phone(value):
    if not isinstance(value, str):
        return value
    v = value.strip()
    if v and not re.match(r"^[0-9+\-()\s]+$", v):
        raise ValueError("invalid phone number")
    return v or None


class LoginIn(BaseModel):

    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=255)

    _norm_email = field_validator("email", mode="before")(_normalize_email)

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        if not _EMAIL_RE.match(value):
            raise ValueError("invalid email address")
        return value


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=8, max_length=255)
    company: str = Field(min_length=1, max_length=255)
    role: str = Field(min_length=1, max_length=255)

    _clean_fields = field_validator("name", "company", "role", mode="before")(
        _clean_text
    )
    _norm_email = field_validator("email", mode="before")(_normalize_email)

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        if not _EMAIL_RE.match(value):
            raise ValueError("invalid email address")
        return value


class UserOut(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    role: str | None = None

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str
    user: UserOut


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    manager: str = Field(min_length=1, max_length=255)
    sponsor: str = Field(min_length=1, max_length=255)
    contact_email: str = Field(min_length=1, max_length=320)
    contact_phone: str | None = Field(default=None, max_length=50)
    description: str | None = None
    expected_start_date: date | None = None
    expected_end_date: date | None = None
    expected_savings: Decimal | None = Field(default=None, ge=0)
    estimated_costs: Decimal | None = Field(default=None, ge=0)
    problem: str = Field(min_length=1)
    objective: str = Field(min_length=1)
    goals_metrics: str | None = None
    expected_deliverables: str | None = None

    _clean_names = field_validator("name", "manager", "sponsor", mode="before")(
        _clean_text
    )
    _clean_required_text = field_validator("problem", "objective", mode="before")(
        _clean_multiline
    )
    _clean_optional_text = field_validator(
        "description", "goals_metrics", "expected_deliverables", mode="before"
    )(_optional_multiline)
    _clean_contact_phone = field_validator("contact_phone", mode="before")(_clean_phone)
    _norm_email = field_validator("contact_email", mode="before")(_normalize_email)
    _blank_optionals = field_validator(
        "expected_start_date",
        "expected_end_date",
        "expected_savings",
        "estimated_costs",
        mode="before",
    )(_blank_to_none)

    @field_validator("contact_email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        if not _EMAIL_RE.match(value):
            raise ValueError("invalid email address")
        return value

    @model_validator(mode="after")
    def _check_dates(self) -> "ProjectIn":
        if (
            self.expected_start_date is not None
            and self.expected_end_date is not None
            and self.expected_end_date < self.expected_start_date
        ):
            raise ValueError("expected_end_date must not be before expected_start_date")
        return self


class ProjectOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    description: str | None = None
    status: str
    manager: str
    sponsor: str
    contact_email: str
    contact_phone: str | None = None
    expected_start_date: date | None = None
    expected_end_date: date | None = None
    expected_savings: Decimal | None = None
    estimated_costs: Decimal | None = None
    problem: str
    objective: str
    goals_metrics: str | None = None
    expected_deliverables: str | None = None
    created_at: datetime
    updated_at: datetime
    my_role: UserRole | None = None

    @field_validator("status", "my_role", mode="before")
    @classmethod
    def _enum_value(cls, v):
        return v.value if hasattr(v, "value") else v


class CompanyUserOut(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    role: str | None = None

    model_config = {"from_attributes": True}


class MemberOut(BaseModel):

    user_id: uuid.UUID
    name: str
    email: str
    role: str

    @field_validator("role", mode="before")
    @classmethod
    def _enum_value(cls, v):
        return v.value if hasattr(v, "value") else v


class MemberIn(BaseModel):
    user_id: uuid.UUID
    role: UserRole


class MemberRoleIn(BaseModel):
    role: UserRole


class RequirementIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    type: Literal["functional", "non_functional", "business_rule"]
    priority: Literal["low", "medium", "high"]
    actor: str = Field(min_length=1, max_length=255)
    acceptance_criteria: str = Field(min_length=1)
    business_rules: str | None = None
    dependencies: str | None = None

    _clean_names = field_validator("title", "actor", mode="before")(_clean_text)
    _clean_required_text = field_validator(
        "description", "acceptance_criteria", mode="before"
    )(_clean_multiline)
    _clean_optional_text = field_validator(
        "business_rules", "dependencies", mode="before"
    )(_optional_multiline)


class RequirementUpdate(BaseModel):
    title: str = Field(default=None, min_length=1, max_length=255)
    description: str = Field(default=None, min_length=1)
    priority: Literal["low", "medium", "high"] = None
    actor: str = Field(default=None, min_length=1, max_length=255)
    acceptance_criteria: str = Field(default=None, min_length=1)
    business_rules: str | None = None
    dependencies: str | None = None

    _clean_names = field_validator("title", "actor", mode="before")(_clean_text)
    _clean_required_text = field_validator(
        "description", "acceptance_criteria", mode="before"
    )(_clean_multiline)
    _clean_optional_text = field_validator(
        "business_rules", "dependencies", mode="before"
    )(_optional_multiline)


class RequirementStatusUpdate(BaseModel):
    status: Literal[
        "draft", "in_review", "approved", "rejected", "changes_requested"
    ]
    note: str | None = None

    _clean_note = field_validator("note", mode="before")(_optional_multiline)


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=5000)

    _clean_body = field_validator("body", mode="before")(_clean_multiline)


class CommentOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    requirement_id: uuid.UUID
    author_id: uuid.UUID
    author_name: str
    body: str
    created_at: datetime
    updated_at: datetime


class AttachmentOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    requirement_id: uuid.UUID
    uploaded_by_id: uuid.UUID
    uploaded_by_name: str
    filename: str
    content_type: str
    size_bytes: int
    created_at: datetime
    updated_at: datetime


class AuditLogOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    actor_id: uuid.UUID
    actor_name: str
    action: str
    summary: str
    changes: dict | None = None
    created_at: datetime

    @field_validator("action", mode="before")
    @classmethod
    def _enum_value(cls, v):
        return v.value if hasattr(v, "value") else v


class EventBatchOut(BaseModel):
    cursor: datetime
    events: list[AuditLogOut]


class RequirementOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    code: str
    project_id: uuid.UUID
    author_id: uuid.UUID
    title: str
    description: str
    type: str
    status: str
    priority: str
    actor: str
    acceptance_criteria: str
    business_rules: str | None = None
    dependencies: str | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("type", "status", "priority", mode="before")
    @classmethod
    def _enum_value(cls, v):
        return v.value if hasattr(v, "value") else v
