"""MCP adapter contracts using isolated workspaces and the same services."""
import asyncio
import json

import pytest

pytestmark = pytest.mark.mcp


def call(mcp, name, arguments):
    response = asyncio.run(mcp.call_tool(name, arguments))
    return json.loads(response[0][0].text)


def test_history_revision_and_workspace_tools(tmp_path, monkeypatch):
    monkeypatch.setenv("CRAFTITFORME_WORKSPACE", str(tmp_path))
    from app.mcp_server import mcp
    tools = {tool.name for tool in asyncio.run(mcp.list_tools())}
    assert {"undo", "redo", "save_document", "discard_changes", "list_revisions",
            "restore_revision", "get_workspace_state", "set_workspace_state", "import_document"} <= tools
    assert call(mcp, "create_document", {"document_id": "mcp_history"})["ok"] is True
    changed = "craftscript 0.3\ncomponent changed() -> Part {\n output box(size: (5 mm, 5 mm, 5 mm))\n}\n"
    assert call(mcp, "set_source", {"document_id": "mcp_history", "source": changed})["data"]["dirty"] is True
    assert call(mcp, "undo", {"document_id": "mcp_history"})["ok"] is True
    assert call(mcp, "redo", {"document_id": "mcp_history"})["ok"] is True
    assert call(mcp, "save_document", {"document_id": "mcp_history"})["data"]["revision"] == 1
    assert len(call(mcp, "list_revisions", {"document_id": "mcp_history"})["data"]) == 1
    assert call(mcp, "restore_revision", {"document_id": "mcp_history", "revision": 1})["ok"] is True
    assert call(mcp, "set_workspace_state", {"state": {"view": {"zoom": 2}}})["ok"] is True
    assert call(mcp, "get_workspace_state", {})["data"]["view"]["zoom"] == 2
    assert call(mcp, "discard_changes", {"document_id": "mcp_history"})["ok"] is True


def test_typed_preview_and_export_overrides(tmp_path, monkeypatch):
    monkeypatch.setenv("CRAFTITFORME_WORKSPACE", str(tmp_path))
    from app.mcp_server import mcp
    source = "craftscript 0.3\ncomponent part(width: Length = 10 mm) -> Part {\n output box(size: (width, 2 mm, 3 mm))\n}\n"
    assert call(mcp, "create_document", {"document_id": "typed"})["ok"] is True
    assert call(mcp, "set_source", {"document_id": "typed", "source": source, "save": True})["ok"] is True
    preview = call(mcp, "preview_component", {"document_id": "typed", "component": "part", "parameters": {"width": 12}})
    assert preview["ok"] is True
    assert preview["data"]["bounds"]["max"][0] == pytest.approx(6, abs=1e-5)
    exported = call(mcp, "export_component", {"document_id": "typed", "component": "part", "format": "stl", "parameters": {"width": 12}})
    assert exported["ok"] is True
    assert exported["data"]["metadata"]["parameters"] == {"width": 12}


def test_invalid_parameter_returns_structured_error(tmp_path, monkeypatch):
    monkeypatch.setenv("CRAFTITFORME_WORKSPACE", str(tmp_path))
    from app.mcp_server import mcp
    call(mcp, "create_document", {"document_id": "bad"})
    source = "craftscript 0.3\ncomponent part(width: Length = 10 mm) -> Part {\n output box(size: (width, 2 mm, 3 mm))\n}\n"
    call(mcp, "set_source", {"document_id": "bad", "source": source})
    response = call(mcp, "preview_component", {"document_id": "bad", "component": "part", "parameters": {"width": "wide"}})
    assert response["ok"] is False
    assert response["error"]["code"] == "invalid_parameter"
    assert response["error"]["diagnostics"]
