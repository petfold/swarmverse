"""A place and its founding record (docs/DESIGN.md, sections 4.2, 4.3 and 7).

A place is a ucomm channel. Its founding record names the place as an
entity, its owner, its frame of reference, the roles it gives, the version
of the world's rules it follows, and the version of OntoDAG's registry it
was written for. The channel's id is bound to that record, so a place cannot
change its owner, its frame, its roles or its rules and stay the same
channel.

ucomm has no "place" profile, so the channel leaves the profile unset and
carries the hash of the founding record in the genesis nonce."""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from typing import Any

from ontodag import prelude
from ontodag.dag import OntoDAG
from ontodag.dimensions import REGISTRY_VERSION, registry_compatible
from ucomm.encoding import content_hash
from ucomm.envelope import (
    Genesis,
    MediaKind,
    Membership,
    Ordering,
    Persistence,
    Privacy,
    WritePolicy,
)

from .entity import ADMIT, MOVE, SPEAK, Founding, FoundingError, is_id

# Rule 2 of an owned place: consent comes as a role, and the role lists what
# its holder may do without asking again. A visitor may speak. A guest may
# also move, and bring and move what is theirs. A steward may also let
# others in.
VISITOR, GUEST, STEWARD = "visitor", "guest", "steward"
ROLES: dict[str, frozenset[str]] = {
    VISITOR: frozenset({SPEAK}),
    GUEST: frozenset({SPEAK, MOVE}),
    STEWARD: frozenset({SPEAK, MOVE, ADMIT}),
}

# A place's frame (section 4.2): none, when the place only contains; local,
# with positions in lengths along east, north and up from a corner; or the
# Earth, with positions as rectangles of latitude and longitude, which
# OntoDAG calls `geo`.
NO_FRAME, LOCAL, EARTH = "none", "local", "earth"
AXES: dict[str, tuple[str, ...]] = {
    NO_FRAME: (), LOCAL: ("east", "north", "up"), EARTH: ("geo",)}

# The version of the world's own rules: which events there are and when one
# counts. A place names the version it was founded under, and keeps it.
RULES = 1

_REGISTRY = re.compile(r"[0-9]{1,6}\.[0-9]{1,6}")
_RANGE = re.compile(r"[0-9A-Za-z./-]{1,64}")
_RECTANGLE = re.compile(r"[0-9.,-]{1,96}")
_FIELDS = ("place", "owner", "frame", "roles", "rules", "registry")

# One position: for each axis that is given, an exact range in OntoDAG's
# canonical spelling, sorted by axis. A position names no frame: it is read
# in the frame of the place the entity is in.
Position = tuple[tuple[str, str], ...]


class PlaceError(ValueError):
    """A place's founding record is malformed, or was written for another
    major version of OntoDAG's registry."""


class PositionError(ValueError):
    """A position does not fit the place's frame."""


