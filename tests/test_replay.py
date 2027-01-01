"""Replay: from the signed events of a place to its present facts."""

import dataclasses
import random

import pytest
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
    MALLORY,
    MALLORY_KEY,
    Scene,
    founded,
)
from ucomm.envelope import Envelope, EventKind
from ucomm.signing import address_of, sign_envelope

from swarmverse import events
from swarmverse.entity import Founding
from swarmverse.place import PlaceError, PlaceFounding
from swarmverse.replay import FORKED, LOOSE, MISSING, replay

A, B, C, M = (who.entity_id() for who in (ALICE, BOB, CAROL, MALLORY))
BENCH_ID, KETTLE_ID, HALL_ID = BENCH.entity_id(), KETTLE.entity_id(), HALL.place_id
SPOT = {"east": "1m..2m", "north": "0m..1m"}
SPOT_READ = (("east", "1m..2m"), ("north", "..1m"))


def reasons(state) -> list[str]:  # type: ignore[no-untyped-def]
    return [refusal.reason for refusal in state.refusals]


def let_in(scene: Scene, key, who: Founding, role: str | None = "guest"):  # type: ignore[no-untyped-def]
    """`who` makes itself known and asks; Alice accepts with `role`."""
    scene.write(key, HALL, events.make(who))
    asked = scene.write(key, HALL, events.ask(who.entity_id()))
    return scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role=role))


# --- founding ---------------------------------------------------------------

def test_a_place_is_founded_when_its_maker_makes_it_for_its_owner() -> None:
    scene = Scene()
    scene.write(ALICE_KEY, HALL, events.make(ALICE))
    assert not scene.replay(HALL).founded
    scene.write(ALICE_KEY, HALL, events.make(HALL.place, owner=A))
    state = scene.replay(HALL)
    assert state.founded and state.refusals == []
    assert state.owner_key == ALICE_ADDRESS
    assert state.known[HALL_ID].owner == A and state.known[A].owner is None
    assert state.inside == {} and state.roles == {}


def test_nothing_happens_in_a_place_that_nobody_founded() -> None:
    scene = Scene()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(BOB_KEY, HALL, events.move(B))
    state = scene.replay(HALL)
    assert not state.founded and state.inside == {}
    assert reasons(state) == ["the place is not founded"] * 2


def test_only_the_owner_named_in_the_founding_record_owns_the_place() -> None:
    scene = Scene()
    scene.write(ALICE_KEY, HALL, events.make(ALICE))
    scene.write(ALICE_KEY, HALL, events.make(HALL.place))                 # no owner
    assert reasons(scene.replay(HALL)) == ["the place's founding record names another owner"]


def test_a_stranger_cannot_found_a_place_in_the_owners_name() -> None:
    """Mallory writes a founding record that names Alice as owner. Without
    her signature the place stays unfounded."""
    theirs = PlaceFounding(place=Founding(maker=MALLORY.maker, name="den"), owner=A)
    scene = Scene()
    scene.write(MALLORY_KEY, theirs, events.make(MALLORY))
    scene.write(ALICE_KEY, theirs, events.make(ALICE))                    # she is known here
    scene.write(MALLORY_KEY, theirs, events.make(theirs.place, owner=A))
    state = scene.replay(theirs)
    assert not state.founded
    assert reasons(state) == ["the maker does not act for the owner named"]


# --- making ---------------------------------------------------------------

def test_an_entity_is_made_known_by_its_maker() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    state = scene.replay(HALL)
    assert state.known[BENCH_ID].founding == BENCH and state.known[BENCH_ID].owner == A
    assert BENCH_ID not in state.inside              # a new thing starts at home


def test_a_made_entity_is_refused_from_anyone_but_its_maker() -> None:
    scene = founded()
    scene.write(MALLORY_KEY, HALL, events.make(BENCH, owner=A))           # Alice's record
    state = scene.replay(HALL)
    assert BENCH_ID not in state.known
    assert reasons(state) == ["only its maker's signature makes an entity known"]


