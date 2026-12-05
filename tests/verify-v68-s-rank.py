#!/usr/bin/env python3
"""SMART KICKER v68 — 🎺 S 등급 빵빠레 조건 수정 + 🅱 등급 표시(네모 없이·등급별 색·잔상)
------------------------------------------------
① 제보: "엇 에스떴는데 빵빠레안나오네?" — 2인 리듬 발차기에서 홍코너가 S(98.65%)로
   살아남고 청코너만 FAIL(C)이었는데, 예전 코드가 anyFail 하나로 팡파르·금빛 폭죽을
   통째로 껐습니다. 이제 코너마다 따로 봅니다(살아남은 코너가 S 면 반드시 축하).
② 요청: 등급 네모칸을 없애고 영어 글자(S·A·B·C·D)만 큼직하게, 등급별 색을 다르게,
   박히는 순간 잔상(메아리)이 남게.

1) 문법(esprima) · 버전(v68) · sw.js 캐시 · 소스 규칙(per-corner S 판정 · 등급 색/잔상)
2) 게임 규칙 단위 테스트 (tests/index.html)
3) ⭐ 핵심: 2인 — 홍 S · 청 FAIL → Sfx.fanfare() 1회 + 홍코너에만 금빛 폭죽
4) 🎨 등급 표시 — 네모 없음 · 영어 글자 단독 · 등급별 색 · 잔상 메아리 · 캡처
5) 1인 S → 팡파르 + 폭죽 / 6) 1인 FAIL → 없음
7) 2인 둘 다 S → 팡파르 1회 + 양쪽 폭죽 / 8) 2인 둘 다 FAIL → 없음
9) 2인 한 명만 생존했지만 S 가 아니면 → 없음
10) 빔프로젝터 1280x720 · JS 오류 0건 · 테스트 방 정리
11) 캡처: downloads/smart-kicker-v68-s-survive.png · smart-kicker-v68-rhythm-result.png ·
          smart-kicker-v68-grade-afterimage.png · smart-kicker-v68-s-survive-1280x720.png

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v68-s-rank.py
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
PORT = 8868
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9868"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_MAIN = os.path.join(SHOTS, "smart-kicker-v68-s-survive.png")
SHOT_RESULT = os.path.join(SHOTS, "smart-kicker-v68-rhythm-result.png")
SHOT_GHOST = os.path.join(SHOTS, "smart-kicker-v68-grade-afterimage.png")
SHOT_PROJ = os.path.join(SHOTS, "smart-kicker-v68-s-survive-1280x720.png")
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
    section("1. 문법 · 버전(v68) · 서비스워커 · S 판정/등급 표시 소스 규칙")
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

    check("sw.js CACHE = smartkick-v68", "'smartkick-v68'" in sw, sw.splitlines()[3])
    check("sw.js js ?v=68", all(f"./js/{n}.js?v=68" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.68", "Patch 1.0.68" in idx)
    check("sensor.html Patch 1.0.68", "Patch 1.0.68" in sen)
    check("index.html js ?v=68", all(f"js/{n}.js?v=68" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html js ?v=68", all(f"js/{n}.js?v=68" in sen for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("rhythm-maker.html owner-gate ?v=68", "js/owner-gate.js?v=68" in mk)
    check("v67 흔적이 남지 않음", "1.0.67" not in idx and "1.0.67" not in sen and
          "smartkick-v67" not in sw and "?v=67" not in idx and "?v=67" not in sw)

    # ⭐ v68 규칙 — 코너마다 따로 보는 S 판정, anyFail 로 통째로 끄던 옛 조건 제거
    check("rhythmSCols 헬퍼 있음", "function rhythmSCols(result, cols)" in idx)
    check("옛 anyFail 팡파르 차단 조건 제거", "best === 'S' && !(R.result && R.result.anyFail)" not in idx)
    check("등급 순간 살아남은 S 코너를 축하", "var sCols = rhythmSCols(R.result || result, cols);" in idx and
          "sCols.forEach(function (c) { rhythmCelebrateS(c.col); })" in idx)
    check("연출 없는 대비 경로도 S 코너 확인", "if (rhythmSCols(result).length) { try { Sfx.fanfare(); } catch (e) {} }" in idx)
    check("아웃된 코너는 축하 대상에서 제외", "if (!key || result[key + 'Failed']) return;" in idx)

    # 🎨 등급 표시 — 네모 없이 · 영어 글자 단독 · 등급별 색 · 잔상
    check("등급 네모 제거(배경/테두리/그림자 없음)", "background:transparent !important; border:0 !important; box-shadow:none !important;" in idx)
    check("등급 글자 큼직·기울임·900", "font-size:clamp(72px,8.2vw,120px)" in idx and "font-style:italic; font-weight:900" in idx)
    check("등급 글자 외곽선(어두운 테두리)", "-webkit-text-stroke:4px rgba(7,8,14,.95)" in idx and "paint-order:stroke fill" in idx)
    for code, hexv in (("S", "#fde047"), ("A", "#4ade80"), ("B", "#60a5fa"), ("C", "#fb923c"), ("D", "#f87171")):
        check(f"등급 색 g-{code} = {hexv}", f".rr-grade.g-{code}{{--gc:{hexv};" in idx)
    check("잔상 메아리 의사요소(content:attr(data-g))", "content:attr(data-g)" in idx)
    check("잔상 애니메이션 rrGradeGhost(2겹)", "@keyframes rrGradeGhost{" in idx and "@keyframes rrGradeGhost2{" in idx and
          ".rr-grade.slam::after{animation:rrGradeGhost" in idx and ".rr-grade.slam::before{animation:rrGradeGhost2" in idx)
    check("등급 글자에 data-g 속성", "data-g=\"' + rank.code + '" in idx)
    check("등급 설명 문구(span)는 숨김", ".rr-rank span{display:none}" in idx)
    check("연출 후 slam 을 떼어 스크롤 영역 복구", "rhythmRevealLater(function () { grade.classList.remove('slam'); }, 640);" in idx)


# ---------------------------------------------------------------- 헬퍼 (페이지 안)
HELPERS = r"""
window.__planned = {};
window.__hitTimers = [];
window.clearHits = function () { window.__hitTimers.forEach(function (id) { clearTimeout(id); }); window.__hitTimers = []; };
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
window.box = function (sel) {
  var e = document.querySelector(sel);
  if (!e) return null;
  var r = e.getBoundingClientRect();
  return { x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2),
           w: Math.round(r.width), h: Math.round(r.height),
           left: Math.round(r.left), top: Math.round(r.top), right: Math.round(r.right), bottom: Math.round(r.bottom) };
};
/* 곡의 모든 노트에 맞춰 팀별로 찹니다. skip = { 인덱스: true } 는 일부러 놓칩니다.
 * skipByTeam = { red: {…}, blue: {…} } 를 주면 팀마다 다른 노트를 놓칩니다. */
