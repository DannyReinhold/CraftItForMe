# CraftItForMe

**Describe the part. Craft it for me.**

CraftItForMe is an open-source project for AI-assisted, parametric CAD. The current application is a single-process modular desktop monolith with a code editor, document workspace, and interactive 3D preview. The optional MCP adapter calls the same application services.

> **Project status:** early reference implementation. CraftScript 0.3 is a draft language proposal, not a stable standard. It is not a production CAD application or a complete drawing/manufacturing system.

## Current capabilities

- Create, open, save, and delete CraftScript documents with persistent drafts and dirty indicators
- Undo/redo source edits and application commands; restore saved revisions
- Recover interrupted workspace writes and retry imports after fixing missing or invalid libraries
- Restore document paths, selected component, window geometry, and workspace state on reopen
- Load existing `.craft` files and bundled examples with their libraries
- Validate source and display structured diagnostics
- Generate interactive or fine 3D mesh previews with rotation, zoom, pan, and reset
- Export parts as STEP or STL with JSON revision/source/file metadata sidecars
- Use typed parameter overrides through the same services as desktop and MCP
- Use the same workspace, history, preview, and export services through MCP

## Repository layout

- `app/` ? desktop UI, VTK viewer, shared services, and MCP adapter
- `scripts/` ? CraftScript parser/evaluator, CAD backend, and validation tools
- `examples/` ? basic, library, realistic, assembly, and drawing examples
- `docs/` ? architecture, technology stack, use cases, DSL proposal, support matrix, and roadmap
- `tests/` ? service, geometry, UI-model, MCP, end-to-end, and native viewer suites
- `workspace/` ? local session state and generated exports
- `src/` ? reserved for future application modules

## Run the application

The application is a **single-process desktop program**. It does not start an HTTP server, browser frontend, or Vite process.

```powershell
# Install the pinned reference environment (once)
.\.venv-check\Scripts\python.exe -m pip install -r requirements-dev.txt

# Start the desktop application
.\start.ps1
```

The desktop sidebar includes **Open `.craft` file...** and **Load bundled examples**. Select a document, choose **Validate**, then **Update preview**. Use **Save** to commit a `.craft` file and revision, **Discard** to restore saved source, and **Undo/Redo** for persistent command history. Dirty documents are marked with `*`; leaving one prompts Save, continue without saving, or Cancel without losing the draft.

The 3D preview supports **left-drag orbit**, **right/middle-drag pan**, **mouse-wheel zoom**, **Shift+left-drag pan**, arrow-key orbit, **+/? zoom**, **F** to fit, and **R** to reset. The preview toolbar provides **Front**, **Top**, **Right**, **ISO**, **Fit**, and **Reset** buttons; Escape closes the preview window. Preview generation validates automatically and runs in a background thread. Interactive previews use coarser tessellation and a 250,000-triangle limit; fine quality is available for detailed inspection.

## MCP

The optional MCP adapter is configured in `.vscode/mcp.json`. Adjust the Python executable path for your environment. Set `CRAFTITFORME_WORKSPACE` to choose an isolated workspace. MCP tools call the same workspace and modeling services as the desktop UI.

## Tests and validation

The suite is organized into `tests/service`, `tests/geometry`, `tests/ui_model`, `tests/mcp`, and `tests/end_to_end`. Markers are defined in `pytest.ini`; native VTK rendering is marked `viewer`.

```powershell
# Complete headless validation: 42 tests plus links, examples, assemblies, and semantics
.\.venv-check\Scripts\python.exe scripts/validate_all.py

# Full local suite, including native VTK when a desktop/display is available
.\.venv-check\Scripts\python.exe -m pytest -q

# Individual suites
.\.venv-check\Scripts\python.exe -m pytest tests/service -q
.\.venv-check\Scripts\python.exe -m pytest tests/geometry -q
.\.venv-check\Scripts\python.exe -m pytest tests/ui_model -q -m "not viewer"
.\.venv-check\Scripts\python.exe -m pytest tests/mcp -q
.\.venv-check\Scripts\python.exe -m pytest tests/end_to_end -q

# Native Tk/VTK integration on a desktop session
.\.venv-check\Scripts\python.exe -m pytest tests/ui_model/test_viewer_native.py -q -m viewer

# Standalone MCP smoke test in a temporary workspace
.\.venv-check\Scripts\python.exe tests/check_mcp.py
```

To include the viewer test through the complete validation command, set `CRAFTITFORME_RUN_VIEWER=1`. Validation uses a temporary workspace and does not modify the normal workspace.

`requirements-dev.txt` pins the tested Python 3.11 reference environment. GitHub Actions is configured for Ubuntu and Windows with the same headless validation command. Native VTK requires a desktop session and is separately runnable on Windows. CAD evaluation and exports do not certify manufacturing suitability or cross-platform byte-for-byte reproducibility.

## Documentation

- [Application architecture](docs/architecture.md)
- [Technology stack](docs/technology-stack.md)
- [Use cases](docs/use-cases.md)
- [CraftScript proposal](docs/dsl-proposal.md)
- [CraftScript support matrix](docs/craftscript-support.md)
- [Professional CAD roadmap](docs/plan.md)

## Get involved

Start by reviewing the roadmap and use cases, then open an issue or pull request. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

CraftItForMe is available under the [MIT License](LICENSE). The DSL proposal, documentation, and reference code are also covered by this license.
