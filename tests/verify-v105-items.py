#!/usr/bin/env python3
"""SMART KICKER v105 — 🎈 아이템 5초 · 노란 풍선 그림 전용 · 🎈 풍선 종류 안내 · 🔊 효과음 상향
================================================================================
2026-12-16 사용자 요청 (v104 뒤):
  1. "유도 화살 8초 → 5초, 속사 7초 → 5초, 속도업 6초 → 5초" (3발 화살만 8초 유지)
  2. "노란 풍선 안에 글씨를 빼고 크고 직관적인 그림만" (3발·유도·속사)
  3. 시작 화면에 [🎈 풍선 종류] 버튼 → 카드를 누르면 미니 캔버스에서 예시가 반복 재생
  4. "효과음이 작다 최대볼륨인데" — 마스터 게인 상향 + 리미터, 클릭음 게인 상향
  5. 홈 카드 정리 — 풍선 5줄 설명 → 1~2줄, 리듬 곡 목록 버튼 제거

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v105-items.py [--live] [--only=A,B,C,...]
"""
import base64
import hashlib
import http.server
import os
import re
import socketserver
import sys
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8905
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM = "0105"                      # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_ITEMS = os.path.join(SHOTS, "smart-kicker-v105-items-1280.png")
SHOT_ITEMS_390 = os.path.join(SHOTS, "smart-kicker-v105-items-390.png")
SHOT_GUIDE = os.path.join(SHOTS, "smart-kicker-v105-guide-1280.png")
SHOT_GUIDE_390 = os.path.join(SHOTS, "smart-kicker-v105-guide-390.png")
SHOT_HOME = os.path.join(SHOTS, "smart-kicker-v105-home-1280.png")
SHOT_SETUP = os.path.join(SHOTS, "smart-kicker-v105-setup-1280.png")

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
    section("A. 문법 · 버전 (v105)")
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
            esprima.parseScript(read(f)); ok, err = True, ""
        except Exception as e:
            ok, err = False, str(e)
        check(f"{f} 문법", ok, err[:200])
    check("sw.js CACHE = smartkick-v105", "smartkick-v105" in read("sw.js"))
    check("index.html Patch 1.0.105 배지", "Patch 1.0.105" in html)
    check("index.html 스크립트 ?v=105", "js/core.js?v=105" in html and "js/sfx.js?v=105" in html)
    check("sensor.html Patch 1.0.105 · ?v=105",
          "Patch 1.0.105" in read("sensor.html") and "js/core.js?v=105" in read("sensor.html"))
    check("sw.js precache ?v=105", "./js/core.js?v=105" in read("sw.js"))
    check("예전 v104 표기 없음",
          "1.0.104" not in html and "smartkick-v104" not in read("sw.js")
          and "?v=104" not in read("sensor.html"))


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    html = read("index.html")
    core = read("js/core.js")
    sfx = read("js/sfx.js")

    print("\n[1] 아이템 지속 시간 5초")
    for key, sec, label in [("guide", 5, "유도 화살"), ("rapid", 5, "속사"), ("speedup", 5, "속도업"),
                            ("triple", 8, "3발 화살"), ("movebomb", 5, "좌우로!")]:
        m = re.search(r"\b%s:\s*\{[^}]*seconds:\s*(\d+)" % key, core)
        check(f"core: {label} {sec}초", m and int(m.group(1)) == sec, m.group(0) if m else "not found")
    check("게임: 유도·속사·속도업 기본값도 5초 (C.num fallback)",
          "lane.guideUntil = t + C.num(type.seconds, 5) * 1000;" in html
          and "lane.rapidUntil = t + C.num(type.seconds, 5) * 1000;" in html
          and "lane.speedUpUntil = t + C.num(type.seconds, 5) * 1000;" in html)
    check("게임: 3발 화살은 8초 그대로",
          "lane.tripleUntil = t + C.num(type.seconds, 8) * 1000;" in html)
    check("예전 8초·7초·6초 설명 문구가 남아 있지 않음",
          not re.search(r"유도 화살[^<]{0,40}8초", html) and not re.search(r"속사[^<]{0,40}7초", html)
          and "속도업(+6초" not in html and "속도업(+6초" not in read("README.md"))
    check("안내 모달 문구도 5초 (유도·속사·속도업)",
          "guide: '5초 · 유도'" in html and "rapid: '5초 · 연사'" in html
          and "speedup: '5초 · 2배속'" in html)

    print("\n[2] 노란 아이템 풍선 — 글씨 없이 그림만")
    check("그리기: paintItemIcon(그림 전용) 함수", "function paintItemIcon(c, key, r, t) {" in html)
    check("그리기: 아이템 풍선은 paintItemIcon 만 부름 (글씨 X)",
          "paintItemIcon(c, type.key, r, t);" in html
          and "ctx.strokeText(type.label, 0, ty);" not in html
          and "ctx.fillText(type.icon, 0, -r * 0.34);" not in html)
    check("그림: 3발 화살 = 화살 3발 부채꼴",
          "var spec = [" in html and "iconArrow(c, spec[i].bx, baseY" in html)
    check("그림: 유도 화살 = 과녁 + 곡선 화살",
          "var rings = [" in html and "c.quadraticCurveTo(pc.x, pc.y, p1.x, p1.y);" in html)
    check("그림: 속사 = 번개 + 속도선 화살",
          "var bolt = [" in html and "속도선 — 화살 꼬리 뒤로 나란히" in html)
    check("그림: 게임과 안내 캔버스가 같은 paintBalloon 사용",
          "function paintBalloon(c, type, r, o) {" in html
          and "paintBalloon(ctx, type, r, { t: t, fuseWarn" in html
          and "paintBalloon(c, ty, r, { t: lt, phase: phase || 0 });" in html)

    print("\n[3] 🎈 풍선 종류 안내")
    check("입구 버튼: [🎈 풍선 종류]", 'id="balloonTypesOpen"' in html and "🎈 풍선 종류" in html)
    check("홈 카드 버튼: [🎈 풍선 종류]", 'id="btnBalloonTypes"' in html)
    check("모달 판: balloonTypes · 무대 캔버스 · 캡션",
          'id="balloonTypes"' in html and 'id="balloonTypeStage"' in html and 'id="bltCaption"' in html)
    check("카드 묶음 3개 (점수·아이템·폭탄)",
          all(f'id="bltGroup{g}"' in html for g in ["Score", "Item", "Bomb"]))
    check("장면 11가지 (점수3·아이템3·폭탄5)",
          all((k + ": function (c, lt") in html or (k + ": function (c, lt,") in html
              for k in ["green", "blue", "red", "triple", "guide", "rapid",
                        "bomb200", "bomb300", "timebomb", "speedup", "movebomb"]))
    check("반복 재생 loop (requestAnimationFrame)", "raf = requestAnimationFrame(tick);" in html)
    check("카드 클릭 → 장면 전환", "Balloon.typesSelect(b.getAttribute('data-blt'));" in html)
    check("게임 시작하면 안내 닫힘", "if (TypeGuide.state().on) TypeGuide.close();" in html)
    check("검증 API (guideState·guideSelect·guideOpen)",
          "guideState: Balloon.typesState," in html and "guideSelect: Balloon.typesSelect," in html
          and "guideOpen: Balloon.typesOpen," in html)

    print("\n[4] 🔊 효과음 상향")
    check("sfx: 마스터 게인 2.3 (예전 1.15 의 2배)", "var MASTER_GAIN = 2.3;" in sfx)
    check("sfx: 마스터에 MASTER_GAIN 반영", "master.gain.value = enabled ? MASTER_GAIN * volume : 0;" in sfx)
    check("sfx: 리미터 (문턱 -4dB · 비율 9:1 · 빠른 어택)",
          "var LIMIT_THRESHOLD = -4;" in sfx and "var LIMIT_RATIO = 9;" in sfx
          and "comp.threshold.value = LIMIT_THRESHOLD;" in sfx and "comp.ratio.value = LIMIT_RATIO;" in sfx)
    check("sfx: 클릭음 게인 0.32 (예전 0.17)", "var CLICK_GAIN = 0.32;" in sfx
          and "g.gain.exponentialRampToValueAtTime(CLICK_GAIN * w, t + 0.002);" in sfx)
    check("sfx: 진단 API audioInfo", "audioInfo: function () {" in sfx)
    i_set = html.index("function setSfxOn(v) {")
    seg = html[i_set:i_set + 700]
    check("index: setSfxOn 이 Sfx.setEnabled 를 beep 보다 먼저 (켤 때 소리 나게)",
          seg.index("Sfx.setEnabled(!!App.settings.sound);") < seg.index("Sfx.beep(880")
          if "Sfx.setEnabled(!!App.settings.sound);" in seg and "Sfx.beep(880" in seg else False,
          seg[:200].replace("\n", " "))

    print("\n[5] 홈 카드 정리")
    bc = html[html.index('<div class="mode-card balloon"'):html.index('<div class="mode-card ranking"')]
    rc = html[html.index('<div class="mode-card rhythm"'):html.index('<div class="mode-card balloon"')]
    bullets = re.findall(r"<li[^>]*>", bc)
    check("풍선 카드 설명 1~2줄", len(bullets) <= 2, f"{len(bullets)}줄")
    check("풍선 카드에 긴 5줄 설명 없음",
          "아래 화살대가 좌우로 흔들려요" not in bc and "폭탄(-200·-300·속도업·좌우로!)은 피하고" not in bc)
    check("풍선 카드: 추천 감도·시간·화살 칩 유지",
          "추천 감도" in bc and 'data-v="10"' in bc and 'data-v="slow"' in bc)
    check("풍선 카드: 세 버튼 유지 (종류·순위표·하러 가기)",
          "btnBalloonTypes" in bc and "btnBalloonBoard" in bc and 'data-start="balloon"' in bc)
    check("리듬 카드: 곡 목록 버튼 전부 제거",
          'data-set="rhythmTrack"' not in rc and 'data-v="basic"' not in rc and "SODA POP" not in rc)
    check("리듬 카드: 설명 2줄 + 가이드 박자 + 추천 감도 + 싱크 + 시작 유지",
          len(re.findall(r"<li[^>]*>", rc)) == 2 and "btnRhythmMaker" in rc
          and "추천 감도" in rc and "rhythm-sync-row" in rc and 'data-start="rhythm"' in rc)


