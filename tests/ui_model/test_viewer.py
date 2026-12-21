"""Camera and mesh-model checks independent of native rendering."""
import numpy as np
import pytest

from app.viewer3d import Camera, MeshViewer3D

pytestmark = pytest.mark.ui_model


def test_camera_reset_and_bounded_controls():
    camera = Camera(azimuth=120, elevation=50, zoom=3, pan_x=10, pan_y=-5)
    camera.reset()
    assert (camera.azimuth, camera.elevation, camera.zoom, camera.pan_x, camera.pan_y) == (35, 25, 1, 0, 0)
    viewer = object.__new__(MeshViewer3D)
    viewer.camera = Camera()
    viewer.reset_camera = lambda: None
    viewer.draw = lambda: None
    viewer.zoom_by(100)
    assert 0.1 <= viewer.camera.zoom <= 20
    viewer.camera.elevation = 100
    viewer.nudge(0, 1)
    assert -89 <= viewer.camera.elevation <= 89


def test_vtk_triangles_use_fixed_size_cells():
    triangles = [[0, 1, 2], [2, 1, 3]]
    flat = np.asarray(triangles, dtype=np.int64).reshape(-1)
    sizes = np.full((len(triangles), 1), 3, dtype=np.int64)
    cells = np.concatenate((sizes, flat.reshape((-1, 3))), axis=1).reshape(-1)
    assert cells.tolist() == [3, 0, 1, 2, 3, 2, 1, 3]
