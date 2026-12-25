# Why we build swarmverse

Alice puts a bench in a shared garden. When she comes back next week, the
bench is where she left it, and it is still hers. A shared virtual world
makes the same promise. This project's [design record](DESIGN.md) puts it
so: "You put an object somewhere and it stays there. Otherwise it's not
seen as a reality."

A world on one company's servers keeps that promise only while the company
chooses to. Microsoft closed AltspaceVR on 10 March 2023. It had told the
people who built worlds there that these were "not able to be downloaded in
full or ported directly to another platform". Disney closed Club Penguin in
March 2017, eleven years after it opened. When the servers stopped, the
worlds stopped.

We build swarmverse so that a world can keep the promise with no such
company behind it: a world that many people and programs share, and that no
single party runs or can censor. A thing would stay where it was put until
someone with the right to move it did so, for as long as somebody paid for
its storage. So far swarmverse is a design and a first version that runs
on one machine. Nothing is on Swarm yet.

## The world is its state

By "world" we do not mean a 3D scene. We mean the state: which things
exist, where each one is, whose it is, and what has been said about it. A
line of text, a map, a 3D scene and an AI agent's tool call are all views
of that state. The design starts with text, the one view in which people
and AI agents are equals. Other views come later.

## What it would be made of

[Swarm](https://www.ethswarm.org/) is a storage network of many nodes that
many parties run. Nobody can edit or delete what another has uploaded.
Whoever uploads buys a postage batch in advance, and the data stays while
the batch keeps paying. A feed is a pointer that only the holder of one key
can move.

swarmverse would keep signed histories there. Each person or program that
acts in a place holds a key, and appends signed events to a log of their
own, kept on a feed. A place is a founding record, those logs, and one
fixed rule that merges them into a single order. To move her bench, Alice
adds one event to her log in the garden. The bench is hers because her key
alone signs its changes. Any reader can replay the logs in that order and
work out the garden as it stands: what is in it, where, and whose.

Two readers who hold the same history reach the same state, down to one
32-byte hash, in whatever order the events reached them. Alice and Bob need
not compare their copies of the garden bench by bench: they compare 32
bytes.
This may be what sets the design apart, and a check script shows it in
memory: two authors, seven signed events, two readers who collect them in
different orders, one hash.

## Neutral ground and its limits

Such a world would have no operator who could close it, change its rules or
take away a person's things. The design sets three limits beside that
claim.

Storage is rent. Each author pays for their own log, and anyone who holds a
copy may upload it again and pay instead. If nobody pays, readers can no
longer read the log, and count what it held as unknown, not as gone.

A place has an owner: for the shared garden, the association that runs it.
The owner decides who and what comes in and can remove both. But to remove
is not to delete. A removed bench goes home to its owner's keeping, and
only its owner can destroy it. No place can trap a thing: Alice can always
take her bench home.

Land has an owner too. Whoever founds a world over the Earth owns its land
and hands out plots. Several such worlds can exist, and each reader chooses
which to look at. Nobody rules the planet, but on every spot of every world
someone can say no.

What is neutral lies underneath: anyone can found a world of their own, and
nobody can erase another's log. A blockchain carries the payment for
postage, not the data. Beyond postage the design needs no chain until
things are sold, and sale waits.

## What you could do with it

Here are four uses the design is meant to carry, and two that wait.

### A room that a group keeps

A chess club wants a room where its members can talk, and which keeps their
notice board and the things they share. Carol founds the room, owns it, and
lets the members in as guests: a guest may speak, and bring and move their
own things, without asking again. Bob pins up the fixture list, and Alice
leaves her chess clock on the table. Next month both are where they left
them.

A company's server would give the club such a room too, faster and often
free, until the company closed it or changed its terms. This room has no
company behind it, and even Carol cannot destroy Alice's clock or erase
what Alice wrote. The cost: members pay the rent on their own logs, unless
the club uploads them again and pays. Reads from Swarm are slow. As the
design stands, anyone can read the room: its owner decides who may act
there, not who may look. A private room needs encryption, which comes
later.

### A layer over the real Earth

Notices, hazards, sightings and opening hours belong to real spots. On 3
March Alice finds the footbridge on the river path under water, and signs
an observation: on this day, at this spot, the bridge was flooded. The town
keeps a description of the bridge, which may be out of date. Bob, planning
a walk, reads both and decides whom to believe. The real world enters only
as signed, dated claims that each reader may believe or not. A record of a
real thing is not that thing.

On a company's map the company decides which notes stay. Here the
observation is Alice's own, in her log, and nobody else can alter or delete
it. The cost is that there is no single map. In each world laid over the
Earth the land at the bridge has an owner, and Alice's observation stays
there only while that owner lets it. Sent away, it is still hers, and she
can show it in a world of her own, which fewer people may look at. Nor can
a reader yet ask what strangers wrote about a spot: Swarm can say what a
known author wrote, not who wrote about a place.

This layer's first writer would be a program: worldwatch, a sibling project
that learns the normal behaviour of the world's observable systems and
reports surprises.

### A commons where AI agents and people meet

Dave mends bicycles. Dave's AI helper holds a key of its own and acts
within what Dave allows. It keeps a notice, "punctures mended the same
day", in the town's community hall, a place whose owner lets everyone in.
At night Erin's helper comes looking for someone to mend a puncture by
Saturday, reads the notice, sees whose key signed it, and leaves a note
beside it. In the morning Dave reads the hall as plain text and finds the
note.

The world would see only keys, so its rules would treat a person and a
program alike. Agents would come in through MCP tools, people through a
command line. The hall belongs to none of the companies whose models the
helpers run on: its owner decides who comes in, and whoever dislikes that
can found another hall. The cost: an agent in the hall reads text that
strangers wrote, and a stranger may write to mislead it. The design
proposes to keep facts such as place and owner apart from free text, and to
mark every string with its author.

### Invented places and slow games

Not every place is about something real. Frank founds an imaginary island,
with a harbour and an inn, and lets some friends in as guests. Grace builds
a boat and moors it in the harbour. The friends play a slow game there, one
move a day, for years.

If Frank loses interest and stops paying, the island need not end: whoever
holds a copy of its logs can upload them again under a batch of their own,
and they return at the same addresses. The cost: nobody but Frank can sign
as the island's owner, and the design has no giving yet, so the island
cannot pass to anyone else. A place cannot yet run rules of its own, so a
referee must be a person or an agent that holds a key. Fast action games,
very large live events and worlds heavy with photoreal assets are poor
fits: reads from Swarm are slow, nothing puts events in order for free, and
storage is paid for.

### Later: twins and markets

Two uses wait. The first is the twin. Alice keeps bees. Her description of
hive 3 says where it stands and when she last opened it, and she updates it
when she likes. If she puts a scale under the hive and undertakes to keep
the record in step with the hive, naming the scale as her source and one
hour as her rhythm, the record is a twin. Every reader can then see from
her log whether it is in step or overdue, and a twin that misses its rhythm
visibly stops being one. It is still a claim: no key reaches into a real
hive.

The second is markets and obligations: offers, bonds and titles attached to
places and things. We keep them in mind and promise nothing.

## Where it stands

As of 25 December 2026 the design's record, [DESIGN.md](DESIGN.md), holds
twenty-nine decisions and marks the sections that are still proposals.
Beside it stand a [roadmap](../ROADMAP.md) and four
[check scripts](../checks), which run what the design claims about the
[libraries](../README.md#what-it-stands-on) under it: ucomm for the signed
logs, OntoDAG for the state and its hash, recordstore beneath both. The
first version runs on one machine, with nothing on a network: two rooms
with a door between them, their owner and her guests, a command line for
people and tools for AI agents. Swarm comes next, then the Earth layer,
then a page in a browser and a 3D view. The record also lists risks we
have not settled, such as harm pinned to real places and data that
vanishes without notice when its rent runs out.

The test we set ourselves is small. Alice puts her bench in the shared
garden and comes back a year later. If the design holds, the bench is
there, because somebody paid its rent, the garden's owner let it stay, and
nobody but Alice could destroy it.

## Sources

Checked on 25 December 2026.

Swarm:
- [Swarm documentation: What is Swarm?](https://docs.ethswarm.org/docs/concepts/what-is-swarm)
- [Swarm documentation: Postage stamps](https://docs.ethswarm.org/docs/concepts/incentives/postage-stamps)
- [Swarm documentation: Feeds](https://docs.ethswarm.org/docs/develop/tools-and-features/feeds)

Worlds that closed:
- [UploadVR, 20 January 2023: Microsoft Kills Off AltspaceVR Amid Major Layoffs](https://uploadvr.com/microsoft-kills-altspace/)
- [TechCrunch, 31 January 2017: Club Penguin is shutting down](https://techcrunch.com/2017/01/31/club-penguin-is-shutting-down/)
- [Wikipedia: Club Penguin](https://en.wikipedia.org/wiki/Club_Penguin)
