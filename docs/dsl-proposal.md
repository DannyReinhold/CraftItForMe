# CraftScript DSL proposal

> **Status: draft, CraftScript 0.3.** This is the single current language proposal. It defines reusable parametric parts, nested assemblies, libraries, functions, patterns, linked drawings, profiles, finishing operations, gears, and real helical threads. The examples are specification targets, not evidence of an implemented product. No production parser or exporter exists yet.

## 1. Language goals

CraftScript is human-readable, deterministic, source-controllable, AI-friendly, and independent of a CAD kernel. It separates component definitions from placed occurrences. AI-generated source is untrusted input: parse, validate, resource-limit, and review it before geometry generation or export.

The language has no host I/O, mutable variables, arbitrary code execution, or implicit geometry placement. Geometry validity and engineering suitability are separate from syntax validity.

## 2. Documents and libraries

A document starts with `craftscript 0.3`. It may contain one optional library declaration, imports, and any number of constants, functions, components, and drawings.

```craftscript
craftscript 0.3

library "craftitfor.me/fasteners" version "1.0.0"

import "craftitfor.me/structural" version "1.0.0" as structural

const clearance = 1 mm

component example(width: Length = 80 mm) -> Part {
    let blank = box(size: (width, 60 mm, 6 mm))
    output blank
}
```

Library identifiers and import versions are strings. Imports require a unique alias and are referenced as `alias.component(...)`. A library exports its declared components and functions. Exact versions make dependency resolution reproducible. A future registry/lockfile is an implementation detail, not part of the geometry language.

## 3. Lexical rules

- Identifiers match `[A-Za-z_][A-Za-z0-9_]*` and are case-sensitive.
- `#` starts a line comment. Strings use double quotes and support `\\`, `\"`, `\n`, and `\t` escapes.
- Newlines terminate declarations outside `()`, `[]`, and continued argument lists. Braces delimit bodies; they do not suppress statement newlines.
- Numbers support decimal notation and exponents. Units are `mm`, `cm`, `m`, `in`, `deg`, and `rad`; dimensionless numbers have no unit. Longest unit match wins (`mm` before `m`).
- `true` and `false` are Boolean literals. Enum-like arguments such as `xy`, `right`, and `iso_metric` are bare identifiers.
- All built-in and user-defined calls use named arguments: `name: expression`. Positional arguments are invalid.

## 4. Types

| Type | Meaning |
| --- | --- |
| `Integer`, `Scalar` | Dimensionless whole/real numbers |
| `Length`, `Angle` | Dimensioned scalars |
| `Boolean`, `String` | Logical and text values |
| `Vector2<T>`, `Vector3<T>` | Homogeneous two/three-component vectors |
| `List<T>` | Homogeneous immutable list |
| `Profile` | Closed planar polyline profile |
| `Shape` | Solid or compound geometry |
| `Rotation` | Axis and angle for placement |
| `ComponentUse` | Component reference plus parameter overrides |
| `Occurrence` | One placed component use |
| `Assembly` | A collection of occurrences |
| `Feature` | Named drawing metadata |
| `View` | Drawing view reference |

`Part` and `Assembly` after `->` are component kinds. A `Part` outputs `Shape`; an `Assembly` outputs `Assembly`.

Vectors require equal component dimensions. Lists are homogeneous. `+` concatenates lists of the same element type and adds compatible scalars/vectors. Multiplication and division follow dimensional analysis; unsupported derived dimensions are errors. Division by zero is an error. Comparisons return `Boolean`; `and`, `or`, and `not` require Booleans.

## 5. Constants, functions, and parameters

```craftscript
const default_clearance = 2 mm

function pitch(width: Length, gap: Length) -> Length {
    let result = width + gap
    return result
}

component bracket(
    width: Length = 80 mm,
    thickness: Length = 6 mm
) -> Part {
    // body
}
```

Constants are immutable and evaluated in declaration order. Functions have typed parameters and one final `return`; their bodies may contain `let` declarations. Functions are pure and non-recursive. Component and drawing parameters have types and optional defaults. Defaults may reference constants and earlier parameters. Missing, unknown, duplicate, or incorrectly typed overrides are errors.

