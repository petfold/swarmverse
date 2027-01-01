"""A world on one machine, for the command line (docs/DESIGN.md, decisions
D18 and D26).

The first version of swarmverse runs without a network. A home directory
holds what will later live on Swarm: the log of each author, as a record
store on disk, and the founding records of the entities and places that the
home knows by name.

The home also holds the keys of those who act from this machine, as plain
files. That is enough for trying the world out. It is not a safe place for
a key that guards anything of value.

A home can read a place that was written elsewhere: it needs the place's
founding record (`learn`) and the logs, which until they live on Swarm are
copied into the home's `logs` folder. The entities that others made have no
name in this home. They go by the name their maker gave them, a tilde and
the first digits of their id, as in `bob~5243eae7`, until the home gives
them a name of its own (`name_as`)."""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from typing import Any

from recordstore import DirBytesStore, FilePointer, RecordStore
from swarmfs.signer import Signer
from ucomm.envelope import Envelope
from ucomm.signing import address_of
from ucomm.store import RecordStoreAuthorLog

from . import events as ev
from .author import Author
from .entity import VERBS, Founding, FoundingError, is_id, is_name
from .events import Op
from .filing import Filed, file
from .place import LOCAL, PlaceError, PlaceFounding
from .replay import NO_REQUEST, PAST_UNREAD, Entity, State, last_of, replay

# What stands between the name and the digits of an entity made elsewhere.
# No name that a home or a maker gives can hold it.
TILDE = "~"
# How many digits of the id `name_of` shows, and how many more at a time
# when two entities would otherwise be spelt alike.
DIGITS = 8


class WorldError(Exception):
    """What was asked cannot be done; the message says why."""


class Refused(WorldError):
    """The event would not count in the place, so it was not written."""