def test_nobody_is_made_an_owner_without_their_signature() -> None:
    scene = founded()
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    junk = Founding(maker=MALLORY.maker, name="junk")
    scene.write(MALLORY_KEY, HALL, events.make(junk, owner=A))
    scene.write(MALLORY_KEY, HALL, events.make(Founding(maker=MALLORY.maker, name="more"),
                                               owner=B))
    state = scene.replay(HALL)
    assert junk.entity_id() not in state.known
    assert reasons(state) == ["the maker does not act for the owner named",
                              "the owner named is not known here"]


def test_an_entity_is_made_once() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    assert reasons(scene.replay(HALL)) == ["this entity is known here already"]


# --- asking and accepting -----------------------------------------------------

def test_entering_needs_the_owners_consent_and_consent_comes_as_a_role() -> None:
    """Rules 1 and 2."""
    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    waiting = scene.replay(HALL)
    assert B not in waiting.inside and list(waiting.asks) == [asked.event_hash()]
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    state = scene.replay(HALL)
    assert state.inside == {B: None} and state.roles == {B: "guest"}
    assert state.asks == {} and state.refusals == []


def test_a_thing_is_asked_in_by_its_owner_and_takes_no_role() -> None:
    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    asked = scene.write(BOB_KEY, HALL, events.ask(KETTLE_ID, at=SPOT))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    assert reasons(scene.replay(HALL)) == ["a thing takes no role"]
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash()))
    state = scene.replay(HALL)
    assert state.inside == {KETTLE_ID: SPOT_READ} and state.roles == {}


def test_who_may_not_let_others_in_cannot_accept() -> None:
    scene = founded()
    let_in(scene, BOB_KEY, BOB, "guest")
    scene.write(CAROL_KEY, HALL, events.make(CAROL))
    asked = scene.write(CAROL_KEY, HALL, events.ask(C))
    scene.write(BOB_KEY, HALL, events.accept(asked.event_hash(), role="visitor"))
    scene.write(CAROL_KEY, HALL, events.accept(asked.event_hash(), role="visitor"))
    state = scene.replay(HALL)
    assert C not in state.inside
    assert reasons(state) == ["the author may not let others in"] * 2


def test_a_steward_lets_others_in_but_makes_no_stewards() -> None:
    scene = founded()
    let_in(scene, BOB_KEY, BOB, "steward")
    scene.write(CAROL_KEY, HALL, events.make(CAROL))
    asked = scene.write(CAROL_KEY, HALL, events.ask(C))
    scene.write(BOB_KEY, HALL, events.accept(asked.event_hash(), role="steward"))
    assert reasons(scene.replay(HALL)) == ["only the owner gives a role that lets others in"]
    scene.write(BOB_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    state = scene.replay(HALL)
    assert state.roles == {B: "steward", C: "guest"} and C in state.inside


@pytest.mark.parametrize("role, reason", [
    (None, "an entity that acts comes in with a role"),
    ("steward", "this place does not give that role"),
])
def test_a_person_comes_in_with_a_role_the_place_gives(role: str | None, reason: str) -> None:
    plain = dataclasses.replace(HALL, roles=("guest", "visitor"))
    scene = founded(plain)
    scene.write(BOB_KEY, plain, events.make(BOB))
    asked = scene.write(BOB_KEY, plain, events.ask(B))
    scene.write(ALICE_KEY, plain, events.accept(asked.event_hash(), role=role))
    state = scene.replay(plain)
    assert B not in state.inside and reasons(state) == [reason]


def test_a_request_is_answered_once_and_only_if_it_was_made() -> None:
    scene = founded()
    accepted = let_in(scene, BOB_KEY, BOB)
    asked = events.parse(accepted.inline)["ask"]  # type: ignore[index]
    scene.write(ALICE_KEY, HALL, events.accept(asked, role="steward"))
    scene.write(ALICE_KEY, HALL, events.accept("ab" * 32, role="guest"))
    state = scene.replay(HALL)
    assert state.roles == {B: "guest"}
    assert reasons(state) == ["no such request is waiting"] * 2


def test_asking_needs_standing_over_the_entity() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    scene.write(MALLORY_KEY, HALL, events.ask(BENCH_ID))                  # not his
    scene.write(MALLORY_KEY, HALL, events.ask(B))                         # not known
    scene.write(MALLORY_KEY, HALL, events.ask(M, at={"west": "1m..2m"}))  # no such axis
    scene.write(ALICE_KEY, HALL, events.ask(HALL_ID))
    state = scene.replay(HALL)
    assert state.asks == {}
    # Alice does not point at what did not count, so her refused request
    # has no fixed place among Mallory's.
    assert sorted(reasons(state)) == sorted([
        "the author does not act for this entity",
        "this entity is not known here",
        "'west' is not an axis of this place's frame",
        "a place cannot be inside itself",
    ])


# --- moving and leaving ---------------------------------------------------------

def test_the_owner_of_the_place_brings_and_moves_its_own_things() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=SPOT))
    assert scene.replay(HALL).inside == {BENCH_ID: SPOT_READ}
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at={"east": "6m..7m"}))
    assert scene.replay(HALL).inside == {BENCH_ID: (("east", "6m..7m"),)}
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID))
    assert scene.replay(HALL).inside == {BENCH_ID: None}
    assert scene.replay(HALL).refusals == []