## 6. Expressions

Expressions support numbers, strings, Booleans, references, qualified names, vectors, lists, calls, parentheses, unary `+`, `-`, `not`, binary `+`, `-`, `*`, `/`, `%`, comparisons, `and`, `or`, and conditional expressions:

```craftscript
let size = if enabled then 10 mm else 5 mm
```

Precedence from highest to lowest: unary, `*`/`/`/`%`, `+`/`-`, comparisons, `and`, `or`. Equal-precedence binary operators are left-associative. Only the selected conditional branch is evaluated; both branches must have compatible types.

List comprehensions create immutable lists:

```craftscript
let holes = [
    translate(shape: cutter, by: (i * 20 mm, 0 mm, 0 mm))
    for i in range(start: 0, stop: count)
    if i % 2 == 0
]
```

`range(start: Integer, stop: Integer, step: Integer = 1)` has an exclusive stop and nonzero step. The loop variable is scoped to the comprehension.

Mathematical calls are `sin(angle)`, `cos(angle)`, `tan(angle)`, `sqrt(value)`, and `abs(value)`, using named arguments. Trigonometric functions return `Scalar`; `sqrt` and `abs` preserve compatible scalar dimensions.

## 7. Components and occurrences

```craftscript
component mounting_bracket(width: Length = 80 mm) -> Part {
    let base = box(size: (width, 60 mm, 6 mm))
    mark mounting_hole(
        center: (width / 2 - 10 mm, 20 mm, 3 mm),
        axis: (0, 0, 1),
        diameter: 8 mm
    )
    output base
}

component pair(width: Length = 80 mm) -> Assembly {
    let left = instance(of: mounting_bracket(width: width), name: "left")
    let right = instance(
        of: mounting_bracket(width: width),
        name: "right",
        at: (100 mm, 0 mm, 0 mm),
        rotate: rotation(axis: (0, 0, 1), angle: 90 deg)
    )
    let result = assembly(occurrences: [left, right])
    output result
}
```

A component body contains `let` and `mark` declarations followed by exactly one final `output` statement. `output` accepts an expression, not just an identifier. Names are immutable and unique in their scope. Component/function dependency cycles are errors.

`geometry(of: component(...))` evaluates a `Part` and returns `Shape` for Boolean operations. `instance(of: component(...), ...)` returns an `Occurrence` for a part or assembly. Instance arguments are `at: Vector3<Length> = (0 mm, 0 mm, 0 mm)`, `rotate: Rotation = identity`, `name: String`, and optional `relative_to: String`. Rotation is about the local origin, followed by translation in the parent coordinate system. `relative_to` composes with an earlier occurrence and cannot cycle. Occurrence names are unique within the component.

`name(prefix: String, index: Integer)` returns a deterministic string such as `"bracket_3"`, useful for unique occurrence names in comprehensions. `assembly(occurrences: List<Occurrence>)` preserves hierarchy. `rotation(axis: Vector3<Scalar>, angle: Angle)` normalizes a nonzero axis and follows the right-hand rule.

## 8. Coordinate system and primitives

All coordinates use a right-handed system: X right, Y back, Z up. Angles are right-handed about their axis.

| Call | Required arguments | Geometry |
| --- | --- | --- |
| `box` | `size: Vector3<Length>` | Box centered at origin |
| `cylinder` | `radius: Length`, `height: Length` | Cylinder centered at origin, axis Z, from `-height/2` to `+height/2` |
| `sphere` | `radius: Length` | Sphere centered at origin |
| `polygon` | `sides: Integer`, `circumradius: Length`, `height: Length` | Regular prism centered at origin, axis Z; one vertex on +X |
| `cone` | `radius1: Length`, `radius2: Length`, `height: Length` | Frustum centered at origin, axis Z; radius1 at -Z |
| `hole` | `diameter: Length`, `depth: Length`, optional `axis: Vector3<Scalar>` | Cylindrical cutting tool centered at origin along normalized axis |

Dimensions must be positive; polygon sides must be at least three. `translate(shape, by)` and `rotate(shape, axis, angle)` return new shapes. `union(shapes)`, `intersect(shapes)`, and `subtract(base, tools)` require nonempty inputs where appropriate. Empty Boolean results and invalid kernel results are errors, never silent fallbacks.

