"""Camera and mesh-model checks independent of native rendering."""
import numpy as np
import pytest

from app.viewer3d import Camera, MeshViewer3D

pytestmark = pytest.mark.ui_model


def test_camera_reset_orbit_pan_and_zoom():
    camera = Camera(azimuth=120, elevation=50, zoom=3, pan_x=10, pan_y=-5)
    camera.reset()
    assert (camera.azimuth, camera.elevation, camera.zoom, camera.pan_x, camera.pan_y) == (35, 25, 1, 0, 0)
    camera.orbit(100, -200)
    assert camera.azimuth == pytest.approx(70)
    assert camera.elevation == -45
    camera.orbit(0, -1000)
    assert camera.elevation == -85
    camera.orbit(0, 1000)
    assert camera.elevation == 85
    camera.pan(10, 20, viewport_height=600)
    assert camera.pan_x < 0
    assert camera.pan_y > 0
    camera.zoom_by(100)
    assert camera.zoom == 20
    camera.zoom_by(1 / 10000)
    assert camera.zoom == 0.1


def test_camera_fit_uses_bounds_and_resets_pan_zoom():
    camera = Camera(pan_x=5, pan_y=6, zoom=3)
    camera.fit({"min": [0, 0, 0], "max": [10, 20, 30]}, aspect=1.5)
    assert camera.target == (5, 10, 15)
    assert camera.distance > 10
    assert camera.pan_x == camera.pan_y == 0
    assert camera.zoom == 1
    camera.fit(None)
    assert camera.distance > 10


def test_viewer_controls_are_incremental_and_bounded():
    viewer = object.__new__(MeshViewer3D)
    viewer.camera = Camera()
    viewer.reset_camera = lambda: None
    viewer.draw = lambda: None
    viewer.canvas = type("Canvas", (), {"winfo_height": lambda self: 600})()
    viewer._drag_mode = "rotate"
    viewer._last_x, viewer._last_y = 100, 100
    event = type("Event", (), {"x": 120, "y": 110, "state": 0})()
    viewer._rotate(event)
    assert viewer.camera.azimuth == pytest.approx(42)
    assert viewer.camera.elevation == pytest.approx(28.5)
    viewer.zoom_by(100)
    assert viewer.camera.zoom == 20
    viewer.camera.elevation = 100
    viewer.nudge(0, 1)
    assert viewer.camera.elevation == 85


def test_viewer_presets_and_fit():
    viewer = object.__new__(MeshViewer3D)
    viewer.camera = Camera()
    viewer.bounds = {"min": [0, 0, 0], "max": [10, 10, 10]}
    viewer.reset_camera = lambda: None
    viewer.draw = lambda: None
    viewer.canvas = type("Canvas", (), {"winfo_width": lambda self: 800, "winfo_height": lambda self: 600})()
    viewer.set_view("front")
    assert (viewer.camera.azimuth, viewer.camera.elevation) == (0, 0)
    viewer.set_view("top")
    assert viewer.camera.elevation == 85
    with pytest.raises(ValueError):
        viewer.set_view("unknown")
    viewer.camera.pan_x = 4
    viewer.fit_view()
    assert viewer.camera.pan_x == 0
    assert viewer.camera.target == (5, 5, 5)


def test_vtk_triangles_use_fixed_size_cells():
    triangles = [[0, 1, 2], [2, 1, 3]]
    flat = np.asarray(triangles, dtype=np.int64).reshape(-1)
    sizes = np.full((len(triangles), 1), 3, dtype=np.int64)
    cells = np.concatenate((sizes, flat.reshape((-1, 3))), axis=1).reshape(-1)
    assert cells.tolist() == [3, 0, 1, 2, 3, 2, 1, 3]


def test_mesh_bounds_are_derived_when_not_supplied():
    bounds = MeshViewer3D._bounds_from_vertices([[0, 1, 2], [4, -1, 8]])
    assert bounds == {"min": [0, -1, 2], "max": [4, 1, 8]}
