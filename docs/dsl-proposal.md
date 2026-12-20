# CraftScript DSL proposal

> **Status: draft.** CraftScript 0.1 is a design proposal, not an implemented language. Nothing in this document guarantees parser, renderer, or exporter support yet. Compatibility with CortexCAD or any other product is neither required nor implied.

## 1. Purpose

CraftScript is a human-readable, AI-friendly language for describing parametric CAD parts. It is intended to be:

- small enough for an AI system to generate reliably;
- explicit enough to avoid ambiguous geometry and units;
- immutable and side-effect-free, so evaluation is deterministic;
- independent of a particular CAD kernel;
- suitable for source control, review, and automated validation.

The initial core describes one parametric part using primitive solids, transformations, and Boolean operations. More expressive modeling features are deferred until the core has a tested reference implementation.

## 2. Design principles

1. **Explicit over implicit.** Length and angle literals carry units. Geometry functions use named arguments.
2. **Immutable values.** A declaration creates a new name; it never mutates an existing value.
3. **No hidden evaluation order.** References must point to previously declared names.
4. **No arbitrary code execution.** The language has data and geometry operations only, not general-purpose programming or I/O.
5. **Separate validation from geometry.** Syntax and type errors are reported before a CAD kernel is called. Kernel validity is reported separately.
6. **AI output is untrusted input.** Generated source must be parsed, validated, resource-limited, and reviewed before export or manufacturing use.

## 3. Minimal example

```craftscript
craftscript 0.1

param width = 80 mm
param depth = 60 mm
param thickness = 6 mm
param hole_diameter = 8 mm

part mounting_bracket {
    let base = box(size: (width, depth, thickness))
    let hole = cylinder(
        radius: hole_diameter / 2,
        height: thickness * 3
    )
    let corner_hole = translate(
        shape: hole,
        by: (width / 2 - 10 mm, depth / 2 - 10 mm, 0 mm)
    )
    let drilled = subtract(base: base, tools: [corner_hole])
    output drilled
}
```

The same example is in [`examples/mounting_bracket.craft`](../examples/mounting_bracket.craft). It is illustrative source code and has not yet been executed by a CraftScript implementation.

## 4. Lexical structure

### Identifiers

Identifiers are case-sensitive and match:

```text
[A-Za-z_][A-Za-z0-9_]*
```

Keywords, built-in function names, and unit names are reserved. Names must be unique within a CraftScript 0.1 document; shadowing is not allowed in this version.

### Comments and whitespace

- `#` starts a comment that continues to the end of the line.
- Spaces and tabs are insignificant between tokens. When two unit tokens could match, the longest unit name wins (`mm` before `m`).
- A newline terminates a statement when bracket depth is zero.
- Newlines are ignored inside parentheses `()` and square brackets `[]`, allowing multi-line calls and collections.
- Newlines remain significant inside part braces `{}` because those braces delimit scope, not expression grouping.
- Semicolons are not used.
- Empty lines are ignored.

### Numbers and units

Numbers use decimal notation, optionally with an exponent. A length or angle unit may follow a number, with or without whitespace.

Supported units in the core proposal:

| Dimension | Units |
| --- | --- |
| Length | `mm`, `cm`, `m`, `in` |
| Angle | `deg`, `rad` |
| Dimensionless | no suffix |

Examples: `6 mm`, `0.25 in`, `90 deg`, `1.5707963267948966 rad`, and `3`.

Length and angle literals must not be treated as dimensionless numbers. Implementations must convert between compatible units without losing the declared dimension. Future versions may add unit-default declarations, but implicit unit inference is not part of CraftScript 0.1.

## 5. Document structure

A CraftScript 0.1 document contains:

1. the header `craftscript 0.1`;
2. zero or more global `param` declarations;
3. exactly one `part` declaration.

A part contains local parameters, immutable `let` declarations, and exactly one final `output` statement. The output statement must be the part's last statement.

Global parameters are visible inside the part. A local declaration may reference global parameters and earlier local declarations. Circular references and forward references are errors.

## 6. Statements

### Parameter declaration

```craftscript
param name = expression
```

A parameter must evaluate to a scalar number with a length, angle, or dimensionless type. Parameters are intended for dimensions and other named constants.

### Immutable value declaration

```craftscript
let name = expression
```

A `let` declaration can bind any core value type, including a shape, vector, list, or scalar. Existing values are never overwritten.

### Output declaration

```craftscript
output name
```

The named value must be a shape. Exactly one `output` statement is required, and it must be the last statement in the part. A part may produce multiple disconnected bodies; requiring a single solid is an exporter-specific constraint, not a language rule.

## 7. Expressions

CraftScript 0.1 supports:

- scalar numbers and unit-qualified numbers;
- references to previously declared names;
- 3D vectors: `(x, y, z)`;
- lists: `[item1, item2, ...]`;
- built-in function calls with named arguments;
- unary `+` and `-`;
- binary `+`, `-`, `*`, and `/`;
- parentheses for grouping.

