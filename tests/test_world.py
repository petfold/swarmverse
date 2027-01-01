"""A world kept in a home directory on one machine."""

import stat

import pytest

from swarmverse import events
from swarmverse.world import Refused, World, WorldError


def house(home) -> World:  # type: ignore[no-untyped-def]
    """Alice with a hall and a kitchen and a door between them, and Bob."""
    world = World(home)
    world.person("alice")
    world.person("bob")
    world.found("alice", "hall")
    world.found("alice", "kitchen")
    world.thing("alice", "door", "alice")
    world.know("hall", "door")
    door = world.entity("door").entity_id()
    world.act("alice", "hall", events.move(door, at={"east": "4.9m..5m"}))
    world.act("alice", "hall", events.link(door, world.place("kitchen")))
    world.thing("bob", "kettle", "bob")
    return world


def test_a_person_gets_a_key_that_only_its_holder_can_read(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = World(tmp_path)
    alice = world.person("alice")
    assert alice.acts and alice.may_own and alice.maker == alice.key
    key = tmp_path / "keys" / "alice"
    assert stat.S_IMODE(key.stat().st_mode) == 0o600
    assert len(bytes.fromhex(key.read_text().strip())) == 32
    assert world.owner("alice") is None and world.names("keys") == ["alice"]


def test_a_helper_is_made_by_its_owner_and_has_a_key_of_its_own(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = World(tmp_path)
    alice = world.person("alice")
    robo = world.person("robo", owner="alice", can=("move", "speak"))
    assert robo.maker == alice.key and robo.key not in (None, alice.key)
    assert world.owner("robo") == alice.entity_id()


def test_the_world_is_still_there_when_the_home_is_opened_again(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = house(tmp_path)
    root = world.filed("hall", "kitchen").root
    again = World(tmp_path)
    assert again.filed("hall", "kitchen").root == root
    assert again.names("places") == ["hall", "kitchen"]
    assert again.state("hall").founded and again.state("hall").refusals == []
    assert again.entity("door") == world.entity("door")


def test_an_event_that_would_not_count_is_not_written(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = house(tmp_path)
    world.know("hall", "kettle")
    before = len(world.events("hall"))
    with pytest.raises(Refused, match="role does not let it"):
        world.act("bob", "hall", events.move(world.entity("kettle").entity_id()))
    assert len(world.events("hall")) == before
    assert world.state("hall").refusals == []


def test_an_entity_is_made_known_with_its_owners_first(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = house(tmp_path)
    world.thing("bob", "firm", "bob", can=("own",))
    world.thing("bob", "desk", "firm")
    world.know("kitchen", "desk")
    state = world.state("kitchen")
    for name in ("bob", "firm", "desk"):
        assert world.entity(name).entity_id() in state.known
    world.know("kitchen", "desk")                    # nothing more to do
    assert len(world.events("kitchen")) == len(state.counted)


def test_only_a_maker_whose_key_is_here_makes_an_entity_known(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = house(tmp_path)
    (tmp_path / "keys" / "bob").unlink()
    with pytest.raises(WorldError, match="does not hold the maker's key"):
        world.know("hall", "kettle")


def test_going_through_a_door_takes_things_along(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = house(tmp_path)
    bob = world.entity("bob").entity_id()
    for place in ("hall", "kitchen"):
        world.know(place, "bob")
        world.act("alice", place, events.give(bob, "guest"))
    world.know("hall", "kettle")
    world.act("bob", "hall", events.move(bob))
    world.act("bob", "hall", events.move(world.entity("kettle").entity_id()))
    assert world.where("bob") == ["hall"] and world.through("door") == ("hall", "kitchen")
    assert world.go("bob", "door", ("kettle",)) == "kitchen"
    assert world.where("bob") == ["kitchen"] and world.where("kettle") == ["kitchen"]
    assert world.filed("hall", "kitchen").clashes == ()


def test_a_door_gives_no_consent_and_nobody_is_left_outside(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Bob is a guest in the hall only. The entry is tried first, so he is
    still in the hall afterwards."""
    world = house(tmp_path)
    bob = world.entity("bob").entity_id()
    world.know("hall", "bob")
    world.act("alice", "hall", events.give(bob, "guest"))
    world.act("bob", "hall", events.move(bob))
    with pytest.raises(Refused, match="in kitchen"):
        world.go("bob", "door")
    assert world.where("bob") == ["hall"]


def test_a_place_that_a_door_leads_to_is_learnt_under_its_name(tmp_path) -> None:  # type: ignore[no-untyped-def]
    there = World(tmp_path / "there")
    there.person("carol")
    garden = there.found("carol", "garden", frame="none")
    world = house(tmp_path / "here")
    assert world.learn(garden) == "garden" and world.learn(garden) == "garden"
    assert world.place("garden") == garden
    other = there.found("carol", "hall")             # a second hall, of Carol's
    assert world.learn(other) == f"hall-{other.channel_id()[:8]}"


def test_a_removal_names_the_newest_event_that_the_home_holds(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = house(tmp_path)
    bob = world.entity("bob").entity_id()
    world.know("hall", "bob")
    world.act("alice", "hall", events.give(bob, "guest"))
    world.act("bob", "hall", events.move(bob))
    assert world.removal("hall", "bob") == events.remove(bob, last=2)
    assert world.removal("hall", "door") == events.remove(world.entity("door").entity_id())
    world.act("alice", "hall", world.removal("hall", "bob"))
    with pytest.raises(Refused, match="signed after the owner's removal"):
        world.act("bob", "hall", events.move(bob))


def test_a_removal_accepts_no_event_whose_past_the_home_has_not_read(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Bob signs, by hand, an event that points at one which does not
    exist. The removal that the home writes names the event before it,
    and the hall is settled again, also after Alice lets Bob back in."""
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import address_of, sign_envelope

    from swarmverse.author import Author

    world = house(tmp_path)
    bob = world.entity("bob").entity_id()
    world.know("hall", "bob")
    world.act("alice", "hall", events.give(bob, "guest"))
    world.act("bob", "hall", events.move(bob))
    signer = world.signer("bob")
    mine = [env for env in world.events("hall") if env.author == address_of(signer)]
    move = sign_envelope(Envelope(
        channel=world.place("hall").channel_id(), author=address_of(signer),
        seq=len(mine) + 1, kind=EventKind.CONTROL,
        refs=tuple(sorted((mine[-1].event_hash(), "ab" * 32))),
        inline=events.encode(events.leave(bob))), signer)
    Author(signer, world._store(address_of(signer))).keep(move)
    assert not world.state("hall").settled
    assert world.removal("hall", "bob") == events.remove(bob, last=len(mine))
    world.act("alice", "hall", world.removal("hall", "bob"))
    assert world.state("hall").settled
    world.act("alice", "hall", events.give(bob, "guest"))
    assert world.state("hall").settled and bob not in world.state("hall").inside


def test_the_home_says_why_it_signs_no_yes_to_a_request_with_an_unread_past(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Bob's request, signed by hand, points at an event that nobody has.
    The home writes no yes to it and says why."""
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import address_of, sign_envelope

    from swarmverse.author import Author

    world = house(tmp_path)
    bob = world.entity("bob").entity_id()
    world.know("hall", "bob")
    signer = world.signer("bob")
    mine = [env for env in world.events("hall") if env.author == address_of(signer)]
    asked = sign_envelope(Envelope(
        channel=world.place("hall").channel_id(), author=address_of(signer),
        seq=len(mine) + 1, kind=EventKind.CONTROL,
        refs=tuple(sorted((mine[-1].event_hash(), "ab" * 32))),
        inline=events.encode(events.ask(bob))), signer)
    Author(signer, world._store(address_of(signer))).keep(asked)
    before = len(world.events("hall"))
    with pytest.raises(Refused, match="points at events that were not read"):
        world.act("alice", "hall", events.accept(asked.event_hash(), role="guest"))
    assert len(world.events("hall")) == before and world.state("hall").settled
    with pytest.raises(Refused, match="no such request is waiting"):
        world.act("alice", "hall", events.accept("cd" * 32, role="guest"))


def test_a_removal_from_a_home_that_lost_a_log_accepts_what_the_owner_had_read(  # type: ignore[no-untyped-def]
        tmp_path) -> None:
    """Bob's first event in the hall points at the newest event of Carol, a
    stranger. Alice gives Bob a role, so her event has his first in its
    past. Then her home loses Carol's log, and holds no event of Bob's
    with all that it points at. Her removal still accepts his first
    event: she had read it. It does not accept his second, which no event
    of hers has in its past."""
    import shutil

    from ucomm.signing import address_of

    world = house(tmp_path)
    world.person("carol")
    world.know("hall", "carol")
    bob = world.entity("bob").entity_id()
    world.know("hall", "bob")
    world.act("alice", "hall", events.give(bob, "guest"))
    world.act("bob", "hall", events.move(bob))
    carol = address_of(world.signer("carol"))
    (first, _) = (env for env in world.events("hall")
                  if env.author == address_of(world.signer("bob")))
    assert any(env.author == carol and env.event_hash() in first.refs
               for env in world.events("hall"))
    assert world.removal("hall", "bob") == events.remove(bob, last=2)
    shutil.rmtree(tmp_path / "logs" / carol)
    lost = World(tmp_path)
    assert not lost.state("hall").settled
    assert lost.removal("hall", "bob") == events.remove(bob, last=1)


@pytest.mark.parametrize("name", ["", "../alice", "a b", "Ünï", "a/b", "x.json"])
def test_a_name_is_a_plain_word(tmp_path, name: str) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(WorldError):
        World(tmp_path).person(name)
    assert not (tmp_path / "keys").exists()


def test_what_the_home_does_not_know_is_an_error_that_says_so(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = house(tmp_path)
    for call, message in [
        (lambda: world.entity("lamp"), "knows no entity called lamp"),
        (lambda: world.place("attic"), "knows no place called attic"),
        (lambda: world.signer("door"), "holds no key for door"),
        (lambda: world.person("alice"), "knows a alice already"),
        (lambda: world.through("kettle"), "is not a door"),
        (lambda: world.found("alice", "attic", frame="moon"), "frame"),
    ]:
        with pytest.raises(WorldError, match=message):
            call()
    assert "attic" not in world.names("entities")
