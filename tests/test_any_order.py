"""The same events, arriving in any order, give the same state and the same
root (docs/DESIGN.md, section 9).

Hypothesis writes histories of a hall: four key holders who make, ask,
accept, move, leave, remove, give, withdraw, link and destroy, each having
read only part of what the others wrote. It adds events that no honest author
would sign: forks, gaps, events that point at anything, and one event
altered after signing. A reader who collects these events in any order, and
some of them twice, must end with the same state as any other reader."""

import dataclasses
import random

from cast import (
    ALICE,
    ALICE_ADDRESS,
    ALICE_KEY,
    BENCH,
    BOB,
    BOB_ADDRESS,
    BOB_KEY,
    CAROL,
    CAROL_ADDRESS,
    CAROL_KEY,
    HALL,
    KETTLE,
    KITCHEN,
    LAMP,
    MALLORY,
    MALLORY_ADDRESS,
    MALLORY_KEY,
    Scene,
)
from hypothesis import given, settings
from hypothesis import strategies as st
from ucomm.envelope import Envelope, EventKind
from ucomm.signing import address_of, sign_envelope

from swarmverse import events
from swarmverse.entity import Founding
from swarmverse.filing import file
from swarmverse.replay import FORKED, LOOSE, MISSING, last_of, replay

# Who writes: the owner most often, because the owner's events do the most.
KEYS = (ALICE_KEY, ALICE_KEY, BOB_KEY, CAROL_KEY, MALLORY_KEY, BOB_KEY)
MALLORY_WRITES = 4
KINDS = 22          # ten kinds of event, each twice; one wild; one altered
ROCK = Founding(maker=ALICE_ADDRESS, name="rock")                     # nobody's
ACME = Founding(maker=ALICE_ADDRESS, name="acme", can=("own",))       # Alice's company
REX = Founding(maker=BOB_ADDRESS, name="rex", key=MALLORY_ADDRESS, can=("move",))
HELPER = Founding(maker=ALICE_ADDRESS, name="helper", key=CAROL_ADDRESS,
                  can=("admit", "move", "own"))
CRATE = Founding(maker=CAROL_ADDRESS, name="crate")
ENTITIES = (ALICE, BOB, CAROL, MALLORY, HALL.place, BENCH, LAMP, KETTLE, ROCK, ACME, REX,
            HELPER, CRATE)
IDS = tuple(entity.entity_id() for entity in ENTITIES)
OWNERS = (None, ALICE.entity_id(), BOB.entity_id(), CAROL.entity_id(), ACME.entity_id(),
          REX.entity_id(), HELPER.entity_id())
SPOTS = (None, {"east": "1m..2m"}, {"east": "0m..1m", "north": "2m..3m"},
         {"up": "0.5m..1m"}, {"west": "1m..2m"}, {"east": "1m"})
ROLES = ("guest", "steward", "visitor")

Step = tuple[int, int, int, int, int]


def op_for(kind: int, a: int, b: int, asked: list[str]) -> dict:  # type: ignore[type-arg]
    entity = IDS[a % len(IDS)]
    spot = SPOTS[b % len(SPOTS)]
    if kind == 0:
        return events.make(ENTITIES[a % len(ENTITIES)], owner=OWNERS[b % len(OWNERS)])
    if kind == 1:
        return events.ask(entity, at=spot)
    if kind == 2:
        ask = asked[a % len(asked)] if asked else "ab" * 32
        return events.accept(ask, role=(None, *ROLES)[b % 4])
    if kind == 3:
        return events.move(entity, at=spot)
    if kind == 4:
        return events.leave(entity)
    if kind == 5:
        return events.remove(entity, last=(None, 0, 1, 2, 3, 5, 8)[b % 7])
    if kind == 6:
        return events.give(entity, ROLES[b % 3])
    if kind == 7:
        return events.withdraw(entity)
    if kind == 8:
        return events.link(entity, (KITCHEN, None)[b % 2])
    return events.destroy(entity)


