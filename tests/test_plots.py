"""Plots: places set down in a world over the Earth (docs/DESIGN.md,
section 6.5, decision D27).

"A plot is a place of its holder's own, pinned to a rectangle and let in by
the world's owner, who keeps plots from overlapping." The replay keeps them
from overlapping too, so no reader has to trust the owner's care."""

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
    KETTLE,
    founded,
)

from swarmverse import events
from swarmverse.cli import main
from swarmverse.entity import Founding
from swarmverse.filing import TWO_FOUNDINGS, file
from swarmverse.place import EARTH, LOCAL, PlaceFounding, has_area, share_ground
from swarmverse.replay import NO_AREA, TAKEN, replay

A, B, C = ALICE.entity_id(), BOB.entity_id(), CAROL.entity_id()
GLOBE = PlaceFounding(place=Founding(maker=ALICE_ADDRESS, name="globe"), owner=A, frame=EARTH)
BOBS = PlaceFounding(place=Founding(maker=BOB_ADDRESS, name="bobs-plot"), owner=B, frame=LOCAL)
CAROLS = PlaceFounding(place=Founding(maker=CAROL_ADDRESS, name="carols-plot"), owner=C,
                       frame=LOCAL)
GLOBE_NODE, BOBS_NODE = GLOBE.place.node(), BOBS.place.node()

HERE = {"geo": "47.49..47.50,19.03..19.05"}
NEXT_DOOR = {"geo": "47.49..47.50,19.05..19.07"}        # shares the eastern edge
ACROSS = {"geo": "47.495..47.51,19.04..19.06"}          # lies across both
ELSEWHERE = {"geo": "40..41,-75..-74"}


def reasons(state):  # type: ignore[no-untyped-def]
    return [refusal.reason for refusal in state.refusals]


def world():  # type: ignore[no-untyped-def]
    """Alice's globe, with Bob and Carol known in it."""
    scene = founded(GLOBE)
    scene.write(BOB_KEY, GLOBE, events.make(BOB))
    scene.write(CAROL_KEY, GLOBE, events.make(CAROL))
    return scene


def hand_out(scene, signer, plot: PlaceFounding, at):  # type: ignore[no-untyped-def]
    """The holder makes the plot known as a place and asks for the ground;
    Alice, who owns the world, says yes."""
    scene.write(signer, GLOBE, events.make(plot.place, owner=plot.owner, place=plot))
    asked = scene.write(signer, GLOBE, events.ask(plot.place_id, at=at))
    return scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash()))


def test_rectangles_that_meet_along_an_edge_share_no_ground() -> None:
    here, next_door, across = "47.49..47.5,19.03..19.05", "47.49..47.5,19.05..19.07", \
        "47.495..47.51,19.04..19.06"
    assert share_ground(here, across) and share_ground(across, next_door)
    assert not share_ground(here, next_door) and not share_ground(here, "40..41,-75..-74")
    assert not share_ground(here, "47.5..47.51,19.05..19.07")        # corner to corner
    assert share_ground(here, here)
    assert share_ground("-17..-16,179..-179", "-17..-16,-180..-179.5")  # across the 180th
    assert share_ground("-17..-16,179..-179", "-17..-16,179.5..180")
    assert not share_ground("-17..-16,179..-179", "-17..-16,-179..-178")
    assert has_area(here) and not has_area("0..0,0..1") and not has_area("0..1,5..5")


def test_the_owner_of_the_world_hands_out_a_plot() -> None:
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, HERE)
    state = scene.replay(GLOBE)
    assert state.refusals == []
    assert state.inside == {BOBS.place_id: (("geo", "47.49..47.5,19.03..19.05"),)}
    assert state.known[BOBS.place_id].place == BOBS
    filed = file([state])
    assert filed.names("place", f"in({GLOBE_NODE})") == ["bobs-plot"]
    assert filed.names("place", "geo(47..48,19..20)") == ["bobs-plot"]
    assert filed.names(f"owned-by({BOB.node()})") == ["bobs-plot"]
    kept = filed.dag.nodes[BOBS_NODE].metadata
    assert kept["channel"] == BOBS.channel_id() and kept["frame"] == "local"


def test_ground_that_is_taken_is_not_handed_out_again() -> None:
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, HERE)
    hand_out(scene, CAROL_KEY, CAROLS, ACROSS)
    state = scene.replay(GLOBE)
    assert reasons(state) == [TAKEN]
    assert set(state.inside) == {BOBS.place_id}
    assert len(state.asks) == 1                         # Carol's request still waits


