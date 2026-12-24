"""The founding record of an entity and its id (docs/DESIGN.md, section 5.5)."""

import dataclasses
import hashlib
import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from swarmverse.entity import VERBS, Founding, FoundingError, is_address, is_id

ALICE = "19e7e376e7c213b7e7e7e46cc70a5dd086daff2a"      # the address of the key 11...11
BOB = "1563915e194d8cfba1943570603f7606a3115508"        # the address of the key 22...22
PERSON = Founding(maker=ALICE, name="alice", key=ALICE, can=("admit", "move", "own", "speak"))
BENCH = Founding(maker=ALICE, name="bench")


def test_the_record_names_nothing_that_can_change() -> None:
    """Neither the owner nor the place is in the record, so neither is in the id."""
    assert [field.name for field in dataclasses.fields(Founding)] == [
        "maker", "name", "key", "can",
    ]


def test_the_id_is_the_hash_of_the_record_in_ucomms_encoding() -> None:
    """Pinned, because an id is hard to change later (section 4.4)."""
    bench = "5d6fe40b086ac6ed496cf0f93ec1504efa5afd6e059e8e7ec579f07ca607397f"
    person = "4606275a12459f63259cb8140bd85dc92624adf31af02482750c703edab70876"
    assert (BENCH.entity_id(), PERSON.entity_id()) == (bench, person)
    spelt = json.dumps(
        {"schema_version": 1, "val": {"can": [], "key": None, "maker": ALICE, "name": "bench"}},
        sort_keys=True, separators=(",", ":"),
    )
    assert BENCH.entity_id() == hashlib.sha256(spelt.encode()).hexdigest()
    assert is_id(BENCH.entity_id())


def test_every_field_is_part_of_the_id() -> None:
    others = [
        dataclasses.replace(PERSON, maker=BOB),
        dataclasses.replace(PERSON, name="alice-2"),
        dataclasses.replace(PERSON, key=BOB),
        dataclasses.replace(PERSON, can=("move", "own", "speak")),
    ]
    ids = {founding.entity_id() for founding in [PERSON, *others]}
    assert len(ids) == 5


def test_equal_records_are_one_entity() -> None:
    again = Founding(maker=ALICE, name="bench", key=None, can=())
    assert again == BENCH and again.entity_id() == BENCH.entity_id()


def test_an_entity_is_filed_under_its_name_and_its_id() -> None:
    assert BENCH.node() == "bench." + BENCH.entity_id()


def test_acting_and_owning_are_separate() -> None:
    """Section 5.1: a key makes an entity act; `own` lets it own."""
    company = Founding(maker=ALICE, name="acme", can=("own",))
    dog = Founding(maker=ALICE, name="rex", key=BOB, can=("move",))
    assert (PERSON.acts, PERSON.may_own) == (True, True)
    assert (dog.acts, dog.may_own) == (True, False)
    assert (company.acts, company.may_own) == (False, True)
    assert (BENCH.acts, BENCH.may_own) == (False, False)


@pytest.mark.parametrize("change", [
    {"maker": ALICE.upper()},
    {"maker": "0x" + ALICE},
    {"maker": ALICE[:-2]},
    {"maker": 7},
    {"name": ""},
    {"name": "Bench"},
    {"name": "9lives"},
    {"name": "bench."},
    {"name": "my bench"},
    {"name": "bench-"},
    {"name": "b" * 33},
    {"name": "in(hall)"},
    {"name": None},
    {"key": ALICE.upper()},
    {"key": ""},
    {"key": 0},
    {"can": ("speak", "move")},              # not sorted
    {"can": ("move", "move")},               # twice
    {"can": ("fly",)},                       # not a word of the list
    {"can": ["move"]},                       # a list, not a tuple
    {"can": "move"},
    {"can": (1,)},
])
def test_a_malformed_record_is_refused(change: dict[str, object]) -> None:
    founding = dataclasses.replace(PERSON, **change)  # type: ignore[arg-type]
    with pytest.raises(FoundingError):
        founding.validate()
    with pytest.raises(FoundingError):
        founding.entity_id()


@pytest.mark.parametrize("verb", [verb for verb in VERBS if verb != "own"])
def test_what_does_not_act_can_only_own(verb: str) -> None:
    with pytest.raises(FoundingError):
        Founding(maker=ALICE, name="statue", can=(verb,)).validate()
    Founding(maker=ALICE, name="acme", can=("own",)).validate()


def test_names_of_one_and_of_thirty_two_letters_are_taken() -> None:
    Founding(maker=ALICE, name="b").validate()
    Founding(maker=ALICE, name="b" * 32).validate()
    Founding(maker=ALICE, name="deak-square-2").validate()


def test_the_record_goes_to_json_and_back() -> None:
    for founding in (PERSON, BENCH):
        assert Founding.from_json(founding.to_json()) == founding
        assert Founding.from_json(json.loads(json.dumps(founding.to_json()))) == founding


@pytest.mark.parametrize("value", [
    None,
    [],
    "bench",
    {},
    {"maker": ALICE, "name": "bench", "key": None},                          # a field missing
    {"maker": ALICE, "name": "bench", "key": None, "can": [], "owner": ALICE},  # one more
    {"maker": ALICE, "name": "bench", "key": None, "can": "own"},
    {"maker": ALICE, "name": "bench", "key": None, "can": [["own"]]},
    {"maker": ALICE, "name": "bench", "key": None, "can": ["speak"]},
    {"maker": ALICE, "name": "bench", "key": True, "can": []},
    {"maker": [ALICE], "name": "bench", "key": None, "can": []},
])
def test_json_from_a_stranger_is_checked(value: object) -> None:
    with pytest.raises(FoundingError):
        Founding.from_json(value)


def test_addresses_and_ids_have_one_spelling() -> None:
    assert is_address(ALICE)
    for other in (ALICE.upper(), "0x" + ALICE, ALICE + "00", None, b"\x19" * 20):
        assert not is_address(other)
    an_id = BENCH.entity_id()
    assert is_id(an_id) and not is_id(an_id.upper()) and not is_id(an_id[:-1])
    assert not is_id(an_id + "\n") and not is_id(None)


ADDRESSES = st.binary(min_size=20, max_size=20).map(bytes.hex)
NAMES = st.from_regex(r"[a-z]([a-z0-9-]{0,30}[a-z0-9])?", fullmatch=True)
ACTING = st.builds(
    Founding, maker=ADDRESSES, name=NAMES, key=ADDRESSES,
    can=st.sets(st.sampled_from(VERBS)).map(lambda verbs: tuple(sorted(verbs))),
)
NOT_ACTING = st.builds(
    Founding, maker=ADDRESSES, name=NAMES, key=st.none(),
    can=st.sampled_from([(), ("own",)]),
)


@given(st.one_of(ACTING, NOT_ACTING))
def test_any_well_formed_record_survives_json(founding: Founding) -> None:
    founding.validate()
    back = Founding.from_json(json.loads(json.dumps(founding.to_json())))
    assert back == founding and back.entity_id() == founding.entity_id()


@given(st.one_of(ACTING, NOT_ACTING), st.one_of(ACTING, NOT_ACTING))
def test_two_records_share_an_id_only_if_they_are_equal(a: Founding, b: Founding) -> None:
    assert (a.entity_id() == b.entity_id()) == (a == b)
