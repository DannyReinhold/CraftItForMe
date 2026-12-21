# Use cases

> **Status: proposed scope.** These are the user and system use cases CraftItForMe intends to support. They are not a claim that the application or MCP server is implemented.

## 1. Product vision

CraftItForMe provides a small workbench with:

- a **code area** for CraftScript source and diagnostics;
- a **viewing area** for a selected component, assembly, or drawing;
- a **file/workspace area** for documents and reusable libraries;
- a **preview area** for generated meshes or drawing sheets;
- optional **AI assistance** that proposes source for human review.

Every operation available through a UI action must also be available through the **Model Context Protocol (MCP)**. Both interfaces call the same application services; neither interface implements independent business logic.

## 2. Actors

- **User:** edits and saves code, inspects diagnostics, previews models and drawings, changes preview settings, exports results, and manages workspaces.
- **MCP client / AI assistant:** performs the same operations through structured tool calls and receives the same results and diagnostics.
- **System:** validates source, resolves libraries, evaluates components, generates geometry and drawings, and persists application state.

## 3. Workspace and file use cases

### UC-01: Create a workspace

The user creates a local workspace containing CraftScript documents and reusable libraries. The same operation is available through MCP.

### UC-02: Open and list documents

The user opens an existing workspace and lists or selects its documents. MCP can retrieve the same document inventory.

### UC-03: Create and rename documents

The user creates a CraftScript document or drawing document and can rename it without changing its contents. MCP supports both operations.

### UC-04: Read and edit source

The user edits text in the code area. MCP can read the current source and replace it with supplied source. Both operations preserve the current selection where possible.

### UC-05: Save source

The user saves source changes to the selected document. MCP can invoke the same save operation. Saving does not automatically generate geometry.

### UC-06: Delete documents

The user deletes an unused document after confirmation. MCP exposes the same confirmed deletion operation and cannot bypass the workspace safety rules.

### UC-07: Manage reusable libraries

The user adds a local reusable library, selects the documents exported by it, and removes a library when no longer needed. MCP exposes the same library inventory and management operations.

### UC-08: Resolve library dependencies

The system resolves exact library versions, reports missing dependencies, and detects cycles. The user and MCP client can both request dependency information and a lock/resolution result.

## 4. Validation and diagnostics use cases

### UC-09: Validate current source

The user requests validation of the current document without leaving the code area. MCP can request the same validation and receive structured diagnostics.

### UC-10: Navigate diagnostics

The user selects a diagnostic to highlight the relevant source location. MCP returns line/column information and stable diagnostic codes so a client can provide equivalent navigation.

### UC-11: Inspect component and dependency information

The user lists declared components, their parameters, imports, occurrences, and dependency relationships. MCP can retrieve the same semantic information after successful validation.

## 5. Component and model preview use cases

### UC-12: Preview a part or assembly

The user selects a valid component and its parameter configuration, then updates the 3D preview. MCP can select a root component, supply parameter overrides, and request the same preview.

### UC-13: Change preview camera and visibility

The user can orbit, zoom, fit the model, toggle hidden/wireframe display, and isolate or hide occurrences. MCP exposes camera and visibility operations for clients that support them.

### UC-14: Evaluate parameterized occurrences

The user changes component parameters or occurrence transforms in source and regenerates the preview. MCP can evaluate the same component use and receive occurrence information.

### UC-15: Keep the last valid preview

If new source is invalid, the application reports the error and retains the last valid preview with a clear stale/invalid indicator. MCP receives the error and the preview status.

## 6. Drawing use cases

### UC-16: Preview a drawing

The user selects a valid drawing declaration and updates its drawing-sheet preview. MCP can request the same drawing preview for a document and parameter configuration.

### UC-17: Select standard and custom views

The user changes or inspects front, top, right, isometric, and individually defined views. MCP exposes the same view configuration and generated view information.

### UC-18: Inspect sections, details, and annotations

The user can inspect section/detail views and linked dimensions, notes, tolerances, and title-block fields. MCP can retrieve the same drawing model.

### UC-19: Regenerate a linked drawing

After a component or drawing parameter changes, the user explicitly regenerates the drawing. MCP can perform the same regeneration and receive updated or stale status.

## 7. Export and sharing use cases

### UC-20: Export a component

The user exports a valid part or assembly as STEP and/or a web-friendly mesh format. MCP can invoke the same export and receive a result reference or downloadable artifact.

### UC-21: Export a drawing

The user exports a valid drawing as PDF, SVG, or DXF. MCP can invoke the same exporter and receive the same result metadata.

### UC-22: Handle export failure

If geometry, projection, or export fails, the application reports a structured error without claiming success. MCP receives the same error and no false artifact reference.

## 8. Persistence and history use cases

### UC-23: Restore saved state

The user reopens a saved workspace and restores documents, current selections, and last valid preview/drawing references. MCP can retrieve workspace state without requiring UI actions.

### UC-24: Inspect change history

Where local history is enabled, the user can view and restore a previous saved source revision. MCP can list and restore revisions through the same history service.

## 9. AI-assisted use cases

### UC-25: Generate proposed CraftScript

The user supplies a natural-language CAD request. The optional AI integration proposes CraftScript source for review; it does not directly modify files or execute geometry.

### UC-26: Review AI-proposed source

The user can inspect, edit, validate, save, and preview the proposal. MCP can request the same proposal and subsequent operations while preserving the review boundary.

## 10. Safety and general use cases

### UC-27: Limit untrusted input

The system applies source-size, dependency, evaluation, tessellation, drawing, and export limits. UI and MCP operations return controlled diagnostics when limits are exceeded.

### UC-28: Report asynchronous progress

Long operations expose progress and completion through both interfaces. The user can cancel a supported operation; MCP receives matching status and cancellation behavior.

### UC-29: Preserve interface parity

For every UI operation, the same capability must exist through MCP with equivalent inputs, outputs, errors, and authorization. Any intentional difference must be documented as a limitation rather than hidden.

## 11. Acceptance criteria

A use case is considered implemented only when:

1. it works through the UI;
2. the equivalent operation works through MCP;
3. both call the same application service;
4. success, validation error, runtime error, and cancellation behavior are tested;
5. documentation identifies the supported scope and limitations.