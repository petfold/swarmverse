"""Rule 5: the owner's removal wins. A removal names the last of the removed
one's events that it accepts, and nothing signed after that counts in the
place, whatever its author claims to have seen (docs/DESIGN.md, section 7).

Matrix had to add such a guard against banned users who kept posting by
pointing at older history. The first test below is that attack."""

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
    HALL,
    KETTLE,
    MALLORY,
    MALLORY_ADDRESS,
    MALLORY_KEY,
    founded,
)
from ucomm.log import merge_causal

from swarmverse import events
from swarmverse.entity import Founding
from swarmverse.filing import file
from swarmverse.replay import NO_REQUEST, last_of, replay

A, B, C = ALICE.entity_id(), BOB.entity_id(), CAROL.entity_id()
BENCH_ID, KETTLE_ID = BENCH.entity_id(), KETTLE.entity_id()
SPOT = {"east": "1m..2m"}
RULE_5 = "signed after the owner's removal"
OUT = "the author has been removed from the place"


def reasons(state) -> list[str]:  # type: ignore[no-untyped-def]
    return [refusal.reason for refusal in state.refusals]


def with_bob(role: str = "guest"):  # type: ignore[no-untyped-def]
    """Alice's hall, with Bob let in and his kettle on a shelf. Carol has
    made herself known and holds no role."""
    scene = founded()
    scene.write(CAROL_KEY, HALL, events.make(CAROL))
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role=role))
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT))
    return scene


def remove_bob(scene):  # type: ignore[no-untyped-def]
    """Alice removes Bob, accepting what she has read of him."""
    return scene.write(ALICE_KEY, HALL,
                       events.remove(B, last=last_of(scene.events(HALL), BOB_ADDRESS)))


def own(scene, key):  # type: ignore[no-untyped-def]
    """What `key` itself has written: all that a liar admits to having read."""
    return scene.author(key).events(HALL)


def attack(last: int | None):  # type: ignore[no-untyped-def]
    """Bob is a steward and is removed. He keeps signing, and each event
    points only at his own log, as if he had never read the removal. He
    moves his kettle about and gives Carol a role. With `last` None, Alice
    names the last event of his that she has read."""
    scene = with_bob("steward")
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=SPOT))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at={"east": "2m..3m"}))
    read = last_of(scene.events(HALL), BOB_ADDRESS)
    removal = scene.write(ALICE_KEY, HALL,
                          events.remove(B, last=read if last is None else last))
    honest = scene.replay(HALL)
    backdated = [scene.write(BOB_KEY, HALL, events.give(C, "guest"), seen=own(scene, BOB_KEY))]
    backdated += [
        scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": f"{n}m..{n + 1}m"}),
                    seen=own(scene, BOB_KEY))
        for n in range(3, 8)
    ]
    order = [env.event_hash() for env in merge_causal(scene.events(HALL))]
    before = [env for env in backdated
              if order.index(env.event_hash()) < order.index(removal.event_hash())]
    assert backdated[0] in before, "the merge must put his first event before the removal"
    return scene, honest, backdated


def test_the_removed_cannot_go_on_by_pointing_at_older_history() -> None:
    """The merge alone would put some of Bob's late events before the
    removal, where his old role would still hold. None of them counts."""
    scene, honest, backdated = attack(last=None)
    assert honest.inside == {BENCH_ID: (("east", "2m..3m"),)} and honest.roles == {}
    state = scene.replay(HALL)
    assert state.inside == honest.inside and state.roles == {}
    assert reasons(state) == [RULE_5] * len(backdated)
    assert file([state]).root == file([honest]).root


def test_with_a_far_number_the_order_alone_keeps_him_out() -> None:
    """The same attack against a removal that accepts everything up to a far
    number. No number shuts Bob's late events out, and the order does it
    alone: Alice's removal had read none of them, so each comes after it
    and finds Bob removed (section 7.5).

    The number still matters when she lets him back. What he signed while
    he was out then counts, because she accepted it by number: Carol holds
    the role that Bob gave her after he was removed. This is why a removal
    names the last event that its signer has read."""
    scene, honest, backdated = attack(last=1000)
    state = scene.replay(HALL)
    assert honest.roles == {} and state.roles == {}
    assert reasons(state) == [OUT] * len(backdated)
    assert file([state]).root == file([honest]).root
    scene.write(ALICE_KEY, HALL, events.give(B, "steward"))
    assert scene.replay(HALL).roles == {B: "steward", C: "guest"}


