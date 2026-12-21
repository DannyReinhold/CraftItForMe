"""CadQuery backend for the CraftScript reference evaluator."""
from __future__ import annotations

import math
from typing import Any

import cadquery as cq

from craftscript import CraftError, Value, Quantity, ComponentRef, Occurrence


class CadQueryBackend:
    def __init__(self, validate_results: bool = True):
        self.validate_results = validate_results
        self.cq = cq
        self._call_cache: dict[tuple, Any] = {}

    def call(self, operation: str, args: dict[str, Value], evaluator, env, doc) -> Value:
        key = (operation, repr(sorted((name, repr(value)) for name, value in args.items())))
        if key in self._call_cache:
            return self._call_cache[key]
        method = getattr(self, operation, None)
        if method is None:
            raise CraftError(f"unsupported geometry operation {operation}")
        result = method(args, evaluator, env, doc)
        self._call_cache[key] = result
        return result

    def shape(self, value: Value):
        if value.kind != "shape":
            raise CraftError(f"expected Shape, got {value.kind}")
        return value.data

    def shapes(self, value: Value) -> list:
        if value.kind != "list":
            raise CraftError("expected list of Shape")
        return [self.shape(item) for item in value.data]

    def q(self, value: Value, dimension: str, evaluator) -> float:
        return evaluator.quantity(value, dimension).value

    def vec(self, value: Value, evaluator, dimension: str = "length", size: int = 3) -> tuple[float, ...]:
        return tuple(item.value for item in evaluator.vector(value, size, dimension))

    def require(self, operation: str, args: dict[str, Value], required: set[str], optional: set[str] = set()) -> None:
        missing = required - set(args)
        unknown = set(args) - required - optional
        if missing:
            raise CraftError(f"{operation}: missing arguments {sorted(missing)}")
        if unknown:
            raise CraftError(f"{operation}: unknown arguments {sorted(unknown)}")

    def result(self, shape) -> Value:
        if shape is None:
            raise CraftError("geometry operation returned no shape")
        if self.validate_results:
            if hasattr(shape, "isValid") and not shape.isValid():
                raise CraftError("geometry operation produced an invalid B-rep")
            if hasattr(shape, "Solids") and len(shape.Solids()) == 0:
                raise CraftError("geometry operation produced no solid")
        return Value("shape", shape)
    def box(self, args, evaluator, env, doc):
        self.require("box", args, {"size"})
        sx, sy, sz = self.vec(args["size"], evaluator)
        if min(sx, sy, sz) <= 0:
            raise CraftError("box dimensions must be positive")
        return self.result(cq.Workplane("XY").box(sx, sy, sz).val())

    def cylinder(self, args, evaluator, env, doc):
        self.require("cylinder", args, {"radius", "height"})
        radius = self.q(args["radius"], "length", evaluator)
        height = self.q(args["height"], "length", evaluator)
        if radius <= 0 or height <= 0:
            raise CraftError("cylinder dimensions must be positive")
        return self.result(cq.Workplane("XY").cylinder(height, radius).val())

    def sphere(self, args, evaluator, env, doc):
        self.require("sphere", args, {"radius"})
        radius = self.q(args["radius"], "length", evaluator)
        if radius <= 0:
            raise CraftError("sphere radius must be positive")
        return self.result(cq.Workplane("XY").sphere(radius).val())

    def polygon(self, args, evaluator, env, doc):
        self.require("polygon", args, {"sides", "circumradius", "height"})
        sides = int(self.q(args["sides"], "integer", evaluator))
        radius = self.q(args["circumradius"], "length", evaluator)
        height = self.q(args["height"], "length", evaluator)
        if sides < 3 or radius <= 0 or height <= 0:
            raise CraftError("polygon requires sides >= 3 and positive dimensions")
        points = [(radius * math.cos(2 * math.pi * i / sides), radius * math.sin(2 * math.pi * i / sides)) for i in range(sides)]
        return self.result(cq.Workplane("XY").polyline(points).close().extrude(height / 2, both=True).val())

    def cone(self, args, evaluator, env, doc):
        self.require("cone", args, {"radius1", "radius2", "height"})
        r1 = self.q(args["radius1"], "length", evaluator)
        r2 = self.q(args["radius2"], "length", evaluator)
        height = self.q(args["height"], "length", evaluator)
        if min(r1, r2, height) <= 0:
            raise CraftError("cone dimensions must be positive")
        solid = cq.Solid.makeCone(r1, r2, height, cq.Vector(0, 0, -height / 2), cq.Vector(0, 0, 1))
        return self.result(solid)

    def hole(self, args, evaluator, env, doc):
        self.require("hole", args, {"diameter", "depth"}, {"axis"})
        diameter = self.q(args["diameter"], "length", evaluator)
        depth = self.q(args["depth"], "length", evaluator)
        if diameter <= 0 or depth <= 0:
            raise CraftError("hole dimensions must be positive")
        axis = self.vec(args.get("axis", Value("vector", [Value("quantity", Quantity(0)), Value("quantity", Quantity(0)), Value("quantity", Quantity(1))])), evaluator, "scalar")
        length = math.sqrt(sum(component * component for component in axis))
        if length == 0:
            raise CraftError("hole axis must be nonzero")
        direction = cq.Vector(*(component / length for component in axis))
        solid = cq.Solid.makeCylinder(diameter / 2, depth, cq.Vector(0, 0, 0) - direction * (depth / 2), direction)
        return self.result(solid)

    def translate(self, args, evaluator, env, doc):
        self.require("translate", args, {"shape", "by"})
        shape = self.shape(args["shape"])
        offset = self.vec(args["by"], evaluator)
        return self.result(shape.translate(cq.Vector(*offset)))

    def rotate(self, args, evaluator, env, doc):
        self.require("rotate", args, {"shape", "axis", "angle"})
        shape = self.shape(args["shape"])
        axis = self.vec(args["axis"], evaluator, "scalar")
        angle = self.q(args["angle"], "angle", evaluator)
        length = math.sqrt(sum(component * component for component in axis))
        if length == 0:
            raise CraftError("rotation axis must be nonzero")
        return self.result(shape.rotate(cq.Vector(0, 0, 0), cq.Vector(*(component / length for component in axis)), angle))

    def union(self, args, evaluator, env, doc):
        self.require("union", args, {"shapes"})
        shapes = self.shapes(args["shapes"])
        if not shapes:
            raise CraftError("union requires at least one shape")
        result = shapes[0]
        for shape in shapes[1:]:
            result = result.fuse(shape)
        return self.result(result)

    def subtract(self, args, evaluator, env, doc):
        self.require("subtract", args, {"base", "tools"})
        result = self.shape(args["base"])
        tools = self.shapes(args["tools"])
        if not tools:
            raise CraftError("subtract requires at least one tool")
        for tool in tools:
            result = result.cut(tool)
        return self.result(result)

    def intersect(self, args, evaluator, env, doc):
        self.require("intersect", args, {"shapes"})
        shapes = self.shapes(args["shapes"])
        if not shapes:
            raise CraftError("intersect requires at least one shape")
        result = shapes[0]
        for shape in shapes[1:]:
            result = result.intersect(shape)
        return self.result(result)
    def profile(self, args, evaluator, env, doc):
        self.require("profile", args, {"points", "plane"}, {"closed"})
        points = args["points"]
        if points.kind != "list" or len(points.data) < 3:
            raise CraftError("profile requires at least three points")
        plane = args["plane"]
        if plane.kind != "enum" or plane.data not in {"xy", "xz", "yz"}:
            raise CraftError("profile plane must be xy, xz, or yz")
        closed = args.get("closed", Value("quantity", Quantity(1, "boolean")))
        if not evaluator.boolean(closed):
            raise CraftError("CraftScript 0.3 profiles must be closed")
        coordinates = [self.vec(point, evaluator, "length", 2) for point in points.data]
        if coordinates[0] != coordinates[-1]:
            coordinates.append(coordinates[0])
        for index, point in enumerate(coordinates[:-1]):
            if point == coordinates[index + 1]:
                raise CraftError("profile contains a zero-length edge")
        for i in range(len(coordinates) - 1):
            a, b = coordinates[i], coordinates[i + 1]
            for j in range(i + 1, len(coordinates) - 1):
                if j == i or j == i + 1 or (i == 0 and j == len(coordinates) - 2):
                    continue
                c, d = coordinates[j], coordinates[j + 1]
                if self.segments_intersect(a, b, c, d):
                    raise CraftError("profile is self-intersecting")
        area = sum(coordinates[i][0] * coordinates[i + 1][1] - coordinates[i + 1][0] * coordinates[i][1] for i in range(len(coordinates) - 1)) / 2
        if abs(area) < 1e-9:
            raise CraftError("profile area must be nonzero")
        return Value("profile", (coordinates, plane.data))

    def segments_intersect(self, a, b, c, d):
        def orient(p, q, r):
            return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        o1, o2 = orient(a, b, c), orient(a, b, d)
        o3, o4 = orient(c, d, a), orient(c, d, b)
        return (o1 * o2 < 0) and (o3 * o4 < 0)

    def profile_face(self, profile_value: Value):
        if profile_value.kind != "profile":
            raise CraftError("expected Profile")
        coordinates, plane = profile_value.data
        points = []
        for u, v in coordinates:
            point = {"xy": (u, v, 0), "xz": (u, 0, v), "yz": (0, u, v)}[plane]
            points.append(cq.Vector(*point))
        wire = cq.Wire.makePolygon(points)
        return cq.Face.makeFromWires(wire), plane

    def extrude(self, args, evaluator, env, doc):
        self.require("extrude", args, {"profile", "depth"}, {"centered"})
        face, plane = self.profile_face(args["profile"])
        depth = self.q(args["depth"], "length", evaluator)
        if depth <= 0:
            raise CraftError("extrude depth must be positive")
        centered = evaluator.boolean(args.get("centered", Value("quantity", Quantity(0, "boolean"))))
        normal = {"xy": cq.Vector(0, 0, 1), "xz": cq.Vector(0, -1, 0), "yz": cq.Vector(1, 0, 0)}[plane]
        if centered:
            face = face.translate(normal * (-depth / 2))
        return self.result(cq.Solid.extrudeLinear(face, normal * depth))

    def revolve(self, args, evaluator, env, doc):
        self.require("revolve", args, {"profile", "axis"}, {"angle"})
        face, plane = self.profile_face(args["profile"])
        axis = self.vec(args["axis"], evaluator, "scalar")
        angle = self.q(args.get("angle", Value("quantity", Quantity(360, "angle"))), "angle", evaluator)
        length = math.sqrt(sum(component * component for component in axis))
        if length == 0:
            raise CraftError("revolve axis must be nonzero")
        direction = cq.Vector(*(component / length for component in axis))
        return self.result(cq.Solid.revolve(face, 0, angle, cq.Vector(0, 0, 0), direction))

    def fillet(self, args, evaluator, env, doc):
        self.require("fillet", args, {"shape", "radius"})
        shape = self.shape(args["shape"])
        radius = self.q(args["radius"], "length", evaluator)
        if radius <= 0:
            raise CraftError("fillet radius must be positive")
        try:
            return self.result(shape.fillet(radius, shape.Edges()))
        except Exception as exc:
            raise CraftError(f"fillet failed: {exc}")

    def chamfer(self, args, evaluator, env, doc):
        self.require("chamfer", args, {"shape", "size"})
        shape = self.shape(args["shape"])
        size = self.q(args["size"], "length", evaluator)
        if size <= 0:
            raise CraftError("chamfer size must be positive")
        try:
            return self.result(shape.chamfer(size, None, shape.Edges()))
        except Exception as exc:
            raise CraftError(f"chamfer failed: {exc}")

    def geometry(self, args, evaluator, env, doc):
        self.require("geometry", args, {"of"})
        reference = args["of"]
        if reference.kind != "component_ref":
            raise CraftError("geometry of must be a component reference")
        evaluated = evaluator.evaluate_component(reference.data)
        if evaluated.component.kind != "Part":
            raise CraftError("geometry can only evaluate a Part")
        return evaluated.output
    def thread(self, args, evaluator, env, doc):
        self.require("thread", args, {"nominal_diameter", "pitch", "length", "standard", "hand", "internal", "tolerance", "runout"})
        diameter = self.q(args["nominal_diameter"], "length", evaluator)
        pitch = self.q(args["pitch"], "length", evaluator)
        length = self.q(args["length"], "length", evaluator)
        runout = self.q(args["runout"], "length", evaluator)
        standard = self.enum(args["standard"], {"iso_metric", "iso_metric_fine", "unified_unc", "unified_unf"})
        hand = self.enum(args["hand"], {"right", "left"})
        internal = evaluator.boolean(args["internal"])
        tolerance = args["tolerance"]
        if tolerance.kind != "string":
            raise CraftError("thread tolerance must be a string")
        if min(diameter, pitch, length) <= 0 or runout < 0:
            raise CraftError("thread dimensions are invalid")
        if standard not in {"iso_metric", "iso_metric_fine"}:
            raise CraftError("this reference backend implements ISO metric threads only")
        # The reference backend models the basic ISO 60-degree form. It does
        # not claim to apply ISO tolerance-grade deviations: callers must not
        # interpret a tolerance string as a certified manufactured thread.
        if tolerance.data not in {"6g", "6H"}:
            raise CraftError("reference backend accepts only the documented 6g/6H examples")
        major_radius = diameter / 2
        # ISO general-purpose metric thread: H = sqrt(3)/2*P. External basic
        # minor diameter is D - 2*(5H/8), internal basic minor diameter is
        # D - 2*(3H/4). These are diametral formulas, not radial constants.
        h = math.sqrt(3) * pitch / 2
        minor_diameter = diameter - (1.25 * h if not internal else 1.5 * h)
        minor_radius = minor_diameter / 2
        if minor_radius <= 0:
            raise CraftError("thread minor diameter must be positive")
        height = length + 2 * runout
        helix = cq.Wire.makeHelix(
            pitch, height, major_radius,
            cq.Vector(0, 0, -height / 2), cq.Vector(0, 0, 1),
            lefthand=(hand == "left"),
        )
        # A 60-degree V ridge with a small root overlap for a robust Boolean.
        # The axial half-width is P/4 at the root, giving a 60-degree included
        # angle when the radial height is H/2; the crest is truncated slightly
        # to avoid a knife edge and to represent a practical basic form.
        root_radius = minor_radius - 0.08 * pitch
        crest_radius = major_radius - 0.05 * pitch
        radial_height = crest_radius - root_radius
        half_width = radial_height / math.sqrt(3)
        profile = (cq.Workplane("XZ")
                   .moveTo(root_radius, -height / 2 - half_width)
                   .lineTo(crest_radius, -height / 2)
                   .lineTo(root_radius, -height / 2 + half_width)
                   .close())
        ridge = profile.sweep(helix, isFrenet=False).val()
        if internal:
            inner = cq.Solid.makeCylinder(minor_radius, height, cq.Vector(0, 0, -height / 2), cq.Vector(0, 0, 1))
            return self.result(inner.fuse(ridge, tol=1e-6).clean())
        core = cq.Solid.makeCylinder(minor_radius, length, cq.Vector(0, 0, -length / 2), cq.Vector(0, 0, 1))
        return self.result(core.fuse(ridge, tol=1e-6).clean())

    def enum(self, value: Value, allowed: set[str]) -> str:
        if value.kind != "enum" or value.data not in allowed:
            raise CraftError(f"expected one of {sorted(allowed)}")
        return value.data

    def gear(self, args, evaluator, env, doc):
        self.require("gear", args, {"module", "teeth", "thickness", "pressure_angle"}, {"helix_angle"})
        module = self.q(args["module"], "length", evaluator)
        teeth = int(self.q(args["teeth"], "integer", evaluator))
        thickness = self.q(args["thickness"], "length", evaluator)
        pressure_angle = self.q(args["pressure_angle"], "angle", evaluator)
        helix_angle = self.q(args.get("helix_angle", Value("quantity", Quantity(0, "angle"))), "angle", evaluator)
        if module <= 0 or teeth < 3 or thickness <= 0:
            raise CraftError("gear module, teeth, and thickness must be positive")
        if helix_angle != 0:
            raise CraftError("this reference backend currently implements spur gears only")
        pitch_radius = module * teeth / 2
        outside_radius = module * (teeth + 2) / 2
        root_radius = module * (teeth - 2.5) / 2
        base_radius = pitch_radius * math.cos(math.radians(pressure_angle))
        if root_radius <= 0 or base_radius >= outside_radius:
            raise CraftError("gear radii are invalid")
        tooth_pitch = 2 * math.pi / teeth
        half_tooth = math.pi / (2 * teeth)
        pitch_alpha = math.acos(min(1, base_radius / pitch_radius))
        pitch_involute = math.tan(pitch_alpha) - pitch_alpha
        start_radius = max(base_radius, root_radius)
        steps = 12 if teeth <= 64 else 8
        outline = []
        for tooth_index in range(teeth):
            center = tooth_index * tooth_pitch
            right = []
            for i in range(steps + 1):
                radius = start_radius + (outside_radius - start_radius) * i / steps
                alpha = math.acos(min(1, base_radius / radius))
                involute = math.tan(alpha) - alpha
                angle = center - half_tooth - pitch_involute + involute
                right.append((radius * math.cos(angle), radius * math.sin(angle)))
            left = [(x, -y) for x, y in reversed(right)]
            left = [(x * math.cos(2 * center) - y * math.sin(2 * center), x * math.sin(2 * center) + y * math.cos(2 * center)) for x, y in left]
            root_left = (root_radius * 0.96 * math.cos(center - half_tooth - pitch_involute), root_radius * 0.96 * math.sin(center - half_tooth - pitch_involute))
            root_right = (root_radius * 0.96 * math.cos(center + half_tooth + pitch_involute), root_radius * 0.96 * math.sin(center + half_tooth + pitch_involute))
            outline.extend([root_left] + right + left + [root_right])
        clean = []
        for point in outline:
            if not clean or math.dist(point, clean[-1]) > 1e-8:
                clean.append(point)
        gear = cq.Workplane("XY").polyline(clean).close().extrude(thickness / 2, both=True).val()
        return self.result(gear)