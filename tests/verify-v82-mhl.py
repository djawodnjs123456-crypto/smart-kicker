#!/usr/bin/env python3
"""SMART KICKER v82 — ❄️ Must Have Love (SG워너비·브아걸) 새 곡 · 3난이도 · 앨범 표지
------------------------------------------------
사용자 요청: "Must Have Love 라는 노래를 3난이도(초급·중간·어려움)로 넣고 앨범 표지도 넣어줘"
  · 오디오 audio/must-have-love-78s.mp3 (0:29 부터 78.0초 · 1.5초 페이드아웃)
  · 초급 41 (사용자가 노래 들으며 찍은 차트) · 중간 68 · 어려움 98
    - 쉬움 41 ⊂ 중간 68(+27) ⊂ 어려움 98(+30) — 난이도를 올려도 초급 박자는 그대로
  · 앨범 표지 art/album-musthavelove.png (512×512 · 검은 테두리·둥근 모서리 정리)
  · BPM 150 (원곡 공표 템포) · 1:18 · 앨범 표지 위 ★ 별점 쉬움★1 중간★2 어려움★3

1) 문법(esprima) · 버전(Patch 1.0.82 · ?v=82 · sw.js smartkick-v82) · sw.js PRECACHE
   · 오디오 78.0초 · 표지 512×512 PNG (검은 테두리 없음)
2) 게임 규칙 단위 테스트 (tests/index.html) — musthavelove 포함 전부 통과
3) 홈 카드 ❄️ Must Have Love 칩 — 보임 · 넘침 없음 · 누르면 곡이 바뀜 (데스크톱 1366×768)
4) 폰(390×844) — 칩 보임 · 넘침 0 · 눌러서 곡 선택까지
5) 💿 곡 선택 — 표지 로드(naturalWidth>0) · BPM 150 · 1:18 · 박자 41/68/98 · 별점 ★1/★2/★3
6) ▶ 실제 플레이 — audio/must-have-love-78s.mp3 로드(readyState≥2 · 404 없음) · 노트가 떨어짐
   · JS 오류 0건
7) 캡처 — downloads/smart-kicker-v82-mhl-select.png · smart-kicker-v82-mhl-play.png

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v82-mhl.py
"""
import http.server
import json
import os
import re
import socketserver
import threading

