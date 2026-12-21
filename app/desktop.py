"""Single-process Tk/VTK desktop application using the shared application services."""
from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from .diagnostics import diagnostic_dict
from .services import CraftService, ServiceError, WorkspaceService
from .viewer3d import MeshViewer3D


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
        self._loading = False
        self._preview_serial = 0
        self.root.title("CraftItForMe")
        self.root.geometry(self.workspace.get_workspace_state().get("geometry", "1200x760"))
        self._build()
        self.refresh_documents()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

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
        self.component_list.bind("<<ComboboxSelected>>", self._component_selected)
        editor = ttk.Frame(body)
        editor.pack(side="left", fill="both", expand=True)
        toolbar = ttk.Frame(editor)
        toolbar.pack(fill="x", pady=(0, 4))
        for text, command in [
            ("Undo", self.undo), ("Redo", self.redo), ("Validate", self.validate),
            ("Save", self.save), ("Discard", self.discard), ("Update preview", self.preview),
            ("Reset view", self.reset_view), ("Export STEP", lambda: self.export("step")),
            ("Export STL", lambda: self.export("stl")),
        ]:
            ttk.Button(toolbar, text=text, command=command).pack(side="left", padx=2)
        self.editor = tk.Text(editor, wrap="none", undo=False, font=("Consolas", 11))
        self.editor.pack(fill="both", expand=True)
        self.editor.insert("1.0", self.source.get())
        self.editor.bind("<<Modified>>", self._mark_modified)
        self.diagnostics = tk.Text(editor, height=6, wrap="word", state="disabled")
        self.diagnostics.pack(fill="x", pady=(4, 0))

    def _mark_modified(self, _event=None) -> None:
        if self._loading or not self.editor.edit_modified():
            return
        self.editor.edit_modified(False)
        self.source.set(self._source())
        if self.selected:
            try:
                self.workspace.set_source(self.selected, self._source())
                self.refresh_documents(select=self.selected, load_editor=False)
                self.status.set("Draft saved locally (unsaved changes)")
            except ServiceError as exc:
                self.status.set(exc.message)

    def _set_source(self, source: str) -> None:
        self._loading = True
        try:
            self.editor.delete("1.0", "end")
            self.editor.insert("1.0", source)
            self.source.set(source)
            self.editor.edit_modified(False)
        finally:
            self._loading = False

    def _source(self) -> str:
        return self.editor.get("1.0", "end-1c")

    def _run(self, action, success: str) -> bool:
        self.status.set("Working...")
        self.root.update_idletasks()
        try:
            result = action()
            self.status.set(success)
            return True
        except ServiceError as exc:
            self.status.set(exc.message)
            self._show_diagnostics(exc.diagnostics)
            messagebox.showerror("CraftItForMe", exc.message, parent=self.root)
        except Exception as exc:
            self.status.set("Error")
            messagebox.showerror("CraftItForMe", str(exc), parent=self.root)
        return False

    def refresh_documents(self, select: str | None = None, load_editor: bool = True) -> None:
        self.document_list.delete(0, "end")
        documents = self.workspace.list_documents()
        for document in documents:
            marker = "*" if document["dirty"] else ""
            self.document_list.insert("end", document["id"] + marker)
        selected = select or self.workspace.state.get("selected") or (documents[0]["id"] if documents else None)
        if selected and selected in self.workspace.state["documents"]:
            self.selected = selected
            index = [item["id"] for item in documents].index(selected)
            self.document_list.selection_clear(0, "end")
            self.document_list.selection_set(index)
            if load_editor:
                self._load(selected)
        else:
            self.selected = None
            self._set_source("")

    def _select_document(self, _event=None) -> None:
        selection = self.document_list.curselection()
        if selection:
            document_id = self.document_list.get(selection[0]).rstrip("*")
            if document_id != self.selected:
                if not self._confirm_discard():
                    self.refresh_documents(select=self.selected)
                    return
                self._load(document_id)

    def _load(self, document_id: str) -> None:
        self._preview_serial += 1
        self.selected = document_id
        self.workspace.select(document_id)
        self._set_source(self.workspace.get_source(document_id))
        self.components = []
        self.component_list["values"] = []
        self.component.set(self.workspace.get_component(document_id) or "")
        self.status.set("Unsaved changes" if self.workspace.is_dirty(document_id) else "Ready")

    def _confirm_discard(self) -> bool:
        """Keep drafts recoverable; return False only when the user cancels switching."""
        if not self.selected or not self.workspace.is_dirty(self.selected):
            return True
        answer = messagebox.askyesnocancel(
            "Unsaved changes", f"{self.selected} has unsaved changes. Save before switching?",
            icon="warning", parent=self.root)
        if answer is None:
            return False
        if answer:
            return self.save()
        # No means leave the persistent draft intact; switching does not discard it.
        return True

    def open_file(self) -> None:
        if not self._confirm_discard():
            return
        file_path = filedialog.askopenfilename(parent=self.root, title="Open CraftScript document",
                                               filetypes=[("CraftScript files", "*.craft"), ("All files", "*.*")])
        if not file_path:
            return
        if self._run(lambda: self.workspace.import_file(file_path), f"Opened {Path(file_path).name}"):
            self.refresh_documents()

    def load_examples(self) -> None:
        if not self._confirm_discard():
            return
        if self._run(self.workspace.load_examples, "Examples loaded"):
            self.refresh_documents()

    def create_document(self) -> None:
        if not self._confirm_discard():
            return
        document_id = simpledialog.askstring("New document", "Document ID:", parent=self.root)
        if not document_id:
            return
        if self._run(lambda: self.workspace.create_document(document_id), "Document created"):
            self.refresh_documents()

    def delete_document(self) -> None:
        if not self.selected:
            return
        if not messagebox.askyesno("Delete document", f"Delete {self.selected}? You can undo this command.", parent=self.root):
            return
        if self._run(lambda: self.workspace.delete_document(self.selected), "Document deleted"):
            self.refresh_documents()

    def _component_selected(self, _event=None) -> None:
        if self.selected and self.component.get():
            self.workspace.set_component(self.selected, self.component.get())

    def validate(self) -> None:
        if not self.selected:
            return
        def action() -> None:
            result = self.craft.validate(self.selected, self._source())
            self.components = result["components"]
            self.component_list["values"] = [item["name"] for item in self.components]
            saved_component = self.workspace.get_component(self.selected)
            names = [item["name"] for item in self.components]
            self.component.set(saved_component if saved_component in names else (names[0] if names else ""))
            self.workspace.set_component(self.selected, self.component.get() or None)
            self._show_diagnostics(result["diagnostics"])
            if not result["valid"]:
                raise ServiceError("validation_failed", "Validation failed; see diagnostics.")
        self._run(action, "Validation passed")

    def save(self) -> bool:
        if not self.selected:
            return True
        self.workspace.set_source(self.selected, self._source())
        result = {}
        if not self._run(lambda: self.workspace.save(self.selected), "Saved"):
            return False
        self.refresh_documents(select=self.selected)
        return True

    def discard(self) -> None:
        if not self.selected:
            return
        if messagebox.askyesno("Discard changes", f"Discard unsaved changes in {self.selected}?", parent=self.root):
            self._run(lambda: self.workspace.discard_changes(self.selected), "Changes discarded")
            self.refresh_documents(select=self.selected)

    def undo(self) -> None:
        if not self.selected:
            return
        if self._run(lambda: self.workspace.undo(self.selected), "Undone"):
            self.refresh_documents(select=self.workspace.state.get("selected"))

    def redo(self) -> None:
        if not self.selected:
            return
        if self._run(lambda: self.workspace.redo(self.selected), "Redone"):
            self.refresh_documents(select=self.workspace.state.get("selected"))

    def preview(self) -> None:
        if not self.selected:
            return
        if not self.component.get():
            result = self.craft.validate(self.selected, self._source())
            self.components = result["components"]
            self.component_list["values"] = [item["name"] for item in self.components]
            if not self.components:
                self._show_diagnostics(result["diagnostics"])
                messagebox.showerror("Preview", "No valid components found. Check the diagnostics.", parent=self.root)
                return
            self.component.set(self.components[0]["name"])
            self.workspace.set_component(self.selected, self.component.get())
        source = self._source()
        document_id = self.selected
        component = self.component.get()
        self._preview_serial += 1
        serial = self._preview_serial
        self.status.set("Generating preview in background...")
        def worker() -> None:
            try:
                validation = self.craft.validate(document_id, source)
                if not validation["valid"]:
                    raise ServiceError("validation_failed", "Validation failed; see diagnostics.")
                result = self.craft.preview(document_id, component, source)
                self.root.after(0, lambda: self._preview_finished(serial, result))
            except Exception as exc:
                self.root.after(0, lambda: self._preview_failed(serial, exc))
        threading.Thread(target=worker, daemon=True).start()

    def _preview_finished(self, serial: int, result: dict) -> None:
        if serial != self._preview_serial:
            return
        self.status.set(f"Preview generated: {result['solid_count']} solid(s), {len(result['vertices'])} vertices")
        self._show_mesh(result)

    def _preview_failed(self, serial: int, exc: Exception) -> None:
        if serial != self._preview_serial:
            return
        self.status.set("Preview failed")
        self._show_diagnostics([diagnostic_dict(exc)])
        messagebox.showerror("Preview", str(diagnostic_dict(exc)), parent=self.root)

    def _show_diagnostics(self, diagnostics: list[dict]) -> None:
        self.diagnostics.configure(state="normal")
        self.diagnostics.delete("1.0", "end")
        for diagnostic in diagnostics:
            self.diagnostics.insert("end", f"{diagnostic.get('line', 1)}:{diagnostic.get('column', 1)} "
                                           f"[{diagnostic.get('category', 'application')}:{diagnostic.get('code', 'error')}] "
                                           f"{diagnostic.get('message', 'Unknown error')}\n")
        self.diagnostics.configure(state="disabled")

    def _show_mesh(self, result: dict) -> None:
        if not hasattr(self, "mesh_viewer") or self.mesh_viewer.winfo_exists() == 0:
            window = tk.Toplevel(self.root)
            window.title(f"3D Preview: {result['component']}")
            window.geometry("960x720")
            window.minsize(520, 360)
            toolbar = ttk.Frame(window, padding=4)
            toolbar.pack(fill="x")
            self.mesh_viewer = MeshViewer3D(window)
            self.mesh_viewer.pack(fill="both", expand=True)
            for label, command in [
                ("Front", lambda: self.mesh_viewer.set_view("front")),
                ("Top", lambda: self.mesh_viewer.set_view("top")),
                ("Right", lambda: self.mesh_viewer.set_view("right")),
                ("ISO", lambda: self.mesh_viewer.set_view("iso")),
                ("Fit (F)", self.mesh_viewer.fit_view),
                ("Reset (R)", self.mesh_viewer.reset_view),
            ]:
                ttk.Button(toolbar, text=label, command=command).pack(side="left", padx=2)
            ttk.Label(
                toolbar,
                text="Left drag: orbit | Right/middle drag: pan | Wheel: zoom",
            ).pack(side="left", padx=8)
            window.bind("<Escape>", lambda _event: window.destroy(), add="+")
        else:
            self.mesh_viewer.winfo_toplevel().title(f"3D Preview: {result['component']}")
        self.mesh_viewer.set_mesh(result["vertices"], result["triangles"], result.get("bounds"))
        self.mesh_viewer.canvas.focus_set()

    def reset_view(self) -> None:
        if hasattr(self, "mesh_viewer") and self.mesh_viewer.winfo_exists():
            self.mesh_viewer.reset_view()
            self.mesh_viewer.canvas.focus_set()

    def export(self, format: str) -> None:
        if not self.selected or not self.component.get():
            messagebox.showinfo("Export", "Validate the document and select a component first.", parent=self.root)
            return
        def action() -> None:
            result = self.craft.export(self.selected, self.component.get(), format)
            self.status.set(f"Exported {result['filename']}")
        self._run(action, "Exported")

    def close(self) -> None:
        self._preview_serial += 1
        geometry = self.root.geometry()
        self.workspace.set_workspace_state({**self.workspace.get_workspace_state(), "geometry": geometry})
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    DesktopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
