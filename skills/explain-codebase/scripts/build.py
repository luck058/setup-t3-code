"""Build an explanation page from spec.yaml.

    python build.py SPEC [--format narrated|steps] [--working-tree] [--out DIR]

Run it with the cache's Python (~/.cache/explain-codebase/venv/bin/python).
Reads the spec, checks it (exit 1 with every problem listed), reads cited code
from the repo at its current commit, speaks the narration locally with Piper,
and writes, next to the spec (or into --out):

    out/index.html, out/elk.js, out/audio.mp3   the page: publish exactly these
    claims.md      every claim the page makes, beside the code it cites: audit this
    build.json     commit, claims and page hashes, timings and the spoken text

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

SKILL = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("EXPLAIN_CACHE", Path.home() / ".cache/explain-codebase"))
VOICE = CACHE / "voices/en_US-lessac-high.onnx"
KINDS = ("calls", "hands", "reads", "writes", "alerts")
NODE_KINDS = ("code", "external", "person")
# size: (min minutes, max minutes, max steps). Over the maximum fails the build: a longer page
# means more claims to get wrong and a longer audit. Cut detail rather than stretch.
SIZES = {"function": (0.5, 3, 12), "feature": (2, 6, 28), "codebase": (5, 9, 45)}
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


def check_spec(spec: dict) -> None:
    keys(spec, "spec", ("title", "repo", "map", "size", "diagrams", "chapters"),
         ("summary", "format", "lexicon", "glossary"))
    text(spec.get("title"), "title")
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
        if not keys(g, w, ("nodes", "edges"), ("title", "groups")):
            continue
        groups = set()
        for i, gr in enumerate(g.get("groups") or []):
            if keys(gr, f"{w}.groups[{i}]", ("id", "label"), ()):
                groups.add(gr["id"])
        seen = set()
        for i, n in enumerate(g.get("nodes") or []):
            nw = f"{w}.nodes[{i}]"
            if not keys(n, nw, ("id", "label"), ("sub", "kind", "group", "about", "ref")):
                continue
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
            bad(f"{w}: {len(seen)} boxes; at most 12 (aim for 6-9; split it, or leave detail to a chapter diagram)")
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
        uses_show = any(isinstance(s, dict) and s.get("show") for s in ch["steps"])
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
            for k in ("show", "focus"):
                for x in ids(s.get(k), f"{sw}.{k}"):
                    if x not in known:
                        bad(f"{sw}.{k}: '{x}' is not a box or arrow in diagram {ch['diagram']}")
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
            bad(f"{where}: anchor {anchor!r} " + (f"is not in {file}" if not n else f"occurs more than once in {file}; make it longer so it is unique"))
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
            out = {k: n[k] for k in ("id", "label", "sub", "kind", "group", "about") if k in n}
            if n.get("ref"):
                c = cite(n["ref"], f"diagrams.{did}.nodes[{n['id']}].ref")
                if c:
                    out["at"] = {"file": c["file"], "line": c["line"], "url": c["url"]}
                    out["_cite"] = c
            nodes.append(out)
        edges = []
        for e in g["edges"]:
            out = {k: e[k] for k in ("id", "from", "to", "kind", "label")}
            if e.get("ref"):
                c = cite(e["ref"], f"diagrams.{did}.edges[{e['id']}].ref")
                if c:
                    out["_cite"] = c
            edges.append(out)
        diagrams[did] = {"title": g.get("title", did), "groups": g.get("groups") or [], "nodes": nodes, "edges": edges}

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
                            bad(f"{w}.code.mark: {m!r} is not on any of the {len(cc['lines'])} lines shown from {cc['file']}:{cc['line']}")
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
    shutil.copy(CACHE / "lib/elk.bundled.js", out / "elk.js")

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
        for ci, ch in enumerate(chapters):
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
        "title": spec["title"], "summary": spec.get("summary", ""), "format": fmt,
        "audio": "audio.mp3" if duration else None, "duration": duration, "readMinutes": round(words / 190, 1),
        "map": spec["map"], "glossary": glossary,
        "diagrams": {did: {**g, "nodes": [strip(n) for n in g["nodes"]], "edges": [strip(e) for e in g["edges"]]}
                     for did, g in diagrams.items()},
        "chapters": [{"title": c["title"], "diagram": c["diagram"], "start": c.get("start"),
                      "steps": [strip(s) for s in c["steps"]]} for c in chapters],
        "snippets": snippets, "commit": None if repo.working_tree else repo.commit,
    }
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (SKILL / "player/index.html").read_text()
    html = html.replace("__TITLE__", esc(spec["title"])).replace("__DATA__", blob)
    (out / "index.html").write_text(html)

    # claims for the audit
    claims = claims_md(spec, diagrams, chapters, glossary, repo)
    (folder / "claims.md").write_text(claims)
    claims_hash = hashlib.sha256(claims.encode()).hexdigest()


    info = {"commit": repo.commit, "working_tree": repo.working_tree, "dirty": bool(repo.dirty),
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
        for gr in g["groups"]:
            L += [f"- R:{did}.{gr['id']} Shaded area labelled \"{gr['label']}\" holding: " +
                  ", ".join(n["label"] for n in g["nodes"] if n.get("group") == gr["id"])]
        for n in g["nodes"]:
            desc = " — ".join(x for x in (n.get("sub"), n.get("about")) if x)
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
