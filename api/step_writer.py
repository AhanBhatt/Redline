"""Generate small AP214 manifold solids for reproducible, independent CAD tests."""

import math


def _real(value):
    if not math.isfinite(value):
        raise ValueError("Non-finite dimension")
    mantissa, e, exponent = f"{value:.15G}".partition("E")
    return mantissa + ("" if "." in mantissa else ".") + e + exponent


def _values(items):
    return "(" + ",".join(items) + ")"


def _profile(spec):
    """Counterclockwise edges as (start, optional arc center)."""
    x, y = spec["width_mm"] / 2, spec["length_mm"] / 2
    r = spec.get("corner_radius_mm", 0)
    if spec.get("family", "plate") == "flange":
        if x != y or r:
            raise ValueError("Use the same outer diameter on both axes for a flange")
        return [((x, 0), (0, 0))]
    if spec.get("family", "plate") != "plate":
        raise ValueError("Unsupported fixture family")
    if not 0 <= r < min(x, y):
        raise ValueError("Invalid corner radius")
    if not r:
        return [(p, None) for p in [(-x, -y), (x, -y), (x, y), (-x, y)]]
    u, v = x - r, y - r
    return [
        ((-u, -y), None),
        ((u, -y), (u, -v)),
        ((x, -v), None),
        ((x, v), (u, v)),
        ((u, y), None),
        ((-u, y), (-u, v)),
        ((-x, v), None),
        ((-x, -v), (-u, -v)),
    ]


