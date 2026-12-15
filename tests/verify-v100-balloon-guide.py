#!/usr/bin/env python3
"""SMART KICKER v100 — 🎯 유도 화살 · ↔ 좌우로! 폭탄 검증
------------------------------------------------------------------------------
2026-12-15 추가 요청 (v99 뒤):
  1. 🎯 유도 화살 아이템 풍선 (보라/청록, 라벨 '유도 화살', 3발 화살과 같은 희귀도)
     · 맞히면 8초간 유도 모드 · HUD '🎯 유도 화살 N초' · 3발 화살과 별개/동시
     · 30초·1분 판에서만 (-3초 폭탄과 같은 조건)
  2. 유도 비행 — 폭탄(-200·-300·-3초·속도업·좌우로!)은 절대 안 맞히고 피해 지나감,
     폭탄 뒤의 점수 풍선을 향해 곡선으로 조향 · 보라/청록 궤적 잔상
  3. ↔ '좌우로!' 폭탄 — 6초간 발사대가 바닥에서 좌우 왕복 (HUD '↔ 좌우 이동 N초')
  4. 버전 v100 배포 · 라이브 검증 · PC(1280) 스크린샷

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v100-balloon-guide.py [--live] [--only=A,B,C,D,E,F,L]
"""
import http.server
import json
import os
import re
import socketserver
import sys
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8899
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM_PARAM = "0100"
ROOM = "0100"                     # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v100-play-1280.png")
SHOT_VS = os.path.join(SHOTS, "smart-kicker-v100-versus-1280.png")
SHOT_GUIDE = os.path.join(SHOTS, "smart-kicker-v100-guide-1280.png")
SHOT_MOVE = os.path.join(SHOTS, "smart-kicker-v100-movebomb-1280.png")
TMP = os.path.join(WS, "work", "v100")
os.makedirs(TMP, exist_ok=True)

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 78 + "\n" + t + "\n" + "=" * 78)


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


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


