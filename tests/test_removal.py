"""Rule 3: removal sends things home, and only a thing's owner destroys it.
Home is the owner's keeping (docs/DESIGN.md, section 7.1, decision D29)."""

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
    KITCHEN,
    founded,
)

from swarmverse import events
from swarmverse.entity import Founding
from swarmverse.filing import DESTROYED, Clash, file

A, B, C = ALICE.entity_id(), BOB.entity_id(), CAROL.entity_id()
BENCH_ID, KETTLE_ID = BENCH.entity_id(), KETTLE.entity_id()
HALL_NODE = HALL.place.node()
ROCK = Founding(maker=ALICE_ADDRESS, name="rock")
ACME = Founding(maker=ALICE_ADDRESS, name="acme", can=("own",))
REX = Founding(maker=BOB_ADDRESS, name="rex", key=CAROL_ADDRESS, can=("move",))
SPOT = {"east": "1m..2m"}


def reasons(state) -> list[str]:  # type: ignore[no-untyped-def]
    return [refusal.reason for refusal in state.refusals]


def with_bob(role: str = "guest"):  # type: ignore[no-untyped-def]
    """Alice's hall, with Bob let in and his kettle on a shelf."""
    scene = founded()
    scene.write(BOB_KEY, HALL, events.make(BOB))
    asked = scene.write(BOB_KEY, HALL, events.ask(B))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role=role))
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    if role != "visitor":
        scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT))
    return scene


def last_of(scene, address: str) -> int:  # type: ignore[no-untyped-def]
    return max(env.seq for env in scene.events(HALL) if env.author == address)


# --- removing a thing ---------------------------------------------------------

def test_a_removed_thing_goes_home_to_its_owner() -> None:
    scene = with_bob()
    assert scene.replay(HALL).keeping(B) == []
    scene.write(ALICE_KEY, HALL, events.remove(KETTLE_ID))
    state = scene.replay(HALL)
    assert state.refusals == []
    assert KETTLE_ID not in state.inside and B in state.inside
    assert state.keeping(B) == [KETTLE_ID]           # at home: in Bob's keeping
    assert state.known[KETTLE_ID].owner == B         # and still his
    filed = file([state])
    assert filed.names(f"in({HALL_NODE})") == ["bob"]
    assert KETTLE_ID not in filed.nodes


def test_removal_is_one_signature_and_waits_for_nobody() -> None:
    """The kettle's owner signs nothing, and the kettle is out."""
    scene = with_bob()
    before = len(scene.author(BOB_KEY).events(HALL))
    scene.write(ALICE_KEY, HALL, events.remove(KETTLE_ID))
    assert len(scene.author(BOB_KEY).events(HALL)) == before
    assert KETTLE_ID not in scene.replay(HALL).inside


def test_only_the_owner_of_the_place_removes() -> None:
    scene = with_bob("steward")
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=A))
    scene.write(ALICE_KEY, HALL, events.move(BENCH_ID))
    scene.write(BOB_KEY, HALL, events.remove(BENCH_ID))
    scene.write(CAROL_KEY, HALL, events.remove(KETTLE_ID))
    state = scene.replay(HALL)
    assert {BENCH_ID, KETTLE_ID} <= set(state.inside)
    assert reasons(state) == ["only the owner of the place removes"] * 2


def test_what_is_not_in_the_place_cannot_be_removed_from_it() -> None:
    scene = with_bob("visitor")                      # the kettle stayed at home
    scene.write(ALICE_KEY, HALL, events.remove(KETTLE_ID))
    scene.write(ALICE_KEY, HALL, events.remove(BENCH_ID))
    scene.write(ALICE_KEY, HALL, events.remove(KETTLE_ID, last=3))
    assert reasons(scene.replay(HALL)) == [
        "this entity is not in the place", "this entity is not known here",
        "a thing signs nothing, so its removal names no event"]


