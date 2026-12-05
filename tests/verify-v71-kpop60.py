#!/usr/bin/env python3
"""SMART KICKER v71 — 🔥 케이팝 60초 · 초급 32 · 중급 63 · 어려움 105
==========================================================================
① audio/kpop-max-60s.mp3 — 원곡 1:38.15~2:38.59 (135 BPM 34마디 = 60.44초, 마지막 1.5초 페이드)
② 135 BPM 격자에 맞춘 세 차트 (초급 32 · 중급 63 · 어려움 105)
③ 옛 kpop43(43초 음원·표지) 완전 제거 · art/album-kpop60.png
④ 곡 선택에서 난이도를 바꾸면 32 → 63 → 105 · ★ 별점 · 박자 N개가 함께 바뀜
⑤ 라운드 시작 · 60.44초 음원 재생 · 1280x720 배치 · 캡처

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v71-kpop60.py
"""
import http.server
import json
import os
import re
import socketserver
import struct
import subprocess
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8871
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9871"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_SELECT = os.path.join(SHOTS, "smart-kicker-v71-kpop60.png")
SHOT_HARD = os.path.join(SHOTS, "smart-kicker-v71-kpop60-hard.png")
SHOT_GAME = os.path.join(SHOTS, "smart-kicker-v71-kpop60-play.png")
SHOT_PROJ = os.path.join(SHOTS, "smart-kicker-v71-kpop60-1280x720.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"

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


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(33)
    w, h = struct.unpack(">II", head[16:24])
    return w, h


def mp3_duration(path):
    import imageio_ffmpeg
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    out = subprocess.run([exe, "-hide_banner", "-i", path], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


# ---------------------------------------------------------------- 1. 문법·버전·파일
def syntax_check():
    section("1. 문법 · 버전(v71) · 서비스워커 · 파일")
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
    core = open(os.path.join(ROOT, "js/core.js"), encoding="utf-8").read()

    check("sw.js CACHE = smartkick-v71", "'smartkick-v71'" in sw, sw.splitlines()[3])
    check("sw.js js ?v=71", all(f"./js/{n}.js?v=71" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.71", "Patch 1.0.71" in idx)
    check("sensor.html Patch 1.0.71", "Patch 1.0.71" in sen)
    check("index.html js ?v=71", all(f"js/{n}.js?v=71" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html js ?v=71", all(f"js/{n}.js?v=71" in sen for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("rhythm-maker.html owner-gate ?v=71", "js/owner-gate.js?v=71" in mk)
    check("v70 흔적이 남지 않음", "1.0.70" not in idx and "1.0.70" not in sen
          and "smartkick-v70" not in sw and "?v=70" not in idx and "?v=70" not in sw and "?v=70" not in sen)

    # 곡 등록
    check("core: 케이팝 60초 곡 등록", "id: 'kpop', label: '🔥 케이팝 60초'" in core)
    check("core: 60초 음원", "audio/kpop-max-60s.mp3" in core)
    check("core: 60초 표지", "kpop: 'art/album-kpop60.png'" in core)
    check("core: 135 BPM · 60.44초", "bpm: 135, durationMs: 60444" in core)
    check("core: 세 난이도 차트 등록",
          "charts: { easy: RHYTHM_KPOP_EASY, normal: RHYTHM_KPOP_NORMAL, hard: RHYTHM_KPOP_HARD }" in core)
    check("core: 옛 43초 차트·음원·표지 제거",
          "RHYTHM_KPOP_NOTES" not in core and "kpop-max-43s" not in core and "album-kpop43" not in core)
    check("index: 홈 카드에 🔥 케이팝 60초 버튼", 'data-v="kpop"' in idx and "🔥 케이팝 60초</button>" in idx)
    check("index: 옛 43초 문구 없음", "케이팝 43초" not in idx)
    check("sw.js ASSETS 에 새 표지·음원", "'./art/album-kpop60.png'" in sw and "'./audio/kpop-max-60s.mp3'" in sw)
    check("sw.js ASSETS 에 옛 표지·음원 없음",
          "'./art/album-kpop43.png'" not in sw and "'./audio/kpop-max-43s.mp3'" not in sw)

    # 파일
    cover = os.path.join(ROOT, "art", "album-kpop60.png")
    audio = os.path.join(ROOT, "audio", "kpop-max-60s.mp3")
    check("옛 audio/kpop-max-43s.mp3 삭제됨", not os.path.exists(os.path.join(ROOT, "audio", "kpop-max-43s.mp3")))
    check("옛 art/album-kpop43.png 삭제됨", not os.path.exists(os.path.join(ROOT, "art", "album-kpop43.png")))
    check("art/album-kpop60.png 있음", os.path.exists(cover))
    if os.path.exists(cover):
        w, h = png_size(cover)
        size = os.path.getsize(cover)
        check("표지 512x512", (w, h) == (512, 512), f"{w}x{h}")
        check("표지 용량 200~600KB", 200_000 <= size <= 600_000, f"{size/1024:.0f}KB")
    check("audio/kpop-max-60s.mp3 있음", os.path.exists(audio))
    if os.path.exists(audio):
        size = os.path.getsize(audio)
        dur = mp3_duration(audio)
        check("음원 0.85~1.10MB (128k)", 850_000 <= size <= 1_100_000, f"{size/1024:.0f}KB")
        check("음원 길이 60.44초", dur is not None and abs(dur - 60.44) <= 0.25, str(dur))
        out = subprocess.run([__import__("imageio_ffmpeg").get_ffmpeg_exe(), "-hide_banner", "-i", audio],
                             capture_output=True, text=True).stderr
        check("음원 128kbps", "128 kb/s" in out, out[-160:].replace("\n", " "))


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
window.coverInfo = function () {
  var el = document.querySelector('#rselCover');
  if (!el) return null;
  var r = el.getBoundingClientRect();
  return { src: el.getAttribute('src'), nw: el.naturalWidth, nh: el.naturalHeight,
           w: Math.round(r.width), h: Math.round(r.height),
           complete: el.complete, visible: r.width > 0 && r.height > 0 };
};
window.badgeInfo = function () {
  var el = document.querySelector('#rselStars');
  if (!el) return null;
  return { text: (el.textContent || '').trim(), stars: Number(el.getAttribute('data-stars')) || 0,
           title: el.getAttribute('title') || '', visible: el.getBoundingClientRect().width > 0 };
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

        section("2. 게임 규칙 단위 테스트 (초급 32 · 중급 63 · 어려움 105 포함)")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=120000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        fails = tp.evaluate("() => (window.__TEST_RESULTS||[]).flatMap(x => (x.results||[]).filter(r => !r.pass).map(r => r.name + ' :: ' + r.detail))")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:260])
        for f in fails[:10]:
            print("   · 실패: " + f)
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 700개 이상", summ and summ["total"] >= 700, str(summ and summ["total"]))
        tctx.close()

        ctx, page, errs = open_page(browser, 1600, 900)
        page.evaluate("() => { try { Sfx.setEnabled(true); Sfx.unlock(); } catch (e) {} }")
        page.wait_for_timeout(300)

        # ---------------------------------------------------------- 3. 곡 선택
        section("3. 💿 곡 선택 — 🔥 케이팝 60초 표지 · 난이도 32/63/105 · ★ 배지")
        page.evaluate("() => SK.rhythm.select.open()")
        page.wait_for_timeout(500)
        check("곡 선택 화면이 떠 있음", page.evaluate("() => SK.rhythm.select.showing()"))

        st0 = page.evaluate("() => SK.rhythm.select.state()")
        check("곡 목록에 kpop 포함", "kpop" in st0["ids"], json.dumps(st0["ids"]))
        check("곡 목록에 옛 43초 곡 없음", "kpop43" not in st0["ids"], json.dumps(st0["ids"]))
        page.evaluate("() => SK.rhythm.select.pick('kpop')")
        page.wait_for_timeout(700)
        st = page.evaluate("() => SK.rhythm.select.state()")
        cov = page.evaluate("() => coverInfo()")
        print("   · 곡: " + json.dumps({k: st[k] for k in ("id", "song", "meta", "cover", "stars", "starsText", "noteCount")},
                                       ensure_ascii=False))
        print("   · 표지: " + json.dumps(cov, ensure_ascii=False))
        check("고른 곡이 🔥 케이팝 60초", st["id"] == "kpop" and "케이팝 60초" in (st["song"] or ""), st["song"])
        check("옛 '43초' 문구 없음", "43" not in (st["song"] or ""), st["song"])
        check("표지가 album-kpop60.png", st["cover"].endswith("album-kpop60.png") or st["coverSrc"].endswith("album-kpop60.png"),
              json.dumps([st["cover"], st["coverSrc"]]))
        check("표지 이미지가 실제로 로드됨(512x512)", cov and cov["complete"] and cov["nw"] == 512 and cov["nh"] == 512,
              json.dumps(cov, ensure_ascii=False))
        check("표지가 화면에 보임", cov and cov["visible"] and cov["w"] > 150, json.dumps(cov, ensure_ascii=False))
        check("BPM 135 · 1:00 표시", "BPM 135" in (st["meta"] or "") and "1:00" in (st["meta"] or ""), st["meta"])

        rows = {}
        for lanes, label, want in ((1, "쉬움", 32), (2, "중간", 63), (3, "어려움", 105)):
            page.evaluate(f"() => SK.rhythm.select.lanes({lanes})")
            page.wait_for_timeout(2600)   # 난이도 토스트가 사라진 뒤
            s = page.evaluate("() => SK.rhythm.select.state()")
            b = page.evaluate("() => badgeInfo()")
            ch = page.evaluate(f"() => SK.rhythm.diff.chart('kpop', {lanes})")
            rows[lanes] = (s, b, ch)
            print(f"   · {label}: 박자 {s['noteCount']}개 · 별점 {s['starsText']} · meta '{s['meta']}' · 차트 {ch['notes']}개")
            check(f"{label}: 박자 {want}개 표시", s["noteCount"] == want, str(s["noteCount"]))
            check(f"{label}: 차트 노트 {want}개", ch["notes"] == want, str(ch["notes"]))
            check(f"{label}: 메타에 '박자 {want}개'", f"박자 {want}개" in (s["meta"] or ""), s["meta"])
            check(f"{label}: 별점 배지 글자 5칸", re.fullmatch(r"[★☆]{5}", b["text"]) is not None, b["text"])

        check("쉬움 → 중간 → 어려움 노트 32/63/105",
              [rows[1][0]["noteCount"], rows[2][0]["noteCount"], rows[3][0]["noteCount"]] == [32, 63, 105],
              json.dumps([rows[1][0]["noteCount"], rows[2][0]["noteCount"], rows[3][0]["noteCount"]]))
        check("★ 별점도 1 → 2 → 4",
              [rows[1][0]["stars"], rows[2][0]["stars"], rows[3][0]["stars"]] == [1, 2, 4],
              json.dumps([rows[1][0]["stars"], rows[2][0]["stars"], rows[3][0]["stars"]]))
        check("별점 글자도 난이도마다 다름",
              len({rows[1][1]["text"], rows[2][1]["text"], rows[3][1]["text"]}) == 3,
              json.dumps([rows[1][1]["text"], rows[2][1]["text"], rows[3][1]["text"]], ensure_ascii=False))
        check("곡 길이 60.44초 그대로", all(abs(rows[k][2]["durationMs"] - 60444) <= 1 for k in (1, 2, 3)),
              json.dumps([rows[k][2]["durationMs"] for k in (1, 2, 3)]))
        # 노트가 135 BPM 8분음표 격자 위 · 마지막 400ms 전에 끝남
        grid_ok = True
        for lanes in (1, 2, 3):
            times = page.evaluate(f"() => SK.rhythm.diff.chart('kpop', {lanes}).noteList")
            step = 60000 / 135 / 4
            on = sum(1 for t in times if abs(t - round(t / step) * step) <= 40)
            grid_ok = grid_ok and on / len(times) >= 0.95 and max(times) <= 60444 - 400
        check("세 차트 모두 135 BPM 격자 위 · 곡 끝 400ms 전에 마침", grid_ok)

        # 스크린샷 — 중간(박자 63) 상태
        page.evaluate("() => SK.rhythm.select.lanes(2)")
        page.wait_for_timeout(2600)
        page.screenshot(path=SHOT_SELECT)
        check("캡처 저장(smart-kicker-v71-kpop60.png)", os.path.exists(SHOT_SELECT))
        page.evaluate("() => SK.rhythm.select.lanes(3)")
        page.wait_for_timeout(2600)
        page.screenshot(path=SHOT_HARD)
        check("어려움 캡처 저장", os.path.exists(SHOT_HARD))

        # ---------------------------------------------------------- 4. 라운드 시작
        section("4. ▶ 라운드 시작 — 105박 차트 · 60.44초 음원 재생 · 결과 노트 수")
        stop_round(page)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'kpop', lanes: 3, maxMiss: 0 })")
        wait_running(page)
        page.wait_for_timeout(1500)
        stt = page.evaluate("() => SK.rhythm.state()")
        print("   · 게임 상태: " + json.dumps({k: stt.get(k) for k in ("track", "notes", "lanes", "approachMs", "perfectMs", "goodMs", "songMs")},
                                                ensure_ascii=False))
        check("게임이 kpop 곡으로 진행", stt.get("track") == "kpop", str(stt.get("track")))
        check("게임 안 노트 105개", stt.get("notes") == 105, str(stt.get("notes")))
        check("게임 안 판정 폭 어려움 ±140/±250", [stt.get("perfectMs"), stt.get("goodMs")] == [140, 250],
              json.dumps([stt.get("perfectMs"), stt.get("goodMs")]))
        audio = page.evaluate("""() => {
          var a = document.getElementById('rhythmAudioEl');
          if (!a) return null;
          return { src: a.getAttribute('src'), paused: a.paused, t: +a.currentTime.toFixed(2),
                   dur: isFinite(a.duration) ? +a.duration.toFixed(1) : null, err: a.error ? a.error.code : 0 };
        }""")
        print("   · 음원 요소: " + json.dumps(audio, ensure_ascii=False))
        check("음원이 kpop-max-60s.mp3 로 걸림", audio and (audio["src"] or "").endswith("audio/kpop-max-60s.mp3"), json.dumps(audio, ensure_ascii=False))
        check("음원이 실제로 재생 중", audio and audio["paused"] is False and audio["t"] > 0 and audio["err"] == 0,
              json.dumps(audio, ensure_ascii=False))
        check("음원 길이 60.4초로 읽힘", audio and audio["dur"] is not None and abs(audio["dur"] - 60.44) <= 0.2,
              json.dumps(audio, ensure_ascii=False))
        page.screenshot(path=SHOT_GAME)
        check("게임 화면 캡처 저장(smart-kicker-v71-kpop60-play.png)", os.path.exists(SHOT_GAME))
        page.evaluate("() => SK.rhythm.finish()")
        page.wait_for_function("() => SK.rhythm.reveal.state().done === true", timeout=15000)
        res = page.evaluate("() => SK.rhythm.lastResult()")
        sub = page.evaluate("() => (document.querySelector('#rrSub')||{}).textContent")
        print("   · 결과: " + json.dumps({k: res.get(k) for k in ("lanes", "diffLabel", "stars", "notes")}, ensure_ascii=False))
        check("결과 노트 105개 · 난이도 어려움", res.get("notes") == 105 and res.get("diffLabel") == "어려움",
              json.dumps([res.get("notes"), res.get("diffLabel")], ensure_ascii=False))
        check("결과 줄에 어려움·별점", "어려움" in (sub or "") and "★" in (sub or ""), str(sub))
        stop_round(page)

        # 쉬움 32로도 한 번
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false, track: 'kpop', lanes: 1, maxMiss: 0 })")
        wait_running(page)
        page.wait_for_timeout(700)
        st1 = page.evaluate("() => SK.rhythm.state()")
        check("쉬움 라운드 노트 32개", st1.get("notes") == 32, str(st1.get("notes")))
        stop_round(page)

        # ---------------------------------------------------------- 5. 빔프로젝터
        section("5. 🖥 1280x720 — 표지·별점·곡 정보가 한 화면에")
        pctx, ppage, perrs = open_page(browser, 1280, 720)
        ppage.evaluate("() => SK.rhythm.select.open()")
        ppage.wait_for_timeout(500)
        ppage.evaluate("() => SK.rhythm.select.pick('kpop')")
        ppage.wait_for_timeout(700)
        ppage.evaluate("() => SK.rhythm.select.lanes(2)")
        ppage.wait_for_timeout(2600)
        layout = ppage.evaluate("""() => {
          var wrap = document.querySelector('#rhythmSelect');
          var cover = document.querySelector('#rselCoverBtn');
          var cr = cover.getBoundingClientRect();
          return { scrollH: wrap.scrollHeight, clientH: wrap.clientHeight,
                   coverW: Math.round(cr.width), coverTop: Math.round(cr.top),
                   coverBottom: Math.round(cr.bottom), vh: innerHeight,
                   badge: (document.querySelector('#rselStars')||{}).textContent };
        }""")
        print("   · 1280x720: " + json.dumps(layout, ensure_ascii=False))
        check("표지가 화면 안에 다 들어옴", layout["coverTop"] >= 0 and layout["coverBottom"] <= layout["vh"],
              json.dumps(layout, ensure_ascii=False))
        check("곡 선택 화면이 세로로 넘치지 않음", layout["scrollH"] <= layout["clientH"] + 2,
              f"{layout['scrollH']} vs {layout['clientH']}")
        check("별점 배지 표시", re.fullmatch(r"[★☆]{5}", (layout["badge"] or "").strip()) is not None, str(layout["badge"]))
        ppage.screenshot(path=SHOT_PROJ)
        check("1280x720 캡처 저장", os.path.exists(SHOT_PROJ))
        check("1280x720 JS 오류 0건", len(perrs) == 0, "; ".join(perrs[:3]))
        pctx.close()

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