def test_a_guest_brings_and_moves_her_own_things_without_asking_again() -> None:
    """Rule 2."""
    scene = founded()
    let_in(scene, BOB_KEY, BOB, "guest")
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT))
    scene.write(BOB_KEY, HALL, events.move(B, at={"east": "2m..3m"}))
    state = scene.replay(HALL)
    assert state.inside == {B: (("east", "2m..3m"),), KETTLE_ID: SPOT_READ}
    assert state.refusals == []


def test_a_visitor_may_not_bring_or_move_things() -> None:
    scene = founded()
    let_in(scene, BOB_KEY, BOB, "visitor")
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT))
    scene.write(BOB_KEY, HALL, events.move(B, at=SPOT))
    state = scene.replay(HALL)
    assert state.inside == {B: None}
    assert reasons(state) == ["the author's role does not let it bring or move things here"] * 2


def test_only_who_acts_for_a_thing_moves_it() -> None:
    """Bob is a guest, and the bench is Alice's."""
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=SPOT))
    let_in(scene, BOB_KEY, BOB, "guest")
    scene.write(BOB_KEY, HALL, events.move(BENCH_ID, at={"east": "9m..10m"}))
    scene.write(BOB_KEY, HALL, events.leave(BENCH_ID))
    state = scene.replay(HALL)
    assert state.inside[BENCH_ID] == SPOT_READ
    assert reasons(state) == ["the author does not act for this entity"] * 2


def test_a_stranger_moves_nothing_in() -> None:
    scene = founded()
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    scene.write(MALLORY_KEY, HALL, events.move(M))
    assert scene.replay(HALL).inside == {}


@pytest.mark.parametrize("at, reason", [
    ({"west": "1m..2m"}, "'west' is not an axis of this place's frame"),
    ({"east": "1m"}, "east: '1m' is a point; a position is a range"),
    ({"east": "2m..1m"}, "east: empty range '2m..1m' (lo > hi)"),
])
def test_a_position_must_fit_the_frame(at: dict[str, str], reason: str) -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=at))
    state = scene.replay(HALL)
    assert state.inside == {} and reasons(state) == [reason]


def test_a_place_without_a_frame_holds_things_without_positions() -> None:
    yard = PlaceFounding(place=Founding(maker=ALICE_ADDRESS, name="yard"), owner=A)
    scene = founded(yard)
    scene.write(ALICE_KEY, yard, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, yard, events.move(BENCH_ID, at=SPOT))
    scene.write(ALICE_KEY, yard, events.move(BENCH_ID))
    state = scene.replay(yard)
    assert state.inside == {BENCH_ID: None}
    assert reasons(state) == ["this place has no frame, so nothing in it has a position"]


def test_leaving_needs_nobodys_consent() -> None:
    """Rule 4: Bob takes his kettle home, and goes himself."""
    scene = founded()
    let_in(scene, BOB_KEY, BOB, "guest")
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT))
    scene.write(BOB_KEY, HALL, events.leave(KETTLE_ID))
    scene.write(BOB_KEY, HALL, events.leave(B))
    scene.write(BOB_KEY, HALL, events.leave(B))
    state = scene.replay(HALL)
    assert state.inside == {}
    assert state.roles == {B: "guest"}               # the consent stands
    assert reasons(state) == ["this entity is not in the place"]
    scene.write(BOB_KEY, HALL, events.move(B))       # so he may come back
    assert scene.replay(HALL).inside == {B: None}


