from app.core.exceptions import (
    ParseError,
    SheetsAccessDeniedError,
    SheetsApiError,
    SheetsAuthorizationError,
    SheetsError,
    SheetsNetworkError,
    SheetsNotFoundError,
    SheetsRateLimitError,
)


class TestSheetsExceptions:
    def test_authorization_error_inherits_sheets_error(self) -> None:
        assert issubclass(SheetsAuthorizationError, SheetsError)

    def test_all_sheets_errors_inherit_base(self) -> None:
        for error in (
            SheetsAuthorizationError,
            SheetsAccessDeniedError,
            SheetsNotFoundError,
            SheetsRateLimitError,
            SheetsApiError,
            SheetsNetworkError,
        ):
            assert issubclass(error, SheetsError)

    def test_parse_error_is_independent(self) -> None:
        assert issubclass(ParseError, Exception)
        assert not issubclass(ParseError, SheetsError)
