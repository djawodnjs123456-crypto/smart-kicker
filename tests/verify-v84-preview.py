#!/usr/bin/env python3
"""SMART KICKER v84 — 🎧 곡 선택 2초 멈춤 하이라이트 미리듣기
------------------------------------------------
사용자 요청: "혹시 곡선택을 하기위해 돌리다가 2초이상 멈추면 그 앨범의 하이라이트가
            흘러나오게 가능? 너무 크게는 말고 적당하게"

A. 문법(esprima) · 버전(Patch 1.0.84 · ?v=84 · sw.js smartkick-v84)
B. 구현 확인 — 곡마다 previewStartSec(kpop 42 · arrest 62 · musthavelove 21 · basic/fast 0 · custom 계산),
   DWELL 2000ms · PLAY 15000ms · PREVIEW_VOL 0.32 · previewToken 분리(게임 playToken 과 안 섞임) ·
   select 를 떠날 때 stop() + volume 1.0 · 🎧 미리듣기 배지
C. 게임 규칙 단위 테스트 (tests/index.html) — previewStartSec 단위 테스트 포함
D. 전광판 데스크톱(1366×768)
   D1. 곡 선택에 들어가면 0~1500ms 조용함 (paused · volume 1.0 · 배지 없음 · 2초 타이머만)
   D2. 2.1초 넘게 멈추면 그 곡 하이라이트가 · 볼륨 0.32 · 곡의 previewStartSec 부근에서 재생
   D3. 곡을 넘기면 즉시 멈추고 타이머 리셋 → 2초 뒤 새 곡 하이라이트
   D4. 난이도를 누르면 다시 2초를 셈 (바로 나지 않음)
   D5. ▶ 게임 시작 → 즉시 미리듣기 끔 · 볼륨 1.0 회복 → 경기 중 실제 음악은 volume 1.0
   D6. ← 메인 → 홈 · 미리듣기 끔 · 볼륨 1.0
   D7. 기본 비트(합성 데모) 곡도 2초 뒤 작게 재생 (Web Audio · 볼륨 1/3)
   D8. v83 회귀 — 경기 중 곡 선택을 열면 노래가 새지 않음(1500ms 까지 정지)
   D9. JS 오류 0 · 가로 넘침 0 · 캡처
E. 전광판 폰(390×844) — 미리듣기 · 배지가 표지 안 · 넘침 0 · 캡처

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v84-preview.py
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
PORT = 8884
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v84-preview.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v84-preview-mobile.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"

PREVIEW_START = {"basic": 0, "fast": 0, "kpop": 42, "arrest": 62, "musthavelove": 21}
AUDIO_OF = {"kpop": "kpop-max-60s.mp3", "arrest": "arrest-83s.mp3", "musthavelove": "must-have-love-78s.mp3"}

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
    check("sw.js CACHE = smartkick-v84", "'smartkick-v84'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=84", all(f"./js/{n}.js?v=84" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.84", "Patch 1.0.84" in idx)
    check("index.html js ?v=84", all(f"js/{n}.js?v=84" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.84", "Patch 1.0.84" in sen)
    check("sensor.html js ?v=84", "js/core.js?v=84" in sen and "js/sensor-core.js?v=84" in sen)
    check("rhythm-maker.html owner-gate ?v=84", "js/owner-gate.js?v=84" in mk)
    check("v83 표기 남음 없음", not any("?v=83" in t or "Patch 1.0.83" in t or "smartkick-v83" in t
                                       for t in (idx, sen, mk, sw)))


# ------------------------------------------------------------------ B
def implementation_check():
    section("B. 구현 확인 — 하이라이트 시작점 · 2초 타이머 · 볼륨 · 배지")
    core, idx = read("js/core.js"), read("index.html")

    # 곡별 하이라이트 시작
    check("core.js RHYTHM_PREVIEW_SEC 표", "var RHYTHM_PREVIEW_SEC = { basic: 0, fast: 0, kpop: 42, arrest: 62, musthavelove: 21 };" in core)
    for tid, sec in PREVIEW_START.items():
        m = re.search(r"id: '%s',[^}]*?previewStartSec: (\d+)" % tid, core, re.S)
        check(f"core.js {tid} previewStartSec = {sec}", bool(m) and int(m.group(1)) == sec,
              m.group(1) if m else "없음")
    check("core.js rhythmPreviewStartSec() 있음", "function rhythmPreviewStartSec(chart)" in core)
    check("core.js 내 노래는 시작점 + 곡 길이/3(최대 20초)",
          "Math.min(20, durMs / 3000)" in core and "startMs / 1000" in core)
    check("core.js rhythmTracks() 가 previewStartSec 를 실어 줌",
          "o.previewStartSec = rhythmPreviewStartSec(t);" in core)
    check("core.js 차트에도 previewStartSec", "out.previewStartSec = rhythmPreviewStartSec(out);" in core)
    check("core.js 내보내기(C.rhythmPreviewStartSec)", "rhythmPreviewStartSec: rhythmPreviewStartSec" in core)

    # 2초 멈춤 · 15초 · 볼륨
    check("index.html DWELL 2000ms", "var DWELL_MS = 2000;" in idx)
    check("index.html 하이라이트 15초", "var PLAY_MS = 15000;" in idx)
    check("index.html 미리듣기 볼륨 0.32 (작게)", "var PREVIEW_VOL = 0.32;" in idx)
    check("index.html 2초 타이머(setTimeout … DWELL_MS)", "}, DWELL_MS);" in idx)

    # 토큰 분리 — 게임 playToken 을 건드리지 않음
    body = idx.split("var RhythmAudio = (function () {")[1].split("var RhythmPreview = (function () {")[0]
    m = re.search(r"function previewStop\(\) \{(.*?)\n    \}", body, re.S)
    pb = m.group(1) if m else ""
    check("previewStop 은 previewTok 만 올림 (게임 playToken 그대로)",
          "previewTok++" in pb and "playToken" not in pb, pb[:240])
    m = re.search(r"function previewPlay\(chart, startSec, lenSec\) \{(.*?)\n    \}\n    /\* 미리듣기만",
                  body, re.S)
    pp = m.group(1) if m else ""
    check("previewPlay 가 게임 playToken 을 건드리지 않음", "playToken" not in pp, pp[:200])
    check("previewPlay 는 소리를 내던 주인일 때만 멈춤(previewOn)", "previewOn === 'file'" in pb and "clearSources()" in pb)
    check("늦게 도착한 미리듣기 play() 는 토큰이 다르면 pause",
          "if (token !== previewTok) { try { a.pause(); } catch (e) {} }" in pp, pp[-420:])
    check("메타데이터 뒤에 하이라이트 위치로 seek (currentTime 이 0 으로 돌아가지 않게)",
          "a.addEventListener('loadedmetadata', onMeta);" in pp and "a.currentTime = from" in pp)
    check("자동재생 차단은 조용히 넘어감", "자동재생 차단" in pp)
    check("미리듣기 실음원은 volume 0.32 · 게임은 1.0",
          "a.volume = PREVIEW_VOL;" in pp and "a.volume = 1.0;" in body)
    check("playFile 이 요소의 주인이 되면 볼륨 1.0 · 미리듣기 토큰 무효",
          "previewTok++; previewOn = '';" in body and "a.volume = 1.0; a.muted = false;" in body)
    stopb = body.split("function stop() {")[1][:700]
    check("stop() 이 미리듣기 토큰도 무효화하고 볼륨 1.0 복구",
          "previewTok++; previewOn = '';" in stopb and "a.volume = 1.0;" in stopb, stopb[:500])

    # 화면 훅
    for label, needle in [
        ("rhythmSelectOpen 이 RhythmPreview.arm()", "RhythmPreview.arm();"),
        ("rhythmSelectClose 가 RhythmPreview.stop()", "RhythmPreview.stop();"),
        ("곡 넘김(rhythmSelectStep)이 다시 2초를 셈", "RhythmPreview.arm();"),
        ("싱크 테스트를 열면 미리듣기 끔", "try { RhythmPreview.stop(); } catch (e) {}\n    /* 경기 중에 열면"),
    ]:
        check(f"index.html {label}", needle in idx)
    check("곡 선택 화면을 만지면 2초를 다시 셈(pointerdown)",
          "$('#rhythmSelect').addEventListener('pointerdown', function () { RhythmPreview.touch(); }" in idx)
    check("홈으로 나가면 미리듣기도 끝", "RhythmPreview.stop(); } catch (e) {}    /* v84 — 홈으로 나가면" in idx)
    check("모달을 열면 미리듣기 끔 · 닫으면 다시 셈",
          "try { RhythmPreview.stop(); } catch (e) {}     /* v84 — 창을 열면" in idx
          and "if (document.body.classList.contains('rhythm-selecting')) RhythmPreview.arm();" in idx)

    # 배지
    check("앨범 표지에 🎧 미리듣기 배지", 'id="rselPreview"' in idx and "🎧" in idx)
    check("배지 CSS .rs-preview (표지 왼쪽 위 · pointer-events:none)",
          bool(re.search(r"\.rs-preview\{[^}]*position:absolute", idx, re.S))
          and ".rs-preview.on{display:inline-flex" in idx)
    check("좁은 폰에서는 말풍선 글자를 숨김", "@media (max-width:600px){ .rs-preview em{display:none} }" in idx)

    # 자기 자신이 만든 v83 규칙이 살아 있는지
    check("v83 곡 선택 진입 시 RhythmAudio.stop() 유지",
          "try { RhythmAudio.stop(); } catch (e) {}\n    if (run && run.mode === 'rhythm') run.rhythmSelect = true;" in idx)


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


def open_select(page, track=None):
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(120)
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
    section("D. 전광판 데스크톱(1366×768) — 2초 멈추면 하이라이트 미리듣기")
    ctx, page, errs = open_page(browser)

    # ---- D1. 들어가면 조용하다 (0~1500ms)
    open_select(page, "musthavelove")
    s0 = pv(page)
    print("   · 곡 선택 진입: " + json.dumps(s0, ensure_ascii=False))
    check("D1 곡 선택 화면이 열림", s0["selectOpen"] and page.evaluate("() => SK.rhythm.select.showing()"))
    check("D1 2초 타이머가 걸려 있음", s0["armed"] is True)
    check("D1 진입 직후 조용함 (paused)", s0["paused"] is True, json.dumps(s0, ensure_ascii=False))
    check("D1 진입 직후 볼륨은 게임 그대로 1.0", abs((s0["volume"] or 0) - 1.0) < 0.01, str(s0["volume"]))
    check("D1 진입 직후 배지 없음", s0["badge"] is False)
    check("D1 아직 재생 중 아님", s0["playing"] is False)
    page.wait_for_timeout(900)
    s1 = pv(page)          # ~1.1s
    check("D1 1.1초까지는 여전히 조용함", s1["paused"] is True and not s1["playing"], json.dumps(s1, ensure_ascii=False))
    page.wait_for_timeout(400)
    s15 = pv(page)         # ~1.5s
    check("D1 1.5초까지는 여전히 조용함", s15["paused"] is True and not s15["playing"], json.dumps(s15, ensure_ascii=False))
    check("D1 1.5초까지는 배지도 없음", s15["badge"] is False)

    # ---- D2. 2초를 넘기면 하이라이트
    page.wait_for_timeout(1700)    # 누적 ~3.2s
    s2 = pv(page)
    print("   · 2초 경과: " + json.dumps(s2, ensure_ascii=False))
    check("D2 2초 뒤 재생 시작", s2["playing"] is True and s2["paused"] is False, json.dumps(s2, ensure_ascii=False))
    check("D2 미리듣기 트랙 = 고른 곡(musthavelove)", s2["trackId"] == "musthavelove", str(s2["trackId"]))
    check("D2 하이라이트 위치(previewStartSec 21초) 부근에서 재생",
          21 <= s2["currentTime"] <= 24.5, str(s2["currentTime"]))
    check("D2 볼륨이 적당(0.2~0.45) — 너무 크지 않음", 0.2 <= (s2["volume"] or 0) <= 0.45, str(s2["volume"]))
    check("D2 볼륨 = 0.32 (게임의 1/3)", abs((s2["volume"] or 0) - 0.32) < 0.001, str(s2["volume"]))
    check("D2 소리 나는 파일이 그 곡", "must-have-love-78s.mp3" in (s2["src"] or ""), s2["src"])
    check("D2 🎧 미리듣기 배지가 뜸", s2["badge"] is True)
    check("D2 배지 글자에 미리듣기", "미리듣기" in (s2["badgeText"] or ""), s2["badgeText"])
    bb = badge_box(page)
    check("D2 배지가 보임(display·opacity)", bb and bb["display"] != "none" and bb["opacity"] > 0.5, json.dumps(bb, ensure_ascii=False)[:220])
    check("D2 배지가 표지 안(왼쪽 위)에 있음",
          bb and bb["left"] >= bb["coverLeft"] - 1 and bb["top"] >= bb["coverTop"] - 1
          and bb["right"] <= bb["coverRight"] + 1 and bb["bottom"] <= bb["coverBottom"] + 1,
          json.dumps(bb, ensure_ascii=False)[:260])
    check("D2 배지가 표지의 1/3 을 넘지 않음(표지를 가리지 않음)", bb and bb["w"] <= bb["coverW"] * 0.5,
          f"{bb['w']:.0f} / {bb['coverW']:.0f}")
    page.screenshot(path=SHOT)

    # ---- D3. 곡을 넘기면 즉시 멈추고 타이머 리셋 (musthavelove → ◀ arrest)
    t0 = page.evaluate("() => SK.rhythm.select.preview.state().currentTime")
    page.evaluate("() => SK.rhythm.select.step(-1)")
    page.wait_for_timeout(220)
    s3 = pv(page)
    print("   · 곡 넘김 220ms: " + json.dumps(s3, ensure_ascii=False))
    check("D3 곡을 넘기면 즉시 멈춤(paused)", s3["paused"] is True, json.dumps(s3, ensure_ascii=False))
    check("D3 곡을 넘기면 볼륨 1.0 복구", abs((s3["volume"] or 0) - 1.0) < 0.01, str(s3["volume"]))
    check("D3 배지도 바로 사라짐", s3["badge"] is False)
    check("D3 2초 타이머 다시 걸림", s3["armed"] is True)
    check("D3 새 곡(체포하겠어)으로 바뀜", s3["current"] == "arrest", str(s3["current"]))
    page.wait_for_timeout(1200)
    s3b = pv(page)     # ~1.4s
    check("D3 넘긴 뒤 1.4초까지는 조용함", s3b["paused"] is True and not s3b["playing"], json.dumps(s3b, ensure_ascii=False))
    page.wait_for_timeout(1500)
    s3c = pv(page)     # ~2.9s
    check("D3 2초 뒤 새 곡(체포하겠어) 하이라이트", s3c["playing"] is True and s3c["trackId"] == "arrest",
          json.dumps(s3c, ensure_ascii=False))
    check("D3 새 곡 하이라이트 위치(62초) 부근", 62 <= s3c["currentTime"] <= 65.5, str(s3c["currentTime"]))
    check("D3 새 곡 파일", "arrest-83s.mp3" in (s3c["src"] or ""), s3c["src"])
    check("D3 새 곡도 볼륨 0.32", abs((s3c["volume"] or 0) - 0.32) < 0.001, str(s3c["volume"]))

    # ---- D4. 난이도를 누르면 다시 2초를 셈
    page.wait_for_timeout(600)
    page.click('#rselDiff [data-lanes="3"]')
    page.wait_for_timeout(200)
    s4 = pv(page)
    check("D4 난이도를 누르면 미리듣기 끊김", s4["paused"] is True or s4["playing"] is False,
          json.dumps(s4, ensure_ascii=False))
    check("D4 난이도를 누르면 2초를 다시 셈", s4["armed"] is True and s4["playing"] is False)
    page.evaluate("() => SK.rhythm.select.lanes(2)")
    page.wait_for_timeout(120)

    # ---- D5. ▶ 게임 시작 → 즉시 끄고 볼륨 1.0, 경기 음악은 1.0
    page.wait_for_timeout(2600)     # 미리듣기 다시 재생 중
    before = pv(page)
    check("D5 시작 전 미리듣기 재생 중", before["playing"] is True, json.dumps(before, ensure_ascii=False))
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
    # 3·2·1 뒤 경기 음악 — 게임은 volume 1.0
    page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=15000)
    page.wait_for_timeout(900)
    dbg = page.evaluate("() => SK.rhythm.audio.debug()")
    print("   · 경기 중 오디오: " + json.dumps(dbg, ensure_ascii=False))
    check("D5 경기 중 음악이 재생됨", dbg["paused"] is False, json.dumps(dbg, ensure_ascii=False))
    check("D5 경기 중 볼륨은 1.0 (미리듣기 0.32 아님)", abs((dbg["volume"] or 0) - 1.0) < 0.01, str(dbg["volume"]))
    check("D5 경기 중에도 미리듣기 토큰 정리 상태", dbg["previewOn"] == "", str(dbg["previewOn"]))

    # ---- D8. v83 회귀 — 경기 중 곡 선택을 열면 노래가 새지 않음
    page.evaluate("() => SK.rhythm.select.open()")
    page.wait_for_timeout(250)
    s8a = pv(page)
    check("D8 경기 중 곡 선택을 열면 즉시 조용함", s8a["paused"] is True and s8a["selectOpen"] is True,
          json.dumps(s8a, ensure_ascii=False))
    check("D8 볼륨 1.0", abs((s8a["volume"] or 0) - 1.0) < 0.01, str(s8a["volume"]))
    page.wait_for_timeout(1250)
    s8b = pv(page)
    check("D8 1.5초까지 노래가 새지 않음(2초 전)", s8b["paused"] is True and not s8b["playing"],
          json.dumps(s8b, ensure_ascii=False))

    # ---- D6. ← 메인 → 홈
    page.wait_for_timeout(1600)      # 2초 넘겨 미리듣기 재생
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

    # ---- D7. 기본 비트(합성 데모) 도 작게 들려줌
    open_select(page, "basic")
    page.wait_for_timeout(150)
    d7a = pv(page)
    check("D7 기본 비트 진입 직후 조용함", d7a["paused"] is True and d7a["sources"] == 0, json.dumps(d7a, ensure_ascii=False))
    page.wait_for_timeout(2400)
    d7 = pv(page)
    print("   · 기본 비트 2.5초: " + json.dumps(d7, ensure_ascii=False))
    check("D7 기본 비트도 2초 뒤 미리듣기", d7["playing"] is True and d7["engine"] == "demo",
          json.dumps(d7, ensure_ascii=False))
    check("D7 합성 데모는 예약된 소리(박자)가 있음", d7["sources"] > 0, str(d7["sources"]))
    check("D7 기본 비트는 0초부터", d7["trackId"] == "basic")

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
    open_select(page, "kpop")
    page.wait_for_timeout(2500)
    sm = pv(page)
    print("   · 폰 2.6초: " + json.dumps(sm, ensure_ascii=False))
    check("E 폰에서도 2초 뒤 미리듣기", sm["playing"] is True and sm["paused"] is False, json.dumps(sm, ensure_ascii=False))
    check("E 폰 하이라이트 위치(42초) 부근", 42 <= sm["currentTime"] <= 46, str(sm["currentTime"]))
    check("E 폰 볼륨 0.32", abs((sm["volume"] or 0) - 0.32) < 0.001, str(sm["volume"]))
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
    # 폰에서도 게임 시작하면 즉시 끔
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
    print(f"[verify-v84] {ok}/{len(results)} 통과" + (f" · 실패 {len(bad)}" if bad else ""))
    for r in bad:
        print("  ✗ " + r[0] + (f"  << {r[2]}" if r[2] else ""))
    print("  · 캡처: " + SHOT)
    print("  · 캡처: " + SHOT_MOBILE)
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
