"""Replay: from the events of a place to its present facts (docs/DESIGN.md,
sections 7.5 and 9).

A reader collects the signed events of a place from the logs of its
authors. `replay` checks them, puts them into one order, and applies them
one by one under the rules of the place. The order is the channel's, with
each event of the owner's ahead of all that it had not read. What comes out
is the place as it stands: which entities are known, which are inside and
where, who holds which role, and which events did not count and why.

The result depends only on the set of events, never on the order in which
the reader collected them."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from ucomm.envelope import Envelope, EventKind
from ucomm.signing import verify_envelope

from . import events as ev
from .entity import ADMIT, MOVE, Founding
from .events import MAX_SEQ, Op
from .place import (
    EARTH,
    ROLES,
    PlaceError,
    PlaceFounding,
    Position,
    PositionError,
    has_area,
    share_ground,
)

# Why an author's log counts no further.
MISSING = "an earlier event of this author has not been read, so this one waits"
FORKED = "the author signed two events with one number, so the log counts no further"
LOOSE = "this event does not point at its author's previous one, so the log counts no further"
NO_REQUEST = "no such request is waiting"


@dataclass(frozen=True)
class Entity:
    """An entity as a place knows it: its founding record, and the id of its
    owner, or None if it has no owner of its own. `place` is its founding
    record as a place, if its maker said that it is one."""

    founding: Founding
    owner: str | None
    place: PlaceFounding | None = None


@dataclass(frozen=True)
class Ask:
    """A request to enter that nobody has answered yet."""

    entity: str
    at: Position | None
    author: str


@dataclass(frozen=True)
class Refusal:
    """An event that did not count, and why."""

    event: str
    author: str
    seq: int
    op: str | None
    reason: str


@dataclass
class State:
    """One place as it stands after its events.

    `known` holds every entity that was made known here and not destroyed.
    `inside` maps the id of each entity in the place to its position, or to
    None if it has none. A known entity that is not inside is at home, in
    its owner's keeping, or simply outside if it has no owner (section
    7.1). `roles` maps the id of an entity to the role it holds. `asks`
    holds the requests to enter that wait for an answer, by the hash of the
    asking event. `links` maps the id of each door in the place to the
    founding record of the place it leads to. `destroyed` holds the ids of
    the entities that are no more. `records` holds every founding record
    that the place's events carry, by id, whether or not its making counted.

    `bars` holds, for each key that the owner has removed, the stretches of
    its log that do not count (rule 5): a pair (after, until) shuts out the
    events numbered above `after` and below `until`, and an `until` of None
    means that the stretch has no end yet. `out` holds the keys that are
    removed and not let back in at the end of the events.

    `unread` holds the addresses whose logs the reader could not read to
    the end, as the reader said when it asked for the replay. `gaps` maps
    an address to the number of the first event of its log that is missing
    though a later one was read. `unmet` holds the hashes of the requests
    that somebody who may let others in has accepted, and that the reader
    has not read or that wait behind a gap. `missing` maps the hash of an
    event that the reader has not read to the keys whose events count here
    and have it in their past: where those events fall in the order is not
    known for sure. A log that cannot be read counts as unknown, never as
    empty (decision D17): see `doubted`, `settled` and `in_doubt`.

    `made` maps the id of each entity to the hash of the event that made
    it known here. An honest event that names an entity points at that
    event, so a reader who lacks the making can tell.

    `order` holds the hashes of all the events that the replay took, in
    the order in which it applied them, whether they counted or not.

    `proven` holds the ids of the entities whose key has itself signed for
    them here. A founding record names a key, and its maker may have named
    somebody else's: a removal falls on a key only for a proven entity.

    `whole` holds the hashes of the events whose whole past is among the
    events read. `heads` lists the newest events that count: each is whole,
    and is pointed at by no other such event. Each comes with its author.
    `unbroken` holds the hashes of the events that stand in their author's
    unbroken log. What a writer who has read all this points at is worked
    out from these: see `newest_read`."""

    place: PlaceFounding
    founded: bool = False
    known: dict[str, Entity] = field(default_factory=dict)
    inside: dict[str, Position | None] = field(default_factory=dict)
    roles: dict[str, str] = field(default_factory=dict)
    asks: dict[str, Ask] = field(default_factory=dict)
    links: dict[str, PlaceFounding] = field(default_factory=dict)
    destroyed: set[str] = field(default_factory=set)
    records: dict[str, Founding] = field(default_factory=dict)
    bars: dict[str, list[tuple[int, int | None]]] = field(default_factory=dict)
    out: set[str] = field(default_factory=set)
    unread: set[str] = field(default_factory=set)
    gaps: dict[str, int] = field(default_factory=dict)
    unmet: set[str] = field(default_factory=set)
    missing: dict[str, set[str]] = field(default_factory=dict)
    made: dict[str, str] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)
    proven: set[str] = field(default_factory=set)
    whole: set[str] = field(default_factory=set)
    heads: list[tuple[str, str]] = field(default_factory=list)
    unbroken: set[str] = field(default_factory=set)
    refusals: list[Refusal] = field(default_factory=list)
    counted: list[str] = field(default_factory=list)

    @property
    def owner_key(self) -> str | None:
        """The address whose signature rules the place: the key of its owner.
        None if no event of the place carries the owner's founding record."""
        owner = self.records.get(self.place.owner)
        return owner.key if owner is not None else None

    def keys_for(self, entity: str) -> set[str]:
        """The keys that sign for `entity`: its own, and those of its owners
        going up. For a thing with no owner of its own, the key of the
        place's owner."""
        if self.landbound(entity):
            return {self.owner_key} if self.owner_key is not None else set()
        keys: set[str] = set()
        seen: set[str] = set()
        current: str | None = entity
        while current is not None and current not in seen and current in self.known:
            seen.add(current)
            key = self.known[current].founding.key
            if key is not None:
                keys.add(key)
            current = self.known[current].owner
        return keys

    def standing(self, key: str) -> bool:
        """Does `key` matter in the place as it stands? It does if it made
        the place, is the owner's, holds a role, or signs for something that
        is inside."""
        return (key in (self.owner_key, self.place.place.maker)
                or any(self.known[entity].founding.key == key for entity in self.roles)
                or any(key in self.keys_for(entity) for entity in self.inside))

    def those_who_matter(self) -> set[str]:
        """Every key that matters in the place as it stands (`standing`),
        found in one pass over the roles and over what is inside. Asking
        `standing` of each key in turn goes over all of these every time."""
        keys = {self.place.place.maker}
        if self.owner_key is not None:
            keys.add(self.owner_key)
        for entity in self.roles:
            key = self.known[entity].founding.key
            if key is not None:
                keys.add(key)
        for entity in self.inside:
            keys |= self.keys_for(entity)
        return keys

    def doubted(self) -> set[str]:
        """The keys whose logs may say more than the reader has read: those
        the reader could not read to the end, and those with a gap, if the
        key matters here. What these keys sign for is not known for sure."""
        matter = self.those_who_matter() if self.gaps else set()
        return set(self.unread) | {key for key in self.gaps if key in matter}

    def blurred(self) -> set[str]:
        """The keys with an event that counts and has an unread event in
        its past. Where such an event falls in the order is not known for
        sure, and so neither is what it did."""
        return {key for keys in self.missing.values() for key in keys}

    @property
    def settled(self) -> bool:
        """Has the reader read all that matters: every such log to the end,
        every request that was accepted, and the whole past of every event
        that counts?"""
        return not self.doubted() and not self.unmet and not self.missing

    def in_doubt(self, entity: str) -> bool:
        """Might `entity` stand otherwise than this state shows, because a
        log that could change it was not read to the end? If the owner's log
        is such a log, or if the reader could not even tell whether the
        place is founded, everything in the place is in doubt."""
        doubted = self.doubted()
        if doubted and (not self.founded or self.owner_key in doubted):
            return True
        return bool(self.keys_for(entity) & (doubted | self.blurred()))

    def keeping(self, owner: str) -> list[str]:
        """The ids of the known entities that are `owner`'s and in its
        keeping: at home, as far as this place can tell (section 7.1)."""
        return sorted(entity for entity in self.known
                      if entity not in self.inside and self.owner_of(entity) == owner)

    def first_key(self, entity: str) -> str | None:
        """The key that is nearest to `entity`: its own if it acts, or else
        that of the first of its owners, going up, that acts."""
        seen: set[str] = set()
        current: str | None = entity
        while current is not None and current not in seen:
            seen.add(current)
            known = self.known.get(current)
            if known is None:
                return None
            if known.founding.key is not None:
                return known.founding.key
            current = known.owner
        return None

    def landbound(self, entity: str) -> bool:
        """Is `entity` a thing with no owner of its own: one that does not
        act, may not own and names no owner? Such a thing belongs to the
        owner of the place it lies in (section 6.4)."""
        known = self.known.get(entity)
        return (known is not None and known.owner is None
                and not known.founding.acts and not known.founding.may_own)

    def owner_of(self, entity: str) -> str | None:
        """The id of the owner of `entity` as this place sees it: the owner
        it was made with, or the owner of the place for a thing with no
        owner of its own. None for an entity that has no owner."""
        if self.landbound(entity):
            return self.place.owner
        known = self.known.get(entity)
        return known.owner if known is not None else None

    def acts_for(self, address: str, entity: str) -> bool:
        """May `address` sign for `entity`? It may if it is the entity's own
        key, or the key of its owner, or of its owner's owner, and so on
        (sections 5.1 and 6.1). For a thing with no owner of its own, the
        key of the place's owner signs (section 6.4)."""
        if self.landbound(entity):
            return address == self.owner_key
        seen: set[str] = set()
        current: str | None = entity
        while current is not None and current not in seen:
            seen.add(current)
            known = self.known.get(current)
            if known is None:
                return False
            if known.founding.key == address:
                return True
            current = known.owner
        return False

    def may(self, address: str, verb: str) -> bool:
        """May `address` do `verb` in this place? The owner's key may do
        everything. Another key may do what the role of its entity lists, as
        far as that entity can do it at all (rule 2)."""
        if address == self.owner_key:
            return True
        for entity, role in self.roles.items():
            founding = self.known[entity].founding
            if founding.key == address and verb in ROLES[role] and verb in founding.can:
                return True
        return False


