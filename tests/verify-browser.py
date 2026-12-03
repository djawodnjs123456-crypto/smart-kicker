#!/usr/bin/env python3
"""
SMART KICKER 브라우저 검증 스크립트
------------------------------------------------
1) tests/index.html 의 단위 테스트(게임 규칙 · 센서 감지) 전부 통과 확인
2) 전광판/센서 화면을 여러 화면 크기에서 열어 가로 넘침 0건 · JS 오류 0건 확인
3) 실제 Firebase(도장 코드 9999 테스트방)로 전광판 1대 + 센서 2대를 연결해
   연타 → 동점 → 타이브레이커, 반응속도, 목표 시간 경기를 실제로 치러 봄
4) 스피드 랭킹(도장 코드 9997): 실시간 순위·이름 저장·공동 순위 메달·시간대별 분리·초기화
   + 시간대 7종(10·15·20·30·45·60·1분30초)이 스피드 발차기와 동일한지
   + '🏆 랭킹 보기'로 경기 없이 순위표를 열고 탭으로 시간대를 바꾸는지
5) 결과 화면 캡처를 downloads/ 에 저장

준비:
    pip install playwright
    python -m playwright install chromium
실행:
    python tests/verify-browser.py
"""
import http.server
import json
import os
import re
import socketserver
import sys
import threading
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8811
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9999"
ROOM2 = "9998"
ROOM3 = "9997"
DB = "https://chaoreum-default-rtdb.asia-southeast1.firebasedatabase.app"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f"  << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 70 + "\n" + t + "\n" + "=" * 70)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (ConnectionResetError, BrokenPipeError):
            pass

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WS, **kw)


