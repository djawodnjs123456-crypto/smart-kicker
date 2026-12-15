#!/usr/bin/env python3
"""SMART KICKER v102 — 💣 풍선 터트리기 '폭탄 5초 자동 소멸·재생성' 검증
------------------------------------------------------------------------------
2026-12-15 사용자 요청 (v101 뒤):
  "폭탄이 내 앞에있으면 걍 거기는 못쏘니까 막히는건데 5초 정도 지나면
   폭탄 풍선은 터지고 다시 생성되는걸로"

  1. 폭탄(-200·-300·-3초·속도업·좌우로!)이 안착하고 5초 동안 안 맞으면
     감점·페널티 없이 조용히 연기만 남기고 사라진다 (점수·경고음·번쩍임 없음)
  2. 사라진 자리는 기존 리젠 규칙(0.3초 뒤)대로 위에서 새 풍선이 내려온다
  3. 마지막 1.3초는 도화선 불꽃·불티·테두리 깜빡임으로 곧 사라짐을 알린다
  4. 화살로 직접 맞히면 예전처럼 감점·효과가 정상 발동한다
  5. 청홍 대결도 코너마다 따로 소멸·재생성되고, 동시 폭탄 상한(1인 2·코너 1) 유지
  6. 경기 시작 전(대기 화면)에 떠 있던 시간은 도화선에 세지 않는다

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v102-balloon.py [--live] [--only=A,B,C,D,E,F,G,L]
"""
import http.server
import os
import re
import socketserver
import sys
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8902
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM_PARAM = "0102"
ROOM = "0102"                     # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_SETUP = os.path.join(SHOTS, "smart-kicker-v102-setup-1280.png")
SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v102-play-1280.png")
SHOT_WARN = os.path.join(SHOTS, "smart-kicker-v102-fuse-1280.png")
SHOT_FIZZLE = os.path.join(SHOTS, "smart-kicker-v102-fizzle-1280.png")
SHOT_VS = os.path.join(SHOTS, "smart-kicker-v102-versus-1280.png")
TMP = os.path.join(WS, "work", "v102")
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
    section("A. 문법 · 버전 (v102)")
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
    check("sw.js CACHE = smartkick-v102", "smartkick-v102" in read("sw.js"))
    check("index.html Patch 1.0.102 배지", "Patch 1.0.102" in html)
    check("index.html 스크립트 ?v=102", "js/core.js?v=102" in html and "js/sfx.js?v=102" in html)
    check("sensor.html Patch 1.0.102 · ?v=102",
          "Patch 1.0.102" in read("sensor.html") and "js/core.js?v=102" in read("sensor.html"))
    check("sw.js precache ?v=102", "./js/core.js?v=102" in read("sw.js"))
    check("예전 v101 표기 없음",
          "1.0.101" not in html and "smartkick-v101" not in read("sw.js")
          and "?v=101" not in read("sensor.html"))


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    html = read("index.html")
    core = read("js/core.js")

    check("core: 도화선 5초 · 경고 1.3초",
          "var BALLOON_BOMB_FUSE_MS = 5000;" in core
          and "var BALLOON_BOMB_FUSE_WARN_MS = 1300;" in core)
    check("core: 도화선 시작 = 안착 시각 (born + fallDur)",
          "var settle = num(b && b.born, 0) + Math.max(0, num(b && b.fallDur, 0));" in core)
    check("core: 경기 시작 전 시간은 세지 않음 (startAt)",
          "return s > settle ? s : settle;" in core)
    check("core: balloonBombFuse 내보냄",
          "balloonBombFuse: balloonBombFuse," in core
          and "BALLOON_BOMB_FUSE_MS: BALLOON_BOMB_FUSE_MS" in core)
    check("core: 폭탄이 아니면 null",
          "if (!balloonBombish(b && b.type)) return null;" in core)
    check("core: 경고 구간 = 1.3초 이하",
          "warning: left > 0 && left <= BALLOON_BOMB_FUSE_WARN_MS," in core)

    check("게임: 매 프레임 도화선이 다 탄 폭탄을 찾아 조용히 소멸",
          "var fuse = C.balloonBombFuse(bombBall, t, run.startAt);" in html
          and "if (!fuse || !fuse.expired) continue;" in html
          and "lane.balls[fb] = null;" in html)
    check("게임: 소멸은 점수·번쩍임·폭탄음을 부르지 않음 (fizzleBalloon 만)",
          "fizzleBalloon(lane, bombBall, t);" in html
          and "function fizzleBalloon(lane, b, t)" in html
          and "popBalloon(run, key, lane, t, hit" in html)
    check("게임: 소멸한 자리는 0.3초(REFILL_MS) 뒤 보충 예약",
          "var refillAt = t + REFILL_MS;" in html
          and "lane.spawnAt = (lane.spawnAt && lane.spawnAt > t) ? Math.min(lane.spawnAt, refillAt) : refillAt;" in html)
    check("게임: 연기·불티가 둥글게 · 연기는 살짝 떠오름",
          "round: true, grav: spark ? 60 : -80" in html and "var spark = i < 6;" in html
          and "if (pt.round) {" in html and "pt.grav === undefined ? 900 : pt.grav" in html)
    check("그리기: 마지막 1.3초 테두리 깜빡임 + 불티",
          "var fuseWarn = !!(fuse && fuse.warning);" in html
          and "if (fuseWarn) {" in html
          and "rgba(255,216,61,' + (0.10 + 0.26 * fusePulse)" in html
          and "ctx.ellipse(0, r * 0.04, r * 1.06, r * 1.04, 0, 0, Math.PI * 2);" in html
          and "var spAng = t * 0.009 + sp * 2.1 + b.phase;" in html)
    check("그리기: 도화선 불꽃이 경고 때 커짐",
          "+ fusePulse * 0.45" in html)
    check("입구 안내: '폭탄은 그냥 두면 5초 뒤 저절로 사라져요'",
          "💣 폭탄은 그냥 두면 5초 뒤 저절로 사라져요" in html)
    check("검증용: state 에 fizzles·fuseWarn·fuseMin",
          "fizzles: L.fizzles || 0," in html and "fuseWarn: L.balls.filter(Boolean).filter" in html
          and "fuseMin: L.balls.filter(Boolean).reduce" in html)
    check("검증용: balls 에 fuseLeft·fuseWarn",
          "fuseLeft: fuse ? Math.round(fuse.leftMs) : null," in html)
    check("검증용: 청홍은 코너별 fizzles",
          "out.redFizzles = L.fizzles || 0; out.blueFizzles = B.fizzles || 0;" in html)


