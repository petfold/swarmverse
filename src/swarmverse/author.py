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

from .events import ACCEPT, REMOVE, Op, encode
from .place import PlaceFounding
from .replay import newest_read, replay

# The most events that one event points at beyond its author's own, unless
# those who matter in the place take more: strangers fill what room is left.
MAX_REFS = 32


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
        log is a chain. Pass what the author has read of the place in
        `seen`; an event counts as later than everything it points at.

        Of each one who matters in the place, it points at the newest event
        whose whole past is in `seen`, whether the rules took that event or
        refused it (`newest_read`). So what its author has read of them is
        in its past, whatever strangers sign around it.

        Of the strangers' events it points at the newest that count and
        that no other such event points at, as far as there is room. It
        points at no stranger's event that does not count. Otherwise
        strangers' events, which not every reader holds, would settle where
        an honest event falls in the order, and could swell it without
        limit.

        A removal of one who acts also points at the newest event of the
        key it removes whose whole past is in `seen`, taken or refused,
        though that key may be a stranger's. The number that the removal
        names is then never above what the removal has in its past.

        It points at no event whose past is not all in `seen`, not even at
        the request that it says yes to. Such a yes does not count, and
        the author's log stays one whose whole past can be read."""
        return self.keep(self.draft(place, op, seen))

    def draft(self, place: PlaceFounding, op: Op, seen: Iterable[Envelope] = ()) -> Envelope:
        """Sign `op` as `write` does and return the event without storing it.
        A caller can replay the place with the draft to see whether it would
        count, and then `keep` it or drop it."""
        mine = self.events(place)
        refs = {env.event_hash() for env in mine[-1:]}
        others = [env for env in seen if env.channel == place.channel_id()]
        state = replay(place, [*others, *mine])
        named = op.get("entity")
        # A removal names the last event of a key that its author accepts,
        # so it comes after all that the author has read of that key, though
        # the key may not matter in the place.
        removed: set[str] = set()
        if op.get("op") == REMOVE and isinstance(named, str) and named in state.known:
            removed = {key for key in [state.known[named].founding.key] if key is not None}
        # What the author has read of everyone who matters in the place,
        # and the newest of the strangers' as far as there is room:
        # strangers are many and cheap.
        chosen = newest_read(state, [*others, *mine], but=self.address, also=removed)
        matter = state.those_who_matter() | removed
        strangers = [event for event, author in state.heads
                     if author != self.address and author not in matter]
        chosen += strangers[len(strangers) - max(0, MAX_REFS - len(chosen)):]
        ask = op.get("ask")
        if op.get("op") == ACCEPT and isinstance(ask, str) and ask in state.whole:
            # A yes comes after its request. Not if the request's own past
            # was not read: the yes would carry an unread event into its
            # author's log, and no later event of that log would be sure.
            chosen.append(ask)
        if isinstance(named, str) and state.made.get(named) in state.whole:
            # A word about an entity comes after its making. Not if the
            # making's own past was not read: the word would be unsure too.
            chosen.append(state.made[named])
        refs.update(chosen)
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
