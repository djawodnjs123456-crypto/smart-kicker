#!/usr/bin/env python3
"""SMART KICKER v98 — 🎈 풍선 터트리기 밸런스·시인성 3가지 검증
------------------------------------------------------------------------------
2026-12-15 사용자 피드백 (v97 뒤):
  1. 화살 유도선이 밝은 낮 하늘 위에서 잘 안 보임
     → 굵은 어두운 레일 + 선명한 노랑·빨강 점선으로 강화 (1인·청홍 양쪽)
  2. 풍선 최대 개수를 조금 더
     → 1인 6~7 → 9~10개 (폰 8), 청홍 코너당 4~5 → 6개
     (시작 3개 → 하나씩 추가 → 최대에서 멈춤 → 터지면 보충 은 그대로)
  3. 🏹 3발 화살 풍선이 너무 자주 나옴
     → 무게 6(≈6.4%) → 2(≈2.2%, 1/3 수준) · 화면에 동시에 최대 1개
  4. 버전 v98 배포 · 라이브 검증 · PC(1280) 스크린샷

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v98-balloon.py [--live] [--only=A,B,...]
"""
import http.server
import json
import math
import os
import re
import socketserver
import sys
import threading

import esprima
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8899
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM_PARAM = "0098"
ROOM = "0098"                     # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v98-play-1280.png")
SHOT_VS = os.path.join(SHOTS, "smart-kicker-v98-versus-1280.png")
SHOT_LIVE = os.path.join(SHOTS, "smart-kicker-v98-live-1280.png")
SHOT_LOCAL_PLAY = os.path.join(SHOTS, "smart-kicker-v98-local-play-1280.png")
SHOT_LOCAL_VS = os.path.join(SHOTS, "smart-kicker-v98-local-versus-1280.png")
SHOT_PLAY_390 = os.path.join(SHOTS, "smart-kicker-v98-play-390.png")
SHOT_VS_390 = os.path.join(SHOTS, "smart-kicker-v98-versus-390.png")
TMP = os.path.join(WS, "work", "v98")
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


# ---------------------------------------------------------------- 유도선 픽셀 측정
def pixel_class(rgb):
    r, g, b = rgb
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    if r > 230 and g > 170 and b < 110:
        return "yellow"
    if r > 190 and g < 120 and b < 130 and r - g > 90:
        return "red"
    if luma < 95:
        return "dark"
    return None


def capture_frame(page, shot):
    """풍선·화살을 지우고 한 프레임만 그린 뒤 rAF 를 멈춰 스크린샷을 찍습니다.
    (조준선만 남겨 색·두께를 재기 위해 — 풍선이 겹치면 색을 잘못 읽습니다)"""
    info = page.evaluate("""() => {
      const S = SK.App.run._bl;
      Object.keys(S.lanes).forEach(k => { S.lanes[k].balls = []; S.lanes[k].arrows = []; });
      return new Promise(res => requestAnimationFrame(() => requestAnimationFrame(() => {
        cancelAnimationFrame(SK.App.raf);
        const st = SK.balloon.state(); const g = SK.balloon.geo();
        const r = document.getElementById('balloonCanvas').getBoundingClientRect();
        res({ aim: st.aimDeg, redAim: st.redAim, blueAim: st.blueAim, geo: g,
              rect: { x: r.x, y: r.y, w: r.width, h: r.height }, dpr: devicePixelRatio });
      })));
    }""")
    page.screenshot(path=shot)
    return info


