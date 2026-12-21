# Examples

All examples use **CraftScript 0.3**. They are checked by `scripts/validate_examples.py` with the reference parser/evaluator and CadQuery backend. Passing means the current reference construction parses, evaluates, and produces the expected valid solids/references; it does not certify manufacturing suitability or standards compliance.

## Basic reusable models

- [`mounting_bracket.craft`](mounting_bracket.craft) — parameterized part with a through-hole and drawing feature mark.
- [`bracket_pair.craft`](bracket_pair.craft) — two transformed occurrences in a reusable assembly.
- [`bracket_array.craft`](bracket_array.craft) — parameterized list comprehension with deterministic occurrence names.
- [`drawings/bracket_sheet.craft`](drawings/bracket_sheet.craft) — linked standard and custom views, dimensions, and notes.

## Reusable libraries

- [`libraries/fasteners.craft`](libraries/fasteners.craft) — M12 hex bolt and nut with modeled helical threads.
- [`libraries/structural.craft`](libraries/structural.craft) — angle bracket and bearing housing.
- [`libraries/power_transmission.craft`](libraries/power_transmission.craft) — involute spur gear with hub, bore, and keyway.
- [`libraries/README.md`](libraries/README.md) — library organization notes.

## Realistic use cases

- [`realistic/angle_bracket.craft`](realistic/angle_bracket.craft) — structural bracket library use.
- [`realistic/bearing_housing.craft`](realistic/bearing_housing.craft) — bearing housing library use.
- [`realistic/m12_hex_bolt.craft`](realistic/m12_hex_bolt.craft) — fastener library bolt use.
- [`realistic/m12_hex_nut.craft`](realistic/m12_hex_nut.craft) — fastener library nut use.
- [`realistic/spur_gear.craft`](realistic/spur_gear.craft) — power-transmission library gear use.
- [`realistic/bolt_nut_assembly.craft`](realistic/bolt_nut_assembly.craft) — reusable bolt/nut connection.
- [`realistic/gearbox_assembly.craft`](realistic/gearbox_assembly.craft) — parameterized gear pair with integer tooth counts and explicit center distance.
- [`realistic/drawings/m12_bolt_sheet.craft`](realistic/drawings/m12_bolt_sheet.craft) — bolt drawing with a thread detail.

See the [DSL proposal](../docs/dsl-proposal.md) for coordinate systems, built-in signatures, thread runout, gear approximation, and engineering caveats. Thread and gear geometry must be reviewed by a qualified engineer before manufacturing use.