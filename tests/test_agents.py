"""A place's store served to AI agents through OntoDAG's MCP tools (D18)."""

import io
import json

from cast import ALICE, ALICE_KEY, BENCH, BOB, HALL, KETTLE, KITCHEN
from test_two_rooms import HALL_DOOR, house

from swarmverse import events
from swarmverse.agents import Server, record
from swarmverse.cli import main
from swarmverse.filing import file
from swarmverse.place import PlaceFounding

HALL_NODE, KITCHEN_NODE = HALL.place.node(), KITCHEN.place.node()


def served():  # type: ignore[no-untyped-def]
    scene = house()
    return scene, Server(lambda: file([scene.replay(HALL), scene.replay(KITCHEN)]), "house")


def ask(server, method: str, **params):  # type: ignore[no-untyped-def]
    answer = server.handle({"jsonrpc": "2.0", "id": 7, "method": method, "params": params})
    assert answer["id"] == 7 and "error" not in answer, answer
    return answer["result"]


def tool(server, name: str, **arguments):  # type: ignore[no-untyped-def]
    result = ask(server, "tools/call", name=name, arguments=arguments)
    assert result["isError"] is False, result
    return json.loads(result["content"][0]["text"])


def test_an_agent_is_offered_ontodags_tools_and_one_more() -> None:
    _, server = served()
    assert ask(server, "initialize")["capabilities"] == {"tools": {}}
    names = [spec["name"] for spec in ask(server, "tools/list")["tools"]]
    assert names == ["about", "query", "is_below", "overlapping", "overlaps", "meet",
                     "describe", "canon", "record"]


def test_an_agent_asks_what_is_in_a_place_and_whose_it_is() -> None:
    scene, server = served()
    root = file([scene.replay(HALL), scene.replay(KITCHEN)]).root
    inside = tool(server, "query", terms=[f"in({HALL_NODE})"])
    assert inside["items"] == [BOB.node(), HALL_DOOR.node(), KETTLE.node()]
    assert inside["root"] == root                    # every answer cites its root
    bobs = tool(server, "query", terms=[f"in({HALL_NODE})", f"of({BOB.node()})"])
    assert bobs["items"] == [KETTLE.node()]
    assert tool(server, "query", terms=["place"])["items"] == [HALL_NODE, KITCHEN_NODE]
    assert tool(server, "is_below", sub=HALL_DOOR.node(),
                sup=f"of({ALICE.node()})")["result"] is True
    assert tool(server, "about")["store"] == "house"


def test_an_agent_asks_by_position_in_the_frame_of_a_room() -> None:
    _, server = served()
    near = tool(server, "query", terms=[f"frame({HALL_NODE})", "east(0m..3m)"])
    assert near["items"] == [BOB.node(), KETTLE.node()]
    assert near["terms"] == [f"frame({HALL_NODE})", "east(..3m)"]     # the canonical echo
    door = tool(server, "describe", term=HALL_DOOR.node())
    assert {"door", "east(49/10m..5m)", f"to({KITCHEN_NODE})"} <= set(door["parents"])


def test_an_agent_follows_a_door() -> None:
    """From the store alone: the doors of the hall, where one leads, and the
    channel of the place it leads to."""
    _, server = served()
    (door,) = tool(server, "query", terms=["door", f"in({HALL_NODE})"])["items"]
    kept = tool(server, "record", entity=door)
    assert kept["record"]["name"] == "hall-door" and kept["record"]["key"] is None
    assert PlaceFounding.from_json(kept["record"]["to"]) == KITCHEN
    assert kept["to_channel"] == KITCHEN.channel_id()
    hall = tool(server, "record", entity=HALL_NODE)
    assert hall["record"]["channel"] == HALL.channel_id()
    assert hall["record"]["frame"] == "local" and "to_channel" not in hall


def test_the_server_follows_the_world() -> None:
    scene, server = served()
    before = tool(server, "query", terms=[f"in({HALL_NODE})"])
    scene.write(ALICE_KEY, HALL, events.make(BENCH, owner=ALICE.entity_id()))
    scene.write(ALICE_KEY, HALL, events.move(BENCH.entity_id(), at={"east": "2m..3m"}))
    after = tool(server, "query", terms=[f"in({HALL_NODE})"])
    assert BENCH.node() in after["items"] and BENCH.node() not in before["items"]
    assert after["root"] != before["root"]


def test_the_server_only_reads() -> None:
    _, server = served()
    for name in ("put", "write", "remove", "delete"):
        result = ask(server, "tools/call", name=name, arguments={"name": "x"})
        said = result["content"][0]["text"]
        assert result["isError"] is True and ("read-only" in said or "unknown tool" in said)
    assert tool(server, "about")["notes"].startswith("read-only")


def test_mistakes_are_answered_and_the_server_goes_on() -> None:
    _, server = served()
    for arguments in ({}, {"entity": 7}, {"entity": "nobody.00"}, None, []):
        result = ask(server, "tools/call", name="record", arguments=arguments)
        assert result["isError"] is True and result["content"][0]["text"]
    assert server.handle(["not", "a", "message"])["error"]["code"] == -32600
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert tool(server, "query", terms=["door"])["count"] == 2


def test_record_names_the_root_it_was_read_from() -> None:
    scene = house()
    filed = file([scene.replay(HALL)])
    assert record(filed, HALL_DOOR.node())["root"] == filed.root


def test_the_server_speaks_over_a_pipe() -> None:
    _, server = served()
    lines = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "query", "arguments": {"terms": ["door"]}}},
    ]
    out = io.StringIO()
    server.serve(stdin=io.StringIO("".join(json.dumps(line) + "\n" for line in lines)),
                 stdout=out)
    answers = [json.loads(line) for line in out.getvalue().splitlines()]
    assert [answer["id"] for answer in answers] == [1, 2]
    assert json.loads(answers[1]["result"]["content"][0]["text"])["count"] == 2


def test_the_command_line_serves_a_place(tmp_path, capsys, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    home = ["--home", str(tmp_path)]
    for line in ("person alice", "place hall --as alice", "thing bench --as alice",
                 "put bench hall --at east=1m..2m --as alice"):
        assert main([*home, *line.split()]) == 0
    capsys.readouterr()
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "query", "arguments": {"terms": ["entity"]}}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(call) + "\n"))
    assert main([*home, "serve", "hall"]) == 0
    (line,) = capsys.readouterr().out.splitlines()
    names = [item.split(".")[0] for item in
             json.loads(json.loads(line)["result"]["content"][0]["text"])["items"]]
    assert names == ["alice", "bench", "hall"]
    assert main([*home, "serve", "attic"]) == 1
