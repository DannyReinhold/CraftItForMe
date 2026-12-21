"""VTK-backed interactive 3D preview embedded in the Tk desktop UI.

The renderer is kept offscreen and its image is displayed by a Tk canvas. Camera
state is incremental: dragging changes the current orbit/pan instead of resetting
and reapplying a camera for every mouse event.
"""
from __future__ import annotations

import math
import time
import tkinter as tk
from dataclasses import dataclass
from threading import Lock

import numpy as np
import vtk
from PIL import Image, ImageTk
from vtk.util import numpy_support


@dataclass
class Camera:
    """A stable Z-up orbit camera with screen-plane panning and multiplicative zoom."""

    azimuth: float = 35.0
    elevation: float = 25.0
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0
    target: tuple[float, float, float] = (0.0, 0.0, 0.0)
    distance: float = 100.0

    def reset(self) -> None:
        self.azimuth = 35.0
        self.elevation = 25.0
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.target = (0.0, 0.0, 0.0)
        self.distance = 100.0

    def orbit(self, dx: float, dy: float, sensitivity: float = 0.35) -> None:
        self.azimuth = (self.azimuth + dx * sensitivity) % 360.0
        self.elevation = max(-85.0, min(85.0, self.elevation + dy * sensitivity))

    def pan(self, dx: float, dy: float, viewport_height: int = 600) -> None:
        """Pan in screen space; dragging moves the model with the pointer."""
        scale = self.distance / max(self.zoom, 0.01) / max(viewport_height, 1)
        self.pan_x -= dx * scale
        self.pan_y += dy * scale

    def zoom_by(self, factor: float) -> None:
        self.zoom = max(0.1, min(20.0, self.zoom * factor))

    @staticmethod
    def _cross(left: tuple[float, float, float], right: tuple[float, float, float]) -> tuple[float, float, float]:
        return (
            left[1] * right[2] - left[2] * right[1],
            left[2] * right[0] - left[0] * right[2],
            left[0] * right[1] - left[1] * right[0],
        )

    @staticmethod
    def _normalize(vector: tuple[float, float, float]) -> tuple[float, float, float]:
        length = math.sqrt(sum(component * component for component in vector))
        if length < 1e-9:
            return (1.0, 0.0, 0.0)
        return tuple(component / length for component in vector)

    def basis(self) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
        azimuth = math.radians(self.azimuth)
        elevation = math.radians(self.elevation)
        direction = (
            math.cos(elevation) * math.sin(azimuth),
            -math.cos(elevation) * math.cos(azimuth),
            math.sin(elevation),
        )
        right = self._normalize(self._cross((0.0, 0.0, 1.0), direction))
        up = self._normalize(self._cross(direction, right))
        return direction, right, up

    def focal_point(self) -> tuple[float, float, float]:
        _, right, up = self.basis()
        return tuple(
            self.target[index] + right[index] * self.pan_x + up[index] * self.pan_y
            for index in range(3)
        )

    def position(self) -> tuple[float, float, float]:
        direction, _, _ = self.basis()
        focal = self.focal_point()
        distance = self.distance / max(self.zoom, 0.01)
        return tuple(focal[index] + direction[index] * distance for index in range(3))

    def view_up(self) -> tuple[float, float, float]:
        return self.basis()[2]

    def fit(self, bounds: dict | None, aspect: float = 1.5) -> None:
        if not bounds or "min" not in bounds or "max" not in bounds:
            return
        minimum = bounds["min"]
        maximum = bounds["max"]
        center = tuple((minimum[index] + maximum[index]) / 2.0 for index in range(3))
        radius = max(
            math.sqrt(sum((maximum[index] - minimum[index]) ** 2 for index in range(3))) / 2.0,
            1e-6,
        )
        aspect = max(0.1, min(10.0, aspect))
        vertical_fov = math.radians(30.0)
        horizontal_fov = 2.0 * math.atan(math.tan(vertical_fov / 2.0) * aspect)
        fov = min(vertical_fov, horizontal_fov)
        self.target = center
        self.distance = max(radius / max(math.tan(fov / 2.0), 0.05) * 1.25, radius * 2.0)
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0


