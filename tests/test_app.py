from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.services import CraftService, WorkspaceService


@pytest.fixture()
def workspace(tmp_path):
    return WorkspaceService(tmp_path)


def test_workspace_and_preview(workspace):
    document = workspace.create_document("demo")
    assert document["source"].startswith("craftscript 0.3")
    service = CraftService(workspace)
    validation = service.validate("demo")
    assert validation["valid"] is True
    preview = service.preview("demo", "new_part")
    assert preview["solid_count"] == 1
    assert len(preview["vertices"]) > 0
    assert len(preview["triangles"]) > 0


def test_save_and_reopen(workspace):
    workspace.create_document("demo")
    source = "craftscript 0.3\ncomponent changed() -> Part {\n output box(size: (5 mm, 5 mm, 5 mm))\n}\n"
    workspace.set_source("demo", source, True)
    reopened = WorkspaceService(workspace.root)
    assert reopened.get_source("demo") == source


def test_invalid_source_returns_diagnostics(workspace):
    workspace.create_document("demo")
    service = CraftService(workspace)
    result = service.validate("demo", "craftscript 0.3\ncomponent broken( -> Part {}")
    assert result["valid"] is False
    assert result["diagnostics"]


def test_export_stl(workspace):
    workspace.create_document("demo")
    service = CraftService(workspace)
    result = service.export("demo", "new_part", "stl")
    assert Path(result["path"]).exists()
    assert result["bytes"] > 0

def test_import_file_loads_dependencies(workspace):
    example = ROOT / "examples/realistic/gearbox_assembly.craft"
    result = workspace.import_file(example)
    assert result["id"] == "gearbox_assembly"
    assert "power_transmission" in result["libraries"]
    service = CraftService(workspace)
    assert service.validate(result["id"])["valid"] is True
    preview = service.preview(result["id"], "gearbox_assembly")
    assert preview["solid_count"] == 2


def test_load_bundled_examples(workspace):
    loaded = workspace.load_examples()
    assert len(loaded) >= 10
    ids = {item["id"] for item in loaded}
    assert "mounting_bracket" in ids
    assert "gearbox_assembly" in ids
    assert "fasteners" in ids