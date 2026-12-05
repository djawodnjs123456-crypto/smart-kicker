#!/usr/bin/env python3
"""SMART KICKER v66 — 🎵 곡 선택 스와이프 효과음 + 펌프식 결과 연출(순차 공개)
------------------------------------------------
1) 문법(esprima) · 버전(v66) · sw.js 캐시/에셋(audio/swipe.mp3) · 새 마크업/스타일
2) 게임 규칙 단위 테스트 (tests/index.html)
3) 💿 곡 선택 스와이프: audio/swipe.mp3 프리로드(디코딩) → ◀ ▶ · 키보드 ←→ · 좌우 드래그마다
   '위잉-칙!' 1회 → 음소거(Sfx.setEnabled(false))면 무음
4) 🎵 결과 연출: 결과 화면 직후 5줄이 숨은 채로 시작 → 220ms 간격으로 PERFECT → GOOD → MISS →
   최대 콤보 → 정확도 '탁!' → 최종 점수 0부터 result-roll.mp3 '또로로로롱~'(1.66초) → 등급 배지 '쾅!+팡파르'
   · 홍·청 두 코너 같은 박자로 동기 · 마지막에 실제 점수·등급(S~D) 표시
5) 정리: ↻ 다시 하기 · 🎵 곡 선택 · ← 메인으로 나가기를 연출 도중에 눌러도 타이머 0
6) 1인 모드 · 화면 맞춤(1600x900 · 1366x768 · 850x400 · 412x900) · JS 오류 0건 · 테스트 방 정리
7) 캡처: smart-kicker-v66-rhythm-result.png (연출 완료) · -reveal-mid.png (연출 중) · -mobile.png

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v66-reveal-swipe.py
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
PORT = 8866
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9866"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_RESULT = os.path.join(SHOTS, "smart-kicker-v66-rhythm-result.png")
SHOT_MID = os.path.join(SHOTS, "smart-kicker-v66-reveal-mid.png")
SHOT_SELECT = os.path.join(SHOTS, "smart-kicker-v66-song-select.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v66-result-mobile.png")
SHOT_LAND = os.path.join(SHOTS, "smart-kicker-v66-result-landscape.png")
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
    section("1. 문법 · 버전(v66) · 서비스워커 · 새 마크업/스타일")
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
    sfx = open(os.path.join(ROOT, "js/sfx.js"), encoding="utf-8").read()

    check("sw.js CACHE = smartkick-v66", "'smartkick-v66'" in sw, sw.splitlines()[3])
    check("sw.js js ?v=66", all(f"./js/{n}.js?v=66" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("sw.js ASSETS 에 ./audio/swipe.mp3", "'./audio/swipe.mp3'" in sw)
    check("sw.js ASSETS 에 ./audio/result-roll.mp3", "'./audio/result-roll.mp3'" in sw)
    check("index.html Patch 1.0.66", "Patch 1.0.66" in idx)
    check("sensor.html Patch 1.0.66", "Patch 1.0.66" in sen)
    check("index.html js/sfx.js?v=66", "js/sfx.js?v=66" in idx)
    check("sensor.html js/sfx.js?v=66", "js/sfx.js?v=66" in sen)
    check("rhythm-maker.html owner-gate ?v=66", "js/owner-gate.js?v=66" in mk)
    check("v65 배지가 남지 않음", "1.0.65" not in idx and "smartkick-v65" not in sw)

    swf = os.path.join(ROOT, "audio", "swipe.mp3")
    check("audio/swipe.mp3 파일 존재", os.path.exists(swf) and os.path.getsize(swf) > 2000,
          str(os.path.getsize(swf) if os.path.exists(swf) else "없음"))
    check("sfx.js SWIPE_URL", "SWIPE_URL = 'audio/swipe.mp3'" in sfx)
    check("sfx.js swipe() API", "swipe: function ()" in sfx and "playSwipeBuffer" in sfx)
    check("sfx.js 결과 연출 사운드(탁·롤·쾅)", all(k in sfx for k in ("revealTick: function", "revealSlam: function", "resultRoll: function")))
    check("sfx.js result-roll.mp3 프리로드", "ROLL_URL = 'audio/result-roll.mp3'" in sfx and "loadRoll" in sfx)
    rollf = os.path.join(ROOT, "audio", "result-roll.mp3")
    check("audio/result-roll.mp3 파일 존재", os.path.exists(rollf) and os.path.getsize(rollf) > 8000,
          str(os.path.getsize(rollf) if os.path.exists(rollf) else "없음"))

    # v66 마크업·스타일
    labels_rrow = re.findall(r'<span data-rrow="(\d)">', idx)
    values_rrow = re.findall(r'<b [^>]*data-rrow="(\d)"', idx)
    check("index.html 각 기록 줄 data-rrow 0~4 (홍·청 10쌍)",
          labels_rrow == ["0", "1", "2", "3", "4"] * 2 and values_rrow == ["0", "1", "2", "3", "4"] * 2,
          f"{labels_rrow} / {values_rrow}")
    check("index.html 순차 공개 클래스 규칙", ".rhythm-result.revealing [data-rrow]" in idx)
    check("index.html 등급 슬램 키프레임", "@keyframes rrGradeSlam" in idx and "scale(2.5)" in idx)
    check("index.html 등급 셰이크 키프레임", "@keyframes rrColShake" in idx)
    check("index.html 결과 연출 타이머(1140·1680)", "SCORE_AT: 1140" in idx and "GRADE_AT: 1680" in idx)
    check("index.html 다시 하기·정지에서 연출 정리", idx.count("clearRhythmReveal()") >= 4,
          str(idx.count("clearRhythmReveal()")))
    check("index.html 곡 넘김에서 Sfx.swipe", "try { Sfx.swipe(); } catch (e) {}" in idx)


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
window.resultBoxes = function () {
  var res = document.querySelector('#rhythmResult');
  var vw = window.innerWidth, vh = window.innerHeight;
  function box(sel) {
    var e = document.querySelector(sel);
    if (!e) return null;
    var r = e.getBoundingClientRect();
    return { left: Math.round(r.left), top: Math.round(r.top), right: Math.round(r.right),
             bottom: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) };
  }
  return {
    vw: vw, vh: vh,
    docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight,
    resScrollW: res.scrollWidth, resClientW: res.clientWidth,
    resScrollH: res.scrollHeight, resClientH: res.clientHeight,
    title: box('#rrTitle'), cols: box('.rr-cols'), red: box('#rrColRed'),
    score: box('#rrScoreRed'), grade: box('#rrRankRed .rr-grade')
  };
};
window.coverLoaded = function (sel) {
  var img = document.querySelector(sel);
  return !!(img && img.complete && img.naturalWidth > 0);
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


def rv(page):
    return page.evaluate("() => SK.rhythm.reveal.state()")


def finish_and_sample(page, wait_ms=2700):
    """연출 사운드 호출을 기록하고, 결과가 뜨는 순간부터 25ms 간격으로 상태를 모읍니다."""
    page.evaluate("""() => {
      window.__sfx = { tick: [], roll: [], slam: [], fanfare: [], speak: [] };
      var t = Sfx.revealTick, s = Sfx.revealSlam, f = Sfx.fanfare, rr = Sfx.resultRoll, sp = Sfx.speak;
      Sfx.speak = function (text) { window.__sfx.speak.push({ t: Math.round(performance.now() - window.__rvT0), text: String(text || '').slice(0, 40) }); return sp.apply(Sfx, arguments); };
      Sfx.revealTick = function (k) { window.__sfx.tick.push(k); return t.apply(Sfx, arguments); };
      Sfx.resultRoll = function () { window.__sfx.roll.push(Math.round(performance.now() - window.__rvT0)); return rr.apply(Sfx, arguments); };
      Sfx.revealSlam = function (g) { window.__sfx.slam = window.__sfx.slam || []; window.__sfx.slam.push(g); return s.apply(Sfx, arguments); };
      Sfx.fanfare = function () { window.__sfx.fanfare.push(Math.round(performance.now() - window.__rvT0)); return f.apply(Sfx, arguments); };
      window.__rv = []; window.__rvT0 = performance.now();
      window.__rvTimer = setInterval(function () {
        var st = SK.rhythm.reveal.state();
        window.__rv.push({ t: Math.round(performance.now() - window.__rvT0),
          rowOn: st.rowOn, blueOn: st.blueOn, finalOn: st.finalOn, blueFinalOn: st.blueFinalOn,
          gradeOn: st.gradeOn, slam: st.slam, score: st.score, blue: st.blueScore, done: st.done });
      }, 25);
      SK.rhythm.finish();
    }""")
    page.wait_for_timeout(wait_ms)
    page.evaluate("() => clearInterval(window.__rvTimer)")
    return page.evaluate("() => window.__rv"), page.evaluate("() => window.__sfx")


def first_true(samples, key, idx=None):
    for s in samples:
        v = s[key]
        if idx is not None:
            if isinstance(v, list) and len(v) > idx and v[idx]:
                return s["t"]
        elif v:
            return s["t"]
    return None


def num(txt):
    try:
        return int(str(txt).replace(",", ""))
    except Exception:
        return None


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
        check("단위 테스트 620개 이상", summ and summ["total"] >= 620, str(summ and summ["total"]))
        tctx.close()

        ctx, page, errs = open_page(browser, 1600, 900)

        # ---------------------------------------------------------- 3. 스와이프
        section("3. 💿 곡 선택 스와이프 효과음 (audio/swipe.mp3)")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("() => SK.rhythm.select.open()")
        page.wait_for_timeout(500)
        page.evaluate("""() => {
          window.__sw = { calls: 0, ret: [] };
          var orig = Sfx.swipe;
          Sfx.swipe = function () { var r = orig.apply(Sfx, arguments); window.__sw.calls++; window.__sw.ret.push(!!r); return r; };
          try { Sfx.unlock(); } catch (e) {}
        }""")
        page.wait_for_timeout(900)   # mp3 fetch + decode
        info = page.evaluate("() => Sfx.swipeInfo()")
        print("   · swipe 프리로드: " + json.dumps(info))
        check("swipe.mp3 디코딩 완료(프리로드)", info["ready"], json.dumps(info))
        check("swipe.mp3 길이가 소리로 재생될 만큼(>120ms)", info["dur"] > 120, str(info["dur"]))
        snd = page.evaluate("() => (typeof Sfx.swipe === 'function' && Sfx.isEnabled())")
        check("사운드 ON 상태에서 Sfx.swipe 사용 가능", snd)

        # ◀ (이전 곡)
        before = page.evaluate("() => ({ id: SK.rhythm.select.state().id, calls: window.__sw.calls })")
        page.click("#rselPrev")
        page.wait_for_timeout(260)
        after = page.evaluate("() => ({ id: SK.rhythm.select.state().id, calls: window.__sw.calls, ret: window.__sw.ret.slice(-1) })")
        print("   · ◀: " + json.dumps([before, after], ensure_ascii=False))
        check("◀ 로 곡이 바뀜", after["id"] != before["id"], json.dumps([before, after]))
        check("◀ 에서 swipe 효과음 1회", after["calls"] == before["calls"] + 1, json.dumps([before, after]))
        check("◀ 효과음이 실제로 재생됨(True)", after["ret"] == [True], str(after["ret"]))

        # ▶ (다음 곡)
        page.click("#rselNext")
        page.wait_for_timeout(260)
        after2 = page.evaluate("() => ({ id: SK.rhythm.select.state().id, calls: window.__sw.calls })")
        check("▶ 로 곡이 바뀌고 효과음 1회", after2["id"] == before["id"] and after2["calls"] == before["calls"] + 2,
              json.dumps(after2, ensure_ascii=False))

        # 키보드 ←→
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(240)
        k1 = page.evaluate("() => ({ id: SK.rhythm.select.state().id, calls: window.__sw.calls })")
        check("키보드 → 로 곡이 바뀌고 효과음 1회", k1["id"] != after2["id"] and k1["calls"] == after2["calls"] + 1,
              json.dumps(k1, ensure_ascii=False))
        page.keyboard.press("ArrowLeft")
        page.wait_for_timeout(240)
        k2 = page.evaluate("() => ({ id: SK.rhythm.select.state().id, calls: window.__sw.calls })")
        check("키보드 ← 로 곡이 되돌아오고 효과음 1회", k2["id"] == after2["id"] and k2["calls"] == k1["calls"] + 1,
              json.dumps(k2, ensure_ascii=False))

        # 좌우 드래그(터치 스와이프와 같은 pointer 경로)
        fb = page.evaluate("() => tapBox('#rselFrame')")
        print("   · 드래그 영역: " + json.dumps(fb))
        x0 = fb["left"] + int(fb["w"] * 0.30)
        x1 = fb["left"] + int(fb["w"] * 0.06)
        page.mouse.move(x0, fb["y"])
        page.mouse.down()
        page.mouse.move(x1, fb["y"], steps=8)
        page.mouse.up()
        page.wait_for_timeout(260)
        dr = page.evaluate("() => ({ id: SK.rhythm.select.state().id, calls: window.__sw.calls })")
        check("좌우 드래그로 곡이 바뀌고 효과음 1회", dr["id"] != k2["id"] and dr["calls"] == k2["calls"] + 1,
              json.dumps(dr, ensure_ascii=False))

        # 연달아 8번 넘겨도 오류 없이 8회 (0ms 프리로드 · 보이스 4개 제한)
        page.evaluate("""() => { window.__sw.calls = 0; for (var i = 0; i < 8; i++) SK.rhythm.select.step(1); }""")
        page.wait_for_timeout(320)
        rapid = page.evaluate("() => ({ calls: window.__sw.calls, info: Sfx.swipeInfo(), ids: SK.rhythm.select.state().id })")
        print("   · 연속 8번: " + json.dumps(rapid))
        check("연속 8번 넘김 → 효과음 8회", rapid["calls"] == 8, str(rapid["calls"]))
        check("연속 넘김에도 보이스 4개 이하", rapid["info"]["voices"] <= 4, json.dumps(rapid["info"]))
        page.screenshot(path=SHOT_SELECT)

        # 음소거
        mute = page.evaluate("""() => {
          Sfx.setEnabled(false);
          window.__sw.calls = 0;
          var r = Sfx.swipe();
          return { ret: r, calls: window.__sw.calls, enabled: Sfx.isEnabled() };
        }""")
        page.wait_for_timeout(150)
        page.evaluate("() => Sfx.setEnabled(true)")
        print("   · 음소거: " + json.dumps(mute))
        check("음소거 상태에서 swipe 는 소리를 내지 않음(false)", mute["ret"] is False, json.dumps(mute))
        check("음소거 해제 후 다시 ON", page.evaluate("() => Sfx.isEnabled()"))

        # ---------------------------------------------------------- 4. 결과 연출
        section("4. 🎵 결과 연출 — 위에서부터 한 줄씩 · 점수 롤 · 등급 쾅!")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("() => SK.rhythm.start({ immediate: true, select: false, track: 'basic' })")
        wait_running(page, "rhythm")
        planned = page.evaluate("""() => {
          var run = SK.App.run; if (!run) return 0;
          var ch = SK.rhythm.chart();
          var song = SK.now() - run.startAt;
          var up = ch.notes.filter(function (n) { return n > song + 150; }).slice(0, 14);
          up.forEach(function (n, i) {
            if (i % 4 === 3) return;                        /* 하나씩 남겨 MISS */
            var late = (i % 5 === 2) ? 220 : 0;             /* 일부는 늦게 → GOOD */
            setTimeout(function () { try { SK.testHit('red'); } catch (e) {} },
              Math.max(0, run.startAt + n - SK.now() + late));
            setTimeout(function () { try { SK.testHit('blue'); } catch (e) {} },
              Math.max(0, run.startAt + n - SK.now() + (i % 3 === 1 ? 260 : 0)));
          });
          return up.length;
        }""")
        print("   · 결과용 타격 예약:", planned)
        page.wait_for_timeout(4200)
        samples, sfx = finish_and_sample(page, 2700)
        print("   · 샘플 수:", len(samples), "· 첫 샘플:", json.dumps(samples[0], ensure_ascii=False) if samples else "없음")
        check("결과 직후 상태를 25ms 간격으로 기록", len(samples) > 80, str(len(samples)))
        check("처음에는 모든 줄이 숨김(대기)", samples and not any(samples[0]["rowOn"]) and not samples[0]["finalOn"] and not samples[0]["gradeOn"],
              json.dumps(samples[0], ensure_ascii=False) if samples else "없음")
        check("처음 최종 점수는 0", samples and samples[0]["score"] == "0", samples[0]["score"] if samples else "없음")
        check("첫 줄도 바로 보이지 않음(0ms 아님)", samples and not samples[0]["rowOn"][0], json.dumps(samples[0], ensure_ascii=False) if samples else "없음")

        times = [first_true(samples, "rowOn", k) for k in range(5)]
        expected = [220, 440, 660, 880, 1100]
        print("   · 줄별 등장 시각:", times, "· 기대:", expected)
        check("5줄 모두 등장", all(t is not None for t in times), str(times))
        if all(t is not None for t in times):
            check("줄이 위에서 아래로 순서대로", all(times[i] < times[i + 1] for i in range(4)), str(times))
            check("줄 간격 ≈ 220ms(140~300ms)", all(140 <= times[i + 1] - times[i] <= 300 for i in range(4)), str(times))
            check("첫 줄 ≈ 220ms(90~380ms)", 90 <= times[0] <= 380, str(times[0]))
            check("마지막 줄 ≈ 1100ms(950~1320ms)", 950 <= times[4] <= 1320, str(times[4]))
        t_final = first_true(samples, "finalOn")
        t_grade = first_true(samples, "gradeOn")
        print("   · 최종 점수 칸:", t_final, "· 등급 배지:", t_grade)
        check("최종 점수 칸이 5줄 뒤 ≈1140ms", t_final is not None and 1000 <= t_final <= 1340, str(t_final))
        check("등급 배지가 맨 마지막 ≈1680ms", t_grade is not None and 1520 <= t_grade <= 1920, str(t_grade))
        check("연출 전체가 1.5~1.95초 안에 끝남", t_grade is not None and t_grade <= 1950, str(t_grade))
        check("최종 점수 칸이 마지막 기록 줄보다 뒤", t_final is not None and times[4] is not None and t_final >= times[4] - 60,
              f"{t_final} / {times[4]}")

        # 점수 롤: 0 → 실제 점수
        st = rv(page)
        final_score = st["scoreFinal"] or 0
        scores = [num(s["score"]) for s in samples if num(s["score"]) is not None]
        mids = [v for v in scores if 0 < v < final_score]
        print("   · 점수 롤: final =", final_score, "· 중간값", len(set(mids)), "개 · 끝값", scores[-1] if scores else None)
        check("최종 점수가 0보다 큼(연출 확인 가능)", final_score > 0, str(final_score))
        check("점수가 0부터 굴러 올라감(중간값 5가지 이상)", len(set(mids)) >= 5, str(sorted(set(mids))[:12]))
        check("연출 뒤 화면 점수 = 실제 점수", num(st["score"]) == final_score and st["score"] == f"{final_score:,}",
              f"{st['score']} / {final_score}")

        # 등급
        col_grade = page.evaluate("() => document.querySelector('#rrRankRed .rr-grade').textContent")
        acc = page.evaluate("() => (SK.App.lastRhythmResult || {}).red ? SK.App.lastRhythmResult.red.accuracy : -1")
        expect_grade = page.evaluate(f"() => GameCore.rhythmRank({acc}).code")
        print("   · 등급:", col_grade, "· 정확도", acc, "· 기대", expect_grade)
        check("등급 배지가 S~D", col_grade in list("SABCD"), col_grade)
        check("등급이 정확도와 맞음", col_grade == expect_grade, f"{col_grade} != {expect_grade}")
        check("등급 배지 슬램 애니메이션(slam)", st["slam"], json.dumps(st, ensure_ascii=False))
        check("등급 칸·열 glow(grade-on)", st["gradeOnClass"], json.dumps({k: st[k] for k in ("gradeOnClass", "gradeOn")}, ensure_ascii=False))
        check("연출 완료(done) · 타이머 0", st["done"] and st["timers"] == 0 and not st["raf"], json.dumps(st, ensure_ascii=False))
        check("모든 줄·점수·등급이 보임", all(st["rowOn"]) and st["finalOn"] and st["gradeOn"], json.dumps(st, ensure_ascii=False))
        check("마지막 줄 투명도 1", abs(st["rowOpacity"] - 1) < 0.05, str(st["rowOpacity"]))
        done_t = [s for s in samples if s["done"]]
        check("샘플에서도 연출 완료 시점 기록", len(done_t) > 0 and done_t[0]["t"] <= 2000, str(done_t[0]["t"] if done_t else None))

        # 홍·청 동기
        synced = all(s["rowOn"] == s["blueOn"] for s in samples if not s["done"])
        check("홍·청 두 코너가 같은 박자로 함께 열림", synced,
              next((json.dumps([s["t"], s["rowOn"], s["blueOn"]]) for s in samples if s["rowOn"] != s["blueOn"]), ""))
        check("홍·청 최종 점수 칸도 함께", st["blueFinalOn"], json.dumps({k: st[k] for k in ("finalOn", "blueFinalOn")}, ensure_ascii=False))
        check("청코너 점수도 실제 점수", num(st["blueScore"]) == (st["blueScoreFinal"] or 0), f"{st['blueScore']} / {st['blueScoreFinal']}")

        # 사운드 호출
        print("   · 사운드: " + json.dumps(sfx))
        check("기록 줄마다 '탁!' 5회 (step 0→4)", sfx["tick"] == [0, 1, 2, 3, 4], str(sfx["tick"]))
        check("점수 롤 '또로로로롱~' 이 결과 시작과 동시에 1회", len(sfx["roll"]) == 1 and sfx["roll"][0] <= 120, str(sfx["roll"]))
        roll_info = page.evaluate("() => Sfx.resultRollInfo()")
        print("   · result-roll: " + json.dumps(roll_info))
        check("result-roll.mp3 프리로드(디코딩)됨", roll_info["ready"], json.dumps(roll_info))
        check("result-roll.mp3 길이 ≈ 1.66초", 1500 <= roll_info["dur"] <= 1820, str(roll_info["dur"]))
        check("'또로로로롱~' 은 연출이 끝나면 멈춰 있음", not rv(page)["rollPlaying"], json.dumps(rv(page), ensure_ascii=False))
        mute_roll = page.evaluate("""() => {
          Sfx.setEnabled(false);
          var r = Sfx.resultRoll();
          var info = Sfx.resultRollInfo();
          Sfx.setEnabled(true);
          return { ret: r, playing: info.playing, enabled: Sfx.isEnabled() };
        }""")
        print("   · 음소거 롤: " + json.dumps(mute_roll))
        check("음소거(사운드 OFF)면 '또로로로롱~' 도 무음", mute_roll["ret"] is False and not mute_roll["playing"], json.dumps(mute_roll))
        check("음소거 해제 후 사운드 ON 복귀", mute_roll["enabled"])
        check("등급 '쾅!+팡파르' 1회", len(sfx["slam"]) == 1, str(sfx["slam"]))
        check("등급 슬램음이 화면 등급과 같음", sfx["slam"] and sfx["slam"][0] == col_grade, f"{sfx['slam']} / {col_grade}")
        print("   · 팡파르 호출 시각(ms): " + json.dumps(sfx["fanfare"]))
        print("   · 안내 음성: " + json.dumps(sfx["speak"], ensure_ascii=False))
        check("안내 음성은 '또로로로롱~' 뒤(등급 직후)에 나옴",
              bool(sfx["speak"]) and 1550 <= sfx["speak"][0]["t"] <= 2150, str(sfx["speak"]))
        check("안내 음성이 점수/승리를 읽어 줌", bool(sfx["speak"]) and ("점" in sfx["speak"][0]["text"] or "승리" in sfx["speak"][0]["text"]),
              str(sfx["speak"]))
        check("팡파르는 등급이 박히는 순간(≈1680ms)에 터짐",
              bool(sfx["fanfare"]) and 1450 <= sfx["fanfare"][0] <= 1950, str(sfx["fanfare"]))

        page.screenshot(path=SHOT_RESULT)
        check("연출 완료 스크린샷 저장", os.path.exists(SHOT_RESULT))

        # 화면 배치 (1600x900)
        bx = page.evaluate("() => resultBoxes()")
        print("   · 1600x900 배치: " + json.dumps(bx))
        inside = lambda k: bx[k] and bx[k]["left"] >= -1 and bx[k]["top"] >= -1 and bx[k]["right"] <= bx["vw"] + 1 and bx[k]["bottom"] <= bx["vh"] + 1
        check("1600x900: 결과 카드가 화면 안", inside("cols") and inside("grade"), json.dumps(bx))
        check("1600x900: 가로 넘침 없음", bx["resScrollW"] <= bx["resClientW"] + 1 and bx["docW"] <= bx["vw"] + 1,
              f"{bx['resScrollW']}/{bx['resClientW']} · {bx['docW']}/{bx['vw']}")

        # 연출 중간 장면 (점수 롤 직전) — 실제 점수가 있는 판으로 한 번 더
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("() => SK.rhythm.start({ immediate: true, select: false })")
        wait_running(page, "rhythm", timeout=12000)
        page.evaluate("""() => {
          var run = SK.App.run; if (!run) return;
          var ch = SK.rhythm.chart(); var song = SK.now() - run.startAt;
          ch.notes.filter(function (n) { return n > song + 150; }).slice(0, 10).forEach(function (n, i) {
            setTimeout(function () { try { SK.testHit('red'); } catch (e) {} }, Math.max(0, run.startAt + n - SK.now() + (i % 4 === 1 ? 180 : 0)));
            setTimeout(function () { try { SK.testHit('blue'); } catch (e) {} }, Math.max(0, run.startAt + n - SK.now() + (i % 3 === 2 ? 120 : 0)));
          });
        }""")
        page.wait_for_timeout(3000)
        page.evaluate("() => SK.rhythm.finish()")
        page.wait_for_timeout(760)
        mid_state = rv(page)
        page.screenshot(path=SHOT_MID)
        print("   · 연출 중간: " + json.dumps({k: mid_state[k] for k in ("step", "rowOn", "finalOn", "gradeOn")}, ensure_ascii=False))
        check("연출 중간 캡처에서 일부만 열려 있음", any(mid_state["rowOn"]) and not mid_state["gradeOn"],
              json.dumps(mid_state["rowOn"]))

        # ---------------------------------------------------------- 5. 정리
        section("5. ↻ 다시 하기 · 🎵 곡 선택 · ← 메인으로 나가기 — 연출 도중 정리")
        for btn, label, cond in (
            ("#rbAgain", "↻ 다시 하기", "SK.App.run && SK.App.run.mode === 'rhythm'"),
            ("#rbSongPick", "🎵 곡 선택", "SK.rhythm.select.showing()"),
            ("#rbHome", "← 메인으로 나가기", "document.body.className.indexOf('view-home') >= 0"),
        ):
            page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
            page.wait_for_timeout(200)
            page.evaluate("() => SK.rhythm.start({ immediate: true, select: false })")
            wait_running(page, "rhythm", timeout=12000)
            page.evaluate("() => SK.rhythm.finish()")
            page.wait_for_timeout(130)                      # 연출 초반(첫 줄 근처)
            mid = rv(page)
            page.click(btn)
            page.wait_for_timeout(320)
            cleared = rv(page)
            page.wait_for_timeout(1100)                     # 남은 타이머가 살아나지 않는지
            later = rv(page)
            print(f"   · {label}: 연출중 active={mid['active']} → 정리 timers={cleared['timers']}")
            check(f"{label}: 누르기 전에는 연출 중", mid["active"] or mid["timers"] > 0, json.dumps(mid, ensure_ascii=False))
            check(f"{label}: 누르면 예약 타이머 0", cleared["timers"] == 0 and not cleared["raf"], json.dumps(cleared, ensure_ascii=False))
            check(f"{label}: 연출 상태·revealing 클래스 정리", (not cleared["active"]) and (not cleared["done"]) and (not cleared["revealing"]),
                  json.dumps(cleared, ensure_ascii=False))
            check(f"{label}: 이후에도 다시 살아나지 않음", later["timers"] == 0 and not later["active"] and not later["revealing"],
                  json.dumps(later, ensure_ascii=False))
            check(f"{label}: 원하는 화면으로 이동", page.evaluate(f"() => !!({cond})"), page.evaluate("() => document.body.className"))
            check(f"{label}: '또로로로롱~' 도 바로 멈춤", (not cleared["rollPlaying"]) and (not later["rollPlaying"]),
                  json.dumps({"cleared": cleared["rollPlaying"], "later": later["rollPlaying"]}))

        # ---------------------------------------------------------- 6. 1인 모드
        section("6. 1인 모드 — 홍코너 한 칸만 연출")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false })")
        wait_running(page, "rhythm", timeout=12000)
        page.evaluate("() => SK.rhythm.finish()")
        page.wait_for_timeout(2300)
        solo = rv(page)
        solo_cols = page.evaluate("""() => ({
          red: getComputedStyle(document.querySelector('#rrColRed')).display,
          blue: getComputedStyle(document.querySelector('#rrColBlue')).display,
          title: document.querySelector('#rrTitle').textContent.trim()
        })""")
        print("   · 1인: " + json.dumps(solo_cols, ensure_ascii=False) + " · " + json.dumps({k: solo[k] for k in ("done", "gradeOn", "score", "grade")}, ensure_ascii=False))
        check("1인: 청코너 숨김·홍코너만", solo_cols["red"] != "none" and solo_cols["blue"] == "none", json.dumps(solo_cols, ensure_ascii=False))
        check("1인: 홍코너 연출 완료(점수·등급)", solo["done"] and solo["gradeOn"] and solo["finalOn"] and all(solo["rowOn"]),
              json.dumps(solo, ensure_ascii=False))
        check("1인: 점수 표시", num(solo["score"]) == (solo["scoreFinal"] or 0), f"{solo['score']} / {solo['scoreFinal']}")

        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        has_db = page.evaluate("() => !!SK.App.db")
        page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
        check("JS 오류 0건", not errs, "; ".join(errs[:5]))
        ctx.close()

        # ---------------------------------------------------------- 7. 화면 맞춤
        section("7. 화면 맞춤 — 노트북·가로 폰·세로 폰")
        for w, h in ((1366, 768), (850, 400), (412, 900)):
            tag = f"{w}x{h}"
            c2 = browser.new_context(viewport={"width": w, "height": h}, has_touch=(w < 1000))
            c2.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
            pg = c2.new_page()
            e2 = []
            pg.on("pageerror", lambda e: e2.append(str(e)))
            pg.on("console", lambda m: e2.append("console: " + m.text) if m.type == "error" else None)
            pg.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
            pg.wait_for_function("() => window.SK && SK.App", timeout=20000)
            pg.evaluate(HELPERS)
            pg.wait_for_timeout(350)
            pg.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false })")
            wait_running(pg, "rhythm", timeout=12000)
            pg.evaluate("() => SK.rhythm.finish()")
            pg.wait_for_timeout(400)
            mid = pg.evaluate("() => resultBoxes()")
            if w == 1600:
                pass
            pg.wait_for_timeout(2100)
            bx2 = pg.evaluate("() => resultBoxes()")
            print("   · " + tag + " " + json.dumps({k: bx2[k] for k in ("resScrollW", "resClientW", "docW", "docH")}))
            check(f"{tag}: 가로 넘침 없음", bx2["resScrollW"] <= bx2["resClientW"] + 1 and bx2["docW"] <= bx2["vw"] + 1,
                  f"res {bx2['resScrollW']}/{bx2['resClientW']} · doc {bx2['docW']}/{bx2['vw']}")
            inner = lambda k: bx2[k] and bx2[k]["left"] >= -1 and bx2[k]["right"] <= bx2["vw"] + 1
            check(f"{tag}: 점수·등급이 화면 안", inner("score") and inner("grade"), json.dumps(bx2))
            check(f"{tag}: 결과 연출 완료", pg.evaluate("() => SK.rhythm.reveal.state().done"))
            if w == 850:
                pg.screenshot(path=SHOT_LAND)
            if w == 412:
                pg.screenshot(path=SHOT_MOBILE)
            check(f"{tag}: JS 오류 0건", not e2, "; ".join(e2[:2]))
            pg.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            c2.close()

        # ---------------------------------------------------------- 방 정리
        if has_db:
            ctx2, pg2, _e = open_page(browser, 1200, 800)
            pg2.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
            pg2.wait_for_timeout(300)
            pg2.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            pg2.wait_for_timeout(500)
            left = pg2.evaluate("() => SK.App.roomRef.once('value').then(s => s.val())") or {}
            check("테스트 방 정리", left.get("result") is None and not (left.get("red") or {}).get("hits"),
                  str(left)[:160])
            ctx2.close()

        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, ok, d in results if not ok]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_RESULT, SHOT_MID, SHOT_MOBILE, SHOT_LAND, SHOT_SELECT)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
