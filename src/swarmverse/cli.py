"""The command line: the world in text, for people (docs/DESIGN.md, D18).

    swarmverse person alice
    swarmverse place hall --as alice
    swarmverse thing bench --as alice
    swarmverse put bench hall --at east=1m..2m,north=0m..1m --as alice
    swarmverse look hall

Everything lives under one home directory: --home, or $SWARMVERSE_HOME, or
.swarmverse in the user's home. `--as NAME` says who signs; $SWARMVERSE_AS
gives a default.

An entity that was made elsewhere has no name in this home. It is shown,
and can be named in a command, as its maker's name for it, a tilde and
digits of its id: `bob~5243eae7`. `swarmverse name bob~5243eae7 bob` gives
it a name here."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from ucomm.envelope import Envelope

from . import events as ev
from .cells import cell_rectangle
from .entity import VERBS, Founding
from .place import AXES, EARTH, ROLES, PositionError
from .replay import State
from .spelling import spot as _spot
from .world import TILDE, Refused, World, WorldError

Command = Callable[[World, argparse.Namespace], str | None]


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command. Returns 0, or 1 if it could not be done."""
    parser = _parser()
    args = parser.parse_args(argv)
    home = args.home or os.environ.get("SWARMVERSE_HOME") or Path.home() / ".swarmverse"
    try:
        command: Command = args.run
        said = command(World(home), args)
        if said is not None:
            print(said)
    except Refused as exc:
        print(f"swarmverse: not done: {exc}", file=sys.stderr)
        return 1
    except (WorldError, ValueError) as exc:
        # The package's own errors for a malformed place, event, position or
        # record are ValueErrors: the message says what is wrong.
        print(f"swarmverse: {exc}", file=sys.stderr)
        return 1
    return 0


# --- the commands ---------------------------------------------------------------

def _person(world: World, args: argparse.Namespace) -> str:
    founding = world.person(args.name)
    return (f"{args.name} acts with a key of their own, kept in "
            f"{world.home / 'keys' / args.name}\nid {founding.entity_id()}")


def _helper(world: World, args: argparse.Namespace) -> str:
    can = tuple(sorted(set(args.can.split(",")))) if args.can else ("move", "speak")
    founding = world.person(args.name, owner=_who(args), can=can)
    return (f"{args.name} acts with a key of its own and is {_who(args)}'s; "
            f"it can {', '.join(founding.can)}\nid {founding.entity_id()}")


def _thing(world: World, args: argparse.Namespace) -> str:
    maker = _who(args)
    owner = None if args.nobodys else (args.owner or maker)
    founding = world.thing(maker, args.name, owner, can=("own",) if args.may_own else ())
    whose = "has no owner of its own" if owner is None else f"is {owner}'s"
    return f"{args.name} {whose}\nid {founding.entity_id()}"


def _place(world: World, args: argparse.Namespace) -> str:
    place = world.found(_who(args), args.name, frame=args.frame)
    return (f"{args.name} is a place of {_who(args)}'s\n"
            f"id {place.place_id}\nchannel {place.channel_id()}")


def _put(world: World, args: argparse.Namespace) -> str:
    world.know(args.place, args.entity)
    entity = world.entity(args.entity).entity_id()
    state = world.act(_who(args), args.place, ev.move(entity, at=_at(args.at)))
    return f"{args.entity} is in {args.place}{_spot(state.inside[entity])}"


def _ask(world: World, args: argparse.Namespace) -> str:
    name = args.entity or _who(args)
    world.know(args.place, name)
    world.act(_who(args), args.place, ev.ask(world.entity(name).entity_id(), at=_at(args.at)))
    return f"{name} asks to be let into {args.place}"


