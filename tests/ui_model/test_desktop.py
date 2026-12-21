"""Desktop controller tests that do not require creating a Tk window."""
import pytest

from app.desktop import DesktopApp
from app.services import WorkspaceService

pytestmark = pytest.mark.ui_model


def controller(tmp_path, source="saved"):
    app = object.__new__(DesktopApp)
    app.workspace = WorkspaceService(tmp_path)
    app.workspace.create_document("demo")
    app.selected = "demo"
    app.root = None
    app._source = lambda: source
    app._run = lambda action, success: action() is not None
    app.refresh_documents = lambda **kwargs: None
    return app


def test_save_and_discard_use_shared_workspace(tmp_path, monkeypatch):
    app = controller(tmp_path)
    app._source = lambda: "changed"
    assert app.save() is True
    assert app.workspace.is_dirty("demo") is False
    assert (tmp_path / "documents/demo.craft").read_text(encoding="utf-8") == "changed"
    app._source = lambda: "discard me"
    app.workspace.set_source("demo", "discard me")
    monkeypatch.setattr("app.desktop.messagebox.askyesno", lambda *args, **kwargs: True)
    app.discard()
    assert app.workspace.get_source("demo") == "changed"


def test_cancel_preserves_draft(tmp_path, monkeypatch):
    app = controller(tmp_path)
    app.workspace.set_source("demo", "draft")
    monkeypatch.setattr("app.desktop.messagebox.askyesnocancel", lambda *args, **kwargs: None)
    assert app._confirm_discard() is False
    assert app.workspace.get_source("demo") == "draft"


def test_undo_redo_reload_selected_document(tmp_path):
    app = controller(tmp_path)
    app.workspace.set_source("demo", "one")
    app.workspace.set_source("demo", "two")
    app.workspace.undo("demo")
    assert app.workspace.get_source("demo") == "one"
    app.workspace.redo("demo")
    assert app.workspace.get_source("demo") == "two"
