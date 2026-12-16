#!/usr/bin/env python3
"""SMART KICKER v103 — 🎈 풍선 터트리기 홈 카드 · 시작 화면 · 순위표를 ⚡ 스피드 랭킹/랭킹전과 같은 모양으로
--------------------------------------------------------------------------------
2026-12-16 사용자 요청:
  "풍선터트리기시작버튼이 너무 길어 밑에있는 랭킹전 처럼 바꿔줘 그리고 순위표 들어가면
   랭킹전처럼 깔끔하게좀 해줘 랭킹초기화 기능하고 지금 학년하고 초가 붙어있어서 헷갈려
   랭킹전 ui하고 똑같이 배치해줘"

  1. 홈 🎈 카드: 화면 끝까지 늘어나던 [시작 ▶] 대신 스피드 랭킹 카드처럼
     [🏆 순위표 보기] + [🎈 풍선 터트리기 하러 가기] 두 버튼
  2. 시작(입구) 화면: 모드·시간·화살을 한 줄에 붙이지 않고 '설정' 칸에 한 줄씩,
     학년·이름은 따로 칸으로 (랭킹전 준비처럼)
  3. 순위표: 헤더(제목·참가자 수) + 🗑️ 랭킹 초기화 + ← 메인 모드 선택,
     시간대 탭 줄 · 학년 탭 줄을 따로, 10명 단위 페이징, 🎈 하러 가기 CTA
  4. 🗑️ 랭킹 초기화는 그 도장코드의 풍선 순위만 지운다 (스피드 랭킹·다른 모드 기록은 그대로)

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v103-balloon-ui.py [--live] [--only=A,B,C,D,E,F]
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
PORT = 8903
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM_PARAM = "0103"
ROOM = "0103"                     # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_HOME = os.path.join(SHOTS, "smart-kicker-v103-home-1280.png")
SHOT_SETUP = os.path.join(SHOTS, "smart-kicker-v103-setup-1280.png")
SHOT_RANK = os.path.join(SHOTS, "smart-kicker-v103-rank-1280.png")
SHOT_RANK_P2 = os.path.join(SHOTS, "smart-kicker-v103-rank-page2-1280.png")
SHOT_VS = os.path.join(SHOTS, "smart-kicker-v103-setup-versus-1280.png")
SHOT_PHONE = os.path.join(SHOTS, "smart-kicker-v103-home-phone-900.png")
TMP = os.path.join(WS, "work", "v103")
os.makedirs(TMP, exist_ok=True)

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
    section("A. 문법 · 버전 (v103)")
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
            ok, err = True, ""
        except Exception as e:
            ok, err = False, str(e)
        check(f"{f} 문법", ok, err)
    sw = read("sw.js")
    check("sw.js CACHE = smartkick-v103", "smartkick-v103" in sw)
    check("index.html Patch 1.0.103 배지", "Patch 1.0.103" in html)
    check("index.html 스크립트 ?v=103", "js/core.js?v=103" in html and "js/sfx.js?v=103" in html)
    sensor = read("sensor.html")
    check("sensor.html Patch 1.0.103 · ?v=103",
          "Patch 1.0.103" in sensor and "js/core.js?v=103" in sensor)
    check("sw.js precache ?v=103", "./js/core.js?v=103" in sw)
    check("예전 v102 표기 없음",
          "1.0.102" not in html and "smartkick-v102" not in sw and "?v=102" not in sensor)


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    html = read("index.html")

    # 1) 홈 카드 — 두 버튼
    check("홈 카드: [🏆 순위표 보기] 버튼", 'id="btnBalloonBoard"' in html and "🏆 순위표 보기</button>" in html)
    check("홈 카드: [🎈 풍선 터트리기 하러 가기] 버튼", "🎈 풍선 터트리기 하러 가기</button>" in html)
    check("홈 카드: 늘어나던 [시작 ▶] 버튼 사라짐",
          '<button class="mc-go start" data-start="balloon">시작 ▶</button>' not in html)
    check("홈 CSS: 두 버튼은 스피드 랭킹 카드처럼 한 줄씩(flex-direction:column)",
          ".mode-card.balloon .mc-go-row{margin-top:auto; flex-direction:column; gap:6px}" in html)
    check("홈 CSS: 폰 가로(한 줄 카드)에서는 나란히",
          "flex-direction:row; flex-wrap:wrap; justify-content:flex-start" in html)

    # 2) 시작 화면 — 설정 칸 분리
    check("입구: '설정' 칸(blc-set) 있음", 'class="blc-set"' in html)
    check("입구: 모드 · 시간 · 화살 세 줄로 나뉨",
          html.count('class="blc-set-row"') == 3
          and ">모드<" in html and ">시간<" in html and ">화살<" in html)
    check("입구: 시간 칩과 화살 칩이 더 이상 같은 줄(blc-top)에 있지 않음",
          '<div class="blc-top">' not in html)
    check("입구 CSS: 설정 줄 라벨(blc-set-lbl) 스타일", ".blc-set-lbl{" in html and ".blc-set-row{" in html)

    # 3) 순위표 — 랭킹전과 같은 판
    panel = html[html.index('<div class="bl-board" id="balloonBoard">'):]
    panel = panel[:panel.index("<!-- ⏰ TIME OVER -->") if "<!-- ⏰ TIME OVER -->" in panel else 2600]
    check("순위표: 제목 + 참가자 수(rkv-head)", "풍선 터트리기 순위표" in panel and 'id="blBoardCount"' in panel)
    check("순위표: 🗑️ 랭킹 초기화 버튼", 'id="balloonBoardReset"' in panel and "🗑️ 랭킹 초기화" in panel)
    check("순위표: ← 메인 모드 선택 버튼", 'id="balloonBoardHome"' in panel and "← 메인 모드 선택" in panel)
    check("순위표: 시간대 탭(rk-tabs) 따로", 'class="rk-tabs" id="balloonDurTabs"' in panel)
    check("순위표: 학년 탭(rk-grades) 따로", 'class="rk-grades" id="balloonGradeTabs"' in panel)
    check("순위표: 10명 단위 페이징(◀ 이전 10명 · 다음 10명 ▶)",
          "◀ 이전 10명" in panel and "다음 10명 ▶" in panel and 'data-bl-page="prev"' in panel)
    check("순위표: 🎈 풍선 터트리기 하러 가기 CTA", 'id="balloonBoardGo"' in panel and "🎈 풍선 터트리기 하러 가기" in panel)
    check("순위표: 옛 한 줄 필터(bl-rank-head) 사라짐", 'class="bl-rank-head"' not in panel)
    check("순위표 CSS: 랭킹전과 같은 판(bl-board-panel)", ".bl-board-panel{" in html)
    check("순위표 JS: 초기화는 풍선 순위(balloonRanks)만 지움",
          "App.roomRef.child('balloonRanks').remove()" in html
          and "App.roomRef.child('balloonRanks/' + d).remove()" in html)

    # 4) 학년·초 붙어 헷갈리던 줄
    check("순위표 줄: 시간 칸(bl-dur) 없애고 학년 표식으로",
          "class=\"bl-dur\"" not in html and "<span class=\"rk-grade\">" in html)
    check("결과 화면 줄에서도 시간 칸 제거", "'<span class=\"bl-dur\">'" not in html)


# ---------------------------------------------------------------- 브라우저 도우미
def open_app(browser, w=1280, h=720, mobile=False, live=False, seed=None):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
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
    page.on("console", lambda m: errs.append("console: " + m.text)
            if m.type == "error" and "Permissions policy violation" not in m.text else None)
    url = (LIVE if live else f"{BASE}/smart-kicker/index.html") + f"?room={ROOM_PARAM}"
    page.goto(url, wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    page.wait_for_timeout(500)
    if seed:
        page.evaluate(seed)
        page.reload(wait_until="load")
        page.wait_for_function("() => !!window.SK", timeout=30000)
        page.wait_for_timeout(600)
    return ctx, page, errs


def clear_test_room(page):
    """전용 방 0103 의 풍선 기록만 지웁니다 (실사용 0000 은 절대 건드리지 않음)"""
    room = page.evaluate("() => SK.App.settings.roomCode")
    if room != ROOM:
        raise SystemExit("테스트 방이 0103 이 아닙니다: " + str(room))
    page.evaluate("() => { try { SK.App.roomRef.child('balloonRanks').remove(); } catch (e) {} }")
    page.evaluate("() => { try { SK.App.local.balloon = {}; localStorage.removeItem('sk_balloon_ranks_v1'); } catch (e) {} }")
    page.wait_for_timeout(900)


SEED = """
() => {
  const mk = (name, grade, score, dur) => ({ name, grade, score, duration: dur, at: Date.now() });
  const n30 = [['김민준','1학년',2400],['이서연','2학년',2400],['박도윤','유치',1900],['최지우','3학년',1750],
               ['정하준','1학년',1500],['강수아','4학년',1300],['조은우','2학년',1150],['윤서준','5학년',1000],
               ['임채원','6·중고',900],['한지호','3학년',800],['오예린','유치',700],['서준혁','4학년',600]];
  const data = {'10':{}, '30':{}, '60':{}};
  n30.forEach(([n,g,s], i) => { data['30']['seed30_' + i] = mk(n,g,s,30); });
  data['10']['seed10_0'] = mk('신유진','1학년',800,10);
  data['60']['seed60_0'] = mk('권태윤','2학년',4200,60);
  localStorage.setItem('sk_balloon_ranks_v1', JSON.stringify({ '0103': data }));
  return true;
}
"""


def box(page, sel):
    return page.evaluate("""(s) => { const e = document.querySelector(s); if (!e) return null;
        const r = e.getBoundingClientRect();
        return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
                right: Math.round(r.right), bottom: Math.round(r.bottom)}; }""", sel)


# ---------------------------------------------------------------- C
def home_card_check(browser):
    section("C. 홈 🎈 카드 — [🏆 순위표 보기] + [🎈 풍선 터트리기 하러 가기] (랭킹 카드와 같은 모양)")
    ctx, page, errs = open_app(browser, 1280, 720)
    page.screenshot(path=SHOT_HOME)
    info = page.evaluate("""() => {
      const card = document.querySelector('.mode-card.balloon');
      const rank = document.querySelector('.mode-card.ranking');
      const btn = s => { const e = document.querySelector(s); if (!e) return null;
        const r = e.getBoundingClientRect(); return {x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),
        h:Math.round(r.height), text:e.textContent.trim(), cls:e.className}; };
      return {
        card: {h: Math.round(card.getBoundingClientRect().height), scroll: card.scrollHeight},
        start: btn('[data-start="balloon"]'),
        board: btn('#btnBalloonBoard'),
        rankView: btn('#btnRankView'),
        rankGo: btn('#btnRankChallenge'),
        cardW: Math.round(card.getBoundingClientRect().width),
        cardX: Math.round(card.getBoundingClientRect().x),
        cardR: Math.round(card.getBoundingClientRect().right),
        rankW: Math.round(rank.querySelector('#btnRankView').getBoundingClientRect().width)
      };
    }""")
    print("    카드 버튼:", json.dumps(info, ensure_ascii=False))
    check("홈: 순위표 보기 버튼 글자", info["board"] and info["board"]["text"] == "🏆 순위표 보기", str(info["board"]))
    check("홈: 하러 가기 버튼 글자",
          info["start"] and info["start"]["text"] == "🎈 풍선 터트리기 하러 가기", str(info["start"]))
    check("홈: 두 버튼이 카드 폭을 꽉 채우지 않고 랭킹 카드처럼 한 줄씩 쌓임",
          info["start"]["y"] > info["board"]["y"] and abs(info["start"]["x"] - info["board"]["x"]) <= 1)
    check("홈: 두 버튼 폭이 카드 안 (넘치지 않음)",
          info["start"]["x"] >= info["cardX"] and info["start"]["x"] + info["start"]["w"] <= info["cardR"] + 40,
          f'card {info["cardX"]}~{info["cardR"]} / btn {info["start"]["x"]}~{info["start"]["x"]+info["start"]["w"]}')
    check("홈: 버튼 폭이 스피드 랭킹 카드 버튼과 같은 결",
          abs(info["start"]["w"] - info["rankGo"]["w"]) < 200, f'{info["start"]["w"]} vs {info["rankGo"]["w"]}')
    check("홈: 카드 내용이 잘리지 않음 (scrollHeight <= height+2)", info["card"]["scroll"] <= info["card"]["h"] + 2, str(info["card"]))

    # 순위표 보기 → 순위표 판이 바로 열린다
    page.evaluate("() => { document.getElementById('btnBalloonBoard').click(); }")
    page.wait_for_timeout(700)
    st = page.evaluate("() => SK.balloon.board()")
    check("홈 [🏆 순위표 보기] → 순위표 판 열림", st["on"] is True, str(st["on"]))
    check("홈 [🏆 순위표 보기] → 풍선 모드로 들어감",
          page.evaluate("() => SK.App.run && SK.App.run.mode") == "balloon")
    # 하러 가기 → 입구
    page.evaluate("() => document.getElementById('balloonBoardHome').click()")
    page.wait_for_timeout(400)
    page.evaluate("() => { document.querySelector('[data-start=\"balloon\"]').click(); }")
    page.wait_for_timeout(900)
    check("홈 [🎈 하러 가기] → 시작(입구) 화면",
          page.evaluate("() => document.body.classList.contains('balloon-setup-on')"))
    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()

    # 폰 가로(900) — 랭킹 카드처럼 두 버튼이 나란히
    ctx2, page2, errs2 = open_app(browser, 900, 430, mobile=True)
    page2.screenshot(path=SHOT_PHONE)
    ph = page2.evaluate("""() => {
      const b = document.getElementById('btnBalloonBoard').getBoundingClientRect();
      const s = document.querySelector('[data-start="balloon"]').getBoundingClientRect();
      const c = document.querySelector('.mode-card.balloon').getBoundingClientRect();
      return {bx:Math.round(b.x), by:Math.round(b.y), bw:Math.round(b.width),
              sx:Math.round(s.x), sy:Math.round(s.y), sw:Math.round(s.width),
              cw:Math.round(c.width), cr:Math.round(c.right)};
    }""")
    print("    폰 가로 버튼:", ph)
    check("폰 가로: 두 버튼이 같은 줄에 나란히", abs(ph["by"] - ph["sy"]) <= 2 and ph["sx"] > ph["bx"])
    check("폰 가로: 시작 버튼이 화면 끝까지 늘어나지 않음", ph["sw"] < ph["cw"] * 0.7, str(ph))
    check("폰 가로: 두 버튼이 카드 안에 들어옴", ph["sx"] + ph["sw"] <= ph["cr"] + 1, str(ph))
    check("C(폰) 콘솔 오류 0", not errs2, "; ".join(errs2[:3]))
    ctx2.close()


# ---------------------------------------------------------------- D
def setup_check(browser):
    section("D. 시작(입구) 화면 — 모드·시간·화살 / 학년·이름을 랭킹전처럼 구획 분리")
    ctx, page, errs = open_app(browser, 1280, 720)
    page.evaluate("() => SK.startGame('balloon', {duration: 30, mode: 'solo'})")
    page.wait_for_timeout(900)
    page.screenshot(path=SHOT_SETUP)
    g = page.evaluate("""() => {
      const q = s => { const e = document.querySelector(s); if (!e) return null;
        const r = e.getBoundingClientRect(); return {x:Math.round(r.x),y:Math.round(r.y),
        w:Math.round(r.width),h:Math.round(r.height),bottom:Math.round(r.bottom),right:Math.round(r.right)}; };
      const labels = [...document.querySelectorAll('.blc-set-lbl')].map(e => e.textContent.trim());
      const rows = [...document.querySelectorAll('.blc-set-row')].map(e => Math.round(e.getBoundingClientRect().y));
      return {set: q('.blc-set'), rows, labels,
              mode: q('#balloonModeRow'), dur: q('#balloonDurRow'), swing: q('#balloonSwingRow'),
              name: q('#balloonNameRow'), grade: q('#balloonGrade'), start: q('#balloonStart'),
              card: q('.bl-card'), stage: q('#balloonStage')};
    }""")
    print("    입구 구획:", json.dumps(g, ensure_ascii=False))
    check("입구: 설정 칸 라벨이 모드·시간·화살", g["labels"] == ["모드", "시간", "화살"], str(g["labels"]))
    check("입구: 세 설정이 서로 다른 줄 (세로로 쌓임)",
          g["rows"] == sorted(g["rows"]) and len(set(g["rows"])) == 3, str(g["rows"]))
    check("입구: 설정 칸과 학년·이름 칸이 겹치지 않고 위아래로 나뉨",
          g["set"]["bottom"] <= g["name"]["y"] + 1, f'{g["set"]["bottom"]} > {g["name"]["y"]}')
    check("입구: 시간 칩이 학년·이름 칸과 다른 줄", g["dur"]["bottom"] <= g["name"]["y"] + 1)
    check("입구: 카드가 화면 안에 다 들어옴",
          g["card"]["y"] >= 0 and g["card"]["bottom"] <= g["stage"]["bottom"] + 1,
          f'{g["card"]} / {g["stage"]}')
    check("입구: 시작 버튼이 보임", g["start"]["w"] > 100 and g["start"]["h"] > 20)

    # 칩 동작 — 10초 · 빠름
    page.click('#balloonDurRow [data-bl-dur="10"]')
    page.wait_for_timeout(250)
    page.click('#balloonSwingRow [data-bl-swing="fast"]')
    page.wait_for_timeout(250)
    st = page.evaluate("() => ({dur: SK.balloon.state() && SK.App.run.duration, "
                       "swing: SK.App.settings.balloonSwing, "
                       "durOn: (document.querySelector('#balloonDurRow .bl-opt.on')||{}).textContent, "
                       "swingOn: (document.querySelector('#balloonSwingRow .bl-opt.on')||{}).textContent})")
    print("    칩 선택:", st)
    check("입구: 시간 칩을 누르면 10초로 바뀜", st["durOn"] == "10초", str(st))
    check("입구: 화살 칩을 누르면 빠름으로 바뀜", st["swingOn"] == "빠름", str(st))
    # 청홍 대결로 바꾸면 홍·청 이름 칸
    page.click('#balloonModeRow [data-bl-mode="versus"]')
    page.wait_for_timeout(500)
    page.screenshot(path=SHOT_VS)
    vs = page.evaluate("""() => ({
      team: getComputedStyle(document.getElementById('balloonTeamRow')).display,
      name: getComputedStyle(document.getElementById('balloonNameRow')).display,
      setRows: document.querySelectorAll('.blc-set-row').length,
      start: !!document.getElementById('balloonStart')
    })""")
    check("입구(청홍): 홍·청 이름 칸이 나오고 1인 칸은 숨음", vs["team"] != "none" and vs["name"] == "none", str(vs))
    check("입구(청홍): 설정 칸·시작 버튼 그대로", vs["setRows"] == 3 and vs["start"], str(vs))
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- E
def board_check(browser):
    section("E. 🏆 순위표 — 랭킹전과 같은 배치 · 10명 페이징 · 초기화")
    ctx, page, errs = open_app(browser, 1280, 720)
    clear_test_room(page)
    page.reload(wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    page.wait_for_timeout(400)
    page.evaluate(SEED)
    page.reload(wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    page.wait_for_timeout(700)
    # 스피드 랭킹 기록 하나를 심어 두고, 풍선 초기화가 건드리지 않는지 본다
    page.evaluate("""() => new Promise(res => {
        SK.App.roomRef.child('rankings/30/speed_seed').set(
          {name: '스피드검사', grade: '1학년', hits: 123, duration: 30, at: 1}, () => res(true));
      })""")
    page.wait_for_timeout(900)
    check("준비: 스피드 랭킹 기록 1개 심음",
          bool(page.evaluate("() => (SK.App.data.rankings['30'] || {}).speed_seed")))
    page.evaluate("() => SK.startGame('balloon', {duration: 30, mode: 'solo'})")
    page.wait_for_timeout(700)
    page.evaluate("() => SK.balloon.boardOpen()")
    page.wait_for_timeout(600)
    page.screenshot(path=SHOT_RANK)

    b = page.evaluate("() => SK.balloon.board()")
    print("    순위표:", json.dumps(b, ensure_ascii=False)[:500])
    check("순위표: 30초 판이 먼저 열림", b["durLabel"] == "30초" and "30초*" in b["tabs"]["dur"], str(b["tabs"]))
    check("순위표: 참가자 수 12명", b["count"] == "12명", b["count"])
    check("순위표: 한 페이지 10명", b["rowCount"] == 10, str(b["rowCount"]))
    check("순위표: 공동 1등 2명이 1등·1등", b["rows"][0].startswith("1등") and b["rows"][1].startswith("1등"), str(b["rows"][:2]))
    check("순위표: 점수 높은 순 (2,400 → 800)",
          "2,400" in b["rows"][0] and "800" in b["rows"][9], str(b["rows"][:1] + b["rows"][-1:]))
    check("순위표: 다음 10명 버튼 켜짐 · 이전 꺼짐", b["nextOff"] is False and b["prevOff"] is True)

    geo = page.evaluate("""() => {
      const q = s => { const e = document.querySelector(s); if (!e) return null;
        const r = e.getBoundingClientRect(); return {x:Math.round(r.x),y:Math.round(r.y),
        w:Math.round(r.width),h:Math.round(r.height),bottom:Math.round(r.bottom),right:Math.round(r.right)}; };
      return {dur: q('#balloonDurTabs'), grade: q('#balloonGradeTabs'), list: q('#balloonBoardList'),
              pager: q('#balloonBoardPager'), go: q('#balloonBoardGo'), reset: q('#balloonBoardReset'),
              home: q('#balloonBoardHome'), head: q('.bl-board-panel .rkv-head'),
              panel: q('.bl-board-panel'), stage: q('#balloonStage')};
    }""")
    print("    배치:", json.dumps(geo, ensure_ascii=False))
    check("순위표: 시간대 탭과 학년 탭이 서로 다른 줄",
          geo["grade"]["y"] >= geo["dur"]["bottom"] - 2 and geo["grade"]["y"] > geo["dur"]["y"], str(geo))
    check("순위표: 목록이 학년 탭 아래 · 페이저가 목록 아래",
          geo["list"]["y"] >= geo["grade"]["bottom"] - 2 and geo["pager"]["y"] >= geo["list"]["bottom"] - 2)
    check("순위표: 🗑️ 랭킹 초기화 · ← 메인 모드 선택이 헤더 오른쪽 위",
          geo["reset"]["x"] > geo["panel"]["x"] + geo["panel"]["w"] / 2 and geo["reset"]["y"] < geo["dur"]["y"])
    check("순위표: CTA가 오른쪽 아래",
          geo["go"]["x"] > geo["panel"]["x"] + geo["panel"]["w"] / 2 and geo["go"]["bottom"] > geo["panel"]["bottom"] - 30)
    check("순위표: 판이 화면 안에 다 들어옴 (넘침 없음)",
          geo["panel"]["right"] <= geo["stage"]["right"] + 1 and geo["panel"]["bottom"] <= geo["stage"]["bottom"] + 1)

    # 다음 10명
    page.click("#balloonBoardNext")
    page.wait_for_timeout(350)
    b2 = page.evaluate("() => SK.balloon.board()")
    page.screenshot(path=SHOT_RANK_P2)
    check("순위표: [다음 10명] → 11~12위 2명", b2["rowCount"] == 2 and "11등" in b2["rows"][0], str(b2["rows"]))
    check("순위표: 2페이지에서 다음 꺼짐 · 이전 켜짐", b2["nextOff"] is True and b2["prevOff"] is False)
    page.click("#balloonBoardPrev")
    page.wait_for_timeout(300)
    check("순위표: [이전 10명] → 1페이지로", page.evaluate("() => SK.balloon.board()")["rowCount"] == 10)

    # 학년 필터
    page.click('#balloonGradeTabs [data-bl-tab-grade="1학년"]')
    page.wait_for_timeout(300)
    g1 = page.evaluate("() => SK.balloon.board()")
    check("순위표: 학년 필터(1학년) → 1학년만 2명",
          g1["rowCount"] == 2 and g1["count"] == "2명" and all("1학년" in r for r in g1["rows"]), str(g1["rows"]))
    page.click('#balloonGradeTabs [data-bl-tab-grade="all"]')
    page.wait_for_timeout(250)

    # 시간대 탭
    page.click('#balloonDurTabs [data-bl-tab-dur="60"]')
    page.wait_for_timeout(300)
    d60 = page.evaluate("() => SK.balloon.board()")
    check("순위표: 1분 탭 → 1분 기록 1명", d60["rowCount"] == 1 and d60["durLabel"] == "1분", str(d60["rows"]))
    page.click('#balloonDurTabs [data-bl-tab-dur="30"]')
    page.wait_for_timeout(300)

    # 🗑️ 랭킹 초기화 — 모달 확인 후 현재 시간대만
    page.click("#balloonBoardReset")
    page.wait_for_timeout(400)
    modal = page.evaluate("""() => ({show: document.getElementById('balloonResetModal').classList.contains('show'),
      desc: document.getElementById('balloonResetDesc').textContent,
      one: document.getElementById('balloonResetOne').textContent})""")
    check("초기화: 확인 창이 뜨고 범위를 고르게 함",
          modal["show"] and "30초" in modal["desc"] and "30초" in modal["one"], str(modal))
    page.evaluate("""() => { window.__toast = []; const t = document.getElementById('toast');
        window.__toastEl = t; }""")
    page.click("#balloonResetOne")
    page.wait_for_timeout(600)
    r1 = page.evaluate("() => SK.balloon.board()")
    check("초기화: 30초 순위가 비워짐", r1["rowCount"] == 0 and r1["count"] == "0명", str(r1)[:200])
    check("초기화: 확인 창이 닫힘",
          not page.evaluate("() => document.getElementById('balloonResetModal').classList.contains('show')"))
    als = page.evaluate("() => Object.keys(SK.balloon.entries(30)).length")
    check("초기화: 저장소에서도 30초 기록 삭제", als == 0, str(als))
    page.click('#balloonDurTabs [data-bl-tab-dur="60"]')
    page.wait_for_timeout(300)
    check("초기화: 다른 시간대(1분) 기록은 그대로 1명",
          page.evaluate("() => SK.balloon.board()")["rowCount"] == 1)
    # 모든 시간대
    page.click("#balloonBoardReset")
    page.wait_for_timeout(300)
    page.click("#balloonResetAll")
    page.wait_for_timeout(600)
    left = page.evaluate("""() => ({d60: Object.keys(SK.balloon.entries(60)).length,
        d10: Object.keys(SK.balloon.entries(10)).length,
        speed: Object.keys(SK.App.data.rankings || {}).length})""")
    check("초기화(모든 시간대): 풍선 순위가 모두 비워짐", left["d60"] == 0 and left["d10"] == 0, str(left))
    check("초기화: 스피드 랭킹 기록은 건드리지 않음 (심어 둔 기록 그대로)",
          bool(page.evaluate("() => (SK.App.data.rankings['30'] || {}).speed_seed")), str(left))

    # CTA · 메인 모드 선택
    page.click("#balloonBoardGo")
    page.wait_for_timeout(400)
    check("순위표: [🎈 하러 가기] → 순위표 닫고 시작 화면",
          page.evaluate("() => !document.body.classList.contains('balloon-board-on')")
          and page.evaluate("() => document.body.classList.contains('balloon-setup-on')"))
    page.evaluate("() => SK.balloon.boardOpen()")
    page.wait_for_timeout(300)
    page.click("#balloonBoardHome")
    page.wait_for_timeout(500)
    check("순위표: [← 메인 모드 선택] → 홈으로",
          page.evaluate("() => !SK.App.run && !document.body.classList.contains('balloon-board-on')"))
    # 상단 헤더의 [← 메인 모드 선택]으로 나가도 순위표 판이 남지 않는다
    page.evaluate("() => SK.startGame('balloon', {duration: 30, mode: 'solo'})")
    page.wait_for_timeout(500)
    page.evaluate("() => SK.balloon.boardOpen()")
    page.wait_for_timeout(300)
    page.evaluate("() => document.getElementById('topHome').click()")
    page.wait_for_timeout(500)
    check("순위표: 상단 [← 메인 모드 선택]으로 나가도 판이 남지 않음",
          page.evaluate("() => !document.body.classList.contains('balloon-board-on')"))
    check("E 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()

    # 빈 상태 — 기록 없이 순위표
    ctx2, page2, errs2 = open_app(browser, 1280, 720)
    page2.evaluate("() => { try { SK.App.roomRef.child('balloonRanks').remove(); } catch(e){} "
                   "try { SK.App.roomRef.child('rankings/30/speed_seed').remove(); } catch(e){} "
                   "SK.App.local.balloon = {}; }")
    page2.wait_for_timeout(800)
    page2.evaluate("() => SK.startGame('balloon', {duration: 10, mode: 'solo'})")
    page2.wait_for_timeout(500)
    page2.evaluate("() => SK.balloon.boardOpen()")
    page2.wait_for_timeout(500)
    e = page2.evaluate("() => SK.balloon.board()")
    check("순위표(빈 상태): '아직 기록이 없어요' 카드 + 0명",
          e["empty"] and e["count"] == "0명" and e["prevOff"] and e["nextOff"], str(e)[:220])
    check("E(빈 상태) 콘솔 오류 0", not errs2, "; ".join(errs2[:3]))
    ctx2.close()


# ---------------------------------------------------------------- F
def unit_check(browser):
    section("F. 단위 — 페이징 · 학년 필터 · 순위 계산 · 초기화 범위")
    ctx, page, errs = open_app(browser, 1280, 720)
    u = page.evaluate("""() => {
      const C = GameCore, out = {};
      out.win0 = C.rankPageWindow(0, 12, 10);
      out.win1 = C.rankPageWindow(1, 12, 10);
      out.win2 = C.rankPageWindow(2, 12, 10);
      out.winEmpty = C.rankPageWindow(0, 0, 10);
      const mk = (id, name, grade, score, dur) => ({ id, name, grade, score, duration: dur, at: 1 });
      const entries = {
        a: mk('a', '가', '1학년', 300, 30), b: mk('b', '나', '2학년', 300, 30),
        c: mk('c', '다', '1학년', 100, 30), d: mk('d', '라', '', 0, 30)
      };
      const all = C.balloonLeaderboard(entries, {});
      out.ranks = all.rows.map(r => r.name + ':' + r.rank + (r.shared ? '*' : ''));
      out.total = all.total;
      const g1 = C.balloonLeaderboard(entries, { grade: '1학년' });
      out.grade1 = g1.rows.map(r => r.name + ':' + r.rank);
      out.neg = C.sanitizeBalloonScore(-500);
      out.durs = C.BALLOON_DURATIONS.slice();
      out.durLabel = C.BALLOON_DURATIONS.map(d => C.balloonDurationLabel(d));
      return out;
    }""")
    print("    단위:", json.dumps(u, ensure_ascii=False))
    check("단위: 12명 → 1페이지 1~10위 · 2페이지 11~12위",
          u["win0"]["label"] == "1~10위" and u["win1"]["label"] == "11~12위", str(u["win0"]) + str(u["win1"]))
    check("단위: 페이지 범위를 벗어나면 마지막 페이지로",
          u["win2"]["page"] == 1 and u["win2"]["label"] == "11~12위", str(u["win2"]))
    check("단위: 빈 표는 '0명' · 이전/다음 모두 꺼짐",
          u["winEmpty"]["label"] == "0명" and not u["winEmpty"]["hasPrev"] and not u["winEmpty"]["hasNext"], str(u["winEmpty"]))
    check("단위: 같은 점수는 공동 1등 (1등* 1등* 3등)",
          u["ranks"] == ["가:1*", "나:1*", "다:3", "라:4"], str(u["ranks"]))
    check("단위: 학년 필터는 그 학년 안에서 다시 등수", u["grade1"] == ["가:1", "다:2"], str(u["grade1"]))
    check("단위: 시간대는 10초·30초·1분", u["durs"] == [10, 30, 60] and u["durLabel"] == ["10초", "30초", "1분"], str(u))
    check("F 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- G
def live_check(browser):
    section("G. 라이브 확인 (smartkick-v103)")
    ctx, page, errs = open_app(browser, 1280, 720, live=True)
    clear_test_room(page)
    page.reload(wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    page.wait_for_timeout(400)
    page.evaluate(SEED)
    page.reload(wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    page.wait_for_timeout(700)
    ver = page.evaluate("""() => ({
      patch: (document.getElementById('patchRefresh') || {}).textContent || '',
      core: [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src')).filter(s => s.includes('core.js'))[0]
    })""")
    print("    라이브:", ver)
    check("라이브: Patch 1.0.103 배지", "1.0.103" in ver["patch"], ver["patch"])
    check("라이브: core.js?v=103", ver["core"] == "js/core.js?v=103", ver["core"])
    page.screenshot(path=SHOT_HOME)
    page.evaluate("() => SK.startGame('balloon', {duration: 30, mode: 'solo'})")
    page.wait_for_timeout(900)
    page.screenshot(path=SHOT_SETUP)
    page.evaluate("() => SK.balloon.boardOpen()")
    page.wait_for_timeout(700)
    page.screenshot(path=SHOT_RANK)
    lb = page.evaluate("() => SK.balloon.board()")
    check("라이브: 순위표에 30초 기록이 보임", lb["rowCount"] == 10 and lb["count"] == "12명", str(lb)[:200])
    check("라이브: 초기화 버튼 존재", page.evaluate("() => !!document.getElementById('balloonBoardReset')"))
    check("G 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


def main():
    live = "--live" in sys.argv
    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = [x.strip().upper() for x in a.split("=", 1)[1].split(",")]
    if live and not only:
        only = ["A", "B", "G"]      # --live 는 정적 검사 + 라이브 확인만 (로컬 서버 없이)
    if not live:
        serve()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--force-device-scale-factor=1"])
        steps = [("A", lambda: syntax_check()),
                 ("B", lambda: implementation_check()),
                 ("F", lambda: unit_check(browser)),
                 ("C", lambda: home_card_check(browser)),
                 ("D", lambda: setup_check(browser)),
                 ("E", lambda: board_check(browser)),
                 ("G", lambda: live_check(browser) if live else None)]
        for key, fn in steps:
            if only and key not in only:
                continue
            if key == "G" and not live:
                continue
            fn()
        browser.close()

    ok = sum(1 for _, c, _ in results if c)
    total = len(results)
    print("\n" + "=" * 78)
    print(f"RESULT: {ok}/{total} 통과")
    if ok != total:
        for n, c, d in results:
            if not c:
                print("  FAIL -", n, "|", d)
    print("=" * 78)
    sys.exit(0 if ok == total else 1)


main()
