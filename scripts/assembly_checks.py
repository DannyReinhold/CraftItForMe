"""Independent assembly transform and compound checks."""
from pathlib import Path
import math
import sys

sys.path.insert(0, str(Path(__file__).parent))
from craftscript import Parser, Evaluator, ComponentRef
from cadquery_backend import CadQueryBackend
import cadquery as cq

ROOT = Path(__file__).resolve().parent.parent


def load():
    documents = {}
    for path in sorted((ROOT / "examples").rglob("*.craft")):
        documents[path] = Parser(path.read_text(encoding="utf-8"), path).parse()
    return documents, Evaluator(documents, CadQueryBackend())


def placed_shape(evaluator, occurrence):
    evaluated = evaluator.evaluate_component(occurrence.reference)
    if evaluated.output.kind != "shape":
        raise AssertionError("nested assembly compound check requires a part occurrence")
    shape = evaluated.output.data
    axis, angle = occurrence.rotation
    length = math.sqrt(sum(q.value * q.value for q in axis))
    if length == 0:
        raise AssertionError("zero rotation axis")
    direction = cq.Vector(*(q.value / length for q in axis))
    shape = shape.rotate(cq.Vector(0, 0, 0), direction, angle.value)
    return shape.translate(cq.Vector(*(q.value for q in occurrence.translation)))


def main():
    documents, evaluator = load()
    errors = []
    for path, doc in documents.items():
        for name, component in doc.components.items():
            if component.kind != "Assembly":
                continue
            label = f"{path.relative_to(ROOT)}::{name}"
            try:
                evaluated = evaluator.evaluate_component(ComponentRef(doc, name, {}))
                occurrences = evaluated.output.data
                shapes = [placed_shape(evaluator, item.data) for item in occurrences]
                compound = cq.Compound.makeCompound(shapes)
                if not compound.isValid():
                    raise AssertionError("invalid assembly compound")
                if len(compound.Solids()) != len(shapes):
                    raise AssertionError("assembly compound lost occurrence solids")
                print(f"PASS {label}: compound with {len(shapes)} placed solids")
            except Exception as exc:
                errors.append(f"{label}: {exc}")
                print(f"FAIL {label}: {exc}")
    print(f"Assembly errors: {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())