def replay(place: PlaceFounding, events: Iterable[Envelope],
           unread: Iterable[str] = ()) -> State:
    """The state of `place` after `events`.

    Events of other channels, and events whose signature does not verify,
    are left out as if they had not been collected. Every other event either
    counts or is listed in the state's refusals with the reason.

    `unread` names the addresses whose logs the reader could not read to
    the end. Their logs count as unknown, not as empty: the state says so,
    and its root differs from that of a reader who read everything."""
    place.validate()
    if not place.readable():
        raise PlaceError(
            f"the place follows rules {place.rules} and was written for registry "
            f"{place.registry}; this reader cannot replay it"
        )
    channel = place.channel_id()
    mine = [env for env in events if _belongs(env, channel)]
    ordered = in_order(mine)
    unbroken, stopped = _unbroken(ordered)
    ops = {env.event_hash(): ev.parse(env.inline) for env in ordered}
    authors = {env.event_hash(): env.author for env in ordered}
    state = State(place=place, unread=set(unread))
    for made in ops.values():
        if made is not None and made["op"] == ev.MAKE:
            record = ev.founding_of(made)
            state.records[record.entity_id()] = record
    late = _late_twins(place, ordered, ops, unbroken, stopped, state.records)
    if late:
        unbroken, stopped = _unbroken([env for env in ordered if env.event_hash() not in late])
    state.gaps = {author: seq for author, (seq, why) in stopped.items() if why == MISSING}
    state.unbroken = set(unbroken)
    # A record names a key; only the key's own signature shows that its
    # holder agreed. It agrees by signing for the entity as its own: its
    # making, a request, a move or a door. Not a leaving, which gains
    # nothing: whoever finds their key named by a stranger's gnome may
    # take the gnome out without making it their own.
    for env in ordered:
        said = ops[env.event_hash()]
        if said is None or said["op"] not in _OWN_WORD or env.event_hash() not in unbroken:
            continue
        named = (ev.founding_of(said).entity_id() if said["op"] == ev.MAKE
                 else said["entity"])
        named_record = state.records.get(named)
        if named_record is not None and named_record.key == env.author:
            state.proven.add(named)
    log = _owners_log(place, ordered, unbroken, state.records)
    ordered = in_order(ordered, _after_the_owner(log, ordered))
    ticks = {env.event_hash() for env in log}
    state.order = [env.event_hash() for env in ordered]
    state.bars = _bars(place, ordered, ops, unbroken, state.records, state.proven)
    # An event whose whole past is at hand comes after all of that past,
    # whoever merges. The order puts an event after all it points at, so
    # one pass finds them.
    whole = state.whole
    for env in ordered:
        if all(ref in whole for ref in env.refs):
            whole.add(env.event_hash())
    blurry: list[tuple[Envelope, bool]] = []
    for env in ordered:
        op = ops[env.event_hash()]
        kind = op["op"] if op is not None else None
        stood = env.event_hash() not in whole and state.standing(env.author)
        judged = False
        if env.event_hash() in late:
            reason: str | None = "signed after the owner's removal"
        elif env.event_hash() not in unbroken:
            reason = stopped[env.author][1]
        elif _barred(state.bars, env):
            reason = "signed after the owner's removal"
        elif op is None:
            reason = "not an event that this version of the rules knows"
        elif env.author in state.out:
            reason = "the author has been removed from the place"
        else:
            judged = True
            reason = _HANDLERS[op["op"]](state, env, op)
            if reason == PAST_UNREAD or (reason == NO_REQUEST and _not_read(
                    op["ask"], authors, unbroken, stopped)):
                state.unmet.add(op["ask"])
        if reason is None:
            state.counted.append(env.event_hash())
            if kind == ev.MAKE and op is not None:
                state.made.setdefault(ev.founding_of(op).entity_id(), env.event_hash())
        else:
            state.refusals.append(Refusal(env.event_hash(), env.author, env.seq, kind, reason))
        # Whether the rules took the event or refused it, they judged it
        # on what the reader has read. With an unread event in its past,
        # the answer is not known for sure: a role given to one whose
        # making was not read is refused here and counts elsewhere. The
        # same goes for every event of the owner's log, judged or not:
        # what it had read decides where the others fall.
        if (judged or env.event_hash() in ticks) and env.event_hash() not in whole:
            blurry.append((env, stood))
    refs = {env.event_hash(): env.refs for env in ordered}
    # A stranger's event may point at anything, and nobody can be made to
    # read it. So what is missing matters only behind the events of those
    # who matter here, or did when the event fell: who made or own the
    # place, hold a role or have something inside.
    behind: dict[str, list[str]] = {}
    for env, stood in blurry:
        if stood or state.standing(env.author):
            behind.setdefault(env.author, []).append(env.event_hash())
    # One walk for each author, from all of that author's events at once:
    # a walk for each event would pass a long chain once for every link.
    for author, starts in behind.items():
        todo, passed = list(starts), set(starts)
        while todo:
            for ref in refs[todo.pop()]:
                if ref in passed:
                    continue
                passed.add(ref)
                if ref not in refs:
                    state.missing.setdefault(ref, set()).add(author)
                elif ref not in whole:
                    todo.append(ref)
    for request in state.unmet:
        state.missing.pop(request, None)        # listed once, as a request
    sound = [event for event in state.counted if event in whole]
    pointed_at = {ref for event in sound for ref in refs[event]}
    state.heads = [(event, authors[event]) for event in sound if event not in pointed_at]
    return state


