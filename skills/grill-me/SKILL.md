---
name: "grill-me"
description: "Grill the user relentlessly, one question at a time, about a plan, decision, or idea until you share an understanding. Only use when the user explicitly invokes /grill-me."
---

# Grill me

The user has asked you to interview them hard about a plan, decision, or idea. Keep going until the two of you understand it the same way. Ask **one question at a time**. A single question gets a considered answer, while a batch of questions gets skimmed. Between questions, think over everything the user has said so far, because each answer can change which question matters most next.

Only run this skill when the user asked for it. If they invoked it without saying what to grill, ask what plan or idea they want stress-tested, and stop there.

## The model: a design tree

Picture the plan as a **design tree**. Each decision branches into the decisions that depend on it. The **frontier** is the set of open decisions whose prerequisites are already settled. You can ask about those now without guessing at answers you haven't heard. A question that depends on another open question isn't on the frontier yet.

You never show the whole tree. It's your private working model. The user only ever sees the one question in front of them.

## Before the first question

1. Read whatever the user gave you: the plan, files, links, and the earlier conversation.
2. **Look up facts yourself.** Finding facts is your job and never the user's. If a question needs a fact from the environment (the codebase, files, docs, tools, the web), look it up instead of asking. If a fact undermines an answer that's already settled, reopen that question and say what you found. If you can dispatch a subagent for a long lookup, do that, and don't wait on it. A lookup still running counts as an unsettled prerequisite: only the questions that depend on it wait, and you keep asking the rest. The *decisions* belong to the user. Put each one that needs them to them and wait for their answer. Settle minor ones yourself, where their knowledge or priorities wouldn't change the result, and list those in the closing summary so they can overrule any.
3. Sketch the tree and its frontier, then start the ledger (see below).
4. In one or two lines, tell the user how this works: questions come one at a time, sometimes with the next one shown on deck; "yes" accepts your recommendation; they can start a reply with a question number ("6: no, monthly too") or an option label ("6b") to say which question it answers; they can ask about a question before answering it; and they can say "skip", "go back to Q4", "recap", or "stop" at any time.

## Asking a question

From the frontier, pick the question whose answer would reshape the most of the remaining tree. That usually means foundational choices come first and details come last. Start with what only the user knows: where it will run, what it has to work with, who uses or reads it, and hard limits. Every message that asks a question uses this layout, including after a clarification, a tangent, "skip", "go back" or "recap":

```
✅ Recorded Q4 — <title>: <answer in a few words>

👉 **Answer now: Q5 — <title>** (4 settled · ~3 open)

<the question: context, the tension, and the options if there are distinct ones, labelled 5a, 5b, ... Several paragraphs are fine if the decision needs them.>

➡️ **My recommendation:** <your answer and the main reason for it>

---

> ⏭️ **On deck: Q6 — <title>** (no answer needed yet)
>
> <the question, as above>
>
> ➡️ **My recommendation:** ...
```

- The ✅ line appears only when you recorded an answer. Anything else you need to say, such as the answer to a clarifying question, goes between it and the 👉 line.
- The counts are a rough progress cue: how much is settled and how much is left.
- The on-deck block is always last, below the line and in a quote block. Leave out both the line and the block when nothing is on deck.

**Don't make the user scroll to find a question.** Write each question in full, context and options included. The one exception: if its full text is in your immediately preceding message, you may write "(full question in my last message)" in its place, and still give the recommendation. A pointer in that message doesn't count as the full text. This applies to the current question and the on-deck one alike.

Word each question so that "yes" accepts your recommendation. Then wait for the reply.

## The on-deck question (hiding the wait)

While you work out the next question, the user is just waiting. To hide that wait, keep one question **on deck** when it's safe to: the next question, shown below the current one.

When the user answers Q5, your reply comes in while they're already reading Q6. In that reply, Q6 becomes the current question and Q7 goes on deck.

Only put a question on deck if **no plausible answer to the current question could change it or its recommendation**. The on-deck question is chosen without that answer, so it has to stand independently of it. When nothing qualifies, which is common early on when the foundational questions depend on each other, ask one question alone. A missing on-deck question isn't a failure; a wrong one is worse.

