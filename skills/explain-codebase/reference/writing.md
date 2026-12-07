# Writing and drawing rules

The owner tried five formats. What they asked for:

- a diagram they can look back at, whose arrows they understand at a glance;
- narration with detail, which they found easiest to follow;
- code that is there if they care, with the relevant lines highlighted, but
  never needed to follow along;
- at most one short animation per step, when something actually moves;
- no long documents and no walls of code.

## The shape

1. **What it is for** (1 chapter, 3-6 steps). Say what the thing does for its
   user, then introduce the overview diagram. The first step that shows a
   diagram is a framing step that says how to read it, for example: "Each box
   is a part of the code. Read each arrow as a sentence: the driver asks
   Planning for a plan." Introduce boxes a few at a time with `show`.
2. **One real operation, start to finish** (most of the page). Follow
   something the reader would do, such as a command or a request, through each
   part in order. Each chapter is one stage of it.
3. **When it goes wrong** (1 chapter). Cover the main failure paths and what
   the user sees.
4. **The pieces everything shares** (optional, 1 chapter). Cover storage,
   logging, settings and timers.
5. **The whole shape again** (1-2 steps). Give a closing summary over the
   overview, with nothing new.

For a `function` or `feature` explanation, shrink this to 1-3 chapters. Keep
the same order: purpose, the path through, the failures.

## Words

- **Write for someone who has never seen this code.** Every internal term
  (a class name, a project word like "Brief" or "milestone") gets a plain
  definition in the narration the first time it appears, and an entry in
  `glossary`. If a term is not needed, leave it out.
- **One idea per step,** in 1-2 sentences of about 30 words or fewer. A
  chapter has 4-12 steps.
- **Write for the ear.** The text is spoken.
  - Use no symbols, parentheses, file paths or code syntax.
  - Say "the driver's step function", not `Driver.step()`.
  - Spell out what an abbreviation means the first time it appears.
  - Add a `lexicon` entry for anything the voice might mispronounce: the
    project's name, abbreviations, and words that look like code.
- **Be concrete.** Use real names, real numbers and the real order.
  - State a number, limit or default only if a cited line shows it.
  - Do not guess what code does from its name. Read it.
- **Plain, direct sentences.** No filler ("it's worth noting"), no hedging,
  no hype.
- **Be precise about what each part does.** A part that checks a document is
  not a part that writes it. Explain what the code does, not what the project
  hopes it does. Most audit failures come from overstating a part's role.

## Diagrams

- **One overview** of 6-12 boxes, used by most chapters, so the reader
  learns one picture. Add a chapter diagram (at most 9 boxes) only when a
  stage has inner parts worth seeing. Never draw more than 16 boxes.
- **Name each box** for the part ("Driver", "Planning"), with a `sub` of a
  few words saying what it does. Mark things outside the codebase as
  `external` and people as `person`.
- **Every arrow** gets the kind that says what happens (see `spec.md`). Its
  label is a short verb phrase, so that "box, label, box" reads as a
  sentence: "Driver / asks for a plan / Planning". Draw only the arrows the
  narration talks about. Twelve arrows on the screen at once is a lot.
- **Focus** what the step talks about. Nearly every step should focus a box or
  arrow, because a highlight that follows the voice is what makes narration
  work.
- **`move`** only when something travels (a document, a request, a result),
  with a 1-3 word token naming it. Leave it out of most steps.

## Code

- Show code only where seeing it adds something: the decisive check, the
  call that hands work on, the line that sets a limit. That is about one step
  in three, not every step.
- Keep excerpts to 12 lines or fewer, and mark 1-3 lines. Choose the anchor
  so the marked lines are near the top.
- The narration must make sense without the code.
- Use `refs` to back a claim you do not need to show.
