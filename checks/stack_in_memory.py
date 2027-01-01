"""The planned stack end to end, in memory, with nothing on a network.

Two authors append signed events to their own logs in one ucomm channel.
Each log is a set of recordstore records over a MemoryBytesStore.  A reader
checks the signatures, merges the logs into one order (ucomm's
merge_causal), works out the present facts, and files them in an OntoDAG
store, which is a recordstore RecordStore too.  Two readers who collect the
events in different orders reach the same root.

This checks the plumbing only.  Of the world's rules it applies three: the
first to put a thing owns it, only the owner moves it, and only the owner of
the place removes it.  Asking to enter is left out.

Needs ucomm, recordstore and OntoDAG importable together
(pip install ucomm ontodag):  python checks/stack_in_memory.py
Results as of 24 December 2026 are in docs/DESIGN.md, section 9."""
import json
import random

from recordstore import MemoryBytesStore, RecordStore

from ontodag import prelude
from ontodag.eager import EagerOntoDAG
from ucomm import signing
from ucomm.envelope import (Envelope, EventKind, Genesis, MediaKind, Membership,
                            Ordering, Persistence, Privacy, WritePolicy)
from ucomm.log import merge_causal
from ucomm.signing import address_of, sign_envelope, verify_envelope
from ucomm.store import RecordStoreAuthorLog

if hasattr(signing, "Signer"):          # ucomm takes its keys from swarmfs's signer
    from swarmfs.signer import Signer as key_from_hex
else:                                   # ucomm 0.0.1 takes them from swarm-bee
    from bee.swarm.keys import PrivateKey
    key_from_hex = PrivateKey.from_hex

ALICE = key_from_hex("11" * 32)         # owns the square
BOB = key_from_hex("22" * 32)           # a guest
NAMES = {address_of(ALICE): "alice", address_of(BOB): "bob"}
OWNER = address_of(ALICE)

genesis = Genesis(membership=Membership.INVITE, media=(MediaKind.TEXT,),
                  persistence=Persistence.PERMANENT, privacy=Privacy.PUBLIC,
                  ordering=Ordering.CAUSAL_DAG, write_policy=WritePolicy.MEMBERS,
                  nonce="square-1")
CHANNEL = genesis.channel_id()

blobs = MemoryBytesStore()                             # one bytes store under every log
stores = {author: RecordStore(blobs) for author in NAMES}        # one record store per log
logs = {author: RecordStoreAuthorLog(stores[author], CHANNEL, author) for author in NAMES}
seqs = dict.fromkeys(NAMES, 0)


def say(key, op, refs=()):
    """Append one signed event to the author's own log; return its hash."""
    author = address_of(key)
    seqs[author] += 1
    env = Envelope(channel=CHANNEL, author=author, seq=seqs[author], kind=EventKind.CONTROL,
                   refs=tuple(refs), inline=json.dumps(op, sort_keys=True).encode())
    env = sign_envelope(env, key)
    logs[author].append(env)
    return env.event_hash()


e1 = say(ALICE, {"op": "put", "entity": "lamp", "east": "1m..2m", "north": "0m..1m"})
e2 = say(BOB, {"op": "put", "entity": "bench", "east": "3m..4m", "north": "0m..1m"}, [e1])
e3 = say(BOB, {"op": "put", "entity": "kettle", "east": "3m..3.5m", "north": "2m..2.5m"}, [e2])
e4 = say(BOB, {"op": "move", "entity": "bench", "east": "6m..7m", "north": "0m..1m"}, [e3])
# Alice had seen only e2 when she moved her lamp: concurrent with e3 and e4.
e5 = say(ALICE, {"op": "move", "entity": "lamp", "east": "0m..1m", "north": "0m..1m"}, [e2])
e6 = say(ALICE, {"op": "remove", "entity": "kettle"}, [e4, e5])
# Bob tries to move a lamp that is not his: signed and well formed, but it must not count.
e7 = say(BOB, {"op": "move", "entity": "lamp", "east": "9m..10m", "north": "0m..1m"}, [e6])
roots = {author: stores[author].commit() for author in NAMES}    # each log has a root of its own
print("channel:", CHANNEL[:16], "...")
for author, root in roots.items():
    print(f"log of {NAMES[author]:5} root {str(root)[:16]}...  {len(logs[author])} events")


def read_logs(authors):
    """Every author's events, read back from the stored logs in the given order of authors."""
    events = []
    for author in authors:
        events.extend(RecordStoreAuthorLog(RecordStore.at(roots[author], blobs), CHANNEL, author))
    return events


def replay(events):
    """The present facts of the place, from the merged order of the signed events."""
    facts = {}
    for env in merge_causal(e for e in events if verify_envelope(e)):
        op = json.loads(env.inline)
        who, entity = env.author, op["entity"]
        if op["op"] == "put" and entity not in facts:
            facts[entity] = {"of": who, "east": op["east"], "north": op["north"]}
        elif op["op"] == "move" and entity in facts and facts[entity]["of"] == who:
            facts[entity].update(east=op["east"], north=op["north"])
        elif op["op"] == "remove" and entity in facts and who == OWNER:
            del facts[entity]            # out of the place, and back in its owner's keeping
    return facts


def file_facts(facts, shuffle_seed=None):
    """File the present facts in a fresh OntoDAG store; return the store and its root."""
    dag = EagerOntoDAG(RecordStore(MemoryBytesStore()))
    prelude.apply(dag)
    dag.put("owned-by", ["transitive-dimension"])
    for axis in ("east", "north"):
        dag.put(axis, ["linear-dimension(length)", "signed-dimension"])
    dag.put("square", [])
    for name in NAMES.values():
        dag.put(name, [])
    items = list(facts.items())
    if shuffle_seed is not None:
        random.Random(shuffle_seed).shuffle(items)
    for entity, fact in items:
        dag.put(entity, ["in(square)", f"owned-by({NAMES[fact['of']]})",
                         f"east({fact['east']})", f"north({fact['north']})"])
    return dag, dag.commit()


def names(items):
    return sorted(i.name for i in items if "(" not in i.name)


alice, bob = address_of(ALICE), address_of(BOB)
events_a = read_logs([alice, bob])
events_b = list(reversed(read_logs([bob, alice])))           # the same events, another arrival order
order_a = [e.event_hash() for e in merge_causal(events_a)]
order_b = [e.event_hash() for e in merge_causal(events_b)]
print("both readers merge the events into the same order:", order_a == order_b)

facts_a, facts_b = replay(events_a), replay(events_b)
for entity, fact in sorted(facts_a.items()):
    print(f"  {entity:7} of {NAMES[fact['of']]:5} east {fact['east']:9} north {fact['north']}")
dag_a, root_a = file_facts(facts_a)
dag_b, root_b = file_facts(facts_b, shuffle_seed=7)          # filed in another order as well
print("root of reader A:", root_a)
print("root of reader B:", root_b)
print("the two roots are equal:", root_a == root_b)
print("what of Bob's is in the square:", names(dag_a.get(["in(square)", "owned-by(bob)"])))
print("what lies in the west of the square:", names(dag_a.get(["in(square)", "east(0m..2m)"])))

forged = events_a[0].__class__(**{**events_a[0].__dict__, "inline": b'{"op": "remove", "entity": "bench"}'})
print("an event altered after signing still verifies:", verify_envelope(forged))
