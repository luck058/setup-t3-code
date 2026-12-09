"""Build an explanation page from spec.yaml.

    python build.py SPEC [--format narrated|steps] [--working-tree] [--out DIR]

Run it with the cache's Python (~/.cache/explain-codebase/venv/bin/python).
Reads the spec, checks it (exit 1 with every problem listed), reads cited code
from the repo at its current commit, lays out every diagram for a laptop and a
phone (layout.py), speaks the narration locally with Piper, and writes, next to
the spec (or into --out):

    out/index.html, out/audio.mp3   the page: publish exactly these
    claims.md      every claim the page makes, beside the code it cites: audit this
    build.json     title, commit, claims and page hashes, timings and the spoken text

Code is read with `git show <commit>:<path>`, so excerpts and line numbers match
the commit the links point to. --working-tree reads files from disk instead
(for explaining uncommitted work); the page then has no code links.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import yaml

from layout import MAX_DEPTH, layout, phone_order, text_w

SKILL = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("EXPLAIN_CACHE", Path.home() / ".cache/explain-codebase"))
VOICE = CACHE / "voices/en_US-lessac-high.onnx"
KINDS = ("calls", "hands", "reads", "writes", "alerts")
NODE_KINDS = ("code", "external", "person")
# size: (min minutes, max minutes, max steps). Over the maximum fails the build: a longer page
# means more claims to get wrong and a longer audit. Cut detail rather than stretch.
SIZES = {"function": (0.5, 3, 12), "feature": (2, 6, 28), "codebase": (5, 9, 45)}
# the diagram's share of a 1280x860 laptop screen, and the smallest text allowed on screen
# The laptop drawing area at 1280x860, measured, less room for a Now line on two lines; a close-up
# also has its path above it. The player pads the drawing by 6px on each side. 11.5px is the
# smallest text drawn in a diagram.
BOARD_W, BOARD_H, BOARD_H_CLOSEUP, BOARD_PAD, MIN_TEXT, SMALLEST_TEXT = 800, 640, 600, 12, 9.0, 11.5
STEP_GAP, CHAPTER_GAP = 0.45, 1.1

problems: list[str] = []
warnings: list[str] = []


def bad(msg: str) -> None:
    problems.append(msg)


# ---------- spec checking

def keys(obj, where: str, required: tuple, optional: tuple) -> bool:
    if not isinstance(obj, dict):
        bad(f"{where}: expected a mapping, got {type(obj).__name__}")
        return False
    for k in required:
        if k not in obj:
            bad(f"{where}: missing '{k}'")
    for k in obj:
        if k not in required + optional:
            bad(f"{where}: unknown key '{k}' (allowed: {', '.join(required + optional)})")
    return True


def text(v, where: str, required: bool = True) -> None:
    if v is None and not required:
        return
    if not isinstance(v, str) or not v.strip():
        bad(f"{where}: expected non-empty text")


def ids(v, where: str) -> list[str]:
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        bad(f"{where}: expected a list of ids")
        return []
    return v


def resolve_uses(spec: dict) -> None:
    """`- use: build` in a close-up copies the map's box 'build' (its text, file and about); it may add `group`."""
    diagrams = spec.get("diagrams") if isinstance(spec.get("diagrams"), dict) else {}
    mp = diagrams.get(spec.get("map")) or {}
    by_id = {n.get("id"): n for n in mp.get("nodes") or [] if isinstance(n, dict)}
    for did, g in diagrams.items():
        if not isinstance(g, dict) or not isinstance(g.get("nodes"), list):
            continue
        for i, n in enumerate(g["nodes"]):
            if not isinstance(n, dict) or "use" not in n:
                continue
            w = f"diagrams.{did}.nodes[{i}]"
            if did == spec.get("map"):
                bad(f"{w}.use: only a close-up reuses boxes from the map diagram")
            elif n["use"] not in by_id:
                bad(f"{w}.use: '{n['use']}' is not a box on the map diagram '{spec.get('map')}'")
            elif set(n) - {"use", "group"}:
                bad(f"{w}: a reused box takes only 'use' and 'group' (its text comes from the map)")
            else:
                src = by_id[n["use"]]
                g["nodes"][i] = {**{k: v for k, v in src.items() if k != "group"},
                                 **({"group": n["group"]} if "group" in n else {}), "_use": True}