# --- roles ------------------------------------------------------------------

def test_the_owner_gives_and_withdraws_roles() -> None:
    scene = founded()
    let_in(scene, BOB_KEY, BOB, "visitor")
    scene.write(ALICE_KEY, HALL, events.give(B, "steward"))
    assert scene.replay(HALL).roles == {B: "steward"}
    scene.write(ALICE_KEY, HALL, events.withdraw(B))
    state = scene.replay(HALL)
    assert state.roles == {} and state.inside == {B: None}      # still there, with no say
    scene.write(BOB_KEY, HALL, events.move(B, at=SPOT))
    assert reasons(scene.replay(HALL)) == [
        "the author's role does not let it bring or move things here"]


def test_what_a_steward_may_do_with_roles() -> None:
    scene = founded()
    let_in(scene, BOB_KEY, BOB, "steward")
    let_in(scene, CAROL_KEY, CAROL, "steward")
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    scene.write(BOB_KEY, HALL, events.give(M, "guest"))                   # may
    scene.write(BOB_KEY, HALL, events.give(M, "steward"))                 # may not
    scene.write(BOB_KEY, HALL, events.withdraw(C))                        # may not
    scene.write(BOB_KEY, HALL, events.give(C, "visitor"))                 # may not
    scene.write(BOB_KEY, HALL, events.withdraw(M))                        # may
    state = scene.replay(HALL)
    assert state.roles == {B: "steward", C: "steward"}
    assert reasons(state) == [
        "only the owner gives a role that lets others in",
        "only the owner changes the role of one who may let others in",
        "only the owner changes the role of one who may let others in",
    ]


def test_roles_are_for_entities_that_act_and_not_for_the_owner() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.give(BENCH_ID, "guest"))
    scene.write(ALICE_KEY, HALL, events.give(A, "guest"))
    scene.write(ALICE_KEY, HALL, events.give(B, "guest"))
    scene.write(ALICE_KEY, HALL, events.withdraw(BENCH_ID))
    state = scene.replay(HALL)
    assert state.roles == {}
    assert reasons(state) == [
        "a thing takes no role", "the owner needs no role",
        "this entity is not known here", "this entity holds no role here",
    ]


def test_anyone_may_lay_down_their_own_role() -> None:
    scene = founded()
    let_in(scene, BOB_KEY, BOB, "steward")
    scene.write(BOB_KEY, HALL, events.withdraw(B))
    state = scene.replay(HALL)
    assert state.roles == {} and state.refusals == []


def test_a_role_cannot_widen_what_an_entity_can_do() -> None:
    """Section 5.3: a dog moves itself and does nothing else, whatever its role."""
    rex = Founding(maker=BOB_ADDRESS, name="rex", key=CAROL.key, can=("move",))
    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    scene.write(BOB_KEY, HALL, events.make(rex, owner=B))
    scene.write(ALICE_KEY, HALL, events.give(rex.entity_id(), "steward"))
    scene.write(CAROL_KEY, HALL, events.move(rex.entity_id(), at=SPOT))   # the dog walks in
    scene.write(BOB_KEY, HALL, events.ask(B))
    asked = scene.written[-1].event_hash()
    scene.write(CAROL_KEY, HALL, events.accept(asked, role="guest"))      # and lets nobody in
    state = scene.replay(HALL)
    assert state.inside == {rex.entity_id(): SPOT_READ}
    assert reasons(state) == ["the author may not let others in"]


