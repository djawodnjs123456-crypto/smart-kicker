#!/usr/bin/env python3
"""SMART KICKER v106 — 💨 속도업 미리보기: 발사대 고정 · 화살(조준선)만 2배속 회전
================================================================================
2026-12-16 사용자 요청 (v105 뒤):
  1. 🎈 풍선 종류 안내 → [속도업] 카드 미리보기에서 발사대(활 뭉치)는 흔들리거나
     잔상이 남지 않게 고정하고, 화살(조준 화살 · 금빛 점선 유도선)만 2배속(192°/s)으로
     ±72° 를 빠르게 좌우 회전.
  2. 안내 문구: "💨 속도업 — 화살이 5초 동안 2배속으로 빠르게 왔다갔다!" · 카드 배지 "5초 · 화살 2배속"

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v106-speedup.py [--live] [--only=A,B,C,D,L]
"""
import http.server
import math
import os
import re
import socketserver
import sys
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8906
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM = "0106"                      # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_LIVE = os.path.join(SHOTS, "smart-kicker-v106-speedup-1280.png")
SHOT_LOCAL = os.path.join(SHOTS, "smart-kicker-v106-speedup-local-1280.png")
SHOT_390 = os.path.join(SHOTS, "smart-kicker-v106-speedup-390.png")

CAPTION = "💨 속도업 — 화살이 5초 동안 2배속으로 빠르게 왔다갔다!"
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
    section("A. 문법 · 버전 (v106)")
    html = read("index.html")
    blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    bad = []
    for i, b in enumerate(blocks):
        try:
            esprima.parseScript(b)
        except Exception as e:
            bad.append(f"block{i}: {e}")
    check(f"index.html 인라인 스크립트 {len(blocks)}개 문법", not bad, "; ".join(bad)[:400])
    for f in ["js/core.js", "js/sfx.js", "js/owner-gate.js", "js/sensor-core.js"]:
        try:
            esprima.parseScript(read(f)); ok, err = True, ""
        except Exception as e:
            ok, err = False, str(e)
        check(f"{f} 문법", ok, err[:200])
    check("sw.js CACHE = smartkick-v106", "smartkick-v106" in read("sw.js"))
    check("index.html Patch 1.0.106 배지", "Patch 1.0.106" in html)
    check("index.html 스크립트 ?v=106",
          "js/core.js?v=106" in html and "js/sfx.js?v=106" in html and "js/owner-gate.js?v=106" in html)
    check("sensor.html Patch 1.0.106 · ?v=106",
          "Patch 1.0.106" in read("sensor.html") and "js/core.js?v=106" in read("sensor.html"))
    check("sw.js precache ?v=106", "./js/core.js?v=106" in read("sw.js"))
    check("예전 v105 버전 표기 없음",
          "1.0.105" not in html and "smartkick-v105" not in read("sw.js")
          and "?v=105" not in read("sensor.html") and "?v=105" not in html)


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적) — 속도업 미리보기")
    html = read("index.html")
    i0 = html.index("speedup: function (c, lt) {")
    i1 = html.index("/* ↔️ 좌우로!", i0)
    scene = html[i0:i1]

    check("속도업 장면: 발사대(활) 그리기 호출이 딱 1번", scene.count("bow(c, bowX, bowY") == 1,
          str(scene.count("bow(c, bowX, bowY")))
    check("속도업 장면: 활 좌우 흔들기 wave() 없음 (고정)", "wave(" not in scene)
    check("속도업 장면: 활 잔상 그리기 loop 없음", "활 잔상" not in scene and "for (var g = 1; g <= 4; g++)" not in scene)
    check("속도업 장면: 활 위치는 가운데 고정 (SW * 0.5)",
          "var bowX = SW * 0.5, bowY = SH * 0.94;" in scene)
    check("속도업 장면: 화살(iconArrow)이 조준 각도 ang 으로 그려짐",
          "iconArrow(c, bowX + dx * armLen * 0.25" in scene and "ang, armLen * 2.05" in scene)
    check("속도업 장면: 금빛 점선 유도선(setLineDash)이 조준 각도 ang 으로",
          "c.setLineDash([Math.max(6, armLen * 0.26)" in scene
          and "c.moveTo(bowX + dx * armLen * 0.55, bowY + dy * armLen * 0.55);" in scene)
    check("속도업 장면: 회전 각도는 speedupAimRad(lt) 사용", "var ang = speedupAimRad(lt);" in scene)
    check("속도업 속도 상수: ±72° · 192°/s (96°/s 의 2배)",
          "var SPEEDUP_AIM_MAX = 72, SPEEDUP_AIM_SPD = 192;" in html)
    check("검증용 state 에 aimDeg·aimSpeed·aimMax 공개",
          "aimDeg: cur === 'speedup'" in html and "aimSpeed: SPEEDUP_AIM_SPD, aimMax: SPEEDUP_AIM_MAX," in html)

    check("안내 문구(캡션): 화살 2배속 회전이 분명", f"speedup: '{CAPTION}'," in html)
    check("카드 배지: '5초 · 화살 2배속'", "speedup: '5초 · 화살 2배속'" in html)
    check("예전 '화살대가 2배 빠르게 흔들려요' 문구 없음", "화살대가 2배 빠르게 흔들려요" not in html)
    check("예전 카드 배지 '5초 · 2배속' 없음", "speedup: '5초 · 2배속'" not in html)
    check("README: v106 속도업 미리보기 기록", "속도업 미리보기 (v106)" in read("README.md"))
    check("README: 속도업 = 화살 조준 2배속", "조준 각도·점선 유도선" in read("README.md"))


