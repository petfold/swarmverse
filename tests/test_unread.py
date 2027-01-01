"""A log that cannot be read counts as unknown, never as empty (decision
D17): "the bench is 'not known', not 'gone'".

Each author pays for their own log, so a log can lapse or be out of reach.
A reader who could not read a log to the end says so, and the state and its
root say so too."""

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
    CAROL_KEY,
    HALL,
    KETTLE,
    LAMP,
    MALLORY,
    MALLORY_ADDRESS,
    MALLORY_KEY,
    founded,
)
from ucomm.envelope import Envelope, EventKind
from ucomm.signing import sign_envelope

from swarmverse import events
from swarmverse.filing import file
from swarmverse.replay import (
    FORKED,
    MAKING_UNREAD,
    MISSING,
    NO_REQUEST,
    PAST_UNREAD,
    last_of,
    replay,
)

A, B = ALICE.entity_id(), BOB.entity_id()
BENCH_ID, KETTLE_ID = BENCH.entity_id(), KETTLE.entity_id()
HALL_NODE = HALL.place.node()
SPOT = {"east": "1m..2m"}


def hall():  # type: ignore[no-untyped-def]
    """Alice's hall with her bench, and Bob as a guest with his kettle."""
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at=SPOT))
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": "3m..4m"}))
    return scene


def by(scene, address: str):  # type: ignore[no-untyped-def]
    return [env for env in scene.events(HALL) if env.author == address]


def test_an_unread_log_is_not_an_empty_one() -> None:
    """Three readers. The first read everything. The second could not read
    Bob's log and says so. The third could not read it and took it for
    empty. No two of them share a root. Even the third is told that
    something is missing, because Alice accepted a request it never read."""
    scene = hall()
    everything = replay(HALL, scene.events(HALL))
    honest = replay(HALL, by(scene, ALICE_ADDRESS), unread=[BOB_ADDRESS])
    careless = replay(HALL, by(scene, ALICE_ADDRESS))

    assert everything.settled and not honest.settled
    assert honest.unread == {BOB_ADDRESS} and honest.doubted() == {BOB_ADDRESS}
    assert careless.doubted() == set() and not careless.settled
    assert honest.inside == careless.inside == {BENCH_ID: (("east", "1m..2m"),)}
    roots = {file([state]).root for state in (everything, honest, careless)}
    assert len(roots) == 3

    filed = file([honest])
    assert filed.unread == {HALL.place_id: (BOB_ADDRESS,)}
    asked = by(scene, BOB_ADDRESS)[1].event_hash()
    marked = sorted(item.name for item in filed.dag.get([f"unread({HALL_NODE})"]))
    assert marked == [f"log.{BOB_ADDRESS}", f"request.{asked}"]
    assert file([everything]).unread == {} and file([careless]).unread == {}
    assert file([everything]).unmet == {}
    assert file([careless]).unmet == {HALL.place_id: (asked,)}


def test_what_an_unread_key_signs_for_is_not_known_and_not_gone() -> None:
    """The reader holds Bob's log as far as the kettle's arrival and knows
    that the log may say more. The kettle is shown where it was last read,
    and marked. Alice's bench is in no doubt."""
    scene = hall()
    state = replay(HALL, scene.events(HALL), unread=[BOB_ADDRESS])
    assert state.inside[KETTLE_ID] == (("east", "3m..4m"),)
    assert state.in_doubt(KETTLE_ID) and state.in_doubt(B)
    assert not state.in_doubt(BENCH_ID) and not state.in_doubt(A)
    filed = file([state])
    assert filed.names(f"in({HALL_NODE})") == ["bench", "bob", "kettle"]
    assert filed.names(f"doubt({HALL_NODE})") == ["bob", "kettle"]
    assert filed.names(f"in({HALL_NODE})", f"doubt({HALL_NODE})") == ["bob", "kettle"]


def test_when_the_owners_log_is_unread_the_whole_place_is_in_doubt() -> None:
    scene = hall()
    state = replay(HALL, scene.events(HALL), unread=[ALICE_ADDRESS])
    assert all(state.in_doubt(entity) for entity in state.known)
    assert file([state]).names(f"doubt({HALL_NODE})") == [
        "alice", "bench", "bob", "hall", "kettle"]