def in_order(events: Iterable[Envelope],
             after: dict[str, set[str]] | None = None) -> list[Envelope]:
    """`events` in the one order of the channel: ucomm's `merge_causal`,
    event for event. Each event comes after all it points at; those that
    are ready together come in the order of their hashes; an event given
    twice comes once.

    ucomm looks through every remaining event for each such round, which
    takes four seconds for a stranger's chain of four thousand. This walks
    each pointer once. `tests/test_replay.py` holds the two to one answer.

    `after` names, for some events, more events that they come after, as
    if they pointed at them."""
    by_hash: dict[str, Envelope] = {}
    for env in events:
        by_hash.setdefault(env.event_hash(), env)
    waits: dict[str, int] = {}
    pointed_at_by: dict[str, list[str]] = {}
    for event, env in by_hash.items():
        held = {ref for ref in env.refs if ref in by_hash}
        if after is not None:
            held |= {ref for ref in after.get(event, ()) if ref in by_hash}
        waits[event] = len(held)
        for ref in held:
            pointed_at_by.setdefault(ref, []).append(event)
    ready = [event for event, count in waits.items() if count == 0]
    ordered: list[Envelope] = []
    while ready:
        ready.sort()
        following: list[str] = []
        for event in ready:
            ordered.append(by_hash[event])
            for later in pointed_at_by.get(event, ()):
                waits[later] -= 1
                if waits[later] == 0:
                    following.append(later)
        ready = following
    if len(ordered) != len(by_hash):
        raise ValueError("the events point at each other in a circle")
    return ordered


