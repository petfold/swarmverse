"""The command line: the world in text, for people (decision D18)."""

import pytest

from swarmverse.cli import main
from swarmverse.spelling import plain as _plain
from swarmverse.world import World


@pytest.fixture
def run(tmp_path, capsys, monkeypatch):  # type: ignore[no-untyped-def]
    """Run one command in a fresh home; returns (exit code, what it printed)."""
    monkeypatch.delenv("SWARMVERSE_AS", raising=False)
    monkeypatch.delenv("SWARMVERSE_HOME", raising=False)

    def call(line: str) -> tuple[int, str]:
        code = main(["--home", str(tmp_path), *line.split()])
        captured = capsys.readouterr()
        return code, (captured.out + captured.err).strip()

    call.home = tmp_path  # type: ignore[attr-defined]
    return call


def ok(run, line: str) -> str:  # type: ignore[no-untyped-def]
    code, text = run(line)
    assert code == 0, text
    return text


def house(run) -> None:  # type: ignore[no-untyped-def]
    for line in (
        "person alice", "person bob",
        "place hall --as alice", "place kitchen --as alice",
        "thing bench --as alice", "put bench hall --at east=1m..2m,north=0m..1m --as alice",
        "thing hall-door --as alice", "put hall-door hall --at east=4.9m..5m --as alice",
        "door hall hall-door --to kitchen --as alice",
        "thing kettle --as bob",
    ):
        ok(run, line)


