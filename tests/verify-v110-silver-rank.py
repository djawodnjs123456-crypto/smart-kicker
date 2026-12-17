#!/usr/bin/env python3
"""SMART KICKER v110 — 🥈 청홍 결과창은 '내 줄만' 은색 테두리 · 학년·이름 크게
================================================================================
2026-12-17 사용자 요청 (IMG_3044 · v109 뒤):
  "내 점수만 가독성있게 하면될것 같아 내 순위에 상대팀 애 등수까지 보여줄 필요는 없어
   그리고 내 등수 테두리가 은색으로하면 좀더 가독성있지않을까"
  + "그리고 학년하고 이름도 좀 더 크게 해도될듯"

 → ① #balloonVsOver 좌우 두 칸의 1~10등 목록에서 **반대편 코너 줄은 그냥 순위 한 줄**
      (홍·청 이름표 없음 · 코너 색 테두리/배경 없음). 강조는 그 칸의 '나' 한 줄뿐.
   ② '나' 줄 테두리는 **은색 #e2e8f0** (+ 옅은 은색 배경 · 은색 글로우), '나' 알약도 은색/진한 글씨.
      1등이 '나'인 날에도 은색 테두리 그대로(금색 순위 숫자는 유지).
   ③ 순위 줄의 **학년 알약 + 이름**을 한 단계 크게 (1280×800 · 390×844 모두 잘림·겹침 0).
   ④ 코너 결과 카드의 **이름 · 학년**도 조금 크게.

지켜야 하는 v107~v109: 재장전 1000ms · 속사 220ms · 🔍 대왕 풍선 · 1~10등 페이지 ·
  청홍 결과창 좌우 두 칸 + 칸별 독립 페이지 + 무승부 배지

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v110-silver-rank.py [--live] [--only=A,B,C,D,E,L]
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
PORT = 8910
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM = "0110"                      # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_LOCAL_1280 = os.path.join(SHOTS, "smart-kicker-v110-silver-1280-local.png")
SHOT_LOCAL_390 = os.path.join(SHOTS, "smart-kicker-v110-silver-390-local.png")
SHOT_1280 = os.path.join(SHOTS, "smart-kicker-v110-silver-1280.png")
SHOT_390 = os.path.join(SHOTS, "smart-kicker-v110-silver-390.png")
SHOT_SOLO = os.path.join(SHOTS, "smart-kicker-v110-silver-solo-1280.png")

RESULTS = []
SILVER = "rgb(226, 232, 240)"      # #e2e8f0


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


def play_vs(page, red=9, blue=5, redname="민준", bluename="서연", grade="3학년"):
    """red 타격 = +300점 · blue 타격 = +200점 (같은 점수로 맞추려면 red 6 · blue 9)"""
    page.evaluate("([rn,bn,g]) => { SK.balloon.setMode('versus');"
                  " SK.balloon.setTeam('red', rn); SK.balloon.setTeamGrade('red', g);"
                  " SK.balloon.setTeam('blue', bn); SK.balloon.setTeamGrade('blue', g);"
                  " SK.balloon.start(30); }", [redname, bluename, grade])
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
  const foot = document.querySelector('.balloon-vs-over .bl-rank-foot');
  return {
    redCol: r('#balloonVsColRed'), blueCol: r('#balloonVsColBlue'),
    redCard: r('#balloonVsCardRed'), blueCard: r('#balloonVsCardBlue'),
    redList: r('#balloonVsRankListRed'), blueList: r('#balloonVsRankListBlue'),
    foot: r('.balloon-vs-over .bl-rank-foot'),
    vw: innerWidth, vh: innerHeight,
    splitCols: getComputedStyle(document.getElementById('balloonVsSplit')).gridTemplateColumns
  };
}"""

