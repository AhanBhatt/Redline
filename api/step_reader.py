"""Strict Part 21 reader for aligned analytic extrusions.

Walk from the represented solid to its entire shell. Classifying unconnected
CIRCLE or CYLINDRICAL_SURFACE records would incorrectly pick up fillets,
construction geometry and the upper rims of blind holes.
"""

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, replace

from .step_residual import xor_area

TOL = 1e-6
MAX_HOLES = 128
XYZ = tuple[float, float, float]
XY = tuple[float, float]


def _require(condition, message="Malformed or unsupported STEP topology"):
    if not condition:
        raise ValueError(message)


def _num(s):
    _require(re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:E[+-]?\d+)?", s))
    value = float(s)
    _require(math.isfinite(value) and abs(value) <= 1e7, "Invalid STEP coordinate")
    return value


def _bool(s):
    _require(s in (".T.", ".F."))
    return s == ".T."


def _refs(s):
    _require(s.startswith("(") and s.endswith(")"))
    items = s[1:-1].split(",")
    _require(all(item.startswith("#") for item in items))
    return items


def _close(a, b):
    return abs(a - b) <= TOL


def _near(a, b):
    return math.dist(a, b) <= TOL


@dataclass(frozen=True, slots=True)
class Edge:
    key: str
    forward: bool
    start: XYZ
    end: XYZ
    center: XY | None = None
    radius: float = 0.0
    sweep: float = 0.0

    def reverse(self):
        return replace(
            self, forward=not self.forward, start=self.end, end=self.start, sweep=-self.sweep
        )


@dataclass(slots=True)
class Face:
    origin: XYZ
    axis: XYZ
    positive: bool
    radius: float
    loops: list[list[Edge]]


_SCHEMA = re.compile(
    r"'(?:CONFIG_CONTROL_DESIGN|AUTOMOTIVE_DESIGN(?:_CC[12])?|"
    r"AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF)(?:\s*\{[-\d\s]+\})?\s*'",
    re.I,
)


def _mask(match):
    """Keep a marker for a recognized schema. Discard labels and comments."""
    if match[0][0] == "/":
        return " "
    return "'schema'" if _SCHEMA.fullmatch(match[0]) else "''"


