"""Filing: the present facts of a place as an OntoDAG store with a root."""

import random

from cast import (
    ALICE,
    ALICE_ADDRESS,
    ALICE_KEY,
    BENCH,
    BOB,
    BOB_KEY,
    HALL,
    KETTLE,
    KITCHEN,
    Scene,
    founded,
)

from swarmverse import events
from swarmverse.entity import Founding
from swarmverse.filing import DECLARATIONS, file
from swarmverse.place import PlaceFounding
from swarmverse.replay import replay

A, B = ALICE.entity_id(), BOB.entity_id()
BENCH_ID, KETTLE_ID = BENCH.entity_id(), KETTLE.entity_id()
HALL_NODE, ALICE_NODE, BOB_NODE = HALL.place.node(), ALICE.node(), BOB.node()
YARD = PlaceFounding(place=Founding(maker=ALICE_ADDRESS, name="yard"), owner=A)
SPOT = {"east": "1m..2m", "north": "0m..1m"}
SHELF = {"east": "3m..3.5m", "up": "0.9m..1.1m"}


def furnished() -> Scene:
    """Alice's hall with her bench, and Bob as a guest with his kettle."""
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=SPOT))
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SHELF))
    return scene


def test_the_state_of_a_place_has_a_root() -> None:
    filed = file([furnished().replay(HALL)])
    assert len(bytes.fromhex(filed.root)) == 32
    assert filed.root == filed.dag.store.root
    assert set(filed.nodes) == {A, B, BENCH_ID, KETTLE_ID, HALL.place_id}


def test_where_things_are_is_one_question() -> None:
    filed = file([furnished().replay(HALL)])
    assert filed.names(f"in({HALL_NODE})") == ["bench", "bob", "kettle"]
    assert filed.find(f"in({HALL_NODE})", f"owned-by({BOB_NODE})") == [KETTLE_ID]
    assert filed.names("place") == ["hall"]


def test_whose_things_are_carries_through() -> None:
    filed = file([furnished().replay(HALL)])
    assert filed.names(f"owned-by({ALICE_NODE})") == ["bench", "hall"]
    assert filed.names(f"owned-by({BOB_NODE})") == ["kettle"]
    assert filed.dag.is_below(BENCH.node(), f"owned-by({ALICE_NODE})")
    assert not filed.dag.is_below(KETTLE.node(), f"owned-by({ALICE_NODE})")


def test_a_position_is_read_in_the_frame_of_its_place() -> None:
    filed = file([furnished().replay(HALL)])
    frame = f"frame({HALL_NODE})"
    assert filed.names(frame, "east(0m..2m)") == ["bench"]
    assert filed.names(frame, "east(0m..5m)") == ["bench", "kettle"]
    assert filed.names(frame, "east(0m..5m)", "up(0.5m..2m)") == ["kettle"]
    assert filed.names(frame) == ["bench", "kettle"]            # Bob has no position
    assert sorted(filed.dag.parents_of(BENCH.node())) == [
        "east(1m..2m)", "entity", f"frame({HALL_NODE})", f"in({HALL_NODE})", "north(..1m)",
        f"owned-by({ALICE_NODE})",
    ]


def test_what_an_entity_is_and_can_do_is_filed_too() -> None:
    filed = file([furnished().replay(HALL)])
    assert filed.names("acts") == ["alice", "bob"]
    assert filed.names("can-own") == ["alice", "bob"]
    assert filed.names("acts", f"in({HALL_NODE})") == ["bob"]
    assert filed.names("entity") == ["alice", "bench", "bob", "hall", "kettle"]


def test_a_role_is_filed_with_its_place() -> None:
    scene = furnished()
    filed = file([scene.replay(HALL)])
    assert filed.names(f"guest({HALL_NODE})") == ["bob"]
    assert filed.names(f"steward({HALL_NODE})") == []
    scene.write(ALICE_KEY, HALL, events.give(B, "steward"))
    again = file([scene.replay(HALL)])
    assert again.names(f"steward({HALL_NODE})") == ["bob"]
    assert again.root != filed.root


def test_the_founding_record_is_kept_with_the_entity() -> None:
    filed = file([furnished().replay(HALL)])
    assert filed.dag.nodes[BENCH.node()].metadata == BENCH.to_json()
    kept = filed.dag.nodes[HALL_NODE].metadata
    assert {key: kept[key] for key in ("maker", "name", "key", "can")} == HALL.place.to_json()
    assert kept["channel"] == HALL.channel_id()
    assert (kept["frame"], kept["rules"], kept["registry"]) == ("local", 1, HALL.registry)


def test_the_root_names_the_state_and_not_the_history() -> None:
    """A bench moved twice, and a bench put there at once, are one state."""
    direct, roundabout = founded(), founded()
    for scene in (direct, roundabout):
        scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    roundabout.write(ALICE_KEY, HALL, events.move(BENCH_ID, at={"east": "1m..2m"}))
    roundabout.write(ALICE_KEY, HALL, events.leave(BENCH_ID))
    for scene in (direct, roundabout):
        scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at={"east": "6m..7m"}))
    assert len(direct.events(HALL)) != len(roundabout.events(HALL))
    assert file([direct.replay(HALL)]).root == file([roundabout.replay(HALL)]).root


