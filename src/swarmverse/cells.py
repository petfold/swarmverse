"""From a cell of a grid to a rectangle (docs/DESIGN.md, section 4.5).

A grid indexes the Earth, and rectangles stay the truth: what is filed is a
rectangle of latitude and longitude, never a cell. worldwatch counts in H3
cells, whose parent cells only roughly contain their children. So a cell is
turned into the smallest rectangle on a decimal grid that holds all of it.
Every question after that is about rectangles, which nest exactly.

H3 gives a cell's corners as floating-point numbers. The rule reads each as
the decimal number it prints as, and steps outward from there onto the
grid. Only where a side bulges towards a pole is anything computed in
floating point, and that too is rounded outward. What comes out is an exact
rectangle."""

from __future__ import annotations

import math
from collections.abc import Sequence
from fractions import Fraction

from .place import PositionError, rectangle

# Decimal places of a degree for each H3 resolution, 0 to 15. The grid on
# which a cell's rectangle is drawn is a hundredth of the cell's edge, or
# finer: two places for a cell some 160 km across, five for one of 460 m.
DIGITS = (1, 2, 2, 3, 3, 4, 4, 4, 5, 5, 6, 6, 7, 7, 7, 8)

# Degrees. More than the arithmetic of a bulging side can be off by, and far
# less than a step of any grid here.
_SLACK = 1e-9

_Vector = tuple[float, float, float]


def around(corners: Sequence[tuple[float, float]], digits: int) -> str:
    """The smallest rectangle on a grid of 10**-digits degrees that holds
    the cell with `corners`, in the spelling of `place.rectangle`.

    `corners` are latitude and longitude in degrees, in order around the
    cell. Each side runs the shortest way over the globe, along a great
    circle, as the sides of an H3 cell do; such a side can reach nearer to
    the pole than both of its ends. A cell that holds a pole gives a cap:
    every longitude, up to the pole. A cell that lies across the 180th
    meridian gives a rectangle whose west is the larger number."""
    if isinstance(digits, bool) or not isinstance(digits, int) or not 0 <= digits <= 9:
        raise PositionError("the grid has 0 to 9 decimal places of a degree")
    points = _checked(corners)
    exact = [(Fraction(repr(lat)), Fraction(repr(lon))) for lat, lon in points]
    vectors = [_vector(lat, lon) for lat, lon in points]
    bends: list[float] = []                     # where a side turns back from a pole
    turn = Fraction(0)
    easts = [exact[0][1]]
    for index, (_, lon) in enumerate(exact):
        after = exact[(index + 1) % len(exact)][1]
        step = (after - lon + 180) % 360 - 180
        turn += step
        if index + 1 < len(exact):
            easts.append(easts[-1] + step)
        bends.extend(_turning(vectors[index], vectors[(index + 1) % len(exact)]))

    scale = 10 ** digits
    low = min([math.floor(lat * scale) for lat, _ in exact]
              + [math.floor((bend - _SLACK) * scale) for bend in bends])
    high = max([math.ceil(lat * scale) for lat, _ in exact]
               + [math.ceil((bend + _SLACK) * scale) for bend in bends])
    low, high = max(low, -90 * scale), min(high, 90 * scale)
    left, right = math.floor(min(easts) * scale), math.ceil(max(easts) * scale)
    if abs(turn) > 180:                         # the sides go once round a pole
        if sum(vector[2] for vector in vectors) > 0:
            high = 90 * scale
        else:
            low = -90 * scale
        left, right = -180 * scale, 180 * scale
    elif right - left >= 360 * scale:
        left, right = -180 * scale, 180 * scale
    else:
        while left < -180 * scale:
            left, right = left + 360 * scale, right + 360 * scale
        while left >= 180 * scale:
            left, right = left - 360 * scale, right - 360 * scale
        if right > 180 * scale:
            right -= 360 * scale               # across the 180th meridian
    return rectangle(f"{_spelt(low, digits)}..{_spelt(high, digits)},"
                     f"{_spelt(left, digits)}..{_spelt(right, digits)}")


def cell_rectangle(cell: object) -> str:
    """The rectangle that holds the H3 cell `cell`, on the grid that suits
    the cell's resolution. Needs the h3 library, which swarmverse does not
    otherwise use."""
    try:
        import h3
    except ImportError as exc:
        raise PositionError("reading an H3 cell needs the h3 library: "
                            "pip install 'swarmverse[earth]'") from exc
    if not isinstance(cell, str) or not h3.is_valid_cell(cell):
        raise PositionError(f"{cell!r} is not an H3 cell")
    return around(h3.cell_to_boundary(cell), DIGITS[h3.get_resolution(cell)])


def _checked(corners: object) -> list[tuple[float, float]]:
    if (not isinstance(corners, Sequence) or isinstance(corners, str | bytes)
            or len(corners) < 3):
        raise PositionError("a cell has three corners or more")
    points = []
    for corner in corners:
        if (not isinstance(corner, Sequence) or len(corner) != 2
                or any(isinstance(value, bool) or not isinstance(value, int | float)
                       for value in corner)):
            raise PositionError("a corner is a latitude and a longitude in degrees")
        lat, lon = float(corner[0]), float(corner[1])
        if not (math.isfinite(lat) and math.isfinite(lon)
                and -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise PositionError("latitudes lie in -90..90 and longitudes in -180..180")
        points.append((lat, lon))
    return points


def _vector(lat: float, lon: float) -> _Vector:
    phi, lam = math.radians(lat), math.radians(lon)
    return math.cos(phi) * math.cos(lam), math.cos(phi) * math.sin(lam), math.sin(phi)


def _cross(a: _Vector, b: _Vector) -> _Vector:
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _dot(a: _Vector, b: _Vector) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _turning(a: _Vector, b: _Vector) -> list[float]:
    """The latitudes at which the side from `a` to `b` turns back: where its
    great circle is nearest a pole, if that point lies on the side."""
    normal = _cross(a, b)
    size = math.sqrt(_dot(normal, normal))
    if size < 1e-12:                            # one point, or opposite points
        return []
    n = (normal[0] / size, normal[1] / size, normal[2] / size)
    # The highest point of the circle: the part of the pole that lies in
    # the circle's plane.
    top = (-n[0] * n[2], -n[1] * n[2], 1.0 - n[2] * n[2])
    height = math.sqrt(_dot(top, top))
    if height < 1e-12:                          # the equator: it never turns
        return []
    p = (top[0] / height, top[1] / height, top[2] / height)
    found = []
    for point in (p, (-p[0], -p[1], -p[2])):
        if _dot(_cross(a, point), n) >= 0.0 and _dot(_cross(point, b), n) >= 0.0:
            found.append(math.degrees(math.asin(max(-1.0, min(1.0, point[2])))))
    return found


def _spelt(count: int, digits: int) -> str:
    """`count` steps of 10**-digits as a decimal number."""
    sign, text = ("-" if count < 0 else ""), f"{abs(count):0{digits + 1}d}"
    return sign + (f"{text[:-digits]}.{text[-digits:]}" if digits else text)
