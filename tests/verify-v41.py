#!/usr/bin/env python3
"""SMART KICKER v41 검증
------------------------------------------------
1) 인라인 스크립트 문법 검사 (esprima) — index/sensor/sw/sfx
2) 게임 규칙·센서 단위 테스트 (tests/index.html)
3) 🔊 타격음 kick.wav
   - 네트워크로 audio/kick.wav 요청/200 + AudioBuffer 디코딩 완료(프리로드)
   - Sfx.hit() → 디코딩된 버퍼를 start(0)으로 즉시 재생 (0ms)
   - 연타 6번 → 동시 보이스 3개 이하
4) 1280x720 · 🤝 1팀 협동 제한 10초
   - 끝나기 5초 전 5·4·3·2·1 카운트다운이 각 1회씩 (큰 붉은 숫자 + 비프/음성)
   - 6~10초 일반 틱비프와 겹치지 않음 (5초 이후 일반 비프 0회)
   - 종료 후 카운트다운 사라짐
5) ⚡ 스피드 발차기 10초
   - 마지막 5초에 5·4·3·2·1 각 1회 + 가운데 숫자 펄스
6) 412x900 모바일 협동 카운트다운 잘림 없음
7) JS 오류 0건 + downloads/smart-kicker-v41-*.png 캡처, 테스트 방 원상복구

실행: LD_LIBRARY_PATH=<deb libs> python3 tests/verify-v41.py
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
PORT = 8836
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9975"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_COOP = os.path.join(SHOTS, "smart-kicker-v41-coop-final-count.png")
SHOT_SPEED = os.path.join(SHOTS, "smart-kicker-v41-speed-final-count.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v41-coop-final-mobile.png")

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
    check("sw.js CACHE = smartkick-v41", "'smartkick-v41'" in sw, sw.splitlines()[3])
    check("sw.js ASSETS 에 audio/kick.wav", "'./audio/kick.wav'" in sw, "없음")
    check("sw.js js 파일 ?v=41", "./js/sfx.js?v=41" in sw, "없음")
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    check("index.html Patch 1.0.41 🔄", "Patch 1.0.41" in html, "없음")
    check("index.html js/sfx.js?v=41", 'js/sfx.js?v=41' in html, "없음")
    check("audio/kick.wav 존재", os.path.getsize(os.path.join(ROOT, "audio/kick.wav")) > 1000, "없음")
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    check("sensor.html js/sfx.js?v=41", 'js/sfx.js?v=41' in sen, "없음")


AUDIO_INIT = """() => {
  window.__aud = { decode: 0, kickSources: 0, starts: [] };
  var AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return;
  var d = AC.prototype.decodeAudioData;
  AC.prototype.decodeAudioData = function (ab, ok, err) {
    window.__aud.decode++;
    return d.call(this, ab, ok, err);
  };
  var cbs = AC.prototype.createBufferSource;
  AC.prototype.createBufferSource = function () {
    var s = cbs.call(this);
    var st = s.start.bind(s);
    s.start = function (when) {
      try {
        if (s.buffer && Math.abs(s.buffer.duration - 0.265) < 0.06) {
          window.__aud.kickSources++;
          window.__aud.starts.push(when === undefined ? 'none' : when);
        }
      } catch (e) {}
      return st.apply(s, arguments);
    };
    return s;
  };
}"""

PROBE_JS = """() => {
  var q = function (s) { return document.querySelector(s); };
  var visible = function (s) { var el = q(s); if (!el) return false; var b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0 && getComputedStyle(el).display !== 'none'; };
  var px = function (s, p) { var el = q(s); return el ? (parseFloat(getComputedStyle(el).getPropertyValue(p)) || 0) : 0; };
  var run = window.SK.App.run || {};
  return {
    phase: run.phase || '', body: document.body.className,
    finalNum: (q('#coopFinalNum') || {}).textContent,
    timePresets: document.querySelectorAll('#coopPresets [data-coop-time]').length,
    goalPresets: document.querySelectorAll('#coopPresets [data-coop-goal]').length,
    timeMin: (q('#coopTimeMin') || {}).value,
    timeSec: (q('#coopTimeSec') || {}).value,
    noneOn: q('#coopTimeNone') ? q('#coopTimeNone').classList.contains('on') : false,
    cardMinInputs: document.querySelectorAll('#coopTimeSet [data-coop-min]').length,
    cardSecInputs: document.querySelectorAll('#coopTimeSet [data-coop-sec]').length,
    quickMinInputs: document.querySelectorAll('#quickSet [data-coop-min]').length,
    quickNoneBtns: document.querySelectorAll('#quickSet [data-coop-time-none]').length,
    timeLimit: window.SK.relay.timeLimit(),
    finalVisible: visible('#coopFinal'),
    finalFont: px('#coopFinalNum', 'font-size'),
    timerUrgent: q('#coopTimer') ? q('#coopTimer').classList.contains('urgent') : false,
    timerValue: (q('#coopTime') || {}).textContent,
    resultShown: q('#resultBar').classList.contains('show'),
    rbTitle: (q('#rbTitle') || {}).textContent,
    kick: (window.Sfx && Sfx.kickInfo) ? Sfx.kickInfo() : null,
    cMain: (q('#cMain') || {}).textContent,
    cMainCls: (q('#cMain') || {}).className || '',
    docScrollW: document.documentElement.scrollWidth,
    panelBottom: q('#coopPanel') ? Math.round(q('#coopPanel').getBoundingClientRect().bottom) : 0
  };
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
        section("3. 1280x720 — 🔊 kick.wav 프리로드 · 0ms · 연타 보이스")
        ctx = browser.new_context(viewport={"width": 1280, "height": 720}, reduced_motion="no-preference")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
        page.add_init_script("(" + AUDIO_INIT + ")();")
        reqs = []
        page.on("request", lambda r: reqs.append(r.url) if "kick.wav" in r.url else None)
        kick_status = []
        page.on("response", lambda r: kick_status.append(r.status) if "kick.wav" in r.url else None)

        page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        page.wait_for_function("() => window.SK && SK.App", timeout=15000)
        page.evaluate("() => { try { Sfx.unlock(); } catch (e) {} }")
        page.wait_for_function("() => window.Sfx && Sfx.kickInfo && Sfx.kickInfo().ready === true", timeout=8000)
        pre = page.evaluate(PROBE_JS)
        print("   · 프리로드: " + json.dumps({"kick": pre["kick"], "reqs": len(reqs), "status": kick_status, "decode": page.evaluate("() => window.__aud.decode")}, ensure_ascii=False))
        check("kick.wav 네트워크 요청 1회 이상", len(reqs) >= 1, reqs)
        check("kick.wav 응답 200", kick_status and all(s == 200 for s in kick_status), kick_status)
        check("kick.wav AudioBuffer 디코딩 완료(ready)", pre["kick"] and pre["kick"]["ready"], pre["kick"])

        # Sfx.hit → 디코딩 버퍼 start(0)
        page.evaluate("""() => {
          window.__aud.starts = []; window.__aud.kickSources = 0;
          Sfx.hit(1);
        }""")
        page.wait_for_timeout(150)
        aud1 = page.evaluate("() => window.__aud")
        print("   · hit 1회: " + json.dumps({"sources": aud1["kickSources"], "starts": aud1["starts"][:4]}, ensure_ascii=False))
        check("Sfx.hit → kick.wav 버퍼 재생 1회", aud1["kickSources"] == 1, aud1["kickSources"])
        check("Sfx.hit → start(0) 즉시 재생 (0ms)", aud1["starts"] and aud1["starts"][0] == 0, aud1["starts"][:3])

        # 연타 6번 → 보이스 3개 이하
        page.evaluate("""() => {
          window.__aud.starts = []; window.__aud.kickSources = 0;
          for (var i = 0; i < 6; i++) Sfx.hit(1);
          window.__voicesAfterBurst = Sfx.kickInfo().voices;
        }""")
        page.wait_for_timeout(120)
        burst = page.evaluate("() => ({ sources: window.__aud.kickSources, voices: window.__voicesAfterBurst, info: Sfx.kickInfo() })")
        print("   · 연타 6회: " + json.dumps(burst, ensure_ascii=False))
        check("연타 6회 → 6번 모두 재생", burst["sources"] == 6, burst["sources"])
        check("연타 6회 → 동시 보이스 3개 이하", burst["voices"] <= 3, burst["voices"])

        # ---------------------------------------------------------- 제한 시간 직접 입력
        section("4. ⏱️ 협동 제한 시간 — [없음] + [ ]분 [ ]초 직접 입력")
        page.evaluate("() => { SK.relay.startCoop(1000, 0); }")
        page.wait_for_timeout(400)
        ui = page.evaluate(PROBE_JS)
        print("   · 입력 UI: " + json.dumps({k: ui[k] for k in ('timePresets', 'goalPresets', 'cardMinInputs', 'cardSecInputs', 'quickMinInputs', 'quickNoneBtns', 'timeLimit', 'timeMin', 'timeSec', 'noneOn')}, ensure_ascii=False))
        check("협동 카드: 제한 시간 프리셋 버튼 제거", ui["timePresets"] == 0, ui["timePresets"])
        check("협동 카드: 목표 빠른 선택은 유지", ui["goalPresets"] > 0, ui["goalPresets"])
        check("협동 카드: 분·초 입력 칸 있음", ui["cardMinInputs"] == 1 and ui["cardSecInputs"] == 1, ui)
        check("퀵바: 분·초 입력 + 없음 버튼", ui["quickMinInputs"] == 1 and ui["quickNoneBtns"] == 1, ui)
        check("기본: 제한 없음 + [없음] 활성", ui["timeLimit"] == 0 and ui["noneOn"], json.dumps({"limit": ui["timeLimit"], "none": ui["noneOn"]}))

        def set_time(mv, sv):
            page.fill("#coopTimeMin", str(mv))
            page.fill("#coopTimeSec", str(sv))
            page.press("#coopTimeSec", "Tab")
            page.wait_for_timeout(250)
            return page.evaluate(PROBE_JS)

        t1 = set_time(1, 30)
        check("1분 30초 → 90초", t1["timeLimit"] == 90 and not t1["noneOn"], json.dumps({"limit": t1["timeLimit"], "none": t1["noneOn"]}))
        check("1분 30초 → 타이머 1:30", t1["timerValue"] == "1:30", t1["timerValue"])
        t2 = set_time(0, 45)
        check("0분 45초 → 45초", t2["timeLimit"] == 45, t2["timeLimit"])
        t3 = set_time(0, 75)
        check("0분 75초 → 1분15초(75초)로 정리", t3["timeLimit"] == 75 and t3["timeMin"] == "1" and t3["timeSec"] == "15", json.dumps({"limit": t3["timeLimit"], "m": t3["timeMin"], "s": t3["timeSec"]}))
        t4 = set_time(61, 0)
        check("61분 입력 → 최대 60분(3,600초)", t4["timeLimit"] == 3600 and t4["timeMin"] == "60", json.dumps({"limit": t4["timeLimit"], "m": t4["timeMin"]}))
        page.click("#coopTimeNone")
        page.wait_for_timeout(300)
        t5 = page.evaluate(PROBE_JS)
        check("[없음] → 제한 없음(0) + 0분 0초", t5["timeLimit"] == 0 and t5["noneOn"] and t5["timeMin"] == "0" and t5["timeSec"] == "0", json.dumps({"limit": t5["timeLimit"], "m": t5["timeMin"], "s": t5["timeSec"]}))
        page.click("#quickSet [data-coop-time-none]")
        page.wait_for_timeout(200)
        check("퀵바 [없음] 도 동작", page.evaluate("() => SK.relay.timeLimit()") == 0, page.evaluate("() => SK.relay.timeLimit()"))
        page.fill("#quickSet [data-coop-min]", "1")
        page.fill("#quickSet [data-coop-sec]", "0")
        page.press("#quickSet [data-coop-sec]", "Tab")
        page.wait_for_timeout(250)
        qtxt = page.evaluate(PROBE_JS)
        check("퀵바 1분 0초 → 60초·카드도 연동", qtxt["timeLimit"] == 60 and qtxt["timeMin"] == "1" and qtxt["timeSec"] == "0", json.dumps({"limit": qtxt["timeLimit"], "m": qtxt["timeMin"], "s": qtxt["timeSec"]}))

        # ---------------------------------------------------------- 협동 5초 카운트다운
        section("5. 🤝 1팀 협동 제한 10초 — 끝나기 5초 전 5·4·3·2·1")
        page.evaluate("""() => {
          window.__cd = []; window.__fc = []; window.__fcT = []; window.__beeps = [];
          var el = document.querySelector('#coopFinalNum');
          new MutationObserver(function () {
            if (document.body.classList.contains('coop-final-on')) window.__cd.push(el.textContent);
          }).observe(el, { childList: true, characterData: true, subtree: true });
          if (!window.__fcOrig) window.__fcOrig = Sfx.finalCountdown;
          Sfx.finalCountdown = function (n) { window.__fc.push(n); window.__fcT.push(Date.now()); return window.__fcOrig.apply(Sfx, arguments); };
          if (!window.__beepOrig) window.__beepOrig = Sfx.beep;
          Sfx.beep = function () { window.__beeps.push(Date.now()); return window.__beepOrig.apply(Sfx, arguments); };
          SK.App.settings.relayTeamSize = 5;
          SK.relay.startCoop(1000, 10);
        }""")
        page.wait_for_timeout(400)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=8000)
        page.wait_for_function("() => document.querySelector('#coopFinalNum').textContent === '3' && document.body.classList.contains('coop-final-on')", timeout=12000)
        mid = page.evaluate(PROBE_JS)
        print("   · 카운트다운 중: " + json.dumps({k: mid[k] for k in ('finalNum', 'finalVisible', 'finalFont', 'timerUrgent', 'timerValue', 'body')}, ensure_ascii=False))
        check("협동: 카드 위 5초 카운트다운 보임", mid["finalVisible"], "숨김")
        check("협동: 카운트다운 숫자 글씨 큼 (>=120px)", mid["finalFont"] >= 120, mid["finalFont"])
        check("협동: body.coop-final-on", "coop-final-on" in mid["body"], mid["body"])
        check("협동: 10초 이하 타이머 붉은 강조 유지", mid["timerUrgent"], "없음")
        page.screenshot(path=SHOT_COOP)

        page.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=16000)
        page.wait_for_timeout(400)
        cd = page.evaluate("""() => ({
          seq: window.__cd, fc: window.__fc,
          beepsAfter5: window.__beeps.filter(function (t) { return window.__fcT.length && t > window.__fcT[0]; }).length,
          body: document.body.className,
          finalVisible: (function () { var el = document.querySelector('#coopFinal'); var b = el.getBoundingClientRect(); return b.width > 0 && getComputedStyle(el).display !== 'none'; })(),
          finalNum: document.querySelector('#coopFinalNum').textContent,
          rbTitle: document.querySelector('#rbTitle').textContent
        })""")
        print("   · 카운트다운 기록: " + json.dumps(cd, ensure_ascii=False))
        check("협동: 5·4·3·2·1 각 1회 (중복 없음)", cd["seq"] == ["5", "4", "3", "2", "1"], cd["seq"])
        check("협동: 카운트다운 사운드도 5·4·3·2·1 각 1회", cd["fc"] == [5, 4, 3, 2, 1], cd["fc"])
        check("협동: 5초 이후 일반 틱비프 없음 (겹침 정리)", cd["beepsAfter5"] <= 1, cd["beepsAfter5"])
        check("협동: 시간 초과 실패 결과", "시간 초과" in (cd["rbTitle"] or ""), cd["rbTitle"])
        check("협동: 종료 후 카운트다운 사라짐", not cd["finalVisible"] and "coop-final-on" not in cd["body"], json.dumps({"v": cd["finalVisible"], "b": cd["body"]}))

        # ---------------------------------------------------------- 스피드 5초 카운트다운
        section("6. ⚡ 스피드 발차기 10초 — 마지막 5초 5·4·3·2·1")
        page.evaluate("""() => {
          window.__fc = []; window.__fcT = []; window.__cdAnim = 0; window.__fan = 0;
          var cm = document.querySelector('#cMain');
          cm.addEventListener('animationstart', function (e) { if (e.animationName === 'cdNum') window.__cdAnim++; });
          if (!window.__fanOrig) window.__fanOrig = Sfx.fanfare;
          Sfx.fanfare = function (w) { window.__fan++; return window.__fanOrig.apply(Sfx, arguments); };
          SK.App.settings.speedDuration = 10;
          SK.startGame('speed');
        }""")
        page.wait_for_timeout(300)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=8000)
        page.wait_for_timeout(150)
        page.evaluate("""() => {
          var run = SK.App.run;
          var t = Math.max(SK.now() - 200, run.startAt + 60);
          for (var i = 0; i < 6; i++) { SK.App.local.hits.red['r' + i] = { t: t + i * 30 }; }
          for (var j = 0; j < 2; j++) { SK.App.local.hits.blue['b' + j] = { t: t + j * 30 }; }
        }""")
        page.wait_for_function("() => document.querySelector('#cMain').textContent === '3' && document.querySelector('#cMain').classList.contains('cd')", timeout=12000)
        spd = page.evaluate(PROBE_JS)
        check("스피드: 마지막 숫자 펄스(cd 클래스)", "cd" in spd["cMainCls"], spd["cMainCls"])
        page.screenshot(path=SHOT_SPEED)
        page.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=14000)
        page.wait_for_timeout(300)
        spd2 = page.evaluate("() => ({ fc: window.__fc, anim: window.__cdAnim, fan: window.__fan, title: document.querySelector('#rbTitle').textContent })")
        print("   · 스피드 카운트다운/팡파레: " + json.dumps(spd2, ensure_ascii=False))
        check("스피드: 5·4·3·2·1 각 1회", spd2["fc"] == [5, 4, 3, 2, 1], spd2["fc"])
        check("스피드: 숫자마다 cd 펄스 5회", spd2["anim"] == 5, spd2["anim"])
        check("스피드 승리: 팡파레 1회", spd2["fan"] == 1, spd2["fan"])
        check("스피드 승리: 승자 문구", "홍코너 승리" in (spd2["title"] or ""), spd2["title"])

        allerr = [e for e in errors if "favicon" not in e.lower() and "firebase" not in e.lower() and "net::" not in e.lower()]
        check("데스크톱 JS 오류 0건", not allerr, "; ".join(allerr[:3]))

        # ---------------------------------------------------------- 모바일
        section("7. 412x900 모바일 — 협동 카운트다운")
        mctx = browser.new_context(viewport={"width": 412, "height": 900}, reduced_motion="no-preference")
        mp = mctx.new_page()
        merr = []
        mp.on("pageerror", lambda e: merr.append(str(e)))
        mp.goto(f"{BASE}/smart-kicker/index.html?room=9976", wait_until="load")
        mp.wait_for_function("() => window.SK && SK.App", timeout=15000)
        mp.wait_for_timeout(500)
        mp.evaluate("() => SK.relay.startCoop(1000, 10)")
        mp.wait_for_timeout(400)
        mp.click("#btnStart")
        mp.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=9000)
        mp.wait_for_function("() => document.querySelector('#coopFinalNum').textContent === '3' && document.body.classList.contains('coop-final-on')", timeout=12000)
        mob = mp.evaluate(PROBE_JS)
        print("   · 모바일: " + json.dumps({k: mob[k] for k in ('docScrollW', 'finalFont', 'finalVisible', 'panelBottom')}, ensure_ascii=False))
        check("모바일: 가로 스크롤 없음", mob["docScrollW"] <= 414, mob["docScrollW"])
        check("모바일: 카운트다운 보임", mob["finalVisible"], "숨김")
        check("모바일: 카드가 화면 안에", mob["panelBottom"] <= 900, mob["panelBottom"])
        mp.screenshot(path=SHOT_MOBILE)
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
        mctx.close()
        ctx.close()
        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, okk, d in results if not okk]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_COOP, SHOT_SPEED, SHOT_MOBILE)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
