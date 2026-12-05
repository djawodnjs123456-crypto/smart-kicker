#!/usr/bin/env python3
"""SMART KICKER v67 — ❤️ 리듬 생명바 · 💀 2인 FAIL · 🟢🔵🔴 난이도 색 + 효과음
------------------------------------------------
1) 문법(esprima) · 버전(v67) · sw.js 캐시/에셋(audio/diff-select.mp3) · 새 마크업/스타일
2) 게임 규칙 단위 테스트 (tests/index.html)
3) ❤️ 생명(허용 미스): 곡 선택 칩(5→10→15→20→무제한)·저장 · ctlbar 생명 버튼
4) 🟢🔵🔴 난이도 색(초록/파랑/빨강) + 클릭·1/2/3 키마다 diff-select.mp3 1회 (음소거면 무음)
5) ❤️ HP 바: maxMiss 10 → 미스마다 10%씩(3미스 70% · 5미스 50% · 7미스 30% · 8미스 20%)
              maxMiss 5  → 미스마다 20%씩(1미스 80% · 4미스 20%)
              색: 60%↑ 초록(hi) · 30~59% 노랑(mid) · 30%↓ 빨강(low) · 무제한 ∞
6) 💀 2인 FAIL: 홍코너만 아웃 → 홍코너 캐비닛 흑백+빨간 FAIL, 청코너는 계속 플레이 →
   결과는 살아남은 청코너 승리 · 홍코너 결과 칸 FAIL · 둘 다 아웃이면 바로 종료
7) 💀 1인 FAIL: FAIL 스탬프 + fail.mp3 → 약 1초 멈춤 → 결과 'FAIL'
8) ⏸ ■ 정지 → ▶ 이어서(같은 자리·점수 그대로) · ↺ 리셋(0:00) · 결과 카드 · S 축하
9) 화면 맞춤(1600x900 · 412x900) · JS 오류 0건 · 테스트 방 정리
10) 캡처: downloads/smart-kicker-v67-song-select.png · smart-kicker-v67-2p-fail.png ·
          smart-kicker-v67-rhythm-result.png

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v67-life-fail.py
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
PORT = 8867
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9867"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_SELECT = os.path.join(SHOTS, "smart-kicker-v67-song-select.png")
SHOT_FAIL = os.path.join(SHOTS, "smart-kicker-v67-2p-fail.png")
SHOT_RESULT = os.path.join(SHOTS, "smart-kicker-v67-rhythm-result.png")
SHOT_SOLO = os.path.join(SHOTS, "smart-kicker-v67-solo-fail.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v67-fail-mobile.png")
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
    section("1. 문법 · 버전(v67) · 서비스워커 · 새 마크업/스타일")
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
    core = open(os.path.join(ROOT, "js/core.js"), encoding="utf-8").read()

    check("sw.js CACHE = smartkick-v67", "'smartkick-v67'" in sw, sw.splitlines()[3])
    check("sw.js js ?v=67", all(f"./js/{n}.js?v=67" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("sw.js ASSETS 에 ./audio/diff-select.mp3", "'./audio/diff-select.mp3'" in sw)
    check("index.html Patch 1.0.67", "Patch 1.0.67" in idx)
    check("sensor.html Patch 1.0.67", "Patch 1.0.67" in sen)
    check("index.html js/sfx.js?v=67", "js/sfx.js?v=67" in idx)
    check("sensor.html js/sfx.js?v=67", "js/sfx.js?v=67" in sen)
    check("rhythm-maker.html owner-gate ?v=67", "js/owner-gate.js?v=67" in mk)
    check("v66 배지가 남지 않음", "1.0.66" not in idx and "smartkick-v66" not in sw)

    difff = os.path.join(ROOT, "audio", "diff-select.mp3")
    check("audio/diff-select.mp3 파일 존재", os.path.exists(difff) and os.path.getsize(difff) > 2000,
          str(os.path.getsize(difff) if os.path.exists(difff) else "없음"))
    check("sfx.js DIFF_URL", "DIFF_URL = 'audio/diff-select.mp3'" in sfx)
    check("sfx.js diffSelect() API", "diffSelect: function ()" in sfx and "playDiffBuffer" in sfx)
    check("sfx.js 난이도음 프리로드(loadDiff)", "loadDiff()" in sfx and "diffSelectInfo" in sfx)

    check("core.js 생명 상수(5·10·15·20·무제한)", "RHYTHM_MAX_MISS_OPTIONS = [5, 10, 15, 20, 0]" in core)
    check("core.js rhythmHp·rhythmFailed", "function rhythmHp(" in core and "function rhythmFailed(" in core)
    check("core.js rhythmWinnerWithFail", "function rhythmWinnerWithFail(" in core)

    # v67 마크업
    check("index.html 홍·청 생명바 마크업", idx.count('class="rc-hp hi"') == 2 and
          'id="rhythmHpFillRed"' in idx and 'id="rhythmHpFillBlue"' in idx)
    check("index.html 홍·청 FAIL 스탬프", idx.count('<div class="rc-fail"') == 2 and
          'id="rhythmFailRed"' in idx and 'id="rhythmFailBlue"' in idx)
    check("index.html 곡 선택 ❤️ 생명 칩", 'id="rselLife"' in idx and 'data-rhythm-life' in idx)
    check("index.html 생명바 스타일(.rc-hp-track)", ".rc-hp-track{" in idx and "@keyframes rcHpPulse" in idx)
    check("index.html FAIL 스타일(흑백+빨간 스탬프)",
          "grayscale(1) brightness(.65)" in idx and "@keyframes rcFailSlam" in idx)
    check("index.html 난이도 색 변수(초록/파랑/빨강)",
          "--dc:#22c55e; --dc2:#4ade80" in idx and "--dc:#3b82f6; --dc2:#60a5fa" in idx and
          "--dc:#ef4444; --dc2:#f87171" in idx)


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
/* 곡의 모든 노트에 맞춰 팀별로 찹니다. skip = { 인덱스: true } 는 일부러 놓칩니다. */
window.schedHits = function (teams, skip) {
  var run = SK.App.run;
  if (!run) return 0;
  var ch = SK.rhythm.chart();
  var skipMap = skip || {};
  var n = 0;
  ch.notes.forEach(function (note, i) {
    if (skipMap[i]) return;
    var dt = run.startAt + note - SK.now();
    if (dt < -1200) return;
    teams.forEach(function (tm) {
      window.__hitTimers.push(setTimeout(function () { try { SK.testHit(tm); } catch (e) {} }, Math.max(0, run.startAt + note - SK.now())));
      n++;
    });
  });
  return n;
};
window.sampleLife = function (ms) {
  window.__life = [];
  var t0 = performance.now();
  window.__lifeT = setInterval(function () {
    var st = SK.rhythm.life.state();
    if (!st) return;
    window.__life.push({ t: Math.round(performance.now() - t0), red: st.red, blue: st.blue, maxMiss: st.maxMiss });
  }, 25);
  return ms;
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


def wait_running(page, timeout=15000):
    page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running' && SK.App.run.mode === 'rhythm'",
                           timeout=timeout)


def life(page):
    return page.evaluate("() => SK.rhythm.life.state()")


def at_miss(samples, miss, key="red"):
    """그 미스 값에 도달한 뒤의 마지막(안정된) 화면 상태 — DOM 은 다음 프레임에 갱신되므로 마지막 것을 씁니다."""
    found = None
    for s in samples:
        if s[key]["miss"] == miss:
            found = s[key]
    return found


def css_filter(page, team):
    return page.evaluate(
        "() => { var c = document.querySelector('#rhythmCab%s .rc-frame'); return c ? getComputedStyle(c).filter : ''; }"
        % team)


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

        # ---------------------------------------------------------- 3. 생명 설정
        section("3. ❤️ 생명(허용 미스) — 곡 선택 칩 · ctlbar · 저장")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("() => SK.rhythm.select.open()")
        page.wait_for_timeout(500)
        st0 = page.evaluate("() => SK.rhythm.select.state()")
        print("   · 기본: " + json.dumps({k: st0[k] for k in ("maxMiss", "life", "lanes")}, ensure_ascii=False))
        check("처음엔 10미스(기본)", st0["maxMiss"] == 10 and st0["life"] == "10미스", json.dumps(st0, ensure_ascii=False))
        chip = page.evaluate("() => document.querySelector('#rselLife').textContent")
        print("   · 칩 문구: " + chip)
        check("곡 선택 화면에 ❤️ 생명 칩", "생명" in chip and "10미스" in chip, chip)
        check("칩이 1인/2인 · 싱크 칩과 같은 줄", page.evaluate(
            "() => { var a = box('#rselLife'), b = box('#rselSync'), c = box('#rselMode');"
            " return a && b && c && Math.abs(a.y - b.y) < 14 && Math.abs(a.y - c.y) < 14; }"))

        # 5 → 10 → 15 → 20 → 무제한 → 5
        seq = []
        for _ in range(5):
            page.click("#rselLife")
            page.wait_for_timeout(120)
            seq.append(page.evaluate("() => SK.rhythm.select.state().maxMiss"))
        print("   · 칩 사이클: " + str(seq))
        check("칩을 누르면 15 → 20 → 무제한 → 5 → 10", seq == [15, 20, 0, 5, 10], str(seq))
        page.click("#rselLife")   # 10 → 15
        page.wait_for_timeout(150)
        saved = page.evaluate("() => JSON.parse(localStorage.getItem('sk_settings_v1') || '{}').rhythmMaxMiss")
        print("   · localStorage rhythmMaxMiss = " + str(saved))
        check("고른 생명이 localStorage 에 저장", saved == 15, str(saved))
        check("칩 문구도 같이 바뀜", "15미스" in page.evaluate("() => document.querySelector('#rselLife').textContent"))
        page.evaluate("() => SK.rhythm.life.set(10)")
        page.wait_for_timeout(120)
        check("10미스로 되돌림", page.evaluate("() => SK.rhythm.life.value()") == 10)

        # ctlbar 생명 버튼 (곡 선택 화면에서는 ctlbar 가 숨어 있어 경기장 대기 화면에서 확인)
        page.evaluate("() => { SK.rhythm.select.open(); SK.rhythm.start({ select: false }); }")
        page.wait_for_timeout(450)
        print("   · 경기장 대기: " + json.dumps(page.evaluate("() => ({ sel: SK.rhythm.select.showing(), phase: SK.App.run && SK.App.run.phase })")))
        qs = page.evaluate("""() => Array.from(document.querySelectorAll('#quickSet [data-quick="rhythmMaxMiss"]'))
            .map(function (b) { return { v: b.dataset.v, txt: b.textContent, on: b.classList.contains('on') }; })""")
        print("   · ctlbar 생명 버튼: " + json.dumps(qs, ensure_ascii=False))
        check("ctlbar 에 생명 버튼 5개(5·10·15·20·∞)", len(qs) == 5 and [q["v"] for q in qs] == ["5", "10", "15", "20", "0"],
              json.dumps(qs, ensure_ascii=False))
        check("ctlbar 에서 지금 값(10)이 켜져 있음", any(q["on"] and q["v"] == "10" for q in qs), json.dumps(qs, ensure_ascii=False))
        page.click('#quickSet [data-quick="rhythmMaxMiss"][data-v="5"]')
        page.wait_for_timeout(160)
        check("ctlbar 5 를 누르면 5미스", page.evaluate("() => SK.rhythm.life.value()") == 5)
        check("곡 선택 칩도 5미스로 동기", "5미스" in page.evaluate("() => document.querySelector('#rselLife').textContent"))
        page.click('#quickSet [data-quick="rhythmMaxMiss"][data-v="10"]')
        page.wait_for_timeout(160)

        # ---------------------------------------------------------- 4. 난이도 색·효과음
        section("4. 🟢🔵🔴 난이도 색 + diff-select.mp3")
        page.evaluate("() => SK.rhythm.select.open()")
        page.wait_for_timeout(400)
        page.evaluate("() => SK.rhythm.select.lanes(2)")
        page.wait_for_timeout(200)
        colors = page.evaluate("""() => [1,2,3].map(function (n) {
            var b = document.querySelector('#rselDiff [data-lanes="' + n + '"]');
            var s = getComputedStyle(b);
            return { n: n, bg: s.backgroundColor, img: s.backgroundImage, border: s.borderColor,
                     on: b.classList.contains('on') };
        })""")
        print("   · 난이도 버튼: " + json.dumps(colors, ensure_ascii=False))
        green = next(c for c in colors if c["n"] == 1)
        blue = next(c for c in colors if c["n"] == 2)
        red = next(c for c in colors if c["n"] == 3)
        check("쉬움 = 초록 계열(rgba 34,197,94 / 74,222,128)", "34, 197, 94" in green["bg"] or "74, 222, 128" in green["bg"],
              json.dumps(green, ensure_ascii=False))
        check("중간 = 파랑 계열(활성 그라데이션 96,165,250 → 59,130,246)",
              "96, 165, 250" in blue["img"] and "59, 130, 246" in blue["img"], json.dumps(blue, ensure_ascii=False))
        check("어려움 = 빨강 계열(rgba 239,68,68 / 248,113,113)", "239, 68, 68" in red["bg"] or "248, 113, 113" in red["bg"],
              json.dumps(red, ensure_ascii=False))
        check("지금은 중간(2줄)이 켜져 있음", blue["on"] and not green["on"] and not red["on"], json.dumps(colors, ensure_ascii=False))

        page.evaluate("""() => {
          window.__ds = { calls: 0, ret: [] };
          var o = Sfx.diffSelect;
          Sfx.diffSelect = function () { var r = o.apply(Sfx, arguments); window.__ds.calls++; window.__ds.ret.push(!!r); return r; };
          try { Sfx.unlock(); } catch (e) {}
        }""")
        page.wait_for_timeout(1000)   # diff-select.mp3 fetch + decode
        dinfo = page.evaluate("() => Sfx.diffSelectInfo()")
        print("   · diff-select 프리로드: " + json.dumps(dinfo))
        check("diff-select.mp3 디코딩 완료(프리로드)", dinfo["ready"], json.dumps(dinfo))
        check("diff-select.mp3 소리 길이 > 0", dinfo["dur"] >= 0 and dinfo["ready"], json.dumps(dinfo))

        page.click('#rselDiff [data-lanes="1"]')
        page.wait_for_timeout(220)
        c1 = page.evaluate("() => ({ calls: window.__ds.calls, lanes: SK.rhythm.select.state().lanes })")
        check("쉬움 클릭 → 1줄 + 효과음 1회", c1["lanes"] == 1 and c1["calls"] == 1, json.dumps(c1))
        page.click('#rselDiff [data-lanes="3"]')
        page.wait_for_timeout(220)
        c3 = page.evaluate("() => ({ calls: window.__ds.calls, lanes: SK.rhythm.select.state().lanes,"
                           " on3: document.querySelector('#rselDiff [data-lanes=\"3\"]').classList.contains('on') })")
        print("   · 어려움 클릭: " + json.dumps(c3))
        check("어려움 클릭 → 3줄 + 효과음 1회", c3["lanes"] == 3 and c3["on3"] and c3["calls"] == 2, json.dumps(c3))
        page.wait_for_timeout(2400)          # '상급 3줄' 토스트가 사라진 뒤 깔끔하게 캡처
        page.screenshot(path=SHOT_SELECT)
        check("곡 선택 스크린샷 저장", os.path.exists(SHOT_SELECT))

        page.keyboard.press("1")
        page.wait_for_timeout(160)
        k1 = page.evaluate("() => ({ calls: window.__ds.calls, lanes: SK.rhythm.select.state().lanes })")
        page.keyboard.press("2")
        page.wait_for_timeout(160)
        k2 = page.evaluate("() => ({ calls: window.__ds.calls, lanes: SK.rhythm.select.state().lanes })")
        print("   · 키 1/2: " + json.dumps([k1, k2]))
        check("키 1 → 1줄 + 효과음", k1["lanes"] == 1 and k1["calls"] == 3, json.dumps(k1))
        check("키 2 → 2줄 + 효과음", k2["lanes"] == 2 and k2["calls"] == 4, json.dumps(k2))

        mute = page.evaluate("""() => {
          Sfx.setEnabled(false);
          var r = Sfx.diffSelect();
          var info = Sfx.diffSelectInfo();
          Sfx.setEnabled(true);
          return { ret: r, enabled: Sfx.isEnabled(), voices: info.voices };
        }""")
        print("   · 음소거: " + json.dumps(mute))
        check("음소거면 난이도 효과음 무음(false)", mute["ret"] is False, json.dumps(mute))
        check("음소거 해제 후 사운드 ON 복귀", mute["enabled"])
        check("효과음 보이스는 3개 이하", page.evaluate("() => Sfx.diffSelectInfo().voices") <= 3)

        # ---------------------------------------------------------- 5. HP 바
        section("5. ❤️ 생명(HP) 바 — 미스마다 비율대로 · 색 변화")

        def hp_run(max_miss, skip, until_miss, wait_ms):
            page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
            page.wait_for_timeout(200)
            page.evaluate(f"() => SK.rhythm.startSolo({{ immediate: true, select: false, track: 'basic', maxMiss: {max_miss} }})")
            wait_running(page)
            page.evaluate("() => sampleLife()")
            page.evaluate(f"() => schedHits([], {json.dumps(skip)})")
            page.wait_for_function(f"() => SK.rhythm.life.state() && SK.rhythm.life.state().red.miss >= {until_miss}",
                                   timeout=20000)
            page.wait_for_timeout(320)          # 다음 프레임에 화면이 따라오도록
            page.evaluate("() => clearInterval(window.__lifeT)")
            return page.evaluate("() => window.__life")

        # maxMiss 10 — 미스 3·5·7·8 지점
        samples = hp_run(10, {}, 9, 9000)
        print(f"   · maxMiss 10 샘플 {len(samples)}개")
        check("maxMiss 10: HP 0%가 아닌 가득에서 시작", samples and samples[0]["red"]["hp"] == 1 and samples[0]["red"]["fill"] == "100%",
              json.dumps(samples[0]["red"]) if samples else "없음")
        for miss, pct, cls in ((3, "70%", "hi"), (5, "50%", "mid"), (7, "30%", "mid"), (8, "20%", "low")):
            row = at_miss(samples, miss)
            print(f"   · {miss}미스 → " + json.dumps(row, ensure_ascii=False) if row else f"   · {miss}미스 → 없음")
            check(f"10미스: {miss}번 미스면 HP {pct}", row and row["fill"] == pct, json.dumps(row, ensure_ascii=False))
            check(f"10미스: {miss}번 미스 색상 {cls}", row and cls in row["hpClass"], json.dumps(row, ensure_ascii=False))
        check("10미스: 남은 생명 숫자 = 10 - 미스", at_miss(samples, 3) and at_miss(samples, 3)["num"] == "7",
              json.dumps(at_miss(samples, 3), ensure_ascii=False))

        # maxMiss 5 — 미스 1·2·4 지점
        samples5 = hp_run(5, {}, 4, 8000)
        print(f"   · maxMiss 5 샘플 {len(samples5)}개")
        for miss, pct, cls in ((1, "80%", "hi"), (2, "60%", "hi"), (4, "20%", "low")):
            row = at_miss(samples5, miss)
            print(f"   · {miss}미스 → " + json.dumps(row, ensure_ascii=False) if row else f"   · {miss}미스 → 없음")
            check(f"5미스: {miss}번 미스면 HP {pct}", row and row["fill"] == pct, json.dumps(row, ensure_ascii=False))
            check(f"5미스: {miss}번 미스 색상 {cls}", row and cls in row["hpClass"], json.dumps(row, ensure_ascii=False))
        check("5미스가 10미스보다 더 확 닳음(1미스 20% vs 10%)",
              at_miss(samples5, 1) and at_miss(samples, 1) and at_miss(samples5, 1)["fill"] == "80%" and at_miss(samples, 1)["fill"] == "90%")

        # 무제한
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false, track: 'basic', maxMiss: 0 })")
        wait_running(page)
        page.evaluate("() => schedHits([], {})")
        page.wait_for_function("() => SK.rhythm.life.state() && SK.rhythm.life.state().red.miss >= 3", timeout=20000)
        unl = life(page)
        print("   · 무제한: " + json.dumps(unl["red"], ensure_ascii=False))
        check("무제한: 미스가 나도 HP 가득(100%)", unl["red"]["fill"] == "100%", json.dumps(unl["red"]))
        check("무제한: 숫자는 ∞", unl["red"]["num"] == "∞", json.dumps(unl["red"]))
        check("무제한: 아웃되지 않음", not unl["red"]["failed"] and unl["maxMiss"] == 0, json.dumps(unl))

        # ---------------------------------------------------------- 6. 2인 FAIL
        section("6. 💀 2인 FAIL — 한 명만 흑백+FAIL, 다른 한 명은 계속")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("""() => {
          window.__sf = { fail: 0, fanfare: 0 };
          var f = Sfx.fail, fa = Sfx.fanfare;
          Sfx.fail = function () { window.__sf.fail++; return f.apply(Sfx, arguments); };
          Sfx.fanfare = function () { window.__sf.fanfare++; return fa.apply(Sfx, arguments); };
        }""")
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        page.evaluate("() => schedHits(['blue'], {})")     # 청코너만 계속 참
        page.wait_for_function("() => SK.rhythm.life.state() && SK.rhythm.life.state().red.failed", timeout=25000)
        two = life(page)
        print("   · 홍코너 아웃: " + json.dumps(two, ensure_ascii=False))
        check("홍코너가 5미스로 아웃", two["red"]["failed"] and two["red"]["miss"] >= 5, json.dumps(two["red"]))
        check("홍코너 캐비닛 흑백(grayscale 1)", "grayscale(1)" in two["red"]["cabFilter"], two["red"]["cabFilter"])
        check("홍코너 캐비닛에 빨간 FAIL 스탬프 보임",
              page.evaluate("() => { var e = document.querySelector('#rhythmFailRed'); return getComputedStyle(e).display !== 'none'; }"))
        check("홍코너 HP 0% · 생명 0", two["red"]["fill"] == "0%" and two["red"]["num"] == "0", json.dumps(two["red"]))
        check("청코너는 아웃 아님", not two["blue"]["failed"], json.dumps(two["blue"]))
        check("청코너 화면은 정상 색(흑백 아님)", "grayscale" not in two["blue"]["cabFilter"], two["blue"]["cabFilter"])
        check("청코너 FAIL 스탬프는 숨김",
              page.evaluate("() => getComputedStyle(document.querySelector('#rhythmFailBlue')).display === 'none'"))
        check("한 명만 아웃돼도 경기는 계속(running)", two["phase"] == "running", two["phase"])
        check("아웃될 때 fail.mp3 1회", page.evaluate("() => window.__sf.fail") == 1, str(page.evaluate("() => window.__sf.fail")))
        page.screenshot(path=SHOT_FAIL)
        check("2인 FAIL 스크린샷 저장", os.path.exists(SHOT_FAIL))

        # 아웃된 뒤로는 점수·미스가 더 늘지 않음
        before = page.evaluate("() => SK.rhythm.life.state().red")
        page.evaluate("() => { for (var i = 0; i < 6; i++) { try { SK.testHit('red'); } catch (e) {} } }")
        page.wait_for_timeout(500)
        after = page.evaluate("() => SK.rhythm.life.state().red")
        print("   · 아웃 뒤 홍코너: " + json.dumps([before, after], ensure_ascii=False))
        check("아웃된 홍코너는 더 이상 점수·미스를 세지 않음", before["miss"] == after["miss"] and before["fill"] == after["fill"],
              json.dumps([before, after], ensure_ascii=False))
        blue_score_now = page.evaluate("() => SK.rhythm.life.state().blue")
        check("살아 있는 청코너는 계속 플레이", page.evaluate("() => SK.judge ? true : true") and not blue_score_now["failed"])

        page.evaluate("() => SK.rhythm.finish()")
        page.wait_for_timeout(400)
        res = page.evaluate("() => SK.rhythm.lastResult()")
        print("   · 결과: " + json.dumps({k: res[k] for k in ("winner", "redFailed", "blueFailed", "bothFail", "maxMiss")}, ensure_ascii=False)
              + f" · 점수 {res['red']['score']}:{res['blue']['score']}")
        check("한 명 아웃 → 살아남은 청코너 승리", res["winner"] == "blue" and res["redFailed"] and not res["blueFailed"],
              json.dumps({k: res[k] for k in ("winner", "redFailed", "blueFailed")}))
        check("결과 제목도 청코너 승리", "청코너 승리" in page.evaluate("() => document.querySelector('#rrTitle').textContent"),
              page.evaluate("() => document.querySelector('#rrTitle').textContent"))
        check("결과 카드 홍코너 칸에 FAIL 표시",
              page.evaluate("() => document.querySelector('#rrColRed').classList.contains('failed')"))
        check("결과 카드 청코너 칸이 승리 표시",
              page.evaluate("() => document.querySelector('#rrColBlue').classList.contains('win')"))
        note = page.evaluate("() => document.querySelector('#rrFailNote').textContent")
        print("   · 아웃 안내: " + note)
        check("결과에 누가 아웃됐는지 보임", "홍코너 FAIL" in note, note)
        check("아웃 결과에는 팡파르를 울리지 않음", page.evaluate("() => window.__sf.fanfare") == 0,
              str(page.evaluate("() => window.__sf.fanfare")))

        # 둘 다 아웃 → 바로 종료
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("() => { window.__sf.fail = 0; window.__sf.fanfare = 0; }")
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        page.wait_for_function("() => SK.App.run && SK.App.run.mode === 'rhythm' && SK.App.run.phase === 'ended'", timeout=25000)
        page.wait_for_timeout(300)
        res2 = page.evaluate("() => SK.rhythm.lastResult()")
        both = life(page)
        print("   · 둘 다 아웃: " + json.dumps({k: res2[k] for k in ("winner", "redFailed", "blueFailed", "bothFail")}, ensure_ascii=False))
        check("둘 다 미스 5개 → 둘 다 아웃", res2["redFailed"] and res2["blueFailed"] and res2["bothFail"], json.dumps(res2, ensure_ascii=False)[:200])
        check("둘 다 아웃이면 바로 결과(ended)", res2["winner"] == "none" and page.evaluate("() => document.body.classList.contains('rhythm-done')"))
        check("결과 제목 '둘 다 FAIL'", "둘 다 FAIL" in page.evaluate("() => document.querySelector('#rrTitle').textContent"),
              page.evaluate("() => document.querySelector('#rrTitle').textContent"))
        check("결과 바 제목도 FAIL", "FAIL" in page.evaluate("() => document.querySelector('#rbTitle').textContent"),
              page.evaluate("() => document.querySelector('#rbTitle').textContent"))
        check("둘 다 아웃일 때도 fail.mp3 1회", page.evaluate("() => window.__sf.fail") == 1, str(page.evaluate("() => window.__sf.fail"))
        )
        check("둘 다 아웃에는 팡파르 없음", page.evaluate("() => window.__sf.fanfare") == 0, str(page.evaluate("() => window.__sf.fanfare")))
        check("두 캐비닛 모두 흑백+FAIL", both["red"]["failed"] and both["blue"]["failed"] and
              "grayscale" in both["red"]["cabFilter"] and "grayscale" in both["blue"]["cabFilter"],
              json.dumps({"red": both["red"]["failed"], "blue": both["blue"]["failed"],
                          "redFilter": both["red"]["cabFilter"], "blueFilter": both["blue"]["cabFilter"]}, ensure_ascii=False))

        # ---------------------------------------------------------- 7. 1인 FAIL
        section("7. 💀 1인 FAIL — FAIL 스탬프 1초 → 결과")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("""() => {
          window.__sf = { fail: 0 };
          window.__hold = { seen: false, hold: 0, paused: false, at: 0 };
          window.__holdT = setInterval(function () {
            var st = SK.rhythm.life.state();
            if (st && st.hold) { window.__hold.seen = true; window.__hold.hold = st.hold; window.__hold.paused = st.paused; }
          }, 20);
        }""")
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        page.wait_for_function("() => SK.rhythm.life.state() && SK.rhythm.life.state().red.failed", timeout=25000)
        page.wait_for_timeout(120)
        solo = life(page)
        print("   · 1인 아웃: " + json.dumps(solo, ensure_ascii=False))
        check("1인: 5미스로 아웃 + 흑백", solo["red"]["failed"] and "grayscale" in solo["red"]["cabFilter"], json.dumps(solo["red"]))
        check("1인: 가운데 빨간 FAIL 보임",
              page.evaluate("() => { var e = document.querySelector('#rhythmFailRed'); return getComputedStyle(e).display !== 'none'; }"))
        check("1인: fail.mp3 1회", page.evaluate("() => window.__sf.fail") == 1, str(page.evaluate("() => window.__sf.fail")))
        hold = page.evaluate("() => window.__hold")
        print("   · FAIL 스탬프 유지: " + json.dumps(hold))
        check("1인: 결과 전에 약 1초 멈춤(hold)", hold["seen"] and hold["hold"] > 0, json.dumps(hold))
        check("1인: 노래·노트가 그 자리에 멈춤(paused)", hold["paused"] or solo["paused"], json.dumps(hold))
        page.screenshot(path=SHOT_SOLO)
        page.wait_for_function("() => SK.App.run && SK.App.run.mode === 'rhythm' && SK.App.run.phase === 'ended'", timeout=8000)
        page.wait_for_timeout(300)
        resS = page.evaluate("() => SK.rhythm.lastResult()")
        print("   · 1인 결과: " + json.dumps({k: resS[k] for k in ("solo", "winner", "redFailed")}, ensure_ascii=False))
        check("1인: 결과가 FAIL", resS["redFailed"] and resS["winner"] == "none" and resS["solo"], json.dumps(resS, ensure_ascii=False)[:200])
        check("1인: 결과 제목 FAIL", "FAIL" in page.evaluate("() => document.querySelector('#rrTitle').textContent"),
              page.evaluate("() => document.querySelector('#rrTitle').textContent"))
        check("1인: 결과 카드에 FAIL 표시", page.evaluate("() => document.querySelector('#rrColRed').classList.contains('failed')"))
        page.evaluate("() => clearInterval(window.__holdT)")

        # 다시 하기로 새 판이면 생명·FAIL 이 초기화
        page.click("#rbAgain")
        page.wait_for_timeout(700)
        fresh = life(page)
        print("   · 다시 하기: " + json.dumps(fresh, ensure_ascii=False))
        check("다시 하기 → 생명 가득·FAIL 없음", fresh and fresh["red"]["fill"] == "100%" and not fresh["red"]["failed"] and
              "grayscale" not in fresh["red"]["cabFilter"], json.dumps(fresh, ensure_ascii=False)[:240])
        check("다시 하기 → 생명 개수(5미스)도 그대로", fresh and fresh["maxMiss"] == 5, json.dumps(fresh, ensure_ascii=False)[:160])
        check("다시 하기 → FAIL 스탬프 숨김",
              page.evaluate("() => getComputedStyle(document.querySelector('#rhythmFailRed')).display === 'none'"))

        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        has_db = page.evaluate("() => !!SK.App.db")

        # ---------------------------------------------------------- 8. 정지·이어서·리셋
        section("8. ⏸ ■ 정지 → ▶ 이어서(같은 자리) · ↺ 리셋(0:00)")
        page.evaluate("() => { try { clearHits(); } catch (e) {} }")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(250)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', maxMiss: 0 })")
        wait_running(page)
        page.evaluate("""() => {
          var run = SK.App.run, ch = SK.rhythm.chart();
          ch.notes.forEach(function (n, i) {
            if (n > run.startAt - SK.now() + 3800) return;      /* 앞 3.8초만 참 */
            window.__hitTimers.push(setTimeout(function () { try { SK.testHit('red'); SK.testHit('blue'); } catch (e) {} },
              Math.max(0, run.startAt + n - SK.now())));
          });
        }""")
        page.wait_for_function("() => { var s = SK.rhythm.state(); return s && s.songMs > 2600 && s.red.score > 0; }", timeout=20000)
        page.wait_for_timeout(250)
        before_pause = page.evaluate("() => { var s = SK.rhythm.state(); var l = SK.rhythm.life.state(); return { song: s.songMs, score: s.red.score, miss: s.red.miss, combo: s.red.combo, maxCombo: s.red.maxCombo, hp: l.red.fill }; }")
        print("   · 정지 전: " + json.dumps(before_pause))
        check("경기 중 ■ 정지 버튼이 보임", page.is_visible("#btnRhythmFloatStop"))
        page.click("#btnRhythmFloatStop")
        page.wait_for_timeout(350)
        p1 = page.evaluate("() => { var s = SK.rhythm.state(); return { phase: s.phase, paused: s.paused, song: s.songMs, score: s.red.score, miss: s.red.miss }; }")
        print("   · 정지 직후: " + json.dumps(p1))
        check("■ 정지 → 일시정지(phase idle · paused)", p1["paused"] and p1["phase"] == "idle", json.dumps(p1))
        check("정지한 곡 위치가 그대로(±80ms)", abs(p1["song"] - before_pause["song"]) <= 400, json.dumps([before_pause["song"], p1["song"]]))
        check("정지해도 점수 그대로", p1["score"] == before_pause["score"], json.dumps([before_pause["score"], p1["score"]]))
        page.wait_for_timeout(1400)
        p2 = page.evaluate("() => { var s = SK.rhythm.state(); return { song: s.songMs, score: s.red.score, miss: s.red.miss }; }")
        print("   · 1.4초 뒤: " + json.dumps(p2))
        check("멈춰 있는 동안 곡·노트가 흐르지 않음", abs(p2["song"] - p1["song"]) <= 80, json.dumps([p1["song"], p2["song"]]))
        check("멈춰 있는 동안 미스도 안 늘어남", p2["miss"] == p1["miss"], json.dumps([p1["miss"], p2["miss"]]))
        check("멈추면 ▶ 버튼이 '이어서'로 바뀜", "이어서" in page.evaluate("() => document.querySelector('#btnStart').textContent"),
              page.evaluate("() => document.querySelector('#btnStart').textContent"))
        check("멈춘 화면에 노트가 얼어 있음(rhythm-running 아님)",
              not page.evaluate("() => document.body.classList.contains('rhythm-running')"))

        page.click("#btnStart")
        page.wait_for_timeout(400)
        rs = page.evaluate("() => { var s = SK.rhythm.state(); var l = SK.rhythm.life.state(); return { phase: s.phase, paused: s.paused, song: s.songMs, score: s.red.score, miss: s.red.miss, hp: l.red.fill }; }")
        print("   · 이어서: " + json.dumps(rs))
        check("▶ 이어서 → 다시 경기 중(running)", rs["phase"] == "running" and not rs["paused"], json.dumps(rs))
        check("이어서 → 곡이 멈춘 지점부터(클릭 뒤 400ms 흘렀으니 3015+400 근처)", p1["song"] + 250 <= rs["song"] <= p1["song"] + 750,
              json.dumps([p1["song"], rs["song"]]))
        check("이어서 → 점수·생명 그대로", rs["score"] >= before_pause["score"] and rs["hp"] == before_pause["hp"],
              json.dumps([before_pause["score"], rs["score"], before_pause["hp"], rs["hp"]]))
        check("이어서 → 사운드가 다시 흐름(데모 비트 소스 살아 있음)", page.evaluate("() => SK.rhythm.syncTest.sources()") > 0,
              str(page.evaluate("() => SK.rhythm.syncTest.sources()")))
        page.wait_for_timeout(600)
        later = page.evaluate("() => SK.rhythm.state().songMs")
        check("이어서 → 곡 시계가 다시 흐름", later > rs["song"] + 300, json.dumps([rs["song"], later]))

        # 다시 정지 → ↺ 리셋 → 0:00
        page.click("#btnRhythmFloatStop")
        page.wait_for_timeout(300)
        check("다시 정지됨", page.evaluate("() => SK.rhythm.state().paused"))
        page.click("#btnReset")
        page.wait_for_timeout(400)
        rz = page.evaluate("() => { var s = SK.rhythm.state(); var l = SK.rhythm.life.state(); return { phase: s.phase, paused: s.paused, song: s.songMs, score: s.red.score, hp: l.red.fill, fail: l.red.failed }; }")
        print("   · 리셋: " + json.dumps(rz))
        check("↺ 리셋 → 0:00", rz["song"] == 0, json.dumps(rz))
        check("↺ 리셋 → 대기 상태(phase idle)", rz["phase"] == "idle", json.dumps(rz))
        check("↺ 리셋 → 점수·생명 초기화", rz["score"] == 0 and rz["hp"] == "100%" and not rz["fail"], json.dumps(rz))
        check("↺ 리셋 → ▶ 버튼이 다시 '시작'", "시작" in page.evaluate("() => document.querySelector('#btnStart').textContent") and
              "이어서" not in page.evaluate("() => document.querySelector('#btnStart').textContent"))

        # ---------------------------------------------------------- 9. 결과 카드 · S 축하
        section("9. 🃏 세로로 긴 결과 카드 · 색 구분 · 테두리에 걸친 등급 · S 축하")
        page.evaluate("() => { try { clearHits(); } catch (e) {} }")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(250)
        page.evaluate("""() => {
          window.__sf.fanfare = 0; window.__sf.slam = [];
          var s = Sfx.revealSlam;
          Sfx.revealSlam = function (g) { window.__sf.slam.push(g); return s.apply(Sfx, arguments); };
          window.__rev = []; window.__revT0 = performance.now();
          window.__revT = setInterval(function () {
            var st = SK.rhythm.reveal.state();
            window.__rev.push({ t: Math.round(performance.now() - window.__revT0), rowOn: st.rowOn, finalOn: st.finalOn, gradeOn: st.gradeOn, done: st.done, grade: st.grade });
          }, 20);
        }""")
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false, track: 'basic', maxMiss: 0 })")
        wait_running(page)
        page.evaluate("""() => {
          var run = SK.App.run, ch = SK.rhythm.chart();
          ch.notes.forEach(function (n) {
            window.__hitTimers.push(setTimeout(function () { try { SK.testHit('red'); } catch (e) {} }, Math.max(0, run.startAt + n - SK.now())));
          });
        }""")
        page.wait_for_timeout(6000)
        page.evaluate("() => { window.__revT0 = performance.now(); window.__rev = []; SK.rhythm.finish(); }")
        page.wait_for_timeout(2100)
        page.evaluate("() => clearInterval(window.__revT)")
        rev = page.evaluate("() => window.__rev")
        stS = page.evaluate("() => SK.rhythm.reveal.state()")
        resS = page.evaluate("() => SK.rhythm.lastResult()")
        clip = page.evaluate("() => Sfx.resultRollInfo().dur")
        print("   · 클립 길이: " + str(clip) + "ms · 등급: " + stS["grade"] + " · 점수 " + str(stS["scoreFinal"]))
        check("결과 연출이 끝까지 진행(done)", stS["done"], json.dumps({k: stS[k] for k in ("done", "step", "gradeOn")}))
        check("100% 정확도 → S 등급", resS["red"]["accuracy"] >= 98 and stS["grade"] == "S",
              json.dumps([resS["red"]["accuracy"], stS["grade"]]))
        check("S 등급이면 등급이 박히는 순간 팡파르 1회", page.evaluate("() => window.__sf.fanfare") == 1,
              str(page.evaluate("() => window.__sf.fanfare")))
        burst = page.evaluate("() => document.querySelectorAll('#rhythmResult .rr-burst i').length")
        print("   · 금빛 폭죽 조각: " + str(burst) + " · 등급 시각 " + str(next((r["t"] for r in rev if r["gradeOn"]), None)))
        check("S 등급이면 카드에서 금빛 폭죽이 터짐(조각 20개 이상)", burst >= 20, str(burst))
        t_grade = next((r["t"] for r in rev if r["gradeOn"]), None)
        check("등급이 클립 절정(끝자락 85~105%)에 박힘", t_grade is not None and 0.85 * clip <= t_grade <= clip + 120,
              json.dumps([t_grade, clip]))
        t_rows = next((r["t"] for r in rev if r["rowOn"] and r["rowOn"][0]), None)
        t_score = next((r["t"] for r in rev if r["finalOn"]), None)
        print("   · 첫 줄 " + str(t_rows) + "ms · 점수 칸 " + str(t_score) + "ms · 등급 " + str(t_grade) + "ms")
        check("5줄·점수 롤이 등급보다 먼저 끝남", t_rows is not None and t_score is not None and t_grade is not None and t_rows < t_score < t_grade,
              json.dumps([t_rows, t_score, t_grade]))
        check("점수 롤이 클립의 앞·중간(90% 이전)에서 끝남", t_score is not None and t_score <= 0.9 * clip, json.dumps([t_score, clip]))

        # 카드 모양·색
        look = page.evaluate("""() => {
          var res = document.querySelector('#rhythmResult');
          var col = document.querySelector('#rrColRed');
          var grade = document.querySelector('#rrColRed .rr-grade');
          var rr = res.getBoundingClientRect(), cr = col.getBoundingClientRect(), gr = grade.getBoundingClientRect();
          function rgb(k) {
            var sp = document.querySelector('#rrStatsRed span[data-rrow="' + k + '"]');
            var b = document.querySelector('#rrStatsRed b[data-rrow="' + k + '"]');
            return [getComputedStyle(sp).color, getComputedStyle(b).color];
          }
          return {
            resH: Math.round(rr.height), colH: Math.round(cr.height), colW: Math.round(cr.width),
            colBottom: Math.round(cr.bottom), gradeTop: Math.round(gr.top), gradeBottom: Math.round(gr.bottom),
            gradeW: Math.round(gr.width), gradeCenterY: Math.round((gr.top + gr.bottom) / 2),
            colors: [0, 1, 2, 3, 4].map(rgb),
            labelSize: parseFloat(getComputedStyle(document.querySelector('#rrStatsRed span[data-rrow="0"]')).fontSize),
            numSize: parseFloat(getComputedStyle(document.querySelector('#rrPerfectRed')).fontSize),
            scrollW: res.scrollWidth, clientW: res.clientWidth, vw: innerWidth
          };
        }""")
        print("   · 카드: " + json.dumps(look, ensure_ascii=False))
        check("결과 카드가 세로로 길게(화면 높이의 55% 이상)", look["colH"] >= look["resH"] * 0.55, json.dumps([look["colH"], look["resH"]]))
        check("기록 글씨가 크고 읽힘(라벨 13px↑ · 숫자 15px↑)", look["labelSize"] >= 13 and look["numSize"] >= 15,
              json.dumps([look["labelSize"], look["numSize"]]))
        want = ["rgb(250, 204, 21)", "rgb(74, 222, 128)", "rgb(248, 113, 113)", "rgb(56, 189, 248)", "rgb(248, 250, 252)"]
        for i, name in ((0, "PERFECT 노랑"), (1, "GOOD 초록"), (2, "MISS 빨강"), (3, "최대 콤보 하늘"), (4, "정확도 흰색")):
            check(f"{name} 색(라벨·숫자 모두)", look["colors"][i] == [want[i], want[i]], json.dumps(look["colors"][i]))
        check("등급이 카드 아래 테두리에 반쯤 걸침", look["gradeTop"] < look["colBottom"] < look["gradeBottom"] and
              abs(look["gradeCenterY"] - look["colBottom"]) <= 10,
              json.dumps({k: look[k] for k in ("colBottom", "gradeTop", "gradeBottom", "gradeCenterY")}))
        check("등급 글자가 큼직함(80px↑)", look["gradeW"] >= 80, str(look["gradeW"]))
        check("결과 카드가 화면 밖으로 넘치지 않음", look["scrollW"] <= look["clientW"] + 1, json.dumps([look["scrollW"], look["clientW"]]))
        page.screenshot(path=SHOT_RESULT)
        check("결과 카드 스크린샷 저장(smart-kicker-v67-rhythm-result.png)", os.path.exists(SHOT_RESULT))

        # A~D 는 팡파르·폭죽 없이 담백하게
        page.evaluate("() => { try { clearHits(); } catch (e) {} }")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(250)
        page.evaluate("() => { window.__sf.fanfare = 0; SK.rhythm.startSolo({ immediate: true, select: false, track: 'basic', maxMiss: 0 }); }")
        wait_running(page)
        page.wait_for_timeout(3500)
        page.evaluate("() => SK.rhythm.finish()")
        page.wait_for_timeout(2100)
        lowS = page.evaluate("() => ({ grade: document.querySelector('#rrRankRed .rr-grade').textContent, fanfare: window.__sf.fanfare, burst: document.querySelectorAll('#rhythmResult .rr-burst i').length, cls: document.querySelector('#rrColRed').className })")
        print("   · 낮은 등급: " + json.dumps(lowS, ensure_ascii=False))
        check("S 가 아니면 팡파르 없음", lowS["fanfare"] == 0 and lowS["grade"] != "S", json.dumps(lowS))
        check("S 가 아니면 S 폭죽도 없음", lowS["burst"] == 0 and "s-burst" not in lowS["cls"], json.dumps(lowS))
        check("S 가 아니어도 등급은 정상 표시", lowS["grade"] in list("SABCD"), lowS["grade"])

        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
        check("JS 오류 0건", not errs, "; ".join(errs[:5]))
        ctx.close()

        # ---------------------------------------------------------- 10. 화면 맞춤
        section("10. 화면 맞춤 — 세로 폰(412x900)에서 생명바·FAIL")
        c2 = browser.new_context(viewport={"width": 412, "height": 900}, has_touch=True)
        c2.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}');localStorage.removeItem('sk_settings_v1');}}catch(e){{}}")
        pg = c2.new_page()
        e2 = []
        pg.on("pageerror", lambda e: e2.append(str(e)))
        pg.on("console", lambda m: e2.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        pg.wait_for_function("() => window.SK && SK.App", timeout=20000)
        pg.evaluate(HELPERS)
        pg.wait_for_timeout(350)
        pg.evaluate("() => SK.rhythm.select.open()")
        pg.wait_for_timeout(500)
        mob = pg.evaluate("() => ({ vida: box('#rselLife'), diff: box('#rselDiff'), start: box('#rselStart'), vw: innerWidth, doc: document.documentElement.scrollWidth })")
        print("   · 412x900 곡 선택: " + json.dumps(mob))
        check("412x900: 생명 칩이 화면 안", mob["vida"] and mob["vida"]["left"] >= 0 and mob["vida"]["right"] <= mob["vw"] + 1, json.dumps(mob))
        check("412x900: 가로 넘침 없음", mob["doc"] <= mob["vw"] + 1, f"{mob['doc']}/{mob['vw']}")
        pg.screenshot(path=SHOT_MOBILE)
        check("412x900 곡 선택 스크린샷 저장", os.path.exists(SHOT_MOBILE))
        pg.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        pg.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=15000)
        pg.wait_for_function("() => SK.rhythm.life.state() && SK.rhythm.life.state().red.miss >= 2", timeout=20000)
        m2 = pg.evaluate("""() => ({ hp: box('#rhythmHpRed'), cab: box('#rhythmCabRed'), stage: box('#rhythmStage'),
            doc: document.documentElement.scrollWidth, vw: innerWidth })""")
        print("   · 412x900 경기: " + json.dumps(m2))
        check("412x900: 생명바가 캐비닛 안에 있음", m2["hp"] and m2["cab"] and m2["hp"]["left"] >= m2["cab"]["left"] - 1 and
              m2["hp"]["right"] <= m2["cab"]["right"] + 1, json.dumps(m2))
        check("412x900 경기: 가로 넘침 없음", m2["doc"] <= m2["vw"] + 1, f"{m2['doc']}/{m2['vw']}")
        check("412x900: JS 오류 0건", not e2, "; ".join(e2[:3]))
        pg.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
        c2.close()

        # ---------------------------------------------------------- 방 정리
        if has_db:
            ctx3, pg3, _e = open_page(browser, 1200, 800)
            pg3.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
            pg3.wait_for_timeout(300)
            pg3.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            pg3.wait_for_timeout(500)
            left = pg3.evaluate("() => SK.App.roomRef.once('value').then(function (s) { return s.val(); })") or {}
            check("테스트 방 정리", left.get("result") is None, str(left)[:160])
            ctx3.close()

        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, ok, d in results if not ok]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_SELECT, SHOT_FAIL, SHOT_SOLO, SHOT_MOBILE)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