class _Graph:
    def __init__(self, data):
        _require(isinstance(data, bytes) and len(data) <= 16 * 1024 * 1024, "Invalid STEP size")
        text = data.decode("latin1").lstrip()
        # Remove quoted labels as tokens before treating ';', comments or '#'
        # structurally. Never interpret labels as measurements or instructions.
        text = re.sub(r"'(?:[^']|'')*'|/\*.*?\*/", _mask, text, flags=re.S)
        _require(not re.search(r"\d\s+\d", text), "Broken numeric token")
        text = "".join(text.upper().split())
        _require(text.endswith("ENDSEC;END-ISO-10303-21;"), "Invalid STEP envelope")
        head, sep, body = text.partition("ENDSEC;DATA;")
        _require(
            sep
            and re.fullmatch(
                r"ISO-10303-21;HEADER;FILE_DESCRIPTION\([^;]+\);FILE_NAME\([^;]+\);"
                r"FILE_SCHEMA\(\('SCHEMA'\)\);",
                head,
            ),
            "Expected a STEP header with a single AP203, AP214 or AP242 schema",
        )
        self.entities = {}
        self.index = defaultdict(list)
        self.edges = {}
        body = body.removesuffix("ENDSEC;END-ISO-10303-21;")
        _require(
            body.endswith(";") and body.count(";") <= 100_000, "Incomplete or oversized STEP data"
        )
        self.used = set()
        for row in body.split(";")[:-1]:
            m = re.fullmatch(r"(#\d+)=([A-Z_0-9]*)\((.*)\)", row)
            _require(m, "Malformed STEP entity")
            ref, kind, fields = m.groups()
            _require(
                ref not in self.entities and len(self.entities) < 100_000,
                "Duplicate entity or excessive STEP complexity",
            )
            self.entities[ref] = kind, fields
            self.index[kind].append(ref)
        _require(
            all(ref in self.entities for ref in re.findall(r"#\d+", body)),
            "Dangling STEP reference",
        )
        for kind in (
            "BREP_WITH_VOIDS",
            "MAPPED_ITEM",
            "FACETED_BREP",
            "OPEN_SHELL",
            "ITEM_DEFINED_TRANSFORMATION",
            "SHELL_BASED_SURFACE_MODEL",
            "NEXT_ASSEMBLY_USAGE_OCCURRENCE",
            "CSG_SOLID",
            "TESSELLATED_SOLID",
            "TESSELLATED_SHAPE_REPRESENTATION",
            "NON_MANIFOLD_SURFACE_SHAPE_REPRESENTATION",
            "MANIFOLD_SURFACE_SHAPE_REPRESENTATION",
            "BOOLEAN_RESULT",
        ):
            _require(not self.index[kind], "Only a single aligned solid is supported")

    def get(self, ref, *kinds):
        kind, raw = self.entities[ref]
        _require(kind in kinds, f"Expected {' or '.join(kinds)} in STEP")
        # The recognized entities use only flat aggregates of references/numbers.
        items = re.findall(r"\([^()]*\)|[^(),]+", raw)
        _require(",".join(items) == raw)
        return items

    def one(self, kind):
        _require(len(self.index[kind]) == 1, f"Expected one {kind} in STEP")
        return self.index[kind][0]

    def vector(self, key, direction=False):
        _, xyz = self.get(key, "DIRECTION" if direction else "CARTESIAN_POINT")
        _require(xyz.startswith("(") and xyz.endswith(")"))
        values = tuple(_num(s) for s in xyz[1:-1].split(","))
        _require(len(values) == 3)
        if direction:
            length = math.hypot(*values)
            _require(length > TOL)
            return tuple(v / length for v in values)
        return values

    def axis(self, key):
        _, point, normal, tangent = self.get(key, "AXIS2_PLACEMENT_3D")
        z = self.vector(normal, True) if normal != "$" else (0, 0, 1)
        if tangent != "$":
            x = self.vector(tangent, True)
            _require(abs(sum(a * b for a, b in zip(z, x))) < TOL, "Non-orthogonal axes")
        return self.vector(point), z

    def units(self, context):
        kind, raw = self.entities[context]
        units = re.findall(r"GLOBAL_UNIT_ASSIGNED_CONTEXT\((\([#\d,]+\))\)", raw)
        _require(
            not kind and len(units) == 1 and "GEOMETRIC_REPRESENTATION_CONTEXT(3)" in raw,
            "Missing or ambiguous 3D STEP units",
        )
        lengths = []
        for key in _refs(units[0]):
            tag, declaration = self.entities[key]
            _require(not tag, "Invalid unit declaration")
            if "LENGTH_UNIT()" in declaration or ".METRE." in declaration:
                lengths.append(key)
        _require(
            len(lengths) == 1
            and self.entities[lengths[0]][1]
            == "LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.)",
            "Expected explicit millimetres in the STEP representation",
        )
        if "GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT" in raw:
            uncertainty = re.findall(r"GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT\(\((#\d+)\)\)", raw)
            _require(len(uncertainty) == 1, "Ambiguous STEP uncertainty")
            entity, value = self.entities[uncertainty[0]]
            measure = re.fullmatch(r"LENGTH_MEASURE\(([^()]+)\),(#\d+),[^,]+,[^,]+", value)
            _require(
                entity == "UNCERTAINTY_MEASURE_WITH_UNIT"
                and measure
                and measure[2] == lengths[0]
                and 0 <= _num(measure[1]) <= 0.001,
                "STEP uncertainty is inconsistent or exceeds the 0.001 mm comparison limit",
            )

    def face_refs(self):
        solid = self.one("MANIFOLD_SOLID_BREP")
        _, shell = self.get(solid, "MANIFOLD_SOLID_BREP")
        _require(shell == self.one("CLOSED_SHELL"))
        representation = self.one("ADVANCED_BREP_SHAPE_REPRESENTATION")
        shape, represented = self.get(
            self.one("SHAPE_DEFINITION_REPRESENTATION"), "SHAPE_DEFINITION_REPRESENTATION"
        )
        _, _, definition = self.get(shape, "PRODUCT_DEFINITION_SHAPE")
        _, _, formation, _ = self.get(definition, "PRODUCT_DEFINITION")
        product = self.get(
            formation,
            "PRODUCT_DEFINITION_FORMATION",
            "PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE",
        )[2]
        for ref in _refs(self.get(product, "PRODUCT")[3]):
            self.get(ref, "PRODUCT_CONTEXT", "MECHANICAL_CONTEXT")
        _require(represented == representation, "Indirect or transformed shape representation")
        _, items, context = self.get(representation, "ADVANCED_BREP_SHAPE_REPRESENTATION")
        _require(_refs(items).count(solid) == 1 and len(_refs(items)) <= 2)
        for ref in _refs(items):
            if ref != solid:
                origin, axis = self.axis(ref)
                tangent = self.get(ref, "AXIS2_PLACEMENT_3D")[3]
                _require(
                    _near(origin, (0, 0, 0))
                    and _near(axis, (0, 0, 1))
                    and (tangent == "$" or _near(self.vector(tangent, True), (1, 0, 0))),
                    "Transformed representation",
                )
        self.units(context)
        _, ids = self.get(shell, "CLOSED_SHELL")
        faces = _refs(ids)
        _require(
            3 <= len(faces) <= 1024 and Counter(faces) == Counter(self.index["ADVANCED_FACE"]),
            "Unexpected, missing or duplicate faces",
        )
        return faces

    def shell(self):
        return [self.face(ref) for ref in self.face_refs()]

    def edge(self, key):
        _, first, last, geom, sense = self.get(key, "EDGE_CURVE")
        p, q = [self.vector(self.get(v, "VERTEX_POINT")[1]) for v in (first, last)]
        if self.entities[geom][0] in ("SURFACE_CURVE", "SEAM_CURVE"):
            geom = self.get(geom, "SURFACE_CURVE", "SEAM_CURVE")[1]
        if self.entities[geom][0] == "LINE":
            _, pos, vector = self.get(geom, "LINE")
            _, direction, magnitude = self.get(vector, "VECTOR")
            base, axis = self.vector(pos), self.vector(direction, True)
            length = math.dist(p, q)
            _require(_num(magnitude) > 0 and length > TOL)
            extent = length if _bool(sense) else -length
            _require(_near(q, tuple(c + extent * u for c, u in zip(p, axis))), "Misaligned line")
            shift = sum((c - b) * u for c, b, u in zip(p, base, axis))
            _require(
                _near(p, tuple(b + shift * u for b, u in zip(base, axis))), "Disconnected line"
            )
            return Edge(key, True, p, q)
        _, placement, radius = self.get(geom, "CIRCLE")
        center, axis = self.axis(placement)
        r = _num(radius)
        _require(
            r > TOL and math.hypot(*axis[:2]) * max(1, r) <= TOL,
            "Expected horizontal circular edges",
        )
        for v in (p, q):
            _require(
                _close(v[2], center[2]) and _close(math.dist(v[:2], center[:2]), r),
                "Vertex does not lie on the circular rim",
            )
        sign = 1 if _bool(sense) == (axis[2] > 0) else -1
        a, b = [math.atan2(v[1] - center[1], v[0] - center[0]) for v in (p, q)]
        sweep = sign * (math.tau if first == last else (sign * (b - a)) % math.tau)
        _require(abs(sweep) * r > TOL, "Degenerate arc")
        return Edge(key, True, p, q, center[:2], r, sweep)

    def loop(self, key):
        _require(key not in self.used, "Repeated face bound")
        self.used.add(key)
        _, loop, orientation = self.get(key, "FACE_BOUND", "FACE_OUTER_BOUND")
        _, ids = self.get(loop, "EDGE_LOOP")
        edges = []
        vertices = []
        for ref in _refs(ids):
            _require(ref not in self.used, "Repeated oriented edge")
            self.used.add(ref)
            _, first, last, eid, forward = self.get(ref, "ORIENTED_EDGE")
            _require(first == last == "*", "Invalid oriented edge")
            if eid not in self.edges:
                self.edges[eid] = self.edge(eid)
            edge = self.edges[eid]
            a, b = self.get(eid, "EDGE_CURVE")[1:3]
            if not _bool(forward):
                edge, a, b = edge.reverse(), b, a
            vertices.append((a, b))
            edges.append(edge)
        _require(
            all(vertices[i - 1][1] == a for i, (a, b) in enumerate(vertices)), "Open edge loop"
        )
        return edges if _bool(orientation) else [e.reverse() for e in reversed(edges)]

    def face(self, key):
        _, bounds, surface, sense = self.get(key, "ADVANCED_FACE")
        refs = _refs(bounds)
        outer = [i for i, r in enumerate(refs) if self.entities[r][0] == "FACE_OUTER_BOUND"]
        _require(len(outer) <= 1, "Multiple outer bounds on one face")
        loops = [self.loop(r) for r in refs]
        fields = self.get(surface, "PLANE", "CYLINDRICAL_SURFACE")
        origin, axis = self.axis(fields[1])
        radius = 0
        if self.entities[surface][0] == "CYLINDRICAL_SURFACE":
            _require(len(fields) == 3)
            radius = _num(fields[2])
            _require(radius > TOL and math.hypot(*axis[:2]) <= TOL, "Tilted cylinder")
        else:
            _require(len(fields) == 2)
            if outer and math.hypot(*axis[:2]) <= TOL:
                positive = _bool(sense) == (axis[2] > 0)
                _require((_area(loops[outer[0]]) > 0) == positive, "Incorrect outer bound winding")
        return Face(origin, axis, _bool(sense), radius, loops)


