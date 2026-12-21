"""End-to-end local workflow through the same services used by desktop and MCP."""
import json
from pathlib import Path

import pytest

from app.services import CraftService, WorkspaceService

pytestmark = pytest.mark.end_to_end


def test_create_edit_reopen_preview_export_workflow(tmp_path):
    workspace = WorkspaceService(tmp_path / "workspace")
    workspace.create_document("bracket")
    source = "craftscript 0.3\ncomponent bracket(width: Length = 10 mm) -> Part {\n output box(size: (width, 4 mm, 2 mm))\n}\n"
    workspace.set_source("bracket", source)
    assert workspace.is_dirty("bracket") is True
    workspace.undo("bracket")
    workspace.redo("bracket")
    saved = workspace.save("bracket")
    assert saved["dirty"] is False
    assert Path(saved["path"]).read_text(encoding="utf-8") == source

    reopened = WorkspaceService(workspace.root)
    assert reopened.get_source("bracket") == source
    service = CraftService(reopened)
    assert service.validate("bracket")["valid"] is True
    preview = service.preview("bracket", "bracket", parameters={"width": 14})
    assert preview["solid_count"] == 1
    assert preview["bounds"]["max"][0] == pytest.approx(7)
    exported = service.export("bracket", "bracket", "step", parameters={"width": 14})
    assert Path(exported["path"]).stat().st_size > 0
    metadata = json.loads(Path(exported["metadata_path"]).read_text(encoding="utf-8"))
    assert metadata["document"] == "bracket"
    assert metadata["component"] == "bracket"
    assert metadata["parameters"] == {"width": 14}
    assert metadata["source_sha256"] == reopened._sha256(source)
    assert metadata["file_sha256"]


def test_failed_import_does_not_damage_saved_workflow(tmp_path):
    workspace = WorkspaceService(tmp_path)
    workspace.create_document("safe")
    workspace.save("safe", "craftscript 0.3\ncomponent safe() -> Part {\n output box(size: (1 mm, 1 mm, 1 mm))\n}\n")
    before = workspace.state_path.read_bytes()
    bad = tmp_path / "bad.craft"
    bad.write_text("craftscript 0.3\ncomponent bad( -> Part {}", encoding="utf-8")
    with pytest.raises(Exception):
        workspace.import_file(bad)
    assert workspace.state_path.read_bytes() == before
    assert WorkspaceService(tmp_path).get_source("safe").startswith("craftscript 0.3")
