#!/usr/bin/env python3
"""SMART KICKER v64 — 💿 리듬 발차기 곡 선택(앨범 캐러셀) + 🎯 싱크 테스트 검증
------------------------------------------------
1) 문법(esprima) · 버전 배지 · sw.js 캐시/에셋 (v64 · 앨범 표지 4장)
2) 게임 규칙 단위 테스트 (tests/index.html)
3) 홈 7카드 배치 (회귀) · 중복 id 없음
4) 💿 곡 선택: 홈 카드 → #rhythmSelect · 캐비닛/컨트롤 바 숨김
   ◀ ▶ · 피크 표지 클릭 · 키보드 ←→ 로 곡 넘기기 (표지·제목·BPM·길이·박자 수)
   쉬움·중간·어려움 = 1·2·3줄 (run.rhythmLanes · 저장 · 노트 폭)
   1인/2인 토글 · ▶ 게임 시작 → 3·2·1 몰입 화면 · 결과 → 🎵 곡 선택 복귀
5) 🎯 싱크 테스트: 4박자 × 4회 · +60ms 4번 → 추천 +60ms · 적용 → localStorage
   · 놓친 회차/한 박자 어긋난 값 무시 · ↻ 다시 측정 · 센서(미트 폰) 타격도 측정
6) 화면 맞춤: 1600x900 / 1366x768 / 850x400 / 941x456 — 스크롤·잘림 없음
7) 스크린샷 · JS 오류 0건 · 테스트 방 정리

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v64-song-select.py
"""
import http.server
import json
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8864
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9864"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_DESK = os.path.join(SHOTS, "smart-kicker-v64-song-select.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v64-song-select-mobile.png")
SHOT_RESULT = os.path.join(SHOTS, "smart-kicker-v64-rhythm-result.png")
SHOT_SYNC = os.path.join(SHOTS, "smart-kicker-v64-sync-test.png")
SHOT_SYNC_RES = os.path.join(SHOTS, "smart-kicker-v64-sync-test-result.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
COVERS = {
    "art/album-basic110.png": "🥁 기본",
    "art/album-fast130.png": "⚡ 빠른",
    "art/album-kpop43.png": "🔥 케이팝",
    "art/album-custom.png": "내 노래",
}

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 72 + "\n" + t + "\n" + "=" * 72)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WS, **kw)


