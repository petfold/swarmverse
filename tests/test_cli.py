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
    assert ok(run, "find hall kitchen --where owned-by(bob) in(kitchen)") == "kettle"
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


# --- a home that strangers write into -------------------------------------------

def _door_to_a_place_of_later_rules(run):  # type: ignore[no-untyped-def]
    """Bob, a guest, hangs a door in the hall that leads to a garden which
    follows a later version of the rules. Returns the garden's record."""
    from swarmverse import events
    from swarmverse.entity import Founding
    from swarmverse.place import PlaceFounding

    for line in ("person alice", "person bob", "place hall --as alice",
                 "give hall bob guest --as alice", "thing door --as bob",
                 "put door hall --at east=1m..2m --as bob", "thing bench --as alice",
                 "put bench hall --as alice"):
        ok(run, line)
    world = World(run.home)
    bob = world.entity("bob")
    garden = PlaceFounding(place=Founding(maker=bob.maker, name="garden"),
                           owner=bob.entity_id(), rules=2)
    world.act("bob", "hall", events.link(world.entity("door").entity_id(), garden))
    return garden


def test_looking_writes_nothing_and_a_strange_door_does_not_break_the_home(run) -> None:  # type: ignore[no-untyped-def]
    _door_to_a_place_of_later_rules(run)
    assert "door leads to garden" in ok(run, "look hall")
    assert "door leads to garden" in ok(run, "page hall")
    assert sorted(path.name for path in (run.home / "places").iterdir()) == ["hall.json"]
    assert ok(run, "where bench") == "bench is in hall"
    code, text = run("go door --as alice")
    assert code == 1 and "this version cannot read it" in text
    assert sorted(path.name for path in (run.home / "places").iterdir()) == ["hall.json"]
    assert ok(run, "where bench") == "bench is in hall"


def test_a_home_that_holds_an_unreadable_place_still_works(run) -> None:  # type: ignore[no-untyped-def]
    garden = _door_to_a_place_of_later_rules(run)
    World(run.home)._save("places", "garden", garden.to_json())   # an older version did
    assert ok(run, "where bench") == "bench is in hall"
    code, text = run("look garden")
    assert code == 1 and "cannot replay it" in text and "Traceback" not in text


def test_a_new_place_does_not_overwrite_a_learned_one(run) -> None:  # type: ignore[no-untyped-def]
    from swarmverse.entity import Founding
    from swarmverse.place import PlaceFounding

    ok(run, "person alice")
    ok(run, "person bob")
    world = World(run.home)
    bob = world.entity("bob")
    garden = PlaceFounding(place=Founding(maker=bob.maker, name="garden"),
                           owner=bob.entity_id())
    assert world.learn(garden) == "garden"
    code, text = run("place garden --as alice")
    assert code == 1 and "knows a garden already" in text
    assert World(run.home).place("garden") == garden
    other = PlaceFounding(place=Founding(maker=bob.maker, name="garden", can=("own",)),
                          owner=bob.entity_id())
    name = World(run.home).learn(other)
    assert name == f"garden-{other.channel_id()[:8]}" and World(run.home).place(name) == other
    assert World(run.home).learn(other) == name and World(run.home).learn(garden) == "garden"


def test_the_log_says_no_to_an_event_that_its_author_did_not_sign(run) -> None:  # type: ignore[no-untyped-def]
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import address_of
    from ucomm.store import envelope_to_record

    from swarmverse import events

    for line in ("person alice", "person bob", "person mallory", "place hall --as alice",
                 "give hall bob guest --as alice"):
        ok(run, line)
    world = World(run.home)
    hall = world.place("hall")
    alice, mallory = (address_of(world.signer(name)) for name in ("alice", "mallory"))
    stolen = next(env.sig for env in world.events("hall") if env.author == alice)
    removal = events.remove(world.entity("bob").entity_id(), last=0)
    forged = Envelope(channel=hall.channel_id(), author=alice, seq=9, kind=EventKind.CONTROL,
                      refs=(), sig=stolen, inline=events.encode(removal))
    store = world._store(mallory)
    store.put(f"log/{hall.channel_id()}/{mallory}/{1:020d}", envelope_to_record(forged))
    store.commit()
    lines = ok(run, "log hall").splitlines()
    assert lines[-1] == ("no   alice 9: remove bob, last 0   "
                         "(not a signed event of this place)")
    assert all(line.startswith("yes") for line in lines[:-1])
    assert "removed" not in ok(run, "look hall")


def test_a_mistake_gets_a_sentence_and_not_a_traceback(run) -> None:  # type: ignore[no-untyped-def]
    house(run)
    for line, why in (("root hall hall", "the same place is given twice"),
                      ("put bench hall --at east=1m..2m,north=1m..2m,up=1m..2m,down=1m..2m "
                       "--as alice", "one to three axes")):
        code, text = run(line)
        assert code == 1 and why in text and "Traceback" not in text, text


def test_a_removal_can_name_an_earlier_event_as_the_last_that_counts(run) -> None:  # type: ignore[no-untyped-def]
    """Alice sends Bob out and accepts his events only up to the second.
    What he did after it is taken back: the log shows it as not counting."""
    house(run)
    ok(run, "give hall bob guest --as alice")
    ok(run, "put bob hall --as bob")
    ok(run, "put kettle hall --as bob")
    assert ok(run, "remove hall bob --last 2 --as alice").startswith("bob is removed from hall")
    assert ok(run, "log hall").splitlines()[-4:] == [
        "yes  bob 2: move bob",
        "no   bob 3: make kettle, bob's   (signed after the owner's removal)",
        "no   bob 4: move kettle   (signed after the owner's removal)",
        "yes  alice 9: remove bob, last 2",
    ]
    assert run("remove hall bench --last 1 --as alice") == (
        1, "swarmverse: not done: a thing signs nothing, so its removal names no event")


def test_look_says_when_a_place_is_not_settled_and_a_removal_can_cut_the_cause_off(  # type: ignore[no-untyped-def]
        run, tmp_path) -> None:
    """Bob signs, by hand, a move that points at an event which does not
    exist. `look` says that the hall is not settled and whose event is at
    fault. Alice removes Bob. Her removal accepts his events up to the
    last that her home has read with all that it points at, the one
    before: the hall is settled again, and stays so when she lets Bob
    back in."""
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import address_of, sign_envelope

    from swarmverse import events as ev
    from swarmverse.author import Author

    house(run)
    ok(run, "give hall bob guest --as alice")
    ok(run, "put kettle hall --as bob")
    assert "not settled" not in ok(run, "look hall")
    world = World(tmp_path)
    signer = world.signer("bob")
    hall = world.place("hall")
    mine = [env for env in world.events("hall") if env.author == address_of(signer)]
    ghost = "ab" * 32
    move = sign_envelope(Envelope(
        channel=hall.channel_id(), author=address_of(signer), seq=len(mine) + 1,
        kind=EventKind.CONTROL, refs=tuple(sorted((mine[-1].event_hash(), ghost))),
        inline=ev.encode(ev.leave(world.entity("kettle").entity_id()))), signer)
    Author(signer, world._store(address_of(signer))).keep(move)
    look = ok(run, "look hall")
    assert look.splitlines()[-2:] == [
        "not settled: this home has not read everything",
        "  an event that bob pointed at was not read: abababab"]
    ok(run, "remove hall bob --as alice")
    assert "not settled" not in ok(run, "look hall")
    ok(run, "give hall bob guest --as alice")
    assert "not settled" not in ok(run, "look hall")
