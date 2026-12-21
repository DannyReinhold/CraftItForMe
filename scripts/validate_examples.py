"""Full reference validation for CraftScript example documents.

Run with the repository's CadQuery check environment:
  .venv-check/Scripts/python.exe scripts/validate_examples.py

The checks cover parsing, semantic evaluation, single-solid B-rep validity,
assembly occurrence evaluation, drawing references, and selected dimensions.
They do not certify manufacturing suitability or standards compliance.
"""
from pathlib import Path
import math
import sys

sys.path.insert(0, str(Path(__file__).parent))
from craftscript import Parser, Evaluator, ComponentRef, Call, Ref, Value
from cadquery_backend import CadQueryBackend


ROOT = Path(__file__).resolve().parent.parent


def close(actual, expected, tolerance=1e-5):
    if abs(actual - expected) > tolerance:
        raise AssertionError(f"expected {expected}, got {actual}")


def evaluate_all():
    documents = {}
    errors = []
    for path in sorted((ROOT / "examples").rglob("*.craft")):
        try:
            documents[path] = Parser(path.read_text(encoding="utf-8"), path).parse()
        except Exception as exc:
            errors.append(f"{path.relative_to(ROOT)}: parse: {exc}")
    evaluator = Evaluator(documents, CadQueryBackend())
    results = {}
    for path, doc in documents.items():
        for name in doc.components:
            label = f"{path.relative_to(ROOT)}::{name}"
            try:
                evaluated = evaluator.evaluate_component(ComponentRef(doc, name, {}))
                output = evaluated.output
                if output.kind == "shape":
                    shape = output.data
                    solids = shape.Solids()
                    if len(solids) != 1:
                        raise AssertionError(f"expected one connected solid, got {len(solids)}")
                    if not shape.isValid():
                        raise AssertionError("invalid B-rep")
                    box = shape.BoundingBox()
                    if min(box.xlen, box.ylen, box.zlen) <= 0:
                        raise AssertionError("empty or degenerate bounds")
                    results[label] = (evaluated, shape)
                    print(f"PASS {label}: one valid solid, volume={shape.Volume():.3f} mm^3")
                elif output.kind == "assembly":
                    occurrences = output.data
                    if not occurrences:
                        raise AssertionError("empty assembly")
                    names = set()
                    for occurrence in occurrences:
                        if occurrence.kind != "occurrence":
                            raise AssertionError("assembly contains a non-occurrence")
                        item = occurrence.data
                        if item.name in names:
                            raise AssertionError(f"duplicate occurrence name {item.name}")
                        names.add(item.name)
                        # Evaluate every referenced component, including nested assemblies.
                        evaluator.evaluate_component(item.reference)
                        if any(q.dimension != "length" for q in item.translation):
                            raise AssertionError("occurrence translation has wrong dimensions")
                        axis, angle = item.rotation
                        if math.sqrt(sum(q.value * q.value for q in axis)) == 0:
                            raise AssertionError("zero occurrence rotation axis")
                        if angle.dimension != "angle":
                            raise AssertionError("occurrence rotation has wrong dimensions")
                    results[label] = (evaluated, output)
                    print(f"PASS {label}: {len(occurrences)} evaluated occurrences")
                else:
                    raise AssertionError(f"unexpected output kind {output.kind}")
            except Exception as exc:
                errors.append(f"{label}: {exc}")
                print(f"FAIL {label}: {exc}")
    return documents, evaluator, results, errors


