"""Record a passed claims audit, and check a build is ready to publish.

    python gate.py audited FOLDER --by "<auditor model>" --checked N --fixed N
        Run after the claims audit passed (every wrong or unclear claim fixed and
        rebuilt, then re-checked). Records the hash of the current claims.md.
    python gate.py ready FOLDER
        Exit 0 only if the current build's claims are the audited ones and the
        current page passed shoot.py. Run it right before publishing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audited")
    a.add_argument("folder", type=Path)
    a.add_argument("--by", required=True)
    a.add_argument("--checked", type=int, required=True)
    a.add_argument("--fixed", type=int, required=True)
    r = sub.add_parser("ready")
    r.add_argument("folder", type=Path)
    args = ap.parse_args()
    folder = args.folder.resolve()
    build = json.loads((folder / "build.json").read_text())
    claims = hashlib.sha256((folder / "claims.md").read_bytes()).hexdigest()
    if claims != build["claims_sha256"]:
        raise SystemExit("claims.md does not match the last build; rebuild")

    if args.cmd == "audited":
        (folder / "audit.json").write_text(json.dumps({
            "claims_sha256": claims, "by": args.by, "checked": args.checked, "fixed": args.fixed}, indent=1))
        print(f"recorded audit of claims {claims[:16]}")
        return

    problems = []
    audit = json.loads((folder / "audit.json").read_text()) if (folder / "audit.json").exists() else None
    if not audit:
        problems.append("no claims audit recorded (gate.py audited)")
    elif audit["claims_sha256"] != claims:
        problems.append("claims changed since the audit: have the changed claims re-checked, then record it again")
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
    print(f"ready: claims audited by {audit['by']} ({audit['checked']} checked, {audit['fixed']} fixed); render checks passed")
    print("publish exactly:", ", ".join(str(p) for p in sorted((folder / "out").iterdir())))


if __name__ == "__main__":
    main()
