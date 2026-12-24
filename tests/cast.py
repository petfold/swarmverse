"""The cast of the tests: four key holders, and a few things and places."""

from swarmfs.signer import Signer
from ucomm.signing import address_of

from swarmverse.entity import Founding
from swarmverse.place import PlaceFounding

EVERYTHING = ("admit", "move", "own", "speak")


def key(byte: str) -> Signer:
    return Signer(bytes.fromhex(byte * 32))


ALICE_KEY, BOB_KEY, CAROL_KEY, MALLORY_KEY = key("11"), key("22"), key("33"), key("44")
ALICE_ADDRESS: str = address_of(ALICE_KEY)
BOB_ADDRESS: str = address_of(BOB_KEY)
CAROL_ADDRESS: str = address_of(CAROL_KEY)
MALLORY_ADDRESS: str = address_of(MALLORY_KEY)


def person(name: str, address: str) -> Founding:
    """A person: acts with a key of their own and can do everything."""
    return Founding(maker=address, name=name, key=address, can=EVERYTHING)


ALICE = person("alice", ALICE_ADDRESS)
BOB = person("bob", BOB_ADDRESS)
CAROL = person("carol", CAROL_ADDRESS)
MALLORY = person("mallory", MALLORY_ADDRESS)

BENCH = Founding(maker=ALICE_ADDRESS, name="bench")           # Alice's
LAMP = Founding(maker=ALICE_ADDRESS, name="lamp")             # Alice's
KETTLE = Founding(maker=BOB_ADDRESS, name="kettle")           # Bob's

# Alice's hall and Alice's kitchen: two rooms measured in metres.
HALL = PlaceFounding(place=Founding(maker=ALICE_ADDRESS, name="hall"),
                     owner=ALICE.entity_id(), frame="local")
KITCHEN = PlaceFounding(place=Founding(maker=ALICE_ADDRESS, name="kitchen"),
                        owner=ALICE.entity_id(), frame="local")


class Scene:
    """Authors writing into places. Unless told otherwise, each author has
    read every event written before its own."""

    def __init__(self) -> None:
        from swarmverse.author import Author

        self._author = Author
        self.authors: dict[str, object] = {}
        self.written: list = []

    def author(self, signer: Signer):  # type: ignore[no-untyped-def]
        address: str = address_of(signer)
        if address not in self.authors:
            self.authors[address] = self._author(signer)
        return self.authors[address]

    def write(self, signer: Signer, place: PlaceFounding, op: dict, seen=None):  # type: ignore[no-untyped-def]
        env = self.author(signer).write(place, op, self.written if seen is None else seen)
        self.written.append(env)
        return env

    def events(self, place: PlaceFounding) -> list:
        return [env for env in self.written if env.channel == place.channel_id()]

    def replay(self, place: PlaceFounding):  # type: ignore[no-untyped-def]
        from swarmverse.replay import replay

        return replay(place, self.events(place))


def founded(place: PlaceFounding = HALL) -> Scene:
    """A scene in which Alice has made herself known and founded `place`."""
    from swarmverse import events

    scene = Scene()
    scene.write(ALICE_KEY, place, events.make(ALICE))
    scene.write(ALICE_KEY, place, events.make(place.place, owner=ALICE.entity_id()))
    return scene
