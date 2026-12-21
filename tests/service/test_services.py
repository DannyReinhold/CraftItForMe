"""Repeatable service tests for documents, previews, persistence, and recovery."""
from pathlib import Path

import pytest

from app.services import CraftService, ServiceError, WorkspaceService


def test_workspace_preview_and_export(workspace, craft_service):
    workspace.create_document("demo")
    assert craft_service.validate("demo")["valid"] is True
    preview = craft_service.preview("demo", "new_part")
    assert preview["solid_count"] == 1
    assert preview["vertices"] and preview["triangles"]
    exported = craft_service.export("demo", "new_part", "stl")
    assert Path(exported["path"]).stat().st_size == exported["bytes"]
    assert Path(exported["metadata_path"]).exists()


def test_save_reopen_and_import_dependencies(workspace, repository_root):
    workspace.create_document("demo")
    source = "craftscript 0.3\ncomponent changed() -> Part {\n output box(size: (5 mm, 5 mm, 5 mm))\n}\n"
    workspace.set_source("demo", source, True)
    assert WorkspaceService(workspace.root).get_source("demo") == source
    imported = workspace.import_file(repository_root / "examples/realistic/gearbox_assembly.craft")
    assert imported["libraries"] == ["power_transmission"]
    craft_service = CraftService(workspace)
    assert craft_service.validate(imported["id"])["valid"] is True
    assert craft_service.preview(imported["id"], imported["id"])["solid_count"] == 2


def test_invalid_source_and_export_are_controlled(workspace, craft_service):
    workspace.create_document("demo")
    result = craft_service.validate("demo", "craftscript 0.3\ncomponent broken( -> Part {}")
    assert result["valid"] is False
    assert result["diagnostics"][0]["category"] == "parse"
    with pytest.raises(ServiceError) as error:
        craft_service.export("demo", "new_part", "glb")
    assert error.value.code == "unsupported_format"
    assert not list((workspace.root / "exports").glob("*")) if (workspace.root / "exports").exists() else True


def test_load_bundled_examples(workspace):
    loaded = workspace.load_examples()
    ids = {item["id"] for item in loaded}
    assert len(loaded) >= 10
    assert {"mounting_bracket", "gearbox_assembly", "fasteners"} <= ids