def history(steps: list[Step]) -> list[Envelope]:
    """The events of a hall after `steps`. Each step is five numbers: who
    writes, what kind of event, two numbers that choose its content, and one
    that chooses how much of the history its author has read."""
    scene = Scene()
    scene.write(ALICE_KEY, HALL, events.make(ALICE))
    scene.write(ALICE_KEY, HALL, events.make(HALL.place, owner=ALICE.entity_id()))
    for key, who in ((BOB_KEY, BOB), (CAROL_KEY, CAROL)):
        scene.write(key, HALL, events.make(who))
    asked = [scene.write(BOB_KEY, HALL, events.ask(BOB.entity_id())).event_hash()]
    scene.write(ALICE_KEY, HALL, events.accept(asked[0], role="steward"))
    for thing in (BENCH, LAMP, ACME):
        scene.write(ALICE_KEY, HALL, events.make(thing, owner=ALICE.entity_id()))
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=BOB.entity_id()))
    scene.write(BOB_KEY, HALL, events.make(REX, owner=BOB.entity_id()))
    scene.write(ALICE_KEY, HALL, events.move(BENCH.entity_id(), at=SPOTS[1]))
    scene.write(ALICE_KEY, HALL, events.link(BENCH.entity_id(), KITCHEN))
    wild: list[Envelope] = []
    for who, kind, a, b, read in steps:
        key = KEYS[who % len(KEYS)]
        everything = [*scene.written, *wild]
        if read % 4 == 0:
            seen = everything                              # has read it all
        else:
            seen = [env for at, env in enumerate(everything) if read >> (at % 30) & 1]
        op = op_for(kind % 10, a, b, asked)
        if kind % KINDS == 20:
            # An event that no honest author signs: any number, pointing at
            # whatever it likes. This forks logs and leaves gaps.
            wild.append(sign_envelope(Envelope(
                channel=HALL.channel_id(), author=address_of(key), seq=a % 9 + 1,
                kind=EventKind.CONTROL,
                refs=tuple(sorted(env.event_hash() for env in seen[:3])),
                inline=events.encode(op_for(b % 10, a, b, asked))), key))
        elif kind % KINDS == 21 and scene.written:
            # An event altered after it was signed.
            victim = scene.written[a % len(scene.written)]
            wild.append(dataclasses.replace(victim, inline=events.encode(op)))
        else:
            env = scene.write(key, HALL, op, seen=seen)
            if op["op"] == events.ASK:
                asked.append(env.event_hash())
    return [*scene.written, *wild]


STEPS = st.lists(
    st.tuples(st.integers(0, len(KEYS) - 1), st.integers(0, KINDS - 1), st.integers(0, 40),
              st.integers(0, 40), st.integers(0, 2**30)),
    max_size=40,
)


@settings(max_examples=150, deadline=None)
@given(steps=STEPS, data=st.data())
def test_any_order_of_arrival_gives_the_same_state_and_root(steps, data) -> None:  # type: ignore[no-untyped-def]
    collected = history(steps)
    straight = replay(HALL, collected)
    root = file([straight]).root
    shuffled = data.draw(st.permutations(collected))
    twice = data.draw(st.integers(0, len(collected)))
    again = replay(HALL, [*shuffled, *shuffled[:twice]])
    assert again == straight
    assert file([again]).root == root


@settings(max_examples=60, deadline=None)
@given(steps=STEPS, data=st.data())
def test_a_stranger_who_holds_no_role_cannot_change_the_root(steps, data) -> None:  # type: ignore[no-untyped-def]
    """Whatever Mallory signs, the store of the hall stays as it is while
    nobody has let Mallory in or given Mallory anything."""
    mine = [step for step in steps if step[0] % len(KEYS) != MALLORY_WRITES]
    collected = history(mine)
    before = replay(HALL, collected)
    if any(before.known[e].founding.key == MALLORY_ADDRESS for e in before.roles):
        return                                   # Mallory's key holds a role: no stranger
    if any(before.first_key(e) == MALLORY_ADDRESS for e in before.inside):
        return
    scene = Scene()
    scene.written = list(collected)
    for kind, a, b in data.draw(st.lists(st.tuples(st.integers(0, 9), st.integers(0, 40),
                                                   st.integers(0, 40)), max_size=8)):
        scene.write(MALLORY_KEY, HALL, op_for(kind, a, b, ["ab" * 32]), seen=collected)
    after = replay(HALL, scene.written)
    assert file([after]).root == file([before]).root