class MeshViewer3D(tk.Frame):
    def __init__(self, master: tk.Misc, **kwargs):
        super().__init__(master, **kwargs)
        self.camera = Camera()
        self.vertices: list[list[float]] = []
        self.triangles: list[list[int]] = []
        self.bounds: dict | None = None
        self._image: ImageTk.PhotoImage | None = None
        self._lock = Lock()
        self._last_x = 0
        self._last_y = 0
        self._last_draw = 0.0
        self._draw_after: str | None = None
        self._drag_mode: str | None = None
        self._has_mesh = False
        self._render_window = vtk.vtkRenderWindow()
        self._render_window.SetOffScreenRendering(1)
        self._renderer = vtk.vtkRenderer()
        self._renderer.SetBackground(0.97, 0.98, 1.0)
        self._render_window.AddRenderer(self._renderer)
        self._camera = self._renderer.GetActiveCamera()
        self._camera.SetViewAngle(30.0)
        self._mapper = vtk.vtkPolyDataMapper()
        self._actor = vtk.vtkActor()
        self._actor.SetMapper(self._mapper)
        self._actor.GetProperty().SetColor(0.39, 0.40, 0.95)
        self._actor.GetProperty().SetInterpolationToPBR()
        self._actor.GetProperty().SetMetallic(0.05)
        self._actor.GetProperty().SetRoughness(0.55)
        self._renderer.AddActor(self._actor)
        self._renderer.SetAmbient((0.25, 0.25, 0.25))
        self._renderer.SetTwoSidedLighting(True)
        light_kit = vtk.vtkLightKit()
        light_kit.SetKeyLightIntensity(1.0)
        light_kit.SetKeyToFillRatio(2.0)
        light_kit.SetKeyToHeadRatio(2.0)
        light_kit.AddLightsToRenderer(self._renderer)
        self.canvas = tk.Canvas(self, background="#f8fafc", highlightthickness=0, takefocus=1, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self._start_rotate)
        self.canvas.bind("<B1-Motion>", self._rotate)
        self.canvas.bind("<ButtonRelease-1>", self._end_drag)
        self.canvas.bind("<Shift-ButtonPress-1>", self._start_pan)
        self.canvas.bind("<Shift-B1-Motion>", self._pan)
        self.canvas.bind("<ButtonPress-3>", self._start_pan)
        self.canvas.bind("<B3-Motion>", self._pan)
        self.canvas.bind("<ButtonRelease-3>", self._end_drag)
        self.canvas.bind("<ButtonPress-2>", self._start_pan)
        self.canvas.bind("<B2-Motion>", self._pan)
        self.canvas.bind("<ButtonRelease-2>", self._end_drag)
        self.canvas.bind("<MouseWheel>", self._zoom)
        self.canvas.bind("<Button-4>", self._zoom)
        self.canvas.bind("<Button-5>", self._zoom)
        self.canvas.bind("<Configure>", lambda _event: self.draw())
        self.canvas.bind("<Enter>", lambda _event: self.canvas.focus_set())
        self._bind_keys()

    def _bind_keys(self) -> None:
        # Toplevel bindings also receive keys while the canvas has focus through
        # Tk's normal bindtag propagation, without stealing editor key bindings.
        self.master.bind("<KeyPress-Left>", lambda _event: self.nudge(-1, 0), add="+")
        self.master.bind("<KeyPress-Right>", lambda _event: self.nudge(1, 0), add="+")
        self.master.bind("<KeyPress-Up>", lambda _event: self.nudge(0, 1), add="+")
        self.master.bind("<KeyPress-Down>", lambda _event: self.nudge(0, -1), add="+")
        self.master.bind("<KeyPress-plus>", lambda _event: self.zoom_by(1.15), add="+")
        self.master.bind("<KeyPress-minus>", lambda _event: self.zoom_by(1 / 1.15), add="+")
        self.master.bind("<KeyPress-f>", lambda _event: self.fit_view(), add="+")
        self.master.bind("<KeyPress-F>", lambda _event: self.fit_view(), add="+")
        self.master.bind("<KeyPress-r>", lambda _event: self.reset_view(), add="+")
        self.master.bind("<KeyPress-R>", lambda _event: self.reset_view(), add="+")

    @staticmethod
    def _bounds_from_vertices(vertices: list[list[float]]) -> dict | None:
        if not vertices:
            return None
        array = np.asarray(vertices, dtype=float)
        return {"min": array.min(axis=0).tolist(), "max": array.max(axis=0).tolist()}

    def set_mesh(self, vertices: list[list[float]], triangles: list[list[int]], bounds: dict | None = None, fit: bool | None = None) -> None:
        with self._lock:
            first_mesh = not self._has_mesh
            self.vertices = vertices
            self.triangles = triangles
            self.bounds = bounds or self._bounds_from_vertices(vertices)
            self._update_polydata()
            self._has_mesh = bool(vertices and triangles)
        if fit is None:
            fit = first_mesh
        if fit:
            self.fit_view()
        else:
            self.reset_camera()
            self.draw()

    def _update_polydata(self) -> None:
        points = vtk.vtkPoints()
        if self.vertices:
            array = numpy_support.numpy_to_vtk(np.asarray(self.vertices, dtype=np.float32), deep=True)
            points.SetData(array)
        self._mapper.SetInputData(self._make_polydata(points))

    def _make_polydata(self, points: vtk.vtkPoints) -> vtk.vtkPolyData:
        polydata = vtk.vtkPolyData()
        polydata.SetPoints(points)
        cells = vtk.vtkCellArray()
        flat = np.asarray(self.triangles, dtype=np.int64).reshape(-1)
        if flat.size:
            ids = numpy_support.numpy_to_vtkIdTypeArray(flat, deep=True)
            cells.SetData(3, ids)
        polydata.SetPolys(cells)
        return polydata

    def _aspect_ratio(self) -> float:
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        return width / height if width > 0 and height > 0 else 1.5

    def reset_camera(self) -> None:
        """Apply current camera state without resetting the view to defaults."""
        self._camera.SetFocalPoint(self.camera.focal_point())
        self._camera.SetPosition(self.camera.position())
        self._camera.SetViewUp(self.camera.view_up())
        self._renderer.ResetCameraClippingRange()

    def fit_view(self) -> str:
        self.camera.fit(self.bounds, self._aspect_ratio())
        self.reset_camera()
        self.draw()
        return "break"

    def reset_view(self) -> str:
        self.camera.reset()
        self.fit_view()
        return "break"

    def set_view(self, name: str) -> str:
        presets = {
            "front": (0.0, 0.0),
            "top": (0.0, 85.0),
            "right": (90.0, 0.0),
            "iso": (35.0, 25.0),
        }
        if name not in presets:
            raise ValueError(f"Unknown preview view: {name}")
        self.camera.azimuth, self.camera.elevation = presets[name]
        self.fit_view()
        return "break"

    def nudge(self, horizontal: int, vertical: int) -> str:
        self.camera.orbit(horizontal * 10.0, vertical * 10.0, sensitivity=1.0)
        self.reset_camera()
        self.draw()
        return "break"

    def zoom_by(self, factor: float) -> str:
        self.camera.zoom_by(factor)
        self.reset_camera()
        self.draw()
        return "break"

    def _start_rotate(self, event) -> str:
        self._drag_mode = "rotate"
        self._last_x, self._last_y = event.x, event.y
        self.canvas.focus_set()
        self.canvas.configure(cursor="fleur")
        return "break"

    def _start_pan(self, event) -> str:
        self._drag_mode = "pan"
        self._last_x, self._last_y = event.x, event.y
        self.canvas.focus_set()
        self.canvas.configure(cursor="size_all")
        return "break"

    def _end_drag(self, _event=None) -> str:
        self._drag_mode = None
        self.canvas.configure(cursor="crosshair")
        return "break"

    def _rotate(self, event) -> str:
        if self._drag_mode != "rotate":
            return "break"
        if getattr(event, "state", 0) & 0x0001:
            return self._pan(event)
        dx, dy = event.x - self._last_x, event.y - self._last_y
        self._last_x, self._last_y = event.x, event.y
        self.camera.orbit(dx, dy)
        self.reset_camera()
        self.draw()
        return "break"

    def _pan(self, event) -> str:
        if self._drag_mode not in {"pan", "rotate"}:
            return "break"
        dx, dy = event.x - self._last_x, event.y - self._last_y
        self._last_x, self._last_y = event.x, event.y
        self.camera.pan(dx, dy, self.canvas.winfo_height())
        self.reset_camera()
        self.draw()
        return "break"

    def _zoom(self, event) -> str:
        delta = getattr(event, "delta", 0)
        number = getattr(event, "num", 0)
        if number == 4 or delta > 0:
            factor = 1.15
        elif number == 5 or delta < 0:
            factor = 1 / 1.15
        else:
            return "break"
        return self.zoom_by(factor)

    def draw(self) -> None:
        """Render immediately or coalesce mouse events into one pending redraw."""
        try:
            if not self.canvas.winfo_exists():
                return
        except tk.TclError:
            return
        now = time.monotonic()
        if now - self._last_draw < 0.016:
            if self._draw_after is None:
                self._draw_after = self.canvas.after(16, self._draw_now)
            return
        self._render()

    def _draw_now(self) -> None:
        self._draw_after = None
        self._render()

    def _render(self) -> None:
        try:
            if not self.canvas.winfo_exists():
                return
            width = max(self.canvas.winfo_width(), 1)
            height = max(self.canvas.winfo_height(), 1)
            self._last_draw = time.monotonic()
            self._render_window.SetSize(width, height)
            self._render_window.Render()
            capture = vtk.vtkWindowToImageFilter()
            capture.SetInput(self._render_window)
            capture.SetInputBufferTypeToRGB()
            capture.ReadFrontBufferOff()
            capture.Update()
            image = capture.GetOutput()
            image_width, image_height, _ = image.GetDimensions()
            array = numpy_support.vtk_to_numpy(image.GetPointData().GetScalars())
            array = array.reshape((image_height, image_width, 3))[::-1]
            self._image = ImageTk.PhotoImage(Image.fromarray(array))
            self.canvas.delete("all")
            self.canvas.create_image(0, 0, image=self._image, anchor="nw", tags="mesh")
            self.canvas.create_text(
                10, 10, anchor="nw", fill="#475569", tags="help",
                text="Left drag: orbit | Right/middle drag: pan | Wheel: zoom | F: fit | R: reset",
            )
        except tk.TclError:
            # The preview window may close while a redraw is pending.
            self._draw_after = None

    # Backwards-compatible name used by older integrations.
    def reset_view_camera(self) -> None:
        self.reset_camera()
