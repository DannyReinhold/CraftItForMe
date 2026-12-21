# CraftScript 0.3 support matrix

> This document describes the reference implementation used by the current desktop application and example tests. It is not a production language-compatibility guarantee.

## Supported in the current reference implementation

| Area | Supported behavior |
| --- | --- |
| Documents | `craftscript 0.3`, libraries, exact-version imports, constants, components, and drawing declarations |
| Values | Integers, scalars, lengths, angles, Booleans, strings, vectors, lists, shapes, rotations, component uses, occurrences, assemblies, profiles, features, and views |
| Expressions | Arithmetic, comparisons, Boolean operators, conditionals, references, vectors, lists, and named calls |
| Parametric modeling | Typed component parameters, defaults, overrides, immutable `let` declarations, and dependency checks |
| Components | Reusable `Part` and `Assembly` definitions and placed occurrences with translation and rotation |
| Primitives | Box, cylinder, sphere, polygon, cone, and cylindrical hole tools |
| Profiles | Closed planar polylines in `xy`, `xz`, and `yz` planes |
| Solid operations | Extrusion, revolution, union, subtraction, intersection, translation, and rotation |
| Finishing | Fillet and chamfer operations with kernel failure diagnostics |
| Threads | Modeled ISO metric helical threads; only the documented `6g`/`6H` example tolerances are accepted by the reference backend |
| Gears | Spur involute gears with documented faceting approximations; helical gears are rejected as unimplemented |
| Patterns | List comprehensions and basic pattern support for the current examples |
| Drawings | Drawing declarations, sheets, views, dimensions, notes, tolerances, and feature-mark references for future drawing work |

## Explicit limitations

- The evaluator supports the current example subset, not the entire proposal or arbitrary CAD modeling.
- Thread tolerance classes are metadata, not applied ISO tolerance-grade tables.
- Only ISO metric thread standards are implemented by the reference backend.
- Spur gears are implemented; helical gears are not.
- Involute flanks are approximated with line segments.
- Assembly support currently covers occurrence placement and transform composition, not mates, joints, or a complete BOM.
- Drawing declarations do not yet produce production PDF/SVG/DXF drawings or complete GD&T.
- Materials, manufacturing checks, collaboration, revision management, and plugin APIs are not implemented.
- The preview has interactive and fine tessellation modes and a 250,000-triangle interactive limit; extremely complex Boolean evaluation can still be slow.

For complete language rules, see [`dsl-proposal.md`](dsl-proposal.md). For implementation boundaries, see [`architecture.md`](architecture.md).