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
    whose it is               of(<owner>)
    what it is                entity, place, acts, can-move, can-own, ...
    the role it holds         guest(<place>), steward(<place>), visitor(<place>)

An entity is filed under its name, a dot and its id. A position names its
frame, because `east(0m..5m)` alone would mix the rooms (section 4.3)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from ontodag import prelude
from ontodag.eager import EagerOntoDAG
from recordstore import MemoryBytesStore, RecordStore

from .entity import VERBS
from .place import AXES, LOCAL, ROLES
from .replay import State

# What every store declares before any fact, so that equal facts give equal
# roots: the two relations beside OntoDAG's own `in`, the axes of a local
# frame, the kinds, and one relation for each role.
DECLARATIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("of", ("transitive-dimension",)),          # whose it is; carries through
    ("frame", ("graph-dimension",)),            # the frame a position is read in
    *((axis, ("linear-dimension(length)", "signed-dimension")) for axis in AXES[LOCAL]),
    ("entity", ()),
    ("place", ("entity",)),                     # others can be in it
    ("acts", ("entity",)),                      # holds a key and signs what it does
    *((f"can-{verb}", ("entity",)) for verb in VERBS),
    *((role, ("graph-dimension",)) for role in sorted(ROLES)),
)


@dataclass(frozen=True)
class Filed:
    """The facts of one or more places as a store. `root` names the state:
    64 hex digits. `nodes` maps the id of each entity that is filed to the
    name it is filed under."""

    dag: Any
    root: str
    nodes: dict[str, str]

    def find(self, *terms: str) -> list[str]:
        """The ids of the entities filed under all of `terms`, such as
        `in(<place>)` and `of(<owner>)`, sorted by the name they are filed
        under."""
        ids = {name: entity for entity, name in self.nodes.items()}
        found = sorted(item.name for item in self.dag.get(list(terms)) if item.name in ids)
        return [ids[name] for name in found]

    def names(self, *terms: str) -> list[str]:
        """Like `find`, but the short names of the entities."""
        return [self.nodes[entity].split(".")[0] for entity in self.find(*terms)]


def file(states: Iterable[State]) -> Filed:
    """File the present facts of `states` in a fresh store in memory."""
    facts: dict[str, set[str]] = {}
    meta: dict[str, dict[str, Any]] = {}
    nodes: dict[str, str] = {}
    for state in states:
        _collect(state, facts, meta, nodes)
    dag = EagerOntoDAG(RecordStore(MemoryBytesStore()))
    prelude.apply(dag)
    for name, parents in DECLARATIONS:
        dag.put(name, list(parents))
    for name in sorted(facts):                 # every entity first, so that a
        dag.put(name, ["entity"], meta=meta[name])     # term can name any of them
    for name in sorted(facts):
        dag.put(name, sorted(facts[name]))
    root: str = dag.commit()
    return Filed(dag=dag, root=root, nodes=nodes)


def _collect(state: State, facts: dict[str, set[str]], meta: dict[str, dict[str, Any]],
             nodes: dict[str, str]) -> None:
    """Add what `state` says to `facts`: for each entity, by the name it is
    filed under, the terms it is filed under."""
    if not state.founded:
        return                                  # nobody has signed for this place

    def node(entity: str) -> str:
        founding = state.known[entity].founding
        name = founding.node()
        if name not in facts:
            nodes[entity] = name
            meta[name] = founding.to_json()
            facts[name] = {"entity"} | {f"can-{verb}" for verb in founding.can}
            if founding.acts:
                facts[name].add("acts")
            owner = state.known[entity].owner
            if owner is not None:
                facts[name].add(f"of({node(owner)})")
        return name

    here = node(state.place.place_id)
    facts[here].add("place")
    meta[here] = {**meta[here], "channel": state.place.channel_id(),
                  "frame": state.place.frame, "roles": list(state.place.roles),
                  "rules": state.place.rules, "registry": state.place.registry}
    for entity, position in state.inside.items():
        terms = facts[node(entity)]
        terms.add(f"in({here})")
        if position is not None:
            terms.add(f"frame({here})")
            terms.update(f"{axis}({span})" for axis, span in position)
    for entity, role in state.roles.items():
        facts[node(entity)].add(f"{role}({here})")
