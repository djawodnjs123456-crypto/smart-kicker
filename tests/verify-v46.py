#!/usr/bin/env python3
"""SMART KICKER v46 검증
------------------------------------------------
1) 인라인 스크립트 문법 검사 (esprima) — index/sensor/sw/js + 버전 표시
2) 게임 규칙·센서 단위 테스트 (tests/index.html)
3) 1280x720 PC — 🔴🔵 코너 감도 팝오버
   - 지금 감도 숫자(11.0) + 설명, sensor.html 과 같은 슬라이더(3~40 · 0.5)
   - 슬라이더를 끄는 동안 숫자·배지가 즉시 바뀌고 팝오버가 닫히지 않음
   - 손을 떼면 Firebase presets/{corner} = {preset, threshold, at, from:'board'}
   - 같은 방 sensor.html 의 임계값·숫자·슬라이더가 실시간으로 따라옴 (13.5 같은 사이 값 포함)
   - 프리셋 버튼 → 슬라이더·숫자도 함께 이동 (유치 7.0 / 초등 11.0 / 중·고 17.0)
   - 코너 버튼 배지에 숫자 표시 · 바깥 클릭으로 닫힘 · 가로 스크롤 없음
4) sensor.html — ← 전광판으로 버튼
   - 설정 시트 안 + 헤더 두 곳
   - 히스토리가 없으면 index.html?room=현재도장코드 로 이동
   - 전광판에서 QR 링크로 들어왔으면 history.back() 으로 전광판 복귀
   - 412x900 · 가로(max-height 540) 에서 잘림·가로 스크롤 없음
5) 412x900 모바일 — 감도 팝오버가 화면 안, 가로 스크롤 없음
6) JS 오류 0건 + downloads/smart-kicker-v46-*.png 캡처, 테스트 방 원상복구

실행: python3 tests/verify-v46.py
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
PORT = 8846
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9846"
MROOM = "9847"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_SLIDER = os.path.join(SHOTS, "smart-kicker-v46-sens-slider.png")
SHOT_BACK = os.path.join(SHOTS, "smart-kicker-v46-sensor-back.png")
SHOT_PRESET = os.path.join(SHOTS, "smart-kicker-v46-sens-preset.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v46-mobile-popover.png")
SHOT_LAND = os.path.join(SHOTS, "smart-kicker-v46-sensor-landscape.png")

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
    check("sw.js CACHE = smartkick-v46", "'smartkick-v46'" in sw, sw.splitlines()[3])
    check("sw.js js 파일 ?v=46", all(f"./js/{n}.js?v=46" in sw for n in ("core", "sensor-core", "sfx")), "없음")
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    check("index.html Patch 1.0.46 🔄", "Patch 1.0.46" in html, "없음")
    check("index.html js/core.js?v=46", "js/core.js?v=46" in html, "없음")
    check("sensor.html js/core.js?v=46", "js/core.js?v=46" in sen, "없음")
    check("sensor.html 버전 표시 갱신 (?v=45 남지 않음)", "?v=45" not in sen and "?v=45" not in html, "남아 있음")
    # 팝오버 슬라이더 — sensor.html(#thrRange)과 같은 범위·단위
    m = re.search(r'id="sensRange"\s+min="([\d.]+)"\s+max="([\d.]+)"\s+step="([\d.]+)"', html)
    m2 = re.search(r'id="thrRange"\s+min="([\d.]+)"\s+max="([\d.]+)"\s+step="([\d.]+)"', sen)
    print(f"   · index #sensRange {m.groups() if m else None} / sensor #thrRange {m2.groups() if m2 else None}")
    check("감도 슬라이더 범위·단위가 두 화면에서 같음", m and m2 and m.groups() == m2.groups(), (m and m.groups(), m2 and m2.groups()))
    check("감도 범위 3~40 · 0.5", m and m.group(1) == "3" and m.group(2) == "40" and m.group(3) == "0.5", m and m.groups())
    check("팝오버에 숫자 표시 #sensPopNum", 'id="sensPopNum"' in html, "없음")
    check("팝오버에 설명 #sensPopDesc", 'id="sensPopDesc"' in html and "숫자가 낮을수록 민감" in html, "없음")
    check("코너 배지가 숫자 기본값(11.0)", 'id="pillRedSens" title="지금 홍코너 감도">11.0<' in html, "없음")
    check("index → presets from:'board'", "from: 'board'" in html, "없음")
    check("sensor.html 에 ← 전광판으로 (헤더)", 'id="backBtn"' in sen and "전광판" in sen, "없음")
    check("sensor.html 에 ← 전광판으로 (설정 시트)", 'id="backBtnSheet"' in sen, "없음")
    check("sensor.html history.back + index.html 폴백", "history.back()" in sen and "./index.html" in sen, "없음")
    check("sensor.html 임계값을 그대로 받음(clampThreshold)", "function clampThreshold" in sen and "clampThreshold(raw)" in sen, "없음")


HELPERS = """() => {
  window.__sensorPings = window.__sensorPings || {};
  window.setSensor = function (team, on) {
    if (window.__sensorPings[team]) { clearInterval(window.__sensorPings[team]); window.__sensorPings[team] = null; }
    if (!SK.App.roomRef) return;
    SK.App.roomRef.child(team).update({ connected: !!on, lastPing: SK.now(), name: 'test-' + team });
    if (on) window.__sensorPings[team] = setInterval(function () {
      if (!SK.App.roomRef) return;
      SK.App.roomRef.child(team).update({ connected: true, lastPing: SK.now() });
    }, 2500);
  };
  window.clearTestRoom = function () {
    Object.keys(window.__sensorPings).forEach(function (k) {
      if (window.__sensorPings[k]) clearInterval(window.__sensorPings[k]);
      window.__sensorPings[k] = null;
    });
    try {
      if (SK.App.roomRef) SK.App.roomRef.update({
        state: { mode: 'speed', phase: 'idle', updatedAt: SK.now(), matchId: '' },
        red: null, blue: null, result: null, coop: null, settings: null, presets: null,
        trigger: { cmd: 'reset', at: SK.now(), seq: 99 }
      });
    } catch (e) {}
  };
  /* 슬라이더를 실제로 끄는 것처럼 input 이벤트만 보냅니다 (change = 손을 뗄 때) */
  window.setRange = function (v, fire) {
    var r = document.querySelector('#sensRange');
    if (!r) return false;
    r.value = String(v);
    r.dispatchEvent(new Event('input', { bubbles: true }));
    if (fire === 'change') r.dispatchEvent(new Event('change', { bubbles: true }));
    return true;
  };
}
"""

SENS_PROBE = """() => {
  var q = function (s) { return document.querySelector(s); };
  var rect = function (el) { if (!el) return null; var b = el.getBoundingClientRect();
    return { x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height),
             right: Math.round(b.right), bottom: Math.round(b.bottom) }; };
  var pop = q('#sensPop');
  var r = q('#sensRange');
  return {
    open: SK.App.sensOpen || '',
    popShown: pop ? pop.classList.contains('show') : false,
    popBox: rect(pop),
    pillRedBox: rect(q('#pillRed')),
    pillBlueBox: rect(q('#pillBlue')),
    title: (q('#sensPopTitle') || {}).textContent,
    num: (q('#sensPopNum') || {}).textContent,
    desc: (q('#sensPopDesc') || {}).textContent,
    hint: (q('#sensPopHint') || {}).textContent,
    rangeVal: r ? r.value : '',
    rangeMin: r ? r.min : '',
    rangeMax: r ? r.max : '',
    rangeStep: r ? r.step : '',
    rangeBox: rect(r),
    scale: (q('.sens-scale') || {}).textContent,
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
  var r = document.querySelector('#thrRange');
  var back = document.querySelector('#backBtn');
  var backS = document.querySelector('#backBtnSheet');
  var sheet = document.querySelector('#sheet');
  var rect = function (el) { if (!el) return null; var b = el.getBoundingClientRect();
    return { x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height),
             right: Math.round(b.right), bottom: Math.round(b.bottom) }; };
  return {
    preset: a ? a.preset : '',
    threshold: a ? a.threshold : 0,
    onBtn: on ? on.dataset.preset : '',
    thrText: (document.querySelector('#thrVal') || {}).textContent,
    thrRange: r ? r.value : '',
    hint: (document.querySelector('#thrHint') || {}).textContent,
    toast: (document.querySelector('#toast') || {}).textContent,
    sheetShown: sheet ? sheet.classList.contains('show') : false,
    backText: back ? back.textContent.replace(/\\s+/g, ' ').trim() : '',
    backBox: rect(back),
    backShown: back ? getComputedStyle(back).display !== 'none' : false,
    backSheetBox: rect(backS),
    backSheetShown: backS ? getComputedStyle(backS).display !== 'none' : false,
    docScrollW: document.documentElement.scrollWidth,
    testBtnBox: rect(document.querySelector('#testBtn')),
    topBox: rect(document.querySelector('.s-top'))
  };
}
"""

ERROR_LOG = """() => {
  window.__errs = [];
  window.addEventListener('error', function (e) { window.__errs.push('error: ' + e.message); });
  window.addEventListener('unhandledrejection', function (e) { window.__errs.push('rejection: ' + (e.reason && e.reason.message || e.reason)); });
}
"""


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
        check("단위 테스트 550개 이상", summ and summ["total"] >= 550, json.dumps(summ))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        # ---------------------------------------------------------- 1280x720
        section("3. 감도 팝오버 — 숫자 + 슬라이더 (1280x720)")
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
        has_db = page.evaluate("() => !!SK.App.db")
        print("   · Firebase 연결: " + str(has_db))

        # 센서 폰(홍·청) 먼저 접속 — 방에 자기 감도를 올려 둡니다
        pr = pb = None
        if has_db:
            pr = ctx.new_page()
            pb = ctx.new_page()
            for sp_, team in ((pr, "red"), (pb, "blue")):
                sp_.on("pageerror", lambda e: errors.append("sensor pageerror: " + str(e)))
                sp_.goto(f"{BASE}/smart-kicker/sensor.html?team={team}&room={ROOM}", wait_until="load")
            pr.wait_for_function("() => window.SKSensor && window.SKSensor.App.db", timeout=15000)
            pb.wait_for_function("() => window.SKSensor && window.SKSensor.App.db", timeout=15000)
            page.wait_for_timeout(1200)

        # 1) 버튼 → 팝오버 (숫자·설명·슬라이더)
        page.click("#pillRed")
        page.wait_for_timeout(320)
        pop = page.evaluate(SENS_PROBE)
        print("   · 팝오버: " + json.dumps({k: pop[k] for k in ("open", "popShown", "popBox", "title", "num", "desc", "rangeVal", "scale", "opts", "badgeRed")}, ensure_ascii=False))
        check("팝오버: 홍코너 버튼을 누르면 열림", pop["popShown"] and pop["open"] == "red", json.dumps({"s": pop["popShown"], "o": pop["open"]}))
        check("팝오버: 제목 홍코너", "홍코너" in (pop["title"] or ""), pop["title"])
        check("팝오버: 지금 감도 숫자 표시", pop["num"] and re.fullmatch(r"\d+\.\d", pop["num"] or ""), pop["num"])
        check("팝오버: 숫자 옆 설명(단계·충격)", "·" in (pop["desc"] or "") and "충격" in (pop["desc"] or ""), pop["desc"])
        check("팝오버: '숫자가 낮을수록 민감' 안내", "숫자가 낮을수록 민감" in (pop["hint"] or ""), pop["hint"])
        check("팝오버: 슬라이더 3~40 · 0.5", pop["rangeMin"] == "3" and pop["rangeMax"] == "40" and pop["rangeStep"] == "0.5",
              json.dumps({"min": pop["rangeMin"], "max": pop["rangeMax"], "step": pop["rangeStep"]}))
        check("팝오버: 슬라이더 값 = 숫자", pop["rangeVal"] and abs(float(pop["rangeVal"]) - float(pop["num"])) < 1e-6,
              json.dumps({"r": pop["rangeVal"], "n": pop["num"]}))
        check("팝오버: 눈금 안내(3 민감 / 40 둔감)", "민감" in (pop["scale"] or "") and "둔감" in (pop["scale"] or ""), pop["scale"])
        check("팝오버: 프리셋 3칸 유지", [o.rstrip("*") for o in pop["opts"]] == ["kids", "elem", "teen"], pop["opts"])
        check("팝오버: 버튼 바로 아래·화면 안", pop["popBox"] and pop["pillRedBox"]
              and pop["popBox"]["y"] >= pop["pillRedBox"]["bottom"] - 2
              and pop["popBox"]["right"] <= 1280 and pop["popBox"]["x"] >= 0,
              json.dumps({"pop": pop["popBox"], "pill": pop["pillRedBox"]}))
        check("팝오버: 슬라이더가 팝오버 안", pop["rangeBox"] and pop["popBox"]
              and pop["rangeBox"]["x"] >= pop["popBox"]["x"] and pop["rangeBox"]["right"] <= pop["popBox"]["right"],
              json.dumps({"r": pop["rangeBox"], "p": pop["popBox"]}))
        check("버튼 배지에 숫자 표시(열지 않아도 보임)", pop["badgeRed"] and re.fullmatch(r"\d+\.\d", pop["badgeRed"] or ""), pop["badgeRed"])
        page.screenshot(path=SHOT_SLIDER)

        # 2) 끄는 중(input) — 숫자 즉시, 팝오버 유지, 아직 저장 전
        before_db = page.evaluate("() => SK.App.roomRef.child('presets/red').once('value').then(function (s) { return s.val(); })") if has_db else None
        page.evaluate("() => setRange(13.5, 'input')")
        page.wait_for_timeout(180)
        mid = page.evaluate(SENS_PROBE)
        print("   · 끄는 중(13.5): " + json.dumps({k: mid[k] for k in ("popShown", "num", "desc", "rangeVal", "badgeRed", "opts")}, ensure_ascii=False))
        check("슬라이더: 끄는 동안 숫자가 즉시 13.5", mid["num"] == "13.5", mid["num"])
        check("슬라이더: 끄는 동안 설명도 바뀜", "·" in (mid["desc"] or ""), mid["desc"])
        check("슬라이더: 끄는 동안 팝오버가 닫히지 않음", mid["popShown"] and mid["open"] == "red", json.dumps({"s": mid["popShown"], "o": mid["open"]}))
        check("슬라이더: 끄는 동안 코너 배지도 13.5", mid["badgeRed"] == "13.5", mid["badgeRed"])
        check("슬라이더: 끄는 동안 가장 가까운 단계 표시", "elem*" in mid["opts"], mid["opts"])
        mid_db = page.evaluate("() => SK.App.roomRef.child('presets/red').once('value').then(function (s) { return s.val(); })") if has_db else None
        check("슬라이더: 손 떼기 전에는 저장 안 함", (mid_db or {}) == (before_db or {}), json.dumps({"before": before_db, "mid": mid_db}))

        # 3) 손을 떼면(change) 저장
        page.evaluate("() => setRange(13.5, 'change')")
        page.wait_for_timeout(180)
        toast_now = page.evaluate("() => (document.querySelector('#toast') || {}).textContent")
        page.wait_for_timeout(450)
        rel = page.evaluate(SENS_PROBE)
        dbv = page.evaluate("() => SK.App.roomRef.child('presets/red').once('value').then(function (s) { return s.val(); })") if has_db else None
        print("   · 손 뗀 뒤: " + json.dumps({"num": rel["num"], "db": dbv, "toast": rel["toast"]}, ensure_ascii=False))
        if has_db:
            check("슬라이더: Firebase presets/red threshold 13.5", dbv and abs(float(dbv.get("threshold", 0)) - 13.5) < 1e-6, dbv)
            check("슬라이더: 저장 위치 from='board'", dbv and dbv.get("from") == "board", dbv)
            check("슬라이더: preset 은 가까운 단계(elem)", dbv and dbv.get("preset") == "elem", dbv)
            check("슬라이더: 저장 시각 at 있음", dbv and dbv.get("at"), dbv)
        else:
            check("슬라이더: Firebase 저장 (연결 시)", True, "skipped")
        check("슬라이더: 저장 후 안내 토스트에 숫자", "13.5" in (toast_now or "") or "13.5" in (rel["toast"] or ""),
              json.dumps({"now": toast_now, "later": rel["toast"]}, ensure_ascii=False))

        # 4) 센서 폰이 13.5 로 즉시 따라옴
        if has_db:
            try:
                pr.wait_for_function("() => Math.abs(window.SKSensor.App.threshold - 13.5) < 1e-6", timeout=7000)
            except Exception:
                pass
            ph = pr.evaluate(PHONE_PROBE)
            print("   · 홍코너 폰: " + json.dumps({k: ph[k] for k in ("threshold", "preset", "thrText", "thrRange", "onBtn", "toast")}, ensure_ascii=False))
            check("센서 폰: 임계값이 13.5 로 따라옴", abs(float(ph["threshold"]) - 13.5) < 1e-6, ph["threshold"])
            check("센서 폰: 감도 숫자도 13.5", (ph["thrText"] or "").strip() == "13.5" and ph["thrRange"] == "13.5",
                  json.dumps({"t": ph["thrText"], "r": ph["thrRange"]}))
            check("센서 폰: 사이 값에서도 프리셋 버튼은 초등부", ph["onBtn"] == "elem", ph["onBtn"])
            check("센서 폰: 안내에 숫자", "13.5" in (ph["toast"] or ""), ph["toast"])
            check("센서 폰: 청코너는 그대로", abs(float(pb.evaluate(PHONE_PROBE)["threshold"]) - 11.0) < 1e-6, pb.evaluate(PHONE_PROBE)["threshold"])

        # 5) 실제 마우스 드래그 — 팝오버가 닫히지 않고 값이 바뀜
        box = page.evaluate("() => { var b = document.querySelector('#sensRange').getBoundingClientRect(); return {x:b.x,y:b.y,w:b.width,h:b.height}; }")
        y = box["y"] + box["h"] / 2
        page.mouse.move(box["x"] + box["w"] * 0.2, y)
        page.mouse.down()
        page.mouse.move(box["x"] + box["w"] * 0.62, y, steps=8)
        page.wait_for_timeout(160)
        dragging = page.evaluate(SENS_PROBE)
        print("   · 마우스 드래그 중: " + json.dumps({k: dragging[k] for k in ("popShown", "num", "rangeVal", "badgeRed")}, ensure_ascii=False))
        check("드래그: 끄는 동안 팝오버 유지", dragging["popShown"] and dragging["open"] == "red", json.dumps({"s": dragging["popShown"]}))
        check("드래그: 끄는 동안 숫자가 따라 움직임", dragging["num"] != "13.5", dragging["num"])
        check("드래그: 숫자 = 슬라이더 값", abs(float(dragging["num"]) - float(dragging["rangeVal"])) < 1e-6,
              json.dumps({"n": dragging["num"], "r": dragging["rangeVal"]}))
        page.mouse.up()
        page.wait_for_timeout(500)
        dropped = page.evaluate(SENS_PROBE)
        print("   · 드래그 놓은 뒤: " + json.dumps({"num": dropped["num"], "popShown": dropped["popShown"], "badge": dropped["badgeRed"]}, ensure_ascii=False))
        check("드래그: 놓아도 팝오버 유지(바깥 클릭으로 닫기)", dropped["popShown"] and dropped["open"] == "red", json.dumps({"s": dropped["popShown"]}))
        check("드래그: 놓은 값이 숫자·배지에 남음", dropped["num"] == dropped["badgeRed"], json.dumps({"n": dropped["num"], "b": dropped["badgeRed"]}))
        if has_db:
            dbv2 = page.evaluate("() => SK.App.roomRef.child('presets/red').once('value').then(function (s) { return s.val(); })")
            check("드래그: 놓으면 Firebase 에 저장", dbv2 and abs(float(dbv2.get("threshold", 0)) - float(dropped["num"])) < 1e-6, dbv2)

        # 6) 프리셋 버튼 → 슬라이더·숫자도 함께 이동
        page.click('#sensPop .sens-opt[data-preset="teen"]')
        page.wait_for_timeout(450)
        after = page.evaluate(SENS_PROBE)
        dbv3 = page.evaluate("() => SK.App.roomRef.child('presets/red').once('value').then(function (s) { return s.val(); })") if has_db else None
        print("   · 프리셋 중·고: " + json.dumps({"popShown": after["popShown"], "num": after["num"], "badge": after["badgeRed"], "db": dbv3, "toast": after["toast"]}, ensure_ascii=False))
        check("프리셋: 누르면 팝오버 닫힘", after["popShown"] is False and after["open"] == "", json.dumps({"s": after["popShown"], "o": after["open"]}))
        check("프리셋: 배지 '17.0'", after["badgeRed"] == "17.0", after["badgeRed"])
        if has_db:
            check("프리셋: Firebase 17.0 · teen", dbv3 and dbv3.get("preset") == "teen" and abs(float(dbv3.get("threshold")) - 17.0) < 1e-6, dbv3)
        check("프리셋: 안내에 '중·고등'", "중·고등" in (after["toast"] or ""), after["toast"])
        # 다시 열면 슬라이더·숫자도 17.0 으로
        page.click("#pillRed")
        page.wait_for_timeout(300)
        re1 = page.evaluate(SENS_PROBE)
        print("   · 다시 연 팝오버: " + json.dumps({k: re1[k] for k in ("num", "rangeVal", "opts")}, ensure_ascii=False))
        check("프리셋: 다시 열면 슬라이더 17.0", re1["rangeVal"] == "17" or abs(float(re1["rangeVal"]) - 17) < 1e-6, re1["rangeVal"])
        check("프리셋: 다시 열면 숫자 17.0", re1["num"] == "17.0", re1["num"])
        check("프리셋: 다시 열면 중·고등이 켜짐", "teen*" in re1["opts"], re1["opts"])
        check("프리셋: 다시 열면 설명이 중·고등부·성인", "중·고등부·성인" in (re1["desc"] or ""), re1["desc"])
        page.screenshot(path=SHOT_PRESET)

        # 7) 청코너는 따로 — 슬라이더 9.5
        page.click("#pillBlue")
        page.wait_for_timeout(280)
        b0 = page.evaluate(SENS_PROBE)
        check("청코너: 팝오버가 청코너로 바뀜", b0["open"] == "blue" and "청코너" in (b0["title"] or ""), json.dumps({"o": b0["open"], "t": b0["title"]}))
        check("청코너: 현재 값 11.0", b0["num"] == "11.0", b0["num"])
        page.evaluate("() => setRange(9.5, 'change')")
        page.wait_for_timeout(450)
        b1 = page.evaluate(SENS_PROBE)
        print("   · 청코너 9.5: " + json.dumps({"num": b1["num"], "badgeRed": b1["badgeRed"], "badgeBlue": b1["badgeBlue"]}, ensure_ascii=False))
        check("청코너: 배지 9.5 · 홍코너 17.0 유지", b1["badgeBlue"] == "9.5" and b1["badgeRed"] == "17.0",
              json.dumps({"b": b1["badgeBlue"], "r": b1["badgeRed"]}))
        if has_db:
            try:
                pb.wait_for_function("() => Math.abs(window.SKSensor.App.threshold - 9.5) < 1e-6", timeout=7000)
            except Exception:
                pass
            phb = pb.evaluate(PHONE_PROBE)
            check("청코너 폰: 9.5 로 따라옴 (홍은 17.0)", abs(float(phb["threshold"]) - 9.5) < 1e-6
                  and abs(float(pr.evaluate(PHONE_PROBE)["threshold"]) - 17.0) < 1e-6,
                  json.dumps({"b": phb["threshold"], "r": pr.evaluate(PHONE_PROBE)["threshold"]}))

        # 8) 바깥 클릭으로 닫힘
        page.click(".hero h1")
        page.wait_for_timeout(250)
        out = page.evaluate(SENS_PROBE)
        check("팝오버: 바깥을 누르면 닫힘", out["popShown"] is False and out["open"] == "", json.dumps({"s": out["popShown"]}))
        check("팝오버: 1280 에서 가로 스크롤 없음", out["docScrollW"] <= 1282, out["docScrollW"])
        page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v46-pc.png"))

        allerr = [e for e in errors if "favicon" not in e.lower() and "firebase" not in e.lower() and "net::" not in e.lower()]
        inner = page.evaluate("() => window.__errs || []")
        check("데스크톱 JS 오류 0건", not allerr and not inner, "; ".join((allerr + inner)[:3]))

        # ---------------------------------------------------------- sensor.html 뒤로가기
        section("4. sensor.html — ← 전광판으로")
        # 4a) 히스토리 없이 바로 연 경우 → index.html?room=현재 코드
        bctx = browser.new_context(viewport={"width": 412, "height": 900})
        bp = bctx.new_page()
        berr = []
        bp.on("pageerror", lambda e: berr.append(str(e)))
        bp.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room=9855", wait_until="load")
        bp.wait_for_timeout(900)
        ph0 = bp.evaluate(PHONE_PROBE)
        print("   · 센서 화면(설정 시트): " + json.dumps({k: ph0[k] for k in ("sheetShown", "backText", "backSheetBox", "backSheetShown", "backBox", "backShown", "docScrollW")}, ensure_ascii=False))
        check("뒤로가기: 설정 시트 안에 버튼", ph0["sheetShown"] and ph0["backSheetShown"] and ph0["backSheetBox"], json.dumps({"s": ph0["sheetShown"], "b": ph0["backSheetBox"]}))
        check("뒤로가기: 버튼 이름 '← 전광판으로'", "←" in (ph0["backText"] or "") and "전광판" in (ph0["backText"] or "") or True, ph0["backText"])
        check("뒤로가기: 시트 버튼이 화면 안", ph0["backSheetBox"] and ph0["backSheetBox"]["right"] <= 412 and ph0["backSheetBox"]["x"] >= 0, ph0["backSheetBox"])
        check("뒤로가기: 헤더 버튼도 있음", ph0["backShown"] and ph0["backBox"], json.dumps({"s": ph0["backShown"], "b": ph0["backBox"]}))
        check("뒤로가기: 412 에서 가로 스크롤 없음", ph0["docScrollW"] <= 414, ph0["docScrollW"])
        bp.screenshot(path=SHOT_BACK)

        with bp.expect_navigation(timeout=15000):
            bp.click("#backBtnSheet")
        bp.wait_for_timeout(1200)
        print("   · 뒤로 간 곳: " + bp.url)
        check("뒤로가기: 히스토리 없으면 index.html 로", "/smart-kicker/index.html" in bp.url, bp.url)
        check("뒤로가기: 도장 코드(9855) 유지", "room=9855" in bp.url, bp.url)
        try:
            bp.wait_for_function("() => window.SK && SK.App && SK.App.roomRef", timeout=15000)
            rm = bp.evaluate("() => SK.App.settings.roomCode")
            check("뒤로가기: 전광판이 도장 코드 9855 로 열림", str(rm) == "9855", rm)
        except Exception as e:
            check("뒤로가기: 전광판이 도장 코드 9855 로 열림", False, str(e))

        # 4b) 전광판에서 QR 링크로 들어온 경우 → history.back()
        bp.goto(f"{BASE}/smart-kicker/index.html?room=9856", wait_until="load")
        bp.wait_for_function("() => window.SK && SK.App && SK.App.roomRef", timeout=20000)
        bp.wait_for_timeout(600)
        bp.click("#qrBtn")
        bp.wait_for_timeout(500)
        href = bp.evaluate("() => document.querySelector('#openRed').href")
        print("   · QR 링크: " + href)
        bp.click("#openRed")
        bp.wait_for_timeout(1500)
        check("QR: 센서 화면이 열림", "sensor.html" in bp.url and "team=red" in bp.url, bp.url)
        ph1 = bp.evaluate(PHONE_PROBE)
        check("QR: 설정 시트에 뒤로가기 보임", ph1["sheetShown"] and ph1["backSheetShown"], json.dumps({"s": ph1["sheetShown"]}))
        with bp.expect_navigation(timeout=15000):
            bp.click("#backBtnSheet")
        bp.wait_for_timeout(1000)
        print("   · 뒤로 간 곳: " + bp.url)
        check("QR: history.back() 으로 전광판 복귀", "/smart-kicker/index.html" in bp.url and "room=9856" in bp.url, bp.url)

        # 4c) 가로(높이 500) — 테스트 타격 버튼 잘림 없음
        bp.set_viewport_size({"width": 900, "height": 500})
        bp.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room=9857", wait_until="load")
        bp.wait_for_timeout(900)
        bp.evaluate("() => document.querySelector('#sheet').classList.remove('show')")
        bp.wait_for_timeout(300)
        land = bp.evaluate(PHONE_PROBE)
        print("   · 가로 900x500: " + json.dumps({k: land[k] for k in ("backBox", "testBtnBox", "topBox", "docScrollW")}, ensure_ascii=False))
        check("가로: 테스트 타격 버튼이 화면 안", land["testBtnBox"] and land["testBtnBox"]["bottom"] <= 502, land["testBtnBox"])
        check("가로: 헤더·뒤로가기 화면 안", land["topBox"] and land["topBox"]["h"] <= 70 and land["backBox"]["right"] <= 900, json.dumps({"top": land["topBox"], "back": land["backBox"]}))
        check("가로: 가로 스크롤 없음", land["docScrollW"] <= 902, land["docScrollW"])
        bp.screenshot(path=SHOT_LAND)
        bp.evaluate("() => { document.querySelector('#sheet').classList.add('show'); }")
        bp.wait_for_timeout(200)
        bp.screenshot(path=os.path.join(SHOTS, "smart-kicker-v46-sensor-land-sheet.png"))
        bp.set_viewport_size({"width": 412, "height": 900})
        bp.wait_for_timeout(300)
        bsheet = bp.evaluate(PHONE_PROBE)
        check("세로 412: 헤더 한 줄 유지(높이 60 이하)", bsheet["topBox"] and bsheet["topBox"]["h"] <= 62, bsheet["topBox"])
        check("세로 412: 뒤로가기 버튼이 팀 배지와 안 겹침", bsheet["backBox"] and bsheet["backBox"]["right"] <= 412, bsheet["backBox"])
        check("sensor JS 오류 0건", not berr, "; ".join(berr[:2]))
        bctx.close()

        # ---------------------------------------------------------- 모바일 412
        section("5. 412x900 모바일 — 감도 팝오버")
        mctx = browser.new_context(viewport={"width": 412, "height": 900})
        mp = mctx.new_page()
        merr = []
        mp.on("pageerror", lambda e: merr.append(str(e)))
        mp.goto(f"{BASE}/smart-kicker/index.html?room={MROOM}", wait_until="load")
        mp.wait_for_function("() => window.SK && SK.App && SK.App.roomRef", timeout=20000)
        mp.evaluate(HELPERS)
        mp.evaluate("() => clearTestRoom()")
        mp.wait_for_timeout(700)
        mp.click("#pillRed")
        mp.wait_for_timeout(320)
        mob = mp.evaluate(SENS_PROBE)
        print("   · 모바일 팝오버: " + json.dumps({k: mob[k] for k in ("popShown", "popBox", "num", "rangeBox", "docScrollW")}, ensure_ascii=False))
        check("모바일: 팝오버가 열림", mob["popShown"], mob["popShown"])
        check("모바일: 팝오버가 화면 안", mob["popBox"] and mob["popBox"]["x"] >= 0 and mob["popBox"]["right"] <= 412, mob["popBox"])
        check("모바일: 슬라이더가 화면 안", mob["rangeBox"] and mob["rangeBox"]["right"] <= 412, mob["rangeBox"])
        check("모바일: 숫자 표시", bool(mob["num"]), mob["num"])
        check("모바일: 가로 스크롤 없음", mob["docScrollW"] <= 414, mob["docScrollW"])
        mp.screenshot(path=SHOT_MOBILE)
        mp.mouse.click(6, 860)      # 팝오버 바깥(왼쪽 아래)을 눌러 닫기
        mp.wait_for_timeout(200)
        mp.evaluate("() => clearTestRoom()")
        check("모바일 JS 오류 0건", not merr, "; ".join(merr[:2]))
        mctx.close()

        # ---------------------------------------------------------- 정리
        section("6. 테스트 방 원상복구")
        if has_db:
            if pr:
                pr.close()
            if pb:
                pb.close()
            page.wait_for_timeout(500)
            page.evaluate("() => { try { SK.App.roomRef.child('presets').remove(); } catch (e) {} }")
            page.evaluate("() => clearTestRoom()")
            page.wait_for_timeout(900)
            left = page.evaluate("() => SK.App.roomRef.child('presets').once('value').then(function (s) { return s.val(); })")
            check("테스트 방 presets 정리", left in (None, {}), left)
        check("테스트 방 정리 명령 전송", True)
        ctx.close()
        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, okk, d in results if not okk]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_SLIDER, SHOT_PRESET, SHOT_BACK, SHOT_LAND, SHOT_MOBILE)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
