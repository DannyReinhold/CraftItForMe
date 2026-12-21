# Professional CAD roadmap

> **Purpose:** a resumable plan for turning CraftItForMe into a dependable, professional CAD system. This is a roadmap, not a claim that the features exist. The immediate goal is to stabilize the current application before adding major modeling capabilities.

## 1. Current baseline

### Working now

- A single-process Tkinter desktop application, with no HTTP server or Vite frontend.
- A shared `WorkspaceService` and `CraftService` used by the desktop UI and optional MCP adapter.
- CraftScript 0.3 parsing and semantic evaluation for the current example subset.
- CadQuery/OpenCascade geometry generation and B-rep validation in the example test backend.
- Reusable parts, nested assemblies, versioned example libraries, profiles, primitives, transformations, Boolean operations, finishing operations, spur gears, and modeled helical threads.
- Interactive VTK preview with rotation, zoom, pan, and reset.
- Automatic validation before preview and background preview generation.
- Adaptive preview tessellation, preview caching, and an interactive triangle limit.
- Loading existing `.craft` files and all bundled examples, including their libraries.
- STEP and STL export for parts.
- Tests for services, camera behavior, VTK mesh construction, example geometry, assemblies, and negative parser cases.

### Important current limitations

- The DSL and evaluator support a defined subset, not arbitrary CAD modeling.
- The Tk/VTK preview is a reference viewer, not a complete CAD interaction model.
- Assembly support is occurrence placement, not a complete mating/constraint system.
- Drawing declarations exist, but production drawing generation and GD&T are not implemented.
- Materials, manufacturing checks, collaboration, revision management, and plugin APIs are not implemented.
- Large-model CAD evaluation can still be slow because OpenCascade Boolean operations are expensive.
- Some documentation still describes proposed React/FastAPI technologies; the active application is the desktop monolith.
- The current tests are useful regression checks, but they are not a complete professional CAD test suite.

## 2. Guiding principles

1. **Reliability before breadth.** A small set of dependable features is better than many fragile ones.
2. **Preserve design intent.** Geometry must retain parameters, feature relationships, and reproducible history.
3. **One application core.** The desktop UI and MCP must call the same application services.
4. **Explicit limits.** Unsupported operations must fail clearly rather than silently producing incorrect geometry.
5. **Engineering review.** Valid B-reps and successful exports do not prove manufacturing suitability or standards compliance.
6. **Test every milestone.** Each feature needs positive, negative, persistence, and regression tests.
7. **Keep the monolith modular.** Do not introduce client/server infrastructure unless a later requirement genuinely needs it.

## 3. Priority roadmap

### Phase A — Stabilize the current application

Goal: make the existing desktop application dependable enough to build on.

#### A1. Application architecture and documentation

- [x] Update architecture and technology documents to describe the active Tk/VTK desktop monolith.
- [x] Document the shared service contracts used by desktop and MCP.
- [x] Record known limitations and the supported CraftScript subset.
- [x] Remove or archive obsolete frontend/API documentation and startup instructions.

**Acceptance met:** the active documentation describes the Tk/VTK desktop monolith, shared service contracts, and supported CraftScript subset. See [architecture](architecture.md), [technology stack](technology-stack.md), and [support matrix](craftscript-support.md).

#### A2. Reliability and error handling

- [x] Add structured diagnostics with stable codes and source locations.
- [x] Handle parse, evaluation, kernel, tessellation, export, and file-I/O failures separately.
- [x] Ensure native geometry or rendering failures cannot silently corrupt the workspace.
- [x] Add recovery from invalid imported documents and missing libraries.
- [x] Add malformed-input and native-crash regression tests where practical.

**Acceptance met:** invalid input produces controlled, categorized diagnostics; imports are atomic, exports clean up temporary files, and saved source remains recoverable. See `app/diagnostics.py`, `app/services.py`, and `tests/test_reliability.py`.

#### A3. Editing, history, and persistence

- [x] Implement undo/redo for source edits and application commands.
- [x] Add dirty-state tracking and save prompts.
- [x] Preserve document paths, selected component, and workspace state on reopen.
- [x] Add revision metadata and reproducible export metadata.
- [x] Test save/reopen, undo/redo, and recovery after interrupted jobs.

