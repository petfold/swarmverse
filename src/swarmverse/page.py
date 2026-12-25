"""Places as one page (docs/DESIGN.md, section 7.11).

One HTML file with no script, and nothing fetched from elsewhere: it opens
from a disk, or from Swarm, as it is. The same state gives the same bytes,
so on Swarm the same state gives the same address.

The page is a view. The state is the root it shows."""

from __future__ import annotations

import math
from collections.abc import Sequence
from html import escape

from .place import EARTH, LOCAL, PlaceFounding, ground
from .replay import State
from .spelling import metres, spot
from .world import World

# One shape of a plan: its label, what it is, and its sides in the plan's
# own units, x to the right and y up.
_Shape = tuple[str, str, float, float, float, float]

_STYLE = """
:root { color-scheme: light dark; --ink: #1b1f24; --soft: #5b6470; --line: #d0d5dc;
  --paper: #fcfcfb; --thing: #2f6f9f; --person: #b4541a; --place: #3f7d4e; --door: #7a4fa3; }
@media (prefers-color-scheme: dark) { :root { --ink: #e7e9ec; --soft: #a0a8b3;
  --line: #3a414a; --paper: #15181c; --thing: #7ab8e6; --person: #f0a06a; --place: #86c897;
  --door: #c3a0e8; } }
* { box-sizing: border-box; }
body { margin: 0 auto; padding: 1.5rem 1rem 3rem; max-width: 56rem; color: var(--ink);
  background: var(--paper); font: 1rem/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
h1 { font-size: 1.6rem; margin: 0 0 .25rem; }
h2 { font-size: 1.3rem; margin: 2.5rem 0 .25rem; padding-top: 1rem;
  border-top: 1px solid var(--line); }
h3 { font-size: 1rem; margin: 1.25rem 0 .25rem; }
p { margin: .25rem 0 .75rem; }
code { font: .85em/1.4 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  overflow-wrap: anywhere; }
.soft, figcaption, caption { color: var(--soft); font-size: .9rem; }
nav ul, ul.plain { list-style: none; padding: 0; margin: .25rem 0 .75rem; }
nav li { display: inline; margin-right: 1rem; }
a { color: inherit; }
table { border-collapse: collapse; width: 100%; margin: .5rem 0 1rem; }
caption { text-align: left; padding-bottom: .25rem; }
th, td { text-align: left; padding: .3rem .75rem .3rem 0; border-bottom: 1px solid var(--line);
  vertical-align: top; }
th { font-weight: 600; font-size: .9rem; }
figure { margin: 1rem 0; }
svg { width: 100%; height: auto; border: 1px solid var(--line); border-radius: 4px; }
svg text { font: 12px system-ui, sans-serif; fill: var(--ink); }
svg .axis { stroke: var(--soft); stroke-width: 1; }
svg .axis-name { fill: var(--soft); }
svg rect { fill-opacity: .18; stroke-width: 1.5; }
svg .thing { fill: var(--thing); stroke: var(--thing); }
svg .person { fill: var(--person); stroke: var(--person); }
svg .place { fill: var(--place); stroke: var(--place); }
svg .door { fill: var(--door); stroke: var(--door); stroke-dasharray: 5 3; }
.note { border-left: 3px solid var(--person); padding-left: .75rem; }
footer { margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--line); }
""".strip()


def page(world: World, places: Sequence[str]) -> str:
    """The places that the home knows as `places`, as they stand, in one
    HTML document."""
    names = list(dict.fromkeys(places))
    filed = world.filed(*names)
    title = escape(_listed(names))
    out = [
        "<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8" />',
        '<meta name="viewport" content="width=device-width, initial-scale=1" />',
        f"<title>{title} - swarmverse</title>", f"<style>\n{_STYLE}\n</style>", "</head>",
        "<body>", "<header>", f"<h1>{title}</h1>",
        f'<p>State <code>{escape(filed.root)}</code></p>',
        '<p class="soft">This page is a view. The state is the root above: whoever '
        "replays the same events reaches the same root.</p>",
    ]
    if len(names) > 1:
        links = "".join(f'<li><a href="#{escape(name)}">{escape(name)}</a></li>'
                        for name in names)
        out.append(f'<nav aria-label="Places"><ul>{links}</ul></nav>')
    out.append("</header>")
    out.append("<main>")
    for name in names:
        out.extend(_place(world, name, names))
    if filed.clashes:
        out += ['<section id="clashes">', "<h2>Clashes</h2>",
                "<p>These places disagree, so neither claim is in the state.</p>",
                '<ul class="plain">']
        out += [f"<li>{escape(clash.what)}: {escape(world.name_of(clash.entity))}</li>"
                for clash in filed.clashes]
        out += ["</ul>", "</section>"]
    out += ["</main>", "<footer>",
            '<p class="soft">Written by swarmverse. One file, no script, nothing fetched '
            "from elsewhere. The same state gives the same page.</p>",
            "</footer>", "</body>", "</html>"]
    return "\n".join(out) + "\n"


