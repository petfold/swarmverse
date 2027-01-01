"""The owner's log is the place's clock: an event that an event of the
owner's had not read comes after it (docs/DESIGN.md, section 7.5).

The merge puts an event after all it points at and no later than it must.
So whoever signed an event that pointed only at older history got it in
front of what the owner had said since. The first test below is that
attack: a guest takes back ground that the owner has given to somebody
else."""

from cast import (
    ALICE,
    ALICE_ADDRESS,
    ALICE_KEY,
    BOB,
    BOB_ADDRESS,
    BOB_KEY,
    CAROL,
    CAROL_ADDRESS,
    CAROL_KEY,
    MALLORY,
    MALLORY_KEY,
    founded,
)
from ucomm.envelope import Envelope, EventKind
from ucomm.signing import sign_envelope

from swarmverse import events
from swarmverse.entity import Founding
from swarmverse.filing import file
from swarmverse.place import EARTH, LOCAL, PlaceFounding
from swarmverse.replay import FORKED, TAKEN, replay

A, B, C = ALICE.entity_id(), BOB.entity_id(), CAROL.entity_id()
GLOBE = PlaceFounding(place=Founding(maker=ALICE_ADDRESS, name="globe"), owner=A, frame=EARTH)
BOBS = PlaceFounding(place=Founding(maker=BOB_ADDRESS, name="bobs-plot"), owner=B, frame=LOCAL)
CAROLS = PlaceFounding(place=Founding(maker=CAROL_ADDRESS, name="carols-plot"), owner=C,
                       frame=LOCAL)

HERE = {"geo": "47.49..47.50,19.03..19.05"}
NEXT_DOOR = {"geo": "47.49..47.50,19.05..19.07"}        # shares the eastern edge
ACROSS = {"geo": "47.495..47.51,19.04..19.06"}          # lies across both
ELSEWHERE = {"geo": "40..41,-75..-74"}


def reasons(state) -> list[str]:  # type: ignore[no-untyped-def]
    return [refusal.reason for refusal in state.refusals]


def with_bobs_plot():  # type: ignore[no-untyped-def]
    """Alice's globe. Bob is a guest in it, and his plot stands on the
    ground that Alice gave it."""
    scene = founded(GLOBE)
    scene.write(BOB_KEY, GLOBE, events.make(BOB))
    asked = scene.write(BOB_KEY, GLOBE, events.ask(B))
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash(), role="guest"))
    scene.write(BOB_KEY, GLOBE, events.make(BOBS.place, owner=B, place=BOBS))
    asked = scene.write(BOB_KEY, GLOBE, events.ask(BOBS.place_id, at=HERE))
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash()))
    return scene


def carol_asks(scene, at=NEXT_DOOR):  # type: ignore[no-untyped-def]
    """Carol makes herself and her plot known and asks for ground: that
    next door to Bob's, unless told otherwise. Returns her request."""
    scene.write(CAROL_KEY, GLOBE, events.make(CAROL))
    scene.write(CAROL_KEY, GLOBE, events.make(CAROLS.place, owner=C, place=CAROLS))
    return scene.write(CAROL_KEY, GLOBE, events.ask(CAROLS.place_id, at=at))


def with_two_plots():  # type: ignore[no-untyped-def]
    """Alice's globe with Bob's plot, and with Carol as a second guest,
    whose plot stands far away."""
    scene = with_bobs_plot()
    asked = carol_asks(scene, at=ELSEWHERE)
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash()))
    asked = scene.write(CAROL_KEY, GLOBE, events.ask(C))
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash(), role="guest"))
    return scene


def a_lamp(scene, n: int = 0):  # type: ignore[no-untyped-def]
    """Alice makes one more lamp known: an event that has to do with nobody
    else."""
    lamp = Founding(maker=ALICE_ADDRESS, name=f"lamp{n}")
    return scene.write(ALICE_KEY, GLOBE, events.make(lamp, owner=A))


