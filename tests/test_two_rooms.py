"""The first world: two rooms measured in metres, with a door between them
(docs/DESIGN.md, sections 4.2 and 7.8, decision D19)."""

from cast import (
    ALICE,
    ALICE_ADDRESS,
    ALICE_KEY,
    BOB,
    BOB_KEY,
    CAROL,
    CAROL_KEY,
    HALL,
    KETTLE,
    KITCHEN,
    LAMP,
    MALLORY_KEY,
    Scene,
)

from swarmverse import events
from swarmverse.entity import Founding
from swarmverse.filing import file
from swarmverse.place import PlaceFounding

A, B, C = ALICE.entity_id(), BOB.entity_id(), CAROL.entity_id()
KETTLE_ID, LAMP_ID = KETTLE.entity_id(), LAMP.entity_id()
HALL_NODE, KITCHEN_NODE = HALL.place.node(), KITCHEN.place.node()
# One door on each side of the wall: a thing is in one place at a time.
HALL_DOOR = Founding(maker=ALICE_ADDRESS, name="hall-door")
KITCHEN_DOOR = Founding(maker=ALICE_ADDRESS, name="kitchen-door")
EAST_WALL = {"east": "4.9m..5m", "north": "2m..3m"}
WEST_WALL = {"east": "0m..0.1m", "north": "2m..3m"}
SPOT = {"east": "1m..2m", "north": "1m..2m"}


def reasons(state) -> list[str]:  # type: ignore[no-untyped-def]
    return [refusal.reason for refusal in state.refusals]


def house() -> Scene:
    """Alice's hall and kitchen, each five metres wide. A door in the east
    wall of the hall leads to the kitchen, and a door in the west wall of
    the kitchen leads back. Bob is a guest in both rooms, Carol in the hall
    only. Bob stands in the hall with his kettle."""
    scene = Scene()
    for place, door, wall, other in ((HALL, HALL_DOOR, EAST_WALL, KITCHEN),
                                     (KITCHEN, KITCHEN_DOOR, WEST_WALL, HALL)):
        scene.write(ALICE_KEY, place, events.make(ALICE))
        scene.write(ALICE_KEY, place, events.make(place.place, owner=A))
        scene.write(ALICE_KEY, place, events.make(door, owner=A))
        scene.write(ALICE_KEY, place, events.move(door.entity_id(), at=wall))
        scene.write(ALICE_KEY, place, events.link(door.entity_id(), other))
        scene.write(BOB_KEY, place, events.make(BOB))
        scene.write(BOB_KEY, place, events.make(KETTLE, owner=B))
        scene.write(ALICE_KEY, place, events.give(B, "guest"))
    scene.write(CAROL_KEY, HALL, events.make(CAROL))
    scene.write(ALICE_KEY, HALL, events.give(C, "guest"))
    scene.write(BOB_KEY, HALL, events.move(B, at=SPOT))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT))
    scene.write(ALICE_KEY, KITCHEN, events.make(LAMP, owner=A))
    scene.write(ALICE_KEY, KITCHEN, events.move(LAMP_ID, at=SPOT))
    return scene


def both(scene: Scene):  # type: ignore[no-untyped-def]
    return file([scene.replay(HALL), scene.replay(KITCHEN)])


def test_two_rooms_measured_in_metres() -> None:
    scene = house()
    assert scene.replay(HALL).refusals == [] and scene.replay(KITCHEN).refusals == []
    world = both(scene)
    assert world.clashes == ()
    assert world.names("place") == ["hall", "kitchen"]
    assert world.names(f"in({HALL_NODE})") == ["bob", "hall-door", "kettle"]
    assert world.names(f"in({KITCHEN_NODE})") == ["kitchen-door", "lamp"]
    # The kettle and the lamp lie at the same numbers, each in its own room.
    assert world.within(HALL.place_id, east="0m..3m") == [B, KETTLE_ID]
    assert world.within(KITCHEN.place_id, east="1m..3m") == [LAMP_ID]
    assert world.within(HALL.place_id, east="4m..5m") == [HALL_DOOR.entity_id()]