## 9. Profiles and solid construction

`profile(points: List<Vector2<Length>>, plane: xy | xz | yz, closed: Boolean = true)` creates a planar polyline. `xy` maps `(u,v)` to `(u,v,0)`, `xz` to `(u,0,v)`, and `yz` to `(0,u,v)`. Extrusion normals are +Z, -Y, and +X respectively. Profiles must be closed, non-self-intersecting, and have nonzero area.

`extrude(profile: Profile, depth: Length, centered: Boolean = false)` extrudes along the profile normal. With `centered: false`, the profile lies at the start plane and extrusion ends at `depth`; with `true`, it spans `-depth/2` to `+depth/2`. Depth must be positive.

`revolve(profile: Profile, axis: Vector3<Scalar>, angle: Angle = 360 deg)` revolves around an axis through the origin in the profile plane. The axis must be nonzero and cannot cross the profile interior. Full and partial revolutions are supported.

`fillet(shape: Shape, radius: Length)` and `chamfer(shape: Shape, size: Length)` apply to all eligible edges. If an edge cannot be processed, the operation fails with a diagnostic; it does not silently return the original shape.

## 10. Threads

`thread` creates actual helical B-rep geometry, not cosmetic rings or texture:

```craftscript
let bolt_thread = thread(
    nominal_diameter: 12 mm,
    pitch: 1.75 mm,
    length: 28 mm,
    standard: iso_metric,
    hand: right,
    internal: false,
    tolerance: "6g",
    runout: 1.75 mm
)
```

Arguments are `nominal_diameter: Length`, `pitch: Length`, `length: Length`, `standard`, `hand`, `internal: Boolean`, `tolerance: String`, and `runout: Length`. The proposal reserves `iso_metric`, `iso_metric_fine`, `unified_unc`, and `unified_unf`, and `right`/`left` hands. The current reference backend implements only `iso_metric` and `iso_metric_fine`; other standards must be rejected rather than silently approximated.

The nominal threaded portion is centered on the Z axis and spans `-length/2` to `+length/2`. Runout extends beyond that interval at both ends. The reference backend uses ruled helical faces and a closed shell rather than a long profile sweep. External threads include a core spanning the complete runout envelope; internal threads return a major-diameter cutter with the inward helical groove removed. Internal and external ridges are phase-aligned by half a pitch so their crests do not intersect when mated.

`internal: false` returns an external threaded solid including its core; `internal: true` returns a cutting tool for an internal thread. The ISO metric form uses the 60-degree basic profile with `H = sqrt(3) * pitch / 2`. The reference basic minor diameter is `D - 1.25 * H` for both mating internal and external threads, matching the maintained ISO construction. Right-hand and left-hand helices have opposite lead.

**Tolerance limitation:** the reference backend accepts the example strings `"6g"` and `"6H"` but does not apply ISO fundamental deviations or tolerance-grade tables. These strings are metadata for the examples, not a certification of standards compliance. A production implementation must either implement the applicable standard tables or reject tolerance-class claims explicitly. Generated geometry must be validated as a solid and reviewed against the selected standard before manufacturing use.

## 11. Gears

`gear(module: Length, teeth: Integer, thickness: Length, pressure_angle: Angle, helix_angle: Angle = 0 deg)` creates an external involute gear centered at the origin with axis Z and axial span `-thickness/2` to `+thickness/2`.

For a spur gear, pitch diameter is `module * teeth`, outside diameter is `module * (teeth + 2)`, and root diameter is `module * (teeth - 2.5)`. Tooth thickness at the pitch circle is half the circular pitch, `pi * module / 2`. The reference implementation constructs involute flanks from the base circle to the outside circle and joins them to a root cylinder. `helix_angle: 0 deg` is a spur gear; nonzero values request a helical gear, which the current reference backend rejects as unimplemented.