class _Writer:
    def __init__(self):
        self.rows = []
        self.faces = []
        self.z = self.direction((0, 0, 1))
        self.x = self.direction((1, 0, 0))

    def add(self, value):
        ref = f"#{len(self.rows) + 1}"
        self.rows.append(f"{ref}={value};")
        return ref

    def direction(self, xyz):
        return self.add(f"DIRECTION('',{_values(map(_real, xyz))})")

    def point(self, xyz):
        return self.add(f"CARTESIAN_POINT('',{_values(map(_real, xyz))})")

    def axis(self, xyz, normal=None):
        return self.add(
            f"AXIS2_PLACEMENT_3D('',{self.point(xyz)},{normal or self.z},"
            f"{self.z if normal else self.x})"
        )

    def line(self, xyz, direction):
        vector = self.add(f"VECTOR('',{direction},1.)")
        return self.add(f"LINE('',{self.point(xyz)},{vector})")

    def bound(self, path, inner=False):
        oriented = [
            self.add(f"ORIENTED_EDGE('',*,*,{edge},{'.T.' if forward else '.F.'})")
            for edge, forward in path
        ]
        loop = self.add(f"EDGE_LOOP('',{_values(oriented)})")
        kind = "FACE_BOUND" if inner else "FACE_OUTER_BOUND"
        return self.add(f"{kind}('',{loop},.T.)")

    def face(self, bounds, surface, positive):
        sense = ".T." if positive else ".F."
        self.faces.append(self.add(f"ADVANCED_FACE('',{_values(bounds)},{surface},{sense})"))

    def cap(self, z, bounds, positive):
        plane = self.add(f"PLANE('',{self.axis((0, 0, z))})")
        self.face(bounds, plane, positive)

    def extrude_loop(self, profile, low, high, inner=False):
        """Create shared rim edges and side faces with paired vertical seams."""
        vertices = [
            [self.add(f"VERTEX_POINT('',{self.point((*p, z))})") for p, _ in profile]
            for z in (low, high)
        ]
        seams = [
            self.add(
                f"EDGE_CURVE('',{vertices[0][i]},{vertices[1][i]},"
                f"{self.line((*p, low), self.z)},.T.)"
            )
            for i, (p, _) in enumerate(profile)
        ]
        bottom, top = [], []
        for i, (p, center) in enumerate(profile):
            j = (i + 1) % len(profile)
            q = profile[j][0]
            if center:
                radius = _real(math.dist(p, center))
                surface = self.add(f"CYLINDRICAL_SURFACE('',{self.axis((*center, low))},{radius})")
            else:
                dx, dy = q[0] - p[0], q[1] - p[1]
                direction = self.direction((dx, dy, 0))
                normal = self.direction((dy, -dx, 0))
                surface = self.add(f"PLANE('',{self.axis((*p, low), normal)})")
            for z, verts, edges in zip((low, high), vertices, (bottom, top)):
                if center:
                    curve = self.add(f"CIRCLE('',{self.axis((*center, z))},{radius})")
                else:
                    curve = self.line((*p, z), direction)
                edges.append(self.add(f"EDGE_CURVE('',{verts[i]},{verts[j]},{curve},.T.)"))
            wall = [(bottom[i], True), (seams[j], True), (top[i], False), (seams[i], False)]
            if inner:
                wall = [(e, not f) for e, f in reversed(wall)]
            self.face([self.bound(wall)], surface, not inner)
        return bottom, top

    def finish(self):
        shell = self.add(f"CLOSED_SHELL('',{_values(self.faces)})")
        solid = self.add(f"MANIFOLD_SOLID_BREP('',{shell})")
        mm = self.add("(LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.))")
        rad = self.add("(NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.))")
        sr = self.add("(NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT())")
        tol = self.add(
            f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-07),{mm},"
            "'distance_accuracy_value','')"
        )
        context = self.add(
            f"(GEOMETRIC_REPRESENTATION_CONTEXT(3) "
            f"GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({tol})) "
            f"GLOBAL_UNIT_ASSIGNED_CONTEXT(({mm},{rad},{sr})) "
            "REPRESENTATION_CONTEXT('Context','3D'))"
        )
        shape = self.add(
            f"ADVANCED_BREP_SHAPE_REPRESENTATION('',({self.axis((0, 0, 0))},{solid}),{context})"
        )
        app = self.add(
            "APPLICATION_CONTEXT('core data for automotive mechanical design processes')"
        )
        self.add(
            f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,{app})"
        )
        pc = self.add(f"PRODUCT_CONTEXT('',{app},'mechanical')")
        product = self.add(f"PRODUCT('Part','Part','',({pc}))")
        formation = self.add(f"PRODUCT_DEFINITION_FORMATION('','',{product})")
        dc = self.add(f"PRODUCT_DEFINITION_CONTEXT('part definition',{app},'design')")
        definition = self.add(f"PRODUCT_DEFINITION('design','',{formation},{dc})")
        pds = self.add(f"PRODUCT_DEFINITION_SHAPE('','',{definition})")
        self.add(f"SHAPE_DEFINITION_REPRESENTATION({pds},{shape})")
        return (
            "\n".join(
                [
                    "ISO-10303-21;",
                    "HEADER;",
                    "FILE_DESCRIPTION(('Analytic solid'),'2;1');",
                    "FILE_NAME('part.step','2000-01-01T00:00:00',('Redline'),('Redline'),'Redline','Redline','');",
                    "FILE_SCHEMA(('AUTOMOTIVE_DESIGN'));",
                    "ENDSEC;",
                    "DATA;",
                    *self.rows,
                    "ENDSEC;",
                    "END-ISO-10303-21;",
                    "",
                ]
            )
        ).encode("ascii")


def make_step(spec: dict) -> bytes:
    """Write an actual B-rep. No input IDs or feature metadata are embedded."""
    writer = _Writer()
    t = spec["thickness_mm"]
    bottom, top = writer.extrude_loop(_profile(spec), 0, t)
    lower = [writer.bound([(e, False) for e in reversed(bottom)])]
    upper = [writer.bound([(e, True) for e in top])]
    for hole in spec["holes"]:
        x, y, r = hole["x_mm"], hole["y_mm"], hole["diameter_mm"] / 2
        base = t - hole.get("depth_mm", t)
        if not 0 <= base < t or r <= 0:
            raise ValueError("Invalid hole dimensions")
        bottom, top = writer.extrude_loop([((x + r, y), (x, y))], base, t, inner=True)
        upper.append(writer.bound([(top[0], False)], inner=True))
        if base:
            writer.cap(base, [writer.bound([(bottom[0], True)])], True)
        else:
            lower.append(writer.bound([(bottom[0], True)], inner=True))
    writer.cap(0, lower, False)
    writer.cap(t, upper, True)
    return writer.finish()
