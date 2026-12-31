"""Three separate facts about an entity: does it act by itself, may it own,
has it an owner?  Kept as two ordinary categories plus the relation `owned-by`,
and asked of the eight examples in docs/DESIGN.md, section 5.

Needs OntoDAG (pip install ontodag):  python checks/capacities.py
Results as of OntoDAG 0.35.1 are in docs/DESIGN.md, section 5."""
from ontodag import prelude
from ontodag.dag import OntoDAG


def attempt(label, fn):
    try:
        print(f"OK      {label} -> {fn()!r}")
    except Exception as exc:
        print(f"REFUSED {label} -> {type(exc).__name__}: {str(exc)[:160]}")


def names(items):
    return sorted(i.name for i in items if "(" not in i.name)


d = OntoDAG()
prelude.apply(d)
d.put("owned-by", ["transitive-dimension"])
for capacity in ("acts", "can-own"):
    d.put(capacity, [])
d.put("person", ["acts", "can-own"])
d.put("ai-agent", ["acts", "can-own"])
d.put("animal", ["acts"])            # acts, but may not own
d.put("company", ["can-own"])        # may own, but its people act for it
d.put("thing", [])

d.put("alice", ["person"])                    # acts, may own, no owner
d.put("helper", ["ai-agent", "owned-by(alice)"])    # acts, may own, owned
d.put("rex", ["animal", "owned-by(alice)"])         # a pet: acts, may not own, owned
d.put("stork", ["animal"])                    # wild: acts, may not own, no owner
d.put("acme", ["company", "owned-by(alice)"])       # does not act, may own, owned
d.put("club", ["company"])                    # does not act, may own, no owner
d.put("bench", ["thing", "owned-by(acme)"])         # does not act, may not own, owned
d.put("rock", ["thing"])                      # does not act, may not own, no owner

print("entity  acts   may-own  owned")
for who in ("alice", "helper", "rex", "stork", "acme", "club", "bench", "rock"):
    owned = any(p.name.startswith("owned-by(") for p in d.nodes[who].parents)
    print(f"{who:7} {d.is_below(who, 'acts')!s:6} {d.is_below(who, 'can-own')!s:8} {owned}")

attempt("what acts and is Alice's: get acts owned-by(alice)",
        lambda: names(d.get(["acts", "owned-by(alice)"])))
attempt("everything of Alice's, also through her company: get owned-by(alice)",
        lambda: names(d.get(["owned-by(alice)"])))
attempt("OntoDAG itself lets a thing be filed as an animal's: put bone under owned-by(rex)",
        lambda: d.put("bone", ["thing", "owned-by(rex)"]))
