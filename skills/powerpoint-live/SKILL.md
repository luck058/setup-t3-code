---
name: powerpoint-live
description: Read, edit text in, or screenshot a PowerPoint deck the user has open in PowerPoint desktop on Windows, from WSL, without breaking live co-authoring (COM through powershell.exe). Use when the user asks to look at or change a deck they have open, including one on SharePoint or OneDrive that others are editing. Not for .pptx files on disk (use a pptx file skill) and not for PowerPoint in the browser.
---

# powerpoint-live

Drives the owner's running PowerPoint through COM, so edits go into the live document and PowerPoint's own co-authoring syncs them. Editing the `.pptx` on disk instead overwrites co-authors' work. The helpers are in `scripts/` next to this file.

Needs: WSL2 with `powershell.exe` and `jq`; PowerPoint desktop running as the same Windows user at the same elevation; the deck open for editing (not Protected View).

## Before the first use in a session

1. Tell the owner: this runs PowerShell as their Windows account; `-EncodedCommand` is a common endpoint-security detection, so it may raise an alert or be blocked. Edits are made only when they ask for that edit.
2. Run `scripts/selftest` (about a minute). It builds a throwaway blank deck, runs every verb and guard on it, and deletes it; it touches no other open deck. Proceed only on `0 failed`.

## Protocol

1. `pptlive list --deck <part of the file name or URL>`. Check `fullName` is the intended deck and `readOnly` is false. The filter must match exactly one open deck, and never list or read other decks.
2. `pptlive read --deck D` lists slides (`slideId`, title). `pptlive read --deck D --slide-id N` gives shapes with `id`, text and per-run formatting. Address slides and shapes by id, never by position: co-authors add and move slides (the test deck grew by two slides mid-session; ids held).
3. `pptlive export --deck D --slide-id N --out file.png`, then look at the image before and after any edit.
4. Tell the owner the slide, shape, old text and new text, and edit only when they ask for that edit. One edit at a time, smallest possible.
5. Put the find and replacement text in UTF-8 files (never on the command line) and run `pptlive replace --deck D --slide-id N --shape-id M --find-file f --replace-file r`. To add a full stop, find `human-driven` and replace with `human-driven.`.
6. Read the `before`/`after` and `runsBefore`/`runsAfter` it prints, re-read the slide, export it again, and report what changed. Keep the two files and the slide and shape ids until the owner is done with the deck.
7. To undo an edit, run `replace` on the same shape with the two files swapped. The guards apply, so it refuses if anyone has changed that text since. If it refuses because the new text occurs more than once, extend both texts with neighbouring words from `after` (changing `Q3` to `Q4` in `Q4 plan for Q3` is undone by finding `for Q4` and replacing it with `for Q3`). If it still refuses, tell the owner what to change by hand. Never offer Ctrl+Z or Version History as an undo (see Risks).

| Verb | What it does | Writes? |
|---|---|---|
| `list` | `fullName`, `readOnly`, `saved`, slide count of the matched deck | no |
| `read` | slide titles, or one slide's shapes, text, runs (font, size, bold, italic, underline, superscript, subscript, baseline offset, colour, click and mouse-over link and action), animation and comment counts | no |
| `export` | slide to a 1600 px wide PNG at a WSL path | no (file only) |
| `replace` | one substring in one shape's text | yes |

Exit codes: 2 cannot attach (not running, different elevation, or not FullLanguage mode), 3 deck, slide or shape not found or filter ambiguous, 4 refused by a guard, 5 the text after the edit is not what was expected (it reverts only if its replacement is still where it put it, otherwise leaves the text alone, and says which; inspect the slide), 1 other (a message about a rejected call means PowerPoint is busy, for example the owner is typing: retry shortly).

`replace` refuses, changing nothing, when: the deck is read-only; the find text occurs zero or several times (case-sensitive; overlapping occurrences count, so `ana` in `banana` is refused) or PowerPoint's own Find lands elsewhere; the replacement is empty (delete by hand) or either text has a line break; the match overlaps a click or mouse-over hyperlink or other action (such as Next Slide); the match spans runs with different formatting (font, size, bold, italic, underline, colour, superscript, subscript or baseline offset).

## Risks and what handles them

