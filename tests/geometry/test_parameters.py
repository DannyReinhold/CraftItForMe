"""Parameter variation and unsupported-feature regression tests."""
import pytest

from app.services import ServiceError

pytestmark = pytest.mark.geometry


def test_typed_length_integer_boolean_and_string_overrides(workspace, craft_service, part_source):
    workspace.create_document("part")
    workspace.set_source("part", part_source, True)
    preview = craft_service.preview("part", "part", parameters={
        "width": 12.5, "height": 7, "teeth": 18, "enabled": False, "label": "changed"})
    assert preview["solid_count"] == 1
    assert preview["bounds"]["max"][0] == pytest.approx(6.25, abs=1e-5)
    assert preview["bounds"]["max"][2] == pytest.approx(3.5, abs=1e-5)


@pytest.mark.parametrize("parameters", [
    {"width": "wide"}, {"width": True}, {"width": None},
    {"teeth": 2.5}, {"teeth": True}, {"enabled": 1}, {"label": 3}, {"unknown": 1},
])
def test_invalid_parameter_overrides_are_controlled(workspace, craft_service, part_source, parameters):
    workspace.create_document("part")
    workspace.set_source("part", part_source, True)
    with pytest.raises(ServiceError) as error:
        craft_service.preview("part", "part", parameters=parameters)
    assert error.value.code == "invalid_parameter"
    assert error.value.diagnostic.category == "evaluation"


def test_invalid_geometry_dimensions_are_rejected(workspace, craft_service):
    workspace.create_document("part")
    source = "craftscript 0.3\ncomponent part(width: Length = 1 mm) -> Part {\n output box(size: (width, 2 mm, 3 mm))\n}\n"
    workspace.set_source("part", source, True)
    with pytest.raises(ServiceError) as error:
        craft_service.preview("part", "part", parameters={"width": -2})
    assert error.value.code == "evaluation_error"
    assert "positive" in error.value.message


@pytest.mark.parametrize("source", [
    "craftscript 0.3\ncomponent part() -> Part {\n output helical_gear(module: 2 mm, teeth: 20)\n}\n",
    "craftscript 0.3\ncomponent part() -> Part {\n output loft()\n}\n",
    "craftscript 0.3\ncomponent part() -> Part {\n let m = material(name: \"steel\")\n output box(size: (1 mm, 1 mm, 1 mm))\n}\n",
])
def test_unsupported_features_return_diagnostics(workspace, craft_service, source):
    workspace.create_document("part")
    result = craft_service.validate("part", source)
    assert result["valid"] is False
    assert result["diagnostics"]
    assert result["diagnostics"][0]["category"] == "evaluation"


def test_spur_gear_parameter_variation(workspace, craft_service, repository_root):
    imported = workspace.import_file(repository_root / "examples/realistic/spur_gear.craft")
    default = craft_service.preview(imported["id"], "spur_gear_demo")
    changed = craft_service.preview(imported["id"], "spur_gear_demo", parameters={"teeth": 30, "module": 1.5})
    assert default["solid_count"] == changed["solid_count"] == 1
    assert changed["bounds"]["max"][0] != default["bounds"]["max"][0]