def check_spec(spec: dict) -> None:
    keys(spec, "spec", ("title", "repo", "map", "size", "diagrams", "chapters"),
         ("summary", "format", "lexicon", "glossary"))
    text(spec.get("title"), "title")
    if spec.get("summary") is not None and not isinstance(spec["summary"], str):
        bad("summary: one line of text")
    if spec.get("format", "narrated") not in ("narrated", "steps"):
        bad(f"format: '{spec.get('format')}' not one of narrated, steps")
    if spec.get("size") not in SIZES:
        bad(f"size: '{spec.get('size')}' not one of {', '.join(SIZES)}")
    for name in ("lexicon", "glossary"):
        m = spec.get(name) or {}
        if not isinstance(m, dict) or not all(isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in m.items()):
            bad(f"{name}: expected a mapping of text to text")
    diagrams = spec.get("diagrams") or {}
    if not isinstance(diagrams, dict) or not diagrams:
        bad("diagrams: expected at least one diagram")
        diagrams = {}
    for did, g in diagrams.items():
        w = f"diagrams.{did}"
        if not keys(g, w, ("nodes", "edges"), ("title", "groups", "rows", "detail_of")):
            continue
        groups = {}
        for i, gr in enumerate(g.get("groups") or []):
            if keys(gr, f"{w}.groups[{i}]", ("id", "label"), ("sub", "parent", "rows")):
                groups[gr["id"]] = gr
                if gr.get("sub") and len(gr["sub"]) > 40:
                    bad(f"{w}.groups[{i}].sub: at most 40 characters")
        for gid, gr in groups.items():
            chain, p = [gid], gr.get("parent")
            while p is not None:
                if p not in groups:
                    bad(f"{w}: group '{gid}' has parent '{p}', which is not a group of this diagram")
                    break
                if p in chain:
                    bad(f"{w}: groups {' > '.join(chain + [p])} contain each other")
                    break
                chain.append(p)
                p = groups[p].get("parent")
            if len(chain) > MAX_DEPTH:
                bad(f"{w}: group '{gid}' is {len(chain)} groups deep; at most {MAX_DEPTH} (it must fit a phone)")
        seen = set()
        for i, n in enumerate(g.get("nodes") or []):
            nw = f"{w}.nodes[{i}]"
            if not keys(n, nw, ("id", "label"), ("sub", "kind", "group", "about", "ref", "facts", "_use")):
                continue
            facts = n.get("facts")
            if facts is not None:
                if not isinstance(facts, list) or not all(isinstance(f, str) and f.strip() for f in facts):
                    bad(f"{nw}.facts: a list of short texts")
                elif len(facts) > 2 or any(len(f) > 40 for f in facts):
                    bad(f"{nw}.facts: at most 2, each at most 40 characters (a few words each)")
            if n["id"] in seen or n["id"] in groups:
                bad(f"{nw}: id '{n['id']}' used twice")
            seen.add(n["id"])
            text(n.get("label"), f"{nw}.label")
            if n.get("kind", "code") not in NODE_KINDS:
                bad(f"{nw}: kind '{n['kind']}' not one of {', '.join(NODE_KINDS)}")
            if n.get("group") is not None and n["group"] not in groups:
                bad(f"{nw}: group '{n['group']}' is not in {w}.groups")
            if n.get("sub") and len(n["sub"]) > 60:
                bad(f"{nw}.sub: {len(n['sub'])} characters; keep it under 60 (a few words)")
            if n.get("ref") is not None:
                check_ref(n["ref"], f"{nw}.ref")
        if len(seen) > 12:
            bad(f"{w}: {len(seen)} boxes; at most 12 (aim for 6-9; split it, or leave detail to a close-up diagram)")
        members = {None: [n.get("id") for n in g.get("nodes") or [] if isinstance(n, dict) and not n.get("group")]
                   + [gid for gid, gr in groups.items() if not gr.get("parent")]}
        for gid in groups:
            members[gid] = [n.get("id") for n in g.get("nodes") or [] if isinstance(n, dict) and n.get("group") == gid] \
                + [x for x, gr in groups.items() if gr.get("parent") == gid]
        for cid, rows in [(None, g.get("rows"))] + [(gid, gr.get("rows")) for gid, gr in groups.items()]:
            check_rows(rows, members.get(cid, []), f"{w}.rows" if cid is None else f"{w}.groups[{cid}].rows")
        if g.get("detail_of") is not None and spec.get("map") in diagrams:
            mp_ids = {n.get("id") for n in diagrams[spec["map"]].get("nodes") or [] if isinstance(n, dict)}
            if did == spec.get("map"):
                bad(f"{w}.detail_of: the map diagram is the overview; only a close-up has detail_of")
            elif g["detail_of"] not in mp_ids:
                bad(f"{w}.detail_of: '{g['detail_of']}' is not a box on the map diagram '{spec['map']}'")
        for i, e in enumerate(g.get("edges") or []):
            ew = f"{w}.edges[{i}]"
            if not keys(e, ew, ("id", "from", "to", "kind", "label"), ("ref",)):
                continue
            if e["id"] in seen or e["id"] in groups:
                bad(f"{ew}: id '{e['id']}' used twice")
            seen.add(e["id"])
            if e["kind"] not in KINDS:
                bad(f"edge {e['id']}: kind '{e['kind']}' not one of {', '.join(KINDS)}")
            for end in ("from", "to"):
                if e[end] not in {n.get("id") for n in g.get("nodes") or []}:
                    bad(f"{ew}.{end}: '{e[end]}' is not a box in {did}")
            text(e.get("label"), f"{ew}.label")
            if isinstance(e.get("label"), str) and len(e["label"]) > 28:
                bad(f"{ew}.label: '{e['label']}' is {len(e['label'])} characters; at most 28")
            if e.get("ref") is not None:
                check_ref(e["ref"], f"{ew}.ref")
    mp = spec.get("map")
    if mp not in diagrams:
        bad(f"map: '{mp}' is not a diagram id")
    else:
        for n in diagrams[mp].get("nodes") or []:
            if isinstance(n, dict) and not n.get("about"):
                bad(f"diagrams.{mp}: box '{n.get('id')}' needs 'about' (the map shows it when tapped)")
    chapters = spec.get("chapters") or []
    if not isinstance(chapters, list) or not chapters:
        bad("chapters: expected at least one chapter")
        return
    n_steps = sum(len(ch.get("steps") or []) for ch in chapters if isinstance(ch, dict))
    if spec.get("size") in SIZES and n_steps > SIZES[spec["size"]][2]:
        bad(f"{n_steps} steps; at most {SIZES[spec['size']][2]} for size '{spec['size']}'. Cut detail: fewer steps make fewer claims to get wrong")
    for ci, ch in enumerate(chapters):
        cw = f"chapters[{ci}]"
        if not keys(ch, cw, ("title", "diagram", "steps"), ()):
            continue
        g = diagrams.get(ch["diagram"])
        if g is None:
            bad(f"{cw}.diagram: '{ch['diagram']}' is not a diagram id")
            continue
        known = {n.get("id") for n in g.get("nodes") or []} | {e.get("id") for e in g.get("edges") or []}
        edges = {e.get("id") for e in g.get("edges") or []}
        if not isinstance(ch["steps"], list) or not ch["steps"]:
            bad(f"{cw}.steps: expected at least one step")
            continue
        # writing.md's shape: an opening chapter of 3-6 steps, middle ones of 4-12, a closing summary of 1-2
        least, most = (1, 2) if ci == len(chapters) - 1 else (3, 6) if ci == 0 else (4, 12)
        if len(ch["steps"]) < least:
            warnings.append(f"{cw}: {len(ch['steps'])} steps; this chapter reads best with {least}-{most} (merge it into a neighbour)")
        if ch["diagram"] == spec.get("map"):
            run, last = [], None
            for si, s in enumerate(ch["steps"] + [{}]):
                f = [x for x in (s.get("focus") or []) if x in {n.get("id") for n in g.get("nodes") or []}] if isinstance(s, dict) else []
                one = f[0] if len(f) == 1 else None
                if one and one == last:
                    run.append(si)
                else:
                    if len(run) >= 3:
                        warnings.append(f"{cw}: steps {run[0] + 1}-{run[-1] + 1} all light up '{last}' on the overview; "
                                        f"give this chapter a close-up (a diagram with detail_of: {last}) so each step shows its own part")
                    run, last = ([si], one) if one else ([], None)
        uses_show = any(isinstance(s, dict) and s.get("show") for s in ch["steps"])
        parent_of = {n.get("id"): n.get("group") for n in g.get("nodes") or [] if isinstance(n, dict)}
        parent_of |= {gr.get("id"): gr.get("parent") for gr in g.get("groups") or [] if isinstance(gr, dict)}

        def in_group(x, gid):   # box or group x sits somewhere inside group gid
            seen_up = set()
            while x is not None and x not in seen_up:
                seen_up.add(x)
                x = parent_of.get(x)
                if x == gid:
                    return True
            return False
        shown: set = set()
        ends = {e.get("id"): (e.get("from"), e.get("to")) for e in g.get("edges") or []}
        visible = lambda x: not uses_show or (x in shown and all(n in shown for n in ends.get(x, ())))
        for si, s in enumerate(ch["steps"]):
            sw = f"{cw}.steps[{si}]"
            if not keys(s, sw, ("say",), ("framing", "show", "focus", "move", "code", "refs")):
                continue
            shown |= set(ids(s.get("show"), f"{sw}.show"))
            for x in ids(s.get("focus"), f"{sw}.focus") + ([s["move"]["edge"]] if isinstance(s.get("move"), dict) and "edge" in s["move"] else []):
                if x in known and not visible(x):
                    bad(f"{sw}: '{x}' is highlighted but not shown yet in this chapter; add it (and an arrow's two boxes) to show")
            text(s.get("say"), f"{sw}.say")
            gids = {gr.get("id") for gr in g.get("groups") or [] if isinstance(gr, dict)}
            for k in ("show", "focus"):
                for x in ids(s.get(k), f"{sw}.{k}"):
                    if x not in known and not (k == "focus" and x in gids):
                        bad(f"{sw}.{k}: '{x}' is not a box or arrow{' or group' if k == 'focus' else ''} in diagram {ch['diagram']}")
                    elif k == "focus" and x in gids and uses_show and not any(in_group(n, x) for n in shown):
                        bad(f"{sw}: group '{x}' is highlighted but none of its boxes is shown yet in this chapter; add one to show")
            mv = s.get("move")
            if mv is not None:
                if isinstance(mv, list):
                    bad(f"{sw}.move: one move per step (a mapping, not a list)")
                elif keys(mv, f"{sw}.move", ("edge", "token"), ()):
                    if mv["edge"] not in edges:
                        bad(f"{sw}.move.edge: '{mv['edge']}' is not an arrow in diagram {ch['diagram']}")
                    if isinstance(mv.get("token"), str) and len(mv["token"]) > 24:
                        bad(f"{sw}.move.token: at most 24 characters")
            if s.get("code") is not None:
                c = s["code"]
                if keys(c, f"{sw}.code", ("file", "find", "mark"), ("lines",)):
                    if not isinstance(c.get("lines", 10), int) or not 1 <= c.get("lines", 10) <= 30:
                        bad(f"{sw}.code.lines: a whole number from 1 to 30")
                    elif c.get("lines", 10) > 12:
                        warnings.append(f"{sw}.code.lines: {c['lines']} lines; 12 or fewer, with the marked lines near the top, read best")
                    if not (isinstance(c.get("mark"), list) and c["mark"] and all(isinstance(x, str) and x.strip() for x in c["mark"])):
                        bad(f"{sw}.code.mark: a non-empty list of text found on the lines to highlight")
            for ri, r in enumerate(s.get("refs") or []):
                check_ref(r, f"{sw}.refs[{ri}]")
            if not s.get("framing") and not s.get("code") and not s.get("refs"):
                bad(f"{sw}: says something about the code but cites nothing; add code or refs, or mark it framing: true")
            if isinstance(s.get("say"), str):
                n = len(re.findall(r"[.!?](\s|$)", s["say"].strip()))
                if n > 3:
                    warnings.append(f"{sw}.say: {n} sentences; one idea per step reads better (1-2 sentences)")


