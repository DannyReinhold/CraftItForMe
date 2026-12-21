from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.viewer3d import Camera


def test_camera_reset():
    camera = Camera(azimuth=120, elevation=50, zoom=3, pan_x=10, pan_y=-5)
    camera.reset()
    assert camera.azimuth == 35
    assert camera.elevation == 25
    assert camera.zoom == 1
    assert camera.pan_x == 0
    assert camera.pan_y == 0


def test_camera_controls_are_bounded():
    from app.viewer3d import MeshViewer3D
    viewer = object.__new__(MeshViewer3D)
    viewer.camera = Camera()
    viewer.reset_camera = lambda: None
    viewer.draw = lambda: None
    viewer.zoom_by(100)
    assert 0.1 <= viewer.camera.zoom <= 20
    viewer.camera.elevation = 100
    viewer.nudge(0, 1)
    assert -89 <= viewer.camera.elevation <= 89


def test_viewer_module_has_vtk_controls():
    from app.viewer3d import MeshViewer3D
    assert hasattr(MeshViewer3D, "nudge")
    assert hasattr(MeshViewer3D, "zoom_by")
    assert hasattr(MeshViewer3D, "reset_view")

def test_vtk_triangles_include_cell_sizes():
    import numpy as np
    triangles = [[0, 1, 2], [2, 1, 3]]
    flat = np.asarray(triangles, dtype=np.int64).reshape(-1)
    sizes = np.full((len(triangles), 1), 3, dtype=np.int64)
    cells_data = np.concatenate((sizes, flat.reshape((-1, 3))), axis=1).reshape(-1)
    assert cells_data.tolist() == [3, 0, 1, 2, 3, 2, 1, 3]


def test_gearbox_mesh_reaches_vtk_viewer():
    import tempfile
    import tkinter as tk
    from app.services import WorkspaceService, CraftService
    from app.viewer3d import MeshViewer3D
    root_path = Path(__file__).resolve().parent.parent
    workspace = WorkspaceService(Path(tempfile.mkdtemp()))
    workspace.import_file(root_path / "examples/realistic/gearbox_assembly.craft")
    service = CraftService(workspace)
    result = service.preview("gearbox_assembly", "gearbox_assembly")
    root = tk.Tk()
    root.withdraw()
    try:
        viewer = MeshViewer3D(root)
        viewer.set_mesh(result["vertices"], result["triangles"], result.get("bounds"))
        assert viewer._mapper.GetInput().GetNumberOfCells() == len(result["triangles"])
    finally:
        root.destroy()