def _belongs(env: Envelope, channel: str) -> bool:
    """Is `env` a signed event of this channel at all? It may come from a
    stranger, and it may be anything: whatever its fields hold, the answer
    is yes or no, and never an error.

    The fields that the rules read must hold plain values (`_plain`)."""
    return _plain(env, channel) and _signed(env)


def _plain(env: Envelope, channel: str) -> bool:
    """Do the fields of `env` that the rules read hold plain values of this
    channel: text for the channel, the author and each pointer, a whole
    number for the event's number, bytes for what it says?

    ucomm hashes and signs an envelope in its written form, and more than
    one value is written the same way: bytes and their hex text, a number
    and a named constant that stands for it, bytes of a kind that gives
    another hex text than its own. An envelope built by hand from such
    values has the hash and the signature of a real event, and the rules
    would read something else in it, or nothing. No stored log can hold
    one. Only a value of the plain type itself is taken, so such an
    envelope cannot stand in for the real event."""
    return (
        type(env.channel) is str and env.channel == channel
        and env.kind is EventKind.CONTROL
        and type(env.inline) is bytes
        and type(env.author) is str
        and type(env.seq) is int
        and 1 <= env.seq <= MAX_SEQ
        and type(env.refs) in (tuple, list)
        and all(type(ref) is str for ref in env.refs)
    )


def _signed(env: Envelope) -> bool:
    """Does the signature of `env` verify? An envelope with a field that
    has no bytes to sign, such as a number that JSON cannot carry, is not
    signed: ucomm raises on it before it can say no."""
    try:
        return bool(verify_envelope(env))
    except (ValueError, TypeError, RecursionError, OverflowError):
        return False


def _unbroken(events: list[Envelope]) -> tuple[set[str], dict[str, tuple[int, str]]]:
    """The hashes of the events that stand in an unbroken log, and for each
    author whose log stops early the number at which it stops and why.

    An author's log counts from its first event for as long as each event
    follows the one before: numbered one higher, pointing at it, and with no
    second event of the same number. From the first break on, nothing of
    that author counts.

    A break is one of three things. A fork: two events with one number. It
    helps nobody, because whoever signs both loses both and all that
    follow. A loose event, which does not point at the one before. And a
    missing event, with a later one at hand: that one is not the author's
    fault, and the later events count once the missing one is read."""
    by_author: dict[str, dict[int, list[Envelope]]] = {}
    for env in events:
        by_author.setdefault(env.author, {}).setdefault(env.seq, []).append(env)
    unbroken: set[str] = set()
    stopped: dict[str, tuple[int, str]] = {}
    for author, log in by_author.items():
        previous: str | None = None
        seq = 1
        while True:
            here = log.get(seq, [])
            if len(here) != 1:
                if here:
                    stopped[author] = (seq, FORKED)
                elif any(later > seq for later in log):
                    stopped[author] = (seq, MISSING)
                break
            if previous is not None and previous not in here[0].refs:
                stopped[author] = (seq, LOOSE)
                break
            previous = here[0].event_hash()
            unbroken.add(previous)
            seq += 1
    return unbroken, stopped


def _late_twins(place: PlaceFounding, ordered: list[Envelope], ops: dict[str, Op | None],
                unbroken: set[str], stopped: dict[str, tuple[int, str]],
                records: dict[str, Founding]) -> set[str]:
    """Rule 5 against the fork rule: the hashes of the second events that a
    removed key signed, after its removal, under numbers that the removal
    accepts.

    Two events with one number end a log at that number. So one who was
    removed could sign a twin of an old event and undo what the owner had
    accepted: a steward's yes, and with it the guest that it let in. The
    owner's removal points at what the owner had read. Of two events with
    one number, the one in the removal's past stands and the other is left
    out. If both are in its past, or neither, the fork stands as before."""
    owner = records.get(place.owner)
    forked = {author: seq for author, (seq, why) in stopped.items() if why == FORKED}
    if owner is None or owner.key is None or not forked:
        return set()
    by_hash = {env.event_hash(): env for env in ordered}
    late: set[str] = set()
    for env in ordered:
        op = ops[env.event_hash()]
        if (env.author != owner.key or env.event_hash() not in unbroken or op is None
                or op["op"] != ev.REMOVE or op["last"] is None):
            continue
        removed = records.get(op["entity"])
        if removed is None or removed.key not in forked or removed.key == owner.key:
            continue
        key: str = removed.key
        if forked[key] > op["last"]:
            continue                            # above what the owner accepts: shut out anyway
        past, todo = {env.event_hash()}, [env.event_hash()]
        while todo:
            for ref in by_hash[todo.pop()].refs:
                if ref in by_hash and ref not in past:
                    past.add(ref)
                    todo.append(ref)
        numbered: dict[int, list[str]] = {}
        for other in ordered:
            if other.author == key and other.seq <= op["last"]:
                numbered.setdefault(other.seq, []).append(other.event_hash())
        for twins in numbered.values():
            read = [twin for twin in twins if twin in past]
            if len(twins) > 1 and len(read) == 1:
                late.update(twin for twin in twins if twin not in past)
    return late


def _owners_log(place: PlaceFounding, events: list[Envelope], unbroken: set[str],
                records: dict[str, Founding]) -> list[Envelope]:
    """The events of the place's owner that stand in its unbroken log,
    oldest first. They are one chain: each points at the one before."""
    owner = records.get(place.owner)
    if owner is None or owner.key is None:
        return []
    return sorted((env for env in events
                   if env.author == owner.key and env.event_hash() in unbroken),
                  key=lambda env: env.seq)


