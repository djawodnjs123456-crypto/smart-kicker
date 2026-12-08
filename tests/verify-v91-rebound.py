#!/usr/bin/env python3
"""SMART KICKER v91 — 리듬 발차기 센서 반동 거르기 140ms → 230ms + v91 배포 검증
--------------------------------------------------------------------------------
사용자 요청: "스마트킥에 리듬발차기있잖아 두개 붙어있을때 차면 두개다 적용되던데 그거 어떻게 안되나?"

A. 문법(esprima) · 버전(Patch 1.0.91 · ?v=91 · sw.js smartkick-v91) · v90 표기 잔재 없음
B. 구현 확인 — core.js RHYTHM_REBOUND_MS = 230 · 판정 경로(rhythmHits·싱크 테스트)가 그 값을 씀 ·
   스피드 쪽 sensor-core.js 130ms 쿨다운은 그대로(연타 영향 없음) · 단위 테스트에 230ms·붙은 노트 케이스
C. 게임 규칙 단위 테스트 (tests/index.html) — 전체 통과
D. 로컬 라이브: 전광판(1366×768) — **도장코드 test_v91(정규화 0091) 전용 방**에서만 확인
   D0. 도장코드가 0000 이 아님(0091) — 실사용 방 보호
   D1. ● Patch 1.0.91 배지
   D2. 화면에 실린 core 가 RHYTHM_REBOUND_MS = 230 · 180ms 반동은 1개로 묶임(140ms 였다면 2개)
   D3. 리듬 시작 → 실제 타격 2번(180ms 간격) → 판정은 1개만 (반동이 다음 노트를 먹지 않음)
   D4. 콘솔 오류 0건 · 캡처
E. 깃허브 라이브(https://djawodnjs123456-crypto.github.io/smart-kicker/) — sw.js = smartkick-v91 ·
   화면 Patch 1.0.91 · 콘솔 오류 0건 (--live 를 줄 때만)

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v91-rebound.py [--live]
"""
import http.server
import json
import os
import re
import socketserver
import struct
import sys
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8891
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_LIVE = os.path.join(SHOTS, "smart-kicker-v91-RHYTHM.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
TEST_ROOM_PARAM = "test_v91"
TEST_ROOM_CODE = "0091"          # 4자리 정규화 결과 (test_v91 → 91 → 0091)
WANT_REBOUND = 230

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
        if os.path.isfile(path) and self.path.endswith((".mp3", ".wav")):
            size = os.path.getsize(path)
            rng = self.headers.get("Range")
            f = open(path, "rb")
            if rng:
                m = re.match(r"bytes=(\d*)-(\d*)", rng)
                start = int(m.group(1) or 0)
                end = int(m.group(2)) if m.group(2) else size - 1
                end = min(end, size - 1)
                self.send_response(206)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(end - start + 1))
                self.end_headers()
                f.seek(start)
                return Limited(f, end - start + 1)
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size))
            self.end_headers()
            return f
        return super().send_head()


