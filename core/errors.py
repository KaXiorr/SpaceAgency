"""Wyjątki aplikacji – jedna hierarchia, dzięki której GUI łapie tylko AppError."""


class AppError(Exception):
    """Bazowy błąd aplikacji (komunikat jest zawsze czytelny dla użytkownika)."""


class ValidationError(AppError):
    """Błąd walidacji danych; `errors` mapuje nazwę pola na komunikat."""

    def __init__(self, message, errors=None):
        super().__init__(message)
        self.errors = errors or {}


class BusinessError(AppError):
    """Naruszenie reguły biznesowej (np. brak środków, rakieta w użyciu)."""


class NotFoundError(AppError):
    """Brak rekordu o podanym identyfikatorze."""


class DatabaseError(AppError):
    """Błąd operacji na bazie danych SQLite."""
