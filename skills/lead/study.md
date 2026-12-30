# Study task

A study answers a question or prepares a decision: an investigation, an
audit, a set of trials. Its deliverable is a report, a decision or an
artifact, plus a candidate list when it proposes work. `SKILL.md`'s intake
(step 1), rules for asking the owner, personal-data rule, hand-off and
resuming rules apply.

## Size call

Small means all five:

- one sitting,
- local sources only,
- nothing costly run (no fan-out to many agents, no paid calls),
- no personal data sent anywhere,
- a conclusion that rests on facts you checked directly, not judgement over
  uncertain evidence.

Tell the owner your call in one line. **Small:** do it and write the
deliverable, with no check-ins.

## Gated study

1. **Blind alternative (optional).** When the method is a real choice, get
   the checker's own method with `briefs/blind.md`, `--origin gate --phase
   design`, before you write the plan.
2. **Plan.** Write `study-plan.md` in the task directory: the question; the
   method; the sources and which data may go to which model; the pilot, or
   why there is none; the acceptance bar for the deliverable; its form.
3. **Falsify the plan** with `briefs/falsify.md`, `--origin gate --phase
   plan`. It blocks the run, as `SKILL.md` step 5 does.
4. **Pilot** when the full run is costly (many agents, paid calls, over
   about an hour). Check it against the acceptance bar and refine the plan;
   a material change goes back to step 3.
5. **Run.** Worker subagents may do the work. Each writes only its own file
   in the task directory, never a repo. You check their output and own the
   conclusion.
6. **Falsify the deliverable** with `briefs/falsify.md`, `--origin gate
   --phase review`. The checker can't read the task directory, so the
   reviewer view carries the claims with enough evidence inline (excerpts,
   counts, file paths in repos). Close findings as in `SKILL.md` step 7. If
   the review cannot run, the deliverable goes only to the owner, marked
   `⚠️ Review missing`, and nothing acts on it until the owner decides.
7. **Publish** the deliverable in the task directory (or as an artifact if
   the owner asked) with the candidate list: each candidate's evidence,
   value, effort and your recommendation. Hand back as `SKILL.md` step 8
   does, without the branch, commit and PR.
