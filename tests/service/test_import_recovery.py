"""Atomic import recovery for missing and malformed libraries."""
import pytest

from app.services import ServiceError, WorkspaceService


def test_missing_library_can_be_fixed_and_retried(tmp_path):
    libraries = tmp_path / "libraries"
    workspace = WorkspaceService(tmp_path / "workspace", [libraries])
    workspace.create_document("existing")
    before = workspace.state.copy()
    session_before = workspace.state_path.read_bytes()
    source = tmp_path / "uses_library.craft"
    source.write_text('craftscript 0.3\nimport "example/test" version "1.0.0" as testlib\ncomponent uses_library() -> Assembly {\n let p = instance(of: testlib.part())\n output assembly(occurrences: [p])\n}\n', encoding="utf-8")
    with pytest.raises(ServiceError) as error:
        workspace.import_file(source)
    assert error.value.code == "library_not_found"
    assert error.value.diagnostic.line == 2
    assert workspace.state == before
    assert workspace.state_path.read_bytes() == session_before
    libraries.mkdir()
    (libraries / "test_library.craft").write_text('craftscript 0.3\nlibrary "example/test" version "1.0.0"\ncomponent part() -> Part {\n output box(size: (1 mm, 2 mm, 3 mm))\n}\n', encoding="utf-8")
    result = workspace.import_file(source)
    assert result["libraries"] == ["test_library"]


def test_invalid_declared_library_is_not_skipped(tmp_path):
    libraries = tmp_path / "libraries"
    libraries.mkdir()
    (libraries / "broken_library.craft").write_text('craftscript 0.3\nlibrary "example/broken" version "1.0.0"\ncomponent broken( -> Part {}', encoding="utf-8")
    workspace = WorkspaceService(tmp_path / "workspace", [libraries])
    source = tmp_path / "imports_broken.craft"
    source.write_text('craftscript 0.3\nimport "example/broken" version "1.0.0" as broken\ncomponent importer() -> Part {\n output box(size: (1 mm, 1 mm, 1 mm))\n}\n', encoding="utf-8")
    with pytest.raises(ServiceError) as error:
        workspace.import_file(source)
    assert error.value.code == "library_invalid"
    assert "imports_broken" not in workspace.state["documents"]