def _after_the_owner(log: list[Envelope], events: list[Envelope]) -> dict[str, set[str]]:
    """The owner's log is the place's clock: for each event, the event of
    the owner's that it comes after though it does not point at it. `log`
    is the owner's unbroken log, oldest first.

    The merge puts an event after all it points at and no later than it
    must. Left at that, whoever signed an event that pointed only at older
    history would get it in front of what the owner had said since: a
    guest could move his plot onto ground that the owner had given to
    somebody else, and one whose role the owner took away could go on
    using it. Nobody can tell when an event was signed. But the owner's
    log is one chain, and each of its events shows what the owner had
    read by then: all that is in its past. So each event of the owner's
    comes before every event that it had not read.

    For that, an event waits for the owner's event before the first one
    that has it in its past, or for the owner's newest if none has. No
    event can end up waiting for itself. Number each event by the first
    of the owner's events that has it in its past, itself included, and
    give those that none has read the number after the last. What an
    event points at carries the same number or a lower one, and what it
    waits for carries a lower one. So going round a circle the number
    could not change, and the events on it would have to point at each
    other in a circle."""
    by_hash = {env.event_hash(): env for env in events}
    after: dict[str, set[str]] = {}
    read: set[str] = set()             # all that the owner's events so far have in their past
    newest: str | None = None          # the owner's event before `tick`
    for tick in log:
        todo = [tick.event_hash()]
        while todo:
            event = todo.pop()
            if event in read or event not in by_hash:
                continue
            read.add(event)
            if newest is not None:
                after[event] = {newest}
            todo.extend(by_hash[event].refs)
        newest = tick.event_hash()
    if newest is not None:
        for event in by_hash:
            if event not in read:
                after[event] = {newest}
    return after


def _not_read(request: str, authors: dict[str, str], unbroken: set[str],
              stopped: dict[str, tuple[int, str]]) -> bool:
    """Is `request` an event that the reader has not read, or one that waits
    for an earlier event of its author? Either way the reader cannot tell
    what was accepted."""
    author = authors.get(request)
    if author is None:
        return True
    # A log that did not stop has no entry: its event can still be outside
    # the unbroken log, as a twin that the owner's removal left out.
    return request not in unbroken and stopped.get(author, (0, ""))[1] == MISSING


def last_of(events: Iterable[Envelope], key: str, owner: str | None = None) -> int:
    """The number of the last event of `key` that the owner has read, or 0
    if there is none. `events` are what the owner's home holds of one
    place, and `owner` is the address that signs for the owner. An owner
    who removes the holder of `key` names this number in the removal.

    The event stands in the key's unbroken log. And either its whole past
    is among `events`, or an event that `owner` signed has it in its past:
    the owner had read it then, whatever the home has lost since.

    It is not the highest number read. An author who expects to be removed
    can publish a far number and leave those below it unsigned. A removal
    that named the far number would accept whatever fills the hole later.

    Nor is it the last event of the unbroken log, if that one points at an
    event that was not read. No honest event has such an event in its
    past, so it comes after the removal. A removal that accepted its
    number would shut it out only while its author was out: it would count
    on the day the owner let the author back in."""
    held: dict[str, Envelope] = {}
    for env in events:
        if _belongs(env, env.channel):
            held.setdefault(env.event_hash(), env)
    unbroken, _ = _unbroken([env for env in held.values() if env.author == key])
    read: set[str] = set()
    for env in in_order(held.values()):
        if all(ref in read for ref in env.refs):
            read.add(env.event_hash())
    todo = [event for event, env in held.items() if env.author == owner]
    while todo:
        for ref in held[todo.pop()].refs:
            if ref in held and ref not in read:
                read.add(ref)
                todo.append(ref)
    return max((env.seq for event, env in held.items()
                if env.author == key and event in unbroken and event in read), default=0)


def newest_read(state: State, events: Iterable[Envelope], but: str | None = None,
                also: Iterable[str] = ()) -> list[str]:
    """What a writer who has read `events` points at, among the events of
    those who matter in the place: for each of them, the newest event of
    its unbroken log whose whole past is among `events`. `state` is the
    replay of `events`. The writer's own address, `but`, is left out: its
    log is a chain already. The keys in `also` are treated like those who
    matter: a removal names the key that it removes.

    The owner's log is the place's clock, and what an event of the owner's
    has in its past is what the owner had read (see `_after_the_owner`).
    So the writer points at these events themselves, and not only at those
    that nothing else points at. A stranger can sign an event that points
    at a guest's newest one, and bury it under more than a writer would
    point at: the guest's event would then come after the owner's next,
    though the owner had read it.

    The event may be one that the rules refused. Once an event of the
    owner's has it in its past, it stays refused; left alone, it would be
    tried again after every later event of the owner's.

    An event that another of these has in its past already is left out, so
    that an event does not carry one pointer for everybody in the place.
    So is one that the writer's own newest event has in its past: the
    writer points at that event anyway."""
    taken = set(state.order)
    channel = state.place.channel_id()
    by_hash: dict[str, Envelope] = {}
    for env in events:
        # Only what the replay itself could have taken: an envelope built
        # by hand can have the hash of an event and other fields.
        event = _hash(env) if _plain(env, channel) else None
        if event is not None and event in taken:
            by_hash.setdefault(event, env)
    matter = state.those_who_matter() | set(also)
    newest: dict[str, Envelope] = {}
    for event, env in by_hash.items():
        if (env.author == but or env.author not in matter
                or event not in state.unbroken or event not in state.whole):
            continue
        if env.author not in newest or env.seq > newest[env.author].seq:
            newest[env.author] = env
    place = {event: index for index, event in enumerate(state.order)}
    chosen: list[str] = []
    covered: set[str] = set()

    def cover(event: str) -> None:
        todo = [event]
        while todo:
            for ref in by_hash[todo.pop()].refs:
                if ref in by_hash and ref not in covered:
                    covered.add(ref)
                    todo.append(ref)

    own = [env for env in by_hash.values() if env.author == but]
    last = max((env.seq for env in own), default=0)
    for env in own:
        if env.seq == last:
            cover(env.event_hash())
    # The order puts an event after all it points at, so going from the
    # newest back, whatever has an event in its past is met before it.
    for env in sorted(newest.values(), key=lambda env: place[env.event_hash()], reverse=True):
        event = env.event_hash()
        if event not in covered:
            chosen.append(event)
            cover(event)
    return chosen


