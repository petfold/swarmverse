"""An entity's founding record and its id (docs/DESIGN.md, section 5.5).

An entity is anything with an identity in the world: a bench, a room, a
person, an AI agent, a dog, a company. Its id is the hash of its founding
record, and that record names nothing that can change: not the owner and
not the place. So an entity can move, and later be given away, and stay the
same entity.

The hash is ucomm's `content_hash`, the one that gives a channel and an
event their ids: SHA-256 over JSON with sorted keys."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from ucomm.encoding import content_hash
from ucomm.signing import hex_bytes

# What an entity can do at all (section 5.3): let others in, move itself,
# own, speak. A place can narrow the list for as long as the entity is
# inside it (section 7, rule 2), and can never widen it.
ADMIT, MOVE, OWN, SPEAK = "admit", "move", "own", "speak"
VERBS = (ADMIT, MOVE, OWN, SPEAK)

_NAME = re.compile(r"[a-z](?:[a-z0-9-]{0,30}[a-z0-9])?")
_ID = re.compile(r"[0-9a-f]{64}")
_FIELDS = ("maker", "name", "key", "can")


class FoundingError(ValueError):
    """A founding record is malformed."""


def is_address(value: object) -> bool:
    """True iff `value` is an address in the one spelling ucomm writes: 40
    lower-case hex digits."""
    return isinstance(value, str) and hex_bytes(value, 20) is not None


def is_name(value: object) -> bool:
    """True iff `value` can be an entity's name: 1 to 32 lower-case letters,
    digits or hyphens, starting with a letter and not ending with a hyphen."""
    return isinstance(value, str) and _NAME.fullmatch(value) is not None


def is_id(value: object) -> bool:
    """True iff `value` is spelt like an entity's id: 64 lower-case hex digits."""
    return isinstance(value, str) and _ID.fullmatch(value) is not None


@dataclass(frozen=True)
class Founding:
    """The founding record of one entity.

    `maker` is the address of whoever wrote the record. `name` is a short
    word the maker gives the entity; it tells the maker's entities apart,
    and since it is part of the id it never changes. `key` is the entity's
    own address if it acts by itself, and None if others act for it. `can`
    lists what the entity can do at all, sorted."""

    maker: str
    name: str
    key: str | None = None
    can: tuple[str, ...] = ()

    def validate(self) -> None:
        """Raise FoundingError unless this record is well formed."""
        if not is_address(self.maker):
            raise FoundingError("maker must be an address: 40 lower-case hex digits")
        if not is_name(self.name):
            raise FoundingError(
                "name must be 1 to 32 lower-case letters, digits or hyphens, "
                "starting with a letter and not ending with a hyphen"
            )
        if self.key is not None and not is_address(self.key):
            raise FoundingError("key must be an address, or None if the entity does not act")
        if not isinstance(self.can, tuple) or not all(isinstance(v, str) for v in self.can):
            raise FoundingError("can must be a tuple of words")
        if any(verb not in VERBS for verb in self.can):
            raise FoundingError(f"can holds a word outside {', '.join(VERBS)}")
        if self.can != tuple(sorted(set(self.can))):
            raise FoundingError("can must be sorted, each word once")
        if self.key is None and any(verb != OWN for verb in self.can):
            raise FoundingError(
                "an entity that does not act can only own: moving itself, speaking "
                "and letting others in need a key"
            )

    def entity_id(self) -> str:
        """The entity's id: 64 hex digits, the hash of this record."""
        self.validate()
        digest: str = content_hash(self)
        return digest

    def node(self) -> str:
        """The name the entity is filed under in a store: its name, a dot and
        its id. The name alone could belong to several entities."""
        return f"{self.name}.{self.entity_id()}"

    @property
    def acts(self) -> bool:
        """Does the entity act by itself, that is, hold a key?"""
        return self.key is not None

    @property
    def may_own(self) -> bool:
        return OWN in self.can

    def to_json(self) -> dict[str, Any]:
        """The record as plain JSON values."""
        self.validate()
        return {"maker": self.maker, "name": self.name, "key": self.key, "can": list(self.can)}

    @classmethod
    def from_json(cls, value: object) -> Founding:
        """The record that `value` spells, or FoundingError. `value` may come
        from a stranger, so nothing about it is assumed."""
        if not isinstance(value, dict) or sorted(value) != sorted(_FIELDS):
            raise FoundingError(f"a founding record has the fields {', '.join(_FIELDS)}")
        can = value["can"]
        if not isinstance(can, list) or not all(isinstance(v, str) for v in can):
            raise FoundingError("can must be a list of words")
        founding = cls(maker=value["maker"], name=value["name"], key=value["key"],
                       can=tuple(can))
        founding.validate()
        return founding