def _area(loop):
    """Signed area from straight chords and the exact circular segments."""
    return 0.5 * math.fsum(
        e.start[0] * e.end[1] - e.start[1] * e.end[0] + e.radius**2 * (e.sweep - math.sin(e.sweep))
        for e in loop
    )


def _ring(loop, sign):
    c, r = loop[0].center, loop[0].radius
    _require(
        c
        and all(
            e.center and _near(c, e.center) and _close(r, e.radius) and e.sweep * sign > 0
            for e in loop
        ),
        "Expected a circular opening",
    )
    _require(
        abs(sum(e.sweep for e in loop) - sign * math.tau) * r <= 0.001,
        "Incomplete or overlapping circular edges",
    )
    return c, r


def _plate(loop):
    """Require all four straight sides and, if present, tangent quadrant fillets."""
    x, y = [max(e.start[i] for e in loop) for i in (0, 1)]
    rounded = [e for e in loop if e.center]
    r = rounded[0].radius if rounded else 0.0
    _require(
        r < min(x, y) and len(rounded) in (0, 4) and len(loop) == len(rounded) + 4,
        "Expected an aligned rectangular plate or circular flange",
    )
    signs = set()
    for e in rounded:
        cx, cy = e.center
        signs.add((cx > 0, cy > 0))
        _require(
            _close(abs(cx), x - r)
            and _close(abs(cy), y - r)
            and _close(e.radius, r)
            and _close(e.sweep, math.pi / 2),
            "Unexpected corner geometry",
        )
    _require(len(signs) == len(rounded), "Duplicate corner")
    sides = set()
    for e in loop:
        if e.center:
            continue
        p, q = e.start, e.end
        i = 0 if _close(p[0], q[0]) else 1
        fixed, span = [(x, y), (y, x)][i]
        j = 1 - i
        _require(
            _close(abs(p[i]), fixed)
            and _close(p[i], q[i])
            and _close(abs(p[j]), span - r)
            and _close(q[j], -p[j])
            and p[0] * q[1] - p[1] * q[0] > 0,
            "Plate must be centered and aligned with the XY axes",
        )
        sides.add((i, p[i] > 0))
    _require(len(sides) == 4, "Missing side")
    return 2 * x, 2 * y, r


