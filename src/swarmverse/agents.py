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
world as it stands, and the root in the answer says which state that was."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from ontodag.mcp import AgentSurface, MCPServer

from .filing import Filed
from .place import PlaceFounding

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
    server follows the world as events arrive. It only reads: an agent that
    wants to act signs events, as a person does."""

    def __init__(self, read: Callable[[], Filed], name: str = "swarmverse") -> None:
        self._read, self._name = read, name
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
            answer["result"]["tools"] = [*answer["result"]["tools"], RECORD]
            return answer
        if (message.get("method") == "tools/call" and isinstance(params, dict)
                and params.get("name") == RECORD["name"]):
            return self._result(message["id"], self._record(params.get("arguments")))
        return super().handle(message)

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
