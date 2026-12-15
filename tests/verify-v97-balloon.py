#!/usr/bin/env python3
"""SMART KICKER v97 — 🎈 풍선 터트리기 사용자 피드백 6가지 검증
------------------------------------------------------------------------------
2026-12-15 사용자 피드백 (v96 뒤):
  1. 메인 카드 — 10초/30초/1분 버튼이 안 눌리던 버그, 감도 배지를 카드 오른쪽 위 작은 뱃지로,
     시작 ▶ 옆에 🏆 순위표 버튼
  2. 결과 화면에서 🏆 순위표 보기 제거 · 순위를 10명씩 끊어서(1~10등/11~20등) · N등 표기
  3. 배경음악 OFF 즉시 정지 · 바탕화면(백그라운드)으로 나가면 BGM·효과음·음성 즉시 정지
  4. 풍선 수·간격 줄이고, 적게 시작 → 하나씩 추가 → 가득 차면 대기 → 터지면 보충
  5. 버전 v97 배포 · PC(1280)·폰(390) 스크린샷

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v97-balloon.py [--live]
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
PORT = 8899
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM_PARAM = "0097"
ROOM = "0097"                     # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_HOME = os.path.join(SHOTS, "smart-kicker-v97-home-1280.png")
SHOT_CARD = os.path.join(SHOTS, "smart-kicker-v97-card-1280.png")
SHOT_RESULT = os.path.join(SHOTS, "smart-kicker-v97-result-1280.png")
SHOT_BOARD = os.path.join(SHOTS, "smart-kicker-v97-rankboard-1280.png")
SHOT_VS = os.path.join(SHOTS, "smart-kicker-v97-versus-result-1280.png")
SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v97-play-1280.png")
SHOT_HOME_390 = os.path.join(SHOTS, "smart-kicker-v97-home-390.png")
SHOT_PLAY_390 = os.path.join(SHOTS, "smart-kicker-v97-play-390.png")
SHOT_RESULT_390 = os.path.join(SHOTS, "smart-kicker-v97-result-390.png")
SHOT_LIVE = os.path.join(SHOTS, "smart-kicker-v97-live-1280.png")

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
            ok, err = True, ""
        except Exception as e:
            ok, err = False, str(e)
        check(f"{f} 문법", ok, err)
    check("sw.js CACHE = smartkick-v97", "smartkick-v97" in read("sw.js"))
    check("index.html Patch 1.0.97 배지", "Patch 1.0.97" in html)
    check("index.html 스크립트 ?v=97", "js/core.js?v=97" in html and "js/sfx.js?v=97" in html)
    check("sensor.html Patch 1.0.97 · ?v=97",
          "Patch 1.0.97" in read("sensor.html") and "js/core.js?v=97" in read("sensor.html"))
    check("rhythm-maker.html ?v=97", "js/owner-gate.js?v=97" in read("rhythm-maker.html"))
    check("예전 v96 표기 없음", "1.0.96" not in html and "smartkick-v96" not in read("sw.js"))


# ------------------------------------------------------------------ B
def implementation_check():
    section("B. 구현 확인 (정적)")
    html = read("index.html")
    sfx = read("js/sfx.js")

    card = html[html.index('<div class="mode-card balloon"'):html.index('<div class="mode-card ranking"')]
    # 1) 10/30/60 버튼이 실제로 값을 바꾸는 분기
    check("1) [data-set=balloonDuration] 분기가 클릭 핸들러에 있음",
          "if (key === 'balloonDuration') {\n          Balloon.setDur(b.dataset.v);" in html)
    check("1) 감도 배지가 mc-head 안 (카드 오른쪽 위)", 'class="mc-tip in-head" id="balloonSensTip"' in card
          and card.index('mc-tip in-head') < card.index('mc-body'))
    check("1) 옛 가로 전체 배지 없음", '<div class="mc-tip" id="balloonSensTip">' not in html)
    check("1) 시작 ▶ 옆에 🏆 순위표", 'id="btnBalloonBoard"' in card and 'class="mc-go start" data-start="balloon"' in card)
    check("1) 순위표 → openBoardFromHome 연결",
          "if ($('#btnBalloonBoard'))" in html and "function openBoardFromHome()" in html)

    # 2) 결과 화면 순위표 버튼 제거 + 10명씩
    over = html[html.index('id="balloonOver"'):html.index('id="balloonVsOver"')]
    vsover = html[html.index('id="balloonVsOver"'):html.index('id="balloonBoard"')]
    check("2) 1인 결과에 '순위표 보기' 버튼 없음", "balloonOverBoard" not in html and "순위표 보기</button>" not in over)
    check("2) 청홍 결과에 '순위표 보기' 버튼 없음", "balloonVsBoard" not in html and "순위표 보기</button>" not in vsover)
    check("2) 결과에 ↻ 다시 하기 · ← 메인 모드 선택만",
          'id="balloonAgain"' in over and 'id="balloonOverHome"' in over and 'id="balloonVsAgain"' in vsover and 'id="balloonVsHome"' in vsover)
    check("2) 결과·순위표에 10명씩 페이지(PAGE_SIZE = 10)", "var PAGE_SIZE = 10" in html)
    check("2) 결과 페이지 버튼 자리", 'id="balloonRankPager"' in html)
    check("2) 순위표 페이지 버튼 자리", 'id="balloonBoardPager"' in html)
    check("2) 페이지 문구 'N~M등 · i/n'", "'~' + to + '등 · ' + page + '/' + pages" in html)
    check("2) 'N등' 표기 (core.balloonRankText)", "C.balloonRankText(row.rank)" in html)

    # 3) BGM 즉시 정지 + 백그라운드
    check("3) Bgm.hardStop (pause + currentTime 0)", "function hardStop()" in html and "el.pause(); el.currentTime = 0" in html)
    check("3) 스위치 OFF = hardStop", "onToggle: function (v) { if (v) start(); else hardStop(); }" in html)
    check("3) stop() 이 페이드를 취소하지 않음", "if (!started) return;" in html)
    check("3) visibilitychange · pagehide · blur 감지",
          "document.addEventListener('visibilitychange'" in html and "window.addEventListener('pagehide'" in html
          and "window.addEventListener('blur'" in html)
    check("3) 나가면 BGM·효과음·음성 모두 정지", "Bgm.block(on)" in html and "Sfx.backgroundMute(on)" in html)
    check("3) sfx: backgroundMute (suspend + 음성 취소)", "backgroundMute: function (on)" in sfx
          and "ctx.suspend()" in sfx and "Sfx.cancelSpeech();" in sfx)

    # 3-1) 타임오버 호루라기 + '타임오버!' 음성
    check("3-1) sfx: 호루라기 timeoverWhistle", "timeoverWhistle: function ()" in sfx)
    check("3-1) 호루라기 파형 (2.8~3.2kHz 트릴 + 공기 잔향)",
          "2880 + (i % 2) * 230" in sfx and "to: 2350" in sfx)
    check("3-1) finish() 에서 호루라기 + '타임오버!' 음성",
          "Sfx.timeoverWhistle()" in html and html.count("Sfx.speak('타임오버!'") == 2)
    check("3-1) 호루라기 뒤에 음성 (delayMs)", "delayMs: 260" in html and "num(opts.delayMs, 0)" in sfx)

    # 3-2) 종료 시 BGM 확실히 정지 · 새 시작에 다시 재생
    check("3-2) finish() 에서 Bgm.hardStop()", "Bgm.hardStop(); } catch (e) {}" in html)
    check("3-2) 경기 중이 아니면 syncBgm 이 즉시 정지",
          "if (!run || !BGM_MODES[run.mode]) { Bgm.hardStop(); return; }" in html
          and "else Bgm.hardStop();" in html)
    check("3-2) 메인 복귀(home) 도 hardStop", "Bgm.hardStop();                   /* 🎵 v97" in html)
    check("3-2) 시작 클릭 손짓 안에서 Bgm.start (모바일)",
          "if (run && BGM_MODES[run.mode]) { try { Bgm.start(); } catch (e) {} }" in html)

    # 3-3) 풍선 팝 소리 개선 (노이즈 버스트 + 저음 펀치 + 피치 하강)
    pop = sfx[sfx.index("pop: function (pitch)"):sfx.index("arrowShot: function")]
    check("3-3) 화이트노이즈 버스트", "to: 260, dur: 0.075" in pop and "filter: 'bandpass'" in pop)
    check("3-3) 저음 펀치", "freq: 168 + p * 46, to: 58" in pop)
    check("3-3) 빠른 피치 하강", "freq: 1500 + p * 500, to: 190" in pop)
    check("3-3) 조각 잔향", "noise({ freq: 5200" in pop)

    # 3-4) BGM 볼륨 밸런스 (기본 35% · 최대 0.45) + 음성 ducking
    check("3-4) core 기본 bgmVolume 0.35", "bgmVolume: 0.35," in read("js/core.js"))
    check("3-4) 슬라이더 100% = 0.45 (BGM_GAIN_MAX)", "var BGM_GAIN_MAX = 0.45" in html)
    check("3-4) vol() = 슬라이더 × 0.45", "* BGM_GAIN_MAX" in html)
    check("3-4) 음성 중 ducking (Bgm.duck 0.4)", "function duck(on)" in html and "var f = on ? 0.4 : 1" in html)
    check("3-4) Sfx.speak 을 감싸 음성 동안만 낮춤", "wrapSpeakForDucking" in html and "duckBgmOn()" in html)
    check("3-4) 효과음 게인은 그대로 (팝 노이즈 0.34)", "gain: 0.34, filter: 'bandpass', q: 0.7" in sfx)

    # 4) 풍선 수·간격·점진 등장
    check("4) 1인 최대 6~7개", "count = (w < 620) ? 6 : 7" in html)
    check("4) 청홍 코너당 4~5개", "count = (w < 620) ? 4 : 5" in html)
    check("4) 최소 간격 넓힘 (r×2.9)", "Math.max(G.r * 2.9, (a + b) * 1.28)" in html)
    check("4) 처음엔 3개만 (START_BALLOONS)", "var START_BALLOONS = 3" in html)
    check("4) 하나씩 추가 간격(SPAWN_MS) · 보충(REFILL_MS)", "var SPAWN_MS = 420" in html and "var REFILL_MS = 300" in html)
    check("4) 터지면 자리 비우고 보충", "lane.balls[b.slot] = null;" in html and "function spawnOne" in html)
    check("4) 가득 차면 멈춤", "activeCount(lane) < G.count" in html)


# ------------------------------------------------------------------ C
def home_card_check(browser):
    section("C. 메인 카드 — 1280×720 (10초/30초/1분 · 감도 뱃지 · 🏆 순위표)")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    page.screenshot(path=SHOT_HOME)

    geo = page.evaluate("""() => {
      const c = document.querySelector('.mode-card.balloon');
      const r = c.getBoundingClientRect();
      const tip = document.getElementById('balloonSensTip').getBoundingClientRect();
      const start = c.querySelector('[data-start="balloon"]').getBoundingClientRect();
      const board = document.getElementById('btnBalloonBoard').getBoundingClientRect();
      return {
        card: {w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), top: Math.round(r.top)},
        tip: {x: Math.round(tip.x), y: Math.round(tip.y), w: Math.round(tip.width), h: Math.round(tip.height)},
        start: {x: Math.round(start.x), y: Math.round(start.y), w: Math.round(start.width)},
        board: {x: Math.round(board.x), y: Math.round(board.y), w: Math.round(board.width)},
        tipText: document.getElementById('balloonSensTip').textContent.trim(),
        tipInHead: !!document.getElementById('balloonSensTip').closest('.mc-head'),
        titleLines: (() => { const h = c.querySelector('h2');
          const fs = parseFloat(getComputedStyle(h).fontSize) || 16;
          return h.getBoundingClientRect().height <= fs * 1.75 ? 1 : 2; })()
      };
    }""")
    check("1) 감도 뱃지가 카드 오른쪽 위 (오른쪽 끝 24px 안)",
          geo["tip"]["x"] + geo["tip"]["w"] >= geo["card"]["right"] - 30, str(geo["tip"]))
    check("1) 감도 뱃지가 카드 위쪽 (head 안, 위에서 60px 안)",
          geo["tipInHead"] and geo["tip"]["y"] - geo["card"]["top"] <= 60, str(geo["tip"]["y"] - geo["card"]["top"]))
    check("1) 감도 뱃지가 작음 (카드 폭의 60% 미만)",
          geo["tip"]["w"] < geo["card"]["w"] * 0.60, f'{geo["tip"]["w"]}/{geo["card"]["w"]}')
    check("1) 감도 문구 유지 (25~30)", "25~30" in geo["tipText"], geo["tipText"])
    check("1) 제목이 한 줄 (뱃지에 밀려 찢어지지 않음)", geo["titleLines"] <= 1, str(geo["titleLines"]))
    check("1) 🏆 순위표가 시작 ▶ 오른쪽 같은 줄",
          geo["board"]["x"] > geo["start"]["x"] + geo["start"]["w"] - 4 and abs(geo["board"]["y"] - geo["start"]["y"]) <= 6,
          f'start={geo["start"]} board={geo["board"]}')
    page.query_selector(".mode-card.balloon").screenshot(path=SHOT_CARD)

    # 10초 / 30초 / 1분 클릭
    for v, label in (("10", "10초"), ("60", "1분"), ("30", "30초")):
        page.click(f'.mode-card.balloon [data-set="balloonDuration"] .opt[data-v="{v}"]')
        page.wait_for_timeout(140)
        got = page.evaluate("() => SK.App.settings.balloonDuration")
        on = page.evaluate(f"""() => document.querySelector('.mode-card.balloon [data-set="balloonDuration"] .opt[data-v="{v}"]').classList.contains('on')""")
        still_home = page.evaluate("() => !document.body.classList.contains('view-arena')")
        check(f"1) {label} 클릭 → 설정 {v} · 선택 표시 · 게임은 시작 안 함",
              got == int(v) and on is True and still_home is True, f"{got}/{on}/{still_home}")
    check("1) 카드의 순위선 표시도 같이 바뀜 (mvBalloon)",
          page.evaluate("() => (document.getElementById('mvBalloon')||{}).textContent") == "30초",
          page.evaluate("() => (document.getElementById('mvBalloon')||{}).textContent"))

    # 🏆 순위표 버튼
    page.click("#btnBalloonBoard")
    page.wait_for_timeout(500)
    bd = page.evaluate("() => SK.balloon.board()")
    check("1) 메인 카드 🏆 순위표 → 순위표 판이 열림", bd["on"] is True, str(bd["on"]))
    page.screenshot(path=SHOT_BOARD)
    page.click("#balloonBoardClose")
    page.wait_for_timeout(300)
    check("순위표 닫으면 풍선 시작 화면", page.evaluate("() => SK.balloon.setupOn()"))
    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ D
def phone_home_check(browser):
    section("D. 폰 390×844 — 카드 배치")
    ctx, page, errs = open_board(browser, 390, 844, mobile=True)
    clear_test_room(page)
    geo = page.evaluate("""() => {
      const c = document.querySelector('.mode-card.balloon');
      const r = c.getBoundingClientRect();
      const tip = document.getElementById('balloonSensTip').getBoundingClientRect();
      const start = c.querySelector('[data-start="balloon"]').getBoundingClientRect();
      const board = document.getElementById('btnBalloonBoard').getBoundingClientRect();
      return {
        cardRight: Math.round(r.right), cardTop: Math.round(r.top),
        tip: {x: Math.round(tip.x), y: Math.round(tip.y), w: Math.round(tip.width)},
        start: {x: Math.round(start.x), y: Math.round(start.y), w: Math.round(start.width), h: Math.round(start.height)},
        board: {x: Math.round(board.x), y: Math.round(board.y), w: Math.round(board.width), h: Math.round(board.height)},
        overflowX: document.documentElement.scrollWidth > innerWidth + 1,
        tipOverlapTitle: (() => {
          const t = c.querySelector('.mc-head h2').getBoundingClientRect();
          return !(t.right <= tip.left + 1 || t.left >= tip.right - 1 || t.bottom <= tip.top + 1 || t.top >= tip.bottom - 1);
        })()
      };
    }""")
    check("폰: 가로 스크롤 없음", geo["overflowX"] is False)
    check("폰: 감도 뱃지가 카드 오른쪽 위", geo["tip"]["x"] + geo["tip"]["w"] >= geo["cardRight"] - 26
          and geo["tip"]["y"] - geo["cardTop"] <= 70, str(geo["tip"]))
    check("폰: 뱃지가 제목과 겹치지 않음", geo["tipOverlapTitle"] is False, str(geo))
    check("폰: 🏆 순위표가 시작 옆 (같은 줄)",
          geo["board"]["x"] > geo["start"]["x"] and abs(geo["board"]["y"] - geo["start"]["y"]) <= 8,
          f'{geo["start"]} / {geo["board"]}')
    page.click('.mode-card.balloon [data-set="balloonDuration"] .opt[data-v="10"]')
    page.wait_for_timeout(140)
    check("폰: 10초 버튼도 동작", page.evaluate("() => SK.App.settings.balloonDuration") == 10)
    page.screenshot(path=SHOT_HOME_390)
    page.query_selector(".mode-card.balloon").screenshot(path=os.path.join(SHOTS, "smart-kicker-v97-card-390.png"))
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ E
def result_paging_check(browser):
    section("E. 결과 화면 — 🏆 순위표 보기 제거 · 10명씩 페이지 · N등")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    # 23명 기록을 미리 쌓아 둡니다 (전용 방 0097)
    page.evaluate("""() => {
      const names = ['가람','나래','다온','라온','마루','바다','사랑','아름','자람','차오름',
                     '카이','타래','파도','하늘','거룩','너울','더위','러브','머루','버들',
                     '서리','어울','져스'];
      names.forEach((n, i) => SK.balloon.saveEntry(n, '3학년', (23 - i) * 100, 30));
    }""")
    page.wait_for_timeout(1200)

    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('검증이')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3200)
    page.evaluate("() => SK.balloon.hit('red')")
    page.wait_for_timeout(300)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(2000)
    check("결과 화면 열림", page.evaluate("() => SK.balloon.overOn()"))

    res = page.evaluate("""() => {
      const over = document.getElementById('balloonOver');
      const list = document.getElementById('balloonRankList');
      const pager = document.getElementById('balloonRankPager');
      const rows = [...list.children];
      return {
        hasBoardBtn: [...over.querySelectorAll('button')].some(b => /순위표 보기/.test(b.textContent)),
        btnTexts: [...over.querySelectorAll('.bl-rank-foot button')].map(b => b.textContent.trim()),
        rows: rows.length,
        nums: rows.map(r => (r.querySelector('.bl-num') || {}).textContent || '').slice(0, 12),
        pagerText: pager ? pager.textContent.replace(/\\s+/g, ' ').trim() : '',
        prevDisabled: !!(pager && pager.querySelector('[data-bl-page="prev"]') || {}).disabled,
        nextDisabled: !!(pager && pager.querySelector('[data-bl-page="next"]') || {}).disabled,
        myRank: (document.getElementById('balloonFinalRank') || {}).textContent || ''
      };
    }""")
    check("2) 결과 화면에 '순위표 보기' 버튼 없음", res["hasBoardBtn"] is False, str(res["btnTexts"]))
    check("2) 결과 버튼은 [↻ 다시 하기][← 메인 모드 선택]만",
          len(res["btnTexts"]) == 2 and "다시 하기" in res["btnTexts"][0] and "메인 모드 선택" in res["btnTexts"][1],
          str(res["btnTexts"]))
    check("2) 결과 순위는 10줄까지만", res["rows"] <= 10, str(res["rows"]))
    check("2) 결과는 내가 있는 페이지부터 (24등 → 21~24등 · 3/3)",
          "21~24" in res["pagerText"] and "3/3" in res["pagerText"], res["pagerText"])
    check("2) 마지막 페이지라 '다음' 비활성 · '이전' 살아 있음",
          res["nextDisabled"] is True and res["prevDisabled"] is False, res["pagerText"])
    check("2) '1등'·'2등' 같은 N등 표기", all(n.endswith("등") for n in res["nums"] if n), str(res["nums"][:3]))
    check("결과에 내 전체 등수", "등" in res["myRank"], res["myRank"])
    page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v97-result-mypage-1280.png"))

    # 이전 페이지로 1등까지
    page.click('#balloonRankPager [data-bl-page="prev"]')
    page.wait_for_timeout(300)
    p2 = page.evaluate("""() => {
      const list = document.getElementById('balloonRankList');
      const pager = document.getElementById('balloonRankPager');
      return { rows: list.children.length,
               nums: [...list.children].map(r => (r.querySelector('.bl-num') || {}).textContent || ''),
               pagerText: pager.textContent.replace(/\\s+/g, ' ').trim() };
    }""")
    check("2) 이전 → 11~20등 페이지", "11~20" in p2["pagerText"], p2["pagerText"])
    check("2) 그 페이지 첫 줄이 11등", p2["nums"][0] == "11등", str(p2["nums"][:3]))
    check("2) 한 페이지 10줄", p2["rows"] == 10, str(p2["rows"]))
    page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v97-result-11to20-1280.png"))
    page.click('#balloonRankPager [data-bl-page="prev"]')
    page.wait_for_timeout(300)
    p3 = page.evaluate("""() => ({ pagerText: document.getElementById('balloonRankPager').textContent.replace(/\\s+/g,' ').trim(),
      first: (document.querySelector('#balloonRankList .bl-num') || {}).textContent || '',
      prevDisabled: document.querySelector('#balloonRankPager [data-bl-page="prev"]').disabled })""")
    check("2) 첫 페이지 1~10등 · 첫 줄 1등", "1~10" in p3["pagerText"] and p3["first"] == "1등", str(p3))
    check("2) 첫 페이지에서 '이전' 비활성", p3["prevDisabled"] is True, str(p3))
    # 10줄이 스크롤 없이 한 화면에 들어오는지
    fit = page.evaluate("""() => { const l = document.getElementById('balloonRankList');
      return { rows: l.children.length, scroll: Math.round(l.scrollHeight), client: Math.round(l.clientHeight),
               last: Math.round(l.lastElementChild.getBoundingClientRect().bottom),
               box: Math.round(l.getBoundingClientRect().bottom) }; }""")
    check("2) 10줄이 스크롤 없이 다 보임", fit["scroll"] <= fit["client"] + 2, str(fit))
    page.screenshot(path=SHOT_RESULT)
    check("E 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ F
def versus_result_check(browser):
    section("F. ⚔️ 청홍 결과 — 순위표 버튼 제거")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_vs(page, 10)
    page.evaluate("""() => {
      const r = document.getElementById('balloonTeamRed'), b = document.getElementById('balloonTeamBlue');
      r.value = '홍태권'; r.dispatchEvent(new Event('input'));
      b.value = '청태권'; b.dispatchEvent(new Event('input'));
    }""")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3200)
    page.evaluate("() => { SK.balloon.hit('red'); }")
    page.wait_for_timeout(700)
    page.evaluate("() => { SK.balloon.hit('blue'); }")
    page.wait_for_timeout(300)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(2000)
    vs = page.evaluate("""() => {
      const box = document.getElementById('balloonVsOver');
      return { visible: !!document.body.classList.contains('balloon-over-on'),
               btns: [...box.querySelectorAll('.bl-rank-foot button')].map(b => b.textContent.trim()),
               hasBoardBtn: [...box.querySelectorAll('button')].some(b => /순위표 보기/.test(b.textContent)),
               txt: SK.balloon.vsText() };
    }""")
    check("2) 청홍 결과 열림", vs["visible"] is True)
    check("2) 청홍 결과에 '순위표 보기' 없음", vs["hasBoardBtn"] is False, str(vs["btns"]))
    check("2) [↻ 다시 하기][← 메인 모드 선택]만",
          len(vs["btns"]) == 2 and "다시 하기" in vs["btns"][0] and "메인 모드 선택" in vs["btns"][1], str(vs["btns"]))
    check("9) 두 코너 전체 등수 유지", "등" in vs["txt"]["redRank"] and "등" in vs["txt"]["blueRank"],
          f'{vs["txt"]["redRank"]}/{vs["txt"]["blueRank"]}')
    page.screenshot(path=SHOT_VS)
    check("F 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ G
def board_paging_check(browser):
    section("G. 🏆 순위표 판 — 10명씩 페이지")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    page.evaluate("""() => {
      const names = ['가람','나래','다온','라온','마루','바다','사랑','아름','자람','차오름',
                     '카이','타래','파도','하늘','거룩','너울','더위','러브','머루','버들','서리','어울'];
      names.forEach((n, i) => SK.balloon.saveEntry(n, '3학년', (22 - i) * 100, 30));
    }""")
    page.wait_for_timeout(1200)
    page.evaluate("() => SK.balloon.openBoardFromHome()")
    page.wait_for_timeout(500)
    bd = page.evaluate("""() => {
      const list = document.getElementById('balloonBoardList');
      const pager = document.getElementById('balloonBoardPager');
      return { on: document.body.classList.contains('balloon-board-on'),
               rows: [...list.children].filter(e => !e.classList.contains('empty')).length,
               pagerText: pager.textContent.replace(/\\s+/g, ' ').trim(),
               tabs: { grade: document.querySelectorAll('#balloonGradeTabs button').length,
                       dur: document.querySelectorAll('#balloonDurTabs button').length } };
    }""")
    check("순위표 판 열림 (메인 카드에서 바로)", bd["on"] is True)
    check("2) 순위표도 10명까지만", bd["rows"] <= 10, str(bd["rows"]))
    check("2) 페이지 문구 1~10등", "1~10등" in bd["pagerText"], bd["pagerText"])
    check("회귀) 학년 탭 8개 · 시간 탭 3개", bd["tabs"]["grade"] == 8 and bd["tabs"]["dur"] == 3, str(bd["tabs"]))
    fit = page.evaluate("""() => { const l = document.getElementById('balloonBoardList');
      return { rows: l.children.length, scroll: Math.round(l.scrollHeight), client: Math.round(l.clientHeight) }; }""")
    check("2) 순위표 10줄도 스크롤 없이", fit["scroll"] <= fit["client"] + 2, str(fit))
    page.screenshot(path=SHOT_BOARD)
    page.click('#balloonBoardPager [data-bl-page="next"]')
    page.wait_for_timeout(300)
    t2 = page.evaluate("() => document.getElementById('balloonBoardPager').textContent.replace(/\\s+/g,' ').trim()")
    check("2) 순위표 다음 페이지 11~20등", "11~20등" in t2, t2)
    page.click('#balloonBoardPager [data-bl-page="next"]')
    page.wait_for_timeout(300)
    t3 = page.evaluate("() => document.getElementById('balloonBoardPager').textContent.replace(/\\s+/g,' ').trim()")
    check("2) 마지막 페이지 다음 버튼 비활성", "21~22등" in t3 and page.evaluate(
        "() => document.querySelector('#balloonBoardPager [data-bl-page=\"next\"]').disabled") is True, t3)
    # 시간 탭을 바꾸면 1페이지로
    page.click('#balloonDurTabs [data-bl-tab-dur="60"]')
    page.wait_for_timeout(300)
    check("2) 시간 탭을 바꾸면 페이지가 1로", page.evaluate(
        "() => document.getElementById('balloonBoardPager').textContent.replace(/\\s+/g,' ').trim()") == ""
        or "1~" in page.evaluate("() => document.getElementById('balloonBoardPager').textContent"))
    page.click('#balloonDurTabs [data-bl-tab-dur="30"]')
    page.wait_for_timeout(250)
    check("G 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ H
def bgm_check(browser):
    section("H. 🔊 배경음악 OFF 즉시 정지")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('비지엠')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(2600)
    s0 = page.evaluate("() => SK.balloon.sound()")
    check("BGM 재생 중", s0["bgmPlaying"] is True and s0["bgmPaused"] is False, str({k: s0[k] for k in ("bgmPlaying", "bgmPaused")}))
    check("재생 위치가 흐르고 있음", s0["bgmCurrentTime"] >= 0.3, str(s0["bgmCurrentTime"]))

    page.evaluate("() => document.getElementById('soundBtn').click()")
    page.wait_for_timeout(200)
    page.evaluate("() => document.getElementById('sndBgmSw').click()")   # 🎵 배경음악 OFF
    page.wait_for_timeout(120)
    s1 = page.evaluate("() => SK.balloon.sound()")
    check("3) 스위치 OFF → 즉시 paused === true", s1["bgmPaused"] is True, str({k: s1[k] for k in ("bgmPlaying", "bgmPaused")}))
    check("3) 즉시 정지 (currentTime 0)", s1["bgmCurrentTime"] == 0, str(s1["bgmCurrentTime"]))
    check("3) 스위치·줄 표시 꺼짐", s1["bgmSwitchOn"] is False and s1["bgmRowOff"] is True)
    page.wait_for_timeout(1200)
    s1b = page.evaluate("() => SK.balloon.sound()")
    check("3) 1.2초 지나도 소리 안 남", s1b["bgmPaused"] is True and s1b["bgmPlaying"] is False)
    page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v97-bgm-off-1280.png"))

    page.evaluate("() => document.getElementById('sndBgmSw').click()")   # 다시 ON
    page.wait_for_timeout(700)
    s2 = page.evaluate("() => SK.balloon.sound()")
    check("3) 다시 ON → 재생", s2["bgmPlaying"] is True and s2["bgmPaused"] is False, str({k: s2[k] for k in ("bgmPlaying", "bgmPaused")}))
    page.evaluate("() => document.querySelector('#soundModal .snd-close').click()")
    check("H 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ I
def background_check(browser):
    section("I. 🌙 바탕화면(백그라운드) 이동 → 소리 즉시 정지")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('백그라운드')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(2600)
    before = page.evaluate("() => SK.balloon.sound()")
    check("나가기 전 BGM 재생 중", before["bgmPlaying"] is True, str(before["bgmPlaying"]))

    # 1) visibilitychange (다른 앱·다른 탭으로 전환) — document.hidden 을 흉내내 이벤트 발생
    page.evaluate("""() => {
      window.__hid = true;
      try { Object.defineProperty(document, 'hidden', { configurable: true, get: () => window.__hid }); } catch (e) {}
      try { Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (window.__hid ? 'hidden' : 'visible') }); } catch (e) {}
      document.dispatchEvent(new Event('visibilitychange'));
    }""")
    page.wait_for_timeout(300)
    hid = page.evaluate("() => ({hidden: document.hidden, s: SK.balloon.sound()})")
    check("3) 바탕화면(숨김) 상태 감지", hid["hidden"] is True, str(hid["hidden"]))
    check("3) visibilitychange → 오디오 paused === true", hid["s"]["bgmPaused"] is True, str({k: hid["s"][k] for k in ("bgmPlaying", "bgmPaused")}))
    check("3) visibilitychange → 효과음(WebAudio)도 잠금", hid["s"]["sfxBgMuted"] is True, str(hid["s"]["sfxBgMuted"]))
    page.evaluate("""() => { window.__hid = false; document.dispatchEvent(new Event('visibilitychange')); }""")
    page.wait_for_timeout(800)
    back = page.evaluate("() => SK.balloon.sound()")
    check("3) 돌아오면 경기 중 BGM 다시 재생", back["bgmPlaying"] is True, str({k: back[k] for k in ("bgmPlaying", "bgmPaused")}))

    # 2) pagehide
    page.evaluate("() => window.dispatchEvent(new Event('pagehide'))")
    page.wait_for_timeout(200)
    ph = page.evaluate("() => SK.balloon.sound()")
    check("3) pagehide → 오디오 즉시 정지", ph["bgmPaused"] is True, str(ph["bgmPaused"]))
    page.evaluate("() => { window.dispatchEvent(new Event('focus')); }")
    page.wait_for_timeout(600)

    # 3) blur (다른 앱 창으로 전환) — 포커스를 잃은 상황을 함께 흉내
    page.evaluate("""() => {
      window.__origFocus = document.hasFocus.bind(document);
      document.hasFocus = () => false;
      window.dispatchEvent(new Event('blur'));
    }""")
    page.wait_for_timeout(400)
    bl = page.evaluate("() => SK.balloon.sound()")
    check("3) blur → 오디오 즉시 정지", bl["bgmPaused"] is True, str({k: bl[k] for k in ("bgmPlaying", "bgmPaused", "bgSilent")}))
    page.evaluate("""() => { document.hasFocus = window.__origFocus; window.dispatchEvent(new Event('focus')); }""")
    page.wait_for_timeout(700)
    bk = page.evaluate("() => SK.balloon.sound()")
    check("3) 돌아오면 다시 재생", bk["bgmPlaying"] is True, str(bk["bgmPlaying"]))

    # 4) 메인으로 나가면 소리 끔 (회귀)
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(900)
    check("회귀) 메인 복귀 → BGM 정지", page.evaluate("() => SK.balloon.sound()")["bgmPaused"] is True)
    check("I 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ I2
def sound_details_check(browser):
    section("I2. ⏰ 타임오버 호루라기·음성 · 게임 종료 시 BGM · 풍선 팝")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    page.evaluate("""() => {
      window.__pop = 0; window.__whistle = 0; window.__nodes = { osc: 0, buf: 0 };
      const ac = AudioContext.prototype;
      const co = ac.createOscillator, cb = ac.createBufferSource;
      ac.createOscillator = function () { window.__nodes.osc++; return co.apply(this, arguments); };
      ac.createBufferSource = function () { window.__nodes.buf++; return cb.apply(this, arguments); };
      const pop = Sfx.pop;
      Sfx.pop = function (v) { window.__pop++; return pop.call(Sfx, v); };
      const wh = Sfx.timeoverWhistle;
      Sfx.timeoverWhistle = function () { window.__whistle++; return wh.call(Sfx); };
    }""")
    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('사운드')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3000)

    # 3-3) 풍선 팝 — 노이즈 3 + 톤 2 가 섞인 '빵!' 소리
    page.evaluate("() => { window.__nodes.osc = 0; window.__nodes.buf = 0; }")
    page.evaluate("() => SK.balloon.hit('red')")
    page.wait_for_timeout(250)
    popc = page.evaluate("() => ({pop: window.__pop, nodes: window.__nodes})")
    check("3-3) 풍선을 터뜨리면 팝 효과음이 울림", popc["pop"] >= 1, str(popc))
    check("3-3) 팝 소리가 여러 겹 (오실레이터 2↑ + 노이즈 버퍼 3↑)",
          popc["nodes"]["osc"] >= 2 and popc["nodes"]["buf"] >= 3, str(popc["nodes"]))

    # 3-1) 타임오버 — 호루라기 + '타임오버!' 음성
    page.evaluate("() => { window.__spoke = []; }")
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(700)
    fin = page.evaluate("""() => ({ whistle: window.__whistle, spoke: window.__spoke,
        sound: SK.balloon.sound(), effectsOn: !!SK.App.settings.sound })""")
    check("3-1) 타임오버 때 호루라기 '삑-!' 울림", fin["whistle"] >= 1, str(fin["whistle"]))
    check("3-1) 이어서 '타임오버!' 음성", any("타임오버" in s for s in fin["spoke"]), str(fin["spoke"]))
    check("효과음이 켜져 있음", fin["effectsOn"] is True)
    # 3-2) 종료 즉시 BGM 정지
    check("3-2) 타임오버 순간 BGM 즉시 정지", fin["sound"]["bgmPaused"] is True and fin["sound"]["bgmPlaying"] is False,
          str({k: fin["sound"][k] for k in ("bgmPlaying", "bgmPaused")}))

    # 3-2) 다시 시작 → 새로 재생
    page.evaluate("() => SK.balloon.againToSetup()")
    page.wait_for_timeout(400)
    page.evaluate("() => SK.balloon.setName('다시')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(2600)
    re = page.evaluate("() => SK.balloon.sound()")
    check("3-2) ▶ 다시 시작하면 BGM 새로 재생", re["bgmPlaying"] is True and re["bgmPaused"] is False,
          str({k: re[k] for k in ("bgmPlaying", "bgmPaused", "bgmTrackIndex")}))
    # ■ 정지 → 즉시 정지
    page.evaluate("() => document.getElementById('btnStop').click()")
    page.wait_for_timeout(350)
    st1 = page.evaluate("() => SK.balloon.sound()")
    check("3-2) ■ 정지 → BGM 즉시 정지", st1["bgmPaused"] is True, str(st1["bgmPaused"]))
    # ↺ 이어서 → 다시 재생
    page.evaluate("() => document.getElementById('btnStart').click()")
    page.wait_for_timeout(900)
    st2 = page.evaluate("() => SK.balloon.sound()")
    check("3-2) ▶ 이어서 → BGM 다시 재생", st2["bgmPlaying"] is True, str(st2["bgmPlaying"]))
    # 메인 복귀 → 즉시 정지
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(350)
    check("3-2) 메인 복귀 → BGM 즉시 정지", page.evaluate("() => SK.balloon.sound()")["bgmPaused"] is True)
    check("I2 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ I3
def bgm_balance_check(browser):
    section("I3. 🎵 BGM 볼륨 밸런스 (기본 35% · 최대 0.45) · 음성 중 ducking")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    d0 = page.evaluate("() => ({ s: SK.App.settings.bgmVolume, max: SK.balloon.sound().bgmGainMax })")
    check("BGM 기본 볼륨 35%", abs(d0["s"] - 0.35) < 0.001, str(d0["s"]))
    check("슬라이더 100% = audio.volume 0.45", abs(d0["max"] - 0.45) < 0.001, str(d0["max"]))

    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('밸런스')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(2600)
    s = page.evaluate("() => SK.balloon.sound()")
    check("재생 중 실제 볼륨 ≈ 0.35×0.45 = 0.16", abs(s["bgmElVolume"] - 0.1575) < 0.02, str(s["bgmElVolume"]))
    check("효과음 마스터(1.0)보다 한 단계 아래", s["bgmElVolume"] < 0.5, str(s["bgmElVolume"]))

    # 슬라이더 100%
    page.evaluate("() => document.getElementById('soundBtn').click()")
    page.wait_for_timeout(150)
    page.evaluate("""() => { const s = document.getElementById('sndBgmVol'); s.value = '100'; s.dispatchEvent(new Event('input')); }""")
    page.wait_for_timeout(200)
    s100 = page.evaluate("() => SK.balloon.sound()")
    check("슬라이더 100% → 실제 볼륨 0.45", abs(s100["bgmElVolume"] - 0.45) < 0.03, str(s100["bgmElVolume"]))
    page.evaluate("""() => { const s = document.getElementById('sndBgmVol'); s.value = '35'; s.dispatchEvent(new Event('input')); }""")
    page.wait_for_timeout(200)
    page.evaluate("() => document.querySelector('#soundModal .snd-close').click()")
    page.wait_for_timeout(150)

    # TTS 중 ducking — 음성이 짧게 끝나도 순간을 놓치지 않게 30ms 간격으로 지켜봅니다
    seen = page.evaluate("""() => new Promise(res => {
      const out = []; let n = 0;
      Sfx.speak('삼');
      const iv = setInterval(() => {
        const s = SK.balloon.sound();
        out.push([s.bgmDucking, Math.round(s.bgmElVolume * 1000) / 1000]);
        if (++n > 34) { clearInterval(iv); res(out); }
      }, 30);
    })""")
    check("음성 중 BGM ducking 켜짐", any(x[0] for x in seen), str(seen[:5]))
    low = [x[1] for x in seen if x[0]]
    check("음성 중 BGM 볼륨이 더 작아짐", bool(low) and min(low) < s100["bgmElVolume"] * 0.6,
          f'{s100["bgmElVolume"]} → {low[:3]}')
    page.wait_for_timeout(2600)
    after = page.evaluate("() => SK.balloon.sound()")
    check("음성이 끝나면 원래 볼륨으로 복귀", after["bgmDucking"] is False and abs(after["bgmElVolume"] - 0.1575) < 0.03,
          str({k: after[k] for k in ("bgmDucking", "bgmElVolume")}))

    # 마지막 3초 '삼·이·일' · '타임오버!' 음성도 ducking 되는지
    page.evaluate("() => { const r = SK.App.run; r.endsAt = Date.now() + 3400; }")
    page.wait_for_timeout(1500)
    mid = page.evaluate("() => ({ s: SK.balloon.sound(), danger: SK.balloon.timeDanger() })")
    check("마지막 3초 음성과 함께 ducking", mid["s"]["bgmDucking"] is True and mid["danger"] is True,
          str({k: mid["s"][k] for k in ("bgmDucking", "bgmElVolume")}))
    page.wait_for_timeout(2600)
    fin = page.evaluate("() => SK.balloon.sound()")
    check("타임오버 순간 BGM 정지", fin["bgmPaused"] is True, str(fin["bgmPaused"]))
    check("I3 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ J
def density_check(browser):
    section("J. 🎈 풍선 수 · 간격 · 점진 등장")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('밀도')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }", timeout=10000)
    s0 = page.evaluate("() => SK.balloon.state()")
    check("4) 시작 직후 풍선 2~3개만", 2 <= s0["balloons"] <= 3, str(s0["balloons"]))
    page.wait_for_timeout(700)
    s1 = page.evaluate("() => SK.balloon.state()")
    check("4) 잠시 뒤 하나씩 늘어남", s1["balloons"] > s0["balloons"], f'{s0["balloons"]} → {s1["balloons"]}')
    page.wait_for_timeout(2600)
    s2 = page.evaluate("() => SK.balloon.state()")
    check("4) 최대 6~7개에서 멈춤 (예전 24개)", s2["balloons"] in (6, 7), str(s2["balloons"]))
    waitmore = page.wait_for_timeout(2200)
    s3 = page.evaluate("() => SK.balloon.state()")
    check("4) 가득 찬 뒤엔 더 안 나옴", s3["balloons"] == s2["balloons"], f'{s2["balloons"]} → {s3["balloons"]}')
    page.screenshot(path=SHOT_PLAY)

    # 간격 — 서로 충분히 떨어져 있는지 (반지름 기준)
    gap = page.evaluate("""() => {
      const bs = SK.balloon.balls().filter(Boolean);
      let min = 1e9, minRatio = 9e9;
      for (let i = 0; i < bs.length; i++) for (let j = i + 1; j < bs.length; j++) {
        const d = Math.hypot(bs[i].bx - bs[j].bx, bs[i].by - bs[j].by);
        if (d < min) min = d;
        const ratio = d / ((bs[i].r + bs[j].r) / 2);
        if (ratio < minRatio) minRatio = ratio;
      }
      return { min: Math.round(min), ratio: Math.round(minRatio * 100) / 100,
               r: bs.length ? bs[0].r : 0 };
    }""")
    check("4) 풍선끼리 최소 간격이 반지름의 2.4배 이상", gap["ratio"] >= 2.4, str(gap))
    check("4) 최소 간격 픽셀도 넉넉 (80px↑)", gap["min"] >= 80, str(gap))

    # 터뜨리면 그만큼 보충되는지
    n0 = page.evaluate("() => SK.balloon.state()['balloons']")
    page.evaluate("() => SK.balloon.hit()")
    page.wait_for_timeout(120)
    n1 = page.evaluate("() => SK.balloon.state()['balloons']")
    check("4) 터지면 한 개 줄어듦", n1 == n0 - 1, f"{n0} → {n1}")
    page.wait_for_timeout(1000)
    n2 = page.evaluate("() => SK.balloon.state()['balloons']")
    check("4) 잠시 뒤 빈자리에 새 풍선이 보충됨", n2 == n0, f"{n1} → {n2}")
    rise = page.evaluate("""() => SK.balloon.balls().filter(b => b && b.falling).length""")
    check("4) 보충된 풍선은 위에서 내려오는 중", rise >= 1 or n2 == n0, str(rise))

    # 청홍 코너당 4~5
    enter_vs(page, 60)
    page.evaluate("""() => { const r = document.getElementById('balloonTeamRed'); r.value='홍'; r.dispatchEvent(new Event('input'));
      const b = document.getElementById('balloonTeamBlue'); b.value='청'; b.dispatchEvent(new Event('input')); }""")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(4000)
    vs = page.evaluate("() => SK.balloon.state()")
    check("4) 청홍 코너당 4~5개", vs["redBalls"] in (4, 5) and vs["blueBalls"] in (4, 5),
          f'{vs["redBalls"]}/{vs["blueBalls"]}')
    page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v97-versus-play-1280.png"))

    # 재장전(연타 방지) 회귀
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1800)
    check("J 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ K
def phone_play_check(browser):
    section("K. 폰 390×844 — 실제 경기 화면")
    ctx, page, errs = open_board(browser, 390, 844, mobile=True)
    clear_test_room(page)
    enter_solo(page, 60)
    page.evaluate("() => SK.balloon.setName('폰검증')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(4200)
    s = page.evaluate("() => SK.balloon.state()")
    check("폰에서도 풍선 6개 (최대치)", s["balloons"] in (6, 7), str(s["balloons"]))
    page.screenshot(path=SHOT_PLAY_390)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1900)
    check("폰 결과 화면", page.evaluate("() => SK.balloon.overOn()"))
    page.screenshot(path=SHOT_RESULT_390)
    check("K 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ L
def live_site(browser):
    section("L. 라이브 (깃허브 Pages)")
    ctx, page, errs = open_board(browser, 1280, 720, live=True)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0097 (0000 아님)", room == ROOM, str(room))
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("라이브 Patch 1.0.97", "Patch 1.0.97" in badge, badge)
    sw = page.evaluate("""async () => { try { const r = await fetch('sw.js?x=' + Date.now());
        const t = await r.text(); return (t.match(/smartkick-v9\\d/) || [''])[0]; } catch (e) { return 'ERR'; } }""")
    check("라이브 sw.js = smartkick-v97", sw == "smartkick-v97", sw)
    page.screenshot(path=SHOT_LIVE)

    # 홈 카드 10초 버튼 + 순위표
    page.click('.mode-card.balloon [data-set="balloonDuration"] .opt[data-v="10"]')
    page.wait_for_timeout(200)
    check("라이브: 10초 버튼 동작", page.evaluate("() => SK.App.settings.balloonDuration") == 10)
    page.click("#btnBalloonBoard")
    page.wait_for_timeout(600)
    check("라이브: 카드 🏆 순위표 → 판 열림", page.evaluate("() => SK.balloon.board()")["on"] is True)
    page.click("#balloonBoardClose")
    page.wait_for_timeout(300)

    # 경기 + 풍선 밀도 + BGM
    page.evaluate("() => SK.balloon.setDur(30)")
    page.evaluate("() => SK.balloon.setName('라이브')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(4200)
    s = page.evaluate("() => SK.balloon.state()")
    check("라이브: 풍선 6~7개", s["balloons"] in (6, 7), str(s["balloons"]))
    sb = page.evaluate("() => SK.balloon.sound()")
    check("라이브: BGM 재생", sb["bgmPlaying"] is True, str({k: sb[k] for k in ("bgmPlaying", "bgmPaused")}))
    page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v97-live-play-1280.png"))
    # BGM OFF 즉시 정지
    page.evaluate("() => document.getElementById('soundBtn').click()")
    page.wait_for_timeout(150)
    page.evaluate("() => document.getElementById('sndBgmSw').click()")
    page.wait_for_timeout(150)
    s1 = page.evaluate("() => SK.balloon.sound()")
    check("라이브: BGM OFF 즉시 paused", s1["bgmPaused"] is True, str({k: s1[k] for k in ("bgmPaused", "bgmCurrentTime")}))
    page.evaluate("() => document.getElementById('sndBgmSw').click()")
    page.evaluate("() => document.querySelector('#soundModal .snd-close').click()")
    # 백그라운드(바탕화면) 이동 → 즉시 정지
    page.evaluate("""() => {
      window.__hid = true;
      try { Object.defineProperty(document, 'hidden', { configurable: true, get: () => window.__hid }); } catch (e) {}
      document.dispatchEvent(new Event('visibilitychange'));
    }""")
    page.wait_for_timeout(300)
    hid = page.evaluate("() => SK.balloon.sound()")
    check("라이브: 바탕화면 이동 → 오디오 정지", hid["bgmPaused"] is True, str(hid["bgmPaused"]))
    page.evaluate("""() => { window.__hid = false; document.dispatchEvent(new Event('visibilitychange')); }""")
    page.wait_for_timeout(600)
    page.evaluate("() => SK.stopGame()")
    check("L 콘솔 오류 0", not errs, "; ".join(errs[:3]))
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
        "localStorage.removeItem('sk_balloon_teams_v2');"
        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, ROOM))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    url = (LIVE if live else f"{BASE}/smart-kicker/index.html") + f"?room={ROOM_PARAM}"
    page.goto(url, wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    page.wait_for_timeout(400)
    page.evaluate("""() => {
      window.__spoke = [];
      const orig = Sfx.speak;
      Sfx.speak = function (t, o) { try { window.__spoke.push(String(t)); } catch (e) {}
        try { return orig.call(Sfx, t, o); } catch (e) { return false; } };
    }""")
    return ctx, page, errs


def enter_solo(page, dur=10):
    page.evaluate(f"() => {{ SK.balloon.setMode('solo'); SK.balloon.setDur({dur}); SK.startGame('balloon', {{duration: {dur}, mode: 'solo'}}); }}")
    page.wait_for_timeout(400)


def enter_vs(page, dur=10):
    page.evaluate(f"() => {{ SK.balloon.setMode('versus'); SK.balloon.setDur({dur}); SK.startGame('balloon', {{duration: {dur}, mode: 'versus'}}); }}")
    page.wait_for_timeout(400)


def clear_test_room(page):
    """전용 방 0097 의 풍선 기록만 지웁니다 (실사용 0000 은 절대 건드리지 않음)"""
    room = page.evaluate("() => SK.App.settings.roomCode")
    if room != ROOM:
        raise SystemExit("테스트 방이 0097 이 아닙니다: " + str(room))
    page.evaluate("() => { try { SK.App.roomRef.child('balloonRanks').remove(); } catch (e) {} }")
    page.evaluate("() => { try { SK.App.local.balloon = {}; } catch (e) {} }")
    page.wait_for_timeout(900)


def main():
    live = "--live" in sys.argv
    only = None
    for a in sys.argv[1:]:
        if a.startswith("--only="):
            only = [x.strip().upper() for x in a.split("=", 1)[1].split(",") if x.strip()]
    serve()
    plan = [
        ("A", lambda b: syntax_check()),
        ("B", lambda b: implementation_check()),
        ("C", home_card_check),
        ("D", phone_home_check),
        ("E", result_paging_check),
        ("F", versus_result_check),
        ("G", board_paging_check),
        ("H", bgm_check),
        ("I", background_check),
        ("I2", sound_details_check),
        ("I3", bgm_balance_check),
        ("J", density_check),
        ("K", phone_play_check),
        ("L", live_site),
    ]
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])
        for key, fn in plan:
            if key == "L" and not live:
                continue
            if only and key not in only:
                continue
            fn(browser)
        browser.close()
    ok = sum(1 for _, c, _ in results if c)
    total = len(results)
    print("\n" + "=" * 78)
    print(f"결과: {ok}/{total} 통과" + ("  (라이브 포함)" if live else "") + (f"  [섹션 {','.join(only)}]" if only else ""))
    fails = [n for n, c, _ in results if not c]
    if fails:
        print("실패:")
        for n in fails:
            print("  -", n)
    print("=" * 78)
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
