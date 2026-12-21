"""Structured diagnostics shared by desktop and MCP adapters."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Diagnostic:
    code: str
    message: str
    line: int = 1
    column: int = 1
    severity: str = "error"
    category: str = "application"
    details: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "line": self.line,
            "column": self.column,
            "severity": self.severity,
            "category": self.category,
            "details": self.details,
        }


class DiagnosticError(Exception):
    """An expected application failure with a stable diagnostic code."""

    def __init__(self, code: str, message: str, *, line: int = 1, column: int = 1,
                 severity: str = "error", category: str = "application", details: dict | None = None):
        super().__init__(message)
        self.diagnostic = Diagnostic(code, message, line, column, severity, category, details or {})

    def as_dict(self) -> dict[str, Any]:
        return self.diagnostic.as_dict()


def parse_location(error: Exception) -> tuple[int, int]:
    match = re.search(r":(\d+):(\d+):", str(error))
    if match:
        return int(match.group(1)), int(match.group(2))
    return 1, 1


def diagnostic_from_exception(error: Exception, *, default_code: str = "internal_error",
                              default_category: str = "application") -> Diagnostic:
    """Convert parser/evaluator exceptions without losing stable source locations."""
    if isinstance(error, DiagnosticError):
        return error.diagnostic
    line, column = parse_location(error)
    return Diagnostic(default_code, str(error), line, column, category=default_category)


def diagnostic_dict(error: Diagnostic | DiagnosticError | Exception, **kwargs) -> dict[str, Any]:
    if isinstance(error, Diagnostic):
        return error.as_dict()
    if isinstance(error, DiagnosticError):
        return error.as_dict()
    return diagnostic_from_exception(error, **kwargs).as_dict()