def serve():
    class Srv(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True
        request_queue_size = 128

    srv = Srv(("127.0.0.1", PORT), QuietHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def db_get(path):
    with urllib.request.urlopen(f"{DB}/dojangs/kick_battle_{ROOM}/{path}.json", timeout=15) as r:
        return json.loads(r.read().decode() or "null")


def db_get2(path):
    with urllib.request.urlopen(f"{DB}/dojangs/kick_battle_{ROOM2}/{path}.json", timeout=15) as r:
        return json.loads(r.read().decode() or "null")


def db_get3(path):
    with urllib.request.urlopen(f"{DB}/dojangs/kick_battle_{ROOM3}/{path}.json", timeout=15) as r:
        return json.loads(r.read().decode() or "null")


def db_put3(path, value):
    data = json.dumps(value).encode()
    req = urllib.request.Request(f"{DB}/dojangs/kick_battle_{ROOM3}/{path}.json", data=data, method="PUT")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode() or "null")


def db_delete3():
    req = urllib.request.Request(f"{DB}/dojangs/kick_battle_{ROOM3}.json", method="DELETE")
    try:
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:
        print("  (정리 실패)", e)


def db_delete():
    req = urllib.request.Request(f"{DB}/dojangs/kick_battle_{ROOM}.json", method="DELETE")
    try:
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:
        print("  (정리 실패)", e)


def db_delete2():
    req = urllib.request.Request(f"{DB}/dojangs/kick_battle_{ROOM2}.json", method="DELETE")
    try:
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:
        print("  (정리 실패)", e)


OVERFLOW_JS = """
() => {
  const w = window.innerWidth, h = window.innerHeight;
  const bad = [];
  const all = document.querySelectorAll('body *');
  for (const el of all) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.right > w + 1.5 || r.left < -1.5) {
      bad.push({tag: el.tagName, cls: String(el.className).slice(0, 40), left: Math.round(r.left), right: Math.round(r.right)});
    }
  }
  return {innerW: w, innerH: h, scrollW: document.documentElement.scrollWidth, bad: bad.slice(0, 10)};
}
"""

# 결과창(모달) 안쪽만 보는 넘침 검사: 뒤에 깔린 경기장 이펙트는 제외합니다.
MODAL_OVERFLOW_JS = """
() => {
  const w = window.innerWidth;
  const card = document.querySelector('.rank-board-card');
  if (!card) return {innerW: w, missing: true, bad: [{tag: 'NO_MODAL'}]};
  const bad = [];
  for (const el of card.querySelectorAll('*')) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.right > w + 1.5 || r.left < -1.5) {
      bad.push({tag: el.tagName, cls: String(el.className).slice(0, 40), left: Math.round(r.left), right: Math.round(r.right)});
    }
  }
  const cr = card.getBoundingClientRect();
  return {innerW: w, cardJSON: {left: Math.round(cr.left), right: Math.round(cr.right), width: Math.round(cr.width), height: Math.round(cr.height), scrollH: card.scrollHeight, clientH: card.clientHeight}, bad: bad.slice(0, 8)};
}
"""


def collect_errors(page, bucket):
    page.on("pageerror", lambda e: bucket.append("pageerror: " + str(e) + " | " + (getattr(e, "stack", "") or "")[:400]))
    page.on("console", lambda m: bucket.append("console: " + m.text) if (m.type == "error" and "ERR_FAILED" not in m.text and "Permissions policy violation" not in m.text) else None)


def wait_phase(page, expr, timeout=15):
    """페이지 안의 조건이 참이 될 때까지 기다린다."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            if page.evaluate("() => { try { return !!(" + expr + "); } catch(e) { return false; } }"):
                return True
        except Exception:
            pass
        page.wait_for_timeout(120)
    return False


def main():
    serve()
    print(f"로컬 서버: {BASE}  (workspace={WS})")
    fails = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(args=[
            "--no-sandbox",
            "--autoplay-policy=no-user-gesture-required",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--disable-software-rasterizer",
            "--js-flags=--max-old-space-size=512",
        ])

        # ---------------------------------------------------------------- 단위 테스트
        section("1. 단위 테스트 (게임 규칙 · 센서 감지)")
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        errs = []
        collect_errors(page, errs)
        page.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        page.wait_for_function("() => window.__TEST_DONE === true", timeout=20000)
        summary = page.evaluate("() => window.__TEST_SUMMARY")
        print("  결과:", summary)
        check("단위 테스트 전부 통과", summary["fail"] == 0 and summary["total"] > 50,
              json.dumps(summary, ensure_ascii=False))
        check("단위 테스트 페이지 JS 오류 없음", len(errs) == 0, "; ".join(errs[:3]))
        ctx.close()

        # ---------------------------------------------------------------- 화면 크기
        section("2. 화면 크기별 레이아웃 · JS 오류")
        sizes_tv = [(1920, 1080), (1440, 900), (1180, 820), (1024, 768), (844, 390)]
        for w, h in sizes_tv:
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            page = ctx.new_page()
            errs = []
            collect_errors(page, errs)
            page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
            page.wait_for_timeout(1200)
            data = page.evaluate(OVERFLOW_JS)
            check(f"전광판 {w}x{h} 가로 넘침 없음", len(data["bad"]) == 0 and data["scrollW"] <= w + 1,
                  json.dumps(data, ensure_ascii=False))
            check(f"전광판 {w}x{h} JS 오류 없음", len(errs) == 0, "; ".join(errs[:3]))
            ctx.close()

        for w, h in [(360, 640), (390, 844), (412, 915), (430, 932)]:
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                                      is_mobile=True, has_touch=True,
                                      user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
            page = ctx.new_page()
            errs = []
            collect_errors(page, errs)
            # 메인(모드 선택) 화면도 같은 폰에서 가로 넘침이 없어야 합니다.
            page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
            page.wait_for_timeout(1000)
            homes = page.evaluate(OVERFLOW_JS)
            check(f"전광판 홈 {w}x{h} 가로 넘침 없음", len(homes["bad"]) == 0 and homes["scrollW"] <= w + 1,
                  json.dumps(homes, ensure_ascii=False))
            check(f"홈 {w}x{h} 모드 카드 5개", page.evaluate("() => document.querySelectorAll('.mode-card').length") == 5)
            if (w, h) == (390, 844):
                page.screenshot(path=os.path.join(SHOTS, "smart-kicker-home-390.png"), full_page=True)
            page.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room={ROOM}", wait_until="load")
            page.wait_for_timeout(900)
            # 설정 시트
            data = page.evaluate(OVERFLOW_JS)
            check(f"센서 설정화면 {w}x{h} 가로 넘침 없음", len(data["bad"]) == 0 and data["scrollW"] <= w + 1,
                  json.dumps(data, ensure_ascii=False))
            # 설정 닫고 본 화면
            page.click("#goBtn")
            page.wait_for_timeout(700)
            data2 = page.evaluate(OVERFLOW_JS)
            check(f"센서 본화면 {w}x{h} 가로 넘침 없음", len(data2["bad"]) == 0 and data2["scrollW"] <= w + 1,
                  json.dumps(data2, ensure_ascii=False))
            check(f"센서 {w}x{h} JS 오류 없음", len(errs) == 0, "; ".join(errs[:3]))
            if (w, h) == (390, 844):
                page.screenshot(path=os.path.join(SHOTS, "smart-kicker-sensor-390.png"))
            ctx.close()

        # ---------------------------------------------------------------- 실제 경기
        section("3. 실제 Firebase 연결 경기 (도장코드 9999)")
        db_delete()
        ctx = browser.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        tv = ctx.new_page()
        tv_errs = []
        collect_errors(tv, tv_errs)
        tv.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        tv.wait_for_timeout(2500)

        sctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                   is_mobile=True, has_touch=True,
                                   user_agent="Mozilla/5.0 (Linux; Android 13; SM-A135N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36")
        s_red = sctx.new_page()
        s_blue = sctx.new_page()
        collect_errors(s_red, [])
        s_red.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room={ROOM}", wait_until="load")
        s_blue.goto(f"{BASE}/smart-kicker/sensor.html?team=blue&room={ROOM}", wait_until="load")
        s_red.wait_for_timeout(800)
        s_blue.wait_for_timeout(800)
        s_red.click("#goBtn")
        s_blue.click("#goBtn")
        s_blue.wait_for_timeout(2500)

        st = db_get("state")
        check("전광판이 Firebase에 연결됨", bool(tv.evaluate("() => !!window.SK.App.db")) )
        check("센서 홍코너 접속 표시", bool(db_get("red/connected")), str(db_get("red")))
        check("센서 청코너 접속 표시", bool(db_get("blue/connected")), str(db_get("blue")))

        # --- 네 모드 모두 경기장에 들어가기만 해서는 시작하지 않는다 (▶ 시작 필요)
        section("3-1. 진입 직후 자동 시작 없음 (4개 모드)")
        for label, mode_sel, mode_name in [
            ("스피드 발차기", '[data-start="speed"]', "speed"),
            ("반응속도", '[data-start="reaction"]', "reaction"),
            ("타임어택", '[data-start="target"]', "target"),
            ("팀 이어발차기", '[data-start="relay"]', "relay"),
        ]:
            if not tv.evaluate("() => document.body.classList.contains('view-home')"):
                tv.click("#topHome")
                tv.wait_for_timeout(400)
            tv.click(mode_sel)
            tv.wait_for_timeout(1400)
            phase = tv.evaluate("() => SK.App.run && SK.App.run.phase")
            mode_now = tv.evaluate("() => SK.App.run && SK.App.run.mode")
            check(f"{label}: 진입 직후 자동 시작 안 함(대기)", phase == "idle" and mode_now == mode_name, f"{mode_name}/{phase}")
            check(f"{label}: 대기 화면에 ▶ 시작 안내", "시작" in tv.inner_text("#cStatus"), tv.inner_text("#cStatus"))
            check(f"{label}: 시작 전에는 시간·신호가 흘러가지 않음",
                  tv.evaluate("() => !SK.App.run.startAt && SK.App.run.phase === 'idle'"),
                  str(tv.evaluate("() => [SK.App.run.startAt, SK.App.run.phase]")))
            tv.click("#topHome")
            tv.wait_for_timeout(350)
        check("메인으로 복귀", tv.evaluate("() => document.body.classList.contains('view-home')"))

        # --- 연타 배틀 (10초) : 5:5 동점 만들기
        titles = tv.evaluate("() => [...document.querySelectorAll('.mode-card h2')].map(e => e.textContent)")
        check("메인 화면에 5개 모드 카드", titles == ["스피드 발차기 대결", "반응속도 대결", "타임어택 시간 맞추기", "팀 이어발차기", "스피드 랭킹"], str(titles))
        tv.click('[data-set="duration"] .opt[data-v="10"]')
        tv.click('[data-start="speed"]')
        check("연타 진입 직후 대기(자동 시작 없음)", wait_phase(tv, "SK.App.run && SK.App.run.phase==='idle'", 4))
        tv.click("#btnStart")
        check("연타 경기 시작 → 카운트다운", wait_phase(tv, "SK.App.run && SK.App.run.phase==='countdown'", 6))
        tv.wait_for_timeout(400)
        tv.screenshot(path=os.path.join(SHOTS, "smart-kicker-tv-countdown.png"))
        check("3초 뒤 경기 진행", wait_phase(tv, "SK.App.run && SK.App.run.phase==='running'", 8), "phase")
        check("센서도 경기 진행 상태", wait_phase(s_red, "SKSensor.phase()==='speed'", 6), s_red.evaluate("() => SKSensor.phase()"))

        for i in range(5):
            s_red.evaluate("() => SKSensor.hit()")
            s_blue.evaluate("() => SKSensor.hit()")
            tv.wait_for_timeout(180)
        tv.wait_for_timeout(600)
        tv.screenshot(path=os.path.join(SHOTS, "smart-kicker-tv-speed.png"))
        check("연타 점수 홍 5", tv.inner_text("#scoreRed").strip() == "5", tv.inner_text("#scoreRed"))
        check("연타 점수 청 5", tv.inner_text("#scoreBlue").strip() == "5", tv.inner_text("#scoreBlue"))

        check("경기 종료 대기", wait_phase(tv, "SK.App.run && SK.App.run.phase==='ended'", 20))
        tv.wait_for_timeout(1400)
        res = db_get("result") or {}
        check("결과가 서버에 기록됨(동점)", res.get("winner") == "tie", json.dumps(res, ensure_ascii=False))
        check("동점 문구 표시", "무승부" in tv.inner_text("#rbTitle"), tv.inner_text("#rbTitle"))
        check("타이브레이커 버튼 활성화", tv.is_visible("#rbTiebreak"))
        check("타임어택 이동 버튼 문구", "타임어택" in tv.inner_text("#rbTiebreak"), tv.inner_text("#rbTiebreak"))
        check("메인으로 나가기 버튼 있음", "메인" in tv.inner_text("#rbHome"), tv.inner_text("#rbHome"))
        tv.wait_for_timeout(2500)
        check("동점이어도 자동으로 모드가 바뀌지 않음",
              tv.evaluate("() => SK.App.run && SK.App.run.mode") == "speed" and
              tv.evaluate("() => SK.App.run && SK.App.run.phase") == "ended",
              str(tv.evaluate("() => SK.App.run && [SK.App.run.mode, SK.App.run.phase]")))
        tv.screenshot(path=os.path.join(SHOTS, "smart-kicker-tv-tie.png"))
        lay = tv.evaluate(OVERFLOW_JS)
        check("결과 화면 가로 넘침 없음(1920)", len(lay["bad"]) == 0, json.dumps(lay, ensure_ascii=False))

        # --- 타이브레이커 (목표 5초) : 홍 4.92 / 청 5.30
        tv.click("#rbTiebreak", force=True)
        check("타이브레이커 시작", wait_phase(tv, "SK.App.run && SK.App.run.mode==='target' && SK.App.run.tiebreaker", 5))
        check("타이브레이커 진행", wait_phase(tv, "SK.App.run && SK.App.run.phase==='running'", 8))
        run = tv.evaluate("() => ({startAt: SK.App.run.startAt, target: SK.App.run.targetTime})")
        at_red = run["startAt"] + (run["target"] - 0.09) * 1000
        at_blue = run["startAt"] + (run["target"] + 0.31) * 1000

        def schedule(page, at):
            page.evaluate(
                """(at) => {
                    const now = Date.now() + (window.SKSensor.App.offset || 0);
                    const d = Math.max(0, at - now);
                    setTimeout(() => window.SKSensor.hit(), d);
                    return d;
                }""", at)

        schedule(s_red, at_red)
        schedule(s_blue, at_blue)
        tv.wait_for_timeout(400)
        tv.screenshot(path=os.path.join(SHOTS, "smart-kicker-tv-target-live.png"))
        check("목표 경기 종료 대기", wait_phase(tv, "SK.App.run && SK.App.run.phase==='ended'", 12))
        tv.wait_for_timeout(900)
        res2 = db_get("result") or {}
        check("타이브레이커 승자 홍코너", res2.get("winner") == "red", json.dumps(res2, ensure_ascii=False))
        check("홍코너 오차 ≈0.09초", abs(float(res2.get("redDiff") or 9) - 0.09) <= 0.06, str(res2.get("redDiff")))
        check("청코너 오차 ≈0.31초", abs(float(res2.get("blueDiff") or 9) - 0.31) <= 0.06, str(res2.get("blueDiff")))
        check("승리 문구 표시", "홍코너" in tv.inner_text("#rbTitle"), tv.inner_text("#rbTitle"))
        check("오차 상세 표시", "0.09" in tv.inner_text("#rbSub"), tv.inner_text("#rbSub"))
        tv.screenshot(path=os.path.join(SHOTS, "smart-kicker-tv-target-result.png"))

        # --- 메인으로 돌아가기 + 카드 클릭으로 모드 진입
        tv.click("#rbHome")
        tv.wait_for_timeout(500)
        check("결과 화면에서 메인으로 나가기", tv.evaluate("() => document.body.classList.contains('view-home')"))
        tv.click('[data-mode="target"] .mc-head')
        tv.wait_for_timeout(600)
        check("카드 클릭으로 타임어택 진입", tv.evaluate("() => SK.App.run && SK.App.run.mode") == "target",
              str(tv.evaluate("() => SK.App.run && SK.App.run.mode")))
        check("타임어택도 진입 직후 대기", tv.evaluate("() => SK.App.run.phase") == "idle", str(tv.evaluate("() => SK.App.run.phase")))
        tv.click("#btnStart")
        check("타임어택 진행", wait_phase(tv, "SK.App.run && SK.App.run.phase==='running'", 8))
        tv.wait_for_timeout(1900)
        big_txt = s_red.inner_text("#big").strip()
        check("블라인드 모드에서 시간 가림(?.??)", big_txt == "?.??", big_txt)
        check("센서에 목표 시간 표시", "5.00" in s_red.inner_text("#phase"), s_red.inner_text("#phase"))
        s_red.screenshot(path=os.path.join(SHOTS, "smart-kicker-sensor-blind.png"))
        tv.click("#topHome")
        tv.wait_for_timeout(400)
        check("상단 버튼으로 메인 복귀", tv.evaluate("() => document.body.classList.contains('view-home')"))

        # --- 반응속도 (단판)
        tv.click('[data-set="bestOf"] .opt[data-v="1"]')
        tv.click('[data-start="reaction"]')
        check("반응속도 시작", wait_phase(tv, "SK.App.run && SK.App.run.mode==='reaction'", 5))
        check("반응속도 진입 직후 대기", tv.evaluate("() => SK.App.run.phase") == "idle", str(tv.evaluate("() => SK.App.run.phase")))
        tv.click("#btnStart")
        check("반응속도 ▶ 시작 → 카운트다운", wait_phase(tv, "SK.App.run && SK.App.run.phase==='waiting' && SK.App.run.startAt > 0", 5))
        sig = tv.evaluate("() => SK.App.run.signalAt")
        schedule(s_red, sig + 60)
        tv.wait_for_timeout(300)
        check("반응 신호 대기 상태", wait_phase(tv, "SK.App.run && (SK.App.run.phase==='waiting'||SK.App.run.phase==='signal')", 2))
        check("반응 경기 종료", wait_phase(tv, "SK.App.run && SK.App.run.phase==='ended'", 12))
        tv.wait_for_timeout(700)
        res3 = db_get("result") or {}
        check("반응속도 홍코너 라운드 승리", res3.get("winner") == "red", json.dumps(res3, ensure_ascii=False))
        check("반응속도 기록 0.06~0.4초", 0.03 <= float(res3.get("redTime") or 9) <= 0.45, str(res3.get("redTime")))
        tv.screenshot(path=os.path.join(SHOTS, "smart-kicker-tv-reaction.png"))

        # --- 반응속도 3판 2선승 (자동 라운드 진행)
        tv.click("#rbHome")
        tv.wait_for_timeout(400)
        tv.click('[data-set="bestOf"] .opt[data-v="3"]')
        tv.click('[data-start="reaction"]')
        check("3판 반응속도 시작", wait_phase(tv, "SK.App.run && SK.App.run.mode==='reaction' && SK.App.run.bestOf===3", 5))
        tv.click("#btnStart")
        check("3판 반응속도 ▶ 시작", wait_phase(tv, "SK.App.run && SK.App.run.startAt > 0", 5))

        def play_round(winner_page, rnd):
            ok = wait_phase(tv, f"SK.App.run && SK.App.run.round==={rnd} && SK.App.run.signalAt && SK.now() >= SK.App.run.signalAt - 40", 16)
            if not ok:
                return False
            sig = tv.evaluate("() => SK.App.run.signalAt")
            schedule(winner_page, sig + 80)
            end = time.time() + 12
            while time.time() < end:
                st2 = tv.evaluate("() => SK.App.run ? {r: SK.App.run.round, p: SK.App.run.phase} : null")
                if not st2:
                    return True
                if st2["p"] == "ended" or st2["r"] != rnd:
                    return True
                tv.wait_for_timeout(120)
            return False

        r1 = play_round(s_red, 1)
        r2 = play_round(s_blue, 2)
        r3 = play_round(s_red, 3)
        check("3판: 라운드 1·2·3 진행", r1 and r2 and r3, f"{r1},{r2},{r3}")
        tv.wait_for_timeout(1500)
        res4 = db_get("result") or {}
        check("3판 2:1 홍코너 승리", res4.get("winner") == "red" and res4.get("seriesRed") == 2 and res4.get("seriesBlue") == 1,
              json.dumps(res4, ensure_ascii=False))
        tv.screenshot(path=os.path.join(SHOTS, "smart-kicker-tv-bestof3.png"))

        # --- QR 모달
        tv.click("#rbHome")
        tv.wait_for_timeout(300)
        tv.click("#qrBtn")
        tv.wait_for_timeout(500)
        svg_count = tv.evaluate("() => document.querySelectorAll('#qrRed svg, #qrBlue svg').length")
        check("QR 2개 생성", svg_count == 2, str(svg_count))
        tv.screenshot(path=os.path.join(SHOTS, "smart-kicker-tv-qr.png"))
        tv.click("#qrModal .close-x")
        check("전광판 JS 오류 없음", len(tv_errs) == 0, "; ".join(tv_errs[:4]))
        db_delete()

        # --- 오프라인(로컬 모드)에서도 동작
        section("4. Firebase 없이(로컬 모드) 동작")
        ctx2 = browser.new_context(viewport={"width": 1366, "height": 768})
        ctx2.route("**://*.gstatic.com/**", lambda route: route.abort())
        page2 = ctx2.new_page()
        errs2 = []
        collect_errors(page2, errs2)
        page2.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        page2.wait_for_timeout(900)
        check("로컬 모드 표시", "로컬" in page2.inner_text("#connText") or "연결" in page2.inner_text("#connText"),
              page2.inner_text("#connText"))
        page2.click('[data-set="duration"] .opt[data-v="10"]')
        page2.click('[data-start="speed"]')
        page2.wait_for_timeout(300)
        check("로컬 모드도 진입 직후 대기", page2.evaluate("() => SK.App.run && SK.App.run.phase") == "idle",
              str(page2.evaluate("() => SK.App.run && SK.App.run.phase")))
        page2.click("#btnStart")
        page2.wait_for_timeout(3600)
        for i in range(3):
            page2.keyboard.press("Space")
            page2.wait_for_timeout(150)
        page2.keyboard.press("b")
        page2.wait_for_timeout(400)
        check("키보드 타격으로 점수 증가(홍 3)", page2.inner_text("#scoreRed").strip() == "3", page2.inner_text("#scoreRed"))
        check("키보드 타격으로 점수 증가(청 1)", page2.inner_text("#scoreBlue").strip() == "1", page2.inner_text("#scoreBlue"))
        check("로컬 모드 JS 오류 없음", len(errs2) == 0, "; ".join(errs2[:3]))
        page2.screenshot(path=os.path.join(SHOTS, "smart-kicker-tv-offline.png"))
        ctx2.close()

        # 홈 화면 캡처
        ctx3 = browser.new_context(viewport={"width": 1920, "height": 1080})
        page3 = ctx3.new_page()
        page3.goto(f"{BASE}/smart-kicker/index.html?room=0000", wait_until="load")
        page3.wait_for_timeout(1600)
        page3.screenshot(path=os.path.join(SHOTS, "smart-kicker-tv-home.png"))
        ctx3.close()

        # ---------------------------------------------------------------- 팀 이어발차기
        section("5. 🏃 팀 이어발차기 (도장코드 9998)")
        db_delete2()
        rctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        rtv = rctx.new_page()
        rerrs = []
        collect_errors(rtv, rerrs)
        rtv.goto(f"{BASE}/smart-kicker/index.html?room={ROOM2}", wait_until="load")
        rtv.wait_for_timeout(2400)

        rcards = rtv.evaluate("() => [...document.querySelectorAll('.mode-card h2')].map(e => e.textContent)")
        check("메인에 5개 모드 카드(마지막 스피드 랭킹)", rcards == ["스피드 발차기 대결", "반응속도 대결", "타임어택 시간 맞추기", "팀 이어발차기", "스피드 랭킹"], str(rcards))
        rhome = rtv.evaluate(OVERFLOW_JS)
        check("1280x720 메인 5카드 가로 넘침 없음", len(rhome["bad"]) == 0 and rhome["scrollW"] <= 1280 + 1, json.dumps(rhome, ensure_ascii=False))
        check("1280x720 메인 카드 잘림 없음",
              rtv.evaluate("() => [...document.querySelectorAll('.mode-card')].every(c => c.scrollHeight <= c.clientHeight + 1)"))
        check("이어발차기 카드 옵션(인원/목표 스테퍼) 있음",
              rtv.evaluate("() => !!document.querySelector('#inRelayTeam') && !!document.querySelector('#inRelayHits')"))
        rtv.screenshot(path=os.path.join(SHOTS, "smart-kicker-relay-home.png"))

        rsctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                    is_mobile=True, has_touch=True,
                                    user_agent="Mozilla/5.0 (Linux; Android 13; SM-A135N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36")
        rred = rsctx.new_page()
        rblue = rsctx.new_page()
        rserrs = []
        collect_errors(rred, rserrs)
        collect_errors(rblue, rserrs)
        rred.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room={ROOM2}", wait_until="load")
        rblue.goto(f"{BASE}/smart-kicker/sensor.html?team=blue&room={ROOM2}", wait_until="load")
        rred.wait_for_timeout(800)
        rblue.wait_for_timeout(800)
        rred.click("#goBtn")
        rblue.click("#goBtn")
        rblue.wait_for_timeout(2200)
        check("이어발차기 센서 홍 연결", bool(db_get2("red/connected")), str(db_get2("red")))
        check("이어발차기 센서 청 연결", bool(db_get2("blue/connected")), str(db_get2("blue")))

        rtv.fill("#inRelayTeam", "3")
        rtv.dispatch_event("#inRelayTeam", "change")
        rtv.fill("#inRelayHits", "5")
        rtv.dispatch_event("#inRelayHits", "change")
        rtv.wait_for_timeout(300)
        rtv.click('[data-start="relay"]')
        check("이어발차기 진입 직후 대기", wait_phase(rtv, "SK.App.run && SK.App.run.mode==='relay' && SK.App.run.phase==='idle'", 5))
        rtv.wait_for_timeout(900)
        check("이어발차기 1초 지나도 대기", rtv.evaluate("() => SK.App.run.phase") == "idle", str(rtv.evaluate("() => SK.App.run.phase")))
        rtv.click("#btnStart")
        check("이어발차기 시작 → 카운트다운", wait_phase(rtv, "SK.App.run && SK.App.run.mode==='relay' && SK.App.run.phase==='countdown'", 6))
        check("설정값 반영(3명 × 5개)", rtv.evaluate("() => [SK.App.run.relayTeamSize, SK.App.run.relayHits]") == [3, 5],
              str(rtv.evaluate("() => [SK.App.run.relayTeamSize, SK.App.run.relayHits]")))
        check("이어발차기 진행", wait_phase(rtv, "SK.App.run && SK.App.run.phase==='running'", 9))
        check("센서도 이어발차기 상태", wait_phase(rred, "SKSensor.phase()==='relay'", 6), rred.evaluate("() => SKSensor.phase()"))
        check("진행 바·주자 표시", rtv.inner_text("#relayRunnerRed").strip() == "1번 주자" and rtv.inner_text("#relayOfRed").strip() == "/ 3명",
              rtv.inner_text("#relayRunnerRed") + " " + rtv.inner_text("#relayOfRed"))

        # 양 팀이 함께 차는 중간 장면 (청 2개 · 홍 4개)
        for i in range(2):
            rblue.evaluate("() => SKSensor.hit()")
            rtv.wait_for_timeout(200)
        for i in range(4):
            rred.evaluate("() => SKSensor.hit()")
            rtv.wait_for_timeout(200)
        rtv.wait_for_timeout(500)
        check("홍 4개 표시", rtv.inner_text("#scoreRed").strip() == "4", rtv.inner_text("#scoreRed"))
        check("청 2개 표시(동시 대결)", rtv.inner_text("#scoreBlue").strip() == "2", rtv.inner_text("#scoreBlue"))
        check("팀 전체 진행 표시", "4 / 15개" in rtv.inner_text("#relayTeamRed"), rtv.inner_text("#relayTeamRed"))
        rtv.screenshot(path=os.path.join(SHOTS, "smart-kicker-relay-play.png"))

        # 5개째 → 주자 교대
        rred.evaluate("() => SKSensor.hit()")
        rtv.wait_for_timeout(700)
        rstate = rtv.evaluate("() => SK.App.run.relay.red")
        check("5개 채우면 다음 주자로(카운터 0)", rstate["runner"] == 2 and rstate["currentHits"] == 0, str(rstate))
        check("주자 표시 2번으로", rtv.inner_text("#relayRunnerRed").strip() == "2번 주자", rtv.inner_text("#relayRunnerRed"))
        check("교대 안내 문구 표시", "1번 완료" in rtv.inner_text("#calloutRed") and "다음 주자" in rtv.inner_text("#calloutRed"),
              repr(rtv.inner_text("#calloutRed")))
        left = rtv.evaluate("() => Math.round((SK.App.run.relay.red.switchUntil - SK.now()))")
        check("교대 대기 1.5초 이내", 300 <= left <= 1800, str(left))
        rtv.screenshot(path=os.path.join(SHOTS, "smart-kicker-relay-handoff.png"))

        # 교대 중 타격은 점수에 들어가지 않아야 함
        before_cd = rtv.evaluate("() => SK.App.run.relay.red.currentHits")
        rred.evaluate("() => SKSensor.hit()")
        rtv.wait_for_timeout(450)
        check("교대 1.5초 동안 타격 무시", rtv.evaluate("() => SK.App.run.relay.red.currentHits") == before_cd and before_cd == 0,
              str(rtv.evaluate("() => SK.App.run.relay.red.currentHits")))

        # 2번 주자 5개 → 3번 주자 5개 → 홍코너 완주
        rtv.wait_for_timeout(1300)
        for i in range(5):
            rred.evaluate("() => SKSensor.hit()")
            rtv.wait_for_timeout(200)
        rtv.wait_for_timeout(600)
        check("2번 주자 완료 → 3번 주자", rtv.evaluate("() => SK.App.run.relay.red.runner") == 3,
              str(rtv.evaluate("() => SK.App.run.relay.red")))
        rtv.wait_for_timeout(1700)
        for i in range(5):
            rred.evaluate("() => SKSensor.hit()")
            rtv.wait_for_timeout(200)
        check("마지막 주자 완주 → 경기 종료", wait_phase(rtv, "SK.App.run && SK.App.run.phase==='ended'", 10))
        rtv.wait_for_timeout(900)
        rres = db_get2("result") or {}
        check("이어발차기 결과 저장", rres.get("mode") == "relay" and rres.get("winner") == "red", json.dumps(rres, ensure_ascii=False))
        check("완주 기록(초) 기록됨", float(rres.get("elapsed") or 0) > 3, str(rres.get("elapsed")))
        check("완료 주자 3/3 저장", rres.get("redDone") == 3, str(rres.get("redDone")))
        check("승리 배너", "홍코너 승리" in rtv.inner_text("#rbTitle"), rtv.inner_text("#rbTitle"))
        check("결과 요약에 인원·목표·기록", ("3명 × 5개" in rtv.inner_text("#rbSub")) and ("완주 기록" in rtv.inner_text("#rbSub")),
              rtv.inner_text("#rbSub"))
        check("다시 하기 · 메인 버튼", rtv.is_visible("#rbAgain") and rtv.is_visible("#rbHome") and "메인" in rtv.inner_text("#rbHome"))
        check("완주 표시(골인)", "골인" in rtv.inner_text("#calloutRed") or "완주" in rtv.inner_text("#metaRed"),
              repr(rtv.inner_text("#calloutRed")))
        rtv.screenshot(path=os.path.join(SHOTS, "smart-kicker-relay-result.png"))
        check("1280x720 결과 화면 가로 넘침 없음", len(rtv.evaluate(OVERFLOW_JS)["bad"]) == 0)

        # 다시 하기 → 주자·점수 초기화
        rtv.click("#rbAgain")
        rtv.wait_for_timeout(700)
        rreset = rtv.evaluate("() => { const r = SK.App.run; return r && r.mode === 'relay' ? [r.relay.red.runner, r.relay.red.currentHits, r.relay.blue.currentHits] : null; }")
        check("다시 하기 → 1번 주자 · 0개로 초기화", rreset == [1, 0, 0], str(rreset))

        # 퀵바에서 인원/목표 바꾸기 (−/+ 스테퍼)
        for _ in range(2):
            rtv.click('[data-quick="relayTeamStep"][data-v="1"]')
            rtv.wait_for_timeout(120)
        for _ in range(5):
            rtv.click('[data-quick="relayHitsStep"][data-v="1"]')
            rtv.wait_for_timeout(120)
        rtv.wait_for_timeout(300)
        check("퀵바 설정 변경(+2/+5)", rtv.evaluate("() => [SK.App.settings.relayTeamSize, SK.App.settings.relayHits]") == [5, 10],
              str(rtv.evaluate("() => [SK.App.settings.relayTeamSize, SK.App.settings.relayHits]")))
        check("퀵바 설정이 화면에 표시", "5명" in rtv.inner_text(".ctlbar") and "10개" in rtv.inner_text(".ctlbar"),
              rtv.inner_text(".ctlbar"))

        # 메인으로 복귀하면 이어발차기 화면 요소가 사라져야 함
        rtv.click("#topHome")
        rtv.wait_for_timeout(600)
        check("메인 복귀 시 이어발차기 화면 숨김",
              rtv.evaluate("() => document.body.classList.contains('view-home') && !document.body.classList.contains('mode-relay')"))
        check("이어발차기 JS 오류 없음", len(rerrs) == 0, "; ".join(rerrs[:4]))
        check("이어발차기 센서 JS 오류 없음", len(rserrs) == 0, "; ".join(rserrs[:3]))
        db_delete2()
        rsctx.close()
        rctx.close()

        # ---------------------------------------------------------------- 랭킹 (v17: 랭킹 기록 · 학년 · 스포트라이트)
        section("6. 🏆 랭킹 기록 (학년·스포트라이트) · 순위표 보기 (도장코드 9997)")
        db_delete3()
        kctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        ktv = kctx.new_page()
        kerrs = []
        collect_errors(ktv, kerrs)
        ktv.goto(f"{BASE}/smart-kicker/index.html?room={ROOM3}", wait_until="load")
        ktv.wait_for_timeout(2400)

        kcards = ktv.evaluate("() => [...document.querySelectorAll('.mode-card h2')].map(e => e.textContent)")
        check("메인 5번째 카드가 '스피드 랭킹'", kcards[-1] == "스피드 랭킹", str(kcards))
        ktime = ktv.evaluate("() => [...document.querySelectorAll('[data-set=rankingDuration] .opt')].map(b => b.textContent.trim()).join(',')")
        check("랭킹 시간대는 10초·30초·1분만", ktime == "10초,30초,1분", str(ktime))
        check("랭킹 카드는 경기를 시작하지 않음(도전 시작 없음)",
              ktv.evaluate("() => !document.querySelector('[data-start=\"ranking\"]')"))
        check("랭킹 카드에 '🏆 순위표 보기' 버튼", ktv.is_visible("#btnRankView") and "순위표 보기" in ktv.inner_text("#btnRankView"))
        check("랭킹 카드에 '⚡ 랭킹전 하러 가기' 링크", ktv.is_visible("#btnRankChallenge") and "랭킹전" in ktv.inner_text("#btnRankChallenge"))
        check("스피드 카드에는 랭킹 스위치 없음(랭킹은 스피드 랭킹 카드에서)", not ktv.query_selector("#rankToggleCard"))
        klay = ktv.evaluate(OVERFLOW_JS)
        check("1280x720 랭킹 홈 가로 넘침 없음", len(klay["bad"]) == 0 and klay["scrollW"] <= 1280 + 1, json.dumps(klay, ensure_ascii=False))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-rank-home.png"))

        # ⚡ 랭킹전 하러 가기 → 시간대가 10·30·60이 아니면 30초로 맞춤
        ktv.click('[data-set="duration"] .opt[data-v="15"]')
        ktv.click("#btnRankChallenge")
        ktv.wait_for_timeout(900)
        check("랭킹전 하러 가기 → 준비 화면", ktv.evaluate("() => !!SK.App.run && SK.App.run.setup === true"))
        check("15초였어도 랭킹은 30초로 맞춤", ktv.evaluate("() => SK.App.run && SK.App.run.duration") == 30,
              str(ktv.evaluate("() => SK.App.run && SK.App.run.duration")))
        ktv.click("#rsHome")
        ktv.wait_for_timeout(600)
        check("랭킹전이면 스피드 시간대도 3개만 보임",
              ktv.evaluate("() => [...document.querySelectorAll('[data-set=duration] .opt')].filter(b => !b.classList.contains('hidden')).map(b => b.textContent.trim()).join(',')") == "10초,30초,60초",
              ktv.evaluate("() => [...document.querySelectorAll('[data-set=duration] .opt')].filter(b => !b.classList.contains('hidden')).map(b => b.textContent.trim()).join(',')"))
        check("준비 화면에서 메인 복귀", ktv.evaluate("() => document.body.classList.contains('view-home')"))

        ksctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                    is_mobile=True, has_touch=True,
                                    user_agent="Mozilla/5.0 (Linux; Android 13; SM-A135N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36")
        kred = ksctx.new_page()
        kblue = ksctx.new_page()
        kserrs = []
        collect_errors(kred, kserrs)
        collect_errors(kblue, kserrs)
        kred.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room={ROOM3}", wait_until="load")
        kblue.goto(f"{BASE}/smart-kicker/sensor.html?team=blue&room={ROOM3}", wait_until="load")
        kred.wait_for_timeout(800)
        kblue.wait_for_timeout(800)
        kred.click("#goBtn")
        kblue.click("#goBtn")
        kblue.wait_for_timeout(2200)
        check("랭킹 센서 홍코너 연결", bool(db_get3("red/connected")), str(db_get3("red")))
        check("랭킹 센서 청코너 연결", bool(db_get3("blue/connected")), str(db_get3("blue")))

        def kick(n, gap=170):
            for _ in range(n):
                kred.evaluate("() => SKSensor.hit()")
                ktv.wait_for_timeout(gap)

        def kick_blue(n, gap=170):
            for _ in range(n):
                kblue.evaluate("() => SKSensor.hit()")
                ktv.wait_for_timeout(gap)

        # --- 경기 전 준비 화면 (학년·이름)
        ktv.click('[data-set="rankingDuration"] .opt[data-v="10"]')
        ktv.click("#btnRankChallenge")
        ktv.wait_for_timeout(700)
        check("랭킹전 시작 → 준비 화면(카운트다운 아님)",
              ktv.evaluate("() => !!SK.App.run && SK.App.run.setup === true && SK.App.run.phase === 'idle'"))
        check("준비 화면이 보이고 점수판은 숨김",
              ktv.is_visible("#rankSetup") and ktv.evaluate("() => getComputedStyle(document.querySelector('.score-row')).display === 'none'"))
        check("학년 선택지 7개", ktv.evaluate("() => [...document.querySelectorAll('#rsGradeRed option')].map(o => o.value).join(',')") == "유치,1학년,2학년,3학년,4학년,5학년,6·중고",
              ktv.evaluate("() => [...document.querySelectorAll('#rsGradeRed option')].map(o => o.value).join(',')"))
        ktv.select_option("#rsGradeRed", "3학년")
        ktv.fill("#rsNameRed", "김철수")
        ktv.select_option("#rsGradeBlue", "2학년")
        ktv.fill("#rsNameBlue", "이영희")
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-rank-setup.png"))
        ktv.click("#rsStart")
        check("준비 완료 → 카운트다운", wait_phase(ktv, "SK.App.run && !SK.App.run.setup && SK.App.run.phase==='countdown'", 6))
        check("코너에 [학년] 이름 표시", "[3학년] 김철수" in ktv.inner_text("#cornerNameRed") and "[2학년] 이영희" in ktv.inner_text("#cornerNameBlue"),
              ktv.inner_text("#cornerNameRed") + " | " + ktv.inner_text("#cornerNameBlue"))
        check("카운트다운에 코너별 목표 배지", "1등" in ktv.inner_text("#metaRed") and "1등" in ktv.inner_text("#metaBlue"),
              ktv.inner_text("#metaRed") + " | " + ktv.inner_text("#metaBlue"))
        check("랭킹 진행", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='running'", 8))
        check("센서도 스피드 상태", wait_phase(kred, "SKSensor.phase()==='speed'", 6))
        kick(5)
        kick_blue(3)
        ktv.wait_for_timeout(500)
        check("실시간 점수 홍 5 : 청 3", ktv.inner_text("#scoreRed").strip() == "5" and ktv.inner_text("#scoreBlue").strip() == "3")
        check("실시간 순위에 '전체' 표시", "전체" in ktv.inner_text("#metaRed") and "전체" in ktv.inner_text("#metaBlue"),
              ktv.inner_text("#metaRed") + " | " + ktv.inner_text("#metaBlue"))
        check("랭킹 경기 종료", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='ended'", 18))
        ktv.wait_for_timeout(1300)

        # --- 이름이 있으면 바로 자동 저장 + 스포트라이트
        check("이름이 있으면 저장 모달 없이 바로 결과", not ktv.is_visible("#rankNameModal"))
        check("끝나고 스포트라이트 결과가 바로 뜸", ktv.is_visible("#rankBoardModal"))
        board10 = db_get3("rankings/10") or {}
        check("두 코너가 Firebase에 자동 저장됨", len(board10) == 2, json.dumps(board10, ensure_ascii=False))
        check("학년까지 저장됨", sorted(v.get("grade") for v in board10.values()) == ["2학년", "3학년"],
              json.dumps(board10, ensure_ascii=False))
        check("결과창: 두 선수 칸", ktv.evaluate("() => document.querySelectorAll('#rbdPlayers .rbd-player').length") == 2)
        check("결과창: 선수마다 10단위 묶음 목록 1개",
              ktv.evaluate("() => [...document.querySelectorAll('#rbdPlayers .rbd-player')].every(p => p.querySelectorAll('.rbd-band').length === 1)"))
        check("결과창: 1~10등 최대 10줄",
              1 <= ktv.evaluate("() => document.querySelectorAll('#rbdPlayers .rbd-player:first-child .rbd-band .rbd-brow').length") <= 10)
        check("결과창: 블러 없음(선명한 줄)",
              ktv.evaluate("() => [...document.querySelectorAll('#rbdPlayers .rbd-brow')].every(r => getComputedStyle(r).filter === 'none')"))
        check("결과창: 내 등수 줄 강조(👈 나)",
              ktv.evaluate("() => [...document.querySelectorAll('#rbdPlayers .rbd-player')].every(p => !!p.querySelector('.rbd-brow.me') && p.querySelector('.rbd-brow.me').textContent.indexOf('나') >= 0)"))
        check("결과창: 선수마다 전체/학년 탭 2개",
              ktv.evaluate("() => [...document.querySelectorAll('#rbdPlayers .rbd-player')].every(p => p.querySelectorAll('.rbd-tab').length === 2)"))
        namesize = ktv.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#rbdPlayers .rbd-bname')).fontSize)")
        check("결과창: 이름 글씨 큼지막(≥15px @1280x720)", namesize >= 15, str(namesize))
        check("결과창: 상단에 전체·학년 등수 함께 표시",
              "전체" in ktv.inner_text("#rbdPlayers") and "3학년" in ktv.inner_text("#rbdPlayers"),
              ktv.inner_text("#rbdPlayers")[:160])
        check("결과창: 1등 왕관", "👑" in ktv.inner_text("#rbdPlayers"))
        check("결과창: 결과 요약에 전체·학년 순위", "전체" in ktv.inner_text("#rbdSummary") and "3학년" in ktv.inner_text("#rbdSummary"),
              ktv.inner_text("#rbdSummary"))
        klay = ktv.evaluate(MODAL_OVERFLOW_JS)
        check("1280x720 결과창 가로 넘침 없음", len(klay["bad"]) == 0, json.dumps(klay, ensure_ascii=False))
        check("1280x720 결과창이 화면을 크게 씀(410px 초과)",
              ktv.evaluate("() => { const r = document.querySelector('.rank-board-card').getBoundingClientRect(); return r.width; }") > 410,
              str(ktv.evaluate("() => document.querySelector('.rank-board-card').getBoundingClientRect().width")))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-rank-spotlight.png"))

        # --- 학년/전체 탭 전환
        ktv.click('#rbdPlayers .rbd-player:first-child .rbd-tab[data-rbdtab="grade"]')
        ktv.wait_for_timeout(400)
        check("결과창: [3학년 순위] 탭 전환",
              "3학년 순위" in ktv.inner_text("#rbdPlayers .rbd-player:first-child .rbd-bandtitle"),
              ktv.inner_text("#rbdPlayers .rbd-player:first-child .rbd-bandtitle"))
        check("결과창: 탭 바꿔도 내 줄은 강조",
              ktv.evaluate("() => !!document.querySelector('#rbdPlayers .rbd-player:first-child .rbd-brow.me')"))
        ktv.click('#rbdPlayers .rbd-player:first-child .rbd-tab[data-rbdtab="all"]')
        ktv.wait_for_timeout(300)

        # --- 폰(390x844)에서도 결과창이 넘치지 않는지 + 캡처
        ktv.set_viewport_size({"width": 390, "height": 844})
        ktv.wait_for_timeout(600)
        kmob = ktv.evaluate(MODAL_OVERFLOW_JS)
        check("390x844 결과창 가로 넘침 없음", len(kmob["bad"]) == 0, json.dumps(kmob, ensure_ascii=False))
        check("390x844 결과창이 한 화면(92vh) 안",
              ktv.evaluate("() => document.querySelector('.rank-board-card').getBoundingClientRect().height <= innerHeight * 0.93 + 1"))
        ktv.evaluate("() => { const c = document.querySelector('.rank-board-card'); c.scrollTop = 0; const p = document.querySelector('#rbdPlayers'); if (p) p.scrollTop = 0; }")
        ktv.wait_for_timeout(200)
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-rank-spotlight-390.png"))
        ktv.set_viewport_size({"width": 1280, "height": 720})
        ktv.wait_for_timeout(500)

        # --- 다음 도전자 → 이름 비우고 준비 화면
        ktv.click("#rbdNextChallenger")
        ktv.wait_for_timeout(700)
        check("다음 도전자 → 이름 비운 준비 화면",
              ktv.evaluate("() => SK.App.run.setup && document.querySelector('#rsNameRed').value === '' && document.querySelector('#rsNameBlue').value === ''"))
        ktv.fill("#rsNameRed", "박도윤")
        ktv.select_option("#rsGradeRed", "1학년")
        ktv.click("#rsStart")
        check("두 번째 도전 진행", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='running'", 9))
        kick(2)
        kick_blue(4)
        check("두 번째 경기 종료", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='ended'", 18))
        ktv.wait_for_timeout(1200)
        check("이름 없는 청코너만 저장 모달", ktv.is_visible("#rankNameModal"))
        check("이미 저장된 홍코너는 '저장 완료'", "저장 완료" in ktv.inner_text("#rnRankRed"), ktv.inner_text("#rnRankRed"))
        check("청코너 이름 입력 가능", not ktv.is_disabled("#rnNameBlue"))
        ktv.fill("#rnNameBlue", "최하늘")
        ktv.fill("#rnGradeBlue", "6")
        ktv.wait_for_timeout(300)
        check("학년에 6을 치면 6·중고", ktv.evaluate("() => document.querySelector('#rnGradesBlue .rn-grade-pill.on')?.textContent") == "6·중고",
              ktv.evaluate("() => document.querySelector('#rnGradesBlue .rn-grade-pill.on')?.textContent"))
        ktv.click("#rnSave")
        ktv.wait_for_timeout(1200)
        check("저장 후 스포트라이트", ktv.is_visible("#rankBoardModal"))
        board10 = db_get3("rankings/10") or {}
        check("10초 순위표 4명", len(board10) == 4, str(len(board10)))

        # --- 전체 순위표 보기
        ktv.click("#rbdViewBoard")
        ktv.wait_for_timeout(900)
        check("전체 순위표 보기 → 랭킹 보기 화면", ktv.evaluate("() => SK.rank.viewing() && document.body.classList.contains('rank-view')"))
        check("보기 화면은 전체 필터로 열림", ktv.evaluate("() => SK.App.rankGrade === 'all'"))
        check("순위표 시간대 탭 3개", ktv.evaluate("() => [...document.querySelectorAll('#rkTabs .rk-tab')].map(b => b.textContent.trim()).join(',')") == "10초,30초,1분")
        check("학년 필터 8개(전체+7)", ktv.evaluate("() => [...document.querySelectorAll('#rkGrades .rk-grade-chip')].map(b => b.textContent.trim()).join(',')") == "전체,유치,1학년,2학년,3학년,4학년,5학년,6·중고")
        check("순위표에 왕관/메달 표시", "👑" in ktv.inner_text("#rkPodium") or "👑" in ktv.inner_text("#rkList"),
              ktv.inner_text("#rkPodium")[:80])
        check("순위표 줄에 전체+학년 순위 함께 표시",
              "전체" in ktv.inner_text("#rkList") or "학년" in ktv.inner_text("#rkList") or "3학년" in ktv.inner_text("#rkList"),
              ktv.inner_text("#rkList")[:200])
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-ranking-view.png"))
        ktv.click('#rkGrades .rk-grade-chip[data-rkgrade="3학년"]')
        ktv.wait_for_timeout(500)
        check("3학년 필터: 3학년만 1등으로", "김철수" in ktv.inner_text("#rkPodium") and "박도윤" not in ktv.inner_text("#rkPodium"),
              ktv.inner_text("#rkPodium"))
        check("3학년 필터 인원", ktv.inner_text("#rkCount").strip() == "1명", ktv.inner_text("#rkCount"))
        ktv.click('#rkGrades .rk-grade-chip[data-rkgrade="all"]')
        ktv.wait_for_timeout(400)

        # --- 10명씩 페이지 (23명 심기)
        seed = {}
        for i in range(23):
            g = ["유치", "1학년", "2학년", "3학년", "4학년", "5학년", "6·중고"][i % 7]
            seed["seed%02d" % i] = {"name": "학생%d" % (i + 1), "grade": g, "hits": 60 - i, "at": 100 + i}
        db_put3("rankings/30", seed)
        ktv.click('#rkTabs .rk-tab[data-rkdur="30"]')
        ktv.wait_for_timeout(600)
        check("30초 1페이지 범위", ktv.inner_text("#rkPageLabel").strip() == "1~10위", ktv.inner_text("#rkPageLabel"))
        check("1페이지는 10명 창(메달 3 + 그 외 7)", ktv.evaluate("() => document.querySelectorAll('#rkList .rk-row').length") == 7,
              str(ktv.evaluate("() => document.querySelectorAll('#rkList .rk-row').length")))
        ktv.click("#rkNext")
        ktv.wait_for_timeout(500)
        check("2페이지 11~20위", ktv.inner_text("#rkPageLabel").strip() == "11~20위", ktv.inner_text("#rkPageLabel"))
        check("2페이지 10줄", ktv.evaluate("() => document.querySelectorAll('#rkList .rk-row').length") == 10)
        ktv.click("#rkNext")
        ktv.wait_for_timeout(500)
        check("3페이지 21~23위", ktv.inner_text("#rkPageLabel").strip() == "21~23위", ktv.inner_text("#rkPageLabel"))
        check("마지막 페이지에서 다음 잠김", ktv.is_disabled("#rkNext"))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-ranking-page3.png"))
        ktv.click("#rkPrev")
        ktv.wait_for_timeout(400)
        check("이전 10명으로 2페이지", ktv.inner_text("#rkPageLabel").strip() == "11~20위", ktv.inner_text("#rkPageLabel"))
        ktv.click("#rkPrev")
        ktv.wait_for_timeout(400)

        # --- 순위표 글씨 크기 · 1등 금색
        ktv.wait_for_timeout(400)
        rname = ktv.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#rkList .rk-name')).fontSize)")
        check("순위표(목록) 이름 글씨 ≥15px", rname >= 15, str(rname))
        rhits = ktv.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#rkList .rk-hits')).fontSize)")
        check("순위표(목록) 점수 글씨 ≥15px", rhits >= 15, str(rhits))
        cname = ktv.evaluate("() => { const b = document.querySelector('.rk-card.gold .rk-c-names b'); return b ? parseFloat(getComputedStyle(b).fontSize) : 0; }")
        check("순위표 1등 카드 이름 ≥17px", cname >= 17, str(cname))
        gold = ktv.evaluate("() => { const e = document.querySelector('.rk-card.gold'); if (!e) return null; const cs = getComputedStyle(e); return {bc: cs.borderColor, bw: cs.borderWidth, after: getComputedStyle(e, '::after').animationName}; }")
        check("순위표에 금카드가 있음", bool(gold), str(gold))
        grgb = [int(float(x)) for x in re.findall(r"[\d.]+", gold["bc"])][:3] if gold else []
        check("1등 테두리가 밝은 금색(구리·갈색 아님)", len(grgb) == 3 and grgb[0] >= 240 and grgb[1] >= 190 and grgb[2] <= 110, str(grgb))
        check("1등 카드 금색 두께 2px", bool(gold) and gold["bw"].startswith("2"), str(gold["bw"] if gold else None))
        check("1등 카드 금빛 반짝임 효과", bool(gold) and gold["after"] == "goldSweep", str(gold["after"] if gold else None))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-v23-ranking-pc.png"))

        # --- 초기화
        ktv.click("#btnRankReset")
        ktv.wait_for_timeout(400)
        check("초기화 확인창", ktv.is_visible("#rankResetModal"))
        check("현재 시간대(30초)만 지우기", "30초" in ktv.inner_text("#rankResetOne"), ktv.inner_text("#rankResetOne"))
        ktv.click("#rankResetModal [data-close]")
        ktv.wait_for_timeout(300)
        check("취소하면 그대로", db_get3("rankings/30") is not None)
        ktv.click("#btnRankReset")
        ktv.wait_for_timeout(300)
        ktv.click("#rankResetOne")
        ktv.wait_for_timeout(900)
        check("30초 랭킹만 삭제", db_get3("rankings/30") is None)
        check("10초 랭킹은 그대로", len((db_get3("rankings/10") or {})) == 4, str(db_get3("rankings/10")))
        ktv.click("#btnRankReset")
        ktv.wait_for_timeout(300)
        ktv.click("#rankResetAll")
        ktv.wait_for_timeout(900)
        check("모든 시간대 랭킹 삭제", db_get3("rankings") is None)
        ktv.click("#btnRankHomeView")
        ktv.wait_for_timeout(500)
        check("← 메인 모드 선택으로 홈 복귀", ktv.evaluate("() => document.body.classList.contains('view-home') && SK.rank.viewing() === false"))
        check("홈 미리보기도 초기화", "기록 없음" in ktv.inner_text("#mvRank"), ktv.inner_text("#mvRank"))

        # --- 랭킹 OFF(일반 스피드)는 이름 모달·결과창 없이
        if not ktv.evaluate("() => document.body.classList.contains('view-home')"):
            ktv.click("#topHome")
            ktv.wait_for_timeout(500)
        ktv.evaluate("() => { SK.App.settings.rankRecord = false; }")
        ktv.click('[data-set="duration"] .opt[data-v="10"]')
        ktv.click('[data-start="speed"]')
        check("일반 스피드 진입도 대기", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='idle'", 4))
        ktv.click("#btnStart")
        check("일반 스피드 진행", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='running'", 8))
        ktv.keyboard.press("Space")
        check("일반 스피드 종료", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='ended'", 20))
        ktv.wait_for_timeout(900)
        check("랭킹 OFF면 이름 모달·결과창 없음", not ktv.is_visible("#rankNameModal") and not ktv.is_visible("#rankBoardModal"))

        # ---------------------------------------------------------------- v23 결과창 실제 모습(10명 기록 + 우리 반)
        section("7. v23 결과창 10단위 묶음 (기록 20명 + 우리 반)")
        seed10 = {}
        for i in range(20):
            seed10["r10%02d" % i] = {"name": "학생%d" % (i + 1), "grade": ["1학년", "2학년", "3학년", "4학년"][i % 4],
                                     "hits": 30 - i, "at": 10 + i}
        db_put3("rankings/10", seed10)
        if not ktv.evaluate("() => document.body.classList.contains('view-home')"):
            ktv.click("#topHome")
            ktv.wait_for_timeout(600)
        ktv.click('[data-set="rankingDuration"] .opt[data-v="10"]')
        ktv.click("#btnRankChallenge")
        ktv.wait_for_timeout(700)
        ktv.fill("#rsNameRed", "엄재원")
        ktv.select_option("#rsGradeRed", "4학년")
        ktv.fill("#rsNameBlue", "왕희선")
        ktv.select_option("#rsGradeBlue", "3학년")
        ktv.click("#rsStart")
        check("v23: 랭킹전 진행", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='running'", 10))
        ktv.wait_for_timeout(400)
        for _ in range(26):
            kred.evaluate("() => SKSensor.hit()")
            ktv.wait_for_timeout(150)
        for _ in range(6):
            kblue.evaluate("() => SKSensor.hit()")
            ktv.wait_for_timeout(150)
        check("v23: 랭킹 경기 종료", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='ended'", 18))
        ktv.wait_for_timeout(1500)
        check("v23: 결과창이 떠 있음", ktv.is_visible("#rankBoardModal"))
        band_rows = ktv.evaluate("() => document.querySelectorAll('#rbdPlayers .rbd-player:first-child .rbd-band .rbd-brow').length")
        check("v23: 결과창 10줄 나열", band_rows == 10, str(band_rows))
        me_rows = ktv.evaluate("() => document.querySelectorAll('#rbdPlayers .rbd-player:first-child .rbd-band .rbd-brow.me').length")
        check("v23: 결과창 내 줄 1개 강조", me_rows == 1, str(me_rows))
        me_txt = ktv.evaluate("() => (document.querySelector('#rbdPlayers .rbd-player:first-child .rbd-brow.me') || {}).textContent || ''")
        check("v23: 내 줄에 이름·👈 나 표시", "엄재원" in me_txt and "나" in me_txt, me_txt)
        modal_w = ktv.evaluate("() => document.querySelector('.rank-board-card').getBoundingClientRect().width")
        check("v23: 1280x720 결과창 폭 1100px 이상", modal_w >= 1100, str(modal_w))
        ktv.evaluate("() => { const c = document.querySelector('.rank-board-card'); if (c) c.scrollTop = 0; const p = document.querySelector('#rbdPlayers'); if (p) p.scrollTop = 0; }")
        ktv.wait_for_timeout(300)
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-v23-spot-pc.png"))
        ktv.set_viewport_size({"width": 390, "height": 844})
        ktv.wait_for_timeout(700)
        mob = ktv.evaluate(MODAL_OVERFLOW_JS)
        check("v23: 390x844 결과창 가로 넘침 없음", len(mob["bad"]) == 0, json.dumps(mob, ensure_ascii=False))
        ktv.evaluate("() => { const c = document.querySelector('.rank-board-card'); if (c) c.scrollTop = 0; const p = document.querySelector('#rbdPlayers'); if (p) p.scrollTop = 0; }")
        ktv.wait_for_timeout(250)
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-v23-spot-mobile.png"))
        ktv.set_viewport_size({"width": 1280, "height": 720})
        ktv.wait_for_timeout(400)
        ktv.click("#rbdClose")
        ktv.wait_for_timeout(300)
        ktv.click("#topHome")
        ktv.wait_for_timeout(400)

        # 390 화면에서도 순위표 한 화면
        pctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                   is_mobile=True, has_touch=True)
        pp = pctx.new_page()
        perrs = []
        collect_errors(pp, perrs)
        pp.goto(f"{BASE}/smart-kicker/index.html?room={ROOM3}", wait_until="load")
        pp.wait_for_timeout(1600)
        pp.evaluate("() => SK.rank.openView()")
        pp.wait_for_timeout(700)
        data = pp.evaluate(OVERFLOW_JS)
        check("순위표 390x844 가로 넘침 없음", len(data["bad"]) == 0 and data["scrollW"] <= 391, json.dumps(data, ensure_ascii=False))
        check("순위표 390x844 한 화면", pp.evaluate("() => document.documentElement.scrollHeight <= innerHeight + 1"))
        pp.screenshot(path=os.path.join(SHOTS, "smart-kicker-ranking-view-390.png"))
        pctx.close()

        check("랭킹 JS 오류 없음", len(kerrs) == 0, "; ".join(kerrs[:4]))
        check("랭킹 센서 JS 오류 없음", len(kserrs) == 0, "; ".join(kserrs[:3]))
        ksctx.close()
        kctx.close()
        db_delete3()

        browser.close()

    db_delete()
    db_delete2()
    db_delete3()

    section("결과 요약")
    total = len(results)
    bad = [r for r in results if not r[1]]
    for name, okk, detail in results:
        if not okk:
            print("  실패:", name, "|", detail)
    print(f"\n  {total - len(bad)}/{total} 통과")
    if bad:
        print("  ❌ 실패가 있습니다.")
        sys.exit(1)
    print("  ✅ 전부 통과")
    print("  캡처:", SHOTS)


if __name__ == "__main__":
    main()
