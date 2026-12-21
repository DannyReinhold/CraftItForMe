"""Fast parser/evaluator and representative CAD geometry checks."""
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


def test_all_examples_parse_and_evaluate(repository_root):
    documents = {}
    for path in sorted((repository_root / "examples").rglob("*.craft")):
        documents[path] = Parser(path.read_text(encoding="utf-8"), path).parse()
    evaluator = Evaluator(documents, CadQueryBackend())
    evaluated = 0
    for path, document in documents.items():
        for name in document.components:
            result = evaluator.evaluate_component(ComponentRef(document, name, {}))
            assert result.output.kind in {"shape", "assembly"}
            if result.output.kind == "shape":
                assert result.output.data.isValid()
                assert len(result.output.data.Solids()) == 1
            evaluated += 1
    assert evaluated >= 15


def test_mounting_bracket_dimensions(repository_root):
    path = repository_root / "examples/mounting_bracket.craft"
    document = Parser(path.read_text(encoding="utf-8"), path).parse()
    result = Evaluator({path: document}, CadQueryBackend()).evaluate_component(
        ComponentRef(document, "mounting_bracket", {}))
    box = result.output.data.BoundingBox()
    assert (box.xlen, box.ylen, box.zlen) == pytest.approx((80, 60, 6), abs=1e-4)


def test_unsupported_nonzero_gear_helix_is_rejected(repository_root):
    path = repository_root / "examples/libraries/power_transmission.craft"
    source = path.read_text(encoding="utf-8").replace("helix_angle: 0 deg", "helix_angle: 10 deg")
    document = Parser(source, path).parse()
    evaluator = Evaluator({path: document}, CadQueryBackend())
    with pytest.raises(Exception, match="spur gears only"):
        evaluator.evaluate_component(ComponentRef(document, "spur_gear", {}))
