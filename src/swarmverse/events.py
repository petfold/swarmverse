"""The events of a place (docs/DESIGN.md, section 7.4).

An event is one signed ucomm envelope in the place's channel. What it says
is a small JSON object, carried inline:

    make      here is an entity, and this is its owner (or it has none);
              if it is a place, this is its founding record
    ask       let this entity into the place
    accept    yes to that request, with a role if the entity acts
    move      this entity is now here, or at this position
    leave     this entity leaves the place
    remove    the owner sends this entity out of the place
    give      this entity holds this role from now on
    withdraw  this entity holds no role from now on
    destroy   this entity is no more
    link      this thing is a door, and leads to that place

The functions below build these objects. `encode` gives the bytes that an
author signs, and `parse` reads bytes that a stranger signed. `parse` checks
the shape only; whether the event counts is settled at replay."""

from __future__ import annotations

import json
from typing import Any

from ucomm.encoding import canonical_bytes

from .entity import Founding, FoundingError, is_id
from .place import ROLES, PlaceError, PlaceFounding

MAKE, ASK, ACCEPT, MOVE, LEAVE = "make", "ask", "accept", "move", "leave"
REMOVE, GIVE, WITHDRAW, DESTROY, LINK = "remove", "give", "withdraw", "destroy", "link"

# The fields of each kind of event, beside "op".
FIELDS: dict[str, tuple[str, ...]] = {
    MAKE: ("founding", "owner", "place"),
    ASK: ("entity", "at"),
    ACCEPT: ("ask", "role"),
    MOVE: ("entity", "at"),
    LEAVE: ("entity",),
    REMOVE: ("entity", "last"),
    GIVE: ("entity", "role"),
    WITHDRAW: ("entity",),
    DESTROY: ("entity",),
    LINK: ("entity", "to"),
}

MAX_BYTES = 2048        # an event is small: the largest holds one founding record
MAX_SEQ = 2**53         # a whole number that JSON keeps exact


class EventError(ValueError):
    """An event is malformed."""


Op = dict[str, Any]


def make(founding: Founding, owner: str | None = None,
         place: PlaceFounding | None = None) -> Op:
    """Here is an entity. `owner` is the id of its owner, or None if it has
    none. Only the maker's signature makes it count. If the entity is a
    place, `place` is its founding record: with it the place can stand in a
    larger place as a place, and a reader can find its channel."""
    return _checked({"op": MAKE, "founding": founding.to_json(), "owner": owner,
                     "place": None if place is None else place.to_json()})


def ask(entity: str, at: dict[str, str] | None = None) -> Op:
    """Let `entity` into the place, at `at` if a position is given."""
    return _checked({"op": ASK, "entity": entity, "at": at})


def accept(ask: str, role: str | None = None) -> Op:
    """Yes to the request whose event hash is `ask`. An entity that acts
    comes in with `role`; a thing takes none."""
    return _checked({"op": ACCEPT, "ask": ask, "role": role})


def move(entity: str, at: dict[str, str] | None = None) -> Op:
    """`entity` is now at `at`. Without `at` it is in the place and has no
    position. An entity that was outside comes in."""
    return _checked({"op": MOVE, "entity": entity, "at": at})


def leave(entity: str) -> Op:
    """`entity` leaves the place. Rule 4: this needs nobody's consent."""
    return _checked({"op": LEAVE, "entity": entity})


def remove(entity: str, last: int | None = None) -> Op:
    """The owner sends `entity` out. If the entity acts, `last` is the number
    of the last of its events that the owner accepts (rule 5); 0 accepts
    none. For a thing `last` is None."""
    return _checked({"op": REMOVE, "entity": entity, "last": last})


def give(entity: str, role: str) -> Op:
    """`entity` holds `role` from now on."""
    return _checked({"op": GIVE, "entity": entity, "role": role})


def withdraw(entity: str) -> Op:
    """`entity` holds no role from now on."""
    return _checked({"op": WITHDRAW, "entity": entity})


def destroy(entity: str) -> Op:
    """`entity` is no more. Only its owner's signature makes this count."""
    return _checked({"op": DESTROY, "entity": entity})


def link(entity: str, to: PlaceFounding | None) -> Op:
    """`entity`, a thing in the place, is a door that leads to the place whose
    founding record is `to`. With None it leads nowhere any more. A door
    gives no consent: whoever goes through it enters the other place under
    that place's own rules."""
    return _checked({"op": LINK, "entity": entity,
                     "to": None if to is None else to.to_json()})


