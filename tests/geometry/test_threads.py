import math
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.geometry
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from craftscript import ComponentRef, Evaluator, Parser
from cadquery_backend import CadQueryBackend


def evaluate(source, component, path):
    document = Parser(source, path).parse()
    return Evaluator({path: document}, CadQueryBackend()).evaluate_component(
        ComponentRef(document, component, {})).output.data


def test_external_thread_has_continuous_core(repository_root):
    path = repository_root / "examples/libraries/fasteners.craft"
    source = """craftscript 0.3
component t() -> Part {
 output thread(nominal_diameter: 12 mm, pitch: 1.75 mm, length: 28 mm,
 standard: iso_metric, hand: right, internal: false, tolerance: "6g", runout: 1.75 mm)
}
"""
    shape = evaluate(source, "t", path)
    assert shape.isValid()
    assert len(shape.Solids()) == 1
    box = shape.BoundingBox()
    assert box.zmin == pytest.approx(-15.75, abs=1e-4)
    assert box.zmax == pytest.approx(15.75, abs=1e-4)
    for z in (box.zmin + 0.1, 0.0, box.zmax - 0.1):
        assert shape.isInside((0, 0, z))
        assert shape.isInside((4.8, 0, z))


def test_internal_thread_is_usable_cutter(repository_root):
    import cadquery as cq
    path = repository_root / "examples/libraries/fasteners.craft"
    source = """craftscript 0.3
component t() -> Part {
 output thread(nominal_diameter: 12 mm, pitch: 1.75 mm, length: 14.8 mm,
 standard: iso_metric, hand: right, internal: true, tolerance: "6H", runout: 0 mm)
}
"""
    tool = evaluate(source, "t", path)
    assert tool.isValid()
    assert len(tool.Solids()) == 1
    blank = cq.Workplane("XY").polygon(6, 2 * (19 / math.sqrt(3))).extrude(5.4, both=True).val()
    nut = blank.cut(tool)
    assert nut.isValid()
    assert len(nut.Solids()) == 1


def test_bolt_nut_assembly_has_no_intersection(repository_root):
    import cadquery as cq
    documents = {}
    for path in sorted((repository_root / "examples").rglob("*.craft")):
        documents[path] = Parser(path.read_text(encoding="utf-8"), path).parse()
    evaluator = Evaluator(documents, CadQueryBackend())
    path = repository_root / "examples/realistic/bolt_nut_assembly.craft"
    result = evaluator.evaluate_component(ComponentRef(documents[path], "bolt_nut_assembly", {}))
    shapes = []
    for occurrence in result.output.data:
        item = occurrence.data
        shape = evaluator.evaluate_component(item.reference).output.data
        axis, angle = item.rotation
        length = math.sqrt(sum(q.value * q.value for q in axis))
        if length:
            shape = shape.rotate(cq.Vector(0, 0, 0), cq.Vector(*(q.value / length for q in axis)), angle.value)
        shapes.append(shape.translate(cq.Vector(*(q.value for q in item.translation))))
    bolt, nut = shapes
    assert bolt.isValid() and nut.isValid()
    intersection = bolt.intersect(nut, tol=1e-6)
    assert len(intersection.Solids()) == 0
    assert intersection.Volume() == pytest.approx(0.0, abs=1e-6)