def test_a_place_whose_owner_cannot_be_read_at_all_is_unknown_and_not_empty() -> None:
    """Nothing of Alice's was read, so nobody founded the hall as far as this
    reader can tell. The state and the store still say whose log is missing,
    and the root is not that of a place nobody founded."""
    scene = hall()
    state = replay(HALL, by(scene, BOB_ADDRESS), unread=[ALICE_ADDRESS])
    assert not state.founded and not state.settled
    assert state.doubted() == {ALICE_ADDRESS} and state.in_doubt(HALL.place_id)
    filed = file([state])
    assert filed.unread == {HALL.place_id: (ALICE_ADDRESS,)}
    assert filed.names("entity") == ["hall"] and filed.names("place") == []
    assert filed.names(f"doubt({HALL_NODE})") == ["hall"]
    nobody = replay(HALL, by(scene, BOB_ADDRESS))    # read all there is: no founding
    assert nobody.settled and not nobody.founded
    assert file([nobody]).root == file([]).root != filed.root


def test_the_makers_gap_counts_even_before_the_place_is_founded() -> None:
    """The reader holds Alice's third event and not her first two, which
    found the hall. The gap is in the log of the one who made the place."""
    scene = hall()
    late = [env for env in by(scene, ALICE_ADDRESS) if env.seq >= 3]
    state = replay(HALL, late)
    assert not state.founded and state.gaps == {ALICE_ADDRESS: 1}
    assert state.doubted() == {ALICE_ADDRESS} and not state.settled
    assert file([state]).unread == {HALL.place_id: (ALICE_ADDRESS,)}


def test_an_accepted_request_that_was_not_read_leaves_the_state_unsettled() -> None:
    """Alice accepted Bob's request. A reader who holds Alice's log and
    nothing of Bob's sees an accept that names an event it has not read. It
    cannot say who came in, and it can say that somebody did."""
    scene = hall()
    asked = by(scene, BOB_ADDRESS)[1].event_hash()
    state = replay(HALL, by(scene, ALICE_ADDRESS))
    assert state.unmet == {asked} and not state.settled and state.doubted() == set()
    filed = file([state])
    assert filed.unmet == {HALL.place_id: (asked,)} and filed.unread == {}
    marked = [item.name for item in filed.dag.get([f"unread({HALL_NODE})"])]
    assert marked == [f"request.{asked}"]
    assert filed.root != file([replay(HALL, scene.events(HALL))]).root


def test_a_request_that_waits_behind_a_gap_is_not_read_either() -> None:
    """Mallory asks, and Alice accepts her as a visitor. A reader holds
    Mallory's request and not the event before it. Mallory holds no role as
    far as this reader can tell, and still the state is not settled."""
    scene = hall()
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    asked = scene.write(MALLORY_KEY, HALL, events.ask(MALLORY.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="visitor"))
    whole = replay(HALL, scene.events(HALL))
    assert whole.settled and whole.roles[MALLORY.entity_id()] == "visitor"
    without = [env for env in scene.events(HALL)
               if not (env.author == MALLORY_ADDRESS and env.seq == 1)]
    state = replay(HALL, without)
    assert MALLORY.entity_id() not in state.roles and state.gaps == {MALLORY_ADDRESS: 1}
    assert state.unmet == {asked.event_hash()} and not state.settled


def test_an_accept_of_a_request_already_met_leaves_no_doubt() -> None:
    """Alice accepts Bob's request a second time. The request was read and
    is no longer waiting: nothing is missing."""
    scene = hall()
    asked = by(scene, BOB_ADDRESS)[1].event_hash()
    scene.write(ALICE_KEY, HALL, events.accept(asked, role="guest"))
    state = replay(HALL, scene.events(HALL))
    assert [refusal.reason for refusal in state.refusals] == [NO_REQUEST]
    assert state.unmet == set() and state.settled