@dataclass(frozen=True)
class PlaceFounding:
    """The founding record of one place.

    `place` is the place as an entity: its own founding record, which gives
    its id. `owner` is the id of the entity that owns it. `frame` is "none",
    "local" or "earth". `roles` lists the roles this place gives, sorted, from
    visitor, guest and steward. `rules` is the version of the world's rules
    the place follows, and `registry` the version of OntoDAG's registry the
    record was written for (section 4.3)."""

    place: Founding
    owner: str
    frame: str = NO_FRAME
    roles: tuple[str, ...] = (GUEST, STEWARD, VISITOR)
    rules: int = RULES
    registry: str = REGISTRY_VERSION

    def validate(self) -> None:
        """Raise PlaceError unless this record is well formed."""
        if not isinstance(self.place, Founding):
            raise PlaceError("place must be the founding record of the place as an entity")
        try:
            place_id = self.place.entity_id()
        except FoundingError as exc:
            raise PlaceError(f"place: {exc}") from exc
        if not is_id(self.owner):
            raise PlaceError("owner must be an entity's id: 64 lower-case hex digits")
        if self.owner == place_id:
            raise PlaceError("a place cannot own itself")
        if not isinstance(self.frame, str) or self.frame not in AXES:
            raise PlaceError(f"frame must be one of {', '.join(sorted(AXES))}")
        if not isinstance(self.roles, tuple) or any(
                not isinstance(role, str) or role not in ROLES for role in self.roles):
            raise PlaceError(f"roles must be a tuple of words from {', '.join(sorted(ROLES))}")
        if self.roles != tuple(sorted(set(self.roles))):
            raise PlaceError("roles must be sorted, each word once")
        if isinstance(self.rules, bool) or not isinstance(self.rules, int) or self.rules < 1:
            raise PlaceError("rules must be a version of the world's rules: 1 or more")
        if not isinstance(self.registry, str) or _REGISTRY.fullmatch(self.registry) is None:
            raise PlaceError("registry must be a version of OntoDAG's registry, such as 6.0")

    def place_hash(self) -> str:
        """The hash of this record: 64 hex digits."""
        self.validate()
        digest: str = content_hash(self)
        return digest

    def genesis(self) -> Genesis:
        """The ucomm channel this place is. Anyone may append to a log of
        their own in it; what counts is settled when the logs are replayed.
        The place is public (section 7.2)."""
        return Genesis(
            membership=Membership.OPEN,
            media=(MediaKind.TEXT,),
            persistence=Persistence.PERMANENT,
            privacy=Privacy.PUBLIC,
            ordering=Ordering.CAUSAL_DAG,
            write_policy=WritePolicy.ANYONE,
            nonce=f"swarmverse.place.{self.place_hash()}",
        )

    def channel_id(self) -> str:
        """The id of the place's channel, which every event in it names."""
        channel: str = self.genesis().channel_id()
        return channel

    @property
    def place_id(self) -> str:
        """The id of the place as an entity."""
        return self.place.entity_id()

    @property
    def axes(self) -> tuple[str, ...]:
        """The axes of the place's frame; none when the place only contains."""
        return AXES[self.frame]

    def readable(self) -> bool:
        """Can this reader replay the place? It must know the version of
        the rules the place follows. And a new major version of the registry
        can change how names are spelled, so a place written for another
        major version is refused, not guessed at."""
        return self.rules == RULES and bool(registry_compatible(self.registry))

    def position(self, at: object) -> Position:
        """The position that `at` spells in this place's frame, or
        PositionError. `at` maps an axis to a range, such as
        {"east": "1m..2m", "north": "0m..1m"}; it may leave axes out, and it
        may come from a stranger. In the Earth's frame the one axis is geo,
        and its range is a rectangle: {"geo": "47.49..47.50,19.03..19.05"}."""
        if not self.axes:
            raise PositionError("this place has no frame, so nothing in it has a position")
        if not isinstance(at, dict) or not at:
            raise PositionError("a position maps at least one axis to a range")
        position = []
        for axis in sorted(at, key=str):
            if axis not in self.axes:
                raise PositionError(f"{axis!r} is not an axis of this place's frame")
            position.append((axis, canonical_range(axis, at[axis])))
        return tuple(position)

    def to_json(self) -> dict[str, Any]:
        """The record as plain JSON values."""
        self.validate()
        return {"place": self.place.to_json(), "owner": self.owner, "frame": self.frame,
                "roles": list(self.roles), "rules": self.rules, "registry": self.registry}

    @classmethod
    def from_json(cls, value: object) -> PlaceFounding:
        """The record that `value` spells, or PlaceError. `value` may come
        from a stranger."""
        if not isinstance(value, dict) or sorted(value) != sorted(_FIELDS):
            raise PlaceError(f"a place's founding record has the fields {', '.join(_FIELDS)}")
        roles = value["roles"]
        if not isinstance(roles, list) or not all(isinstance(role, str) for role in roles):
            raise PlaceError("roles must be a list of words")
        try:
            place = Founding.from_json(value["place"])
        except FoundingError as exc:
            raise PlaceError(f"place: {exc}") from exc
        founding = cls(place=place, owner=value["owner"], frame=value["frame"],
                       roles=tuple(roles), rules=value["rules"], registry=value["registry"])
        founding.validate()
        return founding