def test_a_door_is_a_thing_that_leads_to_a_place() -> None:
    scene = house()
    hall = scene.replay(HALL)
    assert hall.links == {HALL_DOOR.entity_id(): KITCHEN}
    world = both(scene)
    assert world.names("door") == ["hall-door", "kitchen-door"]
    assert world.names("door", f"in({HALL_NODE})") == ["hall-door"]
    assert world.names(f"to({KITCHEN_NODE})") == ["hall-door"]
    assert world.names(f"to({HALL_NODE})") == ["kitchen-door"]
    assert world.links == {HALL_DOOR.entity_id(): KITCHEN, KITCHEN_DOOR.entity_id(): HALL}


def test_a_reader_of_one_room_can_follow_its_door() -> None:
    """The store of the hall alone holds the founding record of the kitchen,
    and from that record comes the kitchen's channel."""
    alone = file([house().replay(HALL)])
    assert alone.names("place") == ["hall"]                # the kitchen was not read
    assert alone.names(f"to({KITCHEN_NODE})") == ["hall-door"]
    kept = alone.dag.nodes[HALL_DOOR.node()].metadata["to"]
    assert PlaceFounding.from_json(kept) == KITCHEN
    assert PlaceFounding.from_json(kept).channel_id() == KITCHEN.channel_id()


def test_going_through_the_door() -> None:
    """Bob takes his kettle from the hall to the kitchen. He leaves one room
    and enters the other, which he may because he is a guest there too."""
    scene = house()
    there = scene.replay(HALL).links[HALL_DOOR.entity_id()]
    assert there == KITCHEN
    for entity in (KETTLE_ID, B):
        scene.write(BOB_KEY, HALL, events.leave(entity))
        scene.write(BOB_KEY, there, events.move(entity, at={"east": "0.2m..1m"}))
    world = both(scene)
    assert world.clashes == ()
    assert world.names(f"in({HALL_NODE})") == ["hall-door"]
    assert world.names(f"in({KITCHEN_NODE})") == ["bob", "kettle", "kitchen-door", "lamp"]
    assert world.names(f"owned-by({BOB.node()})") == ["kettle"]


def test_a_door_gives_no_consent() -> None:
    """Carol is a guest in the hall and nothing in the kitchen. The door tells
    her where the kitchen is. It does not let her in."""
    scene = house()
    scene.write(CAROL_KEY, HALL, events.move(C, at=SPOT))
    there = scene.replay(HALL).links[HALL_DOOR.entity_id()]
    scene.write(CAROL_KEY, HALL, events.leave(C))
    scene.write(CAROL_KEY, there, events.make(CAROL))
    scene.write(CAROL_KEY, there, events.move(C))
    kitchen = scene.replay(KITCHEN)
    assert C not in kitchen.inside
    assert reasons(kitchen) == ["the author's role does not let it bring or move things here"]
    asked = scene.write(CAROL_KEY, there, events.ask(C))
    assert list(scene.replay(KITCHEN).asks) == [asked.event_hash()]
    assert "carol" not in both(scene).names(f"in({KITCHEN_NODE})")


def test_entering_the_second_room_without_leaving_the_first_is_a_clash() -> None:
    scene = house()
    scene.write(BOB_KEY, KITCHEN, events.move(B))
    world = both(scene)
    assert [clash.what for clash in world.clashes] == ["in two places at once"]
    assert "bob" not in world.names(f"in({HALL_NODE})")
    assert "bob" not in world.names(f"in({KITCHEN_NODE})")


def test_whoever_may_move_the_door_says_where_it_leads() -> None:
    scene = house()
    scene.write(BOB_KEY, HALL, events.link(HALL_DOOR.entity_id(), None))       # not his
    scene.write(MALLORY_KEY, HALL, events.link(HALL_DOOR.entity_id(), HALL))
    scene.write(ALICE_KEY, HALL, events.link(HALL_DOOR.entity_id(), HALL))     # to itself
    scene.write(ALICE_KEY, HALL, events.link(LAMP_ID, KITCHEN))                # not here
    scene.write(ALICE_KEY, HALL, events.link(A, KITCHEN))
    state = scene.replay(HALL)
    assert state.links == {HALL_DOOR.entity_id(): KITCHEN}
    assert sorted(reasons(state)) == [
        "a door leads to another place",
        "the author does not act for this entity",
        "the author does not act for this entity",
        "this entity is not in the place",
        "this entity is not in the place",
    ]


