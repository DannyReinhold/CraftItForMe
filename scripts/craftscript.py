"""CraftScript 0.3 reference parser and CadQuery evaluator.

Specification/test implementation for repository examples. This implements the
documented subset used by those examples; it is not a production CAD application.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json
import math
import re
from typing import Any


class CraftError(Exception):
    pass


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    line: int
    column: int


TOKEN_RE = re.compile(
    r'(?P<SPACE>[ \t\r]+)'
    r'|(?P<NEWLINE>\n)'
    r'|(?P<COMMENT>\#[^\n]*)'
    r'|(?P<STRING>"(?:\\.|[^"\\])*")'
    r'|(?P<RATIO>\d+(?:\.\d+)?\s*:\s*\d+(?:\.\d+)?)(?=\s*[,)\r\n]|$)'
    r'|(?P<NUMBER>(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)'
    r'|(?P<IDENT>[A-Za-z_]\w*)'
    r'|(?P<OP>->|==|!=|<=|>=|[-+*/%<>=(){}\[\],:.])'
)


def lex(text: str) -> list[Token]:
    tokens: list[Token] = []
    pos = 0
    line = 1
    column = 1
    nesting = 0
    while pos < len(text):
        match = TOKEN_RE.match(text, pos)
        if not match:
            raise CraftError(f"line {line}, column {column}: invalid character {text[pos]!r}")
        kind = match.lastgroup or ""
        value = match.group()
        if kind in {"SPACE", "COMMENT"}:
            pass
        elif kind == "NEWLINE":
            if nesting == 0:
                tokens.append(Token("NEWLINE", "\n", line, column))
            line += 1
            column = 1
            pos = match.end()
            continue
        else:
            tokens.append(Token(kind, value, line, column))
            if value in "([":
                nesting += 1
            elif value in ")]":
                nesting = max(0, nesting - 1)
        column += len(value)
        pos = match.end()
    tokens.append(Token("EOF", "", line, column))
    return tokens


@dataclass
class Literal:
    value: Any


@dataclass
class Ref:
    name: str


@dataclass
class Call:
    name: str
    args: list[tuple[str, Any]]


@dataclass
class VectorExpr:
    items: list[Any]


@dataclass
class ListExpr:
    items: list[Any]


@dataclass
class Comprehension:
    item: Any
    clauses: list[tuple[str, str, Any]]


@dataclass
class Conditional:
    condition: Any
    yes: Any
    no: Any


@dataclass
class Unary:
    op: str
    value: Any


@dataclass
class Binary:
    op: str
    left: Any
    right: Any


@dataclass
class Let:
    name: str
    expression: Any


@dataclass
class Mark:
    name: str
    args: list[tuple[str, Any]]


@dataclass
class Output:
    expression: Any


@dataclass
class Return:
    expression: Any


@dataclass
class Component:
    name: str
    kind: str
    params: list[tuple[str, str, Any | None]]
    body: list[Any]


@dataclass
class Function:
    name: str
    params: list[tuple[str, str, Any | None]]
    return_type: str
    body: list[Any]


@dataclass
class SheetItem:
    kind: str
    name: str | None
    args: list[tuple[str, Any]]
    value: Any = None


@dataclass
class Sheet:
    size: str
    orientation: str
    items: list[SheetItem]


@dataclass
class Drawing:
    name: str
    params: list[tuple[str, str, Any | None]]
    root: Call
    sheets: list[Sheet]


@dataclass
class Document:
    path: Path
    version: str
    library: str | None = None
    library_version: str | None = None
    imports: dict[str, tuple[str, str]] = field(default_factory=dict)
    constants: dict[str, Any] = field(default_factory=dict)
    functions: dict[str, Function] = field(default_factory=dict)
    components: dict[str, Component] = field(default_factory=dict)
    drawings: dict[str, Drawing] = field(default_factory=dict)


class Parser:
    def __init__(self, text: str, path: Path):
        self.tokens = lex(text)
        self.pos = 0
        self.path = path

    def peek(self, value: str | None = None) -> bool:
        token = self.tokens[self.pos]
        return token.kind != "EOF" and (value is None or token.value == value)

    def take(self, value: str | None = None) -> Token:
        token = self.tokens[self.pos]
        if token.kind == "EOF" or (value is not None and token.value != value):
            raise CraftError(f"{self.path.name}:{token.line}:{token.column}: expected {value or 'token'}, got {token.value!r}")
        self.pos += 1
        return token

    def accept(self, value: str) -> bool:
        if self.peek(value):
            self.pos += 1
            return True
        return False

    def skip_newlines(self) -> None:
        while self.accept("\n"):
            pass

    def finish_statement(self) -> None:
        if self.peek("\n"):
            self.skip_newlines()
        elif not self.peek("}") and self.tokens[self.pos].kind != "EOF":
            token = self.tokens[self.pos]
            raise CraftError(f"{self.path.name}:{token.line}:{token.column}: expected end of statement")

    def parse(self) -> Document:
        self.skip_newlines()
        self.take("craftscript")
        version = self.take()
        if version.kind != "NUMBER" or version.value != "0.3":
            raise CraftError(f"{self.path.name}:{version.line}: expected craftscript 0.3")
        doc = Document(self.path, version.value)
        self.finish_statement()
        while self.tokens[self.pos].kind != "EOF":
            self.skip_newlines()
            if self.tokens[self.pos].kind == "EOF":
                break
            token = self.tokens[self.pos]
            if token.value == "library":
                self.parse_library(doc)
            elif token.value == "import":
                self.parse_import(doc)
            elif token.value == "const":
                self.parse_const(doc)
            elif token.value == "function":
                function = self.parse_function()
                doc.functions[function.name] = function
            elif token.value == "component":
                component = self.parse_component()
                if component.name in doc.components:
                    raise CraftError(f"duplicate component {component.name}")
                doc.components[component.name] = component
            elif token.value == "drawing":
                drawing = self.parse_drawing()
                doc.drawings[drawing.name] = drawing
            else:
                raise CraftError(f"{self.path.name}:{token.line}:{token.column}: unknown top-level declaration {token.value!r}")
        return doc

    def parse_library(self, doc: Document) -> None:
        self.take("library")
        name = self.take()
        if name.kind != "STRING":
            raise CraftError("library name must be a string")
        self.take("version")
        version = self.take()
        if version.kind != "STRING":
            raise CraftError("library version must be a string")
        doc.library = json.loads(name.value)
        doc.library_version = json.loads(version.value)
        self.finish_statement()

    def parse_import(self, doc: Document) -> None:
        self.take("import")
        name = json.loads(self.take().value)
        self.take("version")
        version = json.loads(self.take().value)
        self.take("as")
        alias = self.take().value
        if alias in doc.imports:
            raise CraftError(f"duplicate import alias {alias}")
        doc.imports[alias] = (name, version)
        self.finish_statement()

    def parse_const(self, doc: Document) -> None:
        self.take("const")
        name = self.take().value
        self.take("=")
        doc.constants[name] = self.expression()
        self.finish_statement()

    def parse_type(self) -> str:
        name = self.take().value
        if self.accept("<"):
            inner = self.parse_type()
            self.take(">")
            return f"{name}<{inner}>"
        return name

    def parse_params(self) -> list[tuple[str, str, Any | None]]:
        self.take("(")
        params = []
        if self.accept(")"):
            return params
        while True:
            name = self.take().value
            self.take(":")
            type_name = self.parse_type()
            default = None
            if self.accept("="):
                default = self.expression({",", ")"})
            params.append((name, type_name, default))
            if self.accept(")"):
                break
            self.take(",")
        return params

    def parse_function(self) -> Function:
        self.take("function")
        name = self.take().value
        params = self.parse_params()
        self.take("->")
        return_type = self.parse_type()
        body = self.parse_block("function")
        return Function(name, params, return_type, body)

    def parse_component(self) -> Component:
        self.take("component")
        name = self.take().value
        params = self.parse_params()
        self.take("->")
        kind = self.take().value
        if kind not in {"Part", "Assembly"}:
            raise CraftError(f"component {name}: kind must be Part or Assembly")
        body = self.parse_block("component")
        if not body or not isinstance(body[-1], Output):
            raise CraftError(f"component {name}: final statement must be output")
        return Component(name, kind, params, body)

    def parse_block(self, kind: str) -> list[Any]:
        self.take("{")
        self.skip_newlines()
        body = []
        while not self.accept("}"):
            if self.tokens[self.pos].kind == "EOF":
                raise CraftError(f"unclosed {kind} block")
            token = self.tokens[self.pos]
            if token.value == "let":
                self.take("let")
                name = self.take().value
                self.take("=")
                body.append(Let(name, self.expression()))
                self.finish_statement()
            elif token.value == "mark" and kind == "component":
                self.take("mark")
                name = self.take().value
                args = self.parse_call_args()
                body.append(Mark(name, args))
                self.finish_statement()
            elif token.value == "output" and kind == "component":
                self.take("output")
                body.append(Output(self.expression()))
                self.finish_statement()
            elif token.value == "return" and kind == "function":
                self.take("return")
                body.append(Return(self.expression()))
                self.finish_statement()
            else:
                raise CraftError(f"{self.path.name}:{token.line}:{token.column}: unsupported {kind} statement {token.value!r}")
            self.skip_newlines()
        return body

    def parse_drawing(self) -> Drawing:
        self.take("drawing")
        name = self.take().value
        params = self.parse_params()
        self.take("of")
        root_name = self.qualified_name()
        root_args = self.parse_call_args()
        root = Call(root_name, root_args)
        self.take("{")
        self.skip_newlines()
        sheets = []
        while not self.accept("}"):
            self.take("sheet")
            size = self.take().value
            orientation = self.take().value
            self.take("{")
            self.skip_newlines()
            items = []
            while not self.accept("}"):
                items.append(self.parse_sheet_item())
                self.skip_newlines()
            sheets.append(Sheet(size, orientation, items))
            self.skip_newlines()
        return Drawing(name, params, root, sheets)

    def parse_sheet_item(self) -> SheetItem:
        token = self.take()
        keyword = token.value
        if keyword == "projection":
            value = self.take().value
            self.finish_statement()
            return SheetItem(keyword, None, [], value)
        if keyword == "note":
            text = self.take()
            if text.kind != "STRING":
                raise CraftError("note text must be a string")
            args = self.parse_call_args()
            self.finish_statement()
            return SheetItem(keyword, None, args, json.loads(text.value))
        if keyword == "dimension":
            kind = self.take().value
            args = self.parse_call_args()
            self.finish_statement()
            return SheetItem(keyword, kind, args)
        if keyword in {"view", "section", "detail"}:
            name = self.take().value
            args = self.parse_call_args()
            self.finish_statement()
            return SheetItem(keyword, name, args)
        if keyword in {"title_block", "tolerance"}:
            args = self.parse_call_args()
            self.finish_statement()
            return SheetItem(keyword, None, args)
        raise CraftError(f"{self.path.name}:{token.line}:{token.column}: unknown drawing item {keyword!r}")

    def qualified_name(self) -> str:
        name = self.take().value
        while self.accept("."):
            name += "." + self.take().value
        return name

    def parse_call_args(self) -> list[tuple[str, Any]]:
        self.take("(")
        args = []
        if self.accept(")"):
            return args
        while True:
            name = self.take().value
            self.take(":")
            args.append((name, self.expression({",", ")"})))
            if self.accept(")"):
                break
            self.take(",")
        return args

    PRECEDENCE = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 3, "<=": 3, ">": 3, ">=": 3,
                  "+": 4, "-": 4, "*": 5, "/": 5, "%": 5}

    def expression(self, stop: set[str] | None = None, minimum: int = 0) -> Any:
        stop = stop or set()
        if self.peek("if") and "if" not in stop:
            self.take("if")
            condition = self.expression({"then"})
            self.take("then")
            yes = self.expression({"else"})
            self.take("else")
            no = self.expression(stop)
            return Conditional(condition, yes, no)
        left = self.unary(stop)
        while self.tokens[self.pos].value in self.PRECEDENCE and self.tokens[self.pos].value not in stop:
            op = self.tokens[self.pos].value
            precedence = self.PRECEDENCE[op]
            if precedence < minimum:
                break
            self.take()
            right = self.expression(stop, precedence + 1)
            left = Binary(op, left, right)
        return left

    def unary(self, stop: set[str]) -> Any:
        if self.tokens[self.pos].value in {"+", "-", "not"}:
            op = self.take().value
            return Unary(op, self.unary(stop))
        return self.primary(stop)

    def primary(self, stop: set[str]) -> Any:
        token = self.take()
        if token.kind == "NUMBER":
            value: Any = Literal(("number", token.value))
            if self.tokens[self.pos].kind == "IDENT" and self.tokens[self.pos].value in {"mm", "cm", "m", "in", "deg", "rad"}:
                value = Literal(("quantity", token.value, self.take().value))
            return value
        if token.kind == "RATIO":
            return Literal(("ratio", token.value))
        if token.kind == "STRING":
            return Literal(("string", json.loads(token.value)))
        if token.value == "(":
            first = self.expression({",", ")"})
            if self.accept(","):
                items = [first]
                while True:
                    items.append(self.expression({",", ")"}))
                    if not self.accept(","):
                        break
                self.take(")")
                return VectorExpr(items)
            self.take(")")
            return first
        if token.value == "[":
            if self.accept("]"):
                return ListExpr([])
            first = self.expression({",", "]", "for", "if"})
            if self.peek("for") or self.peek("if"):
                clauses = []
                while self.peek("for") or self.peek("if"):
                    if self.accept("for"):
                        variable = self.take().value
                        self.take("in")
                        iterable = self.expression({"for", "if", "]"})
                        clauses.append(("for", variable, iterable))
                    else:
                        self.take("if")
                        clauses.append(("if", "", self.expression({"for", "if", "]"})))
                self.take("]")
                return Comprehension(first, clauses)
            items = [first]
            while self.accept(","):
                items.append(self.expression({",", "]"}))
            self.take("]")
            return ListExpr(items)
        if token.kind == "IDENT":
            if token.value in {"true", "false"}:
                return Literal(("boolean", token.value == "true"))
            name = token.value
            while self.accept("."):
                name += "." + self.take().value
            if self.peek("("):
                return Call(name, self.parse_call_args())
            return Ref(name)
        raise CraftError(f"{self.path.name}:{token.line}:{token.column}: unexpected token {token.value!r}")


# ---------- Runtime values and evaluation ----------

@dataclass(frozen=True)
class Quantity:
    value: float
    dimension: str = "scalar"

    def add(self, other: "Quantity", sign: float = 1) -> "Quantity":
        if self.dimension != other.dimension:
            raise CraftError(f"dimension mismatch: {self.dimension} and {other.dimension}")
        return Quantity(self.value + sign * other.value, self.dimension)

    def multiply(self, other: "Quantity") -> "Quantity":
        if self.dimension in {"scalar", "integer"}:
            return Quantity(self.value * other.value, other.dimension)
        if other.dimension in {"scalar", "integer"}:
            return Quantity(self.value * other.value, self.dimension)
        raise CraftError(f"unsupported dimensions: {self.dimension} * {other.dimension}")

    def divide(self, other: "Quantity") -> "Quantity":
        if other.value == 0:
            raise CraftError("division by zero")
        if other.dimension in {"scalar", "integer"}:
            return Quantity(self.value / other.value, self.dimension)
        if self.dimension == other.dimension:
            return Quantity(self.value / other.value, "scalar")
        raise CraftError(f"unsupported dimensions: {self.dimension} / {other.dimension}")


@dataclass
class Value:
    kind: str
    data: Any


@dataclass
class ComponentRef:
    document: "Document"
    name: str
    arguments: dict[str, Value]


@dataclass
class Occurrence:
    reference: ComponentRef
    name: str
    translation: tuple[Quantity, Quantity, Quantity]
    rotation: tuple[tuple[Quantity, Quantity, Quantity], Quantity]


@dataclass
class EvaluatedComponent:
    document: Document
    component: Component
    values: dict[str, Value]
    marks: dict[str, dict[str, Value]]
    output: Value


class Evaluator:
    def __init__(self, documents: dict[Path, Document], geometry_backend: Any = None):
        self.documents = documents
        self.libraries = {doc.library: doc for doc in documents.values() if doc.library}
        self.geometry_backend = geometry_backend
        self.component_cache: dict[tuple[int, str, str], EvaluatedComponent] = {}

    def evaluate(self, node: Any, env: dict[str, Value], doc: Document) -> Value:
        if isinstance(node, Literal):
            return self.literal(node.value)
        if isinstance(node, Ref):
            if node.name in env:
                return env[node.name]
            if node.name in doc.constants:
                return self.evaluate(doc.constants[node.name], env, doc)
            return Value("enum", node.name)
        if isinstance(node, VectorExpr):
            return Value("vector", [self.evaluate(item, env, doc) for item in node.items])
        if isinstance(node, ListExpr):
            return Value("list", [self.evaluate(item, env, doc) for item in node.items])
        if isinstance(node, Unary):
            value = self.evaluate(node.value, env, doc)
            if node.op == "not":
                return Value("quantity", Quantity(int(not self.boolean(value)), "boolean"))
            quantity = self.quantity(value)
            return Value("quantity", Quantity(-quantity.value if node.op == "-" else quantity.value, quantity.dimension))
        if isinstance(node, Binary):
            return self.binary(node, env, doc)
        if isinstance(node, Conditional):
            condition = self.evaluate(node.condition, env, doc)
            return self.evaluate(node.yes if self.boolean(condition) else node.no, env, doc)
        if isinstance(node, Comprehension):
            return self.comprehension(node, env, doc)
        if isinstance(node, Call):
            return self.call(node, env, doc)
        raise CraftError(f"unsupported expression {type(node).__name__}")

    def literal(self, value: tuple) -> Value:
        kind = value[0]
        if kind == "number":
            text = value[1]
            dimension = "integer" if re.fullmatch(r"\d+", text) else "scalar"
            return Value("quantity", Quantity(float(text), dimension))
        if kind == "quantity":
            number, unit = float(value[1]), value[2]
            factors = {"mm": (1, "length"), "cm": (10, "length"), "m": (1000, "length"),
                       "in": (25.4, "length"), "deg": (1, "angle"), "rad": (180 / math.pi, "angle")}
            factor, dimension = factors[unit]
            return Value("quantity", Quantity(number * factor, dimension))
        if kind == "string":
            return Value("string", value[1])
        if kind == "boolean":
            return Value("quantity", Quantity(int(value[1]), "boolean"))
        if kind == "ratio":
            left, right = re.split(r"\s*:\s*", value[1])
            return Value("ratio", float(left) / float(right))
        raise CraftError(f"unknown literal {kind}")

    def quantity(self, value: Value, dimension: str | None = None) -> Quantity:
        if value.kind != "quantity":
            raise CraftError(f"expected quantity, got {value.kind}")
        if dimension and value.data.dimension != dimension:
            if not (dimension == "scalar" and value.data.dimension == "integer"):
                raise CraftError(f"expected {dimension}, got {value.data.dimension}")
        return value.data

    def boolean(self, value: Value) -> bool:
        return bool(self.quantity(value, "boolean").value)

    def vector(self, value: Value, size: int, dimension: str | None = None) -> list[Quantity]:
        if value.kind != "vector" or len(value.data) != size:
            raise CraftError(f"expected Vector{size}")
        return [self.quantity(item, dimension) for item in value.data]

    def binary(self, node: Binary, env: dict[str, Value], doc: Document) -> Value:
        op = node.op
        left = self.evaluate(node.left, env, doc)
        if op == "and":
            return Value("quantity", Quantity(int(self.boolean(left) and self.boolean(self.evaluate(node.right, env, doc))), "boolean"))
        if op == "or":
            return Value("quantity", Quantity(int(self.boolean(left) or self.boolean(self.evaluate(node.right, env, doc))), "boolean"))
        right = self.evaluate(node.right, env, doc)
        if op in {"==", "!=", "<", "<=", ">", ">="}:
            if left.kind != right.kind:
                raise CraftError("comparison type mismatch")
            if left.kind == "quantity":
                a, b = left.data.value, right.data.value
                if left.data.dimension != right.data.dimension:
                    raise CraftError("comparison dimension mismatch")
            elif left.kind in {"string", "enum"}:
                a, b = left.data, right.data
            else:
                raise CraftError("unsupported comparison")
            result = {"==": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]
            return Value("quantity", Quantity(int(result), "boolean"))
        if op == "+" and left.kind == "list" and right.kind == "list":
            return Value("list", left.data + right.data)
        if left.kind == "vector" or right.kind == "vector":
            if left.kind == "vector" and right.kind == "vector" and op in {"+", "-"}:
                return Value("vector", [self.binary_values(op, a, b) for a, b in zip(left.data, right.data)])
            if left.kind == "vector" and right.kind == "quantity" and op in {"*", "/"}:
                return Value("vector", [self.binary_values(op, item, right) for item in left.data])
            if left.kind == "quantity" and right.kind == "vector" and op == "*":
                return Value("vector", [self.binary_values(op, left, item) for item in right.data])
            raise CraftError("unsupported vector operation")
        return self.binary_values(op, left, right)

    def binary_values(self, op: str, left: Value, right: Value) -> Value:
        if left.kind != "quantity" or right.kind != "quantity":
            raise CraftError(f"unsupported operands for {op}")
        a, b = left.data, right.data
        if op == "+": return Value("quantity", a.add(b))
        if op == "-": return Value("quantity", a.add(b, -1))
        if op == "*": return Value("quantity", a.multiply(b))
        if op == "/": return Value("quantity", a.divide(b))
        if op == "%":
            if a.dimension != "integer" or b.dimension != "integer":
                raise CraftError("remainder requires integers")
            return Value("quantity", Quantity(a.value % b.value, "integer"))
        raise CraftError(f"unknown operator {op}")

    def comprehension(self, node: Comprehension, env: dict[str, Value], doc: Document) -> Value:
        def expand(index: int, scope: dict[str, Value]) -> list[Value]:
            if index == len(node.clauses):
                return [self.evaluate(node.item, scope, doc)]
            kind, variable, expression = node.clauses[index]
            if kind == "if":
                if self.boolean(self.evaluate(expression, scope, doc)):
                    return expand(index + 1, scope)
                return []
            iterable = self.evaluate(expression, scope, doc)
            if iterable.kind != "range":
                raise CraftError("comprehension iterable must be range")
            result = []
            for item in iterable.data:
                local = dict(scope)
                local[variable] = Value("quantity", Quantity(item, "integer"))
                result.extend(expand(index + 1, local))
            return result
        return Value("list", expand(0, dict(env)))
    def call(self, node: Call, env: dict[str, Value], doc: Document) -> Value:
        args = {name: self.evaluate(value, env, doc) for name, value in node.args}
        if len(args) != len(node.args):
            raise CraftError(f"duplicate argument in {node.name}")
        name = node.name
        base = name.split(".")[-1]
        if base == "range":
            self.require_args(name, args, {"start", "stop"}, {"step"})
            start = int(self.quantity(args["start"], "integer").value)
            stop = int(self.quantity(args["stop"], "integer").value)
            step = int(self.quantity(args.get("step", Value("quantity", Quantity(1, "integer"))), "integer").value)
            if step == 0:
                raise CraftError("range step must be nonzero")
            return Value("range", range(start, stop, step))
        if base in {"sin", "cos", "tan"}:
            self.require_args(name, args, {"angle"}, set())
            angle = math.radians(self.quantity(args["angle"], "angle").value)
            return Value("quantity", Quantity(getattr(math, base)(angle)))
        if base in {"sqrt", "abs"}:
            self.require_args(name, args, {"value"}, set())
            quantity = self.quantity(args["value"])
            result = math.sqrt(quantity.value) if base == "sqrt" else abs(quantity.value)
            return Value("quantity", Quantity(result, quantity.dimension))
        if base == "name":
            self.require_args(name, args, {"prefix", "index"}, set())
            prefix = args["prefix"]
            index = args["index"]
            if prefix.kind != "string":
                raise CraftError("name prefix must be a string")
            return Value("string", f"{prefix.data}_{int(self.quantity(index, 'integer').value)}")
        if base == "rotation":
            self.require_args(name, args, {"axis", "angle"}, set())
            return Value("rotation", (self.vector(args["axis"], 3, "scalar"), self.quantity(args["angle"], "angle")))
        if base == "relative_to":
            self.require_args(name, args, {"view"}, set())
            return Value("relative_to", args["view"])
        if base == "instance":
            self.require_args(name, args, {"of"}, {"at", "rotate", "name", "relative_to"})
            reference = args["of"]
            if reference.kind != "component_ref":
                raise CraftError("instance of must be a component reference")
            zero = Value("vector", [Value("quantity", Quantity(0, "length")) for _ in range(3)])
            translation = self.vector(args.get("at", zero), 3, "length")
            rotation = args.get("rotate")
            if rotation is None:
                axis = [Quantity(0, "scalar"), Quantity(0, "scalar"), Quantity(1, "scalar")]
                angle = Quantity(0, "angle")
            else:
                if rotation.kind != "rotation":
                    raise CraftError("rotate must be rotation(...)")
                axis, angle = rotation.data
            occurrence_name = args.get("name", Value("string", base)).data
            return Value("occurrence", Occurrence(reference.data, occurrence_name, tuple(translation), (tuple(axis), angle)))
        if base == "assembly":
            self.require_args(name, args, {"occurrences"}, set())
            if args["occurrences"].kind != "list":
                raise CraftError("assembly occurrences must be a list")
            return Value("assembly", args["occurrences"].data)
        if base in {"box", "cylinder", "sphere", "polygon", "cone", "hole", "profile", "extrude", "revolve", "fillet", "chamfer", "thread", "gear", "translate", "rotate", "union", "subtract", "intersect", "geometry", "linear_pattern", "grid_pattern", "radial_pattern"}:
            if self.geometry_backend is None:
                raise CraftError(f"geometry backend required for {base}")
            return self.geometry_backend.call(base, args, self, env, doc)
        reference = self.resolve_component(name, args, doc)
        return Value("component_ref", reference)

    def require_args(self, name: str, args: dict[str, Value], required: set[str], optional: set[str]) -> None:
        missing = required - set(args)
        unknown = set(args) - required - optional
        if missing:
            raise CraftError(f"{name}: missing arguments {sorted(missing)}")
        if unknown:
            raise CraftError(f"{name}: unknown arguments {sorted(unknown)}")

    def resolve_component(self, name: str, args: dict[str, Value], doc: Document) -> ComponentRef:
        if "." in name:
            alias, component_name = name.split(".", 1)
            if alias not in doc.imports:
                raise CraftError(f"unknown import alias {alias}")
            library_name, version = doc.imports[alias]
            target = self.libraries.get(library_name)
            if target is None:
                raise CraftError(f"unknown library {library_name}")
            if target.library_version != version:
                raise CraftError(f"library {library_name} version {version} not found")
        else:
            component_name = name
            target = doc
        if component_name not in target.components:
            raise CraftError(f"unknown component {name}")
        component = target.components[component_name]
        expected = {param[0] for param in component.params}
        unknown = set(args) - expected
        if unknown:
            raise CraftError(f"{name}: unknown parameters {sorted(unknown)}")
        return ComponentRef(target, component_name, args)

    def evaluate_component(self, reference: ComponentRef, stack: tuple[tuple[int, str], ...] = ()) -> EvaluatedComponent:
        doc = reference.document
        component = doc.components[reference.name]
        key = (id(doc), reference.name, repr(sorted((k, v.kind, repr(v.data)) for k, v in reference.arguments.items())))
        if key in self.component_cache:
            return self.component_cache[key]
        identity = (id(doc), reference.name)
        if identity in stack:
            raise CraftError(f"component dependency cycle at {reference.name}")
        env: dict[str, Value] = {}
        expected_parameters = {param[0] for param in component.params}
        unknown_arguments = set(reference.arguments) - expected_parameters
        if unknown_arguments:
            raise CraftError(f"{reference.name}: unknown parameters {sorted(unknown_arguments)}")
        for name, type_name, default in component.params:
            if name in reference.arguments:
                value = reference.arguments[name]
            elif default is not None:
                value = self.evaluate(default, env, doc)
            else:
                raise CraftError(f"{reference.name}: missing parameter {name}")
            self.check_type(value, type_name)
            env[name] = value
        marks: dict[str, dict[str, Value]] = {}
        output = None
        for statement in component.body:
            if isinstance(statement, Let):
                if statement.name in env:
                    raise CraftError(f"duplicate name {statement.name}")
                env[statement.name] = self.evaluate(statement.expression, env, doc)
            elif isinstance(statement, Mark):
                marks[statement.name] = {key: self.evaluate(value, env, doc) for key, value in statement.args}
            elif isinstance(statement, Output):
                if output is not None:
                    raise CraftError(f"{reference.name}: multiple output statements")
                output = self.evaluate(statement.expression, env, doc)
            else:
                raise CraftError(f"{reference.name}: unsupported component statement")
        if output is None:
            raise CraftError(f"{reference.name}: missing output")
        if component.kind == "Part" and output.kind != "shape":
            raise CraftError(f"{reference.name}: Part must output Shape, got {output.kind}")
        if component.kind == "Assembly" and output.kind != "assembly":
            raise CraftError(f"{reference.name}: Assembly must output Assembly, got {output.kind}")
        result = EvaluatedComponent(doc, component, env, marks, output)
        self.component_cache[key] = result
        return result

    def check_type(self, value: Value, type_name: str) -> None:
        simple = {
            "Length": ("quantity", "length"), "Angle": ("quantity", "angle"),
            "Scalar": ("quantity", "scalar"), "Integer": ("quantity", "integer"),
            "Boolean": ("quantity", "boolean"), "String": ("string", None),
            "Shape": ("shape", None), "Assembly": ("assembly", None),
            "Rotation": ("rotation", None), "ComponentUse": ("component_ref", None),
            "Occurrence": ("occurrence", None), "Profile": ("profile", None),
        }
        if type_name in simple:
            kind, dimension = simple[type_name]
            if value.kind != kind:
                raise CraftError(f"expected {type_name}, got {value.kind}")
            if dimension:
                self.quantity(value, dimension)
            return
        if type_name.startswith("Vector"):
            match = re.fullmatch(r"Vector([23])<(.+)>", type_name)
            if not match:
                raise CraftError(f"invalid type {type_name}")
            self.vector(value, int(match.group(1)), match.group(2))
            return
        if type_name.startswith("List<"):
            if value.kind != "list":
                raise CraftError(f"expected {type_name}")
            inner = type_name[5:-1]
            for item in value.data:
                self.check_type(item, inner)
            return
        raise CraftError(f"unsupported type {type_name}")