def _hash(env: Envelope) -> str | None:
    """The hash of `env`, or None for an envelope that has no bytes to hash."""
    try:
        digest: str = env.event_hash()
    except (ValueError, TypeError, RecursionError, OverflowError):
        return None
    return digest


_OWN_WORD = (ev.MAKE, ev.ASK, ev.MOVE, ev.LINK)


def _bars(place: PlaceFounding, ordered: list[Envelope], ops: dict[str, Op | None],
          unbroken: set[str], records: dict[str, Founding], proven: set[str],
          ) -> dict[str, list[tuple[int, int | None]]]:
    """Rule 5: which events the owner's removals shut out.

    The owner's removal of one who acts names the number of the last event
    of that key which the owner accepts. No event of the key with a higher
    number counts, wherever it falls in the order and whatever it points
    at. So nobody removed can go on acting by pointing at older history.

    The key stays shut out until the owner gives one of its entities a role
    again, or accepts a request for one. Its events count again from the
    first that has the owner's new word in its past: what the removed one
    signed before it could have read that word stays dead.

    All this is read from the owner's own log, which is one chain, and from
    what points at what. It does not depend on where the merge puts an
    event, so the removed one cannot move it."""
    owner = records.get(place.owner)
    if owner is None or owner.key is None:
        return {}
    signed_by = {env.event_hash(): env for env in ordered}
    pointed_at_by: dict[str, list[str]] = {}
    for env in ordered:
        for ref in env.refs:
            pointed_at_by.setdefault(ref, []).append(env.event_hash())

    def first_after(word: Envelope, key: str, after: int) -> int | None:
        """The lowest number above `after` of an event of `key` that counts
        in its log and has `word` in its past."""
        found: int | None = None
        seen = {word.event_hash()}
        todo = [word.event_hash()]
        while todo:
            for later in pointed_at_by.get(todo.pop(), ()):
                if later in seen:
                    continue
                seen.add(later)
                todo.append(later)
                env = signed_by[later]
                if (env.author == key and env.seq > after and later in unbroken
                        and (found is None or env.seq < found)):
                    found = env.seq
        return found

    bars: dict[str, list[tuple[int, int | None]]] = {}
    shut: dict[str, int] = {}
    for env in _owners_log(place, ordered, unbroken, records):
        op = ops[env.event_hash()]
        if op is None:
            continue
        if op["op"] == ev.REMOVE and op["last"] is not None:
            removed = records.get(op["entity"])
            if (removed is not None and removed.key is not None
                    and removed.key != owner.key and op["entity"] in proven):
                last: int = op["last"]
                shut[removed.key] = min(last, shut.get(removed.key, last))
            continue
        entity: str | None = None
        if op["op"] == ev.GIVE:
            entity = op["entity"]
        elif op["op"] == ev.ACCEPT:
            asked = ops.get(op["ask"])
            entity = asked["entity"] if asked is not None and asked["op"] == ev.ASK else None
        back = records.get(entity) if entity is not None else None
        if back is not None and back.key in shut:
            after = shut.pop(back.key)
            bars.setdefault(back.key, []).append((after, first_after(env, back.key, after)))
    for key, after in shut.items():
        bars.setdefault(key, []).append((after, None))
    return bars


def _barred(bars: dict[str, list[tuple[int, int | None]]], env: Envelope) -> bool:
    return any(env.seq > after and (until is None or env.seq < until)
               for after, until in bars.get(env.author, ()))


def _position(state: State, at: object) -> Position | None:
    return None if at is None else state.place.position(at)


def _make(state: State, env: Envelope, op: Op) -> str | None:
    founding = ev.founding_of(op)
    entity, owner = founding.entity_id(), op["owner"]
    if founding.maker != env.author:
        return "only its maker's signature makes an entity known"
    if entity in state.destroyed:
        return "this entity was destroyed"
    if entity in state.known:
        if state.known[entity].owner != owner:
            return "an entity keeps the owner it was made with"
        return "this entity is known here already"
    record = ev.as_place(op)
    if record is not None:
        if record.place != founding:
            return "the place's founding record is of another entity"
        if record.owner != owner:
            return "the place's founding record names another owner"
        if entity == state.place.place_id and record != state.place:
            return "this place was founded under another record"
    if owner is not None:
        if owner not in state.known:
            return "the owner named is not known here"
        if not state.known[owner].founding.may_own:
            return "the owner named may not own"
        if not state.acts_for(env.author, owner):
            return "the maker does not act for the owner named"
    elif founding.acts and founding.key != founding.maker:
        # Its maker could call it nobody's here and its own elsewhere, and
        # so take it out of this place, or destroy it, from another.
        return "one who acts and has no owner is made by its own key"
    if entity == state.place.place_id:
        if owner != state.place.owner:
            return "the place's founding record names another owner"
        if not state.known[owner].founding.acts:
            return "the owner of a place must act by itself, for now"
        state.founded = True
    state.known[entity] = Entity(founding, owner, record)
    if state.landbound(entity):
        # It has no owner whose keeping could be its home, so it cannot be
        # made known and stay outside: it lies in the place from the start,
        # and only the owner of the place can put it there.
        if not state.founded or env.author != state.owner_key:
            del state.known[entity]
            return "a thing with no owner of its own is made by the owner of the place"
        state.inside[entity] = None
    return None


