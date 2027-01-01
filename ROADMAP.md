# swarmverse roadmap

A ticked box is done, or decided by Peter. The steps under M1 to M4 are
Claude's proposal for carrying out what is decided. Section numbers (§),
decisions (D) and questions (Q) point into
[docs/DESIGN.md](docs/DESIGN.md).

Last updated 1 January 2027.

## Status at a glance

- [ ] **M0: design.** Thirty-one points decided. Seven questions are
      open, put on 1 January 2027 after a second review (Q15 to Q21).
      Some sections are still Claude's proposals, and DESIGN.md marks
      them.
- [ ] **M1: one world in memory.** Built on 25 December 2026, then
      attacked by a second reader and mended. A review of 1 January 2027
      named two more faults: one is mended (D30) and one stays (§7.12).
      The night after, a third reader attacked D30 as built and a
      fourth attacked the mends: the order held, and ten faults around
      it are mended. The choices made in building and mending are
      proposals (DESIGN.md §7.3 to §7.12). Two boxes are open: a "place"
      profile in ucomm, which lies in another repository, and the points
      that the reviews left open.
- [ ] **M2: on Swarm.** One box is built in memory. The rest waits for a
      postage batch that Peter names.
- [ ] **M3: the Earth layer.** The Earth's frame, plots and the rule from
      an H3 cell to a rectangle are built in memory. The first Earth is
      Peter's to found.
- [ ] **M4: in the browser.** A page and a world file for porthole can be
      written, and porthole has drawn the file in a desktop browser.
      Nothing is on Swarm, tried in the Freedom browser, or tried on a
      phone.
- [ ] **Later.** Nothing is decided, so there is nothing to tick
      (DESIGN.md §15).

## M0: design

### To decide

Seven questions wait for Peter. DESIGN.md §11 puts each with an example,
the options and a recommendation.

- [ ] **Q15** Does an event that the owner had read stand against a later
      twin? Recommended: yes.
- [ ] **Q16** Should the owner sign checkpoints that a new reader starts
      from? Recommended: yes, with two limits.
- [ ] **Q17** Should an honest event stop pointing at strangers' events?
      Recommended: yes, decided together with Q20.
- [ ] **Q18** Does giving come next? Recommended: design it next.
- [ ] **Q19** Can a place be closed, so that only those inside read it?
      Recommended: yes, after M2.
- [ ] **Q20** On Swarm, how are a place's logs found and its owner
      reached? Recommended: through the owner's log, and a doorbell.
- [ ] **Q21** Should OntoDAG's pack declare `owned-by`, and not
      swarmverse? Recommended: yes, in two steps.

### Decided

- [x] **D1** The world is its state; 3D and displays are views (§1).
- [x] **D2** The platform is Swarm: neutral, censorship resistant,
      decentralised (§1).
- [x] **D3** Persistence is the core: a thing stays where it was put (§1).
- [x] **D4** Canonical state is a selling point (§3).
- [x] **D5** Chain use stays low (§3).
- [x] **D6** Markets wait (§2).
- [x] **D7** Space is OntoDAG's space (§4).
- [x] **D8** A place is a ucomm channel, replayed into an OntoDAG store
      (§7).
- [x] **D9** The owner of a place decides who and what comes in, and can
      remove both (§7).
- [x] **D10** Removing is not deleting (§7).
- [x] **D11** "Twin" means a strong link that is kept up to date (§8).
- [x] **D12** "Entity" is the general word; it covers agents and imaginary
      things, and some entities have no owner (§5).
- [x] **D13** Acting and owning are separate (§5).
- [x] **D14** A company acts through its people (§5).
- [x] **D15** A thing that does not act may have no owner of its own
      (§6.4).
- [x] **D16** One owner for life and one place at a time; no giving yet
      (was Q3).
- [x] **D17** Each author pays for their own log; anyone may upload it
      again; a log that cannot be read is unknown (was Q4).
- [x] **D18** People and AI agents both, text first (was Q5).
- [x] **D19** The first world: two invented rooms and one Earth layer from
      worldwatch (was Q6).
- [x] **D20** BPS only saves time, and the feeds are the record (was Q7).
- [x] **D21** Rules 2 to 5 for an owned place: roles, removal home, free
      leaving, and the removal that wins (was Q8).
- [x] **D22** The words observation, description and twin (was Q9).
- [x] **D23** The entity model: three separate facts, one relation "acts
      for", and a list of what an entity can do (was Q10).