# ---------------------------------------------------------------- A
def syntax_check():
    section("A. 문법 · 버전 (v100)")
    html = read("index.html")
    blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    bad = []
    for i, b in enumerate(blocks):
        try:
            esprima.parseScript(b)
        except Exception as e:
            bad.append(f"block{i}: {e}")
    check(f"index.html 인라인 스크립트 {len(blocks)}개 문법", not bad, "; ".join(bad))
    for f in ["js/core.js", "js/sfx.js", "js/owner-gate.js", "js/sensor-core.js"]:
        try:
            esprima.parseScript(read(f))
            ok, err = True, ""
        except Exception as e:
            ok, err = False, str(e)
        check(f"{f} 문법", ok, err)
    check("sw.js CACHE = smartkick-v100", "smartkick-v100" in read("sw.js"))
    check("index.html Patch 1.0.100 배지", "Patch 1.0.100" in html)
    check("index.html 스크립트 ?v=100", "js/core.js?v=100" in html and "js/sfx.js?v=100" in html)
    check("sensor.html Patch 1.0.100 · ?v=100",
          "Patch 1.0.100" in read("sensor.html") and "js/core.js?v=100" in read("sensor.html"))
    check("예전 v99 표기 없음", "1.0.99" not in html and "smartkick-v99" not in read("sw.js"))


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    html = read("index.html")
    core = read("js/core.js")

    # 1) 유도 화살 풍선
    check("1) core: guide 타입 (kind item · 무게 2 · 8초 · 라벨 '유도 화살')",
          "guide:    { key: 'guide',    kind: 'item',  score: 0,    weight: 2,  label: '유도 화살', color: '#06b6d4', seconds: 8 }" in core)
    check("1) core: guide 는 30초·1분 판에서만 (timebomb 과 같은 조건)",
          "if (t.key === 'guide' && d < BALLOON_TIME_BOMB_MIN_DUR) continue;" in core)
    check("1) core: balloonPickType allowGuide 인자",
          "function balloonPickType(rand, duration, allowTriple, allowGuide, allowRapid)" in core
          and "if (!allowG && pool[i].key === 'guide') continue;" in core)
    check("1) 게임: 유도 화살은 화면에 동시 1개 (hasGuide)",
          "var hasTriple = false, hasGuide = false, hasRapid = false;" in html
          and "C.balloonPickType(Math.random(), durOf(run), !hasTriple, !hasGuide, !hasRapid)" in html)
    check("1) 맞히면 8초 유도 모드 + HUD 칩",
          "lane.guideUntil = t + C.num(type.seconds, 8) * 1000;" in html
          and "bh-chip guide\">🎯 <span class=\"lbl\">유도 화살</span>" in html)
    check("1) 3발 화살과 별개 (tripleUntil 그대로)", "lane.tripleUntil = t + C.num(type.seconds, 8) * 1000;" in html)

    # 2) 유도 비행
    check("2) 발사 시 guided/target 지정", "guided: guided, target: guided ? guideTargetOf(lane, G, degs[i], t, ox) : null" in html)
    check("2) 목표는 폭탄이 아닌 풍선 (isDodgeType 제외)",
          "if (!b || isDodgeType(b.type)) continue;" in html
          and "return !!t && (t.kind === 'bomb' || t.kind === 'time');" in html)
    check("2) 폭탄 회피 조향 (최대 초당 7rad 곡선 · 꺾을 땐 감속)",
          "var maxTurn = 7.0 * dt;" in html and "var side = off >= 0 ? -1 : 1;" in html
          and "var slow = Math.abs(err) > 1.0 ? 0.5" in html)
    check("2) 폭탄은 충돌 판정에서 통과 (절대 안 맞힘)",
          "if (a.guided && isDodgeType(b.type)) continue;" in html)
    check("2) 보라·청록 유도 궤적 잔상",
          "rgba(124,58,237," in html and "rgba(6,182,212," in html and "a.trail.push({ x: a.x, y: a.y });" in html)

    # 3) 좌우로! 폭탄
    check("3) core: movebomb 타입 (kind bomb · 무게 7 · 6초 · '좌우로!')",
          "movebomb: { key: 'movebomb', kind: 'bomb',  score: 0,    weight: 7,  label: '좌우로!', color: '#2a2f45', seconds: 6 }" in core)
    check("3) 맞히면 6초 좌우 이동 + 경고음/점멸",
          "lane.moveUntil = t + C.num(type.seconds, 6) * 1000;" in html
          and "label = '좌우로!'; col = '#ffd83d';" in html)
    check("3) 발사대가 실제로 좌우로 (bowOffset · drawBow/shoot 공통)",
          "function bowOffset(lane, G, t)" in html and "var lx = bowXOf(lane, G, t);" in html
          and "var ox = bowXOf(lane, G, t);" in html)
    check("3) HUD '↔ 좌우 이동 N초'", "bh-chip move\">↔ <span class=\"lbl\">좌우 이동</span>" in html)

    # 4) ⚡ 속사
    check("4) core: rapid 타입 (kind item · 무게 2 · 7초 · '속사')",
          "rapid:    { key: 'rapid',    kind: 'item',  score: 0,    weight: 2,  label: '속사',     color: '#a3e635', seconds: 7 }" in core)
    check("4) core: 속사 재장전 0.08초 상수",
          "var BALLOON_RAPID_RELOAD_MS = 80;" in core and "BALLOON_RAPID_RELOAD_MS: BALLOON_RAPID_RELOAD_MS" in core)
    check("4) 발사·명중 뒤 재장전이 속사 중엔 0.08초",
          "lane.reloadAt = t + (rapid ? RAPID_MS : RELOAD_MS);" in html
          and "lane.reloadAt = t + (t < lane.rapidUntil ? RAPID_MS : RELOAD_MS);" in html)
    check("4) 속사 중 연타 가드도 짧아짐 (90ms → 30ms)",
          "if (t - lane.lastShot < (rapid ? 30 : 90)) return false;" in html)
    check("4) 맞히면 7초 속사 + HUD 칩",
          "lane.rapidUntil = t + C.num(type.seconds, 7) * 1000;" in html
          and "bh-chip rapid\">⚡ <span class=\"lbl\">속사</span>" in html)
    check("4) 속사 풍선도 화면에 동시 1개", "var hasTriple = false, hasGuide = false, hasRapid = false;" in html
          and "!hasGuide, !hasRapid" in html)