def _ask(state: State, env: Envelope, op: Op) -> str | None:
    entity = op["entity"]
    if not state.founded:
        return "the place is not founded"
    if entity not in state.known:
        return "this entity is not known here"
    if entity == state.place.place_id:
        return "a place cannot be inside itself"
    if not state.acts_for(env.author, entity):
        return "the author does not act for this entity"
    if entity in state.inside:
        return "this entity is in the place already"
    try:
        at = _position(state, op["at"])
    except PositionError as exc:
        return str(exc)
    state.asks[env.event_hash()] = Ask(entity, at, env.author)
    return None


def _accept(state: State, env: Envelope, op: Op) -> str | None:
    role = op["role"]
    if not state.founded:
        return "the place is not founded"
    if not state.may(env.author, ADMIT):
        return "the author may not let others in"
    asked = state.asks.get(op["ask"])
    if asked is None:
        return NO_REQUEST
    if op["ask"] not in state.whole:
        # Where the request falls in the order is not known for sure, so a
        # reader who holds more might find it after this yes.
        return PAST_UNREAD
    founding = state.known[asked.entity].founding
    if founding.acts:
        refused = (_role_refused(state, env.author, role)
                   or _above(state, env.author, asked.entity)
                   or _still_out(state, env.author, founding))
        if refused is not None:
            return refused
    elif role is not None:
        return "a thing takes no role"
    taken = _taken(state, asked.entity, asked.at)
    if taken is not None:
        return taken
    # One yes answers every request for the entity: an older one must not
    # wait to be answered after the entity has left again.
    _forget_asks(state, asked.entity)
    state.inside[asked.entity] = asked.at
    if role is not None:
        state.roles[asked.entity] = role
        state.out.discard(founding.key or "")
    return None


PAST_UNREAD = "the request points at events that were not read"
MAKING_UNREAD = "the entity's making points at events that were not read"
NO_AREA = "a place needs ground: this rectangle has no area"
TAKEN = "this ground is taken: another place stands on part of it"


def _taken(state: State, entity: str, at: Position | None) -> str | None:
    """Why the place `entity` cannot stand at `at`, or None if it can.

    In a world over the Earth no two places share ground (decision D27):
    of two that would, the one that comes first in the place's order
    stands. Things may lie anywhere, on a plot or across two."""
    if state.place.frame != EARTH or not at or state.known[entity].place is None:
        return None
    mine = at[0][1]
    if not has_area(mine):
        return NO_AREA
    for other, position in state.inside.items():
        if (other != entity and position and state.known[other].place is not None
                and share_ground(mine, position[0][1])):
            return TAKEN
    return None


def _role_refused(state: State, author: str, role: str | None) -> str | None:
    """Why `author` may not give `role`, or None if it may."""
    if role is None:
        return "an entity that acts comes in with a role"
    if role not in state.place.roles:
        return "this place does not give that role"
    if author != state.owner_key and ADMIT in ROLES[role]:
        return "only the owner gives a role that lets others in"
    return None


def _move(state: State, env: Envelope, op: Op) -> str | None:
    entity = op["entity"]
    if not state.founded:
        return "the place is not founded"
    if entity not in state.known:
        return "this entity is not known here"
    if entity == state.place.place_id:
        return "a place cannot be inside itself"
    if not state.acts_for(env.author, entity):
        return "the author does not act for this entity"
    if not state.may(env.author, MOVE):
        return "the author's role does not let it bring or move things here"
    still_out = _still_out(state, env.author, state.known[entity].founding)
    if still_out is not None:
        return still_out
    try:
        at = _position(state, op["at"])
    except PositionError as exc:
        return str(exc)
    taken = _taken(state, entity, at)
    if taken is not None:
        return taken
    state.inside[entity] = at
    _forget_asks(state, entity)
    return None


def _leave(state: State, env: Envelope, op: Op) -> str | None:
    """Rule 4. An entity that is inside goes. For one that only waits to be
    let in, leaving takes the request back. Whoever goes takes back what
    they had asked for, too: a request does not outlast its asker's stay."""
    entity = op["entity"]
    waiting = any(ask.entity == entity for ask in state.asks.values())
    if entity not in state.inside and not waiting:
        return "this entity is not in the place"
    if not state.acts_for(env.author, entity):
        return "the author does not act for this entity"
    if entity not in state.inside:
        _forget_asks(state, entity)
        return None
    if state.landbound(entity):
        return "a thing with no owner of its own has no home to go to"
    _out(state, entity)
    key = state.known[entity].founding.key
    for request in [request for request, ask in state.asks.items()
                    if key is not None and ask.author == key]:
        del state.asks[request]
    return None


def _give(state: State, env: Envelope, op: Op) -> str | None:
    entity = op["entity"]
    if not state.founded:
        return "the place is not founded"
    if not state.may(env.author, ADMIT):
        return "the author may not give roles here"
    if entity not in state.known:
        shut_out = state.records.get(entity)
        if (env.author == state.owner_key and shut_out is not None
                and shut_out.key in state.out):
            # The owner removed this one before it showed up, so its making
            # does not count and it is not known. The owner's word still
            # lets it back: it can make itself known and ask. It holds no
            # role until then.
            state.out.discard(shut_out.key)
            return None
        return "this entity is not known here"
    if not state.known[entity].founding.acts:
        return "a thing takes no role"
    if entity == state.place.owner:
        return "the owner needs no role"
    if state.made.get(entity, "") not in state.whole:
        # As for a request: nobody builds on an event whose own past was
        # not read. A stranger can sign such a making, and the word of
        # whoever gave it a role would then be unsure for good.
        return MAKING_UNREAD
    refused = (_role_refused(state, env.author, op["role"])
               or _above(state, env.author, entity)
               or _still_out(state, env.author, state.known[entity].founding))
    if refused is not None:
        return refused
    state.roles[entity] = op["role"]
    state.out.discard(state.known[entity].founding.key or "")
    return None


