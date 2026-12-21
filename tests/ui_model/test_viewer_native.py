"""Native VTK integration; explicitly marked for desktop/display environments."""
import tkinter as tk

import pytest

from app.services import CraftService, WorkspaceService
from app.viewer3d import MeshViewer3D

pytestmark = [pytest.mark.viewer, pytest.mark.ui_model]


def test_gearbox_mesh_reaches_vtk_viewer(tmp_path, repository_root):
    workspace = WorkspaceService(tmp_path)
    workspace.import_file(repository_root / "examples/realistic/gearbox_assembly.craft")
    result = CraftService(workspace).preview("gearbox_assembly", "gearbox_assembly")
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"native Tk/VTK display unavailable: {exc}")
    root.withdraw()
    try:
        viewer = MeshViewer3D(root)
        viewer.set_mesh(result["vertices"], result["triangles"], result.get("bounds"))
        assert viewer._mapper.GetInput().GetNumberOfCells() == len(result["triangles"])
    finally:
        root.destroy()
