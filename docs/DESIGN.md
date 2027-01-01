# swarmverse: design so far

Status: draft of 1 January 2027. Claude wrote it from the design
conversation with Peter of 24 and 25 December 2026 and 1 January 2027.
The first version, which runs on one machine with nothing on a network,
was built on 25 December (M1 in the roadmap); §7.3 to §7.12 describe it,
and every choice made in building it is marked as proposed. The same
night a second reader was set to break it. The faults it found are
mended, the rules that came of that are proposals too, and §7.12 lists
what stays open. On 1 January 2027 a review by another reader named two
more faults. A rule that Peter agreed to mends one (D30). The other
stays, and §11 puts the questions that the review and Peter's remarks of
that day raise. The night after, a third reader was set to break that
rule as built, and a fourth to break the mends. The order held. Ten
faults around it are mended, and §7.12 lists what stays. Until 24
December 2026 the project was called "metaswarm" (D28).

Each section says how firm it is:

- **Decided**: Peter said so. §13 gives Peter's words.
- **Proposed**: Claude's suggestion. Peter has not confirmed it.
- **Open**: needs Peter's answer. §11 puts the questions, each with a
  recommendation.

When Peter decides a point, its mark changes here, §13 gains a row, and its
box in [ROADMAP.md](../ROADMAP.md) is ticked. A decision that reverses an
older one gets a new row, and the old row stays.

## In brief

- The world is made of **entities**: things, places, people, AI agents,
  animals, companies. Each has an identity that never changes.
- Every entity is **in one place at a time** and may have a position there.
  Places nest, and the Earth is one frame among several.
- An entity may have **an owner**. Inside the world the owner is whoever
  holds the key that signs the entity's changes, so ownership is never in
  doubt.
- **Land has an owner.** Every place has one, and a thing that lies on
  someone's land with no owner of its own is theirs. Whoever founds a world
  owns its land and hands out plots.
- **A place is a signed history.** Its owner decides who and what comes in,
  and can send them home, but cannot delete what belongs to another. Any
  reader replays the history and reaches the same state, down to one
  32-byte hash.
- **The real world enters as claims**: signed, dated statements that each
  reader may believe or not. A record of a real thing is not that thing.
- **Swarm keeps the histories.** Whoever cares pays the rent. Beyond
  postage, no chain is needed until things are sold.

## 1. What it is

**Decided.**

swarmverse is a world that many people and programs share. It lives on
Swarm, so that no single party runs it or can censor it.

The world is its **state**: which entities exist, where each one is, whose
it is, and what has been said about it. A line of text, a map, a 3D scene
and an AI agent's tool call are all views of that state. This design is
about the state. Views come later, and porthole may become the 3D one.

Things stay put, and that makes it a world and not a message board. Peter:
"You put an object somewhere and it stays there. Otherwise it's not seen as
a reality."

## 2. What it is for

The ranking is Claude's. The last column is Peter's reaction.

| # | Use | Example | Peter |
|---|---|---|---|
| 1 | A neutral layer over the real world | Notices, hazards, sightings, opening hours and records pinned to real places | "interesting idea"; "real Earth space has advantages" |
| 2 | Markets and obligations | Offers, bonds and titles attached to places and things | Later: "let's keep it at the back of our minds for now" |
| 3 | A commons for AI agents | A neutral place where agents publish offers, leave facts and find each other | "interesting"; people and agents both (D18) |
| 4 | Assembly | A group's room that keeps its notice board and its shared things | Named by Peter at the start, with ucomm as the example |
| 5 | Durable commons | Archives, worlds built together, slow games that outlive their sponsor | Persistence is "kind of the main idea" |

Uses 1, 3 and 5 can share one body of state, and none needs a crowd online
at the same moment. Poor fits are fast action games, very large live events
and worlds heavy with photoreal assets: Swarm reads are slow, nothing puts
events in order for free, and storage is paid for.

## 3. Principles

| # | Principle | How firm |
|---|---|---|
| 1 | **State first.** The world is its state, and every display is a view of it. | Decided |
| 2 | **Things persist.** An entity stays where it was put until someone with the right to move it does so. | Decided |
| 3 | **Canonical.** The same state always gives the same bytes, and so the same 32-byte hash, whoever works it out. | Decided, as the selling point |
| 4 | **Little chain.** Moving, speaking, building and describing need no transaction. | "Kept low" is decided; the list of what needs none is proposed |
| 5 | **Nobody in the way.** No world-wide registry, administrator or server. Every service the world leans on can be replaced, and several can run side by side. | The aim is decided; the rule is proposed |
| 6 | **Swarm stores; it does not put things in order.** For most state the order of arrival does not matter. The few facts that need one winner (where a thing is, whose it is) are settled by the signers concerned, each in their own log. | Proposed |
| 7 | **Staying costs rent.** Somebody pays for every stored thing. | A fact of Swarm; each author pays for their own log (D17) |
| 8 | **Live delivery only saves time.** The world works without it. | Decided (D20) |

What principle 3 buys: two readers who saw the same events hold the same 32
bytes, and can compare those instead of comparing worlds. An index that
lies can be caught. Equal things are stored once.

## 4. Space

**Decided:** the world uses OntoDAG's space (D7), and a place is a frame of
reference as §4.2 puts it (D24). **Proposed:** the rest of this section.

### 4.1 What OntoDAG gives

Checked by running OntoDAG 0.35.1 (`checks/space_compat.py`):

- **Inside.** `in(...)` says that one thing is inside another, for places
  and for parts. It carries through: a kiosk in a square in Budapest is
  found by asking for what is in Hungary.
- **Rectangles on the Earth.** `geo(48.85..48.87,2.28..2.30)` is a rectangle
  of latitude and longitude with exact decimal bounds. A wide rectangle
  contains a narrow one. OntoDAG refuses to file one thing under two
  rectangles that do not overlap. It has had no geohash cells since 0.32.0.
- **Time.** `time(...)` holds calendar time, so one question finds an
  observation by place and by month.
- **Other axes.** A store declares its own. A room measured in metres
  declares `east`, `north` and `up` as signed lengths, and height above sea
  level is declared the same way. A floor of a building is a named place
  inside the building.
- **Other bodies.** The Moon, or an invented globe, is one more head of the
  rectangle kind.

### 4.2 A place is a frame of reference

A place has three relations. Only the first is required.

1. **Containment.** Every entity is in one place at a time, or at home
   (§7.1). A place may itself lie in several larger ones, as a square lies
   in a district and in a parish.
2. **Position.** A range in the place's frame, never a point. The width of
   the range is its precision. "In Budapest", a one-kilometre rectangle and
   a one-metre square can all be true of one bench, so a finer position
   given later contradicts nothing said before.
3. **Links.** A door from one place to another, for places that no geometry
   joins.

A place's frame is empty (the place only contains), local (metres from a
corner of the room) or the Earth (§4.6). A local frame can be pinned to the
Earth; porthole's `world.json` already carries a geographic origin.

### 4.3 What the world must add

The checks showed what OntoDAG leaves to the world:

- **One place at a time.** OntoDAG accepts a thing filed `in` two unrelated
  places.
- **A local position needs its place.** `east(0m..5m)` asked without
  `in(hall)` mixes the rooms.
- **The registry version.** A new major version of OntoDAG's registry can
  change how names are spelled, so a place's rules should name the version
  they were written for.

### 4.4 What must be fixed early

These end up inside ids and canonical bytes, so they are hard to change
later:

- An entity's id never depends on where the entity is.
- Where an entity is, is one value that changes over time.
- A position is an exact range in a named frame. There are no
  floating-point numbers.
- There are many frames and no global one. Pins and links join them.

### 4.5 What can wait

- How fine positions are.
- Which grid indexes the Earth. A grid is an index that anyone can rebuild,
  and the rectangles stay the truth. worldwatch uses H3 cells, whose parent
  cells only roughly contain their children, so it needs a rule that turns
  a cell into a rectangle (§4.7).
- Which base map and which ids of real places to adopt.
- Formats for geometry, and physics.
- For positions finer than about a metre: the reference frame and the date,
  because the ground moves. Australia drifts about 7 cm a year.

### 4.6 The Earth's frame

**Proposed.** Built on 25 December 2026 (`tests/test_earth.py`).

A place's founding record names one of three frames: none, local or earth.
In a place over the Earth a position is one rectangle of latitude and
longitude, written south..north,west..east in decimal degrees:
`geo=47.49..47.50,19.03..19.05`. OntoDAG spells it, so one rectangle has
one spelling and nothing is rounded. A spot written as `47.4979,19.0402`
is read as the rectangle that its digits cover, about eleven metres from
south to north: here too the width is the precision. A rectangle may cross
the 180th meridian.

The store files the entity under `in(<place>)`, `frame(<place>)` and
`geo(...)`. A question with a wider rectangle finds it, and one with a
narrower rectangle does not. Several worlds can lie over the same ground
(D27), so a question about one of them names it: `frame(<world>)` beside
the rectangle.

Height is left out. It would be one more axis, `up`, as in a room.

### 4.7 From a cell to a rectangle

**Proposed.** Built on 25 December 2026 (`src/swarmverse/cells.py`).

worldwatch counts in H3 cells: hexagons, of which a parent only roughly
holds its children. swarmverse files rectangles, which nest exactly. The
rule between them: a cell becomes the smallest rectangle, with sides on a
decimal grid, that holds the whole cell.

- The grid suits the cell's size: a hundredth of the cell's edge, or
  finer. That is two decimal places of a degree for a cell some 160 km
  across, and five for one of 460 m.
- The sides of a cell run along great circles, so a side can reach nearer
  to the pole than both of its ends. The rectangle steps out to hold it.
- A cell that holds a pole becomes a cap: every longitude, up to the pole.
  A cell across the 180th meridian becomes a rectangle that crosses it.
- The cell is an index and is not kept. What is signed and filed is the
  rectangle: `--at h3=821e07fffffffff` on the command line writes
  `geo(47.23..50.25,15.81..20.83)`.

A test draws points at random, at every resolution, and finds each inside
the rectangle of its cell. The rule needs the h3 library, which nothing
else in swarmverse uses, so it is an optional part of the install.

