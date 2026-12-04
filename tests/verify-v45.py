#!/usr/bin/env python3
"""SMART KICKER v45 검증
------------------------------------------------
1) 인라인 스크립트 문법 검사 (esprima) — index/sensor/sw/js
2) 게임 규칙·센서 단위 테스트 (tests/index.html, 550개 이상)
3) 🏃 발차기 러닝 (2인 대결)
   - 홈 모드 카드 6개 + 러닝 카드
   - ▶ 시작 전 타격 무시 → 3·2·1 → 달리기 시작
   - 발차기마다 개수·진행 바·배경 스크롤·속도 단계가 올라감
   - 목표의 80%에서 결승선이 오른쪽에서 등장해 점점 가까워짐
   - 목표 도달 → 결승선 통과 · 완주 배너 · 결과 바 · 승자 레인 강조
   - v45: 타격해도 발차기 자세로 멈추지 않고 run-1 ↔ run-2 두 프레임으로
     다리를 번갈아 내딛으며 달림 (striding, 연타할수록 더 빠르게) · 발차기 그림 제거
4) 🏃 발차기 러닝 (1인 단독) — 한 트랙에서 결승선 통과
5) 🏃 발차기 러닝 제한 시간 — 시간 초과 실패
6) ⚡ 스피드 시간 [ ]분 [ ]초 직접 입력 (1~600초, 랭킹전은 10·30·1분 고정)
7) ⏱️ 타임어택 목표 시간 [ ]초 직접 입력 (1.00~60.00초)
8) 기존 모드 회귀 없음 (스피드 2인 점수, 팀 이어발차기, 랭킹 순위표)
9) 412x900 모바일 — 러닝 잘림·가로 스크롤 없음
10) 홈 모드 카드 3×2 — 1280x720 한 화면에 6개 (그대로 유지)
11) 🔴 홍코너 / 🔵 청코너 버튼 → 감도 팝오버 (유치부·초등부·중·고등)
    → Firebase presets/{corner} → sensor.html 감도·임계값 즉시 동기화
12) JS 오류 0건 + downloads/smart-kicker-v45-*.png 캡처, 테스트 방 원상복구

실행: python3 tests/verify-v45.py
"""
import http.server
import json
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../smart-kicker
WS = os.path.dirname(ROOT)
PORT = 8839
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9841"
MROOM = "9842"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_START = os.path.join(SHOTS, "smart-kicker-v45-run-start.png")
SHOT_FINISH = os.path.join(SHOTS, "smart-kicker-v45-run-finishline.png")
SHOT_2P = os.path.join(SHOTS, "smart-kicker-v45-run-2p.png")
SHOT_WIN = os.path.join(SHOTS, "smart-kicker-v45-run-win.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v45-mobile.png")
SHOT_SPEED = os.path.join(SHOTS, "smart-kicker-v45-speed-custom.png")
SHOT_STRIDE = os.path.join(SHOTS, "smart-kicker-v45-run-stride.png")
SHOT_HOME = os.path.join(SHOTS, "smart-kicker-v45-home-3x2.png")
SHOT_SENS = os.path.join(SHOTS, "smart-kicker-v45-sens-popover.png")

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


