# Technology stack

> **Status: current desktop implementation plus explicitly proposed future adapters.** Versions should be pinned and compatibility-tested before upgrades, especially for native CAD and rendering dependencies.

## Current selection

| Area | Current technology | Purpose |
| --- | --- | --- |
| Desktop UI | Python 3.11, Tkinter / ttk | Single-process local workbench with code editor and document controls |
| 3D preview | VTK 9.6, NumPy, Pillow | GPU-backed offscreen mesh rendering displayed in the Tk UI |
| Application services | Python | Workspace, validation, preview, caching, and export services shared by desktop and MCP |
| MCP | Official MCP Python SDK (`mcp`) | Optional stdio adapter over the same application services |
| CAD kernel | CadQuery 2.8 with OCP/OpenCascade | Parametric geometry, B-rep operations, tessellation, and STEP/STL export |
| Language core | Local Python parser/evaluator in `scripts/` | CraftScript 0.3 parsing and semantic evaluation |
| Persistence | Local files and JSON session state | Source documents, drafts, paths, and selected workspace state |
| Testing | pytest | Service, geometry, camera, MCP, and regression tests |
| Packaging | Local Python environment (`.venv-check` during development) | Reproducible local execution without a server or browser frontend |

## Why this combination

The CAD kernel is Python-centric, so the application services and desktop UI run in one Python process. This avoids a second backend runtime, an HTTP transport, and a separate frontend build. VTK supplies hardware-accelerated rendering for large meshes while Tkinter supplies the local desktop interface.

The optional MCP server uses the official Python SDK and delegates to the same `WorkspaceService` and `CraftService` objects used by the desktop UI. It does not parse CAD, write files, or generate geometry independently.

## Component boundaries

### Desktop

- `app/desktop.py`: Tkinter document list, source editor, diagnostics, and actions
- `app/viewer3d.py`: VTK mesh creation, camera controls, and image rendering
- `start.ps1`: starts only `python -m app.desktop`

### Services and adapters

- `app/services.py`: shared workspace and modeling operations
- `app/mcp_server.py`: optional MCP stdio adapter
- `scripts/craftscript.py`: parser and evaluator
- `scripts/cadquery_backend.py`: geometry backend and operation cache

### CAD and drawings

- CadQuery/OpenCascade for geometry and STEP/STL
- VTK for interactive mesh preview
- Future drawing exporters should be separate adapters; PDF, SVG, and DXF are not implemented yet

## Persistence and infrastructure

The application uses local `.craft` documents and a JSON workspace manifest. Generated meshes and exports are derived artifacts. No RabbitMQ, MinIO, Kubernetes, relational database, HTTP API, or remote worker is required for the current application.

## Proposed future additions

These are roadmap options, not current dependencies:

- SQLite for history, jobs, and revision metadata if file-based state becomes insufficient
- Additional CAD/drawing adapters for import and production drawing workflows
- Plugin isolation and versioned extension APIs
- Optional collaboration services only after the local core is stable

## Validation

Run the complete checks with the configured Python environment:

```powershell
.\.venv-check\Scripts\python.exe scripts/validate_all.py
```

Run service and viewer tests with:

```powershell
.\.venv-check\Scripts\python.exe -m pytest tests/test_app.py tests/test_viewer3d.py -q
```

See [`architecture.md`](architecture.md), [`plan.md`](plan.md), and [`use-cases.md`](use-cases.md).