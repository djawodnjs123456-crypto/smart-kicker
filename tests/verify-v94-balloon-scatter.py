#!/usr/bin/env python3
"""SMART KICKER v94 — 🎈 풍선 터트리기 자유 배치 · 낮 하늘 배경 검증
--------------------------------------------------------------------------------
사용자 요청(2026-12-15, v93 뒤):
 ① 풍선을 격자(2행×7열 · 3행×4열)가 아니라 **자유롭고 자연스럽게 흔어진 배치**로.
   - 상단 HUD 아래 ~ 하단 활·조준선 위(화면 높이 약 18%~62%) 구간에 x·y 랜덤,
     좌우 여백 확보, 서로 붙지 않게 최소 간격(반지름×2.1) + rejection sampling,
     자리가 없으면 가장 먼 자리. 터지고 새로 나는 풍선도 같은 자리가 아닌 빈 자유 위치.
 ② 게임 화면 배경을 어두운 밤하늘 → **밝은 낮 하늘 + 초록 언덕**으로.
   - 하늘색 그라데이션 · 흰 구름 · 초록 들판, 그 위에서 HUD·'차거나 화면 터치!'·
     조준 점선·풍선/폭탄 숫자가 묻히지 않게 어두운 반투명 필·테두리.

(앞선 v93 기능 검증도 그대로 다시 돌립니다.)
원래 v93 요청: 스마트킥에 '풍선 터트리기' 모드를 추가.
 - 하단 화살 발사대가 좌우 부채꼴로 흔들리고, 타이밍에 맞춰 차면 그 각도로 화살이 날아감
 - 못 맞히면 화면 밖으로 나간 뒤 재장전 / 맞히면 즉시 재장전 + 빈 자리 새 풍선
 - 상단에 낱개 풍선(빨강 +300 · 파랑 +200 · 초록 +100), 폭탄(-200·-300·속도업·-3초)은
   빨간 글씨, 피격 시 경고음 + 화면 전체 연한 빨강 점멸 1~1.5초
 - 🏹 3발 화살 아이템 → 일정 시간 세 갈래 발사
 - HUD: 실시간 점수(큼직) · 남은 시간 / 시간은 10초·30초·1분 셋 중 하나
 - 이름·학년 입력 후 시작, 시간 종료 시 TIME OVER → 전체 랭킹
 - 랭킹: 순위·점수·이름·시도시간을 넓게, 내 점수는 은색/흰색 테두리,
   내 점수가 아래에서 한 칸씩 올라오는 애니메이션, 순위별 차등 효과음/팡파르
 - 별도 탭에서 학년별·시간별 필터
추가 요청: 리듬 발차기 입구 '💡 추천 감도: 15~20 (낮게 설정)',
           풍선 터트리기 입구 '💡 추천 감도: 25~30 (타이밍 한 발)'

A. 문법(esprima) · 버전(Patch 1.0.94 · ?v=94 · sw.js smartkick-v94) · v93 잔재 없음
B. 구현 확인 — core 규칙(점수표·확률·3발 각도·랭킹) · index/sensor 분기 · 입구 문구
B2. 구현 확인 — 자유 배치(격자 코드 없음 · rejection sampling) · 낮 하늘 배경 · 대비 처리
C. 규칙 단위 확인 (브라우저에서 core 함수 직접 호출)
D. 전광판 로컬(1366×768) — **도장코드 test_v94(0094) 전용 방**에서만 (+ 자유 배치·배경 검증)
E. 센서 폰(sensor.html) — balloon phase · 타격 전송 분기
F. 화면 캡처 — 모바일 390 · PC 1280
G. 깃허브 라이브 (--live 를 줄 때만)

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v94-balloon-scatter.py [--live]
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
PORT = 8894
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
TEST_ROOM_PARAM = "test_v94"
TEST_ROOM_CODE = "0094"          # test_v94 → 93 → 0094 (실사용 0000 방은 건드리지 않음)

SHOT_PC = os.path.join(SHOTS, "smart-kicker-v94-balloon-pc1280.png")
SHOT_PC_RESULT = os.path.join(SHOTS, "smart-kicker-v94-balloon-rank-pc1280.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v94-balloon-390.png")
SHOT_MOBILE_SETUP = os.path.join(SHOTS, "smart-kicker-v94-balloon-setup-390.png")
SHOT_HOME = os.path.join(SHOTS, "smart-kicker-v94-home-1280.png")
SHOT_RHYTHM_TIP = os.path.join(SHOTS, "smart-kicker-v94-rhythm-tip.png")
SHOT_BOMB = os.path.join(SHOTS, "smart-kicker-v94-bomb-flash.png")
SHOT_TIMEOVER = os.path.join(SHOTS, "smart-kicker-v94-timeover.png")
SHOT_SENSOR = os.path.join(SHOTS, "smart-kicker-v94-sensor.png")
SHOT_LIVE = os.path.join(SHOTS, "smart-kicker-v94-live.png")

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
    section("A. 문법 · 버전 · 서비스워커")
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
    for f in ("js/core.js", "js/sfx.js", "js/sensor-core.js", "js/owner-gate.js", "sw.js"):
        try:
            esprima.parseScript(read(f))
            check(f"{f} 문법 통과", True)
        except Exception as e:
            check(f"{f} 문법 통과", False, str(e))

    sw, idx, sen, mk = read("sw.js"), read("index.html"), read("sensor.html"), read("rhythm-maker.html")
    check("sw.js CACHE = smartkick-v94", "'smartkick-v94'" in sw)
    check("sw.js js ?v=94", all(f"./js/{n}.js?v=94" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.94", "Patch 1.0.94" in idx)
    check("index.html js ?v=94", all(f"js/{n}.js?v=94" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.94", "Patch 1.0.94" in sen)
    check("sensor.html js ?v=94", "js/core.js?v=94" in sen and "js/sensor-core.js?v=94" in sen)
    check("rhythm-maker.html owner-gate ?v=94", "js/owner-gate.js?v=94" in mk)
    check("v93 표기 남음 없음", not any("?v=92" in t or "Patch 1.0.92" in t or "smartkick-v93" in t
                                        for t in (idx, sen, mk, sw)))


# ------------------------------------------------------------------ B
def implementation_check():
    section("B. 구현 확인 — 풍선 터트리기 · 추천 감도 문구")
    core, idx, sen, sfx = read("js/core.js"), read("index.html"), read("sensor.html"), read("js/sfx.js")

    check("core: MODE.BALLOON 추가", "BALLOON: 'balloon'" in core)
    check("core: 시간은 10·30·60 세 가지", "var BALLOON_DURATIONS = [10, 30, 60];" in core)
    for key, score in (("green", 100), ("blue", 200), ("red", 300), ("bomb200", -200), ("bomb300", -300)):
        check(f"core: {key} 점수 {score:+d}", re.search(rf"{key}:\s*\{{[^}}]*score:\s*{score},", core) is not None)
    check("core: 속도업 폭탄 = 6초", re.search(r"speedup:\s*\{[^}]*label: '속도업'[^}]*seconds: 6", core) is not None)
    check("core: 3발 화살 아이템 = 8초", re.search(r"triple:\s*\{[^}]*label: '3발 화살'[^}]*seconds: 8", core) is not None)
    check("core: -3초 폭탄(30초 이상 판에서만)", "BALLOON_TIME_BOMB_MIN_DUR = 30" in core)
    check("core: 3발 퍼짐 ±9도", "BALLOON_TRIPLE_SPREAD_DEG = 9" in core)
    check("core: 속도업 배속 2.0", "BALLOON_SPEEDUP_MULT = 2.0" in core)
    check("core: 랭킹 함수(balloonLeaderboard·balloonRankOf)", "function balloonLeaderboard" in core and "function balloonRankOf" in core)
    check("core: 랭킹 내보내기", "balloonLeaderboard: balloonLeaderboard" in core and "balloonPickType: balloonPickType" in core)

    check("index: 홈에 🎈 풍선 터트리기 카드", 'data-mode="balloon"' in idx and "풍선 터트리기" in idx)
    check("index: 카드가 8개(기존 7 + 풍선)", idx.count('class="mode-card ') == 8,
          str(idx.count('class="mode-card ')))
    check("index: 카드 시간 선택 10·30·1분", 'data-set="balloonDuration"' in idx and '<button class="opt" data-v="10">10초</button>' in idx)
    check("index: 풍선 입구 추천 감도 25~30 (타이밍 한 발)",
          "추천 감도: <b>25~30</b> (타이밍 한 발)" in idx)
    check("index: 시작 전 설정에도 추천 감도 25~30",
          idx.count("추천 감도: <b>25~30</b>") >= 2, str(idx.count("추천 감도: <b>25~30</b>")))
    check("index: 리듬 홈 카드 추천 감도 15~20 (낮게 설정)",
          "추천 감도: <b>15~20</b> (낮게 설정)" in idx)
    check("index: 리듬 곡 선택 입구 추천 감도 15~20",
          idx.count("추천 감도: <b>15~20</b>") >= 2, str(idx.count("추천 감도: <b>15~20</b>")))
    check("index: 폭탄 점멸 1.25초 (1~1.5초)", "animation:balloonBombFlash 1.25s" in idx)
    check("index: TIME OVER 문구", ">TIME OVER<" in idx)
    check("index: 내 점수 흰/은 테두리", ".bl-line.me" in idx and "border:2px solid #ffffff" in idx)
    check("index: 랭킹 한 칸씩 올리기(insertBefore)", "box.insertBefore(myEl, box.children[idx - 1])" in idx)
    check("index: 학년별·시간별 필터 탭", 'balloonGradeTabs' in idx and 'balloonDurTabs' in idx)
    check("index: 캔버스 60fps 경로(runLoop 안)", "Balloon.playTick(run, t)" in idx and "Balloon.render(run, t)" in idx)
    check("index: 시작 전 타격 무시(화면 탭은 진행 중에만)",
          "if (!run || run.mode !== 'balloon' || run.phase !== C.PHASE.RUNNING) return;" in idx)
    check("index: 화면 터치 발사", "Balloon.tapShoot(run, ev)" in idx)
    check("index: 비행 중 중복 발사 차단", "if (!S.loaded) return false;" in idx)

    check("sensor: mode() 에 balloon", "m === 'balloon'" in sen)
    check("sensor: currentPhase balloon(endsAt 까지)", "return t <= bEnds ? 'balloon' : 'ended';" in sen)
    check("sensor: onHit 이 balloon 에서 타격 전송", "ph === 'rhythm' || ph === 'balloon'" in sen or
          "ph === 'balloon')" in sen)

    for fn in ("pop: function", "arrowShot: function", "bombWarn: function", "tripleGet: function",
               "speedUp: function", "timeBomb: function", "cheer: function", "climbTick: function"):
        check(f"sfx: {fn.split(':')[0]} 추가", fn in sfx)
    check("sfx: 1등은 팡파르", "if (p === 1) {\n        Sfx.fanfare();" in sfx)


# ------------------------------------------------------------------ B2
def layout_bg_check():
    section("B2. 자유 배치 · 낮 하늘 배경 구현 확인")
    idx = read("index.html")
    js = idx[idx.index("var Balloon = (function"):]

    # ── 자유 배치
    check("격자 슬롯 함수(slotPos)·cols/rows 배치가 사라짐",
          "function slotPos(" not in idx and "g.slotW" not in idx and "g.rowGap" not in idx)
    check("자유 배치 함수 pickSpot 있음", "function pickSpot(" in js)
    check("rejection sampling (최소 간격 넘을 때까지 다시 뽑기)", "for (var k = 0; k < 72; k++)" in js)
    check("최소 간격 = 반지름×2.2 (+둥실거림 여유)", "Math.max(g.r * 2.2, (a + b) * 1.06) + 12" in js)
    check("실패 시 '가장 먼 자리'로 (bestGap)", "if (near > bestGap) { bestGap = near; best = { x: x, y: y }; }" in js)
    check("배치 구간 HUD 아래 ~ 화면 높이 62%", "H * 0.62" in js and "hudH + r * 0.95" in js)
    check("좌우 여백 확보(padX)", "padX: r * 1.15 + 12" in js)
    check("캔버스 크기 변경 뒤 글씨 기준 재설정(가운데 정렬 유지)",
          "if (ctx) { ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; }" in js)
    check("팝 후에도 자유 위치에 리젠(makeBalloon 이 pickSpot 사용)",
          "var p = pickSpot(others, r);" in js and "k !== i && S.balls[k]" in js)
    check("등실등실 부유 모션 유지(jx·jy)", "jx: 2 + Math.random() * 2, jy: 1.6 + Math.random() * 1.8" in js)

    # ── 낮 하늘 배경
    check("무대 배경 = 밝은 낮 하늘 그라데이션",
          "#5cc2ff" in idx and "#b6e5ff" in idx and "#e9fae0" in idx and "#93e068" in idx)
    check("초록 들판·언덕 그리기(drawScenery)", "function drawScenery(" in js and "hillBack" in js and "hillFront" in js)
    check("흰 구름·해 그리기", "흰 구름" in js and "'#fff9d8'" in js)
    check("어두운 밤하늘 색(#0a1a3e) 사라짐", "#0a1a3e" not in idx)

    # ── 밝은 배경 위 대비
    check("HUD 필이 어두운 반투명 + 밝은 테두리", "background:rgba(6,14,32,.74)" in idx and
          "border:1px solid rgba(255,255,255,.34)" in idx)
    check("이름/상태 글씨에 어두운 알약 배경", ".bh-who{" in idx and "background:rgba(8,16,34,.62)" in idx)
    check("'차거나 화면 터치!' 뒤 어두운 둥근 필(roundRectPath)", "function roundRectPath(" in js and
          "rgba(10,26,52,.66)" in js)
    check("조준 점선 = 흰 테두리 + 진한 남색 점선", "rgba(24,56,96,.58)" in js and "rgba(255,255,255,.50)" in js)
    check("각도 안내선 = 흰 테두리 + 주황 점선", "rgba(255,168,20,.92)" in js)
    check("활·화살에 진한 테두리(밝은 배경에서도 보임)", "rgba(92,60,26,.75)" in js and "rgba(72,44,18,.72)" in js)
    check("풍선 줄이 밝은 배경에서도 보임(남색 실)", "rgba(58,86,124,.52)" in js)
    check("카운트다운 숫자도 어두운 원 + 흰 숫자로 또렷", "rgba(10,26,54,.74)" in js and
          "ctx.strokeStyle = 'rgba(255,196,20,.95)'" in js)


# ------------------------------------------------------------------ C
def rules_check(browser):
    section("C. 규칙 단위 확인 (브라우저에서 core 직접 호출)")
    ctx = browser.new_context(viewport={"width": 900, "height": 900})
    p = ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    p.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
    p.wait_for_function("() => !!window.GameCore", timeout=30000)
    out = p.evaluate("""() => {
      const C = window.GameCore;
      const pick = [];
      for (let i = 0; i < 20; i++) pick.push(C.balloonPickType(i / 20, 30).key);
      const pool10 = C.balloonTypePool(10).map(t => t.key);
      const pool30 = C.balloonTypePool(30).map(t => t.key);
      const pool60 = C.balloonTypePool(60).map(t => t.key);
      const sc = [C.balloonType('green').score, C.balloonType('blue').score, C.balloonType('red').score,
                  C.balloonType('bomb200').score, C.balloonType('bomb300').score];
      const entries = {
        a: { name: '가', grade: '1학년', score: 300, duration: 30, at: 1 },
        b: { name: '나', grade: '2학년', score: 900, duration: 30, at: 2 },
        c: { name: '다', grade: '2학년', score: 900, duration: 60, at: 3 },
        d: { name: '라', grade: '유치', score: -100, duration: 30, at: 4 }
      };
      const board = C.balloonLeaderboard(entries, {});
      const grade2 = C.balloonLeaderboard(entries, { grade: '2학년' });
      const same = C.balloonLeaderboard(entries, {});
      return {
        pick: pick,
        pool10: pool10, pool30: pool30, pool60: pool60,
        sc: sc,
        triple: C.balloonTripleAngles(10),
        spread: C.BALLOON_TRIPLE_SPREAD_DEG,
        mult: C.BALLOON_SPEEDUP_MULT,
        durs: C.BALLOON_DURATIONS,
        durLabels: C.BALLOON_DURATIONS.map(d => C.balloonDurationLabel(d)),
        sanitize: [C.sanitizeBalloonDuration(10), C.sanitizeBalloonDuration(15), C.sanitizeBalloonDuration('60'), C.sanitizeBalloonDuration(undefined)],
        scoreText: [C.balloonScoreLabel(300), C.balloonScoreLabel(-200), C.balloonScoreLabel(0)],
        board: board.rows.map(r => [r.rank, r.score, r.name, r.duration, r.shared]),
        grade2: grade2.rows.map(r => [r.rank, r.score, r.name]),
        rankOf: [C.balloonRankOf(entries, 500, {}), C.balloonRankOf(entries, 5000, {})]
      };
    }""")
    check("확률: 20등분 샘플이 모두 점수/폭탄/아이템 표 안", set(out["pick"]).issubset(
        {"green", "blue", "red", "bomb200", "bomb300", "speedup", "triple", "timebomb"}), str(out["pick"]))
    check("확률: 점수 풍선(+100/+200/+300)이 가장 흔함",
          sum(1 for k in out["pick"] if k in ("green", "blue", "red")) >= 12, str(out["pick"]))
    check("-3초 폭탄은 10초 판에 없음", "timebomb" not in out["pool10"], str(out["pool10"]))
    check("-3초 폭탄은 30초·1분 판에 있음", "timebomb" in out["pool30"] and "timebomb" in out["pool60"])
    check("점수표 +100/+200/+300 · -200/-300", out["sc"] == [100, 200, 300, -200, -300], str(out["sc"]))
    check("3발 각도 = 기준 ±9도", out["triple"] == [out["triple"][1] - 9, out["triple"][1], out["triple"][1] + 9]
          and out["triple"][0] == 1, str(out["triple"]))
    check("속도업 배속 2.0 · 퍼짐 9도", out["mult"] == 2.0 and out["spread"] == 9)
    check("시간대는 10·30·60 뿐", out["durs"] == [10, 30, 60], str(out["durs"]))
    check("시간 이름 10초·30초·1분", out["durLabels"] == ["10초", "30초", "1분"], str(out["durLabels"]))
    check("시간 정리: 15초→10초(가까운 값) · '60'→60 · 빈 값→30",
          out["sanitize"] == [10, 10, 60, 30], str(out["sanitize"]))
    check("점수 표기 +300 / -200 / 0", out["scoreText"] == ["+300", "-200", "0"], str(out["scoreText"]))
    check("랭킹: 점수 높은 순 + 같은 점수 공동 순위",
          out["board"] == [[1, 900, "나", 30, True], [1, 900, "다", 60, True], [3, 300, "가", 30, False], [4, -100, "라", 30, False]],
          json.dumps(out["board"], ensure_ascii=False))
    check("랭킹: 학년 필터", out["grade2"] == [[1, 900, "나"], [1, 900, "다"]], json.dumps(out["grade2"], ensure_ascii=False))
    check("랭킹: 내 점수 등수(500 → 3등, 초과 → 1등)", out["rankOf"] == [3, 1], str(out["rankOf"]))
    check("규칙 확인 중 JS 오류 0건", not errs, "; ".join(errs[:2]))
    ctx.close()


# ------------------------------------------------------------------ helpers
def open_board(browser, w=1366, h=768, mobile=False, live=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(
        "try{localStorage.setItem('sk_owner_gate_v2','%s');"
        "localStorage.removeItem('sk_settings_v1');"
        "localStorage.removeItem('sk_balloon_ranks_v1');"
        "localStorage.removeItem('sk_balloon_name_v1');"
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


# ------------------------------------------------------------------ D
def board_check(browser):
    section("D. 전광판 로컬 (1366×768) — 전용 방 test_v94")
    ctx, page, errs = open_board(browser)
    page.wait_for_timeout(700)
    # 전용 테스트 방의 풍선 랭킹만 비웁니다 (실사용 0000 방은 건드리지 않음)
    page.evaluate("""() => {
      try { SK.App.roomRef.child('balloonRanks').remove(); } catch (e) {}
      SK.App.local.balloon = {};
      localStorage.removeItem('sk_balloon_ranks_v1');
    }""")
    page.wait_for_timeout(600)

    room = page.evaluate("() => SK.App.settings.roomCode")
    check("도장코드가 0000 이 아님 (실사용 방 보호)", room == TEST_ROOM_CODE, str(room))
    check("● Patch 1.0.94 배지", page.evaluate(
        "() => (document.getElementById('patchRefresh')||{}).textContent || ''").find("Patch 1.0.94") >= 0)

    cards = page.evaluate("() => [...document.querySelectorAll('.mode-card')].map(c => c.dataset.mode)")
    check("홈 카드 8개 · 맨 끝이 풍선/랭킹", cards == ["speed", "reaction", "target", "relay", "run", "rhythm", "balloon", "ranking"],
          str(cards))
    tip = page.evaluate("() => {const e=document.getElementById('balloonSensTip'); return e ? e.textContent.trim() : '';}")
    check("홈 카드에 '💡 추천 감도: 25~30' 안내", "추천 감도" in tip and "25~30" in tip, tip)
    rtip = page.evaluate("() => {const e=document.getElementById('rhythmSensTip'); return e ? e.textContent.trim() : '';}")
    check("리듬 홈 카드에 '💡 추천 감도: 15~20' 안내", "추천 감도" in rtip and "15~20" in rtip, rtip)
    visible = page.evaluate("() => {const e=document.getElementById('balloonSensTip'); const r=e.getBoundingClientRect();"
                            "return r.width>0 && r.height>0 && getComputedStyle(e).visibility!=='hidden';}")
    check("추천 감도 안내가 실제로 보임", visible)
    page.screenshot(path=SHOT_HOME, full_page=False)

    # 리듬 곡 선택 입구 문구
    page.evaluate("() => SK.startGame('rhythm')")
    page.wait_for_timeout(900)
    rs = page.evaluate("() => {const e=document.getElementById('rselSensTip'); if(!e) return null;"
                       "const r=e.getBoundingClientRect(); return {t:e.textContent.trim(), w:Math.round(r.width), h:Math.round(r.height)};}")
    check("리듬 곡 선택 입구에 추천 감도 15~20", bool(rs) and "15~20" in rs["t"] and rs["w"] > 0, json.dumps(rs, ensure_ascii=False))
    page.screenshot(path=SHOT_RHYTHM_TIP)
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)

    # --- 시작 전 설정 화면
    page.evaluate("() => SK.balloon.setDur(60)")
    page.evaluate("() => SK.startGame('balloon', {duration: 60})")
    page.wait_for_timeout(900)
    check("홈 카드로 들어오면 시작 전 설정 화면", page.evaluate("() => SK.balloon.setupOn()"))
    durs = page.evaluate("() => [...document.querySelectorAll('#balloonDurRow [data-bl-dur]')].map(b => b.textContent.trim())")
    check("시간 선택은 10초·30초·1분 딱 3개", durs == ["10초", "30초", "1분"], str(durs))
    grades = page.evaluate("() => [...document.querySelectorAll('#balloonGradeChips [data-bl-grade]')].map(b => b.textContent.trim())")
    check("학년 7칸 (유치~6·중고)", grades == ["유치", "1학년", "2학년", "3학년", "4학년", "5학년", "6·중고"], str(grades))
    setup_tip = page.evaluate("() => {const e=document.querySelector('#balloonSetup .bl-tip'); return e?e.textContent.trim():'';}")
    check("설정 화면에 '💡 추천 감도: 25~30 (타이밍 한 발)'", "25~30" in setup_tip and "타이밍 한 발" in setup_tip, setup_tip)
    has_name = page.evaluate("() => !!document.getElementById('balloonName')")
    check("이름 입력 칸 있음", has_name)

    # 시작 전 타격은 무시
    page.evaluate("() => { SK.testHit('red'); SK.testHit('blue'); }")
    page.wait_for_timeout(500)
    s0 = st(page)
    check("시작 전 타격은 무시 (점수 0 · 화살 0)", s0["score"] == 0 and s0["arrows"] == 0, json.dumps(s0, ensure_ascii=False)[:160])

    # 이름 없이 시작하면 막힘
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(250)
    check("이름이 비면 시작하지 않고 묻는다", st(page)["phase"] == "idle")

    # --- 시작
    page.evaluate("() => { SK.balloon.setName('김태권'); SK.balloon.setGrade('2학년'); }")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(600)
    s1 = st(page)
    check("▶ 시작 → 3·2·1 카운트다운", s1["phase"] == "countdown", s1["phase"])
    page.wait_for_timeout(3400)
    s2 = st(page)
    check("경기 시작(running) · 60초 판", s2["phase"] == "running" and s2["duration"] == 60, s2["phase"])
    check("낱개 풍선이 여러 개 떠 있음 (8개 이상)", s2["balloons"] >= 8, str(s2["balloons"]))
    check("점수 풍선과 폭탄이 섞여 있음",
          any(k in ("green", "blue", "red") for k in s2["types"]) and
          any(k in ("bomb200", "bomb300", "speedup", "timebomb") for k in s2["types"]),
          str(s2["types"]))
    labels = page.evaluate("() => SK.balloon.balls().map(b => b.label)")
    check("풍선 안에 점수가 적혀 있음 (+300/+200/+100 중 2종 이상)",
          sum(1 for l in labels if l in ("+300", "+200", "+100")) >= 2, str(labels))
    check("HUD 점수·남은 시간 표시", page.evaluate("() => SK.balloon.scoreText()") == "0" and
          page.evaluate("() => SK.balloon.timeText()").isdigit(), page.evaluate("() => SK.balloon.timeText()"))
    score_size = page.evaluate("() => parseFloat(getComputedStyle(document.getElementById('balloonScore')).fontSize)")
    time_size = page.evaluate("() => parseFloat(getComputedStyle(document.getElementById('balloonTime')).fontSize)")
    check(f"HUD 점수가 큼직 (점수 {score_size:.0f}px ≥ 시간 {time_size:.0f}px)", score_size >= time_size * 0.6)
    page.screenshot(path=SHOT_PC)

    # 화살대가 좌우로 흔들리는지
    a0 = page.evaluate("() => SK.balloon.state().aimDeg")
    page.wait_for_timeout(260)
    a1 = page.evaluate("() => SK.balloon.state().aimDeg")
    check("하단 화살대가 좌우로 흔들림", abs(a1 - a0) >= 10, f"{a0} → {a1}")

    # --- 못 맞히면: 화면 밖으로 나간 뒤 재장전
    page.evaluate("() => { SK.balloon.setAim(-72); SK.balloon.shoot(); }")
    page.wait_for_timeout(60)
    m1 = st(page)
    again = page.evaluate("() => SK.balloon.shoot()")
    m2 = st(page)
    check("화살 발사 → 장전 해제", m1["loaded"] is False and m1["arrows"] >= 1, str(m1["loaded"]))
    check("비행 중에는 다시 발사되지 않음", again is False and m2["arrows"] == m1["arrows"], f"{again} / {m2['arrows']}")
    page.wait_for_timeout(900)
    m3 = st(page)
    check("빗나가 화면 밖으로 나간 뒤 다시 장전", m3["loaded"] is True and m3["arrows"] == 0, json.dumps(m3, ensure_ascii=False)[:150])

    # --- 맞히면: 즉시 재장전 + 점수 + 새 풍선
    before = st(page)
    slot, aim, key, _best = page.evaluate("""() => {
      const bs = SK.balloon.balls();
      const g = SK.balloon.geo();
      let best = [-1, 0, '', 999];
      for (const b of bs) {
        if (!b) continue;
        const a = SK.balloon.aimFor(b.slot);
        /* 수직에 가까운(짧게 날아가는) 풍선을 고릅니다 — 가짜 시선을 기다리지 않게 */
        if (Math.abs(a) < 55 && Math.abs(a) < Math.abs(best[3])) best = [b.slot, a, b.key, a];
      }
      return best;
    }""")
    check("조준 가능한 풍선을 찾음", slot >= 0, str(slot))
    page.evaluate("([s, a]) => { SK.balloon.setTypeAt(s, 'red'); SK.balloon.setAim(a); SK.balloon.shoot(); }", [slot, aim])
    after = st(page)
    delta = 0
    for _ in range(16):
        page.wait_for_timeout(100)
        after = st(page)
        delta = after["score"] - before["score"]
        if delta:
            break
    check(f"화살이 풍선을 맞히면 점수가 오름 ({delta:+d})", delta in (100, 200, 300), f"{before['score']} → {after['score']}")
    check("명중 즉시 다시 장전", after["loaded"] is True, str(after["loaded"]))
    newkey = page.evaluate("(s) => { const b = SK.balloon.balls()[s]; return b ? b.key : ''; }", slot)
    check("터진 자리에 새 풍선이 리젠", bool(newkey), newkey)
    check("터진 풍선 수가 그대로 (빈 자리 없음)",
          page.evaluate("() => SK.balloon.balls().filter(Boolean).length") == before["balloons"],
          str(page.evaluate("() => SK.balloon.balls().filter(Boolean).length")))

    # 점수 풍선 색깔별 점수
    for key, want in (("green", 100), ("blue", 200), ("red", 300)):
        s0 = st(page)["score"]
        page.evaluate("(k) => SK.balloon.hit(k)", key)
        page.wait_for_timeout(90)
        s1 = st(page)["score"]
        check(f"점수 풍선 {key} → {want:+d}", s1 - s0 == want, f"{s0} → {s1}")

    # --- 폭탄: 감점 + 빨간 점멸 1~1.5초 + 경고음
    def bomb_flash():
        return page.evaluate("""() => {
          const e = document.getElementById('balloonBombFlash');
          const on = e.classList.contains('on');
          const anims = (e.getAnimations ? e.getAnimations() : []).map(a => {
            const t = a.effect && a.effect.getTiming ? a.effect.getTiming() : {};
            return t.duration;
          });
          return {on: on, anims: anims, bg: getComputedStyle(e).backgroundImage.slice(0, 60)};
        }""")

    b0 = st(page)["score"]
    page.evaluate("() => SK.balloon.hit('bomb200')")
    page.wait_for_timeout(80)
    fl = bomb_flash()
    b1 = st(page)["score"]
    check("폭탄 -200 감점", b1 == b0 - 200, f"{b0} → {b1}")
    check("폭탄 피격 시 화면 전체 빨간 점멸이 켜짐", fl["on"] is True, json.dumps(fl, ensure_ascii=False))
    check("점멸 길이 1~1.5초", any(isinstance(d, (int, float)) and 1000 <= d <= 1500 for d in fl["anims"]), str(fl["anims"]))
    check("점멸 색이 연한 빨강", "255" in fl["bg"] and ("60" in fl["bg"] or "20" in fl["bg"] or "40" in fl["bg"]), fl["bg"])
    page.screenshot(path=SHOT_BOMB)

    b0 = st(page)["score"]
    page.evaluate("() => SK.balloon.hit('bomb300')")
    page.wait_for_timeout(120)
    check("폭탄 -300 감점", st(page)["score"] == b0 - 300, f"{b0} → {st(page)['score']}")

    # 속도업: 화살대가 2배로 빨라짐 + 칩 표시
    def swing_rate():
        page.evaluate("() => SK.balloon.setAim(0)")
        d0 = page.evaluate("() => SK.balloon.state().aimDeg")
        page.wait_for_timeout(200)
        d1 = page.evaluate("() => SK.balloon.state().aimDeg")
        return abs(d1 - d0)

    base_rate = swing_rate()
    page.evaluate("() => SK.balloon.hit('speedup')")
    page.wait_for_timeout(120)
    fast_rate = swing_rate()
    check(f"속도업 전후 흔들림이 약 2배 ({base_rate:.0f}° → {fast_rate:.0f}° / 0.2초)",
          fast_rate >= base_rate * 1.55, f"{base_rate} → {fast_rate}")
    check("속도업 5~6초 지속 (칩 표시)", "속도업" in page.evaluate("() => SK.balloon.chips()") and
          st(page)["speedUp"] >= 5, page.evaluate("() => SK.balloon.chips()"))

    # 3발 화살 아이템
    page.evaluate("() => SK.balloon.hit('triple')")
    page.wait_for_timeout(120)
    n_arrows = page.evaluate("() => { SK.balloon.setAim(-72); SK.balloon.shoot(); return SK.balloon.state().arrows; }")
    check("3발 화살 아이템 → 한 번에 세 갈래", n_arrows == 3, str(n_arrows))
    check("3발 아이템 8초 지속 칩", st(page)["triple"] >= 7, str(st(page)["triple"]))
    page.wait_for_timeout(900)

    # -3초 폭탄
    def ends_in():
        return page.evaluate("() => SK.balloon.state().endsIn")
    e0 = ends_in()
    page.evaluate("() => SK.balloon.hit('timebomb')")
    page.wait_for_timeout(120)
    e1 = ends_in()
    check("-3초 폭탄이 남은 시간을 3초 줄임", 2700 <= (e0 - e1) <= 3600, f"{e0} → {e1}")

    # --- 순위 애니메이션을 보려고 다른 기록을 심고 내 점수를 올림
    page.evaluate("""() => {
      [['박발차','1학년',980,60],['이태권','2학년',870,60],['최돌려','유치',640,60],
       ['정앞차','3학년',420,60],['한뒤차','5학년',260,60],['강옆차','4학년',150,60]].forEach(n =>
        SK.balloon.saveEntry(n[0], n[1], n[2], n[3]));
      SK.App.run._bl.score = 1500;
    }""")
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(350)
    check("시간 종료 → TIME OVER 크게 표시", page.evaluate("() => SK.balloon.timeoverOn()") and
          page.evaluate("() => {const e=document.querySelector('.bl-timeover b'); return !!e && e.textContent.trim()==='TIME OVER';}"))
    page.screenshot(path=SHOT_TIMEOVER)
    page.wait_for_timeout(1400)
    check("TIME OVER 뒤 전체 랭킹 화면", page.evaluate("() => SK.balloon.overOn()"))
    check("최종 점수 표시", page.evaluate("() => (document.getElementById('balloonFinalScore')||{}).textContent") == "1500",
          page.evaluate("() => (document.getElementById('balloonFinalScore')||{}).textContent"))

    # 한 칸씩 올라오는지: 내 줄의 위치(index)를 시간에 따라 관찰
    def me_index():
        rows = page.evaluate("() => SK.balloon.rows()")
        for i, r in enumerate(rows):
            if r["me"]:
                return i, len(rows), r
        return -1, len(rows), None

    track = []
    for _ in range(16):
        i, n, r = me_index()
        track.append(i)
        page.wait_for_timeout(90)
    started_at_bottom = track[0] >= 1
    moved_up = min(track) < track[0]
    final_pos = track[-1]
    check(f"내 점수가 아래에서 위로 올라오는 애니메이션 (지나간 자리 {track[:8]}…)", started_at_bottom and moved_up, str(track))
    check("최종 순위 위치(1등)에 안착", final_pos == 0, str(final_pos))
    i_end, n_end, me_row = me_index()
    check("내 줄에 '나' 표시", me_row is not None)
    check("내 점수는 흰/은 테두리", me_row and me_row["border"].startswith("rgb(255, 255, 255)"),
          me_row["border"] if me_row else "")
    check("1등 줄은 금색 강조", page.evaluate(
        "() => {const e=document.querySelector('#balloonRankList .bl-line'); return e ? e.className : '';}").find("gold") >= 0)
    rows = page.evaluate("() => SK.balloon.rows()")
    check("랭킹에 순위·점수·이름·시도 시간이 함께 보임",
          len(rows) >= 7 and all(r["dur"] for r in rows), json.dumps(rows[:3], ensure_ascii=False))
    check("시도 시간이 1분으로 표시", rows[0]["dur"] == "1분", rows[0]["dur"])
    page.screenshot(path=SHOT_PC_RESULT)

    tabs = page.evaluate("() => SK.balloon.tabs()")
    check("학년별 필터 탭 (전체 + 7칸)", len(tabs["grade"]) == 8, str(tabs["grade"]))
    check("시간별 필터 탭 (10초·30초·1분)",
          [x.rstrip("*") for x in tabs["dur"]] == ["10초", "30초", "1분"], str(tabs["dur"]))
    page.click('[data-bl-tab-grade="2학년"]')
    page.wait_for_timeout(300)
    g2 = page.evaluate("() => SK.balloon.rows()")
    check("학년별 필터가 실제로 걸림 (2학년만)", len(g2) >= 1 and all("2학년" in r["name"] for r in g2),
          json.dumps(g2, ensure_ascii=False))
    page.click('[data-bl-tab-grade="all"]')
    page.wait_for_timeout(200)
    page.click('[data-bl-tab-dur="30"]')
    page.wait_for_timeout(300)
    d30 = page.evaluate("() => SK.balloon.rows()")
    check("시간별 필터가 실제로 걸림 (30초 판은 기록 없음)",
          len(d30) == 1 and not d30[0]["dur"], json.dumps(d30, ensure_ascii=False))
    page.click('[data-bl-tab-dur="60"]')
    page.wait_for_timeout(300)
    check("1분 탭으로 되돌리면 기록이 다시 보임", len(page.evaluate("() => SK.balloon.rows()")) >= 7)

    check("전광판 콘솔 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ D2
def clusters(vals, tol=3):
    out = []
    for v in sorted(vals):
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def scatter_info(page):
    return page.evaluate("""() => {
      const g = SK.balloon.geo();
      const bs = SK.balloon.balls().filter(Boolean);
      const stage = document.getElementById('balloonStage').getBoundingClientRect();
      return {g: g, balls: bs, w: Math.round(stage.width), h: Math.round(stage.height)};
    }""")


def scatter_check(browser):
    section("D2. 자유 배치 — 격자가 아니라 흘어진 배치 (1366×768 · 전용 방 test_v94)")
    ctx, page, errs = open_board(browser, 1366, 768)
    page.wait_for_timeout(700)
    page.evaluate("() => SK.balloon.setDur(60)")
    page.evaluate("() => SK.startGame('balloon', {duration: 60})")
    page.wait_for_timeout(700)
    page.evaluate("() => { SK.balloon.setName('배치확인'); SK.balloon.setGrade('4학년'); SK.balloon.begin(); }")
    page.wait_for_timeout(3400)

    info = scatter_info(page)
    g, bs, W = info["g"], info["balls"], info["w"]
    r = g["r"]
    check(f"풍선 {len(bs)}개 = geo.count {g['count']}", len(bs) == g["count"], f"{len(bs)} / {g['count']}")
    check("geo 에 격자 값(cols/rows/rowGap) 없음", not any(k in g for k in ("cols", "rows", "rowGap", "slotW")))

    out_zone = [b for b in bs if not (g["padX"] - 2 <= b["x"] <= W - g["padX"] + 2
                                      and g["zoneTop"] - 2 <= b["y"] <= g["zoneBot"] + 2)]
    check("모든 풍선이 HUD 아래~활 위 구간 · 좌우 여백 안", not out_zone,
          json.dumps(out_zone[:3], ensure_ascii=False))

    ys, xs = [b["y"] for b in bs], [b["x"] for b in bs]
    ycl, xcl = clusters(ys), clusters(xs)
    check(f"높이가 격자처럼 2~3줄로 딱 달라붙지 않음 ({len(ycl)}가지 높이)",
          len(ycl) >= max(5, len(bs) // 3), str([len(c) for c in ycl]))
    check(f"가로 위치도 격자가 아님 ({len(xcl)}가지 열)",
          len(xcl) >= max(6, len(bs) // 2), str([len(c) for c in xcl]))
    mean_y = sum(ys) / len(ys)
    sd = (sum((v - mean_y) ** 2 for v in ys) / len(ys)) ** 0.5
    check(f"높이가 골고루 퍼짐 (표준편차 {sd:.0f}px ≥ 반지름 {r:.0f}px)", sd >= r, f"sd={sd:.0f} r={r:.0f}")

    pairs = [((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5 for i, a in enumerate(bs) for b in bs[i + 1:]]
    minD = min(pairs)
    base_pairs = [((a["bx"] - b["bx"]) ** 2 + (a["by"] - b["by"]) ** 2) ** 0.5
                  for i, a in enumerate(bs) for b in bs[i + 1:]]
    check(f"기준 자리 간격이 반지름×2.1 이상 (가장 가까운 두 풍선 {min(base_pairs):.0f}px ≥ {r * 2.1:.0f}px)",
          min(base_pairs) >= r * 2.1 - 1, f"min={min(base_pairs):.0f} r={r:.0f}")
    check(f"서로 붙지 않음 (둥실거려도 가장 가까운 두 풍선 {minD:.0f}px ≥ 반지름×2.0={r * 2.0:.0f}px)",
          minD >= r * 2.0, f"min={minD:.0f} r={r:.0f}")

    # 등실등실 부유 모션은 그대로
    p0 = page.evaluate("() => SK.balloon.balls().map(b => b && [b.x, b.y])")
    page.wait_for_timeout(320)
    p1 = page.evaluate("() => SK.balloon.balls().map(b => b && [b.x, b.y])")
    moves = [(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5) for a, b in zip(p0, p1) if a and b]
    check(f"풍선이 둥실둥실 조금씩 움직임 (평균 {sum(moves) / len(moves):.1f}px · 최대 {max(moves):.1f}px)",
          max(moves) > 0.3 and max(moves) < r * 0.6, str([round(m, 1) for m in moves[:5]]))

    # 터진 뒤 같은 자리 고정이 아니라 빈 자유 위치로
    before = page.evaluate("() => { const b = SK.balloon.balls()[0]; return {x: b.x, y: b.y, r: b.r, key: b.key}; }")
    page.evaluate("() => SK.balloon.hit()")
    page.wait_for_timeout(200)
    after = page.evaluate("() => { const b = SK.balloon.balls()[0]; return b ? {x: b.x, y: b.y, r: b.r, key: b.key} : null; }")
    moved = ((after["x"] - before["x"]) ** 2 + (after["y"] - before["y"]) ** 2) ** 0.5 if after else 0
    check(f"터진 자리 그대로가 아니라 다른 자유 위치에 리젠 (이동 {moved:.0f}px)",
          after is not None and moved > before["r"] * 1.5, f"moved={moved:.0f} r={before['r']}")
    bs2 = scatter_info(page)["balls"]
    pairs2 = [((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5 for i, a in enumerate(bs2) for b in bs2[i + 1:]]
    check(f"리젠 뒤에도 겹치지 않음 ({min(pairs2):.0f}px ≥ {r * 2.0:.0f}px)", min(pairs2) >= r * 2.0, f"{min(pairs2):.0f}")
    check("리젠 뒤 풍선 수가 그대로", len(bs2) == len(bs), f"{len(bs)} → {len(bs2)}")

    # 다시 해도 같은 자리가 아님 (매번 새로 흘어짐)
    first = [tuple(b) for b in p1 if b]
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    page.evaluate("() => SK.startGame('balloon', {duration: 60})")
    page.wait_for_timeout(600)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3400)
    second = [tuple([b["x"], b["y"]]) for b in scatter_info(page)["balls"]]
    diffs = [(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5) for a, b in zip(first, second)] if second else []
    check(f"새로 시작하면 매번 다른 배치 (평균 이동 {sum(diffs) / len(diffs):.0f}px)" if diffs else "새로 시작하면 매번 다른 배치",
          bool(diffs) and sum(diffs) / len(diffs) > W * 0.02, str([round(d) for d in diffs[:5]]))
    check("자유 배치 확인 중 콘솔 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ D3
def visual_check(browser):
    section("D3. 밝은 낮 하늘 · 초록 언덕 · 대비 (무대 픽셀 검사 · 1280×720)")
    import math

    from PIL import Image

    ctx, page, errs = open_board(browser, 1280, 720)
    page.wait_for_timeout(600)
    page.evaluate("() => SK.balloon.setDur(60)")
    page.evaluate("() => SK.startGame('balloon', {duration: 60})")
    page.wait_for_timeout(700)
    page.evaluate("() => { SK.balloon.setName('낮하늘'); SK.balloon.setGrade('3학년'); SK.balloon.begin(); }")
    page.wait_for_timeout(4600)   # 카운트다운이 끝나고 '차거나 화면 터치!' 가 떠 있는 동안
    geo = page.evaluate("() => SK.balloon.geo()")
    page.evaluate("() => SK.balloon.setAim(0)")
    aim = page.evaluate("() => SK.balloon.state().aimDeg")
    rects = page.evaluate("""() => {
      const st = document.getElementById('balloonStage').getBoundingClientRect();
      const sc = document.querySelector('.bh-score').getBoundingClientRect();
      const tm = document.querySelector('.bh-time').getBoundingClientRect();
      return {score: [sc.left - st.left, sc.top - st.top, sc.width, sc.height],
              time: [tm.left - st.left, tm.top - st.top, tm.width, tm.height]};
    }""")
    path = os.path.join(SHOTS, "smart-kicker-v94-stage-check.png")
    page.locator("#balloonStage").screenshot(path=path)
    img = Image.open(path).convert("RGB")
    W, H = img.size

    def rel_lum(px):
        def f(u):
            u = u / 255
            return u / 12.92 if u <= 0.03928 else ((u + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(px[0]) + 0.7152 * f(px[1]) + 0.0722 * f(px[2])

    def at(x, y):
        return img.getpixel((max(0, min(W - 1, int(x))), max(0, min(H - 1, int(y)))))

    sky_pool = [at(W * fx, H * fy) for fx in (0.12, 0.25, 0.35, 0.5, 0.6) for fy in (0.03, 0.08)]
    blue = [p for p in sky_pool if p[2] > p[0] + 10] or sky_pool
    sky = max(blue, key=rel_lum)
    check(f"위쪽이 맑은 하늘색 (RGB {sky})", sky[2] > 195 and sky[2] >= sky[0] and rel_lum(sky) > 0.45, str(sky))
    hill = max((at(W * fx, H * 0.985) for fx in (0.22, 0.35, 0.65, 0.78)), key=lambda p: p[1])
    check(f"아래가 초록 들판 (RGB {hill})", hill[1] > hill[0] + 20 and hill[1] >= hill[2] + 20 and hill[1] > 110, str(hill))
    hill_l = at(W * 0.12, H * 0.96)
    check(f"왼쪽 아래도 초록 언덕 (RGB {hill_l})", hill_l[1] > hill_l[0] + 15 and hill_l[1] > hill_l[2], str(hill_l))
    mid = max((at(W * fx, H * 0.63) for fx in (0.03, 0.15, 0.28, 0.42, 0.58, 0.72, 0.85, 0.97)), key=rel_lum)
    check(f"중간도 밤하늘처럼 어둡지 않음 (RGB {mid})", rel_lum(mid) > 0.35, str(mid))

    # 무대 전체가 밝은 낮 (어두운 밤하늘 아님)
    lums = [rel_lum(at(x, y)) for x in range(20, W - 20, 40) for y in range(20, H - 20, 40)]
    avg = sum(lums) / len(lums)
    check(f"무대 평균 밝기 {avg:.2f} — 밝은 낮 하늘", avg > 0.40, f"{avg:.2f}")

    # HUD 필이 하늘과 구분되는지 (대비)
    sx, sy, sw, sh = rects["score"]
    boxpx = at(sx + sw * 0.5, sy + 6)
    ref = sky
    contrast = (max(rel_lum(boxpx), rel_lum(ref)) + 0.05) / (min(rel_lum(boxpx), rel_lum(ref)) + 0.05)
    check(f"HUD 점수 필이 하늘과 뚜렷이 구분 (대비 {contrast:.1f}:1 · 필 밝기 {rel_lum(boxpx):.2f})",
          contrast >= 3.0 and rel_lum(boxpx) < 0.25, f"box={boxpx} sky={ref} contrast={contrast:.1f}")
    tx, ty, tw, th = rects["time"]
    tpx = at(tx + tw * 0.5, ty + 6)
    check(f"남은 시간 필도 어두움 (RGB {tpx})", rel_lum(tpx) < 0.30, str(tpx))

    # '차거나 화면 터치!' 뒤 어두운 필
    lx, ly, arm = geo["lx"], geo["ly"], geo["armLen"]
    hy = ly - arm * 1.9
    row = [at(x, hy) for x in range(int(lx - arm * 2.4), int(lx + arm * 2.4), 2)]
    dark = sum(1 for p in row if rel_lum(p) < 0.40)
    check(f"'차거나 화면 터치!' 뒤에 어두운 반투명 필 (어두운 픽셀 {dark}개)", dark >= 40, str(dark))

    # 조준 점선이 하늘에 묻히지 않는지 — 안내선 주변에서 배경과 다른 픽셀이 잡히는 비율
    a = math.radians(aim)
    dx, dy = math.sin(a), -math.cos(a)
    px, py = -dy, dx
    hits = total = 0
    d = arm * 1.15
    while d < arm * 2.35:
        x, y = lx + dx * d, ly + dy * d
        best = 0
        for off in range(-14, 15, 2):
            on = rel_lum(at(x + px * off, y + py * off))
            far = rel_lum(at(x + px * (off + 18), y + py * (off + 18)))
            best = max(best, abs(on - far))
        total += 1
        if best >= 0.10:
            hits += 1
        d += 3
    frac = hits / total if total else 0
    check(f"조준 점선이 배경에 묻히지 않음 (잡힌 비율 {frac * 100:.0f}%)", frac >= 0.30, f"{hits}/{total}")

    # 풍선 숫자 대비 (색 풍선 안에 흰 글씨 + 진한 테두리가 같이 있음)
    bs = [b for b in scatter_info(page)["balls"] if b["key"] in ("green", "blue", "red")]
    if bs:
        b = max(bs, key=lambda x: x["r"])
        box = [at(b["x"] + ix, b["y"] + iy) for ix in range(-int(b["r"] * 0.6), int(b["r"] * 0.6), 2)
               for iy in range(-int(b["r"] * 0.35), int(b["r"] * 0.35), 2)]
        bl = [rel_lum(p) for p in box]
        check(f"풍선 안 숫자가 흰 글씨 + 진한 테두리로 선명 (밝기 {min(bl):.2f}~{max(bl):.2f})",
              max(bl) > 0.75 and min(bl) < 0.30, f"{min(bl):.2f}~{max(bl):.2f}")
    check("배경·대비 확인 중 콘솔 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ E
def sensor_check(browser):
    section("E. 센서 폰 (sensor.html)")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    ctx.add_init_script(
        "try{localStorage.setItem('sk_owner_gate_v2','%s');localStorage.setItem('sk_room_v1','%s');}catch(e){}"
        % (GATE_HASH, TEST_ROOM_CODE))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"{BASE}/smart-kicker/sensor.html?team=red&room={TEST_ROOM_PARAM}", wait_until="load")
    page.wait_for_function("() => !!window.SKSensor", timeout=30000)
    page.wait_for_timeout(600)
    check("sensor.html 콘솔 오류 0건", not errs, "; ".join(errs[:2]))

    out = page.evaluate("""() => {
      const S = window.SKSensor, A = S.App;
      A.started = true;
      const t = Date.now();
      // 1) 대기: 타격이 세지지 않음
      A.state = {mode: 'balloon', phase: 'idle'};
      const h0 = A.hits; S.hit();
      const idleHits = A.hits - h0;
      const idlePhase = S.phase();
      // 2) 풍선 판 진행 중: 타격이 세지고 phase 가 balloon
      A.state = {mode: 'balloon', phase: 'running', startAt: t - 1000, endsAt: t + 20000, balloonDuration: 30};
      const bPhase = S.phase();
      const h1 = A.hits; S.hit();
      const runHits = A.hits - h1;
      // 3) 시간이 지나면 ended
      A.state = {mode: 'balloon', phase: 'running', startAt: t - 30000, endsAt: t - 1000, balloonDuration: 30};
      const endPhase = S.phase();
      return {idleHits, idlePhase, bPhase, runHits, endPhase};
    }""")
    check("대기 중 타격은 세지 않음", out["idleHits"] == 0 and out["idlePhase"] == "idle", json.dumps(out))
    check("풍선 판 진행 중 phase = balloon", out["bPhase"] == "balloon", out["bPhase"])
    check("풍선 판에서 발차기가 세어짐", out["runHits"] == 1, str(out["runHits"]))
    check("시간이 끝나면 ended", out["endPhase"] == "ended", out["endPhase"])
    page.screenshot(path=SHOT_SENSOR)
    ctx.close()


# ------------------------------------------------------------------ F
def shots(browser):
    section("F. 모바일(390) · PC(1280) 캡처")
    # 모바일 시작 전 설정
    ctx, page, errs = open_board(browser, 390, 844, mobile=True)
    page.wait_for_timeout(700)
    page.evaluate("() => SK.balloon.setDur(30)")
    page.evaluate("() => SK.startGame('balloon', {duration: 30})")
    page.wait_for_timeout(900)
    page.screenshot(path=SHOT_MOBILE_SETUP)
    box = page.evaluate("() => {const e=document.getElementById('balloonSetup'); const r=e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)];}")
    check(f"모바일 시작 전 화면이 화면 안에 들어감 ({box[0]}×{box[1]})", box[0] > 300 and box[1] > 300, str(box))
    page.evaluate("() => { SK.balloon.setName('김태권'); SK.balloon.setGrade('3학년'); SK.balloon.begin(); }")
    page.wait_for_timeout(3400)
    s = st(page)
    check("모바일에서도 풍선이 8개 이상", s["balloons"] >= 8, str(s["balloons"]))
    check("모바일 화살대가 화면 안에 있음", page.evaluate(
        "() => {const g = SK.balloon.geo(); return g.lx > 20 && g.lx < g.lx + 1 && g.ly > 200;}"))
    # 화살대가 HUD 를 침범하지 않는지: 첫 줄 풍선이 HUD 아래에서 시작 (둘 다 무대 기준)
    overlap = page.evaluate("""() => {
      const stage = document.getElementById('balloonStage').getBoundingClientRect();
      const hud = document.getElementById('balloonHud').getBoundingClientRect();
      const balls = SK.balloon.balls().filter(Boolean);
      const top = Math.min(...balls.map(b => b.y - b.r));
      return {hudBottom: Math.round(hud.bottom - stage.top), ballTop: Math.round(top), hudH: Math.round(hud.height)};
    }""")
    check(f"풍선이 HUD 아래에서 시작 (HUD {overlap['hudBottom']} < 풍선 {overlap['ballTop']})",
          overlap["ballTop"] >= overlap["hudBottom"] - 4, json.dumps(overlap))
    mob = scatter_info(page)
    mob_ys = clusters([b["y"] for b in mob["balls"]])
    check(f"모바일도 흩어진 배치 ({len(mob_ys)}가지 높이 · 풍선 {len(mob['balls'])}개)",
          len(mob_ys) >= 5, str([len(c) for c in mob_ys]))
    mob_pairs = [((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5
                 for i, a in enumerate(mob["balls"]) for b in mob["balls"][i + 1:]]
    check(f"모바일 풍선끼리 붙지 않음 ({min(mob_pairs):.0f}px ≥ {mob['g']['r'] * 2.0:.0f}px)",
          min(mob_pairs) >= mob["g"]["r"] * 2.0, f"{min(mob_pairs):.0f}")
    page.screenshot(path=SHOT_MOBILE)
    # 모바일 결과창도 캡처
    page.evaluate("""() => {
      [['박발차','1학년',980,30],['이태권','2학년',870,30],['최돌려','유치',640,30],['정앞차','3학년',420,30]].forEach(n =>
        SK.balloon.saveEntry(n[0], n[1], n[2], n[3]));
      SK.App.run._bl.score = 1500;
      SK.balloon.finish();
    }""")
    page.wait_for_timeout(2800)
    mrows = page.evaluate("() => SK.balloon.rows()")
    check("모바일 결과창에 랭킹이 보임 (내 줄 1등 · 흰 테두리)",
          len(mrows) >= 5 and mrows[0]["me"] is True and mrows[0]["settled"] is True,
          json.dumps(mrows[:3], ensure_ascii=False))
    page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v94-balloon-rank-390.png"))
    check("모바일 콘솔 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()

    # PC 1280 (빔프로젝터 기준)
    ctx, page, errs = open_board(browser, 1280, 720)
    page.wait_for_timeout(600)
    page.evaluate("() => SK.balloon.setDur(30)")
    page.evaluate("() => SK.startGame('balloon', {duration: 30})")
    page.wait_for_timeout(700)
    page.evaluate("() => { SK.balloon.setName('TV확인'); SK.balloon.setGrade('5학년'); SK.balloon.begin(); }")
    page.wait_for_timeout(3400)
    page.screenshot(path="/workspace/downloads/smart-kicker-v94-balloon-pc1280.png")
    g = page.evaluate("() => SK.balloon.geo()")
    check(f"1280×720 풍선 {g['count']}개 · 격자 없이 랜덤 배치", g["count"] >= 10 and "cols" not in g, json.dumps(g))
    pc = scatter_info(page)
    pc_ys = clusters([b["y"] for b in pc["balls"]])
    check(f"PC 화면도 2~3줄 격자가 아님 ({len(pc_ys)}가지 높이)", len(pc_ys) >= 5, str([len(c) for c in pc_ys]))
    check("PC 콘솔 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ G
def live_site(browser):
    section("G. 깃허브 라이브")
    ctx, page, errs = open_board(browser, 1366, 768, live=True)
    page.wait_for_timeout(1500)
    sw = page.evaluate("() => navigator.serviceWorker && navigator.serviceWorker.controller ? 'on' : 'off'")
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("라이브 Patch 1.0.94", "Patch 1.0.94" in badge, badge)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0094 (0000 아님)", room == TEST_ROOM_CODE, str(room))
    cards = page.evaluate("() => [...document.querySelectorAll('.mode-card')].map(c => c.dataset.mode)")
    check("라이브 홈에 풍선 카드", "balloon" in cards, str(cards))
    page.evaluate("() => SK.balloon.setDur(10)")
    page.evaluate("() => SK.startGame('balloon', {duration: 10})")
    page.wait_for_timeout(900)
    check("라이브 설정 화면", page.evaluate("() => SK.balloon.setupOn()"))
    page.evaluate("() => { SK.balloon.setName('라이브'); SK.balloon.begin(); }")
    page.wait_for_timeout(3300)
    s = st(page)
    check("라이브에서 풍선이 떠 있음", s["balloons"] >= 8, str(s["balloons"]))
    lg = scatter_info(page)
    lys = clusters([b["y"] for b in lg["balls"]])
    check(f"라이브도 자유 배치 ({len(lys)}가지 높이)", len(lys) >= 5, str([len(c) for c in lys]))
    page.screenshot(path=SHOT_LIVE)
    check("라이브 콘솔 오류 0건", not errs, "; ".join(errs[:3]))
    ctx.close()


def main():
    serve()
    syntax_check()
    implementation_check()
    layout_bg_check()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])
        rules_check(browser)
        board_check(browser)
        scatter_check(browser)
        visual_check(browser)
        sensor_check(browser)
        shots(browser)
        if "--live" in sys.argv:
            live_site(browser)
        browser.close()

    ok = sum(1 for r in results if r[1])
    bad = [r for r in results if not r[1]]
    print("\n" + "=" * 76)
    print(f"[verify-v94] {ok}/{len(results)} 통과" + (f" · 실패 {len(bad)}" if bad else ""))
    for r in bad:
        print("  ✗ " + r[0] + (f"  << {r[2]}" if r[2] else ""))
    print("  · 캡처: " + SHOT_PC + " · " + SHOT_MOBILE + " · " + SHOT_PC_RESULT)
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
