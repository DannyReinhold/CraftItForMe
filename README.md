# CraftItForMe

**Describe the part. Craft it for me.**

CraftItForMe is an open-source project for AI-assisted, parametric CAD. The current application is a single-process modular desktop monolith with a code editor, document workspace, and interactive 3D preview. The optional MCP adapter calls the same application services.

> **Project status:** early reference implementation. CraftScript 0.3 is a draft language proposal, not a stable standard. The repository includes a working parser/evaluator, CadQuery geometry backend, desktop UI, and example tests. It is not yet a production CAD application or a complete drawing/manufacturing system.

## Current capabilities

- Create, open, save, and delete CraftScript documents
- Load existing `.craft` files and all bundled examples with their libraries
- Validate source and display structured diagnostics
- Generate interactive or fine 3D mesh previews with rotation, zoom, pan, and reset
- Generate previews automatically after validation in a background thread
- Export parts as STEP or STL
- Use the same services through the optional MCP adapter

## Repository layout

- `app/` — desktop UI, VTK viewer, shared services, and MCP adapter
- `scripts/` — CraftScript parser/evaluator, CAD backend, and validation tools
- `examples/` — basic, library, realistic, assembly, and drawing examples
- `docs/` — architecture, technology stack, use cases, DSL proposal, support matrix, and roadmap
- `tests/` — service, geometry, viewer, and regression tests
- `workspace/` — local session state and generated exports
- `src/` — reserved for future application modules

## Run the application

The application is a **single-process desktop program**. It does not start an HTTP server, a browser frontend, or a Vite process.

```powershell
# Install dependencies (once)
.\.venv-check\Scripts\python.exe -m pip install -r requirements.txt

# Start the desktop application
.\start.ps1
```

The desktop sidebar includes **Open `.craft` file...** and **Load bundled examples**. Select a document, choose **Validate**, then **Update preview**.

The 3D preview supports left-drag rotation, mouse-wheel zoom, right/middle-drag panning, and **Reset view** (or `R`). Preview generation validates automatically and runs in a background thread. Interactive previews use coarser tessellation and a 250,000-triangle limit; fine quality is available for detailed inspection. Complex OpenCascade Boolean evaluation can still take time.

## MCP

The optional MCP adapter is configured in `.vscode/mcp.json`. Adjust the Python executable path for your environment. MCP tools call the same workspace and modeling services as the desktop UI.

## Tests and validation

```powershell
.\.venv-check\Scripts\python.exe -m pytest tests/test_app.py tests/test_viewer3d.py -q
.\.venv-check\Scripts\python.exe tests/check_mcp.py
.\.venv-check\Scripts\python.exe scripts/validate_all.py
```

The example checker verifies parsing, semantic evaluation, single-solid B-reps, selected dimensions, assemblies, and drawing references. It does not certify manufacturing suitability, standards compliance, or production readiness.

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