def test_a_guest_may_bring_a_removed_thing_back() -> None:
    """Removing the kettle does not end what Bob's role allows. The owner who
    wants it kept out changes the role, or removes Bob."""
    scene = with_bob()
    scene.write(ALICE_KEY, HALL, events.remove(KETTLE_ID))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT))
    assert KETTLE_ID in scene.replay(HALL).inside
    scene.write(ALICE_KEY, HALL, events.give(B, "visitor"))
    scene.write(ALICE_KEY, HALL, events.remove(KETTLE_ID))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at=SPOT))
    state = scene.replay(HALL)
    assert KETTLE_ID not in state.inside
    assert reasons(state) == ["the author's role does not let it bring or move things here"]


def test_a_thing_with_no_owner_of_its_own_is_not_sent_anywhere() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(ROCK))
    scene.write(ALICE_KEY, HALL, events.remove(ROCK.entity_id()))
    state = scene.replay(HALL)
    assert ROCK.entity_id() in state.inside
    assert reasons(state) == ["a thing with no owner of its own has no home to go to"]


# --- removing one who acts -----------------------------------------------------

def test_one_who_acts_and_has_no_owner_is_simply_outside() -> None:
    scene = with_bob()
    scene.write(ALICE_KEY, HALL, events.remove(B, last=last_of(scene, BOB_ADDRESS)))
    state = scene.replay(HALL)
    assert state.refusals == []
    assert B in state.known and B not in state.inside and state.roles == {}
    assert state.owner_of(B) is None


def test_the_things_of_the_removed_go_home_with_them() -> None:
    """Otherwise Bob's kettle would be trapped: he could no longer take it
    out, and rule 4 says that the owner cannot trap things."""
    scene = with_bob()
    scene.write(ALICE_KEY, HALL, events.remove(B, last=last_of(scene, BOB_ADDRESS)))
    state = scene.replay(HALL)
    assert state.inside == {} and state.keeping(B) == [KETTLE_ID]
    assert file([state]).names(f"in({HALL_NODE})") == []


def test_things_held_through_a_company_go_home_too() -> None:
    firm = Founding(maker=BOB_ADDRESS, name="firm", can=("own",))
    desk = Founding(maker=BOB_ADDRESS, name="desk")
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.make(firm, owner=B))
    scene.write(BOB_KEY, HALL, events.make(desk, owner=firm.entity_id()))
    scene.write(BOB_KEY, HALL, events.move(desk.entity_id(), at=SPOT))
    assert desk.entity_id() in scene.replay(HALL).inside
    scene.write(ALICE_KEY, HALL, events.remove(B, last=last_of(scene, BOB_ADDRESS)))
    state = scene.replay(HALL)
    assert state.inside == {} and state.keeping(firm.entity_id()) == [desk.entity_id()]


def test_what_acts_by_itself_stays_when_its_owner_is_removed() -> None:
    """Bob's dog holds a key of its own, so it can leave by itself."""
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.make(REX, owner=B))
    asked = scene.write(CAROL_KEY, HALL, events.ask(REX.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    scene.write(ALICE_KEY, HALL, events.remove(B, last=last_of(scene, BOB_ADDRESS)))
    state = scene.replay(HALL)
    assert state.inside == {REX.entity_id(): None}
    assert state.roles == {REX.entity_id(): "guest"}
    scene.write(CAROL_KEY, HALL, events.leave(REX.entity_id()))
    assert scene.replay(HALL).inside == {}


def test_a_removal_drops_what_the_removed_had_asked_for() -> None:
    scene = with_bob("visitor")
    asked = scene.write(BOB_KEY, HALL, events.ask(KETTLE_ID, at=SPOT))
    assert list(scene.replay(HALL).asks) == [asked.event_hash()]
    scene.write(ALICE_KEY, HALL, events.remove(B, last=last_of(scene, BOB_ADDRESS)))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash()))
    state = scene.replay(HALL)
    assert state.asks == {} and state.inside == {}
    assert reasons(state) == ["no such request is waiting"]


