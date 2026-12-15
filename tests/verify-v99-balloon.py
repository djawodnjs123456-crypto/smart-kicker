#!/usr/bin/env python3
"""SMART KICKER v99 — 🎈 풍선 터트리기 화살 유도선 다듬기 검증
------------------------------------------------------------------------------
2026-12-15 사용자 피드백 (v98 뒤):
  "너무 진하잖아 유도선"  →  "아까 디자인 좋긴했는데 색깔만 맘에안든거라서"
                          →  "공사장바리게이트 전에" (= v97 처럼 떨어진 점선)
  · 연속 실선 레일(바리케이드) 없이 v97 특유의 뜽 뜽 떨어진 점선 하나
  · 굵기는 5~6px (v97 은 3px 이라 안 보였음)
  · 색은 노랑·빨강 교차 대신 한 가지 골드 (rgba(255,222,138,.95))
  · 뒤쪽에 같은 점선의 얇은 어두운 테두리 + 은은한 그림자로 시인성만 보강
  · 조준 부채꼴도 같은 톤의 가는 점선
  · 버전 v99 / Patch 1.0.99 / ?v=99 · 라이브 검증 · PC(1280) 1인·청홍 스크린샷

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v99-balloon.py [--live] [--only=A,B,E,L]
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
ROOM_PARAM = "0099"
ROOM = "0099"                     # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v99-play-1280.png")
SHOT_VS = os.path.join(SHOTS, "smart-kicker-v99-versus-1280.png")
SHOT_LIVE = os.path.join(SHOTS, "smart-kicker-v99-live-1280.png")
SHOT_LOCAL_PLAY = os.path.join(SHOTS, "smart-kicker-v99-local-play-1280.png")
SHOT_LOCAL_VS = os.path.join(SHOTS, "smart-kicker-v99-local-versus-1280.png")
SHOT_PLAY_390 = os.path.join(SHOTS, "smart-kicker-v99-play-390.png")
TMP = os.path.join(WS, "work", "v99")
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
def is_gold(rgb):
    """한 가지 골드 점선 (rgba(255,222,138,.95) 를 밝은 하늘에 얹은 색)"""
    r, g, b = rgb
    return r >= 228 and g >= 190 and 95 <= b <= 205 and (r - b) >= 55 and (g - b) >= 42


def is_red(rgb):
    r, g, b = rgb
    return r > 170 and g < 130 and b < 140 and (r - g) > 80


def is_dark(rgb):
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] < 105


def capture_frame(page, shot):
    """풍선·화살을 지우고 한 프레임만 그린 뒤 rAF 를 멈춰 스크린샷을 찍습니다."""
    info = page.evaluate("""() => {
      const S = SK.App.run._bl;
      Object.keys(S.lanes).forEach(k => { S.lanes[k].balls = []; S.lanes[k].arrows = []; });
      return new Promise(res => requestAnimationFrame(() => requestAnimationFrame(() => {
        cancelAnimationFrame(SK.App.raf);
        const st = SK.balloon.state(); const g = SK.balloon.geo();
        const r = document.getElementById('balloonCanvas').getBoundingClientRect();
        res({ aim: st.aimDeg, redAim: st.redAim, blueAim: st.blueAim, geo: g,
              loaded: st.loaded,
              rect: { x: r.x, y: r.y, w: r.width, h: r.height }, dpr: devicePixelRatio });
      })));
    }""")
    page.screenshot(path=shot)
    return info


def measure_aim(info, shot, team="red"):
    """조준선을 가로로 잘라 (1) 굵기 (2) 골드 점선 여부 (3) 빈틈(떨어진 점선) 여부를 잽니다"""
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
        hits, reds, darks = [], 0, 0
        for t in range(-30, 31):
            x = int(round(cx + px * t))
            y = int(round(cy + py * t))
            if not (0 <= x < im.width and 0 <= y < im.height):
                continue
            c = im.getpixel((x, y))
            if is_gold(c):
                hits.append(t)
            elif is_red(c):
                reds += 1
            elif is_dark(c):
                darks += 1
        rows.append({
            "D": round(D),
            "span": (hits[-1] - hits[0] + 1) if hits else 0,
            "gold": len(hits), "red": reds, "dark": darks,
        })
    spans = [r["span"] for r in rows if r["span"]]
    return {
        "rows": rows,
        "median": sorted(spans)[len(spans) // 2] if spans else 0,
        "max": max(spans) if spans else 0,
        "gold_rows": sum(1 for r in rows if r["gold"] > 0),
        "gap_rows": sum(1 for r in rows if r["gold"] == 0),
        "red_px": sum(r["red"] for r in rows),
        "dark_px": sum(r["dark"] for r in rows),
        "n": len(rows),
        "aim": aim,
    }


# ---------------------------------------------------------------- A
def syntax_check():
    section("A. 문법 · 버전 (v99)")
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
    check("sw.js CACHE = smartkick-v99", "smartkick-v99" in read("sw.js"))
    check("index.html Patch 1.0.99 배지", "Patch 1.0.99" in html)
    check("index.html 스크립트 ?v=99", "js/core.js?v=99" in html and "js/sfx.js?v=99" in html)
    check("sensor.html Patch 1.0.99 · ?v=99",
          "Patch 1.0.99" in read("sensor.html") and "js/core.js?v=99" in read("sensor.html"))
    check("rhythm-maker.html ?v=99", "js/owner-gate.js?v=99" in read("rhythm-maker.html"))
    check("예전 v98 표기 없음", "1.0.98" not in html and "smartkick-v98" not in read("sw.js"))


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적) — v97 식 떨어진 점선 · 색은 한 가지 골드")
    html = read("index.html")

    check("점선 굵기 5~6px (v97 3px 보다 굵게)",
          "var lwCore = clampN(G.r * 0.115, 5, 6);" in html)
    check("뒤쪽 점선 테두리는 점선의 +1.5~2.5px",
          "var lwBack = lwCore + clampN(G.r * 0.04, 1.5, 2.5);" in html)
    check("색은 골드 한 가지 (노랑·빨강 교차 없음)",
          "'rgba(255,222,138,.95)'" in html and "hotColor" not in html
          and "rgba(255,42,72" not in html)
    check("빨강 점선 자국 없음", "rgba(255,60,90,.36)" not in html and "rgba(255,60,90,.96)" not in html)
    check("연속 실선 레일 없음 (뒤 테두리도 점선)",
          "ctx.setLineDash([dashOn, dashOff]);\n      ctx.lineDashOffset = 0;\n      /* 1) 뒤쪽 점선 테두리" in html)
    check("실선 스트로크로 유도선을 긋지 않음",
          "ctx.setLineDash([]);\n      ctx.strokeStyle = backColor;" not in html)
    check("은은한 그림자 (shadowColor/shadowBlur)",
          "ctx.shadowColor = 'rgba(15,23,42,.30)'" in html and "ctx.shadowBlur = Math.max(2, lwCore * 0.9);" in html)
    check("조준 부채꼴도 같은 골드 톤의 가는 점선", "'rgba(255,222,138,.60)'" in html
          and "var arcW = Math.max(2, lwCore * 0.42);" in html)
    check("장전 전에는 흐리게 (골드 .40 / 뒤점선 .20)",
          "'rgba(255,222,138,.40)'" in html and "'rgba(15,23,42,.20)'" in html)
    check("v98 의 굵은 남색 레일(lwEdge 실선) 제거", "var lwEdge = lwCore + Math.max(4, G.r * 0.10);" not in html
          and "rgba(9,16,32,.88)" not in html)


# ---------------------------------------------------------------- E
def aim_line_check(browser):
    section("E. 🏹 유도선 픽셀 측정 — 1280 1인 · 청홍 (점선 굵기·골드·빈틈)")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('유도선')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    shot = os.path.join(TMP, "aim_solo.png")
    info = capture_frame(page, shot)
    m = measure_aim(info, shot)
    print("    1인 측정:", json.dumps({k: m[k] for k in ("median", "max", "gold_rows", "gap_rows", "red_px", "dark_px", "n")},
                                   ensure_ascii=False))
    check("1인: 점선 굵기 5~11px (v97 3px → 적당히 또렷)", 5 <= m["median"] <= 11, str(m["median"]))
    check("1인: 골드 점선이 여러 지점에서 보임", m["gold_rows"] >= 3, str(m["gold_rows"]))
    check("1인: 점선이 끊겨 있음 (빈틈 행 2개 이상)", m["gap_rows"] >= 2, str(m["gap_rows"]))
    check("1인: 빨강 픽셀 0", m["red_px"] == 0, str(m["red_px"]))
    check("1인: 장전 상태에서 그려짐", info["loaded"] is True, str(info["loaded"]))
    page.screenshot(path=SHOT_LOCAL_PLAY)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("E-1인 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()

    ctx, page, errs2 = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_vs(page, 60)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4200)
    shotv = os.path.join(TMP, "aim_vs.png")
    infov = capture_frame(page, shotv)
    for team, label in (("red", "홍코너"), ("blue", "청코너")):
        mm = measure_aim(infov, shotv, team)
        print(f"    {label}:", json.dumps({k: mm[k] for k in ("median", "max", "gold_rows", "gap_rows", "red_px", "n")},
                                        ensure_ascii=False))
        check(f"청홍 {label}: 점선 굵기 5~11px", 5 <= mm["median"] <= 11, str(mm["median"]))
        check(f"청홍 {label}: 골드 점선 + 빈틈", mm["gold_rows"] >= 3 and mm["gap_rows"] >= 2,
              f'gold={mm["gold_rows"]} gap={mm["gap_rows"]}')
        check(f"청홍 {label}: 빨강 픽셀 0", mm["red_px"] == 0, str(mm["red_px"]))
    page.screenshot(path=SHOT_LOCAL_VS)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("E-청홍 콘솔 오류 0", not errs2, "; ".join(errs2[:3]))
    ctx.close()


# ---------------------------------------------------------------- G
def phone_check(browser):
    section("G. 폰 390×844 — 유도선이 폰에서도 점선으로 보임 · 레이아웃")
    ctx, page, errs = open_board(browser, 390, 844, mobile=True)
    clear_test_room(page)
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('폰검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    page.wait_for_timeout(4500)
    overflow = page.evaluate("() => document.documentElement.scrollWidth > innerWidth + 1")
    check("폰: 가로 스크롤 없음", overflow is False, str(overflow))
    shot = os.path.join(TMP, "aim_390.png")
    info = capture_frame(page, shot)
    m = measure_aim(info, shot)
    print("    폰 측정:", json.dumps({k: m[k] for k in ("median", "gold_rows", "gap_rows", "red_px", "n")},
                                 ensure_ascii=False))
    check("폰: 점선 굵기 4~9px", 4 <= m["median"] <= 9, str(m["median"]))
    check("폰: 골드 점선 + 빈틈", m["gold_rows"] >= 2 and m["gap_rows"] >= 2,
          f'gold={m["gold_rows"]} gap={m["gap_rows"]}')
    check("폰: 빨강 픽셀 0", m["red_px"] == 0, str(m["red_px"]))
    page.screenshot(path=SHOT_PLAY_390)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1200)
    check("G 콘솔 오류 0", not errs, "; ".join(errs[:3]))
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
    section("L. 라이브 (깃허브 Pages) — v99 배포 확인 · 필수 스크린샷")
    ctx, page, errs = open_board(browser, 1280, 720, live=True)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0099 (0000 아님)", room == ROOM, str(room))
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("라이브 Patch 1.0.99", "Patch 1.0.99" in badge, badge)
    sw = page.evaluate("""async () => { try { const r = await fetch('sw.js?x=' + Date.now());
        const t = await r.text(); return (t.match(/smartkick-v9\\d/) || [''])[0]; } catch (e) { return 'ERR'; } }""")
    check("라이브 sw.js = smartkick-v99", sw == "smartkick-v99", sw)
    page.screenshot(path=SHOT_LIVE)

    # 1인 경기 — 필수 스크린샷
    page.evaluate("""() => { SK.balloon.setMode('solo'); SK.balloon.setDur(30);
      SK.startGame('balloon', { duration: 30, mode: 'solo' }); }""")
    page.wait_for_timeout(500)
    page.evaluate("() => { SK.balloon.setName('라이브'); SK.balloon.begin(); }")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=15000)
    page.wait_for_timeout(5200)
    s = page.evaluate("() => SK.balloon.state()")
    check("라이브: 1인 풍선 10개", s["balloons"] == 10, str(s["balloons"]))
    page.screenshot(path=SHOT_PLAY)
    shot = os.path.join(TMP, "live_aim_solo.png")
    info = capture_frame(page, shot)
    m = measure_aim(info, shot)
    check("라이브: 점선 굵기 5~11px", 5 <= m["median"] <= 11, str(m["median"]))
    check("라이브: 골드 점선 + 빈틈", m["gold_rows"] >= 3 and m["gap_rows"] >= 2,
          f'gold={m["gold_rows"]} gap={m["gap_rows"]}')
    check("라이브: 빨강 픽셀 0", m["red_px"] == 0, str(m["red_px"]))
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
    shotv = os.path.join(TMP, "live_aim_vs.png")
    infov = capture_frame(page, shotv)
    for team, label in (("red", "홍"), ("blue", "청")):
        mm = measure_aim(infov, shotv, team)
        print(f"    라이브 {label}:", json.dumps({k: mm[k] for k in ("median", "gold_rows", "gap_rows", "red_px")},
                                            ensure_ascii=False))
        check(f"라이브: 청홍 {label}코너 점선 굵기 5~11px", 5 <= mm["median"] <= 11, str(mm["median"]))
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
    """전용 방 0099 의 풍선 기록만 지웁니다 (실사용 0000 은 절대 건드리지 않음)"""
    room = page.evaluate("() => SK.App.settings.roomCode")
    if room != ROOM:
        raise SystemExit("테스트 방이 0099 가 아닙니다: " + str(room))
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
        ("E", aim_line_check),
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
