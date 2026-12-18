---
name: powerpoint-live
description: Read, edit or fill in text in, add, move or reorder slides of, add comments to, or screenshot a PowerPoint deck the user has open in PowerPoint desktop on Windows, from WSL, without breaking live co-authoring (COM through powershell.exe). Use when the user asks to look at or change a deck they have open, including one on SharePoint or OneDrive that others are editing. Not for .pptx files on disk (use a pptx file skill) and not for PowerPoint in the browser.
---

# powerpoint-live

Drives the owner's running PowerPoint through COM, so edits go into the live document and PowerPoint's own co-authoring syncs them. Editing the `.pptx` on disk instead overwrites co-authors' work. The helpers are in `scripts/` next to this file.

Needs: WSL2 with `powershell.exe` and `jq`; PowerPoint desktop running as the same Windows user at the same elevation; the deck open for editing (not Protected View).

## Before the first use in a session

1. Tell the owner: this runs PowerShell as their Windows account; `-EncodedCommand` is a common endpoint-security detection, so it may raise an alert or be blocked. Edits are made only when they ask for that edit.
2. Before the first write (not needed for `list`, `read` or `export`), run `scripts/selftest --cached`. It skips the run if these scripts already passed; otherwise it takes 1 to over 5 minutes: it builds a throwaway blank deck, runs every verb and guard on it, and deletes it, touching no other open deck. Proceed only on `0 failed` or its "passed on … skipped" line for a cached pass. Do not pipe it into `head` or `tail`: it reprints every failure with its detail at the end. Never close or delete a `pptlive-selftest-*` deck or folder you did not open: another session may be running its selftest.

## Protocol

1. `pptlive list --deck <part of the file name or URL>`; find the deck only this way, never by searching the disk (it may be on SharePoint). If nothing matches, ask the owner for the name. Check `fullName` is the intended deck and `readOnly` is false. The filter must match exactly one open deck, and never list or read other decks.
2. `pptlive read --deck D` lists slides (`slideId`, layout, title). `pptlive read --deck D --slide-id N` gives shapes with `id`, fill, line, text margins, text and per-run formatting; `--all` instead of `--slide-id` gives that for every slide in one call. Colours are `RRGGBB`. A slide whose title placeholder is missing or empty takes as `title` the first non-blank line of its first top-level shape with text. Address slides and shapes by id, never by position: co-authors add and move slides (the test deck grew by two slides mid-session; ids held). Name slides to the owner by title and id ("Roadmap" (id 261)), never by number alone.
3. Before each write, run `pptlive read --deck D` and compare the slide-id order with the last one you saw. If it changed, tell the owner what changed before writing.
4. `pptlive export --deck D --slide-id N --out file.png`, then look at the image before and after any edit. `pptlive export --deck D --all --out-dir dir` exports every slide as `dir/slide-<slideId>.png`; `dir` must not exist yet.
5. Tell the owner the slide, shape, old text and new text, and edit only when they ask for that edit. One edit at a time, smallest possible.
6. Put the find and replacement text in UTF-8 files (never on the command line) and run `pptlive replace --deck D --slide-id N --shape-id M --find-file f --replace-file r`. To add a full stop, find `human-driven` and replace with `human-driven.`. To reword a sentence whose bold or coloured words are separate runs, change each run in one call: put a JSON array of pairs in a UTF-8 file, `[{"find":"Q3 plan","replace":"Q4 plan"},{"find":"draft","replace":"final"}]`, and run `pptlive replace ... --pairs-file p` instead of the two files. Every pair is checked before any is written; each keeps its own run's formatting.
7. Read the `before`/`after` and `runsBefore`/`runsAfter` it prints, re-read the slide, export it again, and report what changed. Keep the two files and the slide and shape ids until the owner is done with the deck.
8. To undo a `replace`, run it on the same shape with the two files swapped, or with every pair's `find` and `replace` swapped (`jq 'map({find: .replace, replace: .find})'`). The guards apply, so it refuses if anyone has changed that text since. If it refuses because the new text occurs more than once, extend both texts with neighbouring words from `after` (changing `Q3` to `Q4` in `Q4 plan for Q3` is undone by finding `for Q4` and replacing it with `for Q3`). If it still refuses, tell the owner what to change by hand. Never offer Ctrl+Z or Version History as an undo (see Risks).
9. To move a slide, tell the owner which slide goes after which, then run `pptlive move --deck D --slide-id S --after-slide-id A`, or `--first` to put it first. Check `orderAfter`. To undo, move S after the `previousSlideId` it printed, or with `--first` if that was null. To move more than one slide, tell the owner the new order by title and id, then write `{"orderBefore":[the ids as read in step 3],"orderAfter":[the new order]}` to a UTF-8 file and run `pptlive reorder --deck D --order-file o`: one call, refused if the deck's order is no longer `orderBefore`. Check `orderAfter`. To undo, save its output and run it again with the two keys swapped (`jq '{orderBefore: .orderAfter, orderAfter: .orderBefore}'`).
10. To comment, tell the owner the slide, the shape if any, and the text; put the text in a UTF-8 file and run `pptlive comment --deck D --slide-id N [--shape-id M] --text-file t`. Report the author it read back. No verb removes a comment: to undo, the owner deletes it in the Comments pane.
11. To add a slide, tell the owner where it goes and which slide's layout it takes, then run `pptlive add --deck D --after-slide-id A`, or `--first`. It takes A's layout, or with `--first` the first slide's; `--layout-slide-id L` takes L's instead (`read` shows each slide's layout). Check `orderAfter` and `layout`, and export the new slide. Its placeholders are empty: fill them with `fill` (step 12). No verb removes a slide: to undo, the owner deletes it by hand.
12. To put text into a shape that has none, such as a new slide's title placeholder, tell the owner the slide, the shape and the text; put the text in a UTF-8 file and run `pptlive fill --deck D --slide-id N --shape-id M --text-file t`. Placeholders show in `read` with `type` 14; their prompt text ("Click to add title") is not text. Check `after`, then export the slide: the text takes the layout's formatting. Change it later with `replace`. No verb clears a shape (`replace` refuses an empty replacement): to undo, the owner deletes the text by hand.

| Verb | What it does | Writes? |
|---|---|---|
| `list` | `fullName`, `readOnly`, `saved`, slide count of the matched deck | no |
| `read` | slide layouts and titles, or one slide's (or with `--all` every slide's) layout, title, shapes (fill and line colour, text margins), text, runs (font, size, bold, italic, underline, superscript, subscript, baseline offset, colour, click and mouse-over link and action), animation count, and comments (author, initials, text, date, position, and replies with author and text; `replies` is null if PowerPoint would not give them) | no |
| `export` | slide, or with `--all` every slide, to a 1600 px wide PNG at a WSL path | no (files only) |
| `replace` | one substring, or several with `--pairs-file`, in one shape's text | yes |
| `move` | one slide to directly after another, or first; prints the order before and after and the slide's old predecessor | yes |
| `reorder` | the whole deck into a given slide order; prints the order before and after | yes |
| `comment` | one comment on a slide, at a shape's top right corner if `--shape-id` is given | yes |
| `fill` | text into one shape that has no text, such as an empty placeholder | yes |
| `add` | one new slide directly after another, or first, with that slide's layout or another slide's; prints the new `slideId`, its layout and the order before and after | yes |

