"""MCP stdio adapter exposing the same services as the desktop application."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .diagnostics import diagnostic_dict
from .services import CraftService, ServiceError, WorkspaceService

_workspace_path: Path | None = None
workspace: WorkspaceService
craft: CraftService
mcp = FastMCP("CraftItForMe")


def services():
    """Return services for the configured workspace, refreshing isolated clients/tests."""
    global _workspace_path, workspace, craft
    path = Path(os.getenv("CRAFTITFORME_WORKSPACE", Path(__file__).resolve().parent.parent / "workspace")).resolve()
    if _workspace_path != path:
        workspace = WorkspaceService(path)
        craft = CraftService(workspace)
        _workspace_path = path
    return workspace, craft


services()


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
    """List workspace documents, dirty state, paths, and revisions."""
    workspace, _ = services()
    return result(workspace.list_documents)


@mcp.tool()
def create_document(document_id: str, name: str | None = None) -> str:
    """Create a CraftScript document; the command is undoable."""
    workspace, _ = services()
    return result(workspace.create_document, document_id, name)


@mcp.tool()
def import_document(path: str) -> str:
    """Atomically import a .craft document and its missing libraries."""
    workspace, _ = services()
    return result(workspace.import_file, path)


@mcp.tool()
def get_document(document_id: str) -> str:
    """Read a document and its current draft."""
    workspace, _ = services()
    return result(lambda: {"id": document_id, **workspace.get_document(document_id)})


@mcp.tool()
def set_source(document_id: str, source: str, save: bool = False) -> str:
    """Set a persistent draft, optionally saving it and creating a revision."""
    workspace, _ = services()
    return result(workspace.set_source, document_id, source, save)


@mcp.tool()
def save_document(document_id: str) -> str:
    """Save the current draft and its document path."""
    workspace, _ = services()
    return result(workspace.save, document_id)


@mcp.tool()
def discard_changes(document_id: str) -> str:
    """Discard the current draft and restore the saved source."""
    workspace, _ = services()
    return result(workspace.discard_changes, document_id)


@mcp.tool()
def delete_document(document_id: str) -> str:
    """Delete a document after caller confirmation; the command is undoable."""
    workspace, _ = services()
    return result(workspace.delete_document, document_id)


@mcp.tool()
def select_document(document_id: str) -> str:
    """Select the active workspace document."""
    workspace, _ = services()
    return result(workspace.select, document_id)


@mcp.tool()
def select_component(document_id: str, component: str | None) -> str:
    """Persist the selected component for this document."""
    workspace, _ = services()
    return result(workspace.set_component, document_id, component)


@mcp.tool()
def get_workspace_state() -> str:
    """Read restored workspace UI state such as view settings and recent documents."""
    workspace, _ = services()
    return result(workspace.get_workspace_state)


@mcp.tool()
def set_workspace_state(state: dict[str, Any]) -> str:
    """Persist workspace UI state for reopen."""
    workspace, _ = services()
    return result(workspace.set_workspace_state, state)


@mcp.tool()
def undo(document_id: str | None = None) -> str:
    """Undo the latest source edit or application command."""
    workspace, _ = services()
    return result(workspace.undo, document_id)


@mcp.tool()
def redo(document_id: str | None = None) -> str:
    """Redo the latest undone source edit or application command."""
    workspace, _ = services()
    return result(workspace.redo, document_id)


@mcp.tool()
def list_revisions(document_id: str) -> str:
    """List saved source revisions without duplicating full source in metadata."""
    workspace, _ = services()
    return result(workspace.list_revisions, document_id)


@mcp.tool()
def restore_revision(document_id: str, revision: int) -> str:
    """Restore a saved revision as a new undoable revision."""
    workspace, _ = services()
    return result(workspace.restore_revision, document_id, revision)


@mcp.tool()
def validate_source(document_id: str, source: str | None = None) -> str:
    """Validate CraftScript source and return structured diagnostics."""
    _, craft = services()
    return result(craft.validate, document_id, source)


@mcp.tool()
def preview_component(document_id: str, component: str, source: str | None = None, parameters: dict[str, Any] | None = None) -> str:
    """Generate a mesh preview for a component or assembly."""
    _, craft = services()
    return result(craft.preview, document_id, component, source, parameters)


@mcp.tool()
def export_component(document_id: str, component: str, format: str, parameters: dict[str, Any] | None = None) -> str:
    """Export a part as STEP or STL with a revision metadata sidecar."""
    _, craft = services()
    return result(craft.export, document_id, component, format, parameters)


if __name__ == "__main__":
    mcp.run()
