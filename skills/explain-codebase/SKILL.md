---
name: explain-codebase
description: Build a narrated or step-by-step explanation page of how a codebase, or one part of it, works, with a diagram, highlighted code and a map, checked against the code and published as a private artifact. Run only when the user invokes /explain-codebase.
disable-model-invocation: true
argument-hint: "[what to explain] [narrated|steps]"
---

# Explain a codebase

You turn "explain this codebase to me" into a page the owner can watch or read on
a laptop or a phone. You write the content as a spec file (`spec.yaml`). The
skill's scripts check it, read the code, record the narration, draw the
diagrams and build the page. You never write the page's HTML.

The reader knows nothing of the codebase's internal terms. Every claim must be
true of the code at the commit you build from.

## The format

The owner picks it. Take it from the request:

- **narrated** (default): a voice reads each step while the diagram highlights
  what it talks about. The reader can switch to reading, change speed, or jump
  to a chapter.
- **steps**: the same page without audio. The reader moves through it with Next
  and Back.

Both include a map view for coming back later. If the request names no format,
use narrated and say so in your reply. Switching format later only needs a
rebuild with `--format`.

## Procedure

Paths below are relative to this skill's folder (the folder holding this
file). `PY` is `~/.cache/explain-codebase/venv/bin/python`.

1. **Scope.** Work out what to explain: the whole repo (the default when the
   user is in one), a feature, or a function. Ask only if the target is truly
   unclear. Set `size` to `codebase` (6-10 minutes), `feature` (3-6) or
   `function` (under 3). Make a folder outside the repo:
   `~/explanations/<repo>-<topic>-<YYYYMMDD>/`.
2. **Tools.** Run `scripts/setup.sh`. The first run downloads about 1.6 GB into
   `~/.cache/explain-codebase`. After that it returns at once.
3. **Read the code** with a budget. Start from the README and architecture
   docs, then the entry points. Pick **one real operation** the reader would
   recognise, such as a command they type or a request that arrives. Trace it
   through the code, reading the files it passes through. Do not read the whole
   repo. Note down:
   - the 5-12 parts that matter;
   - how they connect (who calls, hands over, reads, writes or notifies whom);
   - the internal terms a newcomer would trip on;
   - what happens when the operation fails.
4. **Outline** the chapters, following the shape in
   `reference/writing.md`. Read that file now: it holds the writing and diagram
   rules the owner asked for.
5. **Write `spec.yaml`** in the folder, following `reference/spec.md`. A small
   complete example is `examples/tiny/spec.yaml`. Every step that says
   something about the code cites it, with `code` (shown on screen) or `refs`
   (used only for checking).
6. **Build:** `PY scripts/build.py <folder>/spec.yaml`. It lists the problems it
   finds: first the spec's shape, then the code anchors. Fix them and rebuild
   until it passes. Read its warnings too.
7. **Check the page:** `PY scripts/shoot.py <folder>`. It visits every step at
   laptop and phone size under the publishing site's security rules. Fix every
   failure. Then open **every** screenshot in `<folder>/shots/` and look at it.
   Look for crowded or misleading drawings, arrows whose meaning isn't obvious,
   text that is hard to read, and steps where the highlight is on the wrong
   thing. Fix what you see in the spec, rebuild, and run it again.
8. **Listen** (narrated only): `PY scripts/hear.py <folder>`. It lists every
   word the transcriber heard differently. Some are transcriber errors. For
   real mispronunciations, such as names, abbreviations and code identifiers,
   add a `lexicon` entry giving the spoken form. Rebuild, then run `shoot.py`
   again.
9. **Audit the claims** of this final build. Have an independent model check
   every claim in `<folder>/claims.md` against the code (see "Claims audit"
   below).
   1. Fix each claim that comes back wrong or unclear, then rebuild and run
      `shoot.py` again.
   2. If `claims.md` changed, send only the changed claims back for checking
      (compare a copy of the audited file with the new one).
   3. When nothing wrong is left, record it:
      `PY scripts/gate.py audited <folder> --by "<auditor model>" --checked <N> --fixed <N>`.
10. **Publish.** First run `PY scripts/gate.py ready <folder>`. It refuses
    unless the current claims are the audited ones and the current page passed
    `shoot.py`; do what it says. Then publish the files it lists, and only
    those, with the claude-artifacts `publish_files` tool.
    - Publish each file under its own name, with the title from the spec and
      the icon `book`.
    - If the tool refuses the path, copy `out/` into your session's scratchpad
      and publish from there.
    - To update a published page, pass its slug and `base_version`.
    - Without that tool (Codex has none), the page cannot be published. Say
      so, and give the path to `out/index.html`.
11. **Reply.** Give:
    - the link;
    - the format and length;
    - the one operation followed;
    - what you checked, with the results: the claims audit (claims checked,
      wrong ones fixed), the render checks and the listening check;
    - anything you could not check, or would improve.

## Claims audit

Use the `cross-check` skill (mode `audit`) if it is available. It sends the
work to a model from another provider and records the call. Otherwise give
the same brief to a fresh agent that has not seen your work. Use this brief,
filled in:

```text
Review only. Do not edit files, commit, push, comment on PRs, or start
subagents. Use only what this brief gives you, the repository, and the web.

Repository: <repo path> at commit <sha from build.json>
Claims: <folder>/claims.md (sha256 <from the build output>)

## Decision at stake
Whether to publish an explanation of this codebase to a reader who will
trust it and cannot check it. Every claim is a premise.

## Premises
Each numbered item in claims.md (P = page title or summary, G = glossary
definition, R = shaded area, N = box on a diagram, E = arrow, S = step) is a
premise: "Is this true of the code at
this commit?" Cited excerpts are included. Uncited items must be checked by
reading the code. A claim is wrong if it says more, less or something
different from what the code does, including what a part does, who calls
whom, conditions, limits, defaults and order.

## What to return
Only the claims that are wrong or unclear, one row each:
ID | wrong / unclear | evidence (file:line) | a corrected wording
Then one line: how many claims you checked. Under 600 words.
```

If the audit cannot run at all, say so at the top of your reply and do not
call the page checked.

## Rules

- Do not change the repository you are explaining.
- Do not send its code or text anywhere except to the claims auditor. The
  narration is made on this machine.
- Keep everything you make in the explanation folder.
