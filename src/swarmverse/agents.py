"""A place's store for AI agents, through OntoDAG's MCP tools (docs/DESIGN.md,
decision D18 and section 7.10).

People come in through the command line and agents through MCP, and both
see the same thing: the present facts of one or more places, filed in an
OntoDAG store. OntoDAG already has a read-only set of MCP tools for a store
(query, describe, is_below and others), and every answer cites the root of
the store it was read from. This module hands those tools the store that
`file` builds, and adds one tool of its own, `record`.

The server speaks MCP over standard input and output, as OntoDAG's own
does. Before each message it files the places again, so an agent reads the
world as it stands, and the root in the answer says which state that was.

Started with a signer, the server has one more tool, `act`: the commands of
the command line, signed with that key. The rules of each place decide
whether what the agent does counts, as they do for a person."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from typing import Any

from ontodag.mcp import AgentSurface, MCPServer

from .filing import Filed
from .place import PlaceFounding
from .world import WorldError

RECORD = {
    "name": "record",
    "description": (
        "The founding record of an entity in a swarmverse store: who made it, its name, "
        "its key if it acts, and what it can do. For a place it also gives the channel "
        "of the place, its frame, roles and rules. For a door it gives `to`, the founding "
        "record of the place the door leads to, and `to_channel`, that place's channel. "
        "Name the entity as query and describe spell it: its name, a dot and its id."),
    "inputSchema": {
        "type": "object", "required": ["entity"],
        "properties": {"entity": {"type": "string"}},
    },
}


ACT: dict[str, Any] = {
    "name": "act",
    "description": (
        "Do one thing in the world, signed with this server's key. The command is one of "
        "swarmverse's, as a list of words: [\"put\", \"kettle\", \"hall\", \"--at\", "
        "\"east=3m..3.5m\"]. Entities and places go by their short names (kettle, hall), "
        "not by ids. Commands: thing NAME; place NAME [--frame local|earth|none]; "
        "put ENTITY PLACE [--at POSITION]; ask PLACE [ENTITY] [--at POSITION]; "
        "accept PLACE ENTITY [--role visitor|guest|steward]; give PLACE ENTITY ROLE; "
        "withdraw PLACE ENTITY; leave PLACE [ENTITY]; remove PLACE ENTITY; "
        "destroy PLACE ENTITY; door PLACE THING --to PLACE; door PLACE THING --shut; "
        "go DOOR [--with THING ...]; look PLACE; log PLACE; where ENTITY. "
        "A position reads east=1m..2m,north=0m..1m in a place measured in metres and "
        "geo=47.49..47.50,19.03..19.05 in one over the Earth. The answer says what was "
        "done and gives the root afterwards; if the place's rules refuse the event, the "
        "answer says why and nothing is written."),
    "inputSchema": {
        "type": "object", "required": ["command"],
        "properties": {"command": {"type": "array", "items": {"type": "string"},
                                   "minItems": 1}},
    },
}


class _Store:
    """What OntoDAG's agent surface asks of a store: a name and the store."""

    def __init__(self, filed: Filed, name: str) -> None:
        self._filed, self._name = filed, name

    def describe(self) -> str:
        return self._name

    def load(self) -> Any:
        return self._filed.dag


def surface(filed: Filed, name: str = "swarmverse") -> Any:
    """OntoDAG's read-only agent surface over `filed`. `name` is what the
    store is called in the surface's answers."""
    return AgentSurface(name, backend=_Store(filed, name))


def record(filed: Filed, entity: str) -> dict[str, Any]:
    """What the store keeps with `entity`, which is named as the store names
    it. Raises ValueError if the store files no such entity."""
    if entity not in filed.nodes.values():
        raise ValueError(f"this store files no entity called {entity!r}; "
                         f"`query` with the term entity lists them all")
    kept: dict[str, Any] = dict(filed.dag.nodes[entity].metadata)
    answer: dict[str, Any] = {"entity": entity, "record": kept, "root": filed.root}
    if "to" in kept:
        answer["to_channel"] = PlaceFounding.from_json(kept["to"]).channel_id()
    return answer


class Server(MCPServer):  # type: ignore[misc]
    """An MCP server over the places that `read` files. `read` is called
    before every message, and the tools answer from what it returns, so the
    server follows the world as events arrive.

    Without `act` the server only reads. With it, the tool `act` hands a
    command to `act`, which runs it as `who` and returns what it says, or
    raises WorldError or ValueError with the reason it was not done."""

    def __init__(self, read: Callable[[], Filed], name: str = "swarmverse",
                 act: Callable[[Sequence[str]], str] | None = None,
                 who: str | None = None) -> None:
        self._read, self._name, self._act, self._who = read, name, act, who
        self._filed = read()
        super().__init__(surface(self._filed, name))

    def handle(self, message: Any) -> Any:
        filed = self._read()
        if filed.root != self._filed.root:
            self._filed = filed
            self.surface = surface(filed, self._name)
        if not isinstance(message, dict) or message.get("id") is None:
            return super().handle(message)
        params = message.get("params")
        if message.get("method") == "tools/list":
            answer = super().handle(message)
            own = [RECORD] if self._act is None else [RECORD, self._act_tool()]
            if isinstance(answer, dict) and "result" in answer:   # not for a refused request
                answer["result"]["tools"] = [*answer["result"]["tools"], *own]
            return answer
        if message.get("method") == "tools/call" and isinstance(params, dict):
            if params.get("name") == RECORD["name"]:
                return self._result(message["id"], self._record(params.get("arguments")))
            if params.get("name") == ACT["name"] and self._act is not None:
                return self._result(message["id"], self._acted(params.get("arguments")))
        return super().handle(message)

    def _act_tool(self) -> dict[str, Any]:
        signer = f" This server signs as {self._who}." if self._who else ""
        return {**ACT, "description": ACT["description"] + signer}

    def _acted(self, arguments: Any) -> dict[str, Any]:
        assert self._act is not None
        try:
            command = arguments.get("command") if isinstance(arguments, dict) else None
            if not isinstance(command, list):
                raise ValueError("act takes one argument, command: a list of words")
            said = self._act(command)
        except (ValueError, WorldError) as exc:
            return {"content": [{"type": "text", "text": f"not done: {exc}"}], "isError": True}
        self._filed = self._read()
        self.surface = surface(self._filed, self._name)
        answer = {"said": said, "root": self._filed.root}
        return {"content": [{"type": "text", "text": json.dumps(answer, sort_keys=True)}],
                "structuredContent": answer, "isError": False}

    def _record(self, arguments: Any) -> dict[str, Any]:
        try:
            if not isinstance(arguments, dict) or not isinstance(arguments.get("entity"), str):
                raise ValueError("record takes one argument, entity: a name such as "
                                 "bench.5d6f..., as query and describe spell it")
            answer = record(self._filed, arguments["entity"])
        except ValueError as exc:
            return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        return {"content": [{"type": "text", "text": json.dumps(answer, sort_keys=True)}],
                "structuredContent": answer, "isError": False}
