"""VTK-backed interactive 3D preview embedded in the Tk desktop UI.

VTK performs GPU rendering offscreen. Tk displays the resulting image and
provides touchpad/keyboard-friendly camera controls. No browser or HTTP server
is used. Large meshes are simplified for interactive display.
"""
from __future__ import annotations

import math
import tkinter as tk
from dataclasses import dataclass
from threading import Lock

import numpy as np
import vtk
from PIL import Image, ImageTk
from vtk.util import numpy_support


@dataclass
class Camera:
    azimuth: float = 35.0
    elevation: float = 25.0
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0

    def reset(self) -> None:
        self.azimuth = 35.0
        self.elevation = 25.0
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
        self._render_window = vtk.vtkRenderWindow()
        self._render_window.SetOffScreenRendering(1)
        self._renderer = vtk.vtkRenderer()
        self._renderer.SetBackground(0.97, 0.98, 1.0)
        self._render_window.AddRenderer(self._renderer)
        self._camera = self._renderer.GetActiveCamera()
        self._mapper = vtk.vtkPolyDataMapper()
        self._actor = vtk.vtkActor()
        self._actor.SetMapper(self._mapper)
        self._actor.GetProperty().SetColor(0.39, 0.40, 0.95)
        self._actor.GetProperty().SetInterpolationToPBR()
        self._actor.GetProperty().SetMetallic(0.25)
        self._actor.GetProperty().SetRoughness(0.4)
        self._renderer.AddActor(self._actor)
        self._renderer.AddLight(vtk.vtkLight())
        self.canvas = tk.Canvas(self, background="#f8fafc", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self._start_rotate)
        self.canvas.bind("<B1-Motion>", self._rotate)
        self.canvas.bind("<ButtonRelease-1>", lambda _event: self.draw())
        self.canvas.bind("<ButtonPress-3>", self._start_pan)
        self.canvas.bind("<B3-Motion>", self._pan)
        self.canvas.bind("<ButtonPress-2>", self._start_pan)
        self.canvas.bind("<B2-Motion>", self._pan)
        self.canvas.bind("<MouseWheel>", self._zoom)
        self.canvas.bind("<Button-4>", self._zoom)
        self.canvas.bind("<Button-5>", self._zoom)
        self.canvas.bind("<Configure>", lambda _event: self.draw())
        self.canvas.bind("<KeyPress-Left>", lambda _event: self.nudge(-1, 0))
        self.canvas.bind("<KeyPress-Right>", lambda _event: self.nudge(1, 0))
        self.canvas.bind("<KeyPress-Up>", lambda _event: self.nudge(0, 1))
        self.canvas.bind("<KeyPress-Down>", lambda _event: self.nudge(0, -1))
        self.canvas.bind("<KeyPress-plus>", lambda _event: self.zoom_by(1.15))
        self.canvas.bind("<KeyPress-minus>", lambda _event: self.zoom_by(1 / 1.15))
        self.canvas.bind("<KeyPress-r>", lambda _event: self.reset_view())
        self.canvas.bind("<KeyPress-R>", lambda _event: self.reset_view())
        self.canvas.focus_set()

    def set_mesh(self, vertices: list[list[float]], triangles: list[list[int]], bounds: dict | None = None) -> None:
        with self._lock:
            self.vertices = vertices
            self.triangles = triangles
            self.bounds = bounds
            self._update_polydata()
        self.camera.reset()
        self.reset_camera()
        self.draw()

    def _update_polydata(self) -> None:
        points = vtk.vtkPoints()
        if self.vertices:
            array = numpy_support.numpy_to_vtk(np.asarray(self.vertices, dtype=np.float32), deep=True)
            points.SetData(array)
        self._mapper.SetInputData(self._make_polydata(points))
        self._renderer.ResetCamera()
        self._renderer.ResetCameraClippingRange()

    def _make_polydata(self, points: vtk.vtkPoints) -> vtk.vtkPolyData:
        polydata = vtk.vtkPolyData()
        polydata.SetPoints(points)
        cells = vtk.vtkCellArray()
        # vtkCellArray requires each cell's size followed by its point IDs.
        # Supplying only flattened triangle IDs makes VTK interpret point IDs
        # as cell sizes, which can crash native rendering for larger meshes.
        flat = np.asarray(self.triangles, dtype=np.int64).reshape(-1)
        if flat.size:
            # VTK 9.6 fixed-size cells use connectivity only. The older
            # legacy format requires a leading size per cell; SetData(3, ...)
            # expects just the point IDs.
            ids = numpy_support.numpy_to_vtkIdTypeArray(flat, deep=True)
            cells.SetData(3, ids)
        polydata.SetPolys(cells)
        return polydata

    def reset_camera(self) -> None:
        self._renderer.ResetCamera()
        self._camera.Azimuth(self.camera.azimuth)
        self._camera.Elevation(self.camera.elevation)
        self._camera.Dolly(self.camera.zoom)
        # vtkCamera has no Pan method in this VTK version. Translate both
        # position and focal point in the camera's local X/Y plane instead.
        view_up = self._camera.GetViewUp()
        position = self._camera.GetPosition()
        focal = self._camera.GetFocalPoint()
        right = (
            view_up[1] * (position[2] - focal[2]) - view_up[2] * (position[1] - focal[1]),
            view_up[2] * (position[0] - focal[0]) - view_up[0] * (position[2] - focal[2]),
            view_up[0] * (position[1] - focal[1]) - view_up[1] * (position[0] - focal[0]),
        )
        right_length = math.sqrt(sum(component * component for component in right)) or 1.0
        right = tuple(component / right_length for component in right)
        for index in range(3):
            delta = right[index] * self.camera.pan_x + view_up[index] * self.camera.pan_y
            position_list = list(position)
            focal_list = list(focal)
            position_list[index] += delta
            focal_list[index] += delta
            self._camera.SetPosition(position_list)
            self._camera.SetFocalPoint(focal_list)
        self._renderer.ResetCameraClippingRange()

    def reset_view(self) -> None:
        self.camera.reset()
        self.reset_camera()
        self.draw()

    def nudge(self, horizontal: int, vertical: int) -> None:
        self.camera.azimuth = (self.camera.azimuth + horizontal * 10) % 360
        self.camera.elevation = max(-89, min(89, self.camera.elevation + vertical * 10))
        self.reset_camera()
        self.draw()

    def zoom_by(self, factor: float) -> None:
        self.camera.zoom = max(0.1, min(20.0, self.camera.zoom * factor))
        self.reset_camera()
        self.draw()

    def _start_rotate(self, event) -> None:
        self._last_x, self._last_y = event.x, event.y
        self.canvas.focus_set()

    def _rotate(self, event) -> None:
        dx, dy = event.x - self._last_x, event.y - self._last_y
        self._last_x, self._last_y = event.x, event.y
        self.camera.azimuth = (self.camera.azimuth + dx * 0.6) % 360
        self.camera.elevation = max(-89, min(89, self.camera.elevation + dy * 0.6))
        self.reset_camera()
        self.draw()

    def _start_pan(self, event) -> None:
        self._last_x, self._last_y = event.x, event.y

    def _pan(self, event) -> None:
        dx, dy = event.x - self._last_x, event.y - self._last_y
        self._last_x, self._last_y = event.x, event.y
        self.camera.pan_x += dx * 0.01 * self.camera.zoom
        self.camera.pan_y -= dy * 0.01 * self.camera.zoom
        self.reset_camera()
        self.draw()

    def _zoom(self, event) -> None:
        direction = 1 if getattr(event, "num", 0) == 4 or event.delta > 0 else -1
        self.zoom_by(1.15 if direction > 0 else 1 / 1.15)

    def draw(self) -> None:
        import time
        now = time.monotonic()
        if now - self._last_draw < 0.04:  # cap interactive redraw rate
            self.canvas.after(40, self.draw)
            return
        self._last_draw = now
        width = max(self.canvas.winfo_width(), 320)
        height = max(self.canvas.winfo_height(), 240)
        self._render_window.SetSize(width, height)
        self._render_window.Render()
        capture = vtk.vtkWindowToImageFilter()
        capture.SetInput(self._render_window)
        capture.SetInputBufferTypeToRGB()
        capture.ReadFrontBufferOff()
        capture.Update()
        image = capture.GetOutput()
        array = numpy_support.vtk_to_numpy(image.GetPointData().GetScalars())
        array = array.reshape((height, width, 3))[::-1]
        self._image = ImageTk.PhotoImage(Image.fromarray(array))
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self._image, anchor="nw")
        self.canvas.create_text(10, 10, anchor="nw", fill="#475569", text="Drag: rotate | Two-finger/right drag: pan | Wheel or +/-: zoom | Arrows: rotate | R: reset")