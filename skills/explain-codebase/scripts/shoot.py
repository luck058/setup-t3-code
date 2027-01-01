"""Render the built page the way claude.ai will, check it, and take screenshots.

    python shoot.py FOLDER        (FOLDER holds out/ and build.json)

Serves out/ on 127.0.0.1 with the artifact viewer's content security policy, opens
it in Chromium at laptop (1280x860) and phone (390x844) size, and visits every
step and the map. Fails (exit 1) on: a console error or blocked load, a page
wider than the screen, diagram labels or boxes on top of each other, diagram
text too small to read or spilling out of its box (also checked with the web font
blocked, so the fallback font is used), a highlighted box scrolled out of sight,
an empty line under the drawing on a step that highlights something, a phone code
sheet that does not open, full screen that does not open, enlarge the diagram,
keep every step readable (on the phone also held sideways) or close, a "Full
screen" button or the explanation of a tapped map box out of sight, a view
opened from the map scrolled past its drawing, or (narrated) audio that does not
load, does not play, or differs from the timeline by more than 0.5 s, a wrong
speed label, a space bar that does not play, or full-screen controls that do not
hide while it plays and come back with a tap. Screenshots go to FOLDER/shots/:
one full-size per chapter and size, full screen (*full*.png), contact sheets of
every step (*-sheet*.png), and on the phone every code step with its code open
(phone-code-sheet*.png). Look at every one.
"""

from __future__ import annotations

import functools
import http.server
import json
import math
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
SIDEWAYS = [{"width": 844, "height": 390}, {"width": 667, "height": 375}]   # a phone and a small one, turned
REDRAW = 250       # ms: the page redraws 120 ms after the diagram's box changes size


def merged(fails: list[tuple[str, str, int | None]]) -> list[str]:
    """One line per (size, problem): "laptop steps 3-45 (43 steps): ..."."""
    groups: dict[tuple[str, str], list[int | None]] = {}
    for size, msg, step in fails:
        groups.setdefault((size, msg), []).append(step)
    out = []
    for (size, msg), at in groups.items():
        nums = sorted({a for a in at if a is not None})
        if not nums:
            out.append(f"{size}: {msg}")
            continue
        runs, start = [], nums[0]
        for a, b in zip(nums, nums[1:] + [None]):
            if b != a + 1:
                runs.append(f"{start}" if start == a else f"{start}-{a}")
                start = b
        where = ("step " if len(nums) == 1 else "steps ") + ", ".join(runs) + (f" ({len(nums)} steps)" if len(nums) > 2 else "")
        out.append(f"{size} {where}: {msg}")
    return out