def check_ref(r, where: str) -> None:
    keys(r, where, ("file", "find"), ("lines",))


def check_rows(rows, members: list, where: str) -> None:
    """Rows hold this container's own members; a repeated id must fill a rectangle."""
    if rows is None:
        return
    if not isinstance(rows, list) or not rows or not all(isinstance(r, list) and r for r in rows):
        bad(f"{where}: a list of rows, each a list of ids (\".\" for an empty cell)")
        return
    cells: dict = {}
    for r, row in enumerate(rows):
        for c, x in enumerate(row):
            if x in (".", None):
                continue
            if not isinstance(x, str) or x not in members:
                bad(f"{where}: '{x}' is not a box or group directly inside this container (members: {', '.join(map(str, members))})")
                continue
            cells.setdefault(x, set()).add((r, c))
    for x, cs in cells.items():
        r0, r1 = min(r for r, _ in cs), max(r for r, _ in cs)
        c0, c1 = min(c for _, c in cs), max(c for _, c in cs)
        if len(cs) != (r1 - r0 + 1) * (c1 - c0 + 1):
            bad(f"{where}: '{x}' appears in cells that do not form one block; repeat an id only in neighbouring cells")
    missing = [m for m in members if m not in cells]
    if missing:
        bad(f"{where}: {', '.join(missing)} not placed; every member of a container with rows needs a cell")


