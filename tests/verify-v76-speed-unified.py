#!/usr/bin/env python3
"""SMART KICKER v76 — ⏱️ 리듬 낙하 속도 세 난이도 모두 2.0초로 통일
==========================================================================
"에? 아니 왜 굳이 빨리떨어지게해 속도는 그대로두고 개수만 많이하는거지"
→ 쉬움·중간·어려움 모두 노트가 **2.0초**에 떨어지고(박자 찍기 미리보기와 같은 속도),
  난이도는 **노트 개수(차트)** 로만 갈립니다.

① 문법(esprima) · 버전(Patch 1.0.76 · ?v=76) · sw.js(smartkick-v76) · v75 흔적 없음
② core.js — rhythmApproachMs(1·2·3) = 2000 · 난이도 표에 2400/1500 없음 · '고속' 표기 없음
③ 게임 규칙 단위 테스트 (tests/index.html)
④ 💿 곡 선택 — 세 난이도 approachMs 2000 · 박자 개수(체포하겠어 55/73/104 · 케이팝 32/63/105 · 기본 37/64/64)
   · 난이도 버튼 툴팁이 "2.0초" · 별점은 그대로(1~5)
⑤ ▶ 게임 안 — 눈에 보이는 노트의 실제 낙하 px/ms 가 세 난이도 **모두 같고** hitY/2000 과 일치
   · 난이도마다 노트 개수는 그대로 다름 · 판정 폭은 예전 그대로
⑥ 캡처 · JS 오류 0건 · 테스트 방 정리

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v76-speed-unified.py
"""
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import threading
import wave

import numpy as np

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8876
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9876"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_SELECT = os.path.join(SHOTS, "smart-kicker-v76-select-2s.png")
SHOT_GAME = os.path.join(SHOTS, "smart-kicker-v76-rhythm-2s.png")
SHOT_EASY = os.path.join(SHOTS, "smart-kicker-v76-select-easy.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"

WANT_APPROACH = 2000
# 곡별 난이도 노트 수 (v76 에서도 그대로)
WANT_NOTES = {
    "arrest": {1: 50, 2: 76, 3: 114},
    "kpop": {1: 32, 2: 63, 3: 105},
    "basic": {1: 37, 2: 64, 3: 64},
    "fast": {1: 50, 2: 86, 3: 86},
}
JUDGE = {1: [220, 380], 2: [180, 320], 3: [140, 250]}

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 74 + "\n" + t + "\n" + "=" * 74)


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



# ---------------------------------------------------------------- 음원 분석 (체포하겠어 차트 검증)
def decode_audio(path, out_wav):
    """audio/arrest-83s.mp3 → 모노 22.05kHz WAV (ffmpeg) → float 배열"""
    import imageio_ffmpeg
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([exe, "-y", "-hide_banner", "-loglevel", "error", "-i", path,
                    "-ac", "1", "-ar", "22050", "-f", "wav", out_wav], check=True)
    w = wave.open(out_wav, "rb")
    sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    w.close()
    return x, sr


def onset_peaks(path):
    """스펙트럼 플럭스(타격) 피크 — 차트 노트가 정말 노래의 타격 위에 있는지 재는 기준"""
    wav = os.path.join(WS, "tmp", "arrest", "verify-arrest.wav")
    os.makedirs(os.path.dirname(wav), exist_ok=True)
    x, sr = decode_audio(path, wav)
    hop, win = 256, 1024
    frames = 1 + (len(x) - win) // hop
    idx = np.arange(win)[None, :] + hop * np.arange(frames)[:, None]
    mag = np.abs(np.fft.rfft(x[idx] * np.hanning(win)[None, :], axis=1))
    flux = np.maximum(np.diff(np.log1p(10 * mag), axis=0), 0).sum(axis=1)
    t = hop * (np.arange(frames - 1) + 0.5) / sr          # 초
    fs = np.convolve(flux, np.ones(3) / 3, mode="same")
    W = int(0.5 / (t[1] - t[0]))
    med = np.array([np.median(fs[max(0, i - W):i + W]) for i in range(len(fs))])
    thr = med * 1.25 + 2.0
    peaks = [i for i in range(1, len(fs) - 1) if fs[i] >= thr[i] and fs[i] >= fs[i - 1] and fs[i] > fs[i + 1]]
    mind = int(0.03 / (t[1] - t[0]))
    out = []
    for q in peaks:
        if not out or q - out[-1] >= mind:
            out.append(q)
        elif fs[q] > fs[out[-1]]:
            out[-1] = q
    return t[np.array(out)] * 1000.0, fs, t * 1000.0, len(x) / sr


