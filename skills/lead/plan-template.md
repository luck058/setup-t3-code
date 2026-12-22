# Plan template

Copy this into `plan.md` in the task directory and fill it in. The field
names match agent-harness's plan (`harness/plan/model.py`), so the plan can
later be converted to its TOML. Only `id` and `title` are required on an
item, and `id` and `text` on a requirement; delete what you do not need.

When you send the plan for review, send the reviewer view: delete every
`rationale` and `alternatives` field and any author or model name (see
`cross-check`'s `briefs/falsify.md`).

```markdown
# Plan: <one line>

requests: r-<YYYYMMDD>-<NN>
risk tier: <normal | security-boundary | unconfirmed (strict)>, as `tier` in state.md

## Request r-<YYYYMMDD>-<NN>
<the owner's request, verbatim>

## Requirements
One atomic, testable requirement each, in EARS form:
"WHEN <trigger> THE SYSTEM SHALL <response>".

### requirement R1
- text: WHEN ... THE SYSTEM SHALL ...
- request: r-<YYYYMMDD>-<NN>

### requirement R2
...

## Items

### item <id>
<!-- id: letters, digits, _ . - : it becomes a branch name in the harness -->
- title: <what this item does, one line>
- profile: feature | bugfix | refactor | chore
  <!-- feature: stubs and failing tests first; bugfix: a test that fails on
       the current code; refactor / chore: the existing suite is the contract -->
- satisfies: [R1, R2]
- depends: [<item ids this one builds on>]
- files: [<globs of the files this item may change>]
- lang: python | typescript   <!-- the harness defaults to python -->
- modifies_tests: [<existing test files it may change>]
- size: S | M | L
- description: |
    What an implementer needs beyond the title. Give worked values for
    anything numeric: inputs and the exact expected outputs.
    `f(2, 3) == 5`; `f(-1, 1) == 0`.
- decision: <the choice made>
- rationale: <why>
- alternatives: <what else was considered, including the blind checker's
  approach, and why it lost>

### item <next-id>
...
```

Each `### requirement` and `### item` heading becomes a `[[requirement]]` or
`[[item]]` table with that `id`; each `- key:` line is that TOML key. Leave
a key out rather than writing "none". `risk tier` is lead's own line, with no
harness key: conversion drops it.

## Checks before review

- Every requirement appears in at least one item's `satisfies`.
- Every item satisfies at least one requirement.
- No two items that do not depend on each other (directly or through other
  items) share a file.