def test_the_removal_of_one_who_acts_names_an_event() -> None:
    scene = with_bob()
    scene.write(ALICE_KEY, HALL, events.remove(B))
    state = scene.replay(HALL)
    assert B in state.inside
    assert reasons(state) == [
        "the removal of one who acts names the last of its events that counts"]


def test_the_owner_of_the_place_is_not_removed_from_it() -> None:
    twin = Founding(maker=ALICE_ADDRESS, name="alicia", key=ALICE_ADDRESS, can=("move",))
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(twin))
    scene.write(ALICE_KEY, HALL, events.remove(A, last=0))
    scene.write(ALICE_KEY, HALL, events.remove(twin.entity_id(), last=0))    # the same key
    state = scene.replay(HALL)
    assert state.founded
    assert reasons(state) == ["the owner of the place is not removed from it"] * 2


# --- destroying -----------------------------------------------------------------

def test_only_the_owner_of_a_thing_destroys_it() -> None:
    """Alice owns the hall and can send the kettle home. She cannot destroy
    it: it is Bob's."""
    scene = with_bob()
    scene.write(ALICE_KEY, HALL, events.destroy(KETTLE_ID))
    state = scene.replay(HALL)
    assert KETTLE_ID in state.inside
    assert reasons(state) == ["only the owner of an entity destroys it"]
    scene.write(BOB_KEY, HALL, events.destroy(KETTLE_ID))
    after = scene.replay(HALL)
    assert KETTLE_ID not in after.known and KETTLE_ID not in after.inside
    assert after.destroyed == {KETTLE_ID}
    assert KETTLE_ID not in file([after]).nodes


def test_what_was_destroyed_cannot_be_made_again() -> None:
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.destroy(KETTLE_ID))
    scene.write(BOB_KEY, HALL, events.make(KETTLE, owner=B))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID))
    state = scene.replay(HALL)
    assert KETTLE_ID not in state.known
    assert reasons(state) == ["this entity was destroyed", "this entity is not known here"]


def test_the_owner_of_the_land_destroys_a_thing_with_no_owner_of_its_own() -> None:
    scene = with_bob()
    scene.write(ALICE_KEY, HALL, events.make(ROCK))
    scene.write(BOB_KEY, HALL, events.destroy(ROCK.entity_id()))
    assert reasons(scene.replay(HALL)) == ["only the owner of an entity destroys it"]
    scene.write(ALICE_KEY, HALL, events.destroy(ROCK.entity_id()))
    state = scene.replay(HALL)
    assert ROCK.entity_id() not in state.known and ROCK.entity_id() not in state.inside


def test_nobody_destroys_one_who_has_no_owner() -> None:
    scene = with_bob()
    scene.write(ALICE_KEY, HALL, events.destroy(B))
    scene.write(BOB_KEY, HALL, events.destroy(B))
    state = scene.replay(HALL)
    assert B in state.known
    assert reasons(state) == ["this entity has no owner, and only an owner destroys"] * 2


def test_a_helper_cannot_destroy_itself_and_its_owner_can() -> None:
    helper = Founding(maker=ALICE_ADDRESS, name="helper", key=CAROL_ADDRESS, can=("move",))
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(helper, owner=A))
    scene.write(CAROL_KEY, HALL, events.destroy(helper.entity_id()))
    assert reasons(scene.replay(HALL)) == ["only the owner of an entity destroys it"]
    scene.write(ALICE_KEY, HALL, events.destroy(helper.entity_id()))
    assert helper.entity_id() not in scene.replay(HALL).known


def test_an_owner_is_not_destroyed_while_it_owns_something() -> None:
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.make(ACME, owner=A))
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=ACME.entity_id()))
    scene.write(ALICE_KEY, HALL, events.destroy(ACME.entity_id()))
    assert reasons(scene.replay(HALL)) == ["this entity still owns something"]
    scene.write(ALICE_KEY, HALL, events.destroy(BENCH_ID))
    scene.write(ALICE_KEY, HALL, events.destroy(ACME.entity_id()))
    state = scene.replay(HALL)
    assert state.destroyed == {BENCH_ID, ACME.entity_id()}


