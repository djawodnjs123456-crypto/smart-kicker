#!/usr/bin/env python3
"""SMART KICKER v85 — 🎧 곡 선택 하이라이트 미리듣기 '1초'로 단축 (v84 의 2초 → 1초)
---------------------------------------------------------------------
사용자 요청(v84): "곡선택을 하기위해 돌리다가 2초이상 멈추면 그 앨범의 하이라이트가 흘러나오게"
사용자 요청(v85): 멈추는 시간을 1초로 줄여 달라.

A. 문법(esprima) · 버전(Patch 1.0.85 · ?v=85 · sw.js smartkick-v85) · 2초 표기 잔재 없음
B. 구현 확인 — DWELL_MS 1000 · PLAY 15000ms · PREVIEW_VOL 0.32 · 배지 title '1초'
C. 게임 규칙 단위 테스트 (tests/index.html) — 하이라이트 시작점 단위 테스트 포함
D. 전광판 데스크톱(1366×768)
   D1. 곡 선택에 들어가면 600ms 까지 조용함 → 약 1.0~1.3초에 미리듣기 시작 (2초보다 빠름)
   D2. 그 곡 하이라이트(previewStartSec 21초) · 볼륨 0.32 · 🎧 미리듣기 배지
   D3. 곡을 넘기면 즉시 멈추고 1초를 다시 셈 → 1.0~1.3초 뒤 새 곡 하이라이트(62초)
   D4. 난이도를 누르면 다시 1초를 셈 (바로 나지 않음)
   D5. ▶ 게임 시작 → 즉시 미리듣기 끔 · 볼륨 1.0 회복 → 경기 중 실제 음악 volume 1.0
   D6. ← 메인 → 홈 · 미리듣기 끔 · 볼륨 1.0
   D7. 기본 비트(합성 데모) 곡도 1초 뒤 작게 재생 (Web Audio · 볼륨 1/3)
   D8. v83 회귀 — 경기 중 곡 선택을 열면 600ms 까지 노래가 새지 않음
   D9. JS 오류 0 · 가로 넘침 0 · 캡처
E. 전광판 폰(390×844) — 1초 미리듣기 · 배지가 표지 안 · 넘침 0 · 캡처

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v85-preview-1s.py
"""
import http.server
import json
import os
import re
import socketserver
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8885
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v85-preview-1s.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v85-preview-1s-mobile.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"

PREVIEW_START = {"basic": 0, "fast": 0, "kpop": 42, "arrest": 62, "musthavelove": 21}

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 74 + "\n" + t + "\n" + "=" * 74)


class Limited:
    """Range 응답용 파일 리더 (브라우저가 mp3 를 seek 할 수 있게 — GitHub Pages 와 같은 동작)"""

    def __init__(self, f, n):
        self.f, self.n = f, n

    def read(self, amt=-1):
        if self.n <= 0:
            return b""
        if amt is None or amt < 0:
            amt = self.n
        data = self.f.read(min(amt, self.n))
        self.n -= len(data)
        return data

    def close(self):
        self.f.close()


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WS, **kw)

    def send_head(self):
        path = self.translate_path(self.path)
        if not os.path.isfile(path):
            return super().send_head()
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", "").strip())
        if not m:
            return super().send_head()
        size = os.path.getsize(path)
        start = int(m.group(1)) if m.group(1) else 0
        end = int(m.group(2)) if m.group(2) else size - 1
        end = min(end, size - 1)
        if start > end or start >= size:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        return Limited(f, end - start + 1)


