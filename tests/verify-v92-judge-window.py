#!/usr/bin/env python3
"""SMART KICKER v92 — 리듬 발차기 판정 폭 좁히기 + v92 배포 검증
--------------------------------------------------------------------------------
사용자 요청: "스마트킥에있는 리듬발차기 너무 늦게차면 인식 안되게 해줘 좀 많이 지나갔는데도
             차면 인식되더라고" / "너무 빨리차도 인식 안되는걸로"

A. 문법(esprima) · 버전(Patch 1.0.92 · ?v=92 · sw.js smartkick-v92) · v91 표기 잔재 없음
B. 구현 확인 — 판정 폭(기본 110/180 · 쉬움 140/220 · 중간 110/180 · 어려움 90/140) ·
   너무 이른/늦은 타격이 노트에 붙지 않고 MISS 가 되는지(단위 함수) ·
   난이도별 ★ 별점이 v91 과 한 곡도 다르지 않은지 · 화면 문구에 옛 숫자(±0.32/±0.38/±0.22/±0.25초) 없음 ·
   rhythm-maker 미리보기도 새 중간 값(110/180)
C. 게임 규칙 단위 테스트 (tests/index.html) — 전체 통과 + v92 새 케이스 포함
D. 로컬 라이브: 전광판(1366×768) — **도장코드 test_v92(정규화 0092) 전용 방**에서만 확인
   D0. 도장코드가 0000 이 아님(0092) — 실사용 방 보호
   D1. ● Patch 1.0.92 배지
   D2. 화면에 실린 core 가 새 판정 폭 · 같은 오차가 난이도마다 다르게 판정
   D3. 실제 리듬 판에서: 제 박자 = PERFECT · +350ms 늦게 = MISS(그 노트 살아나지 않음) ·
       -350ms 빨리 = MISS(그 노트 살아나지 않음)
   D4. 콘솔 오류 0건 · 캡처
E. 깃허브 라이브(https://djawodnjs123456-crypto.github.io/smart-kicker/) — sw.js = smartkick-v92 ·
   화면 Patch 1.0.92 · 판정 폭 110/180 · 콘솔 오류 0건 (--live 를 줄 때만)

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v92-judge-window.py [--live]
"""
import http.server
import json
import os
import re
import socketserver
import sys
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8892
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_LOCAL = os.path.join(SHOTS, "smart-kicker-v92-judge-window.png")
SHOT_LATE = os.path.join(SHOTS, "smart-kicker-v92-late-miss.png")
SHOT_LIVE = os.path.join(SHOTS, "smart-kicker-v92-live.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
TEST_ROOM_PARAM = "test_v92"
TEST_ROOM_CODE = "0092"          # 4자리 정규화 결과 (test_v92 → 92 → 0092)

WANT = {
    "perfect": 110,
    "good": 180,
    "diffs": {1: (140, 220), 2: (110, 180), 3: (90, 140)},
}
# v91 에서 보던 ★ 별점 — 판정 폭을 좁혀도 한 곡도 달라지면 안 됩니다
STARS_V91 = {
    "basic": [1, 3, 4], "fast": [2, 3, 4], "kpop": [1, 2, 3], "arrest": [1, 2, 3],
    "musthavelove": [1, 2, 3], "quit": [1, 2, 3], "hello": [1, 2, 3], "hypeboy": [1, 2, 3],
    "beethoven": [1, 2, 3], "neon": [1, 2, 3], "ajunice": [1, 2, 3], "redred": [1, 2, 3],
    "apt": [1, 2, 4], "supernova": [1, 2, 4], "bad": [1, 2, 3], "sodapop": [1, 2, 4],
}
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
    check("sw.js CACHE = smartkick-v92", "'smartkick-v92'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=92", all(f"./js/{n}.js?v=92" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.92", "Patch 1.0.92" in idx)
    check("index.html js ?v=92", all(f"js/{n}.js?v=92" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.92", "Patch 1.0.92" in sen)
    check("sensor.html js ?v=92", "js/core.js?v=92" in sen and "js/sensor-core.js?v=92" in sen)
    check("rhythm-maker.html owner-gate ?v=92", "js/owner-gate.js?v=92" in mk)
    check("v91 표기 남음 없음", not any("?v=91" in t or "Patch 1.0.91" in t or "smartkick-v91" in t
                                         for t in (idx, sen, mk, sw)))


# ------------------------------------------------------------------ B
def implementation_check():
    section("B. 구현 확인 — 판정 폭 좁히기")
    core, idx, mk = read("js/core.js"), read("index.html"), read("rhythm-maker.html")
    tjs = read("tests/test-game-logic.js")

    check("core.js RHYTHM_PERFECT_MS = 110",
          f"var RHYTHM_PERFECT_MS = {WANT['perfect']};" in core)
    check("core.js RHYTHM_GOOD_MS = 180",
          f"var RHYTHM_GOOD_MS = {WANT['good']};" in core)
    for ln, (p, g) in WANT["diffs"].items():
        pat = rf"{ln}: \{{ lanes: \d, key: '\w+', label: '[^']+', sub: '[^']+', approachMs: 2000, perfectMs: {p}, goodMs: {g},"
        check(f"RHYTHM_DIFFS[{ln}] perfectMs {p} · goodMs {g}", re.search(pat, core) is not None)
    check("옛 폭(220/380 · 180/320 · 140/250)이 설정 표에 남아 있지 않음",
          "perfectMs: 220, goodMs: 380" not in core and "perfectMs: 180, goodMs: 320" not in core
          and "perfectMs: 140, goodMs: 250" not in core)

    # 화면 판정 경로가 난이도 폭을 그대로 쓰는지
    check("index.html 실시간 판정이 난이도 폭을 씀",
          "perfectMs: C.rhythmPerfectMs(lanes), goodMs: C.rhythmGoodMs(lanes)" in idx)
    check("index.html 판정 함수(battle 수치)도 난이도 폭을 씀",
          "perfectMs: C.rhythmPerfectMs(rhythmDiffLanes(App.run)), goodMs: C.rhythmGoodMs(rhythmDiffLanes(App.run))" in idx)
    check("난이도 안내 툴팁이 난이도 표에서 계산됨(하드코딩 제거)",
          "C.fixed2(dl.perfectMs / 1000)" in idx and "C.fixed2(d.perfectMs / 1000)" in idx)
    check("rhythm-maker 미리보기도 새 중간 값(110/180)",
          "approachMs: 2000, perfectMs: 110, goodMs: 180" in mk)

    # 옛 숫자가 화면 문구에 남았는지
    for bad in ("±0.32초", "±0.38초", "±0.25초"):
        check(f"화면 문구에 옛 값 {bad} 없음", bad not in idx and bad not in mk)

    # v92 단위 테스트가 들어갔는지
    for needle in ("v92 중간: -250ms 너무 빨리 차면 그 노트는 MISS",
                   "v92 중간: +250ms 너무 늦게 차면 그 노트는 MISS",
                   "v92 중간: -180ms 경계는 GOOD",
                   "v92 중간: +180ms 경계는 GOOD",
                   "v92 중간: -181ms 는 한 발짝만 넘어도 MISS",
                   "v92 중간: -250ms 헛발차기를 쳐도 다음 제 박자(+0ms)는 PERFECT",
                   "v92 중간: 노트 300ms 뒤 허공을 찬 발차기는 앞 노트로도 뒤 노트로도 안 붙음",
                   "v92 중간: 300ms 늦게 쫓아찬 발차기는 이미 지나간 노트를 살리지 못함",
                   "난이도: 쉬움 판정 ±140/±220",
                   "난이도: 중간 판정 ±110/±180",
                   "난이도: 어려움 판정 ±90/±140"):
        check("단위 테스트 포함 — " + needle, needle in tjs)

    # 노트가 지나간 뒤 MISS 로 확정되는 기준도 GOOD 폭
    check("지나간 노트는 GOOD 폭을 넘는 순간 MISS 로 확정",
          "noteAt + good <= songAt + nowSong" in core)


def core_judgement_check(page):
    """브라우저에 실린 core 로 판정 규칙을 직접 확인 (결정적 — 시계 오차 없음)"""
    section("B2. 판정 규칙 (core 직접 호출)")
    out = page.evaluate("""() => {
      const C = window.GameCore;
      const st = 100000;
      function g(lanes, delta) {
        return C.judgeRhythm([1000], [{ t: st + 1000 + delta }], st,
          { now: 5000, perfectMs: C.rhythmPerfectMs(lanes), goodMs: C.rhythmGoodMs(lanes) })[0].grade;
      }
      const stars = {};
      C.RHYTHM_TRACKS.forEach(t => {
        stars[t.id] = [1, 2, 3].map(ln => C.rhythmStarInfo(C.rhythmTrackChart(t.id, ln), ln).stars);
      });
      return {
        defaults: [C.RHYTHM_PERFECT_MS, C.RHYTHM_GOOD_MS],
        diffs: [1, 2, 3].map(ln => [C.rhythmPerfectMs(ln), C.rhythmGoodMs(ln)]),
        easyLate: g(1, 250), normalLate: g(2, 250), hardLate: g(3, 250),
        easyEarly: g(1, -250), normalEarly: g(2, -250), hardEarly: g(3, -250),
        easy255: g(1, 255), easy220: g(1, 220), easy200: g(1, 200),
        normalOn: g(2, 0), normalGood: g(2, 180), normalOut: g(2, 181),
        hardGood: g(3, 140), hardOut: g(3, 141),
        oldPair: C.judgeRhythm([1000, 1300], [{ t: st + 1000 }, { t: st + 1290 }], st,
          { now: 5000, perfectMs: 110, goodMs: 180 }).map(r => r.grade),
        stars: stars
      };
    }""")
    print("   · " + json.dumps({k: v for k, v in out.items() if k != "stars"}, ensure_ascii=False))
    check("기본값 110/180", out["defaults"] == [110, 180], str(out["defaults"]))
    check("난이도 폭 140/220 · 110/180 · 90/140",
          out["diffs"] == [[140, 220], [110, 180], [90, 140]], str(out["diffs"]))
    check("중간: 제 박자 = PERFECT", out["normalOn"] == "perfect", out["normalOn"])
    check("중간: +180ms = GOOD(경계 포함)", out["normalGood"] == "good", out["normalGood"])
    check("중간: +181ms = MISS", out["normalOut"] == "miss", out["normalOut"])
    check("어려움: +140ms = GOOD", out["hardGood"] == "good", out["hardGood"])
    check("어려움: +141ms = MISS", out["hardOut"] == "miss", out["hardOut"])
    check("중간: +250ms(많이 늦게) = MISS — 예전엔 GOOD 이었다",
          out["normalLate"] == "miss", out["normalLate"])
    check("중간: -250ms(많이 빨리) = MISS — 예전엔 GOOD 이었다",
          out["normalEarly"] == "miss", out["normalEarly"])
    check("쉬움: ±250ms 는 MISS (쉬움도 ±220ms 밖은 안 붙음)", (out["easyLate"], out["easyEarly"]) == ("miss", "miss"),
          f"{out['easyLate']}/{out['easyEarly']}")
    check("쉬움(가장 넓은 난이도): +220ms 경계는 GOOD", out["easy220"] == "good", out["easy220"])
    check("쉬움: +200ms 는 GOOD · +255ms 는 MISS",
          (out["easy200"], out["easy255"]) == ("good", "miss"), f"{out['easy200']}/{out['easy255']}")
    check("어려움: ±250ms 는 MISS", (out["hardLate"], out["hardEarly"]) == ("miss", "miss"),
          f"{out['hardLate']}/{out['hardEarly']}")
    check("붙은 두 노트(300ms)에 제 박자 하나씩 = 둘 다 PERFECT",
          out["oldPair"] == ["perfect", "perfect"], str(out["oldPair"]))
    diff = {k: v for k, v in out["stars"].items() if STARS_V91.get(k) != v}
    if diff:
        print("   · 별점이 달라진 곡: " + json.dumps(diff, ensure_ascii=False))
    check(f"★ 별점 {len(STARS_V91)}곡 × 3난이도가 v91 과 모두 같음", not diff,
          json.dumps(diff, ensure_ascii=False)[:400])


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
    fails = tp.evaluate("() => (window.__TEST_RESULTS || []).reduce((a, s) => a.concat(s.failures || []), [])")
    names = tp.evaluate("() => (window.__TEST_RESULTS || []).reduce((a, s) => a.concat((s.results || []).map(r => r.name)), [])")
    print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
    check("단위 테스트 전부 통과", summ and summ["fail"] == 0,
          json.dumps(fails, ensure_ascii=False)[:800])
    check("단위 테스트 1300개 이상", summ and summ["total"] >= 1300, str(summ and summ["total"]))
    for needle in ("v92 중간: -250ms 너무 빨리 차면 그 노트는 MISS",
                   "v92 중간: +250ms 너무 늦게 차면 그 노트는 MISS",
                   "판정 폭: 어려움 +150ms → MISS",
                   "판정 폭: 중간 +200ms → MISS",
                   "퇴사할게요: 초급 별점 ★1",
                   "퇴사할게요: 중간 별점 ★2",
                   "퇴사할게요: 어려움 별점 ★3"):
        check("단위 테스트 통과 목록에 있음 — " + needle, needle in (names or []))
    check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
    ctx.close()


# ------------------------------------------------------------------ D
GAP_MIN = 540      # 앞뒤 노트 간격이 이보다 넓은 자리만 시험합니다(늦게/빨리 찬 발차기가 옆 노트에 안 붙게)
OFF_MS = 300       # 늦게/빨리 치는 정도 — 판정 폭(±180) 밖, 옆 노트(간격-300 ≥ 240) 밖


def pick_targets(notes, from_ms):
    """제 박자 / 늦게 / 빨리 칠 노트 고르기 — 앞뒤 간격이 넉넉해 엉뚱한 노트에 안 붙는 자리"""
    def prev_gap(i):
        return notes[i] - notes[i - 1] if i else 1e9

    def next_gap(i):
        return notes[i + 1] - notes[i] if i + 1 < len(notes) else 1e9

    on_time = late = early = None
    for i, n in enumerate(notes):
        if n <= from_ms + 900:
            continue
        if on_time is None and i > 0 and next_gap(i) >= GAP_MIN:
            on_time = (i, n)
        if late is None and on_time and n > on_time[1] + 1200 and prev_gap(i) >= GAP_MIN and next_gap(i) >= GAP_MIN:
            late = (i, n)
        if early is None and late and n > late[1] + 1200 and prev_gap(i) >= GAP_MIN and next_gap(i) >= GAP_MIN:
            early = (i, n)
        if on_time and late and early:
            break
    return on_time, late, early


def desktop(browser):
    section("D. 전광판 데스크톱(1366×768) — 판정 폭 실전 확인")
    ctx, page, errs = open_page(browser)

    room = page.evaluate("() => SK.App.settings.roomCode")
    print(f"   · 접속 방: {room} (주소 ?room={TEST_ROOM_PARAM})")
    check("D0 테스트 방 0092 으로 접속 (0000 아님)", room == TEST_ROOM_CODE, str(room))
    txt = page.evaluate("() => (document.querySelector('#roomText')||{}).textContent")
    check("D0 화면 도장코드도 0092", txt == TEST_ROOM_CODE, str(txt))

    badge = page.evaluate("() => { const el = document.querySelector('#patchRefresh'); return el ? el.textContent.trim() : ''; }")
    check("D1 ● Patch 1.0.92 배지", "1.0.92" in badge, badge)

    state = page.evaluate("""() => {
        const C = window.GameCore;
        return { p: C.RHYTHM_PERFECT_MS, g: C.RHYTHM_GOOD_MS,
                 d1: [C.rhythmPerfectMs(1), C.rhythmGoodMs(1)],
                 d2: [C.rhythmPerfectMs(2), C.rhythmGoodMs(2)],
                 d3: [C.rhythmPerfectMs(3), C.rhythmGoodMs(3)],
                 help: !!document.querySelector('#helpPanel, .help, [data-help]') };
    }""")
    check("D2 화면 core = 110/180", [state["p"], state["g"]] == [110, 180], json.dumps(state))
    check("D2 화면 core 난이도 폭 140/220·110/180·90/140",
          [state["d1"], state["d2"], state["d3"]] == [[140, 220], [110, 180], [90, 140]], json.dumps(state))

    core_judgement_check(page)

    # ---- D3. 실제 리듬 판 — 제 박자 / +350ms / -350ms
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(150)
    page.evaluate("() => SK.rhythm.lanes(2)")
    page.wait_for_timeout(120)
    page.evaluate("() => SK.rhythm.start({ track: 'basic', select: false, immediate: true, rhythmSolo: true })")
    page.wait_for_function("() => { const s = SK.rhythm.state(); return s && s.phase === 'running'; }", timeout=30000)
    page.wait_for_timeout(300)

    notes = page.evaluate("() => SK.rhythm.chart().notes")
    st = page.evaluate("() => SK.rhythm.state()")
    print(f"   · 판 난이도 {st['diffLabel']} (판정 ±{st['perfectMs']}/{st['goodMs']}ms) · 노트 {len(notes)}개")
    check("D3 판이 중간 난이도(±110/±180)로 돎", [st["perfectMs"], st["goodMs"]] == [110, 180],
          f"{st['perfectMs']}/{st['goodMs']}")

    ms_now = page.evaluate("() => SK.rhythm.songMs()")
    on_time, late, early = pick_targets(notes, ms_now)
    print(f"   · 제 박자 노트 {on_time} · 늦게 칠 노트 {late} · 빨리 칠 노트 {early}")
    ok_targets = on_time is not None and late is not None and early is not None
    check("D3 시험할 노트 3개(제 박자·늦게·빨리)를 찾음", ok_targets)

    def rows():
        return page.evaluate("() => SK.rhythm.rows('red')")

    def kick(wait_ms):
        page.wait_for_function(f"() => SK.rhythm.songMs() >= {int(wait_ms)}", timeout=30000)
        page.evaluate("() => SK.testHit('red')")

    def row_of(rs, idx):
        for r in rs:
            if r["index"] == idx:
                return r
        return None

    if ok_targets:
        # 1) 제 박자
        kick(on_time[1])
        page.wait_for_timeout(320)
        r = row_of(rows(), on_time[0])
        print("   · 제 박자 판정: " + json.dumps(r, ensure_ascii=False))
        check("D3 제 박자에 차면 인식됨(PERFECT/GOOD)",
              r and r["grade"] in ("perfect", "good"), json.dumps(r, ensure_ascii=False))
        check("D3 그 오차가 판정 폭 안(|delta| ≤ 180)",
              r and r["delta"] is not None and abs(r["delta"]) <= 180, json.dumps(r, ensure_ascii=False))

        # 2) +350ms 늦게 — 인식되지 않고 그 노트는 MISS
        page.wait_for_function(f"() => SK.rhythm.songMs() >= {int(late[1] + OFF_MS)}", timeout=30000)
        page.evaluate("() => SK.testHit('red')")
        page.wait_for_timeout(400)
        rs = rows()
        rl = row_of(rs, late[0])
        after_note = rs[late[0] + 1] if late[0] + 1 < len(rs) else None
        print("   · +350ms 판정: " + json.dumps(rl, ensure_ascii=False) +
              " / 다음 노트 " + json.dumps(after_note, ensure_ascii=False))
        check("D3 +300ms 늦게 차면 그 노트는 MISS", rl and rl["grade"] == "miss", json.dumps(rl, ensure_ascii=False))
        check("D3 늦은 발차기는 그 노트에 붙지 않음(hitT 없음)", rl and rl["hitT"] is None, json.dumps(rl, ensure_ascii=False))
        check("D3 늦은 발차기가 다음 노트를 당겨먹지 않음",
              after_note is None or after_note["grade"] != "perfect" or after_note["hitT"] is None,
              json.dumps(after_note, ensure_ascii=False))
        page.screenshot(path=SHOT_LATE)

        # 3) -350ms 빨리 — 인식되지 않고 그 노트는 MISS
        page.wait_for_function(f"() => SK.rhythm.songMs() >= {int(early[1] - OFF_MS)}", timeout=30000)
        page.evaluate("() => SK.testHit('red')")
        page.wait_for_function(f"() => SK.rhythm.songMs() >= {int(early[1] + 320)}", timeout=30000)
        page.wait_for_timeout(120)
        re_ = row_of(rows(), early[0])
        print("   · -350ms 판정: " + json.dumps(re_, ensure_ascii=False))
        check("D3 -300ms 빨리 차면 그 노트는 MISS", re_ and re_["grade"] == "miss", json.dumps(re_, ensure_ascii=False))
        check("D3 빠른 발차기는 그 노트에 붙지 않음(hitT 없음)", re_ and re_["hitT"] is None, json.dumps(re_, ensure_ascii=False))

    stats = page.evaluate("() => SK.rhythm.judge('red')")
    print("   · 누적: " + json.dumps({k: stats[k] for k in ("perfect", "good", "miss")}, ensure_ascii=False))
    page.screenshot(path=SHOT_LOCAL)
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    check("D4 콘솔 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ E
def live_site(browser):
    section("E. 깃허브 라이브 — sw.js · Patch 1.0.92")
    import urllib.request
    try:
        sw = urllib.request.urlopen(LIVE + "sw.js?cachebust=v92", timeout=30).read().decode("utf-8")
    except Exception as e:
        check("라이브 sw.js 읽기", False, str(e))
        return
    check("라이브 sw.js = smartkick-v92", "'smartkick-v92'" in sw, sw.splitlines()[4] if sw else "")
    check("라이브 sw.js js ?v=92", "core.js?v=92" in sw)
    ctx, page, errs = open_page(browser, live=True)
    badge = page.evaluate("() => { const el = document.querySelector('#patchRefresh'); return el ? el.textContent.trim() : ''; }")
    check("라이브 화면 ● Patch 1.0.92", "1.0.92" in badge, badge)
    vals = page.evaluate("() => { const C = window.GameCore; return [C.RHYTHM_PERFECT_MS, C.RHYTHM_GOOD_MS, C.rhythmPerfectMs(3), C.rhythmGoodMs(3)]; }")
    check("라이브 core 110/180 · 어려움 90/140", vals == [110, 180, 90, 140], str(vals))
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0092 (0000 아님)", room == TEST_ROOM_CODE, str(room))
    page.wait_for_timeout(1200)
    page.screenshot(path=SHOT_LIVE)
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
    print(f"[verify-v92] {ok}/{len(results)} 통과" + (f" · 실패 {len(bad)}" if bad else ""))
    for r in bad:
        print("  ✗ " + r[0] + (f"  << {r[2]}" if r[2] else ""))
    print("  · 캡처: " + SHOT_LOCAL + " · " + SHOT_LATE + (" · " + SHOT_LIVE if "--live" in sys.argv else ""))
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