**Acceptance met:** versioned session state preserves drafts, saved revisions, paths, selections, component/workspace state, and bounded undo/redo history. Atomic writes, backup/temporary recovery, revision sidecars, and interrupted-write tests cover the local workflows. See `app/workspace.py`, `app/desktop.py`, and `tests/test_history.py`.

#### A4. Preview and large-model behavior

- [ ] Profile CAD evaluation separately from rendering for representative models.
- [ ] Keep background generation and cached previews.
- [ ] Add cancellable jobs and progress reporting.
- [ ] Add level-of-detail and progressive loading for large assemblies.
- [ ] Define memory and triangle budgets with clear diagnostics.
- [ ] Add large-model regression benchmarks and memory tests.

**Acceptance:** large examples remain responsive during camera interaction, and generation can be cancelled without leaving stale previews or crashes.

#### A5. Testing and release hygiene

- [x] Consolidate tests into repeatable service, geometry, UI-model, MCP, and end-to-end suites.
- [x] Add parameter-variation and unsupported-feature tests.
- [x] Add CI dependency pinning and platform notes.
- [x] Update README, changelog, and project status.

**Acceptance met locally:** `scripts/validate_all.py` runs 42 headless tests plus all repository checks; the full desktop suite has 43 tests including the native VTK test. CI is configured for Python 3.11 on Ubuntu and Windows with pinned dependencies. Native VTK can be enabled locally with `CRAFTITFORME_RUN_VIEWER=1`. Remote CI has not been run yet. See `pytest.ini`, `tests/`, `requirements-dev.txt`, and `.github/workflows/validate.yml`.

### Phase B — Design intent and parametric modeling

Goal: support real parametric design rather than only fixed geometry recipes.

#### B1. Sketch and constraint model

- [ ] Define sketch profiles, planes, dimensions, and geometric constraints.
- [ ] Add fully/under-constrained sketch diagnostics.
- [ ] Implement constraint solving or a carefully bounded solver integration.
- [ ] Preserve sketch provenance in the semantic model.

**Acceptance:** a user can edit a sketch dimension and obtain the intended profile without manual geometry reconstruction.

#### B2. Feature history and parametric rebuilds

- [ ] Define ordered features, dependencies, and invalidation rules.
- [ ] Implement reliable feature rebuilds and history playback.
- [ ] Add feature suppression, reordering where safe, and dependency diagnostics.
- [ ] Connect undo/redo to feature history rather than only text edits.

**Acceptance:** changing an early feature updates downstream features predictably and reports broken dependencies clearly.

#### B3. Configurations and design variants

- [ ] Add named configurations with parameter overrides.
- [ ] Support part and assembly variants.
- [ ] Persist configurations with documents and exports.
- [ ] Test variant isolation and dependency resolution.

**Acceptance:** multiple configurations of the same component can be generated and exported reproducibly.

### Phase C — Assemblies and engineering documentation

Goal: support realistic assemblies and production drawing workflows.

#### C1. Assembly constraints and BOM

- [ ] Define component occurrences, mates, joints, and transform composition.
- [ ] Add assembly hierarchy and cycle detection.
- [ ] Implement interference detection and clearance checks.
- [ ] Generate a bill of materials with component quantities and revisions.
- [ ] Add motion/clearance checks where required by the target use case.

**Acceptance:** an assembly can be constrained, checked for interference, and exported with an accurate BOM.

#### C2. Drawing generation

- [ ] Implement standard, custom, section, and detail views from a specific model revision.
- [ ] Add dimensions, notes, title blocks, and revision information.
- [ ] Add GD&T symbols, datums, and feature references with standard-specific validation.
- [ ] Export PDF, SVG, and DXF through explicit adapters.
- [ ] Test drawing regeneration after model parameter changes.

**Acceptance:** a linked drawing regenerates correctly and exports without losing annotations or model references.

### Phase D — Manufacturing, interoperability, and collaboration

Goal: make models useful beyond visualization.

#### D1. Materials and manufacturing information

- [ ] Add materials and physical properties.
- [ ] Calculate mass, inertia, and other engineering properties.
- [ ] Add surface finish, tolerance, and manufacturing notes.
- [ ] Add DFM checks and clear warning levels.
- [ ] Define integration points for simulation and CAM without implying built-in certification.

