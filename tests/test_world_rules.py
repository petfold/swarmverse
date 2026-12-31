"""The rules the world adds to OntoDAG (docs/DESIGN.md, sections 4.3, 5.6
and 6.3): one place at a time, at most one owner, and only what may own
owns. tests/test_checks.py shows that OntoDAG alone takes all three."""

from cast import (
    ALICE,
    ALICE_ADDRESS,
    ALICE_KEY,
    BENCH,
    BOB,
    BOB_ADDRESS,
    BOB_KEY,
    CAROL,
    CAROL_KEY,
    HALL,
    KETTLE,
    KITCHEN,
    LAMP,
    founded,
)

from swarmverse import events
from swarmverse.entity import Founding
from swarmverse.filing import TWO_OWNERS, TWO_PLACES, Clash, file

A = ALICE.entity_id()
BENCH_ID, LAMP_ID = BENCH.entity_id(), LAMP.entity_id()
HALL_NODE, KITCHEN_NODE = HALL.place.node(), KITCHEN.place.node()
ACME = Founding(maker=ALICE_ADDRESS, name="acme", can=("own",))       # Alice's company
REX = Founding(maker=ALICE_ADDRESS, name="rex", key=BOB_ADDRESS, can=("move",))   # her dog
SPOT = {"east": "1m..2m"}


def reasons(state) -> list[str]:  # type: ignore[no-untyped-def]
    return [refusal.reason for refusal in state.refusals]


def test_only_what_may_own_owns() -> None:
    """A bone cannot be the dog's (section 5.6)."""
    bone = Founding(maker=ALICE_ADDRESS, name="bone")
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(REX, owner=A))
    scene.write(ALICE_KEY, HALL, events.make(bone, owner=REX.entity_id()))
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=BENCH_ID))
    state = scene.replay(HALL)
    assert bone.entity_id() not in state.known
    assert reasons(state) == ["the owner named may not own",
                              "the owner named is not known here"]


def test_a_company_owns_and_its_owner_signs_for_it() -> None:
    """Section 5.1: a company does not act, may own, and has an owner."""
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(ACME, owner=A))
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=ACME.entity_id()))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=SPOT))
    state = scene.replay(HALL)
    assert state.refusals == [] and BENCH_ID in state.inside
    filed = file([state])
    assert filed.names(f"owned-by({ACME.node()})") == ["bench"]
    assert filed.names(f"owned-by({ALICE.node()})") == ["acme", "bench", "hall"]


def test_an_entity_keeps_the_owner_it_was_made_with() -> None:
    """At most one owner, for life (decision D16)."""
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(ACME, owner=A))
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=ACME.entity_id()))
    scene.write(ALICE_KEY, HALL, events.make(BENCH))
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    state = scene.replay(HALL)
    assert state.known[BENCH_ID].owner == A
    assert reasons(state) == ["an entity keeps the owner it was made with"] * 2 + [
        "this entity is known here already"]


def test_ownership_cannot_run_in_a_circle() -> None:
    """An owner must be known before what it owns, and keeps its own owner."""
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(ACME, owner=A))
    scene.write(ALICE_KEY, HALL, events.make(ALICE, owner=ACME.entity_id()))
    state = scene.replay(HALL)
    assert state.known[A].owner is None
    assert reasons(state) == ["an entity keeps the owner it was made with"]


def bench_in(*places):  # type: ignore[no-untyped-def]
    """Alice brings her bench into each of `places` and leaves none."""
    states = []
    for place in places:
        scene = founded(place)
        scene.write(ALICE_KEY, place, events.make(BENCH, owner=A))
        scene.write(ALICE_KEY, place, events.move(BENCH_ID, at=SPOT))
        states.append((scene, place))
    return states


def test_one_place_at_a_time() -> None:
    """The bench is brought into the kitchen and never taken out of the hall.
    Each room alone shows it. Read together they disagree, and the bench is
    filed in neither (section 4.3)."""
    (hall_scene, _), (kitchen_scene, _) = bench_in(HALL, KITCHEN)
    hall, kitchen = hall_scene.replay(HALL), kitchen_scene.replay(KITCHEN)
    assert file([hall]).names(f"in({HALL_NODE})") == ["bench"]
    assert file([kitchen]).names(f"in({KITCHEN_NODE})") == ["bench"]
    both = file([hall, kitchen])
    assert both.clashes == (
        Clash(TWO_PLACES, BENCH_ID, tuple(sorted([HALL.place_id, KITCHEN.place_id]))),)
    assert both.names(f"in({HALL_NODE})") == both.names(f"in({KITCHEN_NODE})") == []
    assert "bench" in both.names("entity")
    assert not any(term.startswith(("in(", "frame(", "east("))
                   for term in both.dag.parents_of(BENCH.node()))
    assert both.root == file([kitchen, hall]).root