window.schedHits = function (teams, skip, skipByTeam) {
  var run = SK.App.run;
  if (!run) return 0;
  var ch = SK.rhythm.chart();
  var skipMap = skip || {};
  var byTeam = skipByTeam || {};
  var n = 0;
  ch.notes.forEach(function (note, i) {
    var dt = run.startAt + note - SK.now();
    if (dt < -1200) return;
    teams.forEach(function (tm) {
      var m = byTeam[tm] || skipMap;
      if (m[i]) return;
      window.__hitTimers.push(setTimeout(function () { try { SK.testHit(tm); } catch (e) {} }, Math.max(0, run.startAt + note - SK.now())));
      n++;
    });
  });
  return n;
};
/* 팡파르·등급 쾅 호출을 세는 계측기 (음소거와 무관하게 '호출' 자체를 셉니다) */
window.armSfx = function () {
  window.__sf = window.__sf || { fanfare: 0, slam: [], args: [] };
  if (!window.__sfWrapped) {
    var fa = Sfx.fanfare, sl = Sfx.revealSlam;
    Sfx.fanfare = function () {
      window.__sf.fanfare++;
      window.__sf.args.push(Array.prototype.slice.call(arguments));
      return fa.apply(Sfx, arguments);
    };
    Sfx.revealSlam = function (g) { window.__sf.slam.push(g); return sl.apply(Sfx, arguments); };
    window.__sfWrapped = true;
  }
  window.__sf.fanfare = 0; window.__sf.slam = []; window.__sf.args = [];
  return true;
};
/* 홍·청 결과 칸의 금빛 폭죽 조각 수 · s-burst 클래스 */
window.bursts = function () {
  var out = {};
  ['Red', 'Blue'].forEach(function (s) {
    var col = document.querySelector('#rrCol' + s);
    out[s] = {
      n: col ? col.querySelectorAll('.rr-burst i').length : -1,
      sBurst: !!(col && col.classList.contains('s-burst')),
      grade: (function () { var g = document.querySelector('#rrRank' + s + ' .rr-grade'); return g ? g.textContent : ''; })(),
      failed: !!(col && col.classList.contains('failed')),
      shown: !!(col && col.style.display !== 'none')
    };
  });
  return out;
};
/* 🎨 등급 글자 모양 — 네모 없음 · 색 · 잔상 */
window.gradeLook = function (team) {
  var g = document.querySelector('#rrRank' + team + ' .rr-grade');
  if (!g) return null;
  var cs = getComputedStyle(g);
  var gh = getComputedStyle(g, '::after');
  var gh2 = getComputedStyle(g, '::before');
  var r = g.getBoundingClientRect();
  var card = document.querySelector('#rrCol' + team).getBoundingClientRect();
  var span = document.querySelector('#rrRank' + team + ' span');
  return {
    text: g.textContent.trim(), dataG: g.getAttribute('data-g'),
    bg: cs.backgroundColor, border: cs.borderTopWidth + ' ' + cs.borderTopStyle, shadow: cs.boxShadow,
    radius: cs.borderRadius, w: Math.round(r.width), h: Math.round(r.height),
    fs: parseFloat(cs.fontSize), fw: cs.fontWeight, italic: cs.fontStyle,
    color: cs.color, stroke: parseFloat(cs.webkitTextStrokeWidth),
    cardBottom: Math.round(card.bottom), top: Math.round(r.top), bottom: Math.round(r.bottom),
    spanDisplay: span ? getComputedStyle(span).display : '',
    ghostContent: gh.content, ghostAnim: gh.animationName, ghostOpacity: parseFloat(gh.opacity),
    ghost2Anim: gh2.animationName, slam: g.classList.contains('slam')
  };
};
"""


def open_page(browser, w, h):
    ctx = browser.new_context(viewport={"width": w, "height": h}, reduced_motion="no-preference")
    ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}');localStorage.removeItem('sk_settings_v1');}}catch(e){{}}")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
    page.wait_for_function("() => window.SK && SK.App", timeout=20000)
    page.evaluate(HELPERS)
    page.wait_for_timeout(450)
    return ctx, page, errs


def wait_running(page, timeout=15000):
    page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running' && SK.App.run.mode === 'rhythm'",
                           timeout=timeout)


def reset_round(page):
    page.evaluate("() => { try { clearHits(); } catch (e) {} }")
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(250)
    page.evaluate("() => armSfx()")


def wait_reveal_done(page, timeout=12000):
    page.wait_for_function("() => SK.rhythm.reveal.state().done === true", timeout=timeout)


def reveal_result(page):
    res = page.evaluate("() => SK.rhythm.lastResult()")
    sf = page.evaluate("() => ({ n: window.__sf.fanfare, args: window.__sf.args, slam: window.__sf.slam })")
    bs = page.evaluate("() => bursts()")
    st = page.evaluate("() => SK.rhythm.reveal.state()")
    return res, sf, bs, st


def brief(res):
    if not res:
        return "결과 없음"
    return json.dumps({k: res.get(k) for k in ("solo", "winner", "tie", "redFailed", "blueFailed", "anyFail")},
                      ensure_ascii=False) + f" · 점수 {res['red']['score']}:{res['blue']['score']}" + \
        f" · 정확도 {res['red']['accuracy']}%/{res['blue']['accuracy']}%"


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
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=60000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:260])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 640개 이상", summ and summ["total"] >= 640, str(summ and summ["total"]))
        tctx.close()

        ctx, page, errs = open_page(browser, 1600, 900)
        page.evaluate("() => { try { Sfx.setEnabled(true); Sfx.unlock(); } catch (e) {} }")
        page.wait_for_timeout(400)

        # ------------------------------------------------ 3. ⭐ 홍 S · 청 FAIL
        section("3. ⭐ 2인 — 홍코너 S · 청코너 FAIL 이어도 팡파르 + 금빛 폭죽")
        reset_round(page)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        # 홍코너는 모든 노트를 차고, 청코너는 4개마다 한 번씩 놓쳐 5미스로 아웃(정확도 75% → C)
        page.evaluate("() => schedHits(['red', 'blue'], {}, { blue: {3: true, 7: true, 11: true, 15: true, 19: true, 23: true, 27: true} })")
        page.wait_for_function("() => { var l = SK.rhythm.life.state(); return l && l.blue.failed; }", timeout=30000)
        page.wait_for_timeout(500)
        mid = page.evaluate("() => { var l = SK.rhythm.life.state(); return { red: { miss: l.red.miss, failed: l.red.failed }, blue: { miss: l.blue.miss, failed: l.blue.failed }, phase: l.phase }; }")
        print("   · 아웃 시점: " + json.dumps(mid, ensure_ascii=False))
        check("청코너만 FAIL(5미스) · 홍코너는 살아 있음", mid["blue"]["failed"] and not mid["red"]["failed"], json.dumps(mid))
        check("한 명 아웃돼도 경기는 계속(연출 전 running)", mid["phase"] == "running", mid["phase"])

        page.evaluate("() => SK.rhythm.finish()")
        wait_reveal_done(page)
        res3, sf3, bs3, st3 = reveal_result(page)
        print("   · 결과: " + brief(res3))
        print("   · 등급: 홍 " + bs3["Red"]["grade"] + " · 청 " + bs3["Blue"]["grade"] +
              " · 팡파르 " + str(sf3["n"]) + "회 · 폭죽 " + str(bs3["Red"]["n"]) + "/" + str(bs3["Blue"]["n"]))
        check("홍코너 살아남아 승리 · 청코너만 FAIL", res3["winner"] == "red" and res3["blueFailed"] and not res3["redFailed"],
              brief(res3))
        check("홍코너 정확도가 S(98% 이상)", res3["red"]["accuracy"] >= 98 and bs3["Red"]["grade"] == "S",
              json.dumps([res3["red"]["accuracy"], bs3["Red"]["grade"]]))
        check("청코너 등급은 C", bs3["Blue"]["grade"] == "C", bs3["Blue"]["grade"])
        check("⭐ 살아남은 홍코너 S → Sfx.fanfare() 1회", sf3["n"] == 1, str(sf3["n"]))
        check("⭐ 홍코너 칸에 금빛 폭죽이 터짐(조각 20개 이상)", bs3["Red"]["n"] >= 20, str(bs3["Red"]["n"]))
        check("홍코너 칸에 s-burst 효과 클래스", bs3["Red"]["sBurst"], json.dumps(bs3["Red"], ensure_ascii=False))
        check("FAIL 한 청코너에는 폭죽 없음", bs3["Blue"]["n"] == 0 and not bs3["Blue"]["sBurst"],
              json.dumps(bs3["Blue"], ensure_ascii=False))
        check("결과 칸 표시도 맞음(홍 승리·청 FAIL)", bs3["Red"]["failed"] is False and bs3["Blue"]["failed"] is True)
        check("연출이 끝까지 진행(done)", st3["done"], json.dumps({k: st3[k] for k in ("done", "step")}))
        page.wait_for_timeout(380)      # '쾅' 박힌 글자가 제자리에 앉고 폭죽이 터지는 순간
        page.screenshot(path=SHOT_MAIN)
        check("핵심 캡처 저장(smart-kicker-v68-s-survive.png)", os.path.exists(SHOT_MAIN))

        # ------------------------------------------- 4. 🎨 등급 표시 (네모·색·잔상)
        section("4. 🎨 등급 표시 — 네모 없이 영어 글자만 · 등급별 색 · 잔상 메아리")
        page.wait_for_timeout(900)      # 박히는 연출·잔상이 끝난 뒤의 모양을 잽니다
        look_s = page.evaluate("() => gradeLook('Red')")
        look_c = page.evaluate("() => gradeLook('Blue')")
        print("   · 홍 S: " + json.dumps(look_s, ensure_ascii=False))
        print("   · 청 C: " + json.dumps({k: look_c[k] for k in ("text", "color", "fs", "bg", "border", "shadow")}, ensure_ascii=False))
        check("등급 글자만 단독으로(S)", look_s["text"] == "S" and look_s["dataG"] == "S", json.dumps([look_s["text"], look_s["dataG"]]))
        check("등급 설명 문구(span)는 숨김", look_s["spanDisplay"] == "none", look_s["spanDisplay"])
        check("네모 없음: 배경 투명", look_s["bg"] in ("rgba(0, 0, 0, 0)", "transparent"), look_s["bg"])
        check("네모 없음: 테두리 0", look_s["border"].split()[0] in ("0px", "0"), look_s["border"])
        check("네모 없음: 그림자 없음 · 모서리 둥글기 0", look_s["shadow"] == "none" and look_s["radius"] in ("0px", "0px 0px"), json.dumps([look_s["shadow"], look_s["radius"]]))
        check("글자가 세로로 긴 영어 한 글자(정사각형 아님)", look_s["w"] < look_s["h"] * 0.95, json.dumps([look_s["w"], look_s["h"]]))
        check("큼직한 글씨(100px 이상)·굵게·기울임", look_s["fs"] >= 100 and int(look_s["fw"]) >= 900 and look_s["italic"] == "italic",
              json.dumps([look_s["fs"], look_s["fw"], look_s["italic"]]))
        check("어두운 외곽선으로 또렷함", look_s["stroke"] >= 3, str(look_s["stroke"]))
        check("S 등급 금빛(#fde047)", look_c is not None and look_s["color"] == "rgb(253, 224, 71)", look_s["color"])
        check("C 등급 주황(#fb923c)", look_c["color"] == "rgb(251, 146, 60)", look_c["color"])
        check("등급이 카드 아래 테두리에 반쯤 걸침", look_s["top"] < look_s["cardBottom"] < look_s["bottom"],
              json.dumps({k: look_s[k] for k in ("top", "cardBottom", "bottom")}))
        check("잔상 의사요소에 같은 등급 글자(S)", look_s["ghostContent"] in ('"S"', 'S'), look_s["ghostContent"])

        # 잔상이 실제로 터지는지 — 연출을 다시 돌려 등급이 박히는 순간을 잡습니다
        page.evaluate("() => armSfx()")
        page.evaluate("() => SK.rhythm.reveal.start()")
        page.wait_for_function("() => SK.rhythm.reveal.state().gradeOn === true", timeout=10000)
        ghost = page.evaluate("() => gradeLook('Red')")
        print("   · 박히는 순간: " + json.dumps({k: ghost[k] for k in ("slam", "ghostAnim", "ghost2Anim", "ghostOpacity")}, ensure_ascii=False))
        check("등급이 박히는 순간 slam 클래스", ghost["slam"], json.dumps(ghost["slam"]))
        check("잔상 애니메이션 2겹이 돎(rrGradeGhost·rrGradeGhost2)",
              ghost["ghostAnim"] == "rrGradeGhost" and ghost["ghost2Anim"] == "rrGradeGhost2",
              json.dumps([ghost["ghostAnim"], ghost["ghost2Anim"]]))
        check("잔상이 보이는 중(불투명도 0 초과)", ghost["ghostOpacity"] > 0.05, str(ghost["ghostOpacity"]))
        page.wait_for_timeout(120)
        page.screenshot(path=SHOT_GHOST)
        check("잔상 순간 캡처 저장(smart-kicker-v68-grade-afterimage.png)", os.path.exists(SHOT_GHOST))

        wait_reveal_done(page)
        page.wait_for_timeout(900)
        settled = page.evaluate("""() => {
          var res = document.querySelector('#rhythmResult');
          var g = document.querySelector('#rrRankRed .rr-grade');
          return { slam: g.classList.contains('slam'),
                   ghostOpacity: parseFloat(getComputedStyle(g, '::after').opacity),
                   scrollH: res.scrollHeight, clientH: res.clientHeight,
                   scrollW: res.scrollWidth, clientW: res.clientWidth };
        }""")
        print("   · 정착: " + json.dumps(settled))
        check("연출이 끝나면 slam 을 떼어 잔상이 자리를 차지하지 않음", not settled["slam"] and settled["ghostOpacity"] == 0,
              json.dumps([settled["slam"], settled["ghostOpacity"]]))
        check("정착 뒤 결과 화면 세로 스크롤이 생기지 않음", settled["scrollH"] <= settled["clientH"] + 12,
              json.dumps([settled["scrollH"], settled["clientH"]]))
        check("가로 넘침 없음", settled["scrollW"] <= settled["clientW"] + 1, json.dumps([settled["scrollW"], settled["clientW"]]))
        page.screenshot(path=SHOT_RESULT)
        check("결과 카드 캡처 저장(smart-kicker-v68-rhythm-result.png)", os.path.exists(SHOT_RESULT))

        # ---------------------------------------------------------- 5. 1인 S
        section("5. 1인 — 만점 S → 팡파르 + 금빛 폭죽")
        reset_round(page)
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false, track: 'basic', maxMiss: 0 })")
        wait_running(page)
        page.evaluate("() => schedHits(['red'], {})")
        page.wait_for_timeout(6000)
        page.evaluate("() => SK.rhythm.finish()")
        wait_reveal_done(page)
        res5, sf5, bs5, _ = reveal_result(page)
        print("   · 결과: " + brief(res5) + " · 홍 " + bs5["Red"]["grade"] + " · 팡파르 " + str(sf5["n"]) +
              "회 · 폭죽 " + str(bs5["Red"]["n"]))
        check("1인 S 등급", res5["red"]["accuracy"] >= 98 and bs5["Red"]["grade"] == "S",
              json.dumps([res5["red"]["accuracy"], bs5["Red"]["grade"]]))
        check("1인 S → 팡파르 1회", sf5["n"] == 1, str(sf5["n"]))
        check("1인 S → 금빛 폭죽 20개 이상", bs5["Red"]["n"] >= 20, str(bs5["Red"]["n"]))
        check("1인에서는 청코너 칸이 숨겨져 있음", bs5["Blue"]["shown"] is False)

        # ---------------------------------------------------------- 6. 1인 FAIL
        section("6. 1인 — FAIL → 팡파르·폭죽 없음")
        reset_round(page)
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'ended'", timeout=25000)
        wait_reveal_done(page)
        res6, sf6, bs6, _ = reveal_result(page)
        print("   · 결과: " + brief(res6) + " · 팡파르 " + str(sf6["n"]) + "회 · 폭죽 " + str(bs6["Red"]["n"]))
        check("1인 FAIL 결과", res6["redFailed"] and res6["winner"] == "none", brief(res6))
        check("1인 FAIL → 팡파르 없음", sf6["n"] == 0, str(sf6["n"]))
        check("1인 FAIL → 폭죽 없음", bs6["Red"]["n"] == 0 and not bs6["Red"]["sBurst"],
              json.dumps(bs6["Red"], ensure_ascii=False))
        look_d = page.evaluate("() => gradeLook('Red')")
        check("FAIL 등급도 네모 없이 글자만(D 색)", look_d["bg"] in ("rgba(0, 0, 0, 0)", "transparent") and
              look_d["shadow"] == "none" and look_d["color"] == "rgb(248, 113, 113)",
              json.dumps({k: look_d[k] for k in ("bg", "shadow", "color")}, ensure_ascii=False))

        # ---------------------------------------------------------- 7. 둘 다 S
        section("7. 2인 — 둘 다 살아남아 둘 다 S → 팡파르 1회 + 양쪽 폭죽")
        reset_round(page)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', maxMiss: 0 })")
        wait_running(page)
        page.evaluate("() => schedHits(['red', 'blue'], {})")
        page.wait_for_timeout(6000)
        page.evaluate("() => SK.rhythm.finish()")
        wait_reveal_done(page)
        res7, sf7, bs7, _ = reveal_result(page)
        print("   · 결과: " + brief(res7) + " · 등급 " + bs7["Red"]["grade"] + "/" + bs7["Blue"]["grade"] +
              " · 팡파르 " + str(sf7["n"]) + "회 · 폭죽 " + str(bs7["Red"]["n"]) + "/" + str(bs7["Blue"]["n"]))
        check("둘 다 S 등급", bs7["Red"]["grade"] == "S" and bs7["Blue"]["grade"] == "S",
              json.dumps([bs7["Red"]["grade"], bs7["Blue"]["grade"]]))
        check("2인 S → 팡파르는 한 번만", sf7["n"] == 1, str(sf7["n"]))
        check("2인 S → 홍·청 양쪽 모두 폭죽", bs7["Red"]["n"] >= 20 and bs7["Blue"]["n"] >= 20,
              json.dumps([bs7["Red"]["n"], bs7["Blue"]["n"]]))

        # ---------------------------------------------------------- 8. 둘 다 FAIL
        section("8. 2인 — 둘 다 FAIL → 팡파르·폭죽 없음")
        reset_round(page)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'ended'", timeout=25000)
        wait_reveal_done(page)
        res8, sf8, bs8, _ = reveal_result(page)
        print("   · 결과: " + brief(res8) + " · 팡파르 " + str(sf8["n"]) + "회")
        check("둘 다 FAIL 결과", res8["bothFail"] and res8["winner"] == "none", brief(res8))
        check("둘 다 FAIL → 팡파르 없음", sf8["n"] == 0, str(sf8["n"]))
        check("둘 다 FAIL → 폭죽 없음", bs8["Red"]["n"] == 0 and bs8["Blue"]["n"] == 0,
              json.dumps({"red": bs8["Red"]["n"], "blue": bs8["Blue"]["n"]}))

        # ------------------------------------- 9. 살아남았지만 S 가 아니면 없음
        section("9. 2인 — 한 명만 살아남았지만 그 코너가 S 가 아니면 → 팡파르·폭죽 없음")
        reset_round(page)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        # 홍코너는 아예 안 차서 5미스 아웃, 청코너는 두 번 놓쳐 살아남되 정확도는 S 아래
        page.evaluate("() => schedHits(['blue'], {1: true, 4: true})")
        page.wait_for_function("() => { var l = SK.rhythm.life.state(); return l && l.red.failed; }", timeout=30000)
        page.wait_for_timeout(300)
        page.evaluate("() => SK.rhythm.finish()")
        wait_reveal_done(page)
        res9, sf9, bs9, _ = reveal_result(page)
        print("   · 결과: " + brief(res9) + " · 등급 " + bs9["Red"]["grade"] + "/" + bs9["Blue"]["grade"] +
              " · 팡파르 " + str(sf9["n"]) + "회")
        check("홍 FAIL · 청이 살아남아 승리", res9["redFailed"] and not res9["blueFailed"] and res9["winner"] == "blue", brief(res9))
        check("살아남은 청코너 등급은 S 가 아님", bs9["Blue"]["grade"] != "S" and res9["blue"]["accuracy"] < 98,
              json.dumps([bs9["Blue"]["grade"], res9["blue"]["accuracy"]]))
        check("S 가 아니면 팡파르 없음", sf9["n"] == 0, str(sf9["n"]))
        check("S 가 아니면 폭죽도 없음", bs9["Red"]["n"] == 0 and bs9["Blue"]["n"] == 0,
              json.dumps({"red": bs9["Red"]["n"], "blue": bs9["Blue"]["n"]}))

        # ---------------------------------------- 10. 1280x720(빔프로젝터)
        section("10. 1280x720(빔프로젝터) — 결과 카드 · 등급 글자 · 금빛 폭죽")
        page.set_viewport_size({"width": 1280, "height": 720})
        page.wait_for_timeout(400)
        # 홍 S · 청 C 결과를 다시 띄웁니다 (3번 결과가 화면에 남아 있지 않으므로 새 판)
        reset_round(page)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        page.evaluate("() => schedHits(['red', 'blue'], {}, { blue: {3: true, 7: true, 11: true, 15: true, 19: true, 23: true, 27: true} })")
        page.wait_for_function("() => { var l = SK.rhythm.life.state(); return l && l.blue.failed; }", timeout=30000)
        page.wait_for_timeout(500)
        page.evaluate("() => SK.rhythm.finish()")
        wait_reveal_done(page)
        page.wait_for_timeout(900)
        proj = page.evaluate("""() => {
          var res = document.querySelector('#rhythmResult');
          var s = gradeLook('Red'), c = gradeLook('Blue');
          var rr = res.getBoundingClientRect();
          return { s: { grade: s.text, color: s.color, fs: s.fs, top: s.top, bottom: s.bottom, cardBottom: s.cardBottom, bg: s.bg, shadow: s.shadow },
                   c: { grade: c.text, color: c.color },
                   burst: document.querySelectorAll('#rrColRed .rr-burst i').length,
                   fanfare: window.__sf.fanfare,
                   scrollW: res.scrollWidth, clientW: res.clientWidth,
                   scrollH: res.scrollHeight, clientH: res.clientHeight,
                   cardTop: Math.round(rr.top), cardBottom: Math.round(rr.bottom), vh: innerHeight };
        }""")
        print("   · 1280x720: " + json.dumps(proj, ensure_ascii=False))
        check("1280x720: 홍 S · 청 C", proj["s"]["grade"] == "S" and proj["c"]["grade"] == "C",
              json.dumps([proj["s"]["grade"], proj["c"]["grade"]]))
        check("1280x720: 네모 없이 글자만(S 금빛·C 주황)", proj["s"]["bg"] in ("rgba(0, 0, 0, 0)", "transparent") and
              proj["s"]["shadow"] == "none" and proj["s"]["color"] == "rgb(253, 224, 71)" and proj["c"]["color"] == "rgb(251, 146, 60)",
              json.dumps(proj["s"], ensure_ascii=False))
        check("1280x720: 등급이 카드 아래 테두리에 걸침", proj["s"]["top"] < proj["s"]["cardBottom"] < proj["s"]["bottom"],
              json.dumps({k: proj["s"][k] for k in ("top", "cardBottom", "bottom")}))
        check("1280x720: S 팡파르 1회 · 금빛 폭죽", proj["fanfare"] == 1 and proj["burst"] >= 20,
              json.dumps([proj["fanfare"], proj["burst"]]))
        check("1280x720: 가로 넘침 없음", proj["scrollW"] <= proj["clientW"] + 1, json.dumps([proj["scrollW"], proj["clientW"]]))
        check("1280x720: 세로 스크롤 없음", proj["scrollH"] <= proj["clientH"] + 12, json.dumps([proj["scrollH"], proj["clientH"]]))
        check("1280x720: 결과 카드가 화면 안", proj["cardTop"] >= -2 and proj["cardBottom"] <= proj["vh"] + 2,
              json.dumps({k: proj[k] for k in ("cardTop", "cardBottom", "vh")}))
        page.screenshot(path=SHOT_PROJ)
        check("1280x720 캡처 저장", os.path.exists(SHOT_PROJ))
        page.set_viewport_size({"width": 1600, "height": 900})
        page.wait_for_timeout(300)

        # ---------------------------------------------------------- 마무리
        section("11. JS 오류 · 테스트 방 정리")
        check("JS 오류 0건", not errs, "; ".join(errs[:5]))
        has_db = page.evaluate("() => !!SK.App.db")
        page.evaluate("() => { try { clearHits(); } catch (e) {} }")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        if has_db:
            page.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
            page.wait_for_timeout(400)
            page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            page.wait_for_timeout(500)
            left = page.evaluate("() => SK.App.roomRef.once('value').then(function (s) { return s.val(); })") or {}
            check("테스트 방 정리", left.get("result") is None, str(left)[:160])
        ctx.close()
        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, ok, d in results if not ok]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_MAIN, SHOT_RESULT, SHOT_GHOST, SHOT_PROJ)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