# ---------- reading code at a commit

class Repo:
    def __init__(self, path: Path, working_tree: bool):
        self.path = path
        self.working_tree = working_tree
        run = lambda *a: subprocess.run(["git", "-C", str(path), *a], capture_output=True, text=True)
        top = run("rev-parse", "--show-toplevel")
        if top.returncode and not working_tree:
            raise SystemExit(f"repo: {path} is not a git repository (use --working-tree to explain plain files)")
        # File paths in the spec are relative to `repo:`, which may be a folder inside a repository.
        self.root = Path(top.stdout.strip()) if not top.returncode else path
        self.prefix = "" if self.root == path else os.path.relpath(path, self.root).replace(os.sep, "/") + "/"
        self.commit = run("rev-parse", "HEAD").stdout.strip() if not top.returncode else "working-tree"
        self.dirty = run("status", "--porcelain").stdout.strip() if not top.returncode else ""
        url = run("remote", "get-url", "origin").stdout.strip() if not top.returncode else ""
        m = re.match(r"(?:git@github\.com:|https://github\.com/)([^/]+/[^/]+?)(?:\.git)?$", url)
        self.web = None if working_tree or not m else f"https://github.com/{m.group(1)}/blob/{self.commit}"
        self.files: dict[str, list[str] | None] = {}
        self._git = lambda *a: subprocess.run(["git", "-C", str(self.root), *a], capture_output=True, text=True)

    def lines(self, file: str) -> list[str] | None:
        if file not in self.files:
            rel = posixpath.normpath(self.prefix + file)  # from the repository root; git needs it normalized
            if self.working_tree:
                p = self.path / file
                self.files[file] = p.read_text().split("\n") if p.is_file() else None
            else:
                r = self._git("show", f"{self.commit}:{rel}")
                self.files[file] = r.stdout.split("\n") if r.returncode == 0 else None
                if r.returncode == 0 and self._git("status", "--porcelain", "--", rel).stdout.strip():
                    warnings.append(f"{file} has uncommitted changes; the page shows it as committed at {self.commit[:7]}")
        return self.files[file]

    def find(self, file: str, anchor: str, where: str) -> int | None:
        ls = self.lines(file)
        if ls is None:
            bad(f"{where}: file '{file}' not found at {'the working tree' if self.working_tree else self.commit[:7]}")
            return None
        body = "\n".join(ls)
        first = body.find(anchor)
        n = 0 if first < 0 else 1 + (body.find(anchor, first + 1) >= 0)
        if n != 1:
            bad(f"{where}: anchor {anchor!r} " + (f"is not in {file}" if not n else f"occurs more than once in {file}; make it longer so it is unique")
                + ("; it holds a backslash and n, not a line break: to match across lines, write it in double quotes "
                   "(\"...\\n...\") so YAML turns \\n into a line break" if not n and "\\n" in anchor else ""))
            return None
        return body[:first].count("\n") + 1

    def url(self, file: str, a: int, b: int) -> str | None:
        return f"{self.web}/{posixpath.normpath(self.prefix + file)}#L{a}-L{b}" if self.web else None


