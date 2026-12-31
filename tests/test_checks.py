"""The four scripts in checks/, run as tests.

Each script prints what the libraries under the world do today, and
docs/DESIGN.md cites the results. These tests run the scripts and hold the
results the design leans on. A failure here means that a library changed,
and that the section named in the test needs another look."""

import ast
import runpy
from pathlib import Path
from typing import Any

import pytest

CHECKS = Path(__file__).resolve().parent.parent / "checks"


class Output:
    """What one script printed: the plain lines, and the attempts by label."""

    def __init__(self, text: str) -> None:
        self.lines = text.splitlines()
        self.attempts: dict[str, tuple[str, object]] = {}
        for line in self.lines:
            status = line[:8].strip()
            if status not in ("OK", "REFUSED"):
                continue
            label, _, tail = line[8:].partition(" -> ")
            if status == "OK":
                self.attempts[label] = (status, ast.literal_eval(tail))
            else:
                self.attempts[label] = (status, tail.split(":")[0])

    def ok(self, label: str) -> Any:
        status, value = self.attempts[label]
        assert status == "OK", f"{label}: refused with {value}"
        return value

    def refused(self, label: str) -> bool:
        return self.attempts[label][0] == "REFUSED"

    def after(self, prefix: str) -> str:
        """The rest of the one line that starts with `prefix`."""
        (line,) = [text for text in self.lines if text.startswith(prefix)]
        return line[len(prefix):].strip()


def run(name: str, capsys: pytest.CaptureFixture[str]) -> Output:
    runpy.run_path(str(CHECKS / f"{name}.py"), run_name="__main__")
    return Output(capsys.readouterr().out)


def test_space_as_ontodag_gives_it(capsys: pytest.CaptureFixture[str]) -> None:
    """docs/DESIGN.md, sections 4.1 and 4.3."""
    out = run("space_compat", capsys)
    # one thing cannot lie under two rectangles that do not overlap
    assert out.refused("put bench also under a rectangle 1 km away")
    out.ok("put bench also under a rectangle that contains the first")
    # `in` carries through: the kiosk in the square in Budapest is in Hungary
    assert "kiosk" in out.ok("get in(hungary)")
    # ... and OntoDAG lets a thing be in two unrelated places (the world adds the rule)
    out.ok("put kiosk also in(vienna) [unrelated place]")
    assert out.after("kiosk stored under:") == "['in(deak-square)', 'in(vienna)']"
    # a local frame in metres: the place must be named, or the rooms mix
    assert out.ok("get in(hall) east(0m..5m) north(-5m..0m)") == ["lamp"]
    assert out.ok("get east(0m..5m) north(-5m..0m)  [no place named]") == ["crate", "lamp"]
    assert out.refused("put lamp also at east(7m..8m) [disjoint on the same axis]")
    # another body is another head of the rectangle kind
    assert "base" in out.ok("get moon(0..1,23..24)")
    # the `±` of a position takes the Earth's size on every body (section 11)
    out.ok("put base2 under moon(0.65,23.45±500m)  [± on another body]")
    assert out.after("base2 stored under:") == (
        "['moon(0.645503..0.654497,23.445503..23.454497)']"
    )
    # place and month in one question
    assert out.ok("get geo(47.49..47.50,19.03..19.05) time(2026-12)") == ["stall"]


def test_ownership_written_like_containment(capsys: pytest.CaptureFixture[str]) -> None:
    """docs/DESIGN.md, section 6.3."""
    out = run("ownership", capsys)
    out.ok("declare `owned-by` as a transitive relation, like `in`")
    assert out.ok("everything of Alice's, through her agent too: get owned-by(alice)") == [
        "bench", "helper", "lamp", "owned-by(helper)", "room",
    ]
    assert out.ok("what in Alice's room is not hers: get in(room) owned-by(bob)") == ["kettle"]
    assert out.ok("is the bench Alice's in the end? is_below(bench, owned-by(alice))") is True
    assert out.ok("is the kettle Alice's? is_below(kettle, owned-by(alice))") is False
    assert out.refused("ownership in a circle is refused: put alice under owned-by(helper)")
    # OntoDAG takes two owners for one thing (the world adds "at most one")
    out.ok("a thing with two unrelated owners: put lamp under owned-by(bob)")
    assert out.after("lamp is filed under:") == (
        "['in(room)', 'owned-by(alice)', 'owned-by(bob)']")


def test_three_separate_facts_about_an_entity(capsys: pytest.CaptureFixture[str]) -> None:
    """docs/DESIGN.md, sections 5.1 and 5.6: the eight combinations."""
    out = run("capacities", capsys)
    table = {
        line.split()[0]: tuple(word == "True" for word in line.split()[1:])
        for line in out.lines[1:9]
    }
    assert table == {                    # (acts, may own, has an owner)
        "alice": (True, True, False),
        "helper": (True, True, True),
        "rex": (True, False, True),
        "stork": (True, False, False),
        "acme": (False, True, True),
        "club": (False, True, False),
        "bench": (False, False, True),
        "rock": (False, False, False),
    }
    assert out.ok("what acts and is Alice's: get acts owned-by(alice)") == ["helper", "rex"]
    assert out.ok("everything of Alice's, also through her company: get owned-by(alice)") == [
        "acme", "bench", "helper", "rex",
    ]
    # OntoDAG lets a bone be a dog's (the world adds "only what may own owns")
    out.ok("OntoDAG itself lets a thing be filed as an animal's: put bone under owned-by(rex)")


def test_the_stack_end_to_end_in_memory(capsys: pytest.CaptureFixture[str]) -> None:
    """docs/DESIGN.md, section 9: two logs, two readers, one root."""
    out = run("stack_in_memory", capsys)
    assert out.after("log of alice").endswith("3 events")
    assert out.after("log of bob").endswith("4 events")
    assert out.after("both readers merge the events into the same order:") == "True"
    root_a, root_b = out.after("root of reader A:"), out.after("root of reader B:")
    assert root_a == root_b and len(bytes.fromhex(root_a)) == 32
    assert out.after("the two roots are equal:") == "True"
    # Bob's kettle was removed by the owner, and Bob's move of Alice's lamp did not count
    facts = [line.split() for line in out.lines if line.startswith("  ")]
    assert facts == [
        ["bench", "of", "bob", "east", "6m..7m", "north", "0m..1m"],
        ["lamp", "of", "alice", "east", "0m..1m", "north", "0m..1m"],
    ]
    assert out.after("what of Bob's is in the square:") == "['bench']"
    assert out.after("what lies in the west of the square:") == "['lamp']"
    assert out.after("an event altered after signing still verifies:") == "False"
