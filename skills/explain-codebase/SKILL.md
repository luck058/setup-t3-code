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

Both include a map view for coming back later, and a "Full screen" button under
the diagram, on a phone and a laptop. During narration the full-screen controls
hide after 3 seconds; a tap brings them back. If the request names no format,
use narrated and say so in your reply. Switching format later only needs a
rebuild with `--format`.

## Procedure

Paths below are relative to this skill's folder (the folder holding this
file). `PY` is `~/.cache/explain-codebase/venv/bin/python`.

1. **Scope.** Work out what to explain: the whole repo (the default when the
   user is in one), a feature, or a function. Ask only if the target is truly
   unclear. Set `size`:

   | size | length | at most |
   |---|---|---|
   | `codebase` | 5-9 minutes | 45 steps |
   | `feature` | 2-6 minutes | 28 steps |
   | `function` | under 3 minutes | 12 steps |

   The build fails above these limits. A shorter page has fewer claims to get
   wrong, so cut detail rather than squeeze it in. Make a folder outside the
   repo: `~/explanations/<repo>-<topic>-<YYYYMMDD>/`.
2. **Tools.** Run `scripts/setup.sh`. The first run downloads about 1.6 GB into
   `~/.cache/explain-codebase`. After that it returns at once. Then read
   `reference/writing.md`: it holds the writing and diagram rules the owner
   asked for, and the shape of the page.
3. **Read the code** with a budget. Start from the README and architecture
   docs, then the entry points. Pick **one real operation** the reader would
   recognise, such as a command they type or a request that arrives. Trace it
   through the code, reading the files it passes through. Do not read the whole
   repo. Note down:
   - the 6-9 parts that matter;
   - how they connect (who calls, hands over, reads, writes or notifies whom);
   - the internal terms a newcomer would trip on;
   - what happens when the operation fails.

   Write down only what you have read in the code, not what names suggest.
   For anything about money, limits, defaults, approvals or failures, read
   one call deeper, down to the function that enforces it. That is where most
   wrong claims in the tests came from.
4. **Outline** the chapters, following the shape in `writing.md`.
5. **Write `spec.yaml`** in the folder, following `reference/spec.md` (read
   its YAML tips). A small complete example is `examples/tiny/spec.yaml`.
   Every step that says something about the code cites it, with `code` (shown
   on screen) or `refs` (used only for checking).
6. **Build:** `PY scripts/build.py <folder>/spec.yaml`. It lists the problems it
   finds: first the spec's shape, then the code anchors. Fix them and rebuild
   until it passes. Read its warnings too. The first narrated build records
   every step and takes several minutes; later builds record only new or
   changed steps.
7. **Check the page:** `PY scripts/shoot.py <folder>`. It visits every step at
   laptop and phone size under the publishing site's security rules, once
   more with the web font blocked. Fix every failure. Then look at every image
   in `<folder>/shots/`: one full-size screenshot per chapter and size, full
   screen, and contact sheets that show every step (the sheets are enough for the
   rest).
   Look for:
   - crowded or misleading drawings;
   - arrows whose meaning isn't obvious;
   - text that is hard to read;
   - a highlight on the wrong thing;
   - a marked code line that is not the one the step talks about.

   Fix what you see in the spec, rebuild, and run it again.
8. **Listen** (narrated only): `PY scripts/hear.py <folder>`. It shows in
   full each step where the transcriber heard words differently, except steps
   whose differences are probably the transcriber's own: it only numbers those
   (`--all` shows them too). Add a `lexicon` entry (the spoken form)
   only for a word it shows the voice saying wrong, such as a name, an
   abbreviation or a code identifier. Rebuild, then run `shoot.py` again.
9. **Proofread the claims yourself** before anyone else does. Go through
   `<folder>/claims.md` one item at a time. For each one, find the words in
   the cited lines that make it true. If you can't:
   - reword it to what the lines show;
   - cite the lines that do show it;
   - or cut it.

   Watch for:
   - a part credited with work another part does;
   - counts, limits and defaults that no cited line shows;
   - "always" or "only" where the code has a condition;
   - glossary definitions that say more than the code.

   Rebuild after your fixes, then run `shoot.py` again: the audit starts from
   a page that passed it.
10. **Audit the claims**, at most two rounds. See "Claims audit" below.
11. **Publish.** First run `PY scripts/gate.py ready <folder>`. It refuses
    unless the current claims are the audited ones and the current page passed
    `shoot.py`; do what it says. Then publish the files it lists, and only
    those (`index.html`, and `audio.mp3` when narrated), with the
    claude-artifacts `publish_files` tool.
    - Publish each file under its own name, with the title from the spec and
      the icon `book`.
    - Claude Code refuses files under `~/explanations`. Copy `out/` into your
      session's scratchpad and publish from there.
    - To update a published page, pass its slug and `base_version`.
    - Without that tool (Codex has none), the page cannot be published. Say
      so, and give the path to `out/index.html`.
12. **Reply.** Give:
    - the link;
    - the format and length: narrated as m:ss (`duration` in `build.json`,
      in seconds); steps as the number of steps and `minutes`, the reading
      time;
    - the one operation followed;
    - what you checked, with the results:
      - the claims audit: rounds, claims checked, wrong ones fixed, and any
        replaced with the auditor's wording without a re-check;
      - the render checks;
      - the listening check;
    - anything you could not check, or would improve.