def test_a_strangers_accept_of_a_request_nobody_read_counts_for_nothing() -> None:
    """Mallory may not let anybody in, so her accept of an invented request
    puts nothing in doubt."""
    scene = hall()
    before = file([replay(HALL, scene.events(HALL))]).root
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    scene.write(MALLORY_KEY, HALL, events.accept("ab" * 32, role="guest"))
    state = replay(HALL, scene.events(HALL))
    assert state.unmet == set() and state.settled
    assert file([state]).root == before


def test_a_missing_event_makes_the_later_ones_wait() -> None:
    """Bob's fourth event was read and his third was not. The fourth waits.
    Bob matters here: he holds a role. So his things are in doubt."""
    scene = hall()
    without = [env for env in scene.events(HALL)
               if not (env.author == BOB_ADDRESS and env.seq == 3)]
    state = replay(HALL, without)
    assert state.gaps == {BOB_ADDRESS: 3}
    assert [refusal.reason for refusal in state.refusals] == [MISSING]
    assert state.doubted() == {BOB_ADDRESS} and not state.settled
    assert state.in_doubt(B) and not state.in_doubt(BENCH_ID)
    assert file([state]).unread == {HALL.place_id: (BOB_ADDRESS,)}
    whole = replay(HALL, scene.events(HALL))
    assert whole.settled and whole.refusals == [] and KETTLE_ID in whole.inside


def test_a_strangers_gap_puts_nothing_in_doubt() -> None:
    """Mallory publishes a first and a third event and no second. Mallory
    holds no role and nothing of Mallory's is inside, so the place stays
    settled and its root stays as it was."""
    scene = hall()
    before = replay(HALL, scene.events(HALL))
    first = scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    third = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=MALLORY_ADDRESS, seq=3, kind=EventKind.CONTROL,
        refs=(first.event_hash(),), inline=events.encode(events.ask(MALLORY.entity_id()))),
        MALLORY_KEY)
    state = replay(HALL, [*scene.events(HALL), third])
    assert state.gaps == {MALLORY_ADDRESS: 2}
    assert state.settled and state.doubted() == set()
    assert file([state]).root == file([before]).root


def test_a_fork_is_the_authors_doing_and_leaves_no_doubt() -> None:
    scene = hall()
    bobs = by(scene, BOB_ADDRESS)
    twin = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=BOB_ADDRESS, seq=4, kind=EventKind.CONTROL,
        refs=(bobs[2].event_hash(),), inline=events.encode(events.leave(B))), BOB_KEY)
    state = replay(HALL, [*scene.events(HALL), twin])
    assert state.gaps == {} and state.settled
    assert [refusal.reason for refusal in state.refusals] == [FORKED] * 2
    assert KETTLE_ID not in state.inside             # his fourth event counts no more


def test_readers_with_the_same_events_and_the_same_unread_logs_agree() -> None:
    scene = hall()
    collected = scene.events(HALL)
    root = file([replay(HALL, collected, unread=[BOB_ADDRESS])]).root
    for seed in range(8):
        shuffled = list(collected)
        random.Random(seed).shuffle(shuffled)
        assert file([replay(HALL, shuffled, unread=[BOB_ADDRESS, BOB_ADDRESS])]).root == root
    assert file([replay(HALL, collected, unread=[MALLORY_ADDRESS])]).root != root
    assert file([replay(HALL, collected)]).root != root


def test_reading_on_settles_the_state() -> None:
    """The second reader of the first test finds Bob's log after all."""
    scene = hall()
    stale = replay(HALL, by(scene, ALICE_ADDRESS), unread=[BOB_ADDRESS])
    fresh = replay(HALL, scene.events(HALL))
    assert not stale.settled and fresh.settled
    assert file([fresh]).root == file([replay(HALL, scene.events(HALL))]).root
    assert file([fresh]).names(f"doubt({HALL_NODE})") == []


# --- an event that counts and points at what was not read ---------------------------

def _stranger(scene, count: int = 3) -> list:  # type: ignore[no-untyped-def, type-arg]
    """Mallory, who holds no role, makes herself known and asks to come in,
    again and again. Returns her events."""
    M = MALLORY.entity_id()
    founding = scene.events(HALL)[:2]
    hers = [scene.write(MALLORY_KEY, HALL, events.make(MALLORY), seen=founding)]
    for _ in range(count):
        hers.append(scene.write(MALLORY_KEY, HALL, events.ask(M), seen=founding))
    return hers


