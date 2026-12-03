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

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WS, **kw)


def serve():
    class Srv(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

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
        browser = p.chromium.launch(args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])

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

        # --- 연타 배틀 (10초) : 5:5 동점 만들기
        titles = tv.evaluate("() => [...document.querySelectorAll('.mode-card h2')].map(e => e.textContent)")
        check("메인 화면에 5개 모드 카드", titles == ["스피드 발차기 대결", "반응속도 대결", "타임어택 시간 맞추기", "팀 이어발차기", "스피드 랭킹"], str(titles))
        tv.click('[data-set="duration"] .opt[data-v="10"]')
        tv.click('[data-start="speed"]')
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

        # ---------------------------------------------------------------- 스피드 랭킹
        section("6. 🏆 스피드 랭킹 (도장코드 9997)")
        db_delete3()
        kctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        ktv = kctx.new_page()
        kerrs = []
        collect_errors(ktv, kerrs)
        ktv.goto(f"{BASE}/smart-kicker/index.html?room={ROOM3}", wait_until="load")
        ktv.wait_for_timeout(2400)

        kcards = ktv.evaluate("() => [...document.querySelectorAll('.mode-card h2')].map(e => e.textContent)")
        check("메인 5번째 카드가 '스피드 랭킹'", kcards[-1] == "스피드 랭킹", str(kcards))
        check("랭킹 카드에 시간대·미트 선택 있음",
              ktv.evaluate("() => !!document.querySelector('[data-set=rankingDuration]') && !!document.querySelector('[data-set=rankingCorner]')"))
        ktime = ktv.evaluate("() => [...document.querySelectorAll('[data-set=rankingDuration] .opt')].map(b => b.textContent.trim()).join(',')")
        stime = ktv.evaluate("() => [...document.querySelectorAll('[data-set=duration] .opt')].map(b => b.textContent.trim()).join(',')")
        check("랭킹 시간대 라벨 = 10·15·20·30·45·60·1분30초", ktime == "10초,15초,20초,30초,45초,60초,1분30초", str(ktime))
        check("랭킹 시간대가 스피드 발차기와 똑같음", ktime == stime, f"랭킹 {ktime} / 스피드 {stime}")
        check("랭킹 카드에 '🏆 랭킹 보기' 버튼",
              ktv.is_visible("#btnRankView") and "랭킹 보기" in ktv.inner_text("#btnRankView"),
              ktv.inner_text("#btnRankView") if ktv.is_visible("#btnRankView") else "버튼 없음")
        klay = ktv.evaluate(OVERFLOW_JS)
        check("1280x720 랭킹 홈 가로 넘침 없음", len(klay["bad"]) == 0 and klay["scrollW"] <= 1280 + 1, json.dumps(klay, ensure_ascii=False))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-rank-home.png"))

        ksctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                    is_mobile=True, has_touch=True,
                                    user_agent="Mozilla/5.0 (Linux; Android 13; SM-A135N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36")
        kred = ksctx.new_page()
        kserrs = []
        collect_errors(kred, kserrs)
        kred.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room={ROOM3}", wait_until="load")
        kred.wait_for_timeout(800)
        kred.click("#goBtn")
        kred.wait_for_timeout(2200)
        check("랭킹 센서 홍코너 연결", bool(db_get3("red/connected")), str(db_get3("red")))

        def kick(n, gap=200):
            for _ in range(n):
                kred.evaluate("() => SKSensor.hit()")
                ktv.wait_for_timeout(gap)

        def rank_rows(page):
            return page.evaluate("() => [...document.querySelectorAll('#rkList .rk-row')].map(r => [r.className, r.innerText.replace(/\\n/g, '|')])")

        def save_name(page, name):
            page.wait_for_timeout(600)
            check("이름 입력창 열림", page.is_visible("#rankNameModal"), page.inner_text("#rnRankLine"))
            page.fill("#rnName", name)
            page.click("#rnSave")
            page.wait_for_timeout(900)

        # --- 10초 보드: 1등 → 공동 1등 → 3등
        ktv.click('[data-set="rankingDuration"] .opt[data-v="10"]')
        ktv.click('[data-start="ranking"]')
        check("랭킹 시작 → 카운트다운", wait_phase(ktv, "SK.App.run && SK.App.run.mode==='ranking' && SK.App.run.phase==='countdown'", 6))
        check("설정값 반영(10초·홍코너)", ktv.evaluate("() => [SK.App.run.rankingDuration, SK.App.run.rankingCorner]") == [10, "red"],
              str(ktv.evaluate("() => [SK.App.run.rankingDuration, SK.App.run.rankingCorner]")))
        check("랭킹 진행", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='running'", 8))
        check("센서도 랭킹 상태", wait_phase(kred, "SKSensor.phase()==='ranking'", 6), kred.evaluate("() => SKSensor.phase()"))
        ktv.wait_for_timeout(300)
        check("첫 발차기 전 빈 안내", "아직 기록이 없어요" in ktv.inner_text("#rkList"), ktv.inner_text("#rkList"))
        check("랭킹 시간대 제목", "10초" in ktv.inner_text("#rkDur"), ktv.inner_text("#rkDur"))

        kick(5)
        ktv.wait_for_timeout(500)
        check("실시간 점수 5", ktv.inner_text("#scoreRed").strip() == "5", ktv.inner_text("#scoreRed"))
        check("실시간 1등 표시", "1등" in ktv.inner_text("#rankLive"), ktv.inner_text("#rankLive"))
        check("순위표에 '도전 중' 줄", "도전 중" in ktv.inner_text("#rkList"), ktv.inner_text("#rkList"))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-rank-live.png"))
        check("랭킹 경기 종료", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='ended'", 15))
        save_name(ktv, "김지훈")
        rows = rank_rows(ktv)
        check("1등 금메달 줄", any("gold" in r[0] and "김지훈" in r[1] and "1등" in r[1] for r in rows), str(rows))
        check("결과 제목 1등", "1등" in ktv.inner_text("#rbTitle"), ktv.inner_text("#rbTitle"))
        check("10초 보드에 저장됨", bool(db_get3("rankings/10")), str(db_get3("rankings/10")))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-rank-gold.png"))

        ktv.click("#rbAgain")
        check("다시 도전 진행", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='running'", 9))
        kick(5)
        ktv.wait_for_timeout(400)
        check("실시간 공동 1등 예상", "공동 1등" in ktv.inner_text("#rankLive"), ktv.inner_text("#rankLive"))
        check("두 번째 도전 종료", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='ended'", 15))
        save_name(ktv, "이서준")
        rows = rank_rows(ktv)
        check("공동 1등 두 명 모두 금메달",
              sum(1 for r in rows if "gold" in r[0]) == 2 and all("공동 1등" in r[1] for r in rows if "gold" in r[0]), str(rows))
        check("공동 1등이면 은메달 없음", not any("silver" in r[0] for r in rows), str(rows))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-rank-tie.png"))

        ktv.click("#rbAgain")
        check("세 번째 도전 진행", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='running'", 9))
        kick(3, 220)
        ktv.wait_for_timeout(300)
        check("실시간 3등 예상", "3등" in ktv.inner_text("#rankLive"), ktv.inner_text("#rankLive"))
        check("세 번째 도전 종료", wait_phase(ktv, "SK.App.run && SK.App.run.phase==='ended'", 15))
        save_name(ktv, "박도윤")
        rows = rank_rows(ktv)
        check("3등은 동메달", any("bronze" in r[0] and "3등" in r[1] for r in rows), str(rows))
        check("동점 1등 뒤에도 은메달 없음", not any("silver" in r[0] for r in rows), str(rows))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-rank-bronze.png"))

        # --- 시간대별로 순위표가 따로
        check("10초 보드는 3명", len((db_get3("rankings/10") or {})) == 3, str(db_get3("rankings/10")))
        check("30초 보드는 비어 있음", db_get3("rankings/30") is None, str(db_get3("rankings/30")))
        db_put3("rankings/30", {"seed1": {"name": "서연", "hits": 9, "at": 1}})
        ktv.click("#topHome")
        ktv.wait_for_timeout(600)
        ktv.click('[data-set="rankingDuration"] .opt[data-v="30"]')
        ktv.wait_for_timeout(500)
        check("홈 30초 보드는 서연", "서연" in ktv.inner_text("#mvRank"), ktv.inner_text("#mvRank"))
        ktv.click('[data-set="rankingDuration"] .opt[data-v="10"]')
        ktv.wait_for_timeout(500)
        check("홈 10초 보드는 김지훈", "김지훈" in ktv.inner_text("#mvRank"), ktv.inner_text("#mvRank"))

        # --- 랭킹 보기: 경기를 시작하지 않고 순위표만
        ktv.click("#btnRankView")
        ktv.wait_for_timeout(800)
        check("랭킹 보기: 경기가 시작되지 않음",
              ktv.evaluate("() => SK.App.run === null && SK.rank.viewing() === true"),
              str(ktv.evaluate("() => [SK.App.run, SK.rank.viewing()]")))
        check("랭킹 보기: 경기장에 순위표가 크게 뜸",
              ktv.evaluate("() => document.body.classList.contains('rank-view') && document.body.classList.contains('mode-ranking') && document.body.classList.contains('view-arena')"))
        check("랭킹 보기: 10초 순위표에 김지훈 1등",
              "김지훈" in ktv.inner_text("#rkList") and "1등" in ktv.inner_text("#rkList"), ktv.inner_text("#rkList"))
        check("랭킹 보기: 시간대 탭 7개",
              ktv.evaluate("() => [...document.querySelectorAll('#rkTabs .rk-tab')].map(b => b.textContent.trim()).join(',')") == "10초,15초,20초,30초,45초,60초,1분30초",
              ktv.evaluate("() => [...document.querySelectorAll('#rkTabs .rk-tab')].map(b => b.textContent.trim()).join(',')"))
        check("랭킹 보기: 지금 10초 탭이 선택됨",
              ktv.evaluate("() => (document.querySelector('#rkTabs .rk-tab.on') || {}).textContent || ''").strip() == "10초",
              ktv.evaluate("() => (document.querySelector('#rkTabs .rk-tab.on') || {}).textContent || ''"))
        check("랭킹 보기: 1등 미리보기", ktv.inner_text("#scoreRed").strip() != "—", ktv.inner_text("#scoreRed"))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-ranking-view.png"))
        ktv.click('#rkTabs .rk-tab[data-rkdur="30"]')
        ktv.wait_for_timeout(600)
        check("랭킹 보기: 30초 탭으로 전환", "30초" in ktv.inner_text("#rkDur"), ktv.inner_text("#rkDur"))
        check("랭킹 보기: 30초 순위표에는 서연만",
              "서연" in ktv.inner_text("#rkList") and "김지훈" not in ktv.inner_text("#rkList"), ktv.inner_text("#rkList"))
        check("랭킹 보기: 탭을 바꿔도 경기는 시작되지 않음", ktv.evaluate("() => SK.App.run === null"))
        ktv.click('#rkTabs .rk-tab[data-rkdur="20"]')
        ktv.wait_for_timeout(500)
        check("랭킹 보기: 20초 탭 (빈 판)", "20초" in ktv.inner_text("#rkDur") and "아직 기록이 없어요" in ktv.inner_text("#rkList"),
              ktv.inner_text("#rkDur") + " / " + ktv.inner_text("#rkList"))
        ktv.click('#rkTabs .rk-tab[data-rkdur="30"]')
        ktv.wait_for_timeout(500)
        ktv.click("#btnRankGo")
        check("랭킹 보기에서 '도전 시작' → 30초 도전",
              wait_phase(ktv, "SK.App.run && SK.App.run.mode==='ranking' && SK.App.run.rankingDuration===30", 8))
        check("도전 시작하면 보기 화면이 풀림", ktv.evaluate("() => !document.body.classList.contains('rank-view')"))
        ktv.click("#btnStop")
        ktv.wait_for_timeout(700)
        check("보기·경기 종료 후 메인으로",
              ktv.evaluate("() => document.body.classList.contains('view-home') && SK.rank.viewing() === false && SK.App.run === null"))

        ktv.click('[data-set="rankingDuration"] .opt[data-v="30"]')
        ktv.wait_for_timeout(500)
        ktv.click('[data-start="ranking"]')
        ktv.wait_for_timeout(700)
        check("30초 랭킹 판 제목", "30초" in ktv.inner_text("#rkDur"), ktv.inner_text("#rkDur"))
        check("30초 판에는 서연만", "서연" in ktv.inner_text("#rkList") and "김지훈" not in ktv.inner_text("#rkList"), ktv.inner_text("#rkList"))

        # --- 초기화(확인 단계)
        ktv.click("#btnRankReset")
        ktv.wait_for_timeout(400)
        check("초기화 확인창 열림", ktv.is_visible("#rankResetModal"))
        check("현재 시간대(30초)만 지우기 버튼", "30초" in ktv.inner_text("#rankResetOne"), ktv.inner_text("#rankResetOne"))
        check("확인 전에는 지워지지 않음", db_get3("rankings/30") is not None, str(db_get3("rankings/30")))
        ktv.screenshot(path=os.path.join(SHOTS, "smart-kicker-rank-reset.png"))
        ktv.click("#rankResetModal [data-close]")
        ktv.wait_for_timeout(400)
        check("취소하면 그대로", db_get3("rankings/30") is not None and db_get3("rankings/10") is not None)
        ktv.click("#btnRankReset")
        ktv.wait_for_timeout(300)
        ktv.click("#rankResetOne")
        ktv.wait_for_timeout(900)
        check("30초 랭킹만 삭제", db_get3("rankings/30") is None, str(db_get3("rankings/30")))
        check("10초 랭킹은 그대로", len((db_get3("rankings/10") or {})) == 3, str(db_get3("rankings/10")))
        check("삭제 후 빈 순위표", "아직 기록이 없어요" in ktv.inner_text("#rkList"), ktv.inner_text("#rkList"))
        ktv.click("#btnRankReset")
        ktv.wait_for_timeout(300)
        ktv.click("#rankResetAll")
        ktv.wait_for_timeout(900)
        check("모든 시간대 랭킹 삭제", db_get3("rankings") is None, str(db_get3("rankings")))
        ktv.click("#topHome")
        ktv.wait_for_timeout(500)
        check("홈 미리보기도 초기화", "기록 없음" in ktv.inner_text("#mvRank"), ktv.inner_text("#mvRank"))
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