One cost. Each rectangle steps outward, so the rectangles of neighbours
overlap, and the rectangle of a fine cell at the rim of a coarse one
sticks out of the coarse cell's rectangle: in a trial, that of 28 in 100
cells at the next resolution. A question asked with the coarse rectangle
misses those. Whoever wants them all asks for what overlaps the rectangle
(OntoDAG's `overlapping`), or asks with a wider one.

## 5. Entities

**Decided:** the terms (D12 to D15) and the model of §5.1 to §5.3, which
Peter accepted (D23). **Proposed:** §5.4 and §5.5.

An entity is anything with an identity in the world: a bench, a room, a
person, an AI agent, a dog, a company. Being an entity settles nothing
else. What an entity is comes from what is said of it.

### 5.1 Three separate facts

- **It acts by itself:** it holds a key and signs what it does.
- **It may own.**
- **It has an owner.**

All eight combinations occur:

| Acts by itself | May own | Has an owner | Example | Who acts for it |
|---|---|---|---|---|
| yes | yes | no | a person, a sovereign agent | itself |
| yes | yes | yes | an AI helper | itself, within what its owner allows |
| yes | no | yes | a pet | itself; its owner answers for it |
| yes | no | no | a wild animal | itself |
| no | yes | yes | a company | its owners or staff |
| no | yes | no | a foundation, a club | its officers |
| no | no | yes | a bench, a room | its owner |
| no | no | none of its own | a rock in the desert | the owner of the land it lies on |

All land has an owner (D25), so a thing that does not act is never without
one: the rock of the last row belongs to the owner of the land (§6.4).

The last column is one relation, "acts for". It covers a company's staff, a
bench's owner, and an AI helper that Alice lets act for her. Between two
keys it would be a signed permission with limits, which its giver can
withdraw.

### 5.2 Two more things said of an entity

- **Others can be in it:** it is a place. A room, a car and a whole
  invented world are places.
- **It is about something real:** it carries a claim (§8). Without one it
  is imaginary, which is the default.

These combine freely with the three facts. A self-driving car acts, is a
place and has an owner.

### 5.3 Acting within limits

Peter notes that an animal acts "in some limited way". An entity's founding
record lists what the entity can do at all: move itself, speak, own, let
others in. A dog's list is short. A place can narrow the list further for
as long as the entity is inside it (§7, rule 2).

### 5.4 People and programs

The world sees keys. It cannot tell whether a person or a program holds
one, so "person" and "AI" are claims attached to an entity (§8), and the
rules treat both alike.

"Sovereign" means only that the world's records name no owner. Whether
someone holds the key in secret lies outside the world.

### 5.5 Identity

An entity's id comes from its founding record. That record names the maker,
the entity's own key if it acts, what it can do, and a name that the maker
gives it. It names nothing that can change. So the id holds neither the
owner nor the place, and the entity can move, and later be given away,
without becoming another entity.

Built on 25 December 2026 (`src/swarmverse/entity.py`), with three choices
that are Claude's:

- **The name is part of the record.** Without it, two benches from one
  maker would be one entity. It is a short word of lower-case letters,
  digits and hyphens. Being part of the id it cannot change, so what people
  call the entity later is a separate fact, for later. In a store the
  entity is filed under its name, a dot and its id, because the name alone
  could belong to several entities.
- **What an entity can do is one of four words:** move itself, speak, own,
  let others in. An entity that does not act can only own, as a company
  does. The other three need a key.
- **The id is the SHA-256 hash of the record** in ucomm's canonical
  encoding, the one that gives a channel and an event their ids. A test
  pins two ids, so that the encoding cannot drift unseen.

### 5.6 Checked in OntoDAG

`checks/capacities.py` files the eight examples of §5.1 in OntoDAG 0.35.1.
"Acts" and "may own" are two ordinary categories, and the owner is a
relation `owned-by(...)` beside `in(...)`. The three facts stay separate,
and "everything that acts and is Alice's" is one question. OntoDAG lets a
bone be filed as a dog's, so "only what may own can own" is a rule the
world adds. Until 1 January 2027 the relation was called `of` (D31).

## 6. Ownership

**Decided:** one owner for life and no giving yet (D16); a thing with no
owner of its own belongs to the owner of the land (D15, D23); land has an
owner (D25); whoever founds a world over the Earth owns its land (D27).
**Proposed:** the wording of §6.1 to §6.3, and §6.6.

### 6.1 Inside the world, ownership is exact

To own an entity is to hold the key whose signature changes it: moves it,
alters it, destroys it. No other signature counts. So inside the world
nobody can be in doubt about whose a thing is.

### 6.2 The maker and the owner are two

Somebody always writes an entity's founding record. Whether the entity has
an owner is a separate fact, and the answer may be "nobody". Whoever
writes the record of a stork does not thereby own the stork.

### 6.3 Who can own

Only an entity that may own (§5.1). Its signature takes one of three forms:

- one key, held by a person or a program;
- a group of keys under a rule, such as any two of three, which suits a
  company or a club;
- later, a contract on a chain (§6.6).

An entity has at most one owner, and ownership never runs in a circle.
`checks/ownership.py` shows that OntoDAG refuses the circle by itself and
answers "everything of Alice's, including what her AI helper owns" in one
question. It accepts two owners for one thing, so "at most one owner" is a
rule the world adds (D16).

### 6.4 Things with no owner of their own

Peter's example is a rock in a desert: it does not act, and it has no owner
"unless the land itself has an owner". All land has an owner (§6.5), so the
rule is simple: a thing that does not act and names no owner belongs to the
owner of the place it lies in. That owner may keep it, move it or destroy
it. For anyone else, picking it up is a change of owner, which waits with
giving (§15).

An entity that acts can still be without an owner: a person, a sovereign
agent, a wild animal. Standing on someone's land does not make it theirs.

### 6.5 Land

**Land has an owner** (Peter, D25). For the ground of the Earth Claude had
recommended the opposite, that nobody could own it, and Peter decided
against that.

Land is places. Rooms, buildings, plots and whole worlds are places, and a
place is owned as a bench is. A place stands inside a larger one by the
consent of the larger one's owner, under the rules of §7. A **world** is a
place that lies in no other. Whoever founds a world owns all of its land
and can hand out plots in it. A commons is a place whose owner lets
everyone in, or whose owner is a group.

Three things follow:

- **Nothing lies on bare ground.** A thing is in some owned place, or at
  home with its owner (§7.1). To pin a thing to a spot is to bring it onto
  somebody's land, and that needs the owner's consent.
- **Every spot has someone who can say no.** The owner of the land can send
  away what was pinned there, though not delete it. Under Claude's un-owned
  ground nobody could.
- **The cost falls on the first use in §2.** A witness's record stays at
  the spot where the thing happened only while the owner of that land lets
  it. The witness's way out is a world of their own, which fewer people may
  look at.

The coordinates of the Earth are not land. A rectangle of latitude and
longitude is a term that anybody can write, as anybody can write a date.
What can be owned is a place pinned to it.

**The land of the Earth** (D27). Whoever founds a world over the Earth owns
its land and hands out plots. A plot is a place of its holder's own, pinned
to a rectangle and let in by the world's owner, who keeps plots from
overlapping. Several such worlds can exist, and each reader chooses which
to look at, so "the plot of Alice's house" exists once in each. The log of
the world's owner puts the hand-outs in order, so no chain is needed. The
owner of a world can later be a contract, or a group that everyone agrees
on (§15).

**Plots as built.** Proposed; built on 25 December 2026
(`tests/test_plots.py`). The world in the tests is invented: the first
Earth is Peter's to found.

- **A place says that it is one.** When the holder makes the plot known in
  the world, the `make` event carries the plot's founding record as a
  place. The world's store then files the plot as a place and keeps its
  channel, so a reader can go from the world into the plot. A place
  brought in without its record is a thing there.
- **Handing out is the consent of rule 1.** The holder asks for a
  rectangle, and the world's owner accepts. Nothing new is needed.
- **The replay keeps plots apart.** In a world over the Earth, a place is
  not let onto ground where another place stands, whoever signs for it. Of
  two that would share ground, the one that comes first in the channel's
  order stands, and that order is the same for every reader. So no reader
  has to trust the owner's care. Neighbours that meet along an edge share
  no ground. Things may lie anywhere, on a plot or across two.
- **A plot needs ground.** A rectangle with no area is refused for a
  place.
- **Removal frees the ground.** The world's owner can send a plot out
  (rule 3). The plot is its holder's and goes on in its own channel; its
  ground in that world is free again.
- **What is in a plot is in the world.** A reader who replays the world
  and the plot together finds the kettle in Bob's plot by asking for what
  is in the world, because `in` carries through.

Two things are left open. A holder who is also a guest of the world may
move the plot onto any free ground, since a guest moves her own things: a
world that wants every move approved gives its holders the visitor's role.
And the rule holds only in a world over the Earth; rooms in a house
measured in metres are not kept apart.

### 6.6 How far the comparison with NFTs goes

An entity is like an NFT in three ways: a unique identity, one owner, and
only the owner's signature changes it. It differs in three:

- **What is owned.** An NFT is usually a receipt that points at a file kept
  elsewhere. Here the owner controls the thing itself.
- **Sale.** A chain puts all transfers in one order, so an NFT can be sold
  safely to a stranger. Entities have no such order. Having an owner is
  free; changing owner between strangers needs a chain.
- **Lifetime.** An NFT's record lasts as long as its chain. An entity lasts
  while its rent is paid.

The bridge for later is a deed: an entity says "my owner is whoever holds
token X", and the chain is used only at a sale. Keeping the owner and the
place out of the id (§5.5) keeps that door open. In ERC-8004, which Solar
Punk's Swarm AI work uses, an agent's identity is itself an NFT, and there
the comparison is literal.

## 7. An owned place and its rules

**Decided:** a place is a ucomm channel whose present state is replayed
into an OntoDAG store (D8), the five rules below (D9, D10, D21), and what
"home" means (D29). **Proposed:** the limit on looking, in §7.2.

A place is a ucomm channel. Each author appends signed events to their own
log in it. Alice moves her bench by adding one event to her log in the
square's channel. Every reader replays the logs and files the bench under
its new rectangle, and the root of that store is the state of the square.

| # | Rule |
|---|---|
| 1 | **Entering needs the owner's consent.** This holds for people, agents, animals and things alike. |
| 2 | **Consent comes as a role.** Letting Alice in gives her a role, and the role lists what she may do without asking again. A visitor may speak. A guest may also bring and move her own things. A steward may also let others in. Anything beyond the role waits for the owner. |
| 3 | **Removal sends things home.** The owner can remove anyone and anything. A removed bench goes home to its owner. Only the bench's owner can destroy the bench. |
| 4 | **Leaving needs nobody's consent.** Alice can always take her bench home. The owner can keep things out but cannot trap them. |
| 5 | **The owner's removal wins.** A removal names the last of Alice's actions that it accepts. Nothing she signs after that counts in the place, whatever she claims to have seen. |

### 7.1 What "home" must mean

Peter agreed to rule 3 and asked whether it is safe to assume that
everything has a home. It is not safe if a home is a place that somebody
must have set up, that could refuse, that could lapse, or that could be
removed in its turn. It is safe if home needs nobody's consent and no
setting up, and that is what Peter chose (D29):

- **Home is the owner's keeping.** A thing at home is in no place. It is
  with its owner, recorded in the owner's own log. Whoever can own has such
  a log already, so every owned thing has a home from the moment it is
  made, and a new thing starts there.
- **Removal is one signature.** The owner of the place signs that the bench
  is no longer in it. Where the bench is afterwards follows from the rule,
  so removal never waits for the bench's owner to act, to be online or to
  have paid.
- **What acts and has no owner is simply outside.** A person, a sovereign
  agent or a wild animal that is removed is in no place until another place
  lets it in.
- **A thing with no owner of its own is not sent anywhere.** It belongs to
  the owner of the land (§6.4), who keeps it or destroys it.

LambdaMOO shows the same pattern. Its eject command sends an object to its
home "if possible", and otherwise the object is "thrown into #-1", which is
nowhere. What is guaranteed there is the nowhere, not the home. A home
place that an owner names, to be tried first, can come later as a
convenience.

### 7.2 Limits and precedents

The owner decides who may act in the place, not who may look. A public
place is readable by anyone. A private one needs encryption, which can come
later.

The rules ask no more than Swarm can enforce. The owner of a room cannot
erase Alice's log. The owner can only decide what counts as being in the
room.

Older shared worlds send removed things back to their owners too. LambdaMOO
leaves ejected players "dumped in their homes". Second Life returns a
removed object to its owner's "Lost and Found". Matrix had to add a guard
against banned users who kept posting by pointing at older history, which
is the reason for rule 5.

### 7.3 The founding record of a place

**Proposed.** Built on 25 December 2026 (`src/swarmverse/place.py`).

A place's founding record names six things:

- **The place as an entity:** its own founding record (§5.5), which gives
  its id. A place is an entity like any other, so it can be owned and can
  stand inside a larger place.
- **The owner,** by id.
- **The frame:** none, when the place only contains, or local, with
  positions in lengths along east, north and up. The Earth's frame comes
  with the Earth layer.
- **The roles** the place gives, from the three of rule 2.
- **The version of the world's rules** the place follows: which events
  there are, and when one counts. It is 1. A place keeps the version it was
  founded under, and a reader that does not know that version refuses to
  replay the place. Otherwise an old reader would skip the events it does
  not know and reach another state without noticing.
- **The version of OntoDAG's registry** the record was written for. A
  reader on another major version refuses to replay the place, because
  names may be spelt differently there (§4.3).

The hash of this record goes into the nonce of the ucomm channel, so the
channel's id is bound to all six. Another owner, frame or set of roles
makes another channel. The place's id as an entity stays the same, because
it comes from the place's own founding record alone.

ucomm's list of profiles has no "place", so the channel leaves the profile
unset. Any author may append to a log of their own in it, and what counts
is settled when the logs are replayed.

A position gives a range for each axis, such as east `1m..2m` and north
`0m..1m`, and it may leave axes out. OntoDAG reads the ranges exactly and
gives equal ranges one spelling. A single point is refused, because the
width of a range is its precision (§4.2).

### 7.4 The events

**Proposed.** Built on 25 December 2026 (`src/swarmverse/events.py` and
`src/swarmverse/author.py`).

An event is one signed ucomm envelope in the place's channel. What it says
is a small JSON object:

| Event | What it says | Whose signature makes it count |
|---|---|---|
| make | Here is an entity: its founding record, and its owner if it has one. If it is a place, its founding record as a place (§6.5). | The maker's |
| ask | Let this entity into the place, at this position if one is given. | Whoever acts for the entity |
| accept | Yes to that request. An entity that acts comes in with a role. | The owner's, or a steward's |
| move | This entity is now here, or at this position. | Whoever acts for the entity, within their role |
| leave | This entity leaves the place. | Whoever acts for the entity |
| remove | The owner sends this entity out, and names the last of its events that the owner accepts. | The owner's |
| give, withdraw | This entity holds this role from now on, or none. | The owner's, or a steward's for a lesser role |
| destroy | This entity is no more. | The owner of the entity |
| link | This thing is a door, and leads to that place, or nowhere. | Whoever acts for the thing, within their role |

Three points about their form:

- **One spelling.** The object travels as canonical JSON, and bytes that
  spell the same object another way are read as no event. ucomm's signature
  has one spelling too, so one event has one hash.
- **A log is a chain.** Every event points at its author's previous event
  in the place, and at the newest events its author has read. An event
  counts as later than everything it points at.
- **An unknown kind of event does not count.** The version of the rules in
  the founding record (§7.3) says which kinds there are.

### 7.5 Replay

**Proposed.** Built on 25 December 2026 (`src/swarmverse/replay.py` and
`src/swarmverse/filing.py`).

A reader works out a place in four steps.

1. **Which events belong.** The events of the place's channel whose
   signatures verify. Anything else is left out as if it had not arrived.
2. **Which logs are whole.** An author's log counts from its first event
   for as long as each event follows the one before: numbered one higher,
   pointing at it, and with no second event of the same number. From the
   first break on, nothing of that author counts. So a fork helps nobody:
   whoever signs two events with one number loses both and all that follow.
   A missing event is another matter: the later ones wait for it (§9).
3. **One order.** ucomm's rule merges the logs. An event comes after
   everything it points at, and events that do not know of each other are
   put in order by their hashes. The package works out this order itself
   and follows each pointer once. ucomm's own function looks through all
   the remaining events for each step, and a stranger's chain of four
   thousand events kept it busy for four seconds. A test holds the two to
   the same answer, event for event. One rule below adds to the order:
   each event of the owner's comes before all that it had not read.
4. **The rules.** The reader applies the events in that order. Each one
   counts or is refused, and the reader keeps the reason for each refusal.

The result depends only on the set of events, never on the order in which
they reached the reader. `tests/test_any_order.py` checks this on histories
that Hypothesis writes: four key holders who have each read only part of
what the others wrote, with forks, gaps and altered events mixed in. Any
order of arrival, with events arriving twice, gives the same state and the
same root. A second test checks that a stranger who holds no role cannot
change the root of the place, whatever the stranger signs.

The rules as built:

- **A place is founded by a signature.** A place is in force once its
  maker has made it known for the owner that its founding record names,
  and the maker acts for that owner. Until then nothing can be in it. A
  stranger who writes a founding record that names Alice as owner gets a
  place that never comes into force. For now the owner of a place must act
  by itself; a place owned by a company waits for the "acts for"
  permission of §5.1.
- **Who signs for an entity.** Its own key, the key of its owner, of its
  owner's owner, and so on.
- **Nobody is made an owner without their signature.** A maker may name as
  owner only an entity that the maker acts for.
- **One who acts and has no owner signs its own record.** Its maker is
  its own key. Otherwise the maker could call it nobody's in one place
  and its own in another, and there move it or destroy it: a reader of
  both places would lose it from the first. A helper is made by its
  owner's key and always names that owner.
- **A role is standing consent.** Leaving does not end a role. A guest or a
  steward may come back, and bring things, without asking again. A
  visitor's role does not cover moving, so a visitor who has left asks
  again.
- **A role cannot widen what an entity can do.** A dog that is made a
  steward still only moves itself.
- **A steward lets others in as visitors or guests.** Only the owner gives
  or changes a role that lets others in, whether by giving a role or by
  saying yes to a request.
- **The owner's log is the place's clock** (D30). Built on 1 January
  2027, in place of a rule of 25 December that guarded only the owner's
  word on a role. The merge puts an event after all it points at, and no
  later than it must. Left at that, whoever signs an event that points
  only at older history gets it in front of what the owner has said
  since. Bob has a plot. He could wait until Alice had given Carol the
  ground next door, and then move his plot across the line in an event
  that pointed at nothing newer than his own arrival. It would fall
  before Alice's yes, and Carol would be the one refused. The review of
  1 January 2027 showed this (§7.12). Nobody can tell when an event was
  signed. But the owner's log is one chain, and each of its events shows
  what the owner had read by then: all that is in its past. So each
  event of the owner's comes before every event that it had not read.
  - The order up to an event of the owner's is the order of that event's
    past. Whatever others sign afterwards falls behind it.
  - Of two events that do not know of each other, the owner's comes
    first. Hashes used to settle that.
  - What the owner had read keeps its place: the guest whom Bob let in
    while he was a steward stays when Alice takes Bob's role away. It
    works the other way too: what Bob signed before he read Alice's yes
    comes after it and counts with the role.
  - An event that the owner has not read counts all the same. It comes
    after all that the owner has signed so far. The owner's next event
    either has read it or goes in front of it.
  - Between two events of the owner's, the merge alone orders what the
    others sign. There a steward's word about a guest can still be
    dodged, and one guest can get in front of another (§7.12).
  - Every event in the owner's unbroken log orders the place, whether
    the rules take it or refuse it.
  - What the owner has read must then be in the past of the owner's next
    event. So an honest event points at the newest event that its author
    has read of everyone who matters in the place, whether the rules
    took that event or refused it (§9). An event that was refused then
    stays refused. Left out of the owner's past, it would be tried again
    after each later event of the owner's: Bob's move, which lost the
    ground to Carol, would count on the day Carol moved away, with
    nobody signing anything.

  `tests/test_owners_clock.py` runs Bob's attack. A property test in
  `tests/test_any_order.py` holds the first point on generated
  histories.
- **A request does not outlive its use.** One yes answers every request
  that waits for the entity. `leave`, signed for an entity that only
  waits, takes its requests back. Whoever leaves or is removed takes back
  what they had asked for. Otherwise an old request could be answered
  much later, and bring a thing back after its owner took it home.
- **Speech has no event yet.** A visitor may speak (rule 2), so in this
  version a visitor is in the place and can do nothing more.
- **Only what may own owns** (§5.6). A maker cannot name as owner an entity
  that may not own, so a bone cannot be the dog's.
- **An entity keeps the owner it was made with** (D16). A second making
  that names another owner, or none, does not count. An owner must be known
  before what it owns, so ownership cannot run in a circle.
- **One place at a time, and one owner, across places too** (§4.3). Inside
  one place the replay sees to both. A reader who files several places
  together may find that they disagree: the bench is in the hall and in
  the kitchen, or it is Alice's in one and her company's in the other.
  Only the one who signs for the bench can cause this, by entering the
  second place without leaving the first, or by stating two owners. The
  reader then files neither claim and lists the clash, so the store never
  shows a thing in two places or with two owners. The places have no
  common order of events that could say which claim came last. The same
  holds for a place that its maker founded twice, with two founding
  records: a reader of both files neither. And for a circle: the den lies
  in the lair and the lair in the den. Each place allows it; a reader of
  both files neither inside the other and lists the clash.
- **A thing with no owner of its own** (§6.4) is one that does not act, may
  not own and names no owner: the rock. Only the owner of the place can
  make one, and it lies in the place from its making, because it has no
  owner whose keeping could be its home. The owner of the place moves it,
  and it is filed as that owner's. It does not leave. Nobody else can put
  such a thing on the land, because that would make the land's owner the
  owner of a thing without a signature. A club is not such a thing: it may
  own, so it is nobody's. Until officers can sign for it (§5.1), a club is
  known and does nothing.

Then the reader files the present facts in a fresh OntoDAG store:

| Fact | Filed as |
|---|---|
| Where an entity is | `in(<place>)` |
| Its position | `frame(<place>)` with `east(...)`, `north(...)`, `up(...)`, or with `geo(...)` over the Earth (§4.6) |
| Whose it is | `owned-by(<owner>)` |
| What it is and can do | `entity`, `place`, `acts`, `can-move`, `can-own` and the like |
| The role it holds | `guest(<place>)`, `steward(<place>)` or `visitor(<place>)` |
| Where a door leads | `door` and `to(<place>)` (§7.8) |
| What the reader could not read | `unread(<place>)` on the log or the request, `doubt(<place>)` on what it puts in doubt (§9) |

A position names its frame. This answers §4.3 and goes one step further:
with rooms inside a house, `in(house)` with `east(0m..5m)` would still mix
the rooms, and `frame(hall)` with `east(0m..5m)` does not. The package asks
for a position only together with its place (`Filed.within`). Each entity's
founding record is kept with it in the store. An entity that is known but
outside, and holds no role, is not filed: it is at home (§7.1).

The root of that store names the state and not the history. A bench that
was moved twice and a bench that was put in the same spot at once give the
same root.

### 7.6 Removal, home and destroying

**Proposed.** Built on 25 December 2026. This is rule 3 and §7.1 as the
replay applies them.

- **Home needs no record of its own.** An entity that a place knows, and
  that is not in it, is at home: in its owner's keeping, or simply outside
  if it has no owner. So a removal changes one fact, and nothing has to be
  written anywhere else. In this version a place learns of an entity from a
  `make` event in its own channel. A log of the owner's own that every
  place can read comes with Swarm (M2).
- **Removing a thing** takes it out of the place. It stays its owner's. A
  guest may bring it back, because her role allows that; an owner who
  wants it kept out lowers the role or removes the guest.
- **Removing one who acts** takes out every entity that acts with the same
  key, withdraws their roles and drops what they had asked for. It also
  sends home the things whose nearest key is that one: the removed one's
  own things, and those it holds through a company. Otherwise they would
  be trapped, and rule 4 says that the owner cannot trap things. What acts
  with a key of its own, such as the removed one's dog, stays and can
  leave by itself.
- **Nothing stays that nobody can take out.** If every key that signs for
  an entity inside is now removed, the entity goes too. The dog's collar
  stays while the dog or its owner is in good standing, and goes with the
  second of them.
- **A move does not undo a removal.** A guest cannot bring back her
  helper whom the owner removed. Only the owner lets a removed one back
  in.
- **The owner of a place is not removed from it,** and a thing with no
  owner of its own is not removed either, because it has no home. The
  owner of the land keeps it or destroys it.
- **Destroying is for the owner of the entity:** whoever signs for that
  owner. A helper cannot destroy itself. One who has no owner cannot be
  destroyed at all in this version. An owner is not destroyed while it
  owns something, so nothing is left with a destroyed owner. A place and
  its owner are not destroyed from inside the place. What was destroyed
  cannot be made again.
- **Destroyed in one place means destroyed.** A reader of several places
  files such an entity in none of them and lists the places that still
  show it.

### 7.7 The removal that wins

**Proposed.** Built on 25 December 2026. This is rule 5 as the replay
applies it.

The danger is the one that Matrix met. The merge puts events that do not
know of each other in order by their hashes. Bob, once removed, can keep
signing events that point only at old history, as if he had not read the
removal. The merge alone would put some of them before the removal, where
his old role still holds. `tests/test_rule5.py` runs this attack: a
removed steward goes on giving out roles. Two things stop it. The order
puts what the removal had not read after it (§7.5), where its author is
out. And the removal names a number.

- **A removal names a number.** The owner's removal of one who acts names
  the number of the last event of that key which the owner accepts. No
  event of the key with a higher number counts, wherever the merge puts it
  and whatever it points at. A log is one chain with one event for each
  number (§7.5), so the number settles exactly what counts. The owner
  names the last event of the removed one that the owner has read. Such
  an event stands in an unbroken log. And the owner's home holds it with
  all that it points at, or an event of the owner's has it in its past.
  That is not always the highest number read: an author who expects to
  be removed can publish a far number and leave those below it unsigned,
  to fill them in later. Nor is it always the end of the unbroken log:
  the newest event may point at one that nobody can read (§9). What the
  owner had not read does not count. The number does what the order
  cannot. It lets the owner refuse events that the owner had read. It
  says which of two events with one number stands. And it keeps dead
  what the removed one signed while out, if the owner lets them back:
  with a far number, all of that would count from the owner's new word
  on.
- **The bar falls on the key,** under every name it acts by, because the
  world sees keys (§5.4).
- **But only on a key that has signed for the entity.** A founding record
  names a key, and its maker can write in anybody's. A guest's gnome that
  names Bob's key must not get Bob shut out, and a statue that names the
  owner's key must not become impossible to remove. So an entity counts as
  acting with its key only once that key has signed for it as its own: its
  making, a request, a move or a door. A leaving is no such sign: Bob may
  take the gnome out without making it his. Until the key has signed, a
  removal takes the entity out as it takes out a thing and bars no key.
  Like every event of the owner's (§7.5), such a removal comes before
  whatever the owner had not read, so the key cannot go on using the
  role by pointing at older history. If the key signs for
  the entity later, the removal falls on the key from then on, as far
  back as the owner named. So the removal of one who acts always names a
  number, proven or not. And it ends a role that the entity holds from
  outside the place, or a request that waits for it.
- **It is read from the owner's log alone.** That log is one chain, so the
  owner's removals have one order. Which events are shut out follows from
  that log and from what points at what. It does not depend on where the
  merge puts an event, so the removed one cannot shift it. A removal needs
  no more than the owner's signature, and can shut out someone who has not
  shown up yet.
- **Only the owner's word brings the removed back:** a new role, or yes to
  a request made for the removed one. A steward cannot give it. The
  removed one's events count again from the first that has the owner's
  word in its past. What the removed one signed before it could have read
  that word stays dead, even if it is shown later. If the owner removed
  somebody before they showed up, the place does not know them and there
  is nobody to hold a role. The owner's word still lets them back: they
  make themselves known and ask.
- **Of two removals in a row, the lower number holds.**
- **A twin signed after the removal undoes nothing.** Two events with one
  number end a log at that number (§7.5). So a removed steward could sign
  a second event under the number of an old yes, and the guest whom that
  yes let in would be out. The owner's removal points at what the owner
  had read. Of two events with one number, the one in the removal's past
  stands and the other is left out. If the owner had read both, or
  neither, the fork ends the log as before.
- **An accepted event that the removal had not read comes after it**
  (§7.5). The owner may name a number higher than the last event that
  the removal points at. The events in between are accepted by number.
  They find their author with no standing and do nothing, for as long
  as the author is out. If the owner lets the author back in, they count
  from then on. So the command line never names such a number unasked:
  it names the last event that the owner has read, and the removal
  points at that event, though a stranger may have signed it (§9).
- **The owner's own key cannot be shut out.**

Two costs are known. An author who signs two events with one number is
shut out of the place from that number on (§7.5). A removed author who
did so cannot be brought back under that key. An author who signs an
event that points at one which does not exist fares no better. Every
later event of that log has the unreadable event in its past, and the
place is unsettled whenever one of them counts (§9). A way for the owner
to pardon such a log can come with a later version of the rules.

### 7.8 Doors

**Proposed.** Built on 25 December 2026. §4.2 names a third relation of a
place, beside containment and position: a link to another place.

- **A door is a thing in a place that leads to another place.** One more
  event, `link`, says where. It names the thing and carries the founding
  record of the other place (§7.3). From that record a reader works out
  the other place's channel, so the store of one room is enough to find
  the next.
- **Whoever may move the thing says where it leads:** the one who signs
  for it, within their role. A guest may bring a door of her own. A door
  can be shut, and it leads nowhere once it has left the place.
- **A door gives no consent.** Going through it is leaving one place and
  entering the other, under the other place's own rules. Whoever holds no
  role there has to ask.
- **Each side of a wall has its own door,** because a thing is in one
  place at a time.
- **In the store** a door is filed as `door` and `to(<place>)`. "The doors
  of the hall" and "what leads to the kitchen" are each one question.

The first world of D19 is a test (`tests/test_two_rooms.py`): Alice's hall
and kitchen, each five metres wide, with a door in the wall between them.
Bob is a guest in both and carries his kettle through. Carol is a guest in
the hall only. The door tells her where the kitchen is, and she is not let
in.

### 7.9 The command line

**Proposed.** Built on 25 December 2026 (`src/swarmverse/world.py` and
`src/swarmverse/cli.py`). D18 lets people in through a command line.

The command `swarmverse` keeps a world in one home directory: the log of
each author as a record store on disk, the founding records of the
entities and places that the home knows by name, and the keys of those who
act from this machine. One command is one signed event, or a view:

- **It writes only what counts.** The command signs a draft, replays the
  place with it, and appends the event only if it counts. Otherwise it
  says why and writes nothing. A refused event would do no harm in the
  log, and it would leave clutter there for good.
- **It makes known what it needs.** A place learns of an entity from a
  `make` event in its own channel (§7.6). The command writes that event
  for an entity and for its owners before it, when the maker's key is in
  the home.
- **Going through a door tries the entry first.** A door gives no consent
  (§7.8), so the command checks that the entry would count before anybody
  leaves. Nobody is left outside both rooms.
- **A removal names the last event of the one removed that the owner
  has read** (§7.7): the last that this home holds with all that it
  points at, or that an event of the owner's has in its past. With
  `--last N` the owner names an earlier one, and so also takes back what
  the removed one did after it.
- **The keys are plain files.** That is enough for trying the world out,
  and it is said in the help text. Keys held safely, for instance by the
  Freedom browser, come with M4.

The text view shows names, positions as people write them (`3m..3.5m`,
where the store keeps `3m..7/2m`), who is inside and with what role,
where the doors lead, who waits to be let in and who has been removed.
When the place is not settled (§9), it says so, and names what was not
read and whose event pointed at it.

**A home reads what was written elsewhere.** Proposed; built on 1 January
2027 (`tests/test_two_homes.py`). Until then every test kept all the keys
in one home. Two homes that each hold one person's key, and hand each
other nothing but a place's founding record and their own logs, reach the
same root. Each acts in the place with its own key, and a home that lacks
a log says so (D17). The replay needed no change. What was missing was
names:

- **A log travels as a folder.** Until the logs are on Swarm, reading
  another author's log means copying its folder from that author's home.
  Nobody hands on a log that is not their own, as on Swarm only the
  holder of a key writes its feed. So no copy is older than its author's.
- **What others made goes by its maker's name and digits.** A home has
  names for what was made in it. An entity that was made elsewhere is
  shown as the name its maker gave it, a tilde and the first eight digits
  of its id: `bob~5243eae7`. A command takes that spelling wherever it
  takes a name, and fewer digits will do if they fit one entity only. The
  name is the maker's word, and anybody may choose the same one. The
  digits tell two entities apart, and a view shows more of them when
  eight would not.
- **The reader gives a name of the home's own.** `swarmverse name
  bob~5243eae7 bob` keeps the entity's founding record in the home under
  that name. The name is the home's alone and changes nothing in the
  place. A name of the home's own always comes first, so a stranger who
  calls herself alice cannot pass for the alice that the reader has
  named: hers keeps its digits.
- **A founding record alone does not say whose key signed.** Its maker
  may have named somebody else's key. A view puts a name to a key if
  the home holds that key, and else only from an entity whose key has
  itself signed for it in the place (§7.7). A name that the reader gave
  the entity does not change that.
- **An agent gives no names.** Who is who in a home is its reader's
  judgement, so `name` is not among the commands of §7.10.

Left as it was: a place that the home learns of through a door takes its
own name there if that name is free (§7.8).

### 7.10 Agents

**Proposed.** Built on 25 December 2026 (`src/swarmverse/agents.py`). D18
lets AI agents in through MCP tools.

`swarmverse serve hall kitchen` speaks MCP on standard input and output.
It hands OntoDAG's own read-only tools the store that the replay files:
`query`, `describe`, `is_below`, `overlaps` and the rest. So an agent asks
what a person asks: what is in the hall, what is Bob's, what lies within
three metres of the west wall, which doors lead to the kitchen. Every
answer cites the root it was read from, and the server files the places
again before each message, so the agent reads the world as it stands.

One tool is swarmverse's own. `record` gives what the store keeps with an
entity: its founding record, for a place its channel and rules, and for a
door the founding record of the place it leads to. With it an agent can
follow a door from the store alone.

Started like that, the server only reads. Started with a signer, as in
`swarmverse serve hall --as helper`, it has one more tool, `act`, which
takes a command of §7.9 as a list of words and signs with that key. The
helper of §5.1 is such an agent. The rules of the place decide whether
what the agent does counts, as they do for a person: what they refuse is
not written, and the answer says why. Each answer gives the root
afterwards.

An agent cannot make keys through the server, write files outside the
world, give names in the home (§7.9), or sign as anybody else. At a
person's keyboard a command also signs with other keys in the home when
it has to make an entity known (§7.9); for an agent it signs with the
agent's key alone. The server speaks to one program over standard input
and output and opens no port, so the agent is whoever the key's holder
started it for.

### 7.11 A page

**Proposed.** Built on 25 December 2026 (`src/swarmverse/page.py`). A
first step towards the browser (M4 in the roadmap).

`swarmverse page hall kitchen --out world.html` writes the places as they
stand into one HTML file: the root, and for each place who owns it, what
is inside and where, the doors, who waits and who was removed. A place
with a frame gets a plan, with east to the right and north up. A door
links to the place it leads to, if that place is on the page.

The file holds no script and fetches nothing, so it opens from a disk as
it would from Swarm. The same state gives the same bytes, and so on Swarm
the same address. The page is a view; the state is the root it shows.

Nothing is uploaded yet, and the page has not been tried in the Freedom
browser.

**A world for porthole.** `swarmverse porthole hall --out world.json`
writes a place measured in metres in the shape that porthole reads
(`src/swarmverse/porthole.py`): metres, x to the east, y up, z to the
south. Each entity with an east and a north range becomes a box. Its
height is its up range; without one it is drawn as a footprint a tenth of
a metre thick, since the state does not say how tall it is. The visitor
starts south of everything and looks north. The shape was read from
porthole's loader. That loader, `loadWorld` in porthole's
`src/world/manifest.ts` at commit `2036525`, reads such a file when it is
run in node. On 1 January 2027 porthole itself, at commit `19dab42` and
served from a copy on the same machine, loaded the hall's file in a
headless Chromium through its `world` parameter and drew the boxes, with
no error in its console. That browser has no motion sensors, so porthole
fell back to dragging, and it starts there by looking above the horizon:
the two boxes that have a height stood in view, and the ground with the
footprints was a strip at the lower edge. The world has not been tried
on a phone, which is what porthole is for.

### 7.12 What the first version leaves out

These are limits of what is built, not decisions.

- **"Acts for" as a signed permission** (§5.1). A key signs for its own
  entity and for what that entity owns, and for nothing else. So a company
  is signed for by its owner alone, a club with no owner is signed for by
  nobody, and only the key of a place's owner rules the place.
- **Speech.** A visitor may speak (rule 2), and no event carries speech
  yet. ucomm's own messages can carry it in the same channel.
- **Giving and selling.** An entity keeps the owner it was made with (D16).
- **A place that lies in several larger places** (§4.2). A place can stand
  in one larger place as a place (§6.5). A square that lies in a district
  and in a parish at once would show as a clash.
- **Claims and time** (§8): observations, descriptions and twins. The
  Earth's frame is built (§4.6), and nothing is yet pinned to a date.
- **One log of an owner's own** that every place can read (§7.1). Each
  place learns of an entity from its own channel.
- **Recovery from a fork** (§7.7), and a way to end a place.
- **What the review of 25 December left open.** A second reader, set to
  break the first version, found sixteen faults. Those that are mended
  are written into the rules above. These stay.
  - Between two events of the owner's, the merge alone orders what the
    others sign (§7.5). So a steward's word about a guest's role can be
    dodged by pointing at older history, and one guest can move a plot in
    front of another's move, until an event of the owner's has read the
    word or the move. The owner can always remove.
  - A fork still ends a log, and with it what others built on the forked
    events, unless the owner's removal names one of the two (§7.7). So a
    steward whom nobody removed can undo his own yes. A guest can undo
    his own move the same way, and so take back ground that the owner
    has since given to somebody else. `tests/test_owners_clock.py` shows
    both. Q15 asks whether an event that the owner had read should stand
    against its twin.
  - A guest may bring in a helper of her own that holds no role. It is
    inside as her thing and can do nothing. Whether one who acts needs
    the owner's yes for itself is not decided.
  - A thing whose owner was destroyed in another place is filed with no
    owner. The owner shows as a clash.
  - A position may be open at one end, such as `east 5m..`. The page and
    the world file for porthole draw only what has both ends.
  - An agent reads a place's store, which holds neither clashes nor
    refusals. An agent that may act can ask for them in words: `root`
    lists the clashes and `log` the refusals. One that may only read
    cannot.
- **What the review of 1 January 2027 found.** A second review, by
  another reader, named two faults. Both were tried against the code, and
  both held.
  - *Backdating.* Whoever pointed only at older history got an event in
    front of what the owner had said since. The owner's log now orders
    the place (§7.5, D30), which mends this as far as the owner had read.
    What it leaves is listed above: the merge still orders what others
    sign between two events of the owner's, and a fork still undoes what
    was built on it.
  - *A log that lapses.* An honest event points at the newest events of
    those who matter in the place, and at a stranger's newest (§9). If
    one of those logs can no longer be read, a new reader cannot tell
    where the events that point at it fall, nor any event built on
    those. So a guest whose log lapses keeps out, for every new reader,
    whoever came in after. So does a stranger who signs one event and
    lets it lapse. The reader is told that the place is not settled, and
    nothing that the owner signs can settle it. What helps today is the
    log itself: whoever kept a copy may publish it again (D17).
    `tests/test_unread.py` pins both cases. The review proposes a cure,
    which is not decided: now and then the owner signs the state as it
    stands, and a new reader starts from there (Q16). For the stranger's
    case there is a smaller one: honest events stop pointing at
    strangers' events (Q17).
- **What the review of the ordering rule found.** On the night of
  1 January 2027 a third reader was set to break D30 as built. The order
  held. On 1,549 generated histories it was the same for every order of
  arrival, each event of the owner's had its own past in front of it and
  nothing else, and every reader who lacked part of that past was told
  that the place is not settled. The faults lay around the rule. Six are
  mended, each with a test, and the same search found nothing new on
  1,400 histories afterwards.
  - *What an honest event pointed at* (§9). Strangers could keep a
    guest's event out of the owner's past. And an event that the rules
    had refused was tried again after each later event of the owner's.
    An honest event now points at the newest event that its author has
    read of everyone who matters, refused or not.
  - *The number that a removal names* (§7.7). The command line named the
    end of the removed one's log. That accepted an event that nobody can
    read in full, and it counted again when the owner let its author
    back in. The command line now names the last event that the owner
    has read.
  - *Three faults of the first version.* A steward's yes that named an
    event left out by a removal stopped the replay with an error, for
    every reader. A guest's chain of events that each point at nothing
    took time that grew with the square of its length. And an envelope
    built by hand could carry an event's bytes as text, keep its hash,
    and stand in for it.

  A fourth reader was then set to break these mends. It found five more
  points. Four are mended, each with a test, and the search found
  nothing new on 660 histories afterwards.
  - *A yes to a request whose past is unread* (§9). The yes pointed at
    the request all the same. The command line wrote no such yes, but
    the library under it kept one, and every later event of the owner's
    then had an unread event in its past. A yes now points at its
    request only if its author has read all of the request's past.
  - *The removal of a stranger* (§7.7). The removal named the stranger's
    last event and did not point at it. An event that the owner had read
    and refused then counted after the owner's next word for that key.
    A removal now points at the newest event that its author has read of
    the key it removes.
  - *Time.* To choose its pointers an author asked of each key whether
    it matters, and each answer went over everything inside. One pass
    now finds all who matter.
  - *Envelopes built by hand.* More values than hex text are written as
    a real event's are. The replay now takes a field only if it holds a
    value of the plain type itself.

  These stay.
  - A steward whom nobody removed can undo his own yes in a second way,
    with no twin. A thing that names his key is removed, and the removal
    names his newest number. Later he signs for the thing, and the
    removal falls on his key as far back as that number (§7.7). Q15 asks
    about both ways.
  - An event that no event of the owner's has in its past comes after
    each new event of the owner's, and is judged afresh there. That is
    so of a stranger's events, and of a guest's for as long as the
    owner's home cannot read all that they point at. Such an event can
    count long after it was signed, and two of them can change places
    when the owner reads one. In the guest's case a reader is told all
    the while that the place is not settled
    (`tests/test_owners_clock.py`).
  - One event that points at nothing spoils its author's log for good
    (§7.7).
  - One thing let in can make many keys matter. Every owner above a
    thing signs for it. The fourth reader let in one thing under a chain
    of three hundred helpers, each owned by the next. With one yes three
    hundred keys mattered, and the owner's next event carried a pointer
    for each that had signed something: 19 kilobytes of pointers.
    Nothing bounds such a chain yet.
  - The replay asks who matters once for each event whose past is
    unread, and each answer goes over everything inside. In a place
    with two thousand things, two thousand such events of a stranger's
    turn a replay of two and a half seconds into one of seven.
- **Swarm.** The logs lie in memory or in a directory. Nothing is
  uploaded, and no key is kept safely.
- **Replay from the first event, every time.** A reader keeps no state
  between two readings, and an author replays the place before each
  event it signs, to know what to point at. Four thousand events take
  about two seconds to replay on a laptop. A long-lived place will need
  a state that is kept and carried forward.
- **Who may look.** Every place is public (§7.2). Q19 asks whether a
  place can be closed.

## 8. The real world

**Decided:** the three words below (D11, D22). **Proposed:** the rest of
this section.

Inside the world ownership is exact (§6.1). Every link to something
outside, whether a physical bench, a land title or a real person, is a
claim that somebody signs and dates. Readers decide whom to believe. No key
reaches into a real bench, so nothing inside the world can make a record
and a real thing one and the same, or give them the same owner.

Three words say how closely a record follows the thing:

| Word | What it is | Updated |
|---|---|---|
| **Observation** | One dated statement: "on 24 December there was a bench at this spot". | Never |
| **Description** | A kept record of a real thing. Anyone can write one, several can stand side by side, and it may be out of date. | When its author likes |
| **Twin** | A description whose author undertakes to keep it in step with the thing. It names its source of measurements and its rhythm, so every reader can see from the log whether it is in step or overdue. | At the stated rhythm |

"Twin" is then a promise that can be checked, and a twin that misses its
rhythm visibly stops being one. This agrees with the Digital Twin
Consortium, which defines a twin as "synchronized at a specified frequency
and fidelity".

Four things hold for all three kinds of record:

- **A record belongs to whoever keeps it**, who need not own the thing. The
  city, a mapper and worldwatch can each keep a record of the same bench.
- **The strongest link runs from the thing to the record.** The keeper of
  the real bench fixes a tag to it that points at their record. The EU's
  battery passport, due from February 2027, works this way, with a QR code
  on the battery.
- **A claim can be given weight** with tools that exist: OntoDAG's signed
  provenance records, which each reader accepts or not by a trust list of
  their own, and factbond's bonds.
- **Imaginary entities stand beside these.** A place, a thing or an agent
  with no claim about the real world is imaginary, and each entity says
  which it is.

Earth data comes in four parts of very different size:

| Part | Size | When |
|---|---|---|
| Addresses of real places: `geo` and `in` | Tiny | Now, as specification |
| Observations: what happened where and when | Megabytes a year, in worldwatch's case | First real content |
| Geometry: buildings, terrain, 3D | Hundreds of gigabytes | Later, by reference, where someone pays for a place |
| A model that predicts | Computation, not state | Last, run by agents |

## 9. How it sits on Swarm

**Decided:** the place as a channel (D8); in memory first (D26); each
author pays for their own log (D17); BPS only saves time (D20).
**Proposed:** the rest.

| Part of the world | Made of |
|---|---|
| One author's events in one place | A signed, append-only log on a Swarm feed (ucomm's author log) |
| A place | A ucomm channel: a founding record (ucomm's "genesis"), the authors' logs, and the rule that merges them into one order |
| The present state of a place | That order replayed into an OntoDAG store; the store's root is the state |
| A claim about an entity | A signed record kept beside the store (OntoDAG's provenance) |
| Staying | A postage batch that somebody keeps paid |
| News that a log has grown | Reading the feed again, or a hint pushed over BPS, Swarm's pub/sub |
| Who is here right now | Live only, never stored: an extra that needs BPS or another live path |
| Money and sale | A chain, later |

**In memory first.** recordstore is already under both halves: ucomm keeps
each author's log as recordstore records, and an OntoDAG store is a
recordstore store. The first version therefore puts recordstore's in-memory
bytes store under the logs and under the state, and nothing touches a
network. Going onto Swarm later means putting recordstore's Bee store and
feed pointer in its place, with the code above them unchanged.

`checks/stack_in_memory.py` runs this end to end. Two authors sign seven
events into their own logs. Two readers collect the events in different
orders, merge them into the same order and reach the same root. An event
signed by someone who does not own the thing does not count, and an event
altered after signing does not verify.

**Why the order lives in the channel.** OntoDAG's own merge only grows: it
unites two stores and tidies the result (its contract, G2). It cannot carry
a move, because after such a merge the bench would be in both places. So
the order of events lives in the channel, where ucomm merges the logs by a
fixed rule. Each reader takes that order, works out the present facts
(where each entity is, whose it is) and files them. From the same filings
OntoDAG reaches the same root in whatever order they arrive (G9, G1), so
two readers who hold the same history hold the same 32 bytes.

**No root for the whole world.** A root names the state of one place, or of
the places and authors that one reader chose to read. Two readers who
choose alike hold the same root.

**Unknown is not empty** (D17). Proposed, and built on 25 December 2026
ahead of the network. A reader who could not read an author's log to the
end says so when it replays the place. The state then names that log, and
so does the store: a node for the log is filed under `unread(<place>)`, so
the root of such a reader cannot be taken for the root of one who read
everything. What the unread key signs for is shown where it was last
read, and marked `doubt(<place>)`: the kettle is not known, and it is not
gone. If the owner's log is the unread one, everything in the place is in
doubt.

A reader can also see for itself that something is missing, in three
ways.

It holds an author's fourth event and not the third. The later events then
wait, and count once the missing one is read. Such a gap puts the author's
things in doubt only if the author matters in the place: made it, owns it,
holds a role or has something inside. Otherwise a stranger could change
the root of any place by publishing a log with a hole in it. A fork is
different: two events with one number are the author's own doing, and that
log counts no further (§7.5).

Or it holds an accept and not the request that the accept names. Then
somebody came in and the reader cannot say who. The store files the
request's hash under `unread(<place>)`. Only the accept of one who may let
others in counts for this, so a stranger cannot stir up doubt. A steward
could, by accepting a request that nobody made; the owner's answer is to
remove that steward from before the event (rule 5).

Or it holds an event that counts and points at one it has not read. The
merge puts an event after all it points at, so where this one falls in the
order is then not known for sure, and neither is what it did. Bob has read
a stranger's log and his next move points at it. A reader who holds all of
Alice's and Bob's events, and not the stranger's, may put Bob's move
before the move of another guest, where a reader who holds everything
puts it after. So the first reader is not settled: the store files the
unread event's hash under `unread(<place>)`, and what Bob signs for is in
doubt. This counts only behind the events of those who matter in the
place, or did when the event fell. Behind an event of the owner's log it
always counts, since what the owner had read orders the place (§7.5). A
stranger who points at nothing stirs up no doubt. A guest who points at
an event that does not exist does: no reader can ever read it, and the
place would stay unsettled for good. The owner's removal ends that. An
honest author points at no event whose past is unread, so no event of
the owner's has read the pointing event, and the removal names the
number of the event before it (§7.7). The pointing event is shut out by
number, with all that Bob signed after it, and stays shut out if Alice
lets Bob back in. What Bob signs from then on is another matter. Each of
his events points at the one before, so each has the unreadable event
in its past, and the place is unsettled again as soon as one counts.
Alice can remove him once more. Under that key, Bob can sign nothing
that settles.

The same holds for an event that the rules refused. Alice gives Bob a
role. A reader who holds her log and not his does not know Bob, and
refuses her word, where a reader of both logs counts it. Her word points
at Bob's making, so the first reader sees that it lacks an event, and
says so.

**What an honest event points at.** Five things.

- The author's own event before it.
- Of everyone who matters in the place, the newest event whose whole
  past the author has read, whether the rules took that event or refused
  it. One that another of these already has in its past is left out.
- Of the strangers' events, the newest that count and that no other such
  event points at, as far as room is left. These two kinds share
  thirty-two pointers, and only those who matter may take more.
- For a yes, the request it answers; and the making of the entity that
  it names. Each only if the author has read its whole past.
- For a removal of one who acts, the newest event that the author has
  read of the key it removes, though that key may be a stranger's. The
  number that the removal names is then never above what the removal
  has in its past (§7.7).

The second kind is how an author says what it has read, and the owner's
log orders the place by that (§7.5). Until 1 January 2027 an honest
event pointed only at the newest events that counted and that nothing
else pointed at. Strangers could then keep a guest's event out of the
owner's past. One signed an event that pointed at the guest's newest,
and thirty-three more signed newer events, so that the owner's next
event had no room for the first one's. Carol's move away then came
after Alice's yes to the next comer, which found the ground still taken.
The review of the rule showed this (§7.12).

An honest event points at no stranger's event that does not count.
Otherwise a stranger's events, which not every reader holds, would
settle where an honest event falls, and three thousand of them would
swell the next honest event to 200 kilobytes. Nobody builds on an event
whose own past is unread: a yes does not count while that is so of its
request, nor a role while it is so of the entity's making. A stranger
can sign a making that points at nothing, and the owner's word about
that stranger would otherwise be unsure for good.

Nor does an honest event point at such an event. Until 1 January 2027 a
yes pointed at its request whatever the request pointed at. An owner who
answered a request that pointed at nothing then had an unread event in
the past of every later event of the owner's log. Honest guests stopped
pointing at the owner's newest events, and a guest who was removed and
let back in stayed shut out. Now the yes comes before such a request
and finds none (§7.12).

A place that nobody founded files nothing. If its reader could not read
all of it, the store files the place alone, marked as in doubt, with what
was not read.

**Language.** The first version would be in Python, like ucomm and OntoDAG,
which it builds on.

Facts about Swarm that shape this, checked on 24 December 2026:

- A feed has one owner, so a log has one signer. Nobody can delete from
  Swarm, and data lasts while a postage batch pays for it.
- Whoever holds the chunks of a log can upload them again under a batch of
  their own, and they return at the same addresses.
- BPS shipped in Bee 2.8.4 on 14 December 2026. One
  broker relays a channel, and the broker must be a full node. By default a
  channel takes 1,024 subscriber streams, its list of publishers must fit
  one chunk (186 addresses), and the broker drops a channel after ten idle
  minutes. The broker keeps no history. Every message is a signed chunk, so
  a broker can withhold a message but cannot forge one.
- The local node runs Bee 2.8.3 as a light node, so it cannot use BPS yet.
- Bee's dev mode has been removed upstream. Development runs on in-memory
  stores, as the tests of ucomm and OntoDAG do.
- Swarm intends to move its postage contracts from Gnosis Chain to Ethereum
  mainnet in summer 2027.

## 10. What already exists

| Project | What it gives |
|---|---|
| ucomm | The channel: per-author append-only logs, a merge rule, and parameters fixed at the founding, with every event one signed envelope. Logs on Swarm feeds work. Its path for hints has an interface and no backend yet. |
| OntoDAG 0.35.1 | The store and its canonical root; space and time; questions; signed claims with a reader's trust list; read tools for AI agents over MCP. |
| recordstore | A versioned store of records over content-addressed bytes, with an in-memory form. ucomm's logs and OntoDAG's stores both sit on it. |
| worldwatch | Learns the normal behaviour of the world's observable systems and reports surprises, by H3 cell or named entity. A candidate first writer of Earth observations. |
| porthole | A 3D view. Its `world.json` has a geographic origin and a frame in metres. For later. |
| swarm-kit | Data structures over the Freedom browser's `window.swarm`. |
| swarm-collaborative-docs | Documents edited together over Swarm. Its rule for reading feeds, that a failed read means unknown and never absent, is the one Q4 adopts. |
| factbond, loopmarket | Bonds on claims, and markets. They wait with markets. |
| Freedom browser | The browser in which a page of the world would run. |
| Bee | The Swarm node. |

## 11. Open questions

Seven are open: Q15 to Q21, put on 1 January 2027 after the second
review and Peter's remarks of that day. Q2 to Q13 were answered on 24
December 2026 and Q14 on the 25th. They are kept at the end of this
section, because the reasons are there.

### Open

#### Q15. Does an event that the owner had read stand against a later twin?

**Open.**

Example: Bob moves his plot away, and Alice, who has read that, gives
Carol the ground that he left. Bob then signs a second event under the
number of his move. Two events with one number end Bob's log at that
number (§7.5). So his move no longer counts, his plot never left, and
Alice's yes to Carol finds the ground taken
(`tests/test_owners_clock.py`). A removal has a rule for this already
(§7.7): of two such events, the one that the removal had read stands.

There is a second way, with no twin (§7.12). A guest's gnome names Bob's
key, and Alice removes the gnome: her removal names Bob's newest number.
Bob, a steward, then lets Carol in, and Alice reads that and builds on
it. Months later Bob signs one event for the gnome. The old removal now
falls on his key as far back as its number, and his yes to Carol counts
no more.

- **A. The one that the owner read first stands.** Of two events with one
  author and one number, the one that an earlier event of the owner's log
  has in its past counts, and the other is left out. If one event of the
  owner's read both, or none read either, the fork ends the log as now.
  For: it is D30 applied to twins, so that what the owner had read stays,
  in its place and in its author's log. No new kind of event. The
  removal's rule becomes a case of it. Against: a fork then costs its
  author nothing, where today it costs the rest of the log. And it is one
  more rule that reads the owner's log. For the second way the like rule
  would be: a removal that falls on a key only later does not reach back
  past what the owner's events since have read and counted.
- **B. As now.** A fork ends the log, and the owner's answer is to remove
  its author and name the event to keep. For: nothing to build. Against:
  until the owner sees the fork and removes, it has undone what others
  built on the old event. The cost of a fork does not deter the one who
  forks to get exactly that.
- **C. Wait for the owner's checkpoint** (Q16), which would name the last
  event counted for each author. For: one mechanism for forks and for
  lapsed logs. Against: between two checkpoints the hole stays, and Q16
  is the larger step.

Recommendation: A, for both ways. They are the two ways that Claude
knows in which somebody can change what had counted in the past of an
event of the owner's. The review of the rule searched generated
histories for a third and found none (§7.12). The removal already works
so.

#### Q16. Should the owner sign checkpoints that a new reader starts from?

**Open.** The review of 1 January 2027 proposes it.

Example: Bob, a guest, lets his log lapse. A new reader can no longer
count Carol, who came in after him (§7.12). And every reader replays a
place from its first event, every time, however long it has lived.

- **A. A checkpoint.** Now and then the owner signs an event that names
  the state as it stands: the root of the store, a record of what the
  replay must carry on with (who is inside and where, the roles, the
  requests that wait, who is shut out), and for each author the number
  and hash of the last event that counted. A reader may start from a
  checkpoint and then needs only the events after it. For: a log that
  lapsed before the checkpoint no longer matters to a new reader. The
  replay stays short. It fits D30, since the owner's log is the clock
  already and a checkpoint is one of its events. Against: a reader who
  starts there takes the owner's word for all that came before, and an
  owner could sign a state that never was. Two limits would have to
  hold. A checkpoint is never the proof of whose a thing is: each
  entity's making, signed by its maker, travels with the checkpoint and
  is checked as now. And whoever holds the older logs can replay them
  and show that a checkpoint is false. It is a new kind of event, a new
  record with one spelling to keep, and the first thing in swarmverse
  that a reader does not check in full.
- **B. No checkpoint.** Anyone may publish a log again (D17). The owner,
  or any guest, keeps a copy of each log that their events point at, and
  pays to keep it readable. For: nothing new to trust. Against: whoever
  cares must hold and pay for every log since the founding, the replay
  grows without end, and a log that nobody kept is lost with all that
  was built on it.

Recommendation: A, with both limits, and D17 as it is: a reader who
holds the old logs still checks everything. It can be built in memory,
like the first version, before M2 puts the logs where they can lapse.

#### Q17. Should an honest event stop pointing at strangers' events?

**Open.**

Example: Mallory holds no role. She signs one event. Bob's next event
points at it, because an honest event points at the newest of the
strangers' events, up to thirty-two (§9). Carol comes in after that.
Mallory lets her event lapse. A new reader cannot count Carol (§7.12).

- **A. Stop.** An honest event points at its author's previous event, at
  the newest events of those who matter in the place, at the request it
  answers and at the making of the entity it names. For: a stranger can
  no longer keep anybody out with one event. Events get smaller, and the
  limit of thirty-two goes. Since D30 the order does not need these
  pointers: a stranger's event gets its place when the owner or a
  steward answers it. Against: nothing in the logs of those inside then
  leads to a stranger's request. The owner must learn of it some other
  way. On Swarm that way is needed in any case (Q20).
- **B. As now.** For: whoever reads the logs of those inside finds the
  strangers' events through them. Against: the fault stays.

Recommendation: A, decided together with Q20.

#### Q18. Does giving come next?

**Open.** Peter, on 1 January 2027: "property ownership can be more
complex than write permissions I think". Peter had asked what is left
for the project if authority is no more than permission to write. The
review of that day answers that property is the heart of swarmverse, and
a world one use of it. D16 says: one owner for life, and no giving yet.

Example: Alice gives her bench to Bob.

- **A. Design giving next, and build it in memory before M2.** For: a
  thing that changes hands and stays one thing is what a shared document
  with permissions does not give. The questions it raises shape the
  logs, so they cost less to answer before the logs are on Swarm: where
  a gift is recorded so that every place sees it (§7.12, "one log of an
  owner's own"), and what happens when Alice gives the bench twice.
  Against: it reverses D16. A bench given twice needs one order of its
  owners, which no single place has; §6.6 expects a chain for sale.
- **B. M2 first.** For: the first version reaches Swarm sooner, and
  giving is designed with real logs at hand. Against: the form of the
  logs may have to change afterwards.

Recommendation: A, as design before building: the questions that giving
raises, put one at a time.

#### Q19. Can a place be closed, so that only those inside read it?

**Open.** Peter, on 1 January 2027: "And you get “read permission”
(i.e. you hear things) simply by being in a place. So the owner can
control who can come into a room (or region) and that implies other
permissions." And: "People in a room should know who is in the room I
think. Usually". Today every place is public (§7.2).

Example: Alice's hall is closed. Bob is let in, and reads what is said
there and who is there. Mallory, outside, reads nothing.

- **A. A choice at the founding: open or closed.** An open place is as
  now. In a closed one the events are encrypted to those who hold a role.
  Reading follows the role, so the key changes only when the owner signs
  a yes or a removal. Who is inside is known to those inside and to
  nobody else. For: it is how a room works, and being let in then means
  something for reading too. Against: every author's log must be
  encrypted to a group that changes. On Swarm each publisher grants
  access to their own uploads (ACT), and taking it away works only for
  what comes later. A reader outside cannot check a closed place at all,
  so its root says something only to those inside.
- **B. Every place stays open for now.** For: nothing to build. Against:
  nothing private can be put in a place.

Recommendation: A, after M2, when the logs are on Swarm and ACT can be
tried with real nodes. Until then B is what is built.

#### Q20. On Swarm, how are a place's logs found and its owner reached?

**Open.** M2 needs both. Nobody can list the logs of a channel on Swarm
(see the smaller points below).

Example: Carol has never been in Alice's hall. She signs a request. Alice
must learn of it, and a reader who opens the hall later must find
Carol's log.

- **A. The owner's log leads to the others, and a doorbell takes the
  requests.** A pointer names the author's address and the event's number
  beside its hash, so that a reader who holds one event can fetch what it
  points at. Since D30 every event that comes before an event of the
  owner's is in that event's past. So a reader who starts from the
  owner's log learns of every author who matters, and reads each of
  their logs to its end. A stranger's request goes to one address that
  anyone may write to and the owner reads: the place's doorbell. On
  Swarm that is a GSOC. For: no list of members beside the history
  itself. Against: every pointer grows by an address and a number, and
  an open doorbell can be flooded.
- **B. The owner keeps a signed list of the authors' addresses.** For:
  one fetch gives every log. Against: a second record that can disagree
  with the events, and it does nothing for a stranger's request.

Recommendation: A, to be tried against a real node before it is fixed.
Claude has not checked how a GSOC behaves when many write to it, nor
what a pointer with an address costs in ucomm's envelope.

#### Q21. Should OntoDAG's pack declare `owned-by`, and not swarmverse?

**Open.** Peter, on 1 January 2027: "You introduce the dimension
\"of()\" here for property. But isn't OntoDAG (or its pack) a more
suitable place for it?" The name is decided (D31). Where it is declared
is not.

Today swarmverse declares nineteen names in every store before any fact
(`DECLARATIONS` in `src/swarmverse/filing.py`), and `owned-by` is one.

- **A. OntoDAG's `core` pack declares `owned-by`, and swarmverse's other
  names become a pack of their own.** For: in OntoDAG the name is the
  identity. Two projects that both file "owned by Alice" reach the same
  bytes only if they use one name, declared one way, and ownership is
  not swarmverse's alone. A pack has a version, so a store can say which
  names it was written with. Against: OntoDAG's prelude is kept small on
  purpose, so it would be the pack and not the prelude. A place's root
  then depends on the pack's version, which its founding record must fix
  as it fixes the registry's (§7.3). And one of swarmverse's names, `to`,
  is declared otherwise by another user of OntoDAG and would have to be
  renamed first.
- **B. swarmverse keeps declaring it.** For: nothing outside this
  repository changes. Against: the next project that files ownership
  picks a name of its own, and the two stores do not meet.

Recommendation: A, in two steps: `owned-by` into the `core` pack, then
swarmverse's own names as a pack. Both steps change OntoDAG's repository
and wait for Peter's word.

### Smaller points, for when building starts

- ucomm's main branch signs with the signer in `swarmfs`, which OntoDAG
  and recordstore already use (Peter, 24 December 2026), and since 25
  December it takes one spelling of a signature. Addresses and signatures
  stay the same, byte for byte. The ucomm on PyPI (0.0.1) still signs with
  the `swarm-bee` library.
- swarmverse's own package pulls in ucomm, recordstore and OntoDAG
  together. It takes ucomm from GitHub by commit until a ucomm with the new
  signing is released, and it cannot be released to PyPI itself before
  that.
- ucomm's list of channel profiles has no "place". The check and the
  package leave the profile unset, and the package binds the place's
  founding record into the channel's id through the nonce (§7.3).
- The rule that turns one of worldwatch's H3 cells into a rectangle.
  Built on 25 December 2026 (§4.7).
- **For M2: a hash does not say whose log holds the event.** A yes names
  its request by hash, and every event points at others by hash. On Swarm
  nobody can list the logs of a channel, so a reader who lacks such an
  event cannot tell where to look for it. An event that answers or points
  at another author's event should name that author's address too. The
  first version runs on one machine, where every log is at hand.
- Whether a person shows one key in every place, or a separate key in each
  so that their visits cannot be linked.
- OntoDAG's `±` takes the Earth's size for every body, so a position on an
  invented globe must be given as a rectangle for now. OntoDAG's journal
  for 24 December 2026 records this.

### Answered

#### Q2. Can the ground of the Earth be owned?

**Decided otherwise (D25).** Peter: "land should have an owner." The
recommendation below was not accepted. §6.5 takes its place.

Example: a stranger pins a marker to the street corner outside Alice's real
house.

- **A. Nobody can own ground.** Anyone may pin an entity or a place to any
  rectangle, several places can share a spot, and each reader chooses whose
  places and logs to read. For: it needs no registry, no chain and no race
  for the best addresses, and it is all that Swarm can enforce. Against:
  Alice cannot keep the stranger's marker off her corner. She can keep it
  out of her own place, and readers can ignore the stranger.
- **B. The first claim wins**, as with newly discovered land. For: plots
  become exclusive. Against: it needs one world-wide order of claims, which
  means a chain; it starts a race; and the winners have no tie to the real
  owners.
- **C. Ground follows real ownership.** For: it matches the real world,
  where, as Peter notes, little land has no owner. Against: somebody must
  certify who owns what, country by country. The world has no such
  authority, and whoever took the job would stand in everyone's way.

Recommendation: A, with C as claims. The real owner pins a place of their
own to the spot and has their title vouched for (§8), and readers who trust
the voucher prefer that place. The ground is then like the high seas: not
land that waits for its first claimant, but ground that nobody can claim,
on which a ship stays its owner's.

The consequence to accept: on bare ground, "it stays there" means that it
stays in its owner's log, seen by whoever reads that log. Nobody is made to
see it.

#### Q3. What is exclusive in the first version?

**Accepted (D16).**

Example: Alice wants to give her bench to Bob.

Recommendation: an entity has at most one owner and keeps that owner for
life. It is in one place at a time. Only its owner, or whoever acts for the
owner, moves it. There is no giving, no sale and no scarce plot. The two
signers concerned then settle every case, and the world needs no chain
beyond postage.

The alternative is to allow giving now. Between people who trust each other
two signatures would do. Between strangers a gift needs one agreed order of
events, or the giver could sign the same bench over twice. A chain sells
that order, and inside an owned place the place's owner could keep it.
Claude would add giving together with markets.

#### Q4. Who pays for a thing to stay, and what if the payment lapses?

**Accepted (D17).**

Example: Alice's postage batch runs out in March.

Recommendation: each author pays for their own log. Anyone who holds a copy
may upload it again under a batch of their own, so a place can keep its
guests' things alive. A log that cannot be read counts as unknown, never as
empty: the bench is "not known", not "gone". Runs on the real network wait
for a batch that Peter names.

The alternative is that the place pays for everything in it. That is
simpler for guests, and it makes the payer a gatekeeper.

#### Q5. Agents, people, or both first?

**Accepted (D18).**

Recommendation: both through one protocol, text first. Agents come in
through MCP tools, which OntoDAG already has for reading a store. People
come in through a command line. A page in the Freedom browser follows, and
porthole's 3D view comes later. Text is the one view in which people and
agents are equals, and agents are present when no person is.

#### Q6. What is in the first world?

**Accepted (D19).** The Earth layer needs a world with an owner (D27).

Recommendation: two invented rooms measured in metres, with a door between
them, and one Earth layer written by worldwatch. The rooms try out owned
places and their rules. The Earth layer tries out rectangles, time and
claims, which are the parts hardest to change later.

#### Q7. Is BPS needed, or does it only save time?

**Accepted (D20).**

Example: Alice moves her bench, and Bob's program should notice.

Recommendation: it only saves time. Everything lasting is written to feeds.
Bob's program can read the feed again every few seconds, or be told at once
over BPS. A missing broker then costs speed and nothing else. BPS would
fill ucomm's path for hints, which has no backend yet. A broker must be a
full node on Bee 2.8.4 or later.

The alternative is to make the world depend on BPS, for instance by
treating "who is present now" as something every place must show. Peter
expects BPS to matter: "It also reduces polling."

#### Q8. Are rules 2 to 5 for an owned place right?

**Accepted (D21).** Peter: "removal to home is agreed". What home means is
Q14.

Example: the association that owns a shared garden lets Alice in as a
guest, she brings her bench, and later the association removes her.

Recommendation: yes to all four (§7).

- Rule 2 answers Peter's "not all actions require a separate permission".
- Rule 3 answers "not sure where". The other choices are a holding area in
  the place, which makes the owner store what they wanted gone, and the
  place the thing came from, which may refuse it.
- Rule 4 stops a place from trapping what is not its owner's.
- Rule 5 stops a removed guest from acting on by pointing at old history.

#### Q9. Which words for records of real things?

**Accepted (D22).**

Recommendation: observation, description and twin, as in §8. "Record" would
do for "description". Claude prefers "description", because all three are
records.

#### Q10. Does the entity model hold?

**Accepted (D23).**

Example: a dog carries a stick into Alice's garden. The dog acts, is
Alice's, and owns nothing. The stick names no owner, so it counts as
Alice's.

Recommendation: yes to the four parts of §5 and §6.4: three separate facts;
one relation "acts for"; a list in the founding record of what the entity
can do; and a thing that does not act and names no owner counts as
belonging to the owner of the place.

#### Q11. Is a place a frame of reference?

**Accepted (D24).**

Example: a bench that is "in the square" today is given a one-metre
rectangle next year, and nothing said before becomes false.

Recommendation: yes, as §4.2 puts it. Containment alone would make the
Earth a later add-on. Coordinates everywhere would rule out a plain room.
The other choice, which Peter asked about, is connections only, as in
LambdaMOO, where "north" is only a word on a door. Claude advises against
it.

#### Q12. Who owns the land of the Earth to begin with?

**Decided: A (D27).** Peter: "Option A for Earth owner."

Example: Alice wants the plot of her real house.

- **A. Whoever founds a world over the Earth owns its land and hands out
  plots.** Several such worlds can exist, and each reader chooses which to
  look at. A plot is a place of its holder's own, pinned to a rectangle and
  let in by the world's owner, who keeps plots from overlapping. For: every
  piece of land has an owner from the first moment. It needs no chain,
  because the world owner's own log puts the hand-outs in order. Nobody
  rules the planet. It works in memory today. Against: there can be more
  than one Earth, so "the plot of Alice's house" exists once in each. A
  plot's holder depends on the world's owner, who can remove the plot,
  though not delete it.
- **B. One Earth, and the first claim on a chain wins.** For: one Earth,
  and a plot depends on no landlord. Against: a transaction for every
  claim. Famous addresses are raced for unless a claim costs money, and
  that is a market, which waits (D6). The winners have no tie to the real
  owners.
- **C. One Earth, and its land follows real ownership.** For: it matches
  the real world. Against: somebody must certify who owns what, country by
  country, and somebody must appoint the certifiers.
- **D. One Earth with one steward**, such as a foundation, which hands land
  down as a state does. For: simple. Against: one party stands over
  everything, which is the censor's lever.

Recommendation: A. It is the only one that needs neither a chain nor a
ruler, and it leaves B and D open: the owner of a world can later be a
contract, which gives B, or a group that everyone agrees on, which gives D.
For the first version Peter founds the first Earth, and worldwatch writes
its observations there with Peter's consent.

#### Q13. What is the project called?

**Decided: swarmverse (D28).** Peter: "Change name".

Peter asked whether "metaswarm" was all right and suggested "swarmverse".
Checked on 24 December 2026, before this repository was made:

- **metaswarm** is taken where it matters. `dsifry/metaswarm` is a
  framework that runs many AI coding agents. It has 461 stars on GitHub,
  was updated on 23 December 2026, holds the npm name, and ships as a
  plugin for Claude Code. metaswarm.com and metaswarm.org resolve. A world
  that AI agents share would be mistaken for it. The PyPI name is free. As
  a word it reads as "a swarm of swarms", and it brings Meta, the company,
  to mind.
- **swarmverse** is free as a package name on PyPI and on npm. PyPI has no
  near spelling of it among its 977,212 projects. The nearest neighbour is
  `swaRmverse`, an R package for the study of collective motion in animals.
  A handful of GitHub repositories with no following used the name, and
  swarmverse.com resolves. As a word it reads as "the universe on Swarm",
  after "Fediverse".

Recommendation: swarmverse. One caution: the name sounds like the whole of
Swarm, so it is worth a word with the Swarm Foundation before it is used in
public.

#### Q14. What does "home" mean?

**Decided: the owner's keeping (D29).** Peter chose it on 25 December 2026
from the three options below.

Example: the association that owns a shared garden removes Alice's bench
while Alice is away and her postage batch has run out.

- **A. The owner's keeping.** The bench is in no place. It is with Alice,
  and her own log is its record. For: everyone who can own has a log, so
  every thing has a home from the moment it is made. Removal takes one
  signature, the garden owner's, and never waits for Alice. Against: a thing
  at home has no position and nobody can see it anywhere, and "in one place
  at a time" gains the exception "or at home".
- **B. A home place for every owner.** Every owner sets up a place of their
  own, and a removed thing goes there. For: a thing is always in exactly
  one place, with a position, and can be visited. Against: the home place
  can be missing, or unreadable because its rent ran out, and then the
  garden's owner cannot get rid of the bench. Alice could even make her home
  refuse the bench, and so keep it in the garden. Every owner, a company or
  an AI agent too, must found and pay for a place before owning anything.
- **C. Both from the start.** The owner's keeping is the floor, and an
  owner may name a home place that is tried first, as LambdaMOO does. For:
  as safe as A, and a removed thing rests somewhere visible when its owner
  has a place. Against: two mechanisms to build and test in the first
  version, and to know where a removed thing is, a reader must replay the
  home place's log as well as the garden's.

Recommendation: A. It is the only choice where removing depends on nobody
but the remover, and a named home place can be added later without
changing it (§15).

## 12. Risks to keep in view

**Proposed.** Claude raised these, and none has been discussed.

- **Harm pinned to real places.** In 2019 Niantic settled a lawsuit by
  agreeing to take removal requests for game locations within 40 metres of
  a home. A world with no operator has nobody to make that promise for
  everyone. Owned land (D25) gives each spot someone who can: the owner of
  the land sends away what was pinned there. Against a hostile world laid
  over the same spot, the defences are that worlds of unknown owners are
  off until the reader turns them on, that each reader chooses whose labels
  to trust, and that staying costs rent.
- **Where people are.** Presence is location data. That is why "who is here
  right now" is never stored (§9).
- **Text from strangers.** AI agents will read text that strangers wrote.
  Typed state should be kept apart from free text, and every string should
  carry its author.
- **Silent loss.** A postage batch that runs out removes data without
  notice. A place whose rent lapsed should show it.
- **New gatekeepers.** A broker, an index or a list of labels can each
  become a chokepoint. Each should be replaceable, and caught when it
  withholds.

## 13. Decisions

All are Peter's: D1 to D28 on 24 December 2026, D29 on the 25th, and D30
and D31 on 1 January 2027.

| Id | Decision | Peter's words |
|---|---|---|
| D1 | The world is its state. 3D and displays are views. | "The emphasis is not on 3D visualisation or heads-up displays but the representation of the virtual world state itself." |
| D2 | The platform is Swarm: neutral, censorship resistant, decentralised. | "a neutral, censorship resistant, decentralised platform" |
| D3 | Persistence is the core. | "You put an object somewhere and it stays there. Otherwise it's not seen as a reality." |
| D4 | Canonical state is a selling point. | "Canonical can be a unique selling point (as in OntoDAG)." |
| D5 | Chain use stays low. | "the use of blockchain should be kept low to not make it expensive and slow" |
| D6 | Markets wait. | "This may be a future use case but let's keep it at the back of our minds for now" |
| D7 | Space is OntoDAG's space. | "yes, let's keep compatibility with ontodag space" |
| D8 | A place is a ucomm channel, and its present state is the channel replayed into an OntoDAG store. | "Sounds reasonable" |
| D9 | The owner of a place decides who and what comes in, and can remove both. | "the owner of the place should decide who and what they let in (Alice and bench). The owner can remove both" |
| D10 | Removing is not deleting. | "Deleting the bench is not OK either if it's Alice's bench" |
| D11 | "Twin" means a strong link that is kept up to date. | "The word twin implies a strong link between the real-world thing and the digital representation. I think the twin is updated with the state of the real-world object." |
| D12 | "Entity" is the general word. It covers agents and imaginary things, and some entities have no owner. | "we need something more general, such as entity", "maybe it should also include agents too", "it could include imaginary places and entities too", "some can be owned, others maybe not (e.g. sovereign agent)" |
| D13 | Acting and owning are separate. | Of animals: "They can act (in some limited way) but they may be owned, but some have no owners. And they don't own things" |
| D14 | A company acts through its people. | "A company can \"act\" in the sense that its owners or employees can act on its behalf." |
| D15 | A thing that does not act may have no owner. | "A rock in a desert does not act but it may not have an owner (unless the land itself has an owner)." |
| D16 | An entity has at most one owner, for life, and is in one place at a time. No giving or sale yet (Q3). | "Your recommendations for the open questions are accepted." |
| D17 | Each author pays for their own log, anyone may upload it again, and a log that cannot be read is unknown (Q4). | As D16 |
| D18 | People and AI agents both, through one protocol, text first (Q5). | As D16 |
| D19 | The first world is two invented rooms and one Earth layer written by worldwatch (Q6). | As D16 |
| D20 | BPS only saves time, and the feeds are the record (Q7). | As D16 |
| D21 | Rules 2 to 5 for an owned place: roles, removal home, free leaving, and the removal that wins (Q8). | As D16, and "removal to home is agreed" |
| D22 | The words are observation, description and twin (Q9). | As D16 |
| D23 | The entity model: three separate facts, "acts for", a list of what an entity can do, and a thing with no owner of its own belongs to the owner of the place (Q10). | As D16 |
| D24 | A place is a frame of reference: containment required, position and links optional (Q11). | As D16 |
| D25 | Land has an owner. Claude's recommendation for Q2 was not accepted. | "But land should have an owner." |
| D26 | The first version runs in memory. | "Yes, have it in memory first" |
| D27 | Whoever founds a world over the Earth owns its land and hands out plots. Several such worlds can exist (Q12, option A). | "Option A for Earth owner." |
| D28 | The project is called swarmverse (Q13). | "Change name", after "Is the name metaswarm ok? Maybe swarmverse better?" |
| D29 | Home is the owner's keeping: a thing at home is in no place, it is with its owner, and it needs nobody's consent (Q14, option A). | Chosen on 25 December 2026: "The owner's keeping". Peter had asked: "removal to home is agreed but it means everything needs a home. Is that a safe assumption?" |
| D30 | The owner's log is the place's clock: each event of the owner's comes before every event that it had not read (§7.5). | "yes", on 1 January 2027, to Claude's "Shall I build step 1's ordering rule now [...]?" Step 1 was "the owner's log as the place's clock". Of the second review Peter had said: "There are some good ideas here we can adopt, right?" |
| D31 | The relation that files an entity under its owner is called `owned-by`. It was `of`. | "owned-by is better than of, true." Peter had asked: "You introduce the dimension \"of()\" here for property. But isn't OntoDAG (or its pack) a more suitable place for it?" |

Remarks of Peter's that lean one way without deciding:

- On BPS: "BPS may be important [...]. It also reduces polling."
- On the Earth: "real Earth space has advantages"; the other choice Peter
  named is an invented "game space".
- On un-owned land: "At the moment there is not much unowned land. The High
  Seas (international waters) may come closest to it. Or undiscovered land
  of the past or asteroids (or planets?) in space."
- On consensus: "we may use the underlying blockchain (Gnosis chain now but
  there has been a decision to move Swarm to Ethereum.)"
- On storage: "Would you use recordstore? It has a memory version"
- On what the project is for, 1 January 2027: "So if authority is write
  permission and can be solved without a world, what is left for this
  project? How much does the spatial metaphor matter? And property
  ownership can be more complex than write permissions I think" (Q18).
- On reading, the same day: "And you get “read permission” (i.e. you
  hear things) simply by being in a place", and "People in a room should
  know who is in the room I think. Usually" (Q19).
- On distance, the same day: "A room is well defined. A more open space
  has degrees of distance. Or even a room can have some concept of
  distance. Maybe that is for later and let's start with what is simple."

## 14. Withdrawn

Kept here so that these do not creep back.

- **"No coordinates in the kernel"** (Claude). Too blunt. A position is
  optional, but its form is fixed from the start (§4).
- **Geohash cells for places on the Earth** (Claude). OntoDAG dropped them
  in 0.32.0, as Peter remembered.
- **"Twin" for any record of a real thing** (Claude). D11.
- **"Agents are owners, never objects"** (Claude). D12.
- **"Only an agent can own"** and **"what cannot act always has an
  owner"** (Claude). D13 to D15.
- **The Whanganui River as a precedent** for something that owns without
  acting (Claude). Peter: "just silly". A company makes the point.
- **"Nobody can own the ground of the Earth"** (Claude's recommendation for
  Q2). D25.
- **A thing with no owner on ground that nobody owns** (Claude). With all
  land owned there is no such ground (§6.4).
- **LambdaMOO as the model for space.** Peter offered it as "Just an idea".
  It has rooms and doors, and no sizes, positions or distances. It stays a
  reference for removal (§7.2).

## 15. Later

No order, and nothing here is decided.

- Giving, sale and markets, with a deed on a chain (§6.6).
- A home place that an owner names, tried before the owner's keeping
  (§7.1, Q14 option C).
- A contract on a chain, or a group that everyone agrees on, as the owner
  of a world over the Earth (Q12, options B and D).
- Picking up a thing that lies on another's land, and taming a wild
  animal. Both are a change of owner.
- Finding strangers' things at a spot. Swarm can say what a known author
  wrote, not who wrote about a place.
- Private places, by encryption (Q19).
- Distance inside a place, and what can be heard from how far. Peter:
  "Maybe that is for later and let's start with what is simple."
- Rules that a place can program. Until then, behaviour comes from agents
  that hold keys and write through the same logs as people.
- Geometry, and porthole as its view.
- Twins that are truly kept in step, and a model that predicts.
- Rent paid by a contract that anyone can pay into. Swarm's planned move of
  postage to Ethereum mainnet is expected to allow this.

## Sources

Swarm:
- [Bee v2.8.4 release](https://github.com/ethersphere/bee/releases/tag/v2.8.4)
- [Swarm Solstice 2026 post](https://www.ethswarm.org/blog/2026/swarm-solstice-2026-a-network-at-work-and-a-homecoming/)
- The BPS limits come from `pkg/bps/bps.go` and `pkg/bps/id.go` in the Bee
  source at `9fe772e9` (21 December 2026).

Names:
- [dsifry/metaswarm on GitHub](https://github.com/dsifry/metaswarm)
- [swaRmverse, the R package](https://github.com/marinapapa/swaRmverse)

Places and removal:
- [LambdaMOO help listing of 2 June 1993, `help @eject`](https://archive.netbsd.org/pub/pkgsrc-archive/distfiles/2026Q1/HelpSystem-02Jun93.txt)
- [Second Life Wiki: Inventory loss](https://wiki.secondlife.com/wiki/Inventory_loss)
- [Matrix Server-Server API: Soft failure](https://spec.matrix.org/latest/server-server-api/)

Ownership and land:
- [UN Convention on the Law of the Sea, Part VII (articles 89 and 92)](https://static.un.org/Depts/los/convention_agreements/texts/unclos/part7.htm)
- [Outer Space Treaty of 1967 (article II)](https://www.nasa.gov/history/SP-4225/documentation/cooperation/treaty.htm)
- [WIPO Magazine: NFTs and copyright](https://www.wipo.int/web/wipo-magazine/articles/non-fungible-tokens-nfts-and-copyright-42365)
- [ERC-8004: Trustless Agents](https://eips.ethereum.org/EIPS/eip-8004)
- [Engadget: the 2019 Pokémon Go settlement](https://www.engadget.com/2019/02/15/niantic-pokemon-go-trespassing-lawsuit-settlement/)

The real world:
- [Digital Twin Consortium: the definition of a digital twin](https://www.digitaltwinconsortium.org/initiatives/the-definition-of-a-digital-twin/)
- [European Commission: Digital Product Passport, batteries](https://single-market-economy.ec.europa.eu/single-market/digital-product-passport/batteries_en)
- [H3 indexing documentation](https://h3geo.org/docs/highlights/indexing)
- [Geoscience Australia: GDA2020 and plate motion](https://www.ga.gov.au/scientific-topics/positioning-navigation/geodesy/datums-projections/gda2020)