# ---------------------------------------------------------------- 브라우저 도우미
def open_board(browser, w=1280, h=720, mobile=False, live=False):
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
    page.wait_for_timeout(500)
    page.evaluate("""() => {
      window.__spoke = [];
      const orig = Sfx.speak;
      Sfx.speak = function (t, o) { try { window.__spoke.push(String(t)); } catch (e) {}
        try { return orig.call(Sfx, t, o); } catch (e) { return false; } };
    }""")
    return ctx, page, errs


def start_solo(page, dur=60, name="그림검사"):
    page.evaluate(f"() => {{ SK.balloon.setMode('solo'); SK.balloon.setDur({dur});"
                  f" SK.startGame('balloon', {{duration: {dur}, mode: 'solo'}}); }}")
    page.wait_for_timeout(350)
    page.evaluate(f"() => SK.balloon.setName('{name}')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_function("() => { const s = SK.balloon.state(); return s && s.phase === 'running'; }",
                           timeout=15000)
    page.wait_for_timeout(1500)


def place(page, items, team="red"):
    """코너에 지정한 풍선만 세웁니다 (검증용). items: [{key, fx, fy}]"""
    return page.evaluate("""(args) => {
      const run = SK.App.run, lane = run._bl.lanes[args.team || 'red'];
      const G = SK.balloon.geo().lanes[args.team || 'red'];
      const t = SK.now();
      lane.balls = []; for (let i = 0; i < G.count; i++) lane.balls.push(null);
      lane.spawnAt = t + 600000;
      args.items.forEach((it, idx) => {
        lane.balls[idx] = {
          slot: idx, type: GameCore.balloonType(it.key),
          bx: G.x0 + G.w * it.fx, by: G.zoneTop + (G.zoneBot - G.zoneTop) * it.fy,
          sx: G.x0 + G.w * it.fx, sy: G.zoneTop, fallDur: 0, sway: 0, tilt: 0, vx: 0,
          r: G.r, phase: 0, jx: 0, jy: 0, born: t - 1200, tag: null
        };
      });
      return { count: G.count, r: G.r };
    }""", {"items": items, "team": team})


