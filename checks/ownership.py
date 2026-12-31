"""Ownership written like containment: a second transitive relation, `owned-by`,
beside `in`.  An entity with no owner is one filed under no `owned-by(...)`.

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
attempt("declare `owned-by` as a transitive relation, like `in`",
        lambda: d.put("owned-by", ["transitive-dimension"]))
for kind in ("agent", "place"):
    d.put(kind, [])

# an agent with no owner, an agent she owns, and what each owns
d.put("alice", ["agent"])                      # no owner: filed under no owned-by(...)
d.put("helper", ["agent", "owned-by(alice)"])        # an owned agent
d.put("room", ["place", "owned-by(alice)"])
d.put("bench", ["owned-by(helper)", "in(room)"])     # owned by the owned agent
d.put("lamp", ["owned-by(alice)", "in(room)"])
d.put("bob", ["agent"])
d.put("kettle", ["owned-by(bob)", "in(room)"])       # a guest's thing in Alice's room

attempt("everything of Alice's, through her agent too: get owned-by(alice)",
        lambda: names(d.get(["owned-by(alice)"])))
attempt("what in Alice's room is not hers: get in(room) owned-by(bob)",
        lambda: names(d.get(["in(room)", "owned-by(bob)"])))
attempt("is the bench Alice's in the end? is_below(bench, owned-by(alice))",
        lambda: d.is_below("bench", "owned-by(alice)"))
attempt("is the kettle Alice's? is_below(kettle, owned-by(alice))",
        lambda: d.is_below("kettle", "owned-by(alice)"))
attempt("the agents that someone owns: get agent owned-by(alice)",
        lambda: names(d.get(["agent", "owned-by(alice)"])))
attempt("ownership in a circle is refused: put alice under owned-by(helper)",
        lambda: d.put("alice", ["owned-by(helper)"]))
attempt("a thing with two unrelated owners: put lamp under owned-by(bob)",
        lambda: d.put("lamp", ["owned-by(bob)"]))
print("lamp is filed under:", sorted(p.name for p in d.nodes["lamp"].parents))