class World:
    """The entities, places, keys and logs under one home directory.

    With `only`, the world signs with the key kept under that name and with
    no other, whatever else the home holds. An agent that acts for one key
    holder gets such a world."""

    def __init__(self, home: str | os.PathLike[str], only: str | None = None) -> None:
        self.home = Path(home)
        self.only = only
        self._stores: dict[str, RecordStore] = {}
        # The founding records that the places read so far carry, by id.
        self._records: dict[str, Founding] = {}

    # --- names --------------------------------------------------------------

    def entity(self, name: str) -> Founding:
        """The founding record of the entity that the home knows as `name`.
        An entity made elsewhere, which the home has no name for, goes by
        the spelling that `name_of` gives it, such as `bob~5243eae7`."""
        if TILDE in name:
            return self._met(name)[1].founding
        return Founding.from_json(self._load("entities", name)["founding"])

    def owner(self, name: str) -> str | None:
        """The id of the owner that `name` was made with, or None."""
        if TILDE in name:
            return self._met(name)[1].owner
        owner: str | None = self._load("entities", name)["owner"]
        return owner

    def place(self, name: str) -> PlaceFounding:
        """The founding record of the place that the home knows as `name`."""
        return PlaceFounding.from_json(self._load("places", name))

    def names(self, kind: str) -> list[str]:
        """The names the home knows: `kind` is entities, places or keys."""
        folder = self.home / kind
        if not folder.is_dir():
            return []
        return sorted(path.stem if kind != "keys" else path.name for path in folder.iterdir())

    def name_of(self, entity: str) -> str:
        """The name the home has for the entity with id `entity`.

        An entity that the home has no name for was made elsewhere. If a
        place that this world has read carries its founding record, it goes
        by the name its maker gave it, a tilde and the first eight digits of
        its id: `bob~5243eae7`. The name is the maker's word and anybody may
        choose the same one, so the digits are what tells two entities
        apart; more are shown if eight would not. With no record at hand it
        goes by the digits alone."""
        for name in self.names("entities"):
            if self.entity(name).entity_id() == entity:
                return name
        for name in self.names("places"):
            if self.place(name).place_id == entity:
                return name
        record = self._records.get(entity)
        if record is None:
            return entity[:DIGITS]
        digits = DIGITS
        while digits < len(entity) and any(
                other != entity and theirs.name == record.name
                and other.startswith(entity[:digits])
                for other, theirs in self._records.items()):
            digits += DIGITS
        return f"{record.name}{TILDE}{entity[:digits]}"

    def name_as(self, spelt: str, name: str | None = None) -> str:
        """Give the entity `spelt`, which was made elsewhere, a name in this
        home: `name`, or else the name its maker gave it. From then on the
        home knows it by that name. Returns the name."""
        entity, record = self._met(spelt)
        for known in self.names("entities"):
            if self.entity(known).entity_id() == entity:
                raise WorldError(f"this home knows that entity as {known} already")
        name = record.founding.name if name is None else name
        if not is_name(name):
            raise WorldError(f"{name!r} is not a name: use lower-case letters, digits "
                             f"and hyphens, starting with a letter")
        self._free(name)
        self._save("entities", name, {"founding": record.founding.to_json(),
                                      "owner": record.owner})
        return name

    def signer(self, name: str) -> Signer:
        """The key that the home keeps under `name`."""
        if self.only is not None and name != self.only:
            raise WorldError(
                f"{name} does not sign here: this world signs as {self.only} alone")
        path = self.home / "keys" / _checked_name(name)
        if not path.is_file():
            raise WorldError(f"this home holds no key for {name}")
        return Signer(bytes.fromhex(path.read_text(encoding="ascii").strip()))

    # --- making ---------------------------------------------------------------

    def person(self, name: str, owner: str | None = None,
               can: tuple[str, ...] = VERBS) -> Founding:
        """A new entity that acts: a fresh key, and a founding record that
        the key itself makes. Without `owner` it is a person or a sovereign
        agent. With `owner`, the name of one who acts from this home, it is
        that one's helper, and its owner makes the record."""
        self._free(name)
        key = secrets.token_bytes(32)
        address: str = address_of(Signer(key))
        maker: str = address if owner is None else address_of(self.signer(owner))
        founding = self._founding(maker=maker, name=name, key=address, can=can)
        folder = self.home / "keys"
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = folder / name
        path.touch(mode=0o600)
        path.write_text(key.hex() + "\n", encoding="ascii")
        self._save("entities", name, {
            "founding": founding.to_json(),
            "owner": None if owner is None else self.entity(owner).entity_id(),
        })
        return founding

    def thing(self, maker: str, name: str, owner: str | None,
              can: tuple[str, ...] = ()) -> Founding:
        """A new entity that does not act, made by `maker`, who acts from
        this home. `owner` is the name of its owner, or None for a thing
        with no owner of its own."""
        self._free(name)
        founding = self._founding(maker=address_of(self.signer(maker)), name=name, can=can)
        self._save("entities", name, {
            "founding": founding.to_json(),
            "owner": None if owner is None else self.entity(owner).entity_id(),
        })
        return founding

    def found(self, owner: str, name: str, frame: str = LOCAL) -> PlaceFounding:
        """A new place that `owner` makes, owns and founds."""
        thing = self.thing(owner, name, owner)
        try:
            place = PlaceFounding(place=thing, owner=self.entity(owner).entity_id(),
                                  frame=frame)
            place.validate()
        except PlaceError as exc:
            (self.home / "entities" / f"{name}.json").unlink()
            raise WorldError(str(exc)) from exc
        self._save("places", name, place.to_json())
        self.know(name, name)
        return place

    def learn(self, place: PlaceFounding) -> str:
        """Keep the founding record of a place that somebody else founded,
        for instance one that a door leads to. Returns the name it has here.
        A place that this version cannot replay is not kept."""
        name = self.called(place)
        if name not in self.names("places"):
            if not place.readable():
                raise WorldError(
                    f"{place.place.name} follows rules {place.rules} and was written for "
                    f"registry {place.registry}; this version cannot read it")
            self._save("places", name, place.to_json())
        return name

    def called(self, place: PlaceFounding) -> str:
        """The name that `place` has in this home, or would get if the home
        learned of it: its own name, with the first digits of its channel
        added if another place or entity here has that name already."""
        taken = set(self.names("places")) | set(self.names("entities"))
        for name in self.names("places"):
            if self.place(name) == place:
                return name
        name, channel = place.place.name, place.channel_id()
        digits = 0
        while name in taken:
            digits += 8
            name = f"{place.place.name}-{channel[:digits]}"
        return name

    # --- acting ---------------------------------------------------------------

    def events(self, place: str) -> list[Envelope]:
        """Every event of `place` in the logs that the home holds."""
        channel = self.place(place).channel_id()
        folder = self.home / "logs"
        if not folder.is_dir():
            return []
        return [env for address in sorted(path.name for path in folder.iterdir())
                for env in RecordStoreAuthorLog(self._store(address), channel, address)]

    def state(self, place: str) -> State:
        """The place as it stands."""
        state = replay(self.place(place), self.events(place))
        self._records.update(state.records)
        return state

    def filed(self, *places: str) -> Filed:
        """The present facts of `places` as one store."""
        return file([self.state(place) for place in places])

    def act(self, who: str, place: str, op: Op) -> State:
        """`who` signs `op` in `place`. The event is written only if it
        counts; otherwise Refused says why. Returns the place as it stands
        afterwards."""
        founding = self.place(place)
        signer = self.signer(who)
        author = Author(signer, self._store(address_of(signer)))
        seen = self.events(place)
        draft = author.draft(founding, op, seen)
        state = replay(founding, [*seen, draft])
        for refusal in state.refusals:
            if refusal.event == draft.event_hash():
                if refusal.reason == NO_REQUEST and op.get("ask") in state.asks:
                    # The request waits, but the draft could not point at it.
                    raise Refused(PAST_UNREAD)
                raise Refused(refusal.reason)
        author.keep(draft)
        return state

    def know(self, place: str, name: str) -> None:
        """Make the entity `name` known in `place`, and its owners before
        it, unless they are known already. Each record is signed by its
        maker, whose key must be in this home."""
        state = self.state(place)
        founding = self.entity(name)
        if founding.entity_id() in state.known:
            return
        owner = self.owner(name)
        if owner is not None:
            self.know(place, self.name_of(owner))
        record = self.place(name) if name in self.names("places") else None
        for holder in self.names("keys") if self.only is None else [self.only]:
            if address_of(self.signer(holder)) == founding.maker:
                self.act(holder, place, ev.make(founding, owner=owner, place=record))
                return
        raise WorldError(f"only its maker can make {name} known in {place}, "
                         f"and this home does not hold the maker's key")

    def removal(self, place: str, name: str, last: int | None = None) -> Op:
        """The event with which the owner of `place` removes `name`. For one
        who acts it names the last of their events that the owner accepts:
        `last`, or else the last that the owner has read. That is one which
        this home holds with all that it points at, or which an event of
        the owner's has in its past. A lower number also takes back what
        they did after it."""
        founding = self.entity(name)
        if founding.key is None or last is not None:
            return ev.remove(founding.entity_id(), last=last)
        owner = self.state(place).records.get(self.place(place).owner)
        return ev.remove(founding.entity_id(), last=last_of(
            self.events(place), founding.key, None if owner is None else owner.key))

    def where(self, name: str) -> list[str]:
        """The names of the places, among those the home knows, that
        `name` is in. More than one means a clash (section 4.3)."""
        entity = self.entity(name).entity_id()
        return [place for place in self._readable() if entity in self.state(place).inside]

    def through(self, door: str) -> tuple[str, str]:
        """The place that the door `door` is in, and the place it leads to,
        both by the names they have here."""
        entity = self.entity(door).entity_id()
        for place in self._readable():
            target = self.state(place).links.get(entity)
            if target is not None:
                return place, self.learn(target)
        raise WorldError(f"{door} is not a door in any place that this home knows")

    def go(self, who: str, door: str, things: tuple[str, ...] = ()) -> str:
        """`who` goes through `door` and takes `things` along: each leaves
        the place the door is in and enters the place it leads to. A door
        gives no consent, so the entry is tried first; if it would not count
        nobody leaves. Returns the name of the place entered."""
        here, there = self.through(door)
        going = [self.entity(name).entity_id() for name in (who, *things)]
        for name, entity in zip((who, *things), going, strict=True):
            self.know(there, name)
            self._would_count(who, there, ev.move(entity))
        for entity in going:
            if entity in self.state(here).inside:
                self.act(who, here, ev.leave(entity))
            self.act(who, there, ev.move(entity))
        return there

    # --- inside ---------------------------------------------------------------

    def _met(self, spelt: str) -> tuple[str, Entity]:
        """The id of the one entity that `spelt` names, and what a place of
        this home knows of it. `spelt` is the name its maker gave it, a
        tilde and the first digits of its id."""
        name, _, digits = spelt.partition(TILDE)
        if not name or not digits or not is_id(digits.ljust(64, "0")):
            raise WorldError(f"{spelt!r} is not a name: an entity that was made elsewhere "
                             f"is spelt like bob{TILDE}5243eae7")
        found: dict[str, Entity] = {}
        for place in self._readable():
            for entity, record in self.state(place).known.items():
                if record.founding.name == name and entity.startswith(digits):
                    found.setdefault(entity, record)
        if not found:
            raise WorldError(f"no place that this home knows has an entity called {spelt}")
        if len(found) > 1:
            raise WorldError(f"{spelt} fits {len(found)} entities: give more digits of the id")
        return next(iter(found.items()))

    def _would_count(self, who: str, place: str, op: Op) -> None:
        founding = self.place(place)
        signer = self.signer(who)
        seen = self.events(place)
        draft = Author(signer, self._store(address_of(signer))).draft(founding, op, seen)
        for refusal in replay(founding, [*seen, draft]).refusals:
            if refusal.event == draft.event_hash():
                raise Refused(f"in {place}: {refusal.reason}")

    def _store(self, address: str) -> RecordStore:
        if address not in self._stores:
            folder = self.home / "logs" / address
            folder.mkdir(parents=True, exist_ok=True)
            self._stores[address] = RecordStore(
                DirBytesStore(str(folder / "blobs")),
                pointer=FilePointer(str(folder / "root"), keep_history=False))
        return self._stores[address]

    def _founding(self, **fields: Any) -> Founding:
        try:
            founding = Founding(**fields)
            founding.validate()
        except FoundingError as exc:
            raise WorldError(str(exc)) from exc
        return founding

    def _readable(self) -> list[str]:
        """The places of this home that this version can replay."""
        return [name for name in self.names("places") if self.place(name).readable()]

    def _free(self, name: str) -> None:
        if any((self.home / kind / f"{_checked_name(name)}.json").exists()
               for kind in ("entities", "places")):
            raise WorldError(f"this home knows a {name} already; choose another name")

    def _load(self, kind: str, name: str) -> Any:
        path = self.home / kind / f"{_checked_name(name)}.json"
        if not path.is_file():
            what = {"entities": "entity", "places": "place"}[kind]
            raise WorldError(f"this home knows no {what} called {name}")
        return json.loads(path.read_text(encoding="utf-8"))

    def _save(self, kind: str, name: str, value: Any) -> None:
        folder = self.home / kind
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{_checked_name(name)}.json").write_text(
            json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _checked_name(name: str) -> str:
    """A name is used as a file name, so it must be a plain word."""
    if not name or not all(c.isascii() and (c.isalnum() or c == "-") for c in name):
        raise WorldError(f"{name!r} is not a name: use letters, digits and hyphens")
    return name
