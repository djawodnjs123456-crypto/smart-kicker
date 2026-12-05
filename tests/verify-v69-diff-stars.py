#!/usr/bin/env python3
"""SMART KICKER v69 — 🎚 난이도(쉬움·중간·어려움) · 🫧 2줄 통일 · ★ 앨범 표지 별점
------------------------------------------------
① 난이도가 이제 화면 줄 수가 아니라 진짜 게임 난이도입니다.
   - 화면은 세 난이도 모두 깔끔한 2줄 (어느 줄에서 떨어져도 미트 하나로 맞음)
   - 쉬움: 노트를 58%로 솎아 내고 · 2.4초 천천히 · 판정 ±0.22/±0.38초
   - 중간: 전체 노트 · 2.0초 · ±0.18/±0.32초
   - 어려움: 전체 노트 · 1.5초 빠르게 · ±0.14/±0.25초
② 난이도별 차트(charts.easy/normal/hard)도 지원, 한 장뿐인 차트는 쉬움에서만 솎아 냄
③ 앨범 표지 위 ★☆☆☆☆ 별점 — 그 곡·그 난이도의 밀도·속도·판정 폭으로 계산, 곡/난이도를 바꾸면 즉시 갱신

1) 문법(esprima) · 버전(v69) · sw.js 캐시 · 소스 규칙
2) 게임 규칙 단위 테스트 (tests/index.html)
3) 💿 곡 선택 — 표지 위 별점 배지 · 난이도 초록/파랑/빨강 · 박자 개수 live
4) 🎵 곡을 넘기면 별점·박자 개수도 바뀜
5) 🛣 세 난이도 모두 2줄 캐비닛 · 노트도 2줄 · 낙하 속도/판정 폭 차이
6) 🫧 쉬움은 실제로 노트가 적고 판정이 넓다 (게임 중)
7) 🏁 결과 카드에 난이도·별점이 같이 나온다
8) 🖥 빔프로젝터 1280x720 · JS 오류 0건 · 캡처
9) 테스트 방 정리

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v69-diff-stars.py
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
PORT = 8869
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9869"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_SELECT = os.path.join(SHOTS, "smart-kicker-v69-song-select.png")
SHOT_EASY = os.path.join(SHOTS, "smart-kicker-v69-song-select-easy.png")
SHOT_HARD = os.path.join(SHOTS, "smart-kicker-v69-song-select-hard.png")
SHOT_GAME = os.path.join(SHOTS, "smart-kicker-v69-rhythm-2lanes.png")
SHOT_PROJ = os.path.join(SHOTS, "smart-kicker-v69-song-select-1280x720.png")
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


# ---------------------------------------------------------------- 1. 문법·버전·소스 규칙
def syntax_check():
    section("1. 문법 · 버전(v69) · 서비스워커 · 소스 규칙")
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
    core = open(os.path.join(ROOT, "js/core.js"), encoding="utf-8").read()

    check("sw.js CACHE = smartkick-v69", "'smartkick-v69'" in sw, sw.splitlines()[3])
    check("sw.js js ?v=69", all(f"./js/{n}.js?v=69" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.69", "Patch 1.0.69" in idx)
    check("sensor.html Patch 1.0.69", "Patch 1.0.69" in sen)
    check("index.html js ?v=69", all(f"js/{n}.js?v=69" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html js ?v=69", all(f"js/{n}.js?v=69" in sen for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("rhythm-maker.html owner-gate ?v=69", "js/owner-gate.js?v=69" in mk)
    check("v68 흔적이 남지 않음", "1.0.68" not in idx and "1.0.68" not in sen and
          "smartkick-v68" not in sw and "?v=68" not in idx and "?v=68" not in sw)

    # 🎚 난이도 표 — 값이 그대로인지 소스에서도 확인
    check("core: 화면 늘 2줄 RHYTHM_VISUAL_LANES = 2", "RHYTHM_VISUAL_LANES = 2" in core)
    for lanes, approach, perfect, good in ((1, 2400, 220, 380), (2, 2000, 180, 320), (3, 1500, 140, 250)):
        pat = f"lanes: {lanes}, key:"
        line = next((l for l in core.splitlines() if pat in l), "")
        check(f"core: 난이도 {lanes} — {approach}ms · ±{perfect}/±{good}",
              f"approachMs: {approach}" in line and f"perfectMs: {perfect}" in line and f"goodMs: {good}" in line,
              line.strip())
    check("core: 쉬움 노트 비율 0.58", "noteRatio: 0.58" in core)
    check("core: rhythmChartForDifficulty 있음", "function rhythmChartForDifficulty(chart, lanes)" in core)
    check("core: rhythmThinNotes 있음", "function rhythmThinNotes(notes, bpm, ratio)" in core)
    check("core: rhythmStarInfo 있음", "function rhythmStarInfo(chart, lanes, trackStars)" in core)
    check("core: 난이도별 차트 charts 정리", "function rhythmChartsMap(raw)" in core)

    # 🖥 화면 규칙
    check("index: 표지 위 별점 배지 #rselStars", 'id="rselStars"' in idx and 'class="rs-stars"' in idx)
    check("index: 별점 배지 CSS(어두운 반투명 + 금색 별)", ".rs-stars{" in idx and "rgba(6,8,16,.62)" in idx and "#ffd83d" in idx)
    check("index: 난이도 버튼 sub = 여유/기본/고속",
          "쉬움<em>여유</em>" in idx and "중간<em>기본</em>" in idx and "어려움<em>고속</em>" in idx)
    check("index: 1줄/2줄/3줄 표기가 사라짐", "초급 1줄" not in idx and "중급 2줄" not in idx and "상급 3줄" not in idx)
    check("index: 난이도 칩이 쉬움·중간·어려움", idx.count('title="쉬움 —') >= 2 and idx.count('title="중간 —') >= 2
          and idx.count('title="어려움 —') >= 2)
    check("index: 경기 중 난이도 칩 #rhythmDiffTag", 'id="rhythmDiffTag"' in idx)
    check("index: 판정 폭을 난이도에서 가져옴",
          "perfectMs: C.rhythmPerfectMs(lanes), goodMs: C.rhythmGoodMs(lanes)" in idx)
    check("index: 낙하 속도도 난이도에서", "hitY / rhythmApproachMs(run)" in idx and "RHYTHM_APPROACH_MS" not in idx)
    check("index: 캐비닛 줄은 늘 2줄", "function rhythmLaneCount(run) {\n    return C.rhythmVisualLanes();" in idx)
    check("index: 결과 카드에 난이도·별점", "result.diffLabel" in idx and "C.rhythmStarText(result.stars || 1)" in idx)


# ---------------------------------------------------------------- 헬퍼 (페이지 안)
HELPERS = r"""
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
/* 별점 배지 모양 — 글자·별 개수·위치·배경 */
window.starBadge = function () {
  var el = document.querySelector('#rselStars');
  if (!el) return null;
  var cs = getComputedStyle(el);
  var wrap = document.querySelector('#rselCoverBtn');
  var r = el.getBoundingClientRect(), wr = wrap ? wrap.getBoundingClientRect() : null;
  return {
    exists: true, text: (el.textContent || '').trim(), stars: parseInt(el.getAttribute('data-stars'), 10) || 0,
    title: el.getAttribute('title') || '', aria: el.getAttribute('aria-label') || '',
    bg: cs.backgroundColor, color: cs.color, goldChar: cs.color,
    topInCover: wr ? Math.round(r.top - wr.top) : -1,
    centered: wr ? Math.abs((r.left + r.width / 2) - (wr.left + wr.width / 2)) <= 3 : false,
    visible: !!(r.width > 0 && r.height > 0) && cs.display !== 'none' && cs.visibility !== 'hidden',
    fs: parseFloat(cs.fontSize), radius: parseFloat(cs.borderTopLeftRadius), backdrop: cs.backdropFilter || ''
  };
};
/* 난이도 버튼 3개 — 글자·색·선택 상태 */
window.diffButtons = function () {
  return Array.prototype.map.call(document.querySelectorAll('#rselDiff [data-lanes]'), function (b) {
    var cs = getComputedStyle(b);
    var em = b.querySelector('em');
    return {
      lanes: Number(b.dataset.lanes),
      label: (b.textContent || '').replace(em ? em.textContent : '', '').trim(),
      sub: em ? em.textContent : '',
      on: b.classList.contains('on'),
      border: cs.borderTopColor, bg: cs.backgroundColor, bgImage: cs.backgroundImage,
      title: b.getAttribute('title') || ''
    };
  });
};
/* 캐비닛 노트 줄 그리기 — 줄 구분선·히트 페달·노트 자리 */
window.cabLanes = function (team) {
  var lay = SK.rhythm.notesLayout(team || 'red');
  var grid = document.querySelector('#rhythmLaneGrid' + (team === 'blue' ? 'Blue' : 'Red'));
  var bar = document.querySelector('#rhythmHitbar' + (team === 'blue' ? 'Blue' : 'Red'));
  var lefts = {};
  (lay ? lay.notes : []).forEach(function (n) { lefts[n.leftPct] = 1; });
  return {
    lanes: lay ? lay.lanes : -1, pads: lay ? lay.pads : -1, dividers: lay ? lay.dividers : -1,
    gridChildren: grid ? grid.children.length : -1,
    barChildren: bar ? bar.children.length : -1,
    noteLanes: (lay ? lay.notes : []).map(function (n) { return n.lane; }),
    noteLefts: Object.keys(lefts).join(','),
    noteWidths: (lay ? lay.notes : []).map(function (n) { return n.wPct; })
  };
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
           notes: st.notes, perfectMs: st.perfectMs, goodMs: st.goodMs, lanes: st.lanes, diffLanes: st.diffLanes };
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
    page.evaluate("() => { try { clearHits(); } catch (e) {} }")
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(260)