def _listed(names: Sequence[str]) -> str:
    if len(names) < 3:
        return " and ".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def _place(world: World, name: str, shown: Sequence[str]) -> list[str]:
    founding = world.place(name)
    state = world.state(name)
    owner = escape(world.name_of(founding.owner))
    frame = {EARTH: "over the Earth, in latitude and longitude",
             LOCAL: "measured in metres along east, north and up"}.get(
                 founding.frame, "with no frame")
    out = [f'<section id="{escape(name)}">', f"<h2>{escape(name)}</h2>",
           f"<p>A place of {owner}'s, {frame}.</p>"]
    if not state.founded:
        return [*out, '<p class="note">Not founded: its owner has not signed for it.</p>',
                "</section>"]

    def named(entities: Sequence[str]) -> list[tuple[str, str]]:
        return sorted((world.name_of(entity), entity) for entity in entities)

    inside = named(list(state.inside))
    out.extend(_plan(name, founding, state, inside))
    if inside:
        out += ["<table>", "<caption>Inside</caption>",
                "<thead><tr><th>Name</th><th>Whose</th><th>What</th><th>Where</th></tr></thead>",
                "<tbody>"]
        for label, entity in inside:
            whose = state.owner_of(entity)
            doubt = " (in doubt)" if state.in_doubt(entity) else ""
            cells = (label + doubt, world.name_of(whose) if whose is not None else "",
                     _what(state, founding, entity),
                     spot(state.inside[entity]).removeprefix(" at "))
            out.append("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in cells) + "</tr>")
        out += ["</tbody>", "</table>"]
    else:
        out.append("<p>Nothing is inside.</p>")

    if state.links:
        out += ["<h3>Doors</h3>", '<ul class="plain">']
        for label, entity in named(list(state.links)):
            target = world.called(state.links[entity])
            there = (f'<a href="#{escape(target)}">{escape(target)}</a>' if target in shown
                     else escape(target))
            out.append(f"<li>{escape(label)} leads to {there}</li>")
        out.append("</ul>")
    if state.asks:
        out += ["<h3>Waiting to be let in</h3>", '<ul class="plain">']
        out += [f"<li>{escape(world.name_of(asked.entity) + spot(asked.at))}</li>"
                for _, asked in sorted(state.asks.items())]
        out.append("</ul>")
    away = [(label, state.roles[entity]) for label, entity in named(list(state.roles))
            if entity not in state.inside]
    if away:
        out += ["<h3>May come back</h3>", '<ul class="plain">']
        out += [f"<li>{escape(label)}: {escape(role)}</li>" for label, role in away]
        out.append("</ul>")
    removed = [label for label, entity in named(list(state.known))
               if state.known[entity].founding.key in state.out]
    if removed:
        out += ["<h3>Removed</h3>", f"<p>{escape(', '.join(removed))}</p>"]
    if not state.settled:
        logs = ", ".join(sorted(state.doubted())) or "none named"
        out.append(f'<p class="note">Not settled: this reader has not read everything. '
                   f"Logs not read to the end: <code>{escape(logs)}</code>. Accepted "
                   f"requests not read: {len(state.unmet)}. Events pointed at and not "
                   f"read: {len(state.missing)}.</p>")
    out.append("</section>")
    return out


def _what(state: State, founding: PlaceFounding, entity: str) -> str:
    known = state.known[entity]
    parts = []
    if known.place is not None:
        parts.append("a place")
    if entity in state.links:
        parts.append("a door")
    if known.founding.acts:
        parts.append(state.roles.get(entity, "the owner" if entity == founding.owner
                                     else "no role"))
    return ", ".join(parts)


def _kind(state: State, entity: str) -> str:
    if entity in state.links:
        return "door"
    if state.known[entity].place is not None:
        return "place"
    return "person" if state.known[entity].founding.acts else "thing"


def _plan(name: str, founding: PlaceFounding, state: State,
          inside: Sequence[tuple[str, str]]) -> list[str]:
    """A drawing of what has a position: east to the right and north up."""
    shapes: list[_Shape] = []
    for label, entity in inside:
        position = dict(state.inside[entity] or ())
        if founding.frame == LOCAL and "east" in position and "north" in position:
            across, up = metres(position["east"]), metres(position["north"])
            if across is not None and up is not None:
                shapes.append((label, _kind(state, entity), float(across[0]),
                               float(across[1]), float(up[0]), float(up[1])))
        elif founding.frame == EARTH and "geo" in position:
            south, north, stretches = ground(position["geo"])
            if len(stretches) == 1:                # one that crosses the 180th is left out
                west, east = stretches[0]
                shapes.append((label, _kind(state, entity), float(west), float(east),
                               float(south), float(north)))
    if not shapes:
        return []
    left = min(shape[2] for shape in shapes)
    right = max(shape[3] for shape in shapes)
    low = min(shape[4] for shape in shapes)
    high = max(shape[5] for shape in shapes)
    squeeze = 1.0                                  # a degree of longitude is shorter
    if founding.frame == EARTH:                    # than one of latitude
        squeeze = max(math.cos(math.radians((low + high) / 2)), 0.05)
    else:
        left, low = min(left, 0.0), min(low, 0.0)  # the corner the room is measured from
    wide = max((right - left) * squeeze, 1e-9)
    tall = max(high - low, 1e-9)
    width = 640.0
    height = min(max(width * tall / wide, 160.0), 360.0)
    pad = 28.0
    edge = 56.0 if founding.frame == LOCAL else pad    # room for the word "north"
    scale = min((width - edge - pad) / wide, (height - 2 * pad) / tall)

    def x(value: float) -> float:
        return edge + (value - left) * squeeze * scale

    def y(value: float) -> float:
        return height - pad - (value - low) * scale

    out = ["<figure>",
           f'<svg viewBox="0 0 {width:.0f} {height:.0f}" role="img" '
           f'aria-label="Plan of {escape(name)}">']
    if founding.frame == LOCAL:
        out.append(f'<line class="axis" x1="{x(0):.1f}" y1="{y(0):.1f}" '
                   f'x2="{x(right):.1f}" y2="{y(0):.1f}" />')
        out.append(f'<line class="axis" x1="{x(0):.1f}" y1="{y(0):.1f}" '
                   f'x2="{x(0):.1f}" y2="{y(high):.1f}" />')
        out.append(f'<text class="axis-name" x="{x(right):.1f}" y="{y(0) + 16:.1f}" '
                   'text-anchor="end">east</text>')
        out.append(f'<text class="axis-name" x="{x(0) - 6:.1f}" y="{y(high) + 4:.1f}" '
                   'text-anchor="end">north</text>')
    for label, kind, x0, x1, y0, y1 in sorted(shapes):
        box_wide = max(x(x1) - x(x0), 3.0)
        box_tall = max(y(y0) - y(y1), 3.0)
        out.append(f'<rect class="{kind}" x="{x(x0):.1f}" y="{y(y1):.1f}" '
                   f'width="{box_wide:.1f}" height="{box_tall:.1f}">'
                   f"<title>{escape(label)}</title></rect>")
        out.append(f'<text x="{x(x0) + 4:.1f}" y="{y(y1) - 4:.1f}">{escape(label)}</text>')
    caption = ("East is to the right and north is up. Only what has both an east and a "
               "north range is drawn." if founding.frame == LOCAL else
               "East is to the right and north is up. A rectangle that crosses the 180th "
               "meridian is not drawn.")
    out += ["</svg>", f"<figcaption>{caption}</figcaption>", "</figure>"]
    return out
