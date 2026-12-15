#!/usr/bin/env python3
"""SMART KICKER v101 — ⚖️ 풍선 터트리기 밸런스·조작 4종 검증
------------------------------------------------------------------------------
2026-12-15 사용자 요청 (v100 뒤):
  "화살 돌아가는거 속도조절도 처음 입구에서 선택할 수 있게 해줘 속도 느림 보통 빠름 이렇게 세 개
   그리고 좌우로는 너무 깔짝 움직여 전체적으로 크게 크게 움직여야할 것 같아 5초정도?
   그리고 아이템은 전부 노란색깔로 유도화살,속사,세발화살 이거
   그리고 폭탄이 너어무 많이나와 밸런스 패치좀해 한번에 5개나왔었어;;;"

  1. 입구(시작 화면)·홈 카드의 화살 회전 속도 선택 (느림 0.68 · 보통 1 · 빠름 1.5)
  2. '좌우로!' 폭탄 — 5초 · 진폭 코너 가로 폭 ~37% (양쪽 끝 근처) · 끝나면 가운데 복귀
  3. 아이템 풍선 3종(🏹 3발·🎯 유도·⚡ 속사) 모두 노란색/골드 통일
  4. 폭탄 밸런스 — 폭탄 비중 ~15~20% · 동시 폭탄 상한 (1인 2개 · 청홍 코너당 1개)

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v101-balloon.py [--live] [--only=A,B,C,D,E,F,L]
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
ROOM_PARAM = "0101"
ROOM = "0101"                     # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_SETUP = os.path.join(SHOTS, "smart-kicker-v101-setup-1280.png")
SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v101-play-1280.png")
SHOT_MOVE = os.path.join(SHOTS, "smart-kicker-v101-move-1280.png")
SHOT_ITEMS = os.path.join(SHOTS, "smart-kicker-v101-items-1280.png")
SHOT_VS = os.path.join(SHOTS, "smart-kicker-v101-versus-1280.png")
SHOT_HOME = os.path.join(SHOTS, "smart-kicker-v101-home-1280.png")
TMP = os.path.join(WS, "work", "v101")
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
    section("A. 문법 · 버전 (v101)")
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
    check("sw.js CACHE = smartkick-v101", "smartkick-v101" in read("sw.js"))
    check("index.html Patch 1.0.101 배지", "Patch 1.0.101" in html)
    check("index.html 스크립트 ?v=101", "js/core.js?v=101" in html and "js/sfx.js?v=101" in html)
    check("sensor.html Patch 1.0.101 · ?v=101",
          "Patch 1.0.101" in read("sensor.html") and "js/core.js?v=101" in read("sensor.html"))
    check("sw.js precache ?v=101", "./js/core.js?v=101" in read("sw.js"))
    check("예전 v100 표기 없음", "1.0.100" not in html and "smartkick-v100" not in read("sw.js"))


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    html = read("index.html")
    core = read("js/core.js")

    # 1) 화살 속도 선택
    check("1) core: 화살 속도 3종 + 배율 0.68·1·1.5",
          "var BALLOON_SWINGS = ['slow', 'normal', 'fast'];" in core
          and "var BALLOON_SWING_MULT = { slow: 0.68, normal: 1, fast: 1.5 };" in core)
    check("1) core: 기본값 보통 (balloonSwing: 'normal')", "balloonSwing: 'normal'," in core)
    check("1) core: sanitizeBalloonSwing / balloonSwingMult 내보냄",
          "sanitizeBalloonSwing: sanitizeBalloonSwing, balloonSwingMult: balloonSwingMult" in core)
    check("1) 입구 칩 3개 (data-bl-swing · 느림·보통·빠름)",
          'id="balloonSwingRow"' in html
          and 'data-bl-swing="slow">느림' in html and 'data-bl-swing="normal">보통' in html
          and 'data-bl-swing="fast">빠름' in html)
    check("1) 홈 카드 칩 3개 (data-set=\"balloonSwing\")",
          'class="mc-set swing-row" data-set="balloonSwing"' in html
          and '<button class="opt" data-v="slow">느림</button>' in html
          and '<button class="opt" data-v="normal">보통</button>' in html
          and '<button class="opt" data-v="fast">빠름</button>' in html)
    check("1) 흔들기 속도에 고른 배율을 곱함 (+ 속도업 2배)",
          "var chosen = C.balloonSwingMult(App.settings.balloonSwing);" in html
          and "lane.aimDeg += lane.swingDir * G.swingDegPerSec * chosen * speedy * dt;" in html)
    check("1) 저장·불러오기 (setSwing · loadSettings 정리)",
          "function setSwing(v)" in html
          and "App.settings.balloonSwing = C.sanitizeBalloonSwing(v);" in html
          and "App.settings.balloonSwing = C.sanitizeBalloonSwing(App.settings.balloonSwing);" in html)
    check("1) 칩 클릭 배선 (입구 · 홈 공통)",
          "Balloon.setSwing(b.dataset.blSwing);" in html
          and "if (key === 'balloonSwing') {\n          Balloon.setSwing(b.dataset.v);" in html)

    # 2) 좌우로!
    check("2) core: movebomb 5초", "movebomb: { key: 'movebomb', kind: 'bomb',  score: 0,    weight: 3,  label: '좌우로!', color: '#2a2f45', seconds: 5 }" in core)
    check("2) 진폭 = 코너 가로 폭 37% (양쪽 끝 근처)",
          "var amp = Math.min(G.w * 0.37, Math.max(0, G.w / 2 - G.padX * 0.85));" in html)
    check("2) 5초에 1.5바퀴 → 끝나면 가운데",
          "return Math.sin(el * Math.PI * 3 / secs) * amp * (0.18 + 0.82 * ramp);" in html)
    check("2) 맞히면 5초 좌우 이동", "lane.moveUntil = t + C.num(type.seconds, 5) * 1000;" in html)

    # 3) 아이템 전부 노란색
    check("3) core: 아이템 3종 모두 #f0b400 (골드)",
          "triple:   { key: 'triple',   kind: 'item',  score: 0,    weight: 2,  label: '3발 화살', color: '#f0b400', icon: '🏹', seconds: 8 }" in core
          and "rapid:    { key: 'rapid',    kind: 'item',  score: 0,    weight: 2,  label: '속사',     color: '#f0b400', icon: '⚡', seconds: 7 }" in core
          and "guide:    { key: 'guide',    kind: 'item',  score: 0,    weight: 2,  label: '유도 화살', color: '#f0b400', icon: '🎯', seconds: 8 }" in core)
    check("3) 아이템 풍선에 이모지·글씨로 구분", "ctx.fillText(type.icon, 0, -r * 0.34);" in html
          and "var ty = r * 0.02;\n          if (type.icon) {" in html)
    check("3) 홈 카드 안내도 노란색으로", 'color:#ffd83d">유도 화살' in html and 'color:#ffd83d">속사' in html)
    check("3) 6초 표기 남지 않음 (좌우로! 5초)", "좌우로! 폭탄을 맞으면 6초" not in html)

    # 4) 폭탄 밸런스
    check("4) core: 폭탄 무게 합 13 (8→13 v100 대비 대폭 하향)",
          "bomb200:  { key: 'bomb200',  kind: 'bomb',  score: -200, weight: 5," in core
          and "bomb300:  { key: 'bomb300',  kind: 'bomb',  score: -300, weight: 3," in core
          and "speedup:  { key: 'speedup',  kind: 'bomb',  score: 0,    weight: 3," in core
          and "movebomb: { key: 'movebomb', kind: 'bomb',  score: 0,    weight: 3," in core
          and "timebomb: { key: 'timebomb', kind: 'time',  score: 0,    weight: 2," in core)
    check("4) core: 동시 폭탄 상한 (1인 2 · 청홍 코너 1)",
          "var BALLOON_BOMB_MAX = { solo: 2, versus: 1 };" in core
          and "return sanitizeBalloonMode(mode) === 'versus' ? BALLOON_BOMB_MAX.versus : BALLOON_BOMB_MAX.solo;" in core)
    check("4) core: allowBomb 인자 (방해 풍선만 제외 · -3초 포함)",
          "function balloonPickType(rand, duration, allowTriple, allowGuide, allowRapid, allowBomb)" in core
          and "if (!allowB && balloonBombish(pool[i])) continue;" in core
          and "function balloonBombish(t) { return !!t && (t.kind === 'bomb' || t.kind === 'time'); }" in core)
    check("4) 게임: 떠 있는 폭탄 수를 세어 상한 넘으면 폭탄 빼고 뽑음",
          "if (C.balloonBombish(others[q].type)) bombs++;" in html
          and "var bombCap = C.balloonBombMax(isVs(run) ? 'versus' : 'solo');" in html
          and "!hasRapid, bombs < bombCap)" in html)


# ---------------------------------------------------------------- C
def swing_speed_check(browser):
    section("C. 화살 회전 속도 — 느림·보통·빠름 (입구 선택 + 실제 흔들림 속도)")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)

    # 홈 카드 칩
    home = page.evaluate("""() => Array.from(document.querySelectorAll('[data-set="balloonSwing"] .opt'))
        .map(b => b.textContent.trim() + (b.classList.contains('on') ? '*' : ''))""")
    check("홈 카드에 느림·보통·빠름 칩 (기본 보통)", home == ["느림", "보통*", "빠름"], str(home))
    page.screenshot(path=SHOT_HOME)

    # 입구(시작 화면) 칩
    enter_solo(page, 30)
    chips = page.evaluate("""() => Array.from(document.querySelectorAll('#balloonSwingRow [data-bl-swing]'))
        .map(b => b.textContent.trim() + (b.classList.contains('on') ? '*' : ''))""")
    check("시작 화면(입구)에 느림·보통·빠름 칩 (기본 보통)", chips == ["느림", "보통*", "빠름"], str(chips))
    page.screenshot(path=SHOT_SETUP)

    # 칩을 누르면 저장 + 표시
    page.click('#balloonSwingRow [data-bl-swing="fast"]')
    page.wait_for_timeout(200)
    st = page.evaluate("""() => ({ s: SK.App.settings.balloonSwing,
        on: Array.from(document.querySelectorAll('#balloonSwingRow [data-bl-swing]'))
             .filter(b => b.classList.contains('on')).map(b => b.textContent.trim()),
        homeOn: Array.from(document.querySelectorAll('[data-set="balloonSwing"] .opt'))
             .filter(b => b.classList.contains('on')).map(b => b.textContent.trim()) })""")
    check("입구에서 '빠름'을 누르면 저장된다", st["s"] == "fast", str(st))
    check("입구·홈 칩이 같이 '빠름'으로 바뀐다", st["on"] == ["빠름"] and st["homeOn"] == ["빠름"], str(st))
    ls = page.evaluate("() => JSON.parse(localStorage.getItem('sk_settings_v1') || '{}').balloonSwing")
    check("localStorage 에 저장", ls == "fast", str(ls))

    # 실제 흔들림 속도 측정 (0 에서 300ms 동안 움직인 각도)
    def rate(mode, speedup=False, ms=300):
        page.evaluate("""(args) => {
          SK.balloon.setSwing(args.mode);
          const l = SK.App.run._bl.lanes.red;
          l.aimDeg = 0; l.swingDir = 1;
          l.speedUpUntil = args.speedup ? SK.now() + 8000 : 0;
        }""", {"mode": mode, "speedup": speedup})
        page.wait_for_timeout(60)
        a = page.evaluate("() => SK.balloon.state()['aimDeg']")
        page.wait_for_timeout(ms)
        b = page.evaluate("() => SK.balloon.state()['aimDeg']")
        return abs(b - a) / (ms / 1000)

    page.evaluate("() => SK.balloon.setName('속도검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    r_normal = rate("normal")
    r_slow = rate("slow")
    r_fast = rate("fast")
    r_speed = rate("slow", speedup=True)
    print(f"    흔들림 속도: 느림 {r_slow:.1f} · 보통 {r_normal:.1f} · 빠름 {r_fast:.1f} 도/초 "
          f"· 느림+속도업 {r_speed:.1f}")
    check("보통 ≈ 96도/초 (기존 그대로)", 80 <= r_normal <= 110, f"{r_normal:.1f}")
    check("느림 = 보통의 0.6~0.75배", 0.58 <= r_slow / r_normal <= 0.78, f"{r_slow / r_normal:.2f}")
    check("빠름 = 보통의 1.4~1.6배", 1.38 <= r_fast / r_normal <= 1.62, f"{r_fast / r_normal:.2f}")
    check("속도업은 고른 속도(느림)에 2배", 1.7 <= r_speed / r_slow <= 2.3, f"{r_speed / r_slow:.2f}")

    # 새로고침해도 고른 속도 유지
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    page.evaluate("() => SK.balloon.setSwing('slow')")
    page.reload(wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    page.wait_for_timeout(500)
    kept = page.evaluate("""() => ({ s: SK.App.settings.balloonSwing,
        on: Array.from(document.querySelectorAll('[data-set="balloonSwing"] .opt'))
             .filter(b => b.classList.contains('on')).map(b => b.textContent.trim()) })""")
    check("새로고침해도 '느림' 유지", kept["s"] == "slow" and kept["on"] == ["느림"], str(kept))
    page.evaluate("() => SK.balloon.setSwing('normal')")
    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D
def move_bomb_check(browser):
    section("D. ↔ 좌우로! — 5초 · 크게 크게(양쪽 끝 근처) · 끝나면 가운데 복귀")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('좌우검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)

    g = page.evaluate("() => SK.balloon.geo().lanes.red")
    W = g["w"]
    center = g["lx"]
    hit = page.evaluate("() => SK.balloon.hit('movebomb')")
    check("좌우로! 폭탄 명중", hit and hit["key"] == "movebomb", str(hit))
    page.wait_for_timeout(120)
    st = page.evaluate("() => SK.balloon.state()")
    check("지속 시간 5초", st["move"] == 5, str(st["move"]))
    check("풍선 상태 move 5초 (core type seconds)", page.evaluate("() => GameCore.balloonType('movebomb').seconds") == 5)

    xs = []
    for _ in range(48):          # 4.8초 동안 100ms 간격
        page.wait_for_timeout(100)
        xs.append(page.evaluate("() => SK.balloon.state()['bowX']"))
        if len(xs) == 18:
            page.screenshot(path=SHOT_MOVE)
    span = max(xs) - min(xs)
    amp = span / 2
    print(f"    화면 폭 {W} · 발사대 이동 폭 {span}px (반폭 {amp}px = {amp / W * 100:.1f}%)")
    check("이동 폭이 화면 폭의 55% 이상 (반폭 27% 이상 — v100 은 17%)", span >= W * 0.55,
          f"span={span} W={W}")
    check("이동 폭이 너무 크지 않음 (반폭 40% 이하 → 코너 밖으로 안 나감)", amp <= W * 0.40,
          f"amp={amp}")

    for _ in range(20):
        if page.evaluate("() => SK.balloon.state()['move']") == 0:
            break
        page.wait_for_timeout(200)
    page.wait_for_timeout(300)
    st2 = page.evaluate("() => SK.balloon.state()")
    check("5초 뒤 좌우 이동 끝", st2["move"] == 0, str(st2["move"]))
    check("끝나면 가운데로 복귀", abs(st2["bowX"] - center) <= 6, f'{st2["bowX"]} vs {center}')
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- E
def item_gold_check(browser):
    section("E. 아이템 풍선 3종 — 모두 노란색(골드) · 이모지·글씨로 구분")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('골드검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)

    # 3종 아이템 + 대조군 초록 풍선을 한 줄에 세우고 캔버스 픽셀을 읽는다
    layout = page.evaluate("""() => {
      const run = SK.App.run, lane = run._bl.lanes.red, G = SK.balloon.geo().lanes.red, t = SK.now();
      const mk = (key, x, y, slot) => ({ slot: slot, type: GameCore.balloonType(key),
        bx: x, by: y, sx: x, sy: y, fallDur: 0, sway: 0, tilt: 0, vx: 0,
        r: G.r, phase: 0, jx: 0, jy: 0, born: t - 1000 });
      const y = (G.zoneTop + G.zoneBot) / 2;
      lane.balls = [];
      const keys = ['triple', 'guide', 'rapid', 'green'];
      keys.forEach((k, i) => {
        lane.balls.push(mk(k, G.x0 + G.w * (0.18 + i * 0.21), y, i));
      });
      lane.spawnAt = t + 60000;
      const cv = document.getElementById('balloonCanvas');
      return { keys: keys, r: G.r, sx: cv.width / cv.clientWidth, sy: cv.height / cv.clientHeight };
    }""")
    page.wait_for_timeout(400)
    balls = page.evaluate("() => SK.balloon.balls()")
    spots = [(b["x"], b["y"], b["key"]) for b in balls if b]
    print("    풍선 위치:", spots)

    px = page.evaluate("""(args) => {
      const cv = document.getElementById('balloonCanvas');
      const ctx = cv.getContext('2d');
      const out = [];
      for (const b of args.balls) {
        // 풍선 몸통 안쪽 여러 점을 찍어 가장 진한 색을 고른다
        const pts = [[-0.35, 0.15], [0.35, 0.15], [0, 0.45], [-0.45, 0.35], [0.45, 0.35], [0, -0.1]];
        let best = null;
        for (const p of pts) {
          const x = Math.round((b.x + p[0] * b.r) * args.sx);
          const y = Math.round((b.y + p[1] * b.r) * args.sy);
          const d = ctx.getImageData(x, y, 1, 1).data;
          const score = d[0] + d[1] - d[2];
          if (!best || score > best.score) best = { score: score, rgb: [d[0], d[1], d[2]] };
        }
        out.push({ key: b.key, rgb: best.rgb });
      }
      return out;
    }""", {"balls": balls, "sx": layout["sx"], "sy": layout["sy"]})
    print("    풍선 색:", px)
    golds = [p for p in px if p["key"] in ("triple", "guide", "rapid")]
    for p in golds:
        r, gg, b = p["rgb"]
        check(f"{p['key']} 풍선이 노란/골드색 (r{ r } g{ gg } b{ b })", r >= 175 and gg >= 110 and b <= 110,
              str(p["rgb"]))
    if len(golds) >= 2:
        fam = [p["rgb"] for p in golds]
        ok_fam = all(r >= 210 and gg >= 140 and b <= 90 and 0.60 <= gg / max(1, r) <= 0.98 for r, gg, b in fam)
        check("세 아이템 풍선이 모두 같은 골드 계열 (그라데이션 밝기 차이만)", ok_fam, str(fam))
    green = [p for p in px if p["key"] == "green"]
    if green:
        r, gg, b = green[0]["rgb"]
        check("대조군 초록 풍선은 골드가 아님 (측정이 살아 있음)", not (r >= 175 and gg >= 110 and b <= 110),
              str(green[0]["rgb"]))
    icons = page.evaluate("() => ['triple','guide','rapid'].map(k => GameCore.balloonType(k).icon)")
    check("아이템마다 다른 이모지 (🏹·🎯·⚡)", icons == ["🏹", "🎯", "⚡"], str(icons))
    page.screenshot(path=SHOT_ITEMS)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("E 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- F
def bomb_cap_check(browser):
    section("F. 폭탄 밸런스 — 확률 하향 · 동시 상한 (1인 2 · 청홍 코너당 1)")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)

    # 확률 (코어)
    share = page.evaluate("""() => { const o = {};
      for (const d of [10, 30, 60]) {
        const pool = GameCore.balloonTypePool(d);
        let total = 0, bomb = 0;
        pool.forEach(t => { total += t.weight; if (t.kind === 'bomb' || t.kind === 'time') bomb += t.weight; });
        o[d] = Math.round(bomb / total * 1000) / 10;
      }
      return o; }""")
    print("    폭탄 비중(%):", share)
    for d in ("10", "30", "60"):
        check(f"폭탄 비중 {d}초 판 15~20%", 15 <= share[d] <= 20, f'{share[d]}%')
    real = page.evaluate("""() => { let n = 30000, c = 0, t = 0;
      for (let i = 0; i < n; i++) { const k = GameCore.balloonPickType(Math.random(), 60).kind; if (k === 'bomb') c++; if (k === 'time') t++; }
      return { bomb: c / n * 100, time: t / n * 100 }; }""")
    print(f"    실제 뽑기: 폭탄 {real['bomb']:.1f}% · -3초 {real['time']:.1f}%")
    check("실제 뽑기에서 폭탄이 20% 미만", real["bomb"] < 20, f"{real['bomb']:.1f}%")
    check("폭탄(순수) 비중 13~18%", 13 <= real["bomb"] <= 18, f"{real['bomb']:.1f}%")

    # 1인 — 폭탄 2개를 세워 두고 빈자리를 채워도 폭탄이 더 안 나온다
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('폭탄상한')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    page.evaluate("""() => {
      const run = SK.App.run, lane = run._bl.lanes.red, G = SK.balloon.geo().lanes.red, t = SK.now();
      const mk = (key, slot) => ({ slot: slot, type: GameCore.balloonType(key),
        bx: G.x0 + G.w * (0.3 + 0.4 * (slot % 2)), by: (G.zoneTop + G.zoneBot) / 2,
        sx: G.x0 + G.w / 2, sy: G.zoneTop, fallDur: 0, sway: 0, tilt: 0, vx: 0,
        r: G.r, phase: 0, jx: 0, jy: 0, born: t - 1000 });
      lane.balls = [];
      for (let i = 0; i < G.count; i++) lane.balls.push(i < 2 ? mk(i === 0 ? 'bomb200' : 'bomb300', i) : null);
      lane.spawnAt = 0;
    }""")
    page.wait_for_timeout(3600)
    st = page.evaluate("() => SK.balloon.state()")
    print("    1인 채워진 뒤:", st["types"], f'폭탄 {st["bombs"]}/{st["bombMax"]}')
    check("1인: 폭탄 2개는 그대로", st["bombs"] == 2, str(st["bombs"]))
    check("1인: 빈자리가 다 채워짐 (게임이 멈추지 않음)", st["balloons"] == st["maxBalls"],
          f'{st["balloons"]}/{st["maxBalls"]}')
    check("1인: 새로 뜬 풍선 중 폭탄이 없음 (상한 2)", st["bombs"] == 2, str(st["types"]))
    # 폭탄을 터뜨린 뒤에도 상한은 그대로 지켜진다 (그 자리에 다시 폭탄이 나올 수 있음)
    page.evaluate("() => SK.balloon.hit('bomb200')")
    page.wait_for_timeout(1800)
    st2 = page.evaluate("() => SK.balloon.state()")
    check("폭탄을 터뜨려도 상한 2 를 넘지 않음", st2["bombs"] <= st2["bombMax"],
          f'{st2["bombs"]}/{st2["bombMax"]} · {st2["types"]}')
    check("터진 자리에 다시 풍선이 채워짐", st2["balloons"] >= 9, str(st2["balloons"]))
    page.screenshot(path=SHOT_PLAY)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    ctx.close()

    # 청홍 — 코너당 1개
    ctx, page, errs2 = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_vs(page, 60)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    page.evaluate("""() => {
      const run = SK.App.run, t = SK.now();
      ['red', 'blue'].forEach(k => {
        const lane = run._bl.lanes[k], G = SK.balloon.geo().lanes[k];
        const mk = () => ({ slot: 0, type: GameCore.balloonType('bomb200'),
          bx: G.x0 + G.w / 2, by: (G.zoneTop + G.zoneBot) / 2,
          sx: G.x0 + G.w / 2, sy: G.zoneTop, fallDur: 0, sway: 0, tilt: 0, vx: 0,
          r: G.r, phase: 0, jx: 0, jy: 0, born: t - 1000 });
        lane.balls = [];
        for (let i = 0; i < G.count; i++) lane.balls.push(i === 0 ? mk() : null);
        lane.spawnAt = 0;
      });
    }""")
    page.wait_for_timeout(4000)
    st = page.evaluate("() => SK.balloon.state()")
    print("    청홍 채워진 뒤:", st["types"], f'폭탄 {st["redBombs"]}/{st["bombMax"]}',
          f'청 {st["blueBombs"]}')
    check("청홍: 코너당 폭탄 1개 그대로", st["redBombs"] == 1 and st["blueBombs"] == 1,
          f'red={st["redBombs"]} blue={st["blueBombs"]}')
    check("청홍: 상한은 코너당 1", st["bombMax"] == 1, str(st["bombMax"]))
    check("청홍: 양쪽 코너가 다 채워짐", st["redBalls"] == st["maxBalls"] and st["blueBalls"] == st["maxBalls"],
          f'{st["redBalls"]}/{st["blueBalls"]} of {st["maxBalls"]}')
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1500)
    check("F 콘솔 오류 0 (로컬)", not errs and not errs2, "; ".join((errs + errs2)[:3]))
    ctx.close()


# ---------------------------------------------------------------- L
def live_site(browser):
    section("L. 라이브 — v101 배포 확인 · PC(1280) 스크린샷")
    ctx, page, errs = open_board(browser, 1280, 720, live=True)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0101 (0000 아님)", room == ROOM, str(room))
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("라이브 Patch 1.0.101", "Patch 1.0.101" in badge, badge)
    sw = page.evaluate("""async () => { try { const r = await fetch('sw.js?x=' + Date.now());
        const t = await r.text(); return (t.match(/const CACHE = '([^']+)'/) || ['', ''])[1]; } catch (e) { return 'ERR'; } }""")
    check("라이브 sw.js = smartkick-v101", sw == "smartkick-v101", sw)
    core = page.evaluate("""async () => { const r = await fetch('js/core.js?x=' + Date.now());
        const t = await r.text();
        return { swing: t.includes("balloonSwing: 'normal'"), gold: t.includes('icon: \\'🎯\\''),
                 cap: t.includes('BALLOON_BOMB_MAX = { solo: 2, versus: 1 }'),
                 mv5: (t.match(/movebomb:[^\\n]*seconds: 5/) || [''])[0].length > 0 }; }""")
    check("라이브 core.js: 화살 속도 기본값", core["swing"], str(core))
    check("라이브 core.js: 아이템 골드·이모지", core["gold"], str(core))
    check("라이브 core.js: 동시 폭탄 상한", core["cap"], str(core))
    check("라이브 core.js: 좌우로! 5초", core["mv5"], str(core))

    # 홈 카드 (느림·보통·빠름 칩)
    home = page.evaluate("""() => Array.from(document.querySelectorAll('[data-set="balloonSwing"] .opt'))
        .map(b => b.textContent.trim() + (b.classList.contains('on') ? '*' : ''))""")
    check("라이브 홈 카드에 느림·보통·빠름", home == ["느림", "보통*", "빠름"], str(home))
    page.screenshot(path=SHOT_HOME)

    # 1인 시작 화면 (입구) — 느림·보통·빠름 포함
    page.evaluate("""() => { SK.balloon.setMode('solo'); SK.balloon.setDur(30);
      SK.startGame('balloon', { duration: 30, mode: 'solo' }); }""")
    page.wait_for_timeout(700)
    chips = page.evaluate("""() => Array.from(document.querySelectorAll('#balloonSwingRow [data-bl-swing]'))
        .map(b => b.textContent.trim() + (b.classList.contains('on') ? '*' : ''))""")
    check("라이브 시작 화면에 느림·보통·빠름", chips == ["느림", "보통*", "빠름"], str(chips))
    page.evaluate("() => SK.balloon.setName('라이브검증')")
    page.evaluate("() => SK.balloon.setSwing('fast')")
    page.wait_for_timeout(400)          # 칩 전환(.14s)이 끝난 뒤 캡처
    check("라이브: '빠름'으로 바꾸면 입구 칩이 따라온다",
          "빠름" in page.evaluate("""() => Array.from(document.querySelectorAll('#balloonSwingRow [data-bl-swing]'))
              .filter(b => b.classList.contains('on')).map(b => b.textContent.trim()).join(',')"""))
    page.screenshot(path=SHOT_SETUP)

    # 1인 플레이 — 자연 상태(풍선 10개·폭탄 최대 2개)에 골드 아이템을 얹어 캐처
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=15000)
    page.wait_for_timeout(6200)
    page.evaluate("""() => {
      /* 자연 상태 그대로 두고 종류만 골드 아이템으로 바꿉니다 (좌·위치 유지) */
      ['triple', 'guide', 'rapid'].forEach((k, i) => SK.balloon.setTypeAt(i, k));
    }""")
    page.wait_for_timeout(700)
    st0 = page.evaluate("() => SK.balloon.state()")
    print("    1인 풍선:", st0["types"], f'폭탄 {st0["bombs"]}/{st0["bombMax"]}')
    check("라이브 1인: 풍선이 여러 개 떠 있음", st0["balloons"] >= 6, str(st0["balloons"]))
    check("라이브 1인: 폭탄이 2개 이하", st0["bombs"] <= 2, f'{st0["bombs"]}/{st0["bombMax"]}')
    check("라이브 1인: 골드 아이템 3종이 화면에 있음",
          all(k in st0["types"] for k in ("triple", "guide", "rapid")), str(st0["types"]))
    # 상한을 꽉 채우면(최대 상태) 더 이상 폭탄이 늘지 않는지 — 화면에도 그대로 보이게
    page.evaluate("""() => {
      const st = SK.balloon.state();
      const keys = ['bomb200', 'bomb300'];
      let n = st.bombs;
      for (let i = 3; i < 10 && n < st.bombMax; i++) {
        if (SK.balloon.setTypeAt(i, keys[n], 'red')) n++;
      }
    }""")
    page.wait_for_timeout(2200)
    st1 = page.evaluate("() => SK.balloon.state()")
    print("    상한까지 채운 뒤:", st1["types"], f'폭탄 {st1["bombs"]}/{st1["bombMax"]}')
    check("라이브 1인: 폭탄 2개를 채워도 더 안 늘어남 (상한 2)",
          st1["bombs"] <= 2, f'{st1["bombs"]}/{st1["bombMax"]} · {st1["types"]}')
    page.screenshot(path=SHOT_PLAY)
    page.evaluate("() => SK.balloon.hit('movebomb')")
    page.wait_for_timeout(1400)
    st = page.evaluate("() => SK.balloon.state()")
    check("라이브: 좌우 이동 5초 켜짐", st["move"] >= 3, str(st["move"]))
    page.screenshot(path=SHOT_MOVE)
    kinds = page.evaluate("() => SK.balloon.state()['types']")
    print("    화면 풍선:", kinds)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1600)
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)

    # 청홍 플레이
    page.evaluate("""() => {
      SK.balloon.setMode('versus'); SK.balloon.setDur(30);
      const r = document.getElementById('balloonTeamRed'), b = document.getElementById('balloonTeamBlue');
      if (r) { r.value = '홍태권'; r.dispatchEvent(new Event('input')); }
      if (b) { b.value = '청태권'; b.dispatchEvent(new Event('input')); }
      SK.startGame('balloon', { duration: 30, mode: 'versus' });
    }""")
    page.wait_for_timeout(600)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=15000)
    page.wait_for_timeout(5200)
    page.evaluate("""() => { SK.balloon.setTypeAt(0, 'triple', 'red'); SK.balloon.setTypeAt(0, 'guide', 'blue'); }""")
    page.wait_for_timeout(600)
    st = page.evaluate("() => SK.balloon.state()")
    check("라이브 청홍: 코너당 폭탄 1개 이하", st["redBombs"] <= 1 and st["blueBombs"] <= 1,
          f'red={st["redBombs"]} blue={st["blueBombs"]}')
    check("라이브 청홍: 양쪽 코너에 골드 아이템",
          "triple" in st["types"] or "guide" in st["types"], str(st["types"]))
    # 코너마다 폭탄 1개(상한) 상태를 보이게
    page.evaluate("""() => {
      const st = SK.balloon.state();
      ['red', 'blue'].forEach(k => {
        const cur = k === 'red' ? st.redBombs : st.blueBombs;
        if (cur >= st.bombMax) return;
        const key = k === 'red' ? 'bomb200' : 'bomb300';
        for (let i = 0; i < 6; i++) { if (SK.balloon.setTypeAt(i, key, k)) break; }
      });
    }""")
    page.wait_for_timeout(2000)
    st = page.evaluate("() => SK.balloon.state()")
    check("라이브 청홍: 코너마다 폭탄 1개(상한) 유지",
          st["redBombs"] <= 1 and st["blueBombs"] <= 1,
          f'red={st["redBombs"]} blue={st["blueBombs"]}')
    print("    청홍 풍선:", st["types"], f'폭탄 {st["redBombs"]}/{st["blueBombs"]}')
    page.screenshot(path=SHOT_VS)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1500)
    page.evaluate("() => SK.stopGame()")
    check("L 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()
    for p in (SHOT_HOME, SHOT_SETUP, SHOT_PLAY, SHOT_MOVE, SHOT_VS):
        check(f"스크린샷 저장: {os.path.basename(p)}", os.path.exists(p) and os.path.getsize(p) > 20000,
              str(os.path.getsize(p) if os.path.exists(p) else 0))


# ---------------------------------------------------------------- helpers
def open_board(browser, w=1280, h=720, mobile=False, live=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(
        "try{localStorage.setItem('sk_owner_gate_v2','%s');"
        "if(!sessionStorage.getItem('sk_init')){sessionStorage.setItem('sk_init','1');"
        "localStorage.removeItem('sk_settings_v1');"
        "localStorage.removeItem('sk_balloon_ranks_v1');"
        "localStorage.removeItem('sk_balloon_name_v1');"
        "localStorage.removeItem('sk_balloon_teams_v2');}"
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
    """전용 방 0101 의 풍선 기록만 지웁니다 (실사용 0000 은 절대 건드리지 않음)"""
    room = page.evaluate("() => SK.App.settings.roomCode")
    if room != ROOM:
        raise SystemExit("테스트 방이 0101 이 아닙니다: " + str(room))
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
        ("C", swing_speed_check),
        ("D", move_bomb_check),
        ("E", item_gold_check),
        ("F", bomb_cap_check),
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