# ---------------------------------------------------------------- C
def pool_check(browser):
    section("C. 풍선 목록 — 유도 화살은 30·60초만 · 동시 1개 · 좌우로! 빈도")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    keys10 = page.evaluate("() => GameCore.balloonTypePool(10).map(t => t.key)")
    keys30 = page.evaluate("() => GameCore.balloonTypePool(30).map(t => t.key)")
    keys60 = page.evaluate("() => GameCore.balloonTypePool(60).map(t => t.key)")
    check("10초 판에 유도 화살 없음", "guide" not in keys10, str(keys10))
    check("30초·60초 판에는 유도 화살 있음",
          "guide" in keys30 and "guide" in keys60, f"{keys30} / {keys60}")
    check("좌우로! 폭탄은 모든 시간대", "movebomb" in keys10 and "movebomb" in keys30, str(keys10))
    w = page.evaluate("""() => { const o = {}; GameCore.balloonTypePool(60).forEach(t => o[t.key] = t.weight); return o; }""")
    check("좌우로! 무게 7 = 속도업과 같음", w.get("movebomb") == 7 and w.get("speedup") == 7, str(w))
    check("유도 화살 무게 2 = 3발 화살과 같음", w.get("guide") == 2 and w.get("triple") == 2, str(w))
    p60 = page.evaluate("""() => { let n = 20000, c = 0;
      for (let i = 0; i < n; i++) if (GameCore.balloonPickType(Math.random(), 60, true, true).key === 'guide') c++;
      return c / n * 100; }""")
    print(f"    유도 화살 확률(1분): {p60:.2f}%")
    check("유도 화살 확률 1~3% (보너스 희귀도)", 1.0 <= p60 <= 3.0, f"{p60:.2f}%")
    blocked = page.evaluate("""() => { const o = {};
      for (const r of [0.0, 0.3, 0.6, 0.9, 0.93, 0.95, 0.97, 0.99]) o[r] = GameCore.balloonPickType(r, 60, true, false).key;
      return o; }""")
    check("allowGuide=false 면 유도 화살이 안 나옴", "guide" not in blocked.values(), str(blocked))
    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D
