"""Places as one page (docs/DESIGN.md, section 7.11): one file, no script,
nothing fetched from elsewhere, and the same bytes for the same state."""

import xml.etree.ElementTree as ET

from swarmverse.cli import main
from swarmverse.page import page
from swarmverse.world import World

HOUSE = (
    "person alice", "person bob", "place hall --as alice", "place kitchen --as alice",
    "thing bench --as alice", "put bench hall --at east=1m..2m,north=0m..1m --as alice",
    "thing hall-door --as alice",
    "put hall-door hall --at east=4m..5m,north=0m..0.2m --as alice",
    "door hall hall-door --to kitchen --as alice",
    "ask hall --as bob", "accept hall bob --role guest --as alice",
    "thing kettle --as bob", "put kettle hall --at east=3m..3.5m --as bob",
    "thing stool --as alice", "ask kitchen stool --as alice",
)


def build(tmp_path, lines=HOUSE):  # type: ignore[no-untyped-def]
    home = ["--home", str(tmp_path)]
    for line in lines:
        assert main([*home, *line.split()]) == 0, line
    return World(tmp_path)


def test_a_page_shows_the_places_as_they_stand(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = build(tmp_path)
    text = page(world, ["hall", "kitchen"])
    root = ET.fromstring(text.replace("<!DOCTYPE html>\n", ""))       # well formed
    assert root.tag == "html"
    assert root.find("head/title").text == "hall and kitchen - swarmverse"
    assert world.filed("hall", "kitchen").root in text
    sections = {section.get("id"): section for section in root.iter("section")}
    assert set(sections) == {"hall", "kitchen"}
    rows = [[cell.text or "" for cell in row] for row in sections["hall"].iter("tr")][1:]
    assert rows == [["bench", "alice", "", "east 1m..2m, north 0m..1m"],
                    ["bob", "", "guest", ""],
                    ["hall-door", "alice", "a door", "east 4m..5m, north 0m..0.2m"],
                    ["kettle", "bob", "", "east 3m..3.5m"]]
    assert "A place of alice's, measured in metres" in text
    assert 'hall-door leads to <a href="#kitchen">kitchen</a>' in text
    assert "<h3>Waiting to be let in</h3>" not in ET.tostring(sections["hall"], "unicode")
    kitchen = ET.tostring(sections["kitchen"], "unicode")
    assert "Nothing is inside." in kitchen and "Waiting to be let in" in kitchen
    assert "stool" in kitchen


def test_the_plan_draws_what_has_both_an_east_and_a_north_range(tmp_path) -> None:  # type: ignore[no-untyped-def]
    text = page(build(tmp_path), ["hall"])
    root = ET.fromstring(text.replace("<!DOCTYPE html>\n", ""))
    drawn = {rect.find("title").text: rect.get("class") for rect in root.iter("rect")}
    assert drawn == {"bench": "thing", "hall-door": "door"}     # the kettle has no north
    bench = next(rect for rect in root.iter("rect") if rect.find("title").text == "bench")
    door = next(rect for rect in root.iter("rect") if rect.find("title").text == "hall-door")
    assert float(bench.get("x")) < float(door.get("x"))          # east is to the right
    assert float(bench.get("width")) == float(door.get("width"))  # each is a metre wide
    assert float(bench.get("height")) > float(door.get("height"))


def test_the_page_is_one_file_with_no_script_and_nothing_fetched(tmp_path) -> None:  # type: ignore[no-untyped-def]
    text = page(build(tmp_path), ["hall", "kitchen"])
    lowered = text.lower()
    for word in ("<script", "http:", "https:", "src=", "@import", "url(", "<link", "<iframe"):
        assert word not in lowered, word


def test_the_same_state_gives_the_same_bytes(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = build(tmp_path)
    first = page(world, ["hall", "kitchen"])
    assert page(World(tmp_path), ["hall", "kitchen"]) == first
    assert page(world, ["hall", "kitchen", "hall"]) == first          # a name given twice
    assert main(["--home", str(tmp_path), *"remove hall bob --as alice".split()]) == 0
    after = page(World(tmp_path), ["hall", "kitchen"])
    assert after != first and "<h3>Removed</h3>" in after and "kettle" not in after


def test_a_world_over_the_earth_is_drawn_too(tmp_path) -> None:  # type: ignore[no-untyped-def]
    world = build(tmp_path, (
        "person alice", "person bob", "place globe --frame earth --as alice",
        "place cabin --as bob", "ask globe cabin --at geo=47.49..47.50,19.03..19.05 --as bob",
        "accept globe cabin --as alice",
        "thing mast --as alice", "put mast globe --at geo=47.4979,19.0402 --as alice"))
    text = page(world, ["globe"])
    root = ET.fromstring(text.replace("<!DOCTYPE html>\n", ""))
    assert "over the Earth" in text
    drawn = {rect.find("title").text: rect.get("class") for rect in root.iter("rect")}
    assert drawn == {"cabin": "place", "mast": "thing"}
    rows = [[cell.text or "" for cell in row] for row in root.iter("tr")][1:]
    assert rows[0] == ["cabin", "bob", "a place", "geo 47.49..47.5,19.03..19.05"]


def test_the_command_writes_the_page(tmp_path, capsys) -> None:  # type: ignore[no-untyped-def]
    build(tmp_path)
    capsys.readouterr()
    home = ["--home", str(tmp_path)]
    assert main([*home, "page", "hall"]) == 0
    printed = capsys.readouterr().out
    assert printed.startswith("<!DOCTYPE html>") and printed.rstrip().endswith("</html>")
    out = tmp_path / "hall.html"
    assert main([*home, "page", "hall", "kitchen", "--out", str(out)]) == 0
    assert capsys.readouterr().out.strip() == f"wrote {out}"
    assert out.read_text(encoding="utf-8") == page(World(tmp_path), ["hall", "kitchen"])
    assert main([*home, "page", "attic"]) == 1
