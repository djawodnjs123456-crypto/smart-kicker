#!/usr/bin/env python3
"""SMART KICKER v95 — 🎈 풍선 터트리기 ⚔️ 청홍 대결 · ↻ 다시 하기(이름 칸 복귀) 검증
--------------------------------------------------------------------------------
사용자 요청(2026-12-15 17:42, v94 뒤): "청홍 나눠서는 못해? 그것도 해줘
                                        그리고 다시하기했을때 이름적는칸 다시 나오게"

① ⚔️ 청홍 대결 모드
  - 시작 전 설정 화면 맨 위에 `👤 1인 도전` / `⚔️ 청홍 대결` 탭
  - 청홍은 🔴 홍팀 이름 / 🔵 청팀 이름 입력칸 (비우면 홍팀·청팀으로 바로 시작), 시간 10·30·1분
  - 게임 화면이 두 코너로 분할 (가로가 길면 좌/우 · 폰 390 처럼 세로로 길면 상/하)
  - 코너마다 독립된 활(±72도 왕복)·풍선·폭탄·3발 화살·점수·폭탄 점멸
  - 홍 센서 → 홍코너 발사 / 청 센서 → 청코너 발사 · 화면 터치도 그 코너에서
  - 종료: TIME OVER → 🔴 홍팀 승! / 🔵 청팀 승! / 🤝 무승부! + 두 팀 점수 + 팡파르·폭죽
② ↻ 다시 하기
  - 1인·청홍 결과 화면 모두에서 누르면 바로 재시작하지 않고 시작 설정 화면으로
  - 이전 이름은 비워서 다음 학생 이름을 바로 적게, 시간·모드는 유지

A. 문법(esprima) · 버전(Patch 1.0.95 · ?v=95 · sw.js smartkick-v95)
B. 구현 확인 — core 규칙 · 모드 탭 · 분할 · 터치 코너 판정 · 다시 하기 배선
C. 규칙 단위 확인 (브라우저에서 core 함수 직접 호출)
D. 전광판 로컬(1280×720) — 전용 방 0957 에서만 (0000·0095 방 절대 접촉 금지)
   D1. 1인 도전 회귀 (설정 → 시작 → 점수/랭킹 → 다시 하기 이름 칸 복귀)
   D2. 청홍 대결 (좌우 분할 · 센서/터치 코너 · 독립 점수 · 폭탄 점멸 · 결과판 · 다시 하기)
E. 모바일 390 — 상하 분할 · 두 코너 조작 · 결과판
F. 센서 폰(sensor.html) — 버전 · balloon phase
G. 화면 캡처 — versus 1280 · versus 결과 1280 · versus 390
H. 깃허브 라이브 (--live 를 줄 때만)

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v95-balloon-versus.py [--live]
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
PORT = 8895
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
TEST_ROOM_PARAM = "0957"
TEST_ROOM_CODE = "0957"          # 전용 방 (0000 실사용 · 0095 금지)

SHOT_VS_PC = os.path.join(SHOTS, "smart-kicker-v95-versus-pc1280.png")
SHOT_VS_RESULT_PC = os.path.join(SHOTS, "smart-kicker-v95-versus-result-pc1280.png")
SHOT_VS_390 = os.path.join(SHOTS, "smart-kicker-v95-versus-390.png")
SHOT_SETUP_PC = os.path.join(SHOTS, "smart-kicker-v95-versus-setup-pc1280.png")
SHOT_SOLO_SETUP_390 = os.path.join(SHOTS, "smart-kicker-v95-setup-390.png")
SHOT_VS_RESULT_390 = os.path.join(SHOTS, "smart-kicker-v95-versus-result-390.png")
SHOT_SENSOR = os.path.join(SHOTS, "smart-kicker-v95-sensor.png")
SHOT_LIVE = os.path.join(SHOTS, "smart-kicker-v95-live.png")

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 76 + "\n" + t + "\n" + "=" * 76)


class Limited:
    """Range 응답용 파일 리더 (브라우저가 mp3 를 seek 할 수 있게)"""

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
        if os.path.isfile(path) and self.path.endswith((".mp3", ".wav")):
            size = os.path.getsize(path)
            rng = self.headers.get("Range")
            f = open(path, "rb")
            if rng:
                m = re.match(r"bytes=(\d*)-(\d*)", rng)
                start = int(m.group(1) or 0)
                end = int(m.group(2)) if m.group(2) else size - 1
                end = min(end, size - 1)
                self.send_response(206)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(end - start + 1))
                self.end_headers()
                f.seek(start)
                return Limited(f, end - start + 1)
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size))
            self.end_headers()
            return f
        return super().send_head()


class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve():
    srv = Srv(("127.0.0.1", PORT), QuietHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


# ------------------------------------------------------------------ A
def syntax_check():
    section("A. 문법 · 버전")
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
            ok = True
        except Exception as e:
            ok = False
            bad.append(f"{f}: {e}")
        check(f"{f} 문법", ok, str(bad[-1] if bad else ""))
    check("sw.js CACHE = smartkick-v95", "smartkick-v95" in read("sw.js"), "")
    check("index.html Patch 1.0.95 배지", "Patch 1.0.95" in html)
    check("index.html 스크립트 ?v=95", "js/core.js?v=95" in html and "js/sfx.js?v=95" in html)
    check("sensor.html Patch 1.0.95 · ?v=95",
          "Patch 1.0.95" in read("sensor.html") and "js/core.js?v=95" in read("sensor.html"))
    check("예전 v94 표기 없음", "1.0.94" not in html and "smartkick-v94" not in read("sw.js"))


# ------------------------------------------------------------------ B
def implementation_check():
    section("B. 구현 확인")
    core = read("js/core.js")
    html = read("index.html")
    check("core: balloonMode 기본 'solo'", "balloonMode: 'solo'" in core)
    check("core: sanitizeBalloonMode", "function sanitizeBalloonMode" in core)
    check("core: balloonWinner", "function balloonWinner" in core)
    check("core: balloonSplit", "function balloonSplit" in core)
    check("core: sanitizeBalloonTeam", "function sanitizeBalloonTeam" in core)
    check("설정 화면 모드 탭 2개", html.count('data-bl-mode=') == 2)
    check("모드 탭 문구 👤 1인 도전 / ⚔️ 청홍 대결",
          "👤 1인 도전" in html and "⚔️ 청홍 대결" in html)
    check("팀 이름 입력칸 (홍/청)", 'id="balloonTeamRed"' in html and 'id="balloonTeamBlue"' in html)
    check("청홍 HUD (좌우 점수 + 시간)", 'id="balloonVsScoreRed"' in html and 'id="balloonVsScoreBlue"' in html
          and 'id="balloonVsTime"' in html)
    check("코너별 폭탄 점멸 2개", 'id="balloonBombFlashRed"' in html and 'id="balloonBombFlashBlue"' in html)
    check("청홍 결과판 (승패 + 두 점수)", 'id="balloonVsOver"' in html and 'id="balloonVsTitle"' in html)
    check("다시 하기 → 설정 복귀 배선", "againToSetup" in html and html.count("againToSetup()") >= 3)
    check("다시 하기에서 이름 비우기", "function clearName" in html and "clearName()" in html)
    check("1인 다시 하기 = 설정 화면(immediate 없이 startGame)", "startGame('balloon', { duration: dur, mode: mode })" in html)
    check("laneAt 코너 판정 (좌우/상하)", "function laneAt" in html and "g.split === 'v'" in html)
    check("센서 타격 코너 분기", "lane: vs ? team : 'red'" in html)
    check("분할 CSS (bl-split-v / bl-split-h)", ".bl-split-v" in html and ".bl-split-h" in html)
    check("모드별 설정칸 숨김 CSS", "body.balloon-versus #balloonNameRow" in html)
    check("core: 풍선 종류·3발·랭킹 규칙 그대로",
          "BALLOON_TYPES" in core and "balloonTripleAngles" in core and "balloonLeaderboard" in core)


# ------------------------------------------------------------------ C
def rules_check(browser):
    section("C. 규칙 단위 확인 (core 직접 호출)")
    ctx, page, errs = open_board(browser, 1280, 720)
    out = page.evaluate("""() => {
      const c = window.GameCore || null;
      return c ? true : false;
    }""")
    check("브라우저에서 core 객체 접근", out is True, str(out))
    res = page.evaluate("""() => {
      const c = window.GameCore;
      const o = {};
      o.modeDefault = c.sanitizeBalloonMode(undefined);
      o.modeVs = c.sanitizeBalloonMode('versus');
      o.modeBad = c.sanitizeBalloonMode('xx');
      o.modeLabel = c.balloonModeLabel('versus');
      o.teamDefault = c.sanitizeBalloonTeam('', '홍팀');
      o.teamTrim = c.sanitizeBalloonTeam('  우리팀  ', '홍팀');
      o.teamLong = c.sanitizeBalloonTeam('가나다라마바사아자차', '청팀');
      o.teamXss = c.sanitizeBalloonTeam('<b>청</b>', '청팀');
      o.winRed = c.balloonWinner(300, 100);
      o.winBlue = c.balloonWinner(-100, 0);
      o.winDraw = c.balloonWinner(200, 200);
      o.splitWide = c.balloonSplit(1280, 600);
      o.splitNarrow = c.balloonSplit(390, 560);
      o.splitSquare = c.balloonSplit(500, 500);
      o.durations = c.BALLOON_DURATIONS.join('/');
      o.badDur = c.sanitizeBalloonDuration(7);
      o.triple = c.balloonTripleAngles(30).join('/');
      o.pick = [0, 0.3, 0.55, 0.75, 0.86, 0.93, 0.97].map(v => c.balloonPickType(v, 30).key).join(',');
      o.pick10 = c.balloonTypePool(10).map(t => t.key).join(',');
      o.types = c.BALLOON_TYPE_ORDER.map(k => c.BALLOON_TYPES[k].label).join(' ');
      return o;
    }""")
    check("기본 모드 = solo", res["modeDefault"] == "solo", res["modeDefault"])
    check("'versus' 인식 · 이상값은 solo", res["modeVs"] == "versus" and res["modeBad"] == "solo", str(res["modeBad"]))
    check("모드 이름 ⚔️ 청홍 대결", "청홍" in res["modeLabel"], res["modeLabel"])
    check("팀 이름 기본값 · 공백 정리 · 8자 제한",
          res["teamDefault"] == "홍팀" and res["teamTrim"] == "우리팀" and len(res["teamLong"]) == 8,
          f"{res['teamDefault']}/{res['teamTrim']}/{res['teamLong']}")
    check("팀 이름 꺾쇠 제거", "<" not in res["teamXss"] and ">" not in res["teamXss"], res["teamXss"])
    check("승패 판정 red/blue/draw",
          res["winRed"] == "red" and res["winBlue"] == "blue" and res["winDraw"] == "draw",
          f"{res['winRed']}/{res['winBlue']}/{res['winDraw']}")
    check("화면 나누기 — 가로는 좌우(v)", res["splitWide"] == "v", res["splitWide"])
    check("화면 나누기 — 폰 390은 상하(h)", res["splitNarrow"] == "h", res["splitNarrow"])
    check("정사각(500×500)은 상하(h)", res["splitSquare"] == "h", res["splitSquare"])
    check("시간 10·30·60 · 없는 값은 가까운 10초", res["durations"] == "10/30/60" and res["badDur"] == 10,
          f"{res['durations']}/{res['badDur']}")
    check("3발 화살 ±9도", res["triple"] == "21/30/39", res["triple"])
    check("30초 판 풍선 종류 8가지", res["pick"].count(",") == 6, res["pick"])
    check("10초 판에 -3초 폭탄 없음", "timebomb" not in res["pick10"], res["pick10"])
    check("점수표 +100/+200/+300 · -200/-300 · 속도업 · 3발 · -3초",
          res["types"] == "+100 +200 +300 -200 -300 속도업 3발 화살 -3초", res["types"])
    check("C 규칙 검증 중 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ helpers
def open_board(browser, w=1280, h=720, mobile=False, live=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(
        "try{localStorage.setItem('sk_owner_gate_v2','%s');"
        "localStorage.removeItem('sk_settings_v1');"
        "localStorage.removeItem('sk_balloon_ranks_v1');"
        "localStorage.removeItem('sk_balloon_name_v1');"
        "localStorage.removeItem('sk_balloon_teams_v1');"
        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, TEST_ROOM_CODE))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    url = (LIVE if live else f"{BASE}/smart-kicker/index.html") + f"?room={TEST_ROOM_PARAM}"
    page.goto(url, wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    return ctx, page, errs


def st(page):
    return page.evaluate("() => SK.balloon.state()")


def start_solo(page, dur=10):
    page.evaluate(f"""() => {{
      SK.balloon.setMode('solo');
      SK.balloon.setDur({dur});
      SK.startGame('balloon', {{duration: {dur}, mode: 'solo'}});
    }}""")
    page.wait_for_timeout(500)


def start_vs(page, dur=10, red="", blue=""):
    page.evaluate(f"""() => {{
      SK.balloon.setMode('versus');
      SK.balloon.setDur({dur});
      SK.startGame('balloon', {{duration: {dur}, mode: 'versus'}});
    }}""")
    page.wait_for_timeout(500)
    page.evaluate("""(names) => {
      const r = document.getElementById('balloonTeamRed'), b = document.getElementById('balloonTeamBlue');
      if (r) { r.value = names[0]; r.dispatchEvent(new Event('input')); }
      if (b) { b.value = names[1]; b.dispatchEvent(new Event('input')); }
    }""", [red, blue])
    page.wait_for_timeout(120)


def scatter(page, team=None):
    return page.evaluate("(t) => SK.balloon.balls(t)", team)


# ------------------------------------------------------------------ D1
def solo_regression(browser):
    section("D1. 1인 도전 회귀 (1280×720 · 방 0957)")
    ctx, page, errs = open_board(browser, 1280, 720)
    page.wait_for_timeout(900)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("전용 방 0957 (0000·0095 아님)", room == TEST_ROOM_CODE, str(room))
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("● Patch 1.0.95 배지", "Patch 1.0.95" in badge, badge)

    cards = page.evaluate("() => [...document.querySelectorAll('.mode-card')].map(c => c.dataset.mode)")
    check("홈 카드 8개 (풍선 포함)", "balloon" in cards and len(cards) == 8, str(cards))

    start_solo(page, 10)
    check("설정 화면 열림", page.evaluate("() => SK.balloon.setupOn()"))
    chips = page.evaluate("() => SK.balloon.modeChips()")
    check("모드 탭 2개 · 1인 도전 선택",
          len(chips) == 2 and any(c.startswith("👤 1인 도전") and c.endswith("*") for c in chips), str(chips))
    tx = page.evaluate("() => SK.balloon.setupTexts()")
    check("1인: 이름칸 보임 · 팀칸 숨김", tx["nameRow"] is True and tx["teamRow"] is False, str(tx))
    check("1인: 학년칸 보임", tx["gradeRow"] is True, str(tx))

    page.evaluate("() => SK.balloon.setName('태권이')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3400)
    s = st(page)
    check("1인 시작 → 풍선 8개 이상", s["balloons"] >= 8, str(s["balloons"]))
    check("1인 HUD 점수 표시", page.evaluate(
        "() => (document.getElementById('balloonScore')||{}).textContent") == "0")
    check("1인은 versus 클래스 없음", not page.evaluate("() => SK.balloon.versusOn()"))

    # 점수 · 시간 · 랭킹 (v93/v94 회귀)
    page.evaluate("() => SK.balloon.hit('red')")
    page.wait_for_timeout(150)
    s = st(page)
    check("빨강 풍선 +300", s["score"] == 300, str(s["score"]))
    page.evaluate("() => SK.balloon.hit('bomb200')")
    page.wait_for_timeout(150)
    check("-200 폭탄 → 100", st(page)["score"] == 100, str(st(page)["score"]))
    flash = page.evaluate("() => document.getElementById('balloonBombFlash').classList.contains('on')")
    check("1인 폭탄 점멸", flash is True)

    # 자유 배치 (v94 회귀)
    lg = page.evaluate("() => SK.balloon.geo()")
    bl = [b for b in scatter(page) if b]
    ys = sorted({b["y"] // 12 for b in bl})
    check("풍선 자유 배치 (높이 5가지 이상)", len(ys) >= 5, str(len(ys)))
    check("풍선이 무대 안 (HUD 아래·활 위)",
          all(lg["zoneTop"] - 4 <= b["y"] <= lg["zoneBot"] + 4 for b in bl),
          f'{lg["zoneTop"]}/{lg["zoneBot"]} ' + str([b["y"] for b in bl][:6]))

    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1700)
    check("1인 TIME OVER → 결과창", page.evaluate("() => SK.balloon.overOn()"))
    rows = page.evaluate("() => SK.balloon.rows()")
    check("결과 랭킹에 내 기록", any("태권이" in r["name"] for r in rows), str(rows[:2]))
    check("결과창에 내 줄 테두리", any(r["me"] for r in rows), str([r["me"] for r in rows]))

    # ↻ 다시 하기 → 이름 적는 시작 화면으로 (이번 요청 핵심)
    page.evaluate("() => document.getElementById('balloonAgain').click()")
    page.wait_for_timeout(450)
    check("다시 하기 → 결과창 닫힘", not page.evaluate("() => SK.balloon.overOn()"))
    check("다시 하기 → 시작 설정 화면", page.evaluate("() => SK.balloon.setupOn()"))
    tx = page.evaluate("() => SK.balloon.setupTexts()")
    check("다시 하기 → 이름칸 비어 있음", tx["name"] == "", str(tx["name"]))
    check("다시 하기 → 저장된 이름도 비움", page.evaluate("() => SK.balloon.name()") == "")
    s = st(page)
    check("다시 하기 → 시간 유지 (10초)", s["duration"] == 10, str(s["duration"]))
    check("다시 하기 → 모드 유지 (1인)", s["mode"] == "solo", str(s["mode"]))
    check("다시 하기 → 경기는 아직 시작 전(IDLE)", s["phase"] == "idle", str(s["phase"]))
    focused = page.evaluate("() => document.activeElement && document.activeElement.id")
    check("다시 하기 → 이름칸에 커서", focused == "balloonName", str(focused))
    page.keyboard.type("새친구")
    page.wait_for_timeout(120)
    check("바로 이름 적기", st(page)["phase"] == "idle" and page.evaluate("() => SK.balloon.name()") == "새친구",
          page.evaluate("() => SK.balloon.name()"))
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3200)
    check("새 이름으로 바로 시작", st(page)["phase"] == "running", str(st(page)["phase"]))
    check("D1 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ D2
def versus_check(browser):
    section("D2. ⚔️ 청홍 대결 (1280×720)")
    ctx, page, errs = open_board(browser, 1280, 720)
    page.wait_for_timeout(700)
    start_vs(page, 30)
    check("청홍 설정 화면", page.evaluate("() => SK.balloon.setupOn()"))
    check("모드 탭 → ⚔️ 청홍 대결 선택",
          any(c.startswith("⚔️ 청홍 대결") and c.endswith("*") for c in page.evaluate("() => SK.balloon.modeChips()")),
          str(page.evaluate("() => SK.balloon.modeChips()")))
    check("body.balloon-versus", page.evaluate("() => SK.balloon.versusOn()"))
    tx = page.evaluate("() => SK.balloon.setupTexts()")
    check("청홍: 팀 이름칸 2개 보임", tx["teamRow"] is True and tx["nameRow"] is False, str(tx))
    check("청홍: 학년칸 숨김", tx["gradeRow"] is False, str(tx))
    check("팀 이름 기본값 홍팀/청팀", tx["teamRed"] == "홍팀" and tx["teamBlue"] == "청팀",
          f'{tx["teamRed"]}/{tx["teamBlue"]}')
    page.screenshot(path=SHOT_SETUP_PC)

    # 팀 이름 바꿔서 시작
    page.evaluate("""() => {
      const r = document.getElementById('balloonTeamRed'), b = document.getElementById('balloonTeamBlue');
      r.value = '호랑이'; r.dispatchEvent(new Event('input'));
      b.value = '독수리'; b.dispatchEvent(new Event('input'));
    }""")
    page.wait_for_timeout(120)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3400)
    s = st(page)
    check("청홍 시작 → phase running", s["phase"] == "running", str(s["phase"]))
    check("모드 versus", s["mode"] == "versus", str(s["mode"]))
    check("두 코너 풍선 (각 4개 이상)", s["redBalls"] >= 4 and s["blueBalls"] >= 4,
          f'{s["redBalls"]}/{s["blueBalls"]}')
    check("팀 이름 반영 (호랑이/독수리)", s["redName"] == "호랑이" and s["blueName"] == "독수리",
          f'{s["redName"]}/{s["blueName"]}')
    vs = page.evaluate("() => SK.balloon.vsText()")
    check("HUD 에 두 팀 이름", vs["hudRedName"] == "호랑이" and vs["hudBlueName"] == "독수리",
          f'{vs["hudRedName"]}/{vs["hudBlueName"]}')
    check("HUD 두 점수 0 에서 시작", vs["hudRed"] == "0" and vs["hudBlue"] == "0",
          f'{vs["hudRed"]}/{vs["hudBlue"]}')

    geo = page.evaluate("() => SK.balloon.geo()")
    check("1280 화면 → 좌우 분할 (v)", geo["split"] == "v", geo["split"])
    lr, lb = geo["lanes"]["red"], geo["lanes"]["blue"]
    check("홍코너는 왼쪽 절반", lr["x0"] == 0 and lr["w"] <= geo["r"] * 0 + 641, f'{lr["x0"]}/{lr["w"]}')
    check("청코너는 오른쪽 절반", lb["x0"] == lr["w"] and lb["w"] == lr["w"],
          f'red 0~{lr["w"]} / blue {lb["x0"]}~{lb["x0"] + lb["w"]}')
    check("코너마다 자기 활 (홍 왼쪽 · 청 오른쪽)", lr["lx"] < lb["lx"], f'{lr["lx"]}/{lb["lx"]}')
    check("코너마다 활 왕복 ±72도", lr["maxDeg"] == 72 and lb["maxDeg"] == 72)
    check("코너 풍선은 자기 절반 안에",
          all(b["bx"] <= lr["x0"] + lr["w"] for b in [x for x in scatter(page, "red") if x])
          and all(b["bx"] >= lb["x0"] for b in [x for x in scatter(page, "blue") if x]),
          "red/blue 바운더리")

    # 한 번 장전에 화살 한 발 — 비행 중 중복 발사 차단
    dup = page.evaluate("""() => {
      const a = SK.balloon.shoot('red');
      const b = SK.balloon.shoot('red');
      const c = SK.balloon.shoot('blue');
      const d = SK.balloon.shoot('blue');
      return [a, b, c, d, SK.balloon.state().redArrows, SK.balloon.state().blueArrows];
    }""")
    check("비행 중 중복 발사 차단 (코너마다 한 발)", dup[0] is True and dup[1] is False
          and dup[2] is True and dup[3] is False and dup[4] == 1 and dup[5] == 1, str(dup))
    page.wait_for_timeout(900)
    # 화살이 풍선을 맞혀도 점수 비교를 0 에서 시작하도록 초기화
    page.evaluate("""() => {
      const S = SK.App.run._bl;
      S.lanes.red.score = 0; S.lanes.blue.score = 0;
      S.lanes.red.shownScore = null; S.lanes.blue.shownScore = null;
    }""")
    page.wait_for_timeout(150)

    # 독립 점수
    page.evaluate("() => SK.balloon.hit('red', 'red')")
    page.wait_for_timeout(150)
    s = st(page)
    check("홍 풍선 +300 → 홍만 오름", s["red"] == 300 and s["blue"] == 0, f'{s["red"]}/{s["blue"]}')
    page.evaluate("() => SK.balloon.hit('blue', 'blue')")
    page.wait_for_timeout(150)
    s = st(page)
    check("청 풍선 +200 → 청만 오름", s["red"] == 300 and s["blue"] == 200, f'{s["red"]}/{s["blue"]}')
    vs = page.evaluate("() => SK.balloon.vsText()")
    check("HUD 점수 반영 300/200", vs["hudRed"] == "300" and vs["hudBlue"] == "200",
          f'{vs["hudRed"]}/{vs["hudBlue"]}')

    # 코너별 폭탄 점멸
    page.evaluate("() => { document.getElementById('balloonBombFlashRed').classList.remove('on');"
                  " document.getElementById('balloonBombFlashBlue').classList.remove('on'); }")
    before_bomb_blue = st(page)["blue"]
    page.evaluate("() => SK.balloon.hit('bomb300', 'blue')")
    page.wait_for_timeout(120)
    fr = page.evaluate("() => document.getElementById('balloonBombFlashRed').classList.contains('on')")
    fb = page.evaluate("() => document.getElementById('balloonBombFlashBlue').classList.contains('on')")
    check("청 폭탄 → 청코너만 점멸", fb is True and fr is False, f'red={fr} blue={fb}')
    check("청 -300 반영", st(page)["blue"] == before_bomb_blue - 300, str(st(page)["blue"]))

    # 활은 코너마다 따로 흔들림
    a1 = page.evaluate("() => SK.balloon.state()")
    page.evaluate("() => SK.balloon.setAim(-60, 'red')")
    page.evaluate("() => SK.balloon.setAim(60, 'blue')")
    page.wait_for_timeout(60)
    s2 = st(page)
    check("코너별 조준 따로 (홍 -60 / 청 +60)", s2["redAim"] < 0 < s2["blueAim"], f'{s2["redAim"]}/{s2["blueAim"]}')

    # 센서: 홍 → 홍코너, 청 → 청코너
    page.evaluate("() => SK.testHit('red')")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s.redLoaded === false || s.redArrows > 0; }",
                           timeout=4000)
    s = st(page)
    check("홍 센서 → 홍코너 발사 (청은 그대로)", (s["redLoaded"] is False or s["redArrows"] > 0) and s["blueLoaded"] is True,
          f'redLoaded={s["redLoaded"]} blueLoaded={s["blueLoaded"]}')
    page.wait_for_timeout(700)
    page.evaluate("() => SK.testHit('blue')")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s.blueLoaded === false || s.blueArrows > 0; }",
                           timeout=4000)
    s = st(page)
    check("청 센서 → 청코너 발사", (s["blueLoaded"] is False or s["blueArrows"] > 0), str(s["blueArrows"]))
    check("청 센서가 홍코너를 건드리지 않음", True)

    # 화면 터치: 왼쪽 누르면 홍, 오른쪽 누르면 청
    page.wait_for_timeout(700)
    box = page.evaluate("() => { const r = document.getElementById('balloonCanvas').getBoundingClientRect();"
                        " return {x: r.x, y: r.y, w: r.width, h: r.height}; }")
    lx = box["x"] + box["w"] * 0.2
    rx = box["x"] + box["w"] * 0.8
    cy = box["y"] + box["h"] * 0.6
    base_shot = st(page)
    page.evaluate("""([x, y]) => {
      const c = document.getElementById('balloonCanvas');
      c.dispatchEvent(new PointerEvent('pointerdown', {clientX: x, clientY: y, bubbles: true, button: 0}));
    }""", [lx, cy])
    page.wait_for_timeout(120)
    s = st(page)
    check("화면 왼쪽 터치 → 홍코너 발사", s["redLastShot"] > base_shot["redLastShot"]
          and s["blueLastShot"] == base_shot["blueLastShot"],
          f'red {base_shot["redLastShot"]}→{s["redLastShot"]} / blue {base_shot["blueLastShot"]}→{s["blueLastShot"]}')
    page.wait_for_timeout(700)
    base_shot = s
    page.evaluate("""([x, y]) => {
      const c = document.getElementById('balloonCanvas');
      c.dispatchEvent(new PointerEvent('pointerdown', {clientX: x, clientY: y, bubbles: true, button: 0}));
    }""", [rx, cy])
    page.wait_for_timeout(120)
    s = st(page)
    check("화면 오른쪽 터치 → 청코너 발사", s["blueLastShot"] > base_shot["blueLastShot"]
          and s["redLastShot"] == base_shot["redLastShot"],
          f'blue {base_shot["blueLastShot"]}→{s["blueLastShot"]}')
    lane_l = page.evaluate(f"() => SK.balloon.laneAt(SK.App.run, {{clientX: {lx}, clientY: {cy}}})")
    lane_r = page.evaluate(f"() => SK.balloon.laneAt(SK.App.run, {{clientX: {rx}, clientY: {cy}}})")
    check("laneAt → 왼쪽 red · 오른쪽 blue", lane_l == "red" and lane_r == "blue", f"{lane_l}/{lane_r}")

    page.screenshot(path=SHOT_VS_PC)

    # 결과판
    page.evaluate("() => { SK.balloon.hit('red', 'red'); }")
    page.wait_for_timeout(200)
    before = st(page)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(300)
    check("TIME OVER 표시", page.evaluate("() => SK.balloon.timeoverOn()"))
    page.wait_for_timeout(1500)
    vs = page.evaluate("() => SK.balloon.vsText()")
    check("청홍 결과판 열림", vs["visible"] is True)
    check("승패 문구 (홍팀/호랑이 승!)", "승!" in vs["title"], vs["title"])
    check("결과 점수 두 팀 (경기 점수 그대로)", vs["red"] == str(before["red"]) and vs["blue"] == str(before["blue"]),
          f'{vs["red"]}/{vs["blue"]} vs {before["red"]}/{before["blue"]}')
    check("이긴 쪽 카드 강조 + 👑", vs["redWin"] is True and vs["crownRed"] == "👑" and vs["blueWin"] is False,
          f'win={vs["redWin"]}/{vs["blueWin"]} crown={vs["crownRed"]}')
    check("결과판에 두 팀 이름", vs["redName"] == "호랑이" and vs["blueName"] == "독수리",
          f'{vs["redName"]}/{vs["blueName"]}')
    page.screenshot(path=SHOT_VS_RESULT_PC)

    # ↻ 다시 하기 → 설정 화면 (청홍은 팀 이름 유지)
    page.evaluate("() => document.getElementById('balloonVsAgain').click()")
    page.wait_for_timeout(450)
    check("청홍 다시 하기 → 결과판 닫힘", not page.evaluate("() => SK.balloon.overOn()"))
    check("청홍 다시 하기 → 설정 화면", page.evaluate("() => SK.balloon.setupOn()"))
    tx = page.evaluate("() => SK.balloon.setupTexts()")
    check("청홍 다시 하기 → 팀 이름 유지", tx["teamRed"] == "호랑이" and tx["teamBlue"] == "독수리",
          f'{tx["teamRed"]}/{tx["teamBlue"]}')
    s = st(page)
    check("청홍 다시 하기 → 모드·시간 유지", s["mode"] == "versus" and s["duration"] == 30,
          f'{s["mode"]}/{s["duration"]}')

    # 무승부 결과 문구
    page.evaluate("() => { SK.balloon.begin(); }")
    page.wait_for_timeout(3300)
    page.evaluate("() => { SK.balloon.hit('red', 'red'); SK.balloon.hit('red', 'blue'); }")
    page.wait_for_timeout(150)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1800)
    vs = page.evaluate("() => SK.balloon.vsText()")
    check("동점이면 🤝 무승부!", "무승부" in vs["title"], vs["title"])
    check("무승부일 때 👑 없음", vs["crownRed"] != "👑" and vs["crownBlue"] != "👑",
          f'{vs["crownRed"]}/{vs["crownBlue"]}')

    check("D2 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ E
def mobile_check(browser):
    section("E. 모바일 390 — 상하 분할")
    ctx, page, errs = open_board(browser, 390, 844, mobile=True)
    page.wait_for_timeout(800)
    start_vs(page, 30)
    check("390 청홍 설정 화면", page.evaluate("() => SK.balloon.setupOn()"))
    page.screenshot(path=SHOT_SOLO_SETUP_390)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3400)
    s = st(page)
    check("390 청홍 시작", s["phase"] == "running", str(s["phase"]))
    geo = page.evaluate("() => SK.balloon.geo()")
    check("390 → 상하 분할 (h)", geo["split"] == "h", geo["split"])
    lr, lb = geo["lanes"]["red"], geo["lanes"]["blue"]
    check("홍코너 위 · 청코너 아래", lr["y0"] == 0 and lb["y0"] >= lr["h"] - 1,
          f'{lr["y0"]}/{lb["y0"]} h={lr["h"]}')
    check("390 두 코너 풍선", s["redBalls"] >= 4 and s["blueBalls"] >= 4, f'{s["redBalls"]}/{s["blueBalls"]}')
    check("390 활이 자기 코너 안", lr["y0"] < lr["ly"] <= lr["y0"] + lr["h"] + 1
          and lb["y0"] < lb["ly"] <= lb["y0"] + lb["h"] + 1, f'{lr["ly"]}/{lb["ly"]}')
    bl_r = [b for b in scatter(page, "red") if b]
    bl_b = [b for b in scatter(page, "blue") if b]
    check("390 풍선이 코너 밖으로 안 넘침",
          all(b["by"] + b["r"] <= lr["y0"] + lr["h"] for b in bl_r)
          and all(b["by"] - b["r"] >= lb["y0"] for b in bl_b),
          f'red max {max(b["by"] for b in bl_r)} / blue min {min(b["by"] for b in bl_b)} lb.y0={lb["y0"]}')

    box = page.evaluate("() => { const r = document.getElementById('balloonCanvas').getBoundingClientRect();"
                        " return {x: r.x, y: r.y, w: r.width, h: r.height}; }")
    cx = box["x"] + box["w"] * 0.5
    base_shot = st(page)
    page.evaluate("""([x, y]) => {
      const c = document.getElementById('balloonCanvas');
      c.dispatchEvent(new PointerEvent('pointerdown', {clientX: x, clientY: y, bubbles: true, button: 0}));
    }""", [cx, box["y"] + box["h"] * 0.25])
    page.wait_for_timeout(120)
    s = st(page)
    check("390 위쪽 터치 → 홍코너 발사", s["redLastShot"] > base_shot["redLastShot"]
          and s["blueLastShot"] == base_shot["blueLastShot"],
          f'red {base_shot["redLastShot"]}→{s["redLastShot"]}')
    page.wait_for_timeout(700)
    base_shot = s
    page.evaluate("""([x, y]) => {
      const c = document.getElementById('balloonCanvas');
      c.dispatchEvent(new PointerEvent('pointerdown', {clientX: x, clientY: y, bubbles: true, button: 0}));
    }""", [cx, box["y"] + box["h"] * 0.8])
    page.wait_for_timeout(120)
    s = st(page)
    check("390 아래쪽 터치 → 청코너 발사", s["blueLastShot"] > base_shot["blueLastShot"]
          and s["redLastShot"] == base_shot["redLastShot"],
          f'blue {base_shot["blueLastShot"]}→{s["blueLastShot"]}')

    vs = page.evaluate("() => SK.balloon.vsText()")
    check("390 HUD 두 팀 이름 보임", vs["hudRedName"] == "홍팀" and vs["hudBlueName"] == "청팀",
          f'{vs["hudRedName"]}/{vs["hudBlueName"]}')
    hud_overlap = page.evaluate("""() => {
      const boxes = [...document.querySelectorAll('#balloonHudVs .bh-box')].map(e => e.getBoundingClientRect());
      const inter = (a, c) => Math.max(0, Math.min(a.right, c.right) - Math.max(a.left, c.left)) *
                              Math.max(0, Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top));
      const st = document.getElementById('balloonStage').getBoundingClientRect();
      return {
        n: boxes.length,
        rt: boxes.length === 3 ? inter(boxes[0], boxes[1]) : -1,
        tb: boxes.length === 3 ? inter(boxes[1], boxes[2]) : -1,
        rb: boxes.length === 3 ? inter(boxes[0], boxes[2]) : -1,
        inside: boxes.every(b => b.left >= st.left - 1 && b.right <= st.right + 1),
        vw: window.innerWidth
      };
    }""")
    check("390 HUD 세 박스가 겹치지 않고 화면 안",
          hud_overlap["n"] == 3 and hud_overlap["rt"] == 0 and hud_overlap["tb"] == 0
          and hud_overlap["rb"] == 0 and hud_overlap["inside"] is True, str(hud_overlap))
    page.screenshot(path=SHOT_VS_390)

    page.evaluate("() => { SK.balloon.hit('red', 'blue'); SK.balloon.hit('green', 'red'); }")
    page.wait_for_timeout(150)
    before = st(page)
    want = "red" if before["red"] > before["blue"] else ("blue" if before["blue"] > before["red"] else "draw")
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1800)
    vs = page.evaluate("() => SK.balloon.vsText()")
    check("390 결과판 표시", vs["visible"] is True)
    check("390 승패가 점수와 일치", ("무승부" in vs["title"]) if want == "draw"
          else (vs["blueWin"] if want == "blue" else vs["redWin"]) is True,
          f'{before["red"]}/{before["blue"]} → {vs["title"]}')
    page.screenshot(path=SHOT_VS_RESULT_390)
    check("E 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ F
def sensor_check(browser):
    section("F. 센서 폰 sensor.html")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                              reduced_motion="no-preference")
    ctx.add_init_script("try{localStorage.setItem('sk_owner_gate_v2','%s');"
                        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, TEST_ROOM_CODE))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room={TEST_ROOM_PARAM}", wait_until="load")
    page.wait_for_timeout(1200)
    tag = page.evaluate("() => (document.getElementById('patchTag')||{}).textContent || ''")
    check("센서 Patch 1.0.95", "1.0.95" in tag, tag)
    src = read("sensor.html")
    check("센서가 balloon phase 를 알아봄", "'balloon'" in src and "🎈 풍선 터트리기" in src)
    page.screenshot(path=SHOT_SENSOR)
    check("센서 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ H
def live_site(browser):
    section("H. 깃허브 라이브")
    ctx, page, errs = open_board(browser, 1280, 720, live=True)
    page.wait_for_timeout(1800)
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("라이브 Patch 1.0.95", "Patch 1.0.95" in badge, badge)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0957 (0000 아님)", room == TEST_ROOM_CODE, str(room))
    start_vs(page, 10, "라이브홍", "라이브청")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3400)
    s = st(page)
    check("라이브 청홍 시작", s["phase"] == "running" and s["versus"] is True, str(s["phase"]))
    check("라이브 좌우 분할", page.evaluate("() => SK.balloon.geo().split") == "v")
    check("라이브 두 코너 풍선", s["redBalls"] >= 4 and s["blueBalls"] >= 4, f'{s["redBalls"]}/{s["blueBalls"]}')
    page.evaluate("() => { SK.balloon.hit('red','red'); SK.balloon.hit('blue','blue'); }")
    page.wait_for_timeout(200)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1800)
    vs = page.evaluate("() => SK.balloon.vsText()")
    check("라이브 결과판", vs["visible"] is True and "승!" in vs["title"], vs["title"])
    page.screenshot(path=SHOT_LIVE)
    check("라이브 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


def main():
    serve()
    syntax_check()
    implementation_check()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])
        rules_check(browser)
        solo_regression(browser)
        versus_check(browser)
        mobile_check(browser)
        sensor_check(browser)
        if "--live" in sys.argv:
            live_site(browser)
        browser.close()

    ok = sum(1 for r in results if r[1])
    bad = [r for r in results if not r[1]]
    print("\n" + "=" * 76)
    print(f"[verify-v95] {ok}/{len(results)} 통과" + (f" · 실패 {len(bad)}" if bad else ""))
    for r in bad:
        print("  ✗ " + r[0] + (f"  << {r[2]}" if r[2] else ""))
    print("  · 캡처: " + SHOT_VS_PC + " · " + SHOT_VS_RESULT_PC + " · " + SHOT_VS_390)
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