def test_neighbours_and_far_plots_are_fine() -> None:
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, HERE)
    hand_out(scene, CAROL_KEY, CAROLS, NEXT_DOOR)
    state = scene.replay(GLOBE)
    assert state.refusals == [] and set(state.inside) == {BOBS.place_id, CAROLS.place_id}
    far = world()
    hand_out(far, BOB_KEY, BOBS, HERE)
    hand_out(far, CAROL_KEY, CAROLS, ELSEWHERE)
    assert far.replay(GLOBE).refusals == []


def test_things_may_lie_on_a_plot() -> None:
    """Only places keep their ground to themselves."""
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, HERE)
    scene.write(ALICE_KEY, GLOBE, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, GLOBE, events.move(BENCH.entity_id(), at=ACROSS))
    state = scene.replay(GLOBE)
    assert state.refusals == [] and BENCH.entity_id() in state.inside


def test_a_place_that_does_not_say_it_is_one_is_a_thing_here() -> None:
    """Carol brings her plot in without its record. The world then knows it
    as a thing: it may lie on Bob's ground, and it is not filed as a place."""
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, HERE)
    scene.write(CAROL_KEY, GLOBE, events.make(CAROLS.place, owner=C))
    asked = scene.write(CAROL_KEY, GLOBE, events.ask(CAROLS.place_id, at=ACROSS))
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash()))
    state = scene.replay(GLOBE)
    assert state.refusals == [] and CAROLS.place_id in state.inside
    assert file([state]).names("place", f"in({GLOBE_NODE})") == ["bobs-plot"]


def test_a_guest_cannot_move_a_plot_onto_ground_that_is_taken() -> None:
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, HERE)
    hand_out(scene, CAROL_KEY, CAROLS, ELSEWHERE)
    asked = scene.write(CAROL_KEY, GLOBE, events.ask(C))
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash(), role="guest"))
    scene.write(CAROL_KEY, GLOBE, events.move(CAROLS.place_id, at=ACROSS))
    state = scene.replay(GLOBE)
    assert reasons(state) == [TAKEN]
    assert state.inside[CAROLS.place_id] == (("geo", "40..41,-75..-74"),)
    scene.write(CAROL_KEY, GLOBE, events.move(CAROLS.place_id, at=NEXT_DOOR))
    assert scene.replay(GLOBE).inside[CAROLS.place_id] == (("geo", "47.49..47.5,19.05..19.07"),)


def test_a_plot_may_be_moved_within_its_own_ground() -> None:
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, HERE)
    asked = scene.write(BOB_KEY, GLOBE, events.ask(B))
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash(), role="guest"))
    scene.write(BOB_KEY, GLOBE, events.move(BOBS.place_id,
                                            at={"geo": "47.49..47.495,19.03..19.04"}))
    state = scene.replay(GLOBE)
    assert state.refusals == []
    assert state.inside[BOBS.place_id] == (("geo", "47.49..47.495,19.03..19.04"),)


def test_a_plot_needs_ground() -> None:
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, {"geo": "47.49..47.49,19.03..19.05"})
    state = scene.replay(GLOBE)
    assert reasons(state) == [NO_AREA] and state.inside == {}


def test_a_plot_with_no_position_takes_no_ground() -> None:
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, None)
    hand_out(scene, CAROL_KEY, CAROLS, HERE)
    state = scene.replay(GLOBE)
    assert state.refusals == [] and state.inside[BOBS.place_id] is None


def test_removal_frees_the_ground() -> None:
    """Alice sends Bob's plot out of her world. The plot is not destroyed:
    it is Bob's, and it goes on in its own channel. Its ground is free."""
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, HERE)
    scene.write(ALICE_KEY, GLOBE, events.remove(BOBS.place_id))
    hand_out(scene, CAROL_KEY, CAROLS, ACROSS)
    state = scene.replay(GLOBE)
    assert state.refusals == [] and set(state.inside) == {CAROLS.place_id}
    assert BOBS.place_id in state.keeping(B)


def test_the_record_must_be_the_places_own() -> None:
    scene = world()
    scene.write(BOB_KEY, GLOBE, events.make(KETTLE, owner=B, place=BOBS))
    scene.write(BOB_KEY, GLOBE, events.make(BOBS.place, owner=None, place=BOBS))
    state = scene.replay(GLOBE)
    assert reasons(state) == ["the place's founding record is of another entity",
                              "the place's founding record names another owner"]
    assert KETTLE.entity_id() not in state.known and BOBS.place_id not in state.known