def measure_difficulty(page, lanes, track="basic"):
    """그 난이도로 바로 시작 → 노트 수·낙하 속도·판정 폭·2줄 캐비닛을 잽니다."""
    stop_round(page)
    page.evaluate(f"() => SK.rhythm.startVersus({{ immediate: true, select: false, track: '{track}', lanes: {lanes}, maxMiss: 0 }})")
    wait_running(page)
    page.wait_for_timeout(900)
    spd = page.evaluate("() => noteSpeed()")
    st = page.evaluate("() => SK.rhythm.state()")
    cab = page.evaluate("() => ({ red: cabLanes('red'), blue: cabLanes('blue') })")
    stop_round(page)
    return spd, st, cab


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
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=120000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        fails = tp.evaluate("() => (window.__TEST_RESULTS||[]).flatMap(x => (x.results||[]).filter(r => !r.pass).map(r => r.name + ' :: ' + r.detail))")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:260])
        for f in fails[:8]:
            print("   · 실패: " + f)
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 700개 이상", summ and summ["total"] >= 700, str(summ and summ["total"]))
        tctx.close()

        ctx, page, errs = open_page(browser, 1600, 900)
        page.evaluate("() => { try { Sfx.setEnabled(true); Sfx.unlock(); } catch (e) {} }")
        page.wait_for_timeout(300)

        # ---------------------------------------------- 3. 곡 선택 — 별점·난이도 색
        section("3. 💿 곡 선택 — 표지 위 ★ 별점 배지 · 초록/파랑/빨강 난이도 · 박자 개수 live")
        page.evaluate("() => SK.rhythm.select.open()")
        page.wait_for_timeout(500)
        check("곡 선택 화면이 떠 있음", page.evaluate("() => SK.rhythm.select.showing()"))

        rows = {}
        for lanes, label in ((1, "쉬움"), (2, "중간"), (3, "어려움")):
            page.evaluate(f"() => SK.rhythm.select.lanes({lanes})")
            page.wait_for_timeout(2600)      # 난이도 토스트가 사라진 뒤
            st = page.evaluate("() => SK.rhythm.select.state()")
            badge = page.evaluate("() => starBadge()")
            buttons = page.evaluate("() => diffButtons()")
            rows[lanes] = (st, badge, buttons)
            print(f"   · {label}: 별점 {st['stars']} {st['starsText']} · 박자 {st['noteCount']}개 · "
                  f"낙하 {st['approachMs']}ms · 판정 ±{st['perfectMs']}/±{st['goodMs']}ms · 화면 {st['visualLanes']}줄")

        st1, b1, btn1 = rows[1]
        st2, b2, btn2 = rows[2]
        st3, b3, btn3 = rows[3]

        check("별점 배지가 표지 위에 있음", b2["exists"] and b2["visible"], json.dumps(b2, ensure_ascii=False))
        check("별점 배지가 표지 위쪽·가운데", b2["topInCover"] >= 0 and b2["topInCover"] <= 26 and b2["centered"],
              json.dumps({"top": b2["topInCover"], "centered": b2["centered"]}))
        check("별점은 어두운 반투명 배경", "rgba(6, 8, 16" in b2["bg"], b2["bg"])
        check("별은 금색(#ffd83d)", b2["color"] == "rgb(255, 216, 61)", b2["color"])
        check("별 5칸 글자로 표시(★/☆)", re.fullmatch(r"[★☆]{5}", b2["text"]) is not None, b2["text"])
        check("별점이 1~5 사이", 1 <= b2["stars"] <= 5, str(b2["stars"]))
        check("별 배지 설명(title)에 밀도·낙하·판정", "초당" in b2["title"] and "낙하" in b2["title"] and "판정" in b2["title"],
              b2["title"])

        check("난이도 버튼 3개 = 쉬움·중간·어려움",
              [b["label"] for b in btn2] == ["쉬움", "중간", "어려움"], json.dumps([b["label"] for b in btn2], ensure_ascii=False))
        check("난이도 버튼 작은 글씨 = 여유·기본·고속",
              [b["sub"] for b in btn2] == ["여유", "기본", "고속"], json.dumps([b["sub"] for b in btn2], ensure_ascii=False))
        check("쉬움 버튼이 초록(#22c55e 계열)", "rgb(74, 222, 128)" in btn2[0]["border"] or "34, 197, 94" in btn2[0]["bg"],
              json.dumps(btn2[0], ensure_ascii=False))
        check("중간 버튼이 파랑(#3b82f6 계열) — 고르면 파란 그라데이션",
              "rgb(96, 165, 250)" in btn2[1]["border"] or "96, 165, 250" in btn2[1]["bgImage"],
              json.dumps(btn2[1], ensure_ascii=False))
        check("어려움 버튼이 빨강(#ef4444 계열)", "rgb(248, 113, 113)" in btn2[2]["border"] or "239, 68, 68" in btn2[2]["bg"],
              json.dumps(btn2[2], ensure_ascii=False))
        check("고른 난이도만 켜짐(중간)", [b["on"] for b in btn2] == [False, True, False], json.dumps([b["on"] for b in btn2]))
        check("난이도 버튼 설명에 판정 폭(±0.22/0.18/0.14)",
              all(x in btn2[0]["title"] + btn2[1]["title"] + btn2[2]["title"] for x in ("±0.22", "±0.18", "±0.14")),
              btn2[0]["title"])

        check("⭐ 쉬움 < 중간 <= 어려움 별점", st1["stars"] < st2["stars"] <= st3["stars"],
              f"{st1['stars']}/{st2['stars']}/{st3['stars']}")
        check("쉬움·중간·어려움 별점 글자도 따라 바뀜",
              len({b1["text"], b2["text"], b3["text"]}) >= 2, f"{b1['text']} / {b2['text']} / {b3['text']}")
        check("🫧 쉬움은 박자 개수가 줄어듦(중간보다 적음)", st1["noteCount"] < st2["noteCount"],
              f"{st1['noteCount']} vs {st2['noteCount']}")
        check("중간 = 전체 박자 64개", st2["noteCount"] == 64, str(st2["noteCount"]))
        check("어려움도 중간과 같은 전체 박자", st3["noteCount"] == 64, str(st3["noteCount"]))
        check("쉬움 박자는 50~68%", 0.5 <= st1["noteCount"] / st2["noteCount"] <= 0.68,
              f"{st1['noteCount']}/{st2['noteCount']}")
        check("곡 정보 줄에 고른 난이도의 박자 개수", f"박자 {st1['noteCount']}개" in st1["meta"],
              st1["meta"])
        check("낙하 속도 2400/2000/1500ms",
              [st1["approachMs"], st2["approachMs"], st3["approachMs"]] == [2400, 2000, 1500],
              json.dumps([st1["approachMs"], st2["approachMs"], st3["approachMs"]]))
        check("판정 폭 220/380 · 180/320 · 140/250",
              [[st1["perfectMs"], st1["goodMs"]], [st2["perfectMs"], st2["goodMs"]], [st3["perfectMs"], st3["goodMs"]]]
              == [[220, 380], [180, 320], [140, 250]],
              json.dumps([[st1["perfectMs"], st1["goodMs"]], [st2["perfectMs"], st2["goodMs"]], [st3["perfectMs"], st3["goodMs"]]]))
        check("화면 난이도(visualLanes)는 세 난이도 모두 2",
              [st1["visualLanes"], st2["visualLanes"], st3["visualLanes"]] == [2, 2, 2],
              json.dumps([st1["visualLanes"], st2["visualLanes"], st3["visualLanes"]]))

        # 캡처 — 중간(파랑) 선택 상태
        page.evaluate("() => SK.rhythm.select.lanes(2)")
        page.wait_for_timeout(2600)
        page.screenshot(path=SHOT_SELECT)
        check("곡 선택 캡처 저장(smart-kicker-v69-song-select.png)", os.path.exists(SHOT_SELECT))
        page.evaluate("() => SK.rhythm.select.lanes(1)")
        page.wait_for_timeout(2600)
        page.screenshot(path=SHOT_EASY)
        page.evaluate("() => SK.rhythm.select.lanes(3)")
        page.wait_for_timeout(2600)
        page.screenshot(path=SHOT_HARD)
        check("쉬움/어려움 캡처 저장", os.path.exists(SHOT_EASY) and os.path.exists(SHOT_HARD))

        # ---------------------------------------------- 4. 곡을 넘기면 별점·박자도 바뀜
        section("4. 🎵 곡을 넘기면 별점·박자 개수도 함께 바뀜")
        page.evaluate("() => SK.rhythm.select.lanes(2)")
        page.wait_for_timeout(400)
        songRows = {}
        for _ in range(3):
            st = page.evaluate("() => SK.rhythm.select.state()")
            songRows[st["id"]] = st
            print(f"   · {st['id']}: 별점 {st['starsText']} · 박자 {st['noteCount']}개 · {st['meta']}")
            page.evaluate("() => SK.rhythm.select.step(1)")
            page.wait_for_timeout(320)
        check("곡 3개를 넘기며 별점을 모두 읽음", len(songRows) == 3, json.dumps(list(songRows), ensure_ascii=False))
        check("곡마다 박자 개수가 다름", len({v["noteCount"] for v in songRows.values()}) >= 2,
              json.dumps({k: v["noteCount"] for k, v in songRows.items()}, ensure_ascii=False))
        check("곡에 따라 별점도 달라짐", len({v["stars"] for v in songRows.values()}) >= 2,
              json.dumps({k: v["stars"] for k, v in songRows.items()}, ensure_ascii=False))
        # 같은 곡·같은 난이도면 늘 같은 별점
        page.evaluate("() => SK.rhythm.select.pick('basic')")
        page.wait_for_timeout(300)
        again = page.evaluate("() => SK.rhythm.select.state()")
        check("같은 곡·같은 난이도는 늘 같은 별점", again["stars"] == songRows["basic"]["stars"],
              f"{again['stars']} vs {songRows['basic']['stars']}")

        # ---------------------------------------------- 5. 세 난이도 2줄 · 속도 · 판정
        section("5. 🛣 세 난이도 모두 2줄 캐비닛 · 노트도 2줄 · 낙하 속도/판정 폭 차이")
        speeds = {}
        for lanes, label in ((1, "쉬움"), (2, "중간"), (3, "어려움")):
            spd, st, cab = measure_difficulty(page, lanes)
            speeds[lanes] = spd
            print(f"   · {label}: 화면 {st['lanes']}줄 · 노트 {st['notes']}개 · {spd['pxPerMs'] if spd else '?'}px/ms "
                  f"(기대 {spd['expect'] if spd else '?'}) · 판정 ±{st['perfectMs']}/±{st['goodMs']}ms")
            check(f"{label}: 캐비닛이 2줄(줄 구분선 2)", cab["red"]["dividers"] == 2 and cab["red"]["gridChildren"] == 2,
                  json.dumps(cab["red"], ensure_ascii=False))
            check(f"{label}: 히트 페달도 2개", cab["red"]["pads"] == 2 and cab["red"]["barChildren"] == 2,
                  json.dumps(cab["red"], ensure_ascii=False))
            check(f"{label}: 청코너도 2줄", cab["blue"]["dividers"] == 2 and cab["blue"]["pads"] == 2,
                  json.dumps(cab["blue"], ensure_ascii=False))
            check(f"{label}: 노트가 2줄에만 놓임", set(cab["red"]["noteLanes"]) <= {0, 1} and len(set(cab["red"]["noteLanes"])) == 2,
                  cab["red"]["noteLefts"])
            check(f"{label}: 노트 폭 38%(2줄)", all(abs(w - 38) < 0.6 for w in cab["red"]["noteWidths"]),
                  str(cab["red"]["noteWidths"][:4]))
            check(f"{label}: 게임 중 난이도 {lanes}", st["diffLanes"] == lanes, str(st["diffLanes"]))
            check(f"{label}: 게임 중 화면 줄 수 2", st["lanes"] == 2, str(st["lanes"]))
            check(f"{label}: 노트 수 (쉬움 37 · 중간/어려움 64)",
                  st["notes"] == (37 if lanes == 1 else 64), str(st["notes"]))
            check(f"{label}: 판정 폭이 그 난이도 값", [st["perfectMs"], st["goodMs"]]
                  == {1: [220, 380], 2: [180, 320], 3: [140, 250]}[lanes],
                  json.dumps([st["perfectMs"], st["goodMs"]]))
            check(f"{label}: 노트가 실제로 {st['approachMs']}ms 속도로 떨어짐",
                  spd is not None and abs(spd["pxPerMs"] - spd["expect"]) <= 0.002,
                  json.dumps(spd, ensure_ascii=False))

        check("⚡ 어려움 > 중간 > 쉬움 (노트가 더 빠르게 떨어짐)",
              speeds[3] and speeds[2] and speeds[1] and speeds[3]["pxPerMs"] > speeds[2]["pxPerMs"] > speeds[1]["pxPerMs"],
              json.dumps({k: (v or {}).get("pxPerMs") for k, v in speeds.items()}))

        # 게임 화면 캡처 (2줄 캐비닛)
        stop_round(page)
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', lanes: 2, maxMiss: 0 })")
        wait_running(page)
        page.wait_for_timeout(650)      # 첫 노트가 히트선에 닿기 전 — MISS 문구 없이 2줄만 보이는 순간
        page.screenshot(path=SHOT_GAME)
        check("2줄 캐비닛 캡처 저장(smart-kicker-v69-rhythm-2lanes.png)", os.path.exists(SHOT_GAME))
        stop_round(page)

        # ---------------------------------------------- 6. 쉬움은 실제로 쉽다 (판정·노트)
        section("6. 🫧 쉬움은 실제로 노트가 적고 판정이 넓다 (게임 중)")
        # 같은 +200ms 늦은 타격: 쉬움 PERFECT · 중간 GOOD · 어려움 GOOD/MISS 경계
        grades = page.evaluate("""() => {
          var out = {};
          [1, 2, 3].forEach(function (ln) { out[ln] = SK.rhythm.diff.judge(200, ln); });
          return out;
        }""")
        print("   · +200ms 늦은 타격 판정: " + json.dumps(grades))
        check("쉬움 +200ms → PERFECT", grades["1"] == "perfect", grades["1"])
        check("중간 +200ms → GOOD", grades["2"] == "good", grades["2"])
        check("어려움 +200ms → GOOD", grades["3"] == "good", grades["3"])

        easyChart = page.evaluate("() => SK.rhythm.diff.chart('basic', 1)")
        normalChart = page.evaluate("() => SK.rhythm.diff.chart('basic', 2)")
        hardChart = page.evaluate("() => SK.rhythm.diff.chart('basic', 3)")
        check("쉬움 차트 노트 < 중간 차트 노트", easyChart["notes"] < normalChart["notes"],
              f"{easyChart['notes']} vs {normalChart['notes']}")
        check("쉬움 차트 노트 = 전체의 50~68%", 0.5 <= easyChart["notes"] / easyChart["all"] <= 0.68,
              f"{easyChart['notes']}/{easyChart['all']}")
        check("중간·어려움 차트는 전체 노트 그대로",
              normalChart["notes"] == normalChart["all"] and hardChart["notes"] == hardChart["all"],
              f"{normalChart['notes']}/{hardChart['notes']}")
        beat = 60000 / normalChart["bpm"]
        onbeat = sum(1 for t in easyChart["noteList"] if abs(t - round(t / beat) * beat) <= beat * 0.25)
        check("쉬움 차트는 박 위 노트만 남김(90% 이상)", onbeat / easyChart["notes"] >= 0.9,
              f"{onbeat}/{easyChart['notes']}")
        check("쉬움 차트 첫·마지막 박은 그대로",
              easyChart["noteList"][0] == normalChart["noteList"][0] and
              easyChart["noteList"][-1] == normalChart["noteList"][-1],
              f"{easyChart['noteList'][0]}~{easyChart['noteList'][-1]}")

        # ---------------------------------------------- 7. 결과 카드에 난이도·별점
        section("7. 🏁 결과 카드에 난이도·별점이 함께 나온다")
        stop_round(page)
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false, track: 'basic', lanes: 1, maxMiss: 0 })")
        wait_running(page)
        page.wait_for_timeout(600)
        page.evaluate("() => SK.rhythm.finish()")
        page.wait_for_function("() => SK.rhythm.reveal.state().done === true", timeout=15000)
        res = page.evaluate("() => SK.rhythm.lastResult()")
        sub = page.evaluate("() => (document.querySelector('#rrSub')||{}).textContent")
        print("   · 결과: " + json.dumps({k: res.get(k) for k in ("lanes", "diffLabel", "stars", "notes")}, ensure_ascii=False))
        print("   · 결과 줄: " + str(sub))
        check("결과에 난이도(쉬움) 기록", res["lanes"] == 1 and res["diffLabel"] == "쉬움",
              json.dumps([res["lanes"], res["diffLabel"]], ensure_ascii=False))
        check("결과에 별점 기록", 1 <= res["stars"] <= 5, str(res["stars"]))
        check("결과에 쉬움 차트 노트 수(37)", res["notes"] == 37, str(res["notes"]))
        check("결과 줄에 난이도·별점 표시", "쉬움" in (sub or "") and "★" in (sub or ""), str(sub))
        stop_round(page)

        # ---------------------------------------------- 8. 빔프로젝터 화면
        section("8. 🖥 빔프로젝터 1280x720 — 별점 배지·버튼이 다 보이고 넘치지 않음")
        pctx, ppage, perrs = open_page(browser, 1280, 720)
        ppage.evaluate("() => SK.rhythm.select.open()")
        ppage.wait_for_timeout(600)
        ppage.evaluate("() => SK.rhythm.select.lanes(2)")
        ppage.wait_for_timeout(2600)
        layout = ppage.evaluate("""() => {
          var wrap = document.querySelector('#rhythmSelect');
          var badge = document.querySelector('#rselStars');
          var btns = document.querySelectorAll('#rselDiff [data-lanes]');
          var last = btns[btns.length - 1].getBoundingClientRect();
          var cr = wrap.getBoundingClientRect();
          return {
            selScrollW: wrap.scrollWidth, selClientW: wrap.clientWidth,
            selScrollH: wrap.scrollHeight, selClientH: wrap.clientHeight,
            badgeW: Math.round(badge.getBoundingClientRect().width),
            badgeH: Math.round(badge.getBoundingClientRect().height),
            badgeVisible: badge.getBoundingClientRect().width > 0,
            lastBtnRight: Math.round(last.right), wrapRight: Math.round(cr.right),
            lastBtnBottom: Math.round(last.bottom), wrapBottom: Math.round(cr.bottom),
            stars: SK.rhythm.select.state().starsText, notes: SK.rhythm.select.state().noteCount
          };
        }""")
        print("   · " + json.dumps(layout, ensure_ascii=False))
        check("1280x720: 가로 넘침 없음", layout["selScrollW"] <= layout["selClientW"] + 2,
              json.dumps([layout["selScrollW"], layout["selClientW"]]))
        check("1280x720: 세로 넘침 없음", layout["selScrollH"] <= layout["selClientH"] + 2,
              json.dumps([layout["selScrollH"], layout["selClientH"]]))
        check("1280x720: 별점 배지가 보임", layout["badgeVisible"] and layout["badgeH"] >= 14,
              json.dumps([layout["badgeW"], layout["badgeH"]]))
        check("1280x720: 난이도 버튼이 화면 안에", layout["lastBtnRight"] <= layout["wrapRight"] and
              layout["lastBtnBottom"] <= layout["wrapBottom"] + 2,
              json.dumps({k: layout[k] for k in ("lastBtnRight", "wrapRight", "lastBtnBottom", "wrapBottom")}))
        ppage.screenshot(path=SHOT_PROJ)
        check("빔프로젝터 캡처 저장(smart-kicker-v69-song-select-1280x720.png)", os.path.exists(SHOT_PROJ))
        check("1280x720 JS 오류 0건", len(perrs) == 0, "; ".join(perrs[:3]))
        pctx.close()

        # ---------------------------------------------- 9. 오류·정리
        section("9. JS 오류 · 테스트 방 정리")
        print("   · 1600x900 오류: " + (json.dumps(errs[:4], ensure_ascii=False) if errs else "없음"))
        check("1600x900 JS 오류 0건", len(errs) == 0, "; ".join(errs[:3]))
        page.evaluate("() => clearTestRoom()")
        page.wait_for_timeout(300)
        ctx.close()
        browser.close()

    total = len(results)
    passed = sum(1 for _, ok, _ in results if ok)
    print("\n" + "=" * 74)
    print(f"결과: {passed}/{total} 통과" + ("" if passed == total else f" · 실패 {total - passed}"))
    for name, ok, detail in results:
        if not ok:
            print("  ✗ " + name + ("   << " + detail if detail else ""))
    print("=" * 74)
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
