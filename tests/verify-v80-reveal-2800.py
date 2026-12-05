#!/usr/bin/env python3
"""SMART KICKER v80 — ⏱️ 리듬 결과 집계 연출 2.8초로 연장 (v79 = 1.38초)
------------------------------------------------
1) 문법(esprima) · 버전(Patch 1.0.80 · ?v=80) · sw.js(smartkick-v80)
2) 구현 확인 — 5줄 320ms 간격(250·570·890·1210·1530) · 점수 롤 1,750→2,650 · 등급 2,800ms
   · 줄마다 숫자 0→값 롤(rhythmRowRoll) · result-roll.mp3 반복 재생(loop) · clearRhythmReveal 정리
3) 게임 규칙 단위 테스트 (tests/index.html)
4) 데스크톱(1366×768) 실경기 — reveal.state() 를 25ms 간격으로 샘플링해 실제 시각 측정
   · 5줄이 320ms 간격으로 열림 · 최종 점수 1,750ms · 등급 slam 2,800ms(>=2,600) + '띠리링~'
   · '또로로롱~' 이 클립(1.66초) 끝을 지나 2.8초까지 끊기지 않고 이어짐(loop) → 등급 뒤 0.6초 안 정리
5) 큰 숫자(합성 결과) — 줄마다 숫자가 여러 중간값을 거쳐 올라감 · 점수 롤 · S 등급 팡파르+금빛 폭죽
6) 중간 취소 — 타이머 0 · rAF 정지 · 롤/등급음 정지 · 숫자는 실제 값으로 복구
7) 폰(390×844) — 연출 중·끝 가로 넘침 0 · 캡처
8) 캡처(downloads/smart-kicker-v80-*.png) · JS 오류 0건

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v80-reveal-2800.py
"""
import http.server
import json
import os
import re
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8880
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_MID = os.path.join(SHOTS, "smart-kicker-v80-reveal-mid.png")
SHOT_MID_LIVE = os.path.join(SHOTS, "smart-kicker-v80-reveal-mid-live.png")
SHOT_END = os.path.join(SHOTS, "smart-kicker-v80-reveal-done.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v80-reveal-mobile.png")
SHOT_ROLL = os.path.join(SHOTS, "smart-kicker-v80-rows-rolling.png")
SHOT_HOME_D = os.path.join(SHOTS, "smart-kicker-v80-home-rhythm-desktop.png")
SHOT_HOME_M = os.path.join(SHOTS, "smart-kicker-v80-home-rhythm-mobile.png")
SHOT_SEL_D = os.path.join(SHOTS, "smart-kicker-v80-select-desktop.png")
SHOT_SEL_M = os.path.join(SHOTS, "smart-kicker-v80-select-mobile.png")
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
    for f in ("js/core.js", "js/sfx.js", "js/sensor-core.js", "js/owner-gate.js", "sw.js",
              "tests/test-game-logic.js"):
        try:
            esprima.parseScript(open(os.path.join(ROOT, f), encoding="utf-8").read())
            check(f"{f} 문법 통과", True)
        except Exception as e:
            check(f"{f} 문법 통과", False, str(e))

    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    check("sw.js CACHE = smartkick-v80", "'smartkick-v80'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=80", all(f"./js/{n}.js?v=80" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.80", "Patch 1.0.80" in idx)
    check("index.html js ?v=80", all(f"js/{n}.js?v=80" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.80", "Patch 1.0.80" in sen)
    check("sensor.html js ?v=80", "js/core.js?v=80" in sen and "js/sensor-core.js?v=80" in sen)
    check("rhythm-maker.html owner-gate ?v=80", "js/owner-gate.js?v=80" in mk)
    check("v79 표기 남음 없음", not any("?v=79" in t or "Patch 1.0.79" in t or "smartkick-v79" in t
                                        for t in (idx, sen, mk, sw)))


def implementation_check():
    section("2. 구현 확인 — 2.8초 타임라인 · 숫자 롤 · 반복 재생 · 정리")
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sfx = open(os.path.join(ROOT, "js/sfx.js"), encoding="utf-8").read()

    m = re.search(r"var RhythmReveal = \{(.*?)\n  \};", idx, re.S)
    block = m.group(1) if m else ""
    check("RhythmReveal 기본값: ROW_START 250 · ROW_MS 320", "ROW_START: 250" in block and "ROW_MS: 320" in block, block[:200])
    check("RhythmReveal 기본값: SCORE_AT 1750 · ROLL_MS 900", "SCORE_AT: 1750" in block and "ROLL_MS: 900" in block)
    check("RhythmReveal 기본값: GRADE_AT 2800", "GRADE_AT: 2800" in block)
    m = re.search(r"function rhythmRevealTiming\(\) \{(.*?)\n  \}", idx, re.S)
    tim = m.group(1) if m else ""
    check("rhythmRevealTiming 이 v80 타임라인을 그대로 씁니다",
          all(k in tim for k in ("R.ROW_START = 250", "R.ROW_MS = 320", "R.SCORE_AT = 1750",
                                 "R.ROLL_MS = 900", "R.GRADE_AT = 2800")), tim[:300])
    check("줄마다 숫자 롤(rhythmRowRoll) — 5줄 모두 호출",
          "rhythmRowRoll($(rhythmRowIds(s)[row])" in idx and "function rhythmRowRoll" in idx
          and "rhythmRowsFrame" in idx)
    check("숫자는 0 에서 시작(rhythmSetRowNumbers(result, 'zero'))", "rhythmSetRowNumbers(result, 'zero')" in idx)
    check("중간에 나가면 숫자 복구(rhythmSetRowNumbers(R.result, 'final'))",
          "rhythmSetRowNumbers(R.result, 'final')" in idx)
    check("clearRhythmReveal 이 줄 숫자 롤(rAF)도 멈춤", "rhythmRowsStop();" in idx.split("function clearRhythmReveal")[1][:900])
    check("등급 순간 result-roll 140ms 페이드아웃", "Sfx.duckResultRoll(0.14)" in idx)

    m = re.search(r"resultRoll: function \(opts\) \{(.*?)\n    \},", sfx, re.S)
    rroll = m.group(1) if m else ""
    check("sfx.js resultRoll 에 반복 재생(loop) 옵션", "src.loop = loop" in rroll and "el.loop = loop" in rroll, rroll[:200])
    check("resultRoll 기본값은 '반복'(once 옵션으로만 1회)", "opts && opts.once === true" in rroll)
    check("stopResultRoll 이 반복 재생도 정지", "if (rollSrc) { try { rollSrc.stop(0); }" in sfx)
    check("resultRollInfo 가 loop 여부를 알려 줌", "loop: !!(rollSrc && rollSrc.loop)" in sfx)


    # 구현 확인에도 홈 카드 정리 흔적
    check("홈 카드 markup 에서 난이도 행(rhythmLanes) 사라짐", 'class="mc-set rhythm-lanes"' not in idx)
    check("홈 카드 markup 에서 📂 불러오기(btnRhythmLoad) 사라짐", 'id="btnRhythmLoad"' not in idx)
    check("홈 카드의 🎙 가이드 박자 찍기는 남음", 'id="btnRhythmMaker"' in idx)
    check("곡 선택 화면의 난이도·불러오기(#rselDiff·#rselLoad)는 그대로",
          'id="rselDiff"' in idx and 'id="rselLoad"' in idx and idx.count('data-lanes="1"') >= 1)
    check("가이드 버튼이 도구 줄을 꽉 채우는 CSS(:only-child)", ".mc-set.rhythm-tools .mc-go:only-child{flex:1 1 100%}" in idx)

    # 🚓 체포하겠어 — v80 에서 초급 54 를 바탕으로 중급 80 · 어려움 112 생성
    core = open(os.path.join(ROOT, "js/core.js"), encoding="utf-8").read()
    def arr(name):
        m = re.search(r"var RHYTHM_ARREST_" + name + r" = \[(.*?)\];", core, re.S)
        return [int(x) for x in re.findall(r"\d+", m.group(1))] if m else []
    e, n, h = arr("EASY"), arr("NORMAL"), arr("HARD")
    check("core.js 체포하겠어 초급 54개", len(e) == 54, str(len(e)))
    check("core.js 체포하겠어 중급 80개 (v80 생성)", len(n) == 80, str(len(n)))
    check("core.js 체포하겠어 어려움 112개 (v80 생성)", len(h) == 112, str(len(h)))
    check("v80: 초급 ⊂ 중급 ⊂ 어려움 (한 값도 바꾸지 않고 품음)", set(e) <= set(n) <= set(h)
          and len(n) - len(e) == 26 and len(h) - len(n) == 32,
          f"{len(e)}/{len(n)}/{len(h)}")
    check("v80: 첫 노트 6276ms · 마지막 81465ms (세 난이도)",
          all(a[0] == 6276 and a[-1] == 81465 for a in (e, n, h)),
          str([(a[0], a[-1]) for a in (e, n, h)]))
    check("index.html 툴팁·도움말 = 초급 54·중급 80·어려움 112",
          idx.count("초급 54·중급 80·어려움 112") >= 2 and "중급 76" not in idx and "어려움 114" not in idx,
          str(idx.count("초급 54·중급 80·어려움 112")))
    tjs = open(os.path.join(ROOT, "tests/test-game-logic.js"), encoding="utf-8").read()
    check("단위 테스트도 54/80/112 기대", "중간 노트 80개" in tjs and "어려움 노트 112개" in tjs
          and "중간 노트 76개" not in tjs and "어려움 노트 114개" not in tjs)


def open_page(browser, w=1366, h=768, mobile=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"{BASE}/smart-kicker/index.html", wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=20000)
    return ctx, page, errs


def start_arrest(page):
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(250)
    page.evaluate("() => { SK.rhythm.select.open(); }")
    page.wait_for_timeout(300)
    page.evaluate("() => { SK.rhythm.select.pick('arrest'); SK.rhythm.select.lanes(2); }")
    page.wait_for_timeout(200)
    page.click("#rselStart")
    page.wait_for_function("() => window.SK.App.run && window.SK.App.run.phase === 'running'", timeout=15000)


SAMPLE_JS = """() => {
  window.__ev = { roll: null, grade: null, duck: null, fanfare: null, slam: null, tick: [] };
  window.__s = [];
  var _roll = Sfx.resultRoll, _grade = Sfx.resultGrade, _duck = Sfx.duckResultRoll, _fan = Sfx.fanfare, _slam = Sfx.revealSlam, _tick = Sfx.revealTick;
  Sfx.resultRoll = function () { var t = Math.round(performance.now() - window.__t0); if (window.__ev.roll === null) window.__ev.roll = t; return _roll.apply(Sfx, arguments); };
  Sfx.resultGrade = function () { var t = Math.round(performance.now() - window.__t0); if (window.__ev.grade === null) window.__ev.grade = t; return _grade.apply(Sfx, arguments); };
  Sfx.duckResultRoll = function (s) { var t = Math.round(performance.now() - window.__t0); if (window.__ev.duck === null) window.__ev.duck = { t: t, sec: s }; return _duck.apply(Sfx, arguments); };
  Sfx.fanfare = function () { var t = Math.round(performance.now() - window.__t0); if (window.__ev.fanfare === null) window.__ev.fanfare = t; return _fan.apply(Sfx, arguments); };
  Sfx.revealSlam = function (g) { window.__ev.slam = { t: Math.round(performance.now() - window.__t0), grade: g }; return _slam.apply(Sfx, arguments); };
  Sfx.revealTick = function (k) { window.__ev.tick.push({ t: Math.round(performance.now() - window.__t0), k: k }); return _tick.apply(Sfx, arguments); };
}"""


def arm(page, finish=True):
    """샘플러 설치 + (finish 면) 결과 화면 진입. 연출 시작 t0 는 reveal 이 시작되는 순간."""
    page.evaluate(SAMPLE_JS)
    page.evaluate("""(finish) => {
      window.__t0 = performance.now();
      window.__iv = setInterval(function () {
        var st = SK.rhythm.reveal.state();
        window.__s.push({
          t: Math.round(performance.now() - window.__t0),
          rowOn: st.rowOn, finalOn: st.finalOn, gradeOn: st.gradeOn, slam: st.slam,
          score: st.score, rowText: st.rowText, roll: st.rollPlaying, gradeSnd: st.gradePlaying,
          timers: st.timers, active: st.active, revealing: st.revealing,
          rowOpacity: st.rowOpacity, timing: st.timing
        });
      }, 25);
      if (finish) SK.rhythm.finish();
    }""", finish)


def read(page):
    samples = page.evaluate("() => { clearInterval(window.__iv); return window.__s; }")
    ev = page.evaluate("() => window.__ev")
    return samples, ev


def first_time(samples, key, pred=None):
    for s in samples:
        v = s[key]
        if pred is not None:
            if pred(v, s):
                return s["t"]
        elif v:
            return s["t"]
    return None


def nums(txt):
    out = []
    for t in txt:
        try:
            out.append(float(str(t).replace(",", "").replace("%", "")))
        except Exception:
            out.append(None)
    return out


def main():
    serve()
    syntax_check()
    implementation_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("3. 게임 규칙 단위 테스트")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        terrs = []
        tp.on("pageerror", lambda e: terrs.append(str(e)))
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=60000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:600])
        check("단위 테스트 790개 이상", summ and summ["total"] >= 790, str(summ and summ["total"]))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        # ---------------------------------------------------------- 데스크톱 실경기
        section("4. 데스크톱(1366×768) 실경기 — 5줄 320ms · 점수 1,750~2,650 · 등급 2,800ms")
        ctx, page, errs = open_page(browser)
        start_arrest(page)
        page.wait_for_function("() => { try { return Sfx.resultRollInfo().ready; } catch (e) { return false; } }",
                               timeout=12000)
        info = page.evaluate("() => Sfx.resultRollInfo()")
        print("   · result-roll: " + json.dumps(info))
        check("result-roll.mp3 디코딩 · 1.66초대", info["ready"] and 1500 <= info["dur"] <= 1800, json.dumps(info))

        # 노트를 조금 쳐서 통계를 0 이 아니게 (줄 숫자 롤 확인용)
        for _ in range(24):
            page.keyboard.press(" ")
            page.wait_for_timeout(70)
        page.wait_for_timeout(200)

        arm(page, True)
        page.wait_for_timeout(3700)
        samples, ev = read(page)
        res = page.evaluate("() => { const r = SK.App.lastRhythmResult; return r ? r.red : null; }")
        print("   · 결과: " + json.dumps(res, ensure_ascii=False))
        print("   · 사운드 시각: " + json.dumps(ev, ensure_ascii=False))

        row_t = [first_time(samples, "rowOn", lambda v, s, k=k: bool(v and len(v) > k and v[k])) for k in range(5)]
        final_t = first_time(samples, "finalOn")
        grade_t = first_time(samples, "gradeOn")
        slam_t = first_time(samples, "slam")
        print(f"   · 5줄: {row_t} · 최종점수: {final_t} · 등급: {grade_t} · slam: {slam_t}")

        check("5줄이 모두 열림", all(t is not None for t in row_t), str(row_t))
        check("첫 줄 ≈ 250ms", row_t[0] is not None and abs(row_t[0] - 250) <= 110, str(row_t[0]))
        check("다섯째 줄 ≈ 1,530ms", row_t[4] is not None and abs(row_t[4] - 1530) <= 130, str(row_t[4]))
        gaps = [row_t[i + 1] - row_t[i] for i in range(4)] if all(t is not None for t in row_t) else []
        print(f"   · 줄 간격: {gaps}")
        check("줄 간격 ≈ 320ms (260~400ms)", bool(gaps) and all(260 <= g <= 400 for g in gaps), str(gaps))
        check("마지막 줄이 v79(≈1.35초)보다 늦음 — >= 1,400ms", row_t[4] is not None and row_t[4] >= 1400, str(row_t[4]))
        check("최종 점수 칸 ≈ 1,750ms", final_t is not None and abs(final_t - 1750) <= 130, str(final_t))

        score_series = [(s["t"], s["score"]) for s in samples if s["t"] <= 3000]
        end_score = score_series[-1][1] if score_series else None
        want = str((res or {}).get("score", ""))
        check("2,650ms 뒤에는 점수가 실제 값으로 멈춰 있음",
              end_score is not None and str(end_score).replace(",", "") == want.replace(",", ""),
              json.dumps([end_score, want]))
        check("최종 점수 칸이 열린 뒤 900ms 안에 롤을 끝냄", final_t is not None and final_t + 900 <= 2900, str(final_t))

        check("등급 배지는 2,600ms 이후에 박힘", grade_t is not None and grade_t >= 2600, str(grade_t))
        check("등급 배지 ≈ 2,800ms", grade_t is not None and abs(grade_t - 2800) <= 160, str(grade_t))
        check("등급 배지와 동시에 slam", slam_t is not None and grade_t is not None and abs(slam_t - grade_t) <= 80,
              json.dumps([grade_t, slam_t]))
        check("연출이 v79(1.38초)의 두 배 가까이 — 등급 >= 2,600ms", grade_t is not None and grade_t >= 2600, str(grade_t))

        # 사운드
        check("result-roll 은 결과 화면과 동시에 시작(<150ms)", ev["roll"] is not None and ev["roll"] <= 150, str(ev["roll"]))
        check("result-grade('띠리링~') 는 등급 slam 순간(±90ms)",
              ev["grade"] is not None and grade_t is not None and abs(ev["grade"] - grade_t) <= 90,
              json.dumps([ev["grade"], grade_t]))
        check("등급 순간 result-roll 을 140ms 페이드아웃",
              bool(ev["duck"]) and abs(ev["duck"]["sec"] - 0.14) < 1e-6 and abs(ev["duck"]["t"] - (grade_t or 0)) <= 60,
              json.dumps(ev["duck"]))
        win = [s for s in samples if 60 <= s["t"] <= (grade_t or 0) - 60]
        broken = [s["t"] for s in win if not s["roll"]]
        late = [s for s in samples if 1750 <= s["t"] <= (grade_t or 0) - 60]
        print(f"   · 롤 재생 표본 {len(win)}개 · 끊긴 표본 {len(broken)}개 · 클립 끝(1.66초) 이후 표본 {len(late)}개")
        check("'또로로롱~' 이 집계 내내 끊기지 않음(끊긴 표본 0)", bool(win) and not broken, str(broken[:6]))
        check("클립 길이(1.66초)를 지난 뒤에도 재생 중(반복 재생)", bool(late) and all(s["roll"] for s in late),
              json.dumps([late[:2], late[-2:]])[:300])
        stop_t = next((s["t"] for s in samples if s["t"] > (grade_t or 0) and not s["roll"]), None)
        print(f"   · 롤 정지: {stop_t}ms (등급 {grade_t}ms)")
        check("등급 뒤 0.6초 안에 롤이 완전히 멈춤", stop_t is not None and stop_t - (grade_t or 0) <= 600, str(stop_t))
        check("'띠리링~' 은 등급 뒤에도 계속 울림(1.77초 클립)",
              any(s["gradeSnd"] for s in samples if s["t"] > (grade_t or 0) + 400))

        # 줄 숫자 롤 (실경기 값)
        last_rows = [s["rowText"] for s in samples if s["t"] >= 2700]
        print("   · 최종 줄 숫자: " + json.dumps(last_rows[-1] if last_rows else None))
        rolled = []
        for k in range(5):
            if row_t[k] is None:
                continue
            series = [nums(s["rowText"])[k] for s in samples if row_t[k] - 10 <= s["t"] <= row_t[k] + 330]
            series = [v for v in series if v is not None]
            td = sorted(set(series))
            if len(td) > 1:
                rolled.append((k, td[:6]))
        check("줄마다 숫자가 즉시 튀지 않고 굴러 올라감(중간값 있는 줄 존재)", len(rolled) >= 1,
              json.dumps(rolled, ensure_ascii=False))

        check("연출 중 가로 넘침 0", page.evaluate("() => document.documentElement.scrollWidth - innerWidth") <= 0)
        page.screenshot(path=SHOT_END)
        check("연출 끝 캡처 저장", os.path.exists(SHOT_END), SHOT_END)
        check("실경기 JS 오류 0건", not errs, "; ".join(errs[:3]))

        # ---------------------------------------------------------- 연출 중 화면 (≈1.9초)
        section("4-b. 연출 중(≈1.9초) 화면 — 5줄 완료·점수 롤 중·등급 전")
        start_arrest(page)
        page.wait_for_function("() => { try { return Sfx.resultRollInfo().ready; } catch (e) { return false; } }",
                               timeout=12000)
        arm(page, True)
        page.wait_for_timeout(1980)
        mid_state = page.evaluate("() => SK.rhythm.reveal.state()")
        ov_mid = page.evaluate("""() => ({
          doc: document.documentElement.scrollWidth - innerWidth,
          body: document.body.scrollWidth - innerWidth,
          statsBox: Math.round(document.querySelector('#rrColRed .rr-stats').getBoundingClientRect().right),
          colBox: Math.round(document.querySelector('#rrColRed').getBoundingClientRect().right)
        })""")
        print("   · 1.98초 상태: " + json.dumps({k: mid_state[k] for k in ("rowOn", "finalOn", "gradeOn", "score", "rowText")}, ensure_ascii=False))
        print("   · 넘침: " + json.dumps(ov_mid))
        check("1.9초 무렵 5줄은 모두 열리고 등급은 아직",
              all(mid_state["rowOn"]) and not mid_state["gradeOn"],
              json.dumps([mid_state["rowOn"], mid_state["gradeOn"]]))
        check("1.9초 무렵 최종 점수 칸이 열려 있음(롤 중 또는 도착)", mid_state["finalOn"], str(mid_state["finalOn"]))
        check("연출 중 가로 넘침 0", ov_mid["doc"] <= 0 and ov_mid["body"] <= 0, json.dumps(ov_mid))
        page.screenshot(path=SHOT_MID_LIVE)
        check("연출 중 캡처 저장(실경기)", os.path.exists(SHOT_MID_LIVE), SHOT_MID_LIVE)
        page.wait_for_timeout(2200)
        page.evaluate("() => { clearInterval(window.__iv); }")
        check("연출 중 JS 오류 0건", not errs, "; ".join(errs[:3]))

        # ---------------------------------------------------------- 큰 숫자 합성
        section("5. 큰 숫자(합성 결과) — 여러 중간값을 거치는 숫자 롤 · 점수 롤 · S 등급 축하")
        page.evaluate("() => SK.rhythm.reveal.clear()")
        page.wait_for_timeout(200)
        page.evaluate("""() => {
          SK.App.lastRhythmResult = {
            mode: 'rhythm', solo: false, redFailed: false, blueFailed: false,
            red: { notes: 80, perfect: 52, good: 14, miss: 4, maxCombo: 41, score: 12480, accuracy: 99.4 },
            blue: { notes: 80, perfect: 44, good: 20, miss: 8, maxCombo: 33, score: 11320, accuracy: 91.25 },
            winner: 'red', tie: false, trackTitle: '검증 비트', notes: 80, sync: 1,
            diffLabel: '중간', stars: 2, maxMiss: 10, at: Date.now()
          };
        }""")
        arm(page, False)
        page.evaluate("() => { window.__t0 = performance.now(); SK.rhythm.reveal.start(); }")
        page.wait_for_timeout(1550)
        page.screenshot(path=SHOT_MID)
        page.wait_for_timeout(1400)
        burst = page.evaluate("() => document.querySelectorAll('#rrColRed .rr-burst i').length")
        page.wait_for_timeout(700)
        samples2, ev2 = read(page)

        row_t2 = [first_time(samples2, "rowOn", lambda v, s, k=k: bool(v and len(v) > k and v[k])) for k in range(5)]
        grade2 = first_time(samples2, "gradeOn")
        final2 = first_time(samples2, "finalOn")
        print(f"   · 합성: 5줄 {row_t2} · 점수칸 {final2} · 등급 {grade2} · fanfare {ev2['fanfare']} · 폭죽 {burst}개")

        rolled2 = {}
        for k in range(5):
            series = [nums(s["rowText"])[k] for s in samples2
                      if row_t2[k] is not None and row_t2[k] - 10 <= s["t"] <= row_t2[k] + 330]
            series = [v for v in series if v is not None]
            rolled2[k] = sorted(set(series))
        print("   · 줄별 거쳐 간 값: " + json.dumps(rolled2, ensure_ascii=False)[:400])
        check("PERFECT(52) 줄이 여러 중간값을 거침(4개 이상)", len(rolled2[0]) >= 4, str(rolled2[0][:8]))
        check("GOOD(14) 줄이 여러 중간값을 거침(3개 이상)", len(rolled2[1]) >= 3, str(rolled2[1][:8]))
        check("최대 콤보(41) 줄이 여러 중간값을 거침(4개 이상)", len(rolled2[3]) >= 4, str(rolled2[3][:8]))
        check("정확도가 낮은 값에서 99.40% 로 올라감",
              bool(rolled2[4]) and rolled2[4][0] <= 25 and abs(rolled2[4][-1] - 99.4) < 0.02,
              str(rolled2[4][:6] + rolled2[4][-2:]))
        check("마지막 값은 실제 값(52 · 14 · 4 · 41 · 99.40%)",
              rolled2[0] and rolled2[0][-1] == 52 and rolled2[1] and rolled2[1][-1] == 14
              and rolled2[2] and rolled2[2][-1] == 4 and rolled2[3] and rolled2[3][-1] == 41
              and abs(rolled2[4][-1] - 99.4) < 0.02,
              json.dumps([v[-1] if v else None for v in rolled2.values()]))
        sc2 = [nums([s["score"]])[0] for s in samples2 if 1700 <= s["t"] <= 2750]
        sc2 = [v for v in sc2 if v is not None]
        distinct2 = sorted(set(sc2))
        print("   · 점수 롤 표본: " + json.dumps(sc2[:10]))
        check("12,480 점까지 여러 단계로 롤(서로 다른 값 6개 이상)", len(distinct2) >= 6, str(distinct2[:12]))
        check("점수 롤이 2,650ms 무렵 12,480 으로 도착", sc2 and abs(sc2[-1] - 12480) < 1, str(sc2[-1:]))
        check("큰 숫자에서도 등급은 2,600ms 이후", grade2 is not None and grade2 >= 2600, str(grade2))
        check("S 등급이면 팡파르가 등급과 함께",
              ev2["fanfare"] is not None and grade2 is not None and abs(ev2["fanfare"] - grade2) <= 90,
              json.dumps([ev2["fanfare"], grade2]))
        check("S 등급 금빛 폭죽이 터짐(26개)", burst >= 20, str(burst))
        check("줄이 차례로 차오르는 순간 캡처 저장", os.path.exists(SHOT_MID), SHOT_MID)
        page.screenshot(path=SHOT_ROLL)
        check("큰 숫자 연출 캡처 저장", os.path.exists(SHOT_ROLL), SHOT_ROLL)
        check("합성 연출 JS 오류 0건", not errs, "; ".join(errs[:3]))

        # ---------------------------------------------------------- 중간 취소
        section("6. 중간 취소 — 타이머·rAF·소리·숫자 정리")
        page.evaluate("() => SK.rhythm.reveal.clear()")
        page.wait_for_timeout(200)
        arm(page, False)
        page.evaluate("() => { window.__t0 = performance.now(); SK.rhythm.reveal.start(); }")
        page.wait_for_timeout(700)
        before = page.evaluate("() => SK.rhythm.reveal.state()")
        print("   · 취소 전: " + json.dumps({k: before[k] for k in ("active", "timers", "raf", "rollPlaying", "gradePlaying", "rowOn", "rowText")}, ensure_ascii=False))
        page.evaluate("() => { SK.rhythm.reveal.clear(); clearInterval(window.__iv); }")
        page.wait_for_timeout(250)
        after = page.evaluate("() => SK.rhythm.reveal.state()")
        print("   · 취소 뒤: " + json.dumps({k: after[k] for k in ("active", "done", "timers", "raf", "rollPlaying", "gradePlaying", "revealing", "gradeOn", "rowText", "score", "scoreFinal", "rowFinal")}, ensure_ascii=False))
        check("취소 전에는 연출이 돌고 있었음", before["active"] and (before["timers"] > 0 or before["raf"]))
        check("취소하면 예약 타이머 0", after["timers"] == 0, str(after["timers"]))
        check("취소하면 rAF 정지", not after["raf"])
        check("취소하면 '또로로롱~' 즉시 정지", not after["rollPlaying"])
        check("취소하면 등급음도 정지", not after["gradePlaying"])
        check("취소하면 revealing 클래스 제거·등급 숨김", not after["revealing"] and not after["gradeOn"])
        check("취소해도 줄 숫자는 실제 값으로 복구",
              [str(x) for x in after["rowText"]] == [str(x) for x in after["rowFinal"]],
              json.dumps([after["rowText"], after["rowFinal"]], ensure_ascii=False))
        check("취소해도 점수는 실제 값으로 복구",
              str(after["score"]).replace(",", "") == str(after["scoreFinal"]),
              json.dumps([after["score"], after["scoreFinal"]]))
        check("취소 뒤 JS 오류 0건", not errs, "; ".join(errs[:3]))

        # 6-b. 사용자가 실제로 누르는 길 — 연출 중 '↻ 다시 하기'
        section("6-b. 연출 중 '↻ 다시 하기' 를 실제로 누르면 — 소리·타이머 정리 후 새 관")
        start_arrest(page)
        page.wait_for_function("() => { try { return Sfx.resultRollInfo().ready; } catch (e) { return false; } }",
                               timeout=12000)
        page.evaluate("() => { window.__t0 = performance.now(); SK.rhythm.finish(); }")
        page.wait_for_timeout(950)
        mid = page.evaluate("() => SK.rhythm.reveal.state()")
        check("다시 하기 전 연출 진행 중(롤 재생·타이머 살아 있음)",
              mid["rollPlaying"] and mid["timers"] > 0, json.dumps([mid["rollPlaying"], mid["timers"]]))
        check("연출 중 '다시 하기' 버튼이 보임", page.is_visible('#rbAgain'))
        page.click('#rbAgain')
        page.wait_for_timeout(400)
        rs = page.evaluate("""() => ({
          roll: (function () { try { return !!Sfx.resultRollInfo().playing; } catch (e) { return false; } })(),
          grade: (function () { try { return !!Sfx.resultGradeInfo().playing; } catch (e) { return false; } })(),
          timers: SK.rhythm.reveal.state().timers,
          active: SK.rhythm.reveal.state().active,
          phase: SK.App.run ? SK.App.run.phase : null,
          done: document.body.classList.contains('rhythm-done'),
          resultBar: document.querySelector('#resultBar').classList.contains('show')
        })""")
        print("   · 다시 하기 뒤: " + json.dumps(rs, ensure_ascii=False))
        check("다시 하기로 연출 종료 — 롤·등급음 정지", not rs["roll"] and not rs["grade"], json.dumps(rs))
        check("다시 하기로 타이머 0 · 연출 비활성", rs["timers"] == 0 and not rs["active"], json.dumps(rs))
        check("다시 하기로 새 판이 시작됨", rs["phase"] in ("running", "countdown", "idle"), str(rs["phase"]))
        check("결과 화면 class·결과바가 닫힘", (not rs["done"]) or (not rs["resultBar"]), json.dumps(rs))
        page.wait_for_timeout(600)
        check("다시 하기 뒤 JS 오류 0건", not errs, "; ".join(errs[:3]))
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(300)
        ctx.close()

        # ---------------------------------------------------------- 폰 390×844
        section("7. 폰(390×844) — 연출 중·끝 가로 넘침 0")
        mctx, mp, merrs = open_page(browser, 390, 844, mobile=True)
        start_arrest(mp)
        mp.wait_for_function("() => { try { return Sfx.resultRollInfo().ready; } catch (e) { return false; } }", timeout=12000)
        mp.evaluate("() => { window.__t0 = performance.now(); SK.rhythm.finish(); }")
        mp.wait_for_timeout(1900)
        m_mid = mp.evaluate("""() => ({
          doc: document.documentElement.scrollWidth - innerWidth,
          body: document.body.scrollWidth - innerWidth,
          rowOn: SK.rhythm.reveal.state().rowOn,
          gradeOn: SK.rhythm.reveal.state().gradeOn,
          score: SK.rhythm.reveal.state().score
        })""")
        print("   · 폰 1.9초: " + json.dumps(m_mid, ensure_ascii=False))
        check("폰 연출 중 가로 넘침 0", m_mid["doc"] <= 0 and m_mid["body"] <= 0, json.dumps(m_mid))
        check("폰에서도 5줄이 열리고 등급은 아직",
              all(m_mid["rowOn"]) and not m_mid["gradeOn"], json.dumps([m_mid["rowOn"], m_mid["gradeOn"]]))
        mp.screenshot(path=SHOT_MOBILE)
        check("폰 연출 캡처 저장", os.path.exists(SHOT_MOBILE), SHOT_MOBILE)
        mp.wait_for_timeout(1400)
        m_end = mp.evaluate("""() => ({
          doc: document.documentElement.scrollWidth - innerWidth,
          body: document.body.scrollWidth - innerWidth,
          gradeOn: SK.rhythm.reveal.state().gradeOn,
          slam: SK.rhythm.reveal.state().slam
        })""")
        print("   · 폰 끝: " + json.dumps(m_end, ensure_ascii=False))
        check("폰 연출 끝 가로 넘침 0", m_end["doc"] <= 0 and m_end["body"] <= 0, json.dumps(m_end))
        check("폰에서도 등급 배지가 박힘", m_end["gradeOn"], json.dumps(m_end))
        mp.screenshot(path=SHOT_MOBILE.replace(".png", "-done.png"))
        check("폰 JS 오류 0건", not merrs, "; ".join(merrs[:3]))
        mctx.close()

        # ---------------------------------------------------------- 홈 카드 정리 (v80 추가 요구)
        section("8. 홈 🎵 리듬 발차기 카드 — 난이도 행·📂 불러오기 제거 · 곡 선택 화면은 그대로")
        HOME_JS = """() => {
          const card = document.querySelector('.mode-card.rhythm');
          const guide = card.querySelector('#btnRhythmMaker');
          const tools = card.querySelector('.rhythm-tools');
          const vis = el => !!el && !el.classList.contains('hidden') && getComputedStyle(el).display !== 'none';
          return {
            lanes: card.querySelectorAll('[data-set=\"rhythmLanes\"]').length,
            loadBtn: card.querySelectorAll('#btnRhythmLoad').length,
            guide: !!guide && vis(guide), guideText: guide ? guide.textContent.trim() : '',
            guideW: guide ? Math.round(guide.getBoundingClientRect().width) : 0,
            toolsW: tools ? Math.round(tools.getBoundingClientRect().width) : 0,
            pills: [...card.querySelectorAll('[data-set=\"rhythmTrack\"] .opt')].filter(vis).map(b => b.textContent.trim()),
            sync: card.querySelectorAll('[data-step-key=\"rhythmSync\"]').length,
            syncLabel: (card.querySelector('[data-rhythm-sync]') || {}).textContent,
            start: [...card.querySelectorAll('[data-start=\"rhythm\"]')].filter(vis).length,
            rows: [...card.querySelectorAll(':scope > .mc-set, :scope > .mc-go, :scope > .mc-note')]
                    .filter(vis).map(e => ({ cls: e.className, h: Math.round(e.getBoundingClientRect().height) })),
            cardOver: Math.round(card.scrollWidth - card.clientWidth),
            doc: document.documentElement.scrollWidth - innerWidth,
            body: document.body.scrollWidth - innerWidth
          };
        }"""
        for tag, w, h, mob, shot_home, shot_sel in (("데스크톱", 1366, 768, False, SHOT_HOME_D, SHOT_SEL_D),
                                                   ("폰", 390, 844, True, SHOT_HOME_M, SHOT_SEL_M)):
            hctx, hp, herrs = open_page(browser, w, h, mobile=mob)
            hp.wait_for_timeout(400)
            hp.evaluate("() => document.querySelector('.mode-card.rhythm').scrollIntoView({block:'center'})")
            hp.wait_for_timeout(250)
            home = hp.evaluate(HOME_JS)
            print(f"   · {tag} 홈 카드: " + json.dumps(home, ensure_ascii=False))
            check(f"{tag} 홈 카드에 난이도 행 없음", home["lanes"] == 0, str(home["lanes"]))
            check(f"{tag} 홈 카드에 📂 불러오기 버튼 없음", home["loadBtn"] == 0, str(home["loadBtn"]))
            check(f"{tag} 🎙 가이드 박자 찍기 남음", home["guide"] and "가이드 박자 찍기" in home["guideText"], json.dumps(home["guideText"], ensure_ascii=False))
            check(f"{tag} 가이드 버튼이 도구 줄을 꽉 채움", abs(home["guideW"] - home["toolsW"]) <= 2, json.dumps([home["guideW"], home["toolsW"]]))
            check(f"{tag} 곡 칩 4개 그대로(기본·빠른·케이팝·체포)",
                  len(home["pills"]) >= 4 and "기본 110" in " ".join(home["pills"])
                  and "빠른 130" in " ".join(home["pills"]) and "케이팝 60초" in " ".join(home["pills"])
                  and "체포하겠어" in " ".join(home["pills"]), json.dumps(home["pills"], ensure_ascii=False))
            check(f"{tag} 싱크 −/+ 남음", home["sync"] == 2 and home["syncLabel"], json.dumps([home["sync"], home["syncLabel"]], ensure_ascii=False))
            check(f"{tag} 시작 ▶ 남음", home["start"] >= 1, str(home["start"]))
            check(f"{tag} 홈 카드 가로 넘침 0", home["cardOver"] <= 0 and home["doc"] <= 0 and home["body"] <= 0,
                  json.dumps([home["cardOver"], home["doc"], home["body"]]))
            check(f"{tag} 홈 카드에 높이 0 인 빈 줄 없음", all(r["h"] > 0 for r in home["rows"]),
                  json.dumps(home["rows"], ensure_ascii=False))
            hp.query_selector('.mode-card.rhythm').screenshot(path=shot_home)
            check(f"{tag} 홈 카드 캡처 저장", os.path.exists(shot_home), shot_home)
            hp.evaluate("() => SK.rhythm.select.open()")
            hp.wait_for_timeout(450)
            sel = hp.evaluate("""() => ({
              showing: SK.rhythm.select.showing(),
              diff: [...document.querySelectorAll('#rselDiff [data-lanes]')].map(b => b.textContent.replace(/\\s+/g, ' ').trim()),
              load: (document.querySelector('#rselLoad') || {}).textContent,
              over: document.documentElement.scrollWidth - innerWidth
            })""")
            print(f"   · {tag} 곡 선택 화면: " + json.dumps(sel, ensure_ascii=False))
            check(f"{tag} 곡 선택 화면에 쉬움·중간·어려움 3개 그대로", len(sel["diff"]) == 3, json.dumps(sel["diff"], ensure_ascii=False))
            check(f"{tag} 곡 선택 화면에 📁 곡 불러오기 그대로", "곡 불러오기" in (sel["load"] or ""), str(sel["load"]))
            check(f"{tag} 곡 선택 화면 가로 넘침 0", sel["over"] <= 0, str(sel["over"]))
            hp.screenshot(path=shot_sel)
            check(f"{tag} 곡 선택 화면 캡처 저장", os.path.exists(shot_sel), shot_sel)
            check(f"{tag} 홈/곡 선택 JS 오류 0건", not herrs, "; ".join(herrs[:3]))
            hctx.close()

        # ---------------------------------------------------------- 🚓 체포하겠어 3차트
        section("9. 🚓 체포하겠어 — 초급 54 · 중급 80 · 어려움 112 (v80 생성 차트)")
        actx, ap, aerrs = open_page(browser)
        ap.evaluate("() => SK.rhythm.select.open()")
        ap.wait_for_timeout(400)
        ap.evaluate("() => SK.rhythm.select.pick('arrest')")
        ap.wait_for_timeout(250)
        counts, stars, meta = {}, {}, {}
        for lanes, key in ((1, "easy"), (2, "normal"), (3, "hard")):
            ap.evaluate(f"() => SK.rhythm.select.lanes({lanes})")
            ap.wait_for_timeout(200)
            st = ap.evaluate("() => SK.rhythm.select.state()")
            counts[key], stars[key], meta[key] = st["noteCount"], st["stars"], st["meta"]
            print(f"   · {st['label']}: {st['noteCount']}개 · ★{st['stars']} · {st['meta']}")
        check("곡 선택 쉬움 54개", counts["easy"] == 54, json.dumps(counts))
        check("곡 선택 중간 80개", counts["normal"] == 80, json.dumps(counts))
        check("곡 선택 어려움 112개", counts["hard"] == 112, json.dumps(counts))
        check("곡 선택 안내문도 박자 54·80·112개",
              "박자 54개" in meta["easy"] and "박자 80개" in meta["normal"] and "박자 112개" in meta["hard"],
              json.dumps(meta, ensure_ascii=False))
        check("난이도별 별점 오름차순", stars["easy"] < stars["normal"] <= stars["hard"],
              json.dumps(stars))
        ap.screenshot(path=os.path.join(SHOTS, "smart-kicker-v80-arrest-112.png"))
        check("🚓 곡 선택 캡처 저장", os.path.exists(os.path.join(SHOTS, "smart-kicker-v80-arrest-112.png")))

        ap.evaluate("() => SK.rhythm.select.lanes(3)")
        ap.wait_for_timeout(150)
        ap.click("#rselStart")
        ap.wait_for_function("() => window.SK.App.run && window.SK.App.run.phase === 'running'", timeout=15000)
        ap.wait_for_timeout(1200)
        run3 = ap.evaluate("""() => ({
          notes: SK.App.run.rhythmChart ? SK.App.run.rhythmChart.notes.length : 0,
          first: SK.App.run.rhythmChart ? SK.App.run.rhythmChart.notes[0] : 0,
          last: SK.App.run.rhythmChart ? SK.App.run.rhythmChart.notes.slice(-1)[0] : 0,
          falling: document.querySelectorAll('#rhythmNotesRed .rc-note').length,
          over: document.documentElement.scrollWidth - innerWidth
        })""")
        print("   · 어려움 실제 경기: " + json.dumps(run3, ensure_ascii=False))
        check("어려움으로 시작하면 실제 차트도 112개", run3["notes"] == 112, str(run3["notes"]))
        check("어려움 차트 첫·끝 노트 6276 / 81465ms", run3["first"] == 6276 and run3["last"] == 81465,
              json.dumps([run3["first"], run3["last"]]))
        check("노트가 실제로 떨어지는 중", run3["falling"] > 0, str(run3["falling"]))
        check("경기 화면 가로 넘침 0", run3["over"] <= 0, str(run3["over"]))
        check("🚓 단계 JS 오류 0건", not aerrs, "; ".join(aerrs[:3]))
        ap.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        ap.wait_for_timeout(300)
        actx.close()
        browser.close()

    # ---------------------------------------------------------- 요약
    section("요약")
    passed = sum(1 for _, ok_, _ in results if ok_)
    print(f"   {passed}/{len(results)} 통과")
    fails = [(n, d) for n, ok_, d in results if not ok_]
    for n, d in fails:
        print("   ✗ " + n + " — " + str(d)[:300])
    print("\n캡처: " + SHOTS)


if __name__ == "__main__":
    main()