Operator precedence, from highest to lowest, is unary operators, multiplication/division, then addition/subtraction. Operators at the same precedence are left-associative.

There is no implicit multiplication: `2 width` is invalid; write `2 * width`.

### Type rules

- `+` and `-` require operands of the same dimension. They work on scalars and corresponding vector components.
- Multiplication and division follow dimensional analysis. For example, `length * dimensionless` produces a length, and `length / length` produces a dimensionless ratio. CraftScript 0.1 supports only dimensionless, length, and angle result types; results with other dimensions are errors.
- Division by zero is an evaluation error.
- Vectors have exactly three components, and all components of a vector must have the same dimension. Vector addition and subtraction require vectors of the same dimension; scalar multiplication and division follow the dimensional rules below.
- Lists are homogeneous. Geometry built-ins require lists of shapes where specified.
- Comparison operators, conditionals, loops, and general functions are not part of the core.

## 8. Core built-in functions

All geometry function arguments use the `name: value` form. Positional arguments are reserved for possible future extensions and are invalid for these built-ins in CraftScript 0.1.

| Function | Arguments | Result |
| --- | --- | --- |
| `box` | `size: Vector3<Length>` | A box centered at the local origin |
| `cylinder` | `radius: Length`, `height: Length` | A cylinder centered at the local origin, axis along local Z |
| `sphere` | `radius: Length` | A sphere centered at the local origin |
| `translate` | `shape: Shape`, `by: Vector3<Length>` | The shape moved by the vector |
| `rotate` | `shape: Shape`, `axis: Vector3<Dimensionless>`, `angle: Angle` | The shape rotated around the local origin |
| `union` | `shapes: List<Shape>` | The union of all input shapes |
| `subtract` | `base: Shape`, `tools: List<Shape>` | The base with every tool subtracted |
| `intersect` | `shapes: List<Shape>` | The intersection of all input shapes |

Additional rules:

- Box size components, cylinder radius and height, and sphere radius must be greater than zero.
- A rotation axis must be nonzero; implementations normalize it. Positive angles follow the right-hand rule.
- `union` and `intersect` require at least one input shape. `subtract` requires at least one tool.
- Boolean results may be empty or contain multiple bodies. An empty result is reported as a geometry evaluation error rather than silently replaced with another shape.
- Transformations do not mutate their input shape.

Primitive placement is relative to each primitive's local origin. Use `translate` or `rotate` to place shapes explicitly.

## 9. Evaluation and errors

A reference implementation should process a document in these phases:

1. lex and parse into an abstract syntax tree;
2. perform scope, name, arity, and type checks;
3. evaluate parameters and immutable values in declaration order;
4. send the resulting geometry request to a kernel adapter;
5. report kernel-specific validity and export errors separately.

Every diagnostic should include a source line and column, a stable machine-readable code, a human-readable message, and—where possible—the relevant source snippet. Implementations must not crash or execute host commands on malformed input.

Syntax validity does not guarantee that a CAD kernel can construct a valid solid. Likewise, a successful preview does not guarantee manufacturing suitability. Those checks remain separate.

## 10. Safety and resource limits

Because AI systems may generate CraftScript, implementations should impose documented limits on:

- source size and nesting depth;
- expression and declaration counts;
- list sizes and Boolean operand counts;
- evaluation time and memory;
- tessellation complexity;
- output file size.

These limits are implementation policy, not geometry semantics. Exceeding a limit must produce a controlled diagnostic.

## 11. Versioning

The header version is `major.minor`. The initial proposal is `craftscript 0.1`.

- Minor versions may add backward-compatible constructs.
- Major versions may change semantics or remove constructs.
- Implementations must reject unsupported versions with a clear diagnostic.
- A future stable language should use an explicit compatibility policy and migration guide.

## 12. Deferred extensions

The following are possibilities for later proposals, not features of CraftScript 0.1:

- sketches, closed profiles, holes, and extrusion/revolution;
- fillets, chamfers, and other kernel operations;
- user-defined functions, loops, and conditionals;
- linear, grid, and radial patterns;
- assemblies, instances, and part relationships;
- materials and physical properties;
- technical drawings and annotations;
- kernel-specific extension namespaces.

Sketch and assembly semantics need particular care because profile orientation, instance transforms, and dependency ordering affect reproducibility. They should not be added by implication.

## 13. AI integration contract

An AI integration should request CraftScript source, constrain generation to the selected language version and built-ins, and then run the normal parser and validator. It should not execute generated source directly.

A useful integration boundary is a JSON response containing a language version and source string. The application should present the generated source for human review before geometry generation, export, or any manufacturing workflow.

## 14. Open design questions

Before a stable specification is published, the project should decide:

- the sketch/profile API and face orientation rules;
- whether assemblies use explicit instances or nested part declarations;
- how kernel-specific operations are namespaced;
- whether unit-default declarations are useful enough to justify implicit typing;
- how drawings reference model versions and views.

Discussions can use the repository's **DSL proposal** issue template.