def check_dimensions(results):
    errors = []
    def get(suffix):
        for label, value in results.items():
            if label.replace("\\", "/").endswith(suffix):
                return value
        raise KeyError(suffix)
    try:
        _, bracket = get("mounting_bracket.craft::mounting_bracket")
        box = bracket.BoundingBox()
        close(box.xlen, 80)
        close(box.ylen, 60)
        close(box.zlen, 6)
        print("PASS mounting bracket dimensions 80 x 60 x 6 mm")
    except Exception as exc:
        errors.append(f"mounting bracket dimensions: {exc}")
    try:
        _, bolt = get("libraries/fasteners.craft::m12_hex_bolt")
        box = bolt.BoundingBox()
        close(box.zmin, 0, 1e-3)
        close(box.zmax, 47.5, 1e-3)
        close(max(box.xlen, box.ylen), 21.4, 1e-3)
        print("PASS bolt axial placement and head envelope")
    except Exception as exc:
        errors.append(f"bolt dimensions: {exc}")
    try:
        _, gear = get("libraries/power_transmission.craft::spur_gear")
        box = gear.BoundingBox()
        close(max(box.xlen, box.ylen), 52, 0.4)
        close(box.zlen, 18, 1e-3)  # hub is 1.5 times the 12 mm face width
        print("PASS gear outside diameter and hub width")
    except Exception as exc:
        errors.append(f"gear dimensions: {exc}")
    return errors


def check_drawings(documents, evaluator):
    errors = []
    for path, doc in documents.items():
        for name, drawing in doc.drawings.items():
            label = f"{path.relative_to(ROOT)}::drawing {name}"
            try:
                env = {}
                for param_name, type_name, default in drawing.params:
                    if default is None:
                        raise AssertionError(f"missing drawing parameter {param_name}")
                    env[param_name] = evaluator.evaluate(default, env, doc)
                    evaluator.check_type(env[param_name], type_name)
                root_value = evaluator.call(drawing.root, env, doc)
                root = evaluator.evaluate_component(root_value.data)
                view_names = set()
                for sheet in drawing.sheets:
                    if sheet.size not in {"A0", "A1", "A2", "A3", "A4", "Letter", "Legal"}:
                        raise AssertionError(f"invalid sheet size {sheet.size}")
                    if sheet.orientation not in {"portrait", "landscape"}:
                        raise AssertionError(f"invalid orientation {sheet.orientation}")
                    for item in sheet.items:
                        args = {key: evaluator.evaluate(value, env, doc) for key, value in item.args}
                        if item.kind in {"view", "section", "detail"}:
                            if item.name in view_names:
                                raise AssertionError(f"duplicate view {item.name}")
                            view_names.add(item.name)
                        if item.kind == "view" and item.name not in {"front", "back", "left", "right", "top", "bottom", "iso"} and not item.name.startswith("custom"):
                            raise AssertionError(f"invalid standard view {item.name}")
                        if item.kind == "dimension" and item.name in {"diameter", "radius"}:
                            feature = args.get("of")
                            if feature is None or feature.kind != "enum":
                                raise AssertionError("dimension feature must be a reference")
                            reference = feature.data
                            if not reference.startswith("root."):
                                raise AssertionError("dimension feature must start at root")
                            mark_name = reference.split(".", 1)[1]
                            if mark_name not in root.marks:
                                raise AssertionError(f"unknown drawing feature {reference}")
                            mark = root.marks[mark_name]
                            required = "diameter" if item.name == "diameter" else "radius"
                            if required not in mark and "diameter" not in mark:
                                raise AssertionError(f"feature {reference} lacks {required}")
                        if item.kind == "tolerance":
                            feature = args.get("of")
                            if feature is None or feature.kind != "enum" or not feature.data.startswith("root."):
                                raise AssertionError("tolerance feature must start at root")
                            if feature.data.split(".", 1)[1] not in root.marks:
                                raise AssertionError(f"unknown tolerance feature {feature.data}")
                print(f"PASS {label}: root and drawing references")
            except Exception as exc:
                errors.append(f"{label}: {exc}")
                print(f"FAIL {label}: {exc}")
    return errors


def main():
    documents, evaluator, results, errors = evaluate_all()
    dimension_errors = check_dimensions(results)
    for error in dimension_errors:
        print(f"FAIL {error}")
    errors.extend(dimension_errors)
    errors.extend(check_drawings(documents, evaluator))
    print(f"Validation errors: {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
