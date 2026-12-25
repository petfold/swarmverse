"""swarmverse: a shared virtual world on Swarm, the state of the world first.

The design is in docs/DESIGN.md and the steps are in ROADMAP.md. The first
version runs in memory, with nothing on a network (decision D26)."""

from . import events
from .author import Author, collect
from .entity import VERBS, Founding, FoundingError, is_address, is_id
from .events import EventError
from .filing import Clash, Filed, file
from .place import ROLES, RULES, PlaceError, PlaceFounding, Position, PositionError
from .replay import Entity, Refusal, State, last_of, replay
from .world import Refused, World, WorldError

__version__ = "0.0.1"

__all__ = [
    "ROLES",
    "RULES",
    "VERBS",
    "Author",
    "Clash",
    "Entity",
    "EventError",
    "Filed",
    "Founding",
    "FoundingError",
    "PlaceError",
    "PlaceFounding",
    "Position",
    "PositionError",
    "Refusal",
    "Refused",
    "State",
    "World",
    "WorldError",
    "collect",
    "events",
    "file",
    "is_address",
    "is_id",
    "last_of",
    "replay",
]
