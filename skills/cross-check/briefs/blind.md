# Blind alternative brief

Send this only before the checker has seen any plan for this task.

The checker can read the repository, so check that it holds no plan, draft
or notes for this task: plans live in the task record, outside every repo.
If a draft was committed, give the checker the last commit before it, and add
`Read only commit <sha>: use git show and git grep against it` to the brief.
If the draft is in a file agents load at startup (AGENTS.md, CLAUDE.md or
their includes), pinning cannot hide it: skip the blind call and tell the
owner why.

Fill every `<...>`. Put in only what you would give a capable engineer who
must solve the problem from scratch. Leave out your solution, the options you
are weighing, your reasoning, your confidence, earlier reviews, and the path
of any plan file. Mark each item under Constraints by source, as the owner
stated it or as you observed it in the repo. Constraints you only guess at
belong under Open questions.

```text
Review only. Do not edit files, commit, push, comment on PRs, or start
subagents. Use only what this brief gives you, the repository, and the web.
Do not read other T3 threads or anything under ~/.local/state/agent-collab.

Repository: <absolute path> at <commit sha>
Usage context: <usage context>. Risk tier: <normal | security-boundary | unconfirmed (strict)>.

## The problem, in the owner's words
<the request, verbatim>

## Requirements
<numbered, testable requirements; owner-stated only>

## Constraints
- [owner] <...>
- [observed in repo] <... with file path>

## Open questions
<things nobody has settled yet, as neutral questions>

## Sources
<files, docs or URLs that bear on the problem, with no commentary>

## What to return
Solve this independently. You may reject the framing of the question.
1. RECOMMENDATION: the approach you would take, and why, in under 200 words.
2. ALTERNATIVE: one materially different approach worth considering, if one
   exists, and when it would win.
3. ASSUMPTIONS: what your recommendation depends on, marked verified (with a
   file path or URL) or inference.
4. DISTINGUISHING TEST: the cheapest observation or experiment that would show
   which approach is right.
5. REJECTED: approaches you considered and dropped, one line each.
Under 600 words.
```
