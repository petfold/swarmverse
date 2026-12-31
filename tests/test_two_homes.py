"""Two homes on one machine: each holds one person's key, and they hand each
other nothing but a place's founding record and their own logs.

On Swarm a log will be a feed that its author writes and anybody reads
(docs/DESIGN.md, section 9). Here a log is a folder, and reading the feed is
copying the folder from its author's home."""

import shutil
from pathlib import Path

import pytest
from ucomm.signing import address_of

from swarmverse import events
from swarmverse import world as world_module
from swarmverse.cli import main, run_as
from swarmverse.entity import Founding
from swarmverse.world import World, WorldError


class Homes:
    """The homes under one folder, by the name of whoever lives there."""

    def __init__(self, base: Path) -> None:
        self.base = base

    def __getitem__(self, who: str) -> World:
        """The home of `who`, opened afresh, as each command opens it."""
        return World(self.base / who)

    def read(self, reader: str, *authors: str) -> None:
        """`reader` reads the logs of `authors`: for each key that an
        author's home holds, the log as it stands there. Nobody hands on a
        log that is not their own, so no copy is older than its author's."""
        for author in authors:
            home = self[author]
            for name in home.names("keys"):
                address = address_of(home.signer(name))
                log = home.home / "logs" / address
                if log.is_dir():
                    shutil.copytree(log, self.base / reader / "logs" / address,
                                    dirs_exist_ok=True)

    def run(self, who: str, line: str, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
        """One command in the home of `who`: the exit code and what it said."""
        code = main(["--home", str(self.base / who), *line.split()])
        captured = capsys.readouterr()
        return code, (captured.out + captured.err).strip()


def spelt(world: World, founding: Founding) -> str:
    """How a home that has no name for the entity spells it."""
    return f"{founding.name}~{founding.entity_id()[:8]}"


@pytest.fixture
def homes(tmp_path: Path) -> Homes:
    """Alice's home holds her key, her hall and her bench in it. Bob's home
    holds his key and has learned of the hall."""
    homes = Homes(tmp_path)
    alice = homes["alice"]
    alice.person("alice")
    alice.found("alice", "hall")
    alice.thing("alice", "bench", "alice")
    alice.know("hall", "bench")
    alice.act("alice", "hall", events.move(alice.entity("bench").entity_id(),
                                           at={"east": "1m..2m"}))
    bob = homes["bob"]
    bob.person("bob")
    assert bob.learn(alice.place("hall")) == "hall"
    return homes


def bob_comes_in(homes: Homes) -> None:
    """Bob asks from his home, and Alice says yes from hers. Each home has
    read the other's log at the end."""
    homes.read("bob", "alice")
    bob = homes["bob"]
    bob.know("hall", "bob")
    bob.act("bob", "hall", events.ask(bob.entity("bob").entity_id()))
    homes.read("alice", "bob")
    alice = homes["alice"]
    (request,) = alice.state("hall").asks
    alice.act("alice", "hall", events.accept(request, role="guest"))
    homes.read("bob", "alice")


# --- one root ---------------------------------------------------------------------

def test_two_homes_that_hand_each_other_only_logs_reach_one_root(homes: Homes) -> None:
    assert homes["alice"].names("keys") == ["alice"]
    assert homes["bob"].names("keys") == ["bob"]
    # Before Bob's home has read anything the hall is not founded there.
    assert not homes["bob"].state("hall").founded
    homes.read("bob", "alice")
    assert homes["bob"].filed("hall").root == homes["alice"].filed("hall").root

    bob_comes_in(homes)
    ours, theirs = homes["alice"].state("hall"), homes["bob"].state("hall")
    bob = homes["bob"].entity("bob").entity_id()
    assert ours.settled and theirs.settled and ours.refusals == theirs.refusals == []
    assert ours.roles == theirs.roles == {bob: "guest"}
    assert ours.inside == theirs.inside and bob in ours.inside
    assert ours.order == theirs.order
    assert homes["alice"].filed("hall").root == homes["bob"].filed("hall").root


def test_a_home_that_has_not_read_the_newest_log_stands_where_it_last_read(
        homes: Homes) -> None:
    homes.read("bob", "alice")
    before = homes["bob"].filed("hall").root
    alice = homes["alice"]
    alice.act("alice", "hall", events.move(alice.entity("bench").entity_id(),
                                           at={"east": "3m..4m"}))
    assert homes["bob"].filed("hall").root == before != alice.filed("hall").root
    homes.read("bob", "alice")
    assert homes["bob"].filed("hall").root == alice.filed("hall").root


def test_a_home_that_lacks_a_log_says_whose_event_pointed_at_it(
        homes: Homes, capsys: pytest.CaptureFixture[str]) -> None:
    """Carol comes in too, and moves. Bob's home reads Alice's log and not
    Carol's: the hall is not settled there (decision D17), and the view
    says what was not read."""
    bob_comes_in(homes)
    carol = homes["carol"]
    carol.person("carol")
    carol.learn(homes["alice"].place("hall"))
    homes.read("carol", "alice", "bob")
    carol.know("hall", "carol")
    herself = carol.entity("carol")
    carol.act("carol", "hall", events.ask(herself.entity_id()))
    homes.read("alice", "carol")
    alice = homes["alice"]
    (request,) = alice.state("hall").asks
    alice.act("alice", "hall", events.accept(request, role="guest"))
    homes.read("carol", "alice")
    homes["carol"].act("carol", "hall", events.move(herself.entity_id(), at={"east": "0m..1m"}))
    move = max((env for env in homes["carol"].events("hall") if env.author == herself.key),
               key=lambda env: env.seq).event_hash()
    homes.read("alice", "carol")
    # Alice's next event points at Carol's move, as an honest event does.
    alice = homes["alice"]
    alice.act("alice", "hall", events.move(alice.entity("bench").entity_id(),
                                           at={"east": "3m..4m"}))

    homes.read("bob", "alice")
    state = homes["bob"].state("hall")
    assert not state.settled and state.unmet == {request}
    assert state.missing == {move: {alice.entity("alice").key}}
    assert herself.entity_id() not in state.inside
    code, text = homes.run("bob", "look hall", capsys)
    who = spelt(homes["bob"], alice.entity("alice"))
    assert code == 0 and text.endswith(f"""
not settled: this home has not read everything
  an event that {who} pointed at was not read: {move[:8]}
  a request that was answered was not read: {request[:8]}""")

    homes.read("bob", "carol")
    assert homes["bob"].state("hall").settled
    assert homes["bob"].filed("hall").root == alice.filed("hall").root


# --- the names of what others made ----------------------------------------------------

def test_an_entity_made_elsewhere_goes_by_its_makers_name_and_digits(homes: Homes) -> None:
    bob_comes_in(homes)
    alice, bob = homes["alice"], homes["bob"]
    hers, bench = alice.entity("alice"), alice.entity("bench")
    # A name that the home has not read a record for is digits and no more.
    assert bob.name_of(bench.entity_id()) == bench.entity_id()[:8]
    bob.state("hall")
    assert bob.name_of(bench.entity_id()) == f"bench~{bench.entity_id()[:8]}"
    assert spelt(bob, bench) == f"bench~{bench.entity_id()[:8]}"
    assert bob.name_of(hers.entity_id()) == spelt(bob, hers)
    assert bob.name_of(bob.entity("bob").entity_id()) == "bob"
    # The hall is a place that Bob's home knows by name.
    assert bob.name_of(alice.place("hall").place_id) == "hall"
    # In Alice's home it is Bob who was made elsewhere.
    alice.state("hall")
    assert alice.name_of(bob.entity("bob").entity_id()) == spelt(alice, bob.entity("bob"))

    # The spelling names the entity wherever a name does.
    assert homes["bob"].entity(spelt(bob, bench)) == bench
    assert homes["bob"].owner(spelt(bob, bench)) == hers.entity_id()
    assert homes["bob"].where(spelt(bob, bench)) == ["hall"]
    assert homes["bob"].entity(f"bench~{bench.entity_id()[:3]}") == bench
    assert homes["bob"].entity(f"bench~{bench.entity_id()}") == bench


def test_a_spelling_that_names_nothing_is_refused(homes: Homes) -> None:
    bob_comes_in(homes)
    bob = homes["bob"]
    bench = homes["alice"].entity("bench").entity_id()
    with pytest.raises(WorldError, match="no place that this home knows has an entity"):
        bob.entity("bench~" + ("0" if bench[0] != "0" else "1"))
    with pytest.raises(WorldError, match="no place that this home knows has an entity"):
        bob.entity(f"seat~{bench[:8]}")                 # the digits fit, the name does not
    for wrong in ("bench~", "~" + bench[:8], "bench~XYZ", "bench~" + bench + "0",
                  f"bench~{bench[:8]}~"):
        with pytest.raises(WorldError, match="is not a name"):
            bob.entity(wrong)


def test_the_views_show_who_was_made_elsewhere(
        homes: Homes, capsys: pytest.CaptureFixture[str]) -> None:
    bob_comes_in(homes)
    alice, bob = homes["alice"], homes["bob"]
    her, bench = spelt(bob, alice.entity("alice")), spelt(bob, alice.entity("bench"))
    root = bob.filed("hall").root
    code, text = homes.run("bob", "look hall", capsys)
    assert code == 0 and text == f"""\
hall: a place of {her}'s, measured along east, north, up
root {root}

inside
  {bench}  {her}'s  east 1m..2m
  bob             guest"""
    code, text = homes.run("bob", "log hall", capsys)
    request = bob.state("hall").counted[5]
    assert code == 0 and text == f"""\
yes  {her} 1: make {her}
yes  {her} 2: make hall, {her}'s, a place
yes  {her} 3: make {bench}, {her}'s
yes  {her} 4: move {bench} at east 1m..2m
yes  bob 1: make bob
yes  bob 2: ask bob
yes  {her} 5: accept {request[:8]} as guest"""
    assert homes.run("bob", f"where {bench}", capsys) == (0, f"{bench} is in hall")
    assert homes.run("bob", f"find hall --where owned-by({her})", capsys) == (
        0, f"{bench}\nhall")
    # In the page too.
    code, text = homes.run("bob", "page hall", capsys)
    assert code == 0 and bench in text and her in text


def test_one_acts_on_what_was_made_elsewhere_by_its_spelling(
        homes: Homes, capsys: pytest.CaptureFixture[str]) -> None:
    """Alice lets Bob in from her command line, where Bob has no name."""
    homes.read("bob", "alice")
    assert homes.run("bob", "ask hall --as bob", capsys) == (0, "bob asks to be let into hall")
    homes.read("alice", "bob")
    him = spelt(homes["alice"], homes["bob"].entity("bob"))
    assert homes.run("alice", "accept hall bob --as alice", capsys) == (
        1, "swarmverse: this home knows no entity called bob")
    assert homes.run("alice", f"accept hall {him} --role guest --as alice", capsys) == (
        0, f"{him} is in hall as guest")
    assert homes.run("alice", f"give hall {him} steward --as alice", capsys) == (
        0, f"{him} is steward in hall")
    # What is another's stays another's: the rules of the place decide.
    homes.read("bob", "alice")
    bench = spelt(homes["bob"], homes["alice"].entity("bench"))
    assert homes.run("bob", f"put {bench} hall --at east=3m..4m --as bob", capsys) == (
        1, "swarmverse: not done: the author does not act for this entity")
    assert homes.run("alice", f"remove hall {him} --as alice", capsys) == (
        0, f"{him} is removed from hall; out went {him}")
    homes.read("bob", "alice")
    assert homes["bob"].filed("hall").root == homes["alice"].filed("hall").root


# --- a name of the home's own ---------------------------------------------------------

def test_a_home_gives_what_was_made_elsewhere_a_name_of_its_own(
        homes: Homes, capsys: pytest.CaptureFixture[str]) -> None:
    bob_comes_in(homes)
    alice = homes["alice"]
    her, bench = spelt(alice, alice.entity("alice")), spelt(alice, alice.entity("bench"))
    assert homes.run("bob", f"name {her} Alice", capsys) == (
        1, "swarmverse: 'Alice' is not a name: use lower-case letters, digits and hyphens, "
           "starting with a letter")
    assert homes.run("bob", f"name {her}", capsys) == (0, f"this home now knows {her} as alice")
    assert homes.run("bob", f"name {bench} seat", capsys) == (
        0, f"this home now knows {bench} as seat")
    bob = homes["bob"]
    assert bob.entity("alice") == alice.entity("alice") and bob.owner("alice") is None
    assert bob.entity("seat") == alice.entity("bench")
    assert bob.owner("seat") == alice.entity("alice").entity_id()
    assert bob.names("keys") == ["bob"]                     # a name, and no key
    code, text = homes.run("bob", "look hall", capsys)
    assert code == 0 and text.splitlines()[0].startswith("hall: a place of alice's")
    assert "  bob   guest" in text and "  seat  alice's  east 1m..2m" in text
    assert homes.run("bob", "find hall --where owned-by(alice)", capsys) == (0, "hall\nseat")
    assert homes.run("bob", "find hall --where in(hall)", capsys) == (0, "bob\nseat")
    assert homes.run("bob", "where seat", capsys) == (0, "seat is in hall")
    # The name is this home's alone: the state and its root are as they were.
    assert bob.filed("hall").root == alice.filed("hall").root

    for line, why in (
        (f"name {bench} chair", "this home knows that entity as seat already"),
        ("name ghost~1234", "no place that this home knows has an entity called ghost~1234"),
        ("name seat chair", "'seat' is not a name: an entity that was made elsewhere is "
                            "spelt like bob~5243eae7"),
    ):
        assert homes.run("bob", line, capsys) == (1, f"swarmverse: {why}")


def test_an_agent_reads_the_spelling_and_gives_no_names(homes: Homes) -> None:
    """Who is who in a home is its reader's judgement, not an agent's."""
    bob_comes_in(homes)
    her = spelt(homes["bob"], homes["alice"].entity("alice"))
    assert f"hall: a place of {her}'s" in run_as(homes.base / "bob", "bob", ["look", "hall"])
    with pytest.raises(WorldError, match="'name' is not a command an agent may give"):
        run_as(homes.base / "bob", "bob", ["name", her])
    assert homes["bob"].names("entities") == ["bob"]


def test_a_name_that_the_home_has_given_is_not_given_twice(
        homes: Homes, capsys: pytest.CaptureFixture[str]) -> None:
    bob_comes_in(homes)
    bench = spelt(homes["alice"], homes["alice"].entity("bench"))
    for taken in ("bob", "hall"):
        assert homes.run("bob", f"name {bench} {taken}", capsys) == (
            1, f"swarmverse: this home knows a {taken} already; choose another name")


def test_a_strangers_entity_cannot_pass_for_one_that_has_a_name_here(
        homes: Homes, capsys: pytest.CaptureFixture[str]) -> None:
    """Mallory calls herself alice and asks to be let in. In Bob's home the
    name alice is the one Bob gave, and Mallory's entity keeps its digits.
    In a home that has named neither, the digits tell the two apart."""
    bob_comes_in(homes)
    mallory = homes["mallory"]
    mallory.person("alice")
    mallory.learn(homes["alice"].place("hall"))
    homes.read("mallory", "alice", "bob")
    mallory.know("hall", "alice")
    mallory.act("alice", "hall", events.ask(mallory.entity("alice").entity_id()))
    real, fake = homes["alice"].entity("alice"), mallory.entity("alice")
    assert real != fake and real.name == fake.name == "alice"

    assert homes.run("bob", f"name {spelt(homes['bob'], real)}", capsys)[0] == 0
    homes.read("bob", "mallory")
    bob = homes["bob"]
    state = bob.state("hall")
    assert bob.name_of(real.entity_id()) == "alice"
    assert bob.name_of(fake.entity_id()) == spelt(bob, fake) != "alice"
    assert bob.entity("alice") == real
    code, text = homes.run("bob", "look hall", capsys)
    assert code == 0 and f"waiting to be let in\n  {spelt(bob, fake)}" in text
    assert [asked.entity for asked in state.asks.values()] == [fake.entity_id()]
    # Bob cannot give Mallory's entity the name that is taken.
    assert homes.run("bob", f"name {spelt(bob, fake)}", capsys) == (
        1, "swarmverse: this home knows a alice already; choose another name")

    carol = homes["carol"]
    carol.person("carol")
    carol.learn(homes["alice"].place("hall"))
    homes.read("carol", "alice", "bob", "mallory")
    carol.state("hall")
    assert {carol.name_of(real.entity_id()), carol.name_of(fake.entity_id())} == {
        spelt(carol, real), spelt(carol, fake)}
    assert carol.entity(spelt(carol, fake)) == fake


def test_more_digits_are_shown_when_eight_would_not_tell_two_apart(
        homes: Homes, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two ids that share their first eight digits take work to find, so the
    test shows one digit at a time: of seventeen entities with one name, two
    must share their first digit."""
    monkeypatch.setattr(world_module, "DIGITS", 1)
    twins = []
    for n in range(17):
        home = homes[f"twin-{n}"]
        twins.append(home.person("twin"))
        home.learn(homes["alice"].place("hall"))
        homes.read(f"twin-{n}", "alice")
        home.know("hall", "twin")
        homes.read("bob", f"twin-{n}")
    homes.read("bob", "alice")
    bob = homes["bob"]
    bob.state("hall")
    names = {founding.entity_id(): bob.name_of(founding.entity_id()) for founding in twins}
    assert len(set(names.values())) == 17
    assert any(len(name) > len("twin~0") for name in names.values())
    for entity, name in names.items():
        assert entity.startswith(name.removeprefix("twin~"))
        assert bob.entity(name).entity_id() == entity
    shared = next(name for name in names.values() if len(name) > len("twin~0"))
    with pytest.raises(WorldError, match="fits [0-9]+ entities: give more digits of the id"):
        bob.entity(shared[:len("twin~0")])


def test_a_record_alone_does_not_say_whose_key_signed(
        homes: Homes, capsys: pytest.CaptureFixture[str]) -> None:
    """Mallory makes helpers whose records name Carol's key. Carol's key has
    signed for none of them, so no view calls Carol's events theirs."""
    bob_comes_in(homes)
    carol = homes["carol"]
    carol.person("carol")
    carol.learn(homes["alice"].place("hall"))
    homes.read("carol", "alice", "bob")
    carol.know("hall", "carol")
    mallory = homes["mallory"]
    mallory.person("mallory")
    mallory.learn(homes["alice"].place("hall"))
    homes.read("mallory", "alice", "bob", "carol")
    mallory.know("hall", "mallory")
    herself = mallory.entity("mallory")
    decoys = [Founding(maker=herself.maker, name=f"decoy-{n}", key=carol.entity("carol").key,
                       can=("move", "speak")) for n in range(12)]
    for decoy in decoys:
        mallory.act("mallory", "hall", events.make(decoy, owner=herself.entity_id()))
    homes.read("bob", "carol", "mallory")
    bob = homes["bob"]
    state = bob.state("hall")
    assert len([entity for entity in state.known
                if state.known[entity].founding.name.startswith("decoy-")]) == 12
    code, text = homes.run("bob", "log hall", capsys)
    who = spelt(bob, carol.entity("carol"))
    assert code == 0 and f"yes  {who} 1: make {who}" in text.splitlines()
    assert not any(line.split()[1].startswith("decoy-") for line in text.splitlines())
    # Nor does a name that Bob gives one of them make Carol's events its own.
    assert homes.run("bob", f"name {spelt(bob, decoys[0])} helper", capsys)[0] == 0
    code, text = homes.run("bob", "log hall", capsys)
    assert code == 0 and f"yes  {who} 1: make {who}" in text.splitlines()
    assert not any(line.split()[1] == "helper" for line in text.splitlines())
    assert f"make helper, {spelt(bob, herself)}'s" in text