def test_a_guest_may_bring_a_door_of_their_own() -> None:
    hatch = Founding(maker=BOB.maker, name="hatch")
    scene = house()
    scene.write(BOB_KEY, HALL, events.make(hatch, owner=B))
    scene.write(BOB_KEY, HALL, events.move(hatch.entity_id(), at={"up": "0m..0.1m"}))
    scene.write(BOB_KEY, HALL, events.link(hatch.entity_id(), KITCHEN))
    state = scene.replay(HALL)
    assert state.refusals == [] and state.links[hatch.entity_id()] == KITCHEN
    scene.write(ALICE_KEY, HALL, events.give(B, "visitor"))
    scene.write(BOB_KEY, HALL, events.link(hatch.entity_id(), None))
    assert reasons(scene.replay(HALL)) == [
        "the author's role does not let it bring or move things here"]


def test_one_who_acts_is_not_a_door() -> None:
    scene = house()
    scene.write(BOB_KEY, HALL, events.link(B, KITCHEN))
    assert reasons(scene.replay(HALL)) == ["a door is a thing, and this entity acts"]


def test_a_door_can_be_shut_and_leads_nowhere_once_it_is_gone() -> None:
    scene = house()
    door = HALL_DOOR.entity_id()
    scene.write(ALICE_KEY, HALL, events.link(door, None))
    scene.write(ALICE_KEY, HALL, events.link(door, None))
    state = scene.replay(HALL)
    assert state.links == {} and reasons(state) == ["this entity leads nowhere"]
    assert file([state]).names("door") == []
    scene.write(ALICE_KEY, HALL, events.link(door, KITCHEN))
    assert scene.replay(HALL).links == {door: KITCHEN}
    scene.write(ALICE_KEY, HALL, events.leave(door))
    assert scene.replay(HALL).links == {}
    scene.write(ALICE_KEY, HALL, events.move(door, at=EAST_WALL))
    assert scene.replay(HALL).links == {}            # brought back, it leads nowhere


def test_a_removed_guests_door_goes_home_with_them() -> None:
    hatch = Founding(maker=BOB.maker, name="hatch")
    scene = house()
    scene.write(BOB_KEY, HALL, events.make(hatch, owner=B))
    scene.write(BOB_KEY, HALL, events.move(hatch.entity_id()))
    scene.write(BOB_KEY, HALL, events.link(hatch.entity_id(), KITCHEN))
    scene.write(ALICE_KEY, HALL, events.remove(B, last=100))
    state = scene.replay(HALL)
    assert state.links == {HALL_DOOR.entity_id(): KITCHEN}
    assert hatch.entity_id() not in state.inside


def test_a_place_can_itself_be_a_door() -> None:
    """Alice sets her kitchen down in the hall as a thing and says that it
    leads to the kitchen. The store keeps both facts about it."""
    scene = house()
    scene.write(ALICE_KEY, HALL, events.make(KITCHEN.place, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(KITCHEN.place_id, at=SPOT))
    scene.write(ALICE_KEY, HALL, events.link(KITCHEN.place_id, KITCHEN))
    world = both(scene)
    kept = world.dag.nodes[KITCHEN_NODE].metadata
    assert kept["channel"] == KITCHEN.channel_id()
    assert PlaceFounding.from_json(kept["to"]) == KITCHEN
    assert world.names(f"to({KITCHEN_NODE})") == ["hall-door", "kitchen"]


def test_the_world_of_two_rooms_has_one_root_in_any_order() -> None:
    scene = house()
    hall, kitchen = scene.replay(HALL), scene.replay(KITCHEN)
    assert file([hall, kitchen]).root == file([kitchen, hall]).root
    assert file([hall, kitchen]).root != file([hall]).root
