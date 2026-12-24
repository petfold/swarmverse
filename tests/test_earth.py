"""A world over the Earth's frame (docs/DESIGN.md, sections 4.1 and 6.5).

Positions are rectangles of latitude and longitude, which OntoDAG calls
`geo` and reads exactly. The world here is Alice's, and invented: the first
Earth of decision D27 is Peter's to found."""

import pytest
from cast import ALICE, ALICE_ADDRESS, ALICE_KEY, BENCH, HALL, founded

from swarmverse import events
from swarmverse.cli import main
from swarmverse.entity import Founding
from swarmverse.filing import file
from swarmverse.place import EARTH, PlaceFounding, PositionError, rectangle

A = ALICE.entity_id()
LAMP = Founding(maker=ALICE_ADDRESS, name="lamp")
BENCH_ID, LAMP_ID = BENCH.entity_id(), LAMP.entity_id()
GLOBE = PlaceFounding(place=Founding(maker=ALICE_ADDRESS, name="globe"), owner=A, frame=EARTH)
GLOBE_NODE = GLOBE.place.node()
SQUARE = {"geo": "47.49..47.50,19.03..19.05"}       # a few streets of Budapest


def reasons(state):  # type: ignore[no-untyped-def]
    return [refusal.reason for refusal in state.refusals]


def test_a_rectangle_has_one_spelling() -> None:
    assert rectangle("47.490..47.50,19.03..19.050") == "47.49..47.5,19.03..19.05"
    assert GLOBE.position(SQUARE) == (("geo", "47.49..47.5,19.03..19.05"),)
    assert GLOBE.axes == ("geo",)


def test_a_spot_is_read_as_the_rectangle_its_digits_cover() -> None:
    """A position is a range and never a point: the width is the precision."""
    assert rectangle("47.4979,19.0402") == "47.49785..47.49795,19.04015..19.04025"
    assert rectangle("47,19") == "46.5..47.5,18.5..19.5"


def test_a_rectangle_may_cross_the_180th_meridian() -> None:
    assert rectangle("-17..-16,179..181") == "-17..-16,179..-179"


@pytest.mark.parametrize("wrong", [
    "91..92,0..1",                  # no such latitude
    "48..47,19..20",                # south above north
    "47..48",                       # no longitude
    "47..48,19..20,0..1",           # a third range
    "1/3..1/2,19..20",              # not decimal
    "47..48, 19..20",               # a space
    "47..48,19..20m",               # a unit
    "",
    "4" * 97,
    47.5,
    None,
])
def test_what_is_no_rectangle_is_refused(wrong: object) -> None:
    with pytest.raises(PositionError):
        rectangle(wrong)


def test_the_earths_frame_takes_no_local_axis_and_a_room_takes_no_rectangle() -> None:
    with pytest.raises(PositionError, match="'east' is not an axis"):
        GLOBE.position({"east": "1m..2m"})
    with pytest.raises(PositionError, match="'geo' is not an axis"):
        HALL.position(SQUARE)


def test_a_thing_is_put_at_a_rectangle_and_found_by_a_wider_one() -> None:
    scene = founded(GLOBE)
    scene.write(ALICE_KEY, GLOBE, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, GLOBE, events.move(BENCH_ID, at=SQUARE))
    state = scene.replay(GLOBE)
    assert state.refusals == []
    assert state.inside == {BENCH_ID: (("geo", "47.49..47.5,19.03..19.05"),)}
    filed = file([state])
    assert filed.names(f"in({GLOBE_NODE})") == ["bench"]
    assert filed.names("geo(47..48,19..20)") == ["bench"]                  # Budapest and more
    assert filed.names("geo(47.49..47.5,19.03..19.05)") == ["bench"]
    assert filed.names("geo(40..41,19..20)") == []                         # elsewhere
    assert filed.names("geo(47.495..47.496,19.04..19.041)") == []          # a narrower one
    assert filed.within(GLOBE.place_id, geo="47..48,19..20") == [BENCH_ID]


def test_a_finer_position_given_later_takes_the_place_of_the_coarser() -> None:
    """Where an entity is, is one value that changes over time (section 4.4)."""
    scene = founded(GLOBE)
    scene.write(ALICE_KEY, GLOBE, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, GLOBE, events.move(BENCH_ID, at={"geo": "47..48,19..20"}))
    scene.write(ALICE_KEY, GLOBE, events.move(BENCH_ID, at={"geo": "47.4979,19.0402"}))
    filed = file([scene.replay(GLOBE)])
    assert filed.names("geo(47.4978..47.498,19.04..19.041)") == ["bench"]
    assert filed.names("geo(47..48,19..20)") == ["bench"]


def test_things_may_lie_on_the_same_ground() -> None:
    scene = founded(GLOBE)
    for thing in (BENCH, LAMP):
        scene.write(ALICE_KEY, GLOBE, events.make(thing, owner=A))
        scene.write(ALICE_KEY, GLOBE, events.move(thing.entity_id(), at=SQUARE))
    state = scene.replay(GLOBE)
    assert state.refusals == [] and set(state.inside) == {BENCH_ID, LAMP_ID}


def test_a_position_that_is_no_rectangle_does_not_count() -> None:
    scene = founded(GLOBE)
    scene.write(ALICE_KEY, GLOBE, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, GLOBE, events.move(BENCH_ID, at={"geo": "91..92,0..1"}))
    scene.write(ALICE_KEY, GLOBE, events.move(BENCH_ID, at={"east": "1m..2m"}))
    state = scene.replay(GLOBE)
    assert state.inside == {} and len(reasons(state)) == 2
    assert "latitudes lie in -90..90" in reasons(state)[0]
    assert "'east' is not an axis" in reasons(state)[1]


def test_the_command_line_keeps_a_world_over_the_earth(tmp_path, capsys) -> None:  # type: ignore[no-untyped-def]
    home = ["--home", str(tmp_path)]
    for line in ("person alice", "place globe --frame earth --as alice",
                 "thing bench --as alice",
                 "put bench globe --at geo=47.49..47.50,19.03..19.05 --as alice"):
        assert main([*home, *line.split()]) == 0
    capsys.readouterr()
    assert main([*home, "look", "globe"]) == 0
    shown = capsys.readouterr().out
    assert "over the Earth" in shown
    assert "bench" in shown and "47.49..47.5,19.03..19.05" in shown
    assert main([*home, *"put bench globe --at geo=95..96,0..1 --as alice".split()]) == 1
    assert "latitudes lie in -90..90" in capsys.readouterr().err
