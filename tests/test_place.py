"""A place as a ucomm channel, and its founding record (docs/DESIGN.md,
sections 4.2, 4.3 and 7)."""

import dataclasses
import json

import pytest
from ontodag.dimensions import REGISTRY_VERSION
from ucomm.envelope import Membership, Privacy, WritePolicy

from swarmverse.entity import Founding
from swarmverse.place import (
    ROLES,
    RULES,
    PlaceError,
    PlaceFounding,
    PositionError,
    canonical_range,
)

ALICE = "19e7e376e7c213b7e7e7e46cc70a5dd086daff2a"
BOB = "1563915e194d8cfba1943570603f7606a3115508"
PERSON = Founding(maker=ALICE, name="alice", key=ALICE, can=("admit", "move", "own", "speak"))
HALL = PlaceFounding(place=Founding(maker=ALICE, name="hall"), owner=PERSON.entity_id(),
                     frame="local")
YARD = PlaceFounding(place=Founding(maker=ALICE, name="yard"), owner=PERSON.entity_id())


def test_the_record_names_owner_frame_roles_rules_and_registry() -> None:
    assert [field.name for field in dataclasses.fields(PlaceFounding)] == [
        "place", "owner", "frame", "roles", "rules", "registry",
    ]
    assert HALL.roles == ("guest", "steward", "visitor")
    assert (HALL.rules, HALL.registry) == (RULES, REGISTRY_VERSION)
    assert (HALL.axes, YARD.axes) == (("east", "north", "up"), ())


def test_the_three_roles_are_those_of_rule_2() -> None:
    assert ROLES["visitor"] == {"speak"}
    assert ROLES["guest"] == {"speak", "move"}
    assert ROLES["steward"] == {"speak", "move", "admit"}
    assert ROLES["visitor"] < ROLES["guest"] < ROLES["steward"]


def test_the_ids_are_pinned() -> None:
    """These end up inside every event of the place (section 4.4)."""
    assert HALL.place_id == "11f3f1dbbdfd3047c961790a6a86efd76ba546a1f5fac90c48d99e2a23ea33c6"
    assert HALL.place_hash() == (
        "4beb4dc0be2d0f3ca3be564c6baed8cc27e37bb8cceb6964d70e173d3564765c"
    )
    assert HALL.channel_id() == (
        "0235371e61b82c25d26a18ae505e09ce0663132b349c17b58b6f98930b4cf5a1"
    )


def test_the_place_is_an_entity_whose_id_holds_no_owner() -> None:
    """Another owner makes another channel, and the same place as an entity."""
    other = dataclasses.replace(HALL, owner=Founding(maker=BOB, name="bob", key=BOB,
                                                     can=("own",)).entity_id())
    assert other.place_id == HALL.place_id
    assert other.channel_id() != HALL.channel_id()


@pytest.mark.parametrize("change", [
    {"owner": "f" * 64},
    {"frame": "none"},
    {"roles": ("guest",)},
    {"roles": ()},
    {"registry": "6.1"},
    {"rules": 2},
    {"place": Founding(maker=ALICE, name="hall-2")},
])
def test_every_field_is_bound_into_the_channel(change: dict[str, object]) -> None:
    other = dataclasses.replace(HALL, **change)  # type: ignore[arg-type]
    assert other.channel_id() != HALL.channel_id()
    assert other.place_hash() != HALL.place_hash()


def test_the_channel_is_public_and_open_to_any_author() -> None:
    """What counts is settled at replay, so anyone may append (section 7.2)."""
    genesis = HALL.genesis()
    assert genesis.membership is Membership.OPEN
    assert genesis.write_policy is WritePolicy.ANYONE
    assert genesis.privacy is Privacy.PUBLIC
    assert genesis.profile is None          # ucomm has no "place" profile
    assert genesis.nonce == "swarmverse.place." + HALL.place_hash()


