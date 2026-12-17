#!/usr/bin/env python3
"""SMART KICKER v107 — 🎈 발사 재장전 1초 · 개인전 스타일 결과창 · 🔍 대왕 풍선
================================================================================
2026-12-17 사용자 요청 (v106 뒤):
  1. "풍선터트리기 화살 발사타이밍이 좀 빠름 발차기 연속으로 차면 거의 연타라고 생각될정도로 빠름"
     → BALLOON_RELOAD_MS 500 → 1000 · BALLOON_RAPID_RELOAD_MS 80 → 220
  2. "결과창이 자기등수만 뜸, 개인전처럼 결과창 나오게 해야함"
     → #balloonOver(1인)·#balloonVsOver(청홍) 모두 스피드 랭킹과 같은
        `학년 등수 | 전체 등수` 3줄(위·나·아래) 스포트라이트
  3. "풍선 아이템에 맞추면 5초정도 풍선크기가 커지는걸로 (폭탄풍선의 크기는 그대로!)"
     → 🔍 대왕 풍선 아이템 (5초, 점수 풍선만 1.5배) + 🎈 풍선 종류 카드/미리보기

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v107-balloon-results.py [--live] [--only=A,B,C,D,L]
"""
import json
import os
import re
import sys
import threading
import http.server
import socketserver

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8907
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM = "0107"                      # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_SOLO = os.path.join(SHOTS, "smart-kicker-v107-solo-result-1280.png")
SHOT_VS = os.path.join(SHOTS, "smart-kicker-v107-vs-result-1280.png")
SHOT_TYPES = os.path.join(SHOTS, "smart-kicker-v107-types-big-1280.png")
SHOT_390 = os.path.join(SHOTS, "smart-kicker-v107-vs-result-390.png")
SHOT_SOLO_390 = os.path.join(SHOTS, "smart-kicker-v107-solo-result-390.png")

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 78 + "\n" + t + "\n" + "=" * 78)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WS, **kw)


