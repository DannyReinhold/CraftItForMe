"""Shared workspace and modeling services for the desktop and MCP adapters."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import cadquery as cq

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from craftscript import Parser, Evaluator, ComponentRef
from cadquery_backend import CadQueryBackend
from .diagnostics import Diagnostic, DiagnosticError, diagnostic_from_exception


class ServiceError(DiagnosticError):
    """Application error with a stable code and structured diagnostics."""

    def __init__(self, code: str, message: str, diagnostics: list[dict] | None = None,
                 *, line: int = 1, column: int = 1, category: str = "application", details: dict | None = None):
        super().__init__(code, message, line=line, column=column, category=category, details=details)
        self.code = code
        self.message = message
        self.diagnostics = diagnostics or [self.diagnostic.as_dict()]


class WorkspaceService:
    """Local JSON-backed workspace with safe document IDs and file imports."""

    def __init__(self, root: Path | None = None):
        self.root = (root or ROOT / "workspace").resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.state_path = self.root / "session.json"
        self.state = self._load_state()

    def _load_state(self) -> dict:
        if self.state_path.exists():
            try:
                state = json.loads(self.state_path.read_text(encoding="utf-8"))
                if isinstance(state, dict) and isinstance(state.get("documents"), dict):
                    return state
            except (OSError, ValueError):
                pass
        return {"documents": {}, "selected": None}

    def save_state(self) -> None:
        temporary = self.state_path.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
            temporary.replace(self.state_path)
        except OSError as exc:
            raise ServiceError("state_write_error", f"Could not save workspace state: {exc}",
                               category="io", details={"path": str(self.state_path)})

    def _id(self, document_id: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", document_id):
            raise ServiceError("invalid_document_id", "Document IDs may contain letters, numbers, `_`, and `-`.")
        return document_id

    def list_documents(self) -> list[dict]:
        return [{"id": key, "name": value.get("name", key), "saved": value.get("source", "")}
                for key, value in self.state["documents"].items()]

    def create_document(self, document_id: str, name: str | None = None) -> dict:
        document_id = self._id(document_id)
        if document_id in self.state["documents"]:
            raise ServiceError("document_exists", f"Document {document_id} already exists.")
        source = "craftscript 0.3\n\ncomponent new_part() -> Part {\n    let blank = box(size: (20 mm, 20 mm, 5 mm))\n    output blank\n}\n"
        self.state["documents"][document_id] = {"name": name or document_id, "source": source}
        self.state["selected"] = document_id
        self.save_state()
        return {"id": document_id, "name": name or document_id, "source": source}

    def get_document(self, document_id: str) -> dict:
        document_id = self._id(document_id)
        if document_id not in self.state["documents"]:
            raise ServiceError("document_not_found", f"Document {document_id} does not exist.")
        return self.state["documents"][document_id]

    def set_source(self, document_id: str, source: str, save: bool = False) -> dict:
        document = self.get_document(document_id)
        document["draft"] = source
        if save:
            document["source"] = source
            document.pop("draft", None)
        self.state["selected"] = document_id
        self.save_state()
        return {"id": document_id, "source": source, "saved": save}

    def get_source(self, document_id: str) -> str:
        document = self.get_document(document_id)
        return document.get("draft", document["source"])

    def delete_document(self, document_id: str) -> None:
        document_id = self._id(document_id)
        if document_id not in self.state["documents"]:
            raise ServiceError("document_not_found", f"Document {document_id} does not exist.")
        del self.state["documents"][document_id]
        if self.state.get("selected") == document_id:
            self.state["selected"] = next(iter(self.state["documents"]), None)
        self.save_state()

    def select(self, document_id: str) -> None:
        self.get_document(document_id)
        self.state["selected"] = document_id
        self.save_state()

    def import_file(self, file_path: str | Path) -> dict:
        """Import a CraftScript file and its declared libraries atomically."""
        path = Path(file_path).expanduser().resolve()
        if not path.is_file():
            raise ServiceError("file_not_found", f"File does not exist: {path}", category="io", details={"path": str(path)})
        if path.suffix.lower() != ".craft":
            raise ServiceError("invalid_file_type", "Select a .craft CraftScript file.", category="io", details={"path": str(path)})
        try:
            source = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise ServiceError("file_read_error", f"Could not read {path.name}: {exc}", category="io", details={"path": str(path)})
        try:
            document = Parser(source, path).parse()
        except Exception as exc:
            diagnostic = diagnostic_from_exception(exc, default_code="parse_error", default_category="parse")
            raise ServiceError(diagnostic.code, f"Could not load {path.name}: {diagnostic.message}",
                               [diagnostic.as_dict()], line=diagnostic.line, column=diagnostic.column,
                               category="parse", details={"path": str(path)})
        document_id = path.stem
        existing = self.state["documents"].get(document_id)
        if existing and existing.get("path") and Path(existing["path"]).resolve() != path:
            raise ServiceError("document_exists", f"A different document already uses the ID {document_id}.")
        examples = ROOT / "examples"
        imported_libraries = []
        pending = {}
        for library_name, version in document.imports.values():
            match = None
            for candidate in sorted(examples.rglob("*.craft")):
                try:
                    candidate_doc = Parser(candidate.read_text(encoding="utf-8"), candidate).parse()
                except Exception:
                    continue
                if candidate_doc.library == library_name and candidate_doc.library_version == version:
                    match = candidate
                    break
            if match is None:
                raise ServiceError("library_not_found", f"Library {library_name} version {version} was not found in {examples}.",
                                   category="library", details={"library": library_name, "version": version})
            try:
                library_source = match.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                raise ServiceError("file_read_error", f"Could not read library {match.name}: {exc}", category="io", details={"path": str(match)})
            library_id = match.stem
            pending[library_id] = {"name": library_name, "source": library_source, "path": str(match.resolve()),
                                   "library": library_name, "version": version}
            imported_libraries.append(library_id)
        self.state["documents"].update(pending)
        self.state["documents"][document_id] = {"name": path.name, "source": source, "path": str(path)}
        self.state["selected"] = document_id
        self.save_state()
        return {"id": document_id, "name": path.name, "source": source, "path": str(path), "libraries": imported_libraries}

    def load_examples(self) -> list[dict]:
        """Import all bundled examples and report any total failure."""
        imported = []
        failures = []
        for path in sorted((ROOT / "examples").rglob("*.craft")):
            try:
                imported.append(self.import_file(path))
            except ServiceError as exc:
                failures.append({"path": str(path), "diagnostics": exc.diagnostics})
        if failures and not imported:
            raise ServiceError("examples_import_failed", "No bundled examples could be imported.",
                               failures[0]["diagnostics"], category="library")
        return imported


class CraftService:
    """Validation, preview generation, caching, and export operations."""

    def __init__(self, workspace: WorkspaceService):
        self.workspace = workspace
        self.evaluator = Evaluator({}, CadQueryBackend(validate_results=False))
        self._preview_cache: dict[tuple, dict] = {}

    def documents(self) -> dict:
        documents = {}
        for item in self.workspace.list_documents():
            document_id = item["id"]
            source = self.workspace.get_source(document_id)
            try:
                documents[Path(f"{document_id}.craft")] = Parser(source, Path(f"{document_id}.craft")).parse()
            except Exception:
                continue
        return documents

    def _load_evaluator(self, document_id: str, source: str):
        path = Path(f"{document_id}.craft")
        document = Parser(source, path).parse()
        self.evaluator.documents = self.documents()
        self.evaluator.documents[path] = document
        self.evaluator.libraries = {doc.library: doc for doc in self.evaluator.documents.values() if doc.library}
        return path, document

    def validate(self, document_id: str, source: str | None = None) -> dict:
        source = source if source is not None else self.workspace.get_source(document_id)
        path = Path(f"{document_id}.craft")
        diagnostics = []
        try:
            document = Parser(source, path).parse()
        except Exception as exc:
            diagnostic = diagnostic_from_exception(exc, default_code="parse_error", default_category="parse")
            diagnostics.append(diagnostic.as_dict())
            return {"valid": False, "diagnostics": diagnostics, "components": []}
        self.evaluator.documents = self.documents()
        self.evaluator.documents[path] = document
        self.evaluator.libraries = {doc.library: doc for doc in self.evaluator.documents.values() if doc.library}
        components = []
        for name, component in document.components.items():
            try:
                evaluated = self.evaluator.evaluate_component(ComponentRef(document, name, {}))
                components.append({"name": name, "kind": component.kind, "output": evaluated.output.kind,
                                   "parameters": [p[0] for p in component.params]})
            except Exception as exc:
                if isinstance(exc, ServiceError):
                    diagnostics.extend(exc.diagnostics)
                else:
                    diagnostic = diagnostic_from_exception(exc, default_code="evaluation_error", default_category="evaluation")
                    diagnostic = Diagnostic(diagnostic.code, f"{name}: {diagnostic.message}", diagnostic.line,
                                            diagnostic.column, diagnostic.severity, diagnostic.category, diagnostic.details)
                    diagnostics.append(diagnostic.as_dict())
        return {"valid": not diagnostics, "diagnostics": diagnostics, "components": components}

    def preview(self, document_id: str, component: str, source: str | None = None,
                parameters: dict[str, Any] | None = None, quality: str = "interactive") -> dict:
        source = source if source is not None else self.workspace.get_source(document_id)
        quality = quality if quality in {"interactive", "fine"} else "interactive"
        tolerance = 0.5 if quality == "interactive" else 0.08
        cache_key = (document_id, component, source, repr(parameters or {}), quality)
        if cache_key in self._preview_cache:
            return self._preview_cache[cache_key]
        try:
            path, document = self._load_evaluator(document_id, source)
        except Exception as exc:
            diagnostic = diagnostic_from_exception(exc, default_code="parse_error", default_category="parse")
            raise ServiceError(diagnostic.code, diagnostic.message, [diagnostic.as_dict()],
                               line=diagnostic.line, column=diagnostic.column, category="parse")
        if component not in document.components:
            raise ServiceError("component_not_found", f"Component {component} is not declared in {document_id}.")
        try:
            converted = {key: self._parameter(value) for key, value in (parameters or {}).items()}
            evaluated = self.evaluator.evaluate_component(ComponentRef(document, component, converted))
        except ServiceError:
            raise
        except Exception as exc:
            diagnostic = diagnostic_from_exception(exc, default_code="evaluation_error", default_category="evaluation")
            raise ServiceError(diagnostic.code, diagnostic.message, [diagnostic.as_dict()],
                               line=diagnostic.line, column=diagnostic.column, category="evaluation")
        output = evaluated.output
        if output.kind == "shape":
            shape = output.data
            try:
                vertices, triangles = shape.tessellate(tolerance)
            except Exception as exc:
                raise ServiceError("tessellation_error", f"Could not tessellate {component}: {exc}", category="tessellation")
            result = {"type": "model", "component": component,
                      "vertices": [[v.x, v.y, v.z] for v in vertices],
                      "triangles": [list(t) for t in triangles], "bounds": self._bounds(shape),
                      "volume": shape.Volume(), "solid_count": len(shape.Solids()), "quality": quality}
        elif output.kind == "assembly":
            shapes = []
            for occurrence in output.data:
                item = occurrence.data
                nested = self.evaluator.evaluate_component(item.reference)
                if nested.output.kind != "shape":
                    continue
                shape = nested.output.data
                axis, angle = item.rotation
                length = sum(q.value * q.value for q in axis) ** 0.5
                if length:
                    shape = shape.rotate(cq.Vector(0, 0, 0), cq.Vector(*(q.value / length for q in axis)), angle.value)
                shape = shape.translate(cq.Vector(*(q.value for q in item.translation)))
                shapes.append(shape)
            if not shapes:
                raise ServiceError("empty_assembly", "The assembly has no renderable part occurrences.")
            compound = cq.Compound.makeCompound(shapes)
            try:
                vertices, triangles = compound.tessellate(tolerance)
            except Exception as exc:
                raise ServiceError("tessellation_error", f"Could not tessellate assembly {component}: {exc}", category="tessellation")
            result = {"type": "assembly", "component": component,
                      "vertices": [[v.x, v.y, v.z] for v in vertices],
                      "triangles": [list(t) for t in triangles], "bounds": self._bounds(compound),
                      "solid_count": len(compound.Solids()), "quality": quality}
        else:
            raise ServiceError("unsupported_output", f"Unsupported preview output {output.kind}.")
        if quality == "interactive" and len(result["triangles"]) > 250000:
            raise ServiceError("mesh_too_large", f"Interactive preview has {len(result['triangles']):,} triangles (limit 250,000).",
                               category="tessellation")
        self._preview_cache[cache_key] = result
        if len(self._preview_cache) > 12:
            self._preview_cache.pop(next(iter(self._preview_cache)))
        return result

    def _parameter(self, value: Any):
        from craftscript import Value, Quantity
        if isinstance(value, bool):
            return Value("quantity", Quantity(int(value), "boolean"))
        if isinstance(value, int):
            return Value("quantity", Quantity(value, "integer"))
        if isinstance(value, float):
            return Value("quantity", Quantity(value, "scalar"))
        if isinstance(value, str):
            return Value("string", value)
        raise ServiceError("invalid_parameter", f"Unsupported parameter value {value!r}.")

    def _bounds(self, shape) -> dict:
        box = shape.BoundingBox()
        return {"min": [box.xmin, box.ymin, box.zmin], "max": [box.xmax, box.ymax, box.zmax]}

    def export(self, document_id: str, component: str, format: str, parameters: dict[str, Any] | None = None) -> dict:
        if format not in {"step", "stl"}:
            raise ServiceError("unsupported_format", f"Unsupported export format: {format}", category="export")
        source = self.workspace.get_source(document_id)
        try:
            path, document = self._load_evaluator(document_id, source)
        except Exception as exc:
            diagnostic = diagnostic_from_exception(exc, default_code="parse_error", default_category="parse")
            raise ServiceError(diagnostic.code, diagnostic.message, [diagnostic.as_dict()],
                               line=diagnostic.line, column=diagnostic.column, category="parse")
        try:
            converted = {key: self._parameter(value) for key, value in (parameters or {}).items()}
            evaluated = self.evaluator.evaluate_component(ComponentRef(document, component, converted))
        except ServiceError:
            raise
        except Exception as exc:
            diagnostic = diagnostic_from_exception(exc, default_code="evaluation_error", default_category="evaluation")
            raise ServiceError(diagnostic.code, diagnostic.message, [diagnostic.as_dict()],
                               line=diagnostic.line, column=diagnostic.column, category="evaluation")
        if evaluated.output.kind != "shape":
            raise ServiceError("export_requires_part", "STEP/STL export currently requires a Part output.", category="export")
        shape = evaluated.output.data
        target = self.workspace.root / "exports"
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ServiceError("export_io_error", f"Could not create export directory: {exc}", category="io", details={"path": str(target)})
        filename = f"{document_id}_{component}.{format}"
        final_path = target / filename
        temporary_path = target / f".{document_id}_{component}_tmp.{format}"
        try:
            cq.exporters.export(shape, str(temporary_path))
            if not temporary_path.is_file() or temporary_path.stat().st_size == 0:
                raise ServiceError("export_io_error", "Export produced no file or an empty file.", category="export", details={"path": str(temporary_path)})
            temporary_path.replace(final_path)
        except ServiceError:
            temporary_path.unlink(missing_ok=True)
            raise
        except Exception as exc:
            temporary_path.unlink(missing_ok=True)
            raise ServiceError("export_io_error", f"Could not export {filename}: {exc}", category="io", details={"path": str(final_path)})
        return {"path": str(final_path), "filename": filename, "format": format, "bytes": final_path.stat().st_size}