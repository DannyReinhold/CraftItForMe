# Project status and roadmap

CraftItForMe is an early-stage, open-source project. This document describes intentions, not completed features.

## Current status

- Project naming and repository setup: complete
- Initial DSL proposal: draft
- Reference parser, validator, renderer, backend, and exports: not implemented
- Stable API or file-format compatibility guarantees: none

## Proposed milestones

These milestones are planning targets, not commitments or release promises.

1. **Language foundation:** agree on the DSL grammar, define versioning, and add parser tests.
2. **Reference pipeline:** validate a DSL, evaluate a simple parametric model, and produce a preview.
3. **Interchange:** support STEP export and a web-friendly mesh format through well-defined adapters.
4. **AI integration:** connect natural-language input to constrained DSL generation with human review.
5. **Collaboration:** add accounts, project storage, sharing, and version history only after the core pipeline is reliable.

## Non-goals for the initial release

- Direct compatibility with CortexCAD or another proprietary CAD product
- Automatic generation of manufacturing-ready parts without engineering review
- A promise that every syntactically valid model produces valid solid geometry

## Governance and releases

The initial maintainer is Danny Reinhold. Contributions are accepted through pull requests under the MIT License. The project does not yet use tagged releases or a formal release process.