## Claims audit

An independent model checks every claim against the code. Use the
`cross-check` skill if it is available. It sends the work to a model from
another provider and records the call. Use its mechanics: register the call,
dispatch it, record the result.
- Run its `record` script from inside the repository you are explaining.
- Register each round as its own call: `--mode audit --phase review --origin
  gate`. Gate calls do not count against cross-check's one self-started call
  per phase. Use `--reconsider-of` only when you dispute a reply and ask again.
- Use the brief below instead of its own.
- Attach each round's reply with `gate.py result` before you record it. It
  prints the number of "wrong" rows: pass that as `record result --findings`,
  with the same reply file as `--report`. A reply to a `--reconsider-of`
  call is not a round: record it with cross-check only.
- Each row is a finding, and its ID is the claim's ID (`S3.2`). Log a
  disposition for every row with `record dispose`: severity `should` for
  "wrong", `nit` for "unclear"; outcome `fixed` when you reworded, cited
  better or cut the claim, `rebutted` when you kept it with `--rebut` (then
  follow cross-check's rule on disputes).
- Keep the rows in the form `ID | wrong / unclear | evidence | wording`;
  `gate.py` reads them.

Without cross-check, give the brief to a fresh agent that has not seen your
work.

`scripts/gate.py` keeps the books: what was sent, what came back, and whether
every flagged claim was dealt with. `gate.py ready` will not pass without it.

1. **Round 1, all claims.**
   1. Run `PY scripts/gate.py sent <folder>`.
   2. Send the brief, naming the payload file it wrote.
   3. Save the auditor's reply, word for word, to a file. Attach it with
      `PY scripts/gate.py result <folder> <reply file>`. If a call fails,
      resend the same payload; do not run `sent` again.
   4. Fix every row, "unclear" as well as "wrong": reword, cite better, or
      cut. Prefer the auditor's corrected wording. You may drop backticks and
      quotation marks from it, since `gate.py` ignores them. A box's claim
      changes when its label, `sub`, `facts` or `about` changes.
   5. Rebuild, then run `hear.py` (narrated) and `shoot.py` again: new
      wording can bring new words the voice says wrong.
2. **Round 2, only what changed.**
   1. If you used the auditor's wording word for word for every fix, or cut
      the claim, skip round 2.
   2. Otherwise run `gate.py sent` again. It writes only the new and changed
      claims; `gate.py changed` previews them. If you change more claims
      before the reply comes back, `gate.py sent --redo` rewrites the open
      round in a new payload file; send that one instead.
   3. Send the same brief naming the new payload file, then attach the reply
      with `gate.py result`.
3. **After round 2,** there is no third round. For each claim still flagged,
   "unclear" included:
   - replace it with the auditor's corrected wording, word for word;
   - or cut it;
   - or, only if the cited code plainly shows the auditor is wrong, keep it
     with `--rebut <ID>="<file:line and why>"` and give the evidence in your
     reply.

   Then rebuild and run `hear.py` (narrated) and `shoot.py`.
4. **Close it:** `PY scripts/gate.py audited <folder> --by "<auditor model>"`.
   It refuses while any round has no reply, while a flagged claim is still on
   the page unchanged, or while a claim changed after the last round does not
   use the auditor's wording. Do what it says.

If the auditor cannot be reached (after one retry), the page is not checked:
do not publish. Say so at the top of your reply, and give the path to
`out/index.html`.

The brief, filled in:

```text
Review only. Do not edit files, commit, push, comment on PRs, or start
subagents. Use only what this brief gives you, the repository, and the web.
Do not read other T3 threads or anything under ~/.local/state/agent-collab.

Repository: <repo path>
Commit: <sha from build.json>

## Decision at stake
Whether to publish an explanation of this codebase to a newcomer who will
trust it and cannot check it.

## Claims
Read <the payload file gate.py named>: it holds the claims to check.

## Premises
Each numbered item (P = page title or summary, G = glossary definition,
R = shaded area, N = box on a diagram, E = arrow, C = chapter title,
S = step, including any token shown moving) is a premise:
"Is this true of the code at this commit, and would it give a newcomer the
right idea?" Cited excerpts are included; lines marked » are highlighted on
the page and must be the lines the claim is about. Check uncited items by
reading the code.
A claim is wrong if it says something the code does not do, or credits the
wrong part, or states a wrong condition, limit, default or order. A claim
that describes the normal case and leaves out a rare exception is fine: flag
an omission only if it makes the claim false or misleading for the normal
case.

## What to return
Only the claims that are wrong or unclear, one row each:
ID | wrong / unclear | evidence (file:line) | a corrected wording that is
true and no longer than the original, in plain spoken English, with no notes:
it is read aloud, so no backticks, code syntax, file paths or abbreviations,
and no internal terms other than the glossary's. It must fit where it is drawn: an
arrow's label (E) at most 28 characters, a box's subtitle (N) at most 60, a
shaded area's subtitle (R) or a fact at most 40. If no wording that short is true, say "cut" instead
Then one line: "Checked <how many> claims, request <the id on the payload's
first line>". Under 600 words.
```

## Rules

- Do not change the repository you are explaining.
- Do not send its code or text anywhere except to the claims auditor. The
  narration is made on this machine.
- Keep everything you make in the explanation folder.