class Srv(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve():
    srv = Srv(("127.0.0.1", PORT), QuietHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


# ------------------------------------------------------------------ A
def syntax_check():
    section("A. 문법 · 버전 · 서비스워커")
    for name in ("index.html", "sensor.html", "rhythm-maker.html"):
        html = read(name)
        blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
        ok = True
        for i, b in enumerate(blocks):
            try:
                esprima.parseScript(b)
            except Exception as e:
                ok = False
                print(f"   {name} script[{i}] 오류: {e}")
        check(f"{name} 인라인 스크립트 {len(blocks)}개 문법 통과", ok and len(blocks) > 0)
    for f in ("js/core.js", "js/sfx.js", "js/sensor-core.js", "js/owner-gate.js", "sw.js",
              "tests/test-game-logic.js"):
        try:
            esprima.parseScript(read(f))
            check(f"{f} 문법 통과", True)
        except Exception as e:
            check(f"{f} 문법 통과", False, str(e))

    sw, idx, sen, mk = read("sw.js"), read("index.html"), read("sensor.html"), read("rhythm-maker.html")
    check("sw.js CACHE = smartkick-v85", "'smartkick-v85'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=85", all(f"./js/{n}.js?v=85" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.85", "Patch 1.0.85" in idx)
    check("index.html js ?v=85", all(f"js/{n}.js?v=85" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.85", "Patch 1.0.85" in sen)
    check("sensor.html js ?v=85", "js/core.js?v=85" in sen and "js/sensor-core.js?v=85" in sen)
    check("rhythm-maker.html owner-gate ?v=85", "js/owner-gate.js?v=85" in mk)
    check("v84 표기 남음 없음", not any("?v=84" in t or "Patch 1.0.84" in t or "smartkick-v84" in t
                                        for t in (idx, sen, mk, sw)))


# ------------------------------------------------------------------ B
def implementation_check():
    section("B. 구현 확인 — 1초 멈춤 · 15초 · 볼륨 · 배지")
    core, idx = read("js/core.js"), read("index.html")

    check("index.html DWELL_MS = 1000 (1초)", "var DWELL_MS = 1000;" in idx,
          re.search(r"var DWELL_MS = \d+;", idx).group(0) if re.search(r"var DWELL_MS = \d+;", idx) else "없음")
    check("index.html 에 2초(2000ms) 대기 값이 남아 있지 않음", "var DWELL_MS = 2000;" not in idx)
    check("index.html 하이라이트 15초", "var PLAY_MS = 15000;" in idx)
    check("index.html 미리듣기 볼륨 0.32 (게임의 1/3)", "var PREVIEW_VOL = 0.32;" in idx)
    check("index.html 1초 타이머(setTimeout … DWELL_MS)", "}, DWELL_MS);" in idx)
    check("배지 tooltip 이 '1초 멈추면'", 'title="1초 멈추면 이 곡의 하이라이트를 작게 들려줘요"' in idx)
    check("미리듣기 주석에 '1초 멈추면' 반영", "🎧 곡 선택 미리듣기 (v85 — 1초 멈추면 하이라이트" in idx)
    check("core.js 주석도 1초", "'1초 멈추면 하이라이트'" in core and "'2초 멈추면 하이라이트'" not in core)

    # 하이라이트 시작점(곡별) — v84 그대로
    check("core.js RHYTHM_PREVIEW_SEC 표",
          "var RHYTHM_PREVIEW_SEC = { basic: 0, fast: 0, kpop: 42, arrest: 62, musthavelove: 21 };" in core)
    for tid, sec in PREVIEW_START.items():
        m = re.search(r"id: '%s',[^}]*?previewStartSec: (\d+)" % tid, core, re.S)
        check(f"core.js {tid} previewStartSec = {sec}", bool(m) and int(m.group(1)) == sec,
              m.group(1) if m else "없음")

    # 화면 훅 (v84 그대로)
    for label, needle in [
        ("rhythmSelectOpen 이 RhythmPreview.arm()", "RhythmPreview.arm();"),
        ("rhythmSelectClose 가 RhythmPreview.stop()", "RhythmPreview.stop();"),
        ("곡 넘김(rhythmSelectStep)이 다시 셈", "RhythmPreview.arm();"),
    ]:
        check(f"index.html {label}", needle in idx)
    check("곡 선택 화면 pointerdown 이 touch()", "$('#rhythmSelect').addEventListener('pointerdown', function () { RhythmPreview.touch(); }" in idx)
    check("배지 🎧 미리듣기", 'id="rselPreview"' in idx and "🎧" in idx)


# ------------------------------------------------------------------ helpers
def open_page(browser, w=1366, h=768, mobile=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"{BASE}/smart-kicker/index.html", wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=20000)
    return ctx, page, errs


def pv(page):
    return page.evaluate("() => SK.rhythm.select.preview.state()")


def playing_now(page):
    return page.evaluate("() => { const s = SK.rhythm.select.preview.state(); return !!(s.playing && s.paused === false); }")


def waiting_playing(page, timeout=6000):
    page.wait_for_function(
        "() => { const s = SK.rhythm.select.preview.state(); return !!(s.playing && s.paused === false); }",
        timeout=timeout)


def waiting_armed_play(page, timeout=6000):
    """타이머가 끝나 '미리듣기 재생'으로 넘어갈 때까지 (아직 소리는 준비 중일 수 있음)"""
    page.wait_for_function(
        "() => { const s = SK.rhythm.select.preview.state(); return s.playing === true; }",
        timeout=timeout)


def mark(page):
    page.evaluate("() => { window.__t0 = performance.now(); }")


def elapsed(page):
    return page.evaluate("() => performance.now() - window.__t0")


def open_select(page, track=None):
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(120)
    mark(page)
    page.evaluate("() => SK.rhythm.start({ select: true })")
    page.wait_for_timeout(120)
    if track:
        page.evaluate("(id) => SK.rhythm.select.pick(id)", track)
        page.wait_for_timeout(80)


def no_overflow(page):
    return page.evaluate("""() => {
        const d = document.documentElement;
        return { sw: d.scrollWidth, cw: d.clientWidth,
                 wide: Array.from(document.querySelectorAll('body *')).filter(el => {
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.right > d.clientWidth + 1.5;
                 }).slice(0, 4).map(el => el.id || el.className || el.tagName) };
    }""")


def badge_box(page):
    return page.evaluate("""() => {
        const el = document.querySelector('#rselPreview'), cover = document.querySelector('#rselCoverBtn');
        if (!el || !cover) return null;
        const r = el.getBoundingClientRect(), c = cover.getBoundingClientRect();
        const em = el.querySelector('em');
        return { on: el.classList.contains('on'), display: getComputedStyle(el).display,
                 opacity: Number(getComputedStyle(el).opacity),
                 w: r.width, h: r.height, top: r.top, left: r.left, right: r.right, bottom: r.bottom,
                 coverTop: c.top, coverLeft: c.left, coverRight: c.right, coverBottom: c.bottom,
                 coverW: c.width, em: em ? getComputedStyle(em).display : null,
                 text: (el.textContent || '').trim() };
    }""")


# ------------------------------------------------------------------ D
def desktop(browser):
    section("D. 전광판 데스크톱(1366×768) — 1초 멈추면 하이라이트 미리듣기")
    ctx, page, errs = open_page(browser)

    # ---- D1. 들어가면 600ms 까지 조용하고, 약 1초 뒤 시작 (v84 2초보다 빠름)
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(120)
    mark(page)
    page.evaluate("() => SK.rhythm.start({ select: true })")
    page.wait_for_timeout(150)
    s0 = pv(page)
    print("   · 곡 선택 진입 150ms: " + json.dumps(s0, ensure_ascii=False))
    check("D1 곡 선택 화면이 열림", s0["selectOpen"] and page.evaluate("() => SK.rhythm.select.showing()"))
    check("D1 1초 타이머가 걸려 있음", s0["armed"] is True)
    check("D1 진입 직후 조용함 (paused)", s0["paused"] is True, json.dumps(s0, ensure_ascii=False))
    check("D1 진입 직후 볼륨은 게임 그대로 1.0", abs((s0["volume"] or 0) - 1.0) < 0.01, str(s0["volume"]))
    check("D1 진입 직후 배지 없음", s0["badge"] is False)
    check("D1 state.dwellMs = 1000", s0["dwellMs"] == 1000, str(s0["dwellMs"]))
    page.wait_for_timeout(300)            # ~450ms
    s06 = pv(page)
    check("D1 450ms 까지 여전히 조용함 (600ms 이전)", s06["paused"] is True and not s06["playing"],
          json.dumps(s06, ensure_ascii=False))
    page.wait_for_timeout(150)            # ~600ms
    s06b = pv(page)
    check("D1 600ms 까지 여전히 조용함", s06b["paused"] is True and not s06b["playing"],
          json.dumps(s06b, ensure_ascii=False))
    check("D1 600ms 까지 배지도 없음", s06b["badge"] is False)
    waiting_armed_play(page)
    t_play = elapsed(page)
    s1 = pv(page)
    print(f"   · 진입 → 미리듣기 시작 {t_play:.0f}ms: " + json.dumps(s1, ensure_ascii=False))
    check("D1 약 1.0~1.5초에 미리듣기 시작", 950 <= t_play <= 1500, f"{t_play:.0f}ms")
    check("D1 v84 의 2초보다 확실히 빠름 (< 1.7초)", t_play < 1700, f"{t_play:.0f}ms")
    check("D1 재생 상태 playing", s1["playing"] is True, json.dumps(s1, ensure_ascii=False))
    # 진입 기본 곡은 합성 데모(기본 비트) — 요소 볼륨 대신 게인 1/3 로 예약 재생합니다
    check("D1 첫 곡은 합성 데모로 재생(engine=demo · 예약된 박자 있음)",
          s1["engine"] == "demo" and s1["sources"] > 0, json.dumps(s1, ensure_ascii=False))
    check("D1 🎧 미리듣기 배지가 뜸", s1["badge"] is True)

    # ---- D2. 곡을 고르면 그 곡 하이라이트가 1초 뒤
    page.evaluate("() => SK.rhythm.select.pick('musthavelove')")
    page.evaluate("() => { window.__t0 = performance.now(); SK.rhythm.select.preview.arm(); }")
    page.wait_for_timeout(500)
    s2a = pv(page)
    check("D2 곡을 고르면 500ms 까지 조용함", s2a["paused"] is True and not s2a["playing"],
          json.dumps(s2a, ensure_ascii=False))
    waiting_playing(page)
    t2 = elapsed(page)
    print(f"   · 곡 고름 → 재생 {t2:.0f}ms")
    s2 = pv(page)
    print("   · 1초 경과: " + json.dumps(s2, ensure_ascii=False))
    check("D2 약 1.0~1.4초에 재생 시작 (소리까지)", 950 <= t2 <= 1500, f"{t2:.0f}ms")
    check("D2 미리듣기 트랙 = 고른 곡(musthavelove)", s2["trackId"] == "musthavelove", str(s2["trackId"]))
    check("D2 하이라이트 위치(previewStartSec 21초) 부근에서 재생",
          21 <= s2["currentTime"] <= 24.5, str(s2["currentTime"]))
    check("D2 볼륨 = 0.32 (게임의 1/3)", abs((s2["volume"] or 0) - 0.32) < 0.001, str(s2["volume"]))
    check("D2 소리 나는 파일이 그 곡", "must-have-love-78s.mp3" in (s2["src"] or ""), s2["src"])
    check("D2 🎧 미리듣기 배지가 뜸", s2["badge"] is True)
    check("D2 배지 글자에 미리듣기", "미리듣기" in (s2["badgeText"] or ""), s2["badgeText"])
    page.wait_for_function("""() => {
        const el = document.querySelector('#rselPreview');
        return el && el.classList.contains('on') && Number(getComputedStyle(el).opacity) > 0.9;
    }""", timeout=3000)      # 표시가 서서히 떠오르므로 다 뜬 뒤에 잽니다
    bb = badge_box(page)
    check("D2 배지가 보임(display·opacity)", bb and bb["display"] != "none" and bb["opacity"] > 0.5,
          json.dumps(bb, ensure_ascii=False)[:220])
    check("D2 배지가 표지 안(왼쪽 위)에 있음",
          bb and bb["left"] >= bb["coverLeft"] - 1 and bb["top"] >= bb["coverTop"] - 1
          and bb["right"] <= bb["coverRight"] + 1 and bb["bottom"] <= bb["coverBottom"] + 1,
          json.dumps(bb, ensure_ascii=False)[:260])
    page.screenshot(path=SHOT)

    # ---- D3. 곡을 넘기면 즉시 멈추고 1초를 다시 셈 (musthavelove → ◀ arrest)
    page.evaluate("() => { window.__t0 = performance.now(); SK.rhythm.select.step(-1); }")
    page.wait_for_timeout(300)
    s3 = pv(page)
    print("   · 곡 넘김 300ms: " + json.dumps(s3, ensure_ascii=False))
    check("D3 곡을 넘기면 즉시 멈춤(paused)", s3["paused"] is True, json.dumps(s3, ensure_ascii=False))
    check("D3 곡을 넘기면 볼륨 1.0 복구", abs((s3["volume"] or 0) - 1.0) < 0.01, str(s3["volume"]))
    check("D3 배지도 바로 사라짐", s3["badge"] is False)
    check("D3 1초 타이머 다시 걸림", s3["armed"] is True)
    check("D3 새 곡(체포하겠어)으로 바뀜", s3["current"] == "arrest", str(s3["current"]))
    page.wait_for_timeout(300)     # ~600ms
    s3b = pv(page)
    check("D3 넘긴 뒤 600ms 까지 조용함", s3b["paused"] is True and not s3b["playing"],
          json.dumps(s3b, ensure_ascii=False))
    waiting_playing(page)
    t3 = elapsed(page)
    print(f"   · 곡 넘김 → 재생 {t3:.0f}ms")
    s3c = pv(page)
    check("D3 약 1.0~1.4초에 새 곡 재생", 950 <= t3 <= 1500, f"{t3:.0f}ms")
    check("D3 새 곡(체포하겠어) 하이라이트", s3c["playing"] is True and s3c["trackId"] == "arrest",
          json.dumps(s3c, ensure_ascii=False))
    check("D3 새 곡 하이라이트 위치(62초) 부근", 62 <= s3c["currentTime"] <= 65.5, str(s3c["currentTime"]))
    check("D3 새 곡 파일", "arrest-83s.mp3" in (s3c["src"] or ""), s3c["src"])
    check("D3 새 곡도 볼륨 0.32", abs((s3c["volume"] or 0) - 0.32) < 0.001, str(s3c["volume"]))

    # ---- D4. 난이도를 누르면 다시 1초를 셈
    page.evaluate("() => { window.__t0 = performance.now(); }")
    page.click('#rselDiff [data-lanes="3"]')
    page.wait_for_timeout(250)
    s4 = pv(page)
    check("D4 난이도를 누르면 미리듣기 끊김", s4["paused"] is True or s4["playing"] is False,
          json.dumps(s4, ensure_ascii=False))
    check("D4 난이도를 누르면 1초를 다시 셈", s4["armed"] is True and s4["playing"] is False)
    page.wait_for_timeout(300)     # ~550ms
    check("D4 난이도 누른 뒤 550ms 까지 조용함", playing_now(page) is False, json.dumps(pv(page), ensure_ascii=False))
    waiting_playing(page)
    t4 = elapsed(page)
    print(f"   · 난이도 → 재생 {t4:.0f}ms")
    check("D4 난이도 뒤에도 약 1.0~1.4초에 재생", 950 <= t4 <= 1500, f"{t4:.0f}ms")
    page.evaluate("() => SK.rhythm.select.lanes(2)")
    page.wait_for_timeout(120)

    # ---- D5. ▶ 게임 시작 → 즉시 끄고 볼륨 1.0, 경기 음악은 1.0
    if not playing_now(page):
        page.evaluate("() => SK.rhythm.select.preview.arm()")
        waiting_playing(page)
    before = pv(page)
    check("D5 시작 전 미리듣기 재생 중", before["playing"] is True and before["paused"] is False,
          json.dumps(before, ensure_ascii=False))
    page.click("#rselStart")
    page.wait_for_timeout(260)
    s5 = pv(page)
    print("   · ▶ 게임 시작 260ms: " + json.dumps(s5, ensure_ascii=False))
    check("D5 게임 시작하면 곡 선택이 닫힘", s5["selectOpen"] is False and not page.evaluate("() => SK.rhythm.select.showing()"))
    check("D5 게임 시작하면 미리듣기 즉시 정지", s5["paused"] is True, json.dumps(s5, ensure_ascii=False))
    check("D5 볼륨 1.0 회복", abs((s5["volume"] or 0) - 1.0) < 0.01, str(s5["volume"]))
    check("D5 배지 사라짐", s5["badge"] is False)
    check("D5 미리듣기 토큰 정리(previewOn 없음)",
          page.evaluate("() => SK.rhythm.audio.debug().previewOn") == "")
    page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=15000)
    page.wait_for_timeout(900)
    dbg = page.evaluate("() => SK.rhythm.audio.debug()")
    print("   · 경기 중 오디오: " + json.dumps(dbg, ensure_ascii=False))
    check("D5 경기 중 음악이 재생됨", dbg["paused"] is False, json.dumps(dbg, ensure_ascii=False))
    check("D5 경기 중 볼륨은 1.0 (미리듣기 0.32 아님)", abs((dbg["volume"] or 0) - 1.0) < 0.01, str(dbg["volume"]))
    check("D5 경기 중에도 미리듣기 토큰 정리 상태", dbg["previewOn"] == "", str(dbg["previewOn"]))

    # ---- D8. v83 회귀 — 경기 중 곡 선택을 열면 노래가 새지 않음 (1초 전)
    page.evaluate("() => { window.__t0 = performance.now(); SK.rhythm.select.open(); }")
    page.wait_for_timeout(250)
    s8a = pv(page)
    check("D8 경기 중 곡 선택을 열면 즉시 조용함", s8a["paused"] is True and s8a["selectOpen"] is True,
          json.dumps(s8a, ensure_ascii=False))
    check("D8 볼륨 1.0", abs((s8a["volume"] or 0) - 1.0) < 0.01, str(s8a["volume"]))
    page.wait_for_timeout(350)      # ~600ms
    s8b = pv(page)
    check("D8 600ms 까지 노래가 새지 않음 (1초 전)", s8b["paused"] is True and not s8b["playing"],
          json.dumps(s8b, ensure_ascii=False))

    # ---- D6. ← 메인 → 홈
    if not playing_now(page):
        waiting_playing(page)
    s6pre = pv(page)
    check("D6 ← 메인 전 미리듣기 재생 중", s6pre["playing"] is True, json.dumps(s6pre, ensure_ascii=False))
    page.click("#rselHome")
    page.wait_for_timeout(300)
    s6 = pv(page)
    print("   · ← 메인 300ms: " + json.dumps(s6, ensure_ascii=False))
    check("D6 메인으로 나가면 곡 선택 닫힘", s6["selectOpen"] is False)
    check("D6 메인으로 나가면 미리듣기 정지", s6["paused"] is True, json.dumps(s6, ensure_ascii=False))
    check("D6 볼륨 1.0 복구", abs((s6["volume"] or 0) - 1.0) < 0.01, str(s6["volume"]))
    check("D6 배지 없음", s6["badge"] is False)

    # ---- D7. 기본 비트(합성 데모) 도 1초 뒤 작게 들려줌
    open_select(page, "basic")
    d7a = pv(page)
    check("D7 기본 비트 진입 직후 조용함", d7a["paused"] is True and d7a["sources"] == 0,
          json.dumps(d7a, ensure_ascii=False))
    page.wait_for_timeout(500)
    check("D7 기본 비트 500ms 까지 조용함", pv(page)["playing"] is False, json.dumps(pv(page), ensure_ascii=False))
    page.evaluate("() => { window.__t0 = performance.now(); SK.rhythm.select.preview.arm(); }")
    waiting_armed_play(page)
    t7 = elapsed(page)
    d7 = pv(page)
    print(f"   · 기본 비트 → 재생 {t7:.0f}ms: " + json.dumps(d7, ensure_ascii=False))
    check("D7 기본 비트도 약 1초 뒤 미리듣기", 950 <= t7 <= 1400, f"{t7:.0f}ms")
    check("D7 기본 비트 미리듣기 = 합성 데모", d7["playing"] is True and d7["engine"] == "demo",
          json.dumps(d7, ensure_ascii=False))
    check("D7 합성 데모는 예약된 소리(박자)가 있음", d7["sources"] > 0, str(d7["sources"]))
    check("D7 기본 비트는 0초부터", d7["trackId"] == "basic", str(d7["trackId"]))
    # 합성 데모는 Web Audio gain(PREVIEW_VOL)으로 작게 — #rhythmAudioEl 볼륨은 건드리지 않습니다
    check("D7 합성 데모도 작게(예약 박자 64개 · 볼륨 1.0 그대로 = 게임 소리 안 줄임)",
          d7["sources"] >= 40 and abs((d7["volume"] or 0) - 1.0) < 0.01, json.dumps(d7, ensure_ascii=False))

    # 곡을 넘겨 데모 → 실음원으로 바뀌어도 데모 소리는 정리
    page.evaluate("() => SK.rhythm.select.pick('kpop')")
    page.wait_for_timeout(260)
    d7b = pv(page)
    check("D7 데모 → 실음원으로 넘기면 데모 소리도 정리", d7b["sources"] == 0 and d7b["paused"] is True,
          json.dumps(d7b, ensure_ascii=False))

    # ---- D9. 오류·넘침
    ov = no_overflow(page)
    check("D9 가로 넘침 0 (1366×768)", ov["sw"] <= ov["cw"] and not ov["wide"], json.dumps(ov, ensure_ascii=False)[:200])
    check("D9 JS 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ E
def mobile(browser):
    section("E. 전광판 폰(390×844)")
    ctx, page, errs = open_page(browser, 390, 844, mobile=True)
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(120)
    mark(page)
    page.evaluate("() => { SK.rhythm.start({ select: true }); SK.rhythm.select.pick('kpop'); }")
    page.wait_for_timeout(500)
    sm0 = pv(page)
    check("E 폰에서도 500ms 까지 조용함", sm0["paused"] is True and not sm0["playing"],
          json.dumps(sm0, ensure_ascii=False))
    waiting_playing(page)
    tm = elapsed(page)
    sm = pv(page)
    print(f"   · 폰 곡 고름 → 재생 {tm:.0f}ms: " + json.dumps(sm, ensure_ascii=False))
    check("E 폰에서도 약 1.0~1.5초에 미리듣기", 950 <= tm <= 1500, f"{tm:.0f}ms")
    check("E 폰 하이라이트 위치(42초) 부근", 42 <= sm["currentTime"] <= 46, str(sm["currentTime"]))
    check("E 폰 볼륨 0.32", abs((sm["volume"] or 0) - 0.32) < 0.001, str(sm["volume"]))
    page.wait_for_function("""() => {
        const el = document.querySelector('#rselPreview');
        return el && el.classList.contains('on') && Number(getComputedStyle(el).opacity) > 0.9;
    }""", timeout=3000)      # 표시가 다 뜬 뒤에 잽니다
    bb = badge_box(page)
    print("   · 폰 배지: " + json.dumps(bb, ensure_ascii=False))
    check("E 폰 배지가 표지 안에 있음",
          bb and bb["on"] and bb["left"] >= bb["coverLeft"] - 1 and bb["right"] <= bb["coverRight"] + 1,
          json.dumps(bb, ensure_ascii=False)[:260])
    check("E 폰에서는 배지 글자를 숨겨 별점과 겹치지 않음", bb and bb["em"] == "none", str(bb and bb["em"]))
    check("E 폰 배지가 표지를 가리지 않음(폭 ≤ 표지 절반)", bb and bb["w"] <= bb["coverW"] * 0.5,
          f"{bb['w']:.0f} / {bb['coverW']:.0f}")
    ov = no_overflow(page)
    check("E 가로 넘침 0 (390×844)", ov["sw"] <= ov["cw"] and not ov["wide"], json.dumps(ov, ensure_ascii=False)[:200])
    page.screenshot(path=SHOT_MOBILE)
    page.click("#rselStart")
    page.wait_for_timeout(280)
    s5 = pv(page)
    check("E 폰 ▶ 게임 시작 → 미리듣기 정지 · 볼륨 1.0",
          s5["paused"] is True and abs((s5["volume"] or 0) - 1.0) < 0.01 and not s5["selectOpen"],
          json.dumps(s5, ensure_ascii=False))
    check("E 폰 JS 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ C
def unit_tests(browser):
    section("C. 게임 규칙 단위 테스트 (tests/index.html)")
    ctx = browser.new_context(viewport={"width": 900, "height": 900})
    tp = ctx.new_page()
    terrs = []
    tp.on("pageerror", lambda e: terrs.append(str(e)))
    tp.on("console", lambda m: terrs.append("console: " + m.text) if m.type == "error" else None)
    tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
    tp.wait_for_function("() => window.__TEST_DONE === true", timeout=120000)
    summ = tp.evaluate("() => window.__TEST_SUMMARY")
    names = tp.evaluate("() => (window.__TEST_RESULTS || []).reduce((a, s) => a.concat((s.results || []).map(r => r.name)), [])")
    print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
    check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:800])
    check("단위 테스트 800개 이상", summ and summ["total"] >= 800, str(summ and summ["total"]))
    prev = [n for n in (names or []) if n.startswith("미리듣기:")]
    print(f"   · 미리듣기 단위 테스트 {len(prev)}개: " + " | ".join(prev[:6]))
    check("미리듣기 단위 테스트 15개 이상", len(prev) >= 15, str(len(prev)))
    check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
    ctx.close()


def main():
    serve()
    syntax_check()
    implementation_check()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])
        unit_tests(browser)
        desktop(browser)
        mobile(browser)
        browser.close()

    ok = sum(1 for r in results if r[1])
    bad = [r for r in results if not r[1]]
    print("\n" + "=" * 74)
    print(f"[verify-v85] {ok}/{len(results)} 통과" + (f" · 실패 {len(bad)}" if bad else ""))
    for r in bad:
        print("  ✗ " + r[0] + (f"  << {r[2]}" if r[2] else ""))
    print("  · 캡처: " + SHOT)
    print("  · 캡처: " + SHOT_MOBILE)
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
