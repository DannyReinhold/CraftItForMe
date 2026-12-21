"""MCP stdio adapter exposing the same services as the desktop application."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .services import CraftService, ServiceError, WorkspaceService
from .diagnostics import diagnostic_dict


workspace = WorkspaceService(Path(os.getenv("CRAFTITFORME_WORKSPACE", Path(__file__).resolve().parent.parent / "workspace")))
craft = CraftService(workspace)
mcp = FastMCP("CraftItForMe")


def result(function, *args, **kwargs) -> str:
    try:
        return json.dumps({"ok": True, "data": function(*args, **kwargs)}, default=str)
    except ServiceError as exc:
        return json.dumps({"ok": False, "error": {"code": exc.code, "message": exc.message, "diagnostics": exc.diagnostics}})
    except Exception as exc:
        diagnostic = diagnostic_dict(exc, default_code="internal_error", default_category="application")
        return json.dumps({"ok": False, "error": {"code": diagnostic["code"], "message": diagnostic["message"], "diagnostics": [diagnostic]}})


@mcp.tool()
def list_documents() -> str:
    """List workspace documents."""
    return result(workspace.list_documents)


@mcp.tool()
def create_document(document_id: str, name: str | None = None) -> str:
    """Create a CraftScript document."""
    return result(workspace.create_document, document_id, name)


@mcp.tool()
def get_document(document_id: str) -> str:
    """Read a document and its current draft."""
    return result(lambda: {"id": document_id, **workspace.get_document(document_id)})


@mcp.tool()
def set_source(document_id: str, source: str, save: bool = False) -> str:
    """Set a document draft, optionally saving it immediately."""
    return result(workspace.set_source, document_id, source, save)


@mcp.tool()
def delete_document(document_id: str) -> str:
    """Delete a document after the caller confirms the operation."""
    return result(workspace.delete_document, document_id)


@mcp.tool()
def select_document(document_id: str) -> str:
    """Select the active workspace document."""
    return result(workspace.select, document_id)


@mcp.tool()
def validate_source(document_id: str, source: str | None = None) -> str:
    """Validate CraftScript source and return structured diagnostics."""
    return result(craft.validate, document_id, source)


@mcp.tool()
def preview_component(document_id: str, component: str, source: str | None = None, parameters: dict[str, Any] | None = None) -> str:
    """Generate a mesh preview for a component or assembly."""
    return result(craft.preview, document_id, component, source, parameters)


@mcp.tool()
def export_component(document_id: str, component: str, format: str, parameters: dict[str, Any] | None = None) -> str:
    """Export a part as STEP or STL."""
    return result(craft.export, document_id, component, format, parameters)


if __name__ == "__main__":
    mcp.run()