def test_a_reader_who_lacks_what_an_event_points_at_is_not_settled() -> None:
    """Bob has read a stranger's log and his next event points at it. A
    reader who holds every event of Alice and Bob and not the stranger's
    cannot tell where Bob's event falls in the order. That reader says so,
    and its root differs from that of a reader who holds everything."""
    scene = hall()
    hers = _stranger(scene)
    move = scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": "5m..6m"}))
    assert hers[-1].event_hash() in move.refs
    everything = scene.events(HALL)
    full = replay(HALL, everything)
    partial = replay(HALL, [env for env in everything if env.author != MALLORY_ADDRESS])
    assert full.settled and full.missing == {}
    assert not partial.settled
    assert partial.missing == {hers[-1].event_hash(): {BOB_ADDRESS}}
    assert partial.in_doubt(KETTLE_ID) and not partial.in_doubt(BENCH_ID)
    filed = file([partial])
    assert filed.missing == {HALL.place_id: (hers[-1].event_hash(),)}
    assert f"event.{hers[-1].event_hash()}" in [
        item.name for item in filed.dag.get([f"unread({HALL_NODE})"])]
    assert filed.names(f"doubt({HALL_NODE})") == ["bob", "kettle"]
    assert filed.root != file([full]).root


def test_a_strangers_loose_end_unsettles_nobody() -> None:
    """Mallory's request points at an event that nobody has. She matters
    to nobody here, so the place stays settled, and an honest author does
    not point at her request."""
    scene = hall()
    M = MALLORY.entity_id()
    made = scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    loose = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=MALLORY_ADDRESS, seq=2, kind=EventKind.CONTROL,
        refs=tuple(sorted((made.event_hash(), "ab" * 32))),
        inline=events.encode(events.ask(M))), MALLORY_KEY)
    read = [*scene.events(HALL), loose]
    state = replay(HALL, read)
    assert list(state.asks) == [loose.event_hash()] and state.settled
    bench = scene.write(ALICE_KEY, HALL, events.move(BENCH_ID, at={"east": "3m..4m"}),
                        seen=read)
    assert loose.event_hash() not in bench.refs and made.event_hash() in bench.refs


def a_request_that_points_at_nothing(scene):  # type: ignore[no-untyped-def]
    """Mallory makes herself known in the hall and asks to be let in, with
    a request, signed by hand, that points at an event nobody has."""
    made = scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    return sign_envelope(Envelope(
        channel=HALL.channel_id(), author=MALLORY_ADDRESS, seq=2, kind=EventKind.CONTROL,
        refs=tuple(sorted((made.event_hash(), GHOST))),
        inline=events.encode(events.ask(MALLORY.entity_id()))), MALLORY_KEY)


def test_a_request_with_an_unread_past_is_not_answered() -> None:
    """Alice cannot say yes to Mallory's request while it points at an event
    that Alice has not read: a reader who holds that event might find the
    request after the yes. Here she signs the yes by hand and points it at
    the request. It does not count, and the reader is not settled, because
    somebody may have been let in."""
    scene = hall()
    M = MALLORY.entity_id()
    loose = a_request_that_points_at_nothing(scene)
    read = [*scene.events(HALL), loose]
    alices = by(scene, ALICE_ADDRESS)
    yes = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=ALICE_ADDRESS, seq=len(alices) + 1,
        kind=EventKind.CONTROL,
        refs=tuple(sorted((alices[-1].event_hash(), loose.event_hash()))),
        inline=events.encode(events.accept(loose.event_hash(), role="guest"))), ALICE_KEY)
    state = replay(HALL, [*read, yes])
    assert [refusal.reason for refusal in state.refusals] == [PAST_UNREAD]
    assert M not in state.inside and M not in state.roles
    assert state.unmet == {loose.event_hash()} and not state.settled


