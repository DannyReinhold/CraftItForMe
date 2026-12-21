"""Structured application errors shared by workspace and modeling services."""
from __future__ import annotations

from .diagnostics import DiagnosticError


class ServiceError(DiagnosticError):
    """Application error with a stable code and structured diagnostics."""

    def __init__(self, code: str, message: str, diagnostics: list[dict] | None = None, *,
                 line: int = 1, column: int = 1, category: str = "application", details: dict | None = None):
        super().__init__(code, message, line=line, column=column, category=category, details=details)
        self.code = code
        self.message = message
        self.diagnostics = diagnostics or [self.diagnostic.as_dict()]
