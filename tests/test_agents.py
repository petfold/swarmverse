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
    bobs = tool(server, "query", terms=[f"in({HALL_NODE})", f"owned-by({BOB.node()})"])
    assert bobs["items"] == [KETTLE.node()]
    assert tool(server, "query", terms=["place"])["items"] == [HALL_NODE, KITCHEN_NODE]
    assert tool(server, "is_below", sub=HALL_DOOR.node(),
                sup=f"owned-by({ALICE.node()})")["result"] is True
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


# --- acting -------------------------------------------------------------------

def acting(tmp_path, who: str = "bob"):  # type: ignore[no-untyped-def]
    """A home with Alice's hall, Bob known, and a server that signs as `who`."""
    from swarmverse.cli import run_as
    from swarmverse.world import World

    for line in ("person alice", "person bob", "place hall --as alice",
                 "thing bench --as alice",
                 "put bench hall --at east=1m..2m,north=0m..1m --as alice"):
        assert main(["--home", str(tmp_path), *line.split()]) == 0, line
    return Server(lambda: World(tmp_path).filed("hall"), "hall",
                  act=lambda command: run_as(tmp_path, who, command), who=who)


def test_a_server_with_a_signer_offers_one_more_tool(tmp_path) -> None:  # type: ignore[no-untyped-def]
    server = acting(tmp_path)
    tools = {spec["name"]: spec for spec in ask(server, "tools/list")["tools"]}
    assert list(tools)[-2:] == ["record", "act"]
    assert "This server signs as bob." in tools["act"]["description"]
    assert tools["act"]["inputSchema"]["required"] == ["command"]


def test_an_agent_acts_under_the_rules_of_the_place(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Bob's agent asks to be let in, Alice says yes at her own keyboard, and
    the agent then brings Bob's kettle. Every answer gives the root after."""
    server = acting(tmp_path)
    before = tool(server, "about")["root"]
    asked = tool(server, "act", command=["ask", "hall"])
    assert asked == {"said": "bob asks to be let into hall", "root": before}
    yes = "accept hall bob --role guest --as alice"
    assert main(["--home", str(tmp_path), *yes.split()]) == 0
    tool(server, "act", command=["thing", "kettle"])
    put = tool(server, "act", command=["put", "kettle", "hall", "--at", "east=3m..3.5m"])
    assert put["said"] == "kettle is in hall at east 3m..3.5m" and put["root"] != before
    inside = tool(server, "query", terms=["in(%s)" % _node(tmp_path, "hall")])
    assert [item.split(".")[0] for item in inside["items"]] == ["bench", "bob", "kettle"]
    assert inside["root"] == put["root"]
    assert "kettle" in tool(server, "act", command=["look", "hall"])["said"]


def _node(home, name: str) -> str:  # type: ignore[no-untyped-def]
    from swarmverse.world import World

    return World(home).entity(name).node()


def test_what_the_rules_refuse_is_not_written(tmp_path) -> None:  # type: ignore[no-untyped-def]
    server = acting(tmp_path)
    before = tool(server, "about")["root"]
    for command, why in ((["remove", "hall", "alice"], "not done"),
                         (["put", "bench", "hall", "--at", "east=5m..6m"],
                          "does not act for this entity"),
                         (["accept", "hall", "alice"], "has not asked")):
        result = ask(server, "tools/call", name="act", arguments={"command": command})
        assert result["isError"] is True and why in result["content"][0]["text"], result
    assert tool(server, "about")["root"] == before


def test_an_agent_cannot_make_keys_write_files_or_sign_as_another(tmp_path) -> None:  # type: ignore[no-untyped-def]
    server = acting(tmp_path)
    out = tmp_path / "page.html"
    for command in (["person", "eve"], ["helper", "imp"], ["serve", "hall"],
                    ["page", "hall", "--out", str(out)],
                    ["porthole", "hall", "--out", str(out)],
                    ["leave", "hall", "--as", "alice"], ["leave", "hall", "--a", "alice"],
                    ["--home", "/tmp", "look", "hall"], ["look"], ["look", "hall", "--help"],
                    [], ["look", 7], "look hall"):
        result = ask(server, "tools/call", name="act", arguments={"command": command})
        assert result["isError"] is True, command
    assert not out.exists() and not (tmp_path / "keys" / "eve").exists()
    assert sorted(path.name for path in (tmp_path / "keys").iterdir()) == ["alice", "bob"]


def test_without_a_signer_the_server_has_no_such_tool(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from swarmverse.world import World

    acting(tmp_path)
    server = Server(lambda: World(tmp_path).filed("hall"), "hall")
    assert "act" not in [spec["name"] for spec in ask(server, "tools/list")["tools"]]
    result = ask(server, "tools/call", name="act", arguments={"command": ["look", "hall"]})
    assert result["isError"] is True and "unknown tool" in result["content"][0]["text"]


def test_the_command_line_serves_an_agent_that_acts(tmp_path, capsys, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    acting(tmp_path)
    capsys.readouterr()
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "act", "arguments": {"command": ["ask", "hall"]}}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(call) + "\n"))
    assert main(["--home", str(tmp_path), "serve", "hall", "--as", "bob"]) == 0
    (line,) = capsys.readouterr().out.splitlines()
    said = json.loads(json.loads(line)["result"]["content"][0]["text"])["said"]
    assert said == "bob asks to be let into hall"
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert main(["--home", str(tmp_path), "serve", "hall", "--as", "nobody"]) == 1


def test_an_agent_gets_no_signature_from_another_key_in_the_home(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """The home holds Alice's key and Bob's. An agent that signs as Bob
    asks for Alice's bench to be put in Bob's den. At a person's keyboard
    the command would have Alice's key make the bench known there. For
    the agent it does not: no event in the den is signed by Alice."""
    from ucomm.signing import address_of

    from swarmverse.world import World

    server = acting(tmp_path)
    assert main(["--home", str(tmp_path), *"place den --as bob".split()]) == 0
    alice = address_of(World(tmp_path).signer("alice"))
    for command in (["put", "bench", "den"], ["ask", "den", "bench"],
                    ["give", "den", "alice", "guest"]):
        result = ask(server, "tools/call", name="act", arguments={"command": command})
        assert result["isError"] is True, command
        assert "this home does not hold the maker's key" in result["content"][0]["text"]
    assert [env for env in World(tmp_path).events("den") if env.author == alice] == []
    said = tool(server, "act", command=["thing", "stool"])["said"]
    assert said.startswith("stool is bob's")


def test_a_malformed_request_for_the_tools_gets_an_error_and_not_a_fault() -> None:
    _, server = served()
    answer = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": []})
    assert answer["error"]["code"] == -32602 and "result" not in answer


def test_an_agent_that_may_act_can_ask_for_the_clashes(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """The store holds no clashes: where places disagree, neither claim is
    filed. `root` says them in words, and an agent may give it."""
    server = acting(tmp_path)
    said = tool(server, "act", command=["root", "hall"])["said"]
    assert len(said.splitlines()[0]) == 64 and "clash" not in said
