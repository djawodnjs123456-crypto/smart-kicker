#!/usr/bin/env python3
"""SMART KICKER v75 — 🚓 체포하겠어 새로 찍은 원본 3개로 교체 (초급 55 · 중급 73 · 어려움 104 · 값 하나도 안 바꿈)
==========================================================================
① 문법(esprima) · 버전(Patch 1.0.75 · ?v=75) · sw.js(smartkick-v75) · v74 흔적 없음
② core.js 의 RHYTHM_ARREST_EASY/NORMAL/HARD 가 올린 .json 세 개의 notes 배열과 **한 값도 다르지 않음**
③ 게임 규칙 단위 테스트 (tests/index.html — 원본 일치 검사 포함)
④ 💿 곡 선택에서 난이도를 바꾸면 55 → 73 → 104 로 갈아끼워지고, 그때마다 notes 가 올린 파일과 완전히 같음
   (쉬움 → 어려움 → 중간 → 쉬움 으로 오가도 그대로 · 솎아 내기 없음)
⑤ ▶ 라운드 시작 — 난이도마다 노트 55/73/104 · 곡 길이 83.1초(마지막 노트 83017ms 가 잘리지 않음)
   · 음원 arrest-83s.mp3 가 실제로 재생됨
⑥ 캡처 · JS 오류 0건 · 테스트 방 정리

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v75-arrest-raw.py
"""
import http.server
import json
import os
import re
import socketserver
import struct
import subprocess
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8875
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9875"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_SELECT = os.path.join(SHOTS, "smart-kicker-v75-arrest-select.png")
SHOT_HARD = os.path.join(SHOTS, "smart-kicker-v75-arrest-hard.png")
SHOT_GAME = os.path.join(SHOTS, "smart-kicker-v75-arrest-play.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"

SRC = {
    "easy": os.path.join(WS, "attachments", "2026-12-05",
                         "체포하겠어 초급-4a03443a1e604f6b9c61ad6c69e77657.json"),
    "normal": os.path.join(WS, "attachments", "2026-12-05",
                           "체포하겠어 중급-a3930c5ca8884e3cb6487e2862e3ce20.json"),
    "hard": os.path.join(WS, "attachments", "2026-12-05",
                         "체포하겠어 어려움-651260c6390447b6944476f2df10dc8d.json"),
}
WANT = {"easy": 55, "normal": 73, "hard": 104}
DURATION = 83100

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


def parse_js_array(src, name):
    m = re.search(r"var %s = \[(.*?)\];" % re.escape(name), src, re.S)
    if not m:
        return None
    body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    nums = [int(x) for x in re.findall(r"-?\d+", body)]
    return nums


def mp3_duration(path):
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        out = subprocess.run([exe, "-hide_banner", "-i", path], capture_output=True, text=True).stderr
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    except Exception:
        pass
    # ffmpeg 없이: MPEG 프레임을 세서 길이 계산 (CBR 128k)
    data = open(path, "rb").read()
    i = 0
    if data[:3] == b"ID3":
        size = ((data[6] & 0x7F) << 21) | ((data[7] & 0x7F) << 14) | ((data[8] & 0x7F) << 7) | (data[9] & 0x7F)
        i = 10 + size
    total = 0.0
    while i < len(data) - 4:
        if data[i] != 0xFF or (data[i + 1] & 0xE0) != 0xE0:
            i += 1
            continue
        ver = (data[i + 1] >> 3) & 3
        layer = (data[i + 1] >> 1) & 3
        bri = (data[i + 2] >> 4) & 0xF
        sri = (data[i + 2] >> 2) & 3
        pad = (data[i + 2] >> 1) & 1
        if ver == 1 or layer == 0 or bri == 0 or bri == 15 or sri == 3:
            i += 1
            continue
        if layer == 3:
            br, spf = [0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448][bri], 384
        elif layer == 2:
            br, spf = [0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384][bri], 1152
        else:
            br, spf = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320][bri], 1152
        sr = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}[ver][sri]
        flen = (12 * br * 1000 // sr + pad) * 4 if layer == 3 else 144 * br * 1000 // sr + pad
        if flen <= 0:
            i += 1
            continue
        total += spf / sr
        i += flen
    return total


# ---------------------------------------------------------------- 1. 문법·버전·원본
def syntax_check():
    section("1. 문법 · 버전(v75) · 서비스워커 · core.js 원본 배열")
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

    check("sw.js CACHE = smartkick-v75", "'smartkick-v75'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=75", all(f"./js/{n}.js?v=75" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.75", "Patch 1.0.75" in idx)
    check("index.html js ?v=75", all(f"js/{n}.js?v=75" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.75", "SMART KICKER · Patch 1.0.75" in sen)
    check("sensor.html js ?v=75", all(f"js/{n}.js?v=75" in sen for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("rhythm-maker.html owner-gate ?v=75", "js/owner-gate.js?v=75" in mk)
    check("v74 표기 남음 없음", not any(x in t for t in (idx, sen, mk, sw)
                                     for x in ("?v=74", "1.0.74", "smartkick-v74")))
    check("core: 체포하겠어 곡 등록 83.1초",
          "id: 'arrest', label: '🚓 체포하겠어', bpm: 145.98, durationMs: 83100" in core)
    check("core: 오디오 arrest-83s.mp3 그대로", "audio: 'audio/arrest-83s.mp3'" in core)
    check("core: 세 난이도 차트 등록",
          "charts: { easy: RHYTHM_ARREST_EASY, normal: RHYTHM_ARREST_NORMAL, hard: RHYTHM_ARREST_HARD }" in core)
    check("index: 홈 카드 툴팁이 새 박자 수(55·73·104)",
          "초급 55·중급 73·어려움 104 박자" in idx)
    check("index: 도움말도 새 박자 수(55·73·104)",
          "초급 55·중급 73·어려움 104박" in idx)

    # 🔒 올린 .json 세 개와 core.js 배열이 **한 값도 다르지 않은지**(문자열 그대로)
    for key, name in (("easy", "RHYTHM_ARREST_EASY"), ("normal", "RHYTHM_ARREST_NORMAL"), ("hard", "RHYTHM_ARREST_HARD")):
        raw = json.load(open(SRC[key], encoding="utf-8"))["notes"]
        got = parse_js_array(core, name)
        check(f"core {name}: 원본 .json notes {len(raw)}개와 완전히 일치",
              got == raw, f"{len(got or [])}개 vs {len(raw)}개 · 앞 {str((got or [])[:5])}")
        check(f"core {name}: 노트 {len(raw)}개", got is not None and len(got) == len(raw))
        check(f"core {name}: 오름차순·중복 없음",
              got == sorted(set(got)) if got else False)
    audio = os.path.join(ROOT, "audio", "arrest-83s.mp3")
    dur = mp3_duration(audio) if os.path.exists(audio) else None
    check("audio/arrest-83s.mp3 길이 83.0초 (±0.1초)", dur is not None and abs(dur - 83.0) <= 0.1, str(dur))
    hard_last = json.load(open(SRC["hard"], encoding="utf-8"))["notes"][-1]
    check("마지막 노트가 어려움 83017ms(83.017초) — 음원 끝(83.00초)보다 17ms 뒤 · 곡 길이 83100ms 안",
          hard_last == 83017 and hard_last < DURATION and dur is not None and hard_last / 1000 - dur <= 0.05,
          f"{hard_last} / dur={dur}")


# ---------------------------------------------------------------- 헬퍼 (페이지 안)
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
window.arrestCharts = function () {
  var C = window.GameCore;
  var out = {};
  [['easy', 1], ['normal', 2], ['hard', 3]].forEach(function (p) {
    var ch = C.rhythmTrackChart('arrest', p[1]);
    out[p[0]] = { notes: ch.notes.slice(0), count: ch.notes.length, durationMs: ch.durationMs,
                  audio: ch.audio, stars: ch.starInfo ? ch.starInfo.stars : 0 };
  });
  return out;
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


def main():
    serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        section("2. 게임 규칙 단위 테스트 (원본 일치·55/73/104 포함)")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        terrs = []
        tp.on("pageerror", lambda e: terrs.append(str(e)))
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=120000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:260])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 700개 이상", summ and summ["total"] >= 700, str(summ and summ["total"]))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        ctx, page, errs = open_page(browser, 1600, 900)

        # ---------------------------------------------------------- 3. core 차트
        section("3. 🎵 core.js 차트 — 올린 .json 세 개와 완전히 같음")
        charts = page.evaluate("() => arrestCharts()")
        for key in ("easy", "normal", "hard"):
            raw = json.load(open(SRC[key], encoding="utf-8"))["notes"]
            ch = charts[key]
            print(f"   · {key}: {ch['count']}개 · {ch['durationMs']}ms · 별점 {ch['stars']}")
            check(f"{key}: 노트 {WANT[key]}개", ch["count"] == WANT[key], str(ch["count"]))
            check(f"{key}: notes 가 올린 파일과 한 값도 다르지 않음", ch["notes"] == raw,
                  f"{ch['count']}개 vs {len(raw)}개")
            check(f"{key}: 첫 노트 {raw[0]}ms · 마지막 노트 {raw[-1]}ms 그대로",
                  ch["notes"][0] == raw[0] and ch["notes"][-1] == raw[-1],
                  f"{ch['notes'][0]}~{ch['notes'][-1]}")
            check(f"{key}: 곡 길이 {DURATION}ms", ch["durationMs"] == DURATION, str(ch["durationMs"]))
            check(f"{key}: 오디오 arrest-83s.mp3", ch["audio"] == "audio/arrest-83s.mp3", str(ch["audio"]))
        grade = page.evaluate("""() => {
          var C = window.GameCore;
          return C.judgeRhythm([83017], [{ t: 100000 + 83017 }], 100000,
                               { now: 5000, perfectMs: 140, goodMs: 250 })[0].grade;
        }""")
        check("마지막 노트 83017ms — 그 시각에 차면 PERFECT(채점에서 잘리지 않음)", str(grade).lower() == "perfect", str(grade))

        # ---------------------------------------------------------- 4. 곡 선택
        section("4. 💿 곡 선택 — 난이도를 바꾸면 55 → 73 → 104 로 갈아끼워짐")
        page.evaluate("() => SK.rhythm.select.open()")
        page.wait_for_timeout(500)
        check("곡 선택 화면이 떠 있음", page.evaluate("() => SK.rhythm.select.showing()"))
        page.evaluate("() => SK.rhythm.select.pick('arrest')")
        page.wait_for_timeout(700)
        st = page.evaluate("() => SK.rhythm.select.state()")
        check("고른 곡이 🚓 체포하겠어", st["id"] == "arrest", st["id"])
        check("메타에 BPM 145.98 · 1:23", "BPM 145.98" in (st["meta"] or "") and "1:23" in (st["meta"] or ""), st["meta"])

        seen = {}
        for lanes, key, want in ((1, "easy", 55), (2, "normal", 73), (3, "hard", 104)):
            page.evaluate(f"() => SK.rhythm.select.lanes({lanes})")
            page.wait_for_timeout(2600)     # 난이도 토스트가 사라진 뒤
            s = page.evaluate("() => SK.rhythm.select.state()")
            ch = page.evaluate(f"() => SK.rhythm.diff.chart('arrest', {lanes})")
            seen[key] = s["noteCount"]
            print(f"   · {key}: 화면 박자 {s['noteCount']}개 · 차트 {ch['notes']}개 · 별점 {s['starsText']} · {s['meta']}")
            check(f"{key}: 화면 박자 {want}개", s["noteCount"] == want, str(s["noteCount"]))
            check(f"{key}: 차트 노트 {want}개", ch["notes"] == want, str(ch["notes"]))
            check(f"{key}: 메타에 '박자 {want}개'", f"박자 {want}개" in (s["meta"] or ""), s["meta"])
            check(f"{key}: 별점 배지 5칸", re.fullmatch(r"[★☆]{5}", (s["starsText"] or "").strip()) is not None,
                  str(s["starsText"]))
            check(f"{key}: 화면 차트도 올린 파일과 완전히 일치",
                  page.evaluate(f"() => SK.rhythm.diff.chart('arrest', {lanes}).noteList")
                  == json.load(open(SRC[key], encoding="utf-8"))["notes"])
        check("쉬움 → 중간 → 어려움 55/73/104", [seen["easy"], seen["normal"], seen["hard"]] == [55, 73, 104],
              json.dumps(seen))

        # 난이도를 오가도 솎아 내지 않음 (쉬움 → 어려움 → 중간 → 쉬움)
        page.evaluate("() => SK.rhythm.select.lanes(3)")
        page.wait_for_timeout(700)
        page.evaluate("() => SK.rhythm.select.lanes(2)")
        page.wait_for_timeout(700)
        page.evaluate("() => SK.rhythm.select.lanes(1)")
        page.wait_for_timeout(2600)
        again = page.evaluate("() => SK.rhythm.select.state()")
        again_chart = page.evaluate("() => SK.rhythm.diff.chart('arrest', 1).noteList")
        check("어려움→중간→쉬움으로 돌아와도 쉬움 55개 그대로", again["noteCount"] == 55, str(again["noteCount"]))
        check("돌아온 쉬움 차트도 원본 .json 그대로",
              again_chart == json.load(open(SRC["easy"], encoding="utf-8"))["notes"])

        page.evaluate("() => SK.rhythm.select.lanes(3)")
        page.wait_for_timeout(2600)
        page.screenshot(path=SHOT_HARD)
        check("어려움(104) 곡 선택 캡처 저장", os.path.exists(SHOT_HARD))
        page.evaluate("() => SK.rhythm.select.lanes(2)")
        page.wait_for_timeout(2600)
        page.screenshot(path=SHOT_SELECT)
        check("중간(73) 곡 선택 캡처 저장", os.path.exists(SHOT_SELECT))

        # ---------------------------------------------------------- 5. 라운드
        section("5. ▶ 라운드 시작 — 난이도마다 55/73/104 · 곡 길이 83.1초 · 음원 재생")
        for lanes, key, want in ((2, "normal", 73), (3, "hard", 104), (1, "easy", 55)):
            stop_round(page)
            page.evaluate(f"() => SK.rhythm.startVersus({{ immediate: true, select: false, track: 'arrest', lanes: {lanes}, maxMiss: 0 }})")
            wait_running(page)
            page.wait_for_timeout(900)
            stt = page.evaluate("() => SK.rhythm.state()")
            ch = page.evaluate("() => SK.rhythm.chart()")
            print(f"   · {key}: 노트 {stt['notes']}개 · {stt['diffLabel']} · 곡 {ch['durationMs']}ms · notes {len(ch['notes'])}")
            check(f"{key}: 게임 안 노트 {want}개", stt["notes"] == want, str(stt["notes"]))
            check(f"{key}: 게임 차트도 원본 .json 그대로",
                  ch["notes"] == json.load(open(SRC[key], encoding="utf-8"))["notes"])
            check(f"{key}: 곡 길이 {DURATION}ms", ch["durationMs"] == DURATION, str(ch["durationMs"]))
            check(f"{key}: 마지막 노트가 곡 길이 안", ch["notes"][-1] < ch["durationMs"],
                  f"{ch['notes'][-1]} vs {ch['durationMs']}")
            if key == "hard":
                audio = page.evaluate("""() => {
                  var a = document.getElementById('rhythmAudioEl');
                  if (!a) return null;
                  return { src: a.getAttribute('src') || a.src, paused: a.paused,
                           t: +a.currentTime.toFixed(2),
                           dur: isFinite(a.duration) ? +a.duration.toFixed(2) : null,
                           err: a.error ? a.error.code : 0 };
                }""")
                print("   · 음원: " + json.dumps(audio, ensure_ascii=False))
                check("음원이 arrest-83s.mp3 로 걸림", audio and "arrest-83s.mp3" in (audio["src"] or ""),
                      json.dumps(audio, ensure_ascii=False))
                check("음원이 실제로 재생 중", audio and audio["paused"] is False and audio["t"] > 0 and audio["err"] == 0,
                      json.dumps(audio, ensure_ascii=False))
                check("브라우저가 읽은 음원 길이 83.0초대",
                      audio and audio["dur"] is not None and 83.0 <= audio["dur"] <= 83.1,
                      json.dumps(audio, ensure_ascii=False))
                page.screenshot(path=SHOT_GAME)
                check("어려움 게임 화면 캡처 저장", os.path.exists(SHOT_GAME))
            page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
            page.wait_for_timeout(300)

        check("1600x900 JS 오류 0건", len(errs) == 0, "; ".join(errs[:3]))

        # ---------------------------------------------------------- 정리
        section("6. 테스트 방 정리")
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