# 한 칸(홍/청)의 1~10등 목록 줄들의 실제 글자 크기 · 잘림 · 테두리 색
SIDE_STYLE_JS = """(sfx) => {
  const cs = e => getComputedStyle(e);
  const list = document.getElementById('balloonVsRankList' + sfx);
  if (!list) return null;
  const rows = Array.prototype.filter.call(list.children, e => e.classList.contains('bl-line'));
  const txt = (e, s) => { const q = e.querySelector(s); return q ? String(q.textContent || '').trim() : ''; };
  const tagOf = e => { const q = e.querySelector('.bl-tag'); return q ? String(q.textContent || '').trim() : ''; };
  const me = rows.filter(e => e.classList.contains('me'));
  const opp = rows.filter(e => !e.classList.contains('me'));
  const base = opp.filter(e => !/gold|silver|bronze/.test(e.className))[0] || opp[0] || rows[0];
  const plain = opp.filter(e => !/gold|silver|bronze/.test(e.className));
  const m = me[0] || null;
  const nmOf = e => e.querySelector('.bl-nm');
  return {
    count: rows.length,
    tags: rows.map(tagOf).filter(Boolean),
    oppTagCount: opp.filter(e => tagOf(e)).length,
    oppCornerClass: opp.filter(e => /(^|\\s)(red|blue)(\\s|$)/.test(e.className)).length,
    meCount: me.length,
    meTag: m ? tagOf(m) : '',
    meBorder: m ? cs(m).borderTopColor : '',
    meBorderW: m ? cs(m).borderTopWidth : '',
    meBg: m ? cs(m).backgroundColor : '',
    meShadow: m ? cs(m).boxShadow : '',
    meTagBg: m && m.querySelector('.bl-tag') ? cs(m.querySelector('.bl-tag')).backgroundColor : '',
    meTagFg: m && m.querySelector('.bl-tag') ? cs(m.querySelector('.bl-tag')).color : '',
    meNumColor: m ? cs(m.querySelector('.bl-num')).color : '',
    baseBorder: base ? cs(base).borderTopColor : '',
    baseBg: base ? cs(base).backgroundColor : '',
    oppBorders: opp.map(e => cs(e).borderTopColor),
    oppBgs: opp.map(e => cs(e).backgroundColor),
    oppPlainBorders: plain.map(e => cs(e).borderTopColor),
    oppPlainBgs: plain.map(e => cs(e).backgroundColor),
    nmFont: m && nmOf(m) ? parseFloat(cs(nmOf(m)).fontSize) : (rows[0] && nmOf(rows[0]) ? parseFloat(cs(nmOf(rows[0])).fontSize) : 0),
    pillFont: (function () { const n = rows[0] && nmOf(rows[0]); const i = n && n.querySelector('i');
      return i ? parseFloat(cs(i).fontSize) : 0; })(),
    firstNmFont: rows[0] && nmOf(rows[0]) ? parseFloat(cs(nmOf(rows[0])).fontSize) : 0,
    clip: rows.map(e => { const n = nmOf(e); return n ? n.scrollWidth - n.clientWidth : 0; }),
    namePill: rows.map(e => { const n = nmOf(e); return n ? txt(e, '.bl-nmtext') : ''; }),
    rowH: rows.map(e => Math.round(e.getBoundingClientRect().height)),
    listOver: [list.scrollWidth - list.clientWidth, list.scrollHeight - list.clientHeight]
  };
}"""

CARD_STYLE_JS = """() => {
  const cs = e => getComputedStyle(e);
  const out = {};
  ['Red', 'Blue'].forEach(k => {
    const c = document.getElementById('balloonVsCard' + k);
    const nm = document.getElementById('balloonVsCardName' + k);
    const sub = document.getElementById('balloonVsCardSub' + k);
    const card = c.getBoundingClientRect();
    out[k] = {
      nmFont: nm ? parseFloat(cs(nm).fontSize) : 0,
      subFont: sub ? parseFloat(cs(sub).fontSize) : 0,
      nmClip: nm ? nm.scrollWidth - nm.clientWidth : 0,
      subClip: sub ? sub.scrollWidth - sub.clientWidth : 0,
      innerOver: [c.scrollWidth - c.clientWidth, c.scrollHeight - c.clientHeight],
      box: {t: Math.round(card.top), b: Math.round(card.bottom), l: Math.round(card.left), r: Math.round(card.right)},
      name: nm ? String(nm.textContent || '').trim() : '',
      sub: sub ? String(sub.textContent || '').trim() : ''
    };
  });
  return out;
}"""

SOLO_STYLE_JS = """() => {
  const cs = e => getComputedStyle(e);
  const list = document.getElementById('balloonRankList');
  const rows = Array.prototype.filter.call(list.children, e => e.classList.contains('bl-line'));
  const me = rows.filter(e => e.classList.contains('me'))[0] || null;
  const nmOf = e => e.querySelector('.bl-nm');
  return {
    count: rows.length,
    meBorder: me ? cs(me).borderTopColor : '',
    meBg: me ? cs(me).backgroundColor : '',
    meTag: me && me.querySelector('.bl-tag') ? String(me.querySelector('.bl-tag').textContent).trim() : '',
    meTagBg: me && me.querySelector('.bl-tag') ? cs(me.querySelector('.bl-tag')).backgroundColor : '',
    nmFont: rows[0] && nmOf(rows[0]) ? parseFloat(cs(nmOf(rows[0])).fontSize) : 0,
    pillFont: (function () { const n = rows[0] && nmOf(rows[0]); const i = n && n.querySelector('i');
      return i ? parseFloat(cs(i).fontSize) : 0; })(),
    clip: rows.map(e => { const n = nmOf(e); return n ? n.scrollWidth - n.clientWidth : 0; }),
    tags: rows.map(e => { const q = e.querySelector('.bl-tag'); return q ? String(q.textContent).trim() : ''; }).filter(Boolean)
  };
}"""