@pytest.mark.parametrize("change", [
    {"owner": ALICE},                                   # an address, not an entity's id
    {"owner": HALL.place_id},                           # the place itself
    {"owner": None},
    {"frame": "geo"},                                   # the Earth's frame comes later
    {"frame": None},
    {"roles": ("visitor", "guest")},                    # not sorted
    {"roles": ("guest", "guest")},
    {"roles": ("owner",)},
    {"roles": ["guest"]},
    {"registry": "6"},
    {"registry": "six"},
    {"registry": 6.0},
    {"rules": 0},
    {"rules": "1"},
    {"rules": True},
    {"rules": 1.0},
    {"place": None},
    {"place": Founding(maker=ALICE, name="Hall")},
])
def test_a_malformed_record_is_refused(change: dict[str, object]) -> None:
    founding = dataclasses.replace(HALL, **change)  # type: ignore[arg-type]
    with pytest.raises(PlaceError):
        founding.validate()
    with pytest.raises(PlaceError):
        founding.channel_id()


def test_the_record_goes_to_json_and_back() -> None:
    for founding in (HALL, YARD):
        spelt = json.loads(json.dumps(founding.to_json()))
        assert PlaceFounding.from_json(spelt) == founding
        assert PlaceFounding.from_json(spelt).channel_id() == founding.channel_id()


@pytest.mark.parametrize("change", [
    {"roles": "guest"},
    {"roles": [1]},
    {"place": {"maker": ALICE}},
    {"place": "hall"},
    {"owner": 7},
    {"extra": 1},
])
def test_json_from_a_stranger_is_checked(change: dict[str, object]) -> None:
    with pytest.raises(PlaceError):
        PlaceFounding.from_json({**HALL.to_json(), **change})
    with pytest.raises(PlaceError):
        PlaceFounding.from_json([HALL.to_json()])


def test_a_place_under_rules_this_reader_does_not_know_is_not_readable() -> None:
    assert HALL.readable()
    later = dataclasses.replace(HALL, rules=RULES + 1)
    later.validate()                     # well formed, and not for this reader
    assert not later.readable()


def test_a_place_written_for_another_major_registry_is_not_readable() -> None:
    major = int(REGISTRY_VERSION.split(".")[0])
    assert HALL.readable()
    assert dataclasses.replace(HALL, registry=f"{major}.99").readable()
    assert not dataclasses.replace(HALL, registry=f"{major + 1}.0").readable()
    assert not dataclasses.replace(HALL, registry=f"{major - 1}.0").readable()


def test_a_position_is_exact_ranges_in_the_places_frame() -> None:
    assert HALL.position({"north": "0m..1m", "east": "100cm..2m"}) == (
        ("east", "1m..2m"), ("north", "..1m"),
    )
    # equal ranges have one spelling, whatever the author wrote
    assert HALL.position({"east": "0.5m..2.50m"}) == HALL.position({"east": "50cm..5/2m"})
    assert HALL.position({"up": "-1m..-0.5m"}) == (("up", "-1m..-1/2m"),)


@pytest.mark.parametrize("at", [
    {},
    None,
    "east",
    [("east", "1m..2m")],
    {"west": "1m..2m"},                  # not an axis
    {"east": "1m"},                      # a point
    {"east": "2m..1m"},                  # empty
    {"east": "1m..2s"},                  # not a length
    {"east": "1..2"},                    # no unit
    {"east": "1/0m..2m"},
    {"east": "1m..2m) north(0m..1m"},
    {"east": " 1m..2m"},
    {"east": 1.5},
    {"east": None},
    {"east": "1" * 65 + "m.."},
])
def test_a_malformed_position_is_refused(at: object) -> None:
    with pytest.raises(PositionError):
        HALL.position(at)


def test_a_place_without_a_frame_takes_no_position() -> None:
    with pytest.raises(PositionError):
        YARD.position({"east": "1m..2m"})


def test_ranges_are_read_exactly() -> None:
    """No floating-point numbers (section 4.4): a tenth is a tenth."""
    assert canonical_range("east", "0.1m..0.3m") == "1/10m..3/10m"
    assert canonical_range("east", "1km..2km") == "1000m..2000m"
