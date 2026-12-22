"""ISO helical thread geometry adapted from cq_warehouse.

Source: https://github.com/gumyr/cq_warehouse (Apache-2.0).
The face/shell construction is kept intact because it is substantially more
reliable in OpenCascade than a long profile sweep.
"""
from warnings import warn
from typing import Literal, Optional, Tuple, List
from math import sin, cos, tan, radians, pi
import cadquery as cq
from cadquery import Solid, Compound
from OCP.TopoDS import TopoDS_Shape

MM = 1
IN = 25.4 * MM

class Thread(Solid):
    """Helical thread

    The most general thread class used to build all of the other threads.
    Creates right or left hand helical thread with the given
    root and apex radii.

    Args:
        apex_radius: Radius at the narrow tip of the thread.
        apex_width: Radius at the wide base of the thread.
        root_radius: Radius at the wide base of the thread.
        root_width: Thread base width.
        pitch: Length of 360Â° of thread rotation.
        length: End to end length of the thread.
        apex_offset: Asymmetric thread apex offset from center. Defaults to 0.0.
        hand: Twist direction. Defaults to "right".
        taper_angle: Cone angle for tapered thread. Defaults to None.
        end_finishes: Profile of each end, one of:

            "raw"
                unfinished which typically results in the thread
                extended below z=0 or above z=length
            "fade"
                the thread height drops to zero over 90Â° of arc
                (or 1/4 pitch)
            "square"
                clipped by the z=0 or z=length plane
            "chamfer"
                conical ends which facilitates alignment of a bolt
                into a nut

            Defaults to ("raw","raw").
        simple: Stop at thread calculation, don't create thread. Defaults to False.

    Raises:
        ValueError: if end_finishes not in ["raw", "square", "fade", "chamfer"]:
    """

    def fade_helix(
        self, t: float, apex: bool, vertical_displacement: float
    ) -> Tuple[float, float, float]:
        """A helical function used to create the faded tips of threads that spirals
        self.tooth_height in self.pitch/4"""
        if self.external:
            radius = (
                self.apex_radius - sin(t * pi / 2) * self.tooth_height
                if apex
                else self.root_radius
            )
        else:
            radius = (
                self.apex_radius + sin(t * pi / 2) * self.tooth_height
                if apex
                else self.root_radius
            )

        z_pos = t * self.pitch / 4 + t * vertical_displacement
        x_pos = radius * cos(t * pi / 2)
        y_pos = radius * sin(t * pi / 2)
        return (x_pos, y_pos, z_pos)

    @property
    def cq_object(self):
        """A cadquery Solid thread as defined by class attributes"""
        warn("cq_object will be deprecated.", DeprecationWarning, stacklevel=2)
        return Solid(self.wrapped)

    def __init__(
        self,
        apex_radius: float,
        apex_width: float,
        root_radius: float,
        root_width: float,
        pitch: float,
        length: float,
        apex_offset: float = 0.0,
        hand: Literal["right", "left"] = "right",
        taper_angle: Optional[float] = None,
        end_finishes: Tuple[
            Literal["raw", "square", "fade", "chamfer"],
            Literal["raw", "square", "fade", "chamfer"],
        ] = ("raw", "raw"),
        simple: bool = False,
    ):
        """Store the parameters and create the thread object"""
        for finish in end_finishes:
            if finish not in ["raw", "square", "fade", "chamfer"]:
                raise ValueError(
                    'end_finishes invalid, must be tuple() of "raw, square, taper, or chamfer"'
                )
        self.external = apex_radius > root_radius
        self.apex_radius = apex_radius
        self.apex_width = apex_width
        # Unfortunately, when creating "fade" ends inaccuracies in parametric curve calculations
        # can result in a gap which causes the OCCT core to fail when combining with other
        # object (like the core of the thread). To avoid this, subtract (or add) a fudge factor
        # to the root radius to make it small enough to intersect the given radii.
        self.root_radius = root_radius - (0.001 if self.external else -0.001)
        self.root_width = root_width
        self.pitch = pitch
        self.length = length
        self.apex_offset = apex_offset
        self.right_hand = hand == "right"
        self.end_finishes = end_finishes
        self.tooth_height = abs(self.apex_radius - self.root_radius)
        self.taper = 360 if taper_angle is None else taper_angle
        self.simple = simple

        if not simple:
            # Create base cylindrical thread
            number_faded_ends = self.end_finishes.count("fade")
            cylindrical_thread_length = self.length + self.pitch * (
                1 - 1 * number_faded_ends
            )
            if self.end_finishes[0] == "fade":
                cylindrical_thread_displacement = self.pitch / 2
            else:
                cylindrical_thread_displacement = -self.pitch / 2

            # Either create a cylindrical thread for further processing
            # or create a cylindrical thread segment with faded ends
            if number_faded_ends == 0:
                cq_object = self.make_thread_solid(cylindrical_thread_length).translate(
                    (0, 0, cylindrical_thread_displacement)
                )
            else:
                cq_object = self.make_thread_with_faded_ends(
                    number_faded_ends,
                    cylindrical_thread_length,
                    cylindrical_thread_displacement,
                )

            # Square off ends if requested
            cq_object = self.square_off_ends(cq_object)
            # Chamfer ends if requested
            cq_object = self.chamfer_ends(cq_object)
            if isinstance(cq_object, Compound) and len(cq_object.Solids()) == 1:
                super().__init__(cq_object.Solids()[0].wrapped)
            else:
                super().__init__(cq_object.wrapped)
        else:
            # Initialize with a valid shape then nullify
            super().__init__(Solid.makeBox(1, 1, 1).wrapped)
            self.wrapped = TopoDS_Shape()

    def make_thread_with_faded_ends(
        self,
        number_faded_ends,
        cylindrical_thread_length,
        cylindrical_thread_displacement,
    ):
        """Build the thread object from cylindrical thread faces and
        faded ends faces"""
        (thread_faces, end_faces) = self.make_thread_faces(cylindrical_thread_length)

        # Need to operate on each face below
        thread_faces = [
            f.translate((0, 0, cylindrical_thread_displacement)) for f in thread_faces
        ]
        end_faces = [
            f.translate((0, 0, cylindrical_thread_displacement)) for f in end_faces
        ]
        cylindrical_thread_angle = (
            (360 if self.right_hand else -360) * cylindrical_thread_length / self.pitch
        )
        (fade_faces, _fade_ends) = self.make_thread_faces(
            self.pitch / 4, fade_helix=True
        )
        if not self.right_hand:
            fade_faces = [f.mirror("XZ") for f in fade_faces]

        if self.end_finishes[0] == "fade":
            # If the thread is asymmetric the bottom fade end needs to be recreated as
            # no amount of flipping or rotating can generate the shape
            if self.apex_offset != 0:
                (fade_faces_bottom, _fade_ends) = self.make_thread_faces(
                    self.pitch / 4, fade_helix=True, asymmetric_flip=True
                )
                if not self.right_hand:
                    fade_faces_bottom = [f.mirror("XZ") for f in fade_faces_bottom]
            else:
                fade_faces_bottom = fade_faces
            fade_faces_bottom = [
                f.mirror("XZ").mirror("XY").translate(cq.Vector(0, 0, self.pitch / 2))
                for f in fade_faces_bottom
            ]
        if self.end_finishes[1] == "fade":
            fade_faces_top = [
                f.translate(
                    cq.Vector(
                        0,
                        0,
                        cylindrical_thread_length + cylindrical_thread_displacement,
                    )
                ).rotate((0, 0, 0), (0, 0, 1), cylindrical_thread_angle)
                for f in fade_faces
            ]
        if number_faded_ends == 2:
            thread_shell = cq.Shell.makeShell(
                thread_faces + fade_faces_bottom + fade_faces_top
            )
        elif self.end_finishes[0] == "fade":
            thread_shell = cq.Shell.makeShell(
                thread_faces + fade_faces_bottom + [end_faces[1]]
            )
        else:
            thread_shell = cq.Shell.makeShell(
                thread_faces + fade_faces_top + [end_faces[0]]
            )
        return cq.Solid.makeSolid(thread_shell)

    def square_off_ends(self, cq_object: Solid):
        """Square off the ends of the thread"""

        squared = cq_object
        if self.end_finishes.count("square") != 0:
            # Note: box_size must be > max(apex,root) radius or the core doesn't cut correctly
            half_box_size = 2 * max(self.apex_radius, self.root_radius)
            box_size = 2 * half_box_size
            cutter = cq.Solid.makeBox(
                length=box_size,
                width=box_size,
                height=self.length,
                pnt=cq.Vector(-half_box_size, -half_box_size, -self.length),
            )
            for i in range(2):
                if self.end_finishes[i] == "square":
                    squared = cq_object.cut(
                        cutter.translate(cq.Vector(0, 0, 2 * i * self.length))
                    )
        return squared

    def chamfer_ends(self, cq_object: Solid):
        """Chamfer the ends of the thread"""

        chamfered = cq_object
        if self.end_finishes.count("chamfer") != 0:
            cutter = (
                cq.Workplane("XY")
                .circle(self.root_radius)
                .circle(self.apex_radius)
                .extrude(self.length)
            )
            face_selectors = ["<Z", ">Z"]
            edge_radius_selector = 1 if self.apex_radius > self.root_radius else 0
            for i in range(2):
                if self.end_finishes[i] == "chamfer":
                    cutter = (
                        cutter.faces(face_selectors[i])
                        .edges(cq.selectors.RadiusNthSelector(edge_radius_selector))
                        .chamfer(self.tooth_height * 0.5, self.tooth_height * 0.75)
                    )
            chamfered = cq_object.intersect(cutter.val())
        return chamfered

    def make_thread_faces(
        self, length: float, fade_helix: bool = False, asymmetric_flip: bool = False
    ) -> Tuple[List[cq.Face]]:
        """Create the thread object from basic CadQuery objects

        This method creates three types of thread objects:
        1. cylindrical - i.e. following a simple helix
        2. tapered - i.e. following a conical helix
        3. faded - cylindrical but spiralling towards the root in 90Â°

        After testing many alternatives (sweep, extrude with rotation, etc.) the
        following algorithm was found to be the fastest and most reliable:
        a. first create all the edges - helical, linear or parametric
        b. create either 5 or 6 faces from the edges (faded needs 5)
        c. create a shell from the faces
        d. create a solid from the shell
        """
        local_apex_offset = -self.apex_offset if asymmetric_flip else self.apex_offset
        apex_helix_wires = [
            cq.Workplane("XY")
            .parametricCurve(
                lambda t: self.fade_helix(t, apex=True, vertical_displacement=0)
            )
            .val()
            .translate((0, 0, i * self.apex_width + local_apex_offset))
            if fade_helix
            else cq.Wire.makeHelix(
                pitch=self.pitch,
                height=length,
                radius=self.apex_radius,
                angle=self.taper,
                lefthand=not self.right_hand,
            ).translate((0, 0, i * self.apex_width + local_apex_offset))
            for i in [-0.5, 0.5]
        ]
        assert apex_helix_wires[0].isValid()
        root_helix_wires = [
            cq.Workplane("XY")
            .parametricCurve(
                lambda t: self.fade_helix(
                    t,
                    apex=False,
                    vertical_displacement=-i * (self.root_width - self.apex_width),
                )
            )
            .val()
            .translate((0, 0, i * self.root_width))
            if fade_helix
            else cq.Wire.makeHelix(
                pitch=self.pitch,
                height=length,
                radius=self.root_radius,
                angle=self.taper,
                lefthand=not self.right_hand,
            ).translate((0, 0, i * self.root_width))
            for i in [-0.5, 0.5]
        ]
        # When creating a cylindrical or tapered thread two end faces are required
        # to enclose the thread object, while faded thread only has one end face
        end_caps = [0] if fade_helix else [0, 1]
        end_cap_wires = [
            cq.Wire.makePolygon(
                [
                    apex_helix_wires[0].positionAt(i),
                    apex_helix_wires[1].positionAt(i),
                    root_helix_wires[1].positionAt(i),
                    root_helix_wires[0].positionAt(i),
                    apex_helix_wires[0].positionAt(i),
                ]
            )
            for i in end_caps
        ]
        thread_faces = [
            cq.Face.makeRuledSurface(apex_helix_wires[0], apex_helix_wires[1]),
            cq.Face.makeRuledSurface(apex_helix_wires[1], root_helix_wires[1]),
            cq.Face.makeRuledSurface(root_helix_wires[1], root_helix_wires[0]),
            cq.Face.makeRuledSurface(root_helix_wires[0], apex_helix_wires[0]),
        ]
        end_faces = [cq.Face.makeFromWires(end_cap_wires[i]) for i in end_caps]
        return (thread_faces, end_faces)

    def make_thread_solid(
        self,
        length: float,
        fade_helix: bool = False,
    ) -> cq.Solid:
        """Create a solid object by first creating the faces"""
        (thread_faces, end_faces) = self.make_thread_faces(length, fade_helix)

        thread_shell = cq.Shell.makeShell(thread_faces + end_faces)
        thread_solid = cq.Solid.makeSolid(thread_shell)
        return thread_solid