# ---------------------------------------------------------------- A
def syntax_check():
    section("A. 문법 · 버전 (v110)")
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
    check("sw.js CACHE = smartkick-v110", "smartkick-v110" in sw)
    check("index.html Patch 1.0.110 배지", "Patch 1.0.110" in html)
    check("index.html 스크립트 ?v=110",
          "js/core.js?v=110" in html and "js/sfx.js?v=110" in html and "js/owner-gate.js?v=110" in html)
    check("sensor.html Patch 1.0.110 · ?v=110",
          "Patch 1.0.110" in sensor and "js/core.js?v=110" in sensor)
    check("sw.js precache ?v=110", "./js/core.js?v=110" in sw)
    check("예전 v109 표기 없음",
          "1.0.109" not in html and "smartkick-v109" not in sw
          and "?v=109" not in sensor and "?v=109" not in html)


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    core = read("js/core.js")
    html = read("index.html")

    # v107·v108·v109 유지
    check("v107 유지) 재장전 1000ms · 속사 220ms",
          "var BALLOON_RELOAD_MS = 1000;" in core and "var BALLOON_RAPID_RELOAD_MS = 220;" in core)
    check("v108 유지) 1인 도전 1~10등 목록 · 10명씩 페이지",
          'id="balloonRankList"' in html and 'id="balloonRankPager"' in html
          and "function pagerHtml(" in html and "var PAGE_SIZE = 10;" in html)
    check("v109 유지) 청홍 결과창 좌우 두 칸",
          'class="vs-split"' in html and 'id="balloonVsColRed"' in html and 'id="balloonVsColBlue"' in html
          and "function renderVsSide(team, animate)" in html and "function rankPage(dir, team)" in html)
    check("v109 유지) 🤝 무승부 배지 · 아래 버튼 셋",
          'id="balloonVsDraw"' in html and 'id="balloonVsBoard"' in html
          and 'id="balloonVsAgain"' in html and 'id="balloonVsHome"' in html)

    # ① 반대편 코너 줄은 손대지 않음
    check("반대편 코너 이름표(홍/청) 코드 없음",
          "teamTag" not in html and "bl-tag red" not in html and "bl-tag blue" not in html
          and ".bl-line .bl-tag.red" not in html and ".bl-line .bl-tag.blue" not in html)
    check("반대편 코너 색 CSS 없음",
          ".bl-line.red:not(.me)" not in html and ".bl-line.blue:not(.me)" not in html)
    check("순위 줄은 '나' 하나만 강조 (rankRowHtml)",
          "function rankRowHtml(row, mine)" in html
          and "div.innerHTML = rankRowHtml(row, isMine);" in html)
    check("청홍 칸 색(빨강/파랑) 내 줄 규칙 제거",
          ".vs-col.red .bl-line.me{" not in html and ".vs-col.blue .bl-line.me{" not in html
          and ".bl-line.me.red{" not in html and ".bl-line.me.blue{" not in html)

    # ② 은색
    check("'나' 줄 = 은색 #e2e8f0 테두리",
          re.search(r"\.bl-line\.me\{\s*border:2px solid #e2e8f0;", html) is not None)
    check("'나' 줄 = 옅은 은색 배경 · 은색 글로우",
          "background:rgba(226,232,240,.13)" in html and "rgba(226,232,240,.30)" in html)
    check("'나' 알약 = 은색 배경 + 진한 글씨",
          ".bl-line .bl-tag.me{background:#e2e8f0; color:#0f172a;" in html)

    # ③ 학년·이름 크게
    m = re.search(r"\.bl-line \.bl-nm\{\s*[^}]*?font-size:clamp\(([\d.]+)px,([\d.]+)vh,([\d.]+)px\)", html)
    check("이름 글자 = clamp(13px,2.4vh,27px)", m is not None and m.groups() == ("13", "2.4", "27"),
          m.groups() if m else "없음")
    m10 = re.search(r"\.bl-rank-list\.fit10 \.bl-line \.bl-nm\{font-size:clamp\(([\d.]+)px,([\d.]+)vh,([\d.]+)px\)\}", html)
    check("10명 목록 이름 글자 = clamp(12.5px,2.3vh,26px)",
          m10 is not None and m10.groups() == ("12.5", "2.3", "26"), m10.groups() if m10 else "없음")
    check("학년 알약 글자 = .9em · 밝은 색", ".bl-line .bl-nm i{font-style:normal; font-size:.9em" in html)
    check("폰(≤560) 청홍 이름 clamp(12px,1.6vh,14.5px) · 학년 clamp(9.5px,1.25vh,11px)",
          ".vs-col .bl-rank-list .bl-line .bl-nm{font-size:clamp(12px,1.6vh,14.5px)}" in html
          and ".vs-col .bl-rank-list .bl-line .bl-nm i{font-size:clamp(9.5px,1.25vh,11px)" in html)

    # ④ 코너 카드 이름·학년
    check("코너 카드 이름 = clamp(16px,2.7vh,30px)",
          ".balloon-vs-over .vs-card .vs-nm{font-size:clamp(16px,2.7vh,30px)}" in html)
    check("코너 카드 학년 = clamp(11px,1.8vh,17px) (밝게)",
          ".balloon-vs-over .vs-card .vs-sub{font-size:clamp(11px,1.8vh,17px)" in html)
    check("폰 코너 카드 이름 clamp(14px,2.15vh,19px)",
          ".balloon-vs-over .vs-card .vs-nm{font-size:clamp(14px,2.15vh,19px)}" in html)

    # 검증용 API
    check("검증용 API — 칸별 목록", "vsRankList: function (team)" in html and "lists: vs ? {" in html)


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
    stop(page)

    # ---- C1 1인 도전: 은색 '나' 줄 · 이름 크게
    seed_entries(page)
    play_solo(page, hits=6)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    solo = page.evaluate(SOLO_STYLE_JS)
    lst = page.evaluate("() => SK.balloon.spot()")["list"]
    check("C1 1인: 1~10등 10명", lst["firstRank"] == "1등" and lst["count"] == 10, str(lst["count"]))
    check("C1 1인: 내 줄 하나만 '나'", solo["count"] == 10 and solo["tags"] == ["나"], json.dumps(solo["tags"], ensure_ascii=False))
    check("C1 1인: '나' 줄 은색 테두리", solo["meBorder"] == SILVER and solo["meTagBg"] == SILVER,
          f'{solo["meBorder"]} / {solo["meTagBg"]}')
    check("C1 1인: '나' 줄 옅은 은색 배경", solo["meBg"] == "rgba(226, 232, 240, 0.13)", solo["meBg"])
    check("C1 1인: 이름 글자 ≥ 15px · 학년 ≥ 14px", solo["nmFont"] >= 15 and solo["pillFont"] >= 14,
          f'{solo["nmFont"]} / {solo["pillFont"]}')
    check("C1 1인: 이름 잘림 없음", all(c <= 0 for c in solo["clip"]), str(solo["clip"]))
    ov = page.evaluate(OVERFLOW_JS, "balloonOver")
    check("C1 1인 넘침 0", ov["over"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    page.screenshot(path=SHOT_SOLO)
    print("    저장:", SHOT_SOLO)
    stop(page)

    # ---- C2 청홍: 두 칸 · 반대편 줄은 그냥 순위 한 줄 · 내 줄 은색
    seed_entries(page)
    play_vs(page, red=9, blue=13)        # 홍 2,700(2등) · 청 2,600(4등)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    geo = page.evaluate(GEOM_JS)
    red = page.evaluate(SIDE_STYLE_JS, "Red")
    blue = page.evaluate(SIDE_STYLE_JS, "Blue")
    cards = page.evaluate(CARD_STYLE_JS)
    check("C2 청홍 결과창이 떠 있음", spot["on"] and spot["versus"])
    check("C2 두 칸 나란히 · 폭 같음",
          geo["redCol"] and geo["blueCol"] and abs(geo["redCol"]["t"] - geo["blueCol"]["t"]) <= 4
          and abs(geo["redCol"]["w"] - geo["blueCol"]["w"]) <= 2
          and geo["redCol"]["r"] <= geo["blueCol"]["l"], json.dumps(geo["redCol"], ensure_ascii=False))
    check("C2 홍칸 = '나' 한 줄만 강조", red["meCount"] == 1 and red["meTag"] == "나"
          and red["count"] == 10, f'{red["meCount"]} / {red["meTag"]}')
    check("C2 청칸 = '나' 한 줄만 강조", blue["meCount"] == 1 and blue["meTag"] == "나"
          and blue["count"] == 10, f'{blue["meCount"]} / {blue["meTag"]}')
    check("C2 홍칸 이름표는 '나' 하나뿐 (홍·청 이름표 없음)",
          red["tags"] == ["나"] and red["oppTagCount"] == 0, json.dumps(red["tags"], ensure_ascii=False))
    check("C2 청칸 이름표는 '나' 하나뿐 (홍·청 이름표 없음)",
          blue["tags"] == ["나"] and blue["oppTagCount"] == 0, json.dumps(blue["tags"], ensure_ascii=False))
    check("C2 반대편 코너 줄에 코너 색 클래스 없음",
          red["oppCornerClass"] == 0 and blue["oppCornerClass"] == 0,
          f'{red["oppCornerClass"]} / {blue["oppCornerClass"]}')
    check("C2 반대편 코너 줄 테두리·배경 = 보통 줄과 같음",
          set(red["oppPlainBorders"]) == {red["baseBorder"]} and set(red["oppPlainBgs"]) == {red["baseBg"]}
          and set(blue["oppPlainBorders"]) == {blue["baseBorder"]} and set(blue["oppPlainBgs"]) == {blue["baseBg"]},
          json.dumps({"r": red["oppPlainBorders"][:3], "base": red["baseBorder"],
                      "rb": red["oppPlainBgs"][:2], "baseBg": red["baseBg"]}, ensure_ascii=False))
    check("C2 반대편 줄은 빨강·파랑 테두리가 아님",
          all("255, 92, 120" not in c and "92, 157, 255" not in c for c in red["oppBorders"] + blue["oppBorders"]),
          json.dumps(red["oppBorders"][:3], ensure_ascii=False))
    check("C2 홍칸 '나' 줄 은색", red["meBorder"] == SILVER and red["meBorderW"] == "2px"
          and red["meTagBg"] == SILVER and red["meTagFg"] == "rgb(15, 23, 42)",
          f'{red["meBorder"]} / {red["meTagBg"]} / {red["meTagFg"]}')
    check("C2 청칸 '나' 줄 은색 (홍칸과 같은 색)", blue["meBorder"] == SILVER and blue["meTagBg"] == SILVER,
          f'{blue["meBorder"]} / {blue["meTagBg"]}')
    check("C2 '나' 줄에 은색 글로우", "226, 232, 240" in red["meShadow"] and "226, 232, 240" in blue["meShadow"],
          (red["meShadow"] or "")[:90])
    check("C2 두 칸 이름·학년 글자 크기 같고 ≥ 15px",
          red["nmFont"] == blue["nmFont"] and red["nmFont"] >= 15
          and red["pillFont"] >= 14 and red["pillFont"] == blue["pillFont"],
          f'{red["nmFont"]}/{red["pillFont"]} vs {blue["nmFont"]}/{blue["pillFont"]}')
    check("C2 이름 잘림 없음 (두 칸)", all(c <= 0 for c in red["clip"] + blue["clip"]),
          str(red["clip"] + blue["clip"]))
    check("C2 줄 높이가 글자보다 큼 (겹침 없음)", min(red["rowH"] + blue["rowH"]) >= 18,
          str(red["rowH"] + blue["rowH"]))
    check("C2 카드 이름 글자 ≥ 19px · 학년 ≥ 14px",
          cards["Red"]["nmFont"] >= 19 and cards["Blue"]["nmFont"] >= 19
          and cards["Red"]["subFont"] >= 14 and cards["Blue"]["subFont"] >= 14,
          json.dumps({k: (v["nmFont"], v["subFont"]) for k, v in cards.items()}, ensure_ascii=False))
    check("C2 카드 이름·학년 잘림 없음",
          all(v["nmClip"] <= 0 and v["subClip"] <= 0 for v in cards.values()),
          json.dumps({k: (v["nmClip"], v["subClip"]) for k, v in cards.items()}, ensure_ascii=False))
    check("C2 카드가 목록 위 · 카드 안 넘침 0",
          geo["redCard"]["b"] <= geo["redList"]["t"] + 1 and geo["blueCard"]["b"] <= geo["blueList"]["t"] + 1
          and all(v["innerOver"] == [0, 0] for v in cards.values()),
          json.dumps({k: v["innerOver"] for k, v in cards.items()}, ensure_ascii=False))
    check("C2 카드의 전체 등수 = 그 칸 '나' 줄 등수",
          cards["Red"]["name"] == "민준" and cards["Blue"]["name"] == "서연"
          and spot["cards"][0]["rank"] == [r for r in spot["lists"]["red"]["rows"] if r["me"]][0]["rank"],
          json.dumps([spot["cards"][0]["rank"], spot["cards"][1]["rank"]], ensure_ascii=False))
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("C2 1280 넘침 0", ov["over"] == [0, 0] and ov["bodyX"] == 0
          and all(l == [0, 0] for l in ov["lists"]), json.dumps(ov))
    page.screenshot(path=SHOT_LOCAL_1280)
    print("    저장:", SHOT_LOCAL_1280)

    # ---- C3 1등이 '나'인 날에도 은색 테두리 · 금색 순위 숫자 유지
    stop(page)
    seed_entries(page)
    play_vs(page, red=11, blue=5)        # 홍 3,300(1등) · 청 1,000(12등)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    red = page.evaluate(SIDE_STYLE_JS, "Red")
    check("C3 홍 1등: '나' 줄 은색 테두리 그대로", red["meBorder"] == SILVER, red["meBorder"])
    check("C3 홍 1등: 순위 숫자는 금색으로 읽힘", red["meNumColor"] == "rgb(255, 216, 61)", red["meNumColor"])
    check("C3 홍 1등: '나' 이름표 은색", red["meTagBg"] == SILVER and red["meTag"] == "나",
          f'{red["meTagBg"]} / {red["meTag"]}')

    # ---- C4 무승부 · 페이지 독립 (v109 유지)
    stop(page)
    seed_entries(page)
    play_vs(page, red=6, blue=9)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    check("C4 무승부 배지 · 👑 없음",
          spot["draw"]["on"] and "무승부" in spot["draw"]["text"]
          and all(not c["crown"] and not c["win"] for c in spot["cards"]),
          json.dumps(spot["cards"], ensure_ascii=False)[:120])
    red = page.evaluate(SIDE_STYLE_JS, "Red")
    blue = page.evaluate(SIDE_STYLE_JS, "Blue")
    check("C4 무승부: 두 칸 모두 은색 '나' 한 줄", red["meBorder"] == SILVER and blue["meBorder"] == SILVER
          and red["tags"] == ["나"] and blue["tags"] == ["나"])
    stop(page)
    seed_entries(page)
    play_vs(page, red=9, blue=5)         # 홍 2,700(2등) · 청 1,000(12등)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    check("C4 청칸은 자기 등수(11~20등)부터", spot["lists"]["blue"]["pageInfo"].startswith("11~"),
          spot["lists"]["blue"]["pageInfo"])
    page.click('#balloonVsRankPagerRed [data-bl-page="next"]')
    page.wait_for_timeout(500)
    r = page.evaluate("() => SK.balloon.vsRankList('red')")
    b = page.evaluate("() => SK.balloon.vsRankList('blue')")
    check("C4 홍칸 페이지 넘김 → 11~ · 청칸 그대로", r["pageInfo"].startswith("11~")
          and b["pageInfo"].startswith("11~"), f'{r["pageInfo"]} / {b["pageInfo"]}')

    # ---- C5 1920×1080
    ctx2, page2, errs2 = open_page(browser, 1920, 1080)
    seed_entries(page2)
    play_vs(page2, red=9, blue=13)
    page2.evaluate("() => SK.balloon.finish()")
    page2.wait_for_timeout(3600)
    red = page2.evaluate(SIDE_STYLE_JS, "Red")
    ov = page2.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("C5 1920: '나' 은색 · 이름 크게 · 잘림 0",
          red["meBorder"] == SILVER and red["nmFont"] >= 23 and all(c <= 0 for c in red["clip"]),
          f'{red["meBorder"]} / {red["nmFont"]}')
    check("C5 1920: 넘침 0", ov["over"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    check("C5 1920 콘솔 오류 0", not errs2, "; ".join(errs2[:3]))
    ctx2.close()

    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D
def mobile_check(browser):
    section("D. 폰 390×844 — 이름·학년 크게 · 넘침 0")
    ctx, page, errs = open_page(browser, 390, 844, mobile=True)
    seed_entries(page)
    play_vs(page, red=9, blue=13)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    geo = page.evaluate(GEOM_JS)
    red = page.evaluate(SIDE_STYLE_JS, "Red")
    blue = page.evaluate(SIDE_STYLE_JS, "Blue")
    cards = page.evaluate(CARD_STYLE_JS)
    check("D 390 청홍: 두 칸", spot["on"] and spot["versus"])
    gap = geo["blueCol"]["t"] - geo["redCol"]["b"]
    check("D 390: 홍칸 위 · 청칸 아래 (겹침 0)", gap >= 0,
          json.dumps({"r": geo["redCol"], "b": geo["blueCol"], "gap": gap}, ensure_ascii=False))
    print(f"    두 칸 사이 여유: {gap}px")
    check("D 390: 두 칸이 화면 폭 안", geo["redCol"]["l"] >= 0 and geo["blueCol"]["r"] <= geo["vw"],
          f'{geo["redCol"]["l"]}~{geo["blueCol"]["r"]} / {geo["vw"]}')
    check("D 390: 두 칸 1~10등 · '나' 한 줄씩", spot["lists"]["red"]["count"] == 10
          and spot["lists"]["blue"]["count"] == 10 and red["tags"] == ["나"] and blue["tags"] == ["나"],
          f'{red["tags"]} / {blue["tags"]}')
    check("D 390: 반대편 코너 줄 강조 없음",
          red["oppTagCount"] == 0 and blue["oppTagCount"] == 0
          and all("255, 92, 120" not in c and "92, 157, 255" not in c for c in red["oppBorders"] + blue["oppBorders"]))
    check("D 390: '나' 줄 은색", red["meBorder"] == SILVER and blue["meBorder"] == SILVER,
          f'{red["meBorder"]} / {blue["meBorder"]}')
    check("D 390: 이름 ≥ 13px · 학년 ≥ 10px (v109 11px/8.5px 보다 큼)",
          red["firstNmFont"] >= 13 and red["pillFont"] >= 10,
          f'{red["firstNmFont"]} / {red["pillFont"]}')
    check("D 390: 이름 잘림 없음 (두 칸)", all(c <= 0 for c in red["clip"] + blue["clip"]),
          str(red["clip"] + blue["clip"]))
    check("D 390: 카드 이름 ≥ 14px · 학년 ≥ 11px · 잘림 0",
          cards["Red"]["nmFont"] >= 14 and cards["Blue"]["nmFont"] >= 14
          and cards["Red"]["subFont"] >= 11 and cards["Blue"]["subFont"] >= 11
          and all(v["nmClip"] <= 0 and v["subClip"] <= 0 and v["innerOver"] == [0, 0] for v in cards.values()),
          json.dumps({k: (v["nmFont"], v["subFont"], v["nmClip"], v["subClip"], v["innerOver"]) for k, v in cards.items()},
                     ensure_ascii=False))
    check("D 390: 카드가 각 칸 목록 위", geo["redCard"]["b"] <= geo["redList"]["t"] + 1
          and geo["blueCard"]["b"] <= geo["blueList"]["t"] + 1)
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("D 390 가로 넘침 0", ov["over"][0] == 0 and ov["bodyX"] == 0
          and all(l[0] == 0 for l in ov["lists"]), json.dumps(ov))
    check("D 390 세로도 한 화면", ov["over"][1] == 0, json.dumps(ov))
    check("D 390 버튼이 화면 안", geo["foot"] and geo["foot"]["b"] <= geo["vh"], json.dumps(geo["foot"]))
    page.screenshot(path=SHOT_LOCAL_390)
    print("    저장:", SHOT_LOCAL_390)

    # 1인 도전도 390에서 잘림 없이
    stop(page)
    seed_entries(page)
    play_solo(page, hits=6)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    solo = page.evaluate(SOLO_STYLE_JS)
    ov = page.evaluate(OVERFLOW_JS, "balloonOver")
    check("D 390 1인: 이름 잘림 없음 · 글자 ≥ 15px",
          all(c <= 0 for c in solo["clip"]) and solo["nmFont"] >= 15, f'{solo["nmFont"]} / {solo["clip"]}')
    check("D 390 1인: 넘침 0", ov["over"] == [0, 0] and ov["bodyX"] == 0, json.dumps(ov))
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D2
VIEWPORTS = [(360, 640, True), (375, 667, True), (390, 844, True), (412, 915, True),
             (768, 1024, True), (1024, 768, False), (1280, 720, False), (1920, 1080, False)]


def viewport_sweep(browser):
    section("D2. 여러 화면 크기 — 겹침·넘침·잘림 0 (이름 크게 한 뒤에도)")
    for w, h, mob in VIEWPORTS:
        ctx, page, errs = open_page(browser, w, h, mobile=mob)
        seed_entries(page)
        play_vs(page, red=9, blue=13)
        page.evaluate("() => SK.balloon.finish()")
        page.wait_for_timeout(3400)
        geo = page.evaluate(GEOM_JS)
        red = page.evaluate(SIDE_STYLE_JS, "Red")
        blue = page.evaluate(SIDE_STYLE_JS, "Blue")
        cards = page.evaluate(CARD_STYLE_JS)
        ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
        stacked = w < 760
        gap = (geo["blueCol"]["t"] - geo["redCol"]["b"]) if stacked else 0
        two = (geo["redCol"]["r"] <= geo["blueCol"]["l"]) if not stacked else True
        t = f"{w}×{h}"
        check(f"D2 {t}: 두 칸 {'위·아래' if stacked else '나란히'} (겹침 0)",
              two and gap >= 0,
              json.dumps({"r": geo["redCol"], "b": geo["blueCol"], "gap": gap}, ensure_ascii=False))
        # 360×640·375×667 같은 아주 작은 폰은 1~10등 목록 두 칸이 한 화면에 안 들어가 세로 스크롤이 필요합니다.
        #   (v109 에서도 같은 상태였고, 그때는 칸이 겹쳤습니다 — v110 은 겹치지 않고 스크롤)
        small_phone = h < 700
        ok_over = (ov["over"][0] == 0 and ov["bodyX"] == 0 and all(l[0] == 0 for l in ov["lists"]))
        ok_fit = ov["over"][1] == 0 and geo["foot"]["b"] <= geo["vh"]
        check(f"D2 {t}: 가로 넘침 0 · " + ("한 화면" if not small_phone else "세로 스크롤 허용"),
              ok_over and (ok_fit or small_phone),
              json.dumps(ov) + " foot=" + json.dumps(geo["foot"]))
        clip = red["clip"] + blue["clip"]
        check(f"D2 {t}: 이름 잘림 0 · '나' 은색 · 이름 {red['firstNmFont']}px",
              all(c <= 0 for c in clip) and red["meBorder"] == SILVER and blue["meBorder"] == SILVER
              and red["firstNmFont"] >= (12 if w < 760 else 15),
              json.dumps(clip) + f' {red["meBorder"]} {red["firstNmFont"]}px')
        check(f"D2 {t}: 카드 이름·학년 잘림 0",
              all(v["nmClip"] <= 0 and v["subClip"] <= 0 and v["innerOver"] == [0, 0] for v in cards.values()),
              json.dumps({k: (v["nmClip"], v["subClip"], v["innerOver"]) for k, v in cards.items()},
                         ensure_ascii=False))
        check(f"D2 {t}: 콘솔 오류 0", not errs, "; ".join(errs[:2]))
        ctx.close()


# ---------------------------------------------------------------- E
def unit_check():
    section("E. 단위 테스트 (기존 1430개 회귀)")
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
    sw = urllib.request.urlopen(LIVE + "sw.js?nocache=110", timeout=20).read().decode("utf-8", "replace")
    check("라이브 sw.js CACHE = smartkick-v110", "smartkick-v110" in sw, sw[:80])
    ctx, page, errs = open_page(browser, 1280, 800, live=True)
    check("라이브 Patch 1.0.110", "Patch 1.0.110" in page.content(), "배지 없음")
    check("라이브 core 로드 = 1000ms", page.evaluate("() => window.GameCore.BALLOON_RELOAD_MS") == 1000)

    seed_entries(page)
    play_vs(page, red=9, blue=13)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(3600)
    spot = page.evaluate("() => SK.balloon.spot()")
    red = page.evaluate(SIDE_STYLE_JS, "Red")
    blue = page.evaluate(SIDE_STYLE_JS, "Blue")
    cards = page.evaluate(CARD_STYLE_JS)
    check("라이브 청홍: 좌우 두 칸 · 1~10등", spot["on"] and spot["lists"]["red"]["count"] == 10
          and spot["lists"]["blue"]["count"] == 10)
    check("라이브: 반대편 코너 이름표 없음 (내 줄만 '나')",
          red["tags"] == ["나"] and blue["tags"] == ["나"], json.dumps({"r": red["tags"], "b": blue["tags"]}, ensure_ascii=False))
    check("라이브: '나' 줄 은색 테두리", red["meBorder"] == SILVER and blue["meBorder"] == SILVER,
          f'{red["meBorder"]} / {blue["meBorder"]}')
    check("라이브: 이름 크게 (≥15px) · 잘림 0", red["nmFont"] >= 15 and all(c <= 0 for c in red["clip"] + blue["clip"]),
          f'{red["nmFont"]} / {red["clip"]}')
    check("라이브: 카드 이름·학년 크게 · 잘림 0",
          cards["Red"]["nmFont"] >= 19 and cards["Red"]["subFont"] >= 14
          and all(v["nmClip"] <= 0 and v["subClip"] <= 0 for v in cards.values()),
          json.dumps({k: (v["nmFont"], v["subFont"]) for k, v in cards.items()}, ensure_ascii=False))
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
    red = page.evaluate(SIDE_STYLE_JS, "Red")
    cards = page.evaluate(CARD_STYLE_JS)
    ov = page.evaluate(OVERFLOW_JS, "balloonVsOver")
    check("라이브 390: 위·아래 쌓임", geo["redCol"]["b"] <= geo["blueCol"]["t"],
          json.dumps({"r": geo["redCol"], "b": geo["blueCol"]}, ensure_ascii=False))
    check("라이브 390: '나' 한 줄 · 은색 · 이름 ≥ 13px · 잘림 0",
          red["tags"] == ["나"] and red["meBorder"] == SILVER
          and red["firstNmFont"] >= 13 and all(c <= 0 for c in red["clip"]),
          f'{red["meBorder"]} / {red["firstNmFont"]} / {red["clip"]}')
    check("라이브 390: 카드 이름·학년 잘림 0",
          all(v["nmClip"] <= 0 and v["subClip"] <= 0 and v["innerOver"] == [0, 0] for v in cards.values()),
          json.dumps({k: (v["nmClip"], v["subClip"], v["innerOver"]) for k, v in cards.items()}, ensure_ascii=False))
    check("라이브 390 가로 넘침 0", ov["over"][0] == 0 and ov["bodyX"] == 0
          and all(l[0] == 0 for l in ov["lists"]), json.dumps(ov))
    check("라이브 390 세로 한 화면", ov["over"][1] == 0, json.dumps(ov))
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
            if want("S"):
                viewport_sweep(browser)
        if live and want("L"):
            live_check(browser)
        browser.close()

    print("\n" + "=" * 78)
    ok = sum(1 for _, p, _ in RESULTS if p)
    fail = [n for n, p, d in RESULTS if not p]
    print(f"[v110] {ok}/{len(RESULTS)} 통과" + ((" · 실패 " + str(len(fail))) if fail else ""))
    if fail:
        for n in fail:
            print("   ✗ " + n)
        sys.exit(1)
    print("모두 통과 ✅")


main()
