import asyncio
import uuid
from datetime import datetime, timezone

from app.models import RefreshToken, StudentProfile, TeacherProfile, User
from app.repositories.profile import ProfileRepository
from app.repositories.token import TokenRepository
from app.repositories.user import UserRepository
from app.schemas import TokenCreateSchema


class FakeResult:
    def __init__(self, rows=(), rowcount=0) -> None:
        self.rows = rows
        self.rowcount = rowcount

    def scalars(self):
        return self

    def all(self):
        return list(self.rows)


class FakeSession:
    def __init__(self, scalar_result=None, rows=(), rowcount=0) -> None:
        self.scalar_result = scalar_result
        self.rows = rows
        self.rowcount = rowcount
        self.statements = []
        self.added = []
        self.flushes = []

    async def scalar(self, statement):
        self.statements.append(statement)
        return self.scalar_result

    async def execute(self, statement):
        self.statements.append(statement)
        return FakeResult(self.rows, self.rowcount)

    def add(self, obj) -> None:
        self.added.append(obj)

    async def flush(self, objects=None) -> None:
        self.flushes.append(objects)


def make_user(role: str = "teacher", **overrides) -> User:
    values = {
        "id": uuid.uuid4(),
        "email": "user@example.com",
        "student_number": None,
        "password_hash": "old-hash",
        "role": role,
    }
    values.update(overrides)
    return User(**values)


class TestUserRepository:
    def test_lookups_return_scalar_value(self):
        user = make_user()
        session = FakeSession(scalar_result=user)
        repo = UserRepository(session)

        assert asyncio.run(repo.get_by_id(user.id)) is user
        assert asyncio.run(repo.get_by_login("user@example.com")) is user
        assert asyncio.run(repo.get_by_login("42170201")) is user
        assert asyncio.run(repo.get_by_student_number("42170201")) is user
        assert asyncio.run(repo.get_by_email("user@example.com")) is user
        assert len(session.statements) == 5

    def test_email_and_student_number_existence(self):
        repo = UserRepository(FakeSession(scalar_result=1))

        assert asyncio.run(repo.email_exists("user@example.com")) is True
        assert asyncio.run(repo.student_number_exists("42170201")) is True

    def test_list_returns_all_rows(self):
        users = [make_user(), make_user()]
        repo = UserRepository(FakeSession(rows=users))

        assert asyncio.run(repo.list(limit=5, offset=10)) == users

    def test_create_adds_and_flushes_user(self):
        session = FakeSession()
        repo = UserRepository(session)

        user = asyncio.run(
            repo.create(
                email="new@example.com",
                student_number=None,
                password_hash="hash",
                role="teacher",
            )
        )

        assert session.added == [user]
        assert session.flushes == [None]

    def test_update_changes_fields_and_hashes_password(self):
        user = make_user()
        session = FakeSession(scalar_result=user)
        repo = UserRepository(session)

        updated = asyncio.run(
            repo.update(user.id, email="new@example.com", password="secret")
        )

        assert updated is user
        assert user.email == "new@example.com"
        assert user.password_hash != "secret"
        assert session.flushes == [None]

    def test_delete_executes_delete_statement(self):
        session = FakeSession()
        repo = UserRepository(session)

        asyncio.run(repo.delete(uuid.uuid4()))

        assert len(session.statements) == 1


class TestTokenRepository:
    def token_data(self, user_id: uuid.UUID | None = None) -> TokenCreateSchema:
        return TokenCreateSchema(
            jti="jti-1",
            user_id=user_id or uuid.uuid4(),
            family_id="family-1",
            expires_at=datetime.now(timezone.utc),
        )

    def test_scalar_lookups(self):
        token = RefreshToken(
            jti="jti-1",
            user_id=uuid.uuid4(),
            family_id="family-1",
            expires_at=datetime.now(timezone.utc),
        )
        session = FakeSession(scalar_result=token)
        repo = TokenRepository(session)

        assert asyncio.run(repo.get_by_id(token.id)) is token
        assert asyncio.run(repo.get_by_jti("jti-1")) is token

    def test_list_queries_return_rows(self):
        tokens = [
            RefreshToken(
                jti=f"jti-{i}",
                user_id=uuid.uuid4(),
                family_id="family-1",
                expires_at=datetime.now(timezone.utc),
            )
            for i in range(2)
        ]
        repo = TokenRepository(FakeSession(rows=tokens))

        assert asyncio.run(repo.get_by_family_id("family-1")) == tokens
        assert asyncio.run(repo.get_by_user_id(tokens[0].user_id)) == tokens
        assert asyncio.run(repo.list()) == tokens

    def test_create_adds_token(self):
        session = FakeSession()
        repo = TokenRepository(session)

        token = asyncio.run(repo.create(self.token_data()))

        assert token.jti == "jti-1"
        assert session.added == [token]
        assert session.flushes == [None]

    def test_revoke_methods_return_rowcount(self):
        repo = TokenRepository(FakeSession(rowcount=3))

        assert asyncio.run(repo.revoke("jti-1", "jti-2")) == 3
        assert asyncio.run(repo.revoke_family("family-1")) == 3
        assert asyncio.run(repo.revoke_all_for_user(uuid.uuid4())) == 3


class TestProfileRepository:
    def student(self) -> StudentProfile:
        return StudentProfile(
            user_id=uuid.uuid4(),
            first_name="Иван",
            surname="Кулик",
            middle_name="Сергеевич",
            group="421702",
            technologies=[],
        )

    def teacher(self) -> TeacherProfile:
        return TeacherProfile(
            user_id=uuid.uuid4(),
            first_name="Мария",
            surname="Петрова",
            middle_name="Ивановна",
        )

    def test_get_profiles_return_scalar_value(self):
        student = self.student()
        session = FakeSession(scalar_result=student)
        repo = ProfileRepository(session)

        assert asyncio.run(repo.get_student_profile(student.user_id)) is student
        assert asyncio.run(repo.get_teacher_profile(student.user_id)) is student

    def test_create_profiles_add_and_flush(self):
        session = FakeSession()
        repo = ProfileRepository(session)
        user_id = uuid.uuid4()

        student = asyncio.run(
            repo.create_student_profile(
                user_id,
                first_name="Иван",
                surname="Кулик",
                middle_name="Сергеевич",
                group="421702",
            )
        )
        teacher = asyncio.run(
            repo.create_teacher_profile(
                user_id,
                first_name="Мария",
                surname="Петрова",
                middle_name=None,
            )
        )

        assert student.user_id == user_id
        assert teacher.user_id == user_id
        assert session.added == [student, teacher]
        assert len(session.flushes) == 2

    def test_update_profiles_changes_fields(self):
        student = self.student()
        teacher = self.teacher()
        session = FakeSession(scalar_result=student)
        repo = ProfileRepository(session)

        updated = asyncio.run(
            repo.update_student_profile(student.user_id, first_name="Пётр")
        )
        assert updated is student
        assert student.first_name == "Пётр"

        session.scalar_result = teacher
        updated = asyncio.run(
            repo.update_teacher_profile(teacher.user_id, surname="Сидорова")
        )
        assert updated is teacher
        assert teacher.surname == "Сидорова"

    def test_update_returns_none_for_missing_profile(self):
        repo = ProfileRepository(FakeSession(scalar_result=None))

        assert asyncio.run(repo.update_student_profile(uuid.uuid4(), group="1")) is None
        assert asyncio.run(repo.update_teacher_profile(uuid.uuid4(), first_name="A")) is None