class Srv(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve():
    srv = Srv(("127.0.0.1", PORT), QuietHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# ---------------------------------------------------------------- 1. 문법·버전
def syntax_check():
    section("1. 문법 · 버전 · 서비스워커 · 앨범 표지")
    try:
        import esprima
    except ImportError:
        check("esprima 사용 가능", False, "pip install esprima")
        return
    for name in ("index.html", "sensor.html", "rhythm-maker.html"):
        html = open(os.path.join(ROOT, name), encoding="utf-8").read()
        blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
        ok = True
        for i, b in enumerate(blocks):
            try:
                esprima.parseScript(b)
            except Exception as e:
                ok = False
                print(f"   {name} script[{i}] 오류: {e}")
        check(f"{name} 인라인 스크립트 {len(blocks)}개 문법 통과", ok and len(blocks) > 0)
    for f in ("js/core.js", "js/sfx.js", "js/sensor-core.js", "js/owner-gate.js", "sw.js"):
        try:
            esprima.parseScript(open(os.path.join(ROOT, f), encoding="utf-8").read())
            check(f"{f} 문법 통과", True)
        except Exception as e:
            check(f"{f} 문법 통과", False, str(e))

    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    check("sw.js CACHE = smartkick-v64", "'smartkick-v64'" in sw, sw.splitlines()[3])
    check("sw.js js ?v=64", all(f"./js/{n}.js?v=64" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.64", "Patch 1.0.64" in idx)
    check("sensor.html Patch 1.0.64", "Patch 1.0.64" in sen)
    check("index.html js/core.js?v=64", "js/core.js?v=64" in idx)
    check("sensor.html js/core.js?v=64", "js/core.js?v=64" in sen)
    check("rhythm-maker.html owner-gate ?v=64", "js/owner-gate.js?v=64" in mk)

    # 앨범 표지 파일: 448x448 PNG · 60~600KB
    try:
        from PIL import Image
        has_pil = True
    except ImportError:
        has_pil = False
    for rel, label in COVERS.items():
        path = os.path.join(ROOT, rel)
        exists = os.path.exists(path)
        size = os.path.getsize(path) if exists else 0
        check(f"앨범 표지 파일 {os.path.basename(rel)} ({label})", exists and size > 20000, f"{size} bytes")
        check(f"sw.js ASSETS 에 {rel}", f"./{rel}" in sw, "")
        if exists and has_pil:
            im = Image.open(path)
            check(f"{os.path.basename(rel)} 정사각형 {im.size[0]}px", im.size[0] == im.size[1] and im.size[0] >= 384, str(im.size))
            check(f"{os.path.basename(rel)} 600KB 이하", size <= 600 * 1024, f"{size // 1024}KB")

    # v64 마크업
    check("index.html 곡 선택 화면(#rhythmSelect)", 'id="rhythmSelect"' in idx)
    check("index.html 앨범 표지 img(#rselCover)", 'id="rselCover"' in idx)
    check("index.html 좌우 피크 표지", 'id="rselPeekPrev"' in idx and 'id="rselPeekNext"' in idx)
    check("index.html 난이도 3버튼(쉬움·중간·어려움)", all(
        f'data-lanes="{n}"' in idx for n in (1, 2, 3)) and '쉬움' in idx and '어려움' in idx)
    check("index.html ▶ 게임 시작(#rselStart)", 'id="rselStart"' in idx)
    check("index.html 컨트롤 바 🎵 곡 선택(#btnRhythmSelect)", 'id="btnRhythmSelect"' in idx)
    check("index.html 결과 화면 🎵 곡 선택(#rbSongPick)", 'id="rbSongPick"' in idx)
    check("index.html 싱크 테스트 모달(#syncTestModal)", 'id="syncTestModal"' in idx)
    check("index.html 싱크 테스트 4박자 점(#stDots)", 'id="stDots"' in idx and 'data-b="4"' in idx)
    check("index.html 싱크 테스트 큰 버튼(#stBig)", 'id="stBig"' in idx)
    check("index.html 싱크 테스트 적용/다시(#stApply·#stRetry)", 'id="stApply"' in idx and 'id="stRetry"' in idx)
    check("index.html 곡 선택 중 컨트롤 바 숨김 규칙",
          "body.rhythm-selecting .ctlbar{display:none" in idx)
    check("index.html 가로 폰 곡 선택 그리드 규칙", "@media (max-height:540px)" in idx and "body.rhythm-selecting .rhythm-select{display:grid}" in idx)
    check("sensor.html 싱크 테스트 타격 전송", "syncTestLive()" in sen and "child('syncTest')" in sen)


# ---------------------------------------------------------------- 헬퍼 (페이지 안)
HELPERS = r"""
window.__tapLog = [];
window.clearTestRoom = function () {
  try {
    if (SK.App.roomRef) SK.App.roomRef.update({
      state: { mode: 'speed', phase: 'idle', updatedAt: SK.now(), matchId: '' },
      red: null, blue: null, result: null, settings: null, presets: null,
      syncTest: null,
      trigger: { cmd: 'reset', at: SK.now(), seq: 99 }
    });
  } catch (e) {}
};
window.tapBox = function (sel) {
  var e = document.querySelector(sel);
  if (!e) return null;
  var r = e.getBoundingClientRect();
  return { x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2),
           w: Math.round(r.width), h: Math.round(r.height),
           left: Math.round(r.x), top: Math.round(r.y), right: Math.round(r.right), bottom: Math.round(r.bottom) };
};
window.hitCount = function (team) {
  var d = (SK.App.data && SK.App.data[team] && SK.App.data[team].hits) || {};
  var l = (SK.App.local && SK.App.local.hits[team]) || {};
  return Object.keys(d).length + Object.keys(l).length;
};
window.selectBoxes = function () {
  var b = function (s) { return tapBox(s); };
  return {
    stage: b('#rhythmStage'), sel: b('#rhythmSelect'), head: b('.rs-head'), car: b('.rs-car'),
    cover: b('#rselCoverBtn'), prev: b('#rselPeekPrev'), next: b('#rselPeekNext'),
    info: b('.rs-info'), diff: b('#rselDiff'), foot: b('.rs-foot'), start: b('#rselStart'),
    sync: b('#rselSync'), load: b('#rselLoad'),
    vw: innerWidth, vh: innerHeight,
    docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight,
    scrollH: document.querySelector('#rhythmSelect').scrollHeight,
    clientH: document.querySelector('#rhythmSelect').clientHeight,
    ctl: getComputedStyle(document.querySelector('.ctlbar')).display,
    cabs: getComputedStyle(document.querySelector('#rhythmCabs')).display
  };
};
window.coverLoaded = function (sel) {
  var i = document.querySelector(sel || '#rselCover');
  return !!(i && i.complete && i.naturalWidth > 0);
};
window.dupIds = function () {
  var seen = {}, dup = [];
  [].slice.call(document.querySelectorAll('[id]')).forEach(function (e) {
    if (seen[e.id]) { if (dup.indexOf(e.id) < 0) dup.push(e.id); }
    seen[e.id] = 1;
  });
  return dup;
};
window.noteWidth = function () {
  var n = document.querySelector('#rhythmNotesRed .rc-note');
  return n ? Math.round(parseFloat(n.style.width) * 10) / 10 : 0;
};
"""


def open_page(browser, w, h, has_touch=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, reduced_motion="no-preference", has_touch=has_touch)
    ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}'); localStorage.removeItem('sk_settings_v1');}}catch(e){{}}")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
    page.wait_for_function("() => window.SK && SK.App", timeout=20000)
    page.evaluate(HELPERS)
    page.wait_for_timeout(450)
    return ctx, page, errs


def tap(page, sel):
    box = page.evaluate("(s) => tapBox(s)", sel)
    if not box:
        return None
    page.mouse.click(box["x"], box["y"])
    return box


def wait_select_cover(page):
    page.wait_for_function("() => coverLoaded('#rselCover')", timeout=8000)


def wait_running(page, mode=None, timeout=14000):
    cond = "() => SK.App.run && (SK.App.run.phase === 'running'"
    if mode:
        cond += f" && SK.App.run.mode === '{mode}'"
    cond += ")"
    page.wait_for_function(cond, timeout=timeout)


# ---------------------------------------------------------------- main
def main():
    serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("2. 게임 규칙 단위 테스트 (싱크 테스트 계산 · 앨범 표지 포함)")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=40000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 620개 이상", summ and summ["total"] >= 620, str(summ and summ["total"]))
        tctx.close()

        # ---------------------------------------------------------- 홈 (회귀)
        section("3. 홈 7카드 · 중복 id 없음 (회귀)")
        ctx, page, errs = open_page(browser, 1600, 900)
        home = page.evaluate("""() => ({
          n: document.querySelectorAll('.mode-card').length,
          modes: [].slice.call(document.querySelectorAll('.mode-card')).map(c => c.dataset.mode),
          dup: dupIds(), docW: document.documentElement.scrollWidth, winW: innerWidth
        })""")
        check("홈 카드 7개", home["n"] == 7, str(home["n"]))
        check("홈 카드 모드 목록", home["modes"] == ["speed", "reaction", "target", "relay", "run", "rhythm", "ranking"], ",".join(home["modes"]))
        check("중복 id 없음", not home["dup"], str(home["dup"]))
        check("가로 스크롤 없음", home["docW"] <= home["winW"] + 1, str(home["docW"]))

        # ---------------------------------------------------------- 4. 곡 선택
        section("4. 💿 곡 선택 — 홈 카드 → 앨범 캐러셀")
        page.click('.mode-card[data-mode="rhythm"] .mc-go[data-start="rhythm"]')
        page.wait_for_timeout(600)
        wait_select_cover(page)
        st = page.evaluate("() => ({ showing: SK.rhythm.select.showing(), state: SK.rhythm.select.state(), boxes: selectBoxes(), cls: document.body.className })")
        check("홈 카드로 들어가면 곡 선택 화면", st["showing"], st["cls"])
        check("곡 선택 화면이 화면 안에 보임", st["boxes"]["sel"] and st["boxes"]["sel"]["w"] > 400 and st["boxes"]["sel"]["h"] > 300,
              json.dumps(st["boxes"]["sel"]))
        check("곡 선택 중 캐비닛 숨김", st["boxes"]["cabs"] == "none", st["boxes"]["cabs"])
        check("곡 선택 중 컨트롤 바 숨김", st["boxes"]["ctl"] == "none", st["boxes"]["ctl"])
        check("곡 3개(기본·빠른·케이팝)", st["state"]["count"] == 3 and st["state"]["ids"] == ["basic", "fast", "kpop"], json.dumps(st["state"]["ids"]))
        check("처음 곡 = 기본 비트 110", st["state"]["id"] == "basic" and "기본" in st["state"]["song"], json.dumps(st["state"]["song"], ensure_ascii=False))
        check("가운데 표지 = album-basic110.png", st["state"]["coverSrc"].endswith("album-basic110.png"), st["state"]["coverSrc"])
        check("좌 피크 = 케이팝(마지막 곡)", st["state"]["prevCover"].endswith("album-kpop43.png"), st["state"]["prevCover"])
        check("우 피크 = 빠른 비트", st["state"]["nextCover"].endswith("album-fast130.png"), st["state"]["nextCover"])
        check("목록 정보에 BPM·길이·박자 수", "BPM 110" in st["state"]["meta"] and "0:30" in st["state"]["meta"] and "박자" in st["state"]["meta"],
              st["state"]["meta"])
        check("난이도 기본 = 중간(2줄)", st["state"]["lanes"] == 2, str(st["state"]["lanes"]))
        check("표지가 실제로 로드됨", page.evaluate("() => coverLoaded('#rselCover')"))
        check("피크 표지도 로드됨", page.evaluate("() => coverLoaded('#rselPeekNextImg') && coverLoaded('#rselPeekPrevImg')"))
        check("▶ 게임 시작 버튼 보임", st["boxes"]["start"] and st["boxes"]["start"]["h"] > 20, json.dumps(st["boxes"]["start"]))

        # ▶ 로 다음 곡
        page.click("#rselNext"); page.wait_for_timeout(350)
        s2 = page.evaluate("() => SK.rhythm.select.state()")
        check("▶ → 빠른 비트 130", s2["id"] == "fast" and s2["coverSrc"].endswith("album-fast130.png"), json.dumps(s2, ensure_ascii=False))
        check("▶ 뒤 좌 피크 = 기본 비트", s2["prevCover"].endswith("album-basic110.png"), s2["prevCover"])
        check("▶ 뒤 우 피크 = 케이팝", s2["nextCover"].endswith("album-kpop43.png"), s2["nextCover"])
        page.click("#rselNext"); page.wait_for_timeout(350)
        s3 = page.evaluate("() => SK.rhythm.select.state()")
        check("▶▶ → 케이팝 43초", s3["id"] == "kpop" and "케이팝" in s3["song"], json.dumps(s3["song"], ensure_ascii=False))
        check("케이팝 길이 0:45·BPM 135", "0:45" in s3["meta"] and "135" in s3["meta"], s3["meta"])
        page.click("#rselNext"); page.wait_for_timeout(350)
        s4 = page.evaluate("() => SK.rhythm.select.state()")
        check("마지막에서 ▶ → 처음으로 돌아옴", s4["id"] == "basic", s4["id"])
        page.click("#rselPrev"); page.wait_for_timeout(350)
        s5 = page.evaluate("() => SK.rhythm.select.state()")
        check("◀ → 마지막 곡(케이팝)", s5["id"] == "kpop", s5["id"])
        page.click("#rselPeekNext"); page.wait_for_timeout(350)
        s6 = page.evaluate("() => SK.rhythm.select.state()")
        check("우 피크 표지 클릭 → 다음 곡", s6["id"] == "basic", s6["id"])
        page.keyboard.press("ArrowRight"); page.wait_for_timeout(350)
        s7 = page.evaluate("() => SK.rhythm.select.state()")
        check("키보드 → 로 다음 곡", s7["id"] == "fast", s7["id"])
        page.keyboard.press("ArrowLeft"); page.wait_for_timeout(350)
        s8 = page.evaluate("() => SK.rhythm.select.state()")
        check("키보드 ← 로 이전 곡", s8["id"] == "basic", s8["id"])
        page.click("#rselCoverBtn"); page.wait_for_timeout(350)
        s9 = page.evaluate("() => SK.rhythm.select.state()")
        check("가운데 표지 클릭 → 다음 곡", s9["id"] == "fast", s9["id"])
        page.click("#rselPeekPrev"); page.wait_for_timeout(300)
        check("좌 피크 표지 클릭 → 이전 곡", page.evaluate("() => SK.rhythm.select.state()")["id"] == "basic")

        # 난이도
        for lanes, label in ((1, "쉬움"), (3, "어려움"), (2, "중간")):
            page.click(f'#rselDiff [data-lanes="{lanes}"]')
            page.wait_for_timeout(300)
            d = page.evaluate("""() => ({
              lanes: SK.rhythm.select.lanes(),
              runLanes: SK.App.run && SK.App.run.rhythmLanes,
              saved: (function(){ try { return JSON.parse(localStorage.getItem('sk_settings_v1') || '{}').rhythmLanes; } catch(e){ return null; } })(),
              on: (document.querySelector('#rselDiff .rs-diff-btn.on') || {}).textContent,
              noteW: noteWidth()
            })""")
            check(f"난이도 {label} → {lanes}줄", d["lanes"] == lanes and d["runLanes"] == lanes, json.dumps(d, ensure_ascii=False))
            check(f"난이도 {label} 버튼이 켜짐", label in (d["on"] or ""), str(d["on"]))
            check(f"난이도 {label} 저장(localStorage)", d["saved"] == lanes, str(d["saved"]))
        widths = {}
        for lanes in (1, 2, 3):
            page.evaluate(f"() => SK.rhythm.select.lanes({lanes})")
            page.wait_for_timeout(200)
            widths[lanes] = page.evaluate("() => noteWidth()")
        check("줄 수에 따라 노트 폭 46/38/28%", widths == {1: 46.0, 2: 38.0, 3: 28.0}, json.dumps(widths))
        page.evaluate("() => SK.rhythm.select.lanes(2)")

        # 1인/2인
        page.click('#rselMode [data-rs-solo="1"]'); page.wait_for_timeout(350)
        solo = page.evaluate("() => ({ solo: SK.rhythm.select.solo(), run: SK.App.run && SK.App.run.rhythmSolo, cls: document.body.className })")
        check("1인 토글 → run.rhythmSolo", solo["solo"] and solo["run"], json.dumps(solo))
        page.click('#rselMode [data-rs-solo="0"]'); page.wait_for_timeout(350)
        duo = page.evaluate("() => ({ solo: SK.rhythm.select.solo(), run: SK.App.run && SK.App.run.rhythmSolo })")
        check("2인 토글 → 홍·청 대결", (not duo["solo"]) and (duo["run"] is False), json.dumps(duo))

        # ---------------------------------------------------------- 5. 싱크 테스트
        section("5. 🎯 싱크 테스트 — 4박자 × 4회 · 추천 싱크 적용")
        page.evaluate("() => SK.rhythm.sync(0)")
        page.click("#rselSync")
        page.wait_for_timeout(400)
        st0 = page.evaluate("() => ({ st: SK.rhythm.syncTest.state(), plan: SK.rhythm.syncTest.plan(), boxes: { modal: tapBox('#syncTestModal .modal-card'), big: tapBox('#stBig') } })")
        check("곡 선택의 🎯 싱크 버튼 → 모달 열림", st0["st"]["modal"], json.dumps(st0["st"], ensure_ascii=False))
        check("4회 × 4박자(500ms) 계획", st0["plan"]["rounds"] == 4 and st0["plan"]["beatMs"] == 500 and len(st0["plan"]["beats"]) == 4,
              json.dumps(st0["plan"]))
        check("4번째 박자 간격 2000ms", all(abs((st0["plan"]["beats"][i + 1] - st0["plan"]["beats"][i]) - 2000) < 2 for i in range(3)),
              str(st0["plan"]["beats"]))
        check("큰 버튼이 보임", st0["boxes"]["big"] and st0["boxes"]["big"]["h"] >= 40, json.dumps(st0["boxes"]["big"]))
        check("4박자 점 4개 보임", page.evaluate("() => [].slice.call(document.querySelectorAll('#stDots i')).filter(e => e.getBoundingClientRect().height > 10).length") == 4)

        # +60ms 로 4회 자동 탭
        page.evaluate("() => SK.rhythm.syncTest.schedule([60, 60, 60, 60])")
        # 박자 점이 켜진 순간을 잡아 캡처 (4박자 UI 가 보이는 화면)
        dots_err = ""
        try:
            page.wait_for_function("() => document.querySelectorAll('#stDots i.on').length > 0", timeout=6000, polling=20)
            dots_lit = page.evaluate("() => [].slice.call(document.querySelectorAll('#stDots i.on')).length")
            page.screenshot(path=SHOT_SYNC)
        except Exception as ex:
            dots_lit = 0
            dots_err = str(ex).splitlines()[0]
            page.screenshot(path=SHOT_SYNC)
        check("측정 중 4박자 점이 켜짐", dots_lit >= 1, f"{dots_lit} {dots_err}")
        page.wait_for_timeout(st0["plan"]["rounds"] * 2000 + 1500)
        res = page.evaluate("() => SK.rhythm.syncTest.state()")
        print("   · 측정:", json.dumps(res["samples"]), json.dumps(res["result"], ensure_ascii=False))
        check("4회 모두 측정됨", all(v is not None for v in res["samples"]), str(res["samples"]))
        check("각 회차 오차 ≈ +60ms", all(abs(v - 60) <= 25 for v in res["samples"] if v is not None), str(res["samples"]))
        check("추천 싱크 = +60ms", res["result"] and res["result"]["sync"] == 60, json.dumps(res["result"], ensure_ascii=False))
        check("'이 값으로 맞추기' 버튼 보임", res["applyVisible"], json.dumps(res))
        page.screenshot(path=SHOT_SYNC_RES)
        applied = page.evaluate("() => SK.rhythm.syncTest.apply()")
        page.wait_for_timeout(400)
        check("적용 → rhythmSync = 60", applied == 60, str(applied))
        saved_sync = page.evaluate("() => { try { return JSON.parse(localStorage.getItem('sk_settings_v1') || '{}').rhythmSync; } catch(e) { return null; } }")
        check("적용 → localStorage 에 저장", saved_sync == 60, str(saved_sync))
        check("적용 뒤 모달 닫힘", not page.evaluate("() => !!document.querySelector('#syncTestModal.show')"))
        check("곡 선택의 🎯 싱크 표시 +60ms", page.evaluate("() => (document.querySelector('#rselSync b') || {}).textContent") == "+60ms",
              page.evaluate("() => (document.querySelector('#rselSync b') || {}).textContent"))

        # 놓친 회차 · 한 박자 어긋난 값은 버림
        page.evaluate("() => SK.rhythm.syncTest.open()")
        page.wait_for_timeout(300)
        page.evaluate("() => SK.rhythm.syncTest.input(SK.rhythm.syncTest.plan().beats[0] + 80)")
        page.evaluate("() => SK.rhythm.syncTest.input(SK.rhythm.syncTest.plan().beats[1] - 520)")  # 3번째 박자쯤 = 한 박자 어긋남
        page.evaluate("() => SK.rhythm.syncTest.input(SK.rhythm.syncTest.plan().beats[2] + 90)")
        partial = page.evaluate("() => SK.rhythm.syncTest.finish()")
        print("   · 부분 측정:", json.dumps(partial, ensure_ascii=False))
        check("한 박자 어긋난 타격은 버림", partial["used"] == 2 and partial["dropped"] >= 1, json.dumps(partial, ensure_ascii=False))
        check("남은 2회로 추천(+80~90 → +80/+90)", partial["sync"] in (80, 90), json.dumps(partial, ensure_ascii=False))
        check("↻ 다시 측정 버튼 있음", page.evaluate("() => !!document.querySelector('#stRetry')"))
        page.click("#stRetry")
        page.wait_for_timeout(400)
        retry = page.evaluate("() => SK.rhythm.syncTest.state()")
        check("↻ 다시 측정 → 새로 시작(활성)", retry["active"] and all(v is None for v in retry["samples"]), json.dumps(retry))
        page.click("#syncTestModal .close-x")
        page.wait_for_timeout(300)
        check("닫기 → 모달 닫힘 · 타이머 정지", (not page.evaluate("() => !!document.querySelector('#syncTestModal.show')")) and
              (not page.evaluate("() => SK.rhythm.syncTest.state()['active']")))
        check("닫으면 방의 syncTest 표시도 지움",
              page.evaluate("() => SK.App.roomRef ? SK.App.roomRef.child('syncTest').once('value').then(s => s.val()) : null") in (None, False))

        # 센서(미트 폰) 타격도 측정되는지 — 미트 폰 페이지를 같은 방으로 열어 실제 타격 전송
        section("5b. 🎯 싱크 테스트 — 미트 폰 센서 타격")
        sctx = browser.new_context(viewport={"width": 780, "height": 600}, has_touch=True)
        sctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        sp = sctx.new_page()
        serrs = []
        sp.on("pageerror", lambda e: serrs.append(str(e)))
        sp.goto(f"{BASE}/smart-kicker/sensor.html?room={ROOM}&team=red", wait_until="load")
        sp.wait_for_function("() => window.SKSensor && SKSensor.App", timeout=20000)
        sp.wait_for_timeout(1600)
        page.evaluate("() => SK.rhythm.syncTest.open()")
        page.wait_for_timeout(500)
        flag = page.evaluate("() => SK.App.roomRef ? SK.App.roomRef.child('syncTest/active').once('value').then(s => s.val()) : null")
        check("테스트 중 방에 syncTest.active 표시", flag is True, str(flag))
        seen = sp.evaluate("() => !!(SKSensor.App.syncTest && SKSensor.App.syncTest.active)")
        check("미트 폰이 syncTest 표시를 받음", seen, str(seen))
        before_hits = page.evaluate("() => hitCount('red')")
        plan = page.evaluate("() => SK.rhythm.syncTest.plan()")
        # 전광판 시계(SK.now) ↔ 이 페이지 Date.now 차이를 반영해 미트 폰에서 같은 순간에 칩니다
        waits = page.evaluate("() => SK.rhythm.syncTest.plan().beats.map(b => b + 70 - SK.now())")
        sp.evaluate("""() => {
          const waits = SKWAITS;
          waits.forEach(function (w) {
            setTimeout(function () { try { SKSensor.hit(); } catch (e) {} }, Math.max(0, w));
          });
          return waits.length;
        }""".replace("SKWAITS", json.dumps(waits)))
        page.wait_for_timeout(plan["rounds"] * 2000 + 1500)
        sensor_res = page.evaluate("() => SK.rhythm.syncTest.state()")
        print("   · 센서 측정:", json.dumps(sensor_res["samples"]), json.dumps(sensor_res["result"], ensure_ascii=False))
        after_hits = page.evaluate("() => hitCount('red')")
        check("미트 폰 타격이 전광판에 도착", after_hits > before_hits, f"{before_hits} → {after_hits}")
        check("센서 타격으로 싱크 측정됨", sensor_res["result"] and sensor_res["result"]["used"] >= 2, json.dumps(sensor_res["result"], ensure_ascii=False))
        check("센서 측정값 ≈ +70ms", sensor_res["result"] and abs(sensor_res["result"]["sync"] - 70) <= 30, json.dumps(sensor_res["result"], ensure_ascii=False))
        page.evaluate("() => { try { SK.rhythm.syncTest.close(); } catch (e) {} }")
        sctx.close()

        # ---------------------------------------------------------- 6. 게임 시작
        section("6. ▶ 게임 시작 → 몰입 화면 · 결과 → 🎵 곡 선택")
        page.evaluate("() => { SK.rhythm.sync(0); SK.rhythm.select.lanes(3); }")
        page.wait_for_timeout(250)
        page.click("#rselStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'countdown'", timeout=6000)
        page.wait_for_timeout(250)
        started = page.evaluate("""() => ({
          cls: document.body.className, phase: SK.App.run.phase,
          select: document.querySelector('#rhythmSelect') ? getComputedStyle(document.querySelector('#rhythmSelect')).display : 'gone',
          ctl: getComputedStyle(document.querySelector('.ctlbar')).display,
          float: getComputedStyle(document.querySelector('#rhythmFloatBar')).display,
          lanes: SK.rhythm.state().lanes, solo: SK.rhythm.state().solo, track: SK.rhythm.state().track
        })""")
        check("게임 시작 → 카운트다운", started["phase"] == "countdown", json.dumps(started, ensure_ascii=False))
        check("게임 시작 → 곡 선택 화면 사라짐", started["select"] in ("none", "gone"), str(started["select"]))
        check("게임 시작 → 몰입 화면(컨트롤 바 숨김·정지/리셋 알약)", started["ctl"] == "none" and started["float"] == "flex",
              f"{started['ctl']}/{started['float']}")
        check("고른 난이도(3줄)로 시작", started["lanes"] == 3, str(started["lanes"]))
        check("고른 곡(기본)으로 시작", started["track"] == "basic", started["track"])
        wait_running(page, "rhythm")
        page.wait_for_timeout(700)
        play = page.evaluate("""() => ({
          cls: document.body.className,
          cab: (function(){ var e=document.querySelector('#rhythmCabRed'); var r=e.getBoundingClientRect(); return {w:Math.round(r.width),h:Math.round(r.height)}; })(),
          sel: getComputedStyle(document.querySelector('#rhythmSelect')).display
        })""")
        check("경기 중 곡 선택 화면 숨김", play["sel"] == "none", play["sel"])
        check("경기 중 캐비닛 9:14", abs(play["cab"]["w"] / play["cab"]["h"] - 9 / 14) < 0.03, json.dumps(play["cab"]))
        before = page.evaluate("() => hitCount('red')")
        tap(page, "#rhythmCabRed")
        page.wait_for_timeout(300)
        check("경기 중 캐비닛 터치 → 홍 타격", page.evaluate("() => hitCount('red')") > before)

        # 몇 개는 박자에 딱, 몇 개는 조금 늦게, 몇 개는 놓쳐서 PERFECT/GOOD/MISS 가 모두 나오게
        planned = page.evaluate("""() => {
          const run = SK.App.run; if (!run) return 0;
          const ch = SK.rhythm.chart();
          const song = SK.now() - run.startAt;
          const upcoming = ch.notes.filter(n => n > song + 200).slice(0, 16);
          upcoming.forEach(function (n, i) {
            if (i % 3 === 2) return;                     // 남겨 두면 지나가며 MISS
            var late = (i % 5 === 1) ? 240 : 0;           // 일부는 늦게 (GOOD)
            setTimeout(function () { try { SK.testHit('red'); } catch (e) {} },
              Math.max(0, run.startAt + n - SK.now() + late));
          });
          return upcoming.length;
        }""")
        print("   · 결과 화면용 타격 예약:", planned)
        page.wait_for_timeout(7200)
        page.evaluate("() => SK.rhythm.finish()")
        page.wait_for_timeout(900)
        res_layout = page.evaluate("""() => {
          const col = document.querySelector('#rrColRed');
          const box = s => { const e = col.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect();
            return { top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height) }; };
          return {
            labels: [].slice.call(col.querySelectorAll('.rr-stats span')).map(e => e.textContent.trim()),
            values: {
              perfect: col.querySelector('#rrPerfectRed').textContent,
              good: col.querySelector('#rrGoodRed').textContent,
              miss: col.querySelector('#rrMissRed').textContent,
              combo: col.querySelector('#rrComboRed').textContent,
              acc: col.querySelector('#rrAccRed').textContent,
              score: col.querySelector('#rrScoreRed').textContent
            },
            stats: box('.rr-stats'), fin: box('.rr-final'),
            grade: (col.querySelector('.rr-grade') || {}).textContent,
            gradeCls: (col.querySelector('.rr-grade') || {}).className,
            rankText: (col.querySelector('.rr-rank span') || {}).textContent,
            order: [].slice.call(col.children).map(e => e.tagName + '.' + e.className)
          };
        }""")
        print("   · 결과 화면:", json.dumps(res_layout, ensure_ascii=False))
        page.screenshot(path=SHOT_RESULT)
        check("결과 세부 기록 순서 PERFECT→GOOD→MISS→최대 콤보→정확도",
              res_layout["labels"] == ["PERFECT", "GOOD", "MISS", "최대 콤보", "정확도"], str(res_layout["labels"]))
        check("세부 기록이 최종 점수보다 위", res_layout["stats"] and res_layout["fin"] and
              res_layout["stats"]["bottom"] <= res_layout["fin"]["top"], json.dumps([res_layout["stats"], res_layout["fin"]]))
        check("맨 아래 최종 점수(세 자리 콤마)", re.match(r"^\d{1,3}(,\d{3})*$", res_layout["values"]["score"] or "") is not None and
              res_layout["values"]["score"] != "0", res_layout["values"]["score"])
        check("맨 아래 등급 배지 S~D", res_layout["grade"] in list("SABCD") and ("g-" + res_layout["grade"]) in (res_layout["gradeCls"] or ""),
              json.dumps(res_layout["gradeCls"], ensure_ascii=False))
        check("등급에 한 줄 평 함께", bool(res_layout["rankText"]), str(res_layout["rankText"]))
        check("PERFECT/GOOD/MISS 숫자 표시", all(res_layout["values"][k].isdigit() for k in ("perfect", "good", "miss")),
              json.dumps(res_layout["values"], ensure_ascii=False))
        check("정확도 % 표시", "%" in (res_layout["values"]["acc"] or ""), res_layout["values"]["acc"])
        check("칸 안 순서: 이름 → 기록 → 점수·등급", res_layout["order"][-2:] == ["DIV.rr-stats", "DIV.rr-final"], str(res_layout["order"]))
        done = page.evaluate("""() => ({
          cls: document.body.className,
          pick: !document.querySelector('#rbSongPick').classList.contains('hidden'),
          pickText: document.querySelector('#rbSongPick').textContent.trim(),
          again: !document.querySelector('#rbAgain').classList.contains('hidden')
        })""")
        check("결과 화면에 🎵 곡 선택 버튼", done["pick"] and "곡 선택" in done["pickText"], json.dumps(done, ensure_ascii=False))
        check("결과 화면에 ↻ 다시 하기", done["again"], json.dumps(done, ensure_ascii=False))
        page.click("#rbSongPick")
        page.wait_for_timeout(700)
        back = page.evaluate("() => ({ showing: SK.rhythm.select.showing(), phase: SK.App.run && SK.App.run.phase, bar: document.querySelector('#resultBar').classList.contains('show'), cls: document.body.className })")
        check("결과 → 🎵 곡 선택 → 곡 선택 화면 복귀", back["showing"] and back["phase"] == "idle", json.dumps(back, ensure_ascii=False))
        check("곡 선택 복귀 시 결과 바·몰입 클래스 정리", not back["bar"] and "focus-play" not in back["cls"], back["cls"])

        # 컨트롤 바(대기 상태)의 🎵 곡 선택 · 퀵바 🎯 싱크 테스트
        page.evaluate("() => SK.rhythm.start({ immediate: true, track: 'fast', select: false })")
        wait_running(page, "rhythm")
        page.wait_for_timeout(400)
        page.evaluate("() => { try { document.querySelector('#btnRhythmFloatStop').click(); } catch (e) {} }")
        page.wait_for_timeout(600)
        idle_bar = page.evaluate("""() => ({
          ctl: getComputedStyle(document.querySelector('.ctlbar')).display,
          pick: getComputedStyle(document.querySelector('#btnRhythmSelect')).display,
          syncBtn: !!document.querySelector('#quickSet [data-quick="rhythmSyncTest"]')
        })""")
        check("리듬 대기 중 컨트롤 바에 🎵 곡 선택 보임", idle_bar["ctl"] != "none" and idle_bar["pick"] != "none",
              json.dumps(idle_bar))
        check("리듬 퀵바에 🎯 싱크 테스트 버튼", idle_bar["syncBtn"], json.dumps(idle_bar))
        page.click('#quickSet [data-quick="rhythmSyncTest"]')
        page.wait_for_timeout(500)
        check("퀵바 🎯 싱크 테스트 → 모달 열림", page.evaluate("() => SK.rhythm.syncTest.state()['modal']"))
        page.click("#syncTestModal .close-x")
        page.wait_for_timeout(400)
        # 컨트롤 바 🎵 곡 선택 → 곡 선택 화면 (방금 고른 곡부터)
        page.click("#btnRhythmSelect")
        page.wait_for_timeout(600)
        from_ctl = page.evaluate("() => ({ showing: SK.rhythm.select.showing(), phase: SK.App.run && SK.App.run.phase, id: SK.rhythm.select.state().id })")
        check("컨트롤 바 🎵 곡 선택 → 곡 선택 화면", from_ctl["showing"] and from_ctl["phase"] == "idle", json.dumps(from_ctl))
        check("곡 선택 화면은 방금 고른 곡(빠른)부터", from_ctl["id"] == "fast", json.dumps(from_ctl))
        # 곡 선택 화면에서 메인으로
        page.click("#rselHome")
        page.wait_for_timeout(500)
        home2 = page.evaluate("() => ({ cls: document.body.className, ctl: getComputedStyle(document.querySelector('.ctlbar')).display })")
        check("← 메인 → 홈 복귀", "view-home" in home2["cls"] and "rhythm-selecting" not in home2["cls"], home2["cls"])
        check("JS 오류 0건(곡 선택·싱크 테스트)", not errs, "; ".join(errs[:4]))

        # 다른 모드는 곡 선택 없이 바로 (회귀)
        page.evaluate("() => SK.startGame('speed', { immediate: false })")
        page.wait_for_timeout(400)
        spd = page.evaluate("() => ({ cls: document.body.className, sel: getComputedStyle(document.querySelector('#rhythmSelect')).display })")
        check("회귀: 스피드는 곡 선택 없이 바로", "rhythm-selecting" not in spd["cls"] and spd["sel"] == "none", json.dumps(spd))
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)

        # ---------------------------------------------------------- 7. 화면 맞춤
        section("7. 화면 맞춤 — 데스크·노트북·가로 폰")
        for w, h in ((1600, 900), (1366, 768), (850, 400), (941, 456)):
            tag = f"{w}x{h}"
            c2 = browser.new_context(viewport={"width": w, "height": h}, has_touch=(w < 1000))
            c2.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
            pg = c2.new_page()
            e2 = []
            pg.on("pageerror", lambda e: e2.append(str(e)))
            pg.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
            pg.wait_for_function("() => window.SK && SK.App", timeout=20000)
            pg.evaluate(HELPERS)
            pg.wait_for_timeout(400)
            pg.evaluate("() => SK.startGame('rhythm', {})")
            pg.wait_for_timeout(900)
            pg.wait_for_function("() => coverLoaded('#rselCover')", timeout=8000)
            bx = pg.evaluate("() => selectBoxes()")
            print("   · " + tag + " " + json.dumps({k: bx[k] for k in ("scrollH", "clientH", "docW", "docH")}))
            check(f"{tag}: 세로 스크롤 없음", bx["scrollH"] <= bx["clientH"] + 1, f"{bx['scrollH']} > {bx['clientH']}")
            check(f"{tag}: 가로 넘침 없음", bx["docW"] <= bx["vw"] + 1, f"{bx['docW']} > {bx['vw']}")
            inside = lambda k: bx[k] and bx[k]["left"] >= -1 and bx[k]["top"] >= -1 and bx[k]["right"] <= bx["vw"] + 1 and bx[k]["bottom"] <= bx["vh"] + 1
            for key in ("sel", "car", "cover", "info", "diff", "foot", "start", "sync", "load"):
                check(f"{tag}: {key} 화면 안", inside(key), json.dumps(bx[key]))
            check(f"{tag}: 표지가 충분히 큼 (높이 {bx['cover']['h']}px)", bx["cover"]["h"] >= 96, str(bx["cover"]["h"]))
            check(f"{tag}: 좌우 피크 표지 보임", bx["prev"]["w"] >= 20 and bx["next"]["w"] >= 20, json.dumps([bx["prev"], bx["next"]]))
            check(f"{tag}: ▶ 게임 시작 버튼 눌릴 크기", bx["start"]["h"] >= 24 and bx["start"]["w"] >= 60, json.dumps(bx["start"]))
            if w == 1600:
                pg.screenshot(path=SHOT_DESK)
            if w == 850:
                pg.screenshot(path=SHOT_MOBILE)
            check(f"{tag}: JS 오류 0건", not e2, "; ".join(e2[:2]))
            pg.evaluate("() => SK.stopGame()")
            pg.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            c2.close()

        # ---------------------------------------------------------- 방 정리
        if page.evaluate("() => !!SK.App.db"):
            page.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
            page.wait_for_timeout(300)
            page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            page.wait_for_timeout(500)
            left = page.evaluate("() => SK.App.roomRef.once('value').then(s => s.val())") or {}
            check("테스트 방 정리", left.get("result") is None and not (left.get("red") or {}).get("hits") and left.get("syncTest") is None,
                  str(left)[:160])
        ctx.close()
        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, ok, d in results if not ok]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_DESK, SHOT_MOBILE, SHOT_SYNC, SHOT_SYNC_RES, SHOT_RESULT)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
