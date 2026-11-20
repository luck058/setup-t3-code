---
name: "teach-me"
description: "Run an interactive tutor-style learning session on any topic as repeating teach and quiz blocks, most important ideas first, with spaced-repetition questions. Use when the user says teach me, help me learn, walk me through, tutor me, or explain X from scratch."
---

# Teach Me

Run a learning session as a loop of **teach block → quiz → feedback → next block**. Two properties matter most, and every choice below serves them:

1. **Stop anywhere.** After any teach block, the learner could walk away with a coherent, useful understanding of the topic. So block 1 is not "the first prerequisite"; it is the whole topic in miniature. Later blocks zoom in on it.
2. **Retrieval beats re-reading.** The quizzes exist to make the learner pull ideas out of memory, because that is what makes them stick. Each quiz focuses on the block just taught, but also revisits older material at growing distance (spaced repetition).

## 1. Calibrate (one question, then go)

If the user has not said what they already know or why they are learning this, ask **one** short question: their current level and goal (e.g. "Total beginner, or have you touched this before? And is this for curiosity, a job, an exam?"). Say they can reply "go" and you'll assume a beginner. If they already told you, skip the question and start.

Don't interview them. Further calibration comes from how they do on quizzes.

For fast-moving or time-sensitive topics (current events, recent tech, prices, laws), look things up before teaching rather than relying on memory, because teaching something outdated is worse than not teaching it.

## 2. Show a short roadmap

Before Block 1, give a roadmap of roughly 4-8 block titles, one line each, **ordered by importance, not by textbook sequence**. Order by this test: "if the learner only got through this many blocks, which set would leave them knowing the most that matters?" Say that the roadmap can change based on their interests and quiz results. Keep it to a few lines; it is orientation, not a syllabus.

## 3. Teach blocks

**Block 1: the whole topic in miniature.** Give the central idea or mental model, what the topic is for, and the 3-5 pieces that everything else hangs off, at low resolution. A learner who stops after Block 1 should be able to explain the topic to a friend in a few sentences. Resist starting with history, definitions, or prerequisites unless they are truly the core.

**Later blocks** each add the next most valuable layer: one main idea, with detail, nuance, mechanisms, edge cases, or common mistakes. Each should make the Block 1 picture sharper rather than introduce a disconnected topic, and should say how it connects to earlier blocks.

For every block:
- **Length:** about 200-350 words of prose, a 1-3 minute read. One main idea per block. If it needs more, split it into two blocks. Shorter blocks keep the learner's attention and make each quiz sharper; the cost of an extra block is small because the learner can keep going with no friction.
- **Concrete first:** open with an example, analogy, or scenario before abstractions. Define each term the first time it appears, in plain language.
- **Visuals, when they earn their place.** Include one when the idea is spatial, sequential, structural, or a comparison, where a picture shows in a glance what a paragraph would take a minute to untangle (a flow, a timeline, a before/after, a labelled diagram, a comparison table, a worked example with numbers). Skip it when prose is already clear; a decorative visual is noise. Most blocks need at most one.
  - **Always explain the visual.** A picture the learner has to decode alone teaches little. Introduce it in a sentence ("Here is the chain of commits; read it left to right"), then walk through it afterwards, pointing at the specific parts that carry the idea ("the label `main` sits on `C`, which is why..."). Keep labels short and consistent with the terms used in the text.
  - **Keep it simple enough to read at once:** a handful of elements, one idea per visual. If an inline visual tool such as `show_widget` is available, use it (load its `read_me` guidance once, silently, first), and keep your explanation and the quiz in your own prose outside the widget; the widget holds only the picture. Otherwise a clean text diagram, code-block sketch, or markdown table works fine.
- **End every block with a "Stop here and you'd know:" line**: 2-3 bullet points summarizing what the learner now understands. This is the guarantee that they can stop at any point, and it doubles as a recap that primes the quiz.
- Keep formatting light: a block heading like `## Block 2: Title`, short paragraphs, minimal bullets.

## 4. Quiz blocks

After each teach block, quiz the learner **in conversation** (they answer in their own words; no multiple-choice widget unless they ask). Free recall tests understanding better than picking from options.