# ---------------------------------------------------------------- 브라우저 도우미
def lane_bombs(page, items, team="red", block_spawn=True):
    """코너에 지정한 풍선만 세웁니다. items: [{key, fx, fy, age}] (age=안착한 지 지난 ms)"""
    return page.evaluate("""(args) => {
      const run = SK.App.run;
      const lane = run._bl.lanes[args.team || 'red'];
      const G = SK.balloon.geo().lanes[args.team || 'red'];
      const t = SK.now();
      lane.balls = [];
      for (let i = 0; i < G.count; i++) lane.balls.push(null);
      lane.spawnAt = args.block ? t + 600000 : 0;
      args.items.forEach((it, idx) => {
        lane.balls[idx] = {
          slot: idx, type: GameCore.balloonType(it.key),
          bx: G.x0 + G.w * it.fx, by: G.zoneTop + (G.zoneBot - G.zoneTop) * it.fy,
          sx: G.x0 + G.w * it.fx, sy: G.zoneTop, fallDur: 0, sway: 0, tilt: 0, vx: 0,
          r: G.r, phase: 0, jx: 0, jy: 0, born: t - (it.age || 0),
          tag: it.tag || null
        };
      });
      return { t: t, startAt: run.startAt, count: G.count };
    }""", {"items": items, "team": team, "block": block_spawn})


def start_solo(page, dur=60, name="폭탄검증"):
    page.evaluate(f"() => {{ SK.balloon.setMode('solo'); SK.balloon.setDur({dur});"
                  f" SK.startGame('balloon', {{duration: {dur}, mode: 'solo'}}); }}")
    page.wait_for_timeout(350)
    page.evaluate(f"() => SK.balloon.setName('{name}')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }",
                           timeout=15000)
    page.wait_for_timeout(4200)          # 처음 풍선 3개가 다 내려와 자리 잡을 때까지