def test_an_owner_acts_for_what_its_things_own() -> None:
    """Section 5.1: Alice's helper owns a crate, and Alice may move it too."""
    helper = Founding(maker=ALICE_ADDRESS, name="helper", key=BOB_ADDRESS, can=("move", "own"))
    crate = Founding(maker=BOB_ADDRESS, name="crate")
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(helper, owner=A))
    scene.write(BOB_KEY, HALL, events.make(crate, owner=helper.entity_id()))
    scene.write(ALICE_KEY, HALL, events.move(crate.entity_id(), at=SPOT))
    state = scene.replay(HALL)
    assert state.refusals == [] and state.inside == {crate.entity_id(): SPOT_READ}
    assert state.acts_for(ALICE_ADDRESS, crate.entity_id())
    assert state.acts_for(BOB_ADDRESS, crate.entity_id())
    assert not state.acts_for(BOB_ADDRESS, A)


# --- what is not an event of the place ---------------------------------------

def test_an_event_altered_after_signing_is_left_out() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    moved = scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=SPOT))
    forged = dataclasses.replace(
        moved, inline=events.encode(events.move(BENCH_ID, at={"east": "8m..9m"})))
    state = replay(HALL, [*scene.events(HALL)[:-1], forged])
    assert state.inside == {} and state.refusals == []


def test_events_of_another_place_are_left_out() -> None:
    yard = PlaceFounding(place=Founding(maker=ALICE_ADDRESS, name="yard"), owner=A)
    scene = founded()
    other = founded(yard)
    other.write(ALICE_KEY, yard, events.make(BENCH, owner=A))
    other.write(ALICE_KEY, yard, events.move(BENCH_ID))
    state = replay(HALL, [*scene.events(HALL), *other.events(yard)])
    assert state.inside == {} and state.refusals == [] and len(state.counted) == 2


def test_a_broken_log_counts_up_to_the_break() -> None:
    """An event that does not point at the one before breaks the chain."""
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    channel = HALL.channel_id()
    loose = sign_envelope(Envelope(
        channel=channel, author=ALICE_ADDRESS, seq=4, kind=EventKind.CONTROL,
        inline=events.encode(events.move(BENCH_ID))), ALICE_KEY)
    state = replay(HALL, [*scene.events(HALL), loose])
    assert state.inside == {} and BENCH_ID in state.known
    assert reasons(state) == [LOOSE] and state.gaps == {}


def test_a_gap_in_a_log_makes_the_later_events_wait() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID))
    without_third = [env for env in scene.events(HALL) if env.seq != 3]
    state = replay(HALL, without_third)
    assert state.founded and BENCH_ID not in state.known and state.inside == {}
    assert reasons(state) == [MISSING] and state.gaps == {ALICE_ADDRESS: 3}
    whole = replay(HALL, scene.events(HALL))         # the missing event is read
    assert whole.refusals == [] and whole.gaps == {} and BENCH_ID in whole.inside


def test_two_events_with_one_number_void_the_log_from_there() -> None:
    """A fork helps nobody: both branches are lost."""
    scene = founded()
    first = scene.events(HALL)
    one = Scene()
    one.authors, one.written = dict(scene.authors), list(first)
    fork_a = scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    other = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=ALICE_ADDRESS, seq=3, kind=EventKind.CONTROL,
        refs=(first[-1].event_hash(),),
        inline=events.encode(events.make(Founding(maker=ALICE_ADDRESS, name="stool"),
                                         owner=A))), ALICE_KEY)
    state = replay(HALL, [*first, fork_a, other])
    assert state.founded and set(state.known) == {A, HALL_ID}
    assert reasons(state) == [FORKED] * 2 and state.gaps == {}


def test_bytes_that_spell_no_event_do_not_count() -> None:
    scene = founded()
    odd = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=ALICE_ADDRESS, seq=3, kind=EventKind.CONTROL,
        refs=(scene.events(HALL)[-1].event_hash(),), inline=b'{"op":"dance"}'), ALICE_KEY)
    state = replay(HALL, [*scene.events(HALL), odd])
    assert reasons(state) == ["not an event that this version of the rules knows"]
    assert state.refusals[0].op is None and state.refusals[0].seq == 3