# ---------------------------------------------------------------- C
def duration_check(browser):
    section("C. 아이템 지속 시간 — 맞히면 정확히 5초 (3발 화살만 8초)")
    ctx, page, errs = open_board(browser)
    start_solo(page, 60)
    got = page.evaluate("""() => {
      const out = {};
      const s0 = SK.balloon.state();
      SK.balloon.hit('guide'); out.guide = SK.balloon.state()['guide'];
      SK.balloon.hit('rapid'); out.rapid = SK.balloon.state()['rapid'];
      SK.balloon.hit('triple'); out.triple = SK.balloon.state()['triple'];
      SK.balloon.hit('speedup'); out.speedUp = SK.balloon.state()['speedUp'];
      SK.balloon.hit('movebomb'); out.move = SK.balloon.state()['move'];
      return out;
    }""")
    page.wait_for_timeout(350)     # HUD 칩은 그리는 프레임에 갱신됩니다
    got["chips"] = page.evaluate("() => SK.balloon.chips()")
    print("    맞힌 직후 남은 초:", {k: v for k, v in got.items() if k != "chips"})
    check("유도 화살 = 5초", 4 <= got["guide"] <= 5, str(got["guide"]))
    check("속사 = 5초", 4 <= got["rapid"] <= 5, str(got["rapid"]))
    check("속도업 = 5초", 4 <= got["speedUp"] <= 5, str(got["speedUp"]))
    check("3발 화살 = 8초 (그대로)", 7 <= got["triple"] <= 8, str(got["triple"]))
    check("좌우로! = 5초 (그대로)", 4 <= got["move"] <= 5, str(got["move"]))
    check("HUD 칩에 아이템 이름 유지 (3발·유도·속사)",
          "3발 화살" in got["chips"] and "유도 화살" in got["chips"] and "속사" in got["chips"], got["chips"])

    page.wait_for_timeout(2400)
    mid = page.evaluate("""() => { const s = SK.balloon.state();
      return { guide: s['guide'], rapid: s['rapid'], speedUp: s['speedUp'], triple: s['triple'] }; }""")
    print("    2.4초 뒤:", mid)
    check("2.4초 뒤 유도·속사·속도업이 줄어 있음 (5초짜리)",
          mid["guide"] <= 3 and mid["rapid"] <= 3 and mid["speedUp"] <= 3, str(mid))
    check("2.4초 뒤 3발 화살은 아직 5~6초", mid["triple"] >= 4, str(mid["triple"]))
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(900)
    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- D
