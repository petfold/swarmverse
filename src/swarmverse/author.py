"""An author: one key and the logs it keeps (docs/DESIGN.md, sections 7 and 9).

Each author appends signed events to a log of its own in every place it
acts in. The logs of one author live in one record store, which is the
author's own: it is what the author pays for on Swarm, and in the first
version it sits in memory."""

from __future__ import annotations

from collections.abc import Iterable

from recordstore import MemoryBytesStore, RecordStore
from swarmfs.signer import Signer
from ucomm.envelope import Envelope, EventKind
from ucomm.signing import address_of, sign_envelope
from ucomm.store import RecordStoreAuthorLog

from .events import Op, encode
from .place import PlaceFounding


class Author:
    """One key holder, writing. `store` is the record store that holds this
    author's logs; without one, a fresh store in memory is used."""

    def __init__(self, signer: Signer, store: RecordStore | None = None) -> None:
        self._signer = signer
        self.store = RecordStore(MemoryBytesStore()) if store is None else store
        address: str = address_of(signer)
        self.address = address

    def events(self, place: PlaceFounding) -> list[Envelope]:
        """This author's log in `place`, oldest first."""
        return list(RecordStoreAuthorLog(self.store, place.channel_id(), self.address))

    def write(self, place: PlaceFounding, op: Op, seen: Iterable[Envelope] = ()) -> Envelope:
        """Sign `op` as the next event of this author's log in `place`, store
        it, and return it.

        The event points at the author's previous event in the place, so the
        log is a chain, and at the newest of the events in `seen`: those that
        no other event in `seen` points at. Pass what the author has read of
        the place; an event counts as later than everything it points at."""
        return self.keep(self.draft(place, op, seen))

    def draft(self, place: PlaceFounding, op: Op, seen: Iterable[Envelope] = ()) -> Envelope:
        """Sign `op` as `write` does and return the event without storing it.
        A caller can replay the place with the draft to see whether it would
        count, and then `keep` it or drop it."""
        mine = self.events(place)
        refs = {env.event_hash() for env in mine[-1:]}
        others = [env for env in seen if env.channel == place.channel_id()]
        pointed_at = {ref for env in [*others, *mine] for ref in env.refs} | refs
        refs.update(env.event_hash() for env in others
                    if env.event_hash() not in pointed_at and env.author != self.address)
        env = Envelope(
            channel=place.channel_id(), author=self.address, seq=len(mine) + 1,
            kind=EventKind.CONTROL, refs=tuple(sorted(refs)), inline=encode(op),
        )
        signed: Envelope = sign_envelope(env, self._signer)
        return signed

    def keep(self, env: Envelope) -> Envelope:
        """Append a drafted event to this author's log and store it."""
        RecordStoreAuthorLog(self.store, env.channel, self.address).append(env)
        self.store.commit()
        return env


def collect(place: PlaceFounding, authors: Iterable[Author]) -> list[Envelope]:
    """Every event that the given authors wrote in `place`."""
    return [env for author in authors for env in author.events(place)]
