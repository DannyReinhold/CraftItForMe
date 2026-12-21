"""Malformed input, native failure, and interrupted-write regressions."""
from pathlib import Path

import pytest

from app.diagnostics import DiagnosticError, diagnostic_from_exception
from app.services import ServiceError


def test_diagnostic_fields_and_source_location():
    error = DiagnosticError("parse_error", "bad token", line=4, column=7, category="parse")
    assert error.as_dict()["line"] == 4
    diagnostic = diagnostic_from_exception(ValueError("bad:12:34: unexpected token"),
                                           default_code="parse_error", default_category="parse")
    assert (diagnostic.line, diagnostic.column, diagnostic.category) == (12, 34, "parse")


def test_malformed_import_does_not_change_workspace(workspace, tmp_path):
    workspace.create_document("existing")
    before = workspace.state.copy()
    bad_file = tmp_path / "broken.craft"
    bad_file.write_text("craftscript 0.3\ncomponent broken( -> Part {}", encoding="utf-8")
    with pytest.raises(ServiceError) as error:
        workspace.import_file(bad_file)
    assert error.value.code == "parse_error"
    assert "broken" not in workspace.state["documents"]
    assert workspace.get_source("existing") == before["documents"]["existing"]["source"]


def test_export_failure_removes_temporary_files(workspace, craft_service, monkeypatch):
    workspace.create_document("demo")
    def fail_export(shape, path):
        Path(path).write_text("partial", encoding="utf-8")
        raise RuntimeError("simulated exporter failure")
    monkeypatch.setattr("app.services.cq.exporters.export", fail_export)
    with pytest.raises(ServiceError) as error:
        craft_service.export("demo", "new_part", "stl")
    assert error.value.code == "export_io_error"
    assert not list((workspace.root / "exports").glob(".*_tmp.*"))
    assert not list((workspace.root / "exports").glob("*.stl"))


def test_tessellation_failure_is_categorized(workspace, craft_service, monkeypatch):
    workspace.create_document("demo")
    original = craft_service.evaluator.evaluate_component
    def broken_evaluation(reference):
        evaluated = original(reference)
        evaluated.output.data.tessellate = lambda tolerance: (_ for _ in ()).throw(RuntimeError("native failure"))
        return evaluated
    monkeypatch.setattr(craft_service.evaluator, "evaluate_component", broken_evaluation)
    with pytest.raises(ServiceError) as error:
        craft_service.preview("demo", "new_part")
    assert error.value.diagnostic.category == "tessellation"