**Acceptance:** a part reports engineering properties and manufacturing warnings from its material and feature data.

#### D2. Interoperability

- [ ] Add robust STEP import/export and metadata preservation.
- [ ] Support additional neutral formats only with documented limitations.
- [ ] Test units, names, assembly structure, and revision metadata.
- [ ] Provide reproducible exports with tool/version metadata.

**Acceptance:** representative models round-trip through supported formats without silent loss of required information.

#### D3. Collaboration and lifecycle management

- [ ] Add version control, revisions, sharing, and permissions where required.
- [ ] Define conflict resolution and offline behavior.
- [ ] Keep collaboration optional until the local core is stable.

**Acceptance:** team members can share a reproducible project revision with clear ownership and history.

### Phase E — Extensibility and AI assistance

Goal: allow specialist workflows and safe AI-generated source.

#### E1. Plugin and scripting APIs

- [ ] Define stable geometry, importer, exporter, and UI extension contracts.
- [ ] Add versioned plugin discovery and isolation.
- [ ] Provide deterministic scripting interfaces for repeatable workflows.

**Acceptance:** a third-party adapter can be added without changing the core parser or renderer.

#### E2. AI-assisted modeling

- [ ] Constrain AI output to the selected CraftScript version and supported built-ins.
- [ ] Treat generated source as untrusted input with resource limits and human review.
- [ ] Never allow AI output to bypass validation, export review, or engineering approval.

**Acceptance:** AI-generated source follows the same validation and review path as handwritten source.

## 4. Two-session implementation plan

The intention is to make tangible progress in two working sessions, not to finish a professional CAD system in two sessions.

### Session 1 — Stabilize and measure the current system

1. [ ] Create a baseline commit or archive of the current working state.
2. [ ] Update `docs/architecture.md` and `docs/technology-stack.md` to match the desktop monolith.
3. [ ] Run the existing tests and record the baseline result.
4. [ ] Profile one small part and the gearbox assembly separately for evaluation, tessellation, and rendering.
5. [ ] Implement structured diagnostics and cancellable background jobs.
6. [ ] Add undo/redo and dirty-state handling for source editing.
7. [ ] Add large-model and malformed-input regression tests.
8. [ ] Update README and `PROJECT_STATUS.md` with verified status.

**Session 1 done when:** the desktop application starts, examples load, validation and preview work, cancellation is safe, and the complete test suite passes.

### Session 2 — Add the first design-intent milestone

1. [ ] Choose one representative parametric part for the milestone.
2. [ ] Define its sketch/profile and feature dependency model.
3. [ ] Implement dimension editing and constraint diagnostics.
4. [ ] Connect feature history to undo/redo and preview regeneration.
5. [ ] Add persistence and configuration tests for that part.
6. [ ] Update the DSL proposal and use-case documentation.
7. [ ] Run all existing and new tests and document remaining limitations.

**Session 2 done when:** the selected part can be parameterized, edited, rebuilt, saved, and previewed reliably with explicit dependency errors.

## 5. Definition of done for every feature

A feature is not complete until all of the following are true:

- [ ] The behavior is specified in the relevant documentation.
- [ ] The desktop UI and MCP use the same application service.
- [ ] Positive and negative tests exist.
- [ ] Persistence and undo/redo behavior are defined and tested.
- [ ] Errors are controlled and understandable.
- [ ] Performance and resource limits are documented where relevant.
- [ ] Existing regression tests still pass.
- [ ] Documentation and project status are updated.

## 6. Resume checklist for the next session

- [ ] Read `docs/plan.md` and the current project status.
- [ ] Confirm the current Git state and preserve uncommitted work.
- [ ] Run the existing validation command and record the result.
- [ ] Select the next unchecked task from Phase A or the current session plan.
- [ ] Implement only that task and its tests.
- [ ] Update documentation and this roadmap with completed and remaining items.

## 7. Long-term vision and limits

The long-term goal is a broad, dependable CAD system with reusable parts, assemblies, drawings, engineering information, and interoperability. It is not a promise to model literally anything or to certify every generated part for manufacturing. Professional CAD depends on deterministic geometry, design intent, engineering validation, careful software engineering, and clear unsupported cases.