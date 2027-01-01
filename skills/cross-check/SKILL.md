---
name: cross-check
description: Consult an independent model, by default from another provider (for an Opus lead, GPT Astra), as a read-only checker. Use when the user asks to cross-check, fact-check, get the other model's blind take, or have it challenge or review a plan or diff; when the `lead` pipeline reaches a gate; when the global instructions require a review of code before a PR or a finished hand-back; or, on your own judgment at most once per phase, before committing to a decision that is costly to reverse or rests on a premise you have not verified. Don't start one yourself for a small, low-risk change unless that review is required.
---

# Cross-check

Get an independent model to check your work. The checker runs as a fresh,
read-only, stateless task, and it gets only the brief you write. Three modes,
each with its own template in `briefs/`:

| Mode | Use it for | The checker sees | Withheld |
|---|---|---|---|
| Blind alternative (`briefs/blind.md`) | Its own ideas, before it sees yours | Problem, requirements, constraints, sources | Your solution, options, reasoning, confidence, plan |
| Evidence audit (`briefs/audit.md`) | Facts and assumptions | The decision, the premises as falsifiable questions, source pointers | Expected answers, confidence, narrative |
| Falsification review (`briefs/falsify.md`) | A direct challenge to a plan or diff | The artifact (a plan's reviewer view, or a diff) + requirements | Your reasoning, verdict, authorship, earlier reviews |

The modes are independent, not a sequence. A blind alternative must run before
the checker ever sees your plan, or not at all. An evidence audit about the
same artifact rides inside a falsification review instead of a separate call.

## Defaults

The owner's instructions in the conversation or their global CLAUDE.md /
AGENTS.md override these.

- **Checker:** a model from the other provider. A Claude lead uses Astra
  (Codex provider). A Codex lead uses Sonnet (Claude provider). Take the
  highest version that `orchestrator_capabilities` lists. If the family is
  not listed, the checker is unavailable. Do not substitute another model.
- **Same-provider checker:** only when the owner's global instructions name
  one (a machine with a single provider). Its model and effort are whatever
  that checker defines. Call it "same-provider" next to its model in every
  report.
- **Effort, per model in any role:** Astra `reasoningEffort: "xhigh"`, Sonnet
  `effort: "high"`. Each provider names the option differently; use the
  name from the capabilities output.
- **Caps:** at most 1 self-started call per phase (research, implementation,
  debugging, redesign...), about that phase. Soft cap of 5 calls per task;
  past that, ask the owner. Each new owner request is a new task. A retry is
  free; a reconsideration counts.

## Required code review

The owner's global instructions require a review of finished code, and `lead`
runs it as its diff gate. It is a falsification review of the diff,
registered with `--origin gate --phase review`.

- **What to send:** the exact diff the PR or commit will contain
  (`git diff <base>...HEAD` for what is already committed), and separately any
  staged, unstaged and untracked changes, except parts already reviewed.
- **Risk tier,** outside `lead` and for its small work: `security-boundary`
  when the change guards permissions, auth, secrets, sandboxing or approvals,
  else `normal`. The owner has approved this, so don't ask.
- **Changes after the review:** verify a fix yourself if it does only what
  the finding's smallest fix says. Any other code change since the review
  needs another round.
- **No review, no finish:** if the checker is unavailable, or a cap leaves
  code that still needs review, don't commit, open a PR or call the work
  finished. Hand back as Unavailable checker says for a blocked gate.

## Steps

1. **Justify the call.** Unless the owner asked for it, or a `lead` gate or
   the owner's global instructions require it, write one line first: what
   result would change your next action. If nothing would, do not call.
2. **Register the call.** The script enforces the caps and logs everything
   outside every repo. Its path is `${CLAUDE_SKILL_DIR}/scripts/record` in
   Claude Code, or `scripts/record` next to this SKILL.md in Codex.

   ```bash
   record start --task <slug> --title "<one line>"          # once per task
   record call --task <slug> --mode blind|audit|falsify \
     --phase <phase> --origin owner|gate|self --why "<step 1 line>" \
     [--round <n>] [--retry-of <call>] [--reconsider-of <call>] [--owner-approved]
   ```

   `--round` is the review round of this plan or diff: 1 for its first
   falsify call, one more for each later round. Pass it on every falsify
   call.

   `call` prints a call id. If exit code 3 reports the task or phase cap, ask
   the owner for more calls (or see Carrying on under Disputes). Pass
   `--owner-approved` on each call covered by that approval. The flag applies
   to one registration at a time.

   If Claude Code auto mode denies an approved registration, show the owner
   the denied command and reason. The owner can switch to manual permissions
   and approve that Bash call once, or use an `ask` rule scoped to the exact
   command in auto mode. Dispatch only after `record` returns a call id. If
   registration remains blocked, report the blocked check and leave any gate
   that requires it pending.
3. **Write the brief** from the mode's template. Fill every placeholder. Keep
   your opinions, preferences and confidence out of it, and avoid words like
   "confirm", "obviously" or "we already established". The usage context is
   `personal machine, single owner`, or `work machine, single owner` when
   your instructions name `cross-check-reviewer` as the checker (the work
   profile). The risk tier is the one the owner confirmed for the task,
   `normal` or `security-boundary`, or the one Required code review sets;
   otherwise `unconfirmed (strict)`. Save
   the brief in the task directory that `record start` printed, never in
   the checkout: the script flags new files there as checker edits, and a
   blind checker can read them. If you already have an answer or plan, save
   it there too, as it stands, as the draft.
4. **Dispatch.** In T3 Code, call `orchestrator_capabilities`, then
   `delegate_task` with an explicit `target` (`providerInstanceId`, `model`
   and the effort option). Never send a provider-only target, because T3 then
   picks the first listed model. Use `role: "review"`, `mode: "async"`, and a
   new `clientRequestId` per call. Outside T3 the other provider can't be
   reached: use a same-provider subagent if your instructions name one
   (below), otherwise treat the checker as unavailable.

   A same-provider checker named as a subagent (such as `cross-check-reviewer`)
   goes through the Agent tool with that `subagent_type`, in T3 Code and plain
   Claude Code alike, with `run_in_background: false` where the tool offers
   it. If the subagent type is not listed, the checker is unavailable. Such a
   reviewer cannot run commands, so put the git output it needs in the brief:
   the `git diff` and `git status --short` output for a diff review, and the
   files at the pinned commit for a pinned blind brief.
5. **Wait at a gate.** Do nothing that depends on the result until it arrives
   and every blocker and should finding is closed by a step 7 outcome (a
   rebuttal only once settled under Disputes below). That covers
   implementing a reviewed plan and committing a reviewed diff. Do not edit
   the checkout while a review runs. An Agent call that returns the reply
   has arrived; otherwise end your turn and completion wakes you. Do not
   poll.
   Before ending your turn, tell the owner in one line what is being
   checked. Do not give your answer, plan or reasoning yet: the owner reads
   one answer, after the review.
   If the checker cannot answer, follow Unavailable checker: a plan review
   and a required code review still block; other gates open with a flag.
6. **Take the result.** Save the reply and check the checkout:

   ```bash
   record result --task <slug> --call <id> --status ok --report <file> \
     --findings <number of blocker and should findings> \
     --brief <file> [--draft <file>]
   record result --task <slug> --call <id> --status failed
   ```

   A blind reply has no findings: log it with `--findings 0`.

   `result` stores the reply, brief and draft under the task's `reports/`,
   so the pre-review version stays viewable. The script compares HEAD, the
   working-tree diff and untracked files with their state at dispatch. On a
   change (exit 4), find out who made it, since you or the owner may have,
   revert anything the checker wrote, and tell the owner. That review does
   not count for a gate: rerun it with `--retry-of <call>`.
   An ok result with an unchanged checkout also keeps a snapshot commit of
   the reviewed tree. After you have dealt with a diff review's findings,
   before the next round or the commit, run
   `record complexity --task <slug> --call <id>` for that review. It
   compares each changed file's summed cyclomatic complexity (lizard) in
   the snapshot with the current tree. For each file whose count rose
   (the `NEW CASE` line counts them), say in the report which fix added
   the case and why it was worth having. The count flags the round; step 7
   still decides each finding. Report `unmeasured` files and a missing
   lizard as such, not as no change.
7. **Disposition every finding** with evidence, then log it:

   ```bash
   record dispose --task <slug> --call <id> --finding <F1>[,<F2>...] \
     --severity blocker|should|nit \
     --outcome fixed|rebutted|accepted|declined|declined-unlikely --note "<evidence>" \
     [--settled-by checker|owner] [--likelihood routine|occasional|rare|contrived] \
     [--adds-complexity yes|no] [--trigger "<what makes it happen>"]
   ```

   `--severity` is the checker's severity. On every falsify finding pass
   `--likelihood` and `--adds-complexity`. `declined-unlikely` also needs
   `--trigger`, likelihood `rare` or `contrived` and `--adds-complexity
   yes`; its `--note` is the one-line reason.

   Decide each finding this way:

   1. Check it yourself: the checker over-reports. If it is wrong, rebut it.
   2. Judge likelihood against the owner's real workflow yourself,
      starting from the checker's; where you differ, say why in `--note`.
   3. Judge whether the smallest fix adds complexity from your own diff,
      by the Complexity section of `briefs/falsify.md`, not by the
      checker's claim.
   4. Apply the table:

      | Likelihood | Fix adds no complexity | Fix adds complexity |
      |---|---|---|
      | routine / occasional | fix | the smallest fix; name any larger fix in the report |
      | rare / contrived | fix | `declined-unlikely` |

   A finding with severe impact (as `briefs/falsify.md` defines blocker),
   and every blocker and should in a task whose risk tier is
   `security-boundary` or `unconfirmed`, cannot be `declined-unlikely`:
   fix it, have the owner accept it, or settle a rebuttal. Nits take the
   same test at every tier: fix those whose fix adds no complexity and
   decline the rest (one call with `--finding F1,F2` is fine for findings
   that share likelihood and complexity). A finding that an earlier fix
   added complexity is a regression of that fix: judge that fix again by
   this flow.

   Tests: each assertion checks behaviour worth having, existing behaviour
   included. No assertion pins down the behaviour of a declined fix; a
   fixture may use a declined case's odd input only to assert supported
   behaviour.

   - `fixed`: you made the change and verified it.
   - `rebutted`: you have counterevidence (file:line, test, output).
     "Out of scope" needs a reason why the stated consequence does not matter.
   - `accepted`: the **owner** accepts it as a residual risk. Never accept a
     risk on their behalf.
   - `declined`: nits only, by the test above. Your call is final.
   - `declined-unlikely`: closes a blocker or should with no settlement
     call. The owner can overrule it from the report; then fix it and log
     the new outcome on the same finding.

   Never agree just to end the loop, and never drop a finding silently.
8. **Report.** Write the full answer or explanation again, as it stands
   now, with every fixed or accepted finding folded in. It must stand alone:
   the owner should not need an earlier message or the checker's reply to
   follow it. Do not narrate the review in it. End with a **Review** section:
   - the checker's model and effort;
   - each call's subject, mode and status (ok, failed or missing);
   - each finding's issue in plain words, its severity and outcome, with
     one line on what it changed or why it was rejected;
   - for a blind call, which of its ideas you took and which you dropped;
   - a **Declined as unlikely** list: each finding's ID, trigger,
     likelihood and one-line reason, so the owner can overrule it;
   - larger fixes not taken, and each diff round's `record complexity`
     result with the reasons step 6 asks for;
   - anything unresolved, with both sides in 2-3 lines each;
   - the call count (`record summary --task <slug>`) and the task's
     `reports/` directory.

## Disputes

A rebutted `blocker` or `should` stays open until the checker accepts the
rebuttal or the owner decides. Send the rebuttal and its evidence to the
checker once: in the next round if one is due, otherwise in one focused
`--reconsider-of` call with only the disputed findings. When the checker or
the owner accepts the rebuttal, log it against the original call and finding
with `record dispose ... --outcome rebutted --settled-by checker|owner`. If
the checker still disagrees, or registration is still blocked after step 2,
stop at "ready for you" and give the owner both sides in 2-3 lines each. If
the rebuttal loses, decide the finding by step 7 and log that.

**Carrying on.** If the skill that called you says how to go on past a cap or
an open dispute, do that instead of asking the owner, waiting or stopping.
Leave the finding `rebutted` without `--settled-by` and report it as
unresolved: it never counts as accepted.

## Unavailable checker

The family or subagent is not listed, the call errors or times out, or there
is no reply.
None of these is approval.

1. Retry once with `--retry-of`.
2. If it fails again, do not substitute a model.
   - Review of a plan (owner-requested or gate), or a required code review:
     the gate stays closed. Do not implement the plan, or commit the code or
     open a PR. Stop and hand back as not finished, with
     `⚠️ Review missing: <mode> on <artifact>` at the top of your reply.
   - Any other owner-requested or gate call: finish the work, stop at "ready
     for you", and put `⚠️ Review missing: <mode> on <artifact>` at the top
     of your reply and of any PR description.
   - Self-started call: carry on, and note the missing check in your reply.

## Measuring value

`record stats` shows calls, findings and outcomes per mode and per round,
and outcomes per likelihood, across all tasks.
It uses each finding's latest outcome. Outcomes count blocker and should
findings only; nits show only as a count. `fixed` and `accepted` count as real
findings, settled rebuttals as false alarms, unsettled ones as disputed,
and `declined-unlikely` apart from all three. Calls registered without
`--round`, and dispositions without `--likelihood`, show as "unknown".
A mode that keeps producing false alarms or nothing at all should be retired.

---

The finding IDs, severities, the rule that a timeout is not approval, and the
anti-sycophancy rules are adapted from tstack's `sol-loop`
(https://github.com/t3dotgg/tstack, MIT License, Copyright (c) 2026 Theo
Browne).