def test_an_honest_yes_points_at_no_request_with_an_unread_past() -> None:
    """An honest author points at no event whose past it has not read, not
    even at the request that it says yes to. The yes comes before the
    request and finds none. Alice's log stays one that can be read to the
    end: her next event is sure, Bob's next event has it in its past, and
    a removal of Mallory accepts nothing that points at the unread event."""
    scene = hall()
    M = MALLORY.entity_id()
    loose = a_request_that_points_at_nothing(scene)
    read = [*scene.events(HALL), loose]
    yes = scene.write(ALICE_KEY, HALL, events.accept(loose.event_hash(), role="guest"),
                      seen=read)
    assert loose.event_hash() not in yes.refs
    state = replay(HALL, [*read, yes])
    assert [refusal.reason for refusal in state.refusals] == [NO_REQUEST]
    assert M not in state.inside and loose.event_hash() in state.asks
    assert yes.event_hash() in state.whole and state.settled
    lamp = scene.write(ALICE_KEY, HALL, events.make(LAMP, owner=A), seen=[*read, yes])
    moved = scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT),
                        seen=[*read, yes, lamp])
    assert lamp.event_hash() in moved.refs
    state = replay(HALL, [*read, yes, lamp, moved])
    assert state.settled and not state.in_doubt(LAMP.entity_id())
    assert last_of([*read, yes, lamp, moved], MALLORY_ADDRESS, ALICE_ADDRESS) == 1


def test_nobody_builds_on_a_making_whose_past_was_not_read() -> None:
    """Mallory makes herself known with an event that points at one nobody
    has. A stranger's loose end unsettles nobody. Alice then gives her a
    role, as the command line would. Her word does not point at the loose
    making, and the rules refuse it, since where that making falls is not
    known for sure. The hall stays settled. A word that Alice signs by
    hand and that does point at the loose making is refused as well, and
    leaves the hall unsettled by her own doing."""
    scene = hall()
    newest = scene.events(HALL)[-1].event_hash()
    loose = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=MALLORY_ADDRESS, seq=1, kind=EventKind.CONTROL,
        refs=tuple(sorted((newest, "ab" * 32))),
        inline=events.encode(events.make(MALLORY))), MALLORY_KEY)
    read = [*scene.events(HALL), loose]
    assert replay(HALL, read).settled
    honest = scene.author(ALICE_KEY).draft(
        HALL, events.give(MALLORY.entity_id(), "guest"), read)
    assert loose.event_hash() not in honest.refs
    state = replay(HALL, [*read, honest])
    assert state.settled and MALLORY.entity_id() not in state.roles
    # Her word comes before what she had not read of Mallory's (section
    # 7.5), and so before the making: it finds nobody there.
    assert [refusal.reason for refusal in state.refusals
            if refusal.event == honest.event_hash()] == ["this entity is not known here"]
    last = [env for env in read if env.author == ALICE_ADDRESS][-1]
    give = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=ALICE_ADDRESS, seq=last.seq + 1,
        kind=EventKind.CONTROL, refs=tuple(sorted((last.event_hash(), loose.event_hash()))),
        inline=events.encode(events.give(MALLORY.entity_id(), "guest"))), ALICE_KEY)
    state = replay(HALL, [*read, give])
    assert MALLORY.entity_id() not in state.roles
    assert [refusal.reason for refusal in state.refusals
            if refusal.event == give.event_hash()] == [MAKING_UNREAD]
    assert state.missing == {"ab" * 32: {ALICE_ADDRESS}}
    assert not state.settled


GHOST = "ab" * 32


def a_move_that_points_at_nothing():  # type: ignore[no-untyped-def]
    """Alice's hall, with Bob as a guest and his kettle. Bob has signed, as
    his fourth event, a move of the kettle that points at an event which
    does not exist. Returns the scene and the move."""
    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(BOB.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    made = scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=BOB.entity_id()))
    move = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=BOB_ADDRESS, seq=4, kind=EventKind.CONTROL,
        refs=tuple(sorted((made.event_hash(), GHOST))),
        inline=events.encode(events.move(KETTLE_ID, at=SPOT))), BOB_KEY)
    scene.written.append(scene.author(BOB_KEY).keep(move))
    state = scene.replay(HALL)
    assert not state.settled and state.missing == {GHOST: {BOB_ADDRESS}}
    assert KETTLE_ID in state.inside and state.in_doubt(KETTLE_ID)
    return scene, move