def test_what_the_owner_had_not_read_does_not_count() -> None:
    """Bob moved his kettle twice more before the removal reached him, and
    Alice had read neither. Her removal names what she had read."""
    scene = with_bob()
    read_by_alice = scene.events(HALL)
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": "4m..5m"}))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": "6m..7m"}))
    scene.write(ALICE_KEY, HALL, events.remove(B, last=last_of(read_by_alice, BOB_ADDRESS)),
                seen=read_by_alice)
    state = scene.replay(HALL)
    assert state.bars == {BOB_ADDRESS: [(4, None)]}
    assert state.inside == {} and reasons(state) == [RULE_5] * 2


def test_what_was_signed_before_the_last_accepted_event_still_counts() -> None:
    scene = with_bob()
    removal = remove_bob(scene)
    state = scene.replay(HALL)
    counted = set(state.counted)
    assert all(env.event_hash() in counted for env in own(scene, BOB_KEY))
    assert removal.event_hash() in counted
    assert KETTLE_ID in state.known and state.keeping(B) == [KETTLE_ID]


def test_the_removed_cannot_ask_to_come_back() -> None:
    scene = with_bob()
    remove_bob(scene)
    scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(BOB_KEY, HALL, events.leave(B))
    state = scene.replay(HALL)
    assert state.asks == {} and reasons(state) == [RULE_5] * 2
    assert state.out == {BOB_ADDRESS}


def test_only_the_owners_word_brings_the_removed_back() -> None:
    """Alice gives Bob a role again. His events count from the first that
    points at her word. What he signed in between stays dead."""
    scene = with_bob()
    remove_bob(scene)
    dead = scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": "8m..9m"}),
                       seen=own(scene, BOB_KEY))
    word = scene.write(ALICE_KEY, HALL, events.give(B, "guest"))
    still_dead = scene.write(BOB_KEY, HALL, events.move(B), seen=own(scene, BOB_KEY))
    alive = scene.write(BOB_KEY, HALL, events.move(B, at=SPOT))     # he has read her word
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": "3m..4m"}))
    state = scene.replay(HALL)
    assert word.event_hash() in alive.refs
    assert state.bars == {BOB_ADDRESS: [(4, alive.seq)]} and state.out == set()
    assert [r.event for r in state.refusals] == [dead.event_hash(), still_dead.event_hash()]
    assert reasons(state) == [RULE_5] * 2
    assert state.inside == {B: (("east", "1m..2m"),), KETTLE_ID: (("east", "3m..4m"),)}
    assert state.roles == {B: "guest"}


def test_a_steward_cannot_let_a_removed_one_back_in() -> None:
    scene = with_bob()
    asked = scene.write(CAROL_KEY, HALL, events.ask(C))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="steward"))
    remove_bob(scene)
    scene.write(CAROL_KEY, HALL, events.give(B, "guest"))
    scene.write(BOB_KEY, HALL, events.move(B))
    state = scene.replay(HALL)
    assert state.roles == {C: "steward"} and B not in state.inside
    assert sorted(reasons(state)) == ["only the owner lets a removed one back in", RULE_5]