def _wall(face, upper, lower):
    _require(
        len(face.loops) == 1 and len(face.loops[0]) == 4,
        "Expected a through wall between matching rims",
    )
    edges = face.loops[0]
    hi = [e for e in edges if e.key in upper]
    lo = [e for e in edges if e.key in lower]
    _require(len(hi) == len(lo) == 1, "Side wall does not span thickness")
    a, b = upper[hi[0].key], lower[lo[0].key]
    _require(
        _near(a.start[:2], b.end[:2])
        and _near(a.end[:2], b.start[:2])
        and _close(a.sweep, -b.sweep),
        "Non-matching top and bottom edges",
    )
    for e in edges:
        if e.key not in upper and e.key not in lower:
            _require(e.center is None and _near(e.start[:2], e.end[:2]), "Tilted wall")
    if face.radius:
        drift = max(abs(e.start[2] - face.origin[2]) for e in (a, b)) * math.hypot(*face.axis[:2])
        _require(
            all(
                e.center and _near(e.center, face.origin[:2]) and _close(e.radius, face.radius)
                for e in (a, b)
            )
            and face.positive == (a.sweep > 0)
            and drift <= TOL,
            "Cylinder disagrees with measured rims",
        )
    else:
        dx, dy = a.end[0] - a.start[0], a.end[1] - a.start[1]
        scale = math.hypot(dx, dy) * (1 if face.positive else -1)
        _require(
            not a.center
            and not b.center
            and scale
            and _near((dy / scale, -dx / scale, 0), face.axis)
            and abs(sum((p - q) * u for p, q, u in zip(a.start, face.origin, face.axis))) <= TOL,
            "Side plane disagrees with measured edge",
        )