| Risk | Handling |
|---|---|
| Co-authors see each edit as AutoSave syncs it | Only edit when asked; one small edit; the guards above; tell the owner when co-authors are present |
| Undo | A reverse `replace` (Protocol step 7; selftest covers the round trip). Not established that Ctrl+Z undoes a COM edit, and it shares the owner's own undo history. Version History restore replaces the whole file and discards co-authors' later edits; PowerPoint cannot name a version, so do not promise a restore point |
| Formatting loss | Assigning `TextRange.Text` collapsed bold, italic and hyperlinks to one run (tested), so `replace` edits only the substring |
| Hyperlink loss | Replacing inside a hyperlinked run drops the link (tested), so `replace` refuses on any click or mouse-over link or action; the owner edits that by hand |
| Another person edits the same shape | Not tested. The exact-match guard fails if the text changed since you read it; re-read just before each edit. If it changes during the edit, the exit-5 revert skips: it writes only through a case-sensitive Replace bounded to its own replacement text |
| Non-ASCII or special text corrupted | Text travels as base64 JSON from files; tested with é, –, ’, an emoji, quotes, `$` and a backtick, byte for byte |
| Broad access | The helper has four verbs; PowerShell still runs as the user. Never run free-form COM against the owner's deck |
| Stale or wrong target | Ids, not positions; read again before editing |

## Never

Save, SaveAs or Close the owner's deck; delete slides or shapes; bypass the execution policy (`-ExecutionPolicy Bypass`, `Set-ExecutionPolicy`); change Office security settings; edit a deck the owner did not ask about. For anything `replace` does not cover (new slides, tables, layout, notes, grouped shapes, which `read` does not list), ask the owner to do it by hand, or extend `pptlive.ps1` and get `selftest` covering the new case first.

## Tested and not tested

Tested on PowerShell 5.1 and PowerPoint desktop (Windows 11): attaching; list, read and export on a live SharePoint deck; one `InsertAfter` edit to a live title (the deck stayed `saved`); the selftest cases on a blank deck as they stood then: the guards except the Find-position check, byte-exact round trips, the exit-5 revert (forced with a test-only flag), read and export leaving the deck saved, and cleanup. Added since and not yet run on Windows: the mouse-over-link, action, overlapping-occurrence and baseline-offset guards, the revert skip when the text changed (simulated), keeping an existing `--out` file when export fails, cleanup closing only the decks that run recorded, and `ps-run`'s launcher (below). `scripts/ps-run-test` passes on Linux with PowerShell 7 (Docker); before relying on the launcher, run it in WSL on the work machine, where it uses the real `powershell.exe` and covers 32 KiB texts, then run `selftest`.

Not tested: what other people see and how soon; the Find-position guard and PowerShell outside FullLanguage mode (never triggered); a revert that follows a real mismatch rather than the forced one; Ctrl+Z after a COM edit; two people editing the same shape; the retry when PowerPoint is busy (RPC call rejected, e.g. the owner is typing); Protected View; elevation mismatch; PowerPoint not running; several PowerPoint processes; PowerPoint in the browser.

## Traps found while building it (keep when changing the scripts)

- `powershell.exe -File` is blocked by the default execution policy, from WSL or Windows paths. Piping the script on stdin (`-Command -`) silently stops after the first multi-line block. The command line caps at about 32,000 characters. So `ps-run` sends only a fixed launcher with `-EncodedCommand`; the body and the JSON arguments follow on stdin as one base64 line each, and the launcher checks the language mode and runs the body. Run `scripts/ps-run-test` (uses `powershell.exe` in WSL, else `pwsh` or Docker) after changing `ps-run` or `pptlive`.
- The JSON reaches `ps-run` on stdin because Linux caps one argument at 128 KiB, which escaped text can pass; each find or replace text still goes to `jq` as one argument, so it is capped at 128 KiB.
- Passing a `TextRange` COM object as a function argument hangs PowerShell at full CPU. Pass the shape and fetch the range inside. A hung `powershell.exe` outlives the bash side: find it with `powershell.exe -NoProfile -Command 'Get-Process powershell | Select Id,StartTime,CPU'` and stop only the one you started (`Stop-Process -Id N`).
- `-EncodedCommand` prints progress as CLIXML unless `$ProgressPreference='SilentlyContinue'`; uncaught errors print as CLIXML too, so the body catches and prints plain text.
- Do not name a PowerShell function `h`, `r` and the like: they collide with aliases.
