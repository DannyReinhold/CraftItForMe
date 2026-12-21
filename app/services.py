"""Shared workspace and modeling services for the desktop and MCP adapters."""
from __future__ import annotations

import hashlib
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
from .diagnostics import Diagnostic, diagnostic_from_exception


from .errors import ServiceError
from .workspace import APP_VERSION, WorkspaceService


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
                path = Path(item.get("path") or (self.workspace.root / "documents" / f"{document_id}.craft"))
                documents[path] = Parser(source, path).parse()
            except Exception:
                continue
        return documents

    def _load_evaluator(self, document_id: str, source: str):
        path = Path(self.workspace.get_document(document_id).get("path") or (self.workspace.root / "documents" / f"{document_id}.craft"))
        document = Parser(source, path).parse()
        self.evaluator.documents = self.documents()
        self.evaluator.documents[path] = document
        self.evaluator.libraries = {doc.library: doc for doc in self.evaluator.documents.values() if doc.library}
        return path, document

    def validate(self, document_id: str, source: str | None = None) -> dict:
        source = source if source is not None else self.workspace.get_source(document_id)
        path = Path(self.workspace.get_document(document_id).get("path") or (self.workspace.root / "documents" / f"{document_id}.craft"))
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
            converted = self._parameters(document, component, parameters)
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

    def _parameters(self, document, component: str, parameters: dict[str, Any] | None) -> dict:
        """Convert public JSON overrides to the component's declared CraftScript types."""
        from craftscript import Quantity, Value

        declarations = {name: type_name for name, type_name, _ in document.components[component].params}
        unknown = set(parameters or {}) - set(declarations)
        if unknown:
            raise ServiceError("invalid_parameter", f"Unknown parameters for {component}: {sorted(unknown)}.", category="evaluation")
        dimensions = {"Length": "length", "Angle": "angle", "Scalar": "scalar", "Integer": "integer", "Boolean": "boolean"}
        converted = {}
        for name, value in (parameters or {}).items():
            type_name = declarations[name]
            if type_name == "String":
                if not isinstance(value, str):
                    raise ServiceError("invalid_parameter", f"Parameter {name} expects a string.", category="evaluation")
                converted[name] = Value("string", value)
                continue
            dimension = dimensions.get(type_name)
            if dimension is None or isinstance(value, (dict, list)) or value is None:
                raise ServiceError("invalid_parameter", f"Parameter {name} expects a {type_name} value.", category="evaluation")
            if type_name == "Boolean":
                if not isinstance(value, bool):
                    raise ServiceError("invalid_parameter", f"Parameter {name} expects a Boolean.", category="evaluation")
            elif isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ServiceError("invalid_parameter", f"Parameter {name} expects a numeric {type_name} value.", category="evaluation")
            if type_name == "Integer" and (not isinstance(value, int) or isinstance(value, bool)):
                raise ServiceError("invalid_parameter", f"Parameter {name} expects an integer.", category="evaluation")
            converted[name] = Value("quantity", Quantity(value, dimension))
        return converted

    def _parameter(self, value: Any):
        """Backward-compatible scalar conversion for direct callers."""
        from craftscript import Quantity, Value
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
            converted = self._parameters(document, component, parameters)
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
        metadata_path = target / f"{filename}.json"
        temporary_path = target / f".{document_id}_{component}_tmp.{format}"
        temporary_metadata = target / f".{document_id}_{component}_tmp.{format}.json"
        document_state = self.workspace.get_document(document_id)
        metadata = {
            "schema": "craftitfor.me/export-metadata/1", "document": document_id,
            "component": component, "revision": document_state.get("revision", 0),
            "source_sha256": self.workspace._sha256(source),
            "saved_source_sha256": document_state.get("source_sha256"),
            "dirty": self.workspace.is_dirty(document_id), "format": format, "units": "mm",
            "parameters": parameters or {}, "generator": {"name": "CraftItForMe", "version": APP_VERSION},
            "cad_kernel": {"name": "CadQuery", "version": cq.__version__},
        }
        try:
            cq.exporters.export(shape, str(temporary_path))
            if not temporary_path.is_file() or temporary_path.stat().st_size == 0:
                raise ServiceError("export_io_error", "Export produced no file or an empty file.", category="export", details={"path": str(temporary_path)})
            metadata["file_sha256"] = __import__("hashlib").sha256(temporary_path.read_bytes()).hexdigest()
            metadata["bytes"] = temporary_path.stat().st_size
            temporary_metadata.write_text(json.dumps(metadata, indent=2, sort_keys=True) + chr(10), encoding="utf-8")
            temporary_path.replace(final_path)
            temporary_metadata.replace(metadata_path)
        except ServiceError:
            temporary_path.unlink(missing_ok=True)
            temporary_metadata.unlink(missing_ok=True)
            raise
        except Exception as exc:
            temporary_path.unlink(missing_ok=True)
            temporary_metadata.unlink(missing_ok=True)
            raise ServiceError("export_io_error", f"Could not export {filename}: {exc}", category="io", details={"path": str(final_path)})
        return {"path": str(final_path), "metadata_path": str(metadata_path), "filename": filename,
                "format": format, "bytes": final_path.stat().st_size, "metadata": metadata}