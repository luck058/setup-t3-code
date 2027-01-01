# Falsification review brief

The checker attacks the artifact, not your argument. Give it the
requirements and the artifact. Leave out your reasoning, your own verdict,
who or what wrote it, and earlier reviews. The exception is a later round:
the ledger of earlier findings goes in, as described below.

## The artifact

- **Plan:** send the reviewer view, inline in the brief. Copy the plan and
  delete every `rationale` and `alternatives` field and any author or model
  name. Keep the request, the requirements, and each item's `decision`,
  `satisfies`, `depends`, `files`, `profile` and worked examples. Never point
  the checker at the full plan file.
- **Diff:** give the base commit and the exact diff command, so the checker
  reads the real code with its surroundings. Note untracked files.

## Brief

The Complexity section below is the one definition of a fix that adds
complexity; the lead uses it too (SKILL.md step 7).

```text
Review only. Do not edit files, commit, push, comment on PRs, or start
subagents. Use only what this brief gives you, the repository, and the web.
Do not read other T3 threads or anything under ~/.local/state/agent-collab.

Repository: <absolute path>
Usage context: <usage context>. Risk tier: <normal | security-boundary | unconfirmed (strict)>.
<for a diff>  Base: <sha>. See: <exact diff commands, such as git diff <base> [-- <paths>]>; git status --short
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

Severity is about impact, not likelihood:
- blocker: the intended case is wrong, or the impact is severe (a gate
  going wrongly green, data loss, a security hole, a failed plan premise).
- should: a wrong result within the requirements.
- nit: no wrong result within the requirements (small cost, extra
  compatibility, code or tests the requirements do not need).

Likelihood, judged against the owner's real workflow as the usage context
describes it; name the workflow you assume:
- routine: most runs of that workflow hit it.
- occasional: some runs hit it.
- rare: needs an unusual but real situation.
- contrived: needs a setup the owner would not create.

## Complexity
Compare the code for the behaviour being fixed before and after the fix.
What the fix removes from that same behaviour counts against what it adds;
deletions elsewhere don't count.
A fix adds complexity if, on balance, it adds any of:
1. A new case: a branch, retry, fallback or early return, however encoded
   (a regex alternative, a lookup-table entry and an `elif` count the same).
2. New state or side effects: a flag, config key, env var, CLI option,
   record field, temporary file, or anything persisted.
3. A new unit: a function, module, class, abstraction or dependency, unless
   it replaces duplicates (merging two copies into one helper is a net
   removal).
4. A new rule the reader must keep in mind: an ordering constraint, an
   invariant spanning two places, a coupling between modules.
5. In skills and docs: a new obligation, exception or change of precedence.
   Spelling out a rule that already applies doesn't count.
A fix adds none if it only:
1. Corrects an existing case (condition, value, order, pattern) without
   adding one.
2. Swaps a call for a safer one of the same shape that brings no new files,
   ordering or side effects (write-to-temp-then-rename does not qualify).
3. Deletes code or merges paths.
4. Corrects or clarifies wording without changing what the reader must do.
Prefer fixes that correct or remove code over fixes that add guards.

## Return
VERDICT: APPROVE or CHANGES
F1 [blocker|should|nit] <requirement violated> | <failure scenario> |
   trigger: <what has to happen> | likelihood: <level>, assuming <workflow> |
   impact: <impact; "severe: <kind>" if severe> |
   smallest fix: <fix>; adds complexity: yes|no |
   <evidence: file:line, command output, or reasoning marked inference>
<if premises were given: one row per premise, ID | supported / refuted /
unknown | evidence | what it changes if false; then the premises the artifact
depends on that are missing from the list, in the same format>
Label each finding demonstrated or hypothesis. Keep finding IDs stable.
Under 700 words.
```

## Later rounds

Send the same brief with two additions: the change since the last round, and
the ledger of every earlier finding, each marked `fixed`, `accepted`,
`open`, `rebutted: <evidence>`, `rebutted (settled)`, `declined: <reason>`
or `declined-unlikely: <reason>`. Ask the checker to:

1. mark each `fixed`, `open` or `rebutted` ID `resolved` or
   `still open: <reason>`, and leave settled, accepted and declined IDs
   closed;
2. review the change since the last round, and any regression an earlier
   fix caused anywhere, counting complexity an earlier fix added as a
   regression;
3. report new findings elsewhere only if they are routine, occasional or
   severe.
