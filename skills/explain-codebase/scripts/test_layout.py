"""Checks for layout.py: python scripts/test_layout.py (exits non-zero on failure)."""
import sys

from layout import MAX_DEPTH, layout, phone_order  # noqa: F401

STAGES = [
    ("planning", "1  Planning", "→ a plan, file by file", ["read-only copy of the code", "answers why it failed before"], "src/wf/modules/planning.py"),
    ("gate", "2  Scope gate", "→ an approved plan", ["files inside declared areas", "another provider reviews it"], "src/wf/scope_gate.py"),
    ("build", "3  Build", "→ one commit", ["budget held per request", "agent-harness writes code"], "src/wf/modules/build_harness.py"),
    ("acceptance", "4  Acceptance", "→ a checked commit", ["checks run with no network", "tripwires catch risky edits"], "src/wf/modules/acceptance.py"),
    ("delivery", "5  Delivery", "→ a pull request", ["pushes the milestone branch", "PRs stack; merge in order"], "src/wf/modules/delivery.py"),
]

MOCK_B = {
    "rows": [["you", "wf", "phone"], ["timer", "wf", "harness"], ["github", "wf", "."]],
    "groups": [
        {"id": "wf", "label": "wf", "sub": "this codebase, on your server", "rows": [["cli"], ["stages"]]},
        {"id": "stages", "label": "Stages the driver runs", "sub": "plain Python", "parent": "wf",
         "rows": [["chooser", "chooser"], ["planning", "gate"], ["acceptance", "build"], ["delivery", "."]]},
    ],
    "nodes": [
        {"id": "you", "label": "You", "sub": "write the Brief", "kind": "person"},
        {"id": "timer", "label": "Timer", "sub": "every 5 minutes"},
        {"id": "cli", "label": "wf command", "sub": "start · tick · resume", "group": "wf", "ref": {"file": "src/wf/cli.py"}},
        {"id": "chooser", "label": "Chooses the next stage", "sub": "reads the run's phase", "group": "stages"},
        *[{"id": i, "label": l, "sub": s, "facts": f, "group": "stages", "ref": {"file": p}} for i, l, s, f, p in STAGES],
        {"id": "github", "label": "GitHub", "sub": "your pull requests", "kind": "external"},
        {"id": "phone", "label": "Your phone", "sub": "when you're needed", "kind": "external"},
        {"id": "harness", "label": "agent-harness", "sub": "coding agents in containers", "kind": "external"},
    ],
    "edges": [
        {"id": "types", "from": "you", "to": "cli", "kind": "calls", "label": "types wf start"},
        {"id": "ticks", "from": "timer", "to": "cli", "kind": "calls", "label": "runs wf tick"},
        {"id": "moves", "from": "cli", "to": "chooser", "kind": "calls", "label": "moves the run on"},
        {"id": "h1", "from": "planning", "to": "gate", "kind": "hands", "label": "plan"},
        {"id": "h2", "from": "gate", "to": "build", "kind": "hands", "label": "approved plan"},
        {"id": "h3", "from": "build", "to": "acceptance", "kind": "hands", "label": "commit"},
        {"id": "h4", "from": "acceptance", "to": "delivery", "kind": "hands", "label": "checked commit"},
        {"id": "codes", "from": "build", "to": "harness", "kind": "calls", "label": "hands it the plan"},
        {"id": "opens", "from": "delivery", "to": "github", "kind": "writes", "label": "opens a pull request on"},
        {"id": "alerts", "from": "chooser", "to": "phone", "kind": "alerts", "label": "notifies"},
    ],
}

fails = []


def check(name, cond):
    if not cond:
        fails.append(name)


def inside(a, b, m):
    return a[0] >= b[0] + m - .5 and a[1] >= b[1] + m - .5 and a[0] + a[2] <= b[0] + b[2] - m + .5 and a[1] + a[3] <= b[1] + b[3] - m + .5