Module, thickness, and tooth count must be positive. Bores, hubs, keyways, and shafts are separate editable operations. Gear geometry is not manufacturing-ready without profile, backlash, material, and tolerance review. The reference implementation approximates involute flanks with line segments; its faceted envelope can be slightly smaller than the nominal outside diameter, so implementations must report their approximation tolerance. Finishing operations such as chamfers can reduce the final envelope; dimensions must be checked on the resulting solid, not only on the input blank.
## 12. Patterns

`linear_pattern`, `grid_pattern`, and `radial_pattern` return `List<Occurrence>` and accept a `ComponentUse` plus layout parameters. Linear copies use `direction`, `spacing`, and `count`; grid copies use `rows`, `columns`, `row_spacing`, `column_spacing`, and `plane`; radial copies use `center`, `axis`, `radius`, `count`, `sweep`, and `start_angle`. Optional `at` and `rotate` define the base transform. Counts must be positive and axes nonzero. List comprehensions remain available for custom layouts.

## 13. Drawings

A drawing links to one component configuration:

```craftscript
drawing bracket_sheet(width: Length = 80 mm)
    of mounting_bracket(width: width) {
    sheet A3 landscape {
        projection third_angle
        title_block(title: "Bracket", drawing_number: "B-001", revision: "A")
        view front(at: (20 mm, 20 mm), scale: 1:1, hidden_lines: true)
        view top(at: relative_to(view: front))
        view custom_iso(
            direction: (1, -1, 1),
            up: (0, 0, 1),
            origin: (0 mm, 0 mm, 0 mm),
            at: (180 mm, 20 mm),
            scale: 1:2
        )
        dimension linear(
            from: (0 mm, 0 mm, 0 mm),
            to: (width, 0 mm, 0 mm),
            in: front,
            offset: 10 mm
        )
        dimension diameter(of: root.mounting_hole, in: front)
        note "Deburr edges"(at: (10 mm, 10 mm), in: front)
    }
}
```

Drawing parameters configure both the root component and annotations. The root is `root`; part marks are `root.mark`, assembly marks use occurrence paths such as `root.left.hole`. Sheets support A0–A4, Letter, and Legal in portrait or landscape. Projection is `first_angle` or `third_angle`.

Standard views are `front`, `back`, `left`, `right`, `top`, `bottom`, and `iso`. Custom views require `direction`, `up`, `origin`, `at`, and `scale`, with optional `hidden_lines` and `crop`. `direction` points from the model toward the viewer; `up` is orthogonalized and must not be parallel. Views are orthographic. `at` is a sheet position in millimeters or `relative_to(view: view_name)` for projection-aware standard placement. Scale is `1:1`, `1:2`, `2:1`, etc.

`section` accepts `of`, `plane_point`, `plane_normal`, `at`, and `scale`. `detail` accepts `of`, `center`, `radius`, `at`, and `scale`; these are drawing declarations, not `view` calls. View references cannot cycle.

Dimensions are `linear` (`from`, `to`, `in`, optional `offset`), `angle` (`vertex`, `from`, `to`, `in`), `diameter` (`of`, `in`), and `radius` (`of`, `in`). Feature references must exist and have the required axis/diameter/radius. Notes contain a string and named `at`/`in` arguments. Tolerances accept `of`, `type`, `value`, `datums`, `in`, and optional `material_condition`; referenced features must exist. PDF, SVG, and DXF are exporter outputs, not separate geometry definitions.

## 14. Evaluation, diagnostics, and limits

Evaluation resolves imports, parses, type-checks, evaluates immutable declarations and the selected component graph, generates B-reps, validates them, tessellates previews, and projects drawings. Diagnostics include source line/column, stable code, message, and snippet where possible. Syntax success does not imply solid or manufacturing validity.

Implementations limit source size, nesting, declarations, list/pattern sizes, dependency depth, evaluation time/memory, tessellation, drawing annotations, and output size. Excess returns a controlled error.

## 15. Versioning and AI boundary

The current header is `craftscript 0.3`. Unsupported versions are rejected. Earlier 0.1/0.2 sketches are superseded; there is no compatibility promise because no implementation exists.

AI integrations propose source only. Generated source follows the same parser, validator, resource limits, and human-review path as handwritten source. It must not directly modify files or trigger unreviewed manufacturing output.