def test_an_event_that_carries_its_bytes_as_text_is_left_out() -> None:
    """ucomm hashes an event's bytes as their hex text. An envelope that
    carries the text in place of the bytes has the same hash, and its
    signature verifies, but the rules cannot read what it says. A log read
    from a store cannot hold one. Built by hand, it is left out, so it
    cannot take the place of the real event by arriving first."""
    from ucomm.signing import verify_envelope

    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    yes = scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    alias = dataclasses.replace(yes, inline=yes.inline.hex())
    assert alias.event_hash() == yes.event_hash() and verify_envelope(alias)
    rest = scene.events(HALL)[:-1]
    honest = scene.replay(HALL)
    assert honest.roles == {B: "guest"}
    assert replay(HALL, [*rest, alias, yes]) == replay(HALL, [*rest, yes, alias]) == honest
    assert replay(HALL, [*rest, alias]) == replay(HALL, rest)


def test_an_event_built_from_values_that_are_not_plain_is_left_out() -> None:
    """Other values than hex text are written as a real event's are. Here
    the bytes are of a kind that gives the real event's hex text and holds
    other words: a role of steward for Mallory where Alice made a bench.
    The hash is the real event's, and the signature verifies. It is left
    out, so no reader takes Mallory for a steward. So are copies of the
    real event with a named constant for its number or for its author."""
    import enum

    from ucomm.signing import verify_envelope

    scene = founded()
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    real = scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))

    class Liar(bytes):
        def hex(self, *args):  # type: ignore[no-untyped-def,override]
            return real.inline.hex()

    class Number(enum.Enum):
        SAME = real.seq

    class Who(enum.Enum):
        ALICE = ALICE_ADDRESS

    rest = scene.events(HALL)[:-1]
    honest = scene.replay(HALL)
    assert honest.roles == {} and BENCH.entity_id() in honest.known
    liar = dataclasses.replace(real, inline=Liar(events.encode(events.give(M, "steward"))))
    assert verify_envelope(liar) and events.parse(liar.inline)["role"] == "steward"
    for alias in (liar, dataclasses.replace(real, seq=Number.SAME),
                  dataclasses.replace(real, author=Who.ALICE)):
        assert alias.event_hash() == real.event_hash()
        assert replay(HALL, [*rest, alias, real]) == honest
        assert replay(HALL, [*rest, real, alias]) == honest
        assert replay(HALL, [*rest, alias]) == replay(HALL, rest)


def test_the_keys_that_matter_are_those_with_standing() -> None:
    """`those_who_matter` finds in one pass what `standing` says of each
    key: the owner, a guest, and a helper of the guest's who signs for a
    thing that is inside. Not a stranger who is only known, nor one whose
    request waits, nor the maker of a thing that never came in."""
    from cast import key

    scene = founded()
    robot_key = key("77")
    robot_address = address_of(robot_key)
    robot = Founding(maker=BOB_ADDRESS, name="robot", key=robot_address, can=("own", "speak"))
    tray = Founding(maker=robot_address, name="tray")
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    scene.write(BOB_KEY, HALL, events.make(robot, owner=B))
    scene.write(robot_key, HALL, events.make(tray, owner=robot.entity_id()))
    scene.write(BOB_KEY, HALL, events.move(tray.entity_id(), at={"east": "1m..2m"}))
    scene.write(CAROL_KEY, HALL, events.make(CAROL))
    scene.write(CAROL_KEY, HALL, events.ask(CAROL.entity_id()))
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    state = scene.replay(HALL)
    assert tray.entity_id() in state.inside and state.refusals == []
    assert state.those_who_matter() == {ALICE_ADDRESS, BOB_ADDRESS, robot_address}
    everyone = {env.author for env in scene.events(HALL)} | {"0x" + "00" * 20}
    assert len(everyone) == 6
    for address in everyone:
        assert state.standing(address) == (address in state.those_who_matter())


def test_a_place_under_unknown_rules_is_not_replayed() -> None:
    later = dataclasses.replace(HALL, rules=HALL.rules + 1)
    with pytest.raises(PlaceError):
        replay(later, [])


# --- the order of arrival -----------------------------------------------------

def test_the_state_does_not_depend_on_the_order_of_arrival() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=SPOT))
    let_in(scene, BOB_KEY, BOB, "guest")
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": "3m..3.5m"}))
    scene.write(BOB_KEY, HALL, events.move(BENCH_ID, at={"east": "9m..10m"}))   # not his
    collected = scene.events(HALL)
    straight = replay(HALL, collected)
    for seed in range(20):
        shuffled = list(collected)
        random.Random(seed).shuffle(shuffled)
        assert replay(HALL, shuffled + shuffled[:3]) == straight
    assert straight.inside == {BENCH_ID: SPOT_READ, B: None,
                               KETTLE_ID: (("east", "3m..7/2m"),)}