class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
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
    check("sw.js CACHE = smartkick-v91", "'smartkick-v91'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=91", all(f"./js/{n}.js?v=91" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.91", "Patch 1.0.91" in idx)
    check("index.html js ?v=91", all(f"js/{n}.js?v=91" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.91", "Patch 1.0.91" in sen)
    check("sensor.html js ?v=91", "js/core.js?v=91" in sen and "js/sensor-core.js?v=91" in sen)
    check("rhythm-maker.html owner-gate ?v=91", "js/owner-gate.js?v=91" in mk)
    check("v90 표기 남음 없음", not any("?v=90" in t or "Patch 1.0.90" in t or "smartkick-v90" in t
                                        for t in (idx, sen, mk, sw)))


# ------------------------------------------------------------------ B
def implementation_check():
    section("B. 구현 확인 — 반동 거르기 230ms")
    core, idx, sen = read("js/core.js"), read("index.html"), read("sensor.html")
    tjs = read("tests/test-game-logic.js")
    sct = read("js/sensor-core.js")

    check(f"core.js RHYTHM_REBOUND_MS = {WANT_REBOUND}", f"var RHYTHM_REBOUND_MS = {WANT_REBOUND};" in core)
    check("core.js debounceHitTimes 기본값이 RHYTHM_REBOUND_MS", "num(withinMs, RHYTHM_REBOUND_MS)" in core)
    check("core.js 가 RHYTHM_REBOUND_MS 를 밖으로 내보냄", "RHYTHM_REBOUND_MS: RHYTHM_REBOUND_MS" in core)
    check("index.html 리듬 판정이 그 값을 씀", "C.debounceHitTimes(list, C.RHYTHM_REBOUND_MS)" in idx)
    check("index.html 싱크 테스트도 같은 값을 씀", "C.debounceHitTimes(fresh, C.RHYTHM_REBOUND_MS)" in idx)
    check("스피드 쪽 센서 쿨다운은 그대로(130ms)", "cooldownMs: 130" in sct and "num(opts.cooldownMs, 130)" in sct)

    check("단위 테스트: 기본 230ms", "eq('반동: 기본 230ms', C.RHYTHM_REBOUND_MS, 230)" in tjs)
    check("단위 테스트: 180ms 반동은 버림", "C.debounceHitTimes([1000, 1180], 230), [1000]" in tjs)
    check("단위 테스트: 220ms 반동은 버림", "C.debounceHitTimes([1000, 1220], 230), [1000]" in tjs)
    check("단위 테스트: 240ms 는 진짜 두 번째 발차기", "C.debounceHitTimes([1000, 1240], 230), [1000, 1240]" in tjs)
    check("단위 테스트: 붙은 두 노트(250ms) + 180ms 반동 케이스", "붙은 노트: 230ms 거르면 앞 노트만 맞음" in tjs)
    check("단위 테스트: 253ms 2연타는 살아남음", "C.debounceHitTimes([41290, 41540], C.RHYTHM_REBOUND_MS).length, 2" in tjs)

    # 차트에 붙은 노트가 얼마나 있는지 기록 (230ms 보다 짧은 간격 — 한 번 차면 앞 노트만)
    pat = re.compile(r"var (RHYTHM_[A-Z0-9_]+)\s*=\s*\[(.*?)\];", re.S)
    tight = []
    for m in pat.finditer(core):
        name, body = m.group(1), m.group(2)
        nums = sorted(int(x) for x in re.findall(r"-?\d+", body))
        if len(nums) < 20:
            continue
        n = sum(1 for i in range(len(nums) - 1) if nums[i + 1] - nums[i] < WANT_REBOUND)
        if n:
            tight.append((name, n, min(nums[i + 1] - nums[i] for i in range(len(nums) - 1))))
    print("   · 230ms 보다 짧은 간격을 가진 차트: " +
          (", ".join(f"{a}({b}곳·최소 {c}ms)" for a, b, c in tight) if tight else "없음"))
    check("붙은 노트 목록이 문서화됨(core.js 주석)", "v91 반동 거르기 230ms 보다 짧은 붙은 노트" in core)


# ------------------------------------------------------------------ helpers
def open_page(browser, w=1366, h=768, mobile=False, live=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(
        "try{localStorage.setItem('sk_owner_gate_v2','%s');"
        "localStorage.removeItem('sk_settings_v1');"
        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, TEST_ROOM_CODE))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    url = (LIVE if live else f"{BASE}/smart-kicker/index.html") + f"?room={TEST_ROOM_PARAM}"
    page.goto(url, wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    return ctx, page, errs


# ------------------------------------------------------------------ C
def unit_tests(browser):
    section("C. 게임 규칙 단위 테스트 (tests/index.html)")
    ctx = browser.new_context(viewport={"width": 900, "height": 900})
    tp = ctx.new_page()
    terrs = []
    tp.on("pageerror", lambda e: terrs.append(str(e)))
    tp.on("console", lambda m: terrs.append("console: " + m.text) if m.type == "error" else None)
    tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
    tp.wait_for_function("() => window.__TEST_DONE === true", timeout=180000)
    summ = tp.evaluate("() => window.__TEST_SUMMARY")
    names = tp.evaluate("() => (window.__TEST_RESULTS || []).reduce((a, s) => a.concat((s.results || []).map(r => r.name)), [])")
    print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
    check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:800])
    check("단위 테스트 1300개 이상", summ and summ["total"] >= 1300, str(summ and summ["total"]))
    for needle in ("반동: 기본 230ms", "반동: 180ms 뒤 반동은 버림", "반동: 220ms 뒤 반동은 버림",
                   "붙은 노트: 반동을 안 거르면 두 노트가 다 맞음(옛 동작)",
                   "붙은 노트: 230ms 거르면 앞 노트만 맞음",
                   "붙은 노트: 뒤 노트는 반동에게 먹히지 않음",
                   "붙은 노트: 진짜 두 번 차면 뒤 노트도 GOOD"):
        check("단위 테스트 포함 — " + needle, needle in (names or []))
    check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
    ctx.close()


# ------------------------------------------------------------------ D
def desktop(browser):
    section("D. 전광판 데스크톱(1366×768) — 반동 230ms 실전 확인")
    ctx, page, errs = open_page(browser)

    room = page.evaluate("() => SK.App.settings.roomCode")
    print(f"   · 접속 방: {room} (주소 ?room={TEST_ROOM_PARAM})")
    check("D0 테스트 방 0091 으로 접속 (0000 아님)", room == TEST_ROOM_CODE, str(room))
    txt = page.evaluate("() => (document.querySelector('#roomText')||{}).textContent")
    check("D0 화면 도장코드도 0091", txt == TEST_ROOM_CODE, str(txt))

    badge = page.evaluate("() => { const el = document.querySelector('#patchRefresh'); return el ? el.textContent.trim() : ''; }")
    check("D1 ● Patch 1.0.91 배지", "1.0.91" in badge, badge)

    core_state = page.evaluate("""() => {
        const C = window.GameCore || (window.SK && SK.C) || null;
        if (!C) return null;
        return {
          rebound: C.RHYTHM_REBOUND_MS,
          bounce: C.debounceHitTimes([1000, 1180], C.RHYTHM_REBOUND_MS),
          old140: C.debounceHitTimes([1000, 1180], 140),
          keep240: C.debounceHitTimes([1000, 1240], C.RHYTHM_REBOUND_MS)
        };
    }""")
    print("   · " + json.dumps(core_state, ensure_ascii=False))
    check("D2 화면 core RHYTHM_REBOUND_MS = 230", core_state and core_state["rebound"] == WANT_REBOUND,
          str(core_state and core_state["rebound"]))
    check("D2 180ms 반동은 1개로 묶임", core_state and core_state["bounce"] == [1000], str(core_state and core_state["bounce"]))
    check("D2 (140ms 였다면 2개 — 옛 버그 재현)", core_state and core_state["old140"] == [1000, 1180],
          str(core_state and core_state["old140"]))
    check("D2 240ms 두 번째 발차기는 살아남음", core_state and core_state["keep240"] == [1000, 1240],
          str(core_state and core_state["keep240"]))

    # ---- D3. 리듬을 실제로 켜고, 180ms 간격 타격 2번 → 판정 1개
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(150)
    page.evaluate("() => SK.rhythm.start({ track: 'basic', select: false, immediate: true, rhythmSolo: true })")
    page.wait_for_function("() => { const s = SK.rhythm.state(); return s && s.phase === 'running'; }", timeout=30000)
    page.wait_for_timeout(300)
    before = page.evaluate("() => SK.rhythm.judge('red')")
    # 다가오는 노트를 골라, 그 노트보다 120ms 먼저 찬 뒤 180ms 뒤에 한 번 더 (센서 반동 흉내)
    target = page.evaluate("""() => {
        const ms = SK.rhythm.songMs();
        const notes = SK.rhythm.chart().notes;
        for (const n of notes) if (n > ms + 500) return n;
        return null;
    }""")
    print(f"   · 목표 노트 {target}ms · 지금 {page.evaluate('() => SK.rhythm.songMs()')}ms")
    check("D3 다가오는 노트를 찾음", target is not None, str(target))
    page.wait_for_function(f"() => SK.rhythm.songMs() >= {int(target) - 120}", timeout=15000)
    page.evaluate("() => SK.testHit('red')")
    page.wait_for_timeout(180)
    page.evaluate("() => SK.testHit('red')")
    page.wait_for_timeout(900)
    after = page.evaluate("() => SK.rhythm.judge('red')")
    print(f"   · 판정 전 {json.dumps(before, ensure_ascii=False)}")
    print(f"   · 판정 후 {json.dumps(after, ensure_ascii=False)}")
    hit_delta = (after["perfect"] + after["good"]) - (before["perfect"] + before["good"])
    check("D3 180ms 간격 타격 2번 → 맞은 노트는 1개", hit_delta == 1, f"perfect+good 증가 {hit_delta}")
    check("D3 반동이 GOOD 으로 먹지 않음", (after["good"] - before["good"]) == 0, str(after["good"] - before["good"]))
    shots = page.evaluate("() => !!document.querySelector('#rhythmCabRed')")
    print(f"   · 리듬 캐비닛 요소: {shots}")
    page.screenshot(path=SHOT_LIVE)

    check("D4 콘솔 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ E
def live_site(browser):
    section("E. 깃허브 라이브 — sw.js · Patch 1.0.91")
    import urllib.request
    try:
        sw = urllib.request.urlopen(LIVE + "sw.js?cachebust=v91", timeout=30).read().decode("utf-8")
    except Exception as e:
        check("라이브 sw.js 읽기", False, str(e))
        return
    check("라이브 sw.js = smartkick-v91", "'smartkick-v91'" in sw, sw.splitlines()[4] if sw else "")
    check("라이브 sw.js js ?v=91", "core.js?v=91" in sw)
    ctx, page, errs = open_page(browser, live=True)
    badge = page.evaluate("() => { const el = document.querySelector('#patchRefresh'); return el ? el.textContent.trim() : ''; }")
    check("라이브 화면 ● Patch 1.0.91", "1.0.91" in badge, badge)
    rb = page.evaluate("() => (window.GameCore || (window.SK && SK.C) || {}).RHYTHM_REBOUND_MS")
    check("라이브 core RHYTHM_REBOUND_MS = 230", rb == WANT_REBOUND, str(rb))
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0091 (0000 아님)", room == TEST_ROOM_CODE, str(room))
    page.wait_for_timeout(1200)
    check("라이브 콘솔 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()


def main():
    serve()
    syntax_check()
    implementation_check()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])
        unit_tests(browser)
        desktop(browser)
        if "--live" in sys.argv:
            live_site(browser)
        browser.close()

    ok = sum(1 for r in results if r[1])
    bad = [r for r in results if not r[1]]
    print("\n" + "=" * 74)
    print(f"[verify-v91] {ok}/{len(results)} 통과" + (f" · 실패 {len(bad)}" if bad else ""))
    for r in bad:
        print("  ✗ " + r[0] + (f"  << {r[2]}" if r[2] else ""))
    print("  · 캡처: " + SHOT_LIVE)
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