# ---------------------------------------------------------------- C
def tagged_fuses(page, tag="v102"):
    """방금 세운(표식 단 폭탄)만 골라 남은 도화선을 읽습니다"""
    return page.evaluate("""(tag) => {
      const run = SK.App.run, t = SK.now();
      return run._bl.lanes.red.balls.filter(Boolean).filter(b => b.tag === tag).map(b => ({
        key: b.type.key,
        left: Math.round(GameCore.balloonBombFuse(b, t, run.startAt).leftMs),
        warn: !!GameCore.balloonBombFuse(b, t, run.startAt).warning
      }));
    }""", tag)


def auto_expire_check(browser):
    section("C. 5초 자동 소멸 — 감점·페널티 없이 조용히 사라지고 빈자리 보충 (1인)")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    start_solo(page, 60)
    page.wait_for_timeout(3200)          # 도화선을 4.3초까지 태우려면 경기가 5초 넘게 흘러야 함 (startAt 기준)

    # 폭탄 2개만 세우고(-200 · -3초) 각각 4.3초 / 3.7초 전에 안착한 상태로 만든다
    lane_bombs(page, [
        {"key": "bomb200", "fx": 0.40, "fy": 0.30, "age": 4300, "tag": "v102"},
        {"key": "timebomb", "fx": 0.60, "fy": 0.55, "age": 3700, "tag": "v102"},
    ])
    page.wait_for_timeout(150)
    st0 = page.evaluate("() => SK.balloon.state()")
    base_fizzle = st0["fizzles"]
    fz = tagged_fuses(page)
    print(f"    안착 뒤 남은 도화선(초): {[round(f['left'] / 100) / 10 for f in fz]} · 점수 {st0['score']} · 남은 시간 {st0['endsIn']}ms")
    check("세운 폭탄 2개에 도화선이 붙어 있음", len(fz) == 2 and all(f["left"] is not None for f in fz), str(fz))
    check("남은 도화선이 0~5초 사이", len(fz) == 2 and all(0 <= f["left"] <= 5000 for f in fz), str(fz))
    check("폭탄 2개 · 점수 0", st0["bombs"] >= 2 and st0["score"] == 0,
          f'bombs={st0["bombs"]} score={st0["score"]}')

    ends0 = st0["endsIn"]
    # 1.3초 안쪽(아직 안 터짐) — 둘 다 그대로 있어야 한다
    page.wait_for_timeout(400)
    mid = tagged_fuses(page)
    st_mid = page.evaluate("() => SK.balloon.state()")
    check("5초 전에는 아직 안 사라짐 (도화선만 타고 있음)", len(mid) == 2 and st_mid["fizzles"] == base_fizzle,
          f'tagged={len(mid)} fizzles={st_mid["fizzles"]}(기준 {base_fizzle})')

    # 5초가 지나기를 기다린다 (bomb200 이 먼저, -3초가 0.6초 뒤)
    page.wait_for_timeout(1900)
    st1 = page.evaluate("() => SK.balloon.state()")
    flash = page.evaluate("() => !!document.getElementById('balloonBombFlash').classList.contains('on')")
    gone = tagged_fuses(page)
    gained = st1["fizzles"] - base_fizzle
    print(f"    5초 뒤: 세운 폭탄 {len(gone)}개 남음 · 저절로 사라진 수 {gained} · 점수 {st1['score']} · {st1['types']}")
    check("세운 폭탄 2개가 모두 스스로 사라짐", len(gone) == 0, str(gone))
    check("자동 소멸로 2개가 기록됨", gained >= 2, f'기준 {base_fizzle} → {st1["fizzles"]}')
    check("감점 없음 (점수 그대로 0)", st1["score"] == 0, str(st1["score"]))
    check("폭탄 경고 번쩍임 없음 (조용히)", not flash, "balloonBombFlash.on")
    check("-3초 페널티 없음 (남은 시간이 줄지 않음)", st1["endsIn"] > ends0 - 3200,
          f'{ends0} → {st1["endsIn"]}')
    check("게임은 계속 진행 중 (시간 종료 아님)", not st1["over"] and st1["endsIn"] > 20000, str(st1["endsIn"]))

    # 빈자리 보충 — 위에서 새 풍선이 내려오는지
    page.wait_for_timeout(600)
    st2 = page.evaluate("() => SK.balloon.state()")
    check("빈자리에 새 풍선이 보충됨", st2["balloons"] >= 2, f'{st2["balloons"]}/{st2["maxBalls"]}')
    page.wait_for_timeout(2600)
    st3 = page.evaluate("() => SK.balloon.state()")
    print(f"    재생성 뒤: {st3['types']} ({st3['balloons']}/{st3['maxBalls']})")
    check("보충된 풍선이 위에서 내려와 자리를 다 채움", st3["balloons"] == st3["maxBalls"],
          f'{st3["balloons"]}/{st3["maxBalls"]}')
    check("보충된 풍선은 동시 폭탄 상한을 넘지 않음", st3["bombs"] <= st3["bombMax"],
          f'bombs={st3["bombs"]}/{st3["bombMax"]} · {st3["types"]}')
    check("점수는 여전히 0 (보충도 감점 없음)", st3["score"] == 0, str(st3["score"]))
    page.screenshot(path=SHOT_PLAY)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D
