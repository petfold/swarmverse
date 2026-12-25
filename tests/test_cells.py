"""The rule that turns a cell of a grid into a rectangle (docs/DESIGN.md,
section 4.5). The rectangle holds the whole cell, and its sides lie on a
decimal grid."""

from fractions import Fraction

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from swarmverse.cells import DIGITS, around, cell_rectangle
from swarmverse.cli import main
from swarmverse.place import PositionError

# The corners of the H3 cell 821e07fffffffff, which holds Budapest, as the
# h3 library gives them: about 160 km across.
BUDAPEST = "821e07fffffffff"
CORNERS = ((49.899182136699345, 16.60604685346276), (48.388122500459744, 15.817383557718511),
           (47.234678825099884, 17.489487896493493), (47.57213992693464, 19.952960563687107),
           (49.074366924050075, 20.8228860838409), (50.24865423658936, 19.151349829527774))


def inside(lat: float, lon: float, rect: str) -> bool:
    latitudes, longitudes = rect.split(",")
    south, north = (Fraction(number) for number in latitudes.split(".."))
    west, east = (Fraction(number) for number in longitudes.split(".."))
    y, x = Fraction(repr(lat)), Fraction(repr(lon))
    if not south <= y <= north:
        return False
    return west <= x <= east if west <= east else (x >= west or x <= east)


def test_a_cell_becomes_the_smallest_rectangle_on_the_grid_that_holds_it() -> None:
    assert around(CORNERS, 2) == "47.23..50.25,15.81..20.83"
    assert around(CORNERS, 0) == "47..51,15..21"
    assert around(CORNERS, 4) == "47.2346..50.2487,15.8173..20.8229"
    assert all(inside(lat, lon, around(CORNERS, 2)) for lat, lon in CORNERS)


def test_corners_on_the_grid_stay_where_they_are() -> None:
    assert around([(10, 20), (10, 21), (11, 21), (11, 20)], 0)[-6:] == "20..21"
    triangle = [(47.49, 19.03), (47.49, 19.05), (47.5, 19.04)]
    assert around(triangle, 2) == "47.49..47.5,19.03..19.05"


def test_a_side_can_reach_nearer_the_pole_than_its_ends() -> None:
    """The top of this square runs along a great circle, which lies north of
    the parallel through its two ends: by 0.00015 of a degree at the
    middle. The rectangle steps out to hold it."""
    square = [(-1, -1), (-1, 1), (1, 1), (1, -1)]
    assert around(square, 3) == "-1.001..1.001,-1..1"
    assert around(square, 5) == "-1.00016..1.00016,-1..1"
    # Further north and wider, the bulge is plain: the side between the
    # two corners at 70 degrees reaches 70.28, since tan(70) / cos(10) is
    # the tangent of that latitude.
    far_north = [(60, 0), (60, 20), (70, 20), (70, 0)]
    assert around(far_north, 1) == "60..70.3,0..20"


def test_a_cell_across_the_180th_meridian() -> None:
    assert around([(-1, 179), (-1, -179), (1, -179), (1, 179)], 0) == "-2..2,179..-179"
    assert around([(-1, -179), (1, -179), (1, 179), (-1, 179)], 0) == "-2..2,179..-179"


def test_a_cell_that_holds_a_pole_is_a_cap() -> None:
    assert around([(88, 0), (88, 90), (88, 180), (88, -90)], 0) == "88..90,-180..180"
    south = [(-88.5, 0), (-88.5, -90), (-88.5, 180), (-88.5, 90)]
    assert around(south, 1) == "-90..-88.5,-180..180"


@pytest.mark.parametrize("corners", [
    [(0, 0), (1, 1)],                           # two corners
    [(0, 0), (1, 1), (91, 0)],                  # no such latitude
    [(0, 0), (1, 1), (0, 181)],                 # no such longitude
    [(0, 0), (1, 1), (float("nan"), 0)],
    [(0, 0), (1, 1), (True, 0)],
    [(0, 0), (1, 1), (0, 0, 0)],
    [(0, 0), (1, 1), "ab"],
    "abc",
    None,
])
def test_what_is_no_cell_is_refused(corners: object) -> None:
    with pytest.raises(PositionError):
        around(corners, 2)  # type: ignore[arg-type]


@pytest.mark.parametrize("digits", [-1, 10, 2.0, True, None])
def test_the_grid_has_nought_to_nine_places(digits: object) -> None:
    with pytest.raises(PositionError):
        around(CORNERS, digits)  # type: ignore[arg-type]


def test_an_h3_cell_gets_the_grid_that_suits_its_size() -> None:
    h3 = pytest.importorskip("h3")
    assert h3.cell_to_boundary(BUDAPEST) == CORNERS
    assert cell_rectangle(BUDAPEST) == "47.23..50.25,15.81..20.83"
    street = h3.latlng_to_cell(47.4979, 19.0402, 9)         # about 170 m across
    assert cell_rectangle(street) == around(h3.cell_to_boundary(street), 5)
    assert len(DIGITS) == 16
    for wrong in ("", "budapest", "821e07ffffffffff", 7, None):
        with pytest.raises(PositionError):
            cell_rectangle(wrong)


def test_the_cells_at_the_poles_and_across_the_180th_meridian() -> None:
    h3 = pytest.importorskip("h3")
    for resolution in (0, 2, 5):
        assert cell_rectangle(h3.latlng_to_cell(90, 0, resolution)).endswith("..90,-180..180")
        assert cell_rectangle(h3.latlng_to_cell(-90, 0, resolution)).startswith("-90..")
    west, east = cell_rectangle(h3.latlng_to_cell(-17.0, 180.0, 2)).split(",")[1].split("..")
    assert Fraction(west) > 0 > Fraction(east)              # Fiji: west is the larger number


def test_every_cell_of_the_coarsest_grid_holds_its_centre_and_corners() -> None:
    h3 = pytest.importorskip("h3")
    cells = list(h3.get_res0_cells())
    assert len(cells) == 122 and sum(h3.is_pentagon(cell) for cell in cells) == 12
    for cell in cells:
        rect = cell_rectangle(cell)
        assert inside(*h3.cell_to_latlng(cell), rect)
        assert all(inside(lat, lon, rect) for lat, lon in h3.cell_to_boundary(cell))


@settings(max_examples=400, deadline=None)
@given(lat=st.floats(-90, 90), lon=st.floats(-180, 180), resolution=st.integers(0, 15))
def test_a_point_lies_in_the_rectangle_of_its_cell(lat: float, lon: float,
                                                   resolution: int) -> None:
    """The rule's promise: whatever lies in the cell lies in the rectangle."""
    h3 = pytest.importorskip("h3")
    cell = h3.latlng_to_cell(lat, lon, resolution)
    rect = cell_rectangle(cell)
    assert inside(lat, lon, rect)
    assert all(inside(a, b, rect) for a, b in h3.cell_to_boundary(cell))


def test_the_command_line_takes_a_cell_and_keeps_the_rectangle(tmp_path, capsys) -> None:  # type: ignore[no-untyped-def]
    pytest.importorskip("h3")
    home = ["--home", str(tmp_path)]
    for line in ("person alice", "place globe --frame earth --as alice",
                 "thing mast --as alice", f"put mast globe --at h3={BUDAPEST} --as alice"):
        assert main([*home, *line.split()]) == 0, line
    capsys.readouterr()
    assert main([*home, "look", "globe"]) == 0
    assert "47.23..50.25,15.81..20.83" in capsys.readouterr().out
    assert main([*home, *"put mast globe --at h3=nonsense --as alice".split()]) == 1
    assert "is not an H3 cell" in capsys.readouterr().err