def overlaps(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def common(L, d, tag):
    check(f"{tag}: no problems ({L['problems']})", not L["problems"])
    cards = {k: v["r"] for k, v in L["nodes"].items()}
    ids = list(cards)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            check(f"{tag}: {a} and {b} do not overlap", not overlaps(cards[a], cards[b]))
    for n in d["nodes"]:
        if n.get("group"):
            check(f"{tag}: {n['id']} inside {n['group']}", inside(cards[n["id"]], L["groups"][n["group"]]["r"], 8))
    for g in d.get("groups", []):
        if g.get("parent"):
            check(f"{tag}: {g['id']} inside {g['parent']}", inside(L["groups"][g["id"]]["r"], L["groups"][g["parent"]]["r"], 8))
    for e in d["edges"]:
        E = L["edges"].get(e["id"])
        check(f"{tag}: {e['id']} routed", E is not None)
        if not E:
            continue
        pts = E["pts"]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            check(f"{tag}: {e['id']} orthogonal", abs(x1 - x2) < .6 or abs(y1 - y2) < .6)
            seg = [min(x1, x2), min(y1, y2), abs(x2 - x1) + .01, abs(y2 - y1) + .01]
            for k, r in cards.items():
                if k in (e["from"], e["to"]):
                    continue
                check(f"{tag}: {e['id']} avoids {k}", not overlaps(seg, [r[0] + 1, r[1] + 1, r[2] - 2, r[3] - 2]))
    for eid, E in L["edges"].items():
        if E["lab"]:
            for k, r in cards.items():
                check(f"{tag}: label {eid} clear of {k}", not overlaps(E["lab"]["r"], r))
    return cards


# mock B, wide: You, Timer, GitHub at three heights left of wf; chooser spans both stage columns
L = layout(MOCK_B, True)
c = common(L, MOCK_B, "B wide")
check("B wide: left column at three heights", c["you"][1] < c["timer"][1] < c["github"][1])
check("B wide: left column left of wf", c["you"][0] + c["you"][2] < L["groups"]["wf"]["r"][0])
check("B wide: chooser spans both columns", c["chooser"][0] <= c["planning"][0] + .5 and c["chooser"][0] + c["chooser"][2] >= c["gate"][0] + c["gate"][2] - .5)
check("B wide: snake order", c["planning"][0] < c["gate"][0] and c["acceptance"][0] < c["build"][0] and c["build"][1] > c["gate"][1])
from build import BOARD_H, BOARD_PAD, BOARD_W, MIN_TEXT, SMALLEST_TEXT  # noqa: E402
fit = min(BOARD_W / (L["w"] + BOARD_PAD), BOARD_H / (L["h"] + BOARD_PAD))
check(f"B wide: text stays >= 9px on a laptop (scale {fit:.2f}, {L['w']:.0f}x{L['h']:.0f})", SMALLEST_TEXT * fit >= MIN_TEXT)
check("B wide: facts drawn", any(l["kind"] == "fact" for l in L["nodes"]["build"]["lines"]))
check("B wide: deterministic", layout(MOCK_B, True) == L)
# narrow: one column, nothing wider than the phone, no facts
N = layout(MOCK_B, False)
cn = common(N, MOCK_B, "B narrow")
check("B narrow: within 390px", N["w"] <= 390)
check("B narrow: one column", len({round(r[0]) for k, r in cn.items() if k in ("planning", "gate", "build")}) == 1)
check("B narrow: no facts", not any(l["kind"] in ("fact", "file") for v in N["nodes"].values() for l in v["lines"]))
check("B narrow: declaration order", cn["planning"][1] < cn["gate"][1] < cn["build"][1] < cn["acceptance"][1])
# a one-column grid sets the phone's order; a two-column grid (a loop) keeps declaration order
COL = {"rows": [["b"], ["a"]], "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], "edges": []}
Lc = layout(COL, False)["nodes"]
check("one column: phone follows rows", Lc["b"]["r"][1] < Lc["a"]["r"][1])
check("one column: phone_order follows rows", phone_order(COL)[1] == ["b", "a"])
# three levels deep
DEEP = {"groups": [{"id": "a", "label": "A"}, {"id": "b", "label": "B", "parent": "a"}, {"id": "c", "label": "C", "parent": "b"}],
        "nodes": [{"id": "x", "label": "Outside"}, {"id": "y", "label": "Deep inside", "sub": "three groups in", "group": "c"},
                  {"id": "z", "label": "In A", "group": "a"}],
        "edges": [{"id": "e1", "from": "x", "to": "y", "kind": "calls", "label": "calls"}, {"id": "e2", "from": "y", "to": "z", "kind": "hands", "label": "passes"}]}
for wide in (True, False):
    Ld = layout(DEEP, wide)
    common(Ld, DEEP, f"deep {'wide' if wide else 'narrow'}")
    if not wide:
        check("deep narrow: card at least 200px", Ld["nodes"]["y"]["r"][2] >= 200 and Ld["w"] <= 390)

if __name__ == "__main__":
    print("\n".join(fails) if fails else "layout: all checks passed")
    sys.exit(1 if fails else 0)