- [x] **D24** A place is a frame of reference: containment required,
      position and links optional (was Q11).
- [x] **D25** Land has an owner (§6.5). This replaces the recommendation
      for Q2, which Peter did not accept.
- [x] **D26** The first version runs in memory (§9).
- [x] **D27** Whoever founds a world over the Earth owns its land and hands
      out plots; several such worlds can exist (was Q12, §6.5).
- [x] **D28** The project is called swarmverse (was Q13).
- [x] **D29** Home is the owner's keeping: in no place, with its owner,
      needing nobody's consent (was Q14, §7.1).
- [x] **D30** The owner's log is the place's clock: each event of the
      owner's comes before all that it had not read (§7.5).
- [x] **D31** The relation that files an entity under its owner is called
      `owned-by` (§5.6).

### Done along the way

- [x] Read the sibling projects and the present state of Swarm, including
      the BPS source in Bee.
- [x] Checked OntoDAG 0.35.1 by running it: space, ownership, and the
      three facts about an entity (`checks/`).
- [x] Wrote up the design (`docs/DESIGN.md`).
- [x] Ran the planned stack end to end in memory: signed events in ucomm
      logs on recordstore, merged, replayed and filed in OntoDAG, with two
      readers reaching one root (`checks/stack_in_memory.py`).
- [x] Renamed the project from metaswarm, added the BSD 3-Clause licence
      and made the repository public.

## M1: one world in memory

No network. recordstore's in-memory store lies under the logs and under the
state (§9).

- [x] A Python package with tests, laid out like ucomm and OntoDAG. It
      depends on ucomm, recordstore and OntoDAG, which no other package
      pulls in together (§11, smaller points). CI runs the tests, ruff and
      mypy on Python 3.11 and 3.12.
- [x] The four scripts in `checks/` turned into tests. The scripts stay,
      because DESIGN.md cites them; `tests/test_checks.py` runs them and
      holds the results the design leans on.
- [x] The founding record of an entity, and its id, which holds neither the
      owner nor the place (§5.5). The record also holds a name that the
      maker gives, which is Claude's addition.
- [x] A place as a ucomm channel. Its founding record names the owner, the
      frame, the roles and OntoDAG's registry version (§7.3, §4.3).
- [ ] A "place" profile in ucomm. M1 does not wait for it: the channel
      leaves the profile unset and carries the hash of the founding record
      in its nonce (§7.3).
- [x] The events: make, ask to enter and accept, move, leave, remove, give
      and withdraw a role, destroy (§7.4). An author signs them into a log
      of its own, one for each place, kept in the author's record store.
- [x] Replay: the channel's order, then the present facts, then an OntoDAG
      store with `in`, `owned-by` and positions, then a root (§7.5, §9).
- [x] The world's own rules, checked at replay: one place at a time, at
      most one owner, and only what may own owns (§4.3, §5.6, §6.3, §7.5).
      Where places that are read together disagree about an entity, neither
      claim is filed and the clash is listed.
- [x] A thing with no owner of its own belongs to the owner of the place
      (§6.4, §7.5).
- [x] Home as the owner's keeping, and removal that sends things home
      (§7.1, §7.6, D29). Destroying, which is the owner's alone, is built
      with it.
- [x] The removal that wins: nothing signed after it counts (§7, rule 5;
      §7.7). A test runs the attack that the rule is there to stop.
- [x] A test that the same events, arriving in any order, give the same
      root: a property test over generated histories (§7.5).
- [x] Two rooms measured in metres, with a door between them (D19, §7.8).
      A door is a thing with one more event, `link`.
- [x] A command line for people (D18, §7.9): `swarmverse`, which keeps a
      world in one directory and shows it as text.
- [x] A place's store served to AI agents through OntoDAG's MCP tools
      (D18, §7.10): `swarmverse serve`, read-only.
- [x] Agents act through the same server when it is started with a signer:
      one tool, `act`, takes the commands of the command line (§7.10).
- [x] A second reader set to break the first version. It found sixteen
      faults, each shown by a script. Each is mended in a commit of its
      own, with a test and a rule in DESIGN.md. §7.12 lists what the mends
      leave open.
- [x] The owner's log as the place's clock (D30, §7.5). Built on 1
      January 2027, after a second review showed a guest taking back
      ground by pointing at older history. A test runs that attack, and a
      property test holds the order on generated histories.
