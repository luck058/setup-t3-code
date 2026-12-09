"""Listen to the narration: transcribe it locally and list every word that differs.

    python hear.py FOLDER [--all]   (FOLDER holds out/audio.mp3 and build.json)

Agents cannot listen, so this turns the audio back into text with faster-whisper
(base.en, from the cache; nothing leaves the machine) and compares each step's
words with what was meant to be said, step by step. Some differences are the
transcriber's mistakes, not the voice's: a step whose only difference is at most
two of: a word split or joined ("check out"), one or two dropped short words, one
added word, or one word swapped for another, is probably the transcriber's. Those
steps are only numbered at the end; --all shows them in full too. Judge each step
shown, and fix real mispronunciations with a `lexicon` entry in the spec (the
spoken form).
Always exits 0.
"""

from __future__ import annotations

import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CACHE = Path(os.environ.get("EXPLAIN_CACHE", Path.home() / ".cache/explain-codebase"))

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def number(n: int) -> str:
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + number(n % 100))
    return str(n)


def words(t: str) -> list[str]:
    t = t.lower().replace("%", " percent").replace("&", " and ").replace("\u2019", "'").replace("\u2018", "'")
    t = re.sub(r"\d+", lambda m: number(int(m.group())) if len(m.group()) < 4 else m.group(), t)
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)*", t.replace("-", " "))  # keeps can't; drops 'quotes'


def minor(op: str, said: list[str], heard: list[str]) -> bool:
    """A difference the transcriber usually makes: the same letters split or joined ("check out"),
    one or two short words dropped, one word added, or one word swapped for another."""
    return ("".join(said) == "".join(heard)
            or (op == "delete" and len(said) <= 2 and all(len(w) <= 4 for w in said))
            or (op == "insert" and len(heard) == 1)
            or (op == "replace" and len(said) == len(heard) == 1))


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--all"]
    show_all = "--all" in sys.argv[1:]
    folder = Path(args[0]).resolve() if args else None
    if not folder or not (folder / "build.json").exists():
        raise SystemExit(__doc__)
    info = json.loads((folder / "build.json").read_text())
    if info["format"] != "narrated":
        print("not narrated: nothing to hear")
        return
    import imageio_ffmpeg
    import numpy as np
    from faster_whisper import WhisperModel

    pcm = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-i", str(folder / "out/audio.mp3"),
                          "-f", "s16le", "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    model = WhisperModel(str(CACHE / "whisper/base.en"), device="cpu", compute_type="int8")
    segs, _ = model.transcribe(audio, language="en", word_timestamps=True, vad_filter=False,
                               condition_on_previous_text=False)
    heard = [(w.start, w.end, w.word) for s in segs for w in (s.words or [])]

    steps = info["spoken"]
    buckets: list[list[str]] = [[] for _ in steps]
    for a, b, w in heard:
        mid = (a + b) / 2
        best = min(range(len(steps)), key=lambda i: 0 if steps[i]["start"] - 0.15 <= mid <= steps[i]["end"] + 0.15
                   else min(abs(mid - steps[i]["start"]), abs(mid - steps[i]["end"])))
        buckets[best].append(w)

    # Compare with the written text. The voice says a lexicon entry's spoken form, and the
    # transcriber may write either form back, so map spoken forms in what was heard to
    # their written forms first.
    lex = sorted((info.get("lexicon") or {}).items(), key=lambda kv: -len(kv[1]))

    def loose(t: str) -> str:
        # "tom-el" also matches "tom el" and "tomel"; a short written form like "wf" also "w f" / "W.F."
        parts = [re.escape(x) for x in re.split(r"[\s\-]+", t) if x]
        if len(parts) == 1 and len(t) <= 5 and t.isalnum():
            parts = [re.escape(c) for c in t]
        return r"[\s\-.]*".join(parts)

    def unlex(t: str) -> str:
        t = re.sub(r"\s+", " ", t)
        for written, say in lex:
            for form in (say, written):
                t = re.sub(r"(?i)(?<![\w])" + loose(form) + r"(?![\w])", written, t)
        return t

    rows = []
    for i, st in enumerate(steps):
        want, got = words(unlex(st.get("text", st["say"]))), words(unlex(" ".join(buckets[i])))
        sm = difflib.SequenceMatcher(a=want, b=got, autojunk=False)
        diffs, ops = [], []
        for op, a1, a2, b1, b2 in sm.get_opcodes():
            if op != "equal":
                diffs.append(f"{' '.join(want[a1:a2]) or '∅'} → {' '.join(got[b1:b2]) or '∅'}")
                ops.append((op, want[a1:a2], got[b1:b2]))
        slip = len(ops) <= 2 and all(minor(*o) for o in ops)
        if diffs:
            rows.append((sm.ratio(), i, st, diffs, slip))
    total = sum(len(words(s["say"])) for s in steps)
    slips = [i + 1 for _, i, _, _, slip in rows if slip]
    print(f"{len(steps)} steps, {total} words; {len(rows)} step(s) with differences, "
          f"{len(slips)} of them probably the transcriber's")
    for ratio, i, st, diffs, slip in rows:
        if slip and not show_all:
            continue
        t = st["start"]
        print(f"\nstep {i + 1} at {int(t) // 60}:{int(t) % 60:02d} (match {ratio:.2f})" + (" (probably the transcriber)" if slip else ""))
        print(f"  text:  {st.get('text', st['say'])}")
        for d in diffs:
            print(f"  heard: {d}")
    if slips and not show_all:
        print(f"\nprobably the transcriber (not shown; --all shows them): steps {', '.join(map(str, slips))}")


if __name__ == "__main__":
    main()