def test_a_removal_shuts_out_the_key_under_every_name() -> None:
    """The world sees keys (section 5.4). Bob's second entity goes with him."""
    bobby = Founding(maker=BOB_ADDRESS, name="bobby", key=BOB_ADDRESS, can=("move", "speak"))
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.make(bobby))
    asked = scene.write(BOB_KEY, HALL, events.ask(bobby.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    remove_bob(scene)
    scene.write(BOB_KEY, HALL, events.move(bobby.entity_id()))
    state = scene.replay(HALL)
    assert state.inside == {} and state.roles == {}
    assert reasons(state) == [RULE_5]


def test_a_key_of_its_own_is_not_shut_out_with_its_owner() -> None:
    rex = Founding(maker=BOB_ADDRESS, name="rex", key=CAROL_ADDRESS, can=("move",))
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.make(rex, owner=B))
    asked = scene.write(CAROL_KEY, HALL, events.ask(rex.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    remove_bob(scene)
    scene.write(CAROL_KEY, HALL, events.move(rex.entity_id(), at=SPOT))
    state = scene.replay(HALL)
    assert state.refusals == [] and state.inside == {rex.entity_id(): (("east", "1m..2m"),)}
    assert state.bars == {BOB_ADDRESS: [(5, None)]}


def test_of_two_removals_the_lower_number_holds() -> None:
    scene = with_bob()
    scene.write(ALICE_KEY, HALL, events.remove(B, last=4))
    scene.write(ALICE_KEY, HALL, events.remove(B, last=9))
    scene.write(ALICE_KEY, HALL, events.remove(B, last=2))
    state = scene.replay(HALL)
    assert state.bars == {BOB_ADDRESS: [(2, None)]}
    assert KETTLE_ID not in state.known          # his third event made the kettle known
    assert reasons(state) == [RULE_5] * 2


def test_a_removal_can_come_before_the_removed_shows_up() -> None:
    """Alice shuts Bob out before he has done anything in the hall. His
    founding record must be among the place's events, and it is: in the
    event that no longer counts."""
    scene = founded()
    first = scene.write(BOB_KEY, HALL, events.make(BOB), seen=[])
    scene.write(ALICE_KEY, HALL, events.remove(B, last=0), seen=[])
    scene.write(BOB_KEY, HALL, events.ask(B))
    state = scene.replay(HALL)
    assert B not in state.known and state.asks == {}
    assert reasons(state) == [RULE_5] * 2
    assert state.refusals[0].event == first.event_hash()
    assert len(state.counted) == 3               # her two founding events and the removal


def test_an_accepted_event_that_the_removal_had_not_read_finds_its_author_out() -> None:
    """Alice names Bob's fifth event as the last she accepts, and her removal
    has read only his first two. The other three are accepted by number.
    Each comes after the removal all the same, wherever the merge alone
    would put it, and finds Bob with no standing."""
    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    early = scene.events(HALL)
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    unread = [scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B)),
              scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT)),
              scene.write(BOB_KEY, HALL, events.move(B, at=SPOT))]
    removal = scene.write(ALICE_KEY, HALL, events.remove(B, last=5), seen=early)
    state = scene.replay(HALL)
    assert state.bars == {BOB_ADDRESS: [(5, None)]}
    assert state.inside == {} and state.roles == {}
    assert [refusal.event for refusal in state.refusals] == [
        env.event_hash() for env in unread]
    assert reasons(state) == [OUT] * 3
    assert state.order.index(removal.event_hash()) < state.order.index(unread[0].event_hash())


