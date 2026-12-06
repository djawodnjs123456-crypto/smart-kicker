#!/usr/bin/env python3
"""SMART KICKER v83 — 📏 리듬 판정 바(히트바)를 판 바닥(LED 점수판 바로 위)으로 내리기
                   ＋ 🔊 곡 선택(앨범 표지) 화면에서 노래가 새는 버그 수정
------------------------------------------------
사용자 요청: "리듬 판정 바가 떠 있는데 바닥으로 내려줘" / "가끔씩 곡 선택하러 들어가면
앨범 표지 화면에서 음악이 나오는 경우가 있어"

A. 문법(esprima) · 버전(Patch 1.0.83 · ?v=83 · sw.js smartkick-v83)
B. 구현 확인 — .rc-hitbar / .pv-hitbar 가 bottom:var(--hitpad), JS 가 '히트바 실제 가운데'를 hitY 로,
   0.86/0.875 비율 제거 · RhythmAudio playTimer/warmTimer/playToken · rhythmSelectOpen 의 stop() ·
   곡 선택 진입 시 warm() 건너뛰기
C. 게임 규칙 단위 테스트 (tests/index.html)
D. 전광판(index.html) 데스크톱 — 히트바 바닥 간격 ≤ 16px · LED 와 겹침 없음 ·
   dt=0 노트 중심이 히트바 중심과 2px 이내(홍·청) · 실제 경기 프레임에서도 정렬 · 캡처
E. 전광판 폰(390×844) — 같은 정렬 · 가로 넘침 0 · JS 오류 0
F. 리듬메이커(rhythm-maker.html) — 바닥 간격 · dt=0 정렬 · 넘침 0 · 캡처
G. 🔊 곡 선택 화면 소리 새지 않기 — 예약 재생·워밍을 걸고 바로 곡 선택 화면을 열면
   600ms 뒤에도 #rhythmAudioEl 이 멈춰 있고 muted 도 풀려 있음 (양성 대조 포함)

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v83-hitbar-bottom.py
"""
import http.server
import json
import math
import os
import re
import socketserver
import struct
import threading
import wave

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8883
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v83-hitbar-play.png")
SHOT_MAKER = os.path.join(SHOTS, "smart-kicker-v83-hitbar-maker.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v83-hitbar-mobile.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
WAV_REL = "tmp/v83-tone.wav"
WAV_URL = f"{BASE}/smart-kicker/{WAV_REL}"

NOTES = [1500, 2300, 3100, 3900, 4700, 5500]
CHART = {"title": "v83 검증 비트", "bpm": 120, "durationMs": 6200, "notes": NOTES}

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 74 + "\n" + t + "\n" + "=" * 74)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WS, **kw)


class Srv(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_wav(path, seconds=12, rate=8000):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    frames = bytearray()
    for i in range(rate * seconds):
        frames += struct.pack('<h', int(4000 * math.sin(2 * math.pi * 440 * i / rate)))
    with wave.open(path, 'w') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))
    return path


