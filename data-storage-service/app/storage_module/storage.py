import threading
from datetime import datetime, timezone
from typing import Protocol

from app.application.query_service import QueryService
from app.application.refresh_service import RefreshService
from app.application.refresh_state import RefreshState
from app.core.exceptions import RefreshInProgressError
from app.schemas import (
    GroupOut,
    MilestoneOut,
    MilestoneScheduleOut,
    RefreshResponse,
    Season,
    StudentOut,
    TopicOut,
    TopicRequest,
)


class StorageInterface(Protocol):
    def list_topics(
        self, params: TopicRequest, limit: int, offset: int
    ) -> tuple[int, list[TopicOut]]: ...
    def get_topic(self, topic_id: str) -> TopicOut | None: ...
    def get_milestones(
        self, year: int, examiner: str | None, season: Season | None = None
    ) -> MilestoneScheduleOut: ...
    def list_groups(self) -> list[GroupOut]: ...
    def get_group(self, group_id: str) -> GroupOut | None: ...

    def try_start_refresh(self) -> None: ...  # бросает RefreshInProgressError
    def run_refresh(self) -> None: ...
    def refresh_status(self) -> RefreshResponse: ...


TOPICS = [
    TopicOut(
        id="1",
        year=2026,
        topic="База знаний диалоговой системы NIKA",
        description="Разработка онтологии",
        is_used=True,
        curator="Иванов И.И.",
        examiner="Петров П.П.",
        rounded_final_grade=9,
        technologies="Python, OSTIS",
    ),
    TopicOut(
        id="2",
        year=2026,
        topic="Интеллектуальный ассистент по источнику данных на основании RAG",
        description="Разработка интеллектуальной системы, использующей подход Retrieval-Augmented Generation (RAG) для извлечения, анализа и генерации ответов на основе данных из указанного источника. В режиме диалога на естественном языке пользователь задаёт вопросы об учебном материале и организации учебного процесса, а система формирует ответы на основе проверенной и согласованной информации из базы знаний, что повышает достоверность и единообразие предоставляемых сведений. В качестве подхода RAG могут применяться графы знаний, векторный поиск, поиск по ключевым словам и другие методы.",
        is_used=True,
        curator="Сотрудник А.",
        examiner="Сотрудник Б.",
        rounded_final_grade=None,
        technologies="RAG,Графы знаний,Векторный поиск,Поиск по ключевым словам",
    ),
    TopicOut(
        id="3",
        year=2026,
        topic="Персональный ассистент по обучению",
        description=None,
        is_used=True,
        curator="Сотрудник В.",
        examiner="Сотрудник Г.",
        rounded_final_grade=None,
        technologies=None,
    ),
    TopicOut(
        id="4",
        year=2026,
        topic="База знаний ассистента по оформлению научных работ и автоматической проверке уникальности текста",
        description="База знаний ассистента по оформлению научных работ и автоматической проверке уникальности текста — включает ГОСТы, правила цитирования, шаблоны оформления и методы обнаружения заимствований для автоматической проверки студенческих статей и курсовых.",
        is_used=True,
        curator="Сотрудник Д.",
        examiner="Сотрудник Е.",
        rounded_final_grade=None,
        technologies="Логический язык программирования, LLM",
    ),
    TopicOut(
        id="5",
        year=2026,
        topic="База знаний интеллектуальной обучающей системы по дисциплине «Алгоритмы и структуры данных»",
        description="База знаний интеллектуальной обучающей системы по дисциплине «Алгоритмы и структуры данных» — структурирует определения алгоритмов, примеры кода, типовые задачи, сложности операций и типичные ошибки для адаптивного обучения студентов.",
        is_used=True,
        curator="Сотрудник Ж.",
        examiner="Сотрудник Ж.",
        rounded_final_grade=None,
        technologies="Логический язык программирования, LLM",
    ),
    TopicOut(
        id="6",
        year=2026,
        topic="База знаний планировщика питания и совместимости продуктов для студенческой столовой",
        description=None,
        is_used=True,
        curator="Сотрудник И.",
        examiner="Сотрудник К.",
        rounded_final_grade=None,
        technologies=None,
    ),
    TopicOut(
        id="7",
        year=2026,
        topic="База знаний RAG-системы автоматического выявления фактологических противоречий в неструктурированных данных",
        description=None,
        is_used=True,
        curator="Сотрудник Л.",
        examiner="Сотрудник М.",
        rounded_final_grade=None,
        technologies="RAG",
    ),
    TopicOut(
        id="8",
        year=2026,
        topic="scp-интерпретатор",
        description="Создание средств для разработки программ на Языке SCP.",
        is_used=True,
        curator="Сотрудник Н.",
        examiner="Сотрудник О.",
        rounded_final_grade=None,
        technologies="SCP",
    ),
    TopicOut(
        id="9",
        year=2026,
        topic="sc-машина",
        description="Разработка sc-machine - той части платформы OSTIS, которая отвечает за эмуляцию семантической памяти и API доступа к ней.",
        is_used=True,
        curator="Сотрудник П.",
        examiner="Сотрудник Р.",
        rounded_final_grade=None,
        technologies="OSTIS, sc-machine",
    ),
    TopicOut(
        id="10",
        year=2026,
        topic="ИСС по музыке",
        description="Описание будет добавлено позже",
        is_used=True,
        curator="Сотрудник С.",
        examiner="Сотрудник Т.",
        rounded_final_grade=None,
        technologies=None,
    ),
    TopicOut(
        id="11",
        year=2026,
        topic="ИСС по искусству",
        description="Описание будет добавлено позже",
        is_used=True,
        curator="Сотрудник У.",
        examiner="Сотрудник Ф.",
        rounded_final_grade=None,
        technologies=None,
    ),
]