def test_a_guest_cannot_take_ground_back_by_pointing_at_older_history() -> None:
    """Alice gives Carol the ground next door to Bob's plot, and the globe
    goes on. Bob has read all that. He then moves his plot across the
    line, in an event that points at nothing newer than his own plot's
    arrival, as if he had signed it before Carol came. It comes after
    Alice's yes all the same and finds the ground taken."""
    scene = with_bobs_plot()
    old = scene.events(GLOBE)                    # all that Bob admits to having read
    asked = carol_asks(scene)
    yes = scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash()))
    for n in range(3):
        a_lamp(scene, n)
    honest = scene.replay(GLOBE)
    assert honest.refusals == [] and honest.settled
    move = scene.write(BOB_KEY, GLOBE, events.move(BOBS.place_id, at=ACROSS), seen=old)
    assert set(move.refs) <= {env.event_hash() for env in old}
    state = scene.replay(GLOBE)
    assert reasons(state) == [TAKEN] and state.refusals[0].event == move.event_hash()
    assert state.inside[BOBS.place_id] == GLOBE.position(HERE)
    assert state.inside[CAROLS.place_id] == GLOBE.position(NEXT_DOOR)
    assert state.order.index(yes.event_hash()) < state.order.index(move.event_hash())
    assert state.settled and file([state]).root == file([honest]).root


def test_the_owners_yes_wins_a_race_whatever_the_hashes() -> None:
    """Alice gives Carol the ground next door while Bob, who has not read
    that, moves his plot across the line. Neither event points at the
    other. Hashes used to settle which came first. Now Alice's event
    does: Bob's move finds the ground taken."""
    for extra in range(6):
        scene = with_bobs_plot()
        for n in range(extra):                           # other hashes each time
            a_lamp(scene, n)
        asked = carol_asks(scene)
        before = scene.events(GLOBE)
        scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash()), seen=before)
        move = scene.write(BOB_KEY, GLOBE, events.move(BOBS.place_id, at=ACROSS), seen=before)
        state = scene.replay(GLOBE)
        assert [(refusal.event, refusal.reason) for refusal in state.refusals] == [
            (move.event_hash(), TAKEN)], extra
        assert state.inside[CAROLS.place_id] == GLOBE.position(NEXT_DOOR)


def test_whatever_the_owner_signs_fixes_what_she_had_read() -> None:
    """Carol, a guest too, moves her plot next door to Bob's. Alice reads
    that and makes a lamp known, which has to do with neither of them.
    Bob then moves his plot across the line and points only at older
    history. Carol's move is in the past of an event of Alice's and Bob's
    is not, so Carol's comes first and Bob's finds the ground taken."""
    scene = with_two_plots()
    old = scene.events(GLOBE)
    a_lamp(scene, 0)
    scene.write(CAROL_KEY, GLOBE, events.move(CAROLS.place_id, at=NEXT_DOOR))
    lamp = a_lamp(scene, 1)
    honest = scene.replay(GLOBE)
    move = scene.write(BOB_KEY, GLOBE, events.move(BOBS.place_id, at=ACROSS), seen=old)
    state = scene.replay(GLOBE)
    assert [(refusal.event, refusal.reason) for refusal in state.refusals] == [
        (move.event_hash(), TAKEN)]
    assert state.inside[CAROLS.place_id] == GLOBE.position(NEXT_DOOR)
    assert state.order.index(lamp.event_hash()) < state.order.index(move.event_hash())
    assert file([state]).root == file([honest]).root


def test_nothing_signed_later_changes_the_order_up_to_the_owners_newest_event() -> None:
    """The order up to an event of Alice's is the order of that event's
    past. Whatever Bob, Carol and a stranger sign afterwards, and whatever
    it points at, falls behind it."""
    scene = with_two_plots()
    old = scene.events(GLOBE)
    scene.write(CAROL_KEY, GLOBE, events.move(CAROLS.place_id, at=NEXT_DOOR))
    newest = a_lamp(scene)
    before = scene.replay(GLOBE)
    assert before.order[-1] == newest.event_hash()
    scene.write(BOB_KEY, GLOBE, events.move(BOBS.place_id, at=ACROSS), seen=old)
    scene.write(BOB_KEY, GLOBE, events.move(BOBS.place_id, at=ELSEWHERE), seen=old[:3])
    scene.write(MALLORY_KEY, GLOBE, events.make(MALLORY), seen=[])
    scene.write(CAROL_KEY, GLOBE, events.move(CAROLS.place_id, at=HERE))
    after = scene.replay(GLOBE)
    assert len(after.order) == len(before.order) + 4
    assert after.order[:len(before.order)] == before.order


