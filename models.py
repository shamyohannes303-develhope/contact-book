from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ContactEntry(BaseModel):
    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    phone: str = Field(default="")
    email: str = Field(default="")
    tag: str = Field(default="")
    note: str = Field(default="")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        if not value:
            return value
        digits = re.sub(r"\D", "", value)
        if len(digits) < 5:
            raise ValueError("phone must have at least 5 digits")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if not value:
            return value
        if not _EMAIL_RE.match(value):
            raise ValueError("email format looks invalid")
        return value.lower()


def validate_contacts_dict(data: dict[str, Any]) -> tuple[dict[str, ContactEntry], list[str]]:
    valid: dict[str, ContactEntry] = {}
    errors: list[str] = []

    for name, raw in data.items():
        if not isinstance(raw, dict):
            errors.append(f"{name}: entry must be an object")
            continue
        try:
            valid[name] = ContactEntry.model_validate(raw)
        except ValidationError as exc:
            first = exc.errors()[0] if exc.errors() else {"msg": "invalid entry"}
            loc = ".".join(str(p) for p in first.get("loc", ()))
            msg = first.get("msg", "invalid value")
            errors.append(f"{name}.{loc}: {msg}" if loc else f"{name}: {msg}")

    return valid, errors