def _caps(faces):
    uses = defaultdict(list)
    caps, sides = [], []
    for f in faces:
        horizontal = not f.radius and math.hypot(*f.axis[:2]) <= TOL
        (caps if horizontal else sides).append(f)
        for wire in f.loops:
            for e in wire:
                uses[e.key].append(e.forward)
                if horizontal:
                    _require(_close(e.start[2], f.origin[2]), "Off-plane edge")
                    distance = sum((x - p) * n for x, p, n in zip(e.start, f.origin, f.axis))
                    _require(
                        abs(distance) <= TOL and e.radius * math.hypot(*f.axis[:2]) <= TOL,
                        "Tilted cap",
                    )
    _require(all(len(v) == 2 and v[0] != v[1] for v in uses.values()), "Open or inconsistent shell")
    _require(len(caps) == 2, "Expected two planar caps. Check for blind holes, pockets or steps.")
    floor, lid = sorted(caps, key=lambda f: f.origin[2])
    t = lid.origin[2]
    _require(
        t > 0.001 and _close(floor.origin[2], 0), "Expected base at z = 0 and positive thickness"
    )
    _require(
        lid.positive == (lid.axis[2] > 0) and floor.positive == (floor.axis[2] < 0),
        "Invalid cap normals",
    )
    _require(
        len(lid.loops) == len(floor.loops) <= MAX_HOLES + 1, "Inconsistent or excessive openings"
    )
    upper, lower = [{e.key: e for loop in f.loops for e in loop} for f in (lid, floor)]
    _require(
        len(upper) == len(lower) == len(sides) and upper.keys().isdisjoint(lower),
        "Missing through wall",
    )
    for f in sides:
        _wall(f, upper, lower)
    return lid, floor


def measure(data: bytes) -> dict:
    lid, floor = _caps(_Graph(data).shell())
    t = lid.origin[2]
    outlines = [loop for loop in lid.loops if _area(loop) > 0]
    _require(len(outlines) == 1, "Expected one closed outer boundary")
    outline = outlines[0]
    if all(e.center for e in outline):
        family = "flange"
        center, outer = _ring(outline, 1)
        _require(_near(center, (0, 0)), "Flange must be centered")
        w = length = 2 * outer
        corner = 0
        area = math.pi * outer**2
    else:
        family = "plate"
        w, length, corner = _plate(outline)
        area = w * length - (4 - math.pi) * corner**2

    holes = []
    for wire in lid.loops:
        if wire is outline:
            continue
        (x, y), r = _ring(wire, -1)
        _require(2 * r > 0.001, "Opening below measurement resolution")
        if family == "flange":
            clearance = outer - math.hypot(x, y)
        else:
            # Signed distance to a rounded rectangle.
            dx, dy = abs(x) - w / 2 + corner, abs(y) - length / 2 + corner
            clearance = corner - math.hypot(max(dx, 0), max(dy, 0)) - min(0, max(dx, dy))
        _require(clearance > r + TOL, "Opening intersects the outline")
        _require(
            all(math.dist((x, y), c) > r + other + TOL for c, other in holes),
            "Overlapping or coincident openings",
        )
        holes.append(((x, y), r))
        area -= math.pi * r * r

    def order(hole):
        (x, y), _ = hole
        return math.hypot(x, y) <= 0.001, -round(y, 6), x

    features = [
        dict(id=f"H{i}", x_mm=x, y_mm=y, diameter_mm=2 * r)
        for i, ((x, y), r) in enumerate(sorted(holes, key=order), 1)
    ]
    # Every boundary and side was checked above. Independently integrate both
    # cap areas to catch inconsistencies with the recovered parametric solid.
    # A disk is also a fully rounded square for scan conversion.
    radius = w / 2 if family == "flange" else corner
    residual = (
        max(
            abs(area - sum(map(_area, lid.loops))),
            abs(area + sum(map(_area, floor.loops))),
            xor_area(lid, w, length, radius, holes),
            xor_area(floor, w, length, radius, holes),
        )
        * t
    )
    _require(area > 0 and residual <= 0.01, "Unexplained geometric residual")
    return dict(
        family=family,
        width_mm=w,
        length_mm=length,
        thickness_mm=t,
        corner_radius_mm=corner,
        holes=features,
        volume_mm3=area * t,
        residual_mm3=residual,
    )
