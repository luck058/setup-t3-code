# Evidence audit brief

Use this alone when a decision rests on a premise nobody has verified. When
the premises concern a plan or diff you are about to send for falsification
review, put the Premises section into that brief instead and save a call.

Write each premise as a neutral, falsifiable question ("Does X do Y when Z?"),
not as a claim to confirm. Give pointers to the sources without your reading
of them.

```text
Review only. Do not edit files, commit, push, comment on PRs, or start
subagents. Use only what this brief gives you, the repository, and the web.
Do not read other T3 threads or anything under ~/.local/state/agent-collab.

Repository: <absolute path> at <commit sha>
Usage context: <usage context>. Risk tier: <normal | security-boundary | unconfirmed (strict)>.

## Decision at stake
<the decision, stated neutrally, and what depends on it>

## Premises
P1 <falsifiable question>
P2 <...>

## Where to look
<files, docs, URLs>

## What to return
A table, one row per premise:
ID | supported / refuted / unknown | evidence (file:line or URL) | what it
changes in the decision if false | what would settle it, if unknown

"Unsupported" does not mean false: use "unknown" when you cannot tell.
Separate what you observed from what you infer.

Then list premises the decision depends on that are missing from the list,
in the same format. Under 500 words.
```
