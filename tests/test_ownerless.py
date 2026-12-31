"""A thing with no owner of its own belongs to the owner of the place it lies
in (docs/DESIGN.md, section 6.4). Peter's example is a rock in a desert."""

import pytest
from cast import (
    ALICE,
    ALICE_ADDRESS,
    ALICE_KEY,
    BOB,
    BOB_ADDRESS,
    BOB_KEY,
    HALL,
    KITCHEN,
    founded,
)

from swarmverse import events
from swarmverse.entity import Founding
from swarmverse.filing import TWO_FOUNDINGS, Clash, file
from swarmverse.place import PlaceFounding

A, B = ALICE.entity_id(), BOB.entity_id()
ROCK = Founding(maker=ALICE_ADDRESS, name="rock")
ROCK_ID = ROCK.entity_id()
SPOT = {"east": "1m..2m"}
SPOT_READ = (("east", "1m..2m"),)


def reasons(state) -> list[str]:  # type: ignore[no-untyped-def]
    return [refusal.reason for refusal in state.refusals]


def with_guest():  # type: ignore[no-untyped-def]
    """Alice's hall with a rock in it, and Bob as a guest."""
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(ROCK))
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    return scene


def test_it_lies_in_the_place_from_its_making_and_is_the_land_owners() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(ROCK))
    state = scene.replay(HALL)
    assert state.refusals == [] and state.inside == {ROCK_ID: None}
    assert state.landbound(ROCK_ID) and state.known[ROCK_ID].owner is None
    assert state.owner_of(ROCK_ID) == A
    filed = file([state])
    assert filed.names(f"owned-by({ALICE.node()})") == ["hall", "rock"]
    assert filed.names(f"in({HALL.place.node()})") == ["rock"]


def test_the_owner_of_the_land_moves_it() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(ROCK))
    scene.write(ALICE_KEY, HALL, events.move(ROCK_ID, at=SPOT))
    state = scene.replay(HALL)
    assert state.inside == {ROCK_ID: SPOT_READ} and state.refusals == []
    assert file([state]).within(HALL.place_id, east="0m..5m") == [ROCK_ID]


def test_nobody_else_moves_it_or_picks_it_up() -> None:
    """For anyone else, picking it up would be a change of owner."""
    scene = with_guest()
    scene.write(BOB_KEY, HALL, events.move(ROCK_ID, at=SPOT))
    scene.write(BOB_KEY, HALL, events.leave(ROCK_ID))
    state = scene.replay(HALL)
    assert state.inside[ROCK_ID] is None
    assert reasons(state) == ["the author does not act for this entity"] * 2
    assert not state.acts_for(BOB_ADDRESS, ROCK_ID)
    assert state.acts_for(ALICE_ADDRESS, ROCK_ID)


def test_only_the_owner_of_the_place_can_put_such_a_thing_there() -> None:
    """Bob cannot leave a thing of nobody's on Alice's land: she would become
    its owner without her signature."""
    litter = Founding(maker=BOB_ADDRESS, name="litter")
    scene = with_guest()
    scene.write(BOB_KEY, HALL, events.make(litter))
    state = scene.replay(HALL)
    assert litter.entity_id() not in state.known
    assert reasons(state) == [
        "a thing with no owner of its own is made by the owner of the place"]


def test_it_cannot_be_made_before_the_place_is_founded() -> None:
    from cast import Scene

    scene = Scene()
    scene.write(ALICE_KEY, HALL, events.make(ALICE))
    scene.write(ALICE_KEY, HALL, events.make(ROCK))
    state = scene.replay(HALL)
    assert ROCK_ID not in state.known and not state.founded
    assert reasons(state) == [
        "a thing with no owner of its own is made by the owner of the place"]


def test_it_is_not_sent_anywhere() -> None:
    """Section 7.1: it has no home, so it does not leave. Its owner keeps it."""
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(ROCK))
    scene.write(ALICE_KEY, HALL, events.leave(ROCK_ID))
    state = scene.replay(HALL)
    assert state.inside == {ROCK_ID: None}
    assert reasons(state) == ["a thing with no owner of its own has no home to go to"]


def test_what_acts_is_nobodys_for_standing_on_the_land() -> None:
    """A person in the hall is not Alice's (section 6.4)."""
    state = with_guest().replay(HALL)
    assert B in state.inside and not state.landbound(B) and state.owner_of(B) is None
    filed = file([state])
    assert "bob" not in filed.names(f"owned-by({ALICE.node()})")


def test_a_club_is_not_a_rock() -> None:
    """An entity that may own and names no owner is not the land owner's. In
    this version nobody can sign for it, so it is known and does nothing."""
    club = Founding(maker=BOB_ADDRESS, name="club", can=("own",))
    scene = with_guest()
    scene.write(BOB_KEY, HALL, events.make(club))
    scene.write(BOB_KEY, HALL, events.make(Founding(maker=BOB_ADDRESS, name="cup"),
                                           owner=club.entity_id()))
    scene.write(BOB_KEY, HALL, events.move(club.entity_id()))
    state = scene.replay(HALL)
    assert club.entity_id() in state.known and club.entity_id() not in state.inside
    assert not state.landbound(club.entity_id())
    assert reasons(state) == ["the maker does not act for the owner named",
                              "the author does not act for this entity"]


def test_the_same_rock_in_two_rooms_is_filed_in_neither() -> None:
    hall, kitchen = founded(HALL), founded(KITCHEN)
    hall.write(ALICE_KEY, HALL, events.make(ROCK))
    kitchen.write(ALICE_KEY, KITCHEN, events.make(ROCK))
    both = file([hall.replay(HALL), kitchen.replay(KITCHEN)])
    assert [clash.what for clash in both.clashes] == ["in two places at once"]
    assert "rock" not in both.names(f"owned-by({ALICE.node()})")
    assert both.names("entity") == ["alice", "hall", "kitchen", "rock"]


def test_a_place_with_two_founding_records_is_not_filed() -> None:
    """Alice founds her hall twice, once with a frame and once without. The
    two channels have no order between them, so a reader of both files
    neither, in whichever order they come."""
    bare = PlaceFounding(place=HALL.place, owner=A)
    one, two = founded(HALL), founded(bare)
    one.write(ALICE_KEY, HALL, events.make(ROCK))
    first, second = one.replay(HALL), two.replay(bare)
    both = file([first, second])
    assert both.clashes == (
        Clash(TWO_FOUNDINGS, HALL.place_id, tuple(sorted([HALL.channel_id(),
                                                          bare.channel_id()]))),)
    assert both.nodes == {} and both.root == file([second, first]).root
    assert file([first]).names("place") == ["hall"]


def test_one_place_is_given_once() -> None:
    state = founded().replay(HALL)
    with pytest.raises(ValueError):
        file([state, state])
