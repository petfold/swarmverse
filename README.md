# swarmverse

A shared virtual world on [Swarm](https://www.ethswarm.org/), the
decentralised storage network: neutral, censorship resistant and run by no
single party. The work is about the state of the world itself, that is,
what exists, where it is and whose it is. 3D scenes and other displays are
views of that state, and they come later.

**Status: early.** The design is written down, and a first version runs
on one machine, with nothing on a network (M1 in the roadmap): places,
owners, roles, removal, doors, a command line for people and MCP tools for
AI agents. Places can lie over the Earth, and plots there share no ground.
Nothing is on Swarm yet. The project was called metaswarm until 24 December
2026.

## The idea in brief

- The world is made of **entities**: things, places, people, AI agents,
  animals, companies.
- Every entity is **in one place at a time**. Places nest, and the Earth is
  one frame among several.
- An entity may have **an owner**: whoever holds the key that signs its
  changes. Land has an owner too.
- **A place is a signed history.** Its owner decides who and what comes in.
  Any reader replays the history and reaches the same state, down to one
  32-byte hash.
- **The real world enters as claims**: signed, dated statements that each
  reader may believe or not.
- **Swarm keeps the histories**, and whoever cares pays the rent.

## What is here

- [docs/MOTIVATION.md](docs/MOTIVATION.md): why we build it, with
  examples of what it could be used for.
- [docs/DESIGN.md](docs/DESIGN.md): the design so far. It marks what is
  decided, what is proposed and what is open.
- [ROADMAP.md](ROADMAP.md): the steps, with tick boxes.
- [src/swarmverse](src/swarmverse): the Python package, with its tests in
  [tests/](tests).
- [checks/](checks): four small scripts that run the claims the design
  makes about the libraries under it.

## What it stands on

- [OntoDAG](https://github.com/petfold/ontodag) holds the state of a place,
  with space and time, and gives equal knowledge an equal root hash.
- [ucomm](https://github.com/petfold/ucomm) makes a place a channel of
  signed logs, one per author.
- [recordstore](https://github.com/petfold/recordstore) is the store under
  both, in memory or on Swarm.
- [swarmfs](https://github.com/petfold/swarmfs) reaches a Bee node and
  signs.

## Running it

```sh
pip install -e ".[test]"
pytest
```

This installs ucomm, recordstore and OntoDAG together. ucomm comes from
GitHub by commit, because the ucomm on PyPI (0.0.1) still signs with
another library. Python 3.11 or later is needed.

## Trying it out

The package installs a command, `swarmverse`. It keeps a world in one
directory on this machine and shows it as text:

```sh
export SWARMVERSE_HOME=/tmp/world

swarmverse person alice
swarmverse person bob
swarmverse place hall --as alice
swarmverse thing bench --as alice
swarmverse put bench hall --at east=1m..2m,north=0m..1m --as alice

swarmverse thing kettle --as bob
swarmverse put kettle hall --as bob      # not done: Bob has no role here
swarmverse ask hall --as bob
swarmverse accept hall bob --role guest --as alice
swarmverse put kettle hall --at east=3m..3.5m --as bob

swarmverse look hall
```

```text
hall: a place of alice's, measured along east, north, up
root 46184a1ebe7a4216fdef59bd2ebcb433adae78427ceb8edf4c17fe8f567b25a5

inside
  bench   alice's  east 1m..2m, north 0m..1m
  bob     guest
  kettle  bob's    east 3m..3.5m
```

The root names the state of the hall. It will differ on another machine,
because Alice and Bob get new keys there.

Alice can send Bob out with `swarmverse remove hall bob --as alice`. His
kettle goes home with him, and nothing he signs afterwards counts in the
hall. `swarmverse log hall` lists every event and says whether it counts,
and `swarmverse --help` lists the other commands: doors between places,
roles, questions to the store.

The keys of Alice and Bob are plain files under that directory. This is
for trying the world out, not for guarding anything of value.

AI agents read the same world through MCP. `swarmverse serve hall` speaks
MCP on standard input and output and offers OntoDAG's read-only tools over
the hall's store, so an agent can ask what is in the hall, whose it is and
where the doors lead. Every answer cites the root it was read from. With
`--as bob` the agent can also act, signing as Bob, under the same rules
as a person at the command line.

A place can also lie over the Earth, with positions as rectangles of
latitude and longitude. Bob's cabin is a place of his own, and Alice, who
owns the globe, lets it onto a piece of ground:

```sh
swarmverse place globe --frame earth --as alice
swarmverse place cabin --as bob
swarmverse ask globe cabin --at geo=47.49..47.50,19.03..19.05 --as bob
swarmverse accept globe cabin --as alice
swarmverse look globe
```

```text
globe: a place of alice's, over the Earth, in latitude and longitude
root 1e4d3fadb624646bd444427257258c141b68e2a3682936fd128ab3acc0b14345

inside
  cabin  bob's, a place  geo 47.49..47.5,19.03..19.05
```

No other place can now stand on any part of that ground in Alice's globe.
The replay refuses it, whoever signs for it. Things may lie anywhere.

`swarmverse page hall globe --out world.html` writes the places as they
stand into one HTML file, with a plan of each. The file holds no script
and fetches nothing.

`swarmverse porthole hall --out world.json` writes a place measured in
metres as a world file for [porthole](https://github.com/petfold/porthole),
which shows a world in three dimensions. porthole's loader reads the
file; it has not been shown there in a browser yet.

## Running the checks

With the package installed:

```sh
python checks/space_compat.py      # OntoDAG's space, as a world needs it
python checks/ownership.py         # ownership written like containment
python checks/capacities.py        # who acts, who may own, who is owned
python checks/stack_in_memory.py   # the whole stack, in memory
```

The last one signs seven events into two logs, lets two readers collect
them in different orders, and prints the root that both reach. Nothing
touches a network. The tests run all four and hold the results that the
design cites.

## Licence

BSD 3-Clause. See [LICENSE](LICENSE).