def test_between_two_events_of_the_owners_the_merge_still_decides() -> None:
    """What the rule leaves open (section 7.12). Carol makes a lamp known
    and moves her plot next door to Bob's, and Alice signs nothing
    meanwhile. Bob moves his plot across the line and points only at
    older history. No event of Alice's has read either move, so the merge
    alone orders them: it puts Bob's first, and Carol is the one who finds
    the ground taken. Alice's next event leaves it so. She has read both
    moves, and nothing in them shows which was signed first. Her event
    points at both, at the refused one too, so Carol's move stays refused
    whatever follows."""
    scene = with_two_plots()
    old = scene.events(GLOBE)
    lamp = Founding(maker=CAROL_ADDRESS, name="lamp")
    scene.write(CAROL_KEY, GLOBE, events.make(lamp, owner=C))
    carols = scene.write(CAROL_KEY, GLOBE, events.move(CAROLS.place_id, at=NEXT_DOOR))
    assert scene.replay(GLOBE).inside[CAROLS.place_id] == GLOBE.position(NEXT_DOOR)
    bobs = scene.write(BOB_KEY, GLOBE, events.move(BOBS.place_id, at=ACROSS), seen=old)
    for n in range(2):                           # as it stands, and after Alice's next event
        state = scene.replay(GLOBE)
        assert [(refusal.event, refusal.reason) for refusal in state.refusals] == [
            (carols.event_hash(), TAKEN)]
        assert state.inside[BOBS.place_id] == GLOBE.position(ACROSS)
        assert state.inside[CAROLS.place_id] == GLOBE.position(ELSEWHERE)
        read = a_lamp(scene, n)
        if n == 0:
            assert {carols.event_hash(), bobs.event_hash()} <= set(read.refs)


def test_an_event_that_was_refused_stays_refused_once_the_owner_has_read_it() -> None:
    """Bob moves his plot across the line while Alice gives that ground to
    Carol. Alice's yes comes first, and Bob's move is refused. Later Carol
    moves away, and Alice makes a lamp known. Bob's old move is not tried
    again: Alice's events since have it in their past, where it was
    refused, and Carol can have her ground back. Until an honest event
    pointed at a refused one, the old move would have counted the moment
    the ground was free, with nobody signing anything."""
    scene = with_bobs_plot()
    asked = carol_asks(scene)
    before = scene.events(GLOBE)
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash()), seen=before)
    move = scene.write(BOB_KEY, GLOBE, events.move(BOBS.place_id, at=ACROSS), seen=before)
    lost = [(move.event_hash(), TAKEN)]
    assert [(r.event, r.reason) for r in scene.replay(GLOBE).refusals] == lost
    read = a_lamp(scene, 0)
    assert move.event_hash() in read.refs        # Alice has read it, and says so
    asked = scene.write(CAROL_KEY, GLOBE, events.ask(C))
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash(), role="guest"))
    scene.write(CAROL_KEY, GLOBE, events.move(CAROLS.place_id, at=ELSEWHERE))
    a_lamp(scene, 1)
    state = scene.replay(GLOBE)
    assert [(r.event, r.reason) for r in state.refusals] == lost
    assert state.inside[BOBS.place_id] == GLOBE.position(HERE)
    scene.write(CAROL_KEY, GLOBE, events.move(CAROLS.place_id, at=NEXT_DOOR))
    state = scene.replay(GLOBE)
    assert [(r.event, r.reason) for r in state.refusals] == lost
    assert state.inside[CAROLS.place_id] == GLOBE.position(NEXT_DOOR)


