#!/usr/bin/env python3
"""SMART KICKER v109 — ⚔️ 청홍 대결 결과창: 좌우 두 칸이 **각자** 1인 도전식 결과 카드 + 1~10등 순위표
================================================================================
2026-12-17 사용자 요청 (v108 뒤 · IMG_3042 · IMG_3043):
  "청홍할때 각각 점수를 알려줘 개인으로 했을때 저 점수창을 양쪽 각각 적용하는거지 무슨말인지알아?" → "어"
  → #balloonVsOver 안을 좌우 2칸으로 나누고, 칸마다
     [🔴 홍코너 / 🔵 청코너 결과 카드(👑·점수·이름·학년·전체 N등 / M명 중)] +
     [🏆 전체 순위 1~10등 목록 — 그 칸의 기록은 '나' 로 강조(홍=빨강 · 청=파랑)]
  · 넓은 화면(≥760px): 두 칸 나란히 · 폰(<760px): 위·아래로 쌓기(가로 넘침 0)
  · 두 칸의 페이지 넘김은 서로 독립 (한쪽만 11~20등으로 넘어감)
  · 아래 [🏆 순위표 보기 / ↻ 다시 하기 / ← 메인 모드 선택] 은 두 칸 아래 가운데

지켜야 하는 v107·v108: 재장전 1000ms · 속사 220ms · 🔍 대왕 풍선(5초·1.5배) · 1인 도전 1~10등 목록

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v109-balloon-vs-split.py [--live] [--only=A,B,C,D,E,L]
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
PORT = 8909
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM = "0109"                      # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_LOCAL_1280 = os.path.join(SHOTS, "smart-kicker-v109-vs-split-1280-local.png")
SHOT_LOCAL_390 = os.path.join(SHOTS, "smart-kicker-v109-vs-split-390-local.png")
SHOT_1280 = os.path.join(SHOTS, "smart-kicker-v109-vs-split-1280.png")
SHOT_390 = os.path.join(SHOTS, "smart-kicker-v109-vs-split-390.png")
SHOT_OUT = os.path.join(SHOTS, "smart-kicker-v109-vs-outsider-1280.png")
SHOT_DRAW = os.path.join(SHOTS, "smart-kicker-v109-vs-draw-1280.png")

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


def play_vs(page, red=9, blue=5, redname="민준", bluename="서연"):
    """red 타격 = +300점 · blue 타격 = +200점 (같은 점수로 맞추려면 red 6 · blue 9)"""
    page.evaluate("([rn,bn]) => { SK.balloon.setMode('versus');"
                  " SK.balloon.setTeam('red', rn); SK.balloon.setTeamGrade('red','3학년');"
                  " SK.balloon.setTeam('blue', bn); SK.balloon.setTeamGrade('blue','3학년');"
                  " SK.balloon.start(30); }", [redname, bluename])
    page.wait_for_timeout(800)
    page.evaluate("(n) => { for (let i=0;i<n;i++) SK.balloon.hit('red','red'); }", red)
    page.evaluate("(n) => { for (let i=0;i<n;i++) SK.balloon.hit('blue','blue'); }", blue)


def stop(page):
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(450)


OVERFLOW_JS = """(id) => {
  const o = document.getElementById(id);
  const doc = document.scrollingElement;
  const lists = Array.prototype.map.call(o.querySelectorAll('.bl-rank-list'), l => [l.scrollWidth - l.clientWidth, l.scrollHeight - l.clientHeight]);
  return {over: [o.scrollWidth - o.clientWidth, o.scrollHeight - o.clientHeight],
          lists: lists, bodyX: doc.scrollWidth - innerWidth, vw: innerWidth, vh: innerHeight};
}"""

GEOM_JS = """() => {
  const r = s => { const e = document.querySelector(s); if (!e) return null;
    const b = e.getBoundingClientRect();
    return {t: Math.round(b.top), b: Math.round(b.bottom), l: Math.round(b.left), r: Math.round(b.right),
            w: Math.round(b.width), h: Math.round(b.height)}; };
  const o = document.getElementById('balloonVsOver');
  const foot = o.querySelector('.bl-rank-foot');
  return {
    redCol: r('#balloonVsColRed'), blueCol: r('#balloonVsColBlue'),
    redCard: r('#balloonVsCardRed'), blueCard: r('#balloonVsCardBlue'),
    redList: r('#balloonVsRankListRed'), blueList: r('#balloonVsRankListBlue'),
    redPager: r('#balloonVsRankPagerRed'), bluePager: r('#balloonVsRankPagerBlue'),
    foot: r('.balloon-vs-over .bl-rank-foot'),
    footCenter: foot ? Math.round((foot.getBoundingClientRect().left + foot.getBoundingClientRect().right) / 2) : null,
    vw: innerWidth, vh: innerHeight,
    splitCols: getComputedStyle(document.getElementById('balloonVsSplit')).gridTemplateColumns,
    redMeColor: (function () { const e = document.querySelector('#balloonVsRankListRed .bl-line.me');
      return e ? getComputedStyle(e).borderTopColor : ''; })(),
    blueMeColor: (function () { const e = document.querySelector('#balloonVsRankListBlue .bl-line.me');
      return e ? getComputedStyle(e).borderTopColor : ''; })()
  };
}"""


# ---------------------------------------------------------------- A
def syntax_check():
    section("A. 문법 · 버전 (v109)")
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
    sw = read("sw.js")
    sensor = read("sensor.html")
    check("sw.js CACHE = smartkick-v109", "smartkick-v109" in sw)
    check("index.html Patch 1.0.109 배지", "Patch 1.0.109" in html)
    check("index.html 스크립트 ?v=109",
          "js/core.js?v=109" in html and "js/sfx.js?v=109" in html and "js/owner-gate.js?v=109" in html)
    check("sensor.html Patch 1.0.109 · ?v=109",
          "Patch 1.0.109" in sensor and "js/core.js?v=109" in sensor)
    check("sw.js precache ?v=109", "./js/core.js?v=109" in sw)
    check("예전 v108 표기 없음",
          "1.0.108" not in html and "smartkick-v108" not in sw
          and "?v=108" not in sensor and "?v=108" not in html)


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    core = read("js/core.js")
    html = read("index.html")

    # v107 · v108 유지
    check("v107 유지) 재장전 1000ms · 속사 220ms",
          "var BALLOON_RELOAD_MS = 1000;" in core and "var BALLOON_RAPID_RELOAD_MS = 220;" in core)
    check("v107 유지) 대왕 풍선 5초 · 1.5배", "var BALLOON_BIG_MULT = 1.5;" in core and "var BALLOON_BIG_MS = 5000;" in core)
    check("v108 유지) 1인 도전 1~10등 목록",
          'id="balloonRankList"' in html and 'id="balloonRankPager"' in html and 'id="balloonFinalRank"' in html)
    check("v108 유지) 10명씩 페이지 · 행 그리기",
          "function pagerHtml(" in html and "function rankRowHtml(" in html and "var PAGE_SIZE = 10;" in html)

    # v109 좌우 두 칸
    check("청홍 결과창: 좌우 두 칸 자리", 'class="vs-split"' in html
          and 'id="balloonVsColRed"' in html and 'id="balloonVsColBlue"' in html)
    check("칸마다 결과 카드(코너 카드) 유지",
          'id="balloonVsCardRed"' in html and 'id="balloonVsCardBlue"' in html
          and 'id="balloonVsCardScoreRed"' in html and 'id="balloonVsCrownBlue"' in html)
    check("칸마다 '전체 N등 / M명 중' 자리",
          'id="balloonVsRankRed"' in html and 'id="balloonVsRankTotalRed"' in html
          and 'id="balloonVsRankBlue"' in html and 'id="balloonVsRankTotalBlue"' in html)
    check("칸마다 1~10등 목록 · 페이지 · 안내 자리",
          all(f'id="balloonVsRank{part}{sfx}"' in html
              for sfx in ("Red", "Blue") for part in ("List", "Pager", "Dur", "Note")))
    check("공유 목록(한 개)은 사라짐",
          'id="balloonVsRankList"' not in html and 'id="balloonVsRankPager"' not in html
          and 'id="balloonVsRankNote"' not in html)
    check("🤝 무승부 배지", 'id="balloonVsDraw"' in html and ".vs-draw.on{" in html)
    check("아래 버튼 셋 그대로",
          'id="balloonVsBoard"' in html and 'id="balloonVsAgain"' in html and 'id="balloonVsHome"' in html)
    check("칸별 렌더 함수 · 두 칸 함께 그리기",
          "function renderVsSide(team, animate)" in html
          and "{ red: renderVsSide('red', animate), blue: renderVsSide('blue', animate) }" in html
          and "if (rl) rl.classList.toggle('fit10', fit);" in html)
    check("칸별 페이지 넘김(독립)",
          "function rankPage(dir, team)" in html and "renderVsSide(side, false);" in html
          and "['#balloonVsRankPagerRed', 'red'], ['#balloonVsRankPagerBlue', 'blue']" in html)
    check("결과창을 보인 뒤 두 칸 그리기(내 등수 페이지부터)",
          "if (isVs(run)) { renderVsRank(true); vsCheer(run); }" in html)
    check("홍·청 칸 색 CSS", ".vs-col.red .bl-line.me{" in html and ".vs-col.blue .bl-line.me{" in html)
    check("좌우 2칸 그리드 · 760px 아래 한 칸",
          "grid-template-columns:repeat(2,minmax(0,1fr))" in html
          and re.search(r"@media \(max-width:760px\)\{\s*\.vs-split\{grid-template-columns:minmax\(0,1fr\)", html) is not None)
    check("반대편 코너 줄은 '나' 테두리 제거",
          "else if (teamTag) el.classList.remove('me');" in html)
    check("검증용 API — 칸별 목록 · 페이지", "vsRankList: function (team)" in html and "lists: vs ? {" in html)


# ---------------------------------------------------------------- C
def local_check(browser):
    section("C. 브라우저 확인 (로컬 1280×800)")
    ctx, page, errs = open_page(browser, 1280, 800)

    # ---- C0 v107 기능 유지
    seed_entries(page)
    page.evaluate("() => { SK.balloon.setMode('solo'); SK.balloon.setName('나래'); SK.balloon.start(60); }")
    page.wait_for_function("() => SK.balloon.state() && SK.balloon.state().phase === 'running'", timeout=12000)
    page.wait_for_timeout(300)
    check("C0 장전 시간 = 1000ms", page.evaluate("() => SK.balloon.state().reloadMs") == 1000)
    check("C0 발사 성공", page.evaluate("() => SK.balloon.shoot('red')") is True)
    check("C0 연타 차단", page.evaluate("() => SK.balloon.shoot('red')") is False)
    page.evaluate("() => SK.balloon.hit('rapid')")
    page.wait_for_timeout(120)
    check("C0 속사 = 220ms", page.evaluate("() => SK.balloon.state().reloadMs") == 220)
    page.evaluate("() => { SK.balloon.setTypeAt(0,'big'); }")
    page.wait_for_timeout(150)
    page.evaluate("() => SK.balloon.hit('big')")
    page.wait_for_timeout(400)
    st = page.evaluate("() => SK.balloon.state()")
    check("C0 대왕 풍선 5초 · 1.5배", st["big"] >= 4 and st["bigMult"] == 1.5, str(st.get("big")))
    stop(page)

    # ---- C1 1인 도전은 그대로
    seed_entries(page)
    play_solo(page, hits=6)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    solo = page.evaluate("() => SK.balloon.spot()")
    lst = solo["list"]
    check("C1 1인 도전 결과창 그대로", solo["on"] and not solo["versus"], str(solo["on"]))
    check("C1 1인: 1~10등 10명", lst["firstRank"] == "1등" and lst["count"] == 10, str(lst["count"]))
    check("C1 1인: 내 줄 '나' 강조", any(r["me"] and r["tag"] == "나" for r in lst["rows"]))
    check("C1 1인: '전체 N등 / M명 중'", re.match(r"^전체 \d+등 / \d+명 중$", solo["myRankText"] or "") is not None,
          solo["myRankText"])
    ov = page.evaluate(OVERFLOW_JS, "balloonOver")
    check("C1 1인 넘침 0", ov["over"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    stop(page)

    # ---- C2 청홍: 두 칸 · 둘 다 10등 안
    seed_entries(page)
    play_vs(page, red=9, blue=13)        # 홍 2,700(2등) · 청 2,600(4등)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    geo = page.evaluate(GEOM_JS)
    check("C2 청홍 결과창이 떠 있음", spot["on"] and spot["versus"], str(spot["on"]))
    check("C2 두 칸이 나란히 (같은 높이에서 시작)",
          geo["redCol"] and geo["blueCol"] and abs(geo["redCol"]["t"] - geo["blueCol"]["t"]) <= 4
          and geo["redCol"]["r"] <= geo["blueCol"]["l"],
          json.dumps({"r": geo["redCol"], "b": geo["blueCol"]}, ensure_ascii=False))
    check("C2 두 칸 폭이 같음(등분)", geo["redCol"] and geo["blueCol"]
          and abs(geo["redCol"]["w"] - geo["blueCol"]["w"]) <= 2, f'{geo["redCol"]["w"]} / {geo["blueCol"]["w"]}')
    check("C2 두 칸 모두 1~10등 목록",
          spot["lists"]["red"]["firstRank"] == "1등" and spot["lists"]["red"]["count"] == 10
          and spot["lists"]["blue"]["firstRank"] == "1등" and spot["lists"]["blue"]["count"] == 10,
          json.dumps({k: (v["firstRank"], v["count"]) for k, v in spot["lists"].items()}, ensure_ascii=False))
    check("C2 두 칸 모두 1~10등 페이지 표시",
          spot["lists"]["red"]["pageInfo"].startswith("1~10등") and spot["lists"]["blue"]["pageInfo"].startswith("1~10등"),
          f'{spot["lists"]["red"]["pageInfo"]} / {spot["lists"]["blue"]["pageInfo"]}')
    red_me = [r for r in spot["lists"]["red"]["rows"] if r["me"]]
    blue_me = [r for r in spot["lists"]["blue"]["rows"] if r["me"]]
    check("C2 홍칸은 홍코너 기록 하나만 '나'", len(red_me) == 1 and red_me[0]["name"] == "민준"
          and red_me[0]["tag"] == "나" and red_me[0]["team"] == "red", json.dumps(red_me, ensure_ascii=False))
    check("C2 청칸은 청코너 기록 하나만 '나'", len(blue_me) == 1 and blue_me[0]["name"] == "서연"
          and blue_me[0]["tag"] == "나" and blue_me[0]["team"] == "blue", json.dumps(blue_me, ensure_ascii=False))
    check("C2 칸마다 '나' 줄 색이 다름 (홍=빨강 · 청=파랑)",
          geo["redMeColor"] != geo["blueMeColor"] and geo["redMeColor"] and geo["blueMeColor"]
          and red_me[0]["borderColor"] != blue_me[0]["borderColor"],
          f'{geo["redMeColor"]} / {geo["blueMeColor"]}')
    check("C2 반대편 코너 줄은 '나'가 아니라 홍·청 이름표로만",
          len([r for r in spot["lists"]["red"]["rows"] if r["me"]]) == 1
          and any(r["team"] == "blue" and r["tag"] == "청" and not r["me"] for r in spot["lists"]["red"]["rows"])
          and any(r["team"] == "red" and r["tag"] == "홍" and not r["me"] for r in spot["lists"]["blue"]["rows"]),
          json.dumps([(r["rank"], r["name"], r["team"], r["tag"], r["me"]) for r in spot["lists"]["red"]["rows"]],
                     ensure_ascii=False))
    cards = spot["cards"]
    check("C2 카드: 이긴 코너에만 👑 · 금색", sum(1 for c in cards if c["win"]) == 1
          and sum(1 for c in cards if c["crown"] == "👑") == 1 and cards[0]["win"] and cards[0]["crown"] == "👑",
          json.dumps([(c["team"], c["win"], c["crown"]) for c in cards], ensure_ascii=False))
    check("C2 카드: 이름 · 점수 · 학년", all(c["name"] and c["grade"].startswith("3학년") for c in cards)
          and cards[0]["score"] == "2,700" and cards[1]["score"] == "2,600",
          json.dumps([(c["name"], c["score"], c["grade"]) for c in cards], ensure_ascii=False))
    check("C2 카드의 전체 등수 = 그 칸 목록의 등수",
          cards[0]["rank"] == red_me[0]["rank"] and cards[1]["rank"] == blue_me[0]["rank"],
          f'{cards[0]["rank"]}/{red_me[0]["rank"]} · {cards[1]["rank"]}/{blue_me[0]["rank"]}')
    totals = page.evaluate("() => [document.getElementById('balloonVsRankTotalRed').textContent,"
                           " document.getElementById('balloonVsRankTotalBlue').textContent]")
    check("C2 카드에 '전체 N등 / M명 중'", totals[0].strip() == "/ 14명 중" and totals[1].strip() == "/ 14명 중",
          str(totals))
    check("C2 카드가 각 칸 목록 위에", geo["redCard"]["b"] <= geo["redList"]["t"] + 1
          and geo["blueCard"]["b"] <= geo["blueList"]["t"] + 1,
          json.dumps({"rc": geo["redCard"], "rl": geo["redList"]}, ensure_ascii=False))
    check("C2 아래 버튼 줄은 두 칸 아래 가운데",
          geo["foot"] and geo["foot"]["t"] >= max(geo["redCol"]["b"], geo["blueCol"]["b"]) - 2
          and abs(geo["footCenter"] - geo["vw"] / 2) <= 3,
          json.dumps({"foot": geo["foot"], "c": geo["footCenter"]}, ensure_ascii=False))
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("C2 1280 넘침 0", ov["over"] == [0, 0] and ov["bodyX"] == 0
          and all(l == [0, 0] for l in ov["lists"]), json.dumps(ov))
    page.screenshot(path=SHOT_LOCAL_1280)
    print("    저장:", SHOT_LOCAL_1280)

    # ---- C3 한쪽이 10등 밖 + 페이지 넘김 독립
    stop(page)
    seed_entries(page)
    play_vs(page, red=9, blue=5)         # 홍 2,700(2등) · 청 1,000(12등)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    check("C3 홍칸은 1~10등", spot["lists"]["red"]["pageInfo"].startswith("1~10등"), spot["lists"]["red"]["pageInfo"])
    check("C3 청칸은 자기 등수(11~20등)부터", spot["lists"]["blue"]["pageInfo"].startswith("11~"),
          spot["lists"]["blue"]["pageInfo"])
    bme = [r for r in spot["lists"]["blue"]["rows"] if r["me"]]
    check("C3 청칸에도 자기 줄이 '나'로 보임", len(bme) == 1 and bme[0]["name"] == "서연" and bme[0]["tag"] == "나",
          json.dumps(bme, ensure_ascii=False))
    check("C3 청칸 카드 등수 = 목록 등수", spot["cards"][1]["rank"] == bme[0]["rank"],
          f'{spot["cards"][1]["rank"]} / {bme[0]["rank"]}')
    page.screenshot(path=SHOT_OUT)
    print("    저장:", SHOT_OUT)
    page.click('#balloonVsRankPagerRed [data-bl-page="next"]')
    page.wait_for_timeout(500)
    r = page.evaluate("() => SK.balloon.vsRankList('red')")
    b = page.evaluate("() => SK.balloon.vsRankList('blue')")
    check("C3 홍칸 페이지 넘김 → 11~", r["pageInfo"].startswith("11~"), r["pageInfo"])
    check("C3 청칸은 그대로 (독립)", b["pageInfo"].startswith("11~") and b["mine"] == ["서연|blue"],
          f'{b["pageInfo"]} / {b["mine"]}')
    note = page.evaluate("() => document.getElementById('balloonVsRankNoteRed').textContent")
    check("C3 홍칸: 내 줄이 10명 밖이면 아래 한 줄 안내", "민준" in note and "2등" in note, note)
    page.click('#balloonVsRankPagerRed [data-bl-page="prev"]')
    page.wait_for_timeout(400)
    r2 = page.evaluate("() => SK.balloon.vsRankList('red')")
    check("C3 홍칸 이전 페이지로 복귀", r2["pageInfo"].startswith("1~10등") and r2["mine"] == ["민준|red"],
          f'{r2["pageInfo"]} / {r2["mine"]}')
    page.evaluate("() => SK.balloon.vsPage('blue', -1)")
    page.wait_for_timeout(300)
    b2 = page.evaluate("() => SK.balloon.vsRankList('blue')")
    check("C3 청칸도 이전 페이지로 복귀(1~10등)", b2["pageInfo"].startswith("1~10등"), b2["pageInfo"])

    # ---- C4 무승부
    stop(page)
    seed_entries(page)
    play_vs(page, red=6, blue=9)         # 둘 다 1,800점
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    check("C4 무승부: 두 점수 같음", spot["cards"][0]["score"] == spot["cards"][1]["score"],
          f'{spot["cards"][0]["score"]} / {spot["cards"][1]["score"]}')
    check("C4 무승부: 👑 없음 · 금색 없음", all(not c["crown"] and not c["win"] for c in spot["cards"]),
          json.dumps([(c["crown"], c["win"]) for c in spot["cards"]], ensure_ascii=False))
    check("C4 무승부 배지 켜짐", spot["draw"]["on"] and "무승부" in spot["draw"]["text"], json.dumps(spot["draw"], ensure_ascii=False))
    check("C4 무승부: 두 칸 모두 자기 줄 '나'",
          any(r["me"] for r in spot["lists"]["red"]["rows"]) and any(r["me"] for r in spot["lists"]["blue"]["rows"]))
    page.screenshot(path=SHOT_DRAW)
    print("    저장:", SHOT_DRAW)

    # ---- C5 이름 없는 청코너
    stop(page)
    seed_entries(page)
    play_vs(page, red=9, blue=5, redname="민준", bluename="")
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    check("C5 이름 없는 청코너: 등수 '—'", spot["cards"][1]["rank"] == "—", spot["cards"][1]["rank"])
    check("C5 이름 없는 청코너: 목록은 1~10등 그대로 · '나' 줄 없음",
          spot["lists"]["blue"]["firstRank"] == "1등" and spot["lists"]["blue"]["count"] == 10
          and not any(r["me"] for r in spot["lists"]["blue"]["rows"]),
          json.dumps({k: spot["lists"]["blue"][k] for k in ("firstRank", "count", "mine")}, ensure_ascii=False))
    check("C5 홍칸은 정상", any(r["me"] and r["name"] == "민준" for r in spot["lists"]["red"]["rows"]))
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("C5 넘침 0", ov["over"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))

    # ---- C6 1920×1080
    ctx2, page2, errs2 = open_page(browser, 1920, 1080)
    seed_entries(page2)
    play_vs(page2, red=9, blue=13)
    page2.evaluate("() => SK.balloon.finish()")
    page2.wait_for_timeout(3600)
    geo2 = page2.evaluate(GEOM_JS)
    ov = page2.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("C6 1920: 두 칸 나란히", abs(geo2["redCol"]["t"] - geo2["blueCol"]["t"]) <= 4
          and geo2["redCol"]["r"] <= geo2["blueCol"]["l"], json.dumps(geo2["redCol"], ensure_ascii=False))
    check("C6 1920: 두 칸 1~10등", page2.evaluate("() => [SK.balloon.vsRankList('red').count, SK.balloon.vsRankList('blue').count]") == [10, 10])
    check("C6 1920: 넘침 0", ov["over"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    check("C6 1920 콘솔 오류 0", not errs2, "; ".join(errs2[:3]))
    ctx2.close()

    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D
def mobile_check(browser):
    section("D. 폰 390×844 — 위·아래로 쌓기 · 가로 넘침 0")
    ctx, page, errs = open_page(browser, 390, 844, mobile=True)
    seed_entries(page)
    play_vs(page, red=9, blue=13)        # 둘 다 10등 안 (가장 긴 경우)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    geo = page.evaluate(GEOM_JS)
    check("D 390 청홍: 두 칸", spot["on"] and spot["versus"])
    check("D 390: 홍칸 위 · 청칸 아래로 쌓임",
          geo["redCol"]["b"] <= geo["blueCol"]["t"], json.dumps({"r": geo["redCol"], "b": geo["blueCol"]}, ensure_ascii=False))
    check("D 390: 두 칸이 화면 폭 안", geo["redCol"]["l"] >= 0 and geo["blueCol"]["r"] <= geo["vw"],
          f'{geo["redCol"]["l"]}~{geo["blueCol"]["r"]} / {geo["vw"]}')
    check("D 390: 두 칸 모두 1~10등",
          spot["lists"]["red"]["count"] == 10 and spot["lists"]["blue"]["count"] == 10,
          json.dumps({k: v["count"] for k, v in spot["lists"].items()}))
    check("D 390: 두 칸 모두 자기 줄 '나'",
          any(r["me"] and r["tag"] == "나" for r in spot["lists"]["red"]["rows"])
          and any(r["me"] and r["tag"] == "나" for r in spot["lists"]["blue"]["rows"]))
    check("D 390: 카드가 각 칸 목록 위", geo["redCard"]["b"] <= geo["redList"]["t"] + 1
          and geo["blueCard"]["b"] <= geo["blueList"]["t"] + 1)
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("D 390 가로 넘침 0", ov["over"][0] == 0 and ov["bodyX"] == 0
          and all(l[0] == 0 for l in ov["lists"]), json.dumps(ov))
    check("D 390 세로도 한 화면", ov["over"][1] == 0, json.dumps(ov))
    check("D 390 버튼이 화면 안", geo["foot"] and geo["foot"]["b"] <= geo["vh"], json.dumps(geo["foot"]))
    page.screenshot(path=SHOT_LOCAL_390)
    print("    저장:", SHOT_LOCAL_390)
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- E
def unit_check():
    section("E. 단위 테스트 (tests/index.html)")
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        page = br.new_page()
        page.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        page.wait_for_function("() => !!window.__TEST_SUMMARY", timeout=30000)
        s = page.evaluate("() => window.__TEST_SUMMARY")
        br.close()
    check(f"단위 테스트 {s['pass']}/{s['total']} 통과", s["fail"] == 0 and s["total"] > 100, json.dumps(s))


# ---------------------------------------------------------------- L
def live_check(browser):
    section("L. 라이브 확인 (GitHub Pages)")
    import urllib.request
    sw = urllib.request.urlopen(LIVE + "sw.js?nocache=109", timeout=20).read().decode("utf-8", "replace")
    check("라이브 sw.js CACHE = smartkick-v109", "smartkick-v109" in sw, sw[:80])
    ctx, page, errs = open_page(browser, 1280, 800, live=True)
    check("라이브 Patch 1.0.109", "Patch 1.0.109" in page.content(), "배지 없음")
    check("라이브 core 로드 = 1000ms", page.evaluate("() => window.GameCore.BALLOON_RELOAD_MS") == 1000)
    check("라이브 대왕 풍선 5초 · 1.5배",
          page.evaluate("() => GameCore.balloonType('big').seconds") == 5
          and page.evaluate("() => GameCore.BALLOON_BIG_MULT") == 1.5)

    seed_entries(page)
    play_vs(page, red=9, blue=13)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    geo = page.evaluate(GEOM_JS)
    check("라이브 청홍: 좌우 두 칸", spot["on"] and geo["redCol"] and geo["blueCol"]
          and abs(geo["redCol"]["t"] - geo["blueCol"]["t"]) <= 4
          and geo["redCol"]["r"] <= geo["blueCol"]["l"], json.dumps(geo["redCol"], ensure_ascii=False))
    check("라이브 청홍: 두 칸 1~10등 + '나'",
          spot["lists"]["red"]["count"] == 10 and spot["lists"]["blue"]["count"] == 10
          and any(r["me"] for r in spot["lists"]["red"]["rows"])
          and any(r["me"] for r in spot["lists"]["blue"]["rows"]))
    check("라이브 청홍: 카드 등수 = 목록 등수",
          spot["cards"][0]["rank"] == [r for r in spot["lists"]["red"]["rows"] if r["me"]][0]["rank"]
          and spot["cards"][1]["rank"] == [r for r in spot["lists"]["blue"]["rows"] if r["me"]][0]["rank"])
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("라이브 1280 넘침 0", ov["over"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    page.screenshot(path=SHOT_1280)
    print("    저장:", SHOT_1280)
    check("L 1280 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()

    ctx, page, errs = open_page(browser, 390, 844, mobile=True, live=True)
    seed_entries(page)
    play_vs(page, red=9, blue=13)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    geo = page.evaluate(GEOM_JS)
    spot = page.evaluate("() => SK.balloon.spot()")
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("라이브 390: 위·아래 쌓임", geo["redCol"]["b"] <= geo["blueCol"]["t"],
          json.dumps({"r": geo["redCol"], "b": geo["blueCol"]}, ensure_ascii=False))
    check("라이브 390: 두 칸 1~10등 + '나'",
          spot["lists"]["red"]["count"] == 10 and spot["lists"]["blue"]["count"] == 10
          and any(r["me"] for r in spot["lists"]["red"]["rows"])
          and any(r["me"] for r in spot["lists"]["blue"]["rows"]))
    check("라이브 390 가로 넘침 0", ov["over"][0] == 0 and ov["bodyX"] == 0
          and all(l[0] == 0 for l in ov["lists"]), json.dumps(ov))
    page.screenshot(path=SHOT_390)
    print("    저장:", SHOT_390)
    check("L 390 콘솔 오류 0", not errs, "; ".join(errs[:3]))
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
    if want("A"):
        syntax_check()
    if want("B"):
        implementation_check()
    if want("E"):
        unit_check()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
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
    print(f"[v109] {ok}/{len(RESULTS)} 통과" + ((" · 실패 " + str(len(fail))) if fail else ""))
    if fail:
        for n in fail:
            print("   ✗ " + n)
        sys.exit(1)
    print("모두 통과 ✅")


main()
