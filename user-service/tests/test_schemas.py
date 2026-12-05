import pytest
from pydantic import ValidationError

from app.schemas import (
    MAX_TECH_LENGTH,
    MAX_TECHNOLOGIES,
    StudentRegistrationSchema,
    StudentUpdateSchema,
    TeacherRegistrationSchema,
)
from tests.conftest import student_payload, teacher_payload


class TestStudentRegistrationValidation:
    def test_rejects_invalid_student_number(self):
        with pytest.raises(ValidationError, match="Invalid student number"):
            StudentRegistrationSchema(**student_payload(student_number="12345"))

    def test_rejects_invalid_group(self):
        with pytest.raises(ValidationError, match="Invalid group"):
            StudentRegistrationSchema(**student_payload(group="42"))

    def test_accepts_group_and_number_starting_with_zero(self):
        schema = StudentRegistrationSchema(
            **student_payload(student_number="01234567", group="012345")
        )

        assert schema.student_number == "01234567"
        assert schema.group == "012345"


class TestTechnologiesNormalization:
    def test_strips_and_removes_duplicates_case_insensitively(self):
        schema = StudentUpdateSchema(
            technologies=["Python", " FastAPI ", "python", "", "  "]
        )

        assert schema.technologies == ["Python", "FastAPI"]

    def test_none_is_kept_as_none(self):
        assert StudentUpdateSchema(technologies=None).technologies is None

    def test_rejects_too_long_technology_name(self):
        with pytest.raises(ValidationError, match="too long"):
            StudentUpdateSchema(technologies=["x" * (MAX_TECH_LENGTH + 1)])

    def test_rejects_too_many_technologies(self):
        names = [f"tech-{i}" for i in range(MAX_TECHNOLOGIES + 1)]

        with pytest.raises(ValidationError, match="Too many technologies"):
            StudentUpdateSchema(technologies=names)


class TestPasswordPolicy:
    @pytest.mark.parametrize(
        ("password", "message"),
        [
            ("Secr3t!", "at least 8 characters"),
            ("secret123!", "uppercase letter"),
            ("SECRET123!", "lowercase letter"),
            ("Secret!!!", "one digit"),
            ("Secret123", "special character"),
        ],
    )
    def test_rejects_weak_password(self, password, message):
        with pytest.raises(ValidationError, match=message):
            StudentRegistrationSchema(
                **student_payload(password=password, password_confirm=password)
            )

    def test_accepts_compliant_password(self):
        schema = StudentRegistrationSchema(
            **student_payload(password="Secret123!", password_confirm="Secret123!")
        )

        assert schema.password == "Secret123!"

    def test_teacher_password_uses_same_policy(self):
        with pytest.raises(ValidationError, match="uppercase letter"):
            TeacherRegistrationSchema(
                **teacher_payload(password="secret123!", password_confirm="secret123!")
            )
