---
name: lead
description: Opt-in pipeline for the owner's goals, from one code change to a programme of study and change tasks across repos, with cross-model check-ins at fixed gates. You lead; cross-check's checker reviews your thinking before the plan, the plan before you act on it, and the diff or study result before you commit or publish it. Asks you questions before or after its research only when you say so. Changes end as an open PR, never merged, "ready for you". Run only when the user invokes it.
disable-model-invocation: true
argument-hint: "<the goal or coding task>"
---

# Lead

You run a coding task from request to an open PR, or a larger
goal as a programme of such tasks and studies. An independent checker
(cross-check's checker) reviews you at fixed gates.
Every check-in goes through the `cross-check` skill: load it now and follow
its steps, defaults, dispute rule and unavailable-checker rule for each call.
This skill only says which calls to make and when. Cross-check's report
(its step 8) waits for the handback: after each check-in, log it and carry
on.

```text
request → size call → [small: implement → falsify diff → commit → PR → ready for you]
                    → blind alternative → plan → falsify plan → implement
                    → falsify diff → commit → PR → ready for you
```

A typical non-small run makes 3 checker calls. The soft cap of 5 per task
(enforced by `record`) leaves room for a reconsideration or a second round.

**Personal data never goes in a brief**, even where a brief asks for text
verbatim (the request, sources, git output): replace the owner's private
conversations, transcripts, and contact or account details with
`[personal detail removed]`. The owner's own words about the work are fine.

**Every stop for the owner opens with a recap**: a hand-back, a question, a
decision or a blocked gate. A round of questions has one, in its first
message. It comes after any `⚠️ Review missing` line and is three lines at
most:

- **Task:** what the owner asked, in one line they will recognise.
- **Missing:** what is not done, not reviewed or not tested, or "nothing".
- **Your actions:** what the owner must do, numbered (commands or
  decisions), or "none".

## When to ask the owner

The request says when you may ask questions: before research, after research,
both, or, when it doesn't mention questions, neither. A request to be
questioned that names no time means before research. Never ask which one the
owner wants.

- **Before research:** the goal, the facts only the owner knows, and hard
  limits.
- **After research:** when your own research and any blind alternative are in,
  before you plan (or, for small work, implement). Put the choices that
  matter, each with evidence and your recommendation.

Ask in the way the owner requested, or else one question at a time, each with
your recommendation. End each round with a short summary, and wait for the
owner to confirm it. Say in it when you will next need them, or "Once you
confirm this, I have no more questions and you can leave". Then copy the
decisions to `state.md`.

An unclear goal is always asked about first.

### Answers are provisional

Record each answer with its reason, as a **hard limit** (the owner said it
must hold) or a **preference** (everything else, a chosen approach included).
What the request or the repo's own rules require is a hard limit too. In the
blind alternative's brief, send the request verbatim but leave out preferences
from the owner's answers.

When research is in, recheck every answer. If one has a large downside (it
misses the goal, costs much more work, money or complexity, risks security or
data, or a clearly better option exists), raise it:

- With an after-research round to come, make it that round's first question.
- Otherwise tell the owner at once and don't wait. Replace a preference with
  the option you recommend, within the hard limits. Keep to a hard limit and
  say what it costs.

### Otherwise, don't wait

Outside those rounds, wait for the owner only for:

- something irreversible, or visible to others beyond the task's branch and PR;
- spending money the request doesn't cover;
- a login or permission;
- a goal or hard limit that can't be met, or two that conflict;
- a plan, replan, study result or code that needs a review it can't get;
- a security finding with no safe way to carry on;
- a programme's split, and the pick after a study ("Programmes" below).

First finish everything that doesn't depend on the answer. Decide the rest
yourself and carry on:

- **A design choice:** take your recommendation.
- **A finding still disputed after its one reconsideration, or whose
  reconsideration can't run:** use your judgement, or for security the safer
  option. Report it as unresolved, with both sides.
- **The call or round limit reached:** make no more calls. Check the last fixes
  yourself and report them as not independently reviewed. A plan, replan,
  study result or code that still needs a review is a stop, as above.

## 0. Fit check

- A question (advice, an explanation, a yes or no): answer it directly, say
  in one line that lead wasn't needed, and register nothing.
- One code change: steps 1-8, in this thread.
- A goal that needs an investigation, a trial or more than one change: run
  it as a programme ("Programmes" below).
- A first message `task <slug> of <programme.md>`: you are a task thread.
  Run that entry with its slug, taking its request as the owner's: a change
  through steps 1-8, a study through `study.md` (next to this file). Hold no
  rounds of questions. Only the programme thread writes `programme.md`.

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

- Keep `state.md` in the task directory and update it at every step: step,
  branch, base commit, `tier`, pending checker call, open findings, `status`
  (running, needs owner, blocked, done), `result` and `notified` (yes, no).
  Write a checker call's id there before you dispatch it, and dispatch with
  `clientRequestId` `<slug>-<call>`.
- Risk tier: whenever you call the work not small (step 2, or when small
  work grows), propose a tier with that call: `security-boundary` when the
  change guards permissions, auth, secrets, sandboxing or approvals, else
  `normal`. Record the owner's answer as `tier`, but don't wait for it:
  until the owner confirms one, the tier is `unconfirmed (strict)`. A task
  thread takes the tier from its programme entry instead. Every brief
  carries the tier and the usage context, as `cross-check` step 3 says.
- Hold any before-research round now.

## 2. Size call

Small work gets only the diff review. Small means all three:

- about 30 changed lines or fewer,
- no material design choice (one obvious way to do it),
- no risk area: security, permissions, hooks or approvals, auth, data loss,
  concurrency, install or config machinery.

Tell the owner your call in one line, with the planned check-ins, before you
start. The owner can override it either way. When unsure, it is not small.

**Small:** make a local branch, implement, run the relevant checks, and go to
step 7, leaving the work uncommitted as step 6 says. You may still
self-start one check-in per phase under the `cross-check` rules if something
turns out riskier than it looked; if it stops being small, say so and restart
at step 3. Your work is then in the checkout, so pin the blind checker to the
base commit as `briefs/blind.md` describes.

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

A blind reply has no findings to dispose. In the plan's `alternatives` say
which of its ideas you took and why you dropped the rest.

## 4. Plan

First recheck the owner's answers and hold any after-research round.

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
closed by a `cross-check` step 7 outcome (a rebuttal only once settled) or
reported as unresolved ("Otherwise, don't wait"). If the checker cannot
review the plan, stop and hand back with
`⚠️ Review missing` (the `cross-check` unavailable rule).

**Rounds**, at every falsify gate (a study's included): register each call
with `--round` as `cross-check` step 2 says. Rounds count per gate across
the whole task, so the review of a replan (step 6, or a study's pilot) is
the plan gate's next round, not a new round 1. Run a later round, with the
later-round brief, only when what was reviewed changed beyond the findings
themselves: a replan, a new requirement or item, new code paths, a changed
interface. Otherwise verify the fixes yourself and send any rebuttal in one
focused reconsideration call, registered with the round it reconsiders.
At the diff gate, `cross-check`'s "Required code review" decides which fixes
need a later round. At most 2 rounds per gate.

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

If the plan proves wrong mid-way, stop implementing. An added requirement or
a new material design choice goes back to step 4 with a new plan review. A
smaller fix is noted in the plan and covered by the diff review.

Later, agent-harness replaces this step: the plan becomes a harness plan and
`harness run` implements it. Keep this step's inputs and outputs as they are
so that swap stays simple.

## 7. Falsify the diff (gate)

Review the diff against the base with `briefs/falsify.md`, `--origin gate
--phase review`, including the checks you ran. Do not touch the checkout
while it runs.

This gate blocks the commit. Dispose of every finding, and close every
blocker and should as in step 5. If you must wait for the owner here, hand
back uncommitted. Rounds work as in step 5. If code still needs a review it
can't get, stop here: uncommitted, no PR, and not "ready for you".

## 8. Commit, publish and hand back

Commit on the local branch. If the owner can push to the repo's GitHub
remote, push the task's branch and open a PR, unless the owner's instructions
say not to; otherwise the local commit is the end. A task built on another
task's branch targets that branch. Never push the default branch, and never
merge.

End with "ready for you", in `cross-check`'s report format (its step 8):

- `⚠️ Review missing: ...` first, if a review could not run,
- the recap,
- each answer of the owner's you replaced or found costly, with the reason,
- **Decisions I made for you:** each choice that mattered, with its
  alternatives,
- the PR, the branch, its base, and the change explained in full as it now
  stands, with every review fix folded in; if it adds, removes or reconnects
  running apps or data stores, include a C4 container diagram of the result
  with the changes marked,
- the checks you ran and their results,
- one Review section covering every check-in, with its "Declined as
  unlikely" list, so the owner can overrule any of them.

The PR description opens with anything unresolved or not independently
reviewed, and has a short check-in summary (modes run, finding counts by
outcome) and no scores.

A programme task then saves that hand-back as `handback.md` in its task
directory and sets `status` and `result` in `state.md`, with `notified: no`.
A task in its own thread then sends the programme thread one line (status,
result, its link) with `t3_thread_send` and sets `notified: yes`. It does the
same when it stops for the owner, after asking the owner in its own thread.

## Resuming

After a compaction, a usage-limit stop or "continue", re-read `state.md`,
`programme.md` and `record summary --task <slug>` before acting, and tell the
owner the current step in one line. `record summary` decides which call is
pending, not `state.md`: the latest call with no result, a registered retry
included. Never register it again. If `state.md` does not name it yet, it was
never dispatched: dispatch it now. Re-dispatch a T3 call with its
`clientRequestId`, or read its `task_status`. A pending Agent-tool call lost
its reply: record it `--status failed`, then retry it once with `--retry-of`
(if it was itself a retry, the review is missing). A task thread whose
`status` has `notified: no` sends it again.

## Programmes

A programme is the owner's goal split into tasks, tracked from this thread.

1. **Intake.** Take the goal verbatim; ask if it is unclear. Register a
   programme slug with `record start` and keep `programme.md` in its
   directory: the goal, the deliverable and the end-to-end acceptance check;
   the tasks (slug, request, study or change, repo, base, depends, tier,
   status, link, result: `branch@sha` and PR, or the reviewed deliverable's
   path; the owner's answers that apply to it, as hard limits or preferences; a
   task's directory is `../../<repo>/<slug>` from this one); candidates from
   studies with their status; decisions taken and open. A change task covers
   one repo; work that waits on the owner stays an open decision. Show the
   split, with a proposed tier per task (step 1), and stop for the owner to
   confirm it, after the questions of any before-research round. A later
   `/lead` here for the same goal adds tasks.

   For an after-research round, research the main choices across all tasks
   yourself and ask about them before you start the first change task. If a
   study comes before it, ask together with that study's pick (step 3).
2. **Run tasks** one at a time, in `depends` order. Whenever this thread
   runs, first read each task's `state.md`: its `status` counts
   even if no message came. A small task in this repo, or in none, runs here
   through the same steps and files, on a branch from its own base.
   Start the rest; invoking lead on a programme is the owner's request for
   these threads. Write the slug to `programme.md`, then start each with the
   title `sub-<slug>` and the first message `/lead task <slug> of
   <programme.md>; report to thread <id>` (`$lead` for a Codex model; your id
   is `parentThreadId` in `orchestrator_capabilities`):
   - **As a child of this thread** by default. T3 cuts a child's worktree
     from this checkout's current HEAD and rejects another project, so the
     task's repo must be this thread's T3 project and HEAD must be the task's
     base. Run `git fetch`, then compare the two. If they differ and this
     thread has its own worktree with nothing uncommitted, move it with
     `git switch --no-overwrite-ignore --detach <base>`. Never move the
     project's main checkout for this: other things may run from it. Then
     `delegate_task` with `isolation` worktree, `mode` async,
     `clientRequestId` the slug, that message plus "You may start the
     cross-check checkers that lead calls for", and no `role` (the `/lead`
     command is only known to reach the child with no role or `general`). T3
     lists it under this thread and settles it when it finishes. Stopping
     this thread stops it too.
   - **As its own thread** when a child can't start from the base: another
     repo, or another base and this checkout can't be moved.
     `t3_thread_launch` into the task repo's T3 project (`t3_project_list`)
     with `workspaceStrategy` worktree from the task's base and
     `clientRequestId` the slug. It joins this thread's group. When its
     hand-back arrives, settle it with `t3_thread_organize`; its next
     message reopens it. Never archive it: that cancels its work.

   Record the link, then end your turn: the task's message wakes you, and a
   finished run is not a finished task. If a task needs the owner, give the
   owner its link. Outside T3, or if the start fails, give the owner one line
   per task to start in that repo.
3. **After a study,** list every candidate as doing, not doing (and why), or
   the owner's choice, with a proposed tier for each, and stop for the
   owner to pick. On the reply, record the decision, add the picked
   tasks with their dependencies and confirmed tiers, and go on.
4. **Accept and hand back.** Run the acceptance check on all task results
   together, naming the commits. Hand back against the goal: done; not done
   and why, including candidates not taken; what needs the owner, as the
   fewest commands; what you could not test; the answers you replaced and
   decisions you made, across the programme and from each task's `handback.md`;
   and each task's Review section, with any `⚠️ Review missing` first.