# ---------- narration

def term_pattern(t: str) -> str:
    """A glossary term and its plural: policy/policies, box/boxes, worktree/worktrees."""
    if re.search(r"[^aeiou]y$", t):
        return re.escape(t[:-1]) + "(?:y|ies)"
    return re.escape(t) + "(?:s|es)?"


def spoken(t: str, lexicon: dict) -> str:
    t = t.replace("`", "")
    for written, say in sorted(lexicon.items(), key=lambda kv: -len(kv[0])):
        t = re.sub(r"(?<![\w-])" + re.escape(written) + r"(?![\w-])", say, t)
    return t


def synth(voice, t: str) -> bytes:
    from piper_tts import SynthesisConfig
    d = CACHE / "tts"
    d.mkdir(parents=True, exist_ok=True)
    p = d / (hashlib.sha256(f"lessac-high|1.0|{t}".encode()).hexdigest()[:24] + ".wav")
    if not p.exists():
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            voice.synthesize_wav(t, w, SynthesisConfig(length_scale=1.0))
        p.write_bytes(buf.getvalue())
    with wave.open(str(p), "rb") as w:
        return w.readframes(w.getnframes())


# ---------- main

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", type=Path)
    ap.add_argument("--format", choices=("narrated", "steps"))
    ap.add_argument("--working-tree", action="store_true")
    ap.add_argument("--out", type=Path, help="folder for the outputs (default: the spec's folder)")
    a = ap.parse_args()
    spec_path = a.spec.resolve()
    try:
        spec = yaml.safe_load(spec_path.read_text())
    except yaml.YAMLError as e:
        raise SystemExit(f"spec is not valid YAML: {e}")
    if not isinstance(spec, dict):
        raise SystemExit("spec: expected a mapping at the top")
    resolve_uses(spec)
    check_spec(spec)
    if problems:
        fail()
    fmt = a.format or spec.get("format", "narrated")
    repo = Repo((spec_path.parent / spec["repo"]).resolve(), a.working_tree)
    lexicon, glossary = spec.get("lexicon") or {}, spec.get("glossary") or {}

    # resolve every citation
    snippets: dict[str, dict] = {}
    claims_cites: dict[str, list[str]] = {}

    def cite(r: dict, where: str, n_default: int = 6) -> dict | None:
        line = repo.find(r["file"], r["find"], where)
        if line is None:
            return None
        ls = repo.lines(r["file"])
        n = r.get("lines", n_default)
        end = min(len(ls), line + n - 1)
        return {"file": r["file"], "line": line, "end": end, "url": repo.url(r["file"], line, end),
                "lines": ls[line - 1: end]}

    diagrams = {}
    for did, g in spec["diagrams"].items():
        nodes = []
        for n in g["nodes"]:
            out = {k: n[k] for k in ("id", "label", "sub", "kind", "group", "about", "facts") if k in n}
            if n.get("_use"):
                out["_use"] = out["fromMap"] = True
            if n.get("ref"):
                c = cite(n["ref"], f"diagrams.{did}.nodes[{n['id']}].ref")
                if c:
                    out["at"] = {"file": c["file"], "line": c["line"], "url": c["url"]}
                    out["_cite"] = c
                out["ref"] = {"file": n["ref"]["file"]}
            nodes.append(out)
        edges = []
        for e in g["edges"]:
            out = {k: e[k] for k in ("id", "from", "to", "kind", "label")}
            if e.get("ref"):
                c = cite(e["ref"], f"diagrams.{did}.edges[{e['id']}].ref")
                if c:
                    out["_cite"] = c
            edges.append(out)
        d = {"title": g.get("title", did), "groups": g.get("groups") or [], "rows": g.get("rows"),
             "nodes": nodes, "edges": edges}
        if g.get("detail_of"):
            d["detail_of"] = g["detail_of"]
        tokens: dict[str, str] = {}   # arrow -> widest token moving along it, so the layout leaves room
        for ch in spec["chapters"]:
            for s in ch["steps"] if ch["diagram"] == did else []:
                mv = s.get("move")
                if isinstance(mv, dict) and mv.get("token"):
                    t = tokens.get(mv["edge"], "")
                    if text_w(mv["token"], 12.5, 600) > text_w(t, 12.5, 600):
                        tokens[mv["edge"]] = mv["token"]
        lay = {}
        for size, wide in (("wide", True), ("narrow", False)):
            L = layout(d, wide, tokens)
            for msg in L.pop("problems"):
                bad(f"diagrams.{did} ({'laptop' if wide else 'phone'} layout): {msg}")
            lay[size] = L
        W, H = lay["wide"]["w"], lay["wide"]["h"]
        bh = BOARD_H_CLOSEUP if g.get("detail_of") else BOARD_H
        scale = min(1.15, BOARD_W / (W + BOARD_PAD), bh / (H + BOARD_PAD))
        if SMALLEST_TEXT * scale < MIN_TEXT:
            k = SMALLEST_TEXT / MIN_TEXT
            fw, fh = BOARD_W * k - BOARD_PAD, bh * k - BOARD_PAD
            over = []
            if W > fw:
                over.append(f"{W - fw:.0f}px too wide{widest_row(d, lay['wide'])}: use fewer columns or shorter labels and facts")
            if H > fh:
                over.append(f"{H - fh:.0f}px too tall: use fewer rows, or fewer facts in the tallest boxes")
            bad(f"diagrams.{did}: laid out for a laptop it is {W:.0f}x{H:.0f}px; it must fit {fw:.0f}x{fh:.0f} "
                f"for its smallest text to be {MIN_TEXT:.0f}px on screen. It is " + "; and ".join(over)
                + ". Or move detail to a close-up")
        d["layout"] = lay
        diagrams[did] = d

    chapters = []
    for ci, ch in enumerate(spec["chapters"]):
        steps = []
        for si, s in enumerate(ch["steps"]):
            w = f"chapters[{ci}].steps[{si}]"
            st = {"text": s["say"].strip(), "show": s.get("show") or [], "focus": s.get("focus") or [],
                  "move": s.get("move"), "code": None, "framing": bool(s.get("framing")), "_cites": []}
            if s.get("code"):
                c = s["code"]
                cc = cite(c, f"{w}.code", c.get("lines", 10))
                if cc:
                    sid = f"s{len(snippets) + 1}"
                    snippets[sid] = {"file": cc["file"], "start": cc["line"], "lines": cc["lines"],
                                     "url": cc["url"]}
                    marks = []
                    for m in c.get("mark") or []:
                        hit = [cc["line"] + i for i, l in enumerate(cc["lines"]) if m in l]
                        if not hit:
                            bad(f"{w}.code.mark: {m!r} is not on any of the {len(cc['lines'])} lines shown from {cc['file']}:{cc['line']}"
                                + ("; a mark is matched within one line, so give each line its own mark" if "\n" in m else ""))
                        marks += hit
                    st["code"] = {"id": sid, "mark": sorted(set(marks))}
                    st["_cites"].append({**cc, "mark": set(marks)})
            for ri, r in enumerate(s.get("refs") or []):
                cc = cite(r, f"{w}.refs[{ri}]")
                if cc:
                    st["_cites"].append(cc)
            steps.append(st)
        chapters.append({"title": ch["title"], "diagram": ch["diagram"], "steps": steps})
    if problems:
        fail()

    # glossary terms that never appear
    alltext = " ".join(s["text"] for c in chapters for s in c["steps"]).lower()
    for t in glossary:
        if not re.search(r"\b" + term_pattern(t.lower()) + r"\b", alltext):
            warnings.append(f"glossary: '{t}' never appears in the narration")

    folder = (a.out or spec_path.parent).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / "out"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()

    # narration and timing
    duration = None
    spoken_steps = []
    words = sum(len(s["text"].split()) for c in chapters for s in c["steps"])
    if fmt == "narrated":
        from piper_tts import PiperVoice
        import imageio_ffmpeg
        voice = PiperVoice.load(str(VOICE))
        rate = voice.config.sample_rate
        pcm = bytearray()
        t = lambda: len(pcm) / (rate * 2)
        silence = lambda s: b"\x00\x00" * int(rate * s)
        pcm += silence(0.3)
        # A step's speech is cached by its words, so only new or changed steps take time.
        print("recording the narration (steps recorded before are reused)", flush=True)
        for ci, ch in enumerate(chapters):
            print(f"  chapter {ci + 1} of {len(chapters)}", flush=True)
            if ci:
                pcm += silence(CHAPTER_GAP - STEP_GAP)
            ch["start"] = round(t(), 3)
            for st in ch["steps"]:
                say = spoken(st["text"], lexicon)
                st["start"] = round(t(), 3)
                pcm += synth(voice, say)
                st["end"] = round(t(), 3)
                pcm += silence(STEP_GAP)
                spoken_steps.append({"start": st["start"], "end": st["end"], "say": say, "text": st["text"]})
        duration = round(t(), 3)
        tmp = folder / ".narration.wav"
        with wave.open(str(tmp), "wb") as wv:
            wv.setnchannels(1)
            wv.setsampwidth(2)
            wv.setframerate(rate)
            wv.writeframes(bytes(pcm))
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(tmp),
                        "-ac", "1", "-c:a", "libmp3lame", "-b:a", "64k", str(out / "audio.mp3")], check=True)
        tmp.unlink()

    minutes = duration / 60 if duration else words / 190
    lo, hi, _ = SIZES[spec["size"]]
    if minutes > hi:
        bad(f"length {minutes:.1f} min is over the {hi} min limit for size '{spec['size']}'; cut steps or detail")
        fail()
    if minutes < lo:
        warnings.append(f"length {minutes:.1f} min is under {lo} min for size '{spec['size']}'")

    # the page
    strip = lambda d: {k: v for k, v in d.items() if not k.startswith("_")}
    data = {
        "title": spec["title"], "summary": spec.get("summary") or "", "format": fmt,
        "audio": "audio.mp3" if duration else None, "duration": duration, "readMinutes": round(words / 190, 1),
        "map": spec["map"], "glossary": glossary,
        "diagrams": {did: {**{k: v for k, v in g.items() if k != "rows"}, "nodes": [strip(n) for n in g["nodes"]],
                           "edges": [strip(e) for e in g["edges"]]} for did, g in diagrams.items()},
        "chapters": [{"title": c["title"], "diagram": c["diagram"], "start": c.get("start"),
                      "steps": [strip(s) for s in c["steps"]]} for c in chapters],
        "snippets": snippets, "commit": None if repo.working_tree else repo.commit,
    }
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (SKILL / "player/index.html").read_text()
    search = (f"{spec['title']}. {(spec.get('summary') or '').strip()} A {'narrated, ' if fmt == 'narrated' else ''}step-by-step walkthrough of how this code "
              "works, drawn as a diagram of its parts with the part under discussion highlighted; it can also be read "
              "step by step or explored as a map.")
    html = html.replace("__TITLE__", esc(spec["title"])).replace("__SEARCH__", esc(search[:590]).replace('"', "&quot;"))
    html = html.replace("__DATA__", blob)
    (out / "index.html").write_text(html)

    # claims for the audit
    claims = claims_md(spec, diagrams, chapters, glossary, repo)
    (folder / "claims.md").write_text(claims)
    claims_hash = hashlib.sha256(claims.encode()).hexdigest()


    info = {"title": spec["title"], "commit": repo.commit, "working_tree": repo.working_tree, "dirty": bool(repo.dirty),
            "format": fmt, "duration": duration, "minutes": round(minutes, 1), "words": words,
            "steps": sum(len(c["steps"]) for c in chapters), "chapters": len(chapters),
            "claims_sha256": claims_hash,
            "page_sha256": hashlib.sha256(b"".join((out / n).read_bytes() for n in sorted(os.listdir(out)))).hexdigest(),
            "spoken": spoken_steps, "lexicon": lexicon,
            "publish": sorted(p.name for p in out.iterdir())}
    (folder / "build.json").write_text(json.dumps(info, indent=1))

    for w in warnings:
        print("warning:", w)
    print(f"built {fmt}: {info['chapters']} chapters, {info['steps']} steps, {minutes:.1f} min, "
          f"commit {repo.commit[:7]}{' (working tree)' if repo.working_tree else ''}")
    print(f"publish: {', '.join(str(out / p) for p in info['publish'])}")
    print(f"claims: {folder / 'claims.md'} sha256 {claims_hash[:16]}")