MILESTONES = [
    MilestoneOut(
        id="1",
        examiner="Иванова Н. В.",
        topic_title="База знаний интеллектуального помощника для студентов высшего учебного заведения (Leonard) - 1",
        start=datetime(2026, 4, 9, 15, 0),
        end=datetime(2026, 4, 9, 15, 30),
        hold_format="очно, 610-5",
        note="На опроцентовку заходим по проектам",
    ),
    MilestoneOut(
        id="2",
        examiner="Иванова Н. В.",
        topic_title="База знаний интеллектуальной системы по ЖКХ",
        start=datetime(2026, 4, 7, 15, 0),
        end=datetime(2026, 4, 7, 15, 30),
        hold_format="очно, 610-5",
        note="На опроцентовку заходим по проектам",
    ),
    MilestoneOut(
        id="3",
        examiner="Иванова Н. В.",
        topic_title="База знаний цифрового двойника предприятия (Савушкин продукт)",
        start=datetime(2026, 4, 7, 15, 0),
        end=datetime(2026, 4, 7, 15, 30),
        hold_format="очно, 610-5",
        note="На опроцентовку заходим по проектам",
    ),
]


GROUPS = [
    GroupOut(
        group_id="111102",
        students=[
            StudentOut(
                number=1,
                name="Студент Тестовый",
                topic_title="База знаний диалоговой системы NIKA",
                is_topic_accepted=True,
                curator="Иванов И.И.",
                examiner="Иванов И.И.",
            ),
        ],
    ),
    GroupOut(
        group_id="111103",
        students=[
            StudentOut(
                number=1,
                name="Студент Тестовый",
                topic_title="База знаний интеллектуальной обучающей системы по дисциплине «Алгоритмы и структуры данных»",
                is_topic_accepted=True,
                curator="Сотрудник Ж.",
                examiner="Сотрудник Ж.",
            ),
        ],
    ),
    GroupOut(
        group_id="111104",
        students=[
            StudentOut(
                number=1,
                name="Студент Тестовый",
                topic_title="База знаний планировщика питания и совместимости продуктов для студенческой столовой",
                is_topic_accepted=True,
                curator="Сотрудник И.",
                examiner="Сотрудник К.",
            ),
        ],
    ),
    GroupOut(
        group_id="111105",
        students=[
            StudentOut(
                number=1,
                name="Студент Тестовый",
                topic_title="Цифровой двойник предприятия (Савушкин продукт)",
                is_topic_accepted=True,
                curator="Сотрудник Л.",
                examiner="Сотрудник М.",
            ),
        ],
    ),
    GroupOut(
        group_id="111106",
        students=[
            StudentOut(
                number=1,
                name="Студент Тестовый",
                topic_title="Интеллектуальная система по ЖКХ",
                is_topic_accepted=True,
                curator="Сотрудник Н.",
                examiner="Сотрудник О.",
            ),
        ],
    ),
    GroupOut(
        group_id="111107",
        students=[
            StudentOut(
                number=1,
                name="Студент Тестовый",
                topic_title="Цифровой двойник предприятия",
                is_topic_accepted=True,
                curator="Сотрудник П.",
                examiner="Сотрудник Р.",
            ),
        ],
    ),
    GroupOut(
        group_id="111108",
        students=[
            StudentOut(
                number=1,
                name="Студент Тестовый",
                topic_title="Интеллектуальный ассистент по университету",
                is_topic_accepted=True,
                curator="Сотрудник С.",
                examiner="Сотрудник Т.",
            ),
        ],
    ),
]


