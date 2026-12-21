# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project will eventually follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Improved 3D preview controls with stable incremental orbit/pan, zoom, fit/reset, view presets, toolbar commands, and coalesced redraws

- A5: consolidated service, geometry, UI-model, MCP, and end-to-end test suites with typed parameter and unsupported-feature coverage
- Pinned reference dependencies and Ubuntu/Windows CI configuration
- `validate_all.py` now runs the complete headless pytest suite and repository checks in a temporary workspace
- Typed preview/export parameter overrides and isolated MCP workspace handling

### Changed

- A2/A3: atomic workspace recovery, retryable library imports, persistent drafts and dirty state, undo/redo, saved revisions, restored workspace selections, and export metadata sidecars
- Shared desktop/MCP operations for import, save/discard, history, revisions, component selection, and workspace state

### Earlier reference implementation

- A1 architecture and documentation update for the desktop monolith, shared service contracts, and CraftScript support matrix
- Reference CraftScript 0.3 parser/evaluator and CadQuery backend for examples
- Full example validation for parsing, semantic evaluation, single-solid B-reps, dimensions, assemblies, and drawing references
- Initial open-source project documentation and governance files
- Component, assembly, library, and drawing examples plus a draft 0.3 grammar
- Proposed application architecture with shared UI/MCP application commands and a use-case specification
