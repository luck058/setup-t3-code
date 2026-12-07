"""Render the built page the way claude.ai will, check it, and take screenshots.

    python shoot.py FOLDER        (FOLDER holds out/ and build.json)

Serves out/ on 127.0.0.1 with the artifact viewer's content security policy, opens
it in Chromium at laptop (1280x860) and phone (390x844) size, and visits every
step and the map. Fails (exit 1) on: a console error or blocked load, a page
wider than the screen, diagram labels or boxes on top of each other, diagram
text too small to read, a phone code sheet that does not open, or (narrated)
audio that does not load, does not play, or differs from the timeline by more
than 0.5 s. Screenshots go to FOLDER/shots/: look at every one.
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import sys
import threading
from pathlib import Path

CACHE = Path(os.environ.get("EXPLAIN_CACHE", Path.home() / ".cache/explain-codebase"))
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(CACHE / "browsers"))
from playwright.sync_api import sync_playwright  # noqa: E402

CDN = "https://cdnjs.cloudflare.com https://cdn.jsdelivr.net https://unpkg.com"
CSP = ("default-src 'none'; "
       f"script-src 'self' 'unsafe-inline' {CDN}; "
       f"style-src 'self' 'unsafe-inline' https://fonts.googleapis.com {CDN}; "
       f"font-src 'self' data: https://fonts.gstatic.com {CDN}; "
       "img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self'")
MIN_FONT = 9.0     # px on screen, diagram text
SIZES = {"laptop": {"width": 1280, "height": 860}, "phone": {"width": 390, "height": 844}}


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


def main() -> None:
    folder = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    if not folder or not (folder / "out/index.html").exists():
        raise SystemExit(__doc__)
    info = json.loads((folder / "build.json").read_text())
    narrated = info["format"] == "narrated"
    (folder / "checks.json").unlink(missing_ok=True)
    shots = folder / "shots"
    shots.mkdir(exist_ok=True)
    for old in shots.glob("*.png"):
        old.unlink()

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(folder / "out")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    fails: list[str] = []
    notes: list[str] = []
    taken: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        for name, vp in SIZES.items():
            ctx = browser.new_context(viewport=vp, device_scale_factor=2 if name == "phone" else 1,
                                      reduced_motion="reduce")
            page = ctx.new_page()
            errors: list[str] = []
            page.on("console", lambda m: m.type == "error" and errors.append(m.text))
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.add_init_script("addEventListener('securitypolicyviolation', e => console.error('CSP blocked ' + e.blockedURI + ' (' + e.violatedDirective + ')'))")

            def shot(tag: str) -> None:
                path = shots / f"{name}-{tag}.png"
                page.screenshot(path=str(path))
                taken.append(str(path))

            def overflow(where: str) -> None:
                sw = page.evaluate("document.documentElement.scrollWidth")
                if sw > vp["width"]:
                    fails.append(f"{name} {where}: page is {sw}px wide on a {vp['width']}px screen")

            def diagram(where: str) -> None:
                ov = page.evaluate("__explainer.overlaps()")
                if ov:
                    fails.append(f"{name} {where}: overlapping: {'; '.join(ov[:4])}{' …' if len(ov) > 4 else ''}")
                mf = page.evaluate("__explainer.minFont()")
                if mf is not None and mf < MIN_FONT:
                    fails.append(f"{name} {where}: diagram text is {mf:.1f}px tall on screen (min {MIN_FONT}); "
                                 "use fewer boxes or shorter labels in this diagram")

            # cover
            page.goto(base + "?v=cover")
            page.evaluate("__explainer.ready")
            page.wait_for_timeout(300)
            shot("0-cover")
            overflow("cover")

            # every step, in read mode (a new query string forces a fresh load)
            page.goto(base + "?v=read#read")
            page.evaluate("__explainer.ready")
            n = page.evaluate("__explainer.steps")
            chapters = page.evaluate("JSON.parse(document.getElementById('data').textContent).chapters.map(c => c.steps.length)")
            mids, k = set(), 0
            for ci, c in enumerate(chapters):
                mids.add(k + c // 2)
                k += c
            for i in range(n):
                page.evaluate(f"__explainer.go({i})")
                page.wait_for_timeout(40)
                where = f"step {i + 1}"
                overflow(where)
                diagram(where)
                if name == "phone" and page.evaluate(f"__explainer.hasCode({i})"):
                    try:
                        page.click("#codebtn", timeout=3000)   # a real tap: fails if the button is hidden or covered
                    except Exception:
                        fails.append(f"{name} {where}: the Show the code button cannot be tapped")
                    page.wait_for_timeout(30)
                    h = page.evaluate("document.getElementById('code').getBoundingClientRect().height")
                    if h < 80:
                        fails.append(f"{name} {where}: code sheet did not open")
                    overflow(where + " (code open)")
                    if i in mids:
                        shot(f"step{i + 1:02d}-code")
                    page.evaluate("__explainer.closeCode()")
                if i in mids:
                    shot(f"step{i + 1:02d}")

            # map
            page.goto(base + "?v=map#map")
            page.evaluate("__explainer.ready")
            page.wait_for_timeout(200)
            overflow("map")
            diagram("map")
            shot("map")
            node = page.query_selector(".map .node")
            if node:
                node.click()
                page.wait_for_timeout(150)
                overflow("map, box tapped")
                shot("map-tapped")

            # narration
            if narrated:
                page.goto(base + "?v=watch#watch")
                page.evaluate("__explainer.ready")
                try:
                    page.wait_for_function("document.getElementById('au').readyState >= 1", timeout=8000)
                except Exception:
                    fails.append(f"{name}: audio did not load")
                d = page.evaluate("document.getElementById('au').duration")
                want = page.evaluate("__explainer.duration")   # the timeline the page actually uses
                if not isinstance(d, (int, float)) or d != d or d == float("inf"):
                    fails.append(f"{name}: audio duration is {d!r}, not a number")
                elif not isinstance(want, (int, float)) or abs(d - want) > 0.5:
                    fails.append(f"{name}: audio is {d:.2f}s but the page's timeline is {want}s")
                elif abs(want - info["duration"]) > 0.01:
                    fails.append(f"{name}: the page's timeline ({want}s) is not the build's ({info['duration']}s); rebuild")
                page.click("#play")
                page.wait_for_timeout(1500)
                t = page.evaluate("document.getElementById('au').currentTime")
                if not t or t < 0.5:
                    fails.append(f"{name}: audio did not play (position {t})")
                page.evaluate("document.getElementById('au').pause()")
                shot("watch")
            if errors:
                fails += [f"{name}: console: {e}" for e in dict.fromkeys(errors)]
            notes.append(f"{name}: {n} steps checked; diagram direction at last step {page.evaluate('__explainer.state().dir')}")
            ctx.close()
        browser.close()
    srv.shutdown()

    for x in notes:
        print(x)
    print(f"{len(taken)} screenshots in {shots}: look at each one")
    if fails:
        print(f"FAILED {len(fails)} check(s):")
        for f in fails:
            print("  -", f)
        raise SystemExit(1)
    (folder / "checks.json").write_text(json.dumps({"page_sha256": info["page_sha256"], "render": "pass"}))
    print("all render checks passed")


if __name__ == "__main__":
    main()
