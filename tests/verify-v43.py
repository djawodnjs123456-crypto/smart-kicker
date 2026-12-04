#!/usr/bin/env python3
"""SMART KICKER v43 검증
------------------------------------------------
1) 인라인 스크립트 문법 검사 (esprima) — index/sensor/sw/js
2) 게임 규칙·센서 단위 테스트 (tests/index.html)
3) ⚡ 스피드 · 🎯 반응속도 · ⏱️ 타임어택 — 센서 1개 자동 감지
   - 센서 0개: 기존 2인(홍·청) 화면 유지 (키보드 R/B 대결)
   - 센서 정확히 1개만 온라인: 자동으로 1인 단독(가운데 큰 화면)
   - 센서 2개: 자동으로 2인 대결 복귀
   - 퀵바 자동 / 1인(단독) / 2인(대결) 수동 고정
   - 경기 중에는 레이아웃이 바뀌지 않음 (▶ 시작 전 대기 중에만)
4) 1인 단독 큰 화면 내용
   - 스피드: 내 발차기 개수 + 남은 시간(마지막 5초 빨간 펄스) + 연타 콤보 + 결과 요약
   - 반응속도: 준비 → 초록불(차!) → 내 반응속도 + 최고 기록
   - 타임어택: 목표 · 내 기록 · 오차 · 정밀도 평가
   - 어느 센서로 차든(키보드 Space/R/B·터치) 1인 기록으로 합산
5) 2인 대결 회귀 없음 (홍·청 좌우 분할·개별 점수·승자 강조)
6) 412x900 모바일 — 1인 카드 잘림/가로 스크롤 없음
7) JS 오류 0건 + downloads/smart-kicker-v43-*.png 캡처, 테스트 방 원상복구

실행: python3 tests/verify-v43.py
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
ROOM = "9821"
MROOM = "9822"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_SPEED = os.path.join(SHOTS, "smart-kicker-v43-speed-solo.png")
SHOT_REACTION = os.path.join(SHOTS, "smart-kicker-v43-reaction-solo.png")
SHOT_TARGET = os.path.join(SHOTS, "smart-kicker-v43-timeattack-solo.png")
SHOT_VERSUS = os.path.join(SHOTS, "smart-kicker-v43-versus.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v43-mobile.png")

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
    check("sw.js CACHE = smartkick-v43", "'smartkick-v43'" in sw, sw.splitlines()[3])
    check("sw.js js 파일 ?v=43", "./js/core.js?v=43" in sw and "./js/sfx.js?v=43" in sw, "없음")
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    check("index.html Patch 1.0.43 🔄", "Patch 1.0.43" in html, "없음")
    check("index.html js/core.js?v=43", 'js/core.js?v=43' in html, "없음")
    check("index.html 1인 패널(#soloPanel)", 'id="soloPanel"' in html, "없음")
    check("index.html 퀵바 1인/2인 칩", 'data-quick="solo"' in html and 'data-quick="soloAuto"' in html, "없음")
    check("index.html 사용법에 1인 단독 안내", "1인 단독 (센서 1개)" in html, "없음")
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    check("sensor.html js/core.js?v=43", 'js/core.js?v=43' in sen, "없음")
    core = open(os.path.join(ROOT, "js/core.js"), encoding="utf-8").read()
    for fn in ("soloSupported", "sanitizeSoloLock", "soloFromSensors", "countHitsBoth",
               "describeSoloSpeed", "soloBestTime", "targetRating", "signedDiff"):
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
        red: null, blue: null, result: null, coop: null,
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
    return { x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height), bottom: Math.round(b.bottom) }; };
  var run = (SK.App && SK.App.run) || null;
  return {
    body: document.body.className,
    mode: run ? run.mode : '',
    phase: run ? run.phase : '',
    solo: !!(run && run.solo),
    soloLock: SK.solo.lock(),
    sideRed: disp('#sideRed'),
    sideBlue: disp('#sideBlue'),
    panel: disp('#soloPanel'),
    center: rect('.center'),
    panelBox: rect('#soloPanel'),
    big: (q('#soloBig') || {}).textContent,
    bigFont: parseFloat(css('#soloBig', 'font-size')) || 0,
    bigCls: (q('#soloBig') || {}).className,
    unit: (q('#soloUnit') || {}).textContent,
    sub: (q('#soloSub') || {}).textContent,
    combo: (q('#soloCombo') || {}).textContent,
    comboOn: q('#soloCombo') ? q('#soloCombo').classList.contains('show') : false,
    clock: (q('#soloClockNum') || {}).textContent,
    clockLbl: (q('#soloClockLbl') || {}).textContent,
    clockShown: disp('#soloClock'),
    clockFinal: q('#soloClock') ? q('#soloClock').classList.contains('final') : false,
    clockBorder: css('#soloClock', 'border-top-color'),
    clockFont: parseFloat(css('#soloClockNum', 'font-size')) || 0,
    statsShown: disp('#soloStats'),
    statTarget: (q('#soloTarget') || {}).textContent,
    statHit: (q('#soloHit') || {}).textContent,
    statDiff: (q('#soloDiff') || {}).textContent,
    rating: (q('#soloRating') || {}).textContent,
    goGreen: q('.center') ? q('.center').classList.contains('go-green') : false,
    quick: (q('#quickSet') || {}).textContent,
    quickSoloOn: (function () { var b = q('#quickSet [data-quick="solo"][data-v="1"]'); return b ? b.classList.contains('on') : false; })(),
    quickAutoOn: (function () { var b = q('#quickSet [data-quick="soloAuto"]'); return b ? b.classList.contains('on') : false; })(),
    quickVersusOn: (function () { var b = q('#quickSet [data-quick="solo"][data-v="0"]'); return b ? b.classList.contains('on') : false; })(),
    hitBlueHidden: q('#btnHitBlue') ? q('#btnHitBlue').classList.contains('hidden') : false,
    hitRedText: (q('#btnHitRed') || {}).textContent,
    scoreRed: (q('#scoreRed') || {}).textContent,
    scoreBlue: (q('#scoreBlue') || {}).textContent,
    toast: (q('#toast') || {}).textContent,
    toastOn: q('#toast') ? q('#toast').classList.contains('show') : false,
    resultShown: q('#resultBar') ? q('#resultBar').classList.contains('show') : false,
    rbTitle: (q('#rbTitle') || {}).textContent,
    rbSub: (q('#rbSub') || {}).textContent,
    rbBox: rect('#resultBar'),
    docScrollW: document.documentElement.scrollWidth,
    docScrollH: document.documentElement.scrollHeight,
    hits: run ? (run.lastSoloHits || 0) : 0,
    soloBest: SK.solo.best('reaction', '')
  };
}
"""

