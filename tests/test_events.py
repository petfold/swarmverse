"""The events of a place: their shape, and their one spelling."""

import json

import pytest
from cast import ALICE, BENCH, HALL
from hypothesis import given
from hypothesis import strategies as st

from swarmverse import events
from swarmverse.events import EventError, encode, parse

BENCH_ID = BENCH.entity_id()
ALICE_ID = ALICE.entity_id()
A_HASH = "ab" * 32

EVERY_KIND = [
    events.make(BENCH, owner=ALICE_ID),
    events.make(ALICE),
    events.ask(BENCH_ID, at={"east": "1m..2m", "north": "0m..1m"}),
    events.ask(ALICE_ID),
    events.accept(A_HASH, role="guest"),
    events.accept(A_HASH),
    events.move(BENCH_ID, at={"east": "3m..4m"}),
    events.move(BENCH_ID),
    events.leave(BENCH_ID),
    events.remove(ALICE_ID, last=7),
    events.remove(BENCH_ID),
    events.give(ALICE_ID, "steward"),
    events.withdraw(ALICE_ID),
    events.destroy(BENCH_ID),
    events.link(BENCH_ID, HALL),
    events.link(BENCH_ID, None),
]


def test_the_kinds_of_event_are_ten() -> None:
    assert sorted(events.FIELDS) == [
        "accept", "ask", "destroy", "give", "leave", "link", "make", "move", "remove",
        "withdraw",
    ]
    assert {op["op"] for op in EVERY_KIND} == set(events.FIELDS)


@pytest.mark.parametrize("op", EVERY_KIND, ids=lambda op: op["op"])
def test_an_event_survives_its_bytes(op: events.Op) -> None:
    assert parse(encode(op)) == op


def test_the_bytes_are_canonical_json() -> None:
    op = events.move(BENCH_ID, at={"north": "0m..1m", "east": "1m..2m"})
    assert encode(op) == (
        b'{"at":{"east":"1m..2m","north":"0m..1m"},"entity":"' + BENCH_ID.encode()
        + b'","op":"move"}'
    )


def test_a_make_event_carries_the_founding_record() -> None:
    op = parse(encode(events.make(BENCH, owner=ALICE_ID)))
    assert op is not None
    assert events.founding_of(op) == BENCH
    assert events.founding_of(op).entity_id() == BENCH_ID
    assert op["owner"] == ALICE_ID


@pytest.mark.parametrize("respelt", [
    lambda raw: raw.replace(b":", b": ", 1),                     # a space
    lambda raw: raw + b"\n",
    lambda raw: b" " + raw,
    lambda raw: json.dumps(json.loads(raw)).encode(),            # Python's default spelling
    lambda raw: json.dumps(dict(reversed(json.loads(raw).items())),
                           separators=(",", ":")).encode(),      # not sorted
    lambda raw: raw.replace(b'"op":"move"', b'"op":"move","op":"move"'),       # a field twice
    lambda raw: raw.replace(b'"op"', b'"\\u006fp"'),             # an escaped letter
])
def test_only_the_one_spelling_is_read(respelt) -> None:  # type: ignore[no-untyped-def]
    raw = encode(events.move(BENCH_ID, at={"north": "0m..1m", "east": "1m..2m"}))
    assert parse(raw) is not None
    assert respelt(raw) != raw and parse(respelt(raw)) is None


@pytest.mark.parametrize("inline", [
    b"",
    b"null",
    b"[]",
    b'"move"',
    b"{}",
    b'{"op":7}',
    b'{"op":"dance"}',                                   # a kind this version does not know
    b'{"entity":"' + BENCH_ID.encode() + b'","op":"leave","why":"tired"}',
    b'{"op":"leave"}',
    b'{"entity":"bench","op":"leave"}',
    b'{"entity":"' + BENCH_ID.upper().encode() + b'","op":"leave"}',
    b'{"entity":"' + BENCH_ID.encode() + b'","last":1.0,"op":"remove"}',
    b'{"entity":"' + BENCH_ID.encode() + b'","last":true,"op":"remove"}',
    b'{"entity":"' + BENCH_ID.encode() + b'","last":-1,"op":"remove"}',
    b'{"entity":"' + BENCH_ID.encode() + b'","last":NaN,"op":"remove"}',
    b'{"entity":"' + BENCH_ID.encode() + b'","op":"give","role":"owner"}',
    b'{"entity":"' + BENCH_ID.encode() + b'","op":"give","role":null}',
    b'{"at":{},"entity":"' + BENCH_ID.encode() + b'","op":"move"}',
    b'{"at":{"east":1},"entity":"' + BENCH_ID.encode() + b'","op":"move"}',
    b'{"at":[["east","1m..2m"]],"entity":"' + BENCH_ID.encode() + b'","op":"move"}',
    b'{"at":{"east":"' + b"1" * 65 + b'"},"entity":"' + BENCH_ID.encode() + b'","op":"move"}',
    b'{"founding":{"maker":"x"},"op":"make","owner":null}',
    b'{"ask":"' + A_HASH.encode() + b'","op":"accept","role":"king"}',
    b"\xff\xfe",
    b"[" * 1500,
    b'{"op":"leave","entity":"\\ud800"}',
    b'{"entity":"' + BENCH_ID.encode() + b'","op":"leave"}' + b" " * 3000,
])
def test_bytes_that_spell_no_event_are_none(inline: bytes) -> None:
    assert parse(inline) is None


def test_what_is_not_bytes_is_none() -> None:
    assert parse(None) is None
    assert parse('{"op":"leave"}') is None
    assert parse(events.leave(BENCH_ID)) is None


@pytest.mark.parametrize("build", [
    lambda: events.ask("bench"),
    lambda: events.move(BENCH_ID, at={}),
    lambda: events.give(ALICE_ID, "owner"),
    lambda: events.remove(ALICE_ID, last=-1),
    lambda: events.accept("not a hash"),
    lambda: events.make(BENCH, owner="alice"),
    lambda: encode({"op": "dance"}),
    lambda: encode({"op": "leave", "entity": BENCH_ID, "why": "tired"}),
])
def test_a_malformed_event_cannot_be_built(build) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(EventError):
        build()


@given(st.binary(max_size=300))
def test_parse_never_raises(inline: bytes) -> None:
    op = parse(inline)
    assert op is None or encode(op) == inline


@given(st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats() | st.text(max_size=8),
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(st.text(max_size=8), inner,
                                                                max_size=3),
    max_leaves=8,
))
def test_parse_never_raises_on_json(value: object) -> None:
    try:
        inline = json.dumps(value, sort_keys=True, separators=(",", ":"),
                            ensure_ascii=False).encode("utf-8", "surrogatepass")
    except ValueError:
        return
    op = parse(inline)
    assert op is None or op == value


def test_a_link_carries_the_founding_record_of_the_place_it_leads_to() -> None:
    op = parse(encode(events.link(BENCH_ID, HALL)))
    assert op is not None and events.place_of(op) == HALL
    assert events.place_of(events.link(BENCH_ID, None)) is None


@pytest.mark.parametrize("to", [
    {}, "hall", 7, {"place": {}}, {**HALL.to_json(), "rules": "1"},
    {**HALL.to_json(), "frame": "moon"}, {**HALL.to_json(), "extra": 1},
])
def test_a_link_to_no_founding_record_is_no_event(to: object) -> None:
    with pytest.raises(EventError):
        encode({"op": "link", "entity": BENCH_ID, "to": to})
    spelt = json.dumps({"entity": BENCH_ID, "op": "link", "to": to},
                       separators=(",", ":"), sort_keys=True).encode()
    assert parse(spelt) is None

