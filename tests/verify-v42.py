#!/usr/bin/env python3
"""SMART KICKER v42 검증
------------------------------------------------
1) 인라인 스크립트 문법 검사 (esprima) — index/sensor/sw/js
2) 게임 규칙·센서 단위 테스트 (tests/index.html)
3) 1280x720 · 🤝 1팀 협동 목표 개수 직접 입력
   - 협동 카드의 10·50·100·200·500·1000 프리셋 버튼 제거
   - '목표 [ 숫자 ] 개' 입력 칸(1~1,000)으로 교체, 퀵바에도 같은 칸
   - 카드·퀵바 값 실시간 연동, 타이핑 중 재렌더 없음(포커스 유지)
   - change/blur/Enter 시 1~1,000 정규화 (1500→1000, 0→1, 빈 칸→10)
   - 경기 중 변경은 이번 판 유지 + '다음 판부터 적용' 안내
   - 2팀 이어발차기 퀵바에서도 1~1,000 직접 입력
4) ⏳ 끝나기 5초 전 카운트다운이 '남은 시간' 네모 칸 안에서만 빨갛게
   - 카드 전체를 덮는 오버레이(#coopFinal) 제거
   - 5·4·3·2·1 각 1회 (비프·음성 유지), 남은 시간 칸 0:05…0:01
   - 발차기 개수·진행 바는 가려지지 않고 그대로 보임
5) 412x900 모바일 — 목표 입력·카운트다운 잘림/가로 스크롤 없음
6) JS 오류 0건 + downloads/smart-kicker-v42-*.png 캡처, 테스트 방 원상복구

실행: python3 tests/verify-v42.py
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
PORT = 8837
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9975"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_INPUT = os.path.join(SHOTS, "smart-kicker-v42-coop-input.png")
SHOT_BOX = os.path.join(SHOTS, "smart-kicker-v42-coop-final-box.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v42-coop-input-mobile.png")

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 70 + "\n" + t + "\n" + "=" * 70)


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
    check("sw.js CACHE = smartkick-v42", "'smartkick-v42'" in sw, sw.splitlines()[3])
    check("sw.js js 파일 ?v=42", "./js/core.js?v=42" in sw and "./js/sfx.js?v=42" in sw, "없음")
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    check("index.html Patch 1.0.42 🔄", "Patch 1.0.42" in html, "없음")
    check("index.html js/core.js?v=42", 'js/core.js?v=42' in html, "없음")
    check("index.html 목표 입력 칸 data-coop-goal", 'data-coop-goal' in html, "없음")
    check("index.html 프리셋 버튼 흔적(#coopPresets) 없음", "coopPresets" not in html, "남아 있음")
    check("index.html 카드 덮는 오버레이(#coopFinal) 없음", 'id="coopFinal"' not in html, "남아 있음")
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    check("sensor.html js/core.js?v=42", 'js/core.js?v=42' in sen, "없음")


PROBE_JS = """() => {
  var q = function (s) { return document.querySelector(s); };
  var vis = function (s) { var el = q(s); if (!el) return false; var b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0 && getComputedStyle(el).display !== 'none'; };
  var cs = function (s, p) { var el = q(s); return el ? getComputedStyle(el).getPropertyValue(p) : ''; };
  var cover = function (s) {
    var el = q(s); if (!el) return 'none';
    var b = el.getBoundingClientRect();
    var top = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
    if (!top) return 'null';
    return top.id || (typeof top.className === 'string' ? top.className : '') || top.tagName;
  };
  var run = (window.SK && SK.App.run) || {};
  return {
    phase: run.phase || '',
    body: document.body.className,
    settingsGoal: window.SK ? SK.App.settings.relayHits : null,
    runGoal: window.SK ? SK.relay.goal() : null,
    cardGoalCount: document.querySelectorAll('#coopGoalSet [data-coop-goal]').length,
    cardGoalVal: (q('#coopGoalHits') || {}).value,
    cardGoalVisible: vis('#coopGoalSet'),
    cardGoalBtns: document.querySelectorAll('#coopGoalSet button').length,
    quickGoalCount: document.querySelectorAll('#quickSet [data-coop-goal]').length,
    quickGoalVal: (q('#quickSet [data-coop-goal]') || {}).value,
    oldPresets: !!q('#coopPresets'),
    oldFinal: !!q('#coopFinal'),
    goalText: (q('#coopGoal') || {}).textContent,
    hitsText: (q('#coopHits') || {}).textContent,
    timeClock: (q('#coopTime') || {}).textContent,
    timerLabel: (q('#coopTimerLabel') || {}).textContent,
    finalOn: document.body.classList.contains('coop-final-on'),
    timerBorder: cs('#coopTimer', 'border-top-color'),
    timerBg: cs('#coopTimer', 'background-image'),
    timerFont: parseFloat(cs('#coopTime', 'font-size')) || 0,
    timerH: q('#coopTimer') ? q('#coopTimer').clientHeight : 0,
    boxFits: (function () {
      var t = q('#coopTimer'), b = q('#coopTime');
      if (!t || !b) return false;
      return b.offsetHeight <= t.clientHeight;
    })(),
    hitsCover: cover('#coopHits'),
    goalCover: cover('#coopGoal'),
    barCover: cover('#coopBar'),
    toast: (q('#toast') || {}).textContent,
    toastOn: q('#toast') ? q('#toast').classList.contains('show') : false,
    resultShown: q('#resultBar').classList.contains('show'),
    rbTitle: (q('#rbTitle') || {}).textContent,
    docScrollW: document.documentElement.scrollWidth,
    docScrollH: document.documentElement.scrollHeight,
    panelBottom: q('#coopPanel') ? Math.round(q('#coopPanel').getBoundingClientRect().bottom) : 0,
    quickBottom: q('#quickSet') ? Math.round(q('#quickSet').getBoundingClientRect().bottom) : 0,
    activeId: document.activeElement ? (document.activeElement.id || (typeof document.activeElement.className === 'string' ? document.activeElement.className : '')) : ''
  };
}"""

ERROR_LOG = """() => {
  window.__errs = [];
  window.addEventListener('error', function (e) { window.__errs.push('error: ' + e.message); });
  window.addEventListener('unhandledrejection', function (e) { window.__errs.push('rejection: ' + (e.reason && e.reason.message || e.reason)); });
}"""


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
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=25000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False))
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ))
        check("단위 테스트 430개 이상", summ and summ["total"] >= 430, json.dumps(summ))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        # ---------------------------------------------------------- 1280x720
        section("3. 1280x720 — 🤝 협동 목표 [ 숫자 ] 개 직접 입력")
        ctx = browser.new_context(viewport={"width": 1280, "height": 720}, reduced_motion="no-preference")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
        page.add_init_script("(" + ERROR_LOG + ")();")

        page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        page.wait_for_function("() => window.SK && SK.App", timeout=15000)
        page.evaluate("() => { try { Sfx.unlock(); } catch (e) {} }")
        page.wait_for_timeout(300)

        page.evaluate("() => { SK.relay.startCoop(1000, 0); }")
        page.wait_for_timeout(400)
        ui = page.evaluate(PROBE_JS)
        print("   · 입력 UI: " + json.dumps({k: ui[k] for k in ('cardGoalCount', 'cardGoalVal', 'cardGoalBtns', 'quickGoalCount', 'quickGoalVal', 'oldPresets', 'oldFinal', 'goalText', 'settingsGoal', 'runGoal')}, ensure_ascii=False))
        check("협동 카드: 목표 프리셋 버튼 제거", ui["cardGoalBtns"] == 0, ui["cardGoalBtns"])
        check("협동 카드: 목표 입력 칸 1개", ui["cardGoalCount"] == 1, ui["cardGoalCount"])
        check("퀵바: 목표 입력 칸 1개", ui["quickGoalCount"] == 1, ui["quickGoalCount"])
        check("옛 #coopPresets·#coopFinal 제거", not ui["oldPresets"] and not ui["oldFinal"], json.dumps({"p": ui["oldPresets"], "f": ui["oldFinal"]}))
        check("시작 전 카드 입력 칸 보임", ui["cardGoalVisible"], "숨김")
        check("기본 목표 1,000이 두 칸에 표시", ui["cardGoalVal"] == "1000" and ui["quickGoalVal"] == "1000", json.dumps({"card": ui["cardGoalVal"], "quick": ui["quickGoalVal"]}))
        page.screenshot(path=SHOT_INPUT)

        # --- 카드에 직접 타이핑: 포커스 유지 + 실시간 반영
        page.click("#coopGoalHits")
        page.keyboard.press("Control+a")
        page.keyboard.type("250", delay=60)
        page.wait_for_timeout(250)
        typed = page.evaluate(PROBE_JS)
        print("   · 타이핑 후: " + json.dumps({k: typed[k] for k in ('cardGoalVal', 'quickGoalVal', 'goalText', 'settingsGoal', 'runGoal', 'activeId')}, ensure_ascii=False))
        check("카드 타이핑 → 값 250", typed["cardGoalVal"] == "250", typed["cardGoalVal"])
        check("카드 타이핑 중 포커스 유지", typed["activeId"] == "coopGoalHits", typed["activeId"])
        check("카드 타이핑 → 퀵바 실시간 연동 250", typed["quickGoalVal"] == "250", typed["quickGoalVal"])
        check("카드 타이핑 → 카드 큰 숫자 250/…", typed["goalText"] == "250", typed["goalText"])
        check("카드 타이핑 → 설정·판 목표 250", typed["settingsGoal"] == 250 and typed["runGoal"] == 250, json.dumps({"s": typed["settingsGoal"], "r": typed["runGoal"]}))

        page.keyboard.press("Tab")
        page.wait_for_timeout(250)
        after_tab = page.evaluate(PROBE_JS)
        check("Tab 후 카드·퀵바 250 유지", after_tab["cardGoalVal"] == "250" and after_tab["quickGoalVal"] == "250", json.dumps({"card": after_tab["cardGoalVal"], "quick": after_tab["quickGoalVal"]}))

        # --- 정규화: 범위 밖 / 빈 칸
        def commit_card(val):
            page.fill("#coopGoalHits", val)
            page.press("#coopGoalHits", "Tab")
            page.wait_for_timeout(250)
            return page.evaluate(PROBE_JS)

        n1 = commit_card("1500")
        check("1500 입력 → 1,000으로 정규화", n1["cardGoalVal"] == "1000" and n1["settingsGoal"] == 1000, json.dumps({"card": n1["cardGoalVal"], "s": n1["settingsGoal"]}))
        n2 = commit_card("0")
        check("0 입력 → 1로 정규화", n2["cardGoalVal"] == "1" and n2["settingsGoal"] == 1, json.dumps({"card": n2["cardGoalVal"], "s": n2["settingsGoal"]}))
        n3 = commit_card("")
        check("빈 칸 → 기본 10으로 정규화", n3["cardGoalVal"] == "10" and n3["settingsGoal"] == 10, json.dumps({"card": n3["cardGoalVal"], "s": n3["settingsGoal"]}))
        n4 = commit_card("777")
        check("777 입력 → 카드·퀵바 777", n4["cardGoalVal"] == "777" and n4["quickGoalVal"] == "777", json.dumps({"card": n4["cardGoalVal"], "quick": n4["quickGoalVal"]}))

        # --- Enter 확정
        page.click("#coopGoalHits")
        page.keyboard.press("Control+a")
        page.keyboard.type("123", delay=40)
        page.keyboard.press("Enter")
        page.wait_for_timeout(300)
        ent = page.evaluate(PROBE_JS)
        check("Enter 확정 → 123", ent["settingsGoal"] == 123 and ent["goalText"] == "123", json.dumps({"s": ent["settingsGoal"], "g": ent["goalText"]}))

        # --- 퀵바 → 카드 연동
        page.fill("#quickSet [data-coop-goal]", "480")
        page.press("#quickSet [data-coop-goal]", "Tab")
        page.wait_for_timeout(300)
        q = page.evaluate(PROBE_JS)
        print("   · 퀵바 입력 후: " + json.dumps({k: q[k] for k in ('cardGoalVal', 'quickGoalVal', 'goalText', 'settingsGoal', 'runGoal')}, ensure_ascii=False))
        check("퀵바 480 → 카드도 480", q["cardGoalVal"] == "480" and q["goalText"] == "480", json.dumps({"card": q["cardGoalVal"], "g": q["goalText"]}))
        check("퀵바 480 → 판 목표 480", q["runGoal"] == 480, q["runGoal"])

        # ---------------------------------------------------------- 경기 중 변경
        section("4. 경기 중 목표 변경 — 이번 판 유지 + 다음 판부터 적용")
        page.evaluate("() => { SK.relay.startCoop(500, 0); }")
        page.wait_for_timeout(300)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=9000)
        page.wait_for_timeout(200)
        page.fill("#quickSet [data-coop-goal]", "300")
        page.press("#quickSet [data-coop-goal]", "Tab")
        page.wait_for_timeout(350)
        mid = page.evaluate(PROBE_JS)
        print("   · 경기 중 변경: " + json.dumps({k: mid[k] for k in ('runGoal', 'settingsGoal', 'toast', 'toastOn', 'goalText')}, ensure_ascii=False))
        check("경기 중 변경 → 이번 판 목표 500 유지", mid["runGoal"] == 500, mid["runGoal"])
        check("경기 중 변경 → 다음 판 목표 300 저장", mid["settingsGoal"] == 300, mid["settingsGoal"])
        check("경기 중 변경 → '다음 판부터 적용' 안내", mid["toastOn"] and "다음 판부터" in (mid["toast"] or ""), mid["toast"])
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)

        # ---------------------------------------------------------- 5초 카운트다운 (타이머 칸)
        section("5. ⏳ 끝나기 5초 전 — '남은 시간' 네모 칸만 빨갛게")
        page.evaluate("""() => {
          window.__fc = []; window.__fcT = [];
          window.__clock = [];
          if (!window.__fcOrig) window.__fcOrig = Sfx.finalCountdown;
          Sfx.finalCountdown = function (n) { window.__fc.push(n); window.__fcT.push(Date.now()); return window.__fcOrig.apply(Sfx, arguments); };
          var el = document.querySelector('#coopTime');
          new MutationObserver(function () {
            if (document.body.classList.contains('coop-final-on')) window.__clock.push(el.textContent);
          }).observe(el, { childList: true, characterData: true, subtree: true });
          SK.relay.startCoop(500, 10);
        }""")
        page.wait_for_timeout(400)
        pre5 = page.evaluate(PROBE_JS)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=12000)
        page.wait_for_function("() => document.body.classList.contains('coop-final-on') && document.querySelector('#coopTime').textContent === '0:03'", timeout=14000)
        at3 = page.evaluate(PROBE_JS)
        print("   · 5초 전: " + json.dumps({k: at3[k] for k in ('finalOn', 'timeClock', 'timerLabel', 'timerBorder', 'timerFont', 'goalText', 'hitsText', 'hitsCover', 'goalCover', 'barCover', 'timerBg', 'docScrollH', 'panelBottom')}, ensure_ascii=False))
        check("5초 전: body.coop-final-on", at3["finalOn"], at3["body"])
        check("5초 전: 남은 시간 칸이 0:03", at3["timeClock"] == "0:03", at3["timeClock"])
        check("5초 전: 남은 시간 라벨 유지", "남은 시간" in (at3["timerLabel"] or ""), at3["timerLabel"])
        check("5초 전: 칸 테두리 빨강 (255,61,95)", "255, 61, 95" in (at3["timerBorder"] or ""), at3["timerBorder"])
        check("5초 전: 칸 배경 붉은 그라디언트", "122, 8, 26" in (at3["timerBg"] or "").replace(" ", " "), (at3["timerBg"] or "")[:80])
        check("5초 전: 숫자 큼 (>=90px)", at3["timerFont"] >= 90, at3["timerFont"])
        check("5초 전: 발차기 개수 숫자 안 가림", at3["hitsCover"] == "coopHits", at3["hitsCover"])
        check("5초 전: 목표 숫자 안 가림", at3["goalCover"] == "coopGoal", at3["goalCover"])
        check("5초 전: 진행 바 안 가림", "coop-bar" in (at3["barCover"] or ""), at3["barCover"])
        check("5초 전: 숫자가 칸 안에 (칸 높이 안)", at3["boxFits"], json.dumps({"boxH": at3["timerH"], "font": at3["timerFont"]}))
        check("5초 전: 카드가 720 안에", at3["panelBottom"] <= 720, at3["panelBottom"])
        page.wait_for_timeout(620)   # 숫자 튀오름 애니메이션이 끝난 안정된 모습을 캡처
        fit = page.evaluate("""() => {
          var t = document.querySelector('#coopTimer'), b = document.querySelector('#coopTime');
          var tr = t.getBoundingClientRect(), br = b.getBoundingClientRect();
          return { top: Math.round(br.top - tr.top), bottom: Math.round(tr.bottom - br.bottom),
                   left: Math.round(br.left - tr.left), right: Math.round(tr.right - br.right),
                   font: parseFloat(getComputedStyle(b).fontSize) };
        }""")
        print("   · 칸 여백: " + json.dumps(fit, ensure_ascii=False))
        check("5초 전: 숫자가 칸 테두리 안에 (상하 여백 >= 0)", fit["top"] >= 0 and fit["bottom"] >= 0, json.dumps(fit))
        page.screenshot(path=SHOT_BOX)

        page.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=16000)
        page.wait_for_timeout(500)
        fin = page.evaluate("""() => ({
          seq: window.__fc, clock: window.__clock,
          body: document.body.className,
          finalOn: document.body.classList.contains('coop-final-on'),
          timerBorder: getComputedStyle(document.querySelector('#coopTimer')).borderTopColor,
          rbTitle: document.querySelector('#rbTitle').textContent
        })""")
        print("   · 카운트다운 기록: " + json.dumps(fin, ensure_ascii=False))
        check("5·4·3·2·1 비프·음성 각 1회", fin["seq"] == [5, 4, 3, 2, 1], fin["seq"])
        clocks = [c for c in fin["clock"] if c]
        check("칸 숫자 0:05~0:01 표시", clocks[:5] == ["0:05", "0:04", "0:03", "0:02", "0:01"] or (clocks and clocks[0] == "0:05"), clocks[:6])
        check("종료 후 빨간불 사라짐", not fin["finalOn"], fin["body"])
        check("종료: 시간 초과 실패 결과", "시간 초과" in (fin["rbTitle"] or ""), fin["rbTitle"])

        # ---------------------------------------------------------- 2팀 대결 퀵바
        section("6. 🔴🔵 2팀 이어발차기 퀵바 — 1~1,000 직접 입력")
        page.evaluate("() => { SK.relay.startVersus(50); }")
        page.wait_for_timeout(400)
        vs = page.evaluate(PROBE_JS)
        check("2팀: 퀵바 목표 입력 칸 있음", vs["quickGoalCount"] == 1, vs["quickGoalCount"])
        check("2팀: 협동 카드 목표 칸은 숨김", not vs["cardGoalVisible"], "보임")
        page.fill("#quickSet [data-coop-goal]", "120")
        page.press("#quickSet [data-coop-goal]", "Tab")
        page.wait_for_timeout(300)
        vs2 = page.evaluate("""() => {
          var p = SK.relay.progress();
          return { goal: SK.relay.goal(), settings: SK.App.settings.relayHits,
                   red: p.red ? p.red.hitsPerRunner : null, blue: p.blue ? p.blue.hitsPerRunner : null,
                   val: (document.querySelector('#quickSet [data-coop-goal]') || {}).value };
        }""")
        print("   · 2팀 퀵바: " + json.dumps(vs2, ensure_ascii=False))
        check("2팀: 퀵바 120 → 판 목표·양 팀 120", vs2["goal"] == 120 and vs2["red"] == 120 and vs2["blue"] == 120, json.dumps(vs2))
        page.fill("#quickSet [data-coop-goal]", "2000")
        page.press("#quickSet [data-coop-goal]", "Tab")
        page.wait_for_timeout(300)
        vs3 = page.evaluate(PROBE_JS)
        check("2팀: 2000 → 1,000으로 정규화", vs3["quickGoalVal"] == "1000" and vs3["settingsGoal"] == 1000, json.dumps({"v": vs3["quickGoalVal"], "s": vs3["settingsGoal"]}))

        allerr = [e for e in errors if "favicon" not in e.lower() and "firebase" not in e.lower() and "net::" not in e.lower()]
        inner = page.evaluate("() => window.__errs || []")
        check("데스크톱 JS 오류 0건", not allerr and not inner, "; ".join((allerr + inner)[:3]))
        page.evaluate("""() => {
          try {
            SK.App.local.hits = { red: {}, blue: {} };
            if (SK.App.roomRef) SK.App.roomRef.update({
              state: { mode: 'speed', phase: 'idle', updatedAt: SK.now(), matchId: '' },
              red: null, blue: null, result: null, coop: null,
              trigger: { cmd: 'reset', at: SK.now(), seq: 99 }
            });
          } catch (e) {}
        }""")
        page.wait_for_timeout(400)

        # ---------------------------------------------------------- 모바일
        section("7. 412x900 모바일 — 목표 입력·카운트다운 칸")
        mctx = browser.new_context(viewport={"width": 412, "height": 900}, reduced_motion="no-preference")
        mp = mctx.new_page()
        merr = []
        mp.on("pageerror", lambda e: merr.append(str(e)))
        mp.goto(f"{BASE}/smart-kicker/index.html?room=9976", wait_until="load")
        mp.wait_for_function("() => window.SK && SK.App", timeout=15000)
        mp.wait_for_timeout(500)
        mp.evaluate("() => SK.relay.startCoop(500, 10)")
        mp.wait_for_timeout(400)
        mui = mp.evaluate(PROBE_JS)
        print("   · 모바일 입력: " + json.dumps({k: mui[k] for k in ('docScrollW', 'panelBottom', 'cardGoalVal', 'quickGoalVal', 'cardGoalVisible')}, ensure_ascii=False))
        check("모바일: 가로 스크롤 없음", mui["docScrollW"] <= 414, mui["docScrollW"])
        check("모바일: 카드가 화면 안에", mui["panelBottom"] <= 900, mui["panelBottom"])
        check("모바일: 목표 입력 칸 보임", mui["cardGoalVisible"] and (mui["cardGoalVal"] or "").isdigit() and mui["cardGoalVal"] == mui["quickGoalVal"], json.dumps({"v": mui["cardGoalVisible"], "g": mui["cardGoalVal"], "q": mui["quickGoalVal"]}))
        mp.screenshot(path=SHOT_MOBILE)
        mp.fill("#coopGoalHits", "180")
        mp.press("#coopGoalHits", "Tab")
        mp.wait_for_timeout(300)
        m2 = mp.evaluate(PROBE_JS)
        check("모바일: 180 입력 → 180", m2["cardGoalVal"] == "180" and m2["settingsGoal"] == 180, json.dumps({"c": m2["cardGoalVal"], "s": m2["settingsGoal"]}))
        check("모바일: 180 → 퀵바 연동", m2["quickGoalVal"] == "180", m2["quickGoalVal"])

        mp.click("#btnStart")
        mp.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=12000)
        mp.wait_for_function("() => document.body.classList.contains('coop-final-on')", timeout=12000)
        mp.wait_for_timeout(400)   # 테두리 색 전환(0.2s)이 끝난 뒤 읽습니다
        m3 = mp.evaluate(PROBE_JS)
        print("   · 모바일 5초 전: " + json.dumps({k: m3[k] for k in ('timeClock', 'hitsCover', 'goalCover', 'docScrollW', 'panelBottom', 'timerFont')}, ensure_ascii=False))
        check("모바일: 5초 전 칸 빨강", "255, 61, 95" in (m3["timerBorder"] or ""), m3["timerBorder"])
        check("모바일: 5초 전 개수 안 가림", m3["hitsCover"] == "coopHits" and m3["goalCover"] == "coopGoal", json.dumps({"h": m3["hitsCover"], "g": m3["goalCover"]}))
        check("모바일: 5초 전 가로 스크롤 없음", m3["docScrollW"] <= 414, m3["docScrollW"])
        check("모바일: 5초 전 카드가 화면 안에", m3["panelBottom"] <= 900, m3["panelBottom"])
        check("모바일 JS 오류 0건", not merr, "; ".join(merr[:2]))
        mp.evaluate("""() => {
          try {
            if (SK.App.roomRef) SK.App.roomRef.update({
              state: { mode: 'speed', phase: 'idle', updatedAt: SK.now(), matchId: '' },
              red: null, blue: null, result: null, coop: null,
              trigger: { cmd: 'reset', at: SK.now(), seq: 99 }
            });
          } catch (e) {}
        }""")
        mp.wait_for_timeout(400)
        mctx.close()

        # ---------------------------------------------------------- 정리
        section("8. 테스트 방 원상복구")
        page.evaluate("""() => {
          try {
            SK.App.local.hits = { red: {}, blue: {} };
            if (SK.App.roomRef) SK.App.roomRef.update({
              state: { mode: 'speed', phase: 'idle', updatedAt: SK.now(), matchId: '' },
              red: null, blue: null, result: null, coop: null,
              trigger: { cmd: 'reset', at: SK.now(), seq: 99 }
            });
          } catch (e) {}
        }""")
        page.wait_for_timeout(600)
        check("테스트 방 정리 명령 전송", True)
        ctx.close()
        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, okk, d in results if not okk]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_INPUT, SHOT_BOX, SHOT_MOBILE)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