@cache
def _ruler() -> Any:
    """An OntoDAG that knows the axes of a local frame, kept to spell ranges."""
    dag = OntoDAG()
    prelude.apply(dag)
    for axis in AXES[LOCAL]:
        dag.put(axis, ["linear-dimension(length)", "signed-dimension"])
    return dag


def canonical_range(axis: str, value: object) -> str:
    """The range that `value` spells along `axis`, as OntoDAG spells it, or
    PositionError. A position is a range and never a point: the width of the
    range is its precision (section 4.2). OntoDAG reads the range exactly;
    there are no floating-point numbers."""
    if axis == "geo":
        return rectangle(value)
    if not isinstance(value, str) or _RANGE.fullmatch(value) is None:
        raise PositionError(
            f"{axis}: a range is written with digits, letters, dots, slashes and "
            "minus signs, such as 1m..2.5m"
        )
    term = f"{axis}({value})"
    dag = _ruler()
    try:
        spelt: str | None = dag.canonical(term) if dag.is_term(term) else None
    except (ValueError, ArithmeticError) as exc:
        raise PositionError(f"{axis}: {exc}") from exc
    if spelt is None:
        raise PositionError(f"{axis}: {value!r} is not a range of lengths")
    inner = spelt[len(axis) + 1:-1]
    if ".." not in inner:
        raise PositionError(f"{axis}: {value!r} is a point; a position is a range")
    return inner


def rectangle(value: object) -> str:
    """The rectangle on the Earth that `value` spells, as OntoDAG spells it:
    south..north,west..east in decimal degrees. Or PositionError. A spot
    written as latitude,longitude is read as the rectangle that its digits
    cover, so 47.4979,19.0402 is about eleven metres from south to north:
    here too the width is the precision. A rectangle may cross the 180th
    meridian; then its west is the larger number."""
    if not isinstance(value, str) or _RECTANGLE.fullmatch(value) is None:
        raise PositionError(
            "geo: a rectangle is written south..north,west..east in decimal "
            "degrees, such as 47.49..47.50,19.03..19.05"
        )
    term = f"geo({value})"
    dag = _ruler()
    try:
        spelt: str | None = dag.canonical(term) if dag.is_term(term) else None
    except (ValueError, ArithmeticError) as exc:
        raise PositionError(f"geo: {exc}") from exc
    if spelt is None:
        raise PositionError(f"geo: {value!r} is not a rectangle on the Earth")
    return spelt[len("geo("):-1]


def ground(span: str) -> tuple[Fraction, Fraction, list[tuple[Fraction, Fraction]]]:
    """South, north, and the stretches of longitude of a rectangle in
    OntoDAG's spelling: one stretch, or two if it crosses the 180th
    meridian."""
    latitudes, longitudes = span.split(",")
    south, north = (Fraction(number) for number in latitudes.split(".."))
    west, east = (Fraction(number) for number in longitudes.split(".."))
    if west <= east:
        return south, north, [(west, east)]
    return south, north, [(west, Fraction(180)), (Fraction(-180), east)]


def has_area(span: str) -> bool:
    """Does the rectangle `span`, in OntoDAG's spelling, cover any ground?"""
    south, north, stretches = ground(span)
    return south < north and any(west < east for west, east in stretches)


def share_ground(one: str, other: str) -> bool:
    """Do two rectangles, in OntoDAG's spelling, share ground? Neighbours
    that meet along an edge or at a corner do not."""
    south, north, stretches = ground(one)
    south2, north2, stretches2 = ground(other)
    if max(south, south2) >= min(north, north2):
        return False
    return any(max(west, west2) < min(east, east2)
               for west, east in stretches for west2, east2 in stretches2)