Each verb prints one line of JSON on stdout and its messages on stderr. Shapes, with `…` for elided values:

- `list`: `{"fullName":"https://…/Deck.pptx","readOnly":false,"saved":true,"slides":43}`
- `read` without `--slide-id`: a bare array, `[{"index":1,"slideId":256,"layout":"Title Slide","title":"Intro"},…]`; `title` is null when no top-level shape has text
- `read --slide-id`: `{"index":1,"slideId":256,"layout":"Title Slide","title":"Intro","animations":0,"comments":[{"author":…,"initials":…,"text":…,"dateTime":…,"left":…,"top":…,"replies":[{"author":…,"text":…}]}],"shapes":[{"id":2,"name":"Title 1","type":14,"left":…,"top":…,"width":…,"height":…,"fill":"1F4E79","line":null,"margins":{"left":7.2,"top":3.6,"right":7.2,"bottom":3.6},"text":"Intro","runs":[{"start":1,"length":5,"text":"Intro","font":…,"size":…,"bold":false,…,"color":"FFFFFF","link":…,"hoverLink":…,"clickAction":0,"hoverAction":0}]}]}`; `fill` and `line` are null when not visible or not a solid colour; `margins` (points) only on shapes that can hold text; `text` and `runs` only on shapes with text
- `read --all`: a bare array of `read --slide-id` objects, in slide order
- `export`: `{"exported":"\\\\wsl.localhost\\…\\slide.png"}`; with `--all`, a bare array, `[{"index":1,"slideId":256,"exported":"\\\\wsl.localhost\\…\\slide-256.png"},…]`
- `replace`: `{"before":…,"after":…,"runsBefore":[…],"runsAfter":[…]}`
- `move`: `{"moved":true,"slideId":260,"previousSlideId":257,"orderBefore":[…],"orderAfter":[…]}`
- `reorder`: `{"orderBefore":[256,257,258],"orderAfter":[258,256,257],"moves":1}`
- `comment`: `{"comment":{"author":…,"initials":…,"text":…,"left":…,"top":…},"commentsBefore":1,"commentsAfter":2}`
- `fill`: `{"after":…,"runsAfter":[…]}`
- `add`: `{"slideId":262,"layout":"Title and Content","layoutFromSlideId":257,"orderBefore":[…],"orderAfter":[…]}`

