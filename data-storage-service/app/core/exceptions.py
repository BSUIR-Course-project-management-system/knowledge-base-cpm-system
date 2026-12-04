# File errors
class LoadError(Exception):
    """Не удалось загрузить данные."""


class SaveError(Exception):
    """Не удалось сохранить данные."""


# Storage errors
class CacheNotReadyError(Exception):
    """Кэша ещё нет: первая синхронизация не завершена."""


class RefreshInProgressError(Exception):
    """Обновление кэша уже идёт."""


# Client errors
class SheetsError(Exception):
    """Базовая ошибка с Google Sheets."""


class SheetsAccessDeniedError(SheetsError):
    """Доступ запрещен при запросе в Google Sheets API."""


class SheetsNotFoundError(SheetsError):
    """Таблица не найдена при запросе в Google Sheets API."""


class SheetsRateLimitError(SheetsError):
    """Превышен лимит при запросе в Google Sheets API."""


class SheetsApiError(SheetsError):
    """Общая ошибка при запросе в Google Sheets API."""


class SheetsNetworkError(SheetsError):
    """Сетевая ошибка в Google Sheets API."""


class SheetsAuthorizationError(SheetsError):
    """Ошибка авторизации в Google Sheets API."""


class ParseError(Exception):
    """Не удалось разобрать лист Google Sheets."""