def _withdraw(state: State, env: Envelope, op: Op) -> str | None:
    entity = op["entity"]
    if entity not in state.roles:
        return "this entity holds no role here"
    resigns = state.known[entity].founding.key == env.author
    if not resigns:
        if not state.may(env.author, ADMIT):
            return "the author may not withdraw roles here"
        refused = _above(state, env.author, entity)
        if refused is not None:
            return refused
    del state.roles[entity]
    return None


def _still_out(state: State, author: str, founding: Founding) -> str | None:
    """Only the owner's own word lets back in one whom the owner removed."""
    if founding.key in state.out and author != state.owner_key:
        return "only the owner lets a removed one back in"
    return None


def _above(state: State, author: str, entity: str) -> str | None:
    """A steward does not change the role of one who may let others in."""
    held = state.roles.get(entity)
    if author != state.owner_key and held is not None and ADMIT in ROLES[held]:
        return "only the owner changes the role of one who may let others in"
    return None


def _out(state: State, entity: str) -> None:
    """`entity` is no longer in the place. A door that goes leads nowhere."""
    state.inside.pop(entity, None)
    state.links.pop(entity, None)


def _forget_asks(state: State, entity: str) -> None:
    for asked in [key for key, ask in state.asks.items() if ask.entity == entity]:
        del state.asks[asked]


def _remove(state: State, env: Envelope, op: Op) -> str | None:
    """Rule 3. The removal is one signature of the owner's. Where the removed
    entity is afterwards follows from the rule: it is at home, in its
    owner's keeping, or simply outside if it has no owner."""
    entity, last = op["entity"], op["last"]
    if env.author != state.owner_key:
        return "only the owner of the place removes"
    record = state.records.get(entity)
    if record is None:
        return "this entity is not known here"
    key = record.key
    if not record.acts:
        if last is not None:
            return "a thing signs nothing, so its removal names no event"
    elif last is None or key is None:
        # Also for one whose key has not signed for it yet. Otherwise the
        # removal would count now and stop counting once the key signed.
        return "the removal of one who acts names the last of its events that counts"
    if not record.acts or entity not in state.proven:
        # A thing. Or one whose record names a key that has never signed
        # for it: its maker may have borrowed the key of somebody else, who
        # must not be shut out for it. It goes as a thing goes. If the key
        # signs for it later, the removal falls on the key after all.
        # One who acts may hold a role, or wait for one, without being
        # inside: the removal ends that too.
        waits = any(ask.entity == entity for ask in state.asks.values())
        if entity not in state.inside and not (
                record.acts and (entity in state.roles or waits)):
            return "this entity is not in the place"
        if state.landbound(entity):
            return "a thing with no owner of its own has no home to go to"
        _out(state, entity)
        state.roles.pop(entity, None)
        _forget_asks(state, entity)
        return None
    if key is None:                              # one who acts has a key: checked above
        return "the removal of one who acts names the last of its events that counts"
    if key == state.owner_key:
        return "the owner of the place is not removed from it"
    # The one who acts goes, and with it everything whose nearest key is
    # this one. So does whatever is inside and has no key left to take it
    # out: every key that signs for it is removed. Otherwise it would be
    # trapped (rule 4).
    state.out.add(key)
    gone = {known for known in state.known
            if state.first_key(known) == key or _stranded(state, known)}
    for known in gone:
        _out(state, known)
        state.roles.pop(known, None)
    for request in [request for request, ask in state.asks.items()
                    if ask.author == key or ask.entity in gone]:
        del state.asks[request]
    return None


def _stranded(state: State, entity: str) -> bool:
    """Is `entity` inside with nobody left who could take it out: does
    every key that signs for it belong to one whom the owner has removed?"""
    if entity not in state.inside:
        return False
    keys = state.keys_for(entity)
    return bool(keys) and keys <= state.out


def _destroy(state: State, env: Envelope, op: Op) -> str | None:
    """Rule 3: only the owner of an entity destroys it."""
    entity = op["entity"]
    if entity not in state.known:
        return "this entity is not known here"
    if entity in (state.place.place_id, state.place.owner):
        return "a place and its owner are not destroyed from inside the place"
    owner = state.owner_of(entity)
    if owner is None:
        return "this entity has no owner, and only an owner destroys"
    if not state.acts_for(env.author, owner):
        return "only the owner of an entity destroys it"
    if any(other.owner == entity for other in state.known.values()):
        return "this entity still owns something"
    del state.known[entity]
    _out(state, entity)
    state.roles.pop(entity, None)
    _forget_asks(state, entity)
    state.destroyed.add(entity)
    return None


def _link(state: State, env: Envelope, op: Op) -> str | None:
    """A door: a thing in the place that leads to another place (section
    4.2). Whoever may move the thing here says where it leads."""
    entity = op["entity"]
    if not state.founded:
        return "the place is not founded"
    if entity not in state.inside:
        return "this entity is not in the place"
    if not state.acts_for(env.author, entity):
        return "the author does not act for this entity"
    if not state.may(env.author, MOVE):
        return "the author's role does not let it bring or move things here"
    if state.known[entity].founding.acts:
        return "a door is a thing, and this entity acts"
    target = ev.place_of(op)
    if target is None:
        if entity not in state.links:
            return "this entity leads nowhere"
        del state.links[entity]
    elif target.place_id == state.place.place_id:
        return "a door leads to another place"
    else:
        state.links[entity] = target
    return None


_HANDLERS: dict[str, Callable[[State, Envelope, Op], str | None]] = {
    ev.MAKE: _make,
    ev.ASK: _ask,
    ev.ACCEPT: _accept,
    ev.MOVE: _move,
    ev.LEAVE: _leave,
    ev.GIVE: _give,
    ev.WITHDRAW: _withdraw,
    ev.REMOVE: _remove,
    ev.DESTROY: _destroy,
    ev.LINK: _link,
}