# ---------------------------------------------------------------- 브라우저 도우미
def open_guide(browser, w=1280, h=720, mobile=False, live=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference", device_scale_factor=1)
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
    url = (LIVE if live else f"{BASE}/smart-kicker/index.html") + f"?room={ROOM}"
    page.goto(url, wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=40000)
    page.wait_for_timeout(500)
    page.evaluate("""() => {
      window.__spoke = [];
      const orig = Sfx.speak;
      Sfx.speak = function (t, o) { try { window.__spoke.push(String(t)); } catch (e) {}
        try { return orig.call(Sfx, t, o); } catch (e) { return false; } };
    }""")
    page.evaluate("() => SK.balloon.enter(30)")
    page.wait_for_timeout(450)
    page.click("#balloonTypesOpen")
    page.wait_for_timeout(450)
    page.click('#balloonTypes [data-blt="speedup"]')
    page.wait_for_timeout(250)
    return ctx, page, errs


SAMPLE_JS = """() => {
  const cv = document.getElementById('balloonTypeStage');
  const c = cv.getContext('2d');
  const st = SK.balloon.guideState();
  const dpr = cv.width / cv.clientWidth;
  const SW = st.stage.w, SH = st.stage.h;
  const BMR = Math.max(14, Math.min(SW * 0.105, SH * 0.165));
  const r = BMR * 0.80;
  const cx = SW * 0.5, cy = SH * 0.94;
  const img = c.getImageData(0, 0, cv.width, cv.height).data;
  const W = cv.width, H = cv.height;
  function px(x, y) {
    const ix = Math.round(x * dpr), iy = Math.round(y * dpr);
    if (ix < 0 || iy < 0 || ix >= W || iy >= H) return null;
    const k = (iy * W + ix) * 4;
    return [img[k], img[k + 1], img[k + 2]];
  }
  // 빨간 화살촉( #e5322b ) 무게중심 — 발사대 중심에서 2.5r 안만 (빨간 풍선 제외)
  let sx = 0, sy = 0, n = 0;
  const R = Math.round(2.5 * r * dpr);
  const bx = Math.round(cx * dpr), by = Math.round(cy * dpr);
  for (let y = Math.max(0, by - R); y < Math.min(H, by + 4); y++) {
    for (let x = Math.max(0, bx - R); x < Math.min(W, bx + R); x++) {
      const k = (y * W + x) * 4;
      const Rr = img[k], Gg = img[k + 1], Bb = img[k + 2];
      if (Rr > 185 && Gg < 105 && Bb < 105) { sx += x; sy += y; n++; }
    }
  }
  let arrowDeg = null;
  if (n >= 6) {
    const ax = sx / n / dpr, ay = sy / n / dpr;
    arrowDeg = Math.atan2(ax - cx, -(ay - cy)) * 180 / Math.PI;
  }
  // 활 금빛 호가 있어야 할 두 지점 (가운데 고정 기준 · 왼쪽/오른쪽 위 활끝)
  function goldNear(px0, py0, rad) {
    let g = 0;
    for (let y = py0 - rad; y <= py0 + rad; y += 1.5) {
      for (let x = px0 - rad; x <= px0 + rad; x += 1.5) {
        const p = px(x, y);
        if (p && p[0] > 205 && p[1] > 165 && p[2] < 205 && p[0] - p[2] > 55) g++;
      }
    }
    return g;
  }
  const br = r * 0.92 * 1.25;
  const pts = [-128, -52].map((d) => {
    const a = d * Math.PI / 180;
    return { x: cx + Math.cos(a) * br, y: cy + Math.sin(a) * br };
  });
  return {
    t: performance.now(),
    caption: st.caption, key: st.key, aimDeg: st.aimDeg, aimSpeed: st.aimSpeed, aimMax: st.aimMax,
    frames: st.frames, arrowDeg: arrowDeg, redCount: n,
    bowL: goldNear(pts[0].x, pts[0].y, Math.max(8, r * 0.22)),
    bowR: goldNear(pts[1].x, pts[1].y, Math.max(8, r * 0.22)),
    r: Math.round(r * 10) / 10, stage: st.stage
  };
}"""


# ---------------------------------------------------------------- C
def local_check(browser):
    section("C. 브라우저 확인 (로컬 1280) — 속도업 미리보기: 활 고정 · 화살만 2배속 회전")
    ctx, page, errs = open_guide(browser, 1280, 720)
    st = page.evaluate("() => SK.balloon.guideState()")
    check("속도업 카드를 누르면 장면 전환", st["key"] == "speedup" and st["selected"] == "speedup", str(st["key"]))
    check("안내 문구가 새 문구와 정확히 같음", st["caption"] == CAPTION, st["caption"])
    card = page.evaluate("""() => document.querySelector('#balloonTypes [data-blt="speedup"]').textContent.replace(/\\s+/g, ' ').trim()""")
    check("속도업 카드 배지 '5초 · 화살 2배속'", "5초 · 화살 2배속" in card, card)
    check("무대 캔버스 크기 (1280)", st["stage"]["w"] > 400 and st["stage"]["h"] > 300, str(st["stage"]))
    check("aimSpeed = 192°/s (보통 96°/s 의 2배), aimMax = 72°",
          st["aimSpeed"] == 192 and st["aimMax"] == 72, f"{st['aimSpeed']} / {st['aimMax']}")

    # 1.6초 남짓 샘플링 — 각도 · 회전 속도 · 활 고정 (실제 시각 performance.now 로 속도 계산)
    samples = []
    for _ in range(46):
        samples.append(page.evaluate(SAMPLE_JS))
        page.wait_for_timeout(26)
    api = [s["aimDeg"] for s in samples if s["aimDeg"] is not None]
    check(f"조준 각도가 ±72° 안을 오감 (최소 {min(api):.1f}° · 최대 {max(api):.1f}°)",
          min(api) <= -66 and max(api) >= 66 and min(api) >= -72.01 and max(api) <= 72.01,
          f"min {min(api)} max {max(api)}")
    if os.environ.get("V106_DEBUG"):
        print("    샘플(t, aim, arrow, red):", [(round(s["t"] - samples[0]["t"]), s["aimDeg"],
              None if s["arrowDeg"] is None else round(s["arrowDeg"], 1), s["redCount"]) for s in samples])
    # API 각도로 잰 회전 속도 (왕복 꺾이는 구간 제외 — 부호가 바뀌는 쌍은 버림)
    spds = []
    for a, b in zip(samples, samples[1:]):
        if a["aimDeg"] is None or b["aimDeg"] is None:
            continue
        dt = (b["t"] - a["t"]) / 1000.0
        if dt <= 0:
            continue
        d = b["aimDeg"] - a["aimDeg"]
        # 같은 방향으로 움직인 구간만 (꺾임 직전·직후는 각도가 작아 걸러짐)
        if abs(d) < 4 or abs(d) > 40:
            continue
        spds.append(abs(d) / dt)
    spds.sort()
    med_api = spds[len(spds) // 2] if spds else 0
    print(f"    API 각도 속도 중앙값: {med_api:.1f}°/s  (샘플 {len(spds)}개, 평균 간격 {sum((b['t']-a['t']) for a,b in zip(samples,samples[1:]))/len(samples[1:]):.1f}ms)")
    check("조준 각도 회전 속도 ≈ 192°/s (보통의 2배)", 170 <= med_api <= 215, f"{med_api:.1f}°/s")

    # 화살촉 픽셀로 잰 실제 회전 (그림이 정말 돌고 있는지)
    arrows = [s for s in samples if s["arrowDeg"] is not None and s["aimDeg"] is not None]
    check("빨간 화살촉이 매 프레임 무대에 그려짐", len(arrows) >= int(len(samples) * 0.85),
          f"{len(arrows)}/{len(samples)}")
    # 캔버스는 rAF 마다 그려져 샘플보다 느릴 수 있으므로, 그려진 화살촉 각도가 그 프레임의
    # API 조준 각도를 그대로 따라가는지로 검사한다 (아래 오차 검사) + 그려진 각도가 여러 값인지.
    dist_angles = len(set(round(s["arrowDeg"]) for s in arrows))
    print(f"    그려진 화살촉 각도 종류: {dist_angles}가지")
    check("화살 그림이 여러 각도로 계속 그려짐 (멈춘 그림 아님)", dist_angles >= 8, str(dist_angles))
    errs_deg = [abs(((s["arrowDeg"] - s["aimDeg"] + 540) % 360) - 180) for s in arrows]
    errs_deg.sort()
    med_err = errs_deg[len(errs_deg) // 2] if errs_deg else 999
    print(f"    그림 각도 vs API 각도 중앙 오차: {med_err:.1f}°")
    check("화살촉이 그려진 각도가 조준 각도와 일치 (오차 ≤ 20°)", med_err <= 20, f"{med_err:.1f}°")
    arrow_span = [s["arrowDeg"] for s in arrows]
    check("화살이 좌우로 크게 왔다 감 (그림 각도 최소 ≤ -55° · 최대 ≥ 55°)",
          min(arrow_span) <= -55 and max(arrow_span) >= 55,
          f"min {min(arrow_span):.1f} max {max(arrow_span):.1f}")

    # 활 고정 — 가운데 자리(활 양끝)에 금빛 활이 늘 있음
    lrate = sum(1 for s in samples if s["bowL"] > 2) / len(samples)
    rrate = sum(1 for s in samples if s["bowR"] > 2) / len(samples)
    print(f"    활 고정 지점 금빛 픽셀 존재 비율: 왼 {lrate:.0%} · 오른 {rrate:.0%}")
    check("발사대(활)가 가운데에 고정 — 왼쪽 활끝이 늘 그 자리", lrate >= 0.6, f"{lrate:.0%}")
    check("발사대(활)가 가운데에 고정 — 오른쪽 활끝이 늘 그 자리", rrate >= 0.6, f"{rrate:.0%}")

    # 잘 나오는 순간에 캡처 (화살이 ±25~60° 사이 — 대각선으로 뻗은 모습)
    for _ in range(40):
        s = page.evaluate(SAMPLE_JS)
        if s["aimDeg"] is not None and 25 <= abs(s["aimDeg"]) <= 62:
            break
        page.wait_for_timeout(18)
    page.screenshot(path=SHOT_LOCAL)
    print("    저장:", SHOT_LOCAL)
    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D
def mobile_check(browser):
    section("D. 폰 390 세로 — 속도업 미리보기 무대")
    ctx, page, errs = open_guide(browser, 390, 844, mobile=True)
    st = page.evaluate("() => SK.balloon.guideState()")
    check("390: 속도업 장면 · 새 문구", st["key"] == "speedup" and st["caption"] == CAPTION,
          f"{st['key']} / {st['caption']}")
    check("390: 무대 캔버스 크기", st["stage"]["w"] > 200 and st["stage"]["h"] > 120, str(st["stage"]))
    s1 = page.evaluate(SAMPLE_JS)
    page.wait_for_timeout(260)
    s2 = page.evaluate(SAMPLE_JS)
    check("390: 조준 각도가 움직임", s1["aimDeg"] != s2["aimDeg"], f"{s1['aimDeg']} → {s2['aimDeg']}")
    check("390: 화살촉이 그려짐", s1["redCount"] > 0 and s2["redCount"] > 0, f"{s1['redCount']} / {s2['redCount']}")
    page.screenshot(path=SHOT_390)
    print("    저장:", SHOT_390)
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- L
def live_check(browser):
    section("L. 라이브 확인 (GitHub Pages)")
    import urllib.request
    sw = urllib.request.urlopen(LIVE + "sw.js?nocache=106", timeout=20).read().decode("utf-8", "replace")
    check("라이브 sw.js CACHE = smartkick-v106", "smartkick-v106" in sw, sw[:80])
    ctx, page, errs = open_guide(browser, 1280, 720, live=True)
    html = page.content()
    check("라이브 Patch 1.0.106", "Patch 1.0.106" in html, "배지 없음")
    st = page.evaluate("() => SK.balloon.guideState()")
    check("라이브: 속도업 안내 판 + 새 문구", st["key"] == "speedup" and st["caption"] == CAPTION,
          str(st.get("caption")))
    check("라이브: aimSpeed 192 · aimMax 72", st["aimSpeed"] == 192 and st["aimMax"] == 72,
          f"{st.get('aimSpeed')} / {st.get('aimMax')}")
    check("라이브: 무대 크기", st["stage"]["w"] > 400 and st["stage"]["h"] > 300, str(st["stage"]))
    samples = []
    for _ in range(58):          # 1.9초 이상 — 왕복 한 주기(1.5초)를 덮어 양쪽 끝을 모두 봄
        samples.append(page.evaluate(SAMPLE_JS))
        page.wait_for_timeout(26)
    api = [s["aimDeg"] for s in samples if s["aimDeg"] is not None]
    check("라이브: 조준 각도가 ±72° 를 오감", min(api) <= -60 and max(api) >= 60,
          f"min {min(api)} max {max(api)}")
    spds = []
    for a, b in zip(samples, samples[1:]):
        dt = (b["t"] - a["t"]) / 1000.0
        d = (b["aimDeg"] or 0) - (a["aimDeg"] or 0)
        if abs(d) >= 4 and abs(d) <= 40 and dt > 0:
            spds.append(abs(d) / dt)
    spds.sort()
    med = spds[len(spds) // 2] if spds else 0
    check("라이브: 회전 속도 ≈ 192°/s", 165 <= med <= 220, f"{med:.1f}°/s")
    lrate = sum(1 for s in samples if s["bowL"] > 2) / len(samples)
    rrate = sum(1 for s in samples if s["bowR"] > 2) / len(samples)
    check("라이브: 활이 가운데 고정 (양끝 금빛 존재)", lrate >= 0.55 and rrate >= 0.55,
          f"왼 {lrate:.0%} 오른 {rrate:.0%}")
    for _ in range(40):
        s = page.evaluate(SAMPLE_JS)
        if s["aimDeg"] is not None and 25 <= abs(s["aimDeg"]) <= 62:
            break
        page.wait_for_timeout(18)
    page.screenshot(path=SHOT_LIVE)
    print("    저장:", SHOT_LIVE)
    check("L 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- main
def main():
    live = "--live" in sys.argv
    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = set(a.split("=", 1)[1].split(","))

    def want(x):
        return (not only) or (x in only)

    serve()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        if want("A"):
            syntax_check()
        if want("B"):
            implementation_check()
        if not live:
            if want("C"):
                local_check(browser)
            if want("D"):
                mobile_check(browser)
        if live and want("L"):
            live_check(browser)
        browser.close()

    print("\n" + "=" * 78)
    ok = sum(1 for _, p, _ in results if p)
    fail = [n for n, p, d in results if not p]
    print(f"[v106] {ok}/{len(results)} 통과" + ((" · 실패 " + str(len(fail))) if fail else ""))
    if fail:
        for n in fail:
            print("   ✗ " + n)
        sys.exit(1)
    print("모두 통과 ✅")


main()