def _accept(world: World, args: argparse.Namespace) -> str:
    entity = world.entity(args.entity).entity_id()
    before = world.state(args.place)
    waiting = [key for key, asked in before.asks.items() if asked.entity == entity]
    if not waiting:
        raise WorldError(f"{args.entity} has not asked to be let into {args.place}")
    # The newest request is the asker's last word, for instance on where.
    newest = max(waiting, key=before.counted.index)
    state = world.act(_who(args), args.place, ev.accept(newest, role=args.role))
    role = state.roles.get(entity)
    return f"{args.entity} is in {args.place}" + (f" as {role}" if role else "")


def _give(world: World, args: argparse.Namespace) -> str:
    world.know(args.place, args.entity)
    world.act(_who(args), args.place, ev.give(world.entity(args.entity).entity_id(), args.role))
    return f"{args.entity} is {args.role} in {args.place}"


def _withdraw(world: World, args: argparse.Namespace) -> str:
    world.act(_who(args), args.place, ev.withdraw(world.entity(args.entity).entity_id()))
    return f"{args.entity} holds no role in {args.place}"


def _leave(world: World, args: argparse.Namespace) -> str:
    name = args.entity or _who(args)
    entity = world.entity(name).entity_id()
    inside = entity in world.state(args.place).inside
    world.act(_who(args), args.place, ev.leave(entity))
    if not inside:
        return f"{name} no longer asks to be let into {args.place}"
    return f"{name} has left {args.place}"


def _remove(world: World, args: argparse.Namespace) -> str:
    before = world.state(args.place)
    state = world.act(_who(args), args.place,
                      world.removal(args.place, args.entity, args.last))
    gone = sorted(world.name_of(entity) for entity in set(before.inside) - set(state.inside))
    return f"{args.entity} is removed from {args.place}" + (
        f"; out went {', '.join(gone)}" if gone else "")


def _destroy(world: World, args: argparse.Namespace) -> str:
    world.act(_who(args), args.place, ev.destroy(world.entity(args.entity).entity_id()))
    return f"{args.entity} is no more"


def _door(world: World, args: argparse.Namespace) -> str:
    entity = world.entity(args.thing).entity_id()
    target = None if args.shut else world.place(args.to)
    world.act(_who(args), args.place, ev.link(entity, target))
    if target is None:
        return f"{args.thing} in {args.place} leads nowhere"
    return f"{args.thing} in {args.place} leads to {args.to}"


def _go(world: World, args: argparse.Namespace) -> str:
    there = world.go(_who(args), args.door, tuple(args.take))
    company = f" with {', '.join(args.take)}" if args.take else ""
    return f"{_who(args)} went through {args.door} into {there}{company}"


def _name(world: World, args: argparse.Namespace) -> str:
    name = world.name_as(args.entity, args.name)
    return f"this home now knows {args.entity} as {name}"