def item_icons_check(browser):
    section("D. 노란 아이템 풍선 — 글씨 없이 그림만 (1280 · 390)")
    ctx, page, errs = open_board(browser, 1280, 720)
    start_solo(page, 60)
    g = place(page, [
        {"key": "triple", "fx": 0.17, "fy": 0.52},
        {"key": "guide", "fx": 0.40, "fy": 0.52},
        {"key": "rapid", "fx": 0.63, "fy": 0.52},
        {"key": "green", "fx": 0.85, "fy": 0.52},
    ])
    page.wait_for_timeout(2600)      # '차거나 화면 터치!' 안내가 사라질 때까지
    st = page.evaluate("() => SK.balloon.state()")
    check("노란 아이템 3종이 한 화면에 뜸",
          st["types"][:3] == ["triple", "guide", "rapid"], str(st["types"]))

    # 그려진 픽셀 검사 — 풍선 안에 '진한 테두리 + 빨간 화살촉/과녁' 색이 실제로 있는지
    info = page.evaluate("""(r) => {
      const cv = document.getElementById('balloonCanvas');
      const c = cv.getContext('2d');
      const dpr = cv.width / cv.clientWidth;
      const G = SK.balloon.geo().lanes.red;
      const out = [];
      [0.17, 0.40, 0.63].forEach((fx) => {
        const cx = Math.round((G.x0 + G.w * fx) * dpr);
        const cy = Math.round((G.zoneTop + (G.zoneBot - G.zoneTop) * 0.52) * dpr);
        const rad = Math.round(G.r * 0.78 * dpr);
        const d = c.getImageData(cx - rad, cy - rad, rad * 2, rad * 2).data;
        let dark = 0, red = 0, white = 0, colors = new Set();
        for (let i = 0; i < d.length; i += 4) {
          const R = d[i], Gc = d[i + 1], B = d[i + 2];
          colors.add((R >> 4) + ',' + (Gc >> 4) + ',' + (B >> 4));
          if (R < 90 && Gc < 70 && B < 60) dark++;
          if (R > 150 && Gc < 90 && B < 90) red++;
          if (R > 235 && Gc > 235 && B > 225) white++;
        }
        out.push({ dark: dark, red: red, white: white, colors: colors.size });
      });
      return out;
    }""", 1)
    print("    풍선 안 픽셀(진한테두리/빨강/흰색/색수):", info)
    check("3발 화살: 진한 테두리 + 빨간 화살촉이 그려짐",
          info[0]["dark"] > 200 and info[0]["red"] > 120, str(info[0]))
    check("유도 화살: 과녁(빨강)이 그려짐", info[1]["red"] > 200, str(info[1]))
    check("속사: 번개(노랑)·화살(빨강)이 그려짐", info[2]["red"] > 80, str(info[2]))
    check("아이템 풍선에 글씨가 없음 (흰 글씨 덩어리가 아이콘 수준)",
          all(x["white"] < 1800 for x in info), str([x["white"] for x in info]))
    page.screenshot(path=SHOT_ITEMS)
    print("    저장:", SHOT_ITEMS)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(600)
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()

    # 폰 세로 390
    ctx2, page2, errs2 = open_board(browser, 390, 844, mobile=True)
    start_solo(page2, 60, "폰검사")
    place(page2, [
        {"key": "triple", "fx": 0.22, "fy": 0.42},
        {"key": "guide", "fx": 0.50, "fy": 0.42},
        {"key": "rapid", "fx": 0.78, "fy": 0.42},
    ])
    page2.wait_for_timeout(600)
    st2 = page2.evaluate("() => SK.balloon.state()")
    check("390: 노란 아이템 3종 표시", st2["types"][:3] == ["triple", "guide", "rapid"], str(st2["types"]))
    page2.screenshot(path=SHOT_ITEMS_390)
    print("    저장:", SHOT_ITEMS_390)
    page2.evaluate("() => SK.balloon.finish()")
    page2.wait_for_timeout(600)
    check("390 콘솔 오류 0", not errs2, "; ".join(errs2[:3]))
    ctx2.close()