class StubStorage:
    """Заглушка хранилища для разработки без внешних данных."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._updated: datetime | None = None

    def list_topics(self, params: TopicRequest, limit, offset):
        items = [
            t
            for t in TOPICS
            if (params.year is None or t.year == params.year)
            and (params.is_used is None or t.is_used == params.is_used)
            and (params.curator is None or t.curator == params.curator)
            and (params.examiner is None or t.examiner == params.examiner)
        ]
        return len(items), items[offset : offset + limit]

    def get_topic(self, topic_id: str) -> TopicOut | None:
        return next((topic for topic in TOPICS if topic.id == topic_id), None)

    def get_milestones(self, year, examiner, season: Season | None = None):
        items = (
            []
            if season is not None
            else [
                m
                for m in MILESTONES
                if m.start.year == year
                and (examiner is None or m.examiner == examiner)
            ]
        )
        return MilestoneScheduleOut(
            year=year,
            season=season,
            milestones={
                "milestone_1": items,
                "milestone_2": [],
                "milestone_3": [],
            },
        )

    def list_groups(self):
        return GROUPS

    def get_group(self, group_id):
        return next((g for g in GROUPS if g.group_id == group_id), None)

    def try_start_refresh(self):
        with self._lock:
            if self._running:
                raise RefreshInProgressError
            self._running = True

    def run_refresh(self):
        self._updated = datetime.now(timezone.utc)
        with self._lock:
            self._running = False

    def refresh_status(self):
        status = "running" if self._running else ("ok" if self._updated else "started")
        return RefreshResponse(
            status=status, record_count=len(TOPICS), updated_at=self._updated
        )


class Storage:
    """Фасад хранилища данных.

    Делегирует чтение :class:`QueryService`, обновление —
    :class:`RefreshService`, а состояние refresh — :class:`RefreshState`.

    :param query: Сервис чтения.
    :param refresh: Сервис обновления.
    :param state: Состояние обновления.
    """

    def __init__(
        self,
        query: QueryService,
        refresh: RefreshService,
        state: RefreshState,
    ) -> None:
        self._query = query
        self._refresh = refresh
        self._state = state

    def list_topics(
        self, params: TopicRequest, limit: int, offset: int
    ) -> tuple[int, list[TopicOut]]:
        return self._query.list_topics(params, limit=limit, offset=offset)

    def get_topic(self, topic_id: str) -> TopicOut | None:
        return self._query.get_topic(topic_id)

    def get_milestones(
        self, year: int, examiner: str | None, season: Season | None = None
    ) -> MilestoneScheduleOut:
        return self._query.get_milestones(year, examiner, season)

    def list_groups(self) -> list[GroupOut]:
        return self._query.list_groups()

    def get_group(self, group_id: str) -> GroupOut | None:
        return self._query.get_group(group_id)

    def try_start_refresh(self) -> None:
        self._state.try_start()

    def run_refresh(self) -> None:
        self._refresh.run()

    def refresh_status(self) -> RefreshResponse:
        return self._state.status()