def direct_hit_check(browser):
    section("D. 직접 맞히면 예전처럼 감점·효과 정상 발동")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    start_solo(page, 60)

    hits = page.evaluate("""() => {
      const out = {};
      out.fz0 = SK.balloon.state()['fizzles'];
      out.bomb200 = SK.balloon.hit('bomb200');
      out.score200 = SK.balloon.state()['score'];
      out.bomb300 = SK.balloon.hit('bomb300');
      out.score300 = SK.balloon.state()['score'];
      out.fz1 = SK.balloon.state()['fizzles'];
      return out;
    }""")
    print("    -200/-300 맞힘:", hits)
    check("-200 폭탄을 맞히면 -200", hits["score200"] == -200, str(hits["score200"]))
    check("-300 폭탄을 맞히면 -300 (누적 -500)", hits["score300"] == -500, str(hits["score300"]))
    flash = page.evaluate("() => document.getElementById('balloonBombFlash').classList.contains('on')")
    check("맞혔을 때는 화면 번쩍임이 켜짐 (자동 소멸과 구분)", flash, "flash off")
    st = page.evaluate("() => SK.balloon.state()")
    check("맞혀서 터진 것은 자동 소멸로 세지 않음", hits["fz1"] == hits["fz0"],
          f'fizzles {hits["fz0"]} → {hits["fz1"]}')

    # -3초
    page.wait_for_timeout(1200)
    before = page.evaluate("() => SK.balloon.state()['endsIn']")
    page.evaluate("() => SK.balloon.hit('timebomb')")
    page.wait_for_timeout(150)
    after = page.evaluate("() => SK.balloon.state()['endsIn']")
    print(f"    -3초 맞힘: {before} → {after}ms")
    check("-3초를 맞히면 남은 시간이 3초 줄어듦", 2600 <= before - after <= 3500, f"{before - after}ms")

    # 속도업 · 좌우로!
    se = page.evaluate("""() => { SK.balloon.hit('speedup'); return SK.balloon.state()['speedUp']; }""")
    fz_a = page.evaluate("() => SK.balloon.state()['fizzles']")
    check("속도업을 맞히면 속도업 켜짐 (6초)", 4 <= se <= 6, str(se))
    mv = page.evaluate("""() => { SK.balloon.hit('movebomb'); return SK.balloon.state()['move']; }""")
    check("좌우로!를 맞히면 좌우 이동 5초", 3 <= mv <= 5, str(mv))
    fz_b = page.evaluate("() => SK.balloon.state()['fizzles']")
    check("맞힌 폭탄도 자동 소멸로 안 세짐 (억울한 소멸 0)", fz_b == fz_a, f'fizzles {fz_a} → {fz_b}')
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- E
def fuse_warning_check(browser):
    section("E. 마지막 1.3초 — 도화선 불꽃·불티·테두리 깜빡임 (은은하게)")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    start_solo(page, 60)
    page.wait_for_timeout(2600)

    # 폭탄 하나만 가운데 세우고, 경고 전 / 경고 중 화면 픽셀을 비교한다
    def gold_ring(fuse_age):
        """폭탄을 (age) 만큼 전에 안착시킨 뒤 테두리 바깥 고리에서 금빛 픽셀 수를 잰다"""
        lane_bombs(page, [{"key": "bomb300", "fx": 0.5, "fy": 0.5, "age": fuse_age}])
        page.wait_for_timeout(120)
        out = page.evaluate("""() => {
          const b = SK.balloon.balls()[0];
          const st = SK.balloon.state();
          const cv = document.getElementById('balloonCanvas');
          const ctx = cv.getContext('2d');
          const sx = cv.width / cv.clientWidth, sy = cv.height / cv.clientHeight;
          let gold = 0, total = 0;
          for (let k = 0; k < 96; k++) {
            const a = k / 96 * Math.PI * 2;
            for (const f of [1.02, 1.06, 1.10]) {          /* 풍선 테두리 바로 바깥 고리 */
              const x = Math.round((b.x + Math.cos(a) * b.r * f) * sx);
              const y = Math.round((b.y + Math.sin(a) * b.r * f) * sy);
              const d = ctx.getImageData(x, y, 1, 1).data;
              total++;
              if (d[0] >= 195 && d[1] >= 150 && d[2] <= 165) gold++;
            }
          }
          return { gold: gold, total: total, fuseWarn: st['fuseWarn'], fuseMin: st['fuseMin'] };
        }""")
        return out

    calm = gold_ring(3000)                  # 2초 남음 — 경고 전
    print(f"    경고 전: 금빛 테두리 {calm['gold']}/{calm['total']} · fuseWarn={calm['fuseWarn']} · 남은 {calm['fuseMin']}ms")
    check("경고 전에는 은은한 금빛 테두리 없음", calm["fuseWarn"] == 0 and calm["gold"] <= 12,
          f'gold={calm["gold"]} warn={calm["fuseWarn"]}')

    # 경고 구간(남은 1.3초) 안에서 여러 프레임을 재어 가장 밝은 순간을 잡는다 (깜빡임)
    best = None
    for _ in range(5):
        r = gold_ring(4100)                  # 0.9초 남음
        if best is None or r["gold"] > best["gold"]:
            best = r
        page.wait_for_timeout(90)
    print(f"    경고 중: 금빛 테두리 최대 {best['gold']}/{best['total']} · fuseWarn={best['fuseWarn']} · 남은 {best['fuseMin']}ms")
    check("경고 구간에서 fuseWarn = 1", best["fuseWarn"] == 1, str(best["fuseWarn"]))
    check("경고 구간에 테두리가 금빛으로 깜빡임 (경고 전보다 확실히 많음)",
          best["gold"] >= calm["gold"] + 20, f'calm={calm["gold"]} warn={best["gold"]}')
    check("남은 도화선이 1.3초 이하로 표시됨", 0 < best["fuseMin"] <= 1300, str(best["fuseMin"]))

    # 경고 순간 화면 캡처 (불꽃 · 불티 · 금빛 테두리)
    info = page.evaluate("""() => {
      const run = SK.App.run, lane = run._bl.lanes.red, G = SK.balloon.geo().lanes.red, t = SK.now();
      lane.balls = [];
      for (let i = 0; i < G.count; i++) lane.balls.push(null);
      lane.spawnAt = t + 600000;
      const mk = (key, fx, fy, age) => ({ slot: 0, type: GameCore.balloonType(key),
        bx: G.x0 + G.w * fx, by: G.zoneTop + (G.zoneBot - G.zoneTop) * fy,
        sx: G.x0 + G.w * fx, sy: G.zoneTop, fallDur: 0, sway: 0, tilt: 0, vx: 0,
        r: G.r, phase: 0, jx: 0, jy: 0, born: t - age });
      lane.balls[0] = mk('bomb300', 0.30, 0.34, 3900);      /* 1.1초 남음 — 경고 */
      lane.balls[1] = mk('green', 0.46, 0.26, 2000);
      lane.balls[2] = mk('bomb200', 0.55, 0.52, 2000);
      lane.balls[3] = mk('red', 0.70, 0.62, 2000);
      const ph = (SK.now() * 0.026) % (2 * Math.PI);
      return { toPeak: Math.round((((Math.PI / 2) - ph) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) / 0.026) };
    }""")
    page.wait_for_timeout(max(10, info["toPeak"] - 15))
    page.screenshot(path=SHOT_WARN)
    stw = page.evaluate("() => SK.balloon.state()")
    check("경고 캡처 시점에 도화선 경고 중", stw["fuseWarn"] >= 1, str(stw["fuseWarn"]))

    # 소멸 직후 연기 캡처
    page.evaluate("""() => {
      const lane = SK.App.run._bl.lanes.red, t = SK.now();
      lane.balls[0].born = t - GameCore.BALLOON_BOMB_FUSE_MS + 12;   /* 곹 소멸 */
    }""")
    page.wait_for_timeout(130)
    page.screenshot(path=SHOT_FIZZLE)
    st = page.evaluate("() => SK.balloon.state()")
    check("소멸 직후 연기가 화면에 있음 (소멸 1)", st["fizzles"] >= 1, f'fizzles={st["fizzles"]}')
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("E 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- F
def versus_check(browser):
    section("F. 청홍 대결 — 코너마다 따로 소멸·재생성 · 상한 유지")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    page.evaluate("() => { SK.balloon.setMode('versus'); SK.balloon.setDur(60);"
                  " SK.startGame('balloon', {duration: 60, mode: 'versus'}); }")
    page.wait_for_timeout(400)
    page.evaluate("""() => {
      const r = document.getElementById('balloonTeamRed'), b = document.getElementById('balloonTeamBlue');
      if (r) { r.value = '홍검증'; r.dispatchEvent(new Event('input')); }
      if (b) { b.value = '청검증'; b.dispatchEvent(new Event('input')); }
    }""")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }",
                           timeout=15000)
    page.wait_for_timeout(4200)
    check("청홍 상한은 코너당 1", page.evaluate("() => SK.balloon.state()['bombMax']") == 1)
    page.wait_for_timeout(2600)

    base = page.evaluate("() => { const s = SK.balloon.state(); return { r: s['redFizzles'], b: s['blueFizzles'] }; }")
    lane_bombs(page, [{"key": "bomb200", "fx": 0.5, "fy": 0.5, "age": 4300, "tag": "v102"}], team="red")
    lane_bombs(page, [{"key": "bomb300", "fx": 0.5, "fy": 0.5, "age": 3900, "tag": "v102"}], team="blue")
    page.wait_for_timeout(150)
    st0 = page.evaluate("() => SK.balloon.state()")
    check("양쪽 코너에 폭탄 1개씩", st0["redBombs"] == 1 and st0["blueBombs"] == 1,
          f'red={st0["redBombs"]} blue={st0["blueBombs"]}')
    check("코너 점수는 아직 0 (감점 전)", st0["red"] == 0 and st0["blue"] == 0,
          f'red={st0["red"]} blue={st0["blue"]}')

    page.wait_for_timeout(900)
    st1 = page.evaluate("() => SK.balloon.state()")
    check("홍코너 폭탄이 먼저 스스로 사라짐 (소멸 기록 + 상한 유지)",
          st1["redFizzles"] - base["r"] >= 1 and st1["redBombs"] <= 1,
          f'red 소멸 {base["r"]}→{st1["redFizzles"]} · 폭탄 {st1["redBombs"]}')
    page.wait_for_timeout(800)
    st2 = page.evaluate("() => SK.balloon.state()")
    print(f"    1.9초 뒤: 홍 폭탄 {st2['redBombs']} 소멸 {st2['redFizzles']} · 청 폭탄 {st2['blueBombs']} 소멸 {st2['blueFizzles']}")
    check("청코너 폭탄도 스스로 사라짐 (코너마다 따로 · 상한 유지)",
          st2["blueFizzles"] - base["b"] >= 1 and st2["redFizzles"] - base["r"] >= 1
          and st2["blueBombs"] <= 1,
          f'blue 소멸 {base["b"]}→{st2["blueFizzles"]} · 폭탄 {st2["blueBombs"]}')
    check("양쪽 점수 0 (감점 없음)", st2["red"] == 0 and st2["blue"] == 0, f'red={st2["red"]} blue={st2["blue"]}')

    page.wait_for_timeout(3200)
    st3 = page.evaluate("() => SK.balloon.state()")
    print(f"    재생성 뒤: 홍 {st3['redBalls']}/{st3['maxBalls']} · 청 {st3['blueBalls']}/{st3['maxBalls']} · 폭탄 {st3['redBombs']}/{st3['blueBombs']}")
    check("양쪽 코너가 다시 채워짐", st3["redBalls"] == st3["maxBalls"] and st3["blueBalls"] == st3["maxBalls"],
          f'{st3["redBalls"]}/{st3["blueBalls"]} of {st3["maxBalls"]}')
    check("재생성 뒤에도 코너당 폭탄 1개 이하", st3["redBombs"] <= 1 and st3["blueBombs"] <= 1,
          f'red={st3["redBombs"]} blue={st3["blueBombs"]}')
    page.screenshot(path=SHOT_VS)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("F 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- G
def prestart_check(browser):
    section("G. 경기 시작 전(대기 화면)에 떠 있던 시간은 도화선에 세지 않음")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    start_solo(page, 60)
    st = page.evaluate("() => ({ now: SK.now(), startAt: SK.App.run.startAt })")
    elapsed = st["now"] - st["startAt"]
    # 아주 오래 전(60초 전)에 등장한 것처럼 만들어도, 도화선은 시작 시각부터 탄다
    lane_bombs(page, [{"key": "bomb200", "fx": 0.5, "fy": 0.5, "age": 60000, "tag": "v102"}])
    page.wait_for_timeout(100)
    b = page.evaluate("() => SK.balloon.balls()[0]")
    st2 = page.evaluate("() => ({ now: SK.now(), startAt: SK.App.run.startAt })")
    elapsed = st2["now"] - st2["startAt"]
    print(f"    시작한 지 {round(elapsed)}ms · born 은 60초 전 · 남은 도화선 {b['fuseLeft']}ms")
    check("60초 전에 생긴 폭탄이어도 도화선은 시작 시각부터 (남은 ≈ 5000 - 경과)",
          abs(b["fuseLeft"] - max(0, 5000 - elapsed)) <= 300,
          f'fuseLeft={b["fuseLeft"]} 기대≈{round(5000 - elapsed)}')
    check("시작하자마자 사라지지 않고 아직 살아 있음", b["fuseLeft"] > 0 and b["key"] == "bomb200", str(b))
    still = page.evaluate("() => SK.balloon.state()")
    check("아직 폭탄이 화면에 있음 (대기 화면 시간 안 셈)", still["bombs"] == 1 and still["fizzles"] == 0,
          f'bombs={still["bombs"]} fizzles={still["fizzles"]}')
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("G 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- L
def live_site(browser):
    section("L. 라이브 — v102 배포 확인 · PC(1280) 스크린샷")
    ctx, page, errs = open_board(browser, 1280, 720, live=True)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0102 (0000 아님)", room == ROOM, str(room))
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("라이브 Patch 1.0.102", "Patch 1.0.102" in badge, badge)
    sw = page.evaluate("""async () => { try { const r = await fetch('sw.js?x=' + Date.now());
        const t = await r.text(); return (t.match(/const CACHE = '([^']+)'/) || ['', ''])[1]; } catch (e) { return 'ERR'; } }""")
    check("라이브 sw.js = smartkick-v102", sw == "smartkick-v102", sw)
    core = page.evaluate("""async () => { const r = await fetch('js/core.js?x=' + Date.now());
        const t = await r.text();
        return { fuse: t.includes('BALLOON_BOMB_FUSE_MS = 5000'),
                 warn: t.includes('BALLOON_BOMB_FUSE_WARN_MS = 1300'),
                 fn: t.includes('function balloonBombFuse(b, t, startAt)'),
                 start: t.includes('return s > settle ? s : settle;') }; }""")
    check("라이브 core.js: 도화선 5초", core["fuse"], str(core))
    check("라이브 core.js: 경고 1.3초", core["warn"], str(core))
    check("라이브 core.js: balloonBombFuse", core["fn"], str(core))
    check("라이브 core.js: startAt 기준", core["start"], str(core))

    # 시작 화면(입구) 안내 문구
    page.evaluate("""() => { SK.balloon.setMode('solo'); SK.balloon.setDur(30);
      SK.startGame('balloon', { duration: 30, mode: 'solo' }); }""")
    page.wait_for_timeout(700)
    tip = page.evaluate("() => (document.querySelector('#balloonSetup .blc-tip')||{}).textContent || ''")
    check("라이브 입구에 '폭탄은 그냥 두면 5초 뒤 저절로 사라져요' 안내", "5초 뒤 저절로 사라져요" in tip, tip)
    page.evaluate("() => SK.balloon.setName('라이브검증')")
    page.wait_for_timeout(300)
    page.screenshot(path=SHOT_SETUP)

    # 플레이 — 자연 상태 그대로 두고, 화면에 있는 폭탄의 도화선만 태워 캡처 (폭탄 상한 2 유지)
    page.evaluate("() => { SK.balloon.setDur(60); SK.startGame('balloon', {duration: 60, mode: 'solo'}); }")
    page.wait_for_timeout(400)
    page.evaluate("() => SK.balloon.setName('라이브검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }",
                           timeout=15000)
    page.wait_for_timeout(5600)
    info = page.evaluate("""() => {
      const run = SK.App.run, lane = run._bl.lanes.red, G = SK.balloon.geo().lanes.red, t = SK.now();
      const cap = SK.balloon.state()['bombMax'];
      let bombs = [];
      lane.balls.forEach((b, i) => { if (b && GameCore.balloonBombish(b.type)) bombs.push(i); });
      /* 상한을 넘는 폭탄은 점수 풍선으로 되돌립니다 (자연 상태에 없어야 하는 화면) */
      while (bombs.length > cap) lane.balls[bombs.pop()].type = GameCore.balloonType('green');
      /* 폭탄이 하나도 없으면 점수 풍선 하나를 -200 으로 */
      if (!bombs.length) {
        for (let i = 0; i < lane.balls.length; i++) {
          if (lane.balls[i] && !GameCore.balloonBombish(lane.balls[i].type)) {
            lane.balls[i].type = GameCore.balloonType('bomb200'); bombs.push(i); break;
          }
        }
      }
      /* 폭탄이 하나뿐이면 점수 풍선 하나를 더 -300 으로 (상한 2 안에서 두 모습을 함께 보여 줌) */
      if (bombs.length < Math.min(2, cap)) {
        for (let i = 0; i < lane.balls.length; i++) {
          if (lane.balls[i] && !GameCore.balloonBombish(lane.balls[i].type)) {
            lane.balls[i].type = GameCore.balloonType('bomb300'); bombs.push(i); break;
          }
        }
      }
      /* 첫 폭탄은 마지막 1.3초(경고), 두 번째는 도화선이 반쯤 탄 상태로 */
      bombs.forEach((idx, n) => {
        const b = lane.balls[idx];
        /* 도화선은 '안착 시각'부터 — 내려오는 중이던 풍선은 안착시킨 것으로 보고 born 을 앞당깁니다 */
        b.born = t - (n === 0 ? 3900 : 2200) - (b.fallDur || 0);
      });
      const ph = (SK.now() * 0.026) % (2 * Math.PI);
      return { toPeak: Math.round((((Math.PI / 2) - ph) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) / 0.026),
               bombs: bombs.length, cap: cap };
    }""")
    page.wait_for_timeout(max(10, info["toPeak"] - 15))
    st = page.evaluate("() => SK.balloon.state()")
    print("    라이브 풍선:", st["types"], f'폭탄 {st["bombs"]}/{st["bombMax"]} · 경고 {st["fuseWarn"]} · 남은 도화선 {st["fuseMin"]}ms')
    check("라이브: 폭탄이 화면에 있음 (상한 2 이내)", 1 <= st["bombs"] <= st["bombMax"],
          f'{st["bombs"]}/{st["bombMax"]} · {st["types"]}')
    check("라이브: 곧 사라질 폭탄이 경고 중", st["fuseWarn"] >= 1, str(st["fuseWarn"]))
    page.screenshot(path=SHOT_PLAY)

    # 실제로 라이브에서 5초 자동 소멸하는지
    page.wait_for_timeout(3600)
    st2 = page.evaluate("() => SK.balloon.state()")
    print("    3.6초 뒤:", st2["types"], f'소멸 {st2["fizzles"]} · 폭탄 {st2["bombs"]} · 점수 {st2["score"]}')
    check("라이브: 도화선이 다 탄 폭탄이 저절로 사라짐", st2["fizzles"] >= 1, f'fizzles={st2["fizzles"]}')
    check("라이브: 감점 없음 (점수 0 이상 유지)", st2["score"] >= 0, str(st2["score"]))
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1500)
    page.evaluate("() => SK.stopGame()")
    check("L 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()
    for p in (SHOT_SETUP, SHOT_PLAY, SHOT_WARN, SHOT_FIZZLE, SHOT_VS):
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


def clear_test_room(page):
    """전용 방 0102 의 풍선 기록만 지웁니다 (실사용 0000 은 절대 건드리지 않음)"""
    room = page.evaluate("() => SK.App.settings.roomCode")
    if room != ROOM:
        raise SystemExit("테스트 방이 0102 가 아닙니다: " + str(room))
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
        ("C", auto_expire_check),
        ("D", direct_hit_check),
        ("E", fuse_warning_check),
        ("F", versus_check),
        ("G", prestart_check),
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