def guide_arrow_check(browser):
    section("D. 🎯 유도 화살 — 폭탄 뒤 점수 풍선을 곡선으로 맞힘 (1280 1인)")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('유도검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)

    setup = page.evaluate("""() => {
      const run = SK.App.run, lane = run._bl.lanes.red, G = SK.balloon.geo().lanes.red, t = SK.now();
      const mk = (key, x, y, slot) => ({ slot: slot, type: GameCore.balloonType(key),
        bx: x, by: y, sx: x, sy: y, fallDur: 0, sway: 0, tilt: 0, vx: 0,
        r: G.r, phase: 0, jx: 0, jy: 0, born: t });
      lane.balls = [mk('bomb200', G.lx, G.ly - 250, 0), mk('green', G.lx, G.ly - 470, 1)];
      lane.spawnAt = t + 60000;             // 새 풍선이 끼어들지 않게
      lane.arrows.length = 0;
      lane.score = 0;
      lane.guideUntil = t + 6000;           // 6초 유도 모드
      lane.moveUntil = 0;
      lane.aimDeg = 0; lane.swingDir = 1;
      return { lx: G.lx, ly: G.ly, r: G.r, bombY: G.ly - 250, targetY: G.ly - 470 };
    }""")
    page.evaluate("() => { const lane = SK.App.run._bl.lanes.red; lane.aimDeg = 0; SK.balloon.shoot('red'); }")
    page.wait_for_timeout(120)
    st1 = page.evaluate("() => SK.balloon.state()")
    check("유도 화살 모드에서 발사한 화살이 guided", st1["guidedArrows"] >= 1, str(st1["guidedArrows"]))
    page.wait_for_timeout(120)
    st2 = page.evaluate("() => SK.balloon.state()")
    check("비행 중 궤적 잔상이 쌓임 (보라·청록)", st2["maxTrail"] >= 5, str(st2["maxTrail"]))
    page.screenshot(path=SHOT_GUIDE)
    page.wait_for_timeout(1600)
    st3 = page.evaluate("() => SK.balloon.state()")
    ball = page.evaluate("() => SK.balloon.balls()")
    keys = [b for b in ball if b]
    check("폭탄 뒤 점수 풍선을 맞힘 (+100)", st3["score"] == 100, str(st3["score"]))
    check("폭탄(-200)은 맞지 않음 (감점 없음)", st3["score"] >= 0, str(st3["score"]))
    check("폭탄이 화면에 그대로 남아 있음", any(b["key"] == "bomb200" for b in keys),
          str([b["key"] for b in keys]))
    check("초록 풍선은 터져서 사라짐", not any(b["key"] == "green" for b in keys),
          str([b["key"] for b in keys]))

    # 유도 모드가 아니면 폭탄을 그대로 맞히는지 (대조군)
    page.evaluate("""() => {
      const run = SK.App.run, lane = run._bl.lanes.red, G = SK.balloon.geo().lanes.red, t = SK.now();
      const mk = (key, x, y, slot) => ({ slot: slot, type: GameCore.balloonType(key),
        bx: x, by: y, sx: x, sy: y, fallDur: 0, sway: 0, tilt: 0, vx: 0,
        r: G.r, phase: 0, jx: 0, jy: 0, born: t });
      lane.balls = [mk('bomb200', G.lx, G.ly - 250, 0)];
      lane.spawnAt = t + 60000;
      lane.arrows.length = 0;
      lane.score = 0;
      lane.guideUntil = 0; lane.tripleUntil = 0;
      lane.loaded = true;
      lane.aimDeg = 0;
    }""")
    page.evaluate("() => { SK.App.run._bl.lanes.red.aimDeg = 0; SK.balloon.shoot('red'); }")
    page.wait_for_timeout(1400)
    st4 = page.evaluate("() => SK.balloon.state()")
    check("대조군: 유도 모드가 아니면 폭탄을 맞힘 (-200)", st4["score"] == -200, str(st4["score"]))
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- E
def move_bomb_check(browser):
    section("E. ↔ 좌우로! 폭탄 — 맞으면 6초 발사대 좌우 이동 · 끝나면 복귀")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('좌우검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    center = page.evaluate("() => SK.balloon.geo().lanes.red.lx")
    base = page.evaluate("() => SK.balloon.state()")
    check("시작 때 발사대는 가운데", abs(base["bowX"] - center) <= 1, f'{base["bowX"]} vs {center}')

    # 좌우로! 폭탄을 맞힌다
    hit = page.evaluate("() => SK.balloon.hit('movebomb')")
    check("좌우로! 폭탄 명중", hit and hit["key"] == "movebomb", str(hit))
    page.wait_for_timeout(250)
    st = page.evaluate("() => SK.balloon.state()")
    check("HUD/상태에 좌우 이동 6초", st["move"] >= 5, str(st["move"]))
    chip = page.evaluate("() => (document.getElementById('balloonChips')||{}).textContent || ''")
    check("HUD 칩 '↔ 좌우 이동' 표시", "좌우 이동" in chip, chip)

    xs = []
    for _ in range(8):
        page.wait_for_timeout(220)
        xs.append(page.evaluate("() => SK.balloon.state()['bowX']"))
    span = max(xs) - min(xs)
    print("    발사대 X 좌우 이동:", xs, "폭", span)
    check("발사대 X가 실제로 좌우로 움직임 (폭 40px 이상)", span >= 40, f"{xs}")
    page.screenshot(path=SHOT_MOVE)

    page.wait_for_timeout(2400)
    # 6초가 끝날 때가지 기다린다
    for _ in range(40):
        if page.evaluate("() => SK.balloon.state()['move']") == 0:
            break
        page.wait_for_timeout(200)
    page.wait_for_timeout(250)
    st2 = page.evaluate("() => SK.balloon.state()")
    check("6초 뒤 좌우 이동 종료", st2["move"] == 0, str(st2["move"]))
    check("끝나면 가운데로 복귀", abs(st2["bowX"] - center) <= 6, f'{st2["bowX"]} vs {center}')
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("E 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()

    # 청홍 — 맞힌 코너만 이동
    ctx, page, errs2 = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_vs(page, 30)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    g = page.evaluate("() => SK.balloon.geo()")
    page.evaluate("() => SK.balloon.hit('movebomb', 'red')")
    xs_red, xs_blue = [], []
    for _ in range(6):
        page.wait_for_timeout(220)
        s = page.evaluate("() => SK.balloon.state()")
        xs_red.append(s["redBowX"])
        xs_blue.append(s["blueBowX"])
    check("청홍: 맞힌 홍코너 발사대만 움직임",
          max(xs_red) - min(xs_red) >= 30, str(xs_red))
    check("청홍: 청코너 발사대는 가운데 그대로",
          max(xs_blue) - min(xs_blue) <= 2 and abs(xs_blue[0] - g["lanes"]["blue"]["lx"]) <= 2,
          f'{xs_blue} vs {g["lanes"]["blue"]["lx"]}')
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("E-청홍 콘솔 오류 0", not errs2, "; ".join(errs2[:3]))
    ctx.close()


# ---------------------------------------------------------------- F
def hud_and_combo_check(browser):
    section("F. HUD · 3발 화살과 동시 사용 · 회귀")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('콤보')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    page.evaluate("() => SK.balloon.hit('guide')")
    page.wait_for_timeout(200)
    s1 = page.evaluate("() => SK.balloon.state()")
    chip = page.evaluate("() => (document.getElementById('balloonChips')||{}).textContent || ''")
    check("유도 화살 아이템 명중 → 8초", s1["guide"] >= 7, str(s1["guide"]))
    check("HUD 칩 '🎯 유도 화살' 표시", "유도 화살" in chip, chip)
    page.evaluate("() => SK.balloon.hit('triple')")
    page.wait_for_timeout(200)
    s2 = page.evaluate("() => SK.balloon.state()")
    chip2 = page.evaluate("() => (document.getElementById('balloonChips')||{}).textContent || ''")
    check("3발 화살과 동시에 켜짐 (별개)", s2["triple"] >= 7 and s2["guide"] >= 6,
          f'triple={s2["triple"]} guide={s2["guide"]}')
    check("HUD 에 둘 다 표시", "3발 화살" in chip2 and "유도 화살" in chip2, chip2)
    # 둘 다 켜진 상태로 발사 → 3발 모두 guided (풍선을 치우고 발사)
    page.evaluate("""() => { const l = SK.App.run._bl.lanes.red;
      l.balls = l.balls.map(() => null); l.spawnAt = SK.now() + 60000;
      l.loaded = true; l.aimDeg = 0; SK.balloon.shoot('red'); }""")
    page.wait_for_timeout(60)
    s3 = page.evaluate("() => SK.balloon.state()")
    check("3발 화살 + 유도 화살 = 화살 3발 모두 유도",
          s3["arrows"] >= 3 and s3["guidedArrows"] == s3["arrows"],
          f'guided={s3["guidedArrows"]} arrows={s3["arrows"]}')
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1500)
    check("결과 화면 열림", page.evaluate("() => SK.balloon.overOn()"))
    check("F 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- G
def rapid_fire_check(browser):
    section("G. ⚡ 속사 — 명중 뒤 0.5초를 안 기다리고 연속 발사")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('속사검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)

    # 대조군: 속사 없이 발사하면 0.5초를 기다려야 함
    page.evaluate("""() => { const l = SK.App.run._bl.lanes.red; l.rapidUntil = 0; l.loaded = true;
      l.arrows.length = 0; l.aimDeg = 0; SK.balloon.shoot('red'); }""")
    page.wait_for_timeout(140)
    s0 = page.evaluate("() => SK.balloon.state()")
    check("대조군: 보통은 140ms 뒤에도 장전 중 (0.5초 쿨다운)",
          s0["loaded"] is False and s0["reloadLeft"] > 200, f'loaded={s0["loaded"]} left={s0["reloadLeft"]}')
    check("대조군: reloadMs 500", s0["reloadMs"] == 500, str(s0["reloadMs"]))

    # ⚡ 속사 아이템 명중
    hit = page.evaluate("() => SK.balloon.hit('rapid')")
    check("속사 아이템 명중", hit and hit["key"] == "rapid", str(hit))
    page.wait_for_timeout(150)
    s1 = page.evaluate("() => SK.balloon.state()")
    chip = page.evaluate("() => (document.getElementById('balloonChips')||{}).textContent || ''")
    check("명중하면 7초 속사", s1["rapid"] >= 6, str(s1["rapid"]))
    check("HUD 칩 '⚡ 속사' 표시", "속사" in chip, chip)
    check("속사 중 reloadMs 80ms", s1["reloadMs"] == 80, str(s1["reloadMs"]))

    # 속사 중 발사 → 0.15초 안에 다시 장전 → 연속 발사
    page.evaluate("() => { const l = SK.App.run._bl.lanes.red; l.loaded = true; l.arrows.length = 0; l.aimDeg = 0; SK.balloon.shoot('red'); }")
    page.wait_for_timeout(150)
    s2 = page.evaluate("() => SK.balloon.state()")
    check("속사: 150ms 뒤 이미 장전됨", s2["loaded"] is True, f'loaded={s2["loaded"]} left={s2["reloadLeft"]}')
    shots = page.evaluate("""() => {
      const l = SK.App.run._bl.lanes.red; l.arrows.length = 0; l.loaded = true;
      let ok = 0;
      return new Promise(res => {
        let n = 0;
        const id = setInterval(() => {
          l.aimDeg = 0;
          if (SK.balloon.shoot('red')) ok++;
          if (++n >= 4) { clearInterval(id); res({ ok: ok, arrows: l.arrows.length }); }
        }, 120);
      });
    }""")
    print("    120ms 간격 4번 시도:", json.dumps(shots))
    check("속사: 120ms 간격으로 4번 모두 발사됨", shots["ok"] == 4, str(shots))
    check("속사: 화살이 여러 발 떠 있음", shots["arrows"] >= 3, str(shots["arrows"]))

    # 여러 버프가 같이 켜져도 칩이 나란히
    page.evaluate("() => SK.balloon.hit('guide')")
    page.wait_for_timeout(150)
    page.evaluate("() => SK.balloon.hit('triple')")
    page.wait_for_timeout(200)
    chip2 = page.evaluate("() => (document.getElementById('balloonChips')||{}).textContent || ''")
    s3 = page.evaluate("() => SK.balloon.state()")
    check("속사·유도·3발이 동시에 표시",
          all(k in chip2 for k in ("속사", "유도 화살", "3발 화살")), chip2)
    check("세 버프가 서로 다른 시각으로 살아 있음",
          s3["rapid"] >= 5 and s3["guide"] >= 6 and s3["triple"] >= 6,
          f'rapid={s3["rapid"]} guide={s3["guide"]} triple={s3["triple"]}')

    # 속사가 끝나면 다시 0.5초
    page.evaluate("""() => { const l = SK.App.run._bl.lanes.red; l.rapidUntil = SK.now() - 1;
      l.loaded = true; l.arrows.length = 0; l.aimDeg = 0; SK.balloon.shoot('red'); }""")
    page.wait_for_timeout(150)
    s4 = page.evaluate("() => SK.balloon.state()")
    check("속사 끝나면 다시 0.5초 재장전", s4["reloadMs"] == 500 and s4["loaded"] is False,
          f'reloadMs={s4["reloadMs"]} loaded={s4["loaded"]}')
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("G 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- L
def live_site(browser):
    section("L. 라이브 — v100 배포 확인 · 필수 스크린샷")
    ctx, page, errs = open_board(browser, 1280, 720, live=True)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0100 (0000 아님)", room == ROOM, str(room))
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("라이브 Patch 1.0.100", "Patch 1.0.100" in badge, badge)
    sw = page.evaluate("""async () => { try { const r = await fetch('sw.js?x=' + Date.now());
        const t = await r.text(); return (t.match(/const CACHE = '([^']+)'/) || ['', ''])[1]; } catch (e) { return 'ERR'; } }""")
    check("라이브 sw.js = smartkick-v100", sw == "smartkick-v100", sw)
    check("라이브: 유도 화살 풍선 목록(60초)",
          page.evaluate("() => GameCore.balloonTypePool(60).some(t => t.key === 'guide')"))
    check("라이브: 10초 판엔 유도 화살 없음",
          page.evaluate("() => !GameCore.balloonTypePool(10).some(t => t.key === 'guide')"))

    # 1인 — 필수 스크린샷
    page.evaluate("""() => { SK.balloon.setMode('solo'); SK.balloon.setDur(30);
      SK.startGame('balloon', { duration: 30, mode: 'solo' }); }""")
    page.wait_for_timeout(500)
    page.evaluate("() => { SK.balloon.setName('라이브'); SK.balloon.begin(); }")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=15000)
    page.wait_for_timeout(5200)
    page.evaluate("() => SK.balloon.hit('guide')")
    page.wait_for_timeout(150)
    page.evaluate("() => SK.balloon.hit('movebomb')")
    page.wait_for_timeout(900)
    s = page.evaluate("() => SK.balloon.state()")
    check("라이브: 유도 화살·좌우 이동이 동시에 켜짐", s["guide"] >= 6 and s["move"] >= 4,
          f'guide={s["guide"]} move={s["move"]}')
    page.screenshot(path=SHOT_PLAY)
    page.evaluate("() => { const l = SK.App.run._bl.lanes.red; l.loaded = true; l.aimDeg = 0; SK.balloon.shoot('red'); }")
    page.wait_for_timeout(60)
    check("라이브: 유도 화살 비행 중 guided 화살 있음",
          page.evaluate("() => SK.balloon.state()['guidedArrows']") >= 1)
    page.wait_for_timeout(420)
    page.screenshot(path=SHOT_GUIDE)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1600)

    # 청홍 — 필수 스크린샷
    page.evaluate("() => { try { SK.balloon.againToSetup(); } catch (e) {} }")
    page.wait_for_timeout(400)
    page.evaluate("""() => {
      SK.balloon.setMode('versus'); SK.balloon.setDur(30);
      const r = document.getElementById('balloonTeamRed'), b = document.getElementById('balloonTeamBlue');
      if (r) { r.value = '홍태권'; r.dispatchEvent(new Event('input')); }
      if (b) { b.value = '청태권'; b.dispatchEvent(new Event('input')); }
      SK.startGame('balloon', { duration: 30, mode: 'versus' });
    }""")
    page.wait_for_timeout(500)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=15000)
    page.wait_for_timeout(5200)
    page.evaluate("() => SK.balloon.hit('guide', 'blue')")
    page.wait_for_timeout(300)
    page.screenshot(path=SHOT_VS)
    v = page.evaluate("() => SK.balloon.state()")
    check("라이브: 청코너에 유도 화살 켜짐", v["blueGuide"] >= 6, str(v["blueGuide"]))
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1500)
    page.evaluate("() => SK.stopGame()")
    check("L 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()
    for p in (SHOT_PLAY, SHOT_VS):
        check(f"스크린샷 저장: {os.path.basename(p)}", os.path.exists(p) and os.path.getsize(p) > 20000,
              str(os.path.getsize(p) if os.path.exists(p) else 0))


# ---------------------------------------------------------------- helpers
def open_board(browser, w=1280, h=720, mobile=False, live=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(
        "try{localStorage.setItem('sk_owner_gate_v2','%s');"
        "localStorage.removeItem('sk_settings_v1');"
        "localStorage.removeItem('sk_balloon_ranks_v1');"
        "localStorage.removeItem('sk_balloon_name_v1');"
        "localStorage.removeItem('sk_balloon_teams_v2');"
        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, ROOM))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    url = (LIVE if live else f"{BASE}/smart-kicker/index.html") + f"?room={ROOM_PARAM}"
    page.goto(url, wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    page.wait_for_timeout(400)
    page.evaluate("""() => {
      window.__spoke = [];
      const orig = Sfx.speak;
      Sfx.speak = function (t, o) { try { window.__spoke.push(String(t)); } catch (e) {}
        try { return orig.call(Sfx, t, o); } catch (e) { return false; } };
    }""")
    return ctx, page, errs


def enter_solo(page, dur=10):
    page.evaluate(f"() => {{ SK.balloon.setMode('solo'); SK.balloon.setDur({dur}); SK.startGame('balloon', {{duration: {dur}, mode: 'solo'}}); }}")
    page.wait_for_timeout(400)


def enter_vs(page, dur=10):
    page.evaluate(f"() => {{ SK.balloon.setMode('versus'); SK.balloon.setDur({dur}); SK.startGame('balloon', {{duration: {dur}, mode: 'versus'}}); }}")
    page.wait_for_timeout(400)


def clear_test_room(page):
    """전용 방 0100 의 풍선 기록만 지웁니다 (실사용 0000 은 절대 건드리지 않음)"""
    room = page.evaluate("() => SK.App.settings.roomCode")
    if room != ROOM:
        raise SystemExit("테스트 방이 0100 이 아닙니다: " + str(room))
    page.evaluate("() => { try { SK.App.roomRef.child('balloonRanks').remove(); } catch (e) {} }")
    page.evaluate("() => { try { SK.App.local.balloon = {}; } catch (e) {} }")
    page.wait_for_timeout(900)


def main():
    live = "--live" in sys.argv
    only = None
    for a in sys.argv[1:]:
        if a.startswith("--only="):
            only = [x.strip().upper() for x in a.split("=", 1)[1].split(",") if x.strip()]
    serve()
    plan = [
        ("A", lambda b: syntax_check()),
        ("B", lambda b: implementation_check()),
        ("C", pool_check),
        ("D", guide_arrow_check),
        ("E", move_bomb_check),
        ("F", hud_and_combo_check),
        ("G", rapid_fire_check),
        ("L", live_site),
    ]
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])
        for key, fn in plan:
            if key == "L" and not live:
                continue
            if only and key not in only:
                continue
            fn(browser)
        browser.close()
    ok = sum(1 for _, c, _ in results if c)
    total = len(results)
    print("\n" + "=" * 78)
    print(f"결과: {ok}/{total} 통과" + ("  (라이브 포함)" if live else "") + (f"  [섹션 {','.join(only)}]" if only else ""))
    fails = [n for n, c, _ in results if not c]
    if fails:
        print("실패:")
        for n in fails:
            print("  -", n)
    print("=" * 78)
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