import esprima
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8882
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9882"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_SELECT = os.path.join(SHOTS, "smart-kicker-v82-mhl-select.png")
SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v82-mhl-play.png")
SHOT_HOME_MOBILE = os.path.join(SHOTS, "smart-kicker-v82-mhl-home-mobile.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"

AUDIO = "audio/must-have-love-78s.mp3"
ART = "art/album-musthavelove.png"

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 76 + "\n" + t + "\n" + "=" * 76)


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
    section("1. 문법 · 버전 · 서비스워커 · 준비한 파일")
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

    check("sw.js CACHE = smartkick-v82", "'smartkick-v82'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=82", all(f"./js/{n}.js?v=82" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.82", "Patch 1.0.82" in idx)
    check("index.html js ?v=82", all(f"js/{n}.js?v=82" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.82", "Patch 1.0.82" in sen)
    check("sensor.html js ?v=82", "js/core.js?v=82" in sen and "js/sensor-core.js?v=82" in sen)
    check("rhythm-maker.html owner-gate ?v=82", "js/owner-gate.js?v=82" in mk)
    check("v81 표기 남음 없음", not any("?v=81" in t or "Patch 1.0.81" in t or "smartkick-v81" in t
                                       for t in (idx, sen, mk, sw)))

    # 📦 준비한 파일이 sw.js PRECACHE 에 들어갔는지
    check(f"sw.js PRECACHE 에 {AUDIO}", f"'./{AUDIO}'" in sw)
    check(f"sw.js PRECACHE 에 {ART}", f"'./{ART}'" in sw)
    check("오디오 파일 있음", os.path.exists(os.path.join(ROOT, AUDIO)))
    check("표지 파일 있음", os.path.exists(os.path.join(ROOT, ART)))

    # 🎵 오디오 78.0초 · 128k
    import subprocess
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                              "default=nw=1:nk=1", os.path.join(ROOT, AUDIO)],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        dur = float(out)
    except Exception as e:
        dur = -1
        print("   ffprobe:", e)
    check("오디오 길이 78.0초", abs(dur - 78.0) < 0.05, str(dur))

    # 🖼 표지 512×512 · 검은 테두리 없음
    im = Image.open(os.path.join(ROOT, ART)).convert("RGB")
    check("표지 512×512", im.size == (512, 512), str(im.size))
    px = im.load()
    corners = [px[0, 0], px[511, 0], px[0, 511], px[511, 511]]
    check("표지 네 모서리가 검정이 아님(검은 테두리 제거)", all(sum(c) > 600 for c in corners), str(corners))
    edge = [px[256, 0], px[256, 511], px[0, 256], px[511, 256]]
    check("표지 가장자리도 검정 줄 없음", all(sum(c) > 600 for c in edge), str(edge))
    check("표지는 PNG", open(os.path.join(ROOT, ART), "rb").read(4) == b"\x89PNG")

    # 🧩 core.js 곡 정의
    check("core.js RHYTHM_MHL_EASY/NORMAL/HARD", all(f"var {n} = [" in core
          for n in ("RHYTHM_MHL_EASY", "RHYTHM_MHL_NORMAL", "RHYTHM_MHL_HARD")))
    m = re.search(r"\{ id: 'musthavelove'.*?\},", core, re.S)
    entry = m.group(0) if m else ""
    for frag, label in (("bpm: 150", "BPM 150"), ("durationMs: 78000", "78초"),
                        (f"audio: '{AUDIO}'", "오디오 경로"),
                        ("charts: { easy: RHYTHM_MHL_EASY, normal: RHYTHM_MHL_NORMAL, hard: RHYTHM_MHL_HARD }", "3차트")):
        check(f"core.js musthavelove {label}", frag in entry, entry[:160])
    check("core.js 표지 art/album-musthavelove.png", "musthavelove: 'art/album-musthavelove.png'" in core)

    # 🏠 홈 카드 칩 (v80 규칙 — 난이도·불러오기는 홈 카드에 없음)
    home_set = idx.split('<div class="mc-set" data-set="rhythmTrack">')[1].split("</div>")[0]
    check("홈 카드에 ❄️ Must Have Love 칩", 'data-v="musthavelove"' in home_set and "❄️ Must Have Love" in home_set,
          home_set[:200])
    check("홈 카드는 v80 그대로 — 난이도·📂 불러오기 없음",
          "rhythmLanes" not in home_set and "rhythmLoad" not in home_set)
    check("홈 칩 설명에 3난이도 박자 개수", "초급 41·중간 68·어려움 98" in home_set,
          [l for l in home_set.splitlines() if "musthavelove" in l][:1])


PAGE_HELPERS = r"""
window.__mhl = {
  chip: function () {
    var b = document.querySelector('[data-set="rhythmTrack"] [data-v="musthavelove"]');
    if (!b) return null;
    var r = b.getBoundingClientRect();
    var card = b.closest('.mode-card');
    var cr = card ? card.getBoundingClientRect() : null;
    return {
      text: (b.textContent || '').trim(), visible: r.width > 0 && r.height > 0,
      left: Math.round(r.left), right: Math.round(r.right), width: Math.round(r.width),
      cardRight: cr ? Math.round(cr.right) : -1,
      inside: cr ? (r.left >= cr.left - 1 && r.right <= cr.right + 1) : false,
      title: b.getAttribute('title') || '', on: b.classList.contains('on')
    };
  },
  cover: function () {
    var el = document.querySelector('#rselCover');
    return el ? { src: el.getAttribute('src') || '', natural: el.naturalWidth, complete: el.complete } : null;
  },
  peek: function () {
    var a = document.querySelector('#rselPeekPrevImg'), b = document.querySelector('#rselPeekNextImg');
    return { prev: a ? { src: a.getAttribute('src'), natural: a.naturalWidth } : null,
             next: b ? { src: b.getAttribute('src'), natural: b.naturalWidth } : null };
  },
  audio: function () {
    var a = document.getElementById('rhythmAudioEl');
    if (!a) return null;
    return { src: a.currentSrc || a.src || '', ready: a.readyState, duration: a.duration,
             paused: a.paused, time: a.currentTime, err: a.error ? a.error.code : 0 };
  },
  notes: function () {
    var els = SK.rhythm.notes('red');
    var road = document.querySelector('#rhythmRoadRed');
    var h = road ? road.clientHeight : 0;
    var vis = els.filter(function (e) { return e.display !== 'none' && e.y !== null && e.y > -20 && e.y < h; });
    return { total: els.length, visible: vis.length,
             ys: vis.slice(0, 4).map(function (e) { return Math.round(e.y); }),
             roadH: Math.round(h) };
  },
  homeOverflow: function () {
    var card = document.querySelector('.mode-card.rhythm');
    var r = card.getBoundingClientRect();
    var over = [];
    card.querySelectorAll('.opt, .mc-go, .st-qval').forEach(function (el) {
      var b = el.getBoundingClientRect();
      if (b.width > 0 && (b.right > r.right + 0.5 || b.left < r.left - 0.5)) over.push((el.textContent || '').trim());
    });
    return { docScroll: document.documentElement.scrollWidth, inner: window.innerWidth,
             cardW: Math.round(r.width), over: over };
  },
  clearRoom: function () {
    try {
      SK.App.roomRef.update({
        state: { mode: 'speed', phase: 'idle', updatedAt: SK.now(), matchId: '' },
        red: null, blue: null, result: null, settings: null, presets: null, syncTest: null,
        trigger: { cmd: 'reset', at: SK.now(), seq: 99 }
      });
    } catch (e) {}
  }
};
"""


def open_page(browser, w, h, mobile=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                             reduced_motion="no-preference")
    ctx.add_init_script(
        f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}');localStorage.removeItem('sk_settings_v1');}}catch(e){{}}")
    page = ctx.new_page()
    errs = []
    bad = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.on("response", lambda r: bad.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
    page.wait_for_function("() => window.SK && SK.App", timeout=20000)
    page.evaluate(PAGE_HELPERS)
    page.wait_for_timeout(400)
    return ctx, page, errs, bad


def stop_round(page):
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(250)


def main():
    serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ------------------------------------------------------- 2. 단위 테스트
        section("2. 게임 규칙 단위 테스트 — musthavelove 41/68/98 · 쉬움⊂중간⊂어려움 · 별점 ★1/★2/★3")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=180000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        fails = tp.evaluate("() => (window.__TEST_RESULTS||[]).flatMap(x => (x.results||[]).filter(r => !r.pass)"
                            ".map(r => r.name + ' :: ' + r.detail))")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:240])
        for f in fails[:8]:
            print("   · 실패: " + f)
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 850개 이상", summ and summ["total"] >= 850, str(summ and summ["total"]))
        mhl_tests = tp.evaluate("() => (window.__TEST_RESULTS||[]).flatMap(x => (x.results||[]).map(r => r.name))"
                                ".filter(n => /Must Have Love/.test(n)).length")
        check("Must Have Love 단위 테스트 25개 이상", mhl_tests >= 25, str(mhl_tests))
        print(f"   · Must Have Love 단위 테스트 {mhl_tests}개")
        tctx.close()

        # ------------------------------------------------------- 3. 홈 카드 (데스크톱)
        section("3. 🏠 홈 카드 ❄️ Must Have Love 칩 (데스크톱 1366×768)")
        ctx, page, errs, bad = open_page(browser, 1366, 768)
        page.evaluate("() => { try { Sfx.setEnabled(true); Sfx.unlock(); } catch (e) {} }")
        page.wait_for_timeout(300)

        chip = page.evaluate("() => __mhl.chip()")
        print("   · 칩:", json.dumps(chip, ensure_ascii=False))
        check("홈 카드에 ❄️ Must Have Love 칩이 보임", chip and chip["visible"] and chip["text"] == "❄️ Must Have Love",
              json.dumps(chip, ensure_ascii=False))
        check("칩이 카드 안에 들어옴(넘침 없음)", chip and chip["inside"], json.dumps(chip, ensure_ascii=False))
        check("칩 설명(title)에 곡·길이·3난이도 박자", chip and "Must Have Love" in chip["title"]
              and "1분 18초" in chip["title"] and "41" in chip["title"] and "98" in chip["title"], chip and chip["title"])

        ov = page.evaluate("() => __mhl.homeOverflow()")
        print("   · 리듬 카드:", json.dumps(ov, ensure_ascii=False))
        check("홈 리듬 카드에 삐져나간 버튼 없음", ov["over"] == [], json.dumps(ov["over"], ensure_ascii=False))
        check("문서 가로 스크롤 없음", ov["docScroll"] <= ov["inner"] + 1, f"{ov['docScroll']} vs {ov['inner']}")

        # 홈에서 칩을 누르면 곡이 바뀐다
        page.click('[data-set="rhythmTrack"] [data-v="musthavelove"]')
        page.wait_for_timeout(400)
        after = page.evaluate("() => ({ id: SK.rhythm.track(), chipOn: document.querySelector('[data-set=\"rhythmTrack\"] "
                              "[data-v=\"musthavelove\"]').classList.contains('on'), mv: (document.querySelector('#mvRhythm')||{}).textContent })")
        print("   · 누른 뒤:", json.dumps(after, ensure_ascii=False))
        check("홈 칩을 누르면 고른 곡이 Must Have Love", after["id"] == "musthavelove", json.dumps(after, ensure_ascii=False))
        check("누른 칩이 켜짐(.on)", after["chipOn"])
        check("카드 아래 곡 표시가 ❄️ Must Have Love", "Must Have Love" in (after["mv"] or ""), after["mv"])

        # ------------------------------------------------- 5. 곡 선택 캐러셀 (데스크톱)
        section("5. 💿 곡 선택 — 표지 로드 · BPM 150 · 1:18 · 박자 41/68/98 · 별점 ★1/★2/★3")
        page.evaluate("() => SK.rhythm.select.open()")
        page.wait_for_timeout(400)
        check("곡 선택 화면이 떠 있음", page.evaluate("() => SK.rhythm.select.showing()"))
        page.evaluate("() => SK.rhythm.select.pick('musthavelove')")
        page.wait_for_timeout(500)

        st = page.evaluate("() => SK.rhythm.select.state()")
        print("   · 곡 목록:", st["ids"])
        check("곡 목록에 musthavelove(다섯 번째 내장 곡)", st["id"] == "musthavelove" and "musthavelove" in st["ids"],
              json.dumps(st["ids"], ensure_ascii=False))
        check("곡 선택 화면에 곡 이름 ❄️ Must Have Love", st["song"].strip() == "❄️ Must Have Love", st["song"])

        cov = page.evaluate("() => __mhl.cover()")
        print("   · 표지:", json.dumps(cov, ensure_ascii=False))
        check("표지가 art/album-musthavelove.png", cov and cov["src"].endswith(ART), json.dumps(cov, ensure_ascii=False))
        check("표지 이미지가 실제로 로드됨(naturalWidth 512)", cov and cov["natural"] == 512, json.dumps(cov, ensure_ascii=False))

        badges = {}
        for lanes, label, want in ((1, "쉬움", (41, 1, "★☆☆☆☆")), (2, "중간", (68, 2, "★★☆☆☆")),
                                   (3, "어려움", (98, 3, "★★★☆☆"))):
            page.evaluate(f"() => SK.rhythm.select.lanes({lanes})")
            page.wait_for_timeout(2700)          # 난이도 토스트가 사라진 뒤
            s = page.evaluate("() => SK.rhythm.select.state()")
            star = page.evaluate("() => { var e = document.querySelector('#rselStars'); return e ? "
                                 "{ text: e.textContent.trim(), n: Number(e.getAttribute('data-stars')), "
                                 "title: e.getAttribute('title') } : null; }")
            badges[lanes] = (s, star)
            print(f"   · {label}: 박자 {s['noteCount']}개 · 별 {star['n']} {star['text']} · {s['meta']}")
            check(f"{label}: 박자 {want[0]}개", s["noteCount"] == want[0], str(s["noteCount"]))
            check(f"{label}: 곡 정보 줄에 '박자 {want[0]}개'", f"박자 {want[0]}개" in (s["meta"] or ""), s["meta"])
            check(f"{label}: 별점 ★{want[1]}", star["n"] == want[1] and star["text"] == want[2],
                  json.dumps(star, ensure_ascii=False))

        m2 = badges[2][0]
        check("곡 정보에 BPM 150", "BPM 150" in (m2["meta"] or ""), m2["meta"])
        check("곡 정보에 길이 1:18", "1:18" in (m2["meta"] or ""), m2["meta"])
        check("표지 위 BPM 배지 150", page.evaluate("() => (document.querySelector('#rselBadge')||{}).textContent") == "BPM 150",
              page.evaluate("() => (document.querySelector('#rselBadge')||{}).textContent"))
        peek = page.evaluate("() => __mhl.peek()")
        check("앞·뒤 곡 표지(peek)도 로드됨", peek["prev"]["natural"] > 0 and peek["next"]["natural"] > 0,
              json.dumps(peek, ensure_ascii=False))

        page.evaluate("() => SK.rhythm.select.lanes(2)")
        page.wait_for_timeout(2700)
        page.screenshot(path=SHOT_SELECT)
        check("곡 선택 캡처 저장(smart-kicker-v82-mhl-select.png)", os.path.exists(SHOT_SELECT))

        # ------------------------------------------------------- 6. 실제 플레이
        section("6. ▶ 실제 플레이 — 오디오 로드 · 노트 낙하 · 오류 0건")
        page.evaluate("() => SK.rhythm.select.lanes(2)")
        page.wait_for_timeout(200)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'musthavelove', "
                      "lanes: 2, maxMiss: 0 })")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running' && SK.App.run.mode === 'rhythm'",
                               timeout=15000)
        page.wait_for_timeout(900)
        au = page.evaluate("() => __mhl.audio()")
        print("   · 오디오:", json.dumps(au, ensure_ascii=False))
        check("오디오가 audio/must-have-love-78s.mp3", au and au["src"].endswith(AUDIO), json.dumps(au, ensure_ascii=False))
        check("오디오 readyState ≥ 2 (재생 준비됨)", au and au["ready"] >= 2, str(au and au["ready"]))
        check("오디오 길이 78.0초", au and abs((au["duration"] or 0) - 78.0) < 0.1, str(au and au["duration"]))
        check("오디오 재생 중(paused=false)", au and au["paused"] is False, json.dumps(au, ensure_ascii=False))
        check("오디오 오류 없음(error=0)", au and au["err"] == 0, json.dumps(au, ensure_ascii=False))

        stt = page.evaluate("() => SK.rhythm.state()")
        print(f"   · 시작: 노트 {stt['notes']}개 · 난이도 {stt['lanes']} · 낙하 {stt['approachMs']}ms")
        check("플레이 중 노트 68개", stt["notes"] == 68, str(stt["notes"]))
        check("캐비닛 상단 곡 이름 ❄️ Must Have Love",
              "Must Have Love" in (page.evaluate("() => (document.querySelector('#rhythmTrackName')||{}).textContent") or ""),
              page.evaluate("() => (document.querySelector('#rhythmTrackName')||{}).textContent"))

        # 첫 노트 6.55초 → 2초 낙하라 4.55초부터 보임. 5.6초·6.6초 두 번 재서 실제로 떨어지는지
        page.wait_for_timeout(4600)
        n1 = page.evaluate("() => __mhl.notes()")
        page.wait_for_timeout(900)
        n2 = page.evaluate("() => __mhl.notes()")
        print("   · 노트 1:", json.dumps(n1, ensure_ascii=False), "· 노트 2:", json.dumps(n2, ensure_ascii=False))
        check("화면에 떨어지는 노트가 있음(첫 노트 전)", n1["visible"] >= 1, json.dumps(n1, ensure_ascii=False))
        check("노트가 실제로 아래로 내려옴(y 값이 커짐)", n2["ys"] and n1["ys"] and max(n2["ys"]) > max(n1["ys"]),
              f"{n1['ys']} → {n2['ys']}")
        page.screenshot(path=SHOT_PLAY)
        check("플레이 캡처 저장(smart-kicker-v82-mhl-play.png)", os.path.exists(SHOT_PLAY))

        song_ms = page.evaluate("() => SK.rhythm.state().songMs")
        check("곡 시계가 6초를 넘김(음원이 실제로 흐름)", song_ms > 6000, str(song_ms))
        stop_round(page)
        page.evaluate("() => { try { __mhl.clearRoom(); } catch (e) {} }")
        page.wait_for_timeout(300)
        check("데스크톱 JS 오류 0건", errs == [], "; ".join(errs[:4]))
        check("데스크톱 404 없음", bad == [], "; ".join(bad[:4]))
        ctx.close()

        # ------------------------------------------------------- 4. 폰 390×844
        section("4. 📱 폰(390×844) — 칩 보임 · 넘침 0 · 눌러서 곡 선택")
        mctx, mpage, merrs, mbad = open_page(browser, 390, 844, mobile=True)
        mpage.wait_for_timeout(400)
        mchip = mpage.evaluate("() => __mhl.chip()")
        print("   · 폰 칩:", json.dumps(mchip, ensure_ascii=False))
        check("폰: ❄️ Must Have Love 칩 보임", mchip and mchip["visible"], json.dumps(mchip, ensure_ascii=False))
        check("폰: 칩이 카드 안에 들어옴", mchip and mchip["inside"], json.dumps(mchip, ensure_ascii=False))
        mov = mpage.evaluate("() => __mhl.homeOverflow()")
        print("   · 폰 리듬 카드:", json.dumps(mov, ensure_ascii=False))
        check("폰: 삐져나간 버튼 없음", mov["over"] == [], json.dumps(mov["over"], ensure_ascii=False))
        check("폰: 가로 스크롤 없음", mov["docScroll"] <= mov["inner"] + 1, f"{mov['docScroll']} vs {mov['inner']}")

        mpage.evaluate("() => { document.querySelector('.mode-card.rhythm').scrollIntoView({ block: 'center' }); }")
        mpage.wait_for_timeout(300)
        mpage.screenshot(path=SHOT_HOME_MOBILE)
        check("폰 홈 캡처 저장(smart-kicker-v82-mhl-home-mobile.png)", os.path.exists(SHOT_HOME_MOBILE))

        mpage.click('[data-set="rhythmTrack"] [data-v="musthavelove"]')
        mpage.wait_for_timeout(350)
        mpage.evaluate("() => SK.rhythm.select.open()")
        mpage.wait_for_timeout(500)
        mst = mpage.evaluate("() => SK.rhythm.select.state()")
        mcov = mpage.evaluate("() => __mhl.cover()")
        print("   · 폰 곡 선택:", mst["id"], mst["noteCount"], mcov)
        check("폰: 누르고 곡 선택에서 Must Have Love 표지 로드", mst["id"] == "musthavelove" and mcov["natural"] == 512,
              json.dumps(mcov, ensure_ascii=False))
        msel = mpage.evaluate("() => { var r = document.querySelector('#rhythmSelect').getBoundingClientRect();"
                             " return { w: Math.round(r.width), right: Math.round(r.right), inner: window.innerWidth }; }")
        check("폰: 곡 선택 화면이 화면 안에 들어옴", msel["right"] <= msel["inner"] + 1, json.dumps(msel))
        check("폰 JS 오류 0건", merrs == [], "; ".join(merrs[:4]))
        check("폰 404 없음", mbad == [], "; ".join(mbad[:4]))
        mctx.close()
        browser.close()

    # ------------------------------------------------------- 결과
    section("결과")
    total = len(results)
    failed = [r for r in results if not r[1]]
    print(f"  {total - len(failed)}/{total} 통과")
    for name, _, detail in failed:
        print("  FAIL:", name, "::", detail)
    print("\n  캡처:")
    for p in (SHOT_SELECT, SHOT_PLAY, SHOT_HOME_MOBILE):
        print("   ·", p, os.path.exists(p))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
