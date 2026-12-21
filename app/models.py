"""Shared command and response models for UI and MCP adapters."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Diagnostic(BaseModel):
    code: str
    message: str
    line: int = 1
    column: int = 1
    severity: Literal["error", "warning", "info"] = "error"


class CommandError(BaseModel):
    code: str
    message: str
    diagnostics: list[Diagnostic] = Field(default_factory=list)


class CommandResult(BaseModel):
    ok: bool
    data: Any = None
    error: CommandError | None = None


class SourceRequest(BaseModel):
    document_id: str
    source: str


class ValidateRequest(BaseModel):
    document_id: str
    source: str | None = None


class PreviewRequest(BaseModel):
    document_id: str
    component: str
    source: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)


class ExportRequest(BaseModel):
    document_id: str
    component: str
    format: Literal["step", "stl", "glb"]
    parameters: dict[str, Any] = Field(default_factory=dict)