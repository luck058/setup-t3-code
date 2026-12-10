---
name: lead
description: Opt-in pipeline for coding work with cross-model check-ins at fixed gates. You lead; cross-check's checker reviews your thinking before the plan, the plan before you implement it, and the diff before you commit. Ends at a committed local branch, "ready for you". Run only when the user invokes it.
disable-model-invocation: true
argument-hint: "<the coding task>"
---

# Lead

You run a coding task from request to a committed local branch. An
independent checker (cross-check's checker) reviews you at fixed gates.
Every check-in goes through the `cross-check` skill: load it now and follow
its steps, defaults, dispute rule and unavailable-checker rule for each call.
This skill only says which calls to make and when. Cross-check's report
(its step 8) waits for the handback: after each check-in, log it and carry
on.

```text
request → size call → [small: implement → commit → ready for you]
                    → blind alternative → plan → falsify plan → implement
                    → falsify diff → commit → ready for you
```

A typical non-small run makes 3 checker calls. The soft cap of 5 per task
(enforced by `record`) leaves room for a reconsideration or a second round.

## 1. Intake

- Take the request verbatim from the owner's message. If its goal is
  unclear, ask before anything else.
- Pick a new task slug: lowercase, hyphens, ending in today's date
  (`fix-login-20261119`). `record` is `cross-check`'s script, at the path
  its step 2 gives. A slug that `record summary --task <slug>` already knows
  belongs to another task: pick another, or its calls count toward your cap.
- Register the task. `record start` prints the task directory, outside every
  repo. Keep the plan and your notes there, never in the repo: a blind
  checker can read the repo.

  ```bash
  record start --task <slug> --title "<one line>"
  ```

## 2. Size call

Small work gets no check-ins. Small means all three:

- about 30 changed lines or fewer,
- no material design choice (one obvious way to do it),
- no risk area: security, permissions, hooks or approvals, auth, data loss,
  concurrency, install or config machinery.

Tell the owner your call in one line, with the planned check-ins, before you
start. The owner can override it either way. When unsure, it is not small.

**Small:** make a local branch, implement, run the relevant checks, commit,
and go to step 8. You may still self-start one check-in per phase under the
`cross-check` rules if something turns out riskier than it looked; if it
stops being small, say so and restart at step 3. Your work is then in the
checkout, so pin the blind checker to the base commit as `briefs/blind.md`
describes.

## 3. Blind alternative (gate)

Before you write a plan, get the checker's own approach with
`cross-check`'s `briefs/blind.md`, `--origin gate --phase design`. You may read the code and
research while it runs, but do not finalize the plan until it is in and you
have weighed it. If the checker cannot answer after one retry, write the
plan anyway and carry `⚠️ Review missing: blind alternative` to the
handback; the plan review still runs.

Skip it only when there is no material choice to make. Write the reason in
one line, show it to the owner, and log it in your reply. "I already know
the answer" is not a reason.

A blind reply has no findings to dispose. Record it with `--findings 0`, and
in the plan's `alternatives` say which of its ideas you took and why you
dropped the rest.

## 4. Plan

Write `plan.md` in the task directory from `plan-template.md` (next to this
file). It uses agent-harness's plan field names so it can later be
converted to the harness's TOML: the request verbatim with an id,
requirements `R1..` in EARS form, and items with `satisfies`, `depends`,
`files`, `profile`, worked examples, and `decision` / `rationale` /
`alternatives`.

Check it yourself before review: every requirement is satisfied by an item,
every item satisfies a requirement, and no two items that do not depend on
each other share a file.

## 5. Falsify the plan (gate)

Send the plan's reviewer view with `cross-check`'s `briefs/falsify.md`, `--origin gate
--phase plan`. Bundle the premises the plan rests on as an evidence audit in
the same call. A premise the plan depends on that comes back refuted or
unknown is a finding: `blocker` if the plan fails without it, else `should`.
Dispose of it like any other.

Skip this gate only for a mechanical change whose result a deterministic
tool proves (a codemod, a generated file, a rename checked by the compiler).
Say so to the owner. The diff review still runs.

This gate blocks: do not implement until every blocker and should finding is
fixed, accepted by the owner, or settled under the dispute rule. If the
checker cannot review the plan, stop and hand back with
`⚠️ Review missing` (the `cross-check` unavailable rule).

## 6. Implement

The implement step takes the request and the reviewed plan, and produces a
diff on a local branch plus evidence (tests and checks run, with results).

- Make a local branch from the current base: `<type>/<slug>`, with type
  `feat`, `fix`, `refactor` or `chore`. Note the base commit.
- Work through the items in `depends` order. Stay inside each item's
  `files`; if you must go outside them, update the plan and say why.
- You implement it yourself. One writer per task: no subagents or
  delegated tasks writing code, in this checkout or another worktree.
- Run the checks each item's `profile` calls for, then the full suite.
- Leave the work uncommitted for the diff review. Track new files with
  `git add -N` so they show in the diff.

If the plan proves wrong mid-way, stop. A change to requirements or a new
material design choice goes back to the owner, or to step 4 with a new plan
review. A smaller fix is noted in the plan and covered by the diff review.

Later, agent-harness replaces this step: the plan becomes a harness plan and
`harness run` implements it. Keep this step's inputs and outputs as they are
so that swap stays simple.

## 7. Falsify the diff (gate)

Review the diff against the base with `briefs/falsify.md`, `--origin gate
--phase review`, including the checks you ran. Do not touch the checkout
while it runs.

This gate blocks the commit. Dispose of every finding, and close every
blocker and should: fixed, accepted by the owner, or a rebuttal settled under
the `cross-check` dispute rule (a rebuttal alone does not close it). If the
owner must decide, hand back uncommitted.

Run a second round only if a fix changed behaviour beyond the finding itself
(new code paths, a changed interface), using the later-round brief, which
also carries open rebuttals. Otherwise verify the fixes yourself and send
any rebuttal in one focused reconsideration call.

## 8. Commit and hand back

Commit on the local branch. Do not push or open a PR unless the owner asks.

End with "ready for you", in `cross-check`'s report format (its step 8):

- `⚠️ Review missing: ...` first, if a review could not run,
- the branch, its base, and the change explained in full as it now stands,
  with every review fix folded in,
- the checks you ran and their results,
- one Review section covering every check-in.

If the owner asks for a PR, its description gets a short check-in summary
(modes run, finding counts by outcome, anything unresolved or missing) and
no scores.