def test_another_state_has_another_root() -> None:
    scene = furnished()
    before = file([scene.replay(HALL)]).root
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": "3m..3.5m"}))
    assert file([scene.replay(HALL)]).root != before


def test_two_readers_reach_one_root_whatever_reaches_them_first() -> None:
    collected = furnished().events(HALL)
    root = file([replay(HALL, collected)]).root
    for seed in range(10):
        shuffled = list(collected)
        random.Random(seed).shuffle(shuffled)
        assert file([replay(HALL, shuffled)]).root == root


def test_a_place_that_nobody_founded_files_nothing() -> None:
    scene = Scene()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    assert file([scene.replay(HALL)]).root == file([]).root
    assert file([scene.replay(HALL)]).nodes == {}


def test_several_places_are_filed_in_one_store_in_any_order() -> None:
    hall = furnished().replay(HALL)
    scene = founded(YARD)
    scene.write(ALICE_KEY, YARD, events.make(Founding(maker=ALICE_ADDRESS, name="lamp"),
                                             owner=A))
    scene.write(ALICE_KEY, YARD, events.move(Founding(maker=ALICE_ADDRESS,
                                                      name="lamp").entity_id()))
    yard = scene.replay(YARD)
    both = file([hall, yard])
    assert both.root == file([yard, hall]).root
    assert both.names("place") == ["hall", "yard"]
    assert both.names(f"in({YARD.place.node()})") == ["lamp"]
    assert both.names(f"owned-by({ALICE_NODE})") == ["bench", "hall", "lamp", "yard"]


def test_every_store_declares_the_same_words() -> None:
    declared = [name for name, _ in DECLARATIONS]
    assert declared == ["owned-by", "frame", "east", "north", "up", "entity", "place", "acts",
                        "can-admit", "can-move", "can-own", "can-speak",
                        "guest", "steward", "visitor", "door", "to", "unread", "doubt"]
    empty = file([])
    assert all(name in empty.dag.nodes for name in declared)


def test_two_places_each_inside_the_other_are_a_clash_and_not_an_error() -> None:
    """Mallory brings her den into her lair and her lair into her den. Each
    place allows it. A reader of both files neither inside the other."""
    from cast import MALLORY, MALLORY_ADDRESS, MALLORY_KEY, Scene

    from swarmverse.filing import CIRCLE, Clash

    mallory = MALLORY.entity_id()
    den = PlaceFounding(place=Founding(maker=MALLORY_ADDRESS, name="den"), owner=mallory)
    lair = PlaceFounding(place=Founding(maker=MALLORY_ADDRESS, name="lair"), owner=mallory)
    burrow = PlaceFounding(place=Founding(maker=MALLORY_ADDRESS, name="burrow"), owner=mallory)
    bone = Founding(maker=MALLORY_ADDRESS, name="bone")

    def state(here, other):  # type: ignore[no-untyped-def]
        scene = Scene()
        scene.write(MALLORY_KEY, here, events.make(MALLORY))
        scene.write(MALLORY_KEY, here, events.make(here.place, owner=mallory))
        scene.write(MALLORY_KEY, here, events.make(other.place, owner=mallory))
        scene.write(MALLORY_KEY, here, events.move(other.place_id))
        if here is den:
            scene.write(MALLORY_KEY, here, events.make(bone, owner=mallory))
            scene.write(MALLORY_KEY, here, events.move(bone.entity_id()))
        return scene.replay(here)

    two = file([state(den, lair), state(lair, den)])
    places = tuple(sorted((den.place_id, lair.place_id)))
    assert two.clashes == tuple(sorted(
        (Clash(CIRCLE, den.place_id, places), Clash(CIRCLE, lair.place_id, places)),
        key=lambda clash: clash.entity))
    assert two.names(f"in({den.place.node()})") == ["bone"]     # the bone is on no circle
    assert two.names(f"in({lair.place.node()})") == []
    three = file([state(den, lair), state(lair, burrow), state(burrow, den)])
    assert sorted(clash.entity for clash in three.clashes) == sorted(
        (den.place_id, lair.place_id, burrow.place_id))
    assert file([state(lair, den), state(den, lair)]).root == two.root


def test_a_door_to_a_destroyed_place_leads_nowhere() -> None:
    door = Founding(maker=ALICE_ADDRESS, name="door")
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(door, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(door.entity_id()))
    scene.write(ALICE_KEY, HALL, events.link(door.entity_id(), KITCHEN))
    scene.write(ALICE_KEY, HALL, events.make(KITCHEN.place, owner=A))
    scene.write(ALICE_KEY, HALL, events.destroy(KITCHEN.place_id))
    filed = file([scene.replay(HALL)])
    assert KITCHEN.place_id not in filed.nodes and filed.links == {}
    assert filed.names(f"in({HALL.place.node()})") == ["door"]
