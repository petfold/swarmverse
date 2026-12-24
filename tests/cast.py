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

# Alice's hall: a room measured in metres.
HALL = PlaceFounding(place=Founding(maker=ALICE_ADDRESS, name="hall"),
                     owner=ALICE.entity_id(), frame="local")
