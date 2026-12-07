#!/usr/bin/env python3
"""SMART KICKER v89 — 🎻 베토벤 바이러스 완급 개편 차트 + 2줄 양발(좌우) 혼합 패턴
--------------------------------------------------------------------------------
A. 문법(esprima) · 버전(Patch 1.0.89 · ?v=89 · sw.js smartkick-v89) · 에셋
B. 구현 확인
   B1. core.js RHYTHM_LANE_PATTERN[2] = 16박자 혼합 무늬 (첫 노트는 오른발 1 유지)
   B2. rhythm-maker.html 미리보기도 같은 무늬 (PV_LANE_PATTERN · i % PV.lanes 하드코딩 없음)
   B3. RHYTHM_BEETHOVEN_EASY/NORMAL/HARD = tmp/6songs/beethoven_v2.json 그대로 (64 · 99 · 131)
   B4. index.html 곡 버튼 안내 64·99·131
C. 게임 규칙 단위 테스트 (tests/index.html)
D. 전광판 데스크톱(1366×768) — **도장코드 test_v89(정규화 0089) 전용 방**에서만 확인
   D0. 도장코드가 0000 이 아님(0089) — 실사용 방 보호
   D1. 베토벤 곡 선택 — 초급 64 · 중간 99 · 어려움 131 박자
   D2. ▶ 중간(2줄) 시작 — 99박자 · 첫 4.86초 · 마지막 77.23초
   D3. 실제 렌더링된 2줄 노트 — 16박자 무늬 그대로(1,1 · 0,0 · 1,1,1 · 0,0,0 연속 같은 발) · 넘침 0
   D4. ▶ 어려움(3줄) 시작 — 131박자 · 마지막 77.62초
   D5. 가로 넘침 0 · JS 오류 0 · 캡처(downloads/smart-kicker-v89-beethoven.png)
E. 폰(390×844) — 베토벤 박자 수 · 넘침 0

⚠️ 이 테스트는 절대 도장코드 0000 방에 붙지 않습니다: 주소에 ?room=test_v89 을 붙이고
   (앱의 4자리 정규화로 0089 방), 시작 전에 방 코드를 확인합니다. 리셋 버튼은 누르지 않습니다.

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v89-beethoven.py
"""
import http.server
import json
import os
import re
import socketserver
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8889
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v89-beethoven.png")
SHOT_SELECT = os.path.join(SHOTS, "smart-kicker-v89-beethoven-select.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v89-beethoven-mobile.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
TEST_ROOM_PARAM = "test_v89"
TEST_ROOM_CODE = "0089"          # 4자리 정규화 결과 (test_v89 → 89 → 0089)
BEETHOVEN_JSON = os.path.join(WS, "tmp", "6songs", "beethoven_v2.json")
PATTERN = [1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1, 0, 0, 0, 1, 0]
COUNTS = [64, 99, 131]
LAST = [77233, 77233, 77622]

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 74 + "\n" + t + "\n" + "=" * 74)


class Limited:
    """Range 응답용 파일 리더 (브라우저가 mp3 를 seek 할 수 있게 — GitHub Pages 와 같은 동작)"""

    def __init__(self, f, n):
        self.f, self.n = f, n

    def read(self, amt=-1):
        if self.n <= 0:
            return b""
        if amt is None or amt < 0:
            amt = self.n
        data = self.f.read(min(amt, self.n))
        self.n -= len(data)
        return data

    def close(self):
        self.f.close()


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WS, **kw)

    def send_head(self):
        path = self.translate_path(self.path)
        if not os.path.isfile(path):
            return super().send_head()
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", "").strip())
        if not m:
            return super().send_head()
        size = os.path.getsize(path)
        start = int(m.group(1)) if m.group(1) else 0
        end = int(m.group(2)) if m.group(2) else size - 1
        end = min(end, size - 1)
        if start > end or start >= size:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        return Limited(f, end - start + 1)


