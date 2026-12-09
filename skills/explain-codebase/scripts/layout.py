"""Lay out one diagram at build time, for a wide screen and a narrow one.

    layout(diagram, wide) -> {"w", "h", "nodes", "groups", "edges", "problems"}

The writer places boxes in `rows`: the diagram's own rows hold its top-level
boxes and groups, and each group's rows hold that group's members. An id
repeated in adjacent cells spans them, across or down; "." is an empty cell.
Groups are laid out from the inside out, so each one keeps its own arrangement.
On a narrow screen every container stacks its members in declaration order,
or in grid order when its rows are one row or one column (phone_order);
claims.md lists them the same way.
Arrows are routed around boxes on an 8 px grid; their labels go beside them
where nothing else is.
"""
import heapq
import json
import posixpath
from pathlib import Path

W_TABLE = json.loads((Path(__file__).parent / "fontwidths.json").read_text())
NARROW_W = 390            # the phone's width: the narrow layout is drawn at scale 1
LANE = 28                 # free space beside the narrow root, for arrows to run in
PAD, HEAD = 16, 36        # group padding and header height
NARROW_PAD = 20
GAP_X, GAP_Y = 64, 52
GAP_X_MAX = 220   # a gap never grows past this for one label; a longer label wraps or goes elsewhere
WIDE_MAX_W = 1000  # gaps grow for labels only while the drawing stays this wide (build.py: the laptop board
                   # is 800px, less 12px padding, and text may shrink to 9/11.5 of its size: about 1010px)
NARROW_GAP = 40
CARD_MIN, CARD_MAX = 110, 236
CELL = 8
MAX_DEPTH = 3


def text_w(t: str, px: float, weight: int = 400, mono: bool = False) -> float:
    if mono:
        return len(t) * W_TABLE["mono"] / 1000 * px
    table = W_TABLE["600" if weight >= 600 else "400"]
    wide = table["M"]
    # The table ignores kerning, so it runs a little wide: that is the safe side.
    return sum(table.get(c, wide) for c in t) / 1000 * px * 1.04


def wrap(t: str, px: float, max_w: float, weight: int = 400) -> list[str]:
    out, cur = [], ""
    for word in str(t).split():
        nxt = f"{cur} {word}" if cur else word
        if cur and text_w(nxt, px, weight) > max_w + 0.5:
            out.append(cur)
            cur = word
        else:
            cur = nxt
    if cur:
        out.append(cur)
    return out or [""]


def short_path(f: str) -> str:
    parts = f.split("/")
    return "/".join(parts[-2:]) if len(parts) > 1 else f


# ---------- one card's text, wrapped to a width

FONT = {"label": (15, 600, 19), "sub": (12.5, 400, 16), "fact": (11.5, 400, 15), "file": (11.5, 400, 17)}


def card_lines(n: dict, wide: bool, inner: float) -> list[dict]:
    """[{"kind", "text"}] in drawing order; kind is label, sub, fact or file."""
    lines = [{"kind": "label", "text": t} for t in wrap(n["label"], 15, inner, 600)]
    if n.get("sub"):
        lines += [{"kind": "sub", "text": t} for t in wrap(n["sub"], 12.5, inner)]
    if wide:
        for f in n.get("facts") or []:
            lines += [{"kind": "fact", "text": ("· " if i == 0 else "  ") + t}
                      for i, t in enumerate(wrap(f, 11.5, inner - text_w("· ", 11.5)))]
        if (n.get("ref") or {}).get("file"):
            lines.append({"kind": "file", "text": short_path(n["ref"]["file"])})
    return lines


def lines_h(lines: list[dict]) -> float:
    h, prev = 0.0, None
    for ln in lines:
        if ln["kind"] == "fact" and prev not in ("fact",):
            h += 6
        if ln["kind"] == "file":
            h += 6
        h += FONT[ln["kind"]][2]
        prev = ln["kind"]
    return h


def natural_w(n: dict, wide: bool) -> float:
    ws = [text_w(n["label"], 15, 600), text_w(n.get("sub") or "", 12.5)]
    if wide:
        ws += [text_w("· " + f, 11.5) for f in n.get("facts") or []]
        if (n.get("ref") or {}).get("file"):
            ws.append(text_w(short_path(n["ref"]["file"]), 11.5, mono=True) + 10)
    return max(ws) + 26


# ---------- placing boxes