def measure_aim(info, shot, team="red"):
    """조준선을 가로로 잘라 (1) 굵기 (2) 노랑/빨강/검정 구성 (3) 점선이 끊기지 않는지 잽니다"""
    im = Image.open(shot).convert("RGB")
    g = info["geo"]
    L = g["lanes"][team]
    lx = L["lx"] + info["rect"]["x"]
    ly = L["ly"] + info["rect"]["y"]
    aim = (info["redAim"] if team == "red" else info["blueAim"]) if g["versus"] else info["aim"]
    a = math.radians(aim)
    dx, dy = math.sin(a), -math.cos(a)
    px, py = -dy, dx
    arc_r = L["armLen"] * 2.5
    rows = []
    for i in range(12):
        D = L["armLen"] * 1.3 + i * 10
        if abs(D - arc_r) < 26:          # 조준 부채꼴(호)과 겹치는 자리는 건너뜀
            continue
        cx, cy = lx + dx * D, ly + dy * D
        marked = []
        for t in range(-30, 31):
            x = int(round(cx + px * t))
            y = int(round(cy + py * t))
            if 0 <= x < im.width and 0 <= y < im.height:
                c = pixel_class(im.getpixel((x, y)))
                if c:
                    marked.append((t, c))
        if not marked:
            rows.append({"D": round(D), "span": 0, "kinds": []})
            continue
        span = marked[-1][0] - marked[0][0] + 1
        rows.append({"D": round(D), "span": span, "kinds": sorted(set(c for _, c in marked)),
                     "lo": marked[0][0], "hi": marked[-1][0]})
    spans = [r["span"] for r in rows if r["span"]]
    rows_dark_edge = 0
    for r in rows:
        if r["span"] and "dark" in r["kinds"]:
            rows_dark_edge += 1
    return {
        "rows": rows,
        "median": sorted(spans)[len(spans) // 2] if spans else 0,
        "max": max(spans) if spans else 0,
        "yellow_rows": sum(1 for r in rows if "yellow" in r["kinds"]),
        "red_rows": sum(1 for r in rows if "red" in r["kinds"]),
        "dark_rows": rows_dark_edge,
        "n": len(rows),
        "aim": aim,
    }


# ---------------------------------------------------------------- A
def syntax_check():
    section("A. 문법 · 버전 (v98)")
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
    check("sw.js CACHE = smartkick-v98", "smartkick-v98" in read("sw.js"))
    check("index.html Patch 1.0.98 배지", "Patch 1.0.98" in html)
    check("index.html 스크립트 ?v=98", "js/core.js?v=98" in html and "js/sfx.js?v=98" in html)
    check("sensor.html Patch 1.0.98 · ?v=98",
          "Patch 1.0.98" in read("sensor.html") and "js/core.js?v=98" in read("sensor.html"))
    check("rhythm-maker.html ?v=98", "js/owner-gate.js?v=98" in read("rhythm-maker.html"))
    check("예전 v97 표기 없음", "1.0.97" not in html and "smartkick-v97" not in read("sw.js"))


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    html = read("index.html")
    core = read("js/core.js")

    # 2) 풍선 최대 개수
    check("2) 1인 최대 9~10개 (좁은 폰 8 · TV/PC 10)",
          "count = (w < 520) ? 8 : (w < 900 ? 9 : 10);" in html)
    check("2) 청홍 코너당 6개 (좁은 코너 4~5)",
          "count = (w < 430) ? 4 : (w < 560 ? 5 : 6);" in html)
    check("2) 시작 3개 → 하나씩 추가 → 가득 차면 멈춤 (v97 방식 유지)",
          "var START_BALLOONS = 3" in html and "var SPAWN_MS = 420" in html
          and "var REFILL_MS = 300" in html and "activeCount(lane) < G.count" in html)
    check("2) 여유 있는 최소 간격 유지 (r×2.9 + 여유)", "Math.max(G.r * 2.9, (a + b) * 1.28)" in html)

    # 3) 3발 화살
    check("3) core: triple 무게 2 (기존 6의 1/3)", "weight: 2,  label: '3발 화살'" in core)
    check("3) core: balloonPickType allowTriple 인자", "function balloonPickType(rand, duration, allowTriple)" in core)
    check("3) core: allowTriple=false 면 triple 을 빼고 뽑음",
          "if (!allow && pool[i].key === 'triple') continue;" in core)
    check("3) 게임: 이미 3발 화살이 떠 있으면 hasTriple 로 막음",
          "var hasTriple = false;" in html and "others[q].type.key === 'triple'" in html
          and "C.balloonPickType(Math.random(), durOf(run), !hasTriple)" in html)

    # 1) 유도선
    check("1) 유도선: 어두운 외곽선 + 노랑 + 빨강 3겹", "ctx.strokeStyle = edgeColor;" in html
          and "ctx.strokeStyle = onColor;" in html and "ctx.strokeStyle = hotColor;" in html)
    check("1) 유도선 굵기 = 반지름 비례 (lwCore/lwEdge)", "var lwCore = Math.max(4, G.r * 0.20);" in html
          and "var lwEdge = lwCore + Math.max(4, G.r * 0.10);" in html)
    check("1) 외곽선은 실선 레일 · 노랑/빨강은 점선", "/* 어두운 외곽선은 실선" in html
          and "ctx.setLineDash([dashOn, dashOff]);" in html)
    check("1) 노랑·빨강이 번갈아 (red 는 dashOn 만큼 어긋남)",
          "ctx.lineDashOffset = dashOn;\n      ctx.strokeStyle = hotColor;" in html)
    check("1) 조준 부채꼴도 어두운 테두리 + 노랑 점선", "ctx.lineWidth = lwEdge * 0.85;" in html)
    check("1) 장전 전에는 흐리게 (onColor/hotColor 흐린 색)", "rgba(255,212,0,.45)" in html
          and "rgba(255,60,90,.36)" in html)
    check("1) 옛 얇은 흰+주황 선 없음", "'rgba(255,168,20,.92)'" not in html and "ctx.setLineDash([7, 12]);" not in html)


# ---------------------------------------------------------------- C
def solo_density_check(browser):
    section("C. 1280×720 1인 도전 — 최대 10개 · 점진 등장 · 간격 · 보충")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    s0 = page.evaluate("() => SK.balloon.state()")
    check("2) 시작 직후 풍선 3개만", s0["balloons"] == 3, str(s0["balloons"]))
    check("2) 최대치 10개 (1280)", s0["maxBalls"] == 10, str(s0["maxBalls"]))
    page.wait_for_timeout(700)
    s1 = page.evaluate("() => SK.balloon.state()")
    check("2) 잠시 뒤 하나씩 늘어남", s1["balloons"] > s0["balloons"], f'{s0["balloons"]} → {s1["balloons"]}')
    page.wait_for_timeout(4200)
    s2 = page.evaluate("() => SK.balloon.state()")
    check("2) 최대 10개에서 멈춤", s2["balloons"] == 10, str(s2["balloons"]))
    page.wait_for_timeout(2000)
    s3 = page.evaluate("() => SK.balloon.state()")
    check("2) 가득 찬 뒤엔 더 안 나옴", s3["balloons"] == s2["balloons"], f'{s2["balloons"]} → {s3["balloons"]}')

    gap = page.evaluate("""() => {
      const bs = SK.balloon.balls().filter(Boolean);
      let min = 1e9, ratio = 9e9;
      for (let i = 0; i < bs.length; i++) for (let j = i + 1; j < bs.length; j++) {
        const d = Math.hypot(bs[i].bx - bs[j].bx, bs[i].by - bs[j].by);
        if (d < min) min = d;
        const s = d / ((bs[i].r + bs[j].r) / 2);
        if (s < ratio) ratio = s;
      }
      return { n: bs.length, min: Math.round(min), ratio: Math.round(ratio * 100) / 100, r: bs.length ? bs[0].r : 0 };
    }""")
    check(f'2) 10개도 서로 붙지 않음 (최소 간격 반지름의 2.4배↑, {gap["min"]}px)',
          gap["ratio"] >= 2.4, str(gap))
    check("2) 풍선이 화면 안에 있음 (위/아래로 안 나감)", all(
        b["by"] - b["r"] > 0 for b in page.evaluate("() => SK.balloon.balls().filter(Boolean)")), "")

    n0 = page.evaluate("() => SK.balloon.state()['balloons']")
    page.evaluate("() => SK.balloon.hit()")
    page.wait_for_timeout(120)
    n1 = page.evaluate("() => SK.balloon.state()['balloons']")
    check("2) 터지면 한 개 줄어듦", n1 == n0 - 1, f"{n0} → {n1}")
    page.wait_for_timeout(1000)
    n2 = page.evaluate("() => SK.balloon.state()['balloons']")
    check("2) 잠시 뒤 빈자리에 보충됨", n2 == n0, f"{n1} → {n2}")

    page.screenshot(path=SHOT_LOCAL_PLAY)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1500)
    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D