def _look(world: World, args: argparse.Namespace) -> str:
    founding = world.place(args.place)
    state = world.state(args.place)
    axes = ", ".join(founding.axes)
    frame = ("over the Earth, in latitude and longitude"
             if founding.frame == EARTH
             else f"measured along {axes}" if axes else "with no frame")
    lines = [f"{args.place}: a place of {world.name_of(founding.owner)}'s, {frame}"]
    if not state.founded:
        return "\n".join([*lines, "not founded: its owner has not signed for it"])
    lines.append(f"root {world.filed(args.place).root}")

    def named(entities: Sequence[str]) -> list[tuple[str, str]]:
        return sorted((world.name_of(entity), entity) for entity in entities)

    def what(entity: str) -> str:
        owner = state.owner_of(entity)
        parts = [f"{world.name_of(owner)}'s"] if owner is not None else []
        if state.known[entity].place is not None:
            parts.append("a place")
        if state.known[entity].founding.acts:
            parts.append(state.roles.get(entity, "the owner" if entity == founding.owner
                                         else "no role"))
        return ", ".join(parts)

    rows = [(name, what(entity), _spot(state.inside[entity]).removeprefix(" at "))
            for name, entity in named(list(state.inside))]
    lines += ["", "inside" if rows else "inside: nothing"]
    lines += _table(rows)
    if state.links:
        lines += ["", "doors"]
        lines += [f"  {name} leads to {world.called(state.links[entity])}"
                  for name, entity in named(list(state.links))]
    if state.asks:
        lines += ["", "waiting to be let in"]
        lines += [f"  {world.name_of(asked.entity)}{_spot(asked.at)}"
                  for _, asked in sorted(state.asks.items())]
    away = [(name, state.roles[entity]) for name, entity in named(list(state.roles))
            if entity not in state.inside]
    if away:
        lines += ["", "may come back"] + [f"  {name}: {role}" for name, role in away]
    out = [name for name, entity in named(list(state.known))
           if state.known[entity].founding.key in state.out]
    if out:
        lines += ["", "removed", f"  {', '.join(out)}"]
    home = [(name, world.name_of(state.owner_of(entity) or ""))
            for name, entity in named(list(state.known))
            if entity not in state.inside and not state.known[entity].founding.acts
            and entity != founding.place_id and state.owner_of(entity) is not None]
    if home:
        lines += ["", "known here and at home"]
        lines += [f"  {name} ({owner}'s)" for name, owner in home]
    if not state.settled:
        holders = _holders(world, state)
        lines += ["", "not settled: this home has not read everything"]
        for event, keys in sorted(state.missing.items()):
            who = ", ".join(sorted(holders.get(key, key[:8]) for key in keys))
            lines.append(f"  an event that {who} pointed at was not read: {event[:8]}")
        lines += [f"  a request that was answered was not read: {request[:8]}"
                  for request in sorted(state.unmet)]
        lines += [f"  the log of {holders.get(key, key[:8])} was not read to the end"
                  for key in sorted(state.doubted())]
    return "\n".join(lines)


def _log(world: World, args: argparse.Namespace) -> str:
    state = world.state(args.place)
    refused = {refusal.event: refusal.reason for refusal in state.refusals}
    authors = _holders(world, state)
    lines = []
    counted = set(state.counted)
    read = world.events(args.place)
    # The replay left out what is not a signed event of this place. Those
    # come last: they have no place in the order.
    taken = [env for env in read if _hash(env) in counted or _hash(env) in refused]
    left_out = [env for env in read if _hash(env) not in counted and _hash(env) not in refused]
    place_in_order = {event: index for index, event in enumerate(state.order)}
    taken.sort(key=lambda env: place_in_order[_hash(env) or ""])
    for env in [*taken, *left_out]:
        op = ev.parse(env.inline)
        who = authors.get(env.author, str(env.author)[:8])
        said = _said(world, op) if op is not None else "something this version cannot read"
        mark = "yes" if _hash(env) in counted else "no "
        why = "" if _hash(env) in counted else (
            f"   ({refused.get(_hash(env) or '', 'not a signed event of this place')})")
        lines.append(f"{mark}  {who} {env.seq}: {said}{why}")
    return "\n".join(lines) if lines else f"nothing has been written in {args.place}"


def _hash(env: Envelope) -> str | None:
    """The hash of an event, or None for one that has no bytes to hash."""
    try:
        digest: str = env.event_hash()
    except (ValueError, TypeError, RecursionError, OverflowError):
        return None
    return digest


def _root(world: World, args: argparse.Namespace) -> str:
    filed = world.filed(*args.places)
    lines = [filed.root]
    lines += [f"clash: {world.name_of(clash.entity)}: {clash.what}" for clash in filed.clashes]
    return "\n".join(lines)


def _where(world: World, args: argparse.Namespace) -> str:
    places = world.where(args.entity)
    if not places:
        return f"{args.entity} is in no place that this home knows"
    if len(places) > 1:
        return f"{args.entity} is claimed by {' and '.join(places)}: a clash"
    return f"{args.entity} is in {places[0]}"


