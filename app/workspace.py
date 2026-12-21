
"""Persistent workspace, import recovery, revisions, and command history."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from craftscript import Parser

from .errors import ServiceError

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

APP_VERSION = "0.1.0"
STATE_VERSION = 2
HISTORY_LIMIT = 32
REVISION_LIMIT = 50


class WorkspaceService:
    """Local JSON workspace with atomic writes and persistent undo/redo."""

    def __init__(self, root: Path | None = None, library_roots: list[Path] | None = None):
        self.root = (root or ROOT / "workspace").resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.state_path = self.root / "session.json"
        self.backup_path = self.root / "session.json.bak"
        self.library_roots = [Path(p).resolve() for p in (library_roots or [ROOT / "examples"])]
        self.state = self._load_state()

    @staticmethod
    def _empty_state() -> dict:
        return {"version": STATE_VERSION, "documents": {}, "selected": None,
                "workspace": {}, "undo": [], "redo": []}

    @staticmethod
    def _sha256(source: str) -> str:
        return hashlib.sha256(source.encode("utf-8")).hexdigest()

    def _normalise_state(self, state: dict) -> dict:
        state.setdefault("version", STATE_VERSION)
        state.setdefault("workspace", {})
        state.setdefault("selected", None)
        state.setdefault("undo", [])
        state.setdefault("redo", [])
        for document in state["documents"].values():
            source = document.get("source", "")
            document["source"] = source
            document["revision"] = int(document.get("revision", 0))
            document["source_sha256"] = document.get("source_sha256") or self._sha256(source)
            document["revisions"] = list(document.get("revisions", []))
            document.setdefault("selected_component", None)
            if "draft" in document:
                document["draft_sha256"] = self._sha256(document["draft"])
        return state

    def _load_state(self) -> dict:
        """Recover a valid session, temporary write, or backup without discarding data."""
        candidates = [self.state_path]
        candidates.extend(sorted(self.root.glob("session.*.tmp"),
                                 key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True))
        candidates.append(self.backup_path)
        errors = []
        for candidate in candidates:
            if not candidate.exists():
                continue
            try:
                state = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(state, dict) and isinstance(state.get("documents"), dict):
                    return self._normalise_state(state)
                errors.append(f"{candidate}: invalid state structure")
            except (OSError, ValueError, TypeError) as exc:
                errors.append(f"{candidate}: {exc}")
        if errors:
            raise ServiceError("state_read_error", "No valid workspace state could be recovered: " + "; ".join(errors),
                               category="io", details={"path": str(self.state_path)})
        return self._empty_state()

    def save_state(self, state: dict | None = None) -> None:
        """Atomically persist a candidate and retain the previous valid session."""
        candidate = self.state if state is None else state
        temporary = None
        backup_temporary = None
        try:
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=self.root,
                                             prefix="session.", suffix=".tmp", delete=False) as handle:
                temporary = Path(handle.name)
                json.dump(candidate, handle, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            if self.state_path.exists():
                with tempfile.NamedTemporaryFile("wb", dir=self.root, prefix="session-backup.",
                                                 suffix=".tmp", delete=False) as handle:
                    backup_temporary = Path(handle.name)
                    handle.write(self.state_path.read_bytes())
                    handle.flush()
                    os.fsync(handle.fileno())
                backup_temporary.replace(self.backup_path)
            temporary.replace(self.state_path)
        except (OSError, TypeError, ValueError) as exc:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            if backup_temporary is not None:
                backup_temporary.unlink(missing_ok=True)
            raise ServiceError("state_write_error", f"Could not save workspace state: {exc}",
                               category="io", details={"path": str(self.state_path)})

    def _snapshot(self, state: dict | None = None) -> dict:
        snapshot = copy.deepcopy(self.state if state is None else state)
        snapshot.pop("undo", None)
        snapshot.pop("redo", None)
        return snapshot

    def _update(self, candidate: dict) -> None:
        self.save_state(candidate)
        self.state = candidate

    def _commit(self, candidate: dict, label: str, document_id: str | None = None) -> None:
        """Persist a candidate and record a bounded, persistent undo entry."""
        before = self._snapshot()
        candidate = copy.deepcopy(candidate)
        candidate.pop("undo", None)
        candidate.pop("redo", None)
        after = self._snapshot(candidate)
        if after == before:
            self._update(candidate)
            return
        entry = {"label": label, "document_id": document_id, "before": before, "after": after}
        candidate["undo"] = (self.state.get("undo", []) + [entry])[-HISTORY_LIMIT:]
        candidate["redo"] = []
        self._update(candidate)

    def _id(self, document_id: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", document_id):
            raise ServiceError("invalid_document_id", "Document IDs may contain letters, numbers, `_`, and `-`.")
        return document_id

    def list_documents(self) -> list[dict]:
        return [{"id": key, "name": value.get("name", key), "saved": value.get("source", ""),
                 "dirty": self.is_dirty(key), "path": value.get("path"),
                 "revision": value.get("revision", 0),
                 "selected_component": value.get("selected_component")}
                for key, value in self.state["documents"].items()]

    def create_document(self, document_id: str, name: str | None = None) -> dict:
        document_id = self._id(document_id)
        if document_id in self.state["documents"]:
            raise ServiceError("document_exists", f"Document {document_id} already exists.")
        source = "craftscript 0.3\n\ncomponent new_part() -> Part {\n    let blank = box(size: (20 mm, 20 mm, 5 mm))\n    output blank\n}\n"
        candidate = copy.deepcopy(self.state)
        candidate["documents"][document_id] = self._new_document(name or document_id, source)
        candidate["selected"] = document_id
        self._commit(candidate, f"Create {document_id}", document_id)
        return {"id": document_id, "name": name or document_id, "source": source}

    @staticmethod
    def _new_document(name: str, source: str, path: str | None = None, write_through: bool = True) -> dict:
        return {"name": name, "source": source, "path": path, "write_through": write_through,
                "revision": 0, "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
                "revisions": [], "selected_component": None}

    def get_document(self, document_id: str) -> dict:
        document_id = self._id(document_id)
        if document_id not in self.state["documents"]:
            raise ServiceError("document_not_found", f"Document {document_id} does not exist.")
        return self.state["documents"][document_id]

    def is_dirty(self, document_id: str) -> bool:
        return self.get_source(document_id) != self.get_document(document_id)["source"]

    def set_source(self, document_id: str, source: str, save: bool = False) -> dict:
        if save:
            return self.save(document_id, source)
        document = self.get_document(document_id)
        candidate = copy.deepcopy(self.state)
        target = candidate["documents"][document_id]
        if source == document["source"]:
            target.pop("draft", None)
            target.pop("draft_sha256", None)
        else:
            target["draft"] = source
            target["draft_sha256"] = self._sha256(source)
        candidate["selected"] = document_id
        self._commit(candidate, f"Edit {document_id}", document_id)
        return {"id": document_id, "source": source, "saved": False, "dirty": self.is_dirty(document_id)}

    def get_source(self, document_id: str) -> str:
        document = self.get_document(document_id)
        return document.get("draft", document["source"])

    def discard_changes(self, document_id: str) -> dict:
        saved = self.get_document(document_id)["source"]
        return self.set_source(document_id, saved)

    @staticmethod
    def _atomic_write(path: Path, source: str) -> None:
        temporary = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                             prefix=path.name + ".", suffix=".tmp", delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(source)
                handle.flush()
                os.fsync(handle.fileno())
            temporary.replace(path)
        except OSError as exc:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise ServiceError("file_write_error", f"Could not write {path}: {exc}", category="io", details={"path": str(path)})

    def save(self, document_id: str, source: str | None = None) -> dict:
        """Save source to disk, create a revision, and clear the dirty draft."""
        document = self.get_document(document_id)
        source = self.get_source(document_id) if source is None else source
        candidate = copy.deepcopy(self.state)
        target = candidate["documents"][document_id]
        write_path = None
        old_bytes = None
        if document.get("write_through", True):
            write_path = Path(document.get("path") or self.root / "documents" / f"{document_id}.craft")
            target["path"] = str(write_path)
            if write_path.exists():
                old_bytes = write_path.read_bytes()
            self._atomic_write(write_path, source)
        try:
            if source != document["source"]:
                target["source"] = source
                target["revision"] = int(document.get("revision", 0)) + 1
                target["source_sha256"] = self._sha256(source)
                target["revisions"] = (document.get("revisions", []) + [{
                    "revision": target["revision"], "source": source,
                    "source_sha256": target["source_sha256"],
                    "saved_at": datetime.now(timezone.utc).isoformat(),
                }])[-REVISION_LIMIT:]
            target.pop("draft", None)
            target.pop("draft_sha256", None)
            candidate["selected"] = document_id
            self._commit(candidate, f"Save {document_id}", document_id)
        except Exception:
            if write_path is not None:
                if old_bytes is None:
                    write_path.unlink(missing_ok=True)
                else:
                    write_path.write_bytes(old_bytes)
            raise
        return {"id": document_id, "source": source, "saved": True, "dirty": False,
                "revision": target["revision"], "source_sha256": target["source_sha256"],
                "path": target.get("path")}

    def delete_document(self, document_id: str) -> None:
        document_id = self._id(document_id)
        if document_id not in self.state["documents"]:
            raise ServiceError("document_not_found", f"Document {document_id} does not exist.")
        candidate = copy.deepcopy(self.state)
        del candidate["documents"][document_id]
        if candidate.get("selected") == document_id:
            candidate["selected"] = next(iter(candidate["documents"]), None)
        self._commit(candidate, f"Delete {document_id}", document_id)

    def select(self, document_id: str) -> None:
        self.get_document(document_id)
        candidate = copy.deepcopy(self.state)
        candidate["selected"] = document_id
        self._update(candidate)

    def set_component(self, document_id: str, component: str | None) -> dict:
        self.get_document(document_id)
        candidate = copy.deepcopy(self.state)
        candidate["documents"][document_id]["selected_component"] = component
        candidate["selected"] = document_id
        self._update(candidate)
        return {"id": document_id, "component": component}

    def get_component(self, document_id: str) -> str | None:
        return self.get_document(document_id).get("selected_component")

    def set_workspace_state(self, workspace_state: dict) -> None:
        if not isinstance(workspace_state, dict):
            raise ServiceError("invalid_workspace_state", "Workspace state must be an object.")
        candidate = copy.deepcopy(self.state)
        candidate["workspace"] = copy.deepcopy(workspace_state)
        self._update(candidate)

    def get_workspace_state(self) -> dict:
        return copy.deepcopy(self.state.get("workspace", {}))

    @staticmethod
    def _entry_touches(entry: dict, document_id: str | None) -> bool:
        if document_id is None:
            return True
        if entry.get("document_id") is not None:
            return entry["document_id"] == document_id
        before = entry.get("before", {}).get("documents", {}).get(document_id)
        after = entry.get("after", {}).get("documents", {}).get(document_id)
        return before != after

    def can_undo(self, document_id: str | None = None) -> bool:
        return bool(self.state.get("undo")) and self._entry_touches(self.state["undo"][-1], document_id)

    def can_redo(self, document_id: str | None = None) -> bool:
        return bool(self.state.get("redo")) and self._entry_touches(self.state["redo"][-1], document_id)

    def _history_result(self, document_id: str | None, label: str) -> dict:
        selected = document_id or self.state.get("selected")
        if selected and selected in self.state["documents"]:
            return {"id": selected, "source": self.get_source(selected),
                    "dirty": self.is_dirty(selected), "label": label}
        return {"id": selected, "label": label}

    def _sync_write_through(self, state: dict) -> None:
        """Keep saved .craft files aligned with restored saved source, not drafts."""
        for document_id, document in state["documents"].items():
            if document.get("write_through") and document.get("path"):
                path = Path(document["path"])
                if path.exists() and path.read_text(encoding="utf-8") != document["source"]:
                    self._atomic_write(path, document["source"])

    def undo(self, document_id: str | None = None) -> dict:
        stack = self.state.get("undo", [])
        if not stack or not self._entry_touches(stack[-1], document_id):
            raise ServiceError("nothing_to_undo", "There is no undoable command.")
        entry = stack[-1]
        target = copy.deepcopy(entry["before"])
        target["undo"] = stack[:-1]
        target["redo"] = (self.state.get("redo", []) + [entry])[-HISTORY_LIMIT:]
        try:
            self._sync_write_through(target)
        except ServiceError:
            raise
        self._update(target)
        return self._history_result(document_id, entry["label"])

    def redo(self, document_id: str | None = None) -> dict:
        stack = self.state.get("redo", [])
        if not stack or not self._entry_touches(stack[-1], document_id):
            raise ServiceError("nothing_to_redo", "There is no redoable command.")
        entry = stack[-1]
        target = copy.deepcopy(entry["after"])
        target["redo"] = stack[:-1]
        target["undo"] = (self.state.get("undo", []) + [entry])[-HISTORY_LIMIT:]
        try:
            self._sync_write_through(target)
        except ServiceError:
            raise
        self._update(target)
        return self._history_result(document_id, entry["label"])

    def list_revisions(self, document_id: str) -> list[dict]:
        document = self.get_document(document_id)
        return [{key: copy.deepcopy(value) for key, value in revision.items() if key != "source"}
                for revision in document.get("revisions", [])]

    def restore_revision(self, document_id: str, revision: int) -> dict:
        document = self.get_document(document_id)
        match = next((item for item in document.get("revisions", []) if item.get("revision") == revision), None)
        if match is None:
            raise ServiceError("revision_not_found", f"Revision {revision} of {document_id} does not exist.")
        candidate = copy.deepcopy(self.state)
        target = candidate["documents"][document_id]
        write_path = None
        old_bytes = None
        if target.get("write_through") and target.get("path"):
            write_path = Path(target["path"])
            if write_path.exists():
                old_bytes = write_path.read_bytes()
            self._atomic_write(write_path, match["source"])
        try:
            target["source"] = match["source"]
            target["revision"] = int(document.get("revision", 0)) + 1
            target["source_sha256"] = self._sha256(match["source"])
            target["revisions"] = (document.get("revisions", []) + [{
                "revision": target["revision"], "source": match["source"],
                "source_sha256": target["source_sha256"], "restored_from": revision,
                "saved_at": datetime.now(timezone.utc).isoformat(),
            }])[-REVISION_LIMIT:]
            target.pop("draft", None)
            target.pop("draft_sha256", None)
            self._commit(candidate, f"Restore {document_id} revision {revision}", document_id)
        except Exception:
            if write_path is not None:
                if old_bytes is None:
                    write_path.unlink(missing_ok=True)
                else:
                    write_path.write_bytes(old_bytes)
            raise
        return {"id": document_id, "source": match["source"], "revision": target["revision"],
                "restored_from": revision, "dirty": False}

    @staticmethod
    def _source_location(source: str, library_name: str, version: str) -> tuple[int, int]:
        pattern = re.compile(r'import\s+"' + re.escape(library_name) + r'"\s+version\s+"' + re.escape(version) + r'"')
        match = pattern.search(source)
        if not match:
            return 1, 1
        return source.count("\n", 0, match.start()) + 1, match.start() - source.rfind("\n", 0, match.start())

    def _find_library(self, library_name: str, version: str, documents: dict,
                      importing_source: str = "", importing_path: Path | None = None) -> dict:
        declaration = re.compile(r'library\s+"' + re.escape(library_name) + r'"\s+version\s+"' + re.escape(version) + r'"')
        for document_id, item in documents.items():
            source = item.get("draft", item.get("source", ""))
            try:
                parsed = Parser(source, Path(item.get("path") or (self.root / "documents" / f"{document_id}.craft"))).parse()
            except Exception as exc:
                if declaration.search(source):
                    diagnostic = self._diagnostic(exc, "library_invalid")
                    raise ServiceError("library_invalid", f"Library {library_name} version {version} is invalid: {diagnostic.message}",
                                       [diagnostic.as_dict()], category="library",
                                       details={"library": library_name, "version": version, "document": document_id})
                continue
            if parsed.library == library_name and parsed.library_version == version:
                return {"id": document_id, "source": source, "path": item.get("path"), "document": parsed}
        for root in self.library_roots:
            if not root.is_dir():
                continue
            for candidate in sorted(root.rglob("*.craft")):
                try:
                    source = candidate.read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    continue
                try:
                    parsed = Parser(source, candidate).parse()
                except Exception as exc:
                    if declaration.search(source):
                        diagnostic = self._diagnostic(exc, "library_invalid")
                        raise ServiceError("library_invalid", f"Library {library_name} version {version} is invalid: {diagnostic.message}",
                                           [diagnostic.as_dict()], category="library",
                                           details={"library": library_name, "version": version, "path": str(candidate)})
                    continue
                if parsed.library == library_name and parsed.library_version == version:
                    return {"id": candidate.stem, "source": source, "path": str(candidate.resolve()), "document": parsed}
        line, column = self._source_location(importing_source, library_name, version)
        raise ServiceError("library_not_found", f"Library {library_name} version {version} was not found. Add the library or correct the import, then retry.",
                           category="library", line=line, column=column,
                           details={"library": library_name, "version": version,
                                    "path": str(importing_path) if importing_path else None,
                                    "library_roots": [str(root) for root in self.library_roots]})

    @staticmethod
    def _diagnostic(exc: Exception, code: str):
        from .diagnostics import diagnostic_from_exception
        return diagnostic_from_exception(exc, default_code=code, default_category="library")

    def find_library(self, library_name: str, version: str) -> dict:
        return self._find_library(library_name, version, self.state["documents"])

    def _resolve_imports(self, document, source: str, path: Path, pending: dict, visiting: tuple[str, ...] = ()) -> None:
        for alias, (library_name, version) in document.imports.items():
            available = dict(self.state["documents"])
            available.update(pending)
            found = self._find_library(library_name, version, available, source, path)
            library_id = self._id(found["id"])
            if library_id in visiting:
                raise ServiceError("library_cycle", f"Circular library import involving {library_name} version {version}.",
                                   category="library", details={"library": library_name, "version": version, "alias": alias})
            existing = self.state["documents"].get(library_id)
            if existing and found.get("path") and existing.get("path") and Path(existing["path"]).resolve() != Path(found["path"]).resolve():
                raise ServiceError("library_conflict", f"Library ID {library_id} already refers to a different file.",
                                   category="library", details={"document": library_id})
            previous = pending.get(library_id)
            if previous and previous["source"] != found["source"]:
                raise ServiceError("library_conflict", f"Multiple library files provide ID {library_id}.", category="library")
            pending[library_id] = self._new_document(library_name, found["source"], found.get("path"), write_through=False)
            pending[library_id].update({"library": library_name, "version": version})
            self._resolve_imports(found["document"], found["source"], Path(found.get("path") or f"{library_id}.craft"),
                                  pending, visiting + (library_id,))

    def import_file(self, file_path: str | Path) -> dict:
        """Import a document and all dependencies atomically; failed imports can be retried."""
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
            diagnostic = self._diagnostic(exc, "parse_error")
            raise ServiceError(diagnostic.code, f"Could not load {path.name}: {diagnostic.message}",
                               [diagnostic.as_dict()], line=diagnostic.line, column=diagnostic.column,
                               category="parse", details={"path": str(path)})
        document_id = self._id(path.stem)
        existing = self.state["documents"].get(document_id)
        if existing and existing.get("path") and Path(existing["path"]).resolve() != path:
            raise ServiceError("document_exists", f"A different document already uses the ID {document_id}.")
        candidate = copy.deepcopy(self.state)
        pending = {document_id: self._new_document(path.name, source, str(path), write_through=False)}
        self._resolve_imports(document, source, path, pending)
        candidate["documents"].update(pending)
        candidate["selected"] = document_id
        self._commit(candidate, f"Import {document_id}", document_id)
        return {"id": document_id, "name": path.name, "source": source, "path": str(path),
                "libraries": [key for key in pending if key != document_id]}

    def load_examples(self) -> list[dict]:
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
