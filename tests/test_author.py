"""An author's signed log in a place."""

import dataclasses

import pytest
from cast import ALICE, ALICE_KEY, BENCH, BOB, BOB_KEY, HALL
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


def test_an_event_points_at_nothing_that_does_not_count() -> None:
    """Bob asks to enter a hall that nobody founded. His request does not
    count, so Alice's next event points past it, at his making."""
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