def _find(world: World, args: argparse.Namespace) -> str:
    filed = world.filed(*args.places)

    def spelt(term: str) -> str:
        def node(match: re.Match[str]) -> str:
            name = match.group(1)
            if name in world.names("entities") or TILDE in name:
                return f"({world.entity(name).node()})"
            if name in world.names("places"):       # a place that the home has learned of
                return f"({world.place(name).place.node()})"
            return match.group(0)
        return re.sub(r"\(([a-z0-9~-]+)\)", node, term)

    try:
        found = filed.find(*(spelt(term) for term in args.terms))
    except ValueError as exc:
        raise WorldError(str(exc)) from exc
    return "\n".join(sorted(world.name_of(entity) for entity in found)) if found else "nothing"


def _page(world: World, args: argparse.Namespace) -> str:
    from .page import page

    for place in args.places:
        world.place(place)
    text = page(world, args.places)
    if args.out is None:
        return text.rstrip("\n")
    Path(args.out).write_text(text, encoding="utf-8")
    return f"wrote {args.out}"


def _porthole(world: World, args: argparse.Namespace) -> str:
    from .porthole import porthole_world

    text = json.dumps(porthole_world(world, args.place), indent=2, sort_keys=True)
    if args.out is None:
        return text
    Path(args.out).write_text(text + "\n", encoding="utf-8")
    return f"wrote {args.out}"


def _serve(world: World, args: argparse.Namespace) -> None:
    """Speak MCP on standard input and output until the input ends."""
    from .agents import Server

    for place in args.places:
        world.place(place)                       # an unknown name fails now, not later
    who: str | None = args.who                   # only --as lets the agent act
    if who is not None:
        world.signer(who)                        # an unknown name fails now too

    def read():  # type: ignore[no-untyped-def]
        return World(world.home).filed(*args.places)    # a fresh look at the logs

    def act(command: Sequence[str]) -> str:
        assert who is not None
        return run_as(world.home, who, command)

    Server(read, name="+".join(args.places), act=act if who else None, who=who).serve()


# The commands an agent may give through the server: those that act in the
# world or read it. Not those that make keys or write files elsewhere.
AGENT_COMMANDS = ("thing", "place", "put", "ask", "accept", "give", "withdraw", "leave",
                  "remove", "destroy", "door", "go", "look", "log", "where", "root")


def run_as(home: Path, who: str, command: Sequence[str]) -> str:
    """One command of this command line, given by an agent that signs as
    `who` in the world kept at `home`. Returns what the command says.
    Raises WorldError if an agent may not give the command, if it is
    malformed, or if it is not done."""
    if (not isinstance(command, list | tuple) or not command
            or not all(isinstance(word, str) for word in command)):
        raise WorldError("a command is a list of words, such as [\"look\", \"hall\"]")
    if command[0] not in AGENT_COMMANDS:
        raise WorldError(f"{command[0]!r} is not a command an agent may give; "
                         f"the commands are {', '.join(AGENT_COMMANDS)}")
    said = io.StringIO()
    try:
        with contextlib.redirect_stderr(said), contextlib.redirect_stdout(said):
            args = _parser().parse_args(list(command))
    except SystemExit:
        raise WorldError(said.getvalue().strip() or "the command is malformed") from None
    if args.who is not None or args.home is not None:
        raise WorldError("the server says who signs and where the world is kept")
    args.who = who
    answer: str | None = args.run(World(home, only=who), args)
    return answer or ""


# --- helpers ----------------------------------------------------------------------

def _who(args: argparse.Namespace) -> str:
    who: str | None = args.who or os.environ.get("SWARMVERSE_AS")
    if not who:
        raise WorldError("say who signs: --as NAME, or set SWARMVERSE_AS")
    return who


def _holders(world: World, state: State) -> dict[str, str]:
    """Who acts with each key: those whose key this home holds, and then
    the entities of the place whose key has itself signed for them. A
    founding record alone proves nothing, whatever name the home has given
    its entity: its maker may have named somebody else's key."""
    holders: dict[str, str] = {}
    mine = set(world.names("keys"))
    for name in world.names("entities"):
        key = world.entity(name).key
        if key is not None and name in mine:
            holders.setdefault(key, name)
    for entity in sorted(state.proven):
        key = state.records[entity].key
        if key is not None:
            holders.setdefault(key, world.name_of(entity))
    return holders