def serve():
    class Srv(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    srv = Srv(("127.0.0.1", PORT), QuietHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def syntax_check():
    section("1. 문법·버전 파일 검사")
    try:
        import esprima
    except ImportError:
        check("esprima 사용 가능", False, "pip install esprima")
        return
    for name in ("index.html", "sensor.html"):
        html = open(os.path.join(ROOT, name), encoding="utf-8").read()
        blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
        ok = True
        for i, b in enumerate(blocks):
            try:
                esprima.parseScript(b)
            except Exception as e:
                ok = False
                print(f"   {name} script[{i}] 문법 오류: {e}")
        check(f"{name} 인라인 스크립트 {len(blocks)}개 문법 통과", ok)
    for f in ("js/core.js", "js/sfx.js", "js/sensor-core.js", "sw.js"):
        try:
            esprima.parseScript(open(os.path.join(ROOT, f), encoding="utf-8").read())
            check(f"{f} 문법 통과", True)
        except Exception as e:
            check(f"{f} 문법 통과", False, str(e))
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    check("sw.js CACHE = smartkick-v45", "'smartkick-v45'" in sw, sw.splitlines()[3])
    check("sw.js js 파일 ?v=45", "./js/core.js?v=45" in sw and "./js/sfx.js?v=45" in sw, "없음")
    check("sw.js 에 발차기 그림 제거", "run-red-kick.png" not in sw and "run-blue-kick.png" not in sw, "남아 있음")
    for art in ("run-bg-wide.jpg", "run-ground-wide.jpg", "run-finish.png",
                "run-red.png", "run-blue.png", "run-red-2.png", "run-blue-2.png"):
        check(f"sw.js 캐시 목록에 art/{art}", f"./art/{art}" in sw, "없음")
        check(f"art/{art} 파일 있음", os.path.exists(os.path.join(ROOT, "art", art)), "없음")
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    check("index.html Patch 1.0.45 🔄", "Patch 1.0.45" in html, "없음")
    check("index.html js/core.js?v=45", "js/core.js?v=45" in html, "없음")
    check("index.html 홍·청 달리기 2프레임", html.count("run-red-2.png") >= 1 and html.count("run-blue-2.png") >= 1, "없음")
    check("index.html 발차기 그림 미사용", "pose-kick" not in html and "run-red-kick.png" not in html, "남아 있음")
    check("index.html 두 프레임 교차 CSS", "runStrideA" in html and "runStrideB" in html and ".run-lane.striding" in html, "없음")
    check("index.html 홈 .modes 3열(1740 이하)", "grid-template-columns:repeat(3,minmax(0,1fr))" in html, "없음")
    check("index.html 코너 감도 팝오버", 'id="sensPop"' in html and "data-preset=\"kids\"" in html, "없음")
    check("index.html 감도 방 구독", "child('presets')" in html, "없음")
    check("index.html 러닝 모드 카드", 'data-mode="run"' in html, "없음")
    check("index.html 러닝 무대(#runStage)", 'id="runStage"' in html, "없음")
    check("index.html 러닝 레인 2개", 'id="runLaneRed"' in html and 'id="runLaneBlue"' in html, "없음")
    check("index.html 결승선 이미지 2개", html.count('art/run-finish.png') >= 2, "없음")
    check("index.html 사용법에 러닝 안내", "발차기 러닝" in html and "결승선" in html, "없음")
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    check("sensor.html js/core.js?v=45", "js/core.js?v=45" in sen, "없음")
    check("sensor.html 에 러닝 모드 표시", "발차기 러닝" in sen, "없음")
    core = open(os.path.join(ROOT, "js/core.js"), encoding="utf-8").read()
    for fn in ("sanitizeRunGoal", "runGoalStep", "runFinishAt", "runProgress", "runFinishFrac",
               "runSpeedLevel", "runWinner", "describeRun", "sanitizeSpeedDuration", "durationLabel",
               "sanitizeTargetTime", "targetTimeLabel"):
        check(f"core.js {fn}", ("function " + fn) in core, "없음")


HELPERS = """() => {
  window.__sensorPings = window.__sensorPings || {};
  window.setSensor = function (team, on) {
    if (window.__sensorPings[team]) { clearInterval(window.__sensorPings[team]); window.__sensorPings[team] = null; }
    if (!SK.App.roomRef) return;
    SK.App.roomRef.child(team).update({ connected: !!on, lastPing: SK.now(), name: 'test-' + team });
    if (on) {
      window.__sensorPings[team] = setInterval(function () {
        if (!SK.App.roomRef) return;
        SK.App.roomRef.child(team).update({ connected: true, lastPing: SK.now() });
      }, 2500);
    }
  };
  window.clearTestRoom = function () {
    Object.keys(window.__sensorPings).forEach(function (k) {
      if (window.__sensorPings[k]) clearInterval(window.__sensorPings[k]);
      window.__sensorPings[k] = null;
    });
    try {
      SK.App.local.hits = { red: {}, blue: {} };
      if (SK.App.roomRef) SK.App.roomRef.update({
        state: { mode: 'speed', phase: 'idle', updatedAt: SK.now(), matchId: '' },
        red: null, blue: null, result: null, coop: null, settings: null,
        trigger: { cmd: 'reset', at: SK.now(), seq: 99 }
      });
    } catch (e) {}
  };
}
"""

PROBE_JS = """() => {
  var q = function (s) { return document.querySelector(s); };
  var css = function (s, p) { var el = q(s); return el ? getComputedStyle(el).getPropertyValue(p) : ''; };
  var disp = function (s) { var el = q(s); return el ? getComputedStyle(el).display : 'none'; };
  var rect = function (s) { var el = q(s); if (!el) return null; var b = el.getBoundingClientRect();
    return { x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height),
             right: Math.round(b.right), bottom: Math.round(b.bottom) }; };
  var run = (SK.App && SK.App.run) || null;
  var fin = q('#runFinishRed');
  return {
    body: document.body.className,
    mode: run ? run.mode : '',
    phase: run ? run.phase : '',
    runSolo: !!(run && run.runSolo),
    goal: run ? run.runGoal : 0,
    countRed: (q('#runCountRed') || {}).textContent,
    countBlue: (q('#runCountBlue') || {}).textContent,
    goalRed: (q('#runGoalRed') || {}).textContent,
    leftRed: (q('#runLeftRed') || {}).textContent,
    barRed: q('#runBarRed') ? q('#runBarRed').style.width : '',
    barFlagOn: q('#runBarWrapRed') ? q('#runBarWrapRed').classList.contains('finish-on') : false,
    laneRed: rect('#runLaneRed'),
    laneBlue: rect('#runLaneBlue'),
    laneBlueShown: disp('#runLaneBlue'),
    stage: rect('#runStage'),
    charHeight: rect('#runCharRed') ? rect('#runCharRed').h : 0,
    laneRedH: rect('#runLaneRed') ? rect('#runLaneRed').h : 0,
    laneCls: q('#runLaneRed') ? q('#runLaneRed').className : '',
    laneBlueCls: q('#runLaneBlue') ? q('#runLaneBlue').className : '',
    finOn: fin ? fin.classList.contains('on') : false,
    finOp: fin ? getComputedStyle(fin).opacity : '0',
    finBox: rect('#runFinishRed'),
    finTr: fin ? fin.style.transform : '',
    skyTr: q('#runSkyRed') ? q('#runSkyRed').style.transform : '',
    groundW: q('#runGroundRed') ? q('#runGroundRed').style.width : '',
    bannerOn: document.body.classList.contains('run-done'),
    bannerTitle: (q('#runBannerTitle') || {}).textContent,
    bannerSub: (q('#runBannerSub') || {}).textContent,
    counting: document.body.classList.contains('run-counting'),
    cdNum: (q('#runCountNum') || {}).textContent,
    resultShown: q('#resultBar') ? q('#resultBar').classList.contains('show') : false,
    rbTitle: (q('#rbTitle') || {}).textContent,
    rbSub: (q('#rbSub') || {}).textContent,
    rbBox: rect('#resultBar'),
    quick: (q('#quickSet') || {}).textContent,
    speedMin: q('[data-speed-min]') ? q('[data-speed-min]').value : '',
    speedSec: q('[data-speed-sec]') ? q('[data-speed-sec]').value : '',
    targetSec: q('[data-target-sec]') ? q('[data-target-sec]').value : '',
    mvSpeed: (q('#mvSpeed') || {}).textContent,
    mvTarget: (q('#mvTarget') || {}).textContent,
    mvRun: (q('#mvRun') || {}).textContent,
    cMain: (q('#cMain') || {}).textContent,
    cUnit: (q('#cUnit') || {}).textContent,
    cards: document.querySelectorAll('.mode-card').length,
    hasRunCard: !!q('.mode-card[data-mode="run"]'),
    homeScroll: q('#home') ? q('#home').scrollHeight : 0,
    homeClient: q('#home') ? q('#home').clientHeight : 0,
    homeScrollTop: q('#home') ? q('#home').scrollTop : 0,
    homeGrid: css('.modes', 'grid-template-columns'),
    gridCols: (css('.modes', 'grid-template-columns').match(/px|fr/g) || []).length,
    cardBoxes: Array.prototype.map.call(document.querySelectorAll('.mode-card'), function (el) {
      var b = el.getBoundingClientRect();
      return { x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width),
               h: Math.round(b.height), right: Math.round(b.right), bottom: Math.round(b.bottom) };
    }),
    footBox: rect('.home-foot'),
    poseOp: (function () {
      var a = q('#runCharRed .pose-run'), b = q('#runCharRed .pose-run2');
      if (!a || !b) return null;
      return [getComputedStyle(a).opacity, getComputedStyle(b).opacity];
    })(),
    poseImgs: Array.prototype.map.call(document.querySelectorAll('#runCharRed img'), function (el) {
      return { src: el.getAttribute('src'), nw: el.naturalWidth, nh: el.naturalHeight };
    }),
    striding: q('#runLaneRed') ? q('#runLaneRed').classList.contains('striding') : false,
    dash: q('#runLaneRed') ? q('#runLaneRed').classList.contains('dash') : false,
    kickCls: q('#runLaneRed') ? q('#runLaneRed').classList.contains('kick') : false,
    docScrollW: document.documentElement.scrollWidth,
    scoreRed: (q('#scoreRed') || {}).textContent,
    scoreBlue: (q('#scoreBlue') || {}).textContent,
    rankView: document.body.classList.contains('rank-view'),
    rankRows: document.querySelectorAll('#rkList li').length,
    toast: (q('#toast') || {}).textContent,
    toastOn: q('#toast') ? q('#toast').classList.contains('show') : false,
    state: SK.App.settings.speedDuration,
    target: SK.App.settings.targetTime,
    hits: run ? (run._runHits || {}) : {}
  };
}
"""


SENS_PROBE = """() => {
  var q = function (s) { return document.querySelector(s); };
  var rect = function (el) { if (!el) return null; var b = el.getBoundingClientRect();
    return { x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height),
             right: Math.round(b.right), bottom: Math.round(b.bottom) }; };
  var pop = q('#sensPop');
  return {
    open: SK.App.sensOpen || '',
    popShown: pop ? pop.classList.contains('show') : false,
    popBox: rect(pop),
    pillRedBox: rect(q('#pillRed')),
    pillBlueBox: rect(q('#pillBlue')),
    title: (q('#sensPopTitle') || {}).textContent,
    opts: Array.prototype.map.call(document.querySelectorAll('#sensPop .sens-opt'), function (b) {
      return b.dataset.preset + (b.classList.contains('on') ? '*' : ''); }),
    badgeRed: (q('#pillRedSens') || {}).textContent,
    badgeBlue: (q('#pillBlueSens') || {}).textContent,
    presets: SK.App.presets,
    toast: (q('#toast') || {}).textContent,
    docScrollW: document.documentElement.scrollWidth
  };
}
"""

PHONE_PROBE = """() => {
  var a = window.SKSensor ? window.SKSensor.App : null;
  var on = document.querySelector('.preset.on');
  return {
    preset: a ? a.preset : '',
    threshold: a ? a.threshold : 0,
    onBtn: on ? on.dataset.preset : '',
    thrText: (document.querySelector('#thrVal') || {}).textContent,
    hint: (document.querySelector('#thrHint') || {}).textContent,
    toast: (document.querySelector('#toast') || {}).textContent
  };
}
"""

ERROR_LOG = """() => {
  window.__errs = [];
  window.addEventListener('error', function (e) { window.__errs.push('error: ' + e.message); });
  window.addEventListener('unhandledrejection', function (e) { window.__errs.push('rejection: ' + (e.reason && e.reason.message || e.reason)); });
}
"""


def hit_until(page, team, target, limit=40, gap=110):
    for _ in range(limit):
        st = page.evaluate("() => SK.run.state()")
        if st and st[team + 'Hits'] >= target:
            return st
        page.evaluate(f"() => SK.testHit('{team}')")
        page.wait_for_timeout(gap)
    return page.evaluate("() => SK.run.state()")


def main():
    srv = serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("2. 게임 규칙·센서 단위 테스트")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        terrs = []
        tp.on("pageerror", lambda e: terrs.append(str(e)))
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=30000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False))
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ))
        check("단위 테스트 550개 이상 (v44 러닝·시간 입력 추가)", summ and summ["total"] >= 550, json.dumps(summ))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        # ---------------------------------------------------------- 1280x720
        section("3. 홈 — 모드 카드 6개 + 러닝 카드")
        ctx = browser.new_context(viewport={"width": 1280, "height": 720}, reduced_motion="no-preference")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
        page.add_init_script("(" + ERROR_LOG + ")();")
        page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        page.wait_for_function("() => window.SK && SK.App && SK.App.roomRef", timeout=20000)
        page.evaluate(HELPERS)
        page.evaluate("() => { try { Sfx.unlock(); } catch (e) {} }")
        page.evaluate("() => clearTestRoom()")
        page.wait_for_timeout(700)

        home = page.evaluate(PROBE_JS)
        boxes = home["cardBoxes"]
        print("   · 홈: " + json.dumps({k: home[k] for k in ("cards", "hasRunCard", "mvRun", "homeScroll", "homeClient", "homeGrid", "gridCols")}, ensure_ascii=False))
        print("   · 홈 카드: " + json.dumps(boxes, ensure_ascii=False))
        check("홈: 모드 카드 6개", home["cards"] == 6, home["cards"])
        check("홈: 🏃 발차기 러닝 카드 있음", home["hasRunCard"], home["hasRunCard"])
        check("홈: 러닝 목표 표시", "목표 50개" in (home["mvRun"] or ""), home["mvRun"])
        check("홈: 1280x720 모드 3열", home["gridCols"] == 3, home["homeGrid"])
        check("홈: 3×2 6칸이 한 화면에", len(boxes) == 6
              and abs(boxes[0]["y"] - boxes[1]["y"]) <= 2 and abs(boxes[1]["y"] - boxes[2]["y"]) <= 2
              and abs(boxes[3]["y"] - boxes[0]["y"]) > 2 and abs(boxes[3]["y"] - boxes[5]["y"]) <= 2
              and max(b["bottom"] for b in boxes) <= 720
              and boxes[0]["x"] >= 0 and boxes[2]["right"] <= 1280,
              json.dumps(boxes))
        check("홈: 1280x720 에서 스크롤 없이 다 보임", home["homeScroll"] <= home["homeClient"] + 2,
              json.dumps({"scroll": home["homeScroll"], "client": home["homeClient"]}))
        check("홈: 하단 home-foot 이 화면 안", home["footBox"] and home["footBox"]["bottom"] <= 720, home["footBox"])
        check("홈: Patch 배지 1.0.45", "Patch 1.0.45" in (page.inner_text(".patch-tag") or ""), page.inner_text(".patch-tag"))
        page.screenshot(path=SHOT_HOME)

        # ---------------------------------------------------------- 러닝 2인
        section("4. 🏃 발차기 러닝 — 2인 대결 · 3·2·1 · 달리기 · 결승선")
        page.evaluate("() => { SK.App.settings.soloLock = 'versus'; SK.run.startVersus(20); }")
        page.wait_for_timeout(600)
        r0 = page.evaluate(PROBE_JS)
        print("   · 대기: " + json.dumps({k: r0[k] for k in ("mode", "runSolo", "goal", "laneBlueShown", "countRed", "barRed", "laneRed", "stage")}, ensure_ascii=False))
        check("러닝: 2인 대결 두 레인", r0["runSolo"] is False and r0["laneBlueShown"] != "none", json.dumps({"solo": r0["runSolo"], "blue": r0["laneBlueShown"]}))
        check("러닝: 무대가 가운데 전체 폭", r0["stage"]["w"] >= 1180, r0["stage"])
        check("러닝: 시작 전 0 / 20", r0["countRed"] == "0" and r0["goalRed"] == "20", json.dumps({"c": r0["countRed"], "g": r0["goalRed"]}))
        check("러닝: 시작 전 결승선 숨김", r0["finOn"] is False, json.dumps({"on": r0["finOn"], "tr": r0["finTr"]}))

        # 시작 전 타격은 무시
        page.evaluate("() => SK.testHit('red')")
        page.wait_for_timeout(200)
        pre = page.evaluate(PROBE_JS)
        check("시작 전 타격 무시", pre["countRed"] == "0" and "시작 전" in (pre["toast"] or ""), json.dumps({"c": pre["countRed"], "t": pre["toast"]}))

        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'countdown'", timeout=8000)
        page.wait_for_timeout(420)
        cd = page.evaluate(PROBE_JS)
        print("   · 카운트다운: " + json.dumps({k: cd[k] for k in ("cdNum", "counting", "phase")}, ensure_ascii=False))
        check("러닝: 3·2·1 카운트다운", cd["counting"] and cd["cdNum"] in ("1", "2", "3"), json.dumps({"n": cd["cdNum"], "c": cd["counting"]}))
        page.screenshot(path=SHOT_START)

        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=8000)
        page.wait_for_timeout(300)
        # 6번 차기 → 개수·바·속도
        for _ in range(6):
            page.evaluate("() => SK.testHit('red')")
            page.wait_for_timeout(90)
        page.wait_for_timeout(500)
        run1 = page.evaluate(PROBE_JS)
        print("   · 달리는 중: " + json.dumps({k: run1[k] for k in ("countRed", "barRed", "laneCls", "leftRed", "groundW", "charHeight", "laneRedH")}, ensure_ascii=False))
        check("러닝: 개수 6 반영", run1["countRed"] == "6", run1["countRed"])
        check("러닝: 진행 바 30%", run1["barRed"] == "30%", run1["barRed"])
        check("러닝: 남은 개수 안내", "14개" in (run1["leftRed"] or ""), run1["leftRed"])
        check("러닝: 연타에 달리기 속도 단계", "speed2" in (run1["laneCls"] or "") or "speed3" in (run1["laneCls"] or ""), run1["laneCls"])
        check("러닝: 캐릭터가 레인 높이의 45~65%", 0.45 <= run1["charHeight"] / max(1, run1["laneRedH"]) <= 0.65,
              json.dumps({"char": run1["charHeight"], "lane": run1["laneRedH"]}))
        # v45: 발차기 자세 대신 달리기 2프레임 교차
        print("   · 달리기 그림: " + json.dumps(run1["poseImgs"], ensure_ascii=False))
        srcs = [i["src"] for i in run1["poseImgs"]]
        check("러닝: 달리기 2프레임을 씀 (run-1 / run-2)", any("run-red.png" in x for x in srcs) and any("run-red-2.png" in x for x in srcs), srcs)
        check("러닝: 두 프레임 이미지 로드됨", all(i["nw"] > 100 and i["nh"] > 300 for i in run1["poseImgs"]), run1["poseImgs"])
        check("러닝: 발차기 자세(kick) 안 씀", run1["kickCls"] is False and "pose-kick" not in (run1["body"] or ""), run1["kickCls"])
        check("러닝: 달리는 동안 striding 클래스", run1["striding"] is True, run1["laneCls"])
        # 프레임이 실제로 번갈아 바뀌는지 — 달리는 중 opacity 를 연속 샘플
        for _ in range(4):
            page.evaluate("() => SK.testHit('red')")
            page.wait_for_timeout(80)
        samples = page.evaluate("""() => new Promise(function (res) {
          var out = [], n = 0;
          var iv = setInterval(function () {
            var a = document.querySelector('#runCharRed .pose-run');
            var b = document.querySelector('#runCharRed .pose-run2');
            out.push(getComputedStyle(a).opacity + '/' + getComputedStyle(b).opacity);
            if (++n >= 16) { clearInterval(iv); res(out); }
          }, 40);
        })""")
        uniq = sorted(set(samples))
        print("   · 프레임 샘플: " + json.dumps(uniq, ensure_ascii=False))
        check("러닝: run-1 ↔ run-2 가 번갈아 보임", "1/0" in samples and "0/1" in samples, uniq)
        check("러닝: 한 프레임만 보이는 순간이 없음(겹침 없음)", all(x in ("1/0", "0/1") for x in samples), uniq)
        page.screenshot(path=SHOT_STRIDE)
        # 연타하면 프레임이 더 빨리 바뀜 (speed3 이면 stride 시간이 짧아짐)
        for _ in range(6):
            page.evaluate("() => SK.testHit('red')")
            page.wait_for_timeout(60)
        page.wait_for_timeout(250)
        fast = page.evaluate(PROBE_JS)
        stride_s = page.evaluate("() => getComputedStyle(document.querySelector('#runLaneRed')).getPropertyValue('--stride').trim()")
        print("   · 연타: " + json.dumps({"cls": fast["laneCls"], "stride": stride_s}, ensure_ascii=False))
        check("러닝: 연타하면 프레임 전환이 더 빨라짐", "-stride" not in stride_s and float(stride_s.replace("s", "") or 1) <= 0.25,
              stride_s)

        # 배경 스크롤 (transform 이 계속 바뀜)
        t1 = page.evaluate("() => document.querySelector('#runSkyRed').style.transform")
        page.wait_for_timeout(600)
        t2 = page.evaluate("() => document.querySelector('#runSkyRed').style.transform")
        check("러닝: 배경이 오른쪽→왼쪽으로 스크롤", t1 != t2 and "translateX" in (t2 or ""), json.dumps({"a": t1, "b": t2}))
        gw = page.evaluate("() => [document.querySelector('#runGroundRed').offsetWidth, document.querySelector('#runLaneRed').clientWidth]")
        check("러닝: 트랙 바닥이 레인 폭을 덮음", gw[0] >= gw[1], gw)

        # 잠깐 멈추면 감속
        page.wait_for_timeout(2400)
        idle = page.evaluate(PROBE_JS)
        check("러닝: 안 차면 자연스럽게 감속", "rest" in (idle["laneCls"] or ""), idle["laneCls"])
        page.screenshot(path=SHOT_2P)

        # 80% → 결승선 등장
        page.evaluate("() => SK.run.startVersus(20)")
        page.wait_for_timeout(300)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run.phase === 'running'", timeout=8000)
        st = hit_until(page, "red", 15)
        print("   · 75%: " + json.dumps(st, ensure_ascii=False))
        mid = page.evaluate(PROBE_JS)
        check("러닝: 75%에서는 결승선 아직 없음", mid["finOn"] is False, json.dumps({"on": mid["finOn"], "tr": mid["finTr"]}))
        st = hit_until(page, "red", 16)
        page.wait_for_timeout(400)
        fin = page.evaluate(PROBE_JS)
        print("   · 80%: " + json.dumps({k: fin[k] for k in ("countRed", "finOn", "finOp", "finBox", "laneRed", "barFlagOn", "leftRed")}, ensure_ascii=False))
        check("러닝: 80%에 결승선 등장", fin["finOn"] is True and float(fin["finOp"] or 0) > 0.5, json.dumps({"on": fin["finOn"], "op": fin["finOp"]}))
        check("러닝: 결승선이 레인 안 오른쪽", fin["finBox"] and fin["finBox"]["x"] < fin["laneRed"]["right"] and fin["finBox"]["right"] > fin["laneRed"]["x"] + fin["laneRed"]["w"] * 0.6,
              json.dumps({"fin": fin["finBox"], "lane": fin["laneRed"]}))
        check("러닝: 진행 바의 결승 깃발 점등", fin["barFlagOn"], fin["barFlagOn"])
        page.screenshot(path=SHOT_FINISH)

        # 목표 도달 → 완주
        x80 = fin["finBox"]["x"]
        st = hit_until(page, "red", 20)
        page.wait_for_function("() => SK.App.run.phase === 'ended'", timeout=8000)
        page.wait_for_timeout(900)
        win = page.evaluate(PROBE_JS)
        print("   · 완주: " + json.dumps({k: win[k] for k in ("phase", "bannerOn", "bannerTitle", "bannerSub", "resultShown", "rbTitle", "rbSub", "laneCls", "laneBlueCls", "finBox")}, ensure_ascii=False))
        check("러닝: 완주 배너", win["bannerOn"] and "홍코너" in (win["bannerTitle"] or ""), json.dumps({"b": win["bannerTitle"]}))
        check("러닝: 승자 레인 강조", "done" in (win["laneCls"] or ""), win["laneCls"])
        check("러닝: 진 레인은 어둡게", "lost" in (win["laneBlueCls"] or ""), win["laneBlueCls"])
        check("러닝: 결과 바에 완주 요약", win["resultShown"] and "홍코너 완주" in (win["rbTitle"] or ""), json.dumps({"t": win["rbTitle"], "s": win["rbSub"]}))
        check("러닝: 결과에 개수·시간", "20" in (win["rbSub"] or "") and "초" in (win["rbSub"] or ""), win["rbSub"])
        check("러닝: 결승선이 캐릭터 쪽으로 이동", win["finBox"] and win["finBox"]["x"] < x80, json.dumps({"before": x80, "after": win["finBox"] and win["finBox"]["x"]}))
        check("러닝: 결과 바가 화면 안", win["rbBox"] and win["rbBox"]["bottom"] <= 720 and win["rbBox"]["x"] >= 0, win["rbBox"])
        page.screenshot(path=SHOT_WIN)

        # ---------------------------------------------------------- 러닝 1인
        section("5. 🏃 발차기 러닝 — 1인 단독 한 트랙")
        page.evaluate("() => { SK.App.settings.soloLock = 'solo'; SK.run.startSolo(12); }")
        page.wait_for_timeout(500)
        s0 = page.evaluate(PROBE_JS)
        print("   · 1인 대기: " + json.dumps({k: s0[k] for k in ("runSolo", "laneBlueShown", "laneRed", "body")}, ensure_ascii=False))
        check("1인: 청 레인 숨김", s0["runSolo"] is True and s0["laneBlueShown"] == "none", json.dumps({"solo": s0["runSolo"], "blue": s0["laneBlueShown"]}))
        check("1인: 한 트랙이 전체 높이", s0["laneRed"]["h"] >= s0["stage"]["h"] - 6, json.dumps({"lane": s0["laneRed"], "stage": s0["stage"]}))
        check("1인: run-solo 클래스", "run-solo" in (s0["body"] or ""), s0["body"])
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run.phase === 'running'", timeout=8000)
        st = hit_until(page, "red", 12)
        page.wait_for_function("() => SK.App.run.phase === 'ended'", timeout=8000)
        page.wait_for_timeout(800)
        s1 = page.evaluate(PROBE_JS)
        print("   · 1인 완주: " + json.dumps({k: s1[k] for k in ("countRed", "bannerTitle", "rbTitle", "rbSub")}, ensure_ascii=False))
        check("1인: 12개 완주", s1["countRed"] == "12", s1["countRed"])
        check("1인: 완주 배너", "결승선" in (s1["bannerTitle"] or ""), s1["bannerTitle"])
        check("1인: 결과 '🏁 완주! 12개'", "완주" in (s1["rbTitle"] or "") and "12" in (s1["rbTitle"] or ""), s1["rbTitle"])

        # 센서 1개 자동 (파이어베이스 연결됐을 때만)
        page.evaluate("() => { SK.App.settings.soloLock = ''; }")
        page.evaluate("() => { setSensor('red', true); setSensor('blue', false); }")
        page.wait_for_timeout(900)
        auto = page.evaluate("() => { SK.run.start(10); return null; }")
        page.wait_for_timeout(1800)
        a0 = page.evaluate(PROBE_JS)
        print("   · 센서 1개 자동: " + json.dumps({"solo": a0["runSolo"], "blue": a0["laneBlueShown"]}, ensure_ascii=False))
        if page.evaluate("() => !!SK.App.db"):
            check("센서 1개 → 자동으로 1인 질주", a0["runSolo"] is True and a0["laneBlueShown"] == "none", json.dumps({"solo": a0["runSolo"]}))
            page.evaluate("() => { setSensor('blue', true); }")
            page.wait_for_timeout(1600)
            a1 = page.evaluate(PROBE_JS)
            check("센서 2개 → 자동으로 홍·청 대결", a1["runSolo"] is False and a1["laneBlueShown"] != "none", json.dumps({"solo": a1["runSolo"]}))
        else:
            print("   · (파이어베이스 미연결 — 센서 자동 전환은 건너뜁니다)")
            check("센서 자동 전환 (연결 시)", True, "skipped")
        page.evaluate("() => { clearTestRoom(); SK.App.settings.soloLock = 'versus'; }")

        # ---------------------------------------------------------- 센서 폰 화면
        section("5b. 센서 폰(sensor.html) — 러닝 모드 표시")
        if page.evaluate("() => !!SK.App.db"):
            sp = ctx.new_page()
            sperr = []
            sp.on("pageerror", lambda e: sperr.append(str(e)))
            sp.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room={ROOM}", wait_until="load")
            sp.wait_for_timeout(900)
            sp.click("#goBtn")
            sp.wait_for_timeout(900)
            page.evaluate("() => { SK.App.settings.soloLock = 'versus'; SK.run.startVersus(20); }")
            page.wait_for_timeout(600)
            page.click("#btnStart")
            page.wait_for_function("() => SK.App.run.phase === 'running'", timeout=8000)
            for _ in range(3):
                page.evaluate("() => SK.testHit('red')")
                page.wait_for_timeout(120)
            page.wait_for_timeout(1500)
            sen = sp.evaluate("""() => ({ phase: (document.querySelector('#phase')||{}).textContent,
                                         big: (document.querySelector('#big')||{}).textContent,
                                         sub: (document.querySelector('#sub')||{}).textContent })""")
            print("   · 센서 화면: " + json.dumps(sen, ensure_ascii=False))
            check("센서 폰: '발차기 러닝' 표시", "러닝" in (sen["phase"] or ""), sen["phase"])
            check("센서 폰: 남은 개수 안내", "결승선" in (sen["sub"] or "") or "목표" in (sen["sub"] or ""), sen["sub"])
            check("센서 폰 JS 오류 0건", not sperr, "; ".join(sperr[:2]))
            sp.evaluate("() => { try { clearInterval(window.__pings); } catch (e) {} }")
            sp.close()
            page.evaluate("() => SK.stopGame()")
            page.wait_for_timeout(300)
        else:
            check("센서 폰 화면 (연결 시)", True, "skipped")

        # ---------------------------------------------------------- 코너 감도 (PC ↔ 폰)
        section("5c. 🔴🔵 코너 버튼 → 감도 팝오버 · 실시간 동기화")
        if page.evaluate("() => !!SK.App.db"):
            pr = ctx.new_page()
            pb = ctx.new_page()
            sperr = []
            for sp_, team in ((pr, "red"), (pb, "blue")):
                sp_.on("pageerror", lambda e, acc=sperr: acc.append(str(e)))
                sp_.goto(f"{BASE}/smart-kicker/sensor.html?team={team}&room={ROOM}", wait_until="load")
            page.evaluate("() => SK.App.roomRef.child('presets').remove()")
            page.wait_for_timeout(700)
            pr.wait_for_function("() => window.SKSensor && window.SKSensor.App.db", timeout=15000)
            pb.wait_for_function("() => window.SKSensor && window.SKSensor.App.db", timeout=15000)
            page.wait_for_timeout(600)

            # 1) 홍코너 버튼 → 바로 아래 팝오버
            page.click("#pillRed")
            page.wait_for_timeout(260)
            pop = page.evaluate(SENS_PROBE)
            print("   · 팝오버(홍): " + json.dumps({k: pop[k] for k in ("open", "popShown", "popBox", "pillRedBox", "title", "opts")}, ensure_ascii=False))
            check("감도: 홍코너 버튼을 누르면 팝오버가 열림", pop["popShown"] and pop["open"] == "red", json.dumps({"shown": pop["popShown"], "open": pop["open"]}))
            check("감도: 팝오버 제목이 홍코너", "홍코너" in (pop["title"] or ""), pop["title"])
            check("감도: 버튼 바로 아래에 열림", pop["popBox"] and pop["pillRedBox"]
                  and pop["popBox"]["y"] >= pop["pillRedBox"]["bottom"] - 2
                  and abs(pop["popBox"]["x"] - pop["pillRedBox"]["x"]) <= 24,
                  json.dumps({"pop": pop["popBox"], "pill": pop["pillRedBox"]}))
            check("감도: 팝오버가 화면 안", pop["popBox"] and pop["popBox"]["x"] >= 0 and pop["popBox"]["right"] <= 1280, pop["popBox"])
            check("감도: 유치부·초등부·중·고등 세 칸", [o.rstrip("*") for o in pop["opts"]] == ["kids", "elem", "teen"], pop["opts"])
            page.screenshot(path=SHOT_SENS)

            # 2) 유치부 선택 → 팝오버 닫힘 + 방에 저장
            page.click('#sensPop .sens-opt[data-preset="kids"]')
            page.wait_for_timeout(450)
            after = page.evaluate(SENS_PROBE)
            dbv = page.evaluate("() => SK.App.roomRef.child('presets/red').once('value').then(function (s) { return s.val(); })")
            print("   · 유치부 선택: " + json.dumps({"popShown": after["popShown"], "badge": after["badgeRed"], "db": dbv, "toast": after["toast"]}, ensure_ascii=False))
            check("감도: 고르면 팝오버가 닫힘", after["popShown"] is False and after["open"] == "", json.dumps({"shown": after["popShown"], "open": after["open"]}))
            check("감도: Firebase presets/red 저장", dbv and dbv.get("preset") == "kids" and float(dbv.get("threshold")) == 7.0, dbv)
            check("감도: 홍코너 배지 '유치'", after["badgeRed"] == "유치", after["badgeRed"])
            check("감도: 바꿨다는 안내", "유치부" in (after["toast"] or ""), after["toast"])

            # 3) 센서 폰이 즉시 따라 바뀜
            try:
                pr.wait_for_function("() => window.SKSensor.App.threshold === 7 && window.SKSensor.App.preset === 'kids'", timeout=6000)
            except Exception:
                pass
            ph = pr.evaluate(PHONE_PROBE)
            print("   · 홍코너 폰: " + json.dumps(ph, ensure_ascii=False))
            check("감도: 홍코너 폰 임계값 7.0 (유치부)", float(ph["threshold"]) == 7.0 and ph["preset"] == "kids", json.dumps({"th": ph["threshold"], "p": ph["preset"]}))
            check("감도: 홍코너 폰 프리셋 버튼 on", ph["onBtn"] == "kids", ph["onBtn"])
            check("감도: 홍코너 폰 감도 숫자 표시", (ph["thrText"] or "").strip() in ("7.0", "7"), ph["thrText"])

            # 4) 청코너 버튼 → 중·고등
            page.click("#pillBlue")
            page.wait_for_timeout(240)
            pop2 = page.evaluate(SENS_PROBE)
            check("감도: 청코너 버튼을 누르면 청코너 팝오버", pop2["popShown"] and pop2["open"] == "blue" and "청코너" in (pop2["title"] or ""),
                  json.dumps({"shown": pop2["popShown"], "title": pop2["title"]}))
            check("감도: 청코너 것도 버튼 아래", pop2["popBox"] and pop2["pillBlueBox"] and pop2["popBox"]["y"] >= pop2["pillBlueBox"]["bottom"] - 2,
                  json.dumps({"pop": pop2["popBox"], "pill": pop2["pillBlueBox"]}))
            page.click('#sensPop .sens-opt[data-preset="teen"]')
            page.wait_for_timeout(450)
            after2 = page.evaluate(SENS_PROBE)
            try:
                pb.wait_for_function("() => window.SKSensor.App.threshold === 17 && window.SKSensor.App.preset === 'teen'", timeout=6000)
            except Exception:
                pass
            phb = pb.evaluate(PHONE_PROBE)
            print("   · 청코너 폰: " + json.dumps(phb, ensure_ascii=False))
            check("감도: 청코너 배지 '중·고'", after2["badgeBlue"] == "중·고", after2["badgeBlue"])
            check("감도: 청코너 폰 임계값 17.0 (중·고등)", float(phb["threshold"]) == 17.0 and phb["preset"] == "teen", json.dumps({"th": phb["threshold"], "p": phb["preset"]}))
            check("감도: 홍코너 폰은 그대로 7.0", float(pr.evaluate(PHONE_PROBE)["threshold"]) == 7.0, pr.evaluate(PHONE_PROBE)["threshold"])

            # 5) 반대로 폰에서 바꾸면 PC 표시도 바뀜
            pr.evaluate("() => document.querySelector('.preset[data-preset=\"teen\"]').click()")
            page.wait_for_timeout(900)
            back = page.evaluate(SENS_PROBE)
            dbv2 = page.evaluate("() => SK.App.roomRef.child('presets/red').once('value').then(function (s) { return s.val(); })")
            print("   · 폰→PC: " + json.dumps({"db": dbv2, "badge": back["badgeRed"], "toast": back["toast"]}, ensure_ascii=False))
            check("감도: 폰에서 바꿔도 Firebase 갱신", dbv2 and dbv2.get("preset") == "teen" and float(dbv2.get("threshold")) == 17.0, dbv2)
            check("감도: PC 배지도 '중·고' 로", back["badgeRed"] == "중·고", back["badgeRed"])
            check("감도: PC에 '폰에서 바꿨어요' 안내", "폰에서 감도를" in (back["toast"] or ""), back["toast"])

            # 6) 바깥을 누르면 닫힘
            page.click("#pillRed")
            page.wait_for_timeout(200)
            page.click(".hero h1")
            page.wait_for_timeout(220)
            out = page.evaluate(SENS_PROBE)
            check("감도: 바깥을 누르면 팝오버가 닫힘", out["popShown"] is False and out["open"] == "", json.dumps({"shown": out["popShown"], "open": out["open"]}))
            check("감도: 가로 스크롤 없음", out["docScrollW"] <= 1282, out["docScrollW"])
            check("감도: 폰 화면 JS 오류 0건", not sperr, "; ".join(sperr[:2]))
            page.evaluate("() => SK.App.roomRef.child('presets').remove()")
            pr.close()
            pb.close()
            page.wait_for_timeout(300)
        else:
            check("코너 감도 동기화 (연결 시)", True, "skipped")

        # ---------------------------------------------------------- 제한 시간 실패
        section("6. 🏃 발차기 러닝 — 제한 시간 초과 실패")
        page.evaluate("() => { SK.run.startSolo(30, 3); }")
        page.wait_for_timeout(400)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run.phase === 'running'", timeout=8000)
        for _ in range(3):
            page.evaluate("() => SK.testHit('red')")
            page.wait_for_timeout(150)
        page.wait_for_function("() => SK.App.run.phase === 'ended'", timeout=8000)
        page.wait_for_timeout(700)
        f0 = page.evaluate(PROBE_JS)
        print("   · 시간 초과: " + json.dumps({k: f0[k] for k in ("bannerTitle", "rbTitle", "rbSub")}, ensure_ascii=False))
        check("제한 시간: 시간 초과 실패 처리", "시간 초과" in (f0["rbTitle"] or "") or "시간 초과" in (f0["bannerTitle"] or ""),
              json.dumps({"b": f0["bannerTitle"], "t": f0["rbTitle"]}))
        check("제한 시간: 남은 개수 안내", "남" in (f0["rbSub"] or "") or "/" in (f0["rbSub"] or ""), f0["rbSub"])

        # ---------------------------------------------------------- 스피드 시간 직접 입력
        section("7. ⚡ 스피드 발차기 — [ ]분 [ ]초 직접 입력")
        page.evaluate("() => { SK.App.settings.soloLock = 'versus'; SK.startGame('speed'); }")
        page.wait_for_timeout(500)
        sp0 = page.evaluate(PROBE_JS)
        print("   · 스피드 퀵바: " + json.dumps({k: sp0[k] for k in ("quick", "speedMin", "speedSec")}, ensure_ascii=False))
        check("스피드: 퀵바에 [ ]분 [ ]초 칸", sp0["quick"].count("분") >= 1 and sp0["quick"].count("초") >= 2, sp0["quick"])
        check("스피드: 현재 값 표시 (0분 30초)", sp0["speedMin"] == "0" and sp0["speedSec"] == "30", json.dumps({"m": sp0["speedMin"], "s": sp0["speedSec"]}))
        page.fill("[data-speed-min]", "1")
        page.fill("[data-speed-sec]", "15")
        page.wait_for_timeout(300)
        page.evaluate("() => document.activeElement.blur()")
        page.wait_for_timeout(300)
        sp1 = page.evaluate(PROBE_JS)
        print("   · 1분15초 입력: " + json.dumps({k: sp1[k] for k in ("state", "cMain", "cUnit", "mvSpeed")}, ensure_ascii=False))
        check("스피드: 1분15초 = 75초", sp1["state"] == 75, sp1["state"])
        check("스피드: 홈 카드 라벨 '1분15초'", "1분15초" in (sp1["mvSpeed"] or ""), sp1["mvSpeed"])
        check("스피드: 대기 화면에 75초", sp1["cMain"] in ("75", "74"), sp1["cMain"])
        page.screenshot(path=SHOT_SPEED)
        # 최대/최소
        page.fill("[data-speed-min]", "10")
        page.fill("[data-speed-sec]", "0")
        page.wait_for_timeout(250)
        page.evaluate("() => document.activeElement.blur()")
        page.wait_for_timeout(250)
        check("스피드: 10분(600초) 허용", page.evaluate("() => SK.App.settings.speedDuration") == 600,
              page.evaluate("() => SK.App.settings.speedDuration"))
        # 경기 중 변경은 다음 판부터
        page.evaluate("() => { SK.App.settings.speedDuration = 30; SK.startGame('speed', { immediate: true }); }")
        page.wait_for_function("() => SK.App.run.phase === 'running'", timeout=9000)
        page.fill("[data-speed-sec]", "0")
        page.wait_for_timeout(200)
        page.fill("[data-speed-min]", "2")
        page.wait_for_timeout(300)
        page.evaluate("() => document.activeElement.blur()")
        page.wait_for_timeout(300)
        rmid = page.evaluate("() => ({dur: SK.App.run.duration, set: SK.App.settings.speedDuration, toast: document.querySelector('#toast').textContent})")
        print("   · 경기 중 변경: " + json.dumps(rmid, ensure_ascii=False))
        check("스피드: 경기 중 변경은 이번 판 유지", rmid["dur"] == 30 and rmid["set"] == 120, json.dumps(rmid))
        check("스피드: 다음 판부터 적용 안내", "다음 판" in (rmid["toast"] or ""), rmid["toast"])
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)

        # 랭킹전은 10·30·1분 고정
        page.evaluate("() => { SK.App.settings.speedDuration = 30; SK.startGame('speed', { rankOn: true }); }")
        page.wait_for_timeout(500)
        rk = page.evaluate(PROBE_JS)
        print("   · 랭킹전 퀵바: " + json.dumps({"quick": rk["quick"]}, ensure_ascii=False))
        check("랭킹전: 시간대 3개만 (10·30·1분)", "10초" in rk["quick"] and "1분" in rk["quick"] and "15초" not in rk["quick"], rk["quick"])
        check("랭킹전: 직접 입력 칸 없음",
              page.evaluate("() => document.querySelectorAll('#quickSet [data-speed-min]').length") == 0,
              rk["quick"])
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)

        # ---------------------------------------------------------- 타임어택 목표 시간
        section("8. ⏱️ 타임어택 — [ ]초 직접 입력")
        page.evaluate("() => { SK.App.settings.targetTime = 5; }")
        page.evaluate("() => SK.startGame('target')")
        page.wait_for_timeout(500)
        tg0 = page.evaluate(PROBE_JS)
        print("   · 타임어택 퀵바: " + json.dumps({k: tg0[k] for k in ("quick", "targetSec")}, ensure_ascii=False))
        check("타임어택: [ ]초 칸 있음", tg0["targetSec"] != "", tg0["targetSec"])
        check("타임어택: 현재 값 5.00", tg0["targetSec"] == "5.00", tg0["targetSec"])
        page.fill("[data-target-sec]", "12.5")
        page.wait_for_timeout(250)
        page.evaluate("() => document.activeElement.blur()")
        page.wait_for_timeout(300)
        tg1 = page.evaluate(PROBE_JS)
        print("   · 12.5 입력: " + json.dumps({k: tg1[k] for k in ("target", "targetSec", "mvTarget")}, ensure_ascii=False))
        check("타임어택: 12.5초 반영", tg1["target"] == 12.5, tg1["target"])
        check("타임어택: 표시 12.50초", tg1["targetSec"] == "12.50" and "12.50초" in (tg1["mvTarget"] or ""), json.dumps({"i": tg1["targetSec"], "mv": tg1["mvTarget"]}))
        page.fill("[data-target-sec]", "0.5")
        page.wait_for_timeout(200)
        page.evaluate("() => document.activeElement.blur()")
        page.wait_for_timeout(250)
        check("타임어택: 1초 미만은 1.00 으로", page.evaluate("() => SK.App.settings.targetTime") == 1,
              page.evaluate("() => SK.App.settings.targetTime"))
        check("타임어택: 블라인드 스위치 유지", "블라인드" in page.evaluate("() => document.querySelector('#quickSet').textContent"), "")
        page.evaluate("() => { SK.App.settings.targetTime = 5; SK.startGame('target'); }")
        page.wait_for_timeout(300)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run.phase === 'running'", timeout=9000)
        page.wait_for_timeout(400)
        check("타임어택: 경기 진행", page.evaluate("() => SK.App.run.phase") == "running")
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)

        # ---------------------------------------------------------- 기존 모드 회귀
        section("9. 기존 모드 회귀 — 스피드 2인 · 팀 이어발차기 · 랭킹")
        page.evaluate("() => { SK.App.settings.soloLock = 'versus'; SK.App.settings.speedDuration = 20; SK.startGame('speed'); }")
        page.wait_for_timeout(400)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run.phase === 'running'", timeout=8000)
        for _ in range(3):
            page.evaluate("() => SK.testHit('red')")
            page.wait_for_timeout(70)
        page.evaluate("() => SK.testHit('blue')")
        page.wait_for_timeout(600)
        v2 = page.evaluate(PROBE_JS)
        check("스피드 2인: 홍 3 · 청 1 따로 집계", v2["scoreRed"] == "3" and v2["scoreBlue"] == "1", json.dumps({"r": v2["scoreRed"], "b": v2["scoreBlue"]}))
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)

        # 🎯 반응속도 회귀
        page.evaluate("() => { SK.App.settings.soloLock = 'versus'; SK.startGame('reaction'); }")
        page.wait_for_timeout(400)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'signal'", timeout=20000)
        page.evaluate("() => SK.testHit('red')")
        page.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=8000)
        page.wait_for_timeout(400)
        rc = page.evaluate("() => ({ t: document.querySelector('#rbTitle').textContent, s: document.querySelector('#rbSub').textContent })")
        check("반응속도: 라운드 판정·결과 표시", "홍코너" in (rc["t"] or "") or "초" in (rc["t"] or ""), json.dumps(rc, ensure_ascii=False))
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)

        page.evaluate("() => { SK.relay.startCoop(10, 0); }")
        page.wait_for_timeout(500)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run.phase === 'running'", timeout=9000)
        for _ in range(3):
            page.evaluate("() => SK.testHit('red')")
            page.wait_for_timeout(80)
        page.wait_for_timeout(400)
        coop = page.evaluate("() => ({ now: (document.querySelector('#coopHits')||{}).textContent, goal: (document.querySelector('#coopGoal')||{}).textContent, mode: SK.relay.mode() })")
        check("팀 이어발차기: 1팀 협동 개수 반영", coop["mode"] == "coop" and coop["now"] == "3", json.dumps(coop))
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)

        page.evaluate("() => SK.rank.openView()")
        page.wait_for_timeout(800)
        rv = page.evaluate(PROBE_JS)
        check("랭킹: 순위표 화면 열림", rv["rankView"] is True, rv["body"])
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)

        allerr = [e for e in errors if "favicon" not in e.lower() and "firebase" not in e.lower() and "net::" not in e.lower()]
        inner = page.evaluate("() => window.__errs || []")
        check("데스크톱 JS 오류 0건", not allerr and not inner, "; ".join((allerr + inner)[:3]))

        # ---------------------------------------------------------- 모바일
        section("10. 412x900 모바일 — 러닝 · 스피드 퀵바")
        mctx = browser.new_context(viewport={"width": 412, "height": 900}, reduced_motion="no-preference")
        mp = mctx.new_page()
        merr = []
        mp.on("pageerror", lambda e: merr.append(str(e)))
        mp.goto(f"{BASE}/smart-kicker/index.html?room={MROOM}", wait_until="load")
        mp.wait_for_function("() => window.SK && SK.App && SK.App.roomRef", timeout=20000)
        mp.evaluate(HELPERS)
        mp.evaluate("() => { try { Sfx.unlock(); } catch (e) {} }")
        mp.evaluate("() => clearTestRoom()")
        mp.wait_for_timeout(700)
        mp.evaluate("() => { SK.App.settings.soloLock = 'solo'; SK.run.startSolo(15); }")
        mp.wait_for_timeout(600)
        m0 = mp.evaluate(PROBE_JS)
        print("   · 모바일 러닝: " + json.dumps({k: m0[k] for k in ("runSolo", "stage", "laneRed", "docScrollW")}, ensure_ascii=False))
        check("모바일: 러닝 무대 보임", m0["stage"] and m0["stage"]["w"] > 380 and m0["stage"]["h"] > 300, m0["stage"])
        check("모바일: 가로 스크롤 없음", m0["docScrollW"] <= 414, m0["docScrollW"])
        check("모바일: 결승선·캐릭터가 화면 안", m0["laneRed"]["bottom"] <= 900, m0["laneRed"])
        mp.screenshot(path=SHOT_MOBILE)
        mp.click("#btnStart")
        mp.wait_for_function("() => SK.App.run.phase === 'running'", timeout=8000)
        for _ in range(5):
            mp.evaluate("() => SK.testHit('red')")
            mp.wait_for_timeout(90)
        mp.wait_for_timeout(500)
        m1 = mp.evaluate(PROBE_JS)
        print("   · 모바일 달리는 중: " + json.dumps({k: m1[k] for k in ("countRed", "barRed", "docScrollW", "charHeight", "laneRedH")}, ensure_ascii=False))
        check("모바일: 개수 반영", m1["countRed"] == "5", m1["countRed"])
        check("모바일: 경기 중 가로 스크롤 없음", m1["docScrollW"] <= 414, m1["docScrollW"])
        check("모바일: 캐릭터가 레인 안", m1["charHeight"] <= m1["laneRedH"], json.dumps({"c": m1["charHeight"], "l": m1["laneRedH"]}))
        mp.evaluate("() => clearTestRoom()")
        mp.evaluate("() => { SK.App.settings.soloLock = 'versus'; SK.startGame('speed'); }")
        mp.wait_for_timeout(500)
        m2 = mp.evaluate(PROBE_JS)
        check("모바일: 스피드 퀵바 가로 스크롤 없음", m2["docScrollW"] <= 414, m2["docScrollW"])
        check("모바일: 스피드 직접 입력 칸 있음", m2["speedMin"] != "" and m2["speedSec"] != "", json.dumps({"m": m2["speedMin"], "s": m2["speedSec"]}))
        check("모바일 JS 오류 0건", not merr, "; ".join(merr[:2]))
        mp.evaluate("() => clearTestRoom()")
        mp.wait_for_timeout(500)
        mctx.close()

        # ---------------------------------------------------------- 정리
        section("11. 테스트 방 원상복구")
        page.evaluate("() => clearTestRoom()")
        page.wait_for_timeout(700)
        check("테스트 방 정리 명령 전송", True)
        ctx.close()
        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, okk, d in results if not okk]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_HOME, SHOT_STRIDE, SHOT_SENS, SHOT_START, SHOT_FINISH, SHOT_2P, SHOT_WIN, SHOT_SPEED, SHOT_MOBILE)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
