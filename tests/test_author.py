"""An author's signed log in a place."""

import dataclasses

import pytest
from cast import ALICE, ALICE_KEY, BENCH, BOB, BOB_KEY, HALL, KETTLE, LAMP, founded, key, person
from recordstore import MemoryBytesStore, RecordStore
from ucomm.envelope import EventKind
from ucomm.signing import verify_envelope

from swarmverse import events
from swarmverse.author import Author, collect
from swarmverse.events import parse
from swarmverse.place import PlaceFounding


def test_an_author_signs_events_into_a_log_of_its_own() -> None:
    alice = Author(ALICE_KEY)
    first = alice.write(HALL, events.make(ALICE))
    second = alice.write(HALL, events.make(BENCH, owner=ALICE.entity_id()))
    assert alice.events(HALL) == [first, second]
    assert [env.seq for env in alice.events(HALL)] == [1, 2]
    for env in (first, second):
        assert env.channel == HALL.channel_id() and env.author == alice.address
        assert env.kind is EventKind.CONTROL and verify_envelope(env)
    assert parse(second.inline) == events.make(BENCH, owner=ALICE.entity_id())


def test_the_log_is_a_chain() -> None:
    """Each event points at the author's previous one, and at the making
    of the entity that it names."""
    alice = Author(ALICE_KEY)
    written = [alice.write(HALL, events.make(ALICE)),
               alice.write(HALL, events.ask(ALICE.entity_id())),
               alice.write(HALL, events.leave(ALICE.entity_id()))]
    assert written[0].refs == ()
    assert written[1].refs == (written[0].event_hash(),)
    assert set(written[2].refs) == {written[1].event_hash(), written[0].event_hash()}


def test_an_event_points_at_the_newest_it_has_seen() -> None:
    alice, bob = Author(ALICE_KEY), Author(BOB_KEY)
    a1 = alice.write(HALL, events.make(ALICE))
    a2 = alice.write(HALL, events.make(HALL.place, owner=ALICE.entity_id()))
    b1 = bob.write(HALL, events.make(BOB), seen=[a1, a2])
    b2 = bob.write(HALL, events.ask(BOB.entity_id()), seen=[a1, a2])
    a3 = alice.write(HALL, events.make(BENCH, owner=ALICE.entity_id()), seen=[a1, a2, b1, b2])
    assert b1.refs == (a2.event_hash(),)
    assert b2.refs == (b1.event_hash(),)             # a2 is behind b1 already
    assert set(a3.refs) == {a2.event_hash(), b2.event_hash()}
    assert a3.refs == tuple(sorted(a3.refs))


def test_an_event_points_at_no_strangers_event_that_does_not_count() -> None:
    """Bob asks to enter a hall that nobody founded. His request does not
    count, and he does not matter there, so Alice's next event points past
    it, at his making."""
    alice, bob = Author(ALICE_KEY), Author(BOB_KEY)
    a1 = alice.write(HALL, events.make(ALICE))
    b1 = bob.write(HALL, events.make(BOB), seen=[a1])
    b2 = bob.write(HALL, events.ask(BOB.entity_id()), seen=[a1])
    a2 = alice.write(HALL, events.make(BENCH, owner=ALICE.entity_id()), seen=[a1, b1, b2])
    assert set(a2.refs) == {a1.event_hash(), b1.event_hash()}


def test_an_event_points_at_nothing_whose_past_it_has_not_read() -> None:
    """Alice has read Bob's second event and not his first. The second waits
    for the first, so Alice does not point at it."""
    alice, bob = Author(ALICE_KEY), Author(BOB_KEY)
    a1 = alice.write(HALL, events.make(ALICE))
    a2 = alice.write(HALL, events.make(HALL.place, owner=ALICE.entity_id()))
    bob.write(HALL, events.make(BOB), seen=[a1, a2])
    b2 = bob.write(HALL, events.ask(BOB.entity_id()), seen=[a1, a2])
    a3 = alice.write(HALL, events.make(BENCH, owner=ALICE.entity_id()), seen=[a1, a2, b2])
    assert a3.refs == (a2.event_hash(),)


def a_guest():  # type: ignore[no-untyped-def]
    """Alice's hall, with Bob let in as a guest."""
    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(BOB.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    return scene


def test_an_event_points_at_a_refused_event_of_one_who_matters() -> None:
    """Bob, a guest, moves the bench, which is Alice's. That is refused.
    Alice's next event points at it all the same: she has read it, and
    once it is in the past of an event of hers it stays refused (section
    7.5)."""
    scene = a_guest()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=ALICE.entity_id()))
    moved = scene.write(BOB_KEY, HALL, events.move(BENCH.entity_id(), at={"east": "1m..2m"}))
    state = scene.replay(HALL)
    assert [refusal.event for refusal in state.refusals] == [moved.event_hash()]
    assert moved.event_hash() not in dict(state.heads)
    lamp = scene.write(ALICE_KEY, HALL, events.make(KETTLE.__class__(
        maker=ALICE.maker, name="lamp"), owner=ALICE.entity_id()))
    assert moved.event_hash() in lamp.refs


