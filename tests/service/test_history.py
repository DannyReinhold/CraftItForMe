"""Persistence, undo/redo, revisions, and interrupted-write recovery."""
import json
from pathlib import Path

import pytest

from app.services import ServiceError, WorkspaceService


def source(size=5):
    return f"craftscript 0.3\ncomponent changed() -> Part {{\n output box(size: ({size} mm, {size} mm, {size} mm))\n}}\n"


def test_draft_undo_redo_and_workspace_restore(workspace):
    workspace.create_document("demo")
    original = workspace.get_source("demo")
    workspace.set_source("demo", source(6))
    workspace.set_source("demo", source(7))
    workspace.set_component("demo", "changed")
    workspace.set_workspace_state({"view": {"zoom": 2.5}})
    reopened = WorkspaceService(workspace.root)
    assert reopened.get_source("demo") == source(7)
    assert reopened.is_dirty("demo") is True
    assert reopened.get_component("demo") == "changed"
    assert reopened.get_workspace_state()["view"]["zoom"] == 2.5
    assert reopened.undo("demo")["source"] == source(6)
    assert reopened.undo("demo")["source"] == original
    assert reopened.redo("demo")["source"] == source(6)
    assert reopened.redo("demo")["source"] == source(7)


def test_save_revision_restore_and_file_sync(workspace):
    workspace.create_document("demo")
    workspace.save("demo", source(6))
    workspace.save("demo", source(7))
    path = Path(workspace.get_document("demo")["path"])
    assert len(workspace.list_revisions("demo")) == 2
    workspace.undo("demo")
    assert path.read_text(encoding="utf-8") == source(6)
    workspace.redo("demo")
    assert path.read_text(encoding="utf-8") == source(7)
    restored = workspace.restore_revision("demo", 1)
    assert restored["revision"] == 3
    assert restored["source"] == source(6)
    assert path.read_text(encoding="utf-8") == source(6)


def test_history_bound_and_redo_invalidation(workspace):
    workspace.create_document("demo")
    workspace.set_source("demo", source(6))
    workspace.undo("demo")
    assert workspace.can_redo("demo") is True
    workspace.set_source("demo", source(8))
    assert workspace.can_redo("demo") is False
    for size in range(9, 45):
        workspace.set_source("demo", source(size))
    assert len(workspace.state["undo"]) == 32


def test_interrupted_write_and_corrupt_state_recovery(workspace, monkeypatch):
    workspace.create_document("demo")
    workspace.save("demo", source(6))
    workspace.set_source("demo", source(7))
    before = workspace.state_path.read_bytes()
    def interrupted(_state=None):
        raise ServiceError("state_write_error", "simulated interruption", category="io")
    monkeypatch.setattr(workspace, "save_state", interrupted)
    with pytest.raises(ServiceError):
        workspace.set_source("demo", source(8))
    assert workspace.state_path.read_bytes() == before
    temporary = workspace.root / "session.recovery.tmp"
    temporary.write_text(before.decode("utf-8"), encoding="utf-8")
    workspace.state_path.write_text("{interrupted", encoding="utf-8")
    assert WorkspaceService(workspace.root).get_source("demo") == source(7)


def test_export_metadata_and_imported_library_protection(workspace, craft_service, tmp_path):
    workspace.create_document("demo")
    workspace.save("demo", source(11))
    result = craft_service.export("demo", "changed", "stl")
    metadata = json.loads(Path(result["metadata_path"]).read_text(encoding="utf-8"))
    assert metadata["revision"] == 1
    assert metadata["source_sha256"] == workspace.get_document("demo")["source_sha256"]
    assert metadata["generator"]["name"] == "CraftItForMe"
    assert metadata["cad_kernel"]["version"]

    libraries = tmp_path / "libraries"
    libraries.mkdir()
    library = libraries / "test_library.craft"
    original = 'craftscript 0.3\nlibrary "example/test" version "1.0.0"\ncomponent part() -> Part {\n output box(size: (1 mm, 1 mm, 1 mm))\n}\n'
    library.write_text(original, encoding="utf-8")
    isolated = WorkspaceService(tmp_path / "other", [libraries])
    document = tmp_path / "main.craft"
    document.write_text('craftscript 0.3\nimport "example/test" version "1.0.0" as testlib\ncomponent main() -> Assembly {\n let p = instance(of: testlib.part())\n output assembly(occurrences: [p])\n}\n', encoding="utf-8")
    isolated.import_file(document)
    isolated.save("test_library", "changed")
    assert library.read_text(encoding="utf-8") == original