def versus_density_check(browser):
    section("D. 1280×720 ⚔️ 청홍 대결 — 코너당 6개")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_vs(page, 60)
    page.evaluate("""() => {
      const r = document.getElementById('balloonTeamRed'), b = document.getElementById('balloonTeamBlue');
      r.value = '홍태권'; r.dispatchEvent(new Event('input'));
      b.value = '청태권'; b.dispatchEvent(new Event('input'));
    }""")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4500)
    vs = page.evaluate("() => SK.balloon.state()")
    check("2) 홍코너 6개", vs["redBalls"] == 6, str(vs["redBalls"]))
    check("2) 청코너 6개", vs["blueBalls"] == 6, str(vs["blueBalls"]))
    check("2) 좌우 분할 유지", vs["split"] == "v", str(vs["split"]))
    gap = page.evaluate("""() => {
      const out = {};
      for (const t of ['red', 'blue']) {
        const bs = SK.balloon.balls(t).filter(Boolean);
        let min = 1e9, ratio = 9e9;
        for (let i = 0; i < bs.length; i++) for (let j = i + 1; j < bs.length; j++) {
          const d = Math.hypot(bs[i].bx - bs[j].bx, bs[i].by - bs[j].by);
          if (d < min) min = d;
          const s = d / ((bs[i].r + bs[j].r) / 2);
          if (s < ratio) ratio = s;
        }
        out[t] = { n: bs.length, min: Math.round(min), ratio: Math.round(ratio * 100) / 100 };
      }
      return out;
    }""")
    check("2) 코너 안 6개도 붙지 않음",
          gap["red"]["ratio"] >= 2.4 and gap["blue"]["ratio"] >= 2.4, str(gap))
    cross = page.evaluate("""() => {
      const half = SK.balloon.geo().lanes.red.w;
      return SK.balloon.balls('red').filter(Boolean).every(b => b.bx + b.r <= half + 2);
    }""")
    check("2) 홍코너 풍선이 청코너를 침범하지 않음", cross is True, str(cross))
    page.screenshot(path=SHOT_LOCAL_VS)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1500)
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- E
def aim_line_check(browser):
    section("E. 🏹 화살 유도선 시인성 — 픽셀로 두께·색 확인 (1280)")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('유도선')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)      # '차거나 터치!' 안내가 사라진 뒤
    info = capture_frame(page, os.path.join(TMP, "aim_solo.png"))
    m = measure_aim(info, os.path.join(TMP, "aim_solo.png"))
    print("    1인 유도선 측정:", json.dumps({k: m[k] for k in ("median", "max", "yellow_rows", "red_rows", "dark_rows", "n")}, ensure_ascii=False))
    check("1) 1인: 조준선 굵기 12px 이상 (v97 은 3px)", m["median"] >= 12, str(m["median"]))
    check("1) 1인: 모든 지점에서 선이 보임 (점선 사이도 검은 레일)", m["dark_rows"] == m["n"], str(m["rows"]))
    check("1) 1인: 노랑과 빨강이 번갈아 나옴",
          m["yellow_rows"] >= 2 and m["red_rows"] >= 2, f'yellow={m["yellow_rows"]} red={m["red_rows"]}')
    dim = page.evaluate("() => ({ loaded: SK.balloon.state().loaded })")
    check("1인: 장전 상태에서 그려짐", dim["loaded"] is True, str(dim))
    ctx.close()

    # 청홍 — 두 코너 모두
    ctx, page, errs2 = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_vs(page, 60)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    info = capture_frame(page, os.path.join(TMP, "aim_vs.png"))
    for team, label in (("red", "홍코너"), ("blue", "청코너")):
        mm = measure_aim(info, os.path.join(TMP, "aim_vs.png"), team)
        print(f"    {label} 유도선 측정:", json.dumps({k: mm[k] for k in ("median", "max", "yellow_rows", "red_rows", "dark_rows", "n")}, ensure_ascii=False))
        check(f"1) 청홍 {label}: 조준선 굵기 12px 이상", mm["median"] >= 12, str(mm["median"]))
        check(f"1) 청홍 {label}: 점선 사이도 검은 레일로 이어짐", mm["dark_rows"] == mm["n"], str(mm["rows"]))
        check(f"1) 청홍 {label}: 노랑·빨강 둘 다 보임",
              mm["yellow_rows"] >= 2 and mm["red_rows"] >= 2, f'yellow={mm["yellow_rows"]} red={mm["red_rows"]}')
    # 코너 밖으로 선이 넘어가지 않는지 (그리기 클립)
    clip = page.evaluate("""() => {
      const g = SK.balloon.geo(), st = SK.balloon.state();
      return { split: st.split, redW: g.lanes.red.w, blueX0: g.lanes.blue.x0 };
    }""")
    check("1) 청홍 조준선은 코너 안에서만 (그리기 클립)", clip["redW"] <= clip["blueX0"] + 1, str(clip))
    check("E 콘솔 오류 0", not errs and not errs2, "; ".join((errs + errs2)[:3]))
    ctx.close()