# ---------------------------------------------------------------- E
def guide_modal_check(browser):
    section("E. 🎈 풍선 종류 안내 — 열기 · 카드 11장 · 장면 반복 재생 · 닫기")
    ctx, page, errs = open_board(browser, 1280, 720)
    page.evaluate("() => SK.balloon.enter(30)")
    page.wait_for_timeout(500)
    check("입구에 [🎈 풍선 종류] 버튼이 보임",
          page.is_visible("#balloonTypesOpen"), "hidden")
    page.click("#balloonTypesOpen")
    page.wait_for_timeout(400)
    gs = page.evaluate("() => SK.balloon.guideState()")
    check("버튼을 누르면 안내 판이 열림", gs["open"] and gs["on"], str(gs["open"]))
    check("카드 11장 (점수3 + 아이템3 + 폭탄5)",
          gs["cards"] == ["green", "blue", "red", "triple", "guide", "rapid",
                          "bomb200", "bomb300", "timebomb", "speedup", "movebomb"], str(gs["cards"]))
    check("무대 캔버스가 큼직하게 (1280)",
          gs["stage"]["w"] > 400 and gs["stage"]["h"] > 300, str(gs["stage"]))
    check("처음엔 초록 풍선 장면", gs["key"] == "green" and gs["selected"] == "green", str(gs))

    # 카드 누르기 → 장면 전환 + 프레임 증가
    seq = ["triple", "guide", "rapid", "speedup", "movebomb", "bomb200", "bomb300", "timebomb", "red"]
    for key in seq:
        page.click(f'#balloonTypes [data-blt="{key}"]')
        page.wait_for_timeout(120)
        a = page.evaluate("() => SK.balloon.guideState()")
        page.wait_for_timeout(420)
        b = page.evaluate("() => SK.balloon.guideState()")
        ok = (a["key"] == key and b["frames"] > a["frames"] and b["stage"]["w"] > 0)
        check(f"카드 [{key}] → 장면 전환 + 애니메이션 진행 (프레임 {a['frames']}→{b['frames']})", ok, f"{a} / {b}")
        check(f"카드 [{key}] 안내 문구", key in ("speedup", "movebomb", "bomb200", "bomb300", "timebomb")
              or len(a["caption"]) > 6, a["caption"][:40])

    # 그림이 실제로 바뀌는지 (캔버스 스냅샷 2장 비교)
    page.click('#balloonTypes [data-blt="triple"]')
    page.wait_for_timeout(900)
    h1 = page.evaluate("""() => document.getElementById('balloonTypeStage').toDataURL().slice(-2000)""")
    page.wait_for_timeout(400)
    h2 = page.evaluate("""() => document.getElementById('balloonTypeStage').toDataURL().slice(-2000)""")
    check("무대 캔버스가 매 프레임 다시 그려짐 (동영상처럼 반복)", h1 != h2, "같은 그림")

    # 각 장면에서 '무언가 터지는' 효과가 실제로 나는지 (한 바퀴 4.6초 기다리며 pops 증가)
    pops = page.evaluate("""() => new Promise((res) => {
      const k = ['triple','guide','rapid','bomb200','timebomb','speedup'];
      let i = 0, out = {};
      function next() {
        if (i >= k.length) return res(out);
        const key = k[i++];
        SK.balloon.guideSelect(key);
        setTimeout(() => { out[key] = SK.balloon.guideState().pops; setTimeout(next, 60); }, 2600);
      }
      next();
    })""")
    print("    장면별 터짐 횟수:", pops)
    check("장면마다 풍선이 터지는 효과가 재생됨",
          all(v >= 1 for v in pops.values()), str(pops))

    page.evaluate("() => SK.balloon.guideSelect('rapid')")
    page.wait_for_timeout(700)
    page.screenshot(path=SHOT_GUIDE)
    print("    저장:", SHOT_GUIDE)
    # 390
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(600)
    gs390 = page.evaluate("() => SK.balloon.guideState()")
    check("390으로 줄여도 무대·카드가 다시 맞춰짐",
          gs390["stage"]["w"] > 200 and gs390["stage"]["h"] > 120, str(gs390["stage"]))
    page.screenshot(path=SHOT_GUIDE_390)
    print("    저장:", SHOT_GUIDE_390)
    page.set_viewport_size({"width": 1280, "height": 720})
    page.wait_for_timeout(400)

    page.click("#balloonTypesClose")
    page.wait_for_timeout(300)
    check("✕ 닫기로 닫힘", not page.evaluate("() => SK.balloon.guideState()")["on"])
    check("닫으면 시작 버튼을 다시 누를 수 있음", page.is_visible("#balloonStart"))
    # 안내 판이 떠 있는 채로 시작하면 판은 저절로 닫히고 경기가 시작된다
    page.evaluate("() => SK.balloon.setName('안내검사')")
    page.click("#balloonTypesOpen")
    page.wait_for_timeout(400)
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(900)
    check("▶ 시작하면 안내 판이 저절로 닫힘",
          not page.evaluate("() => SK.balloon.guideState()")["on"])
    check("안내 판을 닫으면 바로 경기 시작 (3·2·1 카운트다운 포함)",
          page.evaluate("() => SK.balloon.state()['phase']") in ("countdown", "running"),
          str(page.evaluate("() => SK.balloon.state()['phase']")))
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(500)
    check("E 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()

    # 홈 카드 버튼으로 열기
    ctx2, page2, errs2 = open_board(browser, 1280, 720)
    page2.evaluate("() => { const c = document.querySelector('.mode-card.balloon'); if (c) c.scrollIntoView({block:'center'}); }")
    page2.wait_for_timeout(300)
    page2.click("#btnBalloonTypes")
    page2.wait_for_timeout(700)
    gs2 = page2.evaluate("() => SK.balloon.guideState()")
    check("홈 카드 [🎈 풍선 종류]로도 열림", gs2["on"] and len(gs2["cards"]) == 11, str(gs2["on"]))
    page2.click("#balloonTypesClose")
    page2.wait_for_timeout(200)
    page2.evaluate("() => { const c = document.querySelector('.mode-card.balloon'); if (c) c.scrollIntoView({block:'center'}); }")
    page2.wait_for_timeout(400)
    page2.screenshot(path=SHOT_HOME)
    print("    저장:", SHOT_HOME)
    page2.evaluate("() => { const c = document.querySelector('.mode-card.rhythm'); if (c) c.scrollIntoView({block:'center'}); }")
    page2.wait_for_timeout(300)
    check("홈 리듬 카드에 곡 버튼 없음",
          page2.evaluate("() => document.querySelectorAll('[data-set=\"rhythmTrack\"] .opt').length") == 0)
    page2.evaluate("() => SK.balloon.enter(30)")
    page2.wait_for_timeout(500)
    page2.screenshot(path=SHOT_SETUP)
    print("    저장:", SHOT_SETUP)
    check("E2 콘솔 오류 0", not errs2, "; ".join(errs2[:3]))
    ctx2.close()


# ---------------------------------------------------------------- F
def sound_check(browser):
    section("F. 🔊 효과음 상향 — 마스터 게인 · 리미터 · 켤 때 소리")
    ctx, page, errs = open_board(browser, 1280, 720)
    page.evaluate("() => { try { Sfx.unlock(); } catch (e) {} }")
    page.wait_for_timeout(300)
    ai = page.evaluate("() => Sfx.audioInfo()")
    print("    audioInfo:", ai)
    check("마스터 게인 2.3 (예전 1.15)", ai["masterGain"] == 2.3, str(ai["masterGain"]))
    check("리미터 문턱 -4dB · 비율 9:1", ai["limiter"]["threshold"] == -4 and ai["limiter"]["ratio"] == 9, str(ai["limiter"]))
    check("클릭음 게인 0.32", ai["clickGain"] == 0.32, str(ai["clickGain"]))
    check("오디오 엔진이 살아 있음", ai["state"] in ("running", "suspended"), str(ai["state"]))

    # 실제 UI 로 효과음 끄기 → 켜기 (🔊 사운드 패널의 🔔 효과음 스위치)
    page.click("#soundBtn")
    page.wait_for_timeout(300)
    check("🔊 사운드 패널이 열리고 🔔 효과음 스위치가 보임",
          page.is_visible("#sndSfxSw"), "hidden")
    page.evaluate("""() => {
      window.__beeps = [];
      const orig = Sfx.beep;
      Sfx.beep = function () { window.__beeps.push(Sfx.isEnabled()); return orig.apply(Sfx, arguments); };
    }""")
    if page.evaluate("() => Sfx.isEnabled()"):
        page.click("#sndSfxSw")           # 효과음 끄기
        page.wait_for_timeout(250)
    check("스위치를 끄면 enabled=false", page.evaluate("() => Sfx.isEnabled()") is False)
    page.click("#sndSfxSw")               # 효과음 켜기
    page.wait_for_timeout(350)
    res = page.evaluate("() => ({ after: Sfx.isEnabled(), beeps: window.__beeps.slice() })")
    print("    setSfxOn(UI):", res)
    check("스위치를 켜면 enabled=true", res["after"] is True)
    check("켜는 순간의 '톡' 이 enabled=true 상태에서 남 (예전엔 무음)",
          bool(res["beeps"]) and all(res["beeps"]), str(res["beeps"]))
    check("F 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- G
def home_card_check(browser):
    section("G. 홈 카드 — 풍선 1~2줄 · 리듬 곡 목록 제거 (브라우저)")
    ctx, page, errs = open_board(browser, 1280, 720)
    bc = page.evaluate("""() => {
      const c = document.querySelector('.mode-card.balloon');
      return { bullets: c.querySelectorAll('.mc-body li').length,
               text: c.querySelector('.mc-body').textContent.replace(/\\s+/g, ' ').trim(),
               types: !!document.getElementById('btnBalloonTypes'),
               board: !!document.getElementById('btnBalloonBoard'),
               go: !!c.querySelector('[data-start="balloon"]') };
    }""")
    print("    풍선 카드:", bc)
    check("풍선 카드 설명 2줄", bc["bullets"] == 2, str(bc["bullets"]))
    check("풍선 카드 설명에 5초 요약", "5초" in bc["text"], bc["text"][:80])
    check("풍선 카드 버튼 3개", bc["types"] and bc["board"] and bc["go"], str(bc))
    rc = page.evaluate("""() => {
      const c = document.querySelector('.mode-card.rhythm');
      return { opts: c.querySelectorAll('[data-set="rhythmTrack"] .opt').length,
               bullets: c.querySelectorAll('.mc-body li').length,
               maker: !!document.getElementById('btnRhythmMaker'),
               tip: c.textContent.indexOf('추천 감도') >= 0,
               sync: !!c.querySelector('[data-step-key="rhythmSync"]'),
               start: !!c.querySelector('[data-start="rhythm"]') };
    }""")
    print("    리듬 카드:", rc)
    check("리듬 카드 곡 버튼 0개", rc["opts"] == 0, str(rc["opts"]))
    check("리듬 카드 설명 2줄", rc["bullets"] == 2, str(rc["bullets"]))
    check("리듬 카드: 가이드 박자 · 추천 감도 · 싱크 · 시작 유지",
          rc["maker"] and rc["tip"] and rc["sync"] and rc["start"], str(rc))
    check("G 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- L
def live_check(browser):
    section("L. 라이브 확인 (GitHub Pages)")
    ctx, page, errs = open_board(browser, 1280, 720, live=True)
    html = page.content()
    check("라이브 Patch 1.0.105", "Patch 1.0.105" in html, "배지 없음")
    check("라이브 안내 모달 코드", "풍선 종류 안내" in html)
    ai = page.evaluate("() => Sfx.audioInfo()")
    check("라이브 마스터 게인 2.3", ai["masterGain"] == 2.3, str(ai))
    page.evaluate("() => SK.balloon.enter(30)")
    page.wait_for_timeout(500)
    page.click("#balloonTypesOpen")
    page.wait_for_timeout(900)
    gs = page.evaluate("() => SK.balloon.guideState()")
    check("라이브에서도 안내 판이 열리고 11장", gs["on"] and len(gs["cards"]) == 11, str(gs["cards"]))
    page.click('#balloonTypes [data-blt="guide"]')
    page.wait_for_timeout(1500)
    page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v105-guide-live.png"))
    print("    저장:", os.path.join(SHOTS, "smart-kicker-v105-guide-live.png"))
    check("L 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- main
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
        if want("C") and not live:
            duration_check(browser)
        if want("D") and not live:
            item_icons_check(browser)
        if want("E") and not live:
            guide_modal_check(browser)
        if want("F") and not live:
            sound_check(browser)
        if want("G") and not live:
            home_card_check(browser)
        if live and want("L"):
            live_check(browser)
        browser.close()

    print("\n" + "=" * 78)
    ok = sum(1 for _, p, _ in results if p)
    fail = [n for n, p, d in results if not p]
    print(f"[v105] {ok}/{len(results)} 통과" + ((" · 실패 " + str(len(fail))) if fail else ""))
    if fail:
        for n in fail:
            print("   ✗ " + n)
        sys.exit(1)
    print("모두 통과 ✅")


main()