def place_of(op: Op) -> PlaceFounding | None:
    """The founding record of the place that a `link` event leads to."""
    return None if op["to"] is None else PlaceFounding.from_json(op["to"])


def as_place(op: Op) -> PlaceFounding | None:
    """The founding record of the place that a `make` event says the entity
    is, or None if it says nothing of the kind."""
    return None if op["place"] is None else PlaceFounding.from_json(op["place"])


def encode(op: Op) -> bytes:
    """The bytes that carry `op` inside an envelope: canonical JSON, so one
    event has one spelling."""
    encoded: bytes = canonical_bytes(_checked(op))
    if len(encoded) > MAX_BYTES:
        raise EventError(f"an event holds at most {MAX_BYTES} bytes")
    return encoded


def parse(inline: object) -> Op | None:
    """The event that `inline` spells, or None if it spells none. The bytes
    may come from a stranger. An event of a kind this version does not know
    is None too, and so does not count."""
    if not isinstance(inline, bytes) or len(inline) > MAX_BYTES:
        return None
    try:
        op = json.loads(inline.decode("utf-8"), object_pairs_hook=_no_twice,
                        parse_constant=_no_constant)
        _check(op)
        spelt_once = canonical_bytes(op) == inline
    except (ValueError, TypeError, RecursionError):
        return None
    return op if spelt_once else None


def founding_of(op: Op) -> Founding:
    """The founding record that a `make` event carries."""
    return Founding.from_json(op["founding"])


def _no_twice(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise EventError("a field is given twice")
    return result


def _no_constant(name: str) -> Any:
    raise EventError(f"{name} is not a JSON value")


def _checked(op: Op) -> Op:
    _check(op)
    return op


def _check(op: object) -> None:
    """Raise EventError unless `op` has the shape of one of the events."""
    if not isinstance(op, dict) or not isinstance(op.get("op"), str):
        raise EventError("an event is an object with a field op")
    kind = op["op"]
    if kind not in FIELDS:
        raise EventError(f"unknown kind of event: {kind!r}")
    if sorted(op) != sorted(("op", *FIELDS[kind])):
        raise EventError(f"a {kind} event has the fields op, {', '.join(FIELDS[kind])}")
    for field in FIELDS[kind]:
        _CHECKS[field](kind, op[field])


def _check_entity(kind: str, value: object) -> None:
    if not is_id(value):
        raise EventError(f"{kind}: entity must be an entity's id")


def _check_hash(kind: str, value: object) -> None:
    if not is_id(value):
        raise EventError(f"{kind}: ask must be the hash of an event")


def _check_owner(kind: str, value: object) -> None:
    if value is not None and not is_id(value):
        raise EventError(f"{kind}: owner must be an entity's id, or null")


def _check_founding(kind: str, value: object) -> None:
    try:
        Founding.from_json(value)
    except FoundingError as exc:
        raise EventError(f"{kind}: {exc}") from exc


def _check_at(kind: str, value: object) -> None:
    if value is None:
        return
    if not isinstance(value, dict) or not 1 <= len(value) <= 3:
        raise EventError(f"{kind}: at maps one to three axes to ranges, or is null")
    for axis, text in value.items():
        if not isinstance(axis, str) or not isinstance(text, str):
            raise EventError(f"{kind}: at maps the name of an axis to a range")
        if not 1 <= len(axis) <= 16 or not 1 <= len(text) <= 96:
            raise EventError(f"{kind}: an axis or a range in at is too long or empty")


def _check_role(kind: str, value: object) -> None:
    if value is None and kind == ACCEPT:
        return
    if not isinstance(value, str) or value not in ROLES:
        raise EventError(f"{kind}: role must be one of {', '.join(sorted(ROLES))}")


def _check_to(kind: str, value: object) -> None:
    if value is None:
        return
    try:
        PlaceFounding.from_json(value)
    except (PlaceError, FoundingError) as exc:
        raise EventError(f"{kind}: {exc}") from exc


def _check_last(kind: str, value: object) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= MAX_SEQ:
        raise EventError(f"{kind}: last must be a whole number from 0, or null")


_CHECKS = {
    "entity": _check_entity,
    "ask": _check_hash,
    "owner": _check_owner,
    "founding": _check_founding,
    "at": _check_at,
    "role": _check_role,
    "last": _check_last,
    "to": _check_to,
    "place": _check_to,
}
