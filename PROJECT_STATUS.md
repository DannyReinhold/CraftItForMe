# Project status and roadmap

CraftItForMe is an early-stage, open-source project. This document distinguishes the working desktop reference implementation from planned professional CAD capabilities.

## Current status

- Project naming and repository setup: complete
- Single-process Tkinter/VTK desktop monolith: implemented
- Shared workspace and modeling services for desktop and MCP: implemented
- CraftScript 0.3 proposal: draft, covering reusable components, assemblies, libraries, parametrization, drawings, profiles, finishing, gears, and helical threads
- Reference parser/evaluator and CadQuery backend for examples: present; current examples pass `scripts/validate_examples.py`
- File opening, bundled-example loading, automatic validation, background preview, adaptive tessellation, and caching: implemented
- STEP and STL export for parts: implemented
- Production drawing generation/GD&T, materials, collaboration, full feature history, plugin APIs, and production exporters: not implemented
- Stable application-command, MCP, API, language, or file-format compatibility guarantees: none

## A1 — Architecture and documentation

- [x] Update architecture and technology documents for the active Tk/VTK desktop monolith
- [x] Document shared desktop/MCP service contracts
- [x] Record the supported CraftScript subset and explicit limitations
- [x] Remove obsolete frontend/API startup instructions from the active documentation

See [architecture](docs/architecture.md), [technology stack](docs/technology-stack.md), and [support matrix](docs/craftscript-support.md).

## Proposed milestones

1. **A1 — Architecture and documentation:** complete
2. **A2 — Reliability and error handling:** structured diagnostics, controlled failures, and malformed-input recovery
3. **A3 — Editing, history, and persistence:** undo/redo, dirty state, and revision metadata
4. **A4 — Preview and large-model behavior:** cancellation, progress, level of detail, and memory tests
5. **A5 — Testing and release hygiene:** repeatable suites, CI dependency notes, and documentation updates
6. **B — Design intent:** sketches, constraints, feature history, and configurations
7. **C — Assemblies and drawings:** mates, BOM, production views, dimensions, and GD&T
8. **D — Manufacturing and interoperability:** materials, engineering properties, DFM, and robust exchange
9. **E — Extensibility and AI:** plugins and safely reviewed AI-generated source

The detailed resumable plan is in [plan.md](docs/plan.md).

## Non-goals for the initial release

- Direct compatibility with CortexCAD or another proprietary CAD product
- Automatic generation of manufacturing-ready parts without engineering review
- A promise that every syntactically valid model produces valid solid geometry
- Treating the reference example checker as a production CAD kernel or standards validator

## Governance and releases

The initial maintainer is Danny Reinhold. Contributions are accepted through pull requests under the MIT License. The project does not yet use tagged releases or a formal release process.