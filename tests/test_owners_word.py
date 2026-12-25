"""Rule 2: consent comes as a role, and the owner's word about a role holds
against whoever signs as if they had not read it (docs/DESIGN.md, section
7.5).

The merge puts an event after all it points at and no later than it must.
So one whose role the owner took away could go on using it: he pointed
only at older history. The first test below is that attack."""

from cast import (
    ALICE_KEY,
    BOB,
    BOB_ADDRESS,
    BOB_KEY,
    CAROL,
    CAROL_KEY,
    HALL,
    KETTLE,
    MALLORY,
    MALLORY_KEY,
    founded,
)
from ucomm.envelope import Envelope, EventKind
from ucomm.signing import sign_envelope

from swarmverse import events
from swarmverse.filing import file
from swarmverse.replay import replay

B, C, M = BOB.entity_id(), CAROL.entity_id(), MALLORY.entity_id()
KETTLE_ID = KETTLE.entity_id()
SPOT = {"east": "1m..2m"}
NO_ROLE = "the author may not give roles here"


def reasons(state) -> list[str]:  # type: ignore[no-untyped-def]
    return [refusal.reason for refusal in state.refusals]


def with_a_steward():  # type: ignore[no-untyped-def]
    """Alice's hall. Carol and Mallory have made themselves known and hold
    no role. Bob is a steward."""
    scene = founded()
    scene.write(CAROL_KEY, HALL, events.make(CAROL))
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    yes = scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="steward"))
    return scene, yes


def bob_signs(seq: int, op: dict, refs: list[str]) -> Envelope:  # type: ignore[type-arg]
    return sign_envelope(Envelope(
        channel=HALL.channel_id(), author=BOB_ADDRESS, seq=seq, kind=EventKind.CONTROL,
        refs=tuple(sorted(refs)), inline=events.encode(op)), BOB_KEY)


def test_one_who_lost_a_role_cannot_use_it_by_pointing_at_older_history() -> None:
    """Alice takes Bob's steward's role away, or lowers it. Bob has read
    that. He gives Carol and Mallory roles in two events that point at
    nothing newer than his own appointment, as if he had signed them in
    time. They come after Alice's word all the same, and find him without
    the role."""
    for word_of in (events.withdraw(B), events.give(B, "visitor")):
        scene, yes = with_a_steward()
        word = scene.write(ALICE_KEY, HALL, word_of)
        honest = scene.replay(HALL)
        bobs = [env for env in scene.events(HALL) if env.author == BOB_ADDRESS]
        late1 = bob_signs(3, events.give(C, "guest"), [bobs[-1].event_hash(), yes.event_hash()])
        late2 = bob_signs(4, events.give(M, "guest"), [late1.event_hash()])
        state = replay(HALL, [*scene.events(HALL), late1, late2])
        assert reasons(state) == [NO_ROLE, NO_ROLE]
        assert C not in state.roles and M not in state.roles
        assert state.order.index(word.event_hash()) < state.order.index(late1.event_hash())
        assert file([state]).root == file([honest]).root


def test_what_the_owner_had_read_keeps_the_role_it_was_signed_with() -> None:
    """Bob, a steward, lets Carol in. Alice reads that and then takes his
    role away. Carol stays: Bob's yes is in the past of Alice's word."""
    scene, _ = with_a_steward()
    asked = scene.write(CAROL_KEY, HALL, events.ask(C))
    scene.write(BOB_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    scene.write(ALICE_KEY, HALL, events.withdraw(B))
    state = scene.replay(HALL)
    assert state.roles == {C: "guest"} and reasons(state) == []


def test_what_the_owner_had_not_read_comes_after_her_word() -> None:
    """Bob lets Carol in and Alice takes Bob's role away, and neither has
    read the other's event. Hashes used to settle which came first. Now
    Alice's word does, whatever the hashes: Carol is not let in."""
    for extra in range(6):
        scene, _ = with_a_steward()
        for _ in range(extra):                           # other hashes each time
            scene.write(MALLORY_KEY, HALL, events.ask(M))
            scene.write(MALLORY_KEY, HALL, events.leave(M))
        asked = scene.write(CAROL_KEY, HALL, events.ask(C))
        before = list(scene.events(HALL))
        scene.write(ALICE_KEY, HALL, events.withdraw(B), seen=before)
        scene.write(BOB_KEY, HALL, events.accept(asked.event_hash(), role="guest"),
                    seen=before)
        state = scene.replay(HALL)
        assert C not in state.roles and B not in state.roles, extra
        assert len(state.refusals) == 1 and state.refusals[0].author == BOB_ADDRESS


def test_a_role_counts_for_what_its_holder_signed_before_reading_it() -> None:
    """Bob asks, and brings his kettle before he has read Alice's yes. His
    events come after her word, so the kettle is in, whatever the hashes."""
    for role in ("guest", "steward"):
        scene = founded()
        scene.write(BOB_KEY, HALL, events.make(BOB))
        asked = scene.write(BOB_KEY, HALL, events.ask(B))
        before = list(scene.events(HALL))
        scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role=role))
        scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B), seen=before)
        scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT), seen=before)
        state = scene.replay(HALL)
        assert reasons(state) == [] and KETTLE_ID in state.inside