# ---------------------------------------------------------------- F
def triple_rate_check(browser):
    section("F. 🏹 3발 화살 — 확률 1/3 로 · 동시에 최대 1개")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    pool = page.evaluate("() => GameCore.balloonTypePool(60).map(t => t.key + ':' + t.weight).join(' ')")
    print("    풍선 무게:", pool)
    p60 = float(page.evaluate("""() => { let n = 20000, c = 0;
      for (let i = 0; i < n; i++) if (GameCore.balloonPickType(Math.random(), 60, true).key === 'triple') c++;
      return c / n * 100; }"""))
    p10 = float(page.evaluate("""() => { let n = 20000, c = 0;
      for (let i = 0; i < n; i++) if (GameCore.balloonPickType(Math.random(), 10, true).key === 'triple') c++;
      return c / n * 100; }"""))
    print(f"    3발 화살 확률: {p60:.2f}% (1분) · {p10:.2f}% (10초)")
    check("3) 1분 판 3발 화살 확률 ≈ 2% (1.5~3.0)", 1.5 <= p60 <= 3.0, f"{p60:.2f}%")
    check("3) 10초 판도 ≈ 2% (1.5~3.0)", 1.5 <= p10 <= 3.0, f"{p10:.2f}%")
    check("3) 예전 6.4% 보다 확실히 낮음 (1/3 수준)", p60 < 3.0, f"{p60:.2f}%")
    blocked = page.evaluate("""() => { const o = {};
      for (const r of [0.0, 0.3, 0.6, 0.93, 0.94, 0.95, 0.96, 0.99]) o[r] = GameCore.balloonPickType(r, 60, false).key;
      return o; }""")
    check("3) allowTriple=false 면 어떤 난수에서도 3발 화살이 안 나옴",
          "triple" not in blocked.values(), str(blocked))
    check("3) allowTriple 을 안 주면 예전처럼 3발 화살이 나옴",
          page.evaluate("""() => { let c = 0;
            for (let i = 0; i < 5000; i++) if (GameCore.balloonPickType(Math.random(), 60).key === 'triple') c++;
            return c > 0; }"""))

    # 3발 화살만 나오게 난수를 고정 → 동시에 1개인지
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('삼발')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.evaluate("() => { window.__origRand = Math.random; Math.random = () => 0.94; }")
    seen = []
    for _ in range(12):
        page.wait_for_timeout(500)
        st = page.evaluate("() => SK.balloon.state()")
        seen.append((st["balloons"], st["tripleBalls"]))
    page.evaluate("() => { Math.random = window.__origRand; }")
    peak = max(n for _, n in seen)
    print("    난수를 3발 화살 칸에 고정한 뒤 (풍선수, 3발화살수):", seen)
    check("3) 3발 화살이 아예 안 나오는 건 아님 (보너스로는 나옴)", peak >= 1, str(seen))
    check("3) 3발 화살이 화면에 동시에 1개를 넘지 않음", peak == 1, f"peak={peak}")
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1400)
    check("F 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- G
def phone_check(browser):
    section("G. 폰 390×844 — 1인 8개 · 청홍 코너 4개 · 레이아웃")
    ctx, page, errs = open_board(browser, 390, 844, mobile=True)
    clear_test_room(page)
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('폰검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(5000)
    s = page.evaluate("() => SK.balloon.state()")
    check("2) 폰 1인 최대 8개", s["maxBalls"] == 8 and s["balloons"] == 8, f'max={s["maxBalls"]} now={s["balloons"]}')
    overflow = page.evaluate("() => document.documentElement.scrollWidth > innerWidth + 1")
    check("폰: 가로 스크롤 없음", overflow is False, str(overflow))
    page.screenshot(path=SHOT_PLAY_390)
    info = capture_frame(page, os.path.join(TMP, "aim_390.png"))
    m = measure_aim(info, os.path.join(TMP, "aim_390.png"))
    check("1) 폰에서도 조준선이 또렷함 (굵기 7px↑)", m["median"] >= 7, str(m["median"]))
    check("1) 폰에서도 노랑·빨강 점선", m["yellow_rows"] >= 2 and m["red_rows"] >= 2,
          f'yellow={m["yellow_rows"]} red={m["red_rows"]}')
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1400)
    ctx.close()

    ctx, page, errs2 = open_board(browser, 390, 844, mobile=True)
    clear_test_room(page)
    enter_vs(page, 60)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    vs = page.evaluate("() => SK.balloon.state()")
    check("2) 폰 청홍 위/아래 분할 · 코너당 4개",
          vs["split"] == "h" and vs["redBalls"] == 4 and vs["blueBalls"] == 4,
          f'split={vs["split"]} {vs["redBalls"]}/{vs["blueBalls"]}')
    page.screenshot(path=SHOT_VS_390)
    check("G 콘솔 오류 0", not errs and not errs2, "; ".join((errs + errs2)[:3]))
    ctx.close()


# ---------------------------------------------------------------- H
def regression_check(browser):
    section("H. 회귀 — 재장전·점수·결과·순위표")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('회귀')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    page.evaluate("() => SK.balloon.hit('green')")
    page.wait_for_timeout(150)
    a = page.evaluate("() => SK.balloon.state()")
    check("점수 +100 (초록 풍선)", a["score"] == 100, str(a["score"]))
    check("발사 뒤 재장전 500ms", a["loaded"] is False or a["reloadLeft"] > 0, str(a["reloadLeft"]))
    page.wait_for_timeout(700)
    check("재장전 뒤 다시 쏠 수 있음", page.evaluate("() => SK.balloon.state().loaded") is True)
    page.evaluate("() => SK.balloon.hit('bomb200')")
    page.wait_for_timeout(200)
    check("폭탄 -200 감점", page.evaluate("() => SK.balloon.state().score") == -100,
          str(page.evaluate("() => SK.balloon.state().score")))
    page.evaluate("() => SK.balloon.hit('triple')")
    page.wait_for_timeout(200)
    check("3발 화살을 맞히면 3발 모드 (8초)", page.evaluate("() => SK.balloon.state().triple") >= 7,
          str(page.evaluate("() => SK.balloon.state().triple")))
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1800)
    check("결과 화면 열림", page.evaluate("() => SK.balloon.overOn()"))
    page.evaluate("() => SK.balloon.openBoardFromHome()")
    page.wait_for_timeout(400)
    check("🏆 순위표 판 열림", page.evaluate("() => SK.balloon.board().on === true"))
    page.click("#balloonBoardClose")
    page.wait_for_timeout(250)
    check("H 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- L
def live_site(browser):
    section("L. 라이브 (깃허브 Pages) — v98 배포 확인 · 필수 스크린샷")
    ctx, page, errs = open_board(browser, 1280, 720, live=True)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0098 (0000 아님)", room == ROOM, str(room))
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("라이브 Patch 1.0.98", "Patch 1.0.98" in badge, badge)
    sw = page.evaluate("""async () => { try { const r = await fetch('sw.js?x=' + Date.now());
        const t = await r.text(); return (t.match(/smartkick-v9\\d/) || [''])[0]; } catch (e) { return 'ERR'; } }""")
    check("라이브 sw.js = smartkick-v98", sw == "smartkick-v98", sw)
    page.screenshot(path=SHOT_LIVE)

    # 1인 경기 — 필수 스크린샷
    page.evaluate("""() => { SK.balloon.setMode('solo'); SK.balloon.setDur(30);
      SK.startGame('balloon', { duration: 30, mode: 'solo' }); }""")
    page.wait_for_timeout(500)
    page.evaluate("() => { SK.balloon.setName('라이브'); SK.balloon.begin(); }")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=15000)
    page.wait_for_timeout(5200)
    s = page.evaluate("() => SK.balloon.state()")
    check("라이브: 1인 풍선 최대 10개", s["maxBalls"] == 10 and s["balloons"] == 10,
          f'max={s["maxBalls"]} now={s["balloons"]}')
    page.screenshot(path=SHOT_PLAY)
    info = capture_frame(page, os.path.join(TMP, "live_aim_solo.png"))
    m = measure_aim(info, os.path.join(TMP, "live_aim_solo.png"))
    check("라이브: 조준선 굵기 12px 이상", m["median"] >= 12, str(m["median"]))
    check("라이브: 노랑·빨강 점선", m["yellow_rows"] >= 2 and m["red_rows"] >= 2,
          f'yellow={m["yellow_rows"]} red={m["red_rows"]}')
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
    vs = page.evaluate("() => SK.balloon.state()")
    check("라이브: 청홍 코너당 6개", vs["redBalls"] == 6 and vs["blueBalls"] == 6,
          f'{vs["redBalls"]}/{vs["blueBalls"]}')
    page.screenshot(path=SHOT_VS)
    info = capture_frame(page, os.path.join(TMP, "live_aim_vs.png"))
    for team, label in (("red", "홍"), ("blue", "청")):
        mm = measure_aim(info, os.path.join(TMP, "live_aim_vs.png"), team)
        check(f"라이브: 청홍 {label}코너 조준선 굵기 12px 이상", mm["median"] >= 12, str(mm["median"]))
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1500)
    check("라이브: 3발 화살 무게 2", page.evaluate(
        "() => GameCore.balloonTypePool(60).filter(t => t.key === 'triple')[0].weight") == 2)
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
    """전용 방 0098 의 풍선 기록만 지웁니다 (실사용 0000 은 절대 건드리지 않음)"""
    room = page.evaluate("() => SK.App.settings.roomCode")
    if room != ROOM:
        raise SystemExit("테스트 방이 0098 이 아닙니다: " + str(room))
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
        ("C", solo_density_check),
        ("D", versus_density_check),
        ("E", aim_line_check),
        ("F", triple_rate_check),
        ("G", phone_check),
        ("H", regression_check),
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