class Srv(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve():
    srv = Srv(("127.0.0.1", PORT), QuietHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


def js_array(core, name):
    m = re.search(r"var %s = \[(.*?)\];" % name, core, re.S)
    if not m:
        return None
    body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    return [int(x) for x in re.findall(r"-?\d+", body)]


# ------------------------------------------------------------------ A
def syntax_check():
    section("A. 문법 · 버전 · 서비스워커 · 에셋")
    for name in ("index.html", "sensor.html", "rhythm-maker.html"):
        html = read(name)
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
            esprima.parseScript(read(f))
            check(f"{f} 문법 통과", True)
        except Exception as e:
            check(f"{f} 문법 통과", False, str(e))

    sw, idx, sen, mk = read("sw.js"), read("index.html"), read("sensor.html"), read("rhythm-maker.html")
    check("sw.js CACHE = smartkick-v89", "'smartkick-v89'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=89", all(f"./js/{n}.js?v=89" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.89", "Patch 1.0.89" in idx)
    check("index.html js ?v=89", all(f"js/{n}.js?v=89" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.89", "Patch 1.0.89" in sen)
    check("sensor.html js ?v=89", "js/core.js?v=89" in sen and "js/sensor-core.js?v=89" in sen)
    check("rhythm-maker.html owner-gate ?v=89", "js/owner-gate.js?v=89" in mk)
    check("v88 표기 남음 없음", not any("?v=88" in t or "Patch 1.0.88" in t or "smartkick-v88" in t
                                        for t in (idx, sen, mk, sw)))
    check("sw.js 에 베토벤 음원·표지", "./audio/beethoven-80s.mp3" in sw and "./art/album-beethoven.png" in sw)


# ------------------------------------------------------------------ B
def implementation_check():
    section("B. 구현 확인 — 2줄 혼합 무늬 · 베토벤 완급 개편 차트")
    core, idx, mk = read("js/core.js"), read("index.html"), read("rhythm-maker.html")
    want = json.load(open(BEETHOVEN_JSON, encoding="utf-8"))

    # B1. core.js 2줄 무늬
    m = re.search(r"RHYTHM_LANE_PATTERN = \{(.*?)\};", core, re.S)
    body = m.group(1) if m else ""
    m2 = re.search(r"\b2:\s*\[([0-9,\s]+)\]", body)
    got = [int(x) for x in re.findall(r"\d+", m2.group(1))] if m2 else None
    print("   · RHYTHM_LANE_PATTERN[2] = " + str(got))
    check("core.js 2줄 무늬 = 16박자 혼합 패턴", got == PATTERN, str(got))
    check("core.js 2줄 첫 노트는 오른발(1) — v74 조건 유지", got and got[0] == 1, str(got and got[0]))
    check("core.js 1줄·3줄 무늬는 그대로", "1: [0]" in body and "3: [0, 1, 2, 1]" in body, body.strip()[:120])
    runs = []
    i = 0
    while i < len(PATTERN):
        j = i
        while j + 1 < len(PATTERN) and PATTERN[j + 1] == PATTERN[i]:
            j += 1
        runs.append(f"{PATTERN[i]}x{j - i + 1}")
        i = j + 1
    print("   · 무늬 연속 구간: " + ",".join(runs))
    check("2줄 무늬에 1x2·0x2·1x3·0x3 이 모두 있음",
          all(k in runs for k in ("1x2", "0x2", "1x3", "0x3")), ",".join(runs))

    # B2. rhythm-maker 미리보기
    m = re.search(r"PV_LANE_PATTERN = \{(.*?)\};", mk, re.S)
    bm = m.group(1) if m else ""
    m2 = re.search(r"\b2:\s*\[([0-9,\s]+)\]", bm)
    gotm = [int(x) for x in re.findall(r"\d+", m2.group(1))] if m2 else None
    check("rhythm-maker 2줄 무늬도 같은 16박자", gotm == PATTERN, str(gotm))
    pvlan = re.search(r"function pvLane\(i\)\s*\{(.*?)\n  \}", mk, re.S)
    check("rhythm-maker pvLane 이 공용 무늬를 씀 (i % PV.lanes 하드코딩 없음)",
          bool(pvlan) and "pvPattern(" in pvlan.group(1) and "% PV.lanes" not in pvlan.group(1),
          (pvlan.group(1)[:160] if pvlan else "없음"))

    # B3. 베토벤 차트
    for diff, js in (("easy", "EASY"), ("normal", "NORMAL"), ("hard", "HARD")):
        a = js_array(core, "RHYTHM_BEETHOVEN_%s" % js)
        check(f"RHYTHM_BEETHOVEN_{js} = beethoven_v2 {diff} (한 값도 다르지 않음)",
              a == want[diff], f"got {len(a or [])} / want {len(want[diff])}")
    check("베토벤 박자 수 64 · 99 · 131",
          [len(want[k]) for k in ("easy", "normal", "hard")] == COUNTS,
          str([len(want[k]) for k in ("easy", "normal", "hard")]))
    m = re.search(r"\{ id: 'beethoven',(.*?)\},\n", core, re.S)
    track = m.group(1) if m else ""
    check("RHYTHM_TRACKS 베토벤이 easy/normal/hard 차트를 모두 연결",
          "easy: RHYTHM_BEETHOVEN_EASY" in track and "normal: RHYTHM_BEETHOVEN_NORMAL" in track
          and "hard: RHYTHM_BEETHOVEN_HARD" in track, track[:200])
    check("index.html 곡 버튼 안내 = 초급 64·중간 99·어려움 131",
          "초급 64·중간 99·어려움 131 박자" in idx)
    check("도움말에 새 2연타·3연타 안내", "2연타·3연타" in idx)


# ------------------------------------------------------------------ helpers
def open_page(browser, w=1366, h=768, mobile=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(
        "try{localStorage.setItem('sk_owner_gate_v2','%s');"
        "localStorage.removeItem('sk_settings_v1');"
        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, TEST_ROOM_CODE))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"{BASE}/smart-kicker/index.html?room={TEST_ROOM_PARAM}", wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=20000)
    return ctx, page, errs


def no_overflow(page):
    return page.evaluate("""() => {
        const d = document.documentElement;
        return { sw: d.scrollWidth, cw: d.clientWidth,
                 wide: Array.from(document.querySelectorAll('body *')).filter(el => {
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.right > d.clientWidth + 1.5;
                 }).slice(0, 4).map(el => el.id || el.className || el.tagName) };
    }""")


def open_select(page, track=None, lanes=None):
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(120)
    page.evaluate("() => SK.rhythm.start({ select: true })")
    page.wait_for_timeout(150)
    if track:
        page.evaluate("(id) => SK.rhythm.select.pick(id)", track)
        page.wait_for_timeout(120)
    if lanes:
        page.evaluate("(n) => SK.rhythm.select.lanes(n)", lanes)
        page.wait_for_timeout(120)


def rendered_notes(page):
    return page.evaluate("""() => {
        const hosts = ['#rhythmNotesRed', '#rhythmNotesBlue'].map(s => document.querySelector(s));
        const best = hosts.filter(Boolean).map(h => [...h.querySelectorAll('.rc-note')])
                          .sort((a, b) => b.length - a.length)[0] || [];
        return best.map(e => ({ lane: Number(e.dataset.lane), left: parseFloat(e.style.left),
                                w: parseFloat(e.style.width), shown: e.style.display !== 'none' }));
    }""")


# ------------------------------------------------------------------ D
def desktop(browser):
    section("D. 전광판 데스크톱(1366×768) — 베토벤 완급 개편 · 2줄 혼합 패턴")
    ctx, page, errs = open_page(browser)

    room = page.evaluate("() => SK.App.settings.roomCode")
    print(f"   · 접속 방: {room} (주소 ?room={TEST_ROOM_PARAM})")
    check("D0 테스트 방 0089 로 접속 (0000 아님)", room == TEST_ROOM_CODE, str(room))
    check("D0 화면 도장코드도 0089",
          page.evaluate("() => (document.querySelector('#roomText')||{}).textContent") == TEST_ROOM_CODE,
          page.evaluate("() => (document.querySelector('#roomText')||{}).textContent"))

    # ---- D1. 곡 선택 — 난이도별 박자 수
    open_select(page, "beethoven", 1)
    for lanes, kr, n in ((1, "초급(쉬움)", 64), (2, "중간", 99), (3, "어려움", 131)):
        page.evaluate("(n) => SK.rhythm.select.lanes(n)", lanes)
        page.wait_for_timeout(120)
        st = page.evaluate("() => SK.rhythm.select.state()")
        if lanes == 1:
            print("   · 곡 선택: " + json.dumps({k: st[k] for k in ("song", "meta", "noteCount", "stars")},
                                                 ensure_ascii=False))
        check(f"D1 베토벤 {kr} 박자 {n}개", st["noteCount"] == n and f"박자 {n}개" in st["meta"],
              f'{st["noteCount"]} / {st["meta"]}')
        check(f"D1 베토벤 {kr} 별점 1~5", 1 <= st["stars"] <= 5, str(st["stars"]))
    page.screenshot(path=SHOT_SELECT)
    check("D1 곡 선택 화면 캡처 저장", os.path.exists(SHOT_SELECT), SHOT_SELECT)

    # ---- D2. 중간(2줄) 시작
    page.evaluate("() => SK.rhythm.select.lanes(2)")
    page.wait_for_timeout(120)
    page.click("#rselStart")
    page.wait_for_timeout(350)
    check("D2 게임 시작하면 곡 선택 닫힘", page.evaluate("() => SK.rhythm.select.showing()") is False)
    rn = page.evaluate("() => SK.rhythm.state()")
    check("D2 경기 곡 = beethoven · 99박자 · 중간(2줄)",
          rn and rn["track"] == "beethoven" and rn["notes"] == 99 and rn["diffLanes"] == 2,
          json.dumps({k: rn[k] for k in ("track", "notes", "diffLanes")}, ensure_ascii=False) if rn else "None")
    page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=15000)
    page.wait_for_function("() => (SK.rhythm.state()||{}).songMs >= 5200", timeout=25000)
    page.wait_for_timeout(250)
    chart = page.evaluate("() => SK.rhythm.chart()")
    check("D2 차트 첫 노트 4.86초 · 마지막 77.23초",
          chart["notes"][0] == 4859 and chart["notes"][-1] == 77233,
          f'{chart["notes"][0]} / {chart["notes"][-1]}')

    # ---- D3. 실제 렌더링된 2줄 노트
    notes = rendered_notes(page)
    lanes = [n["lane"] for n in notes]
    lefts = [round(n["left"], 1) for n in notes]
    print(f"   · 렌더링 노트 {len(notes)}개 · 첫 16줄 {lanes[:16]}")
    print(f"   · 첫 6개 left% {lefts[:6]} · 보이는 노트 {sum(1 for n in notes if n['shown'])}개")
    check("D3 화면에 노트 99개가 그려짐", len(notes) == 99, str(len(notes)))
    check("D3 첫 16개 줄 = 16박자 혼합 무늬", lanes[:16] == PATTERN, str(lanes[:16]))
    check("D3 노트 줄은 0(왼)·1(오른) 둘뿐", set(lanes) <= {0, 1}, str(sorted(set(lanes))))
    check("D3 오른쪽 줄 left 56% · 왼쪽 줄 left 6%",
          all(abs(l - (56 if n["lane"] == 1 else 6)) < 0.6 for n, l in zip(notes, lefts)),
          str([(n["lane"], l) for n, l in list(zip(notes, lefts))[:6]]))
    check("D3 노트 폭 38% · 판 안에서 넘치지 않음",
          all(abs(n["w"] - 38) < 0.6 for n in notes) and all(0 <= n["left"] and n["left"] + n["w"] <= 100 for n in notes),
          str(lefts[:6]))
    # 연속 같은 발 — 실제로 그려진 노트에서
    def run_at(idx, k):
        return lanes[idx:idx + k] == [lanes[idx]] * k and (idx + k >= len(lanes) or lanes[idx + k] != lanes[idx])
    check("D3 렌더링에 오른발 2연타(1,1)가 있음", lanes[2:4] == [1, 1], str(lanes[2:4]))
    check("D3 렌더링에 왼발 2연타(0,0)가 있음", lanes[4:6] == [0, 0], str(lanes[4:6]))
    check("D3 렌더링에 오른발 3연타(1,1,1)가 있음", lanes[8:11] == [1, 1, 1], str(lanes[8:11]))
    check("D3 렌더링에 왼발 3연타(0,0,0)가 있음", lanes[11:14] == [0, 0, 0], str(lanes[11:14]))
    check("D3 2연타 두 노트가 같은 자리(같은 left)",
          abs(lefts[2] - lefts[3]) < 0.01 and abs(lefts[4] - lefts[5]) < 0.01
          and abs(lefts[8] - lefts[9]) < 0.01 and abs(lefts[9] - lefts[10]) < 0.01
          and abs(lefts[11] - lefts[12]) < 0.01 and abs(lefts[12] - lefts[13]) < 0.01,
          str(lefts[2:14]))
    check("D3 같은 무늬가 16박자마다 반복 (32번 노트도 오른발)",
          len(lanes) > 32 and lanes[32] == lanes[0] and lanes[16:32] == PATTERN,
          str(lanes[16:33]))

    # 캡처 — 14.2초: 왼발 1개(14587) + 오른발 3연타(14976·15754·16532)가 한 화면에
    page.wait_for_function("() => (SK.rhythm.state()||{}).songMs >= 14200", timeout=20000)
    page.wait_for_timeout(150)
    vis = page.evaluate("""() => {
        const hosts = ['#rhythmNotesRed', '#rhythmNotesBlue'].map(s => document.querySelector(s));
        const best = hosts.filter(Boolean).map(h => [...h.querySelectorAll('.rc-note')])
                          .sort((a, b) => b.length - a.length)[0] || [];
        return best.filter(e => e.style.display !== 'none').map(e => ({ lane: Number(e.dataset.lane),
          top: Math.round(parseFloat(e.style.top) || 0) }));
    }""")
    print("   · 캡처 시점 보이는 노트: " + json.dumps(vis, ensure_ascii=False) + " / songMs="
          + str(page.evaluate("() => (SK.rhythm.state()||{}).songMs")))
    check("D3 캡처 순간에 양발 노트가 함께 떨어지고 있음",
          len(vis) >= 3 and 0 in [n["lane"] for n in vis] and 1 in [n["lane"] for n in vis],
          json.dumps(vis, ensure_ascii=False))
    page.screenshot(path=SHOT)
    check("D3 게임 화면 캡처 저장", os.path.exists(SHOT), SHOT)

    # ---- D4. 어려움(3줄) · 초급(1줄)
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(200)
    for lanes, n, last in ((3, 131, 77622), (1, 64, 77233)):
        open_select(page, "beethoven", lanes)
        page.click("#rselStart")
        page.wait_for_timeout(350)
        rn = page.evaluate("() => SK.rhythm.state()")
        ch = page.evaluate("() => SK.rhythm.chart()")
        kr = "어려움(3줄)" if lanes == 3 else "초급(1줄)"
        check(f"D4 베토벤 {kr} = {n}박자 · 마지막 {last / 1000:.2f}초",
              rn and rn["notes"] == n and rn["diffLanes"] == lanes
              and ch["notes"][-1] == last and ch["notes"][0] == 4859,
              json.dumps({"notes": rn and rn["notes"], "last": ch["notes"][-1]}, ensure_ascii=False))
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)

    # ---- D5. 넘침·오류
    ov = no_overflow(page)
    check("D5 가로 넘침 0 (1366×768)", ov["sw"] <= ov["cw"] and not ov["wide"], json.dumps(ov, ensure_ascii=False)[:200])
    js_errs = [e for e in errs if "firebase" not in e.lower() and "websocket" not in e.lower()]
    print(f"   · 콘솔 오류 {len(errs)}건" + (f" (firebase 제외 {len(js_errs)}건)" if errs else ""))
    check("D5 JS 오류 0건", not js_errs, "; ".join(js_errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ E
def mobile(browser):
    section("E. 전광판 폰(390×844)")
    ctx, page, errs = open_page(browser, 390, 844, mobile=True)
    check("E 폰도 테스트 방 0089", page.evaluate("() => SK.App.settings.roomCode") == TEST_ROOM_CODE,
          page.evaluate("() => SK.App.settings.roomCode"))
    open_select(page, "beethoven", 3)
    st = page.evaluate("() => SK.rhythm.select.state()")
    check("E 폰 베토벤 어려움 131박자", st["noteCount"] == 131 and "박자 131개" in st["meta"], st["meta"])
    ov = no_overflow(page)
    check("E 가로 넘침 0 (390×844)", ov["sw"] <= ov["cw"] and not ov["wide"], json.dumps(ov, ensure_ascii=False)[:200])
    page.screenshot(path=SHOT_MOBILE)
    check("E 폰 캡처 저장", os.path.exists(SHOT_MOBILE), SHOT_MOBILE)
    js_errs = [e for e in errs if "firebase" not in e.lower() and "websocket" not in e.lower()]
    check("E JS 오류 0건", not js_errs, "; ".join(js_errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ C
def unit_tests(browser):
    section("C. 게임 규칙 단위 테스트 (tests/index.html)")
    ctx = browser.new_context(viewport={"width": 900, "height": 900})
    tp = ctx.new_page()
    terrs = []
    tp.on("pageerror", lambda e: terrs.append(str(e)))
    tp.on("console", lambda m: terrs.append("console: " + m.text) if m.type == "error" else None)
    tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
    tp.wait_for_function("() => window.__TEST_DONE === true", timeout=180000)
    summ = tp.evaluate("() => window.__TEST_SUMMARY")
    names = tp.evaluate("() => (window.__TEST_RESULTS || []).reduce((a, s) => a.concat((s.results || []).map(r => r.name)), [])")
    fails = tp.evaluate("""() => (window.__TEST_RESULTS || []).reduce((a, s) => a.concat((s.results || [])
        .filter(r => !r.pass).map(r => r.name + ' — ' + (r.detail || ''))), [])""")
    print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
    if fails:
        for f in fails[:8]:
            print("   ✗ " + f)
    check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:300])
    check("단위 테스트 900개 이상", summ and summ["total"] >= 900, str(summ and summ["total"]))
    for needle in ("줄 배치: 2줄 무늬 16박자 그대로",
                   "줄 배치: 2연타 오른·오른(오→오)",
                   "줄 배치: 2연타 왼·왼(왼→왼)",
                   "줄 배치: 3연타 오른·오른·오른",
                   "줄 배치: 3연타 왼·왼·왼",
                   "줄 배치: 화면 줄에 오른·오른·오른(1x3) 구간이 있음",
                   "줄 배치: 화면 줄에 왼·왼·왼(0x3) 구간이 있음",
                   "베토벤 v89: 초급 64개",
                   "베토벤 v89: 중간 99개",
                   "베토벤 v89: 어려움 131개",
                   "베토벤 v89: 중간에 2연타 콤보(389ms) 30개 이상",
                   "줄 배치: 1번 노트는 오른쪽 줄(1)"):
        check("단위 테스트 포함 — " + needle, needle in (names or []))
    check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
    ctx.close()


def main():
    serve()
    syntax_check()
    implementation_check()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])
        unit_tests(browser)
        desktop(browser)
        mobile(browser)
        browser.close()

    section("결과")
    ok = sum(1 for _, p, _ in results if p)
    bad = [(n, d) for n, p, d in results if not p]
    print(f"   통과 {ok}/{len(results)}")
    for n, d in bad:
        print(f"   ✗ {n}  {d}")
    if bad:
        print("\n❌ 실패 " + str(len(bad)) + "건")
        raise SystemExit(1)
    print("\n✅ v89 검증 전부 통과")


if __name__ == "__main__":
    main()