@settings(max_examples=40, deadline=None)
@given(steps=STEPS)
def test_the_order_follows_the_pointers_and_the_owners_word(steps) -> None:  # type: ignore[no-untyped-def]
    """The order in which the replay applies the events holds each event
    that it took once, and each after all that it points at. And each
    word of the owner's about a role comes before every counting event of
    that entity's key which the word's past does not hold (section 7.5).
    The test works the pasts out for itself.

    To every history it adds the case that the rule is for: Alice takes
    Bob's role away, and Bob, who has not read that, leaves. Each of the
    two events points only at its author's last one. Leaving needs no
    role, so Bob's event counts wherever it falls. With the rule switched
    off, this test fails on its first examples."""
    collected = history(steps)
    for key, op in ((ALICE_KEY, events.withdraw(BOB.entity_id())),
                    (BOB_KEY, events.leave(BOB.entity_id()))):
        last = last_of(collected, address_of(key))
        before = [env.event_hash() for env in collected
                  if env.author == address_of(key) and env.seq == last]
        collected = [*collected, sign_envelope(Envelope(
            channel=HALL.channel_id(), author=address_of(key), seq=last + 1,
            kind=EventKind.CONTROL, refs=tuple(sorted(before)),
            inline=events.encode(op)), key)]
    state = replay(HALL, collected)
    place = {event: index for index, event in enumerate(state.order)}
    assert len(place) == len(state.order)
    by_hash = {env.event_hash(): env for env in collected if env.event_hash() in place}
    for event, env in by_hash.items():
        assert all(place[ref] < place[event] for ref in env.refs if ref in place)
    broken = {refusal.event for refusal in state.refusals
              if refusal.reason in (FORKED, LOOSE, MISSING)}
    counted = set(state.counted)
    for word, env in by_hash.items():
        op = events.parse(env.inline)
        if env.author != ALICE_ADDRESS or word in broken or op is None:
            continue
        if op["op"] in (events.GIVE, events.WITHDRAW):
            entity = op["entity"]
        elif op["op"] == events.ACCEPT and op["ask"] in by_hash:
            asked = events.parse(by_hash[op["ask"]].inline)
            if asked is None or asked["op"] != events.ASK:
                continue
            entity = asked["entity"]
        else:
            continue
        record = state.records.get(entity)
        if record is None or record.key in (None, ALICE_ADDRESS):
            continue
        past, todo = {word}, [word]
        while todo:
            for ref in by_hash[todo.pop()].refs:
                if ref in by_hash and ref not in past:
                    past.add(ref)
                    todo.append(ref)
        for event in counted - past:
            if by_hash[event].author == record.key:
                assert place[word] < place[event]


def test_the_histories_that_hypothesis_writes_are_not_empty_ones() -> None:
    """A guard for the two tests above: over fixed seeds, the histories put
    things in the hall, shut keys out, break logs and get events refused."""
    seen = {"inside": 0, "bars": 0, "broken": 0, "refused": 0, "roles": 0, "destroyed": 0,
            "doors": 0}
    for seed in range(60):
        rng = random.Random(seed)
        steps = [(rng.randrange(len(KEYS)), rng.randrange(KINDS), rng.randrange(41),
                  rng.randrange(41), rng.randrange(2**30)) for _ in range(40)]
        state = replay(HALL, history(steps))
        seen["inside"] += bool(state.inside)
        seen["bars"] += bool(state.bars)
        seen["roles"] += state.roles != {BOB.entity_id(): "steward"}
        seen["destroyed"] += bool(state.destroyed)
        seen["doors"] += bool(state.links)
        seen["refused"] += bool(state.refusals)
        seen["broken"] += any(refusal.reason in (FORKED, LOOSE, MISSING)
                              for refusal in state.refusals)
    assert all(count >= 5 for count in seen.values()), sorted(seen.items())
