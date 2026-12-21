"""Native VTK integration; explicitly marked for desktop/display environments."""
import tkinter as tk

import pytest

from app.desktop import DesktopApp
from app.services import CraftService, WorkspaceService
from app.viewer3d import MeshViewer3D

pytestmark = [pytest.mark.viewer, pytest.mark.ui_model]


def test_gearbox_mesh_and_camera_controls_reach_vtk(tmp_path, repository_root):
    workspace = WorkspaceService(tmp_path)
    workspace.import_file(repository_root / "examples/realistic/gearbox_assembly.craft")
    result = CraftService(workspace).preview("gearbox_assembly", "gearbox_assembly")
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"native Tk/VTK display unavailable: {exc}")
    root.withdraw()
    try:
        app = object.__new__(DesktopApp)
        app.root = root
        app._show_mesh(result)
        viewer = app.mesh_viewer
        assert viewer._mapper.GetInput().GetNumberOfCells() == len(result["triangles"])
        fitted_target = viewer.camera.target
        assert viewer._camera.GetFocalPoint() == pytest.approx(fitted_target, abs=1e-4)
        initial_position = viewer._camera.GetPosition()
        viewer.camera.orbit(50, 10)
        viewer.reset_camera()
        assert viewer._camera.GetPosition() != initial_position
        viewer.camera.pan(20, 10, 600)
        viewer.reset_camera()
        assert viewer._camera.GetFocalPoint() != fitted_target
        viewer.zoom_by(2)
        viewer.reset_camera()
        assert viewer.camera.zoom == 2
        viewer.fit_view()
        assert viewer.camera.pan_x == viewer.camera.pan_y == 0
        viewer.reset_view()
        assert (viewer.camera.azimuth, viewer.camera.elevation, viewer.camera.zoom) == (35, 25, 1)
    finally:
        root.destroy()



def test_preview_has_soft_three_point_lighting(tmp_path):
    root = __import__("tkinter").Tk()
    root.withdraw()
    try:
        from app.viewer3d import MeshViewer3D
        viewer = MeshViewer3D(root)
        assert viewer._renderer.GetLights().GetNumberOfItems() >= 3
        assert viewer._renderer.GetAmbient() == (0.25, 0.25, 0.25)
        assert viewer._actor.GetProperty().GetMetallic() < 0.1
    finally:
        root.destroy()