- [x] The second fault of that review pinned by tests as it stands: a
      log that lapses keeps out whoever came in after it (§7.12).
- [x] A third reader set to break the owner's clock as built, on the
      night of 1 January 2027. The order held on 1,549 generated
      histories. Six faults around it are mended, each in a commit with
      a test: what an honest event points at (§9), the number that a
      removal names (§7.7), an error that stopped the replay, a slow
      walk, and an envelope that stood in for another event. §7.12
      lists what stays.
- [x] A fourth reader set to break those mends, the same night. It found
      five more points. Four are mended, each in a commit with a test: a
      yes to a request whose past is unread (§9), the removal of a
      stranger (§7.7), the time to choose what an event points at, and
      more envelopes built by hand. The fifth stays (§7.12): one thing
      let in can make many keys matter.
- [ ] The points that the reviews left open (§7.12): what others sign
      between two events of the owner's, a fork or a late-falling
      removal that undoes what others built on an event (Q15), a log
      that lapses (Q16, Q17), whether a helper needs the owner's yes
      for itself, and how long a chain of owners above one thing may be.
      They wait for Peter's word.

## M2: on Swarm

The Bee node used for this work is on mainnet, with real funds. Buying or
topping up a postage batch happens only on Peter's word, and every upload
waits for a batch that Peter names.

Three open questions bear on this milestone and are best answered before
the logs take their form on Swarm: checkpoints (Q16), pointers at
strangers' events (Q17), and how a place's logs are found and its owner
reached (Q20).

- [ ] recordstore's Bee store and feed pointer in place of the in-memory
      store, with the code above them unchanged (§9).
- [ ] Each author's log on a Swarm feed, through ucomm's Bee backend.
- [x] A log that cannot be read counts as unknown, never as empty (D17,
      §9). Built in memory: the reader says which logs it could not read,
      and the state and its root say so too. The part that notices a log
      out of reach on Swarm comes with the two boxes above.
- [ ] A second party uploads a log again under a batch of its own, and the
      log returns at the same addresses (D17).
- [x] Two homes on one machine reach the same root for the same place.
      Each holds one person's key, and they hand each other only the
      place's founding record and their own logs, as folders (§7.9).
      Built on 1 January 2027. A home shows what others made by its
      maker's name and digits of its id, and can give it a name of its
      own.
- [ ] Two machines reach the same root for the same place.
- [ ] A place shows when its rent has lapsed (§12).
- [ ] Hints over BPS, through ucomm's path for hints (D20). This needs a
      broker: a full node on Bee 2.8.4 or later.

## M3: the Earth layer

The steps follow D27.

- [x] The Earth's frame: a place whose positions are rectangles of latitude
      and longitude, spelt by OntoDAG (§4.6). Built in memory.
- [ ] The first Earth: a world over the Earth's frame, founded and owned by
      Peter (D27).
- [x] Plots: a place set down in a world over the Earth, pinned to a
      rectangle. The replay refuses a place on ground where another place
      stands (§6.5). Built in memory, in an invented world.
- [ ] A plot handed out in the first Earth (D27).
- [x] The rule that turns one of worldwatch's H3 cells into a rectangle
      (§4.5, §4.7).
- [ ] worldwatch writes observations as signed, dated claims filed under
      rectangles, with the consent of the Earth's owner (§8, D19).
- [ ] A reader chooses which worlds to look at, and worlds of unknown
      owners stay off until the reader turns them on (§12). This waits
      for a way to come across a world unasked. Today a home learns of a
      place only by founding it or by going to a door that leads there,
      and each is the reader's own choice. Since 1 January 2027 a home
      can tell whom it knows: those it has given a name (§7.9).
- [ ] A first description of a real thing, vouched for by the thing's
      keeper (§8).
- [ ] A first twin, with its source and rhythm named, and "overdue" shown
      when it falls behind (§8).

## M4: in the browser

- [x] Places as one page: `swarmverse page` writes a single HTML file
      with no script, the same bytes for the same state (§7.11). Not yet
      on Swarm.
- [ ] A page of the world in the Freedom browser.
- [x] A place measured in metres written as porthole's `world.json`:
      `swarmverse porthole` (§7.11). porthole's loader reads the file in
      node, and on 1 January 2027 porthole drew it in a headless desktop
      browser.
- [ ] porthole as the 3D view of a place that has a local frame. Still
      to do: try it on a phone, and put the file where porthole can
      fetch it.
