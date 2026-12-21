# Application architecture

> **Current implementation:** a single-process modular desktop monolith. The active UI is Tkinter with a VTK-backed 3D preview. There is no HTTP server, React/Vite frontend, RabbitMQ, Kubernetes, or independently deployed CAD worker.

## 1. Process and module boundaries

```text
+-----------------------------+       +-----------------------------+
| Desktop UI (Tkinter)        |       | Optional MCP adapter        |
| app/desktop.py              |       | app/mcp_server.py           |
+--------------+--------------+       +--------------+--------------+
               | direct service calls               | direct service calls
               v                                    v
+-----------------------------+       +-----------------------------+
| WorkspaceService            |       | WorkspaceService            |
| documents, drafts, imports  |       | documents, drafts, imports  |
+--------------+--------------+       +--------------+--------------+
               |                                    |
               +----------------+-------------------+
                                v
+---------------------------------------------------------------+
| CraftService                                                  |
| parsing, validation, component evaluation, mesh generation    |
| adaptive tessellation, preview cache, STEP/STL export         |
+---------------------------------------------------------------+
                                |
                                v
+-----------------------------+       +-----------------------------+
| CraftScript core            |       | CadQuery/OpenCascade        |
| scripts/craftscript.py      |       | scripts/cadquery_backend.py |
+-----------------------------+       +-----------------------------+
                                |
                                v
+---------------------------------------------------------------+
| VTK preview (app/viewer3d.py) and workspace files             |
+---------------------------------------------------------------+
```

The desktop UI and MCP adapter are thin interfaces over the same services. They do not implement separate parsers, geometry engines, or workspace rules. UI-only camera gestures remain local viewer state; saved workspace changes and model operations use the shared services.

## 2. Active modules

| Module | Responsibility |
| --- | --- |
| `app/desktop.py` | Desktop document list, editor, diagnostics, actions, and preview window |
| `app/viewer3d.py` | VTK mesh construction, camera controls, and offscreen rendering |
| `app/services.py` | Workspace persistence, imports, validation, preview generation, caching, and export |
| `app/mcp_server.py` | MCP tools that delegate to the same services |
| `scripts/craftscript.py` | CraftScript lexer, parser, AST, and evaluator |
| `scripts/cadquery_backend.py` | CadQuery geometry operations and geometry-call caching |
| `workspace/session.json` | Local document/source/session state |
| `workspace/exports/` | Generated STEP and STL artifacts |

## 3. Shared service contracts

### Workspace operations

`WorkspaceService` provides:

- `list_documents()`
- `create_document(document_id, name=None)`
- `get_document(document_id)`
- `get_source(document_id)`
- `set_source(document_id, source, save=False)`
- `select(document_id)`
- `delete_document(document_id)`
- `import_file(file_path)`
- `load_examples()`

Document IDs are restricted to letters, numbers, `_`, and `-`. Imports parse the selected file before registering it. Declared libraries are resolved from exact library names and versions in `examples/`.

### Modeling operations

`CraftService` provides:

- `validate(document_id, source=None)`
- `preview(document_id, component, source=None, parameters=None, quality="interactive")`
- `export(document_id, component, format, parameters=None)`

Validation returns `valid`, `diagnostics`, and component metadata. Preview returns mesh vertices, triangle indices, bounds, solid count, and quality. Export currently supports STEP and STL for `Part` outputs; assembly export, drawing export, cancellation, and history are not yet implemented.

### Error contract

`ServiceError` contains a stable `code`, a human-readable `message`, and optional structured `diagnostics`. The desktop displays these errors. MCP wraps them in an `ok: false` response with the same code, message, and diagnostics. Unexpected exceptions are reported as `internal_error` by MCP rather than being hidden.

## 3A. Reliability and diagnostics

`app/diagnostics.py` defines the shared `Diagnostic` and `DiagnosticError` models. Every diagnostic includes a stable `code`, `message`, `line`, `column`, `severity`, `category`, and optional `details`.

Current categories include:

- `parse`: CraftScript lexer/parser failures
- `evaluation`: component evaluation, parameter, dependency, and type failures
- `tessellation`: mesh generation and interactive size-limit failures
- `export`: unsupported formats and export-specific failures
- `io`: file reading, workspace writes, and export file operations
- `library`: missing or unresolved library dependencies
- `application`: general workspace and application errors

`ServiceError` preserves these diagnostics for the desktop and MCP. Invalid imports are validated before workspace mutation. Export uses a temporary file with the correct extension and removes it on failure, so a failed export does not leave a partial final artifact.

## 4. Workspace and preview state

Source documents are the primary model artifacts. Generated meshes and exports are derived artifacts. The current workspace stores source, optional draft text, source paths, and the selected document in `workspace/session.json`.

Preview generation currently:

- validates automatically before generating a preview;
- runs in a background thread;
- uses interactive or fine tessellation;
- caches recent previews;
- limits interactive meshes to 250,000 triangles;
- returns controlled errors for unsupported or excessive geometry.

The preview is not yet a complete current/stale/invalid state machine. That remains a later reliability task.

## 5. Language and geometry core

The core currently supports the documented CraftScript 0.3 example subset:

- immutable constants, typed parameters, functions, and expressions;
- reusable `Part` and `Assembly` components;
- component instances with translations and rotations;
- primitives, profiles, extrusion/revolution, transformations, and Boolean operations;
- fillets, chamfers, holes, polygons, and cones;
- modeled ISO metric helical threads with explicitly limited tolerance handling;
- spur involute gears with documented faceting approximations;
- occurrence lists, list comprehensions, and basic pattern support;
- drawing declarations and feature-mark references for future drawing work.

The complete language proposal is in [`dsl-proposal.md`](dsl-proposal.md). Unsupported constructs must be rejected explicitly rather than approximated silently.

## 6. MCP adapter

`mcp_server.py` exposes these tools:

- `list_documents`
- `create_document`
- `get_document`
- `set_source`
- `delete_document`
- `select_document`
- `validate_source`
- `preview_component`
- `export_component`

MCP clients receive mesh data and diagnostics but are responsible for their own rendering. MCP does not start a second CAD implementation or a network service; it runs as an optional stdio adapter in the same Python environment.

## 7. AI boundary

AI output is proposed source, not executable code. It must follow the same parser, validator, resource limits, and human-review path as handwritten source. AI integration is not implemented yet.

## 8. Current implementation sequence

The resumable roadmap is in [`plan.md`](plan.md). Phase A1 (architecture and documentation) is complete. The next work should address reliability, editing history, and large-model behavior before adding major new modeling features.