def test_a_place_and_its_owner_are_not_destroyed_from_inside_it() -> None:
    helper = Founding(maker=ALICE_ADDRESS, name="helper", key=CAROL_ADDRESS,
                      can=("move", "own"))
    scene = founded()
    scene.write(ALICE_KEY, HALL, events.destroy(HALL.place_id))
    scene.write(ALICE_KEY, HALL, events.destroy(A))
    scene.write(ALICE_KEY, HALL, events.destroy(helper.entity_id()))
    state = scene.replay(HALL)
    assert state.founded and state.destroyed == set()
    assert reasons(state) == [
        "a place and its owner are not destroyed from inside the place"] * 2 + [
        "this entity is not known here"]


def test_what_is_destroyed_in_one_place_is_no_more_in_any() -> None:
    """Alice destroys her bench in the hall's log while the kitchen still
    shows it. A reader of both files no bench, and is told."""
    hall, kitchen = founded(HALL), founded(KITCHEN)
    for scene, place in ((hall, HALL), (kitchen, KITCHEN)):
        scene.write(ALICE_KEY, place, events.make(BENCH, owner=A))
    kitchen.write(ALICE_KEY, KITCHEN, events.move(BENCH_ID, at=SPOT))
    hall.write(ALICE_KEY, HALL, events.destroy(BENCH_ID))
    assert file([kitchen.replay(KITCHEN)]).names(f"in({KITCHEN.place.node()})") == ["bench"]
    both = file([hall.replay(HALL), kitchen.replay(KITCHEN)])
    assert BENCH_ID not in both.nodes
    assert both.clashes == (Clash(DESTROYED, BENCH_ID, (KITCHEN.place_id,)),)
    assert both.root == file([kitchen.replay(KITCHEN), hall.replay(HALL)]).root


def test_a_place_destroyed_elsewhere_holds_nothing() -> None:
    hall, kitchen = founded(HALL), founded(KITCHEN)
    kitchen.write(ALICE_KEY, KITCHEN, events.make(BENCH, owner=A))
    kitchen.write(ALICE_KEY, KITCHEN, events.move(BENCH_ID, at=SPOT))
    hall.write(ALICE_KEY, HALL, events.make(KITCHEN.place, owner=A))
    hall.write(ALICE_KEY, HALL, events.destroy(KITCHEN.place_id))
    both = file([hall.replay(HALL), kitchen.replay(KITCHEN)])
    assert both.names("place") == ["hall"] and BENCH_ID not in both.nodes
    assert both.clashes == (Clash(DESTROYED, KITCHEN.place_id, (KITCHEN.place_id,)),)
    assert both.root == file([kitchen.replay(KITCHEN), hall.replay(HALL)]).root


def test_removal_drops_every_request_that_the_removed_one_signed() -> None:
    """Bob asks for his dog, who has a key of its own. Alice removes Bob.
    His request goes with him: a steward cannot say yes to it afterwards."""
    from cast import MALLORY, MALLORY_KEY

    scene = with_bob()
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    asked = scene.write(MALLORY_KEY, HALL, events.ask(MALLORY.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="steward"))
    scene.write(BOB_KEY, HALL, events.make(REX, owner=B))
    request = scene.write(BOB_KEY, HALL, events.ask(REX.entity_id(), at=SPOT))
    assert list(scene.replay(HALL).asks) == [request.event_hash()]
    scene.write(ALICE_KEY, HALL, events.remove(B, last=last_of(scene, BOB_ADDRESS)))
    assert scene.replay(HALL).asks == {}
    scene.write(MALLORY_KEY, HALL, events.accept(request.event_hash(), role="guest"))
    state = scene.replay(HALL)
    assert reasons(state) == ["no such request is waiting"]
    assert REX.entity_id() not in state.inside