class Srv(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve():
    srv = Srv(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


SEED = [("김민준", "3학년", 2400), ("이서연", "3학년", 2600), ("박도윤", "1학년", 900),
        ("최지우", "2학년", 1500), ("정하준", "3학년", 1800), ("강예은", "4학년", 3000),
        ("윤시우", "1학년", 700), ("임서준", "2학년", 1200), ("한지민", "3학년", 2100),
        ("오유나", "4학년", 2700), ("서준혁", "3학년", 2000), ("문채원", "2학년", 1600)]


def open_page(browser, w=1280, h=720, mobile=False, live=False):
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
    page.wait_for_timeout(700)
    return ctx, page, errs


def seed_entries(page):
    page.evaluate("() => { try { SK.App.roomRef.child('balloonRanks').remove(); } catch(e){} }")
    page.wait_for_timeout(500)
    page.evaluate("(seed) => seed.map(s => SK.balloon.saveEntry(s[0], s[1], s[2], 30).id)", SEED)
    page.wait_for_timeout(1400)


def play_solo(page, hits=6):
    page.evaluate("() => { SK.balloon.setMode('solo'); SK.balloon.setGrade('3학년');"
                  " SK.balloon.setName('나래'); SK.balloon.start(30); }")
    page.wait_for_timeout(700)
    page.evaluate("(n) => { for (let i=0;i<n;i++) { SK.balloon.setTypeAt(0,'red'); SK.balloon.hit(null); } }", hits)


def play_vs(page, red=9, blue=5):
    page.evaluate("() => { SK.balloon.setMode('versus');"
                  " SK.balloon.setTeam('red','민준'); SK.balloon.setTeamGrade('red','3학년');"
                  " SK.balloon.setTeam('blue','서연'); SK.balloon.setTeamGrade('blue','3학년');"
                  " SK.balloon.start(30); }")
    page.wait_for_timeout(800)
    page.evaluate("(n) => { for (let i=0;i<n;i++) { SK.balloon.setTypeAt(0,'red','red'); SK.balloon.hit(null,'red'); } }", red)
    page.evaluate("(n) => { for (let i=0;i<n;i++) { SK.balloon.setTypeAt(0,'blue','blue'); SK.balloon.hit(null,'blue'); } }", blue)


OVERFLOW_JS = """(ids) => {
  const o = document.getElementById(ids[1]);
  const w = document.getElementById(ids[0]);
  const doc = document.scrollingElement;
  const rects = Array.prototype.map.call(w.querySelectorAll('.rbd-spot,.rbd-hero,.rbd-bandtitle,.rbd-p-head'),
    el => { const r = el.getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom]; });
  return {
    over: [o.scrollWidth - o.clientWidth, o.scrollHeight - o.clientHeight],
    wrap: w ? [w.scrollWidth - w.clientWidth, w.scrollHeight - w.clientHeight] : [0, 0],
    bodyX: doc.scrollWidth - innerWidth,
    minL: rects.length ? Math.min.apply(null, rects.map(r => r[0])) : null,
    maxR: rects.length ? Math.max.apply(null, rects.map(r => r[1])) : null,
    vw: innerWidth, vh: innerHeight
  };
}"""


# ---------------------------------------------------------------- A
def syntax_check():
    section("A. 문법 · 버전 (v107)")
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
            esprima.parseScript(read(f))
            ok, err = True, ""
        except Exception as e:
            ok, err = False, str(e)
        check(f"{f} 문법", ok, err[:200])
    check("sw.js CACHE = smartkick-v107", "smartkick-v107" in read("sw.js"))
    check("index.html Patch 1.0.107 배지", "Patch 1.0.107" in html)
    check("index.html 스크립트 ?v=107",
          "js/core.js?v=107" in html and "js/sfx.js?v=107" in html and "js/owner-gate.js?v=107" in html)
    sensor = read("sensor.html")
    check("sensor.html Patch 1.0.107 · ?v=107",
          "Patch 1.0.107" in sensor and "js/core.js?v=107" in sensor)
    check("sw.js precache ?v=107", "./js/core.js?v=107" in read("sw.js"))
    check("예전 v106 표기 없음",
          "1.0.106" not in html and "smartkick-v106" not in read("sw.js")
          and "?v=106" not in sensor and "?v=106" not in html)
    check("README: v107 기록", "🔍 대왕 풍선 (v107)" in read("README.md")
          and "발사 재장전 1초 (v107)" in read("README.md"))


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    core = read("js/core.js")
    html = read("index.html")

    check("1) core: BALLOON_RELOAD_MS = 1000", "var BALLOON_RELOAD_MS = 1000;" in core)
    check("1) core: BALLOON_RAPID_RELOAD_MS = 220", "var BALLOON_RAPID_RELOAD_MS = 220;" in core)
    check("1) index: 폴백도 1000 · 220",
          "C.BALLOON_RELOAD_MS || 1000" in html and "C.BALLOON_RAPID_RELOAD_MS || 220" in html)
    check("1) 예전 500 · 80 상수 없음",
          "var BALLOON_RELOAD_MS = 500;" not in core and "var BALLOON_RAPID_RELOAD_MS = 80;" not in core)

    check("2) index: 스포트라이트 부품 사용 (rbd-spotcols·rbd-spot)",
          ".rbd-spotcols{" in html and "function blSpotCol(" in html and "function blSpotRow(" in html)
    check("2) index: 1인 결과창에 스포트라이트 자리", 'class="bl-spotwrap bl-spotscope" id="balloonSoloSpot"' in html)
    check("2) index: 청홍 결과창에 스포트라이트 자리", 'class="rbd-players bl-spotscope" id="balloonVsPlayers"' in html)
    check("2) index: 청홍 코너 저장 id 남기기", "S.vsIds" in html and "saveEntry(teamNames.red" in html)
    check("2) index: 결과창 버튼(순위표·다시하기·메인)",
          'id="balloonOverBoard"' in html and 'id="balloonAgain"' in html and 'id="balloonOverHome"' in html
          and 'id="balloonVsBoard"' in html and 'id="balloonVsAgain"' in html and 'id="balloonVsHome"' in html)
    check("2) index: 예전 '전체 순위' 목록은 결과창에서 제거", 'id="balloonRankList"' not in html)
    check("2) index: 룰렛을 결과창 판에서도 굴림", "function rollSpot(" in html and "rbdReelStart(function ()" in html)
    check("2) index: 결과창을 보인 뒤 룰렛", html.index("syncOverlays(run);\n        rollSpot(run);") > 0)

    check("3) core: 대왕 풍선 타입(노란 아이템·5초)",
          "big:      { key: 'big',      kind: 'item',  score: 0,    weight: 2,  label: '대왕 풍선', color: '#f0b400', icon: '🔍', seconds: 5 }" in core)
    check("3) core: BALLOON_BIG_MULT 1.5 · BALLOON_BIG_MS 5000",
          "var BALLOON_BIG_MULT = 1.5;" in core and "var BALLOON_BIG_MS = 5000;" in core)
    check("3) core: 점수 풍선만 배율 (balloonBigScale)",
          "function balloonBigScale(active, kind, grow)" in core and "kind !== 'score'" in core)
    check("3) core: 종류 목록에 big 포함", "'rapid', 'big', 'timebomb'" in core)
    check("3) core: 이미 떠 있으면 big 제외 (allowBig)",
          "allowBig" in core and "pool[i].key === 'big'" in core)
    check("3) index: 반지름 한 곳에서 계산 (ballR)",
          "function ballR(b, lane, t)" in html and "var r = ballR(b, lane, t);" in html
          and "var rr = ballR(b, lane, t) * 0.95;" in html
          and "needGap(G, ballR(a, lane), ballR(b, lane))" in html)
    check("3) index: 맞히면 5초 (lane.bigUntil)", "lane.bigUntil = t + C.num(type.seconds, 5) * 1000;" in html)
    check("3) index: HUD 칩 '풍선 확대'", "🔍 <span class=\"lbl\">풍선 확대</span>" in html)
    check("3) index: 청홍 코너별 big 칩", "out.redBig" in html and "out.blueBig" in html)
    check("3) 안내 카드 목록에 big", "keys: ['triple', 'guide', 'rapid', 'big']" in html)
    check("3) 안내 카드 설명 · 캡션",
          "big: '5초 · 풍선 커짐'" in html
          and "big: '🔍 대왕 풍선 — 5초 동안 점수 풍선만 1.5배로 커져요 · 💣 폭탄 크기는 그대로!'" in html)
    check("3) 안내 미니 캔버스 장면 (big)", "big: function (c, lt) {" in html and "폭탄 그대로" in html)
    check("3) 아이템 풍선 그림 (돋보기)", "} else if (key === 'big') {" in html)
    check("3) 효과음 bigGet", "bigGet: function ()" in read("js/sfx.js"))


# ---------------------------------------------------------------- C
def local_check(browser):
    section("C. 브라우저 확인 (로컬 1280×720)")
    ctx, page, errs = open_page(browser, 1280, 720)
    seed_entries(page)

    # ---- 1) 재장전 1초
    page.evaluate("() => { SK.balloon.setMode('solo'); SK.balloon.setName('나래'); SK.balloon.start(60); }")
    page.wait_for_function("() => SK.balloon.state() && SK.balloon.state().phase === 'running'", timeout=12000)
    page.wait_for_timeout(300)
    st = page.evaluate("() => SK.balloon.state()")
    check("C1 방금 시작한 판이 달리는 중", st and st["phase"] == "running", str(st and st["phase"]))
    reload_ms = page.evaluate("() => SK.balloon.state().reloadMs")
    check("C1 장전 시간 = 1000ms", reload_ms == 1000, str(reload_ms))
    first = page.evaluate("() => SK.balloon.shoot('red')")
    left = page.evaluate("() => SK.balloon.state().reloadLeft")
    check("C1 발사 성공", first is True, str(first))
    check("C1 발사 직후 장전 남은 시간 ≈ 1초", 940 <= left <= 1000, str(left))
    again = page.evaluate("() => SK.balloon.shoot('red')")
    check("C1 바로 다시 차면 안 나감 (연타 차단)", again is False, str(again))
    page.wait_for_timeout(560)
    mid = page.evaluate("() => SK.balloon.shoot('red')")
    check("C1 0.56초 뒤에도 아직 장전 중 (0.5초였다면 나갔을 시점)", mid is False, str(mid))
    page.wait_for_timeout(620)
    later = page.evaluate("() => SK.balloon.shoot('red')")
    check("C1 1.18초 뒤에는 다시 발사", later is True, str(later))

    # ---- ⚡ 속사 0.22초
    page.evaluate("() => SK.balloon.hit('rapid')")
    page.wait_for_timeout(120)
    st = page.evaluate("() => SK.balloon.state()")
    check("C1 ⚡ 속사 중", st["rapid"] > 0, str(st["rapid"]))
    check("C1 속사 중 장전 = 220ms", st["reloadMs"] == 220, str(st["reloadMs"]))
    page.wait_for_function("() => SK.balloon.state().loaded === true", timeout=4000)
    shot1 = page.evaluate("() => SK.balloon.shoot('red')")
    page.wait_for_timeout(250)
    shot2 = page.evaluate("() => SK.balloon.shoot('red')")
    check("C1 속사는 0.25초면 다시 발사", shot1 is True and shot2 is True, f"{shot1} / {shot2}")

    # ---- 3) 🔍 대왕 풍선
    page.evaluate("() => { SK.balloon.setTypeAt(0,'big'); SK.balloon.setTypeAt(1,'bomb200');"
                  " SK.balloon.setTypeAt(2,'green'); }")
    page.wait_for_timeout(200)
    hit = page.evaluate("() => SK.balloon.hit('big')")
    page.wait_for_timeout(420)
    check("C3 대왕 풍선을 맞혔다", hit and hit["key"] == "big", str(hit))
    st = page.evaluate("() => SK.balloon.state()")
    check("C3 효과 5초 (남은 4~5초)", st["big"] >= 4, str(st["big"]))
    check("C3 배율 상수 1.5", st["bigMult"] == 1.5, str(st["bigMult"]))
    radii = page.evaluate("() => SK.balloon.radii()")
    score = [b for b in radii if b["kind"] == "score"]
    bombs = [b for b in radii if b["kind"] in ("bomb", "time")]
    ratios = [round(b["eff"] / b["r"], 2) for b in score]
    check("C3 점수 풍선은 1.5배로 그려짐", score and all(1.45 <= x <= 1.52 for x in ratios), str(ratios))
    exact = [abs(b["eff"] - b["r"] * 1.5) < 0.02 for b in score]
    check("C3 점수 풍선 반지름 = 기본×1.5 (정확히)", score and all(exact), str([(b["r"], b["eff"]) for b in score]))
    check("C3 폭탄 반지름은 그대로", bombs and all(abs(b["eff"] - b["r"]) < 0.01 for b in bombs),
          str([(b["label"], b["r"], b["eff"]) for b in bombs]))
    chips = page.evaluate("() => (document.getElementById('balloonChips')||{}).textContent||''")
    check("C3 HUD 에 '풍선 확대' 칩 + 남은 초", "풍선 확대" in chips and "초" in chips, chips[:80])
    page.wait_for_timeout(5200)
    st2 = page.evaluate("() => SK.balloon.state()")
    check("C3 5초 뒤 효과 끝", st2["big"] == 0, str(st2["big"]))
    radii2 = page.evaluate("() => SK.balloon.radii()")
    check("C3 끝나면 모두 원래 크기", all(abs(b["eff"] - b["r"]) < 0.01 for b in radii2),
          str([(b["label"], b["r"], b["eff"]) for b in radii2]))

    # ---- 청홍: 맞힌 코너만
    page.evaluate("() => { SK.balloon.setMode('versus'); SK.balloon.setTeam('red','민준');"
                  " SK.balloon.setTeam('blue','서연'); SK.balloon.start(60); }")
    page.wait_for_function("() => SK.balloon.state() && SK.balloon.state().phase === 'running'", timeout=12000)
    page.wait_for_timeout(300)
    page.evaluate("() => SK.balloon.setTypeAt(0,'big','red')")
    page.wait_for_timeout(150)
    page.evaluate("() => SK.balloon.hit('big','red')")
    page.wait_for_timeout(400)
    st = page.evaluate("() => SK.balloon.state()")
    check("C3 청홍: 홍코너만 확대", st["redBig"] >= 4, str(st.get("redBig")))
    check("C3 청홍: 청코너는 그대로", st["blueBig"] == 0, str(st.get("blueBig")))
    r_red = page.evaluate("() => SK.balloon.radii('red')")
    r_blue = page.evaluate("() => SK.balloon.radii('blue')")
    check("C3 청홍: 청코너 풍선 반지름 변화 없음",
          r_blue and all(abs(b["eff"] - b["r"]) < 0.01 for b in r_blue),
          str([(b["label"], b["r"], b["eff"]) for b in r_blue]))
    red_score = [b for b in r_red if b["kind"] == "score"]
    red_bomb = [b for b in r_red if b["kind"] in ("bomb", "time")]
    check("C3 청홍: 홍코너 점수 풍선은 1.5배",
          red_score and all(1.45 <= b["eff"] / b["r"] <= 1.52 for b in red_score),
          str([(b["label"], b["r"], b["eff"]) for b in red_score]))
    check("C3 청홍: 홍코너 폭탄은 그대로",
          all(abs(b["eff"] - b["r"]) < 0.01 for b in red_bomb),
          str([(b["label"], b["r"], b["eff"]) for b in red_bomb]))

    # ---- 2) 1인 결과창
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(500)
    play_solo(page)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    card = spot["cards"][0] if spot["cards"] else None
    check("C2 1인 결과창이 떠 있음", spot["on"] and card is not None, str(spot["on"]))
    check("C2 1인 결과창: 학년·전체 두 칸", card and card["hasGrade"] and set(card["bands"].keys()) == {"grade", "all"},
          str(card and list(card["bands"].keys())))
    for band in ("grade", "all"):
        rows = (card or {}).get("bands", {}).get(band, [])
        check(f"C2 1인 결과창 {band}: 3줄 (위·나·아래)", len(rows) == 3, str(len(rows)))
        check(f"C2 1인 결과창 {band}: 내 줄 강조", any(r["me"] for r in rows), str([r["text"][:16] for r in rows]))
    all_rows = card["bands"]["all"]
    check("C2 1인 결과창: 전체 줄에 이름·점수",
          all(("점" in r["text"]) for r in all_rows if not r["empty"]),
          str([r["text"][:24] for r in all_rows]))
    check("C2 1인 결과창: 큰 등수 = 내 등수 (전체)",
          "등" in card["heroAll"] and card["heroAll"].strip() != "—", card["heroAll"])
    check("C2 1인 결과창: 학년 등수도 채워짐", "등" in card["heroGrade"], card["heroGrade"])
    final_score = page.evaluate("() => (document.getElementById('balloonFinalScore')||{}).textContent||''")
    check("C2 1인 결과창: 큰 점수판에 내 점수", final_score.replace(',', '').isdigit() and final_score != "0",
          final_score)
    check("C2 1인 결과창: 이름", card["name"] == "나래", card["name"])
    check("C2 1인 결과창: 룰렛(파친코) 사용", page.evaluate("() => document.querySelectorAll('#balloonSoloSpot .rbd-reel').length") >= 1)
    check("C2 1인 결과창: 등수 3줄 머리(칸 제목)",
          page.evaluate("() => Array.prototype.map.call(document.querySelectorAll('#balloonSoloSpot .rbd-scope'), e=>e.textContent.trim())")
          == ["🎓 3학년 등수", "🏆 전체 등수"],
          str(page.evaluate("() => Array.prototype.map.call(document.querySelectorAll('#balloonSoloSpot .rbd-scope'), e=>e.textContent.trim())")))
    for bid, label in (("balloonOverBoard", "순위표 보기"), ("balloonAgain", "다시 하기"), ("balloonOverHome", "메인 모드 선택")):
        check(f"C2 1인 결과창 버튼 {label}", page.evaluate(f"() => !!document.getElementById('{bid}')"))
    ov = page.evaluate(OVERFLOW_JS, ["balloonSoloSpot", "balloonOver"])
    check("C2 1280 1인 결과창 넘침 0", ov["over"] == [0, 0] and ov["wrap"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    page.screenshot(path=SHOT_SOLO)
    print("    저장:", SHOT_SOLO)
    # 결과창의 [🏆 순위표 보기] 가 실제로 순위표를 여는지
    page.click("#balloonOverBoard")
    page.wait_for_timeout(700)
    board = page.evaluate("() => SK.balloon.board()")
    check("C2 1인 결과창 [순위표 보기] → 순위표 열림", board["on"], str(board["on"]))
    check("C2 순위표는 방금 판 시간대(30초)", board["durLabel"] == "30초", board["durLabel"])
    check("C2 순위표에 기록이 보임", board["rowCount"] > 0, str(board["rowCount"]))
    page.evaluate("() => SK.balloon.boardClose()")
    page.wait_for_timeout(400)
    check("C2 순위표를 닫으면 결과창으로 돌아옴",
          page.evaluate("() => document.body.classList.contains('balloon-over-on') && !document.body.classList.contains('balloon-board-on')"))

    # ---- 2) 청홍 결과창
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    play_vs(page)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    cards = spot["cards"]
    check("C2 청홍 결과창: 두 코너 카드", len(cards) == 2, str(len(cards)))
    check("C2 청홍: 홍·청 카드 id", [c["id"] for c in cards] == ["balloonVsCardRed", "balloonVsCardBlue"],
          str([c["id"] for c in cards]))
    check("C2 청홍: 이긴 코너 한 곳만 금색 + 👑",
          sum(1 for c in cards if c["win"]) == 1 and sum(1 for c in cards if c["crown"] == "👑") == 1,
          json.dumps([(c["team"], c["win"], c["crown"]) for c in cards], ensure_ascii=False))
    for c in cards:
        check(f"C2 청홍 {c['team']}: 학년|전체 두 칸", c["hasGrade"] and set(c["bands"].keys()) == {"grade", "all"},
              str(list(c["bands"].keys())))
        for band in ("grade", "all"):
            rows = c["bands"].get(band, [])
            check(f"C2 청홍 {c['team']} {band}: 3줄 + 내 줄", len(rows) == 3 and any(r["me"] for r in rows),
                  str([(r["text"][:12], r["me"]) for r in rows]))
        check(f"C2 청홍 {c['team']}: 점수 표시", c["score"].endswith("점") and c["score"] != "0점", c["score"])
        check(f"C2 청홍 {c['team']}: 이름·학년", c["name"] in ("민준", "서연") and "학년" in c["grade"],
              c["name"] + " / " + c["grade"])
    check("C2 청홍: 두 코너 모두 랭킹 저장(내 줄 있음)",
          page.evaluate("() => document.querySelectorAll('#balloonVsPlayers .rbd-spot.me').length") == 4)
    ov = page.evaluate(OVERFLOW_JS, ["balloonVsPlayers", "balloonVsOver"])
    check("C2 1280 청홍 결과창 넘침 0", ov["over"] == [0, 0] and ov["wrap"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    page.screenshot(path=SHOT_VS)
    print("    저장:", SHOT_VS)
    page.click("#balloonVsBoard")
    page.wait_for_timeout(700)
    check("C2 청홍 결과창 [순위표 보기] → 순위표 열림", page.evaluate("() => SK.balloon.board().on"))
    page.evaluate("() => SK.balloon.boardClose()")
    page.wait_for_timeout(300)

    # ---- 3) 🎈 풍선 종류 안내 카드
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    page.evaluate("() => SK.balloon.enter(30)")
    page.wait_for_timeout(500)
    page.click("#balloonTypesOpen")
    page.wait_for_timeout(500)
    gs = page.evaluate("() => SK.balloon.guideState()")
    check("C3 안내 판이 열림", gs["open"] and gs["on"], str(gs["open"]))
    check("C3 카드 목록에 대왕 풍선", "big" in gs["cards"], str(gs["cards"]))
    page.click('#balloonTypes [data-blt="big"]')
    page.wait_for_timeout(1500)
    gs = page.evaluate("() => SK.balloon.guideState()")
    check("C3 카드 선택 → 장면 전환", gs["key"] == "big" and gs["selected"] == "big", gs["key"])
    check("C3 안내 문구", gs["caption"] == "🔍 대왕 풍선 — 5초 동안 점수 풍선만 1.5배로 커져요 · 💣 폭탄 크기는 그대로!",
          gs["caption"])
    bi = gs["bigInfo"] or {}
    check("C3 미리보기: 점수 풍선 1.5배", abs(bi.get("mult", 0) - 1.5) < 0.06, str(bi))
    check("C3 미리보기: 폭탄은 그대로", bi.get("bombR") and bi.get("scoreR") and bi["scoreR"] > bi["bombR"] * 1.4,
          str(bi))
    check("C3 미리보기: 애니메이션 프레임 진행", gs["frames"] > 5, str(gs["frames"]))
    pix = page.evaluate("""() => {
      const cv = document.getElementById('balloonTypeStage');
      const c = cv.getContext('2d');
      const d = c.getImageData(0, 0, cv.width, cv.height).data;
      let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i+1] + d[i+2] > 40) n++;
      return n;
    }""")
    check("C3 미리보기 캔버스에 그림이 그려짐", pix > 5000, str(pix))
    page.screenshot(path=SHOT_TYPES)
    print("    저장:", SHOT_TYPES)
    page.wait_for_timeout(2600)
    gs2 = page.evaluate("() => SK.balloon.guideState()")
    check("C3 미리보기: 잠시 뒤 원래 크기로 돌아옴", (gs2["bigInfo"] or {}).get("mult") == 1, str(gs2["bigInfo"]))

    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D
def mobile_check(browser):
    section("D. 폰 390×844 — 결과창이 한 화면에")
    ctx, page, errs = open_page(browser, 390, 844, mobile=True)
    seed_entries(page)

    play_solo(page)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    ov = page.evaluate(OVERFLOW_JS, ["balloonSoloSpot", "balloonOver"])
    check("D 390 1인 결과창 넘침 0", ov["over"] == [0, 0] and ov["wrap"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    check("D 390 1인 결과창 스포트라이트 3줄", len(spot["cards"][0]["bands"]["all"]) == 3,
          str(spot["cards"][0]["bands"]["all"]))
    check("D 390 1인 결과창 두 칸 모두", set(spot["cards"][0]["bands"].keys()) == {"grade", "all"},
          str(list(spot["cards"][0]["bands"].keys())))
    check("D 390 좁은 화면에서는 칸 이름을 짧게", "🎓 학년" == spot["cards"][0]["bands"]["grade"][0]["bandTitle"]
          or "학년" in spot["cards"][0]["bands"]["grade"][0]["bandTitle"],
          spot["cards"][0]["bands"]["grade"][0]["bandTitle"])
    page.screenshot(path=SHOT_SOLO_390)
    print("    저장:", SHOT_SOLO_390)

    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    play_vs(page)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    ov = page.evaluate(OVERFLOW_JS, ["balloonVsPlayers", "balloonVsOver"])
    check("D 390 청홍 결과창 넘침 0", ov["over"] == [0, 0] and ov["wrap"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    check("D 390 청홍: 두 코너 카드", len(spot["cards"]) == 2, str(len(spot["cards"])))
    check("D 390 청홍: 코너마다 3줄 스포트라이트",
          all(len(c["bands"]["all"]) == 3 and len(c["bands"]["grade"]) == 3 for c in spot["cards"]),
          json.dumps([(c["team"], len(c["bands"]["all"])) for c in spot["cards"]]))
    page.screenshot(path=SHOT_390)
    print("    저장:", SHOT_390)
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- L
def live_check(browser):
    section("L. 라이브 확인 (GitHub Pages)")
    import urllib.request
    sw = urllib.request.urlopen(LIVE + "sw.js?nocache=107", timeout=20).read().decode("utf-8", "replace")
    check("라이브 sw.js CACHE = smartkick-v107", "smartkick-v107" in sw, sw[:80])
    ctx, page, errs = open_page(browser, 1280, 720, live=True)
    html = page.content()
    check("라이브 Patch 1.0.107", "Patch 1.0.107" in html, "배지 없음")
    check("라이브 core 로드 = 1000ms", page.evaluate("() => window.GameCore.BALLOON_RELOAD_MS") == 1000)
    check("라이브 core = 대왕 풍선 5초", page.evaluate("() => GameCore.balloonType('big').seconds") == 5)
    check("라이브 core = 배율 1.5", page.evaluate("() => GameCore.BALLOON_BIG_MULT") == 1.5)

    seed_entries(page)
    # 대왕 풍선 동작
    page.evaluate("() => { SK.balloon.setMode('solo'); SK.balloon.setName('라이브'); SK.balloon.start(60); }")
    page.wait_for_timeout(900)
    page.evaluate("() => { SK.balloon.setTypeAt(0,'big'); SK.balloon.setTypeAt(1,'bomb300'); SK.balloon.setTypeAt(2,'blue'); }")
    page.wait_for_timeout(200)
    page.evaluate("() => SK.balloon.hit('big')")
    page.wait_for_timeout(450)
    st = page.evaluate("() => SK.balloon.state()")
    check("라이브: 대왕 풍선 5초", st["big"] >= 4, str(st["big"]))
    radii = page.evaluate("() => SK.balloon.radii()")
    score = [b for b in radii if b["kind"] == "score"]
    bombs = [b for b in radii if b["kind"] in ("bomb", "time")]
    check("라이브: 점수 풍선 1.5배", score and all(1.45 <= b["eff"] / b["r"] <= 1.52 for b in score),
          str([(b["label"], b["r"], b["eff"]) for b in score]))
    check("라이브: 폭탄 그대로", bombs and all(abs(b["eff"] - b["r"]) < 0.01 for b in bombs),
          str([(b["label"], b["r"], b["eff"]) for b in bombs]))
    chips = page.evaluate("() => (document.getElementById('balloonChips')||{}).textContent||''")
    check("라이브: HUD '풍선 확대' 칩", "풍선 확대" in chips, chips[:60])

    # 결과창
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    play_solo(page)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    card = spot["cards"][0] if spot["cards"] else None
    check("라이브: 1인 결과창 스포트라이트", card and card["hasGrade"] and len(card["bands"]["all"]) == 3,
          json.dumps(card, ensure_ascii=False)[:200] if card else "없음")
    ov = page.evaluate(OVERFLOW_JS, ["balloonSoloSpot", "balloonOver"])
    check("라이브: 결과창 넘침 0", ov["over"] == [0, 0] and ov["wrap"] == [0, 0], json.dumps(ov))

    # 안내 카드
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    page.evaluate("() => SK.balloon.enter(30)")
    page.wait_for_timeout(400)
    page.click("#balloonTypesOpen")
    page.wait_for_timeout(400)
    gs = page.evaluate("() => SK.balloon.guideState()")
    check("라이브: 안내 판에 대왕 풍선 카드", "big" in gs["cards"], str(gs["cards"]))
    page.click('#balloonTypes [data-blt="big"]')
    page.wait_for_timeout(1400)
    gs = page.evaluate("() => SK.balloon.guideState()")
    check("라이브: 미리보기 1.5배", abs((gs["bigInfo"] or {}).get("mult", 0) - 1.5) < 0.06, str(gs["bigInfo"]))
    page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v107-live-types-big.png"))
    check("L 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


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
    ok = sum(1 for _, p, _ in RESULTS if p)
    fail = [n for n, p, d in RESULTS if not p]
    print(f"[v107] {ok}/{len(RESULTS)} 통과" + ((" · 실패 " + str(len(fail))) if fail else ""))
    if fail:
        for n in fail:
            print("   ✗ " + n)
        sys.exit(1)
    print("모두 통과 ✅")


main()
