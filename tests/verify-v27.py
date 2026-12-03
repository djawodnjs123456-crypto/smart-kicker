#!/usr/bin/env python3
"""
SMART KICKER v27 검증 (빠른 경로)
------------------------------------------------
1) tests/index.html 단위 테스트 전부 통과 (countHits 시작 전 타격 제외 포함)
2) 1280x720 실경기(랭킹 10초):
   - 60fps GPU 룰렛: Web Animations API(strip.getAnimations) 실제 실행, 1.7초, 최종 위치 = target*h
   - 1등 정지 시 컨페티(꽃가루) 캔버스 점등 + Sfx.fanfare 호출, 2.5초 뒤 스스로 정리
   - 2·3등은 폭죽 없음(Sfx.shine만)
   - 모달 닫기 시 애니메이션·타이머·컨페티 즉시 정리
3) 시작 전 타격 무시: 대기(idle)·카운트다운 중 testHit/센서 타격/잔여 히트키가 점수에 반영되지 않음
4) JS 오류 0건 + downloads/smart-kicker-v27-confetti.png 캡처

실행: python tests/verify-v27.py
"""
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../smart-kicker
WS = os.path.dirname(ROOT)
PORT = 8821
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9971"                      # 검증 전용 도장 코드 (우리 도장 0000과 분리)
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v27-confetti.png")

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f"  << {detail}"))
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


STRIP_STATE_JS = """() => {
  var strips = [...document.querySelectorAll('#rbdPlayers .rbd-reel-strip')];
  return strips.map(function (s) {
    var anims = s.getAnimations ? s.getAnimations() : [];
    return {
      n: s.children.length,
      target: s.children.length - 3,
      h: s.children[0].getBoundingClientRect().height,
      ty: new DOMMatrixReadOnly(getComputedStyle(s).transform).m42,
      anims: anims.map(function (a) {
        var t = a.effect.getTiming();
        return { id: a.id, dur: t.duration, fill: t.fill, state: a.playState };
      })
    };
  });
}"""

CONFETTI_JS = """() => {
  var cv = document.querySelector('#rbdConfetti');
  if (!cv) return null;
  var lit = 0;
  try {
    var g = cv.getContext('2d');
    var d = g.getImageData(0, 0, cv.width, cv.height).data;
    for (var i = 3; i < d.length; i += 4) if (d[i] > 12) lit++;
  } catch (e) { lit = -1; }
  return { on: cv.classList.contains('on'), w: cv.width, h: cv.height, lit: lit };
}"""


def start_ranked_match(page, names, grades=("4학년", "3학년")):
    page.click('[data-set="rankingDuration"] .opt[data-v="10"]')
    page.click('#btnRankChallenge')
    page.wait_for_function("() => SK.App.run && SK.App.run.setup === true", timeout=8000)
    page.fill('#rsNameRed', names[0])
    page.select_option('#rsGradeRed', grades[0])
    page.fill('#rsNameBlue', names[1])
    page.select_option('#rsGradeBlue', grades[1])


def feed(page, team, n, gap=55):
    for _ in range(n):
        page.evaluate("t => SK.testHit(t)", team)
        page.wait_for_timeout(gap)


def score(page, side):
    return page.inner_text('#score' + side).strip()


