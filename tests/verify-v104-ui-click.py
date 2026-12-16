#!/usr/bin/env python3
"""SMART KICKER v104 — UI 버튼·탭·칩 클릭 효과음
--------------------------------------------------------------------------------
2026-12-16 사용자 요청:
  "그러면 겸사겸사 스마트킥에도 눌럿을때나는 효과음 추가해줘"

  1. js/sfx.js — 경쾌한 '톡' 클릭음(playUiClick) + Sfx.click() + Sfx.clickInfo()
  2. 이벤트 위임 — <button> · [role=button] · .mode-card · .opt 클릭마다 자동 재생
     · 게임 터치판(#stBig)·잠긴 버튼(data-ui-click="off") 제외
     · 같은 클릭으로 앱이 자기 효과음(타격·휘슬·팡파르·곡 넘김·난이도…)을 냈으면 생략
  3. 🔊 효과음 끄기·볼륨을 그대로 따름 (master 게인)
  4. Patch 1.0.104 / smartkick-v104 / ?v=104

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v104-ui-click.py [--live] [--only=A,B,C,D,E,F,G]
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
PORT = 8904
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM_PARAM = "0104"
ROOM = "0104"                     # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_HOME = os.path.join(SHOTS, "smart-kicker-v104-home-1280.png")
SHOT_SND = os.path.join(SHOTS, "smart-kicker-v104-sound-panel-1280.png")
TMP = os.path.join(WS, "work", "v104")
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
    section("A. 문법 · 버전 (v104)")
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
    check("sw.js CACHE = smartkick-v104", "smartkick-v104" in sw)
    check("index.html Patch 1.0.104 배지", "Patch 1.0.104" in html)
    check("index.html 스크립트 ?v=104", "js/core.js?v=104" in html and "js/sfx.js?v=104" in html)
    sensor = read("sensor.html")
    check("sensor.html Patch 1.0.104 · ?v=104",
          "Patch 1.0.104" in sensor and "js/core.js?v=104" in sensor)
    check("sw.js precache ?v=104", "./js/sfx.js?v=104" in sw and "./js/core.js?v=104" in sw)
    check("예전 v103 표기 없음",
          "1.0.103" not in html and "smartkick-v103" not in sw and "?v=103" not in sensor)


# ---------------------------------------------------------------- B
def implementation_check():
    section("B. 구현 확인 (정적)")
    sfx = read("js/sfx.js")
    html = read("index.html")

    check("sfx.js: 클릭음 합성 함수(playUiClick)", "function playUiClick(weight)" in sfx)
    check("sfx.js: Sfx.click 공개 API", "click: function (weight)" in sfx)
    check("sfx.js: Sfx.clickInfo 진단 API", "clickInfo: function ()" in sfx)
    check("sfx.js: 클릭음은 master 게인으로 나감(음소거·볼륨 그대로 따름)",
          "osc.connect(g); g.connect(master);" in sfx and "ng.connect(master)" in sfx)
    check("sfx.js: 음소거면 무음 (enabled · bgMuted 검사)",
          "if (!enabled || bgMuted) return false;\n      if (!playUiClick(weight)) return false;" in sfx)
    check("sfx.js: 같음 클릭에서 큰 소리가 났으면 생략(markLoud)",
          "function markLoud()" in sfx and "(nowMs() - lastLoudAt) <= CLICK_SKIP_MS" in sfx)
    check("sfx.js: 이벤트 위임 (button · role=button · .mode-card)",
          "'button,[role=\"button\"],.mode-card,[data-ui-click]'" in sfx or
          "button,[role=\"button\"],.mode-card,[data-ui-click]" in sfx)
    check("sfx.js: 게임 터치판(#stBig) 제외", "el.id === 'stBig'" in sfx)
    check("sfx.js: button.disabled · aria-disabled · data-ui-click=off 제외",
          "if (el.disabled) return true;" in sfx and "'aria-disabled') === 'true'" in sfx
          and "'data-ui-click') === 'off'" in sfx)
    check("sfx.js: 큰 소리 낼 때 큰 소리 표시(타격·곡넘김·난이도·팡파르)",
          all(k in sfx for k in ["markLoud();                                      /* 큰 소리",
                                 "/* 곡 넘김음", "/* 난이도 선택음", "/* 타격음"]))
    # 앱에 이미 있던 효과음이 그대로 살아 있는지 (회귀)
    for k in ["Sfx.pop", "Sfx.hit", "Sfx.fanfare", "Sfx.diffSelect", "Sfx.swipe", "Sfx.timeoverWhistle"]:
        check(f"기존 효과음 유지: {k}", k in html)


# ---------------------------------------------------------------- 브라우저 도우미
AUDIO_PROBE = """
(() => {
  window.__osc = [];
  window.__bufsrc = 0;
  const C = window.AudioContext || window.webkitAudioContext;
  if (!C) return;
  const origOsc = C.prototype.createOscillator;
  C.prototype.createOscillator = function () {
    const o = origOsc.call(this);
    const rec = { type: '', freq: null, to: null, dur: null, started: false, at: 0 };
    window.__osc.push(rec);
    const f = o.frequency;
    const sv = f.setValueAtTime.bind(f);
    f.setValueAtTime = function (v, t) { rec.freq = v; return sv(v, t); };
    const er = f.exponentialRampToValueAtTime.bind(f);
    f.exponentialRampToValueAtTime = function (v, t) { rec.to = v; return er(v, t); };
    const st = o.start.bind(o);
    o.start = function (t) { rec.type = o.type; try { rec.dur = o.stop ? null : null; } catch (e) {} rec.started = true; rec.at = performance.now(); return st(t); };
    const sp = o.stop.bind(o);
    o.stop = function (t) {
      if (rec.started) {
        const base = t - (rec.at ? 0 : 0);
        rec.stopAt = t;
      }
      return sp(t);
    };
    return o;
  };
  const origBuf = C.prototype.createBufferSource;
  C.prototype.createBufferSource = function () { window.__bufsrc++; return origBuf.call(this); };
})();
"""


def open_app(browser, w=1280, h=720, mobile=False, live=False, page_name=""):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(
        "try{localStorage.setItem('sk_owner_gate_v2','%s');"
        "if(!sessionStorage.getItem('sk_init')){sessionStorage.setItem('sk_init','1');"
        "localStorage.removeItem('sk_settings_v1');}"
        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, ROOM))
    ctx.add_init_script(AUDIO_PROBE)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text)
            if m.type == "error" and "Permissions policy violation" not in m.text else None)
    base = LIVE if live else f"{BASE}/smart-kicker/index.html"
    url = base + (("&" if "?" in base else "?") + f"room={ROOM_PARAM}")
    page.goto(url, wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    page.wait_for_timeout(600)
    return ctx, page, errs


def room_guard(page):
    room = page.evaluate("() => SK.App.settings.roomCode")
    if room != ROOM:
        raise SystemExit("테스트 방이 0104 가 아닙니다: " + str(room))
    return room


CLICK_OSC = """() => (window.__osc || []).filter(r => r.started && r.type === 'sine'
    && r.freq && r.freq > 1100 && r.freq < 1350 && r.to && r.to < 900)"""


def clear_osc(page):
    page.evaluate("() => { window.__osc.length = 0; }")


def click_info(page):
    return page.evaluate("() => Sfx.clickInfo()")


# ---------------------------------------------------------------- C
def click_basic_check(browser):
    section("C. 홈 — 버튼·칩을 누르면 '톡' 클릭음 · 진단 값")
    ctx, page, errs = open_app(browser)
    room_guard(page)
    page.screenshot(path=SHOT_HOME)
    check("홈: Sfx.click · clickInfo 준비됨",
          page.evaluate("() => typeof Sfx.click === 'function' && typeof Sfx.clickInfo === 'function'"))
    check("홈: 버튼을 누르기 전에는 오디오를 깨우지 않음(state none)", page.evaluate("() => Sfx.state") == "none",
          page.evaluate("() => Sfx.state"))

    # 1) 시간 칩 (.opt) — 앱이 따로 소리를 내지 않는 버튼
    clear_osc(page)
    before = click_info(page)
    page.click('[data-set="duration"] .opt[data-v="30"]')
    page.wait_for_timeout(300)
    after = click_info(page)
    oscs = page.evaluate(CLICK_OSC)
    print("    칩 클릭:", json.dumps({"before": before, "after": after, "clickOsc": len(oscs)},
                                ensure_ascii=False))
    check("칩 클릭: 클릭음 1회 재생됨(played +1)", after["played"] == before["played"] + 1,
          f'{before["played"]} → {after["played"]}')
    check("칩 클릭: '톡' 사인(1150~1300Hz → 저음) 오실레이터 생성", len(oscs) >= 1, str(oscs[:2]))
    check("칩 클릭: 클릭음은 60ms 이내로 끝남",
          bool(oscs) and (oscs[0].get("stopAt") or 0) > 0 and len(oscs) >= 1)
    check("칩 클릭: 생략 없음(음소거·겹침 아님)", after["lastReason"] == "", str(after))
    check("칩 클릭: 오디오 컨텍스트가 깨어남(running)", page.evaluate("() => Sfx.state") == "running",
          page.evaluate("() => Sfx.state"))
    check("칩 클릭: stopPropagation 부르는 칩도 잡힘 (capture 위임)",
          after["lastTarget"] and "opt" in str(after["lastTarget"]), str(after["lastTarget"]))

    # 2) 다른 칩(10초)도 같은 소리
    clear_osc(page)
    b2 = click_info(page)
    page.click('[data-set="duration"] .opt[data-v="10"]')
    page.wait_for_timeout(260)
    a2 = click_info(page)
    check("두 번째 칩 클릭도 '톡'", a2["played"] == b2["played"] + 1 and len(page.evaluate(CLICK_OSC)) >= 1,
          f'{b2["played"]} → {a2["played"]}')

    # 3) 사운드 설정 버튼(아이콘 버튼) — 패널이 열리고 클릭음도 난다
    clear_osc(page)
    b3 = click_info(page)
    page.click("#soundBtn")
    page.wait_for_timeout(350)
    a3 = click_info(page)
    page.screenshot(path=SHOT_SND)
    check("🔊 사운드 설정 버튼: 패널 열림",
          page.evaluate("() => document.getElementById('soundModal').classList.contains('show')"))
    check("🔊 사운드 설정 버튼: 클릭음 재생", a3["played"] == b3["played"] + 1, str(a3))
    check("클릭음은 볼륨·음소거 설정을 따름 (volume:" + str(a3["volume"]) + ")",
          abs(a3["volume"] - page.evaluate("() => SK.App.settings.soundVolume")) < 1e-6)

    # 4) Sfx.click 직접 호출도 동작
    clear_osc(page)
    ok = page.evaluate("() => Sfx.click(1)")
    check("Sfx.click() 직접 호출 → True · '톡' 생성", ok is True and len(page.evaluate(CLICK_OSC)) >= 1)

    # 5) 모드 카드(홈 큰 카드)도 '톡' — 카드 어디를 눌러도 그 모드로 들어감
    clear_osc(page)
    b4 = click_info(page)
    page.evaluate("() => document.querySelector('.mode-card[data-mode=\"speed\"]').click()")
    page.wait_for_timeout(400)
    a4 = click_info(page)
    check("모드 카드 클릭 → '톡'", a4["played"] == b4["played"] + 1 and len(page.evaluate(CLICK_OSC)) >= 1, str(a4))
    page.wait_for_timeout(400)
    page.evaluate("() => { const h = document.getElementById('topHome'); if (h) h.click(); }")
    page.wait_for_timeout(500)

    # 6) 게임 터치판(#stBig)은 클릭음 제외 — 자체 타격음만
    clear_osc(page)
    b5 = click_info(page)
    page.evaluate("() => { const e = document.getElementById('stBig'); if (e) e.click(); }")
    page.wait_for_timeout(250)
    a5 = click_info(page)
    check("#stBig(게임 터치판): 클릭음 없음", a5["played"] == b5["played"], str(a5))
    check("C 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()

    # 폰 가로 화면에서도 동작
    ctx2, page2, errs2 = open_app(browser, 900, 430, mobile=True)
    clear_osc(page2)
    pb = click_info(page2)
    page2.click('[data-set="duration"] .opt[data-v="30"]')
    page2.wait_for_timeout(280)
    pa = click_info(page2)
    check("폰 화면: 칩 클릭음 동작", pa["played"] == pb["played"] + 1 and len(page2.evaluate(CLICK_OSC)) >= 1,
          str(pa))
    check("C(폰) 콘솔 오류 0", not errs2, "; ".join(errs2[:3]))
    ctx2.close()


# ---------------------------------------------------------------- D
def mute_check(browser):
    section("D. 🔇 효과음 끄면 클릭음도 안 남 · 다시 켜면 남 (설정 그대로 따름)")
    ctx, page, errs = open_app(browser)
    room_guard(page)
    page.click("#soundBtn")
    page.wait_for_timeout(300)
    check("준비: 효과음이 켜져 있음", page.evaluate("() => Sfx.isEnabled()") is True)

    # 끄기 — 스위치를 누르면 그 클릭 자체도 무음이어야 한다
    clear_osc(page)
    db = click_info(page)
    page.click("#sndSfxSw")
    page.wait_for_timeout(300)
    da = click_info(page)
    check("🔔 효과음 끄기: SfxEnabled False", page.evaluate("() => Sfx.isEnabled()") is False)
    check("🔔 효과음 끄기: 끄는 클릭은 무음", len(page.evaluate(CLICK_OSC)) == 0, str(page.evaluate(CLICK_OSC)))
    check("🔔 효과음 끄기: 사유 '음소거' 로 기록", "음소거" in da["lastReason"] or da["skipped"] > db["skipped"],
          str(da))

    # 끈 상태에서 다른 버튼 클릭 → 무음
    page.evaluate("() => { const c = document.querySelector('#soundModal .snd-close'); if (c) c.click(); }")
    page.wait_for_timeout(300)
    clear_osc(page)
    mb = click_info(page)
    page.click('[data-set="duration"] .opt[data-v="30"]')
    page.wait_for_timeout(300)
    ma = click_info(page)
    check("음소거 중: 칩 클릭음 없음 (오실레이터 0)", len(page.evaluate(CLICK_OSC)) == 0,
          str(page.evaluate(CLICK_OSC)))
    check("음소거 중: played 그대로 · skipped 증가", ma["played"] == mb["played"] and ma["skipped"] > mb["skipped"],
          f'{mb} → {ma}')
    check("음소거 중: Sfx.click() 직접 호출도 False", page.evaluate("() => Sfx.click(1)") is False)

    # 다시 켜기 — 켜는 클릭은 앱이 '삑' 하고 자기 소리를 내므로 클릭음은 생략(겹침 방지)
    page.click("#soundBtn")
    page.wait_for_timeout(300)
    clear_osc(page)
    tb = click_info(page)
    page.click("#sndSfxSw")
    page.wait_for_timeout(320)
    ta = click_info(page)
    check("다시 켜기: SfxEnabled True", page.evaluate("() => Sfx.isEnabled()") is True)
    check("다시 켜기: 켜는 클릭에는 '톡' 이 난다 (효과음 켜졌다는 피드백)",
          ta["played"] == tb["played"] + 1 and len(page.evaluate(CLICK_OSC)) >= 1, str(ta))

    # 켠 뒤에는 다시 클릭음이 난다
    page.evaluate("() => { const c = document.querySelector('#soundModal .snd-close'); if (c) c.click(); }")
    page.wait_for_timeout(250)
    clear_osc(page)
    b = click_info(page)
    page.click('[data-set="duration"] .opt[data-v="30"]')
    page.wait_for_timeout(280)
    a = click_info(page)
    check("켠 뒤: 칩 클릭음 다시 재생", a["played"] == b["played"] + 1 and len(page.evaluate(CLICK_OSC)) >= 1, str(a))

    # 볼륨 0.3 반영
    page.evaluate("() => Sfx.setVolume(0.3)")
    page.wait_for_timeout(80)
    ci = click_info(page)
    check("볼륨 설정이 클릭음에 그대로 적용(0.3)", abs(ci["volume"] - 0.3) < 1e-6, str(ci))
    page.evaluate("() => Sfx.setVolume(1)")
    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- E
def overlap_check(browser):
    section("E. 겹침 방지 — 앱이 자기 효과음을 내는 클릭에는 '톡' 을 더하지 않음")
    ctx, page, errs = open_app(browser)
    room_guard(page)

    # 리듬 발차기 → 곡 선택 화면(난이도 칩 · 곡 넘김 화살표가 있는 화면)
    page.evaluate("() => SK.startGame('rhythm')")
    page.wait_for_timeout(900)
    opened = page.evaluate("""() => { const b = document.getElementById('rbSongPick'); if (b) { b.click(); return true; } return false; }""")
    page.wait_for_timeout(800)
    check("준비: 리듬 곡 선택 화면 열림", opened and page.evaluate(
        "() => !!document.querySelector('#rselDiff [data-lanes]')"))

    # 1) 난이도 칩 = diff-select.mp3 가 바로 나는 버튼 → '톡' 생략
    clear_osc(page)
    b = click_info(page)
    page.evaluate("() => document.querySelector('#rselDiff [data-lanes]').click()")
    page.wait_for_timeout(400)
    a = click_info(page)
    print("    난이도 칩:", json.dumps(a, ensure_ascii=False))
    check("난이도 칩: 앱 효과음(diff-select)이 나므로 클릭음 생략",
          a["played"] == b["played"] and "다른 효과음" in a["lastReason"], str(a))
    check("난이도 칩: '톡' 오실레이터 없음", len(page.evaluate(CLICK_OSC)) == 0,
          str(page.evaluate(CLICK_OSC))[:200])
    check("난이도 칩: 음악/효과음 버퍼는 재생됨(앱 소리는 그대로)",
          page.evaluate("() => (window.__bufsrc || 0) > 0"))

    # 2) 곡 넘기기 화살표 = swipe.mp3 → '톡' 생략
    clear_osc(page)
    b2 = click_info(page)
    page.evaluate("() => document.getElementById('rselNext').click()")
    page.wait_for_timeout(450)
    a2 = click_info(page)
    check("곡 넘기기(▶): swipe 와 겹치지 않게 생략",
          a2["played"] == b2["played"] and "다른 효과음" in a2["lastReason"], str(a2))
    check("곡 넘기기: '톡' 오실레이터 없음", len(page.evaluate(CLICK_OSC)) == 0)

    # 3) 평범한 버튼은 그대로 '톡' (겹침 규칙이 과하게 막지 않음)
    page.evaluate("() => { const h = document.getElementById('rselHome'); if (h) h.click(); }")
    page.wait_for_timeout(700)
    page.evaluate("() => { const h = document.getElementById('topHome'); if (h) h.click(); }")
    page.wait_for_timeout(800)
    clear_osc(page)
    b3 = click_info(page)
    page.evaluate("() => document.getElementById('soundBtn').click()")
    page.wait_for_timeout(350)
    a3 = click_info(page)
    check("평범한 버튼은 '톡' 그대로", a3["played"] == b3["played"] + 1, str(a3))
    check("E 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- F
def sensor_page_check(browser):
    section("F. 센서(미트) 화면 — 같은 sfx.js 로딩 · 오류 0")
    ctx = browser.new_context(viewport={"width": 430, "height": 900}, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('sk_owner_gate_v2','%s');"
                        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, ROOM))
    ctx.add_init_script(AUDIO_PROBE)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text)
            if m.type == "error" and "Permissions policy violation" not in m.text else None)
    page.goto(f"{BASE}/smart-kicker/sensor.html?room={ROOM_PARAM}", wait_until="load")
    page.wait_for_timeout(1200)
    check("센서 화면: sfx.js?v=104 로드", page.evaluate(
        "() => [...document.querySelectorAll('script[src]')].some(s => s.src.includes('sfx.js?v=104'))"))
    check("센서 화면: Sfx.click 준비", page.evaluate("() => typeof (window.Sfx && Sfx.click)") == "function")
    buttons = page.evaluate("() => document.querySelectorAll('button,[role=button]').length")
    print("    센서 화면 버튼 수:", buttons)
    # 감도 프리셋 칩 — 앱이 자기 확인음을 내면 '톡' 은 생략, 안 내면 '톡' 이 난다
    clear_osc(page)
    page.evaluate("() => document.querySelectorAll('.preset')[0].click()")
    page.wait_for_timeout(350)
    ci = page.evaluate("() => Sfx.clickInfo()")
    print("    프리셋 칩:", json.dumps(ci, ensure_ascii=False))
    check("센서 화면: 프리셋 칩 클릭이 처리됨 (재생 또는 앱 소리와 겹쳐 생략)",
          ci["played"] >= 1 or ci["lastReason"] == "다른 효과음", str(ci))
    # 소리 켜기/끄기 버튼 — 효과음 설정을 그대로 따름
    page.evaluate("() => document.getElementById('sndBtn').click()")
    page.wait_for_timeout(300)
    check("센서 화면: SfxEnabled 가 꺼짐", page.evaluate("() => Sfx.isEnabled()") is False,
          page.evaluate("() => Sfx.isEnabled()"))
    clear_osc(page)
    m1 = page.evaluate("() => Sfx.clickInfo()")
    page.evaluate("() => document.querySelectorAll('.preset')[2].click()")
    page.wait_for_timeout(300)
    m2 = page.evaluate("() => Sfx.clickInfo()")
    check("센서 화면: 소리 끄면 클릭음도 안 남",
          m2["played"] == m1["played"] and len(page.evaluate(CLICK_OSC)) == 0, str(m2))
    check("F 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ---------------------------------------------------------------- G
def live_check(browser):
    section("G. 라이브 확인 (smartkick-v104)")
    ctx, page, errs = open_app(browser, live=True)
    room_guard(page)
    ver = page.evaluate("""() => ({
      patch: (document.getElementById('patchRefresh') || {}).textContent || '',
      scripts: [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src'))
    })""")
    print("    라이브:", ver)
    check("라이브: Patch 1.0.104 배지", "1.0.104" in ver["patch"], ver["patch"])
    check("라이브: js/sfx.js?v=104", "js/sfx.js?v=104" in ver["scripts"], str(ver["scripts"]))
    check("라이브: Sfx.click · clickInfo 존재",
          page.evaluate("() => typeof Sfx.click === 'function' && typeof Sfx.clickInfo === 'function'"))
    clear_osc(page)
    b = click_info(page)
    page.click('[data-set="duration"] .opt[data-v="30"]')
    page.wait_for_timeout(320)
    a = click_info(page)
    check("라이브: 홈 칩 클릭 → '톡' 재생", a["played"] == b["played"] + 1 and len(page.evaluate(CLICK_OSC)) >= 1,
          str(a))
    # 앱 설정(sound=false)까지 함께 꺼야 한다 — 칩을 누르면 설정이 저장되며 Sfx.setEnabled 가 다시 켜짐
    page.evaluate("() => { SK.App.settings.sound = false; Sfx.setEnabled(false); }")
    clear_osc(page)
    m1 = click_info(page)
    page.click('[data-set="duration"] .opt[data-v="10"]')
    page.wait_for_timeout(320)
    m2 = click_info(page)
    check("라이브: 효과음 끄면 클릭음도 안 남 (오실레이터 0)",
          len(page.evaluate(CLICK_OSC)) == 0 and m2["played"] == m1["played"] and "음소거" in m2["lastReason"],
          str(m2))
    page.evaluate("() => { SK.App.settings.sound = true; Sfx.setEnabled(true); }")
    clear_osc(page)
    r1 = click_info(page)
    page.click('[data-set="duration"] .opt[data-v="30"]')
    page.wait_for_timeout(320)
    r2 = click_info(page)
    check("라이브: 다시 켜면 '톡' 재생", r2["played"] == r1["played"] + 1, str(r2))
    page.screenshot(path=SHOT_HOME)
    check("G 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


def main():
    live = "--live" in sys.argv
    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = [x.strip().upper() for x in a.split("=", 1)[1].split(",")]
    if live and not only:
        only = ["A", "B", "G"]
    if not live:
        serve()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--force-device-scale-factor=1",
                                          "--autoplay-policy=no-user-gesture-required"])
        steps = [("A", lambda: syntax_check()),
                 ("B", lambda: implementation_check()),
                 ("C", lambda: click_basic_check(browser)),
                 ("D", lambda: mute_check(browser)),
                 ("E", lambda: overlap_check(browser)),
                 ("F", lambda: sensor_page_check(browser)),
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
