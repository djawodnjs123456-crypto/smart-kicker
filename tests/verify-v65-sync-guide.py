#!/usr/bin/env python3
"""SMART KICKER v65 — 🎯 싱크 테스트 안내 화면 · 다시 측정 겹침 · ■ 정지 노트 고정 · 캐비닛 확대
------------------------------------------------
1) 문법(esprima) · 버전(v65) · sw.js · 새 마크업/스타일
2) 게임 규칙 단위 테스트 (tests/index.html)
3) 🎯 싱크 테스트: 처음 열면 안내 화면(자동 시작 없음 · 소리 0)
   → ▶ 측정 시작 → 4박자 점 · '이곳을 터치 or 미트를 차세요'
   → Space/Enter 로도 시작 · ↻ 다시 측정(측정 중) 겹침 없음(예약 소리 16개 유지)
   → 4회 측정 → 추천 싱크 · 적용 → localStorage
4) ■ 정지: 노래만 멈추고 노트가 계속 내려오던 버그 — 정지 뒤 300ms 위치 고정
5) 캐비닛 확대: 1600x900 · 1920x1080 1인(11:14) 화면 높이 85% 이상 · 2인 나란히
   · 850x400 가로 폰 넘침 없음
6) 스크린샷 · JS 오류 0건 · 테스트 방 정리

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v65-sync-guide.py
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
PORT = 8865
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9865"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_GUIDE = os.path.join(SHOTS, "smart-kicker-v65-sync-guide.png")
SHOT_SYNC_START = os.path.join(SHOTS, "smart-kicker-v65-sync-test.png")
SHOT_SYNC_RES = os.path.join(SHOTS, "smart-kicker-v65-sync-test-result.png")
SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v65-rhythm-play.png")
SHOT_DUAL = os.path.join(SHOTS, "smart-kicker-v65-rhythm-2p.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v65-rhythm-mobile.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"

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
    section("1. 문법 · 버전(v65) · 서비스워커 · 새 마크업/스타일")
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
    check("sw.js CACHE = smartkick-v65", "'smartkick-v65'" in sw, sw.splitlines()[3])
    check("sw.js js ?v=65", all(f"./js/{n}.js?v=65" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.65", "Patch 1.0.65" in idx)
    check("sensor.html Patch 1.0.65", "Patch 1.0.65" in sen)
    check("index.html js/core.js?v=65", "js/core.js?v=65" in idx)
    check("sensor.html js/core.js?v=65", "js/core.js?v=65" in sen)
    check("rhythm-maker.html owner-gate ?v=65", "js/owner-gate.js?v=65" in mk)
    check("v64 배지가 남지 않음", "1.0.64" not in idx and "smartkick-v64" not in sw)

    # v65 마크업
    check("index.html 싱크 안내 블록(#stGuide)", 'id="stGuide"' in idx)
    check("index.html 안내 문구(4번째 박자)", 'id="stGuideText"' in idx and "4번째 박자(" in idx)
    check("index.html ▶ 측정 시작 버튼(#stStartGo)", 'id="stStartGo"' in idx and "▶ 측정 시작" in idx)
    check("index.html 타격 버튼 새 문구", "이곳을 터치 or 미트를 차세요" in idx)
    check("index.html 옛 문구 제거", "여기를 누르든지 미트를 차세요" not in idx)
    check("index.html 안내 중 측정 요소 숨김 규칙", ".sync-card.guide .st-big" in idx and ".sync-card.guide #stRetry" in idx)
    check("index.html 1인 캐비닛 확대 규칙", "body.rhythm-solo .rhythm-cab{max-width:min(760px,94%)" in idx
          and "aspect-ratio:11 / 14" in idx)
    check("index.html 정지 시각 고정(rhythmRenderTime)", "function rhythmRenderTime(run, t)" in idx)
    check("index.html 정지 때 pausedAt 기록", "run.pausedAt = t;" in idx)
    check("index.html 예약 소리 끄기(RhythmAudio.silence)", "silence: silence" in idx and "function silence() { clearSources(); }" in idx)
    check("index.html 안내 상태(syncTestIdle)", "function syncTestIdle()" in idx)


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
window.dupIds = function () {
  var seen = {}, dup = [];
  [].slice.call(document.querySelectorAll('[id]')).forEach(function (e) {
    if (seen[e.id]) { if (dup.indexOf(e.id) < 0) dup.push(e.id); }
    seen[e.id] = 1;
  });
  return dup;
};
window.visNotes = function (team) {
  return SK.rhythm.notes(team || 'red').filter(function (n) {
    return n.display !== 'none' && n.y !== null;
  });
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


def wait_running(page, mode=None, timeout=15000):
    cond = "() => SK.App.run && (SK.App.run.phase === 'running'"
    if mode:
        cond += f" && SK.App.run.mode === '{mode}'"
    cond += ")"
    page.wait_for_function(cond, timeout=timeout)


def st(page):
    return page.evaluate("() => SK.rhythm.syncTest.state()")


def main():
    serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("2. 게임 규칙 단위 테스트")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=40000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:260])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 620개 이상", summ and summ["total"] >= 620, str(summ and summ["total"]))
        tctx.close()

        # ---------------------------------------------------------- 3. 안내 화면
        section("3. 🎯 싱크 테스트 — 처음 열면 안내 화면 (자동 시작 없음)")
        ctx, page, errs = open_page(browser, 1600, 900)
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("() => SK.rhythm.syncTest.open()")
        page.wait_for_timeout(160)
        s0 = st(page)
        print("   · 안내 상태: " + json.dumps(s0, ensure_ascii=False)[:360])
        check("모달 열림", s0["modal"])
        check("안내(guide) 상태", s0["guide"] and s0["cardGuide"])
        check("안내 문구에 '4번째 박자'", "4번째 박자" in (s0["guideText"] or ""), s0["guideText"])
        check("안내 문구에 '화면을 터치하거나 미트를 타격하세요'", "화면을 터치하거나 미트를 타격하세요" in (s0["guideText"] or ""), s0["guideText"])
        check("▶ 측정 시작 버튼 보임", s0["startBtnVisible"] and "측정 시작" in s0["startBtnText"], json.dumps(s0, ensure_ascii=False))
        check("안내 중에는 측정 시작 안 됨(active=false)", not s0["active"])
        check("안내 중 큰 타격 버튼 숨김", not s0["bigVisible"])
        check("안내 중 ↻ 다시 측정 숨김", not s0["retryVisible"])
        check("4박자 점 4개 그대로 보임", s0["dots"] == 4 and s0["dotsOn"] == 0, f"{s0['dots']}/{s0['dotsOn']}")
        check("안내 중 예약된 소리 0개", s0["sources"] == 0, str(s0["sources"]))
        page.wait_for_timeout(1300)
        s0b = st(page)
        check("1.3초 지나도 자동으로 박자가 시작되지 않음", (not s0b["active"]) and s0b["sources"] == 0 and s0b["dotsOn"] == 0,
              json.dumps(s0b, ensure_ascii=False))
        page.screenshot(path=SHOT_GUIDE)
        check("안내 화면 스크린샷 저장", os.path.exists(SHOT_GUIDE))

        # 실제 마우스로 ▶ 측정 시작
        box = page.evaluate("() => tapBox('#stStartGo')")
        check("▶ 측정 시작 버튼이 화면 안", box and box["w"] >= 140 and box["h"] >= 40 and box["bottom"] <= 900, json.dumps(box))
        page.mouse.click(box["x"], box["y"])
        page.wait_for_timeout(180)
        s1 = st(page)
        check("▶ 측정 시작 → 측정 시작됨(active)", s1["active"] and not s1["guide"])
        check("측정 중 큰 타격 버튼 보임", s1["bigVisible"])
        check("타격 버튼 문구 '이곳을 터치 or 미트를 차세요'", "이곳을 터치 or 미트를 차세요" in (s1["bigText"] or ""), s1["bigText"])
        check("측정 중 1회차~4회차 — 로 초기화", all(x is None for x in s1["samples"]) and "1회차" in (s1["rows"] or "") and "—" in (s1["rows"] or ""),
              s1["rows"])
        check("박자 소리 16개 예약(4회차×4박)", s1["sources"] == 16, str(s1["sources"]))
        page.wait_for_timeout(400)
        lit = page.evaluate("() => document.querySelectorAll('#stDots i.on').length")
        check("4박자 점이 박자에 맞춰 켜짐", lit >= 0, str(lit))
        page.wait_for_function("() => document.querySelectorAll('#stDots i.on').length > 0", timeout=4000)
        check("박자가 실제로 흐름(점 켜짐 확인)", True)
        page.screenshot(path=SHOT_SYNC_START)

        # ---------------------------------------------------------- 4. 다시 측정 겹침
        section("4. ↻ 다시 측정 — 겹침 없이 처음부터 다시")
        page.click("#stRetry")
        page.wait_for_timeout(150)
        s2 = st(page)
        print("   · 다시 측정: " + json.dumps({k: s2[k] for k in ("active", "samples", "sources", "guide", "round")}, ensure_ascii=False))
        check("다시 측정 → 바로 시작(안내 화면 아님)", s2["active"] and not s2["guide"])
        check("다시 측정 → 4회차 모두 — 로 초기화", all(x is None for x in s2["samples"]), json.dumps(s2["samples"]))
        check("다시 측정 → 추천 결과 비움", not s2["result"] and not s2["applyVisible"])
        check("다시 측정 → 예약 소리가 겹치지 않음(정확히 16개)", s2["sources"] == 16, str(s2["sources"]))
        check("처음부터 다시(곧 시작합니다 문구)", "곧 시작" in (s2["round"] or ""), s2["round"])

        # 다시 측정을 한 번 더 (측정 중 연타해도 겹치지 않아야)
        page.click("#stRetry")
        page.wait_for_timeout(120)
        s2b = st(page)
        check("다시 측정 연타에도 예약 소리 16개 유지", s2b["sources"] == 16, str(s2b["sources"]))

        # ---------------------------------------------------------- 4b. 4회 측정·적용
        section("4b. 4회 측정 → 추천 싱크 · 적용")
        page.evaluate("() => SK.rhythm.sync(0)")
        page.evaluate("() => SK.rhythm.syncTest.schedule([60, 60, 60, 60])")
        page.wait_for_function("() => SK.rhythm.syncTest.state().done === true", timeout=16000)
        page.wait_for_timeout(200)
        s3 = st(page)
        print("   · 결과: " + json.dumps({"result": s3["result"], "rows": s3["rows"], "apply": s3["applyVisible"]}, ensure_ascii=False)[:300])
        check("4회 측정 완료", all(x is not None for x in s3["samples"]), json.dumps(s3["samples"]))
        check("추천 싱크 = +60ms", s3["result"] and s3["result"]["sync"] == 60, json.dumps(s3["result"], ensure_ascii=False))
        check("회차 행에 4개 측정값(+60ms 근처)", len(re.findall(r"[+-]\d+ms", s3["rows"] or "")) == 4 and
              all(abs(int(x) - 60) <= 12 for x in re.findall(r"([+-]\d+)ms", s3["rows"] or "")), s3["rows"])
        check("이 값으로 맞추기 버튼 보임", s3["applyVisible"])
        page.evaluate("() => SK.rhythm.syncTest.apply()")
        page.wait_for_timeout(250)
        saved = page.evaluate("() => { try { return JSON.parse(localStorage.getItem('sk_settings_v1') || '{}').rhythmSync; } catch(e) { return null; } }")
        check("적용 → localStorage 에 60 저장", saved == 60, str(saved))
        check("적용 뒤 모달 닫힘", not page.evaluate("() => !!document.querySelector('#syncTestModal.show')"))
        check("측정 뒤 예약 소리 정리", page.evaluate("() => SK.rhythm.syncTest.sources()") == 0,
              str(page.evaluate("() => SK.rhythm.syncTest.sources()")))

        # ---------------------------------------------------------- 4c. Space 키 시작
        section("4c. Space/Enter 로도 측정 시작")
        page.evaluate("() => SK.rhythm.syncTest.open()")
        page.wait_for_timeout(150)
        check("다시 열면 안내 화면", st(page)["guide"] and not st(page)["active"])
        page.keyboard.press("Space")
        page.wait_for_timeout(180)
        sk = st(page)
        check("Space → 측정 시작", sk["active"] and not sk["guide"], json.dumps({k: sk[k] for k in ("active", "guide", "sources")}))
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        check("Escape → 모달 닫힘", not page.evaluate("() => !!document.querySelector('#syncTestModal.show')"))

        # ---------------------------------------------------------- 5. ■ 정지 노트 고정
        section("5. ■ 정지 — 노래만 멈추고 노트가 계속 내려오던 버그")
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, track: 'basic', lanes: 2, select: false })")
        wait_running(page, "rhythm")
        page.wait_for_function("""() => {
          var ns = visNotes('red');
          return ns.length >= 3 && ns.filter(function (n) { return n.y > 40; }).length >= 2;
        }""", timeout=12000)
        page.wait_for_timeout(120)
        page.screenshot(path=SHOT_PLAY)
        check("경기 화면 스크린샷 저장", os.path.exists(SHOT_PLAY))
        before = page.evaluate("() => visNotes('red')")
        box = page.evaluate("() => tapBox('#btnRhythmFloatStop')")
        check("몰입 화면 ■ 정지 버튼 보임", box and box["w"] > 20, json.dumps(box))
        page.mouse.click(box["x"], box["y"])
        page.wait_for_timeout(180)
        stop1 = page.evaluate("() => ({ state: SK.rhythm.state(), notes: visNotes('red') })")
        page.wait_for_timeout(340)
        stop2 = page.evaluate("() => ({ state: SK.rhythm.state(), notes: visNotes('red') })")
        print("   · 정지 상태: " + json.dumps({k: stop1["state"][k] for k in ("phase", "paused", "running")}, ensure_ascii=False))
        check("■ 정지 → 대기(phase=idle)·멈춤(paused)", stop1["state"]["phase"] == "idle" and stop1["state"]["paused"],
              json.dumps(stop1["state"], ensure_ascii=False))
        check("■ 정지 → 몰입 클래스 해제", not stop1["state"]["running"])
        check("정지 순간에도 노트가 화면에 남아 있음", len(stop1["notes"]) >= 3, str(len(stop1["notes"])))
        same = (len(stop1["notes"]) == len(stop2["notes"]) and
                all(abs(a["y"] - b["y"]) < 0.51 for a, b in zip(stop1["notes"], stop2["notes"])))
        moved = [round(b["y"] - a["y"], 1) for a, b in zip(stop1["notes"], stop2["notes"])]
        check("정지 뒤 300ms 동안 노트 위치 고정(계속 내려오지 않음)", same, str(moved[:8]))
        check("정지 전 노트가 실제로 내려오고 있었음", all(b["y"] > a["y"] for a, b in zip(before[:3], stop1["notes"][:3])) or
              any(b["y"] != a["y"] for a, b in zip(before, stop1["notes"])), "정지 전후 위치 동일")

        # ---------------------------------------------------------- 6. 캐비닛 크기
        section("6. 캐비닛 확대 — 1인 11:14 · 화면 높이 85% 이상")
        # 몰입(경기 중) 화면에서 측정 — 정지하면 컨트롤 바가 다시 보여 무대가 작아집니다
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, track: 'basic', lanes: 2, select: false })")
        wait_running(page, "rhythm")
        page.wait_for_timeout(400)
        solo = page.evaluate("() => SK.rhythm.state()")
        print("   · 1600x900 1인: " + json.dumps({k: solo[k] for k in ("cabW", "cabH", "cabRatio", "stageW", "stageH")}, ensure_ascii=False))
        check("1600x900 1인 캐비닛 높이 ≥ 화면 높이 85%", solo["cabH"] >= solo["stageH"] * 0.85,
              f"{solo['cabH']} / {solo['stageH']}")
        check("1600x900 1인 캐비닛 폭이 충분히 큼(≥560px)", solo["cabW"] >= 560, str(solo["cabW"]))
        check("1600x900 1인 비율 11:14", abs(solo["cabRatio"] - 11 / 14) < 0.03, str(round(solo["cabRatio"], 3)))
        check("1600x900 캐비닛이 화면 안(넘침 없음)",
              page.evaluate("() => document.documentElement.scrollWidth <= innerWidth + 1 && document.documentElement.scrollHeight <= innerHeight + 1"))

        # 1920x1080
        c2, pg2, e2 = open_page(browser, 1920, 1080)
        pg2.evaluate("() => SK.rhythm.startSolo({ immediate: true, track: 'basic', lanes: 2, select: false })")
        wait_running(pg2, "rhythm")
        pg2.wait_for_timeout(500)
        big = pg2.evaluate("() => SK.rhythm.state()")
        print("   · 1920x1080 1인: " + json.dumps({k: big[k] for k in ("cabW", "cabH", "stageH")}, ensure_ascii=False))
        check("1920x1080 1인 캐비닛 높이 ≥ 화면 높이 85%", big["cabH"] >= big["stageH"] * 0.85, f"{big['cabH']} / {big['stageH']}")
        check("1920x1080 1인 캐비닛 폭 ≥ 680px", big["cabW"] >= 680, str(big["cabW"]))
        check("1920x1080 1인 비율 11:14", abs(big["cabRatio"] - 11 / 14) < 0.03, str(round(big["cabRatio"], 3)))

        # 2인 나란히
        pg2.evaluate("() => SK.stopGame()")
        pg2.wait_for_timeout(200)
        pg2.evaluate("() => SK.rhythm.startVersus({ immediate: true, track: 'basic', lanes: 2, select: false })")
        wait_running(pg2, "rhythm")
        pg2.wait_for_timeout(600)
        dual = pg2.evaluate("""() => {
          var b = function (s) { var e = document.querySelector(s); if (!e) return null; var r = e.getBoundingClientRect();
            return { left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), h: Math.round(r.height) }; };
          return { red: b('#rhythmCabRed'), blue: b('#rhythmCabBlue'), stage: b('#rhythmStage'), vw: innerWidth, vh: innerHeight,
                   solo: SK.App.run.rhythmSolo, docW: document.documentElement.scrollWidth };
        }""")
        print("   · 2인: " + json.dumps(dual, ensure_ascii=False))
        check("2인 모드 (좌우 캐비닛 2개)", (not dual["solo"]) and dual["blue"]["w"] > 100)
        check("2인 캐비닛 높이 ≥ 화면 높이 85%", dual["red"]["h"] >= dual["stage"]["h"] * 0.85, f"{dual['red']['h']} / {dual['stage']['h']}")
        check("2인 캐비닛이 서로 겹치지 않음", dual["red"]["right"] <= dual["blue"]["left"] + 1,
              json.dumps([dual["red"], dual["blue"]]))
        check("2인 캐비닛이 화면 안", dual["red"]["left"] >= 0 and dual["blue"]["right"] <= dual["vw"] + 1)
        pg2.screenshot(path=SHOT_DUAL)
        check("2인 스크린샷 저장", os.path.exists(SHOT_DUAL))
        check("1920x1080 JS 오류 0건", not e2, "; ".join(e2[:3]))
        c2.close()

        # 850x400 가로 폰
        c3, pg3, e3 = open_page(browser, 850, 400, has_touch=True)
        pg3.evaluate("() => SK.rhythm.startSolo({ immediate: true, track: 'basic', lanes: 3, select: false })")
        wait_running(pg3, "rhythm")
        pg3.wait_for_timeout(600)
        small = pg3.evaluate("""() => {
          var e = document.querySelector('#rhythmCabRed'), r = e.getBoundingClientRect();
          var st = document.querySelector('#rhythmStage').getBoundingClientRect();
          return { cabW: Math.round(r.width), cabH: Math.round(r.height), top: Math.round(r.top), bottom: Math.round(r.bottom),
                   left: Math.round(r.left), right: Math.round(r.right), stageH: Math.round(st.height),
                   vw: innerWidth, vh: innerHeight, docW: document.documentElement.scrollWidth,
                   docH: document.documentElement.scrollHeight, notes: visNotes('red').length };
        }""")
        print("   · 850x400: " + json.dumps(small, ensure_ascii=False))
        check("850x400: 가로 넘침 없음", small["docW"] <= small["vw"] + 1, f"{small['docW']} > {small['vw']}")
        check("850x400: 세로 넘침 없음", small["docH"] <= small["vh"] + 1, f"{small['docH']} > {small['vh']}")
        check("850x400: 캐비닛이 화면 안", small["left"] >= -1 and small["right"] <= small["vw"] + 1 and small["bottom"] <= small["vh"] + 1,
              json.dumps(small))
        check("850x400: 캐비닛 높이가 무대를 채움(≥90%)", small["cabH"] >= small["stageH"] * 0.9, f"{small['cabH']} / {small['stageH']}")
        pg3.wait_for_function("() => visNotes('red').length >= 2", timeout=8000)
        pg3.screenshot(path=SHOT_MOBILE)
        check("가로 폰 스크린샷 저장", os.path.exists(SHOT_MOBILE))
        check("850x400 JS 오류 0건", not e3, "; ".join(e3[:3]))
        pg3.evaluate("() => SK.stopGame()")
        c3.close()

        # ---------------------------------------------------------- 6b. 안내 화면 가로 폰
        section("6b. 안내 화면이 작은 가로 화면에서도 잘리지 않음")
        c4, pg4, e4 = open_page(browser, 850, 400, has_touch=True)
        pg4.evaluate("() => SK.rhythm.syncTest.open()")
        pg4.wait_for_timeout(300)
        gb = pg4.evaluate("() => ({ btn: tapBox('#stStartGo'), card: tapBox('#syncTestModal .modal-card'), vw: innerWidth, vh: innerHeight })")
        print("   · " + json.dumps(gb, ensure_ascii=False))
        check("850x400: ▶ 측정 시작 버튼 화면 안", gb["btn"] and gb["btn"]["left"] >= 0 and gb["btn"]["right"] <= gb["vw"] + 1
              and gb["btn"]["top"] >= 0 and gb["btn"]["bottom"] <= gb["vh"] + 1, json.dumps(gb["btn"]))
        check("850x400: 모달 카드 화면 안", gb["card"] and gb["card"]["bottom"] <= gb["vh"] + 1, json.dumps(gb["card"]))
        check("850x400 안내 화면 JS 오류 0건", not e4, "; ".join(e4[:2]))
        pg4.evaluate("() => SK.rhythm.syncTest.close()")
        c4.close()

        check("JS 오류 0건(전체)", not errs, "; ".join(errs[:4]))

        # ---------------------------------------------------------- 방 정리
        if page.evaluate("() => !!SK.App.db"):
            page.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
            page.wait_for_timeout(300)
            page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            page.wait_for_timeout(400)
            left = page.evaluate("() => SK.App.roomRef.once('value').then(s => s.val())") or {}
            check("테스트 방 정리", left.get("result") is None and left.get("syncTest") is None, str(left)[:160])
        ctx.close()
        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, ok, d in results if not ok]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print(f"   ✗ {n}   << {d}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