def _at(text: str | None) -> dict[str, str] | None:
    """`east=1m..2m,north=0m..1m` as a position. A rectangle on the Earth
    holds a comma of its own: `geo=47.49..47.50,19.03..19.05`."""
    if not text:
        return None
    at: dict[str, str] = {}
    for part in re.split(r",(?=[a-z]+=)", text):
        axis, eq, span = part.partition("=")
        if not eq or not axis or not span or axis in at:
            raise WorldError(f"a position reads like east=1m..2m,north=0m..1m, not {text!r}")
        if axis == "h3":                        # a cell is an index: the rectangle is kept
            try:
                axis, span = "geo", cell_rectangle(span)
            except PositionError as exc:
                raise WorldError(str(exc)) from exc
        at[axis] = span
    return at


def _table(rows: Sequence[tuple[str, ...]]) -> list[str]:
    if not rows:
        return []
    widths = [max(len(row[col]) for row in rows) for col in range(len(rows[0]))]
    return ["  " + "  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True))
            .rstrip() for row in rows]


def _said(world: World, op: ev.Op) -> str:
    kind = op["op"]
    if kind == ev.MAKE:
        founding: Founding = ev.founding_of(op)
        owner = f", {world.name_of(op['owner'])}'s" if op["owner"] else ""
        return (f"make {world.name_of(founding.entity_id())}{owner}"
                + (", a place" if op["place"] else ""))
    if kind == ev.ACCEPT:
        return f"accept {op['ask'][:8]}" + (f" as {op['role']}" if op["role"] else "")
    name = world.name_of(op["entity"])
    if kind in (ev.ASK, ev.MOVE):
        at = op["at"]
        spot = " at " + ", ".join(f"{a} {s}" for a, s in sorted(at.items())) if at else ""
        return f"{kind} {name}{spot}"
    if kind == ev.REMOVE:
        return f"remove {name}" + (f", last {op['last']}" if op["last"] is not None else "")
    if kind == ev.GIVE:
        return f"give {name} {op['role']}"
    if kind == ev.LINK:
        target = ev.place_of(op)
        return f"link {name} to {target.place.name}" if target else f"link {name} to nothing"
    return f"{kind} {name}"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="swarmverse", description="A shared world, in text.",
        epilog="Keys are kept as plain files under the home directory. "
               "Use this to try the world out, not to guard anything of value.")
    parser.add_argument("--home", help="the directory that holds this world "
                        "(default: $SWARMVERSE_HOME, or ~/.swarmverse)")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def add(name: str, run: Command, help_: str, signed: bool = True,
            ) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=help_, description=help_)
        sub.set_defaults(run=run, who=None)
        if signed:
            sub.add_argument("--as", dest="who", metavar="NAME", help="who signs")
        return sub

    sub = add("person", _person, "a new key, and one who acts with it", signed=False)
    sub.add_argument("name")
    sub = add("helper", _helper, "one who acts with a key of its own and has an owner")
    sub.add_argument("name")
    sub.add_argument("--can", help=f"what it can do, from {','.join(VERBS)} "
                     "(default: move,speak)")
    sub = add("thing", _thing, "a thing that does not act")
    sub.add_argument("name")
    whose = sub.add_mutually_exclusive_group()
    whose.add_argument("--owner", help="its owner (default: whoever makes it)")
    whose.add_argument("--nobodys", action="store_true",
                       help="no owner of its own: it belongs to the owner of the place")
    sub.add_argument("--may-own", action="store_true", help="it may own, as a company does")
    sub = add("place", _place, "found a place")
    sub.add_argument("name")
    sub.add_argument("--frame", choices=sorted(AXES), default="local",
                     help="local: positions in lengths along east, north and up (default). "
                          "earth: positions as rectangles of latitude and longitude")
    sub = add("put", _put, "bring an entity into a place, or move it there")
    sub.add_argument("entity")
    sub.add_argument("place")
    sub.add_argument("--at", help="a position, like east=1m..2m,north=0m..1m")
    sub = add("ask", _ask, "ask to be let into a place")
    sub.add_argument("place")
    sub.add_argument("entity", nargs="?", help="what asks (default: whoever signs)")
    sub.add_argument("--at")
    sub = add("accept", _accept, "say yes to one who has asked")
    sub.add_argument("place")
    sub.add_argument("entity")
    sub.add_argument("--role", choices=sorted(ROLES))
    sub = add("give", _give, "give a role")
    sub.add_argument("place")
    sub.add_argument("entity")
    sub.add_argument("role", choices=sorted(ROLES))
    sub = add("withdraw", _withdraw, "take a role away, or lay down one's own")
    sub.add_argument("place")
    sub.add_argument("entity")
    sub = add("leave", _leave, "leave a place, take a thing home, or take a request back")
    sub.add_argument("place")
    sub.add_argument("entity", nargs="?", help="what leaves (default: whoever signs)")
    sub = add("remove", _remove, "send an entity out of one's place")
    sub.add_argument("place")
    sub.add_argument("entity")
    sub.add_argument("--last", type=int, metavar="N",
                     help="the last of their events that still counts, as `log` numbers "
                          "them (default: the last one that the owner has read)")
    sub = add("destroy", _destroy, "destroy an entity of one's own")
    sub.add_argument("place")
    sub.add_argument("entity")
    sub = add("door", _door, "say where a thing in a place leads")
    sub.add_argument("place")
    sub.add_argument("thing")
    leads = sub.add_mutually_exclusive_group(required=True)
    leads.add_argument("--to", help="the place it leads to")
    leads.add_argument("--shut", action="store_true", help="it leads nowhere")
    sub = add("go", _go, "go through a door")
    sub.add_argument("door")
    sub.add_argument("--with", dest="take", nargs="+", default=[], metavar="THING",
                     help="things to take along")
    sub = add("name", _name, "give an entity that was made elsewhere a name in this home",
              signed=False)
    sub.add_argument("entity", help="as the views spell it, like bob~5243eae7")
    sub.add_argument("name", nargs="?", help="the name here (default: its maker's name for it)")
    sub = add("look", _look, "see a place as it stands", signed=False)
    sub.add_argument("place")
    sub = add("log", _log, "the events of a place in order, and whether each counts",
              signed=False)
    sub.add_argument("place")
    sub = add("root", _root, "the root that names the state of one or more places",
              signed=False)
    sub.add_argument("places", nargs="+", metavar="place")
    sub = add("where", _where, "the place an entity is in", signed=False)
    sub.add_argument("entity")
    sub = add("find", _find, "ask the store, for instance: find hall --where 'owned-by(alice)'",
              signed=False)
    sub.add_argument("places", nargs="+", metavar="place")
    sub.add_argument("--where", dest="terms", nargs="+", required=True, metavar="TERM",
                     help="terms that all hold, such as 'in(hall)', 'owned-by(alice)', door, "
                          "acts")
    sub = add("serve", _serve, "serve the store of one or more places to AI agents: "
              "MCP on standard input and output. Read-only, unless --as names who "
              "the agent signs as")
    sub.add_argument("places", nargs="+", metavar="place")
    sub = add("page", _page, "one or more places as they stand, as one HTML page",
              signed=False)
    sub.add_argument("places", nargs="+", metavar="place")
    sub.add_argument("--out", metavar="FILE", help="write the page there, not to the screen")
    sub = add("porthole", _porthole, "a place measured in metres as a world.json for "
              "porthole, the 3D view", signed=False)
    sub.add_argument("place")
    sub.add_argument("--out", metavar="FILE", help="write the file there, not to the screen")
    return parser


if __name__ == "__main__":
    sys.exit(main())