def refused(state) -> list[tuple[int, str]]:  # type: ignore[no-untyped-def]
    return [(refusal.seq, refusal.reason) for refusal in state.refusals]


def test_an_event_that_points_at_nothing_is_cut_off_by_the_owners_removal() -> None:
    """Bob, a guest, signs a move that points at an event which does not
    exist. No reader can ever read it, so the hall would stay unsettled
    for good. Alice's removal takes the move back, and the hall is
    settled again. Unless she says otherwise, her removal names the event
    before the move: the newest of Bob's that she has read with all that
    it points at. That shuts the move out by number, and it stays shut
    out when she lets Bob back in."""
    scene, move = a_move_that_points_at_nothing()
    assert last_of(scene.events(HALL), BOB_ADDRESS) == 3
    removal = scene.write(ALICE_KEY, HALL, events.remove(B, last=3))
    assert move.event_hash() not in removal.refs
    for _ in range(2):                           # removed, and let back in
        cut = scene.replay(HALL)
        assert cut.settled and cut.missing == {} and KETTLE_ID not in cut.inside
        assert refused(cut) == [(4, "signed after the owner's removal")]
        scene.write(ALICE_KEY, HALL, events.give(B, "guest"))


def test_a_removal_that_accepts_an_unread_event_cuts_it_off_only_while_he_is_out() -> None:
    """Alice names by hand the number of the move itself. Her removal still
    leaves the move behind: she has not read it, since nobody points at an
    event whose past they have not read, so it comes after her removal and
    finds Bob out (section 7.5). But its number is accepted. When she lets
    Bob back in, it counts, and the hall is unsettled as before."""
    scene, move = a_move_that_points_at_nothing()
    removal = scene.write(ALICE_KEY, HALL, events.remove(B, last=4))
    assert move.event_hash() not in removal.refs
    cut = scene.replay(HALL)
    assert cut.settled and cut.missing == {} and KETTLE_ID not in cut.inside
    assert refused(cut) == [(4, "the author has been removed from the place")]
    scene.write(ALICE_KEY, HALL, events.give(B, "guest"))
    back = scene.replay(HALL)
    assert not back.settled and back.missing == {GHOST: {BOB_ADDRESS}}
    assert KETTLE_ID in back.inside and back.refusals == []


def test_a_long_chain_of_events_that_point_at_nothing_names_each_of_them() -> None:
    """Bob signs three hundred moves, each pointing at the one before and
    at another event that does not exist. The state names every one of
    those as missing behind Bob's events. The replay walks back from all
    of Bob's events at once: a walk from each would pass the chain once
    for every link, and eight thousand such events took half a minute."""
    scene, move = a_move_that_points_at_nothing()
    ghosts, previous = {GHOST}, move
    for n in range(300):
        ghost = f"{n:064x}"
        previous = sign_envelope(Envelope(
            channel=HALL.channel_id(), author=BOB_ADDRESS, seq=previous.seq + 1,
            kind=EventKind.CONTROL, refs=tuple(sorted((previous.event_hash(), ghost))),
            inline=events.encode(events.move(KETTLE_ID, at=SPOT))), BOB_KEY)
        scene.written.append(previous)
        ghosts.add(ghost)
    state = scene.replay(HALL)
    assert not state.settled and state.missing == {ghost: {BOB_ADDRESS} for ghost in ghosts}


def test_one_event_that_points_at_nothing_spoils_its_authors_log_for_good() -> None:
    """What the removal cannot mend. Alice removes Bob and lets him back
    in. The old move stays shut out. But Bob's next event must point at
    his event before it, which is that move, so it has the unreadable
    event in its past, and the hall is unsettled again. Alice can remove
    him once more. Under this key Bob can sign nothing that settles."""
    scene, _ = a_move_that_points_at_nothing()
    assert last_of(scene.events(HALL), BOB_ADDRESS, ALICE_ADDRESS) == 3
    scene.write(ALICE_KEY, HALL, events.remove(B, last=3))
    scene.write(ALICE_KEY, HALL, events.give(B, "guest"))
    assert scene.replay(HALL).settled
    again = scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT))
    state = scene.replay(HALL)
    assert again.event_hash() in state.counted and KETTLE_ID in state.inside
    assert not state.settled and state.missing == {GHOST: {BOB_ADDRESS}}
    assert last_of(scene.events(HALL), BOB_ADDRESS, ALICE_ADDRESS) == 3
    scene.write(ALICE_KEY, HALL, events.remove(B, last=3))
    state = scene.replay(HALL)
    assert state.settled and KETTLE_ID not in state.inside
    assert refused(state) == [(4, "signed after the owner's removal"),
                              (5, "signed after the owner's removal")]