def test_every_reader_hands_the_ground_to_the_same_plot() -> None:
    """Bob's and Carol's requests for the same ground are both accepted, by
    Alice and by a steward who had not seen each other's answer. The
    order decides, and it is the same for every reader: the owner's event
    comes before what it had not read (section 7.5), so Alice's yes
    stands."""
    scene = world()
    asked = scene.write(CAROL_KEY, GLOBE, events.ask(C))
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash(), role="steward"))
    scene.write(BOB_KEY, GLOBE, events.make(BOBS.place, owner=B, place=BOBS))
    scene.write(CAROL_KEY, GLOBE, events.make(CAROLS.place, owner=C, place=CAROLS))
    bobs = scene.write(BOB_KEY, GLOBE, events.ask(BOBS.place_id, at=HERE))
    carols = scene.write(CAROL_KEY, GLOBE, events.ask(CAROLS.place_id, at=ACROSS))
    seen = list(scene.written)
    scene.write(ALICE_KEY, GLOBE, events.accept(bobs.event_hash()), seen=seen)
    scene.write(CAROL_KEY, GLOBE, events.accept(carols.event_hash()), seen=seen)
    collected = scene.events(GLOBE)
    first = replay(GLOBE, collected)
    assert reasons(first) == [TAKEN]
    plots = {BOBS.place_id, CAROLS.place_id}
    assert set(first.inside) & plots == {BOBS.place_id}
    for seed in range(12):
        shuffled = list(collected)
        random.Random(seed).shuffle(shuffled)
        again = replay(GLOBE, shuffled)
        assert again.inside == first.inside and file([again]).root == file([first]).root


def test_what_is_in_a_plot_is_in_the_world() -> None:
    """A reader replays the world and Bob's plot together. Bob's kettle is
    in his plot, measured in the plot's own metres, and a question about
    the world finds it."""
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, HERE)
    scene.write(BOB_KEY, BOBS, events.make(BOB))
    scene.write(BOB_KEY, BOBS, events.make(BOBS.place, owner=B, place=BOBS))
    scene.write(BOB_KEY, BOBS, events.make(KETTLE, owner=B))
    scene.write(BOB_KEY, BOBS, events.move(KETTLE.entity_id(), at={"east": "1m..2m"}))
    both = file([scene.replay(GLOBE), scene.replay(BOBS)])
    assert both.clashes == ()
    assert both.names(f"in({BOBS_NODE})") == ["kettle"]
    assert both.names(f"in({GLOBE_NODE})") == ["bobs-plot", "kettle"]
    assert both.names("place") == ["bobs-plot", "globe"]
    assert both.names("geo(47..48,19..20)") == ["bobs-plot"]
    assert both.within(BOBS.place_id, east="0m..5m") == [KETTLE.entity_id()]
    assert both.dag.nodes[BOBS_NODE].metadata["channel"] == BOBS.channel_id()


def test_a_plot_under_two_records_is_a_clash() -> None:
    """Bob tells the world that his plot is measured in metres, and founds
    it with no frame. The two records are two channels: neither is filed."""
    other = PlaceFounding(place=BOBS.place, owner=B, frame="none")
    scene = world()
    hand_out(scene, BOB_KEY, BOBS, HERE)
    scene.write(BOB_KEY, other, events.make(BOB))
    scene.write(BOB_KEY, other, events.make(other.place, owner=B))
    both = file([scene.replay(GLOBE), scene.replay(other)])
    assert [(clash.what, clash.entity) for clash in both.clashes] == [
        (TWO_FOUNDINGS, BOBS.place_id)]
    assert both.names("place") == ["globe"]


def test_the_command_line_hands_out_a_plot(tmp_path, capsys) -> None:  # type: ignore[no-untyped-def]
    home = ["--home", str(tmp_path)]
    for line in ("person alice", "place globe --frame earth --as alice",
                 "person bob", "place cabin --as bob",
                 "ask globe cabin --at geo=47.49..47.50,19.03..19.05 --as bob",
                 "accept globe cabin --as alice",
                 "person carol", "place hut --as carol",
                 "ask globe hut --at geo=47.495..47.51,19.04..19.06 --as carol"):
        assert main([*home, *line.split()]) == 0, line
    capsys.readouterr()
    assert main([*home, *"accept globe hut --as alice".split()]) == 1
    assert "this ground is taken" in capsys.readouterr().err
    assert main([*home, "look", "globe"]) == 0
    shown = capsys.readouterr().out
    assert "cabin" in shown and "bob's, a place" in shown
    assert "47.49..47.5,19.03..19.05" in shown