def test_nothing_stays_behind_when_every_key_that_signs_for_it_is_removed() -> None:
    """Rex, Bob's helper, has a key of his own and a collar. Alice removes
    Rex, and the collar goes home with him. Bob signs for the collar too,
    since he owns Rex, and brings it back. Then Alice removes Bob. Nobody
    is left who could take the collar out, so it goes as well (rule 4)."""
    rex = Founding(maker=BOB_ADDRESS, name="rex", key=CAROL_ADDRESS, can=("move", "own"))
    collar = Founding(maker=BOB_ADDRESS, name="collar")
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.make(rex, owner=B))
    scene.write(BOB_KEY, HALL, events.make(collar, owner=rex.entity_id()))
    asked = scene.write(CAROL_KEY, HALL, events.ask(rex.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    scene.write(CAROL_KEY, HALL, events.move(collar.entity_id(), at=SPOT))
    scene.write(ALICE_KEY, HALL, events.remove(rex.entity_id(),
                                               last=last_of(scene, CAROL_ADDRESS)))
    state = scene.replay(HALL)
    assert collar.entity_id() not in state.inside and KETTLE_ID in state.inside
    scene.write(BOB_KEY, HALL, events.move(collar.entity_id(), at={"east": "3m..4m"}))
    assert collar.entity_id() in scene.replay(HALL).inside
    scene.write(ALICE_KEY, HALL, events.remove(B, last=last_of(scene, BOB_ADDRESS)))
    state = scene.replay(HALL)
    assert reasons(state) == []
    assert state.inside == {} and state.out == {BOB_ADDRESS, CAROL_ADDRESS}


def test_a_move_does_not_bring_back_one_whom_the_owner_removed() -> None:
    """Alice removes Rex. Bob, his owner and still a guest, cannot bring
    him back with a move: only the owner lets a removed one back in."""
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.make(REX, owner=B))
    asked = scene.write(CAROL_KEY, HALL, events.ask(REX.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="visitor"))
    scene.write(ALICE_KEY, HALL, events.remove(REX.entity_id(),
                                               last=last_of(scene, CAROL_ADDRESS)))
    scene.write(BOB_KEY, HALL, events.move(REX.entity_id(), at=SPOT))
    state = scene.replay(HALL)
    assert reasons(state) == ["only the owner lets a removed one back in"]
    assert REX.entity_id() not in state.inside and state.out == {CAROL_ADDRESS}


# --- a record that names somebody else's key --------------------------------------

def _hall_with_two_guests():  # type: ignore[no-untyped-def]
    from cast import MALLORY, MALLORY_KEY

    scene = with_bob()
    scene.write(MALLORY_KEY, HALL, events.make(MALLORY))
    asked = scene.write(MALLORY_KEY, HALL, events.ask(MALLORY.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    return scene


def test_a_statue_that_names_the_owners_key_can_be_removed() -> None:
    """Mallory, a guest, brings in a statue whose record names Alice's key.
    Alice never signed for it, so it is not her, and she removes it."""
    from cast import MALLORY, MALLORY_ADDRESS, MALLORY_KEY

    scene = _hall_with_two_guests()
    statue = Founding(maker=MALLORY_ADDRESS, name="statue", key=ALICE_ADDRESS, can=("speak",))
    scene.write(MALLORY_KEY, HALL, events.make(statue, owner=MALLORY.entity_id()))
    scene.write(MALLORY_KEY, HALL, events.move(statue.entity_id(), at={"east": "2m..3m"}))
    assert statue.entity_id() in scene.replay(HALL).inside
    scene.write(ALICE_KEY, HALL, events.remove(statue.entity_id(),
                                               last=last_of(scene, ALICE_ADDRESS)))
    state = scene.replay(HALL)
    assert reasons(state) == [] and statue.entity_id() not in state.inside
    assert state.out == set() and state.bars == {}


def test_removing_a_gnome_that_names_bobs_key_does_not_shut_bob_out() -> None:
    """Mallory's gnome names Bob's key. Bob signed nothing that ties him to
    it. Alice removes the gnome: the gnome goes, and Bob, his role and his
    kettle stay, and his next event counts."""
    from cast import MALLORY, MALLORY_ADDRESS, MALLORY_KEY

    scene = _hall_with_two_guests()
    gnome = Founding(maker=MALLORY_ADDRESS, name="gnome", key=BOB_ADDRESS, can=("speak",))
    scene.write(MALLORY_KEY, HALL, events.make(gnome, owner=MALLORY.entity_id()))
    scene.write(MALLORY_KEY, HALL, events.move(gnome.entity_id(), at={"east": "2m..3m"}))
    scene.write(ALICE_KEY, HALL, events.remove(gnome.entity_id(),
                                               last=last_of(scene, BOB_ADDRESS)))
    scene.write(BOB_KEY, HALL, events.move(KETTLE_ID, at={"east": "4m..5m"}))
    state = scene.replay(HALL)
    assert reasons(state) == [] and gnome.entity_id() not in state.inside
    assert state.roles[B] == "guest" and state.inside[KETTLE_ID] == (("east", "4m..5m"),)
    assert state.out == set() and state.bars == {}


def test_a_removal_falls_on_a_helpers_key_once_the_key_signs_for_the_helper() -> None:
    """Bob asks for his helper Rex, and Rex's own key signs nothing. Alice
    removes Rex: he goes as a thing goes. When Rex's key then signs for
    him, it shows that the key is his, and the removal falls on it: what it
    signs after the removal does not count."""
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.make(REX, owner=B))
    asked = scene.write(BOB_KEY, HALL, events.ask(REX.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="visitor"))
    scene.write(ALICE_KEY, HALL, events.remove(REX.entity_id(), last=0))
    state = scene.replay(HALL)
    assert REX.entity_id() not in state.inside and REX.entity_id() not in state.roles
    assert state.out == set() and state.bars == {} and reasons(state) == []
    scene.write(CAROL_KEY, HALL, events.ask(REX.entity_id()))
    state = scene.replay(HALL)
    assert reasons(state) == ["signed after the owner's removal"]
    assert state.bars == {CAROL_ADDRESS: [(0, None)]} and state.asks == {}
    assert state.out == {CAROL_ADDRESS}


def test_the_removal_of_one_who_acts_always_names_a_number() -> None:
    """Rex's key has signed nothing for Rex, so his removal bars no key.
    It names a number all the same. Without one it would count now and
    stop counting once Rex's key signed for him, and Rex would be back."""
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.make(REX, owner=B))
    asked = scene.write(BOB_KEY, HALL, events.ask(REX.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="visitor"))
    scene.write(ALICE_KEY, HALL, events.remove(REX.entity_id()))
    state = scene.replay(HALL)
    assert reasons(state) == [
        "the removal of one who acts names the last of its events that counts"]
    assert REX.entity_id() in state.inside and state.roles[REX.entity_id()] == "visitor"


def test_one_who_left_and_kept_a_role_can_still_be_removed() -> None:
    """Bob takes his helper Rex out of the hall. Leaving does not end a
    role, so Rex could come back without asking. Alice removes Rex, who
    is not inside: the role goes."""
    scene = with_bob()
    scene.write(BOB_KEY, HALL, events.make(REX, owner=B))
    asked = scene.write(BOB_KEY, HALL, events.ask(REX.entity_id()))
    scene.write(ALICE_KEY, HALL, events.accept(asked.event_hash(), role="guest"))
    scene.write(BOB_KEY, HALL, events.leave(REX.entity_id()))
    state = scene.replay(HALL)
    assert REX.entity_id() not in state.inside and state.roles[REX.entity_id()] == "guest"
    assert REX.entity_id() not in state.proven
    scene.write(ALICE_KEY, HALL, events.remove(REX.entity_id(), last=0))
    state = scene.replay(HALL)
    assert REX.entity_id() not in state.roles and reasons(state) == []
    scene.write(ALICE_KEY, HALL, events.remove(KETTLE_ID))
    scene.write(ALICE_KEY, HALL, events.remove(KETTLE_ID))            # no longer inside
    assert reasons(scene.replay(HALL)) == ["this entity is not in the place"]