def test_a_place_in_text(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    ok(run, "ask hall --as bob")
    assert ok(run, "accept hall bob --role guest --as alice") == "bob is in hall as guest"
    assert ok(run, "put kettle hall --at east=3m..3.5m --as bob") == (
        "kettle is in hall at east 3m..3.5m")
    root = World(run.home).filed("hall").root
    assert ok(run, "look hall") == f"""\
hall: a place of alice's, measured along east, north, up
root {root}

inside
  bench      alice's  east 1m..2m, north 0m..1m
  bob        guest
  hall-door  alice's  east 4.9m..5m
  kettle     bob's    east 3m..3.5m

doors
  hall-door leads to kitchen"""


def test_entering_needs_consent(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    code, text = run("put kettle hall --as bob")
    assert code == 1
    assert text == ("swarmverse: not done: the author's role does not let it bring or move "
                    "things here")
    assert ok(run, "ask hall --as bob") == "bob asks to be let into hall"
    assert "waiting to be let in\n  bob" in ok(run, "look hall")
    assert run("accept hall bob --as alice") == (
        1, "swarmverse: not done: an entity that acts comes in with a role")
    ok(run, "accept hall bob --role visitor --as alice")
    assert run("accept hall bob --role guest --as alice") == (
        1, "swarmverse: bob has not asked to be let into hall")


def test_going_through_the_door(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    ok(run, "give hall bob guest --as alice")
    ok(run, "put bob hall --as bob")
    ok(run, "put kettle hall --as bob")
    assert run("go hall-door --with kettle --as bob") == (
        1, "swarmverse: not done: in kitchen: the author's role does not let it bring or "
           "move things here")
    assert ok(run, "where bob") == "bob is in hall"
    ok(run, "give kitchen bob guest --as alice")
    assert ok(run, "go hall-door --with kettle --as bob") == (
        "bob went through hall-door into kitchen with kettle")
    assert ok(run, "where kettle") == "kettle is in kitchen"
    assert ok(run, "find hall kitchen --where of(bob) in(kitchen)") == "kettle"
    assert ok(run, "find hall kitchen --where door") == "hall-door"
    assert ok(run, "find hall kitchen --where acts in(hall)") == "nothing"
    assert ok(run, "root hall kitchen") == World(run.home).filed("hall", "kitchen").root


def test_removal_and_the_log(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    ok(run, "give hall bob guest --as alice")
    ok(run, "put bob hall --as bob")
    ok(run, "put kettle hall --as bob")
    assert ok(run, "remove hall bob --as alice") == (
        "bob is removed from hall; out went bob, kettle")
    assert run("put bob hall --as bob") == (
        1, "swarmverse: not done: signed after the owner's removal")
    look = ok(run, "look hall")
    assert "removed\n  bob" in look and "known here and at home\n  kettle (bob's)" in look
    assert ok(run, "log hall").splitlines()[-4:] == [
        "yes  bob 2: move bob",
        "yes  bob 3: make kettle, bob's",
        "yes  bob 4: move kettle",
        "yes  alice 9: remove bob, last 4",
    ]
    assert ok(run, "where kettle") == "kettle is in no place that this home knows"
    assert run("destroy hall kettle --as alice") == (
        1, "swarmverse: not done: only the owner of an entity destroys it")
    assert ok(run, "remove hall bench --as alice") == (
        "bench is removed from hall; out went bench")
    assert ok(run, "destroy hall bench --as alice") == "bench is no more"


def test_a_thing_with_no_owner_of_its_own(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    assert ok(run, "thing rock --nobodys --as alice").splitlines()[0] == (
        "rock has no owner of its own")
    assert ok(run, "put rock hall --as alice") == "rock is in hall"
    assert "  rock       alice's" in ok(run, "look hall")
    assert run("leave hall rock --as alice") == (
        1, "swarmverse: not done: a thing with no owner of its own has no home to go to")
    ok(run, "thing litter --nobodys --as bob")
    assert run("put litter hall --as bob") == (
        1, "swarmverse: not done: a thing with no owner of its own is made by the owner of "
           "the place")


def test_a_helper_and_roles(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    assert ok(run, "helper robo --can move,admit --as bob").splitlines()[0] == (
        "robo acts with a key of its own and is bob's; it can admit, move")
    assert ok(run, "give hall robo steward --as alice") == "robo is steward in hall"
    ok(run, "ask hall --as bob")
    assert ok(run, "accept hall bob --role guest --as robo") == "bob is in hall as guest"
    assert ok(run, "withdraw hall robo --as alice") == "robo holds no role in hall"
    assert ok(run, "leave hall --as bob") == "bob has left hall"
    assert "may come back\n  bob: guest" in ok(run, "look hall")
    assert ok(run, "door hall hall-door --shut --as alice") == "hall-door in hall leads nowhere"
    assert "doors" not in ok(run, "look hall")


def test_two_places_at_once_is_reported(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    ok(run, "put bench kitchen --as alice")
    assert ok(run, "where bench") == "bench is claimed by hall and kitchen: a clash"
    lines = ok(run, "root hall kitchen").splitlines()
    assert lines[1:] == ["clash: bench: in two places at once"]


def test_mistakes_are_told_in_a_sentence(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    for line, message in [
        ("look attic", "swarmverse: this home knows no place called attic"),
        ("put bench hall", "swarmverse: say who signs: --as NAME, or set SWARMVERSE_AS"),
        ("put bench hall --as carol", "swarmverse: this home holds no key for carol"),
        ("put bench hall --at east --as alice",
         "swarmverse: a position reads like east=1m..2m,north=0m..1m, not 'east'"),
        ("put bench hall --at west=1m..2m --as alice",
         "swarmverse: not done: 'west' is not an axis of this place's frame"),
        ("person alice", "swarmverse: this home knows a alice already; choose another name"),
        ("find hall --where east(2m..1m)",
         "swarmverse: empty range '2m..1m' (lo > hi)"),
    ]:
        assert run(line) == (1, message), line


def test_who_signs_can_come_from_the_environment(run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    house(run)
    monkeypatch.setenv("SWARMVERSE_AS", "alice")
    assert ok(run, "put bench hall --at east=2m..3m") == "bench is in hall at east 2m..3m"


def test_a_place_nobody_wrote_in_and_a_place_without_a_frame(run) -> None:  # type: ignore[no-untyped-def]
    ok(run, "person alice")
    ok(run, "place yard --frame none --as alice")
    assert ok(run, "look yard").splitlines()[0] == "yard: a place of alice's, with no frame"
    assert "inside: nothing" in ok(run, "look yard")
    assert ok(run, "log yard").splitlines() == ["yes  alice 1: make alice",
                                                "yes  alice 2: make yard, alice's, a place"]


@pytest.mark.parametrize("stored, shown", [
    ("1m..2m", "1m..2m"), ("..1m", "0m..1m"), ("3m..7/2m", "3m..3.5m"),
    ("49/10m..5m", "4.9m..5m"), ("1/3m..2/3m", "1/3m..2/3m"), ("-5/2m..-1m", "-2.5m..-1m"),
    ("1/8m..1/4m", "0.125m..0.25m"), ("odd", "odd"),
])
def test_a_range_is_shown_as_people_write_it(stored: str, shown: str) -> None:
    assert _plain(stored) == shown


def test_yes_answers_the_newest_request_and_leaves_none_waiting(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    ok(run, "ask hall kettle --at east=1m..2m --as bob")
    ok(run, "ask hall kettle --at east=3m..4m --as bob")
    ok(run, "ask hall kettle --at east=5m..6m --as bob")
    assert ok(run, "accept hall kettle --as alice") == "kettle is in hall"
    look = ok(run, "look hall")
    assert "kettle     bob's" in look and "east 5m..6m" in look and "waiting" not in look


def test_leave_takes_a_request_back(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    ok(run, "ask hall kettle --at east=1m..2m --as bob")
    assert "waiting" in ok(run, "look hall")
    assert ok(run, "leave hall kettle --as bob") == "kettle no longer asks to be let into hall"
    assert "waiting" not in ok(run, "look hall")
    code, text = run("leave hall kettle --as bob")
    assert code == 1 and "not in the place" in text
