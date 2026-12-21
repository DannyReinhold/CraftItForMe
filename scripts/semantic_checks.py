"""Parameter variation and negative parser/semantic checks."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from craftscript import Parser, Evaluator, ComponentRef, Value, Quantity, CraftError
from cadquery_backend import CadQueryBackend

ROOT = Path(__file__).resolve().parent.parent


def length(value):
    return Value("quantity", Quantity(value, "length"))


def integer(value):
    return Value("quantity", Quantity(value, "integer"))


def main():
    documents = {}
    for path in sorted((ROOT / "examples").rglob("*.craft")):
        documents[path] = Parser(path.read_text(encoding="utf-8"), path).parse()
    evaluator = Evaluator(documents, CadQueryBackend())
    errors = []

    def check(label, function):
        try:
            function()
            print(f"PASS {label}")
        except Exception as exc:
            errors.append(f"{label}: {exc}")
            print(f"FAIL {label}: {exc}")

    bracket_doc = next(doc for doc in documents.values() if "mounting_bracket" in doc.components)
    check("bracket width variation", lambda: evaluator.evaluate_component(ComponentRef(bracket_doc, "mounting_bracket", {"width": length(120)})))
    check("bracket invalid width rejected", lambda: expect_error(lambda: evaluator.evaluate_component(ComponentRef(bracket_doc, "mounting_bracket", {"width": length(-1)}))))
    check("bracket unknown parameter rejected", lambda: expect_error(lambda: evaluator.evaluate_component(ComponentRef(bracket_doc, "mounting_bracket", {"unknown": length(1)}))))

    gear_doc = next(doc for doc in documents.values() if "spur_gear" in doc.components)
    check("gear tooth variation", lambda: evaluator.evaluate_component(ComponentRef(gear_doc, "spur_gear", {"teeth": integer(30)})))
    check("gear invalid teeth rejected", lambda: expect_error(lambda: evaluator.evaluate_component(ComponentRef(gear_doc, "spur_gear", {"teeth": integer(2)}))))

    fastener_doc = next(doc for doc in documents.values() if "m12_hex_bolt" in doc.components)
    check("bolt length variation", lambda: evaluator.evaluate_component(ComponentRef(fastener_doc, "m12_hex_bolt", {"length": length(60), "thread_length": length(30)})))
    check("bolt invalid thread length rejected", lambda: expect_error(lambda: evaluator.evaluate_component(ComponentRef(fastener_doc, "m12_hex_bolt", {"length": length(20), "thread_length": length(30)}))))

    for label, source in [
        ("missing version", "component x() -> Part { output box(size: (1 mm, 1 mm, 1 mm)) }"),
        ("wrong version", "craftscript 0.2\ncomponent x() -> Part { output box(size: (1 mm, 1 mm, 1 mm)) }"),
        ("unbalanced call", "craftscript 0.3\ncomponent x() -> Part { output box(size: (1 mm, 1 mm, 1 mm) }"),
        ("positional argument", "craftscript 0.3\ncomponent x() -> Part { output box(1 mm) }"),
        ("missing output", "craftscript 0.3\ncomponent x() -> Part { let a = box(size: (1 mm, 1 mm, 1 mm)) }"),
    ]:
        check(label, lambda source=source: expect_parse_error(source))

    print(f"Semantic errors: {len(errors)}")
    return 1 if errors else 0


def expect_error(function):
    try:
        function()
    except Exception:
        return
    raise AssertionError("expected an error")


def expect_parse_error(source):
    path = ROOT / "examples" / "_negative.craft"
    try:
        Parser(source, path).parse()
    except Exception:
        return
    raise AssertionError("expected a parse error")


if __name__ == "__main__":
    raise SystemExit(main())