def widest_row(d: dict, L: dict) -> str:
    """' (the widest row holds a, b, c)' for the diagram's own rows, from the laptop layout."""
    rect = {k: v["r"] for part in ("nodes", "groups") for k, v in (L.get(part) or {}).items()}
    best = None
    for row in d.get("rows") or []:
        ids = [x for x in dict.fromkeys(row) if x in rect]
        if ids:
            w = max(rect[x][0] + rect[x][2] for x in ids) - min(rect[x][0] for x in ids)
            best = max(best or (0, []), (w, ids))
    return f" (the widest row holds {', '.join(best[1])})" if best else ""


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def claims_md(spec, diagrams, chapters, glossary, repo) -> str:
    at = "the working tree" if repo.working_tree else f"commit {repo.commit}"
    L = [f"# Claims to check: {spec['title']}", "",
         f"Repository {repo.root} at {at}. Read files with `git show {repo.commit}:{repo.prefix}<path>`." if not repo.working_tree
         else f"Repository {repo.path}, working tree.",
         "Check every numbered claim against the code. Cited excerpts are given; an",
         "uncited claim must be checked by searching the code. Highlighted lines (») must",
         "be the lines the claim is about.", ""]

    def excerpt(c):
        mk = c.get("mark") or set()
        return [f"  cited: {c['file']}:{c['line']}-{c['end']}" + ("  (» = highlighted on the page)" if mk else ""), "  ```",
                *[f"  {'»' if c['line'] + i in mk else ' '}{c['line'] + i:5d}  {l}" for i, l in enumerate(c["lines"])], "  ```"]

    L += ["## Page", "", f"- P1 Title: {spec['title']}"] + ([f"- P2 Summary: {spec['summary']}"] if spec.get("summary") else []) + [""]
    if glossary:
        L += ["## Glossary (definitions the page shows)", ""]
        for i, (k, v) in enumerate(glossary.items(), 1):
            L += [f"- G{i} **{k}**: {v}"]
        L += [""]
    for did, g in diagrams.items():
        L += [f"## Diagram {did}: {g['title']}", ""]
        if g.get("detail_of"):
            L += [f"(A close-up of the map's box '{g['detail_of']}'. Boxes marked 'from the map' are checked there.)"]
        glab = {gr["id"]: gr["label"] for gr in g["groups"]}
        members, order = phone_order(g)   # boxes and groups in the order a phone stacks them
        label = {x["id"]: x["label"] for x in g["nodes"] + g["groups"]}
        gby, nby = {gr["id"]: gr for gr in g["groups"]}, {n["id"]: n for n in g["nodes"]}
        for x in order + [i for i in list(gby) + list(nby) if i not in order]:
            if x in gby:
                gr = gby[x]
                inside = [label[m] for m in members.get(x, [])]
                L += [f"- R:{did}.{x} Box labelled \"{gr['label']}\"" + (f" ({gr['sub']})" if gr.get("sub") else "") +
                      (f", inside \"{glab[gr['parent']]}\"" if gr.get("parent") else "") + " holding: " + ", ".join(inside)]
                continue
            n = nby[x]
            if n.get("_use"):
                L += [f"- N:{did}.{n['id']} **{n['label']}** (from the map" +
                      (f"; drawn inside \"{glab[n['group']]}\")" if n.get("group") else ")")]
                continue
            desc = " — ".join(x for x in (n.get("sub"), n.get("about")) if x)
            if n.get("facts"):
                desc += " — facts shown in the box: " + "; ".join(n["facts"])
            L += [f"- N:{did}.{n['id']} **{n['label']}**" + (f": {desc}" if desc else "") +
                  ("" if n.get("_cite") or n.get("kind") in ("external", "person") else "  (uncited)")]
            if n.get("_cite"):
                L += excerpt(n["_cite"])
        lab = {n["id"]: n["label"] for n in g["nodes"]}
        for e in g["edges"]:
            L += [f"- E:{did}.{e['id']} {lab[e['from']]} --{e['label']}--> {lab[e['to']]} (arrow kind: {e['kind']})" +
                  ("" if e.get("_cite") else "  (uncited)")]
            if e.get("_cite"):
                L += excerpt(e["_cite"])
        L += [""]
    for ci, c in enumerate(chapters, 1):
        L += [f"## Chapter {ci}", "", f"- C{ci} Chapter title: {c['title']}"]
        lab = {n["id"]: n["label"] for n in diagrams[c["diagram"]]["nodes"]}
        arrows = {e["id"]: e for e in diagrams[c["diagram"]]["edges"]}
        for si, s in enumerate(c["steps"], 1):
            mv = ""
            if s.get("move"):
                e = arrows[s["move"]["edge"]]
                mv = f" [On screen: a token labelled \"{s['move']['token']}\" travels {lab[e['from']]} --{e['label']}--> {lab[e['to']]}]"
            L += [f"- S{ci}.{si}{' (framing)' if s['framing'] else ''} {s['text']}{mv}"]
            for cc in s["_cites"]:
                L += excerpt(cc)
        L += [""]
    return "\n".join(L)


def fail() -> None:
    print(f"spec has {len(problems)} problem(s):", file=sys.stderr)
    for p in problems:
        print("  -", p, file=sys.stderr)
    for w in warnings:
        print("warning:", w, file=sys.stderr)
    raise SystemExit(1)


if __name__ == "__main__":
    main()
