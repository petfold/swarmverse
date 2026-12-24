"""What OntoDAG's space gives a world today, checked by running it.

Needs OntoDAG (pip install ontodag):  python checks/space_compat.py
Results as of OntoDAG 0.35.1 are in docs/DESIGN.md, section 4."""
from ontodag import prelude
from ontodag.dag import OntoDAG


def fresh():
    dag = OntoDAG()
    prelude.apply(dag)
    return dag


def attempt(label, fn):
    try:
        out = fn()
        print(f"OK      {label} -> {out!r}")
    except Exception as exc:
        print(f"REFUSED {label} -> {type(exc).__name__}: {str(exc)[:170]}")


def names(items):
    return sorted(i.name for i in items)


def parents(dag, name):
    return sorted(p.name for p in dag.nodes[name].parents)


print("--- 1. Earth frame: one thing, two disjoint rectangles")
d = fresh()
d.put("bench", ["geo(47.4979,19.0402±5m)"])
print("bench stored under:", parents(d, "bench"))
attempt("put bench also under a rectangle 1 km away",
        lambda: d.put("bench", ["geo(47.5079,19.0402±5m)"]))
attempt("put bench also under a rectangle that contains the first",
        lambda: d.put("bench", ["geo(47.49..47.50,19.03..19.05)"]))
print("bench stored under:", parents(d, "bench"))

print("--- 2. named places: containment by in(...), a thing in two places")
d.put("hungary", [])
d.put("budapest", ["in(hungary)"])
d.put("deak-square", ["in(budapest)"])
d.put("kiosk", ["in(deak-square)"])
attempt("get in(hungary)", lambda: names(d.get(["in(hungary)"])))
d.put("vienna", [])
attempt("put kiosk also in(vienna) [unrelated place]", lambda: d.put("kiosk", ["in(vienna)"]))
print("kiosk stored under:", parents(d, "kiosk"))

print("--- 3. a local frame in metres: in(place) plus signed length heads")
e = fresh()
for axis in ("east", "north", "up"):
    attempt(f"declare {axis} as a signed length head",
            lambda a=axis: e.put(a, ["linear-dimension(length)", "signed-dimension"]))
e.put("hall", [])
e.put("lamp", ["in(hall)", "east(2m..2.5m)", "north(-1m..-0.5m)", "up(0m..1.2m)"])
e.put("door", ["in(hall)", "east(9m..10m)", "north(-1m..1m)", "up(0m..2.1m)"])
e.put("cellar", [])
e.put("crate", ["in(cellar)", "east(2m..2.5m)", "north(-1m..-0.5m)", "up(0m..1m)"])
attempt("get in(hall) east(0m..5m) north(-5m..0m)",
        lambda: names(e.get(["in(hall)", "east(0m..5m)", "north(-5m..0m)"])))
attempt("get east(0m..5m) north(-5m..0m)  [no place named]",
        lambda: names(e.get(["east(0m..5m)", "north(-5m..0m)"])))
attempt("put lamp also at east(7m..8m) [disjoint on the same axis]",
        lambda: e.put("lamp", ["east(7m..8m)"]))
print("lamp stored under:", parents(e, "lamp"))

print("--- 4. another body is another head of the rectangle kind")
f = fresh()
attempt("declare moon under rectangle-dimension", lambda: f.put("moon", ["rectangle-dimension"]))
attempt("put base under moon(0.6..0.7,23.4..23.5)",
        lambda: f.put("base", ["moon(0.6..0.7,23.4..23.5)"]))
attempt("get moon(0..1,23..24)", lambda: names(f.get(["moon(0..1,23..24)"])))
attempt("put base2 under moon(0.65,23.45±500m)  [± on another body]",
        lambda: f.put("base2", ["moon(0.65,23.45±500m)"]))
print("base2 stored under:", parents(f, "base2") if "base2" in f.nodes else None)

print("--- 5. time: a thing somewhere during a period")
g = fresh()
g.put("stall", ["geo(47.4979,19.0402±5m)", "time(2026-12-24)"])
attempt("get geo(47.49..47.50,19.03..19.05) time(2026-12)",
        lambda: names(g.get(["geo(47.49..47.50,19.03..19.05)", "time(2026-12)"])))