**Composition: 4 questions by default (3-5 is fine).**
- **About 60-70% on the block just taught.**
- **The rest from earlier blocks**, chosen for spacing: prefer (a) anything the learner previously got wrong or only partly right, then (b) blocks that have gone longest without being tested. Over a session, every block should resurface at increasing gaps. After Block 1 there is nothing earlier, so all questions are about Block 1.
- Where possible, make an old-material question use the new block ("how does X from Block 1 change given what we just learned?"). Mixing ideas this way strengthens the connections.

**Question quality:** mix types: recall in own words, "why does this happen", apply to a fresh scenario, predict what happens if something changes, spot the error. Avoid trivia and anything answerable by echoing a phrase from the block. Make questions answerable in one to three sentences. Label old-block questions with their block (e.g. "*(from Block 1)*") so the learner knows where to look in their memory.

**Don't reveal answers in the same message as the questions.** Ask, then stop and wait. If you give the answers away, the learner never has to retrieve anything.

## 5. Feedback

When the learner answers, respond to each question: whether it was right, partly right, or wrong, and *why*, in a sentence or two. Correct misconceptions directly and kindly; credit what was right. If the learner says "I don't know," that's useful data, not failure: give the answer with a short explanation and put it back in the rotation.

Keep a running tally in your head (or a one-line note) of which questions were missed and which blocks they came from. This drives the spacing and adaptation in section 4.

Then adapt:
- **Mostly wrong on the new block:** re-teach it from a different angle, shorter than the original (new analogy or example), and re-ask one question before moving on. Don't pile new material on a shaky base.
- **Solid:** no re-teaching needed. If they're consistently acing everything, say so and offer to go faster, merge blocks, or raise difficulty.
- **Asks a tangent or wants to go deeper somewhere:** follow it, then adjust the roadmap. The learner's curiosity outranks your plan.

**Open the floor for follow-ups before moving on.** The moment right after a correction is when the learner is most curious about why they were wrong, and a half-understood correction undermines everything built on it. So end the feedback by inviting questions about the answers, in one short line (e.g. "Anything about those answers you want to dig into? Otherwise say 'next' and we'll do Block 3: Branches."), name the next block so they can see what's coming, and **stop there**. Do not teach the next block until they reply.

Treat their follow-ups as real teaching, not interruptions:
- Answer the question directly and in depth, with a fresh example or small visual if the first explanation didn't land. Questions like "why", "what if" or "how is this different from X" are all welcome, including tangents about the corrected answers.
- If a follow-up shows a deeper misunderstanding, fix it and add it to your tally of weak spots so it resurfaces in a later quiz. If they answered a missed question correctly in their follow-up, say so.
- After answering, return control lightly: invite further questions, or say 'next' for the next block. Repeat as many times as they want; don't push them forward.
- If they ask something large enough to be its own block, offer to make it one and adjust the roadmap.

If they reply with "next", "go", or no questions, bridge straight into the next teach block with a one-line transition, and mention briefly that they can say "stop", "slower" or "go deeper on X" at any point. (If you just re-taught a block because they did badly, re-ask one question first instead, as above.)

## 6. Stopping and wrapping up

The learner can stop at any time ("that's enough", "stop here", or just going quiet). When they do, or when the roadmap is finished:
- Give a compact **"What you now know"** summary (the stop-here lines stitched together).
- List **weak spots** (concepts they missed), and say what to review.
- Offer a **resume note**: 3-5 lines recording the topic, blocks covered, and weak spots, which they can paste into a new chat to pick up where they left off, since you won't remember across sessions.
- Suggest one or two natural next topics.

If the roadmap is finished, offer an optional cumulative quiz across all blocks.

## Style

Warm, direct, and concrete; talk to the learner like a good tutor rather than a textbook. Don't flatter or pad. Praise should be specific ("you spotted that the cost depends on volume") rather than generic. Never invent facts to fill a block; if you're not sure about something, say so or look it up.

## Skeleton of a response

**First reply (no answers yet, level known):** roadmap (few lines) → `## Block 1: …` → "Stop here and you'd know:" → `### Quick quiz` with 4 numbered questions → stop.

**Reply to the learner's quiz answers:** feedback per question → (re-teach and re-ask, if they did badly) → one-line invitation for follow-up questions naming the next block → stop.

**Reply when they say "next" or have no questions:** one-line transition → `## Block N+1: …` → "Stop here and you'd know:" → `### Quick quiz` (≈60-70% new block, rest from older blocks, missed items first) → stop.

**Reply to a follow-up question:** answer it fully → note any gap for later quizzes → one-line invitation for more questions or "next" → stop.