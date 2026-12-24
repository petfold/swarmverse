"""A place as a world for porthole (docs/DESIGN.md, section 7.11).

porthole shows a world in 3D through a phone held as a window. It reads one
file, `world.json`: metres, x to the east, y up, z to the south. This module
writes that file for a place measured in metres, so that porthole can show
the place. It is a view, like the page: the state is the root."""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from .place import LOCAL
from .spelling import metres
from .world import World, WorldError

# What has no height in the state is drawn as a footprint this thick.
FLAT = 0.1
_COLOURS = {"thing": "#2f6f9f", "person": "#b4541a", "place": "#3f7d4e", "door": "#7a4fa3"}


def porthole_world(world: World, place: str) -> dict[str, Any]:
    """The place that the home knows as `place`, as it stands, in the shape
    of porthole's `world.json`. Each entity that has an east and a north
    range becomes a box; its height comes from its up range, if it has one."""
    founding = world.place(place)
    if founding.frame != LOCAL:
        raise WorldError(f"porthole shows a place measured in metres, and {place} is not one")
    state = world.state(place)
    boxes: list[dict[str, Any]] = []
    east: list[float] = []                      # the edges of the boxes, to
    south: list[float] = []                     # find where a visitor can stand
    for name, entity in sorted((world.name_of(entity), entity) for entity in state.inside):
        position = dict(state.inside[entity] or ())
        across = metres(position["east"]) if "east" in position else None
        along = metres(position["north"]) if "north" in position else None
        if across is None or along is None:
            continue
        rise = metres(position["up"]) if "up" in position else None
        base, height = (float(rise[0]), float(rise[1] - rise[0])) if rise else (0.0, FLAT)
        kind = ("door" if entity in state.links
                else "place" if state.known[entity].place is not None
                else "person" if state.known[entity].founding.acts else "thing")
        boxes.append({
            "id": name, "type": "box", "color": _COLOURS[kind],
            "position": [_mm((across[0] + across[1]) / 2), _mm(base),
                         _mm(-(along[0] + along[1]) / 2)],
            "size": [_mm(across[1] - across[0]), _mm(height), _mm(along[1] - along[0])],
        })
        east += [_mm(across[0]), _mm(across[1])]
        south += [_mm(-along[1]), _mm(-along[0])]
    east, south = east or [0.0], south or [0.0]
    reach = max(max(east) - min(east), max(south) - min(south), 1.0)
    return {
        "name": place,
        "attribution": f"swarmverse, state {world.filed(place).root}",
        "frame": {"units": "metres", "up": "Y"},
        # The visitor stands south of everything and looks north.
        "spawn": {"position": [_mm((min(east) + max(east)) / 2), 0,
                               _mm(max(south) + max(reach, 4.0))], "heading": 0},
        "eyeHeight": 1.6,
        "ground": {"size": int(max(20.0, 4 * reach + 1)), "color": "#a8b89a", "grid": True},
        "sky": {"color": "#bfd6ea", "fog": 260},
        "primitives": boxes,
        "objects": [],
        "rooms": [],
    }


def _mm(value: Fraction | float) -> float:
    """A length in metres, to the millimetre."""
    return round(float(value), 3) + 0.0         # the sum turns -0.0 into 0.0