def test_the_order_holds_every_event_once() -> None:
    scene, _ = with_a_steward()
    scene.write(ALICE_KEY, HALL, events.withdraw(B))
    state = scene.replay(HALL)
    assert sorted(state.order) == sorted(env.event_hash() for env in scene.events(HALL))
    assert [event for event in state.order if event in set(state.counted)] == state.counted


def test_whatever_one_who_lost_a_role_signs_adds_nothing() -> None:
    """Bob was a steward: his kettle is in the hall and he let Carol in.
    Alice read all that and took his role away. Then Bob signs what he
    likes, pointing at what he likes, with new numbers or old ones. He can
    take his own things out, and by signing an old number twice he can
    undo his own acts (section 7.12). He cannot give anybody a role, raise
    one, or bring or move anything."""
    import random

    scene, _ = with_a_steward()
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT))
    asked = scene.write(CAROL_KEY, HALL, events.ask(C))
    scene.write(BOB_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    waiting = scene.write(MALLORY_KEY, HALL, events.ask(M))
    scene.write(ALICE_KEY, HALL, events.withdraw(B))
    read = scene.events(HALL)
    honest = scene.replay(HALL)
    assert honest.roles == {C: "guest"} and KETTLE_ID in honest.inside
    bobs = [env for env in read if env.author == BOB_ADDRESS]
    words = [
        events.give(C, "steward"), events.give(M, "guest"), events.give(B, "steward"),
        events.accept(waiting.event_hash(), role="guest"), events.withdraw(C),
        events.move(KETTLE_ID, at={"east": "5m..6m"}), events.leave(KETTLE_ID),
        events.leave(B), events.ask(B), events.remove(C),
    ]
    rng = random.Random(20261225)
    for _ in range(300):
        forked = rng.random() < 0.3
        seq = rng.randint(2, len(bobs)) if forked else len(bobs) + 1
        previous = bobs[seq - 2].event_hash()
        signed: list[Envelope] = []
        for _ in range(rng.randint(1, 4)):
            more = rng.sample(read, rng.randint(0, 3))
            refs = {previous, *(env.event_hash() for env in more)}
            signed.append(bob_signs(seq, rng.choice(words), sorted(refs)))
            previous, seq = signed[-1].event_hash(), seq + 1
        state = replay(HALL, [*read, *signed])
        assert M not in state.roles and B not in state.roles
        assert state.roles.get(C) in ("guest", None) and set(state.inside) <= set(honest.inside)
        assert all(state.inside[entity] == honest.inside[entity] for entity in state.inside)
        if not forked:
            assert state.roles == honest.roles


def test_a_helper_whose_key_never_signed_for_it_cannot_dodge_its_removal() -> None:
    """Bob asks for his helper, and Alice makes it a steward. The helper's
    key gives Mallory a role and signs nothing for the helper itself, so a
    removal takes the helper out as a thing and bars no key (section 7.7).
    Alice removes it. The helper's key then raises Mallory's role in an
    event that points only at older history. That event comes after the
    removal all the same, and finds no role to use."""
    from cast import CAROL_ADDRESS

    from swarmverse.entity import Founding

    helper = Founding(maker=BOB_ADDRESS, name="helper", key=CAROL_ADDRESS,
                      can=("admit", "move", "speak"))
    scene = founded()
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    scene.write(BOB_KEY, HALL, events.make(helper, owner=B))
    asked = scene.write(BOB_KEY, HALL, events.ask(helper.entity_id()))
    yes = scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="steward"))
    first = scene.write(CAROL_KEY, HALL, events.give(M, "visitor"))
    scene.write(ALICE_KEY, HALL, events.remove(helper.entity_id(), last=1))
    honest = scene.replay(HALL)
    assert helper.entity_id() not in honest.proven and honest.bars == {}
    assert honest.roles == {B: "guest", M: "visitor"} and reasons(honest) == []
    late = sign_envelope(Envelope(
        channel=HALL.channel_id(), author=CAROL_ADDRESS, seq=2, kind=EventKind.CONTROL,
        refs=tuple(sorted((first.event_hash(), yes.event_hash()))),
        inline=events.encode(events.give(M, "guest"))), CAROL_KEY)
    state = replay(HALL, [*scene.events(HALL), late])
    assert state.roles == honest.roles and reasons(state) == [NO_ROLE]