class IsoThread(Solid):
    """ISO Standard Thread

    Both external and internal ISO standard 60Â° threads as shown in
    the following diagram (from https://en.wikipedia.org/wiki/ISO_metric_screw_thread):

    .. image:: https://upload.wikimedia.org/wikipedia/commons/4/4b/ISO_and_UTS_Thread_Dimensions.svg

    The following is an example of an internal thread with a chamfered end as might
    be found inside a nut:

    .. image:: internal_iso_thread.png

    Args:
        major_diameter (float): Primary thread diameter
        pitch (float): Length of 360Â° of thread rotation
        length (float): End to end length of the thread
        external (bool, optional): External or internal thread selector. Defaults to True.
        hand (Literal[, optional): Twist direction. Defaults to "right".
        end_finishes (Tuple[ Literal[, optional): Profile of each end, one of:

            "raw"
                unfinished which typically results in the thread
                extended below z=0 or above z=length
            "fade"
                the thread height drops to zero over 90Â° of arc
                (or 1/4 pitch)
            "square"
                clipped by the z=0 or z=length plane
            "chamfer"
                conical ends which facilitates alignment of a bolt
                into a nut

            Defaults to ("fade", "square").
        simple: Stop at thread calculation, don't create thread. Defaults to False.

    Attributes:
        thread_angle (int): 60 degrees
        h_parameter (float): Value of `h` as shown in the thread diagram
        min_radius (float): Inside radius of the thread diagram

    Raises:
        ValueError: if hand not in ["right", "left"]:
        ValueError: end_finishes not in ["raw", "square", "fade", "chamfer"]

    """

    @property
    def h_parameter(self) -> float:
        """Calculate the h parameter"""
        return (self.pitch / 2) / tan(radians(self.thread_angle / 2))

    @property
    def min_radius(self) -> float:
        """The radius of the root of the thread"""
        return (self.major_diameter - 2 * (5 / 8) * self.h_parameter) / 2

    @property
    def cq_object(self):
        """A cadquery Solid thread as defined by class attributes"""
        warn("cq_object will be deprecated.", DeprecationWarning, stacklevel=2)
        return Solid(self.wrapped)

    def __init__(
        self,
        major_diameter: float,
        pitch: float,
        length: float,
        external: bool = True,
        hand: Literal["right", "left"] = "right",
        end_finishes: Tuple[
            Literal["raw", "square", "fade", "chamfer"],
            Literal["raw", "square", "fade", "chamfer"],
        ] = ("fade", "square"),
        simple: bool = False,
    ):

        self.major_diameter = major_diameter
        self.pitch = pitch
        self.length = length
        self.external = external
        self.thread_angle = 60
        if hand not in ["right", "left"]:
            raise ValueError(f'hand must be one of "right" or "left" not {hand}')
        self.hand = hand
        for finish in end_finishes:
            if finish not in ["raw", "square", "fade", "chamfer"]:
                raise ValueError(
                    'end_finishes invalid, must be tuple() of "raw, square, taper, or chamfer"'
                )
        self.end_finishes = end_finishes
        self.simple = simple
        self.apex_radius = self.major_diameter / 2 if external else self.min_radius
        apex_width = self.pitch / 8 if external else self.pitch / 4
        self.root_radius = self.min_radius if external else self.major_diameter / 2
        root_width = 3 * self.pitch / 4 if external else 7 * self.pitch / 8
        cq_object = Thread(
            apex_radius=self.apex_radius,
            apex_width=apex_width,
            root_radius=self.root_radius,
            root_width=root_width,
            pitch=self.pitch,
            length=self.length,
            end_finishes=self.end_finishes,
            hand=self.hand,
            simple=simple,
        )
        if simple:
            # Initialize with a valid shape then nullify
            super().__init__(Solid.makeBox(1, 1, 1).wrapped)
            self.wrapped = TopoDS_Shape()
        else:
            super().__init__(cq_object.wrapped)