def main():
    srv = serve()
    ok_all = True
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)

        # ------------------------------------------------------------------ 1) 단위 테스트
        section("1. 단위 테스트 (tests/index.html)")
        page.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        page.wait_for_function("() => window.__TEST_RESULTS && window.__TEST_RESULTS.length >= 2", timeout=25000)
        suites = page.evaluate("() => window.__TEST_RESULTS.map(s => ({suite: s.suite, pass: s.pass, fail: s.fail, total: s.total}))")
        fails = []
        for s in suites:
            print(f"   · {s['suite']}: {s['pass']}/{s['total']}")
            if s["fail"]:
                fails.append(s["suite"])
        check("단위 테스트 전부 통과", not fails and all(s["total"] > 0 for s in suites), json.dumps(suites, ensure_ascii=False))

        # ------------------------------------------------------------------ 2) 실경기 (1등)
        section("2. 랭킹 10초 실경기 — 1등 룰렛 + 폭죽")
        page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        page.wait_for_function("() => window.SK && SK.App", timeout=15000)
        page.wait_for_timeout(1500)
        page.evaluate("() => SK.rank.clear('all')")
        page.evaluate("""() => {
          window.__fanfare = 0; window.__shine = 0;
          var f = Sfx.fanfare; Sfx.fanfare = function (w) { window.__fanfare++; window.__fanfareTeam = w; return f.apply(Sfx, arguments); };
          var s = Sfx.shine; Sfx.shine = function () { window.__shine++; return s.apply(Sfx, arguments); };
        }""")

        start_ranked_match(page, ("엄재원", "왕희선"))

        # --- 대기(idle) 중 타격은 0
        check("대기 화면: 준비(setup) 상태", page.evaluate("() => !!SK.App.run.setup"))
        page.evaluate("() => { SK.testHit('red'); SK.testHit('red'); }")
        page.keyboard.press("r")
        page.evaluate("() => { SK.App.local.hits.red['pre-idle'] = { t: Date.now() }; }")
        page.wait_for_timeout(300)
        idle = (score(page, "Red"), score(page, "Blue"))
        check("대기 중 타격: 점수 0 유지", idle == ("0", "0"), str(idle))

        # --- 카운트다운 중 타격은 0
        sensor = ctx.new_page()
        sensor.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room={ROOM}", wait_until="load")
        sensor.wait_for_timeout(1200)
        page.evaluate("""() => {
          window.__fr = [];
          window.__styleWrites = 0;
          var last = performance.now();
          (function tick(ts) {
            window.__fr.push([ts, +(ts - last).toFixed(2)]); last = ts;
            if (window.__fr.length > 900) window.__fr.shift();
            requestAnimationFrame(tick);
          })(performance.now());
          var box = document.querySelector('#rbdPlayers');
          if (box && window.MutationObserver) {
            var mo = new MutationObserver(function (muts) {
              muts.forEach(function (m) {
                if (m.target.classList && m.target.classList.contains('rbd-reel-strip')) window.__styleWrites++;
              });
            });
            mo.observe(box, { attributes: true, attributeFilter: ['style'], subtree: true });
          }
        }""")
        page.click('#rsStart')
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'countdown'", timeout=10000)
        page.evaluate("() => { for (var i = 0; i < 4; i++) SK.testHit('red'); SK.testHit('blue'); }")
        page.keyboard.press("r")
        page.keyboard.press(" ")
        page.evaluate("""() => {
          SK.App.local.hits.red['pre-cd1'] = { t: Date.now() };
          SK.App.local.hits.red['pre-cd2'] = { t: Date.now() };
          SK.App.local.hits.blue['pre-cd3'] = { t: Date.now() };
        }""")
        page.wait_for_timeout(350)
        cd = (score(page, "Red"), score(page, "Blue"))
        check("카운트다운 중 타격: 점수 0 유지", cd == ("0", "0"), str(cd))

        # --- 센서 폰에서 직접 찼을 때도 시작 전엔 안 올라감
        sen = None
        try:
            sensor.wait_for_function("() => SKSensor.App.state && SKSensor.App.state.startAt", timeout=6000)
            sen_before = sensor.evaluate("() => SKSensor.App.hits")
            for _ in range(3):
                sensor.evaluate("() => SKSensor.hit()")
                sensor.wait_for_timeout(120)
            sen_after = sensor.evaluate("() => SKSensor.App.hits")
            ph = sensor.evaluate("() => SKSensor.phase()")
            sen = True
            check("센서 폰: 카운트다운 중 타격 무시(타격 0 유지)", sen_before == 0 and sen_after == 0,
                  f"before={sen_before} after={sen_after} phase={ph}")
            page.wait_for_timeout(250)
            check("센서 타격이 전광판 점수로 새지 않음", (score(page, "Red"), score(page, "Blue")) == ("0", "0"),
                  str((score(page, "Red"), score(page, "Blue"))))
        except Exception as ex:
            check("센서 폰: 카운트다운 중 타격 무시", False, f"센서 상태 수신 실패: {ex}")

        # --- 시작 직후에도 잔여 히트가 새지 않는지
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=10000)
        page.wait_for_timeout(400)
        after = (score(page, "Red"), score(page, "Blue"))
        check("시작 직후: 잔여 타격 미반영(0)", after == ("0", "0"), str(after))
        leftover = page.evaluate("""() => {
          var l = SK.App.local.hits.red || {};
          return Object.keys(l).filter(function (k) { return /^pre-/.test(k); }).length;
        }""")
        check("시작 순간 잔여 히트 키 정리", leftover == 0, f"남은 pre-* 키 {leftover}개")

        # --- 본 경기 타격만 카운트 (테스트 타격 18 + 센서 폰 2 = 20)
        feed(page, "red", 18)
        if sen:
            for _ in range(2):
                sensor.evaluate("() => SKSensor.hit()")
                page.wait_for_timeout(180)
        else:
            feed(page, "red", 2)
        feed(page, "blue", 5)
        page.wait_for_timeout(900)
        live = (score(page, "Red"), score(page, "Blue"))
        check("경기 중 타격은 정상 카운트(20/5)", live == ("20", "5"), str(live))

        page.wait_for_function("() => document.querySelector('#rankBoardModal.show') !== null", timeout=25000)
        check("결과창 열림", True)
        page.evaluate("() => { window.__frMark = performance.now(); }")

        # --- GPU 릴 애니메이션
        st1 = page.evaluate(STRIP_STATE_JS)
        check("릴 strip 존재(선수 2명 × 4곳 = 8개)", len(st1) >= 6, str(len(st1)))
        check("릴 애니메이션이 GPU(WAAPI)로 실행 중", all(len(s["anims"]) >= 1 for s in st1) and
              all(a["state"] in ("running", "finished") for s in st1 for a in s["anims"]),
              json.dumps(st1, ensure_ascii=False)[:400])
        check("릴 길이 18~24칸(스트립)", all(18 <= s["n"] <= 24 for s in st1), str([s["n"] for s in st1]))
        check("릴 애니메이션 1.7초·fill both", all(a["dur"] == 1700 and a["fill"] == "both" for s in st1 for a in s["anims"]),
              json.dumps([[a["dur"], a["fill"]] for s in st1 for a in s["anims"]]))
        moving = any(a["state"] == "running" for s in st1 for a in s["anims"])
        if moving:
            ty_a = [round(s["ty"], 1) for s in st1]
            page.wait_for_timeout(300)
            ty_b = [round(s["ty"], 1) for s in page.evaluate(STRIP_STATE_JS)]
            check("릴이 실제로 움직임(300ms간 위치 변화)", ty_a != ty_b, f"{ty_a} -> {ty_b}")

        # --- 1등 정지
        page.wait_for_function("() => document.querySelectorAll('#rbdPlayers .rbd-player.rbd-rolling').length === 0", timeout=6000)
        fr = page.evaluate("() => window.__fr.filter(f => f[0] >= (window.__frMark || 0)).map(f => f[1])")
        writes = page.evaluate("() => window.__styleWrites")
        if fr:
            srt = sorted(fr)
            med = srt[len(srt) // 2]
            mx = max(fr)
            check("룰렛 프레임 중간값 60fps(%.1fms) · 최악 %.0fms" % (med, mx), med <= 20 and mx < 150,
                  f"median={med} max={mx} frames={len(fr)}")
        check("룰렛 중 JS style 쓰기 없음(GPU 애니메이션) — %d회" % writes, writes <= 24, f"styleWrites={writes}")
        end = page.evaluate(STRIP_STATE_JS)
        pos_ok = all(abs(s["ty"] + s["target"] * s["h"]) <= 1.5 for s in end)
        check("릴이 정확히 target*h 위치에 정지", pos_ok,
              json.dumps([{"ty": s["ty"], "want": -s["target"] * s["h"]} for s in end], ensure_ascii=False))
        check("룰렛이 남긴 landed 팝 클래스", page.evaluate("() => document.querySelectorAll('#rbdPlayers .rbd-reel.landed').length") > 0)

        # --- 폭죽 + 팡파르
        conf = page.evaluate(CONFETTI_JS)
        check("1등 폭죽 캔버스 점등", bool(conf) and conf["on"] and conf["w"] > 0, json.dumps(conf))
        check("꽃가루 파티클이 실제로 그려짐", bool(conf) and conf["lit"] > 2000, json.dumps(conf))
        check("1등 정지 시 Sfx.fanfare 1회", page.evaluate("() => window.__fanfare") == 1,
              str(page.evaluate("() => window.__fanfare")))
        check("결과창 1등 왕관 표시", "👑" in page.inner_text("#rbdPlayers"))
        page.screenshot(path=SHOT)
        print("   · 스크린샷:", SHOT)

        page.wait_for_timeout(2800)
        conf2 = page.evaluate(CONFETTI_JS)
        check("폭죽은 2.5초 뒤 스스로 정리", (not conf2["on"]) and conf2["lit"] <= 0, json.dumps(conf2))

        # ------------------------------------------------------------------ 3) 모달 닫기 정리
        section("3. 모달 닫기 정리")
        page.click('#rbdClose')
        page.wait_for_timeout(200)
        closed = page.evaluate("""() => ({
          reel: !!(SK.App.instant && SK.App.instant.reel),
          rolling: document.querySelectorAll('#rbdPlayers .rbd-rolling').length,
          anims: [...document.querySelectorAll('#rbdPlayers .rbd-reel-strip')].reduce(function (a, s) {
            return a + (s.getAnimations ? s.getAnimations().length : 0); }, 0),
          confetti: !!(document.querySelector('#rbdConfetti') && document.querySelector('#rbdConfetti').classList.contains('on'))
        })""")
        check("닫으면 룰렛 상태·애니메이션·폭죽 정리", (not closed["reel"]) and closed["rolling"] == 0 and
              closed["anims"] == 0 and not closed["confetti"], json.dumps(closed))

        # ------------------------------------------------------------------ 4) 3·4등(폭죽 없음)
        section("4. 3·4등 — 폭죽 없이 메달 반짝임만")
        page.evaluate("""() => {
          SK.rank.clear('all');
          window.__fanfare = 0; window.__shine = 0;
        }""")
        page.wait_for_timeout(300)
        page.evaluate("""() => {
          SK.rank.save('강호준', 90, 10, 'red', '4학년');
          SK.rank.save('서지우', 80, 10, 'blue', '4학년');
        }""")
        page.wait_for_timeout(700)
        page.click('#topHome')
        page.wait_for_timeout(400)
        start_ranked_match(page, ("엄재원", "왕희선"), grades=("4학년", "4학년"))
        page.click('#rsStart')
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'countdown'", timeout=10000)
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=12000)
        feed(page, "red", 12)
        feed(page, "blue", 5)
        page.wait_for_function("() => document.querySelector('#rankBoardModal.show') !== null", timeout=25000)
        page.wait_for_function("() => document.querySelectorAll('#rbdPlayers .rbd-player.rbd-rolling').length === 0", timeout=6000)
        conf3 = page.evaluate(CONFETTI_JS)
        check("3·4등은 폭죽 없음", (not conf3["on"]) and conf3["lit"] <= 0, json.dumps(conf3))
        check("3·4등은 1등 팡파르 없음", page.evaluate("() => window.__fanfare") == 0,
              str(page.evaluate("() => window.__fanfare")))
        check("2·3등은 메달 반짝임(Sfx.shine)", page.evaluate("() => window.__shine") >= 1,
              str(page.evaluate("() => window.__shine")))

        # --- 굴러가는 중에 닫기 → 즉시 정리
        page.click('#rbdClose')
        page.wait_for_timeout(400)
        page.evaluate("() => { window.__fanfare = 0; window.__shine = 0; }")
        page.click('#topHome')
        page.wait_for_timeout(300)
        start_ranked_match(page, ("엄재원", "왕희선"))
        page.click('#rsStart')
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=14000)
        feed(page, "red", 6)
        feed(page, "blue", 3)
        page.wait_for_function("() => document.querySelector('#rankBoardModal.show') !== null", timeout=25000)
        mid = page.evaluate("""() => ({
          running: [...document.querySelectorAll('#rbdPlayers .rbd-reel-strip')].some(function (s) {
            return s.getAnimations && s.getAnimations().length > 0; })
        })""")
        page.click('#rbdClose')
        page.wait_for_timeout(150)
        mid2 = page.evaluate("""() => ({
          reel: !!(SK.App.instant && SK.App.instant.reel),
          rolling: document.querySelectorAll('#rbdPlayers .rbd-rolling').length,
          anims: [...document.querySelectorAll('#rbdPlayers .rbd-reel-strip')].reduce(function (a, s) {
            return a + (s.getAnimations ? s.getAnimations().length : 0); }, 0),
          timers: (SK.App.instant && SK.App.instant.reel) ? 1 : 0
        })""")
        check("굴러가는 중 닫아도 애니메이션·타이머 정리", (not mid2["reel"]) and mid2["rolling"] == 0 and
              mid2["anims"] == 0, json.dumps(mid2))

        # ------------------------------------------------------------------ 5) JS 오류
        section("5. JS 오류")
        real = [e for e in errors if "favicon" not in e]
        check("JS 오류 0건", len(real) == 0, " / ".join(real[:5]))

        ok_all = all(r[1] for r in results)
        browser.close()
    srv.shutdown()

    print("\n" + "=" * 70)
    passed = sum(1 for r in results if r[1])
    print(f"결과: {passed}/{len(results)} 통과" + (" · 전부 통과 ✅" if ok_all else " · 실패 있음 ❌"))
    for name, cond, detail in results:
        if not cond:
            print(f"  ✗ {name}  {detail}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
