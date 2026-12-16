"""Planar Boolean cross-check for the two caps of a verified extrusion.

The validator has already ruled out blind, slanted or interior features.
Independently compare the scanned B-rep and the recovered part by integrating
the length of their symmetric difference over Y and multiplying by thickness.
"""

import math


def _intersections(edges, y):
    for e in edges:
        x0, y0, _ = e.start
        x1, y1, _ = e.end
        if not e.center:
            if min(y0, y1) < y < max(y0, y1):
                yield x0 + (x1 - x0) * (y - y0) / (y1 - y0)
            continue
        cx, cy = e.center
        v = y - cy
        if abs(v) >= e.radius:
            continue
        reach = math.sqrt(max(0, e.radius**2 - v**2))
        if abs(e.sweep) == math.tau:
            yield cx - reach
            yield cx + reach
            continue
        start = math.atan2(y0 - cy, x0 - cx)
        sign = 1 if e.sweep > 0 else -1
        for u in (-reach, reach):
            if ((math.atan2(v, u) - start) * sign) % math.tau < abs(e.sweep):
                yield cx + u


def _rebuilt(y, w, height, r, holes):
    if abs(y) < height / 2:
        v = max(0, abs(y) - (height / 2 - r))
        extent = w / 2 - r + math.sqrt(max(0, r**2 - v**2))
        yield -extent
        yield extent
    for (cx, cy), radius in holes:
        v = y - cy
        if abs(v) < radius:
            half = math.sqrt(max(0, radius**2 - v**2))
            yield cx - half
            yield cx + half


def xor_area(cap, width, height, corner, holes):
    edges = [edge for loop in cap.loops for edge in loop]
    breaks = {-height / 2, height / 2, -height / 2 + corner, height / 2 - corner}
    for (_, y), r in holes:
        breaks.update((y - r, y + r))
    for e in edges:
        breaks.add(e.start[1])
        if e.center:
            breaks.update((e.center[1] - e.radius, e.center[1] + e.radius))
    levels = sorted(breaks)
    total = 0.0
    for lo, hi in zip(levels, levels[1:]):
        half = (hi - lo) / 2
        mid = lo + half
        if half <= 1e-12:
            continue
        # Two interior Gauss points avoid counting shared vertices twice.
        for y in (mid - half / math.sqrt(3), mid + half / math.sqrt(3)):
            events = list(_intersections(edges, y))
            events.extend(_rebuilt(y, width, height, corner, holes))
            if len(events) % 2:
                raise ValueError("Open section in geometric residual check")
            # Crossing either boundary flips XOR membership. Coincident edges
            # produce two equal coordinates and leave no residual strip.
            events.sort()
            total += half * sum(b - a for a, b in zip(events[::2], events[1::2]))
    return total