def test_a_copy_built_by_hand_changes_nothing_that_an_event_points_at() -> None:
    """A copy of Bob's newest event with a named constant for its author,
    or for its number, has the hash of the real event. The replay leaves
    it out. Handed to Alice before the real event, it must not take that
    event's place when she chooses what to point at, nor stop her."""
    import enum

    scene = a_guest()
    newest = scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=BOB.entity_id()))
    read = scene.events(HALL)
    alice, word = scene.author(ALICE_KEY), events.make(LAMP, owner=ALICE.entity_id())
    plain = alice.draft(HALL, word, read)
    assert newest.event_hash() in plain.refs

    class Who(enum.Enum):
        BOB = newest.author

    class Number(enum.Enum):
        SAME = newest.seq

    as_bytes = tuple(bytes.fromhex(ref) for ref in newest.refs)
    for copy in (dataclasses.replace(newest, author=Who.BOB),
                 dataclasses.replace(newest, seq=Number.SAME),
                 dataclasses.replace(newest, refs=as_bytes)):
        assert copy.event_hash() == newest.event_hash()
        assert alice.draft(HALL, word, [copy, *read]).refs == plain.refs
        assert alice.draft(HALL, word, [*read, copy]).refs == plain.refs


def test_a_strangers_event_cannot_hide_the_newest_of_one_who_matters() -> None:
    """A stranger signs an event that points at Bob's newest one, so that
    nothing else needs to point at it, and thirty-three more strangers
    sign newer events, so that Alice's next event has no room for the
    first stranger's. Alice's event points at Bob's all the same: he
    matters in the hall, and she has read it."""
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import address_of, sign_envelope

    from swarmverse.author import MAX_REFS

    scene = a_guest()
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=BOB.entity_id()))
    newest = scene.write(BOB_KEY, HALL, events.move(KETTLE.entity_id(), at={"east": "1m..2m"}))

    def stranger(n: int, refs: tuple[str, ...]) -> list[Envelope]:
        signer = key(f"{0xa0 + n:02x}")
        address = address_of(signer)
        made = sign_envelope(Envelope(
            channel=HALL.channel_id(), author=address, seq=1, kind=EventKind.CONTROL, refs=refs,
            inline=events.encode(events.make(person(f"s{n}", address)))), signer)
        return [made]

    cover = stranger(0, (newest.event_hash(),))
    scene.written += cover
    covered = scene.replay(HALL)
    assert newest.event_hash() not in dict(covered.heads)    # the stranger's stands in front
    for n in range(1, MAX_REFS + 2):
        scene.written += stranger(n, (cover[0].event_hash(),))
    lamp = scene.write(ALICE_KEY, HALL, events.make(KETTLE.__class__(
        maker=ALICE.maker, name="lamp"), owner=ALICE.entity_id()))
    assert cover[0].event_hash() not in lamp.refs
    assert newest.event_hash() in lamp.refs
    assert len(lamp.refs) == 1 + MAX_REFS    # her own last, Bob's, and strangers for the rest


def test_strangers_cannot_swell_an_honest_event() -> None:
    """Three hundred strangers each make themselves known. Alice's next
    event points at the newest of them as far as there is room, and not at
    all three hundred. Events that do not count are not pointed at at all."""
    from swarmfs.signer import Signer
    from ucomm.signing import address_of

    from swarmverse.author import MAX_REFS
    from swarmverse.entity import Founding

    alice = Author(ALICE_KEY)
    seen = [alice.write(HALL, events.make(ALICE))]
    seen.append(alice.write(HALL, events.make(HALL.place, owner=ALICE.entity_id())))
    for number in range(300):
        signer = Signer((number + 1).to_bytes(2, "big") * 16)
        address = address_of(signer)
        stranger = Founding(maker=address, name=f"s{number}", key=address, can=("move",))
        seen.append(Author(signer).write(HALL, events.make(stranger), seen=seen[:2]))
    bench = alice.write(HALL, events.make(BENCH, owner=ALICE.entity_id()), seen=seen)
    assert len(bench.refs) == 1 + MAX_REFS


def test_an_author_keeps_one_log_for_each_place() -> None:
    yard = PlaceFounding(place=dataclasses.replace(HALL.place, name="yard"),
                         owner=ALICE.entity_id())
    alice = Author(ALICE_KEY)
    in_hall = alice.write(HALL, events.make(ALICE))
    in_yard = alice.write(yard, events.make(ALICE))
    assert alice.events(HALL) == [in_hall] and alice.events(yard) == [in_yard]
    assert in_hall.seq == in_yard.seq == 1
    assert in_hall.channel != in_yard.channel
    # an event of another place is not something seen in this one
    again = alice.write(HALL, events.make(BENCH), seen=[in_yard])
    assert again.refs == (in_hall.event_hash(),)


def test_the_log_is_read_back_from_its_root() -> None:
    """The author's store names the whole log by one root."""
    blobs = MemoryBytesStore()
    alice = Author(ALICE_KEY, store=RecordStore(blobs))
    alice.write(HALL, events.make(ALICE))
    alice.write(HALL, events.make(BENCH, owner=ALICE.entity_id()))
    root = alice.store.root
    assert len(bytes.fromhex(str(root))) == 32
    reader = Author(ALICE_KEY, store=RecordStore.at(root, blobs))
    assert reader.events(HALL) == alice.events(HALL)


def test_collect_gathers_the_logs_of_the_authors_read() -> None:
    alice, bob = Author(ALICE_KEY), Author(BOB_KEY)
    a1 = alice.write(HALL, events.make(ALICE))
    b1 = bob.write(HALL, events.make(BOB), seen=[a1])
    assert collect(HALL, [alice, bob]) == [a1, b1]
    assert collect(HALL, [bob]) == [b1]
    assert collect(HALL, []) == []


def test_a_malformed_event_is_not_signed() -> None:
    alice = Author(ALICE_KEY)
    with pytest.raises(ValueError):
        alice.write(HALL, {"op": "dance"})
    assert alice.events(HALL) == []