class Diagram:
    def __init__(self, d: dict, wide: bool, tokens: dict | None = None):
        self.d, self.wide, self.tokens, self.grow = d, wide, tokens or {}, 1
        self.nodes = {n["id"]: n for n in d["nodes"]}
        self.groups = {g["id"]: g for g in d.get("groups") or []}
        self.problems: list[str] = []
        self.members: dict[str | None, list[str]] = {None: []}
        for g in self.groups:
            self.members[g] = []
        order = []  # declaration order of top-level members of each container
        for n in d["nodes"]:
            order.append(n["id"])
        # a group sits where its first descendant box is declared
        first = {}
        for i, n in enumerate(d["nodes"]):
            g = n.get("group")
            while g:
                first.setdefault(g, i)
                g = self.groups[g].get("parent")
        keyed = [(i, n["id"], n.get("group")) for i, n in enumerate(d["nodes"])]
        keyed += [(first.get(g, 10 ** 6), g, self.groups[g].get("parent")) for g in self.groups]
        for _, mid, parent in sorted(keyed, key=lambda k: (k[0], 0 if k[1] in self.groups else 1)):
            self.members[parent].append(mid)
        # a grid that is one row or one column has only one reading order: use it
        for cid in self.members:
            rows = (self.groups[cid].get("rows") if cid else d.get("rows")) or []
            if len(rows) == 1 or all(len(r) == 1 for r in rows):
                seen = [m for r in rows for m in r if m not in (".", None)]
                self.members[cid].sort(key=lambda m: seen.index(m) if m in seen else len(seen))
        self.depth = {}
        for g in self.groups:
            k, p = 1, self.groups[g].get("parent")
            while p:
                k, p = k + 1, self.groups[p].get("parent")
            self.depth[g] = k
        self.rects: dict[str, list[float]] = {}
        self.lines: dict[str, list[dict]] = {}

    def node_depth(self, nid: str) -> int:
        g = self.nodes[nid].get("group")
        return self.depth[g] if g else 0

    # A container's size, with its members placed relative to its top-left.
    def size(self, cid: str | None, width: float | None = None) -> tuple[float, float]:
        if self.wide:
            return self.size_wide(cid)
        return self.size_narrow(cid, width)

    def card(self, nid: str, w: float) -> tuple[float, float]:
        lines = card_lines(self.nodes[nid], self.wide, w - 24)
        self.lines[nid] = lines
        return w, max(54, lines_h(lines) + 20)

    def grid(self, cid):
        rows = (self.groups[cid].get("rows") if cid else self.d.get("rows")) or [self.members[cid]]
        cells = {}
        for r, row in enumerate(rows):
            for c, mid in enumerate(row):
                if mid in (".", None):
                    continue
                r0, c0, r1, c1 = cells.get(mid, (r, c, r, c))
                cells[mid] = (min(r0, r), min(c0, c), max(r1, r), max(c1, c))
        return rows, cells

    def member_in(self, cid, mid):
        """The member of container cid that holds box or group mid (itself, or the group around it)."""
        parent = (lambda m: self.nodes[m].get("group")) if mid in self.nodes else None
        while mid is not None:
            up = parent(mid) if parent else self.groups[mid].get("parent")
            if up == cid:
                return mid
            mid, parent = up, None
        return None

    def gaps_x(self, cid, cells, nc):
        """Room between each pair of columns: wide enough for the label of an arrow that crosses
        it straight, with the widest token that moves along that arrow beside the label."""
        gaps = [GAP_X] * max(nc - 1, 0)
        for e in self.d["edges"]:
            a, b = self.member_in(cid, e["from"]), self.member_in(cid, e["to"])
            if not e.get("label") or a is None or b is None or a == b:
                continue
            (_, ac0, _, ac1), (_, bc0, _, bc1) = cells[a], cells[b]
            left, right = (ac1, bc0) if ac1 < bc0 else (bc1, ac0) if bc1 < ac0 else (None, None)
            if left is None or right != left + 1:
                continue
            tok = self.tokens.get(e["id"])
            lab = min(max(text_w(x, 12) for x in form) for form in label_forms(e["label"]))  # it may wrap to two lines
            need = lab + 12 + (text_w(tok, 12.5, 600) + 28 if tok else 0) + 40
            gaps[left] = max(gaps[left], GAP_X + self.grow * (min(need, GAP_X_MAX) - GAP_X))
        return gaps

    def size_wide(self, cid):
        rows, cells = self.grid(cid)
        nat = {}
        for mid in cells:
            if mid in self.groups:
                nat[mid] = self.size_wide(mid)
            else:
                w = min(CARD_MAX, max(CARD_MIN, natural_w(self.nodes[mid], True)))
                nat[mid] = self.card(mid, w)
        nr = len(rows)
        nc = max(len(r) for r in rows)
        colw, rowh = [0.0] * nc, [0.0] * nr
        for mid, (r0, c0, r1, c1) in cells.items():
            if c0 == c1:
                colw[c0] = max(colw[c0], nat[mid][0])
            if r0 == r1:
                rowh[r0] = max(rowh[r0], nat[mid][1])
        gx = self.gaps_x(cid, cells, nc)
        for mid, (r0, c0, r1, c1) in cells.items():  # spans share what they still need
            if c1 > c0:
                need = nat[mid][0] - (sum(colw[c0:c1 + 1]) + sum(gx[c0:c1]))
                if need > 0:
                    for c in range(c0, c1 + 1):
                        colw[c] += need / (c1 - c0 + 1)
            if r1 > r0:
                need = nat[mid][1] - (sum(rowh[r0:r1 + 1]) + GAP_Y * (r1 - r0))
                if need > 0:
                    for r in range(r0, r1 + 1):
                        rowh[r] += need / (r1 - r0 + 1)
        colx = [sum(colw[:c]) + sum(gx[:c]) for c in range(nc)]
        rowy = [sum(rowh[:r]) + GAP_Y * r for r in range(nr)]
        # cards in one row share the tallest single-row card's height
        cardh = [0.0] * nr
        for mid, (r0, c0, r1, c1) in cells.items():
            if mid in self.nodes and r0 == r1:
                cardh[r0] = max(cardh[r0], nat[mid][1])
        top = HEAD if cid else 0
        pad = PAD if cid else 0
        self.local = getattr(self, "local", {})
        for mid, (r0, c0, r1, c1) in cells.items():
            x0, x1 = colx[c0], colx[c1] + colw[c1]
            y0, y1 = rowy[r0], rowy[r1] + rowh[r1]
            if mid in self.groups:
                w, h = x1 - x0, y1 - y0
                self.local[mid] = (cid, pad + x0, top + y0, w, h)
                self.stretch[mid] = (w, h)
            else:
                h = cardh[r0] if r0 == r1 else nat[mid][1]
                self.local[mid] = (cid, pad + x0, top + y0 + (y1 - y0 - h) / 2, x1 - x0, h)
                self.card(mid, x1 - x0)
        W = (colx[-1] + colw[-1] if nc else 0) + 2 * pad
        H = (rowy[-1] + rowh[-1] if nr else 0) + top + pad
        if cid:   # at least as wide as its heading, with its contents centred
            hw = head_w(self.groups[cid], True) + 30
            if hw > W:
                for mid in cells:
                    par, x, y, w, h = self.local[mid]
                    self.local[mid] = (par, x + (hw - W) / 2, y, w, h)
                W = hw
        return W, H

    def size_narrow(self, cid, width):
        if cid and head_w(self.groups[cid], False) + 30 > width:
            g = self.groups[cid]
            self.problems.append(f"the label of group '{cid}' (\"{g['label']}\") is too long for a phone; "
                                 f"at most {int((width - 30) / (0.66 * 11.5))} characters here")
        pad = NARROW_PAD if cid else 0
        top = HEAD if cid else 0
        inner = width - 2 * pad
        y = top
        for mid in self.members[cid]:
            if mid in self.groups:
                w, h = self.size_narrow(mid, inner)
                self.local[mid] = (cid, pad, y, w, h)
            else:
                w, h = self.card(mid, inner)
                self.local[mid] = (cid, pad, y, w, h)
            y += h + NARROW_GAP
        return width, (y - NARROW_GAP if self.members[cid] else top) + pad

    def place(self):
        self.local, self.stretch = {}, {}
        if self.wide:
            for self.grow in (1, .66, .33, 0):   # how far gaps grow to fit labels: as far as the width allows
                self.local, self.stretch = {}, {}
                W, H = self.size_wide(None)
                if W <= WIDE_MAX_W:
                    break
            # groups stretched to fill their span: lay their contents out again centred in the space
            ox, oy = 0, 0
        else:
            W = NARROW_W - 2 * LANE
            _, H = self.size_narrow(None, W)
            ox, oy = LANE, 0
        abs_ = {}

        def resolve(mid):
            if mid in abs_:
                return abs_[mid]
            parent, x, y, w, h = self.local[mid]
            if parent is None:
                abs_[mid] = [ox + x, oy + y, w, h]
            else:
                px, py, pw, ph = resolve(parent)
                abs_[mid] = [px + x, py + y, w, h]
            return abs_[mid]
        for mid in self.local:
            resolve(mid)
        self.rects = abs_
        return (W + 2 * ox, H)