def test_the_owner_can_take_the_removed_back_by_accepting_a_request() -> None:
    """Bob is Carol's helper here, so Carol can ask for him."""
    helper = Founding(maker=CAROL_ADDRESS, name="helper", key=BOB_ADDRESS, can=("move",))
    scene = founded()
    scene.write(CAROL_KEY, HALL, events.make(CAROL))
    scene.write(CAROL_KEY, HALL, events.make(helper, owner=C))
    first = scene.write(CAROL_KEY, HALL, events.ask(helper.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(first.event_hash(), role="guest"))
    scene.write(BOB_KEY, HALL, events.move(helper.entity_id(), at=SPOT))
    scene.write(ALICE_KEY, HALL, events.remove(helper.entity_id(), last=1))
    again = scene.write(CAROL_KEY, HALL, events.ask(helper.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(again.event_hash(), role="guest"))
    back = scene.write(BOB_KEY, HALL, events.move(helper.entity_id(), at={"east": "4m..5m"}))
    state = scene.replay(HALL)
    assert state.refusals == [] and state.out == set()
    assert state.bars == {BOB_ADDRESS: [(1, back.seq)]}
    assert state.inside == {helper.entity_id(): (("east", "4m..5m"),)}


def test_the_bars_do_not_depend_on_the_order_of_arrival() -> None:
    scene = with_bob()
    remove_bob(scene)
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": "8m..9m"}),
                seen=own(scene, BOB_KEY))
    scene.write(ALICE_KEY, HALL, events.give(B, "visitor"))
    scene.write(BOB_KEY, HALL, events.ask(B, at=SPOT))
    collected = scene.events(HALL)
    straight = replay(HALL, collected)
    for seed in range(20):
        shuffled = list(collected)
        random.Random(seed).shuffle(shuffled)
        assert replay(HALL, shuffled) == straight
    assert straight.bars == {BOB_ADDRESS: [(4, 6)]}
    assert len(straight.asks) == 1 and straight.roles == {B: "visitor"}


def test_only_the_owner_of_the_place_shuts_anyone_out() -> None:
    """A removal signed by anybody else bars nothing."""
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.remove(A, last=0))
    scene.write(CAROL_KEY, HALL, events.remove(B, last=0))
    state = scene.replay(HALL)
    assert state.bars == {} and state.out == set()
    assert state.founded and B in state.inside
    assert ALICE_ADDRESS not in state.bars


def test_a_removal_names_the_end_of_the_unbroken_log_not_the_highest_number() -> None:
    """Bob, a steward who expects to be removed, publishes an event numbered
    1000 and leaves 3 to 999 unsigned. Alice's removal names 2, the last
    event that stands in his unbroken log. When Bob fills the hole after the
    removal, pointing only at old history, his events do not count."""
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import sign_envelope

    def bob_signs(seq: int, op, refs):  # type: ignore[no-untyped-def]
        return sign_envelope(Envelope(
            channel=HALL.channel_id(), author=BOB_ADDRESS, seq=seq, kind=EventKind.CONTROL,
            refs=tuple(sorted(refs)), inline=events.encode(op)), BOB_KEY)

    scene = founded()
    scene.write(CAROL_KEY, HALL, events.make(CAROL))
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    yes = scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="steward"))
    far = bob_signs(1000, events.leave(B), [asked.event_hash()])
    read_by_alice = [*scene.events(HALL), far]
    assert last_of(read_by_alice, BOB_ADDRESS) == 2
    scene.write(ALICE_KEY, HALL,
                events.remove(B, last=last_of(read_by_alice, BOB_ADDRESS)), seen=read_by_alice)
    late = bob_signs(3, events.give(C, "guest"), [asked.event_hash(), yes.event_hash()])
    state = replay(HALL, [*scene.events(HALL), far, late])
    assert state.bars == {BOB_ADDRESS: [(2, None)]}
    assert state.roles == {} and late.event_hash() not in state.counted
    assert [r.reason for r in state.refusals if r.event == late.event_hash()] == [RULE_5]


def test_last_of_skips_events_that_are_not_signed_by_their_author() -> None:
    scene = with_bob()
    read = scene.events(HALL)
    newest = max(env.seq for env in read if env.author == BOB_ADDRESS)
    assert last_of(read, BOB_ADDRESS) == newest
    forged = [env for env in read if env.author == ALICE_ADDRESS][-1]
    from dataclasses import replace

    fake = replace(forged, author=BOB_ADDRESS, seq=newest + 1)
    assert last_of([*read, fake], BOB_ADDRESS) == newest
    assert last_of(read, "0x" + "00" * 20) == 0


