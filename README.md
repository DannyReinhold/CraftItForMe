# CraftItForMe

**Describe the part. Craft it for me.**

CraftItForMe is an open-source project for AI-assisted, parametric CAD. The long-term goal is to turn a natural-language description into a validated parametric model, preview it in a browser, and export production-neutral CAD and mesh formats.

> **Project status:** early concept and architecture phase. The DSL in this repository is a design proposal, not an implemented or stable language. No end-to-end CAD pipeline is currently included.

## Goals

- Make parametric CAD accessible through natural language and structured source code.
- Keep models human-readable, editable, versionable, and reproducible.
- Separate language validation, geometry generation, preview, and export.
- Prefer open standards and formats such as STEP and glTF/OBJ where practical.
- Provide a permissively licensed reference implementation that others can audit and extend.

## Repository layout

- `docs/dsl-proposal.md` — proposed CraftScript language
- `docs/architecture.md` — proposed processing pipeline
- `examples/` — example CraftScript input (not yet executed)
- `src/` — reserved for future implementation
- `.github/` — issue templates, pull-request template, and CI

## Get involved

This project is looking for early design feedback. Start by reviewing the [DSL proposal](docs/dsl-proposal.md), then open an issue or pull request.

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

CraftItForMe is available under the [MIT License](LICENSE). The DSL proposal and documentation are also covered by this license.