def test_a_word_about_one_whose_making_was_not_read_leaves_the_reader_unsettled() -> None:
    """Bob makes himself known and Alice gives him a role. A reader who
    holds Alice's log and not Bob's cannot know Bob: it refuses her word,
    where a reader of both logs counts it. Her word points at Bob's
    making, so the first reader sees that it has not read everything."""
    scene = founded()
    made = scene.write(BOB_KEY, HALL, events.make(BOB))
    given = scene.write(ALICE_KEY, HALL, events.give(B, "guest"))
    assert made.event_hash() in given.refs
    full = scene.replay(HALL)
    assert full.settled and full.roles == {B: "guest"}
    partial = replay(HALL, [env for env in scene.events(HALL) if env.author != BOB_ADDRESS])
    assert partial.roles == {} and not partial.settled
    assert partial.missing == {made.event_hash(): {ALICE_ADDRESS}}
    marked = [item.name for item in file([partial]).dag.get([f"unread({HALL_NODE})"])]
    assert marked == [f"event.{made.event_hash()}"]


def test_a_word_about_an_entity_points_at_its_making_however_many_strangers_wrote() -> None:
    """Forty strangers make themselves known after Bob. An honest event
    points at the newest thirty-two of the strangers' events, and Bob's
    making is not among them. Alice's word about Bob points at it all the
    same."""
    from cast import key
    from ucomm.signing import address_of

    from swarmverse.entity import Founding

    scene = founded()
    made = scene.write(BOB_KEY, HALL, events.make(BOB))
    for number in range(40):
        stranger = key(f"{number + 100:02x}")
        address = address_of(stranger)
        scene.write(stranger, HALL, events.make(
            Founding(maker=address, name=f"s{number}", key=address, can=("speak",))), seen=[])
    given = scene.write(ALICE_KEY, HALL, events.give(B, "guest"))
    assert made.event_hash() in given.refs and len(given.refs) <= 35
    assert scene.replay(HALL).roles == {B: "guest"}


def test_a_role_is_refused_while_the_makings_own_past_is_unread() -> None:
    """Mallory's making points at an event that nobody has, and she asks
    to be let in. Alice's words for her are refused, a role given as well
    as a yes, so the command line never writes them. Her removal counts,
    points at nothing of Mallory's, and leaves the hall settled: a
    stranger cannot make the owner's word unsure."""
    scene = founded()
    loose = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=MALLORY_ADDRESS, seq=1, kind=EventKind.CONTROL,
        refs=("cd" * 32,), inline=events.encode(events.make(MALLORY))), MALLORY_KEY)
    asked = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=MALLORY_ADDRESS, seq=2, kind=EventKind.CONTROL,
        refs=(loose.event_hash(),),
        inline=events.encode(events.ask(MALLORY.entity_id()))), MALLORY_KEY)
    read = [*scene.events(HALL), loose, asked]
    alice = scene.author(ALICE_KEY)
    # Her words for Mallory point neither at the loose making nor at the
    # request after it, so they come before all that Mallory signed
    # (section 7.5) and find nobody there, and no request.
    for word, why in ((events.give(MALLORY.entity_id(), "guest"),
                       "this entity is not known here"),
                      (events.accept(asked.event_hash(), role="guest"), NO_REQUEST)):
        state = replay(HALL, [*read, alice.draft(HALL, word, read)])
        assert state.roles == {} and MALLORY.entity_id() not in state.inside
        assert [refusal.reason for refusal in state.refusals] == [why]
    removal = alice.draft(HALL, events.remove(MALLORY.entity_id(), last=0), read)
    assert loose.event_hash() not in removal.refs and asked.event_hash() not in removal.refs
    state = replay(HALL, [*read, removal])
    assert state.settled and state.out == {MALLORY_ADDRESS}
    assert [refusal.event for refusal in state.refusals] == [
        loose.event_hash(), asked.event_hash()]


