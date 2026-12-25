"""A place as a world for porthole (docs/DESIGN.md, section 7.11). The
shape of the file is porthole's: metres, x east, y up, z south, and a box
is placed by the centre of its footprint."""

import json

from swarmverse.cli import main
from swarmverse.porthole import FLAT, porthole_world
from swarmverse.world import World

LINES = (
    "person alice", "place hall --as alice",
    "thing bench --as alice", "put bench hall --at east=1m..2m,north=0m..1m --as alice",
    "thing shelf --as alice",
    "put shelf hall --at east=4m..4.5m,north=2m..4m,up=1m..1.8m --as alice",
    "thing rug --as alice", "put rug hall --at east=0m..3m --as alice",
    "thing lamp --as alice", "put lamp hall --as alice",
    "put alice hall --at east=2m..2.5m,north=2m..2.5m,up=0m..1.7m --as alice",
)


def build(tmp_path, lines=LINES):  # type: ignore[no-untyped-def]
    for line in lines:
        assert main(["--home", str(tmp_path), *line.split()]) == 0, line
    return World(tmp_path)


def test_each_thing_with_an_east_and_a_north_range_becomes_a_box(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = build(tmp_path)
    made = porthole_world(world, "hall")
    boxes = {box["id"]: box for box in made["primitives"]}
    assert sorted(boxes) == ["alice", "bench", "shelf"]       # the rug and the lamp: no spot
    # East is x. North is up the page and z points south, so north is minus z.
    assert boxes["bench"]["position"] == [1.5, 0.0, -0.5]
    assert boxes["bench"]["size"] == [1.0, FLAT, 1.0]         # no height known: a footprint
    assert boxes["shelf"]["position"] == [4.25, 1.0, -3.0]    # y is the base height
    assert boxes["shelf"]["size"] == [0.5, 0.8, 2.0]
    assert boxes["alice"]["size"] == [0.5, 1.7, 0.5]
    assert boxes["alice"]["color"] != boxes["bench"]["color"]
    assert all(box["type"] == "box" for box in boxes.values())


def test_the_file_has_what_porthole_asks_for(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = build(tmp_path)
    made = porthole_world(world, "hall")
    assert made["frame"] == {"units": "metres", "up": "Y"}
    assert made["name"] == "hall" and world.filed("hall").root in made["attribution"]
    x, y, z = made["spawn"]["position"]
    assert y == 0 and made["spawn"]["heading"] == 0
    assert z > max(box["position"][2] + box["size"][2] / 2 for box in made["primitives"])
    assert 1.0 <= x <= 4.5                                    # in front of the things
    assert made["ground"]["size"] >= 20 and made["eyeHeight"] == 1.6
    assert made["objects"] == [] and made["rooms"] == []
    assert json.loads(json.dumps(made)) == made


def test_an_empty_room_is_a_world_too(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = build(tmp_path, ("person alice", "place hall --as alice"))
    made = porthole_world(world, "hall")
    assert made["primitives"] == [] and made["spawn"]["position"] == [0.0, 0, 4.0]


def test_the_command_writes_the_file_and_refuses_another_frame(tmp_path, capsys) -> None:  # type: ignore[no-untyped-def]
    world = build(tmp_path)
    home = ["--home", str(tmp_path)]
    capsys.readouterr()
    assert main([*home, "porthole", "hall"]) == 0
    assert json.loads(capsys.readouterr().out) == porthole_world(world, "hall")
    out = tmp_path / "world.json"
    assert main([*home, "porthole", "hall", "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == porthole_world(world, "hall")
    assert main([*home, *"place globe --frame earth --as alice".split()]) == 0
    capsys.readouterr()
    assert main([*home, "porthole", "globe"]) == 1
    assert "measured in metres" in capsys.readouterr().err