# ---------- routing

DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def route_all(D: Diagram, W: float, H: float):
    m = 3 * CELL if D.wide else 0  # room outside the drawing for arrows (none on a phone: it has its lanes)
    gw, gh = int((W + 2 * m) // CELL) + 1, int((H + 2 * m) // CELL) + 1
    to_g = lambda x, y: (int((x + m) // CELL), int((y + m) // CELL))
    centre = lambda gx, gy: (gx * CELL - m + CELL / 2, gy * CELL - m + CELL / 2)
    wall_of = {}
    blocked = set()
    near = set()
    for nid in D.nodes:
        x, y, w, h = D.rects[nid]
        cells = set()
        for gx in range(to_g(x - 2, 0)[0], to_g(x + w + 2, 0)[0] + 1):
            for gy in range(to_g(0, y - 2)[1], to_g(0, y + h + 2)[1] + 1):
                cells.add((gx, gy))
        wall_of[nid] = cells
        blocked |= cells
        for gx, gy in cells:
            for dx, dy in DIRS:
                near.add((gx + dx, gy + dy))
    headers = header_rects(D)
    for x, y, w, h in headers:
        for gx in range(to_g(x, 0)[0], to_g(x + w, 0)[0] + 1):
            for gy in range(to_g(0, y)[1], to_g(0, y + h)[1] + 1):
                blocked.add((gx, gy))
    used, used_ports = {}, set()
    out = {}
    edges = sorted(D.d["edges"], key=lambda e: manhattan(D.rects[e["from"]], D.rects[e["to"]]))
    for e in edges:
        a, b = e["from"], e["to"]
        walls = blocked - wall_of[a] - wall_of[b]
        starts = ports(D.rects[a], to_g, centre, outward=True)
        goals = ports(D.rects[b], to_g, centre, outward=False)
        path = astar(starts, goals, walls, used, near, used_ports, gw, gh)
        if not path:
            D.problems.append(f"arrow '{e['id']}' ({a} to {b}): no route around the other boxes; "
                              "put the two boxes nearer each other in rows")
            continue
        cells, sp, gp = path
        used_ports |= {sp, gp}
        for c in cells:
            used[c] = used.get(c, 0) + 1
        pts = [sp[2]] + [centre(*c) for c in cells] + [gp[2]]
        out[e["id"]] = simplify(pts)
    return out, headers


def manhattan(r1, r2):
    return abs(r1[0] + r1[2] / 2 - r2[0] - r2[2] / 2) + abs(r1[1] + r1[3] / 2 - r2[1] - r2[3] / 2)


# An arrow leaving near a card's corner reads as coming from the next card: it costs more than a bend.
PORT_COST = {0.5: 0, 0.3: 3, 0.7: 3, 0.15: 14, 0.85: 14}


def ports(r, to_g, centre, outward):
    """Points on each side of a card: (cell outside it, direction away from or into it, point on the edge)."""
    x, y, w, h = r
    res = []
    for f in (0.5, 0.3, 0.7, 0.15, 0.85):
        for side, (px, py), (dx, dy) in (("t", (x + w * f, y), (0, -1)), ("b", (x + w * f, y + h), (0, 1)),
                                        ("l", (x, y + h * f), (-1, 0)), ("r", (x + w, y + h * f), (1, 0))):
            if side in "tb" and w * min(f, 1 - f) < 14 and f != 0.5:
                continue
            if side in "lr" and h * min(f, 1 - f) < 12 and f != 0.5:
                continue
            gx, gy = to_g(px + dx * 7, py + dy * 7)
            cx, cy = centre(gx, gy)
            edge_pt = (cx, py) if side in "tb" else (px, cy)
            d = (dx, dy) if outward else (-dx, -dy)
            res.append(((gx, gy), d, edge_pt, f))
    return res


def astar(starts, goals, walls, used, near, used_ports, gw, gh):
    goal_map = {}
    for cell, d, pt, f in goals:
        key = (cell, d)
        cost = PORT_COST[f] + (25 if (cell, d, pt) in used_ports else 0)
        if key not in goal_map or goal_map[key][0] > cost:
            goal_map[key] = (cost, (cell, d, pt))
    gcells = [g[0] for g in goals]
    h = lambda c: min(abs(c[0] - g[0]) + abs(c[1] - g[1]) for g in gcells)
    pq, best, prev = [], {}, {}
    for cell, d, pt, f in starts:
        if cell in walls:
            continue
        c0 = PORT_COST[f] + (25 if (cell, d, pt) in used_ports else 0)
        st = (cell, d)
        if best.get(st, 1e9) > c0:
            best[st] = c0
            prev[st] = ("start", (cell, d, pt))
            heapq.heappush(pq, (c0 + h(cell), c0, st))
    while pq:
        _, cost, st = heapq.heappop(pq)
        if cost > best.get(st, 1e9):
            continue
        if st in goal_map:
            total_extra, gport = goal_map[st]
            cells, s = [], st
            while prev[s][0] != "start":
                cells.append(s[0])
                s = prev[s]
            cells.append(s[0])
            cells.reverse()
            return cells, prev[s][1], gport
        (x, y), d = st
        for nd in DIRS:
            if nd == (-d[0], -d[1]):
                continue
            nc = (x + nd[0], y + nd[1])
            if not (0 <= nc[0] < gw and 0 <= nc[1] < gh) or nc in walls:
                continue
            step = 1 + (10 if nd != d else 0) + 6 * used.get(nc, 0) + (2 if nc in near else 0)
            ns = (nc, nd)
            c = cost + step + (goal_map[ns][0] if ns in goal_map else 0)
            if c < best.get(ns, 1e9):
                best[ns] = c
                prev[ns] = st
                heapq.heappush(pq, (c + h(nc), c, ns))
    return None


def simplify(pts):
    out = [pts[0]]
    for p in pts[1:]:
        if len(out) >= 2:
            a, b = out[-2], out[-1]
            if (abs(a[0] - b[0]) < .5 and abs(b[0] - p[0]) < .5) or (abs(a[1] - b[1]) < .5 and abs(b[1] - p[1]) < .5):
                out[-1] = p
                continue
        if abs(out[-1][0] - p[0]) < .5 and abs(out[-1][1] - p[1]) < .5:
            continue
        out.append(p)
    # first and last segments must be straight onto the card edge
    return [[round(x, 1), round(y, 1)] for x, y in out]


def head_w(g: dict, wide: bool) -> float:
    """Width of a group's heading: its label in capitals (mono, letter-spaced), and on a laptop its sub."""
    return len(g["label"]) * 0.66 * 11.5 + (text_w(" — " + g["sub"], 12) if g.get("sub") and wide else 0)


def header_rects(D: Diagram):
    res = {}
    for gid, g in D.groups.items():
        x, y, w, h = D.rects[gid]
        res[gid] = [x + 12, y + 10, min(head_w(g, D.wide) + 8, w - 24), 18]
    return list(res.values())


# ---------- labels

def place_labels(D: Diagram, routes, headers, bounds):
    taken = [list(r) for nid, r in D.rects.items() if nid in D.nodes] + headers
    segs = {eid: list(zip(p, p[1:])) for eid, p in routes.items()}
    labs = {}
    for e in D.d["edges"]:
        if e["id"] not in routes or not e.get("label"):
            labs[e["id"]] = None
            continue
        placed = None
        for lines in label_forms(e["label"]):
            placed = fit_label(lines, segs, e["id"], taken, bounds, e["id"] in D.tokens)
            if placed:
                break
        if placed:
            labs[e["id"]] = {"r": [round(v, 1) for v in placed], "lines": lines}
            taken.append(placed)
        else:
            labs[e["id"]] = None
            # On a phone a label that does not fit is left off: the line under the drawing
            # says the arrow in full whenever a step is about it.
            if D.wide:
                D.problems.append(f"the label of arrow '{e['id']}' (\"{e['label']}\", {e['from']} to {e['to']}) has no "
                                  f"free space beside its line; shorten it, or leave an empty cell (\".\") or a row "
                                  f"between {e['from']} and {e['to']} in rows")
    return labs


def label_forms(t: str) -> list[list[str]]:
    """The label on one line, then split over two near the middle."""
    words = t.split()
    forms = [[t]]
    if len(words) > 1:
        k = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
        forms.append([" ".join(words[:k]), " ".join(words[k:])])
    return forms


def fit_label(lines, segs, eid, taken, bounds, token=False):
    """token: something moves along this arrow; put the label near the arrow's start so the
    token can rest on the free end without covering it."""
    w, h = max(text_w(x, 12) for x in lines) + 12, 16 * len(lines) + 2
    cands = []
    for (a, b) in sorted(segs[eid], key=lambda s: -(abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1]))):
        horiz = abs(a[1] - b[1]) < .5
        ln = abs(a[0] - b[0]) if horiz else abs(a[1] - b[1])
        if token and horiz and ln >= w + 16:
            cx = a[0] + (w / 2 + 8 if b[0] > a[0] else -w / 2 - 8)
            cands += [[cx - w / 2, a[1] - h - 3, w, h], [cx - w / 2, a[1] + 3, w, h]]
        # a short segment gets one try at its middle; the overlap tests decide whether it fits
        fs = (0.5, 0.35, 0.65, 0.25, 0.75) if ln >= (w + 8 if horiz else h + 8) else (0.5,)
        for f in fs:
            if horiz:
                cx = min(a[0], b[0]) + ln * f
                cands += [[cx - w / 2, a[1] - h - 3, w, h], [cx - w / 2, a[1] + 3, w, h]]
            else:
                cy = min(a[1], b[1]) + ln * f
                cands += [[a[0] + 6, cy - h / 2, w, h], [a[0] - 6 - w, cy - h / 2, w, h]]
    x0, y0, x1, y1 = bounds
    for c in cands:
        if c[0] < x0 or c[1] < y0 or c[0] + c[2] > x1 or c[1] + c[3] > y1:
            continue
        if any(overlap(c, t) for t in taken):
            continue
        if any(seg_hits(c, s) for ss in segs.values() for s in ss):
            continue
        return c
    return None


def overlap(a, b, m=2):
    return a[0] < b[0] + b[2] + m and b[0] < a[0] + a[2] + m and a[1] < b[1] + b[3] + m and b[1] < a[1] + a[3] + m


def seg_hits(r, s):
    (x1, y1), (x2, y2) = s
    seg = [min(x1, x2) - 1, min(y1, y2) - 1, abs(x2 - x1) + 2, abs(y2 - y1) + 2]
    return overlap(r, seg, 0)


# ---------- entry point

def phone_order(d: dict) -> tuple[dict, list[str]]:
    """Each container's members, and every box and group id, in the order a phone stacks them."""
    D = Diagram(d, False)

    def walk(cid):
        for m in D.members[cid]:
            yield m
            if m in D.groups:
                yield from walk(m)
    return D.members, list(walk(None))


def layout(d: dict, wide: bool, tokens: dict | None = None) -> dict:
    """tokens: arrow id -> the widest token text that moves along it in any step."""
    D = Diagram(d, wide, tokens)
    W, H = D.place()
    routes, headers = route_all(D, W, H)
    m = 24 if wide else 2
    labs = place_labels(D, routes, headers, (-m, -m, W + m, H + m) if wide else (m, -24, W - m, H + 24))
    # bounding box of everything drawn, then shift to a small margin
    xs, ys = [0, W], [0, H]
    for p in routes.values():
        xs += [q[0] for q in p]
        ys += [q[1] for q in p]
    for lb in labs.values():
        if lb:
            r = lb["r"]
            xs += [r[0], r[0] + r[2]]
            ys += [r[1], r[1] + r[3]]
    dx, dy = 8 - min(xs), 8 - min(ys)
    if not wide:
        dx = max(0, dx) if min(xs) < 0 else 0
    sh = lambda r: [round(r[0] + dx, 1), round(r[1] + dy, 1), round(r[2], 1), round(r[3], 1)]
    return {
        "w": round(max(xs) + dx + (8 if wide else 0), 1), "h": round(max(ys) + dy + 8, 1),
        "nodes": {nid: {"r": sh(D.rects[nid]), "lines": D.lines[nid]} for nid in D.nodes},
        "groups": {gid: {"r": sh(D.rects[gid]), "depth": D.depth[gid]} for gid in D.groups},
        "edges": {eid: {"pts": [[round(x + dx, 1), round(y + dy, 1)] for x, y in p],
                        "lab": {"r": sh(labs[eid]["r"]), "lines": labs[eid]["lines"]} if labs.get(eid) else None} for eid, p in routes.items()},
        "problems": D.problems,
    }
