"""Run the claims audit's bookkeeping, and check a build is ready to publish.

    python gate.py sent FOLDER [--redo]
        Start an audit round. Round 1 sends every claim; round 2 sends only the
        claims that are new or changed (matched by content, so moving steps
        around is not a change). Writes FOLDER/audit/payload-N-ID.md: send exactly
        that file's contents to the auditor (send it again if a call fails).
        Refuses a third round, and says so when nothing changed. --redo rewrites
        the open round from the current claims, while it has no reply yet. Each
        request has an id, in its file name and on its first line; the
        auditor's reply must repeat it. A payload file is never rewritten.
    python gate.py result FOLDER REPLY
        Attach the auditor's reply (a file holding it, word for word) to the
        open round. Refuses a reply that does not name the round's current
        request id, a reply with rows it cannot read, and a second reply.
        Prints the rows it read: ID | wrong/unclear | evidence | wording.
    python gate.py audited FOLDER --by "<auditor model>" [--rebut ID=reason ...]
        Close the audit. Refuses unless every round has a reply; no claim the
        auditor flagged is still on the page unchanged (unless rebutted with
        evidence); and every claim changed after the last round uses the
        auditor's suggested wording for it, word for word (a note in [brackets]
        in the wording is ignored).
    python gate.py ready FOLDER
        Exit 0 only if the current claims are the audited ones and the current
        page passed shoot.py. Run it right before publishing.
    python gate.py changed FOLDER
        Preview what round 2 would send.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

# "G8 | wrong | evidence | wording", with or without the outer pipes; the verdict
# cell may carry more words ("Wrong: ends too early", "**unclear** - ...").
ROW = re.compile(r"^\|?\s*\**([PGRNESC][\w:.\-]*)\**\s*\|\s*\**(wrong|unclear)\b[^|]*\|(.*?)\|(.*?)\|?\s*$", re.I)
# Any line that starts like a claim row: an ID, then a pipe somewhere after it.
ROWISH = re.compile(r"^\|?\s*\**[PGRNESC](\d|:)[\w:.\-]*\**(\s*\||\s+[^|]*\|)")


def items(text: str) -> dict[str, tuple[str, str]]:
    """Claims keyed by content (ID removed) -> (id, full block)."""
    out, cur = {}, []
    for line in text.split("\n") + ["- "]:
        if line.startswith("- ") or line.startswith("#"):
            if cur:
                block = "\n".join(cur).rstrip()
                m = re.match(r"^- (\S+)", block)
                if m:
                    out[re.sub(r"^- \S+", "-", block, count=1)] = (m.group(1), block)
            cur = [line] if line.startswith("- ") else []
        elif cur:
            cur.append(line)
    return out


def lines(reply: str) -> list[str]:
    """The reply's lines, without list markers ("- ", "* ", "1. ") in front of a row."""
    return [re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", l.strip()) for l in reply.split("\n")]


def row(line: str):
    """(id, verdict, evidence, wording) from one row, or None if any cell is missing or empty."""
    m = ROW.match(line)
    if not m:
        return None
    r = (m.group(1), m.group(2).lower(), m.group(3).strip(), m.group(4).strip().strip("*").strip())
    return r if r[2] and r[3] else None


def rows(reply: str) -> list[tuple[str, str, str, str]]:
    return [r for r in map(row, lines(reply)) if r]


def req_id(n: int, claims: str) -> str:
    """The id of round n's request: it names the claims snapshot, so a reply to another snapshot cannot attach."""
    return hashlib.sha256(f"{n}\n{claims}".encode()).hexdigest()[:8]


def names(reply: str, rid: str) -> bool:
    return re.search(rf"\brequest\W+{rid}\b", reply, re.I) is not None


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[`*\"“”‘’']", "", t)).strip().lower()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("sent", "changed", "ready"):
        sub.add_parser(name).add_argument("folder", type=Path)
    sub.choices["sent"].add_argument("--redo", action="store_true")
    r = sub.add_parser("result")
    r.add_argument("folder", type=Path)
    r.add_argument("reply", type=Path)
    a = sub.add_parser("audited")
    a.add_argument("folder", type=Path)
    a.add_argument("--by", required=True)
    a.add_argument("--rebut", action="append", default=[], metavar="ID=reason")
    args = ap.parse_args()
    folder = args.folder.resolve()
    build = json.loads((folder / "build.json").read_text())
    text = (folder / "claims.md").read_text()
    claims = hashlib.sha256(text.encode()).hexdigest()
    if claims != build["claims_sha256"]:
        raise SystemExit("claims.md does not match the last build; rebuild")
    adir = folder / "audit"
    adir.mkdir(exist_ok=True)
    rounds = sorted(adir.glob("sent-*.md"), key=lambda p: int(p.stem.split("-")[1]))
    replies = {int(p.stem.split("-")[1]): p for p in adir.glob("result-*.md")}
    # each request's payload has its own file, so a checker reading one never sees another's claims
    payload_of = lambda n: adir / f"payload-{n}-{req_id(n, (adir / f'sent-{n}.md').read_text())}.md"
    if getattr(args, "redo", False):
        if not rounds:
            raise SystemExit("no round to redo: run gate.py sent")
        if len(rounds) in replies:
            raise SystemExit(f"round {len(rounds)} already has a reply; it cannot be redone")
        rounds.pop()   # its sent file is rewritten below
    now = items(text)
    seen: dict = {}
    for p in rounds:
        seen.update(items(p.read_text()))
    delta = [blk for k, (_, blk) in now.items() if k not in seen]

    if args.cmd == "changed":
        print(f"{len(delta)} new or changed claim(s) since the last round:\n")
        print("\n\n".join(delta))
        return

    if args.cmd == "sent":
        n = len(rounds) + 1
        if rounds and len(rounds) not in replies:
            raise SystemExit(f"round {len(rounds)} has no reply yet: resend {payload_of(len(rounds))}, "
                             "then run gate.py result")
        if n > 2:
            raise SystemExit("the audit has at most two rounds; use the auditor's wording or cut, then gate.py audited")
        if n == 2 and not delta:
            if args.redo:   # the open round has nothing left to send: withdraw it
                (adir / "sent-2.md").unlink(missing_ok=True)
            raise SystemExit("nothing changed since round 1: no round 2 is needed"
                             + (" (round 2 withdrawn)" if args.redo else "") + "; run gate.py audited")
        payload = text if n == 1 else (
            f"Round 2. These claims are new or reworded since round 1 (IDs as in the current claims.md, "
            f"commit {build['commit']}):\n\n" + "\n\n".join(delta) + "\n")
        rid = req_id(n, text)
        (adir / f"sent-{n}.md").write_text(text)
        (adir / f"payload-{n}-{rid}.md").write_text(f"Request {rid}\n\n{payload}")
        print(f"round {n}, request {rid}: send exactly {payload_of(n)} "
              f"({'all claims' if n == 1 else f'{len(delta)} claims'}), then gate.py result")
        return

    if args.cmd == "result":
        if not rounds:
            raise SystemExit("no round open: run gate.py sent first")
        n = len(rounds)
        if n in replies:
            raise SystemExit(f"round {n} already has a reply; "
                             "a reply to a reconsideration is not attached here (record it with cross-check)")
        rid = req_id(n, rounds[-1].read_text())
        reply = args.reply.read_text()
        if not names(reply, rid):
            raise SystemExit(f"the reply does not name request {rid}, the one in {payload_of(n)}. "
                             "It may answer an earlier payload: send the current one")
        found = rows(reply)
        unread = [l for l in lines(reply) if ROWISH.match(l) and not row(l)]
        if unread:
            raise SystemExit(f"{len(unread)} row(s) could not be read, for example: {unread[0][:120]!r}. "
                             "Each row needs four filled cells, ID | wrong or unclear | evidence | wording "
                             "(the wording may be 'cut'); fix the reply file, asking the auditor if a cell is missing, "
                             "and run result again")
        if not found and not re.search(r"checked", reply, re.I):
            raise SystemExit("no rows (ID | wrong/unclear | evidence | wording) and no 'checked' line in the reply; "
                             "is this the auditor's answer?")
        (adir / f"result-{n}.md").write_text(reply)
        wrong = sum(1 for _, v, _, _ in found if v.lower() == "wrong")
        print(f"round {n}: {len(found)} row(s) ({wrong} wrong, {len(found) - wrong} unclear): "
              + ", ".join(f"{i} {v}" for i, v, _, _ in found))
        print(f"pass --findings {wrong} to cross-check's record result (wrong rows only)")
        return

    if args.cmd == "audited":
        problems = []
        if not rounds:
            problems.append("no audit round was sent")
        for i in range(1, len(rounds) + 1):
            if i not in replies:
                problems.append(f"round {i} has no reply (gate.py result)")
            elif not names(replies[i].read_text(), req_id(i, rounds[i - 1].read_text())):
                problems.append(f"round {i}'s reply does not name its request id; it answers other claims")
        rebut = dict(x.split("=", 1) for x in args.rebut if "=" in x)
        flagged = 0
        last_words = []
        for i, p in enumerate(rounds, 1):
            if i not in replies:
                continue
            sent_by_id = {cid: k for k, (cid, _) in items(p.read_text()).items()}
            for cid, verdict, _, wording in rows(replies[i].read_text()):
                flagged += 1
                wording = re.sub(r"\[[^\]]*\]", "", wording)   # a note in brackets is not page text
                if i == len(rounds) and norm(wording).rstrip(". ") not in ("", "cut"):   # "cut": the claim must go
                    last_words.append(norm(wording))
                k = sent_by_id.get(cid)
                if k is not None and k in now and cid not in rebut:
                    problems.append(f"{cid} ({verdict} in round {i}) is still on the page unchanged; "
                                    "reword it, cut it, or --rebut it with evidence")
        if len(rounds) == 2 or (rounds and len(rounds) in replies):
            for k, (cid, blk) in now.items():
                if k in seen:
                    continue
                first = norm(blk.split("\n")[0])
                if not any(w and w in first for w in last_words):
                    problems.append(f"{cid} changed after the last round and is not the auditor's wording: "
                                    + ("send it in round 2" if len(rounds) < 2 else "use the suggested wording or cut it"))
        if problems:
            print("NOT AUDITED:")
            for p in problems:
                print("  -", p)
            raise SystemExit(1)
        verbatim = sum(1 for k in now if k not in seen)
        (folder / "audit.json").write_text(json.dumps({
            "claims_sha256": claims, "by": args.by, "rounds": len(rounds),
            "checked": len(items(rounds[0].read_text())), "flagged": flagged,
            "verbatim_unchecked": verbatim, "rebutted": rebut}, indent=1))
        print(f"recorded: {len(rounds)} round(s), {flagged} flagged and dealt with, "
              f"{verbatim} replaced with the auditor's wording after the last round, {len(rebut)} rebutted")
        return

    problems = []
    audit = json.loads((folder / "audit.json").read_text()) if (folder / "audit.json").exists() else None
    if not audit:
        problems.append("no claims audit recorded (gate.py audited)")
    elif audit["claims_sha256"] != claims:
        problems.append("claims changed since the audit was recorded: run gate.py audited again")
    checks = json.loads((folder / "checks.json").read_text()) if (folder / "checks.json").exists() else None
    if not checks or checks.get("page_sha256") != build["page_sha256"]:
        problems.append("the current page has not passed shoot.py; run it")
    page = hashlib.sha256(b"".join(p.read_bytes() for p in sorted((folder / "out").iterdir()))).hexdigest()
    if page != build["page_sha256"]:
        problems.append("out/ was changed after the build; rebuild")
    if problems:
        print("NOT READY:")
        for p in problems:
            print("  -", p)
        raise SystemExit(1)
    print(f"ready: claims audited by {audit['by']} in {audit['rounds']} round(s): {audit['checked']} checked, "
          f"{audit['flagged']} flagged, {audit['verbatim_unchecked']} replaced with its wording after the last "
          f"round, {len(audit['rebutted'])} rebutted; render checks passed")
    print("publish exactly:", ", ".join(str(p) for p in sorted((folder / "out").iterdir())))


if __name__ == "__main__":
    main()