def serve():
    srv = Srv(("127.0.0.1", PORT), QuietHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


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
    for f in ("js/core.js", "js/sfx.js", "js/sensor-core.js", "js/owner-gate.js", "sw.js",
              "tests/test-game-logic.js"):
        try:
            esprima.parseScript(read(f))
            check(f"{f} 문법 통과", True)
        except Exception as e:
            check(f"{f} 문법 통과", False, str(e))

    sw, idx, sen, mk = read("sw.js"), read("index.html"), read("sensor.html"), read("rhythm-maker.html")
    check("sw.js CACHE = smartkick-v83", "'smartkick-v83'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=83", all(f"./js/{n}.js?v=83" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.83", "Patch 1.0.83" in idx)
    check("index.html js ?v=83", all(f"js/{n}.js?v=83" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.83", "Patch 1.0.83" in sen)
    check("sensor.html js ?v=83", "js/core.js?v=83" in sen and "js/sensor-core.js?v=83" in sen)
    check("rhythm-maker.html owner-gate ?v=83", "js/owner-gate.js?v=83" in mk)
    check("v82 표기 남음 없음", not any("?v=82" in t or "Patch 1.0.82" in t or "smartkick-v82" in t
                                        for t in (idx, sen, mk, sw)))


def implementation_check():
    section("B. 구현 확인 — 히트바 바닥 정렬 · 예약 재생 타이머")
    idx, mk = read("index.html"), read("rhythm-maker.html")

    # ---- 히트바 위치
    m = re.search(r"\.rc-hitbar\{(.*?)\}", idx, re.S)
    css = m.group(1) if m else ""
    check("index.html .rc-hitbar 가 bottom 으로 붙음", "--hitpad:8px" in css and "bottom:var(--hitpad)" in css, css[:180])
    check("index.html .rc-hitbar 에 top:% 비율 없음", "top:calc(" not in css, css[:180])
    m = re.search(r"\.pv-hitbar\{[^}]*\}", mk, re.S)
    cssm = m.group(0) if m else ""
    check("rhythm-maker .pv-hitbar 가 bottom 으로 붙음", "--hitpad:8px" in cssm and "bottom:var(--hitpad)" in cssm, cssm[:200])
    check("rhythm-maker .pv-hitbar 에 top:% 비율 없음", "top:calc(" not in cssm, cssm[:200])
    check("판(road) 은 overflow:hidden 으로 LED 경계에서 잘림",
          "overflow:hidden" in re.search(r"\.rc-road\{(.*?)\}", idx, re.S).group(1)
          and "overflow:hidden" in re.search(r"\.pv-road\{(.*?)\}", mk, re.S).group(1))

    # ---- JS hitY
    check("index.html hitY = 히트바 실제 가운데",
          "barEl.offsetTop + barEl.offsetHeight * 0.5" in idx and "var barEl = $('#rhythmHitbar' + sfx);" in idx)
    check("rhythm-maker hitY = 히트바 실제 가운데",
          "barEl.offsetTop + barEl.offsetHeight * 0.5" in mk and "var barEl = pvEl('pvHitbar');" in mk)
    check("히트바 높이 비율(0.86 · 0.875) 계산 남음 없음",
          "h * 0.86" not in idx and "h * 0.875" not in mk)
    check("낙하 속도(2.0초)·판정 폭은 그대로", "rhythmApproachMs(run)" in idx and "hitY / rhythmApproachMs(run)" in idx
          and "hitY / PV.approachMs" in mk)

    # ---- 소리 새지 않기
    block = idx.split("var RhythmAudio = (function () {")[1][:1200]
    check("RhythmAudio playTimer·warmTimer·playToken", "var playTimer = 0, warmTimer = 0, playToken = 0;" in block, block[:200])
    m = re.search(r"function stop\(\) \{(.*?)\n    \}", idx, re.S)
    stopb = m.group(1) if m else ""
    check("stop() 이 playToken 을 올리고 두 타이머를 취소",
          "playToken++" in stopb and "clearTimeout(playTimer)" in stopb and "clearTimeout(warmTimer)" in stopb, stopb[:260])
    check("stop() 이 muted 도 풀어 둠(다음 곡이 무음이 되지 않게)", "a.muted = false" in stopb, stopb[:260])
    m = re.search(r"function playFile\(url, delaySec, seekSec\) \{(.*?)\n    \}\n    function stop", idx, re.S)
    pfb = m.group(1) if m else ""
    check("playFile 이 새 토큰을 잡고 예약을 취소", "var token = ++playToken;" in pfb and "clearTimeout(playTimer)" in pfb, pfb[:200])
    check("늦게 울린 예약 재생은 스스로 물러남", "if (token !== playToken) return;" in pfb, pfb[:260])
    check("play() 프라미스가 늦게 풀려도 멈춘 상태면 pause", "if (token !== playToken) { try { a.pause(); a.currentTime = 0; } catch (e) {} }" in pfb,
          pfb[-400:])
    check("playDemo 도 토큰을 올려 예약 재생을 무효화", "function playDemo(chart, delaySec, seekSec) {" in idx
          and "playToken++;" in idx.split("function playDemo(chart, delaySec, seekSec) {")[1][:200])
    m = re.search(r"function warm\(url\) \{(.*?)\n    \}\n    return \{", idx, re.S)
    wb = m.group(1) if m else ""
    check("warm 이 새 토큰·warmTimer 정리", "var token = ++playToken;" in wb and "clearTimeout(warmTimer)" in wb, wb[:200])
    check("warm 콜백이 토큰을 확인", "if (token !== playToken)" in wb, wb[:300])
    m = re.search(r"function rhythmSelectOpen\(run\) \{(.*?)\n  \}", idx, re.S)
    sb = m.group(1) if m else ""
    check("rhythmSelectOpen 이 항상 RhythmAudio.stop()", "RhythmAudio.stop()" in sb, sb[:200])
    check("곡 선택 화면으로 들어갈 때 warm() 을 건너뜀", "if (!run.rhythmSelect) {" in idx)
    check("showHome·모드 전환도 stop()", idx.count("RhythmAudio.stop()") >= 5, str(idx.count("RhythmAudio.stop()")))
    check("검증용 오디오 훅(SK.rhythm.audio.debug)", "audio: {\n        play: function (url, delayMs)" in idx)


def open_page(browser, w=1366, h=768, mobile=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"{BASE}/smart-kicker/index.html", wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=20000)
    return ctx, page, errs


def open_maker(browser, w=1366, h=768, mobile=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
    ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"{BASE}/smart-kicker/rhythm-maker.html", wait_until="load")
    page.wait_for_function("() => !!window.RM", timeout=20000)
    return ctx, page, errs


def start_chart_run(page, extra=None):
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(150)
    opts = {"chart": CHART, "lanes": 2, "sync": 0, "immediate": True, "select": False, "rhythmSolo": False}
    if extra:
        opts.update(extra)
    page.evaluate("(opts) => { SK.rhythm.start(opts); }", opts)
    page.wait_for_function("() => window.SK.App.run && window.SK.App.run.phase === 'running'", timeout=15000)
    return page.evaluate("() => ({ startAt: SK.App.run.startAt, notes: SK.rhythm.chart().notes,"
                         " perfectMs: SK.rhythm.state().perfectMs, goodMs: SK.rhythm.state().goodMs })")


def geometry(page, song_ms):
    """frameAt(song_ms) — 그 곡 시각에서 한 번 그리고 히트바·노트·LED 위치를 잽니다."""
    return page.evaluate("(ms) => SK.rhythm.frameAt(ms)", song_ms)


def report_geom(tag, g, expect_note):
    for team in ("red", "blue"):
        d = g.get(team)
        if not d:
            check(f"{tag} {team} 캐비닛 있음", False, "없음")
            continue
        print(f"   · {tag} {team}: 바닥간격={d['barGap']:.1f}px · LED간격={d['ledGap']} · "
              f"노트오차={(d['best'] or {}).get('dy')} · hitY={d['hitY']:.1f}")
        check(f"{tag} {team} 히트바 바닥 간격 ≤ 16px", 0 <= d["barGap"] <= 16, f"{d['barGap']:.1f}")
        check(f"{tag} {team} 히트바가 LED 점수판 위(겹침 없음)",
              d["ledTop"] is not None and d["ledGap"] >= 0, f"ledGap={d['ledGap']}")
        check(f"{tag} {team} 히트바가 판 안에 있음", d["barTop"] >= d["roadTop"] - 0.5, f"{d['barTop']} vs {d['roadTop']}")
        b = d["best"] or {}
        check(f"{tag} {team} dt=0 노트({expect_note}번) 중심이 히트바 중심과 2px 이내",
              b.get("index") == expect_note and (b.get("dy") or 99) <= 2,
              json.dumps(b, ensure_ascii=False))
        check(f"{tag} {team} dt=0 노트가 판을 벗어나지 않음",
              b.get("centerY") is not None and d["roadTop"] <= b["centerY"] <= d["roadBottom"],
              f"{b.get('centerY')} / {d['roadTop']}~{d['roadBottom']}")


def main():
    serve()
    make_wav(os.path.join(ROOT, WAV_REL))
    syntax_check()
    implementation_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("C. 게임 규칙 단위 테스트 (tests/index.html)")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        terrs = []
        tp.on("pageerror", lambda e: terrs.append(str(e)))
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=60000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:600])
        check("단위 테스트 800개 이상", summ and summ["total"] >= 800, str(summ and summ["total"]))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        # ---------------------------------------------------------- D. 전광판 데스크톱
        section("D. 전광판(index.html) 데스크톱 — 히트바 바닥 정렬")
        ctx, page, errs = open_page(browser)
        st = start_chart_run(page)
        print("   · 시작: " + json.dumps(st, ensure_ascii=False))
        check("검증 차트 노트 = " + str(NOTES), st["notes"][:6] == NOTES, str(st["notes"]))

        g0 = geometry(page, NOTES[1])
        report_geom("데스크톱", g0, 1)

        # 히트바가 판 '중간'에 떠 있지 않은지 — 위쪽 여백이 판 높이의 80% 이상이어야 함
        d = g0["red"]
        check("히트바가 판 아래쪽에 있음(위 여백 ≥ 판 높이 80%)",
              (d["barTop"] - d["roadTop"]) >= d["roadH"] * 0.80,
              f"{d['barTop'] - d['roadTop']:.1f} / {d['roadH']}")

        # 실제 경기 프레임에서도 노트가 히트바에 닿는 순간이 있는가 (rAF 기준)
        start_chart_run(page)
        page.wait_for_function("() => SK.rhythm.state().songMs > 1200", timeout=8000)
        page.wait_for_function("""() => {
          const bar = document.querySelector('#rhythmHitbarRed').getBoundingClientRect();
          const kids = document.querySelectorAll('#rhythmNotesRed .rc-note');
          for (const el of kids) {
            if (el.style.display === 'none') continue;
            const r = el.getBoundingClientRect();
            if (Math.abs((r.top + r.height / 2) - (bar.top + bar.height / 2)) < 8) return true;
          }
          return false;
        }""", timeout=8000)
        live = page.evaluate("""() => {
          const bar = document.querySelector('#rhythmHitbarRed').getBoundingClientRect();
          const kids = Array.prototype.slice.call(document.querySelectorAll('#rhythmNotesRed .rc-note'));
          let best = 99;
          kids.forEach((el) => {
            if (el.style.display === 'none') return;
            const r = el.getBoundingClientRect();
            best = Math.min(best, Math.abs((r.top + r.height / 2) - (bar.top + bar.height / 2)));
          });
          return { best: best, songMs: SK.rhythm.state().songMs,
                   barBottom: bar.bottom, roadBottom: document.querySelector('#rhythmRoadRed').getBoundingClientRect().bottom,
                   ledTop: document.querySelector('#rhythmLedRed').getBoundingClientRect().top };
        }""")
        print("   · 실제 프레임: " + json.dumps(live, ensure_ascii=False))
        check("실제 경기 프레임에서 노트가 히트바 중심에 8px 이내로 닿음", live["best"] <= 8, str(live["best"]))
        check("실제 프레임에서도 히트바가 LED 위", live["ledTop"] - live["barBottom"] >= 0,
              f"{live['ledTop'] - live['barBottom']:.1f}")
        page.screenshot(path=SHOT_PLAY)
        check("경기 화면 캡처 저장", os.path.exists(SHOT_PLAY), SHOT_PLAY)

        ov = page.evaluate("""() => ({
          doc: document.documentElement.scrollWidth - innerWidth,
          body: document.body.scrollWidth - innerWidth,
          noteBelow: (function () {
            const road = document.querySelector('#rhythmRoadRed').getBoundingClientRect();
            const kids = document.querySelectorAll('#rhythmRoadRed .rc-note');
            let bad = 0;
            for (const el of kids) {
              if (el.style.display === 'none') continue;
              const r = el.getBoundingClientRect();
              if (r.top > road.bottom + 1) bad++;      /* 판 밖으로 삐져나온 노트 */
            }
            return bad;
          })()
        })""")
        print("   · 넘침: " + json.dumps(ov))
        check("경기 화면 가로 넘침 0", ov["doc"] <= 0 and ov["body"] <= 0, json.dumps(ov))
        check("초록 판 밖으로 삐져나온 노트 0(overflow 로 잘림)", ov["noteBelow"] == 0, str(ov["noteBelow"]))
        check("D JS 오류 0건", not errs, "; ".join(errs[:3]))
        ctx.close()

        # ---------------------------------------------------------- E. 폰
        section("E. 전광판 폰(390×844) — 바닥 정렬 · 넘침")
        mctx, mp, merrs = open_page(browser, 390, 844, mobile=True)
        mst = start_chart_run(mp)
        print("   · 시작: " + json.dumps({k: mst[k] for k in ("startAt",)}, ensure_ascii=False))
        gm = geometry(mp, NOTES[1])
        report_geom("폰", gm, 1)
        mo = mp.evaluate("""() => ({
          doc: document.documentElement.scrollWidth - innerWidth,
          body: document.body.scrollWidth - innerWidth,
          cabW: document.querySelector('#rhythmCabRed').getBoundingClientRect().width,
          barW: document.querySelector('#rhythmHitbarRed').getBoundingClientRect().width
        })""")
        print("   · 폰: " + json.dumps(mo))
        check("폰 가로 넘침 0", mo["doc"] <= 0 and mo["body"] <= 0, json.dumps(mo))
        check("폰에서도 히트바가 캐비닛 안", mo["barW"] <= mo["cabW"], json.dumps(mo))
        mp.screenshot(path=SHOT_MOBILE)
        check("폰 캡처 저장", os.path.exists(SHOT_MOBILE), SHOT_MOBILE)
        check("E JS 오류 0건", not merrs, "; ".join(merrs[:3]))
        mctx.close()

        # ---------------------------------------------------------- F. 리듬메이커
        section("F. 리듬메이커(rhythm-maker.html) — 히트바 바닥 정렬")
        kctx, mk, kerrs = open_maker(browser)
        mk.set_input_files("#audioFile", os.path.join(ROOT, WAV_REL))
        mk.wait_for_function("() => RM.durationMs() >= 11000", timeout=15000)
        mk.evaluate("() => { RM.reset(); RM.addNote(1500); RM.addNote(2300); }")
        opened = mk.evaluate("() => RM.pv.open('test')")
        check("리듬메이커 게임 화면 열림", opened is True, str(opened))
        mk.wait_for_timeout(250)
        kg = mk.evaluate("""() => {
          RM.pv.frame(1500);
          const road = document.querySelector('#pvRoad').getBoundingClientRect();
          const bar = document.querySelector('#pvHitbar').getBoundingClientRect();
          const kids = Array.prototype.slice.call(document.querySelectorAll('#pvNotes .pv-note'))
            .filter((el) => el.style.display !== 'none');
          let best = null;
          kids.forEach((el, i) => {
            const r = el.getBoundingClientRect();
            const cy = r.top + r.height / 2;
            const dy = Math.abs(cy - (bar.top + bar.height / 2));
            if (!best || dy < best.dy) best = { index: i, dy: dy, centerY: cy, h: r.height };
          });
          return { roadTop: road.top, roadBottom: road.bottom, roadH: road.height,
                   barTop: bar.top, barBottom: bar.bottom, barCenterY: bar.top + bar.height / 2,
                   barH: bar.height, barGap: road.bottom - bar.bottom, best: best,
                   hitY: (function () { const b = document.querySelector('#pvHitbar'); return b.offsetTop + b.offsetHeight / 2; })() };
        }""")
        print("   · 리듬메이커: " + json.dumps(kg, ensure_ascii=False))
        check("리듬메이커 히트바 바닥 간격 ≤ 16px", 0 <= kg["barGap"] <= 16, f"{kg['barGap']:.1f}")
        check("리듬메이커 히트바가 판 아래쪽(위 여백 ≥ 판 높이 80%)",
              (kg["barTop"] - kg["roadTop"]) >= kg["roadH"] * 0.80,
              f"{kg['barTop'] - kg['roadTop']:.1f} / {kg['roadH']}")
        check("리듬메이커 dt=0 노트 중심이 히트바 중심과 2px 이내",
              (kg["best"] or {}).get("dy") is not None and kg["best"]["dy"] <= 2, json.dumps(kg["best"]))
        check("리듬메이커 dt=0 노트가 판 안", kg["best"] and kg["roadTop"] <= kg["best"]["centerY"] <= kg["roadBottom"],
              json.dumps(kg["best"]))
        mk.screenshot(path=SHOT_MAKER)
        check("리듬메이커 캡처 저장", os.path.exists(SHOT_MAKER), SHOT_MAKER)
        ovm = mk.evaluate("""() => ({ doc: document.documentElement.scrollWidth - innerWidth,
                                     body: document.body.scrollWidth - innerWidth })""")
        check("리듬메이커 가로 넘침 0", ovm["doc"] <= 0 and ovm["body"] <= 0, json.dumps(ovm))
        check("F JS 오류 0건", not kerrs, "; ".join(kerrs[:3]))
        mk.evaluate("() => { try { RM.pv.close(); } catch (e) {} }")
        kctx.close()

        # ---------------------------------------------------------- G. 곡 선택 화면 소리
        section("G. 💿 곡 선택(앨범 표지) 화면에서 노래가 새지 않는가")
        actx, ap, aerrs = open_page(browser)
        start_chart_run(ap)

        # 양성 대조 — 예약 재생이 이 환경에서 '정말' 울리는지 먼저 확인
        pos = ap.evaluate("""(url) => {
          SK.rhythm.audio.stop();
          SK.rhythm.audio.play(url, 250);
          return SK.rhythm.audio.debug();
        }""", WAV_URL)
        ap.wait_for_timeout(700)
        pos2 = ap.evaluate("() => SK.rhythm.audio.el()")
        print("   · 양성 대조: " + json.dumps({"after_schedule": pos, "after_700ms": pos2}, ensure_ascii=False))
        check("양성 대조 — 예약한 재생은 실제로 시작됨(멈추지 않으면)", pos2["paused"] is False, json.dumps(pos2))
        ap.evaluate("() => SK.rhythm.audio.stop()")
        ap.wait_for_timeout(100)

        # ① 예약 재생(0.45초 뒤)을 걸고 바로 곡 선택 화면 열기
        r1 = ap.evaluate("""(url) => {
          SK.rhythm.audio.stop();
          const sched = SK.rhythm.audio.play(url, 450);
          SK.rhythm.select.open();                 /* = openRhythmSelect() */
          return { sched: sched, after: SK.rhythm.audio.debug(),
                   selecting: SK.rhythm.select.showing() };
        }""", WAV_URL)
        print("   · ① 예약+곡선택: " + json.dumps(r1, ensure_ascii=False))
        check("곡 선택 화면이 열림", r1["selecting"] is True, str(r1["selecting"]))
        check("예약 재생 타이머가 취소됨", r1["after"]["playTimer"] is False, json.dumps(r1["after"]))
        ap.wait_for_timeout(700)
        r1b = ap.evaluate("() => ({ el: SK.rhythm.audio.el(), dbg: SK.rhythm.audio.debug(),"
                          " selecting: SK.rhythm.select.showing() })")
        print("   · ① 700ms 뒤: " + json.dumps(r1b, ensure_ascii=False))
        check("① 600ms 가 지나도 곡 선택 화면에서 노래가 멈춰 있음", r1b["el"]["paused"] is True, json.dumps(r1b["el"]))
        check("① 노래가 처음(0초)에 그대로", r1b["el"]["currentTime"] <= 0.05, str(r1b["el"]["currentTime"]))
        check("① 곡 선택 화면 유지", r1b["selecting"] is True, str(r1b["selecting"]))

        # ② 워밍(muted 재생 → 500ms 뒤 muted 풀기)을 걸고 바로 곡 선택 화면 열기
        r2 = ap.evaluate("""(url) => {
          SK.rhythm.audio.stop();
          const w = SK.rhythm.audio.warm(url);
          SK.rhythm.select.open();
          return { warm: w, after: SK.rhythm.audio.debug() };
        }""", WAV_URL)
        print("   · ② 워밍+곡선택: " + json.dumps(r2, ensure_ascii=False))
        check("워밍 타이머가 취소됨", r2["after"]["warmTimer"] is False, json.dumps(r2["after"]))
        ap.wait_for_timeout(700)
        r2b = ap.evaluate("() => ({ el: SK.rhythm.audio.el(), dbg: SK.rhythm.audio.debug() })")
        print("   · ② 700ms 뒤: " + json.dumps(r2b, ensure_ascii=False))
        check("② 워밍 뒤에도 노래가 멈춰 있음", r2b["el"]["paused"] is True, json.dumps(r2b["el"]))
        check("② muted 가 풀려 있음(다음 곡이 무음이 되지 않게)", r2b["el"]["muted"] is False, json.dumps(r2b["el"]))
        check("② 대기 중인 예약도 없음", r2b["dbg"]["playTimer"] is False and r2b["dbg"]["warmTimer"] is False,
              json.dumps(r2b["dbg"]))

        # ③ 사용자가 겪은 경로 — 내 노래를 골라 둔 상태로 리듬 모드에 들어가면 곡 선택 화면
        r3 = ap.evaluate("""(url) => {
          SK.rhythm.audio.stop();
          SK.App.customRhythm = { url: url, chart: { title: 'v83 내 노래', bpm: 120,
            durationMs: 6000, notes: [1000, 2000, 3000] } };
          SK.App.settings.rhythmTrack = 'custom';
          SK.startGame('rhythm', {});            /* = 홈에서 🎵 리듬 발차기 카드 */
          return { selecting: SK.rhythm.select.showing(), track: SK.App.settings.rhythmTrack,
                   after: SK.rhythm.audio.debug() };
        }""", WAV_URL)
        print("   · ③ 리듬 모드 진입: " + json.dumps(r3, ensure_ascii=False))
        check("리듬 모드에 들어가면 곡 선택 화면", r3["selecting"] is True, str(r3["selecting"]))
        ap.wait_for_timeout(700)
        r3b = ap.evaluate("() => ({ el: SK.rhythm.audio.el(), dbg: SK.rhythm.audio.debug(),"
                          " selecting: SK.rhythm.select.showing() })")
        print("   · ③ 700ms 뒤: " + json.dumps(r3b, ensure_ascii=False))
        check("③ 곡 선택 화면에서 노래가 나오지 않음", r3b["el"]["paused"] is True, json.dumps(r3b["el"]))
        check("③ 예약·워밍 타이머 모두 없음", r3b["dbg"]["playTimer"] is False and r3b["dbg"]["warmTimer"] is False,
              json.dumps(r3b["dbg"]))

        # ④ 곡 선택에서 ▶ 게임 시작을 누르면 그때는 노래가 나와야 함(과잉 차단 아님)
        r4 = ap.evaluate("() => { SK.rhythm.select.pick('custom'); SK.rhythm.select.start(); return true; }")
        ap.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=15000)
        ap.wait_for_timeout(900)
        r4b = ap.evaluate("""() => ({ el: (function () { const a = document.getElementById('rhythmAudioEl');
                                     return { paused: !!a.paused, muted: !!a.muted, currentTime: Number(a.currentTime) || 0 }; })(),
                                    selecting: SK.rhythm.select.showing(), phase: SK.App.run.phase })""")
        print("   · ④ 게임 시작 뒤: " + json.dumps(r4b, ensure_ascii=False))
        check("④ ▶ 게임 시작을 누르면 노래가 정상 재생", r4b["el"]["paused"] is False and r4b["el"]["currentTime"] > 0,
              json.dumps(r4b["el"]))
        check("④ 재생 중 muted 아님", r4b["el"]["muted"] is False, json.dumps(r4b["el"]))
        check("④ 곡 선택 화면은 닫힘", r4b["selecting"] is False, str(r4b["selecting"]))

        # ⑤ 홈으로 나가면 멈춤
        r5 = ap.evaluate("""() => { SK.stopGame(); return SK.rhythm.audio.el(); }""")
        ap.wait_for_timeout(300)
        r5b = ap.evaluate("() => SK.rhythm.audio.el()")
        print("   · ⑤ 홈으로: " + json.dumps(r5b, ensure_ascii=False))
        check("⑤ 홈으로 나가면 노래가 멈춤", r5b["paused"] is True and r5b["currentTime"] <= 0.05, json.dumps(r5b))
        ov = ap.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        check("⑤ 경기 화면 가로 넘침 0", ov <= 0, str(ov))
        check("G JS 오류 0건", not aerrs, "; ".join(aerrs[:3]))
        actx.close()

        browser.close()

    section("결과")
    passed = sum(1 for _, okc, _ in results if okc)
    failed = [n for n, okc, _ in results if not okc]
    print(f"  총 {len(results)}개 · 통과 {passed} · 실패 {len(failed)}")
    for n in failed:
        print("   ✗ " + n)
    print("\n  캡처: " + ", ".join(p for p in (SHOT_PLAY, SHOT_MAKER, SHOT_MOBILE) if os.path.exists(p)))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