def test_last_of_stops_before_an_event_whose_past_was_not_read() -> None:
    """Bob's first event points at Carol's, who is a stranger. A home that
    has lost Carol's log holds none of Bob's events with all that they
    point at. Alice's yes to Bob has his request in its past, so she had
    read that much: her removal names the request, and not Bob's two
    events since, which she cannot show to have read. With Carol's log at
    hand it names his newest."""
    scene = with_bob()
    read = scene.events(HALL)
    bobs = sorted((env for env in read if env.author == BOB_ADDRESS), key=lambda env: env.seq)
    carols = [env.event_hash() for env in read if env.author == CAROL_ADDRESS]
    assert set(carols) & set(bobs[0].refs) and len(bobs) == 4
    without = [env for env in read if env.author != CAROL_ADDRESS]
    assert last_of(without, BOB_ADDRESS) == 0
    assert last_of(without, BOB_ADDRESS, ALICE_ADDRESS) == 2
    assert last_of(read, BOB_ADDRESS) == last_of(read, BOB_ADDRESS, ALICE_ADDRESS) == 4


def test_a_removal_comes_after_the_last_event_that_it_names() -> None:
    """Mallory is a stranger who has asked to come in. She signs a yes for
    Carol, which she may not give. Alice, who has read it, removes Mallory
    and names that event as the last she accepts. Her removal points at
    it, though a stranger signed it and it does not count. So the yes
    stays refused when Alice later makes Mallory a steward. Without the
    pointer it would have come after that word, and let Carol in."""
    M = MALLORY.entity_id()
    scene = founded()
    scene.write(CAROL_KEY, HALL, events.make(CAROL))
    carol_asks = scene.write(CAROL_KEY, HALL, events.ask(C))
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    scene.write(MALLORY_KEY, HALL, events.ask(M))
    yes = scene.write(MALLORY_KEY, HALL, events.accept(carol_asks.event_hash(), role="guest"))
    before = scene.replay(HALL)
    assert not before.standing(MALLORY_ADDRESS) and yes.event_hash() not in before.counted
    last = last_of(scene.events(HALL), MALLORY_ADDRESS, ALICE_ADDRESS)
    removal = scene.write(ALICE_KEY, HALL, events.remove(M, last=last))
    assert last == yes.seq == 3 and yes.event_hash() in removal.refs
    scene.write(ALICE_KEY, HALL, events.give(M, "steward"))
    state = scene.replay(HALL)
    assert state.settled and C not in state.inside and C not in state.roles
    assert yes.event_hash() not in state.counted
    assert state.bars == {MALLORY_ADDRESS: [(3, None)]}


def test_the_owner_can_take_back_a_removal_that_came_before_the_removed_showed_up() -> None:
    """Alice shuts Bob out before his first event counts, so the hall does
    not know him. Then she changes her mind. Her word lets him back, though
    there is nobody yet to hold the role: Bob makes himself known, asks,
    and gets it."""
    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB), seen=[])
    scene.write(ALICE_KEY, HALL, events.remove(B, last=0))
    assert scene.replay(HALL).out == {BOB_ADDRESS}
    scene.write(ALICE_KEY, HALL, events.give(B, "guest"))
    state = scene.replay(HALL)
    assert state.out == set() and state.roles == {} and B not in state.known
    assert state.bars == {BOB_ADDRESS: [(0, None)]}       # none of his events has her word yet
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    state = scene.replay(HALL)
    assert state.roles == {B: "guest"} and B in state.inside
    assert state.bars == {BOB_ADDRESS: [(0, 2)]} and state.out == set()
    assert reasons(state) == [RULE_5]                     # only his first, shut-out making


def test_a_removed_steward_cannot_undo_his_yes_by_signing_a_twin_of_it() -> None:
    """Bob, a steward, let Carol in. Alice removes Bob and accepts his
    events up to the newest. Bob then signs a second event with the number
    of his yes. Two events with one number would end his log there, and
    Carol with her lamp would be out. But Alice's removal points at the
    yes that she had read, so that one stands and the twin is left out."""
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import sign_envelope

    lamp = Founding(maker=CAROL_ADDRESS, name="lamp")
    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="steward"))
    scene.write(CAROL_KEY, HALL, events.make(CAROL))
    asked = scene.write(CAROL_KEY, HALL, events.ask(C))
    yes = scene.write(BOB_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    scene.write(CAROL_KEY, HALL, events.make(lamp, owner=C))
    scene.write(CAROL_KEY, HALL, events.move(lamp.entity_id(), at=SPOT))
    removal = remove_bob(scene)
    before = scene.replay(HALL)
    assert before.refusals == [] and C in before.inside
    bobs = [env for env in scene.events(HALL) if env.author == BOB_ADDRESS]
    twin = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=BOB_ADDRESS, seq=yes.seq, kind=EventKind.CONTROL,
        refs=tuple(sorted((bobs[yes.seq - 2].event_hash(), removal.event_hash()))),
        inline=events.encode(events.leave(B))), BOB_KEY)
    after = replay(HALL, [*scene.events(HALL), twin])
    assert [(refusal.event, refusal.reason) for refusal in after.refusals] == [
        (twin.event_hash(), RULE_5)]
    assert C in after.inside and lamp.entity_id() in after.inside
    assert after.roles == before.roles
    assert file([after]).root == file([before]).root


