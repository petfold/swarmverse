"""Filing: from the present facts of places to an OntoDAG store and its root
(docs/DESIGN.md, sections 4, 6.3 and 9).

OntoDAG's merge only grows, so it cannot carry a move. The order of events
therefore lives in the channel, and `replay` works out the present facts.
`file` puts those facts into a fresh OntoDAG store. From the same facts
OntoDAG reaches the same root in whatever order they are filed, so two
readers who hold the same history hold the same 32 bytes.

How a fact is filed:

    where an entity is        in(<place>)
    its position              frame(<place>) and east(...), north(...), up(...)
    whose it is               owned-by(<owner>)
    what it is                entity, place, acts, can-move, can-own, ...
    the role it holds         guest(<place>), steward(<place>), visitor(<place>)
    where a door leads        door and to(<place>)
    a log not read to the end unread(<place>), on a node log.<address>
    an accepted request that
    was not read              unread(<place>), on a node request.<hash>
    what that puts in doubt   doubt(<place>)

An entity is filed under its name, a dot and its id. A position names its
frame, because `east(0m..5m)` alone would mix the rooms (section 4.3).

OntoDAG would take a thing in two unrelated places, and a thing with two
owners. The world does not (decision D16). Inside one place the replay sees
to that. Where a reader files several places together and they disagree
about an entity, `file` files neither claim and reports the clash."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from ontodag import prelude
from ontodag.eager import EagerOntoDAG
from recordstore import MemoryBytesStore, RecordStore

from .entity import VERBS, Founding
from .place import AXES, LOCAL, ROLES, PlaceFounding, Position
from .replay import State

TWO_PLACES = "in two places at once"
TWO_OWNERS = "two owners"
TWO_FOUNDINGS = "two founding records for one place"
DESTROYED = "destroyed in one place and still known in another"
CIRCLE = "inside itself: a circle of places"

# What every store declares before any fact, so that equal facts give equal
# roots: the two relations beside OntoDAG's own `in`, the axes of a local
# frame, the kinds, and one relation for each role. Only entities are filed
# under `entity`, so asking for `entity` lists them and nothing else.
DECLARATIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("owned-by", ("transitive-dimension",)),    # whose it is; carries through
    ("frame", ("graph-dimension",)),            # the frame a position is read in
    *((axis, ("linear-dimension(length)", "signed-dimension")) for axis in AXES[LOCAL]),
    ("entity", ()),
    ("place", ()),                              # others can be in it
    ("acts", ()),                               # holds a key and signs what it does
    *((f"can-{verb}", ()) for verb in VERBS),
    *((role, ("graph-dimension",)) for role in sorted(ROLES)),
    ("door", ()),                               # a thing that leads to a place
    ("to", ("graph-dimension",)),               # the place a door leads to
    ("unread", ("graph-dimension",)),           # a log of the place not read to the end
    ("doubt", ("graph-dimension",)),            # what such a log could change
)


@dataclass(frozen=True)
class Clash:
    """Places that were filed together disagree about `entity`. `what` says
    how, and `between` holds what they name: the ids of the places for an
    entity in two places at once, the ids of the owners for an entity with
    two owners (an empty string stands for "no owner"), the channels for a
    place with two founding records, and the ids of the places that still
    know an entity which was destroyed in another."""

    what: str
    entity: str
    between: tuple[str, ...]


@dataclass(frozen=True)
class Filed:
    """The facts of one or more places as a store. `root` names the state:
    64 hex digits. `nodes` maps the id of each entity that is filed to the
    name it is filed under. `clashes` lists what the places disagree about;
    those claims are not in the store. `links` maps the id of each door
    that is filed to the founding record of the place it leads to.
    `unread` maps the id of a place to the addresses whose logs there were
    not read to the end; what they sign for is filed as last read, and
    marked as in doubt. `unmet` maps the id of a place to the hashes of the
    requests that were accepted there and that the reader has not read."""

    dag: Any
    root: str
    nodes: dict[str, str]
    clashes: tuple[Clash, ...] = ()
    links: dict[str, PlaceFounding] = field(default_factory=dict)
    unread: dict[str, tuple[str, ...]] = field(default_factory=dict)
    unmet: dict[str, tuple[str, ...]] = field(default_factory=dict)
    missing: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def find(self, *terms: str) -> list[str]:
        """The ids of the entities filed under all of `terms`, such as
        `in(<place>)` and `owned-by(<owner>)`, sorted by the name they are filed
        under."""
        ids = {name: entity for entity, name in self.nodes.items()}
        found = sorted(item.name for item in self.dag.get(list(terms)) if item.name in ids)
        return [ids[name] for name in found]

    def names(self, *terms: str) -> list[str]:
        """Like `find`, but the short names of the entities."""
        return [self.nodes[entity].split(".")[0] for entity in self.find(*terms)]

    def within(self, place: str, **ranges: str) -> list[str]:
        """The ids of the entities whose position in the frame of the place
        with id `place` lies within `ranges`, such as east="0m..5m", or
        geo="47..48,19..20" in a world over the Earth. A local position
        needs its place (section 4.3), so this is the way to ask for one."""
        frame = f"frame({self.nodes[place]})"
        return self.find(frame, *(f"{axis}({span})" for axis, span in sorted(ranges.items())))


def file(states: Iterable[State]) -> Filed:
    """File the present facts of `states` in a fresh store in memory. Each
    state is one place, given once. A place that nobody founded files
    nothing, unless its reader could not read all of it: then the store
    says so, and files no more than the place and what was not read."""
    by_channel: dict[str, State] = {}
    unfounded: dict[str, State] = {}
    for state in states:
        channel = state.place.channel_id()
        if channel in by_channel or channel in unfounded:
            raise ValueError("the same place is given twice")
        if state.founded:
            by_channel[channel] = state
        elif not state.settled:
            unfounded[channel] = state
    channels: dict[str, list[str]] = {}
    for channel, state in by_channel.items():
        channels.setdefault(state.place.place_id, []).append(channel)
    # A place can also be known as a place inside another: a plot in a
    # world, a room in a house. Its maker gave its founding record there.
    plots: dict[str, PlaceFounding] = {}
    for state in by_channel.values():
        for entity, known in state.known.items():
            if known.place is not None:
                plots[entity] = known.place
                if known.place.channel_id() not in channels.setdefault(entity, []):
                    channels[entity].append(known.place.channel_id())
    # A place with two founding records in force has two histories and no
    # order between them. Neither is filed.
    clashes = [Clash(TWO_FOUNDINGS, place, tuple(sorted(claimed)))
               for place, claimed in channels.items() if len(claimed) > 1]
    places = {place: by_channel[claimed[0]]
              for place, claimed in channels.items()
              if len(claimed) == 1 and claimed[0] in by_channel}

    # What was destroyed in one place is no more in any (rule 3). A place
    # that was destroyed holds nothing.
    gone = {entity for state in places.values() for entity in state.destroyed}
    still: dict[str, list[str]] = {place: [place] for place in places if place in gone}
    places = {place: state for place, state in places.items() if place not in gone}
    foundings: dict[str, Founding] = {}
    owners: dict[str, set[str | None]] = {}
    where: dict[str, list[tuple[str, Position | None]]] = {}
    for place, state in places.items():
        for entity, known in state.known.items():
            if entity in gone:
                if place not in still.setdefault(entity, []):
                    still[entity].append(place)
                continue
            foundings[entity] = known.founding
            owners.setdefault(entity, set()).add(None if known.owner in gone else known.owner)
        for entity, position in state.inside.items():
            if entity not in gone:
                where.setdefault(entity, []).append((place, position))
    clashes += [Clash(DESTROYED, entity, tuple(sorted(known_in)))
                for entity, known_in in still.items()]
    clashes += [Clash(TWO_OWNERS, entity, tuple(sorted(owner or "" for owner in named)))
                for entity, named in owners.items() if len(named) > 1]
    clashes += [Clash(TWO_PLACES, entity, tuple(sorted(place for place, _ in found)))
                for entity, found in where.items() if len(found) > 1]
    # The den lies in the lair and the lair in the den: each place allows
    # it, and together they make a circle. Whoever is on the circle is
    # filed in none of its places, as with two places at once.
    lies_in = {entity: found[0][0] for entity, found in where.items() if len(found) == 1}
    circling: set[str] = set()
    for start in lies_in:
        passed, current = [start], lies_in[start]
        while current in lies_in and current not in passed:
            passed.append(current)
            current = lies_in[current]
        if current == start:
            circling.add(start)
            clashes.append(Clash(CIRCLE, start, tuple(sorted(passed))))

    facts: dict[str, set[str]] = {}
    nodes: dict[str, str] = {}

    def node(entity: str) -> str:
        """The name `entity` is filed under; files what it is on first use."""
        founding = foundings[entity]
        name = founding.node()
        if name not in facts:
            nodes[entity] = name
            facts[name] = {"entity"} | {f"can-{verb}" for verb in founding.can}
            if founding.acts:
                facts[name].add("acts")
            (owner,) = owners[entity] if len(owners[entity]) == 1 else (None,)
            if owner is not None:
                facts[name].add(f"owned-by({node(owner)})")
        return name

    meta: dict[str, dict[str, Any]] = {}
    links: dict[str, PlaceFounding] = {}
    for place, state in places.items():
        here = node(place)
        facts[here].add("place")
        meta[here] = {"channel": state.place.channel_id(), "frame": state.place.frame,
                      "roles": list(state.place.roles), "rules": state.place.rules,
                      "registry": state.place.registry}
        for entity, role in state.roles.items():
            if entity not in gone:
                facts[node(entity)].add(f"{role}({here})")
    for entity, found in where.items():
        if len(found) > 1 or entity in circling:
            node(entity)                        # filed, and in neither place
            continue
        ((place, position),) = found
        terms, here = facts[node(entity)], node(place)
        terms.add(f"in({here})")
        if position is not None:
            terms.add(f"frame({here})")
            terms.update(f"{axis}({span})" for axis, span in position)
        target = places[place].links.get(entity)
        if target is not None and target.place_id not in gone:
            # A door. The place it leads to may be known here by nothing but
            # the door, so its record is kept with the door.
            foundings.setdefault(target.place_id, target.place)
            owners.setdefault(target.place_id, {None})
            terms.update(("door", f"to({node(target.place_id)})"))
            meta[node(entity)] = {**meta.get(node(entity), {}), "to": target.to_json()}
            links[entity] = target
        land_owner = places[place].place.owner
        if (places[place].landbound(entity) and len(owners[entity]) == 1
                and land_owner not in gone):
            # A thing with no owner of its own belongs to the owner of the
            # place it lies in (section 6.4).
            terms.add(f"owned-by({node(land_owner)})")

    # A place that another place knows as a place, and that this reader has
    # not replayed: the store says that it is a place and keeps its record,
    # so that a reader can find its channel.
    for entity, name in nodes.items():
        if entity in plots and entity not in places and len(channels[entity]) == 1:
            plot = plots[entity]
            facts[name].add("place")
            meta[name] = {**meta.get(name, {}), "channel": plot.channel_id(),
                          "frame": plot.frame, "roles": list(plot.roles),
                          "rules": plot.rules, "registry": plot.registry}

    # A log that could not be read counts as unknown, never as empty (D17).
    # So the store says which logs were not read to the end and which
    # accepted requests were not read, and its root cannot be taken for the
    # root of a reader who read everything.
    unread: dict[str, tuple[str, ...]] = {}
    unmet: dict[str, tuple[str, ...]] = {}
    missing: dict[str, tuple[str, ...]] = {}
    logs: dict[str, set[str]] = {}
    for channel in sorted(unfounded):
        state = unfounded[channel]
        place = state.place.place_id
        if place in gone or place in places or len(channels.get(place, ())) > 1:
            continue                            # filed, clashing or destroyed
        foundings.setdefault(place, state.place.place)
        owners.setdefault(place, {None})
    for state in (*places.values(), *(unfounded[channel] for channel in sorted(unfounded))):
        place = state.place.place_id
        if state.settled or place not in foundings or place in gone:
            continue
        here = node(place)
        doubted = sorted(set(unread.get(place, ())) | state.doubted())
        if doubted:
            unread[place] = tuple(doubted)
        if state.unmet:
            unmet[place] = tuple(sorted(set(unmet.get(place, ())) | state.unmet))
        for address in doubted:
            logs.setdefault(f"log.{address}", set()).add(f"unread({here})")
        for request in state.unmet:
            logs.setdefault(f"request.{request}", set()).add(f"unread({here})")
        if state.missing:
            missing[place] = tuple(sorted(set(missing.get(place, ())) | set(state.missing)))
        for event in state.missing:
            logs.setdefault(f"event.{event}", set()).add(f"unread({here})")
        if not state.founded:
            facts[here].add(f"doubt({here})")
            continue
        for entity in list(nodes):
            if entity in state.known and state.in_doubt(entity):
                facts[nodes[entity]].add(f"doubt({here})")

    dag = EagerOntoDAG(RecordStore(MemoryBytesStore()))
    prelude.apply(dag)
    for name, parents in DECLARATIONS:
        dag.put(name, list(parents))
    by_name = {name: entity for entity, name in nodes.items()}
    for name in sorted(facts):                 # every entity first, so that a
        kept = {**foundings[by_name[name]].to_json(), **meta.get(name, {})}
        dag.put(name, ["entity"], meta=kept)   # term can name any of them
    for name in sorted(facts):
        dag.put(name, sorted(facts[name]))
    for name in sorted(logs):
        dag.put(name, sorted(logs[name]))
    root: str = dag.commit()
    return Filed(dag=dag, root=root, nodes=nodes, links=links, unread=unread, unmet=unmet,
                 missing=missing,
                 clashes=tuple(sorted(clashes, key=lambda c: (c.what, c.entity))))