Exit codes: 124 timed out (ps-run stops a PowerShell run after `PS_RUN_TIMEOUT` seconds, default 120, or 300 with `--all`, and says on stderr whether it stopped the process; a write that timed out may or may not have happened, so read before trying again), 2 cannot attach (not running, different elevation, or not FullLanguage mode), 3 deck, slide or shape not found or filter ambiguous, 4 refused by a guard, 5 the result is not what was expected (`replace` reverts its own changes only if nobody else changed the shape's text before its last change, otherwise leaves the text alone, and says which; `move`, `reorder`, `comment`, `add` and `fill` never revert and print what they found, and the comment or slide of a `comment` or `add` that exits 5 may have been added, so read the deck before trying again; inspect the slide), 1 other (a message about a rejected call means PowerPoint is busy, for example the owner is typing: retry shortly).

`replace` refuses, changing nothing, when: the deck is read-only; the find text occurs zero or several times (case-sensitive; overlapping occurrences count, so `ana` in `banana` is refused) or PowerPoint's own Find lands elsewhere; the replacement is empty (delete by hand) or either text has a line break; the match overlaps a click or mouse-over hyperlink or other action (such as Next Slide); the match spans runs with different formatting (font, size, bold, italic, underline, colour, superscript, subscript or baseline offset). With `--pairs-file`, any pair failing these refuses them all, naming it, as do two pairs whose matches overlap; the pairs file must be one JSON array of `{"find","replace"}` texts, and is refused (exit 1) with `--find-file` or `--replace-file`.

`move` refuses, changing nothing, when: the deck is read-only; either slide is not found; the slide would move after itself; both or neither of `--after-slide-id` and `--first` are given. A slide already in place is left alone (`moved` false).

`reorder` refuses, moving nothing, when: the deck is read-only; the deck's order is not `orderBefore` (a slide was added, removed or moved since it was read); `orderAfter` does not list each slide of `orderBefore` exactly once. A malformed order file exits 1.

`comment` refuses, adding nothing, when: the deck is read-only; the slide or shape is not found; the text is empty or has a line break.

`fill` refuses, writing nothing, when: the deck is read-only; the slide or shape is not found; the shape cannot hold text or already has any; the text is empty or has a line break.

`add` refuses, adding nothing, when: the deck is read-only; the anchor or layout slide is not found (an empty deck has no first slide to take a layout from); both or neither of `--after-slide-id` and `--first` are given. It exits 5 if the order or the new slide's layout is not as expected; layouts are compared by master and position, since names can repeat across masters.

In every text file a BOM and one final line ending are dropped; other line breaks, form feeds and Unicode line and paragraph separators included, are refused. A file that is not valid UTF-8 is refused before PowerShell starts (exit 1).

## Risks and what handles them

| Risk | Handling |
|---|---|
| Co-authors see each edit as AutoSave syncs it | Only edit when asked; one small edit; the guards above; tell the owner when co-authors are present |
| Undo | A reverse `replace` (Protocol step 8; selftest covers the round trip). Not established that Ctrl+Z undoes a COM edit, and it shares the owner's own undo history. Version History restore replaces the whole file and discards co-authors' later edits; PowerPoint cannot name a version, so do not promise a restore point |
| Formatting loss | Assigning `TextRange.Text` collapsed bold, italic and hyperlinks to one run (tested), so `replace` edits only the substring |
| Hyperlink loss | Replacing inside a hyperlinked run drops the link (tested), so `replace` refuses on any click or mouse-over link or action; the owner edits that by hand |
| Another person edits the same shape | Not tested. The exact-match guard fails if the text changed since you read it; re-read just before each edit. If it changes during the edit, the exit-5 revert skips: it reverts only when the text up to its last change is exactly what its own writes made, and writes only through a case-sensitive Replace bounded to its own replacement text. `fill` checks the shape is empty just before writing and appends, so text someone types in that moment is kept and shows as exit 5 |
| A moved or added slide or a new comment is seen at once | Co-authors see them as AutoSave syncs them; move, add and comment only when asked. `move`, `reorder` and `add` check the whole slide order afterwards, so a co-author's reorder during the call shows as exit 5 (`reorder` may also undo a co-author's move made mid-run without noticing) |
| Comment shown under the wrong name | Modern comments are attributed to the account signed in to PowerPoint, whatever name is passed; legacy comments get the Office user name (File > Options > General). `comment` uses the hidden `Comments.Add`, not `Add2`: `Add2` binds a comment to the account behind the user id it is given, and the only source of one is an existing comment, possibly a co-author's |
| Comment not tied to the shape | COM places a comment at a point on the slide; it does not follow the shape if the shape moves |
| Non-ASCII or special text corrupted | Text travels as base64 JSON from files; tested with é, –, ’, an emoji, quotes, `$` and a backtick, byte for byte |
| Broad access | The helper has nine verbs; PowerShell still runs as the user. Never run free-form COM against the owner's deck |
| Stale or wrong target | Ids, not positions; read again before editing |