# ---------------------------------------------------------------- 1. 문법·버전·값
def syntax_check():
    section("1. 문법 · 버전(v76) · 서비스워커 · core.js 낙하 속도")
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
    core = open(os.path.join(ROOT, "js", "core.js"), encoding="utf-8").read()

    check("sw.js CACHE = smartkick-v76", "'smartkick-v76'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=76", all(f"./js/{n}.js?v=76" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.76", "Patch 1.0.76" in idx)
    check("index.html js ?v=76", all(f"js/{n}.js?v=76" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.76", "SMART KICKER · Patch 1.0.76" in sen)
    check("sensor.html js ?v=76", all(f"js/{n}.js?v=76" in sen for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("rhythm-maker.html owner-gate ?v=76", "js/owner-gate.js?v=76" in mk)
    check("v75 표기 남음 없음", not any(x in t for t in (idx, sen, mk, sw)
                                      for x in ("?v=75", "1.0.75", "smartkick-v75")))

    # 🔒 난이도 표의 낙하 속도가 모두 2000
    approach = re.findall(r"approachMs:\s*(\d+)", core)
    check("core: 난이도 표 approachMs 가 모두 2000", approach and set(approach) == {"2000"}, str(approach))
    check("core: 2400/1500 낙하 값이 사라짐", "approachMs: 2400" not in core and "approachMs: 1500" not in core)
    check("core: 어려움 부제에 '고속' 없음", "sub: '고속'" not in core)
    check("core: 어려움 부제 = 도전", "label: '어려움', sub: '도전'" in core)
    check("index: '2.4초' 표기 없음", "2.4초" not in idx)
    check("index: '1.5초 낙하' 표기 없음", "1.5초 낙하" not in idx)
    check("index: '1.5초로 빠르게' 표기 없음", "1.5초로 빠르게" not in idx)
    check("index: 어려움 버튼 부제가 '도전'", "어려움<em>도전</em>" in idx)
    check("index: '고속' 표기 없음", "고속" not in idx)
    check("index: 도움말이 세 난이도 2.0초를 설명", "세 난이도 모두 2.0초로 똑같고" in idx)
    check("rhythm-maker: 미리보기 낙하 2.0초 그대로", "approachMs: 2000" in mk)


# ---------------------------------------------------------------- 페이지 안 도우미
HELPERS = r"""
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
/* 세 난이도의 낙하 속도·판정 폭을 core 에서 바로 읽기 */
window.diffTable = function () {
  var C = window.GameCore;
  var out = {};
  [1, 2, 3].forEach(function (ln) {
    var d = C.rhythmDiff(ln);
    out[ln] = { label: d.label, sub: d.sub, approachMs: d.approachMs,
                approach: C.rhythmApproachMs(ln), perfectMs: C.rhythmPerfectMs(ln), goodMs: C.rhythmGoodMs(ln) };
  });
  return out;
};
/* 노트가 실제로 떨어지는 속도(px/ms) — 눈에 보이는 노트 두 개의 높이 차이 ÷ 박자 차이 */
window.noteSpeed = function () {
  var st = SK.rhythm.state();
  if (!st) return null;
  var els = SK.rhythm.notes('red');
  var ch = SK.rhythm.chart();
  var road = document.querySelector('#rhythmRoadRed');
  var h = road ? road.clientHeight : 1;
  var hitY = h * 0.86;
  var vis = [];
  for (var i = 0; i < els.length; i++) {
    var e = els[i];
    if (e.display === 'none' || e.y === null) continue;
    if (e.y > 1 && e.y < hitY - 1) vis.push({ i: i, y: e.y, t: ch.notes[i] });
    if (vis.length >= 2) break;
  }
  if (vis.length < 2) return null;
  var a = vis[0], b = vis[1];
  var px = (a.y - b.y) / (b.t - a.t);
  return { i: a.i, y: +a.y.toFixed(1), y2: +b.y.toFixed(1), dNoteMs: Math.round(b.t - a.t),
           pxPerMs: +px.toFixed(6), expect: +(hitY / st.approachMs).toFixed(6),
           approachMs: st.approachMs, songMs: Math.round(st.songMs), hitY: Math.round(hitY),
           notes: st.notes, perfectMs: st.perfectMs, goodMs: st.goodMs, diffLanes: st.diffLanes };
};
/* 난이도 버튼 툴팁·부제 그대로 읽기 (곡 선택 + 카드 + 퀵바) */
window.diffButtons = function () {
  function read(sel) {
    var out = [];
    document.querySelectorAll(sel).forEach(function (b) {
      var em = b.querySelector('em');
      out.push({ lanes: C_num(b.getAttribute('data-lanes') || b.getAttribute('data-v')),
                 text: (b.textContent || '').trim(), em: em ? em.textContent : '',
                 title: b.getAttribute('title') || '' });
    });
    return out;
  }
  function C_num(v) { return parseInt(v, 10) || 0; }
  return { select: read('#rselDiff [data-lanes]'), card: read('.mc-set.rhythm-lanes [data-v]') };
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


def stop_round(page):
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(260)


def measure_difficulty(page, lanes, track="basic"):
    stop_round(page)
    page.evaluate(f"() => SK.rhythm.startVersus({{ immediate: true, select: false, track: '{track}', lanes: {lanes}, maxMiss: 0 }})")
    wait_running(page)
    page.wait_for_timeout(900)
    spd = page.evaluate("() => noteSpeed()")
    st = page.evaluate("() => SK.rhythm.state()")
    stop_round(page)
    return spd, st


def main():
    serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("2. 게임 규칙 단위 테스트 (낙하 2000ms 검사 포함)")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        terrs = []
        tp.on("pageerror", lambda e: terrs.append(str(e)))
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=120000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        fails = tp.evaluate("() => (window.__TEST_RESULTS||[]).flatMap(x => (x.results||[]).filter(r => !r.pass).map(r => r.name + ' :: ' + r.detail))")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:260])
        for f in fails[:8]:
            print("   · 실패: " + f)
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 700개 이상", summ and summ["total"] >= 700, str(summ and summ["total"]))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        ctx, page, errs = open_page(browser, 1600, 900)
        page.evaluate("() => { try { Sfx.setEnabled(true); Sfx.unlock(); } catch (e) {} }")
        page.wait_for_timeout(300)

        # ---------------------------------------------------------- 3. core 값
        section("3. ⏱ core.js — 세 난이도 낙하 2000ms · 판정 폭은 그대로")
        table = page.evaluate("() => diffTable()")
        for ln in (1, 2, 3):
            d = table[str(ln)]
            print(f"   · {d['label']}: 낙하 {d['approachMs']}ms · 판정 ±{d['perfectMs']}/±{d['goodMs']}ms · 부제 {d['sub']}")
            check(f"{d['label']}: rhythmApproachMs = 2000", d["approachMs"] == WANT_APPROACH, str(d["approachMs"]))
            check(f"{d['label']}: rhythmDiff().approachMs = 2000", d["approach"] == WANT_APPROACH, str(d["approach"]))
            check(f"{d['label']}: 판정 폭 {JUDGE[ln]}", [d["perfectMs"], d["goodMs"]] == JUDGE[ln],
                  json.dumps([d["perfectMs"], d["goodMs"]]))
        check("세 난이도 낙하 속도가 모두 같음",
              len({table[str(ln)]["approachMs"] for ln in (1, 2, 3)}) == 1,
              json.dumps({k: v["approachMs"] for k, v in table.items()}))
        check("모르는 값(9)도 중간처럼 2000",
              page.evaluate("() => window.GameCore.rhythmApproachMs(9)") == WANT_APPROACH)

        # ---------------------------------------------------------- 4. 곡 선택
        section("4. 💿 곡 선택 — 세 난이도 모두 2.0초 · 박자 개수는 그대로 · 툴팁도 2.0초")
        page.evaluate("() => SK.rhythm.select.open()")
        page.wait_for_timeout(500)
        check("곡 선택 화면이 떠 있음", page.evaluate("() => SK.rhythm.select.showing()"))

        for track in ("arrest", "kpop", "basic"):
            page.evaluate(f"() => SK.rhythm.select.pick('{track}')")
            page.wait_for_timeout(700)
            seen = {}
            for lanes in (1, 2, 3):
                page.evaluate(f"() => SK.rhythm.select.lanes({lanes})")
                page.wait_for_timeout(2600)   # 난이도 토스트가 사라진 뒤
                s = page.evaluate("() => SK.rhythm.select.state()")
                ch = page.evaluate(f"() => SK.rhythm.diff.chart('{track}', {lanes})")
                seen[lanes] = s["noteCount"]
                print(f"   · {track} 난이도{lanes}: 박자 {s['noteCount']}개 · 낙하 {s['approachMs']}ms · "
                      f"별점 {s['starsText']} · {s['meta']}")
                check(f"{track} 난이도{lanes}: 곡 선택 화면 낙하 {WANT_APPROACH}ms",
                      s["approachMs"] == WANT_APPROACH, str(s["approachMs"]))
                check(f"{track} 난이도{lanes}: 박자 {WANT_NOTES[track][lanes]}개 그대로",
                      s["noteCount"] == WANT_NOTES[track][lanes] and ch["notes"] == WANT_NOTES[track][lanes],
                      f"{s['noteCount']} / 차트 {ch['notes']}")
                check(f"{track} 난이도{lanes}: 메타에 '박자 {WANT_NOTES[track][lanes]}개'",
                      f"박자 {WANT_NOTES[track][lanes]}개" in (s["meta"] or ""), s["meta"])
                check(f"{track} 난이도{lanes}: ★ 배지 5칸", re.fullmatch(r"[★☆]{5}", (s["starsText"] or "").strip()) is not None,
                      str(s["starsText"]))
            check(f"{track}: 세 난이도 낙하가 모두 2000ms",
                  page.evaluate("() => [1,2,3].map(function(l) { return window.GameCore.rhythmApproachMs(l); })")
                  == [WANT_APPROACH] * 3)

        # 난이도 버튼 툴팁·부제
        page.evaluate("() => SK.rhythm.select.pick('arrest')")
        page.wait_for_timeout(600)
        btns = page.evaluate("() => diffButtons()")
        for b in btns["select"]:
            print(f"   · 곡 선택 버튼 {b['lanes']}: '{b['text']}' · title='{b['title']}'")
            check(f"곡 선택 버튼 {b['lanes']}: 툴팁에 '낙하 2.0초'", "낙하 2.0초" in b["title"], b["title"])
            check(f"곡 선택 버튼 {b['lanes']}: '고속/빠르게' 없음",
                  ("고속" not in b["title"]) and ("빠르게" not in b["title"]), b["title"])
        check("곡 선택 어려움 버튼 부제 '도전'",
              [b["em"] for b in btns["select"] if b["lanes"] == 3] == ["도전"],
              json.dumps([b["em"] for b in btns["select"]], ensure_ascii=False))
        for b in btns["card"]:
            check(f"리듬 카드 버튼 {b['lanes']}: 툴팁에 '낙하 2.0초'", "낙하 2.0초" in b["title"], b["title"])

        page.evaluate("() => SK.rhythm.select.lanes(3)")
        page.wait_for_timeout(2600)
        page.screenshot(path=SHOT_SELECT)
        check("어려움 곡 선택 캡처 저장", os.path.exists(SHOT_SELECT))
        page.evaluate("() => SK.rhythm.select.lanes(1)")
        page.wait_for_timeout(2600)
        page.screenshot(path=SHOT_EASY)
        check("쉬움 곡 선택 캡처 저장", os.path.exists(SHOT_EASY))

        # ---------------------------------------------------------- 5. 게임 안 실제 낙하
        section("5. ▶ 게임 안 — 실제 노트 낙하 px/ms 가 세 난이도 모두 같음")
        speeds = {}
        for lanes in (1, 2, 3):
            spd, st = measure_difficulty(page, lanes, "basic")
            speeds[lanes] = spd
            label = {1: "쉬움", 2: "중간", 3: "어려움"}[lanes]
            print(f"   · {label}: 노트 {st['notes']}개 · 낙하 {st['approachMs']}ms · "
                  f"{spd['pxPerMs'] if spd else '?'}px/ms (기대 {spd['expect'] if spd else '?'})")
            check(f"{label}: 게임 안 approachMs 2000", st["approachMs"] == WANT_APPROACH, str(st["approachMs"]))
            check(f"{label}: 노트 {WANT_NOTES['basic'][lanes]}개 그대로", st["notes"] == WANT_NOTES["basic"][lanes],
                  str(st["notes"]))
            check(f"{label}: 판정 폭 {JUDGE[lanes]} 그대로",
                  [st["perfectMs"], st["goodMs"]] == JUDGE[lanes], json.dumps([st["perfectMs"], st["goodMs"]]))
            check(f"{label}: 노트가 실제로 {st['approachMs']}ms 속도로 떨어짐",
                  spd is not None and abs(spd["pxPerMs"] - spd["expect"]) <= 0.002, json.dumps(spd, ensure_ascii=False))

        px = {k: (v or {}).get("pxPerMs") for k, v in speeds.items()}
        check("쉬움 = 중간 = 어려움 낙하 속도(px/ms) 같음",
              None not in px.values() and max(px.values()) - min(px.values()) <= 0.002, json.dumps(px))
        check("예전처럼 어려움이 더 빨리 떨어지지 않음",
              None not in px.values() and abs(px[3] - px[1]) <= 0.002, json.dumps(px))

        # 게임 화면 캡처 (어려움)
        stop_round(page)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'arrest', lanes: 3, maxMiss: 0 })")
        wait_running(page)
        page.wait_for_timeout(650)
        page.screenshot(path=SHOT_GAME)
        check("어려움(체포하겠어 114) 게임 화면 캡처 저장", os.path.exists(SHOT_GAME))
        st = page.evaluate("() => SK.rhythm.state()")
        check("어려움 체포하겠어: 낙하 2000ms · 노트 114개 그대로",
              st["approachMs"] == WANT_APPROACH and st["notes"] == 114, json.dumps([st["approachMs"], st["notes"]]))
        stop_round(page)

        # ---------------------------------------------------------- 6. 판정 폭은 그대로 (속도만 통일)
        section("6. 🎯 판정 폭은 난이도별로 그대로 (속도만 같아짐)")
        grades = page.evaluate("""() => {
          var C = window.GameCore;
          var out = {};
          [1, 2, 3].forEach(function (ln) {
            out[ln] = [200, 260].map(function (d) {
              return C.judgeRhythm([1000], [{ t: 101000 + d }], 100000,
                { now: 5000, perfectMs: C.rhythmPerfectMs(ln), goodMs: C.rhythmGoodMs(ln) })[0].grade;
            });
          });
          return out;
        }""")
        print("   · +200ms / +260ms 판정: " + json.dumps(grades))
        check("쉬움 +200ms → PERFECT", grades["1"][0] == "perfect", grades["1"][0])
        check("중간 +200ms → GOOD", grades["2"][0] == "good", grades["2"][0])
        check("어려움 +200ms → GOOD", grades["3"][0] == "good", grades["3"][0])
        check("어려움 +260ms → MISS", grades["3"][1] == "miss", grades["3"][1])

        # 도움말 문구
        help_txt = page.evaluate("() => document.body.textContent")
        check("화면 어딘가에 '세 난이도 모두 2.0초' 안내가 있음", "세 난이도 모두 2.0초" in (help_txt or ""),
              (help_txt or "")[:80])

        check("1600x900 JS 오류 0건", len(errs) == 0, "; ".join(errs[:3]))

        # ---------------------------------------------------------- 모바일 회귀
        section("7. 📱 390x844 모바일 — 넘침 없음 · JS 오류 0건")
        mctx, mpage, merrs = open_page(browser, 390, 844)
        mpage.wait_for_timeout(400)
        over = mpage.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("390px 가로 넘침 0", over <= 1, str(over))
        mpage.evaluate("() => SK.rhythm.select.open()")
        mpage.wait_for_timeout(600)
        over2 = mpage.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("곡 선택 화면 가로 넘침 0", over2 <= 1, str(over2))
        ms = mpage.evaluate("() => SK.rhythm.select.state()")
        check("모바일 곡 선택도 낙하 2000ms", ms["approachMs"] == WANT_APPROACH, str(ms["approachMs"]))
        check("모바일 JS 오류 0건", len(merrs) == 0, "; ".join(merrs[:3]))
        mctx.close()


        # ---------------------------------------------------------- 체포하겠어 직접 작곡 검증
        section("9. 🚓 체포하겠어 — 직접 작곡한 3차트가 실제 음원 타격 위에 있나 (음원 재디코딩)")
        mp3 = os.path.join(ROOT, "audio", "arrest-83s.mp3")
        peaks, fs_env, t_env, dur = onset_peaks(mp3)
        print(f"   · 음원 {dur:.2f}초 · 검출한 타격 피크 {len(peaks)}개 (초당 {len(peaks)/dur:.1f}개)")
        check("음원 길이 83.0초", abs(dur - 83.0) <= 0.1, f"{dur:.3f}")
        beat = 60000 / 145.98            # 411.0ms
        phase = 42.0                     # 디코딩한 파형에서 잰 위상
        charts = {}
        for lanes in (1, 2, 3):
            charts[lanes] = page.evaluate(f"() => SK.rhythm.diff.chart('arrest', {lanes}).noteList")
        names = {1: "초급", 2: "중급", 3: "어려움"}
        want = {1: 50, 2: 76, 3: 114}
        for lanes, notes in charts.items():
            nm = names[lanes]
            errs = []
            for x in notes:
                i = int(np.searchsorted(peaks, x))
                cand = [peaks[j] for j in (i - 1, i, i + 1) if 0 <= j < len(peaks)]
                errs.append(min(abs(v - x) for v in cand))
            errs = np.array(errs)
            gaps = np.diff(notes)
            grid = [abs(x - (phase + round((x - phase) / (beat / 2)) * (beat / 2))) for x in notes]
            grid = np.array(grid)
            print(f"   · {nm}: {len(notes)}개 · 첫 {notes[0]}ms · 끝 {notes[-1]}ms · 최소간격 {gaps.min()}ms · "
                  f"타격까지 중간 {np.median(errs):.1f}ms (p90 {np.percentile(errs,90):.1f}) · 격자 최대 {grid.max():.0f}ms")
            check(f"{nm}: 노트 {want[lanes]}개", len(notes) == want[lanes], str(len(notes)))
            check(f"{nm}: 처음부터 나오지 않음 — 첫 노트 {notes[0]}ms (3500~6500ms)", 3500 <= notes[0] <= 6500,
                  str(notes[0]))
            check(f"{nm}: 마지막 노트가 곡 길이 − 400ms 안 ({notes[-1]}ms < 82700)", notes[-1] <= 82700, str(notes[-1]))
            check(f"{nm}: 오름차순·중복 없음", all(notes[i] > notes[i-1] for i in range(1, len(notes))))
            check(f"{nm}: 검출한 타격 피크까지 중간 거리 ≤ 25ms", float(np.median(errs)) <= 25.0,
                  f"{np.median(errs):.2f}ms")
            check(f"{nm}: 노트 90% 이상이 타격 피크 60ms 안", float((errs <= 60).mean()) >= 0.9,
                  f"{(errs <= 60).mean()*100:.0f}%")
            check(f"{nm}: 8분음표 격자(145.98 BPM)에서 65ms 안", float(grid.max()) <= 65, f"{grid.max():.0f}ms")
        g1, g2, g3 = [np.diff(charts[k]) for k in (1, 2, 3)]
        check("초급: 최소 간격 750ms 이상(여유)", g1.min() >= 750, str(g1.min()))
        check("어려움: 최소 간격 200ms 이상(사람이 차기 충분)", g3.min() >= 200, str(g3.min()))
        check("초급 < 중급 < 어려움 노트 수", len(charts[1]) < len(charts[2]) < len(charts[3]),
              f"{len(charts[1])}/{len(charts[2])}/{len(charts[3])}")
        # 후렴이 벌스보다 촘촘한지 (구조 확인)
        def dens(a, lo, hi):
            return sum(1 for x in a if lo * 1000 <= x < hi * 1000) / (hi - lo)
        for lanes in (2, 3):
            chorus = dens(charts[lanes], 13.2, 26.3) + dens(charts[lanes], 55.9, 81.2)
            verse = dens(charts[lanes], 26.3, 44.4)
            check(f"{names[lanes]}: 후렴이 벌스보다 촘촘함", chorus > verse * 1.2,
                  f"후렴 {chorus:.2f}/s vs 벌스 {verse:.2f}/s")

        # ---------------------------------------------------------- 정리
        section("10. 테스트 방 정리")
        page.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
        page.wait_for_timeout(400)
        ctx.close()
        browser.close()

    ok = sum(1 for _, c, _ in results if c)
    bad = [(n, d) for n, c, d in results if not c]
    print("\n" + "=" * 74)
    print(f"결과: {ok}/{len(results)} 통과" + ("" if not bad else f" · 실패 {len(bad)}개"))
    for n, d in bad:
        print("  ✗ " + n + ("   << " + str(d) if d else ""))
    print("=" * 74)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
