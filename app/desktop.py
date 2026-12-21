"""Single-process Tkinter desktop UI for CraftItForMe.

The UI calls the application services directly. No HTTP server, browser,
Vite process, or client/server transport is involved.
"""
from __future__ import annotations

import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from .services import CraftService, ServiceError, WorkspaceService
from .viewer3d import MeshViewer3D
from .diagnostics import diagnostic_dict


class DesktopApp:
    def __init__(self, root: tk.Tk, workspace: WorkspaceService | None = None):
        self.root = root
        self.workspace = workspace or WorkspaceService()
        self.craft = CraftService(self.workspace)
        self.selected: str | None = None
        self.source = tk.StringVar()
        self.component = tk.StringVar()
        self.status = tk.StringVar(value="Ready")
        self.components: list[dict] = []
        self.root.title("CraftItForMe")
        self.root.geometry("1200x760")
        self._build()
        self.refresh_documents()

    def _build(self) -> None:
        outer = ttk.Frame(self.root, padding=8)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 8))
        ttk.Label(header, text="CraftItForMe", font=("Segoe UI", 16, "bold")).pack(side="left")
        ttk.Label(header, textvariable=self.status).pack(side="right")
        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)
        sidebar = ttk.Frame(body, width=220)
        sidebar.pack(side="left", fill="y", padx=(0, 8))
        ttk.Label(sidebar, text="Documents", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.document_list = tk.Listbox(sidebar, exportselection=False)
        self.document_list.pack(fill="both", expand=True, pady=(4, 8))
        self.document_list.bind("<<ListboxSelect>>", self._select_document)
        ttk.Button(sidebar, text="Open .craft file...", command=self.open_file).pack(fill="x", pady=2)
        ttk.Button(sidebar, text="Load bundled examples", command=self.load_examples).pack(fill="x", pady=2)
        ttk.Button(sidebar, text="New document", command=self.create_document).pack(fill="x", pady=2)
        ttk.Button(sidebar, text="Delete document", command=self.delete_document).pack(fill="x", pady=2)
        ttk.Separator(sidebar).pack(fill="x", pady=8)
        ttk.Label(sidebar, text="Components", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.component_list = ttk.Combobox(sidebar, textvariable=self.component, state="readonly")
        self.component_list.pack(fill="x", pady=4)
        editor = ttk.Frame(body)
        editor.pack(side="left", fill="both", expand=True)
        toolbar = ttk.Frame(editor)
        toolbar.pack(fill="x", pady=(0, 4))
        for text, command in [
            ("Validate", self.validate),
            ("Save", self.save),
            ("Update preview", self.preview),
            ("Reset view", self.reset_view),
            ("Export STEP", lambda: self.export("step")),
            ("Export STL", lambda: self.export("stl")),
        ]:
            ttk.Button(toolbar, text=text, command=command).pack(side="left", padx=2)
        self.editor = tk.Text(editor, wrap="none", undo=True, font=("Consolas", 11))
        self.editor.pack(fill="both", expand=True)
        self.editor.insert("1.0", self.source.get())
        self.editor.bind("<<Modified>>", self._mark_modified)
        self.diagnostics = tk.Text(editor, height=6, wrap="word", state="disabled")
        self.diagnostics.pack(fill="x", pady=(4, 0))

    def _mark_modified(self, _event=None) -> None:
        if self.editor.edit_modified():
            self.source.set(self.editor.get("1.0", "end-1c"))
            self.editor.edit_modified(False)

    def _set_source(self, source: str) -> None:
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", source)
        self.source.set(source)
        self.editor.edit_modified(False)

    def _run(self, action, success: str) -> None:
        self.status.set("Working...")
        self.root.update_idletasks()
        try:
            action()
            self.status.set(success)
        except ServiceError as exc:
            self.status.set(exc.message)
            messagebox.showerror("CraftItForMe", exc.message)
        except Exception as exc:
            self.status.set("Error")
            messagebox.showerror("CraftItForMe", str(exc))

    def refresh_documents(self) -> None:
        self.document_list.delete(0, "end")
        documents = self.workspace.list_documents()
        for document in documents:
            self.document_list.insert("end", document["id"])
        selected = self.workspace.state.get("selected") or (documents[0]["id"] if documents else None)
        if selected:
            self.selected = selected
            index = [item["id"] for item in documents].index(selected)
            self.document_list.selection_set(index)
            self._load(selected)
        else:
            self._set_source("")

    def _select_document(self, _event=None) -> None:
        selection = self.document_list.curselection()
        if selection:
            self._load(self.document_list.get(selection[0]))

    def _load(self, document_id: str) -> None:
        self.selected = document_id
        self.workspace.select(document_id)
        self._set_source(self.workspace.get_source(document_id))
        self.component.set("")

    def open_file(self) -> None:
        file_path = filedialog.askopenfilename(
            parent=self.root,
            title="Open CraftScript document",
            filetypes=[("CraftScript files", "*.craft"), ("All files", "*.*")],
        )
        if not file_path:
            return
        def action() -> None:
            result = self.workspace.import_file(file_path)
            self.selected = result["id"]
        self._run(action, f"Opened {Path(file_path).name}")
        self.refresh_documents()

    def load_examples(self) -> None:
        def action() -> None:
            result = self.workspace.load_examples()
            self.status.set(f"Loaded {len(result)} example documents")
        self._run(action, "Examples loaded")
        self.refresh_documents()

    def create_document(self) -> None:
        document_id = tk.simpledialog.askstring("New document", "Document ID:") if False else None
        # Avoid a second dialog dependency: use a small built-in prompt below.
        from tkinter import simpledialog
        document_id = simpledialog.askstring("New document", "Document ID:", parent=self.root)
        if not document_id:
            return
        self._run(lambda: self.workspace.create_document(document_id), "Document created")
        self.refresh_documents()

    def delete_document(self) -> None:
        if not self.selected:
            return
        if not messagebox.askyesno("Delete document", f"Delete {self.selected}?", parent=self.root):
            return
        self._run(lambda: self.workspace.delete_document(self.selected), "Document deleted")
        self.refresh_documents()

    def _source(self) -> str:
        return self.editor.get("1.0", "end-1c")

    def validate(self) -> None:
        if not self.selected:
            return
        def action() -> None:
            result = self.craft.validate(self.selected, self._source())
            self.components = result["components"]
            self.component_list["values"] = [item["name"] for item in self.components]
            if self.components:
                self.component.set(self.components[0]["name"])
            self.diagnostics.configure(state="normal")
            self.diagnostics.delete("1.0", "end")
            for diagnostic in result["diagnostics"]:
                self.diagnostics.insert("end", f"{diagnostic.get('line', 1)}:{diagnostic.get('column', 1)} {diagnostic['message']}\n")
            self.diagnostics.configure(state="disabled")
            if not result["valid"]:
                raise ServiceError("validation_failed", "Validation failed; see diagnostics.")
        self._run(action, "Validation passed")

    def save(self) -> None:
        if self.selected:
            self._run(lambda: self.workspace.set_source(self.selected, self._source(), True), "Saved")

    def preview(self) -> None:
        if not self.selected:
            return
        if not self.component.get():
            # Validate automatically and select the first component if needed.
            result = self.craft.validate(self.selected, self._source())
            self.components = result["components"]
            self.component_list["values"] = [item["name"] for item in self.components]
            if not self.components:
                messagebox.showerror("Preview", "No valid components found. Check the diagnostics.", parent=self.root)
                return
            self.component.set(self.components[0]["name"])
        source = self._source()
        document_id = self.selected
        component = self.component.get()
        self.status.set("Generating preview in background...")
        def worker() -> None:
            try:
                # Validate first automatically; preview uses the same validated
                # source and component selection as the desktop UI.
                validation = self.craft.validate(document_id, source)
                if not validation["valid"]:
                    raise ServiceError("validation_failed", "Validation failed; see diagnostics.")
                result = self.craft.preview(document_id, component, source)
                self.root.after(0, lambda: self._preview_finished(result))
            except Exception as exc:
                self.root.after(0, lambda: self._preview_failed(exc))
        threading.Thread(target=worker, daemon=True).start()

    def _preview_finished(self, result: dict) -> None:
        self.status.set(f"Preview generated: {result['solid_count']} solid(s), {len(result['vertices'])} vertices")
        self._show_mesh(result)

    def _preview_failed(self, exc: Exception) -> None:
        self.status.set("Preview failed")
        diagnostic = diagnostic_dict(exc)
        self._show_diagnostics([diagnostic])
        messagebox.showerror("Preview", str(diagnostic), parent=self.root)

    def _show_diagnostics(self, diagnostics: list[dict]) -> None:
        self.diagnostics.configure(state="normal")
        self.diagnostics.delete("1.0", "end")
        for diagnostic in diagnostics:
            line = diagnostic.get("line", 1)
            column = diagnostic.get("column", 1)
            category = diagnostic.get("category", "application")
            code = diagnostic.get("code", "error")
            message = diagnostic.get("message", "Unknown error")
            self.diagnostics.insert("end", f"{line}:{column} [{category}:{code}] {message}\n")
        self.diagnostics.configure(state="disabled")
    def _show_mesh(self, result: dict) -> None:
        if not hasattr(self, "mesh_viewer") or self.mesh_viewer.winfo_exists() == 0:
            window = tk.Toplevel(self.root)
            window.title(f"3D Preview: {result['component']}")
            window.geometry("760x600")
            toolbar = ttk.Frame(window)
            toolbar.pack(fill="x", pady=4)
            ttk.Button(toolbar, text="Reset view", command=self.reset_view).pack(side="left", padx=4)
            ttk.Label(toolbar, text="Drag: rotate | Wheel: zoom | Right/middle drag: pan").pack(side="left", padx=8)
            self.mesh_viewer = MeshViewer3D(window)
            self.mesh_viewer.pack(fill="both", expand=True)
        else:
            self.mesh_viewer.winfo_toplevel().title(f"3D Preview: {result['component']}")
        self.mesh_viewer.set_mesh(result["vertices"], result["triangles"], result.get("bounds"))

    def reset_view(self) -> None:
        if hasattr(self, "mesh_viewer") and self.mesh_viewer.winfo_exists():
            self.mesh_viewer.reset_view()
    def export(self, format: str) -> None:
        if not self.selected or not self.component.get():
            messagebox.showinfo("Export", "Validate the document and select a component first.", parent=self.root)
            return
        def action() -> None:
            result = self.craft.export(self.selected, self.component.get(), format)
            self.status.set(f"Exported {result['filename']}")
        self._run(action, "Exported")


def main() -> None:
    root = tk.Tk()
    DesktopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
