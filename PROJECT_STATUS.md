# Project status and roadmap

CraftItForMe is an early-stage, open-source project. This document distinguishes the working desktop reference implementation from planned professional CAD capabilities.

## Current status

- Project naming and repository setup: complete
- Single-process Tkinter/VTK desktop monolith: implemented
- Shared workspace and modeling services for desktop and MCP: implemented
- CraftScript 0.3 proposal: draft, covering reusable components, assemblies, libraries, parametrization, drawings, profiles, finishing, gears, and helical threads
- Reference parser/evaluator and CadQuery backend for examples: present; current examples pass `scripts/validate_examples.py`
- File opening, atomic import recovery, bundled-example loading, automatic validation, background preview, adaptive tessellation, and caching: implemented
- Persistent drafts, dirty indicators, save/discard prompts, undo/redo, saved revisions, document paths, and workspace-state restoration: implemented
- STEP and STL export for parts with JSON revision/source/file metadata sidecars: implemented
- Typed parameter overrides for preview and export, with controlled invalid-parameter diagnostics: implemented
- Consolidated service, geometry, UI-model, MCP, and end-to-end test suites: implemented
- Parameter-variation and unsupported-feature regression tests: implemented
- Pinned Python 3.11 reference dependencies and Ubuntu/Windows CI configuration: implemented; remote CI not yet run
- Production drawing generation/GD&T, materials, collaboration, full feature history, plugin APIs, and production exporters: not implemented
- Stable application-command, MCP, API, language, or file-format compatibility guarantees: none

## A1 ? Architecture and documentation

- [x] Update architecture and technology documents for the active Tk/VTK desktop monolith
- [x] Document shared desktop/MCP service contracts
- [x] Record the supported CraftScript subset and explicit limitations
- [x] Remove obsolete frontend/API startup instructions from the active documentation

See [architecture](docs/architecture.md), [technology stack](docs/technology-stack.md), and [support matrix](docs/craftscript-support.md).

## A2/A3 verification

A2 and A3 are implemented for the current local single-user desktop/MCP workflow. Tests cover malformed imports, missing/invalid libraries, retry after correction, interrupted writes, state recovery, save/reopen, undo/redo, dirty-state discard, selected workspace state, revisions, and export metadata.

## A5 verification

A5 is implemented locally. `scripts/validate_all.py` runs 42 headless tests plus all repository checks. The full suite contains 43 tests, including the native VTK test. CI is configured for Python 3.11 on Ubuntu and Windows with pinned dependencies. Remote CI results are not claimed until the workflow runs.

## Proposed milestones

1. **A1 ? Architecture and documentation:** complete
2. **A2 ? Reliability and error handling:** complete locally
3. **A3 ? Editing, history, and persistence:** complete locally
4. **A4 ? Preview and large-model behavior:** cancellation, progress, level of detail, and memory tests
5. **A5 ? Testing and release hygiene:** complete locally; remote CI verification pending
6. **B ? Design intent:** sketches, constraints, feature history, and configurations
7. **C ? Assemblies and drawings:** mates, BOM, production views, dimensions, and GD&T
8. **D ? Manufacturing and interoperability:** materials, engineering properties, DFM, and robust exchange
9. **E ? Extensibility and AI:** plugins and safely reviewed AI-generated source

The detailed resumable plan is in [plan.md](docs/plan.md).

## Non-goals for the initial release

- Direct compatibility with CortexCAD or another proprietary CAD product
- Automatic generation of manufacturing-ready parts without engineering review
- A promise that every syntactically valid model produces valid solid geometry
- Treating the reference example checker as a production CAD kernel or standards validator

## Governance and releases

The initial maintainer is Danny Reinhold. Contributions are accepted through pull requests under the MIT License. The project does not yet use tagged releases or a formal release process.
