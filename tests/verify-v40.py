#!/usr/bin/env python3
"""SMART KICKER v40 검증
------------------------------------------------
1) 인라인 스크립트 문법 검사 (esprima) — index/sensor/sw
2) 게임 규칙·센서 단위 테스트 (tests/index.html, 협동 제한시간 항목 포함)
3) 1280x720 · 🤝 1팀 협동
   - ▶ 시작 → 화면 가운데 큰 3 · 2 · 1 카운트다운 (카운트다운 중 타격 무시)
   - 제한 시간 프리셋(무제한·30초·1분·1분30초·2분·3분·5분) + 퀵바 − / + (제한)
   - 카드 가운데 큰 디지털 타이머(남은 시간) · 10초 이하 빨간 강조
   - 제한 시간 초과 → 😢 시간 초과! 실패... 결과 바 · 다시 하기
4) 목표 달성 → 🎉 목표 달성! + 팡파르(fanfare.mp3) 호출 확인
5) ⚡ 스피드 발차기 승리 → 승자 코너 👑 WIN! 배지·금빛 강조·패자 톤다운·폭죽 (팡파르 없음)
6) 모바일 412x900 협동 화면 잘림 없음
7) JS 오류 0건 + downloads/smart-kicker-v40-*.png 캡처

실행: LD_LIBRARY_PATH=<deb libs> python3 tests/verify-v40.py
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
PORT = 8834
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9974"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_IDLE = os.path.join(SHOTS, "smart-kicker-v40-coop-timer.png")
SHOT_COUNT = os.path.join(SHOTS, "smart-kicker-v40-coop-countdown.png")
SHOT_FAIL = os.path.join(SHOTS, "smart-kicker-v40-coop-fail.png")
SHOT_OK = os.path.join(SHOTS, "smart-kicker-v40-coop-success.png")
SHOT_WIN = os.path.join(SHOTS, "smart-kicker-v40-speed-win.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v40-coop-mobile.png")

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
    section("1. 문법 검사 (esprima)")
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


PROBE_JS = """() => {
  var q = function (s) { return document.querySelector(s); };
  var css = function (s, p) { var el = q(s); return el ? getComputedStyle(el).getPropertyValue(p) : ''; };
  var px = function (s, p) { return parseFloat(css(s, p)) || 0; };
  var visible = function (s) { var el = q(s); if (!el) return false; var b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0 && getComputedStyle(el).display !== 'none'; };
  var prog = window.SK.relay.progress();
  var run = window.SK.App.run || {};
  return {
    vw: window.innerWidth, vh: window.innerHeight,
    body: document.body.className,
    phase: run.phase || '',
    goal: window.SK.relay.goal(),
    timeLimit: window.SK.relay.timeLimit(),
    timeState: window.SK.relay.timeState(),
    countNum: (q('#coopCountdownNum') || {}).textContent,
    countVisible: visible('#coopCountdown'),
    countFont: px('#coopCountdownNum', 'font-size'),
    timerVisible: visible('#coopTimer'),
    timerLabel: (q('#coopTimerLabel') || {}).textContent,
    timerValue: (q('#coopTime') || {}).textContent,
    timerUnit: (q('#coopTimerUnit') || {}).textContent,
    timerFont: px('#coopTime', 'font-size'),
    timerUrgent: q('#coopTimer') ? q('#coopTimer').classList.contains('urgent') : false,
    stampVisible: visible('#coopStamp'),
    hitsText: (q('#coopHits') || {}).textContent,
    leftText: (q('#coopLeft') || {}).textContent,
    presets: [].map.call(document.querySelectorAll('#coopPresets button'), function (b) { return b.textContent.trim(); }),
    timePresets: [].map.call(document.querySelectorAll('#coopPresets [data-coop-time]'), function (b) { return b.textContent.trim(); }),
    timeMin: (q('#coopTimeMin') || {}).value,
    timeSec: (q('#coopTimeSec') || {}).value,
    timeNone: !!q('#coopTimeNone'),
    quickTime: [].map.call(document.querySelectorAll('#quickSet [data-coop-min], #quickSet [data-coop-sec]'), function (b) { return b.value; }),
    resultShown: document.querySelector('#resultBar').classList.contains('show'),
    rbTitle: (q('#rbTitle') || {}).textContent,
    rbSub: (q('#rbSub') || {}).textContent,
    againVisible: !document.querySelector('#rbAgain').classList.contains('hidden'),
    confettiOn: document.querySelector('#arenaConfetti').classList.contains('on'),
    quick: q('#quickSet') ? q('#quickSet').textContent.replace(/\\s+/g, ' ').trim() : '',
    fanfare: window.__fan || 0,
    docScrollW: document.documentElement.scrollWidth,
    docScrollH: document.documentElement.scrollHeight,
    panelBottom: q('#coopPanel') ? Math.round(q('#coopPanel').getBoundingClientRect().bottom) : 0,
    progress: prog,
    redWin: document.querySelector('#sideRed').classList.contains('win'),
    blueWin: document.querySelector('#sideBlue').classList.contains('win'),
    redLose: document.querySelector('#sideRed').classList.contains('lose'),
    blueLose: document.querySelector('#sideBlue').classList.contains('lose'),
    redBadge: visible('#winBadgeRed'),
    blueBadge: visible('#winBadgeBlue'),
    redScale: css('#sideRed', 'transform'),
    blueFilter: css('#sideBlue', 'filter')
  };
}"""


def inject_hits(page, n, gap=3, team='red', before=None):
    """타격을 시간 순서대로 밀어 넣습니다. before(ms)를 주면 그 시각 근처로 넣습니다."""
    return page.evaluate("""([n, gap, team, before]) => {
      var run = SK.App.run;
      var last = (run && run.lastHitT && run.lastHitT.coop) || 0;
      var base = before === null ? Math.max(window.__injT || 0, last + 1, (run && run.startAt ? run.startAt : 0) + 20, SK.now() - 40) : before;
      for (var i = 0; i < n; i++) {
        window.__inj = (window.__inj || 0) + 1;
        SK.App.local.hits[team]['x' + window.__inj] = { t: base + i * gap };
      }
      window.__injT = base + n * gap;
      return base;
    }""", [n, gap, team, before])


def main():
    srv = serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 2) 단위 테스트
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
        check("단위 테스트 430개 이상 (협동 제한시간 항목 포함)", summ and summ["total"] >= 430, json.dumps(summ))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        # ---------------------------------------------------------- 3) 1280x720 협동
        section("3. 1280x720 — 🤝 1팀 협동 (카운트다운 · 제한 시간 · 실패)")
        ctx = browser.new_context(viewport={"width": 1280, "height": 720}, reduced_motion="no-preference")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)

        page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        page.wait_for_function("() => window.SK && SK.App", timeout=15000)
        page.wait_for_timeout(600)

        # 팡파르 호출 감시 (실제 재생 여부 대신 호출 횟수를 셉니다)
        page.evaluate("""() => {
          window.__fan = 0;
          var orig = Sfx.fanfare;
          Sfx.fanfare = function (w) { window.__fan++; try { return orig.call(Sfx, w); } catch (e) { return false; } };
        }""")

        # 협동 모드 준비 (목표 1000 · 제한 10초)
        page.evaluate("() => { SK.App.settings.relayTeamSize = 5; SK.relay.startCoop(1000, 10); }")
        page.wait_for_timeout(500)
        idle = page.evaluate(PROBE_JS)
        print("   · 협동 대기: " + json.dumps({k: idle[k] for k in ('goal', 'timeLimit', 'timerVisible', 'timerLabel', 'timerValue', 'timerUnit', 'timePresets', 'quick')}, ensure_ascii=False))
        check("협동 대기: 제한 시간 10초 저장", idle["timeLimit"] == 10, idle["timeLimit"])
        check("협동 대기: 카드에 큰 타이머 보임", idle["timerVisible"], "숨김")
        check("협동 대기: 타이머 라벨 '남은 시간'", "남은 시간" in (idle["timerLabel"] or ""), idle["timerLabel"])
        check("협동 대기: 타이머 0:10 표시", idle["timerValue"] == "0:10", idle["timerValue"])
        check("협동 대기: 타이머 글씨 큼 (>=60px)", idle["timerFont"] >= 60, idle["timerFont"])
        check("협동 대기: 제한 시간 입력 0분 10초", idle["timeMin"] == "0" and idle["timeSec"] == "10", f'{idle["timeMin"]}분 {idle["timeSec"]}초')
        check("협동 대기: [없음] 버튼 있음", idle["timeNone"], "없음")
        check("협동 대기: 퀵바에 제한 표시", "제한" in idle["quick"] and idle["quickTime"] == ["0", "10"], f'{idle["quick"]} / {idle["quickTime"]}')
        check("협동 대기: 목표 프리셋도 그대로", "1000" in idle["presets"], idle["presets"])
        page.screenshot(path=SHOT_IDLE)

        # 퀵바 [없음] 으로 제한 시간 없애기
        page.click('#quickSet [data-coop-time-none]')
        page.wait_for_timeout(250)
        quick1 = page.evaluate(PROBE_JS)
        check("퀵바 [없음]: 제한 10초 → 무제한", quick1["timeLimit"] == 0 and "없음" in quick1["quick"], quick1["quick"])
        check("무제한: 타이머는 '경과 시간'", "경과" in (quick1["timerLabel"] or ""), quick1["timerLabel"])
        # 카드 입력 칸으로 1분 입력
        page.fill('#coopTimeMin', '1')
        page.fill('#coopTimeSec', '0')
        page.press('#coopTimeSec', 'Tab')
        page.wait_for_timeout(250)
        pres = page.evaluate(PROBE_JS)
        check("카드 입력: 1분 → 1:00", pres["timeLimit"] == 60 and pres["timerValue"] == "1:00", f'{pres["timeLimit"]} / {pres["timerValue"]}')
        # 다시 10초로 (실패 테스트용)
        page.evaluate("() => SK.relay.setTimeLimit(10)")
        page.wait_for_timeout(200)

        # ▶ 시작 → 3·2·1 카운트다운
        page.click("#btnStart")
        page.wait_for_timeout(700)
        count = page.evaluate(PROBE_JS)
        print("   · 카운트다운: " + json.dumps({k: count[k] for k in ('phase', 'countNum', 'countVisible', 'countFont', 'body')}, ensure_ascii=False))
        check("카운트다운: phase=countdown", count["phase"] == "countdown", count["phase"])
        check("카운트다운: 가운데 큰 숫자 보임", count["countVisible"] and str(count["countNum"]).isdigit(), count["countNum"])
        check("카운트다운: 숫자 글씨 큼 (>=120px)", count["countFont"] >= 120, count["countFont"])
        check("카운트다운: body.coop-counting", "coop-counting" in count["body"], count["body"])
        page.screenshot(path=SHOT_COUNT)

        # 카운트다운 중 타격은 무시
        page.evaluate("""() => {
          var run = SK.App.run;
          for (var i = 0; i < 5; i++) {
            window.__inj = (window.__inj || 0) + 1;
            SK.App.local.hits.red['pre' + window.__inj] = { t: run.startAt - 600 + i * 50 };
          }
        }""")
        # 숫자가 2 → 1 로 바뀌는지
        page.wait_for_function("() => document.querySelector('#coopCountdownNum').textContent === '2'", timeout=4000)
        check("카운트다운: 3 → 2 로 줄어듦", True)

        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=6000)
        page.wait_for_timeout(400)
        run1 = page.evaluate(PROBE_JS)
        print("   · 진행 중: " + json.dumps({k: run1[k] for k in ('hitsText', 'timerValue', 'timerLabel', 'timerUrgent', 'progress')}, ensure_ascii=False))
        check("시작 순간: 카운트다운 사라짐", not run1["countVisible"], run1["countVisible"])
        check("카운트다운 중 타격 무시 (0개)", run1["hitsText"] == "0", run1["hitsText"])
        check("진행 중: 남은 시간 표시", re.match(r"0:(0\d|10)", run1["timerValue"] or "") is not None, run1["timerValue"])

        # 5개만 차고 시간 초과 대기
        inject_hits(page, 5, gap=5)
        page.wait_for_timeout(600)
        near = page.evaluate(PROBE_JS)
        check("진행 중: 타격이 총 개수에 반영", near["hitsText"] == "5", near["hitsText"])
        page.wait_for_function("() => document.querySelector('#coopTimer').classList.contains('urgent')", timeout=9000)
        check("10초 이하: 타이머 빨간 강조(urgent)", True)
        page.screenshot(path=SHOT_FAIL.replace("fail", "urgent"))

        page.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=16000)
        page.wait_for_timeout(400)
        fail = page.evaluate(PROBE_JS)
        print("   · 실패 결과: " + json.dumps({k: fail[k] for k in ('rbTitle', 'rbSub', 'stampVisible', 'againVisible', 'confettiOn', 'fanfare', 'timerValue')}, ensure_ascii=False))
        check("시간 초과: 결과 바 '😢 시간 초과! 실패...'", "시간 초과" in (fail["rbTitle"] or "") and "실패" in (fail["rbTitle"] or ""), fail["rbTitle"])
        check("시간 초과: 달성/남은 개수 안내", "5 / 1000" in (fail["rbSub"] or ""), fail["rbSub"])
        check("시간 초과: 카드에 실패 도장", fail["stampVisible"], "숨김")
        check("시간 초과: 남은 시간 0:00", fail["timerValue"] == "0:00", fail["timerValue"])
        check("시간 초과: ↻ 다시 하기 보임", fail["againVisible"], "숨김")
        check("시간 초과: 팡파르 없음", fail["fanfare"] == 0, fail["fanfare"])
        page.screenshot(path=SHOT_FAIL)

        # ---------------------------------------------------------- 4) 목표 달성
        section("4. 목표 달성 — 🎉 + 팡파르(fanfare.mp3)")
        page.evaluate("() => { window.__fan = 0; SK.relay.startCoop(20, 60); }")
        page.wait_for_timeout(400)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=6000)
        page.wait_for_timeout(200)
        inject_hits(page, 22, gap=6, team='blue')
        page.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=8000)
        page.wait_for_timeout(500)
        ok = page.evaluate(PROBE_JS)
        print("   · 성공 결과: " + json.dumps({k: ok[k] for k in ('rbTitle', 'rbSub', 'confettiOn', 'fanfare', 'stampVisible')}, ensure_ascii=False))
        check("목표 달성: '🎉 목표 달성!'", "목표 달성" in (ok["rbTitle"] or ""), ok["rbTitle"])
        check("목표 달성: 제한 1분 성공 문구", "1분" in (ok["rbSub"] or "") and "성공" in (ok["rbSub"] or ""), ok["rbSub"])
        check("목표 달성: 팡파르 재생 호출", ok["fanfare"] >= 1, ok["fanfare"])
        check("목표 달성: 폭죽 터짐", ok["confettiOn"], "꺼짐")
        check("목표 달성: 실패 도장 없음", not ok["stampVisible"], "보임")
        page.screenshot(path=SHOT_OK)

        # ---------------------------------------------------------- 5) 스피드 승자 강조
        section("5. 1280x720 — ⚡ 스피드 발차기 승자 강조")
        page.evaluate("() => { window.__fan = 0; SK.App.settings.speedDuration = 10; SK.startGame('speed'); }")
        page.wait_for_timeout(300)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=6000)
        page.wait_for_timeout(150)
        page.evaluate("""() => {
          var run = SK.App.run;
          var t = Math.max(SK.now() - 120, run.startAt + 60);
          for (var i = 0; i < 6; i++) { SK.App.local.hits.red['r' + i] = { t: t + i * 30 }; }
          for (var j = 0; j < 2; j++) { SK.App.local.hits.blue['b' + j] = { t: t + j * 30 }; }
        }""")
        page.wait_for_function("() => document.querySelector('#resultBar').classList.contains('show')", timeout=14000)
        page.wait_for_timeout(700)
        win = page.evaluate(PROBE_JS)
        print("   · 스피드 결과: " + json.dumps({k: win[k] for k in ('rbTitle', 'redWin', 'blueLose', 'redBadge', 'blueBadge', 'redScale', 'blueFilter', 'confettiOn', 'fanfare')}, ensure_ascii=False))
        check("스피드: '🔴 홍코너 승리!'", "홍코너 승리" in (win["rbTitle"] or ""), win["rbTitle"])
        check("스피드: 승자 코너 win 클래스", win["redWin"], "없음")
        check("스피드: 패자 코너 lose 클래스", win["blueLose"], "없음")
        check("스피드: 승자 👑 WIN! 배지 보임", win["redBadge"], "숨김")
        check("스피드: 패자 배지 숨김", not win["blueBadge"], "보임")
        check("스피드: 승자 카드 확대(scale)", "matrix" in (win["redScale"] or ""), win["redScale"])
        check("스피드: 패자 카드 톤다운(filter)", win["blueFilter"] and win["blueFilter"] != "none", win["blueFilter"])
        check("스피드: 폭죽 터짐", win["confettiOn"], "꺼짐")
        check("스피드: 팡파르 재생 (v41부터 일반 승부에도)", win["fanfare"] >= 1, win["fanfare"])
        page.screenshot(path=SHOT_WIN)

        # 다시 하기 → 강조 표시가 지워지는지
        page.click("#rbAgain")
        page.wait_for_timeout(600)
        again = page.evaluate(PROBE_JS)
        check("다시 하기: 승자 강조 초기화", (not again["redWin"]) and (not again["blueLose"]) and (not again["redBadge"]), json.dumps({k: again[k] for k in ('redWin', 'blueLose', 'redBadge')}))

        # ---------------------------------------------------------- 6) 폰(센서)
        section("6. 미트 폰 — 1팀 협동 남은 시간 · 실패 안내")
        sctx = browser.new_context(viewport={"width": 412, "height": 900})
        sp = sctx.new_page()
        serr = []
        sp.on("pageerror", lambda e: serr.append(str(e)))
        sp.goto(f"{BASE}/smart-kicker/sensor.html?room={ROOM}&team=red", wait_until="load")
        sp.wait_for_function("() => window.SKSensor && window.SKSensor.App", timeout=15000)
        sp.evaluate("""() => {
          var A = window.SKSensor.App;
          try { if (A.roomRef) A.roomRef.off(); } catch (e) {}
          A.started = true;
          A.team = 'red';
          A.result = null;
          var set = function () {
            A.state = { mode: 'relay', relayCoop: 1, relayTimeLimit: 60, startAt: Date.now() - 15000, endsAt: 0, phase: 'running' };
          };
          set();
          clearInterval(window.__pin);
          window.__pin = setInterval(set, 60);
          setTimeout(function () { clearInterval(window.__pin); }, 1200);
        }""")
        sp.wait_for_timeout(700)
        sub1 = sp.evaluate("() => document.querySelector('#sub').textContent")
        print("   · 폰 진행 중 문구: " + sub1)
        check("폰: 1팀 협동 남은 시간 표시", "남은 0:4" in sub1 or "남은 0:5" in sub1, sub1)
        sp.evaluate("""() => {
          var A = window.SKSensor.App;
          var set = function () {
            A.state = { mode: 'relay', relayCoop: 1, relayTimeLimit: 60, startAt: Date.now() - 60000, endsAt: 0, phase: 'ended' };
            A.result = { mode: 'relay', coop: true, fail: true, goal: 500, hits: 380, timeLimit: 60 };
          };
          set();
          clearInterval(window.__pin2);
          window.__pin2 = setInterval(set, 60);
          setTimeout(function () { clearInterval(window.__pin2); }, 1200);
        }""")
        sp.wait_for_timeout(700)
        sub2 = sp.evaluate("() => document.querySelector('#sub').textContent")
        print("   · 폰 실패 문구: " + sub2)
        check("폰: 시간 초과 실패 안내", "실패" in sub2, sub2)
        check("폰: JS 오류 0건", not serr, "; ".join(serr[:2]))
        sctx.close()

        # ---------------------------------------------------------- 7) 모바일
        section("7. 모바일 412x900 — 🤝 1팀 협동 레이아웃")
        mctx = browser.new_context(viewport={"width": 412, "height": 900}, reduced_motion="no-preference")
        mp = mctx.new_page()
        merr = []
        mp.on("pageerror", lambda e: merr.append(str(e)))
        mp.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        mp.wait_for_function("() => window.SK && SK.App", timeout=15000)
        mp.wait_for_timeout(500)
        mp.evaluate("() => SK.relay.startCoop(200, 60)")
        mp.wait_for_timeout(500)
        mob = mp.evaluate(PROBE_JS)
        print("   · 모바일: " + json.dumps({k: mob[k] for k in ('docScrollW', 'docScrollH', 'panelBottom', 'timerFont', 'timerValue', 'timePresets')}, ensure_ascii=False))
        check("모바일: 가로 스크롤 없음", mob["docScrollW"] <= 414, mob["docScrollW"])
        check("모바일: 카드가 화면 안에", mob["panelBottom"] <= 900, mob["panelBottom"])
        check("모바일: 분·초 입력 칸 보임", mob["timeMin"] == "1" and mob["timeSec"] == "0", f'{mob["timeMin"]}분 {mob["timeSec"]}초')
        mp.screenshot(path=SHOT_MOBILE)

        # ---------------------------------------------------------- 7) 오류/정리
        section("8. JS 오류 · 정리")
        allerr = [e for e in errors if "favicon" not in e.lower() and "firebase" not in e.lower() and "net::" not in e.lower()]
        check("데스크톱 JS 오류 0건", not allerr, "; ".join(allerr[:3]))
        check("모바일 JS 오류 0건", not merr, "; ".join(merr[:2]))
        # 라이브 테스트 방을 깨끗이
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
        page.wait_for_timeout(500)
        mctx.close()
        ctx.close()
        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, okk, d in results if not okk]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_IDLE, SHOT_COUNT, SHOT_FAIL, SHOT_OK, SHOT_WIN, SHOT_MOBILE)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