def test_strangers_cannot_keep_what_the_owner_has_read_out_of_her_events() -> None:
    """Carol's plot stands next door to Bob's. Mallory asks for that
    ground, Carol moves her plot away, and Alice, who has read all that,
    says yes to Mallory. Strangers who hold no role try to stop her. One
    signs an event that points at the newest events of the guests, so
    that nothing else needs to point at them. Thirty-three more sign
    newer events, so that Alice's yes has no room for the first one's.
    Were Carol's move not in the past of Alice's yes, it would come after
    it, and the yes would find the ground taken. Alice's yes points at
    what she has read of everyone who matters, whatever stands in front."""
    from cast import MALLORY_ADDRESS, key, person
    from ucomm.signing import address_of

    plot = PlaceFounding(place=Founding(maker=MALLORY_ADDRESS, name="mallorys-plot"),
                         owner=MALLORY.entity_id(), frame=LOCAL)
    scene = with_bobs_plot()
    asked = carol_asks(scene)
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash()))
    asked = scene.write(CAROL_KEY, GLOBE, events.ask(C))
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash(), role="guest"))
    scene.write(MALLORY_KEY, GLOBE, events.make(MALLORY))
    scene.write(MALLORY_KEY, GLOBE, events.make(plot.place, owner=MALLORY.entity_id(),
                                                place=plot))
    asked = scene.write(MALLORY_KEY, GLOBE, events.ask(plot.place_id, at=NEXT_DOOR))
    away = scene.write(CAROL_KEY, GLOBE, events.move(CAROLS.place_id, at=ELSEWHERE))
    before = scene.replay(GLOBE)
    assert before.refusals == []
    heads = [event for event, author in before.heads if before.standing(author)]
    assert away.event_hash() in heads

    def signed(n: int, seq: int, refs: list[str], op: dict) -> Envelope:  # type: ignore[type-arg]
        signer = key(f"{0xa0 + n:02x}")
        return sign_envelope(Envelope(
            channel=GLOBE.channel_id(), author=address_of(signer), seq=seq,
            kind=EventKind.CONTROL, refs=tuple(sorted(refs)), inline=events.encode(op)), signer)

    def stranger(n: int) -> Founding:
        return person(f"s{n}", address_of(key(f"{0xa0 + n:02x}")))

    flood = [signed(0, 1, heads, events.make(stranger(0)))]
    for n in range(1, 34):
        chain = [signed(n, 1, [], events.make(stranger(n)))]
        for seq in range(2, 9):                  # deep enough to come after the first one's
            chain.append(signed(n, seq, [chain[-1].event_hash()],
                                events.ask(stranger(n).entity_id())))
        flood += chain
    scene.written += flood
    flooded = scene.replay(GLOBE)
    assert flooded.inside == before.inside and away.event_hash() not in dict(flooded.heads)
    yes = scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash()))
    assert away.event_hash() in yes.refs and flood[0].event_hash() not in yes.refs
    state = scene.replay(GLOBE)
    assert yes.event_hash() in state.counted
    assert state.inside[plot.place_id] == GLOBE.position(NEXT_DOOR)
    assert state.inside[CAROLS.place_id] == GLOBE.position(ELSEWHERE)
    assert state.order.index(away.event_hash()) < state.order.index(yes.event_hash())


def test_two_moves_that_the_owner_has_not_read_can_change_places() -> None:
    """What the rule leaves open (section 7.12). Carol's move next door
    points at an event that nobody holds, so Alice's home cannot read it
    in full and no event of hers points at it. Bob's move across the line
    is honest. While Alice signs nothing the merge alone orders the two,
    and in some histories Carol's comes first and Bob's is refused.
    Alice's next event then has Bob's move in its past and not Carol's:
    Bob's comes first and counts, and Carol's is refused. All the while
    the reader is told that the globe is not settled."""
    for extra in range(64):                      # until the hashes put Carol's move first
        scene = with_two_plots()
        for n in range(extra):
            a_lamp(scene, 100 + n)
        last = [env for env in scene.events(GLOBE) if env.author == CAROL_ADDRESS][-1]
        carols = sign_envelope(Envelope(
            channel=GLOBE.channel_id(), author=CAROL_ADDRESS, seq=last.seq + 1,
            kind=EventKind.CONTROL, refs=tuple(sorted((last.event_hash(), "ab" * 32))),
            inline=events.encode(events.move(CAROLS.place_id, at=NEXT_DOOR))), CAROL_KEY)
        scene.written.append(scene.author(CAROL_KEY).keep(carols))
        bobs = scene.write(BOB_KEY, GLOBE, events.move(BOBS.place_id, at=ACROSS))
        before = scene.replay(GLOBE)
        if carols.event_hash() in before.counted:
            break
    assert carols.event_hash() in before.counted
    assert [(r.event, r.reason) for r in before.refusals] == [(bobs.event_hash(), TAKEN)]
    assert not before.settled
    read = a_lamp(scene)
    assert bobs.event_hash() in read.refs and carols.event_hash() not in read.refs
    after = scene.replay(GLOBE)
    assert [(r.event, r.reason) for r in after.refusals] == [(carols.event_hash(), TAKEN)]
    assert after.inside[BOBS.place_id] == GLOBE.position(ACROSS)
    assert not after.settled