# --- a log that lapses, and who came in after it ------------------------------------

def _carol_comes_in_last():  # type: ignore[no-untyped-def]
    """Alice's hall. Bob comes in as a guest. Mallory, a stranger, makes
    herself known and is never let in. Bob makes his kettle known, and that
    event points at Mallory's, as an honest event points at a stranger's
    newest. Then Carol comes in as a guest: her making points at Bob's
    newest event. Returns the scene and Mallory's and Carol's makings."""
    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    mallorys = scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    kettle = scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    carols = scene.write(CAROL_KEY, HALL, events.make(CAROL))
    asked = scene.write(CAROL_KEY, HALL, events.ask(CAROL.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    assert mallorys.event_hash() in kettle.refs and kettle.event_hash() in carols.refs
    return scene, mallorys, carols


def test_a_guests_lapsed_log_keeps_out_whoever_came_in_after_it() -> None:
    """What the first version leaves open (section 7.12). Bob's log lapses.
    A new reader holds every event of Alice's and Carol's. It cannot count
    Bob, and it cannot count Carol either, though Alice said yes to her:
    Carol's making points at an event of Bob's, so where her events fall
    is not known. The reader is told that it is not settled. No new word
    of Alice's or Carol's helps, because Carol's log is one chain and all
    of it hangs on the event that is out of reach. What helps is Bob's
    log: anyone who kept a copy may publish it again (D17)."""
    C = CAROL.entity_id()
    scene, _, _ = _carol_comes_in_last()
    full = scene.replay(HALL)
    assert full.settled and full.roles == {B: "guest", C: "guest"}

    def held():  # type: ignore[no-untyped-def]
        return [env for env in scene.events(HALL) if env.author != BOB_ADDRESS]

    state = replay(HALL, held())
    assert state.inside == {} and state.roles == {} and not state.settled
    assert [refusal.reason for refusal in state.refusals] == [NO_REQUEST, PAST_UNREAD]
    assert len(state.unmet) == 2 and list(state.missing.values()) == [{ALICE_ADDRESS}]
    scene.write(ALICE_KEY, HALL, events.give(C, "steward"))
    scene.write(CAROL_KEY, HALL, events.leave(C))
    again = scene.write(CAROL_KEY, HALL, events.ask(C))
    scene.write(ALICE_KEY, HALL, events.accept(again.event_hash(), role="guest"))
    state = replay(HALL, held())
    assert state.inside == {} and state.roles == {} and not state.settled
    assert [refusal.reason for refusal in state.refusals] == [
        NO_REQUEST, PAST_UNREAD, MAKING_UNREAD, PAST_UNREAD]
    back = scene.replay(HALL)
    assert back.settled and back.refusals == []
    assert back.roles == {B: "guest", C: "guest"} and C in back.inside


def test_a_strangers_lapsed_log_keeps_out_whoever_came_in_after_it() -> None:
    """The same with a stranger's log (section 7.12). Mallory signed one
    event and holds no role. A new reader who cannot read it still counts
    Bob, who came in before. It cannot count Carol, who came in after an
    event of Bob's that points at Mallory's. So one event of anybody's,
    left to lapse, keeps later comers out for every new reader, until
    somebody who kept it publishes it again."""
    C = CAROL.entity_id()
    scene, mallorys, _ = _carol_comes_in_last()
    state = replay(HALL, [env for env in scene.events(HALL) if env.author != MALLORY_ADDRESS])
    assert set(state.inside) == {B} and state.roles == {B: "guest"}
    assert [refusal.reason for refusal in state.refusals] == [PAST_UNREAD]
    assert not state.settled
    assert state.missing == {mallorys.event_hash(): {ALICE_ADDRESS, BOB_ADDRESS}}
    assert state.in_doubt(KETTLE_ID) and not state.in_doubt(BENCH_ID)
    full = scene.replay(HALL)
    assert full.settled and full.roles == {B: "guest", C: "guest"}
