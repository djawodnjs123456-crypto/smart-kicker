#!/usr/bin/env python3
"""SMART KICKER v108 — 🎈 결과창 '1~10등 전체 순위표' (1인 · 청홍)
================================================================================
2026-12-17 사용자 요청 (v107 뒤):
  "아이고야 풍선터트리기를 저렇게 바꿨구나 내말은 전에 전체등수 1등부터 10등까지 나왔었잖아?
   그렇게 청홍 대결할때도 바꾸라는 소리였는데"
  → #balloonOver(1인) 는 v106 의 1~10등 목록(#balloonRankList + #balloonRankPager, 10명씩) 복원
    + #balloonVsOver(청홍) 는 두 코너 카드 **아래** 같은 1~10등 목록(#balloonVsRankList +
      #balloonVsRankPager) — 홍·청 두 줄을 함께 강조('홍'·'청' 이름표)

지켜야 하는 v107: BALLOON_RELOAD_MS 1000 · BALLOON_RAPID_RELOAD_MS 220 · 🔍 대왕 풍선(5초·1.5배, 폭탄 그대로)

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v108-balloon-rank.py [--live] [--only=A,B,C,D,E,L]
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
PORT = 8908
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM = "0108"                      # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_SOLO = os.path.join(SHOTS, "smart-kicker-v108-solo-result-1280.png")
SHOT_VS = os.path.join(SHOTS, "smart-kicker-v108-vs-result-1280.png")
SHOT_390 = os.path.join(SHOTS, "smart-kicker-v108-vs-result-390.png")
SHOT_SOLO_390 = os.path.join(SHOTS, "smart-kicker-v108-solo-result-390.png")
SHOT_VS_FEW = os.path.join(SHOTS, "smart-kicker-v108-vs-result-both-top10-1280.png")
SHOT_TYPES = os.path.join(SHOTS, "smart-kicker-v108-types-big-1280.png")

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


MANY = [("김민준", "3학년", 2400), ("이서연", "3학년", 2600), ("박도윤", "1학년", 900),
        ("최지우", "2학년", 1500), ("정하준", "3학년", 1800), ("강예은", "4학년", 3000),
        ("윤시우", "1학년", 700), ("임서준", "2학년", 1200), ("한지민", "3학년", 2100),
        ("오유나", "4학년", 2700), ("서준혁", "3학년", 2000), ("문채원", "2학년", 1600)]
FEW = [("강예은", "4학년", 3000), ("이서연", "3학년", 2000), ("최지우", "2학년", 1500), ("윤시우", "1학년", 800)]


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


def seed_entries(page, rows=MANY):
    page.evaluate("() => { try { SK.App.roomRef.child('balloonRanks').remove(); } catch(e){} }")
    page.wait_for_timeout(500)
    page.evaluate("(seed) => seed.map(s => SK.balloon.saveEntry(s[0], s[1], s[2], 30).id)", rows)
    page.wait_for_timeout(1400)


def play_solo(page, hits=6, grade="3학년", name="나래"):
    page.evaluate("([g,n]) => { SK.balloon.setMode('solo'); SK.balloon.setGrade(g);"
                  " SK.balloon.setName(n); SK.balloon.start(30); }", [grade, name])
    page.wait_for_timeout(700)
    page.evaluate("(n) => { for (let i=0;i<n;i++) SK.balloon.hit('red','red'); }", hits)


def play_vs(page, red=9, blue=5):
    page.evaluate("() => { SK.balloon.setMode('versus');"
                  " SK.balloon.setTeam('red','민준'); SK.balloon.setTeamGrade('red','3학년');"
                  " SK.balloon.setTeam('blue','서연'); SK.balloon.setTeamGrade('blue','3학년');"
                  " SK.balloon.start(30); }")
    page.wait_for_timeout(800)
    page.evaluate("(n) => { for (let i=0;i<n;i++) SK.balloon.hit('red','red'); }", red)
    page.evaluate("(n) => { for (let i=0;i<n;i++) SK.balloon.hit('blue','blue'); }", blue)


OVERFLOW_JS = """(id) => {
  const o = document.getElementById(id);
  const doc = document.scrollingElement;
  const list = o.querySelector('.bl-rank-list');
  return {
    over: [o.scrollWidth - o.clientWidth, o.scrollHeight - o.clientHeight],
    list: list ? [list.scrollWidth - list.clientWidth, list.scrollHeight - list.clientHeight] : null,
    bodyX: doc.scrollWidth - innerWidth,
    vw: innerWidth, vh: innerHeight
  };
}"""


# ---------------------------------------------------------------- A
def syntax_check():
    section("A. 문법 · 버전 (v108)")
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
    check("sw.js CACHE = smartkick-v108", "smartkick-v108" in read("sw.js"))
    check("index.html Patch 1.0.108 배지", "Patch 1.0.108" in html)
    check("index.html 스크립트 ?v=108",
          "js/core.js?v=108" in html and "js/sfx.js?v=108" in html and "js/owner-gate.js?v=108" in html)
    sensor = read("sensor.html")
    check("sensor.html Patch 1.0.108 · ?v=108",
          "Patch 1.0.108" in sensor and "js/core.js?v=108" in sensor)
    check("sw.js precache ?v=108", "./js/core.js?v=108" in read("sw.js"))
    check("예전 v107 표기 없음",
          "1.0.107" not in html and "smartkick-v107" not in read("sw.js")
          and "?v=107" not in sensor and "?v=107" not in html)


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    core = read("js/core.js")
    html = read("index.html")

    # v107 유지
    check("v107 유지) core: BALLOON_RELOAD_MS = 1000", "var BALLOON_RELOAD_MS = 1000;" in core)
    check("v107 유지) core: BALLOON_RAPID_RELOAD_MS = 220", "var BALLOON_RAPID_RELOAD_MS = 220;" in core)
    check("v107 유지) index: 폴백 1000 · 220",
          "C.BALLOON_RELOAD_MS || 1000" in html and "C.BALLOON_RAPID_RELOAD_MS || 220" in html)
    check("v107 유지) core: 대왕 풍선 5초 아이템",
          "big:      { key: 'big',      kind: 'item'" in core and "seconds: 5" in core)
    check("v107 유지) core: BALLOON_BIG_MULT 1.5 · BALLOON_BIG_MS 5000",
          "var BALLOON_BIG_MULT = 1.5;" in core and "var BALLOON_BIG_MS = 5000;" in core)
    check("v107 유지) index: 대왕 풍선 안내 카드", "keys: ['triple', 'guide', 'rapid', 'big']" in html)

    # v108 결과창
    check("1인 결과창: 1~10등 목록 자리", 'id="balloonRankList"' in html and 'id="balloonRankPager"' in html)
    check("1인 결과창: 전체 순위 머리", "🏆 전체 순위<i id=\"balloonRankDur\">" in html)
    check("1인 결과창: '전체 N등 / M명 중' 줄", 'id="balloonFinalRank"' in html)
    check("청홍 결과창: 두 코너 카드 유지",
          'id="balloonVsCardRed"' in html and 'id="balloonVsCardBlue"' in html
          and 'id="balloonVsCrownRed"' in html and 'id="balloonVsCardScoreRed"' in html
          and 'id="balloonVsRankRed"' in html)
    check("청홍 결과창: 1~10등 목록 자리",
          'id="balloonVsRankList"' in html and 'id="balloonVsRankPager"' in html)
    check("청홍 결과창: 홍·청 범례", 'class="bl-legend"' in html and '🔴 홍' in html and '🔵 청' in html)
    check("결과창 버튼 그대로",
          'id="balloonOverBoard"' in html and 'id="balloonAgain"' in html and 'id="balloonOverHome"' in html
          and 'id="balloonVsBoard"' in html and 'id="balloonVsAgain"' in html and 'id="balloonVsHome"' in html)
    check("v107 스포트라이트 자리 없음",
          'id="balloonSoloSpot"' not in html and 'id="balloonVsPlayers"' not in html
          and "function blPlayerCard(" not in html)
    check("10명씩 페이지 함수 · 행 그리기",
          "function pagerHtml(" in html and "function rankRowHtml(" in html and "var PAGE_SIZE = 10;" in html)
    check("1인·청홍 목록 렌더 함수", "function renderRank(animate)" in html and "function renderVsRank(animate)" in html)
    check("두 목록 모두 페이지 넘김 연결",
          "$('#balloonRankPager').addEventListener" in html and "$('#balloonVsRankPager').addEventListener" in html)
    check("홍·청 줄 강조 CSS", ".bl-line.me.red{" in html and ".bl-line.me.blue{" in html)
    check("홍·청 이름표", "bl-tag red" in html and "bl-tag blue" in html and "bl-tag me" in html)
    check("청홍 페이지 밖 코너 안내", 'id="balloonVsRankNote"' in html and "balloonVsRankNote" in html)
    check("1인 결과창은 내 줄 올라오기", "box.insertBefore(myEl, box.children[idx - 1]);" in html)
    check("결과창을 보인 뒤 목록 그리기", "syncOverlays(run);\n        if (isVs(run)) { renderVsRank(false); vsCheer(run); }\n        else renderRank(true);" in html)


# ---------------------------------------------------------------- C
def local_check(browser):
    section("C. 브라우저 확인 (로컬 1280×720)")
    ctx, page, errs = open_page(browser, 1280, 720)
    seed_entries(page)

    # ---- v107 유지: 재장전 1초 · 속사 0.22초
    page.evaluate("() => { SK.balloon.setMode('solo'); SK.balloon.setName('나래'); SK.balloon.start(60); }")
    page.wait_for_function("() => SK.balloon.state() && SK.balloon.state().phase === 'running'", timeout=12000)
    page.wait_for_timeout(300)
    check("C0 장전 시간 = 1000ms", page.evaluate("() => SK.balloon.state().reloadMs") == 1000)
    check("C0 발사 성공", page.evaluate("() => SK.balloon.shoot('red')") is True)
    check("C0 연타 차단", page.evaluate("() => SK.balloon.shoot('red')") is False)
    page.evaluate("() => SK.balloon.hit('rapid')")
    page.wait_for_timeout(120)
    check("C0 속사 = 220ms", page.evaluate("() => SK.balloon.state().reloadMs") == 220)

    # ---- v107 유지: 대왕 풍선
    page.evaluate("() => { SK.balloon.setTypeAt(0,'big'); SK.balloon.setTypeAt(1,'bomb200'); }")
    page.wait_for_timeout(150)
    page.evaluate("() => SK.balloon.hit('big')")
    page.wait_for_timeout(400)
    st = page.evaluate("() => SK.balloon.state()")
    check("C0 대왕 풍선 5초 · 1.5배", st["big"] >= 4 and st["bigMult"] == 1.5, str(st.get("big")))
    radii = page.evaluate("() => SK.balloon.radii()")
    score = [b for b in radii if b["kind"] == "score"]
    bombs = [b for b in radii if b["kind"] in ("bomb", "time")]
    check("C0 점수 풍선 1.5배", score and all(1.45 <= b["eff"] / b["r"] <= 1.52 for b in score),
          str([(b["label"], b["r"], b["eff"]) for b in score]))
    check("C0 폭탄 그대로", bombs and all(abs(b["eff"] - b["r"]) < 0.01 for b in bombs),
          str([(b["label"], b["r"], b["eff"]) for b in bombs]))
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)

    # ---- 1인 결과창: 1~10등
    seed_entries(page)
    play_solo(page, hits=6)      # 1,800 → 12명 중 8등 근처
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    lst = spot["list"]
    check("C1 1인 결과창이 떠 있음", spot["on"] and not spot["versus"], str(spot["on"]))
    check("C1 목록에 1등부터 10명", lst["firstRank"] == "1등" and lst["count"] == 10 and lst["lastRank"] == "10등",
          json.dumps({k: lst[k] for k in ("firstRank", "count", "lastRank")}, ensure_ascii=False))
    check("C1 10명이면 fit10(한 화면)", lst["fit10"], str(lst["fit10"]))
    rows = lst["rows"]
    check("C1 줄마다 순위·점수·이름",
          all(r["rank"].endswith("등") and r["score"].endswith("점") and r["name"] for r in rows),
          str([(r["rank"], r["score"], r["name"]) for r in rows[:3]]))
    mine = [r for r in rows if r["me"]]
    check("C1 내 줄 하나만 강조", len(mine) == 1, str([(r["rank"], r["name"], r["me"]) for r in rows]))
    check("C1 내 줄에 '나' 이름표", mine and mine[0]["tag"] == "나", str(mine and mine[0]["tag"]))
    check("C1 내 줄은 흰 테두리", mine and mine[0]["borderColor"] not in ("", "rgba(0, 0, 0, 0)"),
          str(mine and mine[0]["borderColor"]))
    check("C1 내 줄이 제자리에 앉음(settled)", mine and mine[0]["settled"], str(mine and mine[0]["settled"]))
    check("C1 내 점수와 목록의 내 점수가 같음",
          mine and mine[0]["score"].replace(",", "") .replace("점", "") == spot["score"].replace(",", ""),
          f'{mine and mine[0]["score"]} / {spot["score"]}')
    check("C1 '전체 N등 / M명 중'", re.match(r"^전체 \d+등 / \d+명 중$", spot["myRankText"] or "") is not None,
          spot["myRankText"])
    check("C1 머리에 시간 표시", lst["dur"] == "30초", lst["dur"])
    check("C1 페이지 표시 1~10등 · 1/2", lst["pageInfo"].startswith("1~10등 · 1/"), lst["pageInfo"])
    check("C1 다음 페이지 버튼 살아 있음", lst["hasPager"] and lst["prevOff"] and not lst["nextOff"],
          json.dumps({"prev": lst["prevOff"], "next": lst["nextOff"]}))
    ov = page.evaluate(OVERFLOW_JS, "balloonOver")
    check("C1 1280 넘침 0", ov["over"] == [0, 0] and ov["list"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    page.screenshot(path=SHOT_SOLO)
    print("    저장:", SHOT_SOLO)

    # 페이지 넘김 → 11~12등
    page.click('#balloonRankPager [data-bl-page="next"]')
    page.wait_for_timeout(500)
    l2 = page.evaluate("() => SK.balloon.rankList()")
    check("C1 다음 페이지는 11등부터", l2["firstRank"].startswith("11"), json.dumps(l2["pageInfo"], ensure_ascii=False))
    check("C1 다음 페이지 2~10명", 1 <= l2["count"] <= 10, str(l2["count"]))
    check("C1 페이지 표시 11~", l2["pageInfo"].startswith("11~"), l2["pageInfo"])
    page.click('#balloonRankPager [data-bl-page="prev"]')
    page.wait_for_timeout(400)
    check("C1 이전 페이지로 돌아옴", page.evaluate("() => SK.balloon.rankList().firstRank") == "1등")

    # 결과창의 [🏆 순위표 보기]
    page.click("#balloonOverBoard")
    page.wait_for_timeout(700)
    board = page.evaluate("() => SK.balloon.board()")
    check("C1 [순위표 보기] → 순위표 열림 · 방금 시간대", board["on"] and board["durLabel"] == "30초",
          f'{board["on"]} / {board["durLabel"]}')
    page.evaluate("() => SK.balloon.boardClose()")
    page.wait_for_timeout(400)

    # ---- 1인: 10명 밖(11등 이하)이면 내 기록이 있는 페이지부터
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    seed_entries(page)
    play_solo(page, hits=1, name="꼴찌")     # 100점 → 13등
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    l3 = page.evaluate("() => SK.balloon.rankList()")
    check("C1 11등 밖이면 내가 있는 페이지가 먼저", l3["pageInfo"].startswith("11~"), l3["pageInfo"])
    check("C1 그 페이지에도 내 줄 강조", any(r["me"] for r in l3["rows"]), str([(r["rank"], r["me"]) for r in l3["rows"]]))
    ov = page.evaluate(OVERFLOW_JS, "balloonOver")
    check("C1 11등 페이지도 넘침 0", ov["over"] == [0, 0] and ov["list"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))

    # ---- 청홍 결과창: 두 코너 카드 + 1~10등 (둘 다 10등 안)
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    seed_entries(page, FEW)
    play_vs(page, red=9, blue=5)            # 홍 2,700(2등) · 청 1,000(5등)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    cards = spot["cards"]
    check("C2 청홍: 두 코너 카드", len(cards) == 2 and [c["id"] for c in cards] == ["balloonVsCardRed", "balloonVsCardBlue"],
          str([c and c["id"] for c in cards]))
    check("C2 청홍: 이긴 코너에만 👑 + 금색", sum(1 for c in cards if c["win"]) == 1
          and sum(1 for c in cards if c["crown"] == "👑") == 1,
          json.dumps([(c["team"], c["win"], c["crown"]) for c in cards], ensure_ascii=False))
    check("C2 청홍: 카드에 이름·점수·학년·전체 등수",
          all(c["name"] and c["score"].replace(",", "").isdigit() and "학년" in c["grade"] and c["rank"].endswith("등") for c in cards),
          json.dumps(cards, ensure_ascii=False))
    lst = spot["list"]
    check("C2 청홍: 아래에 1~10등 목록", lst["firstRank"] == "1등" and lst["count"] == len(FEW) + 2,
          json.dumps({k: lst[k] for k in ("firstRank", "count")}, ensure_ascii=False))
    reds = [r for r in lst["rows"] if r["team"] == "red"]
    blues = [r for r in lst["rows"] if r["team"] == "blue"]
    check("C2 청홍: 홍 줄 강조 + '홍' 이름표", len(reds) == 1 and reds[0]["tag"] == "홍" and reds[0]["me"], str(reds))
    check("C2 청홍: 청 줄 강조 + '청' 이름표", len(blues) == 1 and blues[0]["tag"] == "청" and blues[0]["me"], str(blues))
    check("C2 청홍: 두 줄 색이 다름",
          reds and blues and reds[0]["borderColor"] != blues[0]["borderColor"],
          f'{reds and reds[0]["borderColor"]} / {blues and blues[0]["borderColor"]}')
    check("C2 청홍: 카드의 등수와 목록의 등수가 같음",
          reds and blues and cards[0]["rank"] == reds[0]["rank"] and cards[1]["rank"] == blues[0]["rank"],
          f'{cards[0]["rank"]}/{reds and reds[0]["rank"]} · {cards[1]["rank"]}/{blues and blues[0]["rank"]}')
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("C2 1280 청홍 넘침 0", ov["over"] == [0, 0] and ov["list"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    hl = page.evaluate("() => document.querySelectorAll('#balloonVsRankList .bl-line.me').length")
    check("C2 청홍: 강조된 줄 2개", hl == 2, str(hl))
    page.screenshot(path=SHOT_VS_FEW)
    print("    저장:", SHOT_VS_FEW)

    # ---- 청홍: 12명 쌓여 청코너가 10명 밖이면 페이지 안내
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    seed_entries(page, MANY)
    play_vs(page, red=9, blue=5)            # 홍 2,700(2등) · 청 1,000(12~13등)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    lst = spot["list"]
    check("C2 청홍(12명): 1~10등 목록", lst["count"] == 10 and lst["firstRank"] == "1등", str(lst["count"]))
    check("C2 청홍(12명): 홍 줄은 보임", any(r["team"] == "red" for r in lst["rows"]),
          str([(r["rank"], r["team"]) for r in lst["rows"]]))
    note = page.evaluate("""() => { const n = document.getElementById('balloonVsRankNote');
      const r = n.getBoundingClientRect();
      return {text: n.textContent, on: n.classList.contains('on'), h: Math.round(r.height)}; }""")
    check("C2 청홍: 10명 밖 코너는 아래 한 줄로 안내", note["on"] and "청" in note["text"] and note["h"] > 8,
          json.dumps(note, ensure_ascii=False))
    check("C2 청홍(12명): 카드 등수와 안내 등수가 같음",
          spot["cards"][1]["rank"] and spot["cards"][1]["rank"] in note["text"],
          f'{spot["cards"][1]["rank"]} / {note["text"]}')
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("C2 1280 청홍(안내 줄) 넘침 0", ov["over"] == [0, 0] and ov["list"] == [0, 0] and ov["bodyX"] == 0,
          json.dumps(ov))
    page.screenshot(path=SHOT_VS)
    print("    저장:", SHOT_VS)

    # 페이지 넘기면 청 줄 등장
    page.click('#balloonVsRankPager [data-bl-page="next"]')
    page.wait_for_timeout(500)
    l4 = page.evaluate("() => SK.balloon.vsRankList()")
    check("C2 청홍 다음 페이지 11등부터", l4["firstRank"].startswith("11"), l4["pageInfo"])
    check("C2 청홍 다음 페이지에 청 줄", any(r["team"] == "blue" for r in l4["rows"]),
          str([(r["rank"], r["team"], r["name"]) for r in l4["rows"]]))

    # 청홍 [순위표 보기]
    page.click("#balloonVsBoard")
    page.wait_for_timeout(700)
    check("C2 청홍 [순위표 보기] → 순위표 열림", page.evaluate("() => SK.balloon.board().on"))
    page.evaluate("() => SK.balloon.boardClose()")
    page.wait_for_timeout(300)

    # 결과창에서 [↻ 다시 하기] → 시작 화면
    page.click("#balloonVsAgain")
    page.wait_for_timeout(500)
    check("C2 [다시 하기] → 시작 화면", page.evaluate("() => SK.balloon.setupOn()"))

    # ---- 1920×1080
    ctx2, page2, errs2 = open_page(browser, 1920, 1080)
    seed_entries(page2)
    play_solo(page2, hits=6)
    page2.evaluate("() => SK.balloon.finish()")
    page2.wait_for_timeout(3600)
    ov = page2.evaluate(OVERFLOW_JS, "balloonOver")
    check("C3 1920 1인 넘침 0", ov["over"] == [0, 0] and ov["list"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    check("C3 1920 1인 10명", page2.evaluate("() => SK.balloon.rankList().count") == 10)
    page2.evaluate("() => SK.stopGame()")
    page2.wait_for_timeout(400)
    play_vs(page2)
    page2.evaluate("() => SK.balloon.finish()")
    page2.wait_for_timeout(3600)
    ov = page2.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("C3 1920 청홍 넘침 0", ov["over"] == [0, 0] and ov["list"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    page2.screenshot(path=os.path.join(SHOTS, "smart-kicker-v108-vs-result-1920.png"))
    check("C3 1920 콘솔 오류 0", not errs2, "; ".join(errs2[:3]))
    ctx2.close()

    # ---- 🎈 풍선 종류 안내(대왕 풍선) 그대로
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    page.evaluate("() => SK.balloon.enter(30)")
    page.wait_for_timeout(500)
    page.click("#balloonTypesOpen")
    page.wait_for_timeout(500)
    gs = page.evaluate("() => SK.balloon.guideState()")
    check("C4 안내 판에 대왕 풍선", gs["open"] and "big" in gs["cards"], str(gs["cards"]))
    page.click('#balloonTypes [data-blt="big"]')
    page.wait_for_timeout(1400)
    gs = page.evaluate("() => SK.balloon.guideState()")
    check("C4 대왕 풍선 미리보기 1.5배", abs((gs["bigInfo"] or {}).get("mult", 0) - 1.5) < 0.06, str(gs["bigInfo"]))
    page.screenshot(path=SHOT_TYPES)
    print("    저장:", SHOT_TYPES)

    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D
def mobile_check(browser):
    section("D. 폰 390×844 — 두 결과창이 한 화면에")
    ctx, page, errs = open_page(browser, 390, 844, mobile=True)
    seed_entries(page)

    play_solo(page, hits=6)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    lst = page.evaluate("() => SK.balloon.rankList()")
    check("D 390 1인: 1~10등 10명", lst["count"] == 10 and lst["firstRank"] == "1등", str(lst["count"]))
    check("D 390 1인: 내 줄 강조", any(r["me"] for r in lst["rows"]))
    ov = page.evaluate(OVERFLOW_JS, "balloonOver")
    check("D 390 1인 넘침 0", ov["over"] == [0, 0] and ov["list"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    page.screenshot(path=SHOT_SOLO_390)
    print("    저장:", SHOT_SOLO_390)

    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    play_vs(page)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    check("D 390 청홍: 두 코너 카드", len(spot["cards"]) == 2, str(len(spot["cards"])))
    lst = spot["list"]
    check("D 390 청홍: 1~10등 10명", lst["count"] == 10 and lst["firstRank"] == "1등", str(lst["count"]))
    check("D 390 청홍: 홍 줄 강조", any(r["team"] == "red" for r in lst["rows"]),
          str([(r["rank"], r["team"]) for r in lst["rows"]]))
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("D 390 청홍 넘침 0", ov["over"] == [0, 0] and ov["list"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    # 카드가 목록 위에 실제로 보이는지 (겹침 없음)
    geo = page.evaluate("""() => {
      const c = document.querySelector('.balloon-vs-over .vs-cards').getBoundingClientRect();
      const l = document.getElementById('balloonVsRankList').getBoundingClientRect();
      const p = document.getElementById('balloonVsRankPager').getBoundingClientRect();
      return {cardsBottom: Math.round(c.bottom), listTop: Math.round(l.top), pagerBottom: Math.round(p.bottom), vh: innerHeight};
    }""")
    check("D 390 카드 아래에 목록", geo["listTop"] >= geo["cardsBottom"] - 1, json.dumps(geo))
    check("D 390 페이지 버튼이 화면 안", geo["pagerBottom"] <= geo["vh"], json.dumps(geo))
    page.screenshot(path=SHOT_390)
    print("    저장:", SHOT_390)
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- L
def live_check(browser):
    section("L. 라이브 확인 (GitHub Pages)")
    import urllib.request
    sw = urllib.request.urlopen(LIVE + "sw.js?nocache=108", timeout=20).read().decode("utf-8", "replace")
    check("라이브 sw.js CACHE = smartkick-v108", "smartkick-v108" in sw, sw[:80])
    ctx, page, errs = open_page(browser, 1280, 720, live=True)
    html = page.content()
    check("라이브 Patch 1.0.108", "Patch 1.0.108" in html, "배지 없음")
    check("라이브 core 로드 = 1000ms", page.evaluate("() => window.GameCore.BALLOON_RELOAD_MS") == 1000)
    check("라이브 core 속사 = 220ms", page.evaluate("() => window.GameCore.BALLOON_RAPID_RELOAD_MS") == 220)
    check("라이브 core 대왕 풍선 5초 · 1.5배",
          page.evaluate("() => GameCore.balloonType('big').seconds") == 5
          and page.evaluate("() => GameCore.BALLOON_BIG_MULT") == 1.5)

    seed_entries(page)
    play_solo(page, hits=6)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    lst = page.evaluate("() => SK.balloon.rankList()")
    check("라이브 1인: 1~10등 10명", lst["count"] == 10 and lst["firstRank"] == "1등", str(lst["count"]))
    check("라이브 1인: 내 줄 강조", any(r["me"] for r in lst["rows"]))
    ov = page.evaluate(OVERFLOW_JS, "balloonOver")
    check("라이브 1인 넘침 0", ov["over"] == [0, 0] and ov["list"] == [0, 0], json.dumps(ov))

    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(400)
    play_vs(page)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    check("라이브 청홍: 두 카드 + 1~10등", len(spot["cards"]) == 2 and spot["list"]["count"] == 10,
          json.dumps({"cards": len(spot["cards"]), "rows": spot["list"]["count"]}, ensure_ascii=False))
    check("라이브 청홍: 홍 줄 강조", any(r["team"] == "red" for r in spot["list"]["rows"]))
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("라이브 청홍 넘침 0", ov["over"] == [0, 0] and ov["list"] == [0, 0], json.dumps(ov))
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
    print(f"[v108] {ok}/{len(RESULTS)} 통과" + ((" · 실패 " + str(len(fail))) if fail else ""))
    if fail:
        for n in fail:
            print("   ✗ " + n)
        sys.exit(1)
    print("모두 통과 ✅")


main()