def test_a_thing_that_left_one_place_is_in_the_other() -> None:
    (hall_scene, _), (kitchen_scene, _) = bench_in(HALL, KITCHEN)
    hall_scene.write(ALICE_KEY, HALL, events.leave(BENCH_ID))
    both = file([hall_scene.replay(HALL), kitchen_scene.replay(KITCHEN)])
    assert both.clashes == ()
    assert both.names(f"in({KITCHEN_NODE})") == ["bench"]
    assert both.names(f"in({HALL_NODE})") == []


def test_at_most_one_owner_across_places() -> None:
    """In the hall the bench is Alice's; in the kitchen its maker says it is
    her company's. Read together, the bench is filed as nobody's."""
    hall_scene = founded(HALL)
    hall_scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    kitchen_scene = founded(KITCHEN)
    kitchen_scene.write(ALICE_KEY, KITCHEN, events.make(ACME, owner=A))
    kitchen_scene.write(ALICE_KEY, KITCHEN, events.make(BENCH, owner=ACME.entity_id()))
    kitchen_scene.write(ALICE_KEY, KITCHEN, events.move(BENCH_ID))
    both = file([hall_scene.replay(HALL), kitchen_scene.replay(KITCHEN)])
    assert both.clashes == (Clash(TWO_OWNERS, BENCH_ID, tuple(sorted([A, ACME.entity_id()]))),)
    assert both.names(f"in({KITCHEN_NODE})") == ["bench"]
    assert "bench" not in both.names(f"owned-by({ALICE.node()})")
    assert not any(term.startswith("owned-by(") for term in both.dag.parents_of(BENCH.node()))


def test_no_owner_in_one_place_and_an_owner_in_another_is_a_clash_too() -> None:
    hall_scene = founded(HALL)
    hall_scene.write(ALICE_KEY, HALL, events.make(ACME, owner=A))
    kitchen_scene = founded(KITCHEN)
    kitchen_scene.write(ALICE_KEY, KITCHEN, events.make(ACME))
    both = file([hall_scene.replay(HALL), kitchen_scene.replay(KITCHEN)])
    assert both.clashes == (Clash(TWO_OWNERS, ACME.entity_id(), ("", A)),)


def test_places_that_agree_do_not_clash() -> None:
    hall_scene = founded(HALL)
    hall_scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    hall_scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=SPOT))
    kitchen_scene = founded(KITCHEN)
    kitchen_scene.write(ALICE_KEY, KITCHEN, events.make(BENCH, owner=A))     # known, outside
    kitchen_scene.write(ALICE_KEY, KITCHEN, events.make(LAMP, owner=A))
    kitchen_scene.write(ALICE_KEY, KITCHEN, events.move(LAMP_ID, at=SPOT))
    both = file([hall_scene.replay(HALL), kitchen_scene.replay(KITCHEN)])
    assert both.clashes == ()
    assert both.names(f"owned-by({ALICE.node()})") == ["bench", "hall", "kitchen", "lamp"]


def test_a_local_position_needs_its_place() -> None:
    """Section 4.3: the bench in the hall and the lamp in the kitchen both lie
    at east 1m..2m. Asked without the place they mix; `within` names it."""
    hall_scene = founded(HALL)
    hall_scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    hall_scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=SPOT))
    kitchen_scene = founded(KITCHEN)
    kitchen_scene.write(ALICE_KEY, KITCHEN, events.make(LAMP, owner=A))
    kitchen_scene.write(ALICE_KEY, KITCHEN, events.move(LAMP_ID, at=SPOT))
    both = file([hall_scene.replay(HALL), kitchen_scene.replay(KITCHEN)])
    assert both.names("east(0m..5m)") == ["bench", "lamp"]              # mixed
    assert both.within(HALL.place_id, east="0m..5m") == [BENCH_ID]
    assert both.within(KITCHEN.place_id, east="0m..5m") == [LAMP_ID]
    assert both.within(KITCHEN.place_id, east="3m..5m") == []
    assert both.within(HALL.place_id) == [BENCH_ID]


# --- requests that were overtaken ----------------------------------------------

def _hall_with_a_steward_and_a_visitor():  # type: ignore[no-untyped-def]
    """Alice's hall. Carol is a steward. Bob is a visitor with a kettle."""
    scene = founded()
    for person, signer, role in ((CAROL, CAROL_KEY, "steward"), (BOB, BOB_KEY, "visitor")):
        scene.write(signer, HALL, events.make(person))
        asked = scene.write(signer, HALL, events.ask(person.entity_id()))
        scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role=role))
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=BOB.entity_id()))
    return scene


