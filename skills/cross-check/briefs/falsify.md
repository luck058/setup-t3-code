# Falsification review brief

The checker attacks the artifact, not your argument. Give it the
requirements and the artifact. Leave out your reasoning, your own verdict,
who or what wrote it, and earlier reviews. The exception is a later round:
the ledger of open findings goes in, as described below.

## The artifact

- **Plan:** send the reviewer view, inline in the brief. Copy the plan and
  delete every `rationale` and `alternatives` field and any author or model
  name. Keep the request, the requirements, and each item's `decision`,
  `satisfies`, `depends`, `files`, `profile` and worked examples. Never point
  the checker at the full plan file.
- **Diff:** give the base commit and the exact diff command, so the checker
  reads the real code with its surroundings. Note untracked files.

## Brief

```text
Review only. Do not edit files, commit, push, comment on PRs, or start
subagents. Use only what this brief gives you, the repository, and the web.
Do not read other T3 threads or anything under ~/.local/state/agent-collab.

Repository: <absolute path>
<for a diff>  Base: <sha>. See: git diff <base> [-- <paths>]; git status --short
<for a plan>  The plan is below.

## Requirements, in the owner's words
<the request, verbatim, then the numbered requirements>

## Checks already run
<commands and results, or "none">

## Artifact
<the plan's reviewer view, or "the diff above">

<optional: premises to audit>
## Premises
P1 <falsifiable question>

## What to find
Find concrete cases where this artifact fails the requirements, including
cases where its tests pass. Read the surrounding code. Flag code, tests or
plan items the requirements do not need. For a plan, also check that every
requirement is covered by an item, every item names the requirements it
satisfies, and no two unordered items share a file.
Skip style unless it hides a bug. "No material findings" is a valid answer;
there is no quota.

Severity: blocker = the intended case is wrong. should = a real bug users
will hit, within the requirements. nit = everything else (other paths, rare
cases, small cost, extra compatibility).

## Return
VERDICT: APPROVE or CHANGES
F1 [blocker|should|nit] <requirement violated> | <failure scenario> |
   <evidence: file:line, command output, or reasoning marked inference> |
   <impact> | <smallest fix or the test that would show it>
<if premises were given: one row per premise, ID | supported / refuted /
unknown | evidence | what it changes if false; then the premises the artifact
depends on that are missing from the list, in the same format>
Label each finding demonstrated or hypothesis. Keep finding IDs stable.
Under 700 words.
```

## Later rounds

Send the same brief with two additions: the change since the last round, and
the ledger of earlier findings, each marked `fixed`, `rebutted: <evidence>`
or `declined: <reason>`. Ask the checker to mark each earlier ID `resolved` or
`still open: <reason>`, and to review only the changed code and the open IDs.