def sheets(browser, name: str, thumbs: list[tuple[int, bytes]], shots: Path, big: bool = False) -> list[str]:
    """Every step on contact sheets, 12 to a sheet, so every step gets looked at. Code
    sheets (big) are 4 to a row at a size where the code can be read."""
    import base64
    cols, w = (3, 420) if name == "laptop" else (4, 390) if big else (6, 200)
    out = []
    page = browser.new_page(viewport={"width": cols * (w + 8) + 8, "height": 400})
    for k in range(0, len(thumbs), 12):
        cells = "".join(
            f'<figure><img src="data:image/png;base64,{base64.b64encode(png).decode()}"><figcaption>step {i}</figcaption></figure>'
            for i, png in thumbs[k:k + 12])
        page.set_content(f"""<style>body{{margin:0;padding:4px;background:#888;display:grid;
            grid-template-columns:repeat({cols},{w}px);gap:8px;font:600 15px system-ui}}
            figure{{margin:0;position:relative}}img{{width:{w}px;display:block;border:1px solid #333}}
            figcaption{{position:absolute;top:4px;left:4px;background:#ffe600;padding:1px 6px}}</style>{cells}""")
        path = shots / f"{name}-sheet{k // 12 + 1}.png"
        page.screenshot(path=str(path), full_page=True)
        out.append(str(path))
    page.close()
    return out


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
    fails: list[tuple[str, str, int | None]] = []   # (size, problem, step or None)
    notes: list[str] = []
    taken: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        for name, vp in SIZES.items():
            ctx = browser.new_context(viewport=vp, device_scale_factor=2 if name == "phone" else 1,
                                      reduced_motion="reduce", has_touch=True)
            page = ctx.new_page()
            errors: list[str] = []
            page.on("console", lambda m: m.type == "error" and errors.append(m.text))
            page.on("pageerror", lambda e: errors.append(str(e)))
            if name == "phone":   # an iPhone has no full screen for a page: only the page's own is left
                page.add_init_script("delete Element.prototype.requestFullscreen")
            page.add_init_script("addEventListener('securitypolicyviolation', e => console.error('CSP blocked ' + e.blockedURI + ' (' + e.violatedDirective + ')'))")

            def shot(tag: str) -> None:
                path = shots / f"{name}-{tag}.png"
                page.screenshot(path=str(path))
                taken.append(str(path))

            def fail(msg: str, step: int | None = None, where: str = "") -> None:
                fails.append((name, f"{where}: {msg}" if where else msg, step))

            def overflow(step: int | None = None, where: str = "") -> None:
                sw = page.evaluate("document.documentElement.scrollWidth")
                if sw > vp["width"]:
                    fail(f"page is {sw}px wide on a {vp['width']}px screen", step, where)

            def in_sight(step: int | None = None, where: str = "") -> None:
                mf = page.evaluate("__explainer.minFont()")
                if mf is not None and mf < MIN_FONT:
                    fail(f"diagram text is {math.floor(mf * 100) / 100:.2f}px tall on screen, under the {MIN_FONT:.1f}px minimum; "
                         "use fewer boxes, fewer labelled arrows in a row, or shorter labels in this diagram", step, where)
                off = page.evaluate("__explainer.offscreen()")
                if off:
                    fail(f"the highlighted {off} is outside the visible diagram; "
                         "focus fewer things, or put the step's main subject first in focus", step, where)

            def diagram(step: int | None = None, where: str = "") -> None:
                ov = page.evaluate("__explainer.overlaps()")
                if ov:
                    fail(f"overlapping: {'; '.join(ov[:4])}{' …' if len(ov) > 4 else ''}", step, where)
                in_sight(step, where)
                spill = page.evaluate("__explainer.textOverflow()")
                if spill:
                    fail(f"text spills out of its box: {'; '.join(spill[:3])}{' …' if len(spill) > 3 else ''}", step, where)

            def view() -> dict:
                return page.evaluate("""() => {
                    const seen = q => document.querySelector(q).checkVisibility({visibilityProperty: true, opacityProperty: true}), b = document.getElementById('board');
                    return {others: seen('header') || seen('.right'), kept: ['#board svg', '#fullb', '#ctl'].every(seen),
                            step: __explainer.state().idx, w: b.clientWidth, h: b.clientHeight}}""")

            def tap(on: str) -> None:
                box = page.locator(on).bounding_box()   # a bare tap at that spot, whatever is on top there
                page.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                page.wait_for_timeout(100)

            def on_screen(q: str) -> bool:
                return page.evaluate("""q => {
                    const r = document.querySelector(q).getBoundingClientRect(), m = document.getElementById('main').getBoundingClientRect();
                    return r.height > 0 && r.top >= m.top - 1 && r.bottom <= m.bottom + 1}""", q)

            def open_full(where: str) -> None:
                before = view()
                page.click("#fullb", timeout=3000)
                page.wait_for_timeout(REDRAW)
                v = view()
                if v["others"] or not v["kept"] or v["step"] != before["step"] or v["w"] * v["h"] <= before["w"] * before["h"]:
                    fail(f"full screen did not open on the same step with a larger diagram: {before} to {v}", where=where)
                tap("#keyb")
                key = page.locator("#key").bounding_box()
                if not key or key["y"] < 0 or key["y"] + key["height"] > page.viewport_size["height"]:
                    fail(f"Key to the arrows does not open on the screen: {key}", where=where)
                tap("#keyb")

            # cover
            page.goto(base + "?v=cover")
            page.evaluate("__explainer.ready")
            page.wait_for_timeout(300)
            shot("0-cover")
            overflow(where="cover")

            thumbs: list[tuple[int, bytes]] = []
            code_thumbs: list[tuple[int, bytes]] = []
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
                overflow(i + 1)
                diagram(i + 1)
                if page.evaluate(f"__explainer.focused({i})") and not page.evaluate("__explainer.nowText()"):
                    fail("the line under the drawing is empty on a step that highlights something", i + 1)
                if name == "phone" and page.evaluate(f"__explainer.hasCode({i})"):
                    try:
                        page.click("#codebtn", timeout=3000)   # a real tap: fails if the button is hidden or covered
                    except Exception:
                        fail("the Show the code button cannot be tapped", i + 1)
                    page.wait_for_timeout(30)
                    h = page.evaluate("document.getElementById('code').getBoundingClientRect().height")
                    if h < 80:
                        fail("code sheet did not open", i + 1)
                    overflow(i + 1, "code open")
                    code_thumbs.append((i + 1, page.screenshot()))
                    page.evaluate("__explainer.closeCode()")
                if i in mids:
                    shot(f"step{i + 1:02d}")
                thumbs.append((i + 1, page.screenshot()))

            # full screen, every step: the same two drawings at another scale, so only what scale and scrolling change
            page.evaluate(f"__explainer.go({n // 2})")
            normal = view()
            open_full("full screen")
            for size in [vp] + (SIDEWAYS if name == "phone" else []):
                page.set_viewport_size(size)
                page.wait_for_timeout(REDRAW)
                where = f"full screen {size['width']}x{size['height']}"
                for i in range(n):
                    page.evaluate(f"__explainer.go({i})")
                    page.wait_for_timeout(REDRAW)
                    if page.evaluate("document.documentElement.scrollWidth") > size["width"]:
                        fail("page is wider than the screen", i + 1, where)
                    in_sight(i + 1, where)
                page.evaluate(f"__explainer.go({n // 2})")
                shot("full" if size == vp else f"full-{size['width']}")
            page.set_viewport_size(vp)
            page.wait_for_timeout(REDRAW)
            page.click("#fullb", timeout=3000)
            page.wait_for_timeout(REDRAW)
            if (back := view()) != normal:
                fail(f"leaving full screen did not restore the page: {normal} to {back}")

            # map
            page.goto(base + "?v=map#map")
            page.evaluate("__explainer.ready")
            page.wait_for_timeout(200)
            overflow(where="map")
            diagram(where="map")
            shot("map")
            node = page.query_selector(".map .node")
            if node:
                node.click()
                page.wait_for_timeout(150)
                overflow(where="map, box tapped")
                shot("map-tapped")
            for size in [vp] + (SIDEWAYS if name == "phone" else []):
                page.set_viewport_size(size)
                page.goto(base + f"?v=map{size['width']}#map")
                page.evaluate("__explainer.ready")
                page.wait_for_timeout(REDRAW)
                where = f"map {size['width']}x{size['height']}"
                if not on_screen("#fullb"):
                    fail("the Full screen button is out of sight when the page opens", where=where)
                if not node:
                    continue
                open_full(where)
                page.click(".map .node")   # leaves full screen, so what the box does can be read
                page.wait_for_timeout(REDRAW)
                if not view()["others"] or not page.query_selector(".map .node.hot") or not on_screen(".mp h2"):
                    fail("tapping a box in full screen does not go back to its explanation", where=where)
                page.click("#t-read")
                page.wait_for_timeout(REDRAW)
                if not on_screen("#board"):
                    fail("after reading a map box, the next view opens scrolled past its drawing", where=where)
            page.set_viewport_size(vp)

            # narration
            if narrated:
                page.goto(base + "?v=watch#watch")
                page.evaluate("__explainer.ready")
                try:
                    page.wait_for_function("document.getElementById('au').readyState >= 1", timeout=8000)
                except Exception:
                    fail(f"audio did not load")
                d = page.evaluate("document.getElementById('au').duration")
                want = page.evaluate("__explainer.duration")   # the timeline the page actually uses
                if not isinstance(d, (int, float)) or d != d or d == float("inf"):
                    fail(f"audio duration is {d!r}, not a number")
                elif not isinstance(want, (int, float)) or abs(d - want) > 0.5:
                    fail(f"audio is {d:.2f}s but the page's timeline is {want}s")
                elif abs(want - info["duration"]) > 0.01:
                    fail(f"the page's timeline ({want}s) is not the build's ({info['duration']}s); rebuild")
                page.click("#play")
                page.wait_for_timeout(1500)
                t = page.evaluate("document.getElementById('au').currentTime")
                if not t or t < 0.5:
                    fail(f"audio did not play (position {t})")
                page.evaluate("document.getElementById('au').pause()")
                shot("watch")

                # watching full screen, in a close-up if there is one, for its line at the top; slowed so it stays there.
                # The audio is loaded whole first: this server sends no byte ranges, so it cannot be moved otherwise.
                at = page.evaluate("""async () => {
                    const D = JSON.parse(document.getElementById('data').textContent), au = document.getElementById('au');
                    au.src = URL.createObjectURL(await (await fetch(au.src)).blob());
                    await new Promise(r => au.onloadedmetadata = au.onerror = r);
                    au.playbackRate = 0.25;
                    return Math.max(0, D.chapters.flatMap(c => c.steps.map(() => D.diagrams[c.diagram])).findIndex(g => g.detail_of))}""")
                page.evaluate(f"__explainer.mode('watch', {at})")
                if (speed := page.inner_text("#rate")) != "0.25×":
                    fail(f"the speed button says {speed} while the audio plays at 0.25×", where="watching")
                page.click("#fullb", timeout=3000)
                page.keyboard.press("Space")
                page.wait_for_timeout(100)
                if view()["others"] or page.evaluate("document.getElementById('au').paused"):
                    fail("the space bar does not play after a click on Full screen", where="watching")
                page.evaluate("document.getElementById('au').pause()")
                page.keyboard.press("Escape")
                page.wait_for_timeout(REDRAW)
                open_full("watching")
                tap("#keyb")
                tap("#play")
                for do, shown in [(0, True), (2600, True), (900, False), ("tap", True), ("tap", False), ("tap", True), (2600, True), (900, False)]:
                    if do == "tap":
                        tap("#play" if shown else "#board")   # a hidden Pause must not be pressed
                    else:
                        page.wait_for_timeout(do)   # the controls hide 3 s after their last use
                    v = page.evaluate("""() => {
                        const b = document.getElementById('board').getBoundingClientRect();
                        const seen = e => e.checkVisibility({visibilityProperty: true, opacityProperty: true});
                        const svg = document.querySelector('#board svg'), s = svg.getBoundingClientRect();
                        return {controls: ['#ctl', '#now', '#key', '#crumb:not([hidden])'].flatMap(q => [...document.querySelectorAll(q)]).map(seen),
                                svg: seen(svg) && s.width > 0 && Math.min(s.bottom, b.bottom) > Math.max(s.top, b.top),
                                playing: !document.getElementById('au').paused, drawing: [b.x, b.y, b.width, b.height]}}""")
                    if not v["playing"] or not v["svg"] or set(v["controls"]) != {shown} or v["drawing"] != [0, 0, vp["width"], vp["height"]]:
                        fail(f"the controls should be {'shown' if shown else 'hidden'} over a page-sized drawing after: {do if do == 'tap' else f'{do} ms'}; got {v}", where="watching, full screen")
                shot("watch-full")
                tap("#board")
                shot("watch-full-controls")
                tap("#fullb")
                if not view()["others"]:
                    fail("Exit full screen does not bring the page back", where="watching")
            if errors:
                for e in dict.fromkeys(errors):
                    fail(f"console: {e}")
            taken += sheets(browser, name, thumbs, shots)
            taken += sheets(browser, name + "-code", code_thumbs, shots, big=True)
            notes.append(f"{name}: {n} steps checked")
            ctx.close()

            # the fallback font is wider than the web font: every box's text must still fit
            ctx = browser.new_context(viewport=vp, reduced_motion="reduce")
            ctx.route("**/fonts.g*/**", lambda r: r.abort())
            page = ctx.new_page()
            page.goto(base + "?v=nofont#read")
            page.evaluate("__explainer.ready")
            for i in range(n):
                page.evaluate(f"__explainer.go({i})")
                spill = page.evaluate("__explainer.textOverflow()")
                if spill:
                    fail(f"with the web font blocked, text spills out of its box: {'; '.join(spill[:3])}", i + 1)
            ctx.close()
        browser.close()
    srv.shutdown()

    for x in notes:
        print(x)
    print(f"{len(taken)} screenshots in {shots}: look at each one")
    if fails:
        print(f"FAILED {len(merged(fails))} check(s):")
        for f in merged(fails):
            print("  -", f)
        raise SystemExit(1)
    (folder / "checks.json").write_text(json.dumps({"page_sha256": info["page_sha256"], "render": "pass"}))
    print("all render checks passed")


if __name__ == "__main__":
    main()
