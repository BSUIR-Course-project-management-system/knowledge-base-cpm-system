from pydantic import BaseModel, EmailStr, ConfigDict, field_validator
from datetime import datetime
import uuid
import re

MAX_TECH_LENGTH = 50
MAX_TECHNOLOGIES = 10
PASSWORD_MIN_LENGTH = 8


def validate_password_strength(value: str) -> str:
    if len(value) < PASSWORD_MIN_LENGTH:
        raise ValueError(
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
        )
    if not any(char.isupper() for char in value):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not any(char.islower() for char in value):
        raise ValueError("Password must contain at least one lowercase letter.")
    if not any(char.isdigit() for char in value):
        raise ValueError("Password must contain at least one digit.")
    if not any(not char.isalnum() and not char.isspace() for char in value):
        raise ValueError("Password must contain at least one special character.")
    return value


class LoginSchema(BaseModel):
    login: str
    password: str


class TokenResponseSchema(BaseModel):
    access_token: str
    refresh_token: str


class TokenCreateSchema(BaseModel):
    jti: str
    user_id: uuid.UUID
    family_id: str
    expires_at: datetime
    replaced_by_jti: str | None = None


class StudentRegistrationSchema(BaseModel):
    first_name: str
    surname: str
    middle_name: str | None = None
    group: str
    student_number: str
    email: EmailStr
    password: str
    password_confirm: str
    role: str = "student"

    @field_validator("password", mode="after")
    @classmethod
    def password_matches_policy(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("student_number", mode="after")
    @classmethod
    def valid_student_number(cls, value: str) -> str:
        if not re.fullmatch(r"^(?:[1-9][0-9]{7}|0[1-9][0-9]{6})$", value):
            raise ValueError(
                "Invalid student number. Must be 8 digits, optionally starting with a single zero."
            )
        return value

    @field_validator("group", mode="after")
    @classmethod
    def valid_group(cls, value: str) -> str:
        if not re.fullmatch(r"^(?:[1-9][0-9]{5}|0[1-9][0-9]{4})$", value):
            raise ValueError(
                "Invalid group. Must be 6 digits, optionally starting with a single zero."
            )
        return value


class TeacherRegistrationSchema(BaseModel):
    first_name: str
    surname: str
    middle_name: str | None = None
    email: EmailStr
    password: str
    password_confirm: str
    role: str = "teacher"

    @field_validator("password", mode="after")
    @classmethod
    def password_matches_policy(cls, value: str) -> str:
        return validate_password_strength(value)


class RequestRefreshSchema(BaseModel):
    refresh_token: str


class AdminUserUpdateSchema(BaseModel):
    email: EmailStr | None = None
    student_number: str | None = None
    role: str | None = None


class StudentProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    first_name: str
    surname: str
    middle_name: str | None
    group: str
    technologies: list[str]


class TeacherProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    first_name: str
    surname: str
    middle_name: str | None


class StudentUpdateSchema(BaseModel):
    email: EmailStr | None = None
    first_name: str | None = None
    surname: str | None = None
    middle_name: str | None = None
    group: str | None = None
    technologies: list[str] | None = None

    @field_validator("technologies", mode="after")
    @classmethod
    def normalize_technologies(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        seen: set[str] = set()
        for raw in value:
            name = raw.strip()
            if not name:
                continue
            if len(name) > MAX_TECH_LENGTH:
                raise ValueError(
                    f"Technology name too long (max {MAX_TECH_LENGTH}): {name!r}"
                )
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(name)
        if len(cleaned) > MAX_TECHNOLOGIES:
            raise ValueError(f"Too many technologies (max {MAX_TECHNOLOGIES})")
        return cleaned


class TeacherUpdateSchema(BaseModel):
    email: EmailStr | None = None
    first_name: str | None = None
    surname: str | None = None
    middle_name: str | None = None


class UserOutSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr | None
    student_number: str | None
    role: str

    student_profile: StudentProfileOut | None = None
    teacher_profile: TeacherProfileOut | None = None


class CurrentUserOutSchema(BaseModel):
    user_id: uuid.UUID
    role: str
    sid: str
