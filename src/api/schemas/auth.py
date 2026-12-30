from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from database.security import MIN_PASSWORD_LENGTH


class RegisterRequest(BaseModel):
    """There is deliberately no `role` field: sign-ups are always viewers."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254,
                                            pattern=r"^[^\s@:\x00]+@[^\s@:\x00]+$")]
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)

    @field_validator("name")
    @classmethod
    def _no_nul(cls, value):
        if "\x00" in value:
            raise ValueError("must not contain NUL characters")
        return value


class RegisteredUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    email: str
    role: Literal["viewer"]
