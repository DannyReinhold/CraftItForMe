# Example libraries

Each logical library is declared in one document so imports resolve all of its exported components:

- [`fasteners.craft`](fasteners.craft) declares `craftitfor.me/fasteners` version `1.0.0` and exports `m12_hex_bolt` and `m12_hex_nut`.
- [`structural.craft`](structural.craft) declares `craftitfor.me/structural` version `1.0.0` and exports `angle_bracket` and `bearing_housing`.
- [`power_transmission.craft`](power_transmission.craft) declares `craftitfor.me/power_transmission` version `1.0.0` and exports `spur_gear`.
- [`../mounting_bracket.craft`](../mounting_bracket.craft) declares `mechanical/brackets` version `1.0.0` and exports `mounting_bracket`.

These are source examples, not a package registry or a production dependency resolver.