# spec.yaml

The page is built from this one file. `scripts/build.py` rejects anything not
listed here. `examples/tiny/spec.yaml` is a complete example.

```yaml
title: How wf turns a Brief into pull requests  # the page title: what the reader will understand
summary: One run, followed from wf start to a merged PR.   # one line on the cover
repo: /home/me/project      # the repository; relative paths are from this file
format: narrated            # narrated | steps (build --format overrides)
size: codebase              # required: codebase | feature | function (sets the length and step limits)
map: overview               # the diagram the map view shows
lexicon:                    # spoken forms, used only for the voice
  wf: W F
  TOML: tom-el
glossary:                   # each internal term the page uses, in plain words
  Brief: A short written spec of what to build, which you approve before anything runs.
diagrams:
  overview:
    title: The parts of wf
    groups:                 # optional shaded areas
      - {id: core, label: The driver}
    nodes:
      - id: driver          # letters, digits, - and _
        label: Driver       # a name the reader can say
        sub: decides what happens next   # optional, a few words (60 characters at most)
        kind: code          # code (default) | external (outside this codebase) | person
        group: core         # optional
        about: Plain Python that moves a run from step to step and calls each stage.  # required on the map's diagram
        ref: {file: src/wf/driver.py, find: "class Driver"}    # optional evidence
    edges:
      - id: plan-call
        from: driver
        to: planning
        kind: calls         # see the table below
        label: asks for a plan   # a short verb phrase (28 characters at most)
        ref: {file: src/wf/driver.py, find: 'self._call("planning", "plan"'}
chapters:
  - title: Starting a run
    diagram: overview       # one diagram per chapter
    steps:
      - say: You start a run by typing wf start with your Brief.  # spoken and shown
        framing: false      # true only for steps that say nothing about the code
        show: [you, cli]    # optional: boxes and arrows revealed from this step on
        focus: [cli]        # boxes and arrows highlighted while this step plays
        move: {edge: start, token: Brief}   # optional: ONE token travels along ONE arrow
        code:               # optional: an excerpt shown beside the step
          file: src/wf/cli.py
          find: "def cmd_start"   # text that occurs exactly once in the file
          lines: 12         # how many lines from the anchor (1-30, default 10)
          mark: ["Brief.load("]   # required: highlight the lines containing these texts
        refs:               # optional: evidence for the claim, not shown
          - {file: src/wf/driver.py, find: "def create(", lines: 20}
```

## Arrow kinds

Every arrow reads as a sentence, from `from` to `to`: "Driver asks for a plan
from Planning". Pick the kind for what happens. The legend explains each kind
that a diagram uses.

| kind | drawn as | use for |
|---|---|---|
| `calls` | solid line, filled head | A starts B or calls its code |
| `hands` | dashed line, open head | A passes a document or data to B |
| `reads` | dotted line, open head | A reads from B (a file, store or setting) |
| `writes` | dash-dot line, filled head | A writes or saves to B |
| `alerts` | long orange dashes, filled head | A notifies B (a message, alert or comment) |

## What the build checks

- Keys, types and ids; every `show`, `focus` and `move` id exists in the
  chapter's diagram. `move` is one mapping, not a list.
- Each diagram has at most 12 boxes. Every box on the `map` diagram has
  `about`.
- The step count and the length are within the limits for `size` (SKILL.md
  step 1).
- Every step that is not `framing` has `code` or `refs`.
- Every `find` text occurs exactly once in its file at the commit. Every
  `code` has at least one `mark`, and each one is on a line shown.
- Each glossary term appears in the narration (a warning).

## How a step is shown

- **`show`** reveals boxes and arrows cumulatively within a chapter. If no
  step in a chapter uses `show`, the whole diagram shows from the start. An
  arrow appears once both its ends are shown and the arrow itself is listed.
- **`focus`** turns boxes and arrows yellow and dims the rest. The arrow named
  in `move` is focused automatically.
- **Glossary terms** in a step's text are underlined, and tapping one shows
  its definition.
- **Code** is cut from the file at the commit, so its line numbers are real.
  On a phone it sits behind a "Show the code" button.

## YAML tips

- **Write steps in block style,** one key per line as in the example above.
  Use `{...}` only for short ids and anchors. Inside `{...}` a comma ends the
  value, so `label: review and merge, then` breaks.
- **Quote text with a colon or a `#` in it:** `say: "Two parts: the driver and
  the stages."`
- **An anchor spanning lines** needs double quotes with `\n`, for example
  `find: "def step(self):\n        handler"`. In single quotes `\n` is
  literal, and the anchor is not found.
- **The example** (`examples/tiny/spec.yaml`) builds with `--working-tree`,
  from the skill's folder or from a copy (pass the copy's `spec.yaml`).
- **File paths** are relative to `repo:`, which may be a folder inside a
  repository.