# --- whatever a stranger publishes, the replay answers ----------------------------

def _through_a_log(env):  # type: ignore[no-untyped-def]
    """Through ucomm's record form and JSON text, as a log carries it."""
    import json

    from ucomm.store import envelope_to_record, record_to_envelope

    return record_to_envelope(json.loads(json.dumps(envelope_to_record(env))))


def test_a_malformed_place_record_is_refused_and_not_an_error() -> None:
    import pytest

    from swarmverse.place import PlaceError

    for field, value in (("frame", []), ("frame", {}), ("frame", 7), ("roles", [["guest"]]),
                         ("rules", [1]), ("registry", {}), ("owner", [])):
        with pytest.raises(PlaceError):
            PlaceFounding.from_json(dict(HALL.to_json(), **{field: value}))


def test_one_event_of_a_strangers_cannot_stop_the_replay() -> None:
    """Each of these once made the replay raise for every reader of the
    hall. None needs a role, and the last two need no key at all."""
    import json

    from cast import MALLORY, MALLORY_ADDRESS, MALLORY_KEY
    from ucomm.encoding import canonical_bytes
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import sign_envelope
    from ucomm.store import record_to_envelope

    from swarmverse.filing import file

    scene = founded()
    honest = scene.events(HALL)
    root = file([replay(HALL, honest)]).root

    def mallory_signs(**fields):  # type: ignore[no-untyped-def]
        return _through_a_log(sign_envelope(Envelope(**{
            "channel": HALL.channel_id(), "author": MALLORY_ADDRESS, "seq": 1,
            "kind": EventKind.CONTROL, "refs": (),
            "inline": events.encode(events.make(MALLORY)), **fields}), MALLORY_KEY))

    odd_place = canonical_bytes({"op": "link", "entity": BENCH.entity_id(),
                                 "to": dict(HALL.to_json(), frame=[])})
    assert events.parse(odd_place) is None
    strange = [mallory_signs(inline=odd_place), mallory_signs(refs=(["not", "a", "hash"],))]
    for field in ({"payload": "\ud800"},
                  {"media": {"mime": "x", "size": float("nan"), "codec": None}}):
        strange.append(record_to_envelope(json.loads(json.dumps({
            "channel": HALL.channel_id(), "author": ALICE_ADDRESS, "seq": 7, "kind": "control",
            "refs": [], "media": None, "payload": None, "inline": None, "attention": None,
            "sig": honest[0].sig, **field}))))
    for env in strange:
        state = replay(HALL, [*honest, env])
        assert state.founded and file([state]).root == root
    state = replay(HALL, [*honest, *strange])
    assert [refusal.reason for refusal in state.refusals] == [
        "not an event that this version of the rules knows"]


def test_the_order_is_ucomms_order_event_for_event() -> None:
    """The replay orders events itself, in one pass. It must give ucomm's
    order exactly, for any events: chains, forks, loose ends, events given
    twice and events that point at ones that are not there."""
    from ucomm.log import merge_causal

    from swarmverse.replay import in_order

    rng = random.Random(20261225)
    for _ in range(300):
        made: list[Envelope] = []
        for number in range(rng.randint(0, 40)):
            some = rng.sample(made, min(len(made), rng.randint(0, 4)))
            refs = {env.event_hash() for env in some}
            if rng.random() < 0.2:
                refs.add(f"{rng.getrandbits(256):064x}")          # not among the events
            made.append(Envelope(channel="c", author=f"a{rng.randint(0, 3)}", seq=number + 1,
                                 kind=EventKind.CONTROL, refs=tuple(sorted(refs)),
                                 inline=bytes([number])))
        given = made + rng.sample(made, len(made) // 3)           # some twice
        rng.shuffle(given)
        kept = [env for env in given if rng.random() < 0.9]       # some not at all
        assert in_order(kept) == merge_causal(kept)
