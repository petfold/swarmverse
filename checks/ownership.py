"""Ownership written like containment: a second transitive relation, `of`,
beside `in`.  An entity with no owner is one filed under no `of(...)`.

Needs OntoDAG (pip install ontodag):  python checks/ownership.py
Results as of OntoDAG 0.35.1 are in docs/DESIGN.md, section 6."""
from ontodag import prelude
from ontodag.dag import OntoDAG


def attempt(label, fn):
    try:
        print(f"OK      {label} -> {fn()!r}")
    except Exception as exc:
        print(f"REFUSED {label} -> {type(exc).__name__}: {str(exc)[:170]}")


def names(items):
    return sorted(i.name for i in items)


d = OntoDAG()
prelude.apply(d)
attempt("declare `of` as a transitive relation, like `in`",
        lambda: d.put("of", ["transitive-dimension"]))
for kind in ("agent", "place"):
    d.put(kind, [])

# an agent with no owner, an agent she owns, and what each owns
d.put("alice", ["agent"])                      # no owner: filed under no of(...)
d.put("helper", ["agent", "of(alice)"])        # an owned agent
d.put("room", ["place", "of(alice)"])
d.put("bench", ["of(helper)", "in(room)"])     # owned by the owned agent
d.put("lamp", ["of(alice)", "in(room)"])
d.put("bob", ["agent"])
d.put("kettle", ["of(bob)", "in(room)"])       # a guest's thing in Alice's room

attempt("everything of Alice's, through her agent too: get of(alice)",
        lambda: names(d.get(["of(alice)"])))
attempt("what in Alice's room is not hers: get in(room) of(bob)",
        lambda: names(d.get(["in(room)", "of(bob)"])))
attempt("is the bench Alice's in the end? is_below(bench, of(alice))",
        lambda: d.is_below("bench", "of(alice)"))
attempt("is the kettle Alice's? is_below(kettle, of(alice))",
        lambda: d.is_below("kettle", "of(alice)"))
attempt("the agents that someone owns: get agent of(alice)",
        lambda: names(d.get(["agent", "of(alice)"])))
attempt("ownership in a circle is refused: put alice under of(helper)",
        lambda: d.put("alice", ["of(helper)"]))
attempt("a thing with two unrelated owners: put lamp under of(bob)",
        lambda: d.put("lamp", ["of(bob)"]))
print("lamp is filed under:", sorted(p.name for p in d.nodes["lamp"].parents))