def test_a_yes_to_a_twin_that_the_removal_left_out_is_refused_like_any_other() -> None:
    """Bob is removed, and signs a second event under a number that the
    removal accepts: the twin is left out. Carol, a steward, then says yes
    to the twin as if it were a request. Her yes is refused, as a yes to
    anything that is no request, and the place stands as it stood. Until
    1 January 2027 that yes stopped the replay with an error, for every
    reader."""
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import sign_envelope

    scene = founded()
    for signer, who, role in ((BOB_KEY, BOB, "guest"), (CAROL_KEY, CAROL, "steward")):
        scene.write(signer, HALL, events.make(who))
        asked = scene.write(signer, HALL, events.ask(who.entity_id()))
        scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role=role))
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    remove_bob(scene)
    before = scene.replay(HALL)
    assert before.refusals == [] and before.settled
    bobs, carols = own(scene, BOB_KEY), own(scene, CAROL_KEY)
    twin = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=BOB_ADDRESS, seq=3, kind=EventKind.CONTROL,
        refs=(bobs[1].event_hash(),), inline=events.encode(events.ask(B))), BOB_KEY)
    yes = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=CAROL_ADDRESS, seq=carols[-1].seq + 1,
        kind=EventKind.CONTROL, refs=(carols[-1].event_hash(),),
        inline=events.encode(events.accept(twin.event_hash(), role="guest"))), CAROL_KEY)
    after = replay(HALL, [*scene.events(HALL), twin, yes])
    assert {(refusal.event, refusal.reason) for refusal in after.refusals} == {
        (twin.event_hash(), RULE_5), (yes.event_hash(), NO_REQUEST)}
    assert after.settled and after.roles == before.roles and after.inside == before.inside
    assert file([after]).root == file([before]).root
    # The owner's own tools still work on such a place.
    scene.author(ALICE_KEY).draft(HALL, events.remove(C, last=carols[-1].seq),
                                  [*scene.events(HALL), twin, yes])


def test_a_fork_that_the_owner_had_read_still_ends_the_log() -> None:
    """Bob signs two events with one number before Alice removes him, and
    Alice has read both. Her removal cannot say which stands, so the fork
    ends his log at that number, as for anybody."""
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import sign_envelope

    from swarmverse.replay import FORKED

    scene = with_bob("steward")
    bobs = [env for env in scene.events(HALL) if env.author == BOB_ADDRESS]
    twin = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=BOB_ADDRESS, seq=bobs[-1].seq, kind=EventKind.CONTROL,
        refs=(bobs[-2].event_hash(),), inline=events.encode(events.leave(B))), BOB_KEY)
    read = [*scene.events(HALL), twin]
    last = [env for env in read if env.author == ALICE_ADDRESS][-1]
    removal = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=ALICE_ADDRESS, seq=last.seq + 1,
        kind=EventKind.CONTROL,
        refs=tuple(sorted((last.event_hash(), bobs[-1].event_hash(), twin.event_hash()))),
        inline=events.encode(events.remove(B, last=bobs[-1].seq))), ALICE_KEY)
    state = replay(HALL, [*read, removal])
    assert sorted(refusal.reason for refusal in state.refusals) == [FORKED, FORKED]
    assert KETTLE_ID not in state.inside
