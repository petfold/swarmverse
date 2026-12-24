"""swarmverse: a shared virtual world on Swarm, the state of the world first.

The design is in docs/DESIGN.md and the steps are in ROADMAP.md. The first
version runs in memory, with nothing on a network (decision D26)."""

from .entity import VERBS, Founding, FoundingError, is_address, is_id
from .place import ROLES, PlaceError, PlaceFounding, Position, PositionError

__version__ = "0.0.1"

__all__ = [
    "ROLES",
    "VERBS",
    "Founding",
    "FoundingError",
    "PlaceError",
    "PlaceFounding",
    "Position",
    "PositionError",
    "is_address",
    "is_id",
]