def test_a_steward_cannot_change_a_stewards_role_by_answering_an_old_request() -> None:
    scene = _hall_with_a_steward_and_a_visitor()
    bob = BOB.entity_id()
    scene.write(BOB_KEY, HALL, events.leave(bob))
    old = scene.write(BOB_KEY, HALL, events.ask(bob))
    scene.write(ALICE_KEY, HALL, events.give(bob, "steward"))
    scene.write(CAROL_KEY, HALL, events.accept(old.event_hash(), role="visitor"))
    state = scene.replay(HALL)
    assert state.roles[bob] == "steward"
    assert [refusal.reason for refusal in state.refusals] == [
        "only the owner changes the role of one who may let others in"]


def test_one_yes_answers_every_request_for_the_entity() -> None:
    """Bob asks twice for his kettle. Alice says yes to the second request.
    Bob takes the kettle home. The first request is gone: a steward cannot
    bring the kettle back by answering it."""
    scene = _hall_with_a_steward_and_a_visitor()
    kettle = KETTLE.entity_id()
    first = scene.write(BOB_KEY, HALL, events.ask(kettle, at={"east": "1m..2m"}))
    second = scene.write(BOB_KEY, HALL, events.ask(kettle, at={"east": "3m..4m"}))
    scene.write(ALICE_KEY, HALL, events.accept(second.event_hash()))
    state = scene.replay(HALL)
    assert state.inside[kettle] == (("east", "3m..4m"),) and state.asks == {}
    scene.write(BOB_KEY, HALL, events.leave(kettle))
    scene.write(CAROL_KEY, HALL, events.accept(first.event_hash()))
    state = scene.replay(HALL)
    assert kettle not in state.inside
    assert [refusal.reason for refusal in state.refusals] == ["no such request is waiting"]
    assert state.settled                      # the request was read: nothing is unknown


def test_leaving_takes_a_request_back() -> None:
    """Bob asks for his kettle and thinks better of it: leave, for a thing
    that only waits, withdraws the request. Nobody else can do that."""
    scene = _hall_with_a_steward_and_a_visitor()
    kettle = KETTLE.entity_id()
    asked = scene.write(BOB_KEY, HALL, events.ask(kettle, at={"east": "1m..2m"}))
    scene.write(CAROL_KEY, HALL, events.leave(kettle))
    state = scene.replay(HALL)
    assert list(state.asks) == [asked.event_hash()]
    assert [refusal.reason for refusal in state.refusals] == [
        "the author does not act for this entity"]
    scene.write(BOB_KEY, HALL, events.leave(kettle))
    assert scene.replay(HALL).asks == {}
    scene.write(BOB_KEY, HALL, events.leave(kettle))
    assert [refusal.reason for refusal in scene.replay(HALL).refusals][1:] == [
        "this entity is not in the place"]


def test_whoever_leaves_takes_back_what_they_asked_for() -> None:
    """Bob asks for his kettle, gets no answer and leaves the hall. Later a
    steward cannot say yes to the request he left behind."""
    scene = _hall_with_a_steward_and_a_visitor()
    kettle = KETTLE.entity_id()
    old = scene.write(BOB_KEY, HALL, events.ask(kettle, at={"east": "1m..2m"}))
    scene.write(BOB_KEY, HALL, events.leave(BOB.entity_id()))
    assert scene.replay(HALL).asks == {}
    scene.write(CAROL_KEY, HALL, events.accept(old.event_hash()))
    state = scene.replay(HALL)
    assert kettle not in state.inside
    assert [refusal.reason for refusal in state.refusals] == ["no such request is waiting"]


def test_one_who_acts_and_has_no_owner_is_made_by_its_own_key() -> None:
    """Mallory writes the record of a stork that acts with a key of its own.
    If she could make it known as nobody's in the hall, she could call it
    hers in a place of her own, and there move it or destroy it: a reader
    of both places would lose the stork from the hall. So one who has no
    owner signs its own record, and nobody else can state an owner for it."""
    from cast import CAROL_ADDRESS, MALLORY, MALLORY_ADDRESS, MALLORY_KEY

    stork = Founding(maker=MALLORY_ADDRESS, name="stork", key=CAROL_ADDRESS,
                     can=("move", "speak"))
    scene = founded()
    scene.write(MALLORY_KEY, HALL, events.make(stork))
    state = scene.replay(HALL)
    assert reasons(state) == ["one who acts and has no owner is made by its own key"]
    assert stork.entity_id() not in state.known
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    scene.write(MALLORY_KEY, HALL, events.make(stork, owner=MALLORY.entity_id()))
    state = scene.replay(HALL)
    assert state.owner_of(stork.entity_id()) == MALLORY.entity_id()   # as her helper, it may
    wild = Founding(maker=CAROL_ADDRESS, name="stork", key=CAROL_ADDRESS, can=("move",))
    scene.write(CAROL_KEY, HALL, events.make(wild))
    scene.write(MALLORY_KEY, HALL, events.make(wild, owner=MALLORY.entity_id()))
    state = scene.replay(HALL)
    assert state.owner_of(wild.entity_id()) is None
    assert reasons(state)[1:] == ["only its maker's signature makes an entity known"]