## Never

Save, SaveAs or Close the owner's deck; delete slides, shapes or comments; bypass the execution policy (`-ExecutionPolicy Bypass`, `Set-ExecutionPolicy`); change Office security settings; edit a deck the owner did not ask about. For anything the verbs do not cover (tables, changing a layout, notes, replies, grouped shapes, which `read` does not list), ask the owner to do it by hand, or add a verb in `scripts/verbs/` and get `selftest` covering the new case first. Add a verb on its own branch: check `git status` first, and commit before reporting it done, so later merges cannot overwrite it and the undo steps you gave stay valid.

## Tested and not tested

Tested on PowerShell 5.1 and PowerPoint desktop (Windows 11): attaching; list, read and export on a live SharePoint deck; one `InsertAfter` edit to a live title (the deck stayed `saved`); two `comment` calls on that deck, both shown under the owner's name; `ps-run`'s launcher (below), with `ps-run-test` and `selftest`; the selftest cases on a blank deck: the guards except the Find-position check, byte-exact round trips, the exit-5 revert (forced with a test-only flag), `move`, `comment`, `add` and `fill` with their guards, layouts and comments in `read`, refusing Unicode line separators, read and export leaving the deck saved, and cleanup.

Not tested: the selftest cases for `reorder` and `replace --pairs-file`, and for `read`'s fill, line, margins and fallback title and for `read --all` and `export --all`, until the next Windows run; how long `--all` takes on a large deck; whether a tinted theme colour reads as the colour shown; `ps-run`'s timeout and the cleanup that stops a timed-out `powershell.exe` on Windows (`ps-run-test` covers both where `powershell.exe` is real); `add` and `fill` on a live co-authored deck; whether `fill`'s text looks right in a styled placeholder (export and look); what other people see and how soon; `move` on a live co-authored deck; comments on a deck in legacy comment mode; whether PowerPoint keeps a modern comment at the position given; the owner deleting a comment by hand; the Find-position guard and PowerShell outside FullLanguage mode (never triggered); a revert that follows a real mismatch rather than the forced one; Ctrl+Z after a COM edit; two people editing the same shape; the retry when PowerPoint is busy (RPC call rejected, e.g. the owner is typing); Protected View; elevation mismatch; PowerPoint not running; several PowerPoint processes; PowerPoint in the browser.

## Traps found while building it (keep when changing the scripts)

- `powershell.exe -File` is blocked by the default execution policy, from WSL or Windows paths. Piping the script on stdin (`-Command -`) silently stops after the first multi-line block. The command line caps at about 32,000 characters. So `ps-run` sends only a fixed launcher with `-EncodedCommand`; the script and the JSON arguments follow on stdin as one base64 line each, and the launcher checks the language mode and runs the script. Run `scripts/ps-run-test` (uses `powershell.exe` in WSL, else `pwsh` or Docker) after changing `ps-run` or `pptlive`.
- The JSON reaches `ps-run` on stdin because Linux caps one argument at 128 KiB, which escaped text can pass; each text still goes to `jq` as one argument, so it is capped at 128 KiB.
- `pptlive` sends `pptlive.ps1`, the shared start, with only the verb's own file from `verbs/`; adding a verb means adding a file there.
- Passing a `TextRange` COM object as a function argument hangs PowerShell at full CPU. Pass the shape and fetch the range inside. A hung `powershell.exe` can outlive the bash side, so `ps-run` puts a random tag in each run's launcher and, on timeout, stops the `powershell.exe` whose command line holds that run's launcher, and no other. If it says it could not check, find the process with `powershell.exe -NoProfile -Command 'Get-Process powershell | Select Id,StartTime,CPU'` and stop only the one you started (`Stop-Process -Id N`).
- `-EncodedCommand` prints progress as CLIXML unless `$ProgressPreference='SilentlyContinue'`; uncaught errors print as CLIXML too, so the body catches and prints plain text.
- Do not name a PowerShell function `h`, `r` and the like: they collide with aliases.
- PowerShell scope is dynamic: a block passed to `Invoke-Com` that reads `$i` gets `Invoke-Com`'s loop counter, not the caller's `$i` (this once sent every slide in a reorder to position 2). Use other names for variables such a block reads.
- A reply's `Replies` returns its siblings, including itself: read replies one level deep only.