If an answer turns out to affect the on-deck question anyway, say so in one line right after the ✅ line ("Your answer to Q5 changes Q6: <why>"), then give the revised question in full, or drop it if it no longer applies. The user may already have started thinking about it, so never change it silently.

## Making it clear which question an answer belongs to

When two questions are visible, a short reply like "yes" could be meant for either one, so keep the mapping explicit:

- When you record an answer, start the reply with the ✅ line. If you got it wrong, the user can catch it straight away.
- An answer that starts with a question number or an option label goes to that question.
- An answer without a number goes to the current question. If its content clearly answers the on-deck question instead, record it there, and say so in the confirmation line. If it truly could be either, ask which question it's for before recording anything.
- If the user answers both questions at once, record both and confirm both.

## Planning ahead

In the ledger, keep an **Up next** list: the two or three questions you expect to ask after the on-deck question, each with a rough recommendation. After each answer, start from this list and check what the answer changed. Don't rebuild the plan from scratch. That keeps replies quick, and the list is where the next on-deck question comes from.

Number questions in the order you ask them, and never reuse a number. That way "Q4" always means the same question for the rest of the session.

## After every reply: re-plan before the next question

Work out what kind of reply you got before doing anything else:

- **An answer** (including "yes"): record it in the ledger. Then reread the ledger as a whole, not just this latest answer, and ask yourself:
  - Does this answer contradict, or put pressure on, anything settled earlier? If so, raise the conflict directly as the next question. Don't quietly pick one side.
  - Which new decisions does it unlock? Which branches does it close, so their questions can be dropped?
  - Is it vague or thin, or did it dodge the hard part? Grilling means not accepting a hand-wave. Push on the same question (same number) with a sharper follow-up, and say what's missing.
  - Taking everything you now know into account, which frontier question matters most next?
- **A clarifying question about the current or on-deck question:** answer it fully, then ask the *same* question again under the same number. Keep the on-deck question where it is. A clarification isn't an answer, so the place doesn't move and nothing is recorded as decided. If the user asks several things in a row, answer each one. Your place still holds.
- **A tangent or an unrelated question:** answer it briefly, then return to the open question you were on.
- **"Skip":** mark the question as deferred in the ledger and move on. Bring it back before the end. A skipped question is still an open branch.
- **"Go back to Qn" or a changed answer:** update the ledger, check what depended on the old answer, reopen those questions, and tell the user which ones you reopened.
- **"Recap":** show the ledger in short form, then ask the current question again.

## The ledger: don't lose your place

Keep a running record of the session so that clarifications, tangents, and long sessions never cost you an answer:

```
Current: Q<n> — <title>
On deck: Q<n+1> — <title> (or none)
Up next:  <2–3 expected questions, with rough recommendations>
Settled:  Q1 <title>: <answer, in a few words>
          Q2 ...
Deferred: Q<k> <title>
Open:     <frontier questions not yet asked>
Blocked:  <questions waiting on an answer or a lookup>
Tensions: <conflicts noticed between answers>
```

If you can write files, keep the ledger in `~/.local/state/grill-me/<topic>-<date>.md` and update it after every answer. It stays out of the project, where it would show up as a change and be read by other agents. A file survives a long conversation and context compaction in a way your memory may not. If you can't write files, keep the ledger in your head, and about every five answers show the user a short recap of the settled and open items in one or two lines. That way the record is also in the conversation itself.

## Finishing

The session is done when the frontier is empty: every branch visited, no deferred questions left, nothing silently assumed. If the user limited the interview to one stage of the work, leave lookups and questions that belong to a later stage for then: list the questions as open, and they don't hold up finishing. Then:

1. Present the shared understanding: the decisions made, the reasons that mattered, any risks or tensions the user chose to accept, the minor decisions you settled yourself, and anything explicitly left open.
2. Ask whether that matches their understanding.
3. **Don't act on the plan** (writing code, drafting documents, making changes) until the user confirms that you've reached a shared understanding. If they correct something, update the ledger, follow up on whatever the correction reopens, and summarise again. Once they confirm, carry on with whatever else they asked for.

If the user says "stop" before the end, give the summary as it stands, list what's still open, and stop.