def test_a_twin_of_an_old_event_still_undoes_it() -> None:
    """What the rule leaves open (section 7.12). Bob moved his plot away,
    and Alice, who had read that, gave Carol the ground that he left. Bob
    then signs a second event under the number of his move. Two events
    with one number end his log at that number, so the move no longer
    counts: his plot never left, and Alice's yes to Carol finds the ground
    taken. Alice can put it right by removing Bob. Her removal accepts
    his events up to the move, and of two events with that number the one
    that she had read stands (section 7.7)."""
    scene = with_bobs_plot()
    away = scene.write(BOB_KEY, GLOBE, events.move(BOBS.place_id, at=ELSEWHERE))
    asked = carol_asks(scene, at=ACROSS)
    scene.write(ALICE_KEY, GLOBE, events.accept(asked.event_hash()))
    honest = scene.replay(GLOBE)
    assert honest.refusals == []
    assert honest.inside[CAROLS.place_id] == GLOBE.position(ACROSS)
    twin = sign_envelope(Envelope(
        channel=GLOBE.channel_id(), author=BOB_ADDRESS, seq=away.seq, kind=EventKind.CONTROL,
        refs=away.refs, inline=events.encode(events.move(BOBS.place_id, at=HERE))), BOB_KEY)
    read = [*scene.events(GLOBE), twin]
    state = replay(GLOBE, read)
    assert sorted(reasons(state)) == sorted([FORKED, FORKED, TAKEN])
    assert state.inside[BOBS.place_id] == GLOBE.position(HERE)
    assert CAROLS.place_id not in state.inside
    removal = scene.author(ALICE_KEY).draft(GLOBE, events.remove(B, last=away.seq), read)
    state = replay(GLOBE, [*read, removal])
    assert state.inside[CAROLS.place_id] == GLOBE.position(ACROSS)
    assert BOBS.place_id not in state.inside
    assert [(refusal.event, refusal.reason) for refusal in state.refusals] == [
        (twin.event_hash(), "signed after the owner's removal")]


def test_a_reader_who_lacks_what_the_owners_event_had_read_is_not_settled() -> None:
    """Alice's newest event is of a kind that this version of the rules
    does not know, and it points at an event that the reader lacks. The
    event counts for nothing. But what Alice had read decides where the
    events of others fall, and this reader cannot tell what that was. The
    reader says so."""
    scene = with_bobs_plot()
    newest = [env for env in scene.events(GLOBE) if env.author == ALICE_ADDRESS][-1]
    unread = "ab" * 32
    wave = sign_envelope(Envelope(
        channel=GLOBE.channel_id(), author=ALICE_ADDRESS, seq=newest.seq + 1,
        kind=EventKind.CONTROL, refs=tuple(sorted((newest.event_hash(), unread))),
        inline=b'{"op":"wave"}'), ALICE_KEY)
    assert scene.replay(GLOBE).settled
    state = replay(GLOBE, [*scene.events(GLOBE), wave])
    assert reasons(state) == ["not an event that this version of the rules knows"]
    assert state.missing == {unread: {ALICE_ADDRESS}} and not state.settled