ERROR_LOG = """() => {
  window.__errs = [];
  window.addEventListener('error', function (e) { window.__errs.push('error: ' + e.message); });
  window.addEventListener('unhandledrejection', function (e) { window.__errs.push('rejection: ' + (e.reason && e.reason.message || e.reason)); });
}
"""


def wait_sensor_state(page, want_solo, timeout=6000):
    page.wait_for_function(
        "(want) => !!(SK.App.run && !!SK.App.run.solo === want)", arg=want_solo, timeout=timeout)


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
        check("단위 테스트 470개 이상 (v43 1인 단독 추가)", summ and summ["total"] >= 470, json.dumps(summ))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        # ---------------------------------------------------------- 1280x720
        section("3. 1280x720 — 센서 1개 자동 감지 · 1인 단독 스피드")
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
        page.evaluate("() => { SK.App.settings.soloLock = ''; SK.App.local.soloBest = {}; try { localStorage.removeItem('sk_solo_best_v1'); } catch (e) {} }")
        page.evaluate("() => clearTestRoom()")
        page.wait_for_timeout(900)

        # 센서 0개 → 2인 화면 유지
        page.evaluate("() => { SK.App.settings.speedDuration = 10; SK.startGame('speed'); }")
        page.wait_for_timeout(500)
        base = page.evaluate(PROBE_JS)
        print("   · 센서 0개: " + json.dumps({k: base[k] for k in ("solo", "sideRed", "panel", "center", "quick")}, ensure_ascii=False))
        check("센서 0개: 2인 대결 화면", base["solo"] is False and base["sideRed"] == "flex", json.dumps({"solo": base["solo"], "side": base["sideRed"]}))
        check("센서 0개: 1인 패널 숨김", base["panel"] == "none", base["panel"])
        check("퀵바: 자동/1인/2인 칩 표시", "자동" in base["quick"] and "1인(단독)" in base["quick"] and "2인(대결)" in base["quick"], base["quick"])
        check("퀵바: '자동'이 켜져 있음", base["quickAutoOn"], base["quick"])

        # 센서 1개(홍) 연결 → 자동으로 1인 단독
        page.evaluate("() => setSensor('red', true)")
        wait_sensor_state(page, True)
        page.wait_for_timeout(500)
        s1 = page.evaluate(PROBE_JS)
        print("   · 센서 1개(홍): " + json.dumps({k: s1[k] for k in ("solo", "body", "sideRed", "panel", "center", "big", "sub", "hitBlueHidden", "hitRedText", "toast")}, ensure_ascii=False))
        check("센서 1개(홍) → 자동 1인 단독", s1["solo"] is True, s1["body"])
        check("1인: mode-solo·solo-speed 클래스", "mode-solo" in s1["body"] and "solo-speed" in s1["body"], s1["body"])
        check("1인: 홍·청 좌우 숨김", s1["sideRed"] == "none" and s1["sideBlue"] == "none", json.dumps({"r": s1["sideRed"], "b": s1["sideBlue"]}))
        check("1인: 가운데 카드가 화면 전체 폭", s1["center"]["w"] >= 1180, s1["center"])
        check("1인: 자동 전환 안내 토스트", s1["toastOn"] and "1인 단독" in (s1["toast"] or ""), s1["toast"])
        check("1인: 청 타격 버튼 숨김", s1["hitBlueHidden"], s1["hitBlueHidden"])
        check("1인: 홍 타격 버튼 → '내 타격'", "내 타격" in (s1["hitRedText"] or ""), s1["hitRedText"])
        check("1인: 시작 전 큰 숫자 0 + 대기 안내", s1["big"] == "0" and "▶ 시작" in (s1["sub"] or ""), json.dumps({"b": s1["big"], "s": s1["sub"]}))
        check("1인: 남은 시간 시계 표시", s1["clockShown"] == "flex" and s1["clock"] == "0:10", json.dumps({"d": s1["clockShown"], "c": s1["clock"]}))

        # 시작 → 3·2·1 카운트다운이 가운데 큰 숫자로
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'countdown'", timeout=8000)
        page.wait_for_timeout(350)          # 다음 프레임에 그려진 숫자를 읽습니다
        cd = page.evaluate(PROBE_JS)
        print("   · 카운트다운: " + json.dumps({k: cd[k] for k in ("big", "unit", "solo")}, ensure_ascii=False))
        check("카운트다운: 큰 숫자 1~3", cd["big"] in ("1", "2", "3"), cd["big"])
        check("카운트다운: '초 뒤 시작'", "뒤 시작" in (cd["unit"] or ""), cd["unit"])

        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=8000)
        # 홍 센서 + 청 센서(키보드 B) 둘 다 쳐도 한 사람 기록으로 합산
        for _ in range(5):
            page.evaluate("() => SK.testHit('red')")
            page.wait_for_timeout(70)
        page.evaluate("() => SK.testHit('blue')")
        page.wait_for_timeout(1400)          # 시계가 한 번 줄어든 뒤에 읽습니다
        run1 = page.evaluate(PROBE_JS)
        print("   · 경기 중: " + json.dumps({k: run1[k] for k in ("hits", "big", "unit", "combo", "clock", "clockFinal", "bigFont", "panelBox")}, ensure_ascii=False))
        check("스피드: 홍·청 타격 합쳐 6개", run1["hits"] == 6 and run1["big"] == "6", json.dumps({"h": run1["hits"], "b": run1["big"]}))
        check("스피드: 큰 숫자 폰트 100px 이상", run1["bigFont"] >= 100, run1["bigFont"])
        check("스피드: 연타 콤보 표시", "연타" in (run1["combo"] or ""), run1["combo"])
        check("스피드: 남은 시간이 줄어듦", run1["clock"] != "0:10" and run1["clock"].startswith("0:0"), run1["clock"])
        check("스피드: 1인 카드가 720 안에", run1["panelBox"]["bottom"] <= 720 and run1["panelBox"]["y"] >= 0, run1["panelBox"])
        page.screenshot(path=SHOT_SPEED)

        # 마지막 5초 빨간 펄스
        page.wait_for_function("() => document.querySelector('#soloClock').classList.contains('final')", timeout=12000)
        page.wait_for_function("() => document.querySelector('#soloClockNum').textContent === '0:03'", timeout=8000)
        fin5 = page.evaluate(PROBE_JS)
        print("   · 마지막 5초: " + json.dumps({k: fin5[k] for k in ("clock", "clockFinal", "clockBorder", "big", "bigCls")}, ensure_ascii=False))
        check("마지막 5초: 시계 0:03", fin5["clock"] == "0:03", fin5["clock"])
        check("마지막 5초: 시계 빨간 펄스", fin5["clockFinal"] and "255, 61, 95" in (fin5["clockBorder"] or ""), fin5["clockBorder"])
        check("마지막 5초: 개수 숫자 유지", fin5["big"] == "6", fin5["big"])

        page.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=12000)
        page.wait_for_timeout(600)
        end1 = page.evaluate(PROBE_JS)
        print("   · 스피드 종료: " + json.dumps({k: end1[k] for k in ("rbTitle", "rbSub", "big", "sub", "rating")}, ensure_ascii=False))
        check("스피드 종료: '🙋 6개!' 결과", "6개" in (end1["rbTitle"] or ""), end1["rbTitle"])
        check("스피드 종료: 최고 기록 요약", "최고 기록" in (end1["rbSub"] or ""), end1["rbSub"])
        check("스피드 종료: 카드에 신기록 요약", "신기록" in (end1["sub"] or ""), end1["sub"])
        check("스피드 종료: 결과 바가 화면 안", end1["rbBox"] and end1["rbBox"]["bottom"] <= 720, end1["rbBox"])

        # 다시 하기 → 1인 화면 유지
        page.click("#rbAgain")
        page.wait_for_timeout(600)
        again = page.evaluate(PROBE_JS)
        check("다시 하기: 1인 단독 유지", again["solo"] is True and again["panel"] == "flex", json.dumps({"s": again["solo"], "p": again["panel"]}))

        # ---------------------------------------------------------- 반응속도
        section("4. 🎯 반응속도 1인 단독 — 준비 → 초록불 → 내 반응속도")
        page.evaluate("() => { SK.startGame('reaction'); }")
        page.wait_for_timeout(500)
        r0 = page.evaluate(PROBE_JS)
        print("   · 반응속도 대기: " + json.dumps({k: r0[k] for k in ("solo", "big", "unit", "sub", "clockShown", "statsShown")}, ensure_ascii=False))
        check("반응속도: 1인 단독 유지", r0["solo"] is True, r0["body"])
        check("반응속도: 시작 전 '준비'", r0["big"] == "준비", r0["big"])
        check("반응속도: 시계·스탯 숨김", r0["clockShown"] == "none" and r0["statsShown"] == "none", json.dumps({"c": r0["clockShown"], "s": r0["statsShown"]}))

        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'signal'", timeout=15000)
        page.wait_for_timeout(120)
        sig = page.evaluate(PROBE_JS)
        print("   · 초록불: " + json.dumps({k: sig[k] for k in ("big", "unit", "goGreen", "sub")}, ensure_ascii=False))
        check("반응속도: 초록불에 '차!'", sig["big"] == "차!" and sig["unit"] == "지금!", json.dumps({"b": sig["big"], "u": sig["unit"]}))
        check("반응속도: 카드 초록불", sig["goGreen"], sig["goGreen"])
        page.screenshot(path=SHOT_REACTION)
        page.evaluate("() => SK.testHit('blue')")     # 청 센서로 쳐도 1인 기록
        page.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=6000)
        page.wait_for_timeout(500)
        rend = page.evaluate(PROBE_JS)
        print("   · 반응속도 종료: " + json.dumps({k: rend[k] for k in ("rbTitle", "rbSub", "big", "unit", "sub", "soloBest")}, ensure_ascii=False))
        check("반응속도: '⚡ x.xx초!' 결과", "초!" in (rend["rbTitle"] or "") and "⚡" in (rend["rbTitle"] or ""), rend["rbTitle"])
        check("반응속도: 큰 화면에 초 기록", rend["unit"] == "초" and re.match(r"^\d+\.\d\d$", rend["big"] or ""), json.dumps({"b": rend["big"], "u": rend["unit"]}))
        check("반응속도: 최고 기록 저장", 0 < (rend["soloBest"] or 0) < 6, rend["soloBest"])

        # ---------------------------------------------------------- 타임어택
        section("5. ⏱️ 타임어택 1인 단독 — 목표 · 내 기록 · 오차 · 정밀도")
        page.evaluate("() => { SK.App.settings.targetTime = 5; SK.App.settings.blind = false; SK.startGame('target'); }")
        page.wait_for_timeout(500)
        t0 = page.evaluate(PROBE_JS)
        print("   · 타임어택 대기: " + json.dumps({k: t0[k] for k in ("solo", "big", "unit", "statTarget", "statHit", "statsShown")}, ensure_ascii=False))
        check("타임어택: 1인 단독 유지", t0["solo"] is True, t0["body"])
        check("타임어택: 목표 5.00 표시", t0["statTarget"] == "5.00", t0["statTarget"])
        check("타임어택: 스탯(목표·기록·오차) 보임", t0["statsShown"] == "flex", t0["statsShown"])

        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=9000)
        page.wait_for_timeout(4500)
        mid = page.evaluate(PROBE_JS)
        check("타임어택: 경과 시간이 크게", re.match(r"^\d+\.\d\d$", mid["big"] or "") and float(mid["big"]) >= 3.5, mid["big"])
        page.wait_for_function("() => (SK.now() - SK.App.run.startAt) >= 5000", timeout=4000)
        page.evaluate("() => SK.testHit('red')")
        page.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=6000)
        page.wait_for_timeout(500)
        tend = page.evaluate(PROBE_JS)
        print("   · 타임어택 종료: " + json.dumps({k: tend[k] for k in ("rbTitle", "rbSub", "big", "statTarget", "statHit", "statDiff", "rating")}, ensure_ascii=False))
        check("타임어택: 내 기록 표시", re.match(r"^\d+\.\d\d$", tend["statHit"] or "") is not None, tend["statHit"])
        check("타임어택: 오차 부호 표시", (tend["statDiff"] or "").startswith(("+", "-", "0")), tend["statDiff"])
        check("타임어택: 정밀도 평가 문구", bool(tend["rating"]) and tend["rating"] != "", tend["rating"])
        check("타임어택: 오차 0.35초 이내 → 좋은 평가", float(tend["statDiff"] or 9) <= 0.35 if not (tend["statDiff"] or "").startswith("0") else True,
              json.dumps({"diff": tend["statDiff"], "rating": tend["rating"]}))
        check("타임어택: 결과 제목이 정밀도", (tend["rbTitle"] or "") == tend["rating"], json.dumps({"rb": tend["rbTitle"], "r": tend["rating"]}))
        page.screenshot(path=SHOT_TARGET)

        # ---------------------------------------------------------- 수동 고정
        section("6. 퀵바 수동 고정 — 1인(단독) / 2인(대결) / 자동")
        page.evaluate("() => { SK.App.settings.speedDuration = 10; SK.startGame('speed'); }")
        page.wait_for_timeout(400)
        page.click('#quickSet [data-quick="solo"][data-v="0"]')
        page.wait_for_timeout(500)
        vs = page.evaluate(PROBE_JS)
        print("   · 수동 2인: " + json.dumps({k: vs[k] for k in ("solo", "sideRed", "quickVersusOn", "panel")}, ensure_ascii=False))
        check("수동 2인: 센서 1개라도 2인 화면 고정", vs["solo"] is False and vs["sideRed"] == "flex", json.dumps({"s": vs["solo"], "side": vs["sideRed"]}))
        check("수동 2인: '2인(대결)' 칩 켜짐", vs["quickVersusOn"], vs["quick"])
        page.click('#quickSet [data-quick="solo"][data-v="1"]')
        page.wait_for_timeout(500)
        so = page.evaluate(PROBE_JS)
        check("수동 1인: 2인 대결 중에도 1인 고정", so["solo"] is True and so["panel"] == "flex", json.dumps({"s": so["solo"], "p": so["panel"]}))
        page.click('#quickSet [data-quick="soloAuto"]')
        page.wait_for_timeout(500)
        au = page.evaluate(PROBE_JS)
        check("자동: 다시 센서(1개) 상태로 1인", au["solo"] is True and au["quickAutoOn"], json.dumps({"s": au["solo"], "a": au["quickAutoOn"]}))

        # 센서 2개 → 자동으로 2인 복귀
        page.evaluate("() => setSensor('blue', true)")
        wait_sensor_state(page, False)
        page.wait_for_timeout(400)
        both = page.evaluate(PROBE_JS)
        print("   · 센서 2개: " + json.dumps({k: both[k] for k in ("solo", "body", "sideRed", "toast")}, ensure_ascii=False))
        check("센서 2개 → 자동으로 2인 대결 복귀", both["solo"] is False and both["sideRed"] == "flex", json.dumps({"s": both["solo"], "side": both["sideRed"]}))
        check("2인 복귀 안내 토스트", "2인 대결" in (both["toast"] or ""), both["toast"])
        check("2인: 1인 패널 숨김·타격 버튼 복원", both["panel"] == "none" and both["hitBlueHidden"] is False, json.dumps({"p": both["panel"], "h": both["hitBlueHidden"]}))

        # ---------------------------------------------------------- 경기 중에는 안 바뀜
        section("7. 경기 중 레이아웃 고정 — 1인으로 시작해 2개가 돼도 그대로")
        page.evaluate("() => setSensor('blue', false)")
        wait_sensor_state(page, True)
        page.wait_for_timeout(400)
        page.evaluate("() => { SK.App.settings.speedDuration = 15; SK.startGame('speed'); }")
        page.wait_for_timeout(400)
        pre = page.evaluate(PROBE_JS)
        check("1인으로 시작 준비", pre["solo"] is True, pre["body"])
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=8000)
        page.evaluate("() => setSensor('blue', true)")
        page.wait_for_timeout(2500)
        during = page.evaluate(PROBE_JS)
        print("   · 경기 중: " + json.dumps({k: during[k] for k in ("solo", "phase", "body")}, ensure_ascii=False))
        check("경기 중: 2개가 붙어도 1인 화면 유지", during["solo"] is True and "mode-solo" in during["body"], during["body"])
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)
        page.evaluate("() => { SK.App.settings.speedDuration = 10; SK.startGame('speed'); }")
        page.wait_for_timeout(600)
        after = page.evaluate(PROBE_JS)
        check("대기로 돌아오면 2인으로 복귀", after["solo"] is False, after["body"])

        # ---------------------------------------------------------- 2인 회귀
        section("8. 🔴🔵 2인 대결 회귀 — 좌우 분할·개별 점수")
        page.evaluate("() => { SK.App.settings.soloLock = 'versus'; SK.App.settings.speedDuration = 20; SK.startGame('speed'); }")
        page.wait_for_timeout(500)
        v0 = page.evaluate(PROBE_JS)
        check("2인: 홍·청 좌우 표시", v0["sideRed"] == "flex" and v0["sideBlue"] == "flex", json.dumps({"r": v0["sideRed"], "b": v0["sideBlue"]}))
        check("2인: 가운데 칸이 좁은 타이머(30vw 이하)", v0["center"]["w"] <= 420, v0["center"])
        check("2인: 1인 패널 숨김", v0["panel"] == "none", v0["panel"])
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=8000)
        for _ in range(3):
            page.evaluate("() => SK.testHit('red')")
            page.wait_for_timeout(60)
        page.evaluate("() => SK.testHit('blue')")
        page.wait_for_timeout(500)
        vs2 = page.evaluate(PROBE_JS)
        print("   · 2인 점수: " + json.dumps({"red": vs2["scoreRed"], "blue": vs2["scoreBlue"]}, ensure_ascii=False))
        check("2인: 홍 3 · 청 1 따로 집계", vs2["scoreRed"] == "3" and vs2["scoreBlue"] == "1", json.dumps({"r": vs2["scoreRed"], "b": vs2["scoreBlue"]}))
        page.screenshot(path=SHOT_VERSUS)
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)

        allerr = [e for e in errors if "favicon" not in e.lower() and "firebase" not in e.lower() and "net::" not in e.lower()]
        inner = page.evaluate("() => window.__errs || []")
        check("데스크톱 JS 오류 0건", not allerr and not inner, "; ".join((allerr + inner)[:3]))

        # ---------------------------------------------------------- 모바일
        section("9. 412x900 모바일 — 1인 단독 카드")
        mctx = browser.new_context(viewport={"width": 412, "height": 900}, reduced_motion="no-preference")
        mp = mctx.new_page()
        merr = []
        mp.on("pageerror", lambda e: merr.append(str(e)))
        mp.goto(f"{BASE}/smart-kicker/index.html?room={MROOM}", wait_until="load")
        mp.wait_for_function("() => window.SK && SK.App && SK.App.roomRef", timeout=20000)
        mp.evaluate(HELPERS)
        mp.evaluate("() => { try { Sfx.unlock(); } catch (e) {} }")
        mp.evaluate("() => clearTestRoom()")
        mp.wait_for_timeout(800)
        mp.evaluate("() => { SK.App.settings.soloLock = 'solo'; SK.App.settings.speedDuration = 10; SK.startGame('speed'); }")
        mp.wait_for_timeout(600)
        m0 = mp.evaluate(PROBE_JS)
        print("   · 모바일 스피드: " + json.dumps({k: m0[k] for k in ("solo", "center", "panelBox", "bigFont", "docScrollW", "clock", "unit")}, ensure_ascii=False))
        check("모바일: 1인 단독", m0["solo"] is True, m0["body"])
        check("모바일: 가로 스크롤 없음", m0["docScrollW"] <= 414, m0["docScrollW"])
        check("모바일: 카드가 화면 안에", m0["panelBox"]["bottom"] <= 900 and m0["panelBox"]["y"] >= 0, m0["panelBox"])
        check("모바일: 큰 숫자 80px 이상", m0["bigFont"] >= 80, m0["bigFont"])
        mp.screenshot(path=SHOT_MOBILE)

        mp.click("#btnStart")
        mp.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=8000)
        for _ in range(4):
            mp.evaluate("() => SK.testHit('red')")
            mp.wait_for_timeout(80)
        mp.wait_for_timeout(400)
        m1 = mp.evaluate(PROBE_JS)
        print("   · 모바일 경기 중: " + json.dumps({k: m1[k] for k in ("big", "clock", "docScrollW", "panelBox", "combo")}, ensure_ascii=False))
        check("모바일: 개수 반영", m1["big"] == "4", m1["big"])
        check("모바일: 경기 중 가로 스크롤 없음", m1["docScrollW"] <= 414, m1["docScrollW"])
        check("모바일: 경기 중 카드가 화면 안에", m1["panelBox"]["bottom"] <= 900, m1["panelBox"])
        mp.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=14000)
        mp.wait_for_timeout(500)
        m2 = mp.evaluate(PROBE_JS)
        check("모바일: 결과 바가 화면 안", m2["rbBox"] and m2["rbBox"]["x"] >= 0 and m2["rbBox"]["bottom"] <= 900, m2["rbBox"])
        check("모바일 JS 오류 0건", not merr, "; ".join(merr[:2]))
        mp.evaluate("() => clearTestRoom()")
        mp.wait_for_timeout(500)
        mctx.close()

        # ---------------------------------------------------------- 정리
        section("10. 테스트 방 원상복구")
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
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_SPEED, SHOT_REACTION, SHOT_TARGET, SHOT_VERSUS, SHOT_MOBILE)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
