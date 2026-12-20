# Proposed architecture

> This is an architectural proposal, not a description of code currently in the repository.

## Pipeline

```text
Natural-language request (optional)
        |
        v
Constrained CraftScript generator
        |
        v
CraftScript source (untrusted input)
        |
        v
Lexer and parser
        |
        v
Typed abstract syntax tree and static validation
        |
        v
Immutable evaluation / semantic geometry IR
        |
        v
CAD kernel adapter
        |
        +--> B-rep validation
        +--> Tessellation for browser preview
        +--> STEP, mesh, or other exporters
```

Each phase should have a stable data contract. Replacing a CAD kernel or preview library should not require changing the DSL parser.

## Components

### Parser and validator

Produces source-located diagnostics and rejects unknown versions, invalid scopes, duplicate names, incorrect argument types, and dimensional errors before geometry evaluation.

### Semantic geometry IR

A kernel-neutral representation of primitives, transforms, Boolean operations, units, and output shape references. It should retain source provenance for editor highlighting and diagnostics.

### Kernel adapter

Converts the IR into OpenCascade, CADQuery, build123d, or another backend through a narrow interface. Kernel-specific behavior must not leak into valid CraftScript source.

### Preview and export

Tessellation is a preview concern. STEP and mesh exports are separate operations with explicit options and error reporting. A successful preview does not imply a valid export.

### AI boundary

AI output is data, not executable code. The application validates it like any other uploaded source file, applies resource limits, and requests human review before export.

## Future storage model

When persistence is added, a project should store source, language version, validation results, and export metadata separately. Generated geometry should be reproducible from source plus explicit tool versions and options rather than treated as the primary source of truth.
