#!/usr/bin/env python3
"""SMART KICKER v63 — 🎮 경기 중 몰입 화면 + 화면 직접 터치 타격 (모든 모드) 검증
------------------------------------------------
1) 문법(esprima) · 버전 배지 · sw.js 캐시/에셋 (v63)
2) 게임 규칙 단위 테스트 (tests/index.html)
3) 홈 7카드 배치 — 1920x1080 / 1366x768 / 390x844 (회귀)
4) 🎵 리듬 몰입 모드 — 경기 중 .ctlbar 숨김 · #rhythmFloatBar 표시(정지·리셋 2개) ·
   대기로 돌아오면 원상복구 · 캐비닛 크기 재계산(화면이 실제로 커짐)
5) 🎵 리듬 직접 터치 — .rhythm-cab.red/.blue pointerdown → 그 코너 타격 · 판정까지 연결
6) 🎮 모든 모드 몰입 + 직접 터치
   speed·reaction·target·relay·ranking → #sideRed/#sideBlue
   relay coop·1인 단독 → 가운데 큰 화면
   run → #runLaneRed/#runLaneBlue
7) 가로 폰 850x400 (·941x456·740x360) — LED 7자리 잘림 0 · 상단 알약 두 줄 접힘 0 ·
   가로 스크롤 0 · 캐비닛 9:14 화면 안 · 떠 있는 정지·리셋 화면 안
8) 결과/복귀 — 라운드 끝나면 .ctlbar 복귀 · 메인으로 나가면 몰입 클래스 정리 · 스피드 회귀
9) 스크린샷 · JS 오류 0건 · 테스트 방 정리

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v63-rhythm-focus.py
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
PORT = 8863
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9863"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_RHYTHM = os.path.join(SHOTS, "smart-kicker-v63-rhythm-focus.png")
SHOT_LANDSCAPE = os.path.join(SHOTS, "smart-kicker-v63-landscape-phone.png")
SHOT_ALLMODES = os.path.join(SHOTS, "smart-kicker-v63-allmodes-focus.png")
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
    section("1. 문법 · 버전 · 서비스워커")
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
    check("sw.js CACHE = smartkick-v63", "'smartkick-v63'" in sw, sw.splitlines()[3])
    check("sw.js js ?v=63", all(f"./js/{n}.js?v=63" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.63", "Patch 1.0.63" in idx)
    check("sensor.html Patch 1.0.63", "Patch 1.0.63" in sen)
    check("index.html js/core.js?v=63", "js/core.js?v=63" in idx)
    check("sensor.html js/core.js?v=63", "js/core.js?v=63" in sen)
    check("rhythm-maker.html owner-gate ?v=63", "js/owner-gate.js?v=63" in mk)
    # v63 마크업 / 규칙
    check("index.html 떠 있는 정지·리셋 알약(#rhythmFloatBar)", 'id="rhythmFloatBar"' in idx
          and 'id="btnRhythmFloatStop"' in idx and 'id="btnRhythmFloatReset"' in idx)
    check("index.html 모든 모드 몰입 규칙 body.focus-play .ctlbar", "body.focus-play .ctlbar{display:none}" in idx)
    check("index.html LED id(rhythmLedRed/Blue)", 'id="rhythmLedRed"' in idx and 'id="rhythmLedBlue"' in idx)
    check("index.html 캐비닛 touch-action", "touch-action:manipulation" in idx)
    check("index.html 상단 알약 nowrap", re.search(r"\.pill\{[^}]*white-space:nowrap", idx) is not None)


# ---------------------------------------------------------------- 헬퍼 (페이지 안)
HELPERS = r"""
window.__tapLog = [];
window.clearTestRoom = function () {
  try {
    if (SK.App.roomRef) SK.App.roomRef.update({
      state: { mode: 'speed', phase: 'idle', updatedAt: SK.now(), matchId: '' },
      red: null, blue: null, result: null, settings: null, presets: null,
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
           left: Math.round(r.x), right: Math.round(r.right) };
};
window.hitCount = function (team) {
  var d = (SK.App.data && SK.App.data[team] && SK.App.data[team].hits) || {};
  var l = (SK.App.local && SK.App.local.hits[team]) || {};
  return Object.keys(d).length + Object.keys(l).length;
};
window.hitSignal = function (team) {
  var d = (SK.App.data && SK.App.data[team]) || {};
  var l = (SK.App.local || {});
  return {
    hits: Object.keys(d.hits || {}).length + Object.keys((l.hits && l.hits[team]) || {}).length,
    reaction: !!(d.reaction || (l.reaction && l.reaction[team])),
    target: !!(d.target || (l.target && l.target[team]))
  };
};
window.focusState = function () {
  var ctl = document.querySelector('.ctlbar');
  var fb = document.querySelector('#rhythmFloatBar');
  return {
    cls: document.body.className,
    ctl: getComputedStyle(ctl).display,
    float: getComputedStyle(fb).display,
    buttons: [].slice.call(fb.querySelectorAll('button')).map(function (b) { return b.textContent.trim(); }),
    phase: SK.App.run && SK.App.run.phase
  };
};
/* LED 7자리: 글자 실제 폭(Range)과 베젤 안쪽 폭 비교 → 잘림 여부 */
window.ledProbe = function () {
  return ['Red', 'Blue'].map(function (sfx) {
    var led = document.querySelector('#rhythmLed' + sfx);
    var span = led.querySelector('span');
    var lr = led.getBoundingClientRect();
    var rg = document.createRange(); rg.selectNodeContents(span);
    var sr = rg.getBoundingClientRect();
    var cs = getComputedStyle(led);
    var padL = parseFloat(cs.paddingLeft), padR = parseFloat(cs.paddingRight), bw = parseFloat(cs.borderLeftWidth);
    var innerL = lr.left + bw + padL, innerR = lr.right - bw - padR;
    return {
      sfx: sfx, fs: parseFloat(getComputedStyle(span).fontSize), text: span.textContent,
      ledW: Math.round(lr.width), innerW: +(innerR - innerL).toFixed(1), textW: +sr.width.toFixed(1),
      overR: +(sr.right - innerR).toFixed(2), overL: +(innerL - sr.left).toFixed(2),
      insideLed: sr.left >= lr.left - 0.5 && sr.right <= lr.right + 0.5,
      lines: Math.round(sr.height / (parseFloat(getComputedStyle(span).fontSize) * 1.2))
    };
  });
};
window.pillProbe = function () {
  return [].slice.call(document.querySelectorAll('.pill')).map(function (p) {
    var r = p.getBoundingClientRect();
    var fs = parseFloat(getComputedStyle(p).fontSize);
    var kids = [].slice.call(p.children).map(function (k) {
      var kr = k.getBoundingClientRect();
      return { tag: k.tagName, h: Math.round(kr.height), w: Math.round(kr.width), top: Math.round(kr.top) };
    });
    return { text: p.textContent.replace(/\s+/g, ' ').trim(), h: Math.round(r.height), top: Math.round(r.top),
             fs: fs, kids: kids };
  });
};
"""


def open_page(browser, w, h, has_touch=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, reduced_motion="no-preference", has_touch=has_touch)
    ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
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


def wait_running(page, timeout=14000):
    page.wait_for_function(
        "() => SK.App.run && (SK.App.run.phase === 'running' || SK.App.run.phase === 'waiting' || SK.App.run.phase === 'signal')",
        timeout=timeout)


# ---------------------------------------------------------------- main
def main():
    srv = serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("2. 게임 규칙 단위 테스트")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        # 단위 테스트는 저장소 코드만 검사합니다 (index.html 미로드)
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=40000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 600개 이상", summ and summ["total"] >= 600, str(summ and summ["total"]))
        tctx.close()

        # ---------------------------------------------------------- 홈 7카드 (회귀)
        section("3. 홈 7카드 배치 (회귀)")
        for w, h, tag in ((1920, 1080, "desktop"), (1366, 768, "projector"), (390, 844, "mobile")):
            ctx, page, errs = open_page(browser, w, h)
            info = page.evaluate("""() => {
              const cards = [...document.querySelectorAll('.mode-card')].map(c => {
                const r = c.getBoundingClientRect();
                return { mode: c.dataset.mode, x: Math.round(r.x), right: Math.round(r.right), bottom: Math.round(r.bottom) };
              });
              let overlap = 0;
              for (let i = 0; i < cards.length; i++) for (let j = i + 1; j < cards.length; j++) {
                const a = cards[i], b = cards[j];
                if (a.x === 0 && b.x === 0) continue;
              }
              return { n: cards.length, modes: cards.map(c => c.mode),
                       docW: document.documentElement.scrollWidth, winW: innerWidth,
                       overflow: cards.filter(c => c.right > innerWidth + 1).length };
            }""")
            check(f"{tag} {w}x{h}: 카드 7개", info["n"] == 7, str(info["n"]))
            check(f"{tag}: 가로 스크롤·오버플로 없음", info["docW"] <= info["winW"] + 1 and info["overflow"] == 0,
                  json.dumps(info))
            check(f"{tag}: 홈에서 몰입 클래스 없음", "focus-play" not in page.evaluate("() => document.body.className"))
            check(f"{tag}: JS 오류 0건", not errs, "; ".join(errs[:2]))
            page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            ctx.close()

        # ---------------------------------------------------------- 4+5. 리듬 몰입·터치
        section("4. 🎵 리듬 몰입 모드 — 컨트롤 바 숨김 · 떠 있는 정지·리셋")
        ctx, page, errs = open_page(browser, 1600, 900, has_touch=True)
        page.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
        page.wait_for_timeout(400)
        has_db = page.evaluate("() => !!SK.App.db")
        print("   · Firebase: " + str(has_db))

        page.evaluate("() => { SK.rhythm.sync(0); }")
        page.evaluate("() => SK.rhythm.startVersus({ immediate: false })")
        page.wait_for_timeout(500)
        idle = page.evaluate("() => ({ f: focusState(), stage: tapBox('#rhythmStage') })")
        check("대기: .ctlbar 보임", idle["f"]["ctl"] != "none", json.dumps(idle["f"]))
        check("대기: 떠 있는 알약 숨김", idle["f"]["float"] == "none", json.dumps(idle["f"]))
        check("대기: 몰입 클래스 없음", "focus-play" not in idle["f"]["cls"], idle["f"]["cls"])
        idle_h = idle["stage"]["h"]

        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'countdown'", timeout=6000)
        page.wait_for_timeout(250)
        cd = page.evaluate("() => focusState()")
        check("카운트다운: .ctlbar 숨김", cd["ctl"] == "none", json.dumps(cd))
        check("카운트다운: 떠 있는 알약 보임", cd["float"] == "flex", json.dumps(cd))
        check("떠 있는 알약 버튼은 정지·리셋 2개뿐",
              len(cd["buttons"]) == 2 and "정지" in cd["buttons"][0] and "리셋" in cd["buttons"][1],
              str(cd["buttons"]))

        wait_running(page)
        page.wait_for_timeout(450)
        play = page.evaluate("() => ({ f: focusState(), stage: tapBox('#rhythmStage'), cab: tapBox('#rhythmCabRed') })")
        check("경기 중: .ctlbar 숨김", play["f"]["ctl"] == "none", json.dumps(play["f"]))
        check("경기 중: 떠 있는 알약 보임", play["f"]["float"] == "flex", json.dumps(play["f"]))
        check("경기 중: 스테이지가 실제로 커짐 (컨트롤 바 높이만큼)",
              play["stage"]["h"] - idle_h >= 30, f"idle {idle_h} → play {play['stage']['h']}")
        check("경기 중: 캐비닛도 함께 커짐", play["cab"]["h"] > 400, str(play["cab"]))
        on_top = page.evaluate("""() => {
          const b = document.querySelector('#btnRhythmFloatStop').getBoundingClientRect();
          const el = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
          return { hit: !!(el && el.closest('#rhythmFloatBar')), tag: el && el.tagName, id: el && el.id };
        }""")
        check("떠 있는 알약이 캐비닛 위에 떠서 눌림", on_top["hit"], json.dumps(on_top))

        section("5. 🎵 리듬 직접 터치 — 캐비닛 누르면 그 코너 타격")
        style = page.evaluate("""() => {
          const cs = getComputedStyle(document.querySelector('#rhythmCabRed'));
          return { ta: cs.touchAction, us: cs.userSelect || cs.webkitUserSelect };
        }""")
        check("캐비닛 touch-action: manipulation", style["ta"] == "manipulation", json.dumps(style))
        check("캐비닛 user-select: none", style["us"] in ("none",), json.dumps(style))

        before = page.evaluate("() => ({ r: hitCount('red'), b: hitCount('blue') })")
        tap(page, "#rhythmCabRed")
        page.wait_for_timeout(280)
        after_red = page.evaluate("() => ({ r: hitCount('red'), b: hitCount('blue') })")
        check("홍 캐비닛 터치 → 홍 타격 기록", after_red["r"] > before["r"], f"{before} → {after_red}")
        check("홍 캐비닛 터치 → 청은 그대로", after_red["b"] == before["b"], f"{before} → {after_red}")
        tap(page, "#rhythmCabBlue")
        page.wait_for_timeout(280)
        after_blue = page.evaluate("() => ({ r: hitCount('red'), b: hitCount('blue') })")
        check("청 캐비닛 터치 → 청 타격 기록", after_blue["b"] > after_red["b"], f"{after_red} → {after_blue}")

        # 터치스크린 탭 (모바일 경로) — 홍
        box = page.evaluate("() => tapBox('#rhythmCabRed')")
        page.touchscreen.tap(box["x"], box["y"])
        page.wait_for_timeout(280)
        after_touch = page.evaluate("() => ({ r: hitCount('red'), b: hitCount('blue') })")
        check("모바일 터치(touchscreen)도 홍 타격", after_touch["r"] > after_blue["r"], f"{after_blue} → {after_touch}")

        # 판정까지 연결되는지: 다음 노트에 맞춰 한 번 더 (GOOD 이상)
        try:
            page.wait_for_function("""() => {
              const run = SK.App.run; if (!run || run.phase !== 'running') return false;
              const ch = SK.rhythm.chart(); const song = SK.now() - run.startAt;
              const nx = ch.notes.find(n => n > song);
              return nx !== undefined && (nx - song) < 130;
            }""", timeout=9000, polling=15)
            tap(page, "#rhythmCabRed")
        except Exception:
            pass
        page.wait_for_timeout(420)
        judged = page.evaluate("() => SK.rhythm.judge('red')")
        check("캐비닛 터치가 판정까지 이어짐 (PERFECT/GOOD)", judged["perfect"] + judged["good"] >= 1,
              json.dumps({k: judged[k] for k in ("perfect", "good", "miss", "score")}))

        # 떠 있는 정지 → 대기 복귀 + 컨트롤 바 복귀
        fb = page.evaluate("() => tapBox('#btnRhythmFloatStop')")
        page.mouse.click(fb["x"], fb["y"])
        page.wait_for_timeout(500)
        paused = page.evaluate("() => focusState()")
        check("떠 있는 ■ 정지 → 대기로", paused["phase"] == "idle", json.dumps(paused))
        check("정지하면 .ctlbar 복귀", paused["ctl"] != "none", json.dumps(paused))
        check("정지하면 떠 있는 알약 숨김", paused["float"] == "none", json.dumps(paused))
        check("정지 후 몰입 클래스 정리", "focus-play" not in paused["cls"], paused["cls"])

        # 다시 시작 → 떠 있는 ↺ 리셋
        page.click("#btnStart")
        wait_running(page)
        page.wait_for_timeout(300)
        tap(page, "#rhythmCabRed")
        page.wait_for_timeout(250)
        score_before = page.evaluate("() => SK.rhythm.judge('red').score")
        fb = page.evaluate("() => tapBox('#btnRhythmFloatReset')")
        page.mouse.click(fb["x"], fb["y"])
        page.wait_for_timeout(500)
        after_reset = page.evaluate("() => ({ score: SK.rhythm.judge('red').score, f: focusState() })")
        check("떠 있는 ↺ 리셋 → 점수 0부터 다시", score_before >= 0 and after_reset["score"] == 0,
              f"{score_before} → {after_reset['score']}")
        check("리셋해도 경기 중이면 몰입 화면 유지", after_reset["f"]["ctl"] == "none", json.dumps(after_reset["f"]))

        # 스크린샷: 점수가 올라간 상태에서
        page.evaluate("""() => {
          const run = SK.App.run;
          if (!run) return 0;
          const ch = SK.rhythm.chart();
          const song = SK.now() - run.startAt;
          const list = ch.notes.filter(n => n > song + 120).slice(0, 9);
          list.forEach(function (n) {
            setTimeout(function () {
              try { SK.testHit('red'); } catch (e) {}
            }, Math.max(0, run.startAt + n - SK.now()));
          });
          return list.length;
        }""")
        page.wait_for_timeout(2200)
        page.screenshot(path=SHOT_RHYTHM)
        lit = page.evaluate("() => document.querySelector('#rhythmScoreRed').textContent")
        check("스크린샷: 리듬 몰입 화면(떠 있는 알약 + 점수)", os.path.exists(SHOT_RHYTHM) and lit != "0000000", lit)

        # 터치 후 대기 상태에서 누르면 안 들어감
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: false })")
        page.wait_for_timeout(400)
        b0 = page.evaluate("() => hitCount('red')")
        tap(page, "#rhythmCabRed")
        page.wait_for_timeout(300)
        b1 = page.evaluate("() => hitCount('red')")
        check("대기 중 캐비닛 터치는 타격 아님", b1 == b0, f"{b0} → {b1}")
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(250)
        check("메인 복귀 시 몰입 클래스 정리", "focus-play" not in page.evaluate("() => document.body.className"))

        # ---------------------------------------------------------- 6. 모든 모드
        section("6. 🎮 모든 모드 — 몰입 화면 · 직접 터치")
        modes = [
            # (이름, 시작 코드, 대기후 확인할 판, 코너/레인 selector, 점수 selector)
            ("speed", "() => SK.startGame('speed', { immediate: true, duration: 30 })", "#sideRed", "#sideBlue", "#scoreRed", "#scoreBlue"),
            ("reaction", "() => SK.startGame('reaction', { immediate: true })", "#sideRed", "#sideBlue", None, None),
            ("target", "() => SK.startGame('target', { immediate: true, targetTime: 20 })", "#sideRed", "#sideBlue", "#scoreRed", "#scoreBlue"),
            ("relay", "() => SK.startGame('relay', { immediate: true, coop: false })", "#sideRed", "#sideBlue", "#scoreRed", "#scoreBlue"),
            ("run", "() => SK.startGame('run', { immediate: true, goal: 40, runSolo: false })", "#runLaneRed", "#runLaneBlue", "#runCountRed", "#runCountBlue"),
        ]
        for name, starter, sel_red, sel_blue, score_red, score_blue in modes:
            page.evaluate(starter)
            wait_running(page)
            page.wait_for_timeout(320)
            st = page.evaluate("() => focusState()")
            check(f"{name}: 경기 중 .ctlbar 숨김", st["ctl"] == "none", json.dumps(st))
            check(f"{name}: 경기 중 떠 있는 정지·리셋 보임",
                  st["float"] == "flex" and len(st["buttons"]) == 2, json.dumps(st))
            hits0 = page.evaluate("() => ({ r: hitSignal('red'), b: hitSignal('blue') })")
            tap(page, sel_red)
            page.wait_for_timeout(280)
            hits1 = page.evaluate("() => ({ r: hitSignal('red'), b: hitSignal('blue') })")
            tap(page, sel_blue)
            page.wait_for_timeout(320)
            hits2 = page.evaluate("() => ({ r: hitSignal('red'), b: hitSignal('blue') })")
            check(f"{name}: 홍 화면 터치 → 홍 타격", hits1["r"] != hits0["r"], f"{hits0} → {hits1}")
            check(f"{name}: 청 화면 터치 → 청 타격", hits2["b"] != hits1["b"], f"{hits1} → {hits2}")
            check(f"{name}: 홍 터치가 청으로 새지 않음", hits1["b"] == hits0["b"], f"{hits0} → {hits1}")
            if score_red and score_blue:
                sc = page.evaluate("([a, b]) => [document.querySelector(a).textContent, document.querySelector(b).textContent]",
                                   [score_red, score_blue])
                check(f"{name}: 화면 점수도 올라감 ({score_red} = {sc[0]})",
                      sc[0] not in ("0", "") and sc[1] not in ("0", ""), json.dumps(sc, ensure_ascii=False))
            page.evaluate("() => SK.stopGame()")
            page.wait_for_timeout(250)

        # 1팀 협동 — 가운데 큰 화면 터치
        page.evaluate("() => SK.startGame('relay', { immediate: true, coop: true })")
        wait_running(page)
        page.wait_for_timeout(350)
        coop0 = page.evaluate("() => (document.querySelector('#coopHits') || {}).textContent")
        tap(page, ".center")
        page.wait_for_timeout(400)
        coop1 = page.evaluate("() => (document.querySelector('#coopHits') || {}).textContent")
        check("relay 협동: 가운데 화면 터치 → 협동 개수 증가", coop0 != coop1, f"{coop0} → {coop1}")
        check("relay 협동: 몰입 화면", page.evaluate("() => focusState()")["ctl"] == "none")
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(250)

        # 1인 단독 — 가운데 큰 화면 터치
        page.evaluate("() => SK.startGame('speed', { immediate: true, duration: 30, solo: true })")
        wait_running(page)
        page.wait_for_timeout(350)
        solo0 = page.evaluate("() => (document.querySelector('#soloBig') || {}).textContent")
        tap(page, ".center")
        page.wait_for_timeout(400)
        solo1 = page.evaluate("() => (document.querySelector('#soloBig') || {}).textContent")
        check("1인 단독: 가운데 화면 터치 → 내 점수 증가", solo0 != solo1, f"{solo0} → {solo1}")
        check("1인 단독: 몰입 화면", page.evaluate("() => focusState()")["ctl"] == "none")
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(250)

        # 랭킹전 — 시작 전엔 몰입 아님, 경기 중엔 몰입 + 코너 터치
        page.evaluate("() => SK.startGame('speed', { immediate: false, rankOn: true, duration: 10, setup: false })")
        page.wait_for_timeout(400)
        rk_idle = page.evaluate("() => focusState()")
        check("랭킹: 시작 전에는 몰입 화면 아님", "focus-play" not in rk_idle["cls"], rk_idle["cls"])
        page.fill("#rsNameRed", "테스트홍")
        page.fill("#rsNameBlue", "테스트청")
        page.click("#rsStart")
        wait_running(page)
        page.wait_for_timeout(300)
        rk = page.evaluate("() => focusState()")
        check("랭킹: 경기 중 .ctlbar 숨김", rk["ctl"] == "none", json.dumps(rk))
        a = page.evaluate("() => hitSignal('red')")
        tap(page, "#sideRed")
        page.wait_for_timeout(300)
        check("랭킹: 홍 화면 터치 → 홍 타격", page.evaluate("() => hitSignal('red')") != a)
        page.screenshot(path=SHOT_ALLMODES)

        # ---------------------------------------------------------- 8. 결과/복귀·회귀
        section("8. 결과·복귀·회귀")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'ended'", timeout=15000)
        page.wait_for_timeout(700)
        ended = page.evaluate("() => focusState()")
        check("라운드 끝(ended): .ctlbar 복귀", ended["ctl"] != "none", json.dumps(ended))
        check("라운드 끝(ended): 떠 있는 알약 숨김", ended["float"] == "none", json.dumps(ended))
        check("라운드 끝(ended): 몰입 클래스 정리", "focus-play" not in ended["cls"], ended["cls"])

        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(400)
        home = page.evaluate("() => ({ cls: document.body.className, ctl: getComputedStyle(document.querySelector('.ctlbar')).display })")
        check("메인 복귀: 몰입 클래스 없음", "focus-play" not in home["cls"], home["cls"])
        check("메인 복귀: 컨트롤 바 상태 정상", home["ctl"] != "none", json.dumps(home))

        # 스피드 회귀: 키보드 Space
        page.evaluate("() => SK.startGame('speed', { immediate: true, duration: 30 })")
        wait_running(page)
        page.wait_for_timeout(300)
        page.keyboard.press("Space")
        page.wait_for_timeout(350)
        sp = page.evaluate("() => ({ score: document.querySelector('#scoreRed').textContent, mode: document.querySelector('#cMode').textContent })")
        check("회귀: 키보드 Space 타격 그대로", sp["score"] == "1" and "스피드" in sp["mode"], json.dumps(sp, ensure_ascii=False))
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(250)
        check("JS 오류 0건", not errs, "; ".join(errs[:4]))
        if has_db:
            page.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
            page.wait_for_timeout(200)
            page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            page.wait_for_timeout(500)
            left = page.evaluate("() => SK.App.roomRef.once('value').then(s => s.val())") or {}
            check("테스트 방 정리", left.get("result") is None and not (left.get("red") or {}).get("hits"), str(left)[:120])
        ctx.close()

        # ---------------------------------------------------------- 7. 가로 폰
        section("7. 가로 폰 — LED 잘림 0 · 상단 알약 두 줄 0")
        for w, h in ((850, 400), (941, 456), (740, 360)):
            ctx, page, errs = open_page(browser, w, h, has_touch=True)
            page.evaluate("() => SK.rhythm.startVersus({ immediate: true })")
            wait_running(page)
            page.wait_for_timeout(600)
            info = page.evaluate("""() => {
              const box = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect();
                return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
                         right: Math.round(r.right), bottom: Math.round(r.bottom) }; };
              return { vw: innerWidth, vh: innerHeight,
                       docW: document.documentElement.scrollWidth,
                       topH: Math.round(document.querySelector('header.top').getBoundingClientRect().height),
                       topRight: Math.round(document.querySelector('.top-right').getBoundingClientRect().right),
                       ctl: getComputedStyle(document.querySelector('.ctlbar')).display,
                       float: getComputedStyle(document.querySelector('#rhythmFloatBar')).display,
                       leds: ledProbe(), pills: pillProbe(),
                       cabR: box('#rhythmCabRed'), cabB: box('#rhythmCabBlue'),
                       floatBox: box('#rhythmFloatBar') };
            }""")
            tag = f"{w}x{h}"
            print("   · " + tag + " LED: " + json.dumps(info["leds"], ensure_ascii=False))
            print("   · " + tag + " 알약: " + json.dumps([{k: p[k] for k in ("h", "fs", "top")} for p in info["pills"]], ensure_ascii=False))
            check(f"{tag}: 몰입 화면(.ctlbar 숨김 · 알약 보임)",
                  info["ctl"] == "none" and info["float"] == "flex", f"{info['ctl']}/{info['float']}")
            for led in info["leds"]:
                check(f"{tag}: {led['sfx']} LED 7자리 가로 잘림 0",
                      led["text"] == "0000000" and led["overR"] <= 0.5 and led["overL"] <= 0.5,
                      json.dumps(led))
                check(f"{tag}: {led['sfx']} LED 글자가 베젤 안", led["insideLed"], json.dumps(led))
                check(f"{tag}: {led['sfx']} LED 한 줄", led["lines"] <= 1, json.dumps(led))
            check(f"{tag}: 상단 알약 2개 모두 한 줄 (두 줄 접힘 0)",
                  len(info["pills"]) == 2 and all(p["h"] <= p["fs"] * 2.4 for p in info["pills"])
                  and all(all(k["h"] <= p["fs"] * 1.8 for k in p["kids"]) for p in info["pills"]),
                  json.dumps(info["pills"], ensure_ascii=False))
            check(f"{tag}: 알약 둘이 같은 줄", len({p["top"] for p in info["pills"]}) == 1,
                  str([p["top"] for p in info["pills"]]))
            check(f"{tag}: 상단이 한 줄 (헤더 높이 {info['topH']}px)", info["topH"] <= 48, str(info["topH"]))
            check(f"{tag}: 가로 스크롤·넘침 없음",
                  info["docW"] <= info["vw"] + 1 and info["topRight"] <= info["vw"] + 1,
                  f"docW {info['docW']} / topRight {info['topRight']} / vw {info['vw']}")
            check(f"{tag}: 캐비닛 9:14 비율", all(abs(c["w"] / c["h"] - 9 / 14) < 0.03 for c in (info["cabR"], info["cabB"])),
                  json.dumps([info["cabR"], info["cabB"]]))
            check(f"{tag}: 캐비닛이 화면 안",
                  info["cabR"]["x"] >= 0 and info["cabB"]["right"] <= info["vw"] and info["cabB"]["bottom"] <= info["vh"],
                  json.dumps([info["cabR"], info["cabB"]]))
            check(f"{tag}: 떠 있는 알약이 화면 안",
                  info["floatBox"]["right"] <= info["vw"] and info["floatBox"]["bottom"] <= info["vh"],
                  json.dumps(info["floatBox"]))
            check(f"{tag}: 떠 있는 알약이 캐비닛을 가리지 않음",
                  info["floatBox"]["x"] >= info["cabB"]["right"], json.dumps({"float": info["floatBox"], "cabB": info["cabB"]}))
            if w == 850:
                page.screenshot(path=SHOT_LANDSCAPE)
            check(f"{tag}: JS 오류 0건", not errs, "; ".join(errs[:2]))
            page.evaluate("() => SK.stopGame()")
            page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            ctx.close()

        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, ok, d in results if not ok]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_RHYTHM, SHOT_LANDSCAPE, SHOT_ALLMODES)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
