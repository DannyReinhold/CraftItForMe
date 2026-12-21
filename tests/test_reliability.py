from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.diagnostics import Diagnostic, DiagnosticError, diagnostic_from_exception
from app.services import CraftService, ServiceError, WorkspaceService


@pytest.fixture()
def workspace(tmp_path):
    return WorkspaceService(tmp_path)


def test_diagnostic_has_stable_fields_and_location():
    error = DiagnosticError("parse_error", "bad token", line=4, column=7, category="parse")
    data = error.as_dict()
    assert data["code"] == "parse_error"
    assert data["line"] == 4
    assert data["column"] == 7
    assert data["category"] == "parse"
    assert data["severity"] == "error"


def test_parser_location_is_preserved():
    error = ValueError("bad:12:34: unexpected token")
    diagnostic = diagnostic_from_exception(error, default_code="parse_error", default_category="parse")
    assert (diagnostic.line, diagnostic.column) == (12, 34)
    assert diagnostic.category == "parse"


def test_malformed_import_does_not_change_workspace(workspace, tmp_path):
    workspace.create_document("existing")
    before = workspace.state.copy()
    bad_file = tmp_path / "broken.craft"
    bad_file.write_text("craftscript 0.3\ncomponent broken( -> Part {}", encoding="utf-8")
    with pytest.raises(ServiceError) as error:
        workspace.import_file(bad_file)
    assert error.value.code == "parse_error"
    assert error.value.diagnostic.category == "parse"
    assert "broken" not in workspace.state["documents"]
    assert workspace.get_source("existing") == before["documents"]["existing"]["source"]


def test_missing_file_has_io_category(workspace, tmp_path):
    with pytest.raises(ServiceError) as error:
        workspace.import_file(tmp_path / "missing.craft")
    assert error.value.code == "file_not_found"
    assert error.value.diagnostic.category == "io"


def test_validation_returns_structured_parse_diagnostic(workspace):
    workspace.create_document("demo")
    service = CraftService(workspace)
    result = service.validate("demo", "craftscript 0.3\ncomponent broken( -> Part {}")
    assert result["valid"] is False
    diagnostic = result["diagnostics"][0]
    assert diagnostic["code"] == "parse_error"
    assert diagnostic["category"] == "parse"
    assert diagnostic["line"] >= 1
    assert diagnostic["column"] >= 1


def test_export_rejects_unsupported_format_without_file(workspace):
    workspace.create_document("demo")
    service = CraftService(workspace)
    with pytest.raises(ServiceError) as error:
        service.export("demo", "new_part", "glb")
    assert error.value.code == "unsupported_format"
    assert not list((workspace.root / "exports").glob("*")) if (workspace.root / "exports").exists() else True


def test_export_failure_removes_temporary_file(workspace, monkeypatch):
    workspace.create_document("demo")
    service = CraftService(workspace)
    def fail_export(shape, path):
        Path(path).write_text("partial", encoding="utf-8")
        raise RuntimeError("simulated exporter failure")
    monkeypatch.setattr("app.services.cq.exporters.export", fail_export)
    with pytest.raises(ServiceError) as error:
        service.export("demo", "new_part", "stl")
    assert error.value.code == "export_io_error"
    assert not list((workspace.root / "exports").glob(".*_tmp.*"))
    assert not list((workspace.root / "exports").glob("*.stl"))


def test_tessellation_failure_is_categorized(workspace, monkeypatch):
    workspace.create_document("demo")
    service = CraftService(workspace)
    original = service.evaluator.evaluate_component
    def broken_evaluation(reference):
        evaluated = original(reference)
        evaluated.output.data.tessellate = lambda tolerance: (_ for _ in ()).throw(RuntimeError("native tessellation failure"))
        return evaluated
    monkeypatch.setattr(service.evaluator, "evaluate_component", broken_evaluation)
    with pytest.raises(ServiceError) as error:
        service.preview("demo", "new_part")
    assert error.value.code == "tessellation_error"
    assert error.value.diagnostic.category == "tessellation"