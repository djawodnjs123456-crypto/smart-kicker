#!/usr/bin/env python3
"""SMART KICKER v74 — 🦶 리듬 노트 오른발(오른쪽 줄) 먼저 — 오른→왼→오른→왼 검증
------------------------------------------------
1) 문법(esprima) · 버전(Patch 1.0.74 · ?v=74) · sw.js(smartkick-v74)
2) 게임 규칙 단위 테스트 (tests/index.html — 줄 배치 오른쪽부터 검사 포함)
3) 리듬 발차기 2인 — 1번 노트는 오른쪽 줄(left 56% · 중심 75%), 2번 노트는 왼쪽 줄(left 6% · 중심 25%),
   두 캐비닛 모두 · 6개 노트가 오른→왼 번갈아 · 노트가 판 안에
4) 첫 노트(오른쪽)를 차면 PERFECT + 빔·페달이 오른쪽 줄 / 두 번째(왼쪽)는 왼쪽 줄
5) 1인 단독 — 1번 노트 오른쪽 줄 · 2번 노트 왼쪽 줄
6) 가이드 녹음기 🎮 게임 화면 미리보기 — 1번 노트 56%(오른쪽) · 2번 노트 6%(왼쪽) ·
   RM.pv.lane(0)=1 · 오른쪽 줄 타격이 1번 노트 PERFECT · 왼쪽 줄 타격은 2번 노트 PERFECT
7) 캡처(downloads/smart-kicker-v74-right-first.png) · JS 오류 0건 · 테스트 방 정리

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v74-right-first.py
"""
import http.server
import json
import math
import os
import re
import socketserver
import struct
import sys
import threading
import wave

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8874
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9874"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v74-right-first.png")
SHOT_HIT = os.path.join(SHOTS, "smart-kicker-v74-right-first-hit.png")
SHOT_MAKER = os.path.join(SHOTS, "smart-kicker-v74-right-first-maker.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
WAV = os.path.join(WS, "tmp", "v74-right-first.wav")
NOTES = [1000, 2000, 3000, 4000, 5000]
CHART_NOTES = [4000, 5000, 6000, 7000, 8000, 9000, 10000]
LAYOUT_NOTES = [8000, 9000, 10000, 11000, 12000, 13000, 14000]

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 72 + "\n" + t + "\n" + "=" * 72)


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


def make_wav(path, seconds=6.0, rate=22050):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    n = int(seconds * rate)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = bytearray()
        for i in range(n):
            v = int(6000 * math.sin(2 * math.pi * 220 * i / rate))
            frames += struct.pack("<h", v)
        w.writeframes(bytes(frames))
    return path


def syntax_check():
    section("1. 문법 · 버전 · 서비스워커")
    try:
        import esprima
    except ImportError:
        check("esprima 사용 가능", False, "pip install esprima")
        return
    for name in ("index.html", "sensor.html", "rhythm-maker.html"):
        html = open(os.path.join(ROOT, name), encoding="utf-8").read()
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
            esprima.parseScript(open(os.path.join(ROOT, f), encoding="utf-8").read())
            check(f"{f} 문법 통과", True)
        except Exception as e:
            check(f"{f} 문법 통과", False, str(e))

    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    check("sw.js CACHE = smartkick-v74", "'smartkick-v74'" in sw, sw.splitlines()[4])
    check("sw.js 에 rhythm-maker.html 포함", "./rhythm-maker.html" in sw)
    check("sw.js js ?v=74", all(f"./js/{n}.js?v=74" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    check("index.html Patch 1.0.74", "Patch 1.0.74" in idx)
    check("index.html js ?v=74", "js/core.js?v=74" in idx)
    check("sensor.html Patch 1.0.74", "Patch 1.0.74" in sen)
    check("sensor.html js ?v=74", "js/core.js?v=74" in sen)
    check("rhythm-maker.html owner-gate ?v=74", "js/owner-gate.js?v=74" in mk)
    check("v73 표기 남음 없음", not any("?v=73" in t or "Patch 1.0.73" in t or "smartkick-v73" in t
                                         for t in (idx, sen, mk, sw)))
    core = open(os.path.join(ROOT, "js", "core.js"), encoding="utf-8").read()
    check("core.js 2줄 무늬 = [1, 0] (오른쪽 먼저)", "2: [1, 0]" in core, "RHYTHM_LANE_PATTERN")
    m = re.search(r"function pvLane\(i\)\s*\{([^}]*)\}", mk)
    check("rhythm-maker pvLane = (lanes-1) - (i % lanes)", bool(m) and "(PV.lanes - 1)" in m.group(1),
          m.group(1).strip() if m else "not found")


MAIN = r"""
() => {
  const run = SK.App.run;
  if (!run || run.mode !== 'rhythm') return null;
  return { phase: run.phase, solo: !!run.rhythmSolo, lanes: SK.rhythm.state().lanes,
           notes: SK.rhythm.chart().notes.length, patch: (document.querySelector('#patchRefresh') || {}).textContent };
}
"""

LAYOUT = r"""
() => {
  const out = {};
  ['red', 'blue'].forEach(team => {
    const lay = SK.rhythm.notesLayout(team);
    out[team] = lay ? {
      lanes: lay.lanes, pads: lay.pads, dividers: lay.dividers, roadW: lay.roadW,
      notes: lay.notes.slice(0, 6).map(n => ({ lane: n.lane, wPct: n.wPct, leftPct: n.leftPct,
                                              cxPct: n.cxPct, h: n.h, shown: n.shown }))
    } : null;
  });
  const road = document.querySelector('#rhythmRoadRed');
  out.road = road ? { x: Math.round(road.getBoundingClientRect().x), w: Math.round(road.getBoundingClientRect().width) } : null;
  return out;
}
"""

HIT_PROBE = r"""
() => new Promise(resolve => {
  const run = SK.App.run, ch = SK.rhythm.chart();
  const C = window.GameCore;
  const song = SK.now() - run.startAt;
  const idx = ch.notes.findIndex(n => n > song + 400);
  if (idx < 0) { resolve(null); return; }
  const before = SK.rhythm.judge('red');
  setTimeout(() => {
    document.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', code: 'Space', bubbles: true }));
    setTimeout(() => {
      const after = SK.rhythm.judge('red');
      resolve({ idx, note: ch.notes[idx], lane: C.rhythmLaneAt(idx, 2),
                perfect: after.perfect - before.perfect, miss: after.miss - before.miss,
                beamLeft: document.querySelector('#rhythmBeamRed').style.left,
                padsOn: [...document.querySelectorAll('#rhythmHitbarRed i')].map(x => x.classList.contains('on')) });
    }, 140);
  }, Math.max(0, run.startAt + ch.notes[idx] - SK.now()));
})
"""


def lane_positions(lay):
    return [round(n["leftPct"], 1) for n in lay["notes"]]


def main():
    serve()
    make_wav(WAV)
    syntax_check()

    errs = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("2. 게임 규칙 단위 테스트 (줄 배치 오른쪽부터 포함)")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        terrs = []
        tp.on("pageerror", lambda e: terrs.append(str(e)))
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=60000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 700개 이상", summ and summ["total"] >= 700, str(summ and summ["total"]))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        # ---------------------------------------------------------- 2인 대결
        section("3. 리듬 발차기 2인 — 1번 노트는 오른쪽 줄 · 2번 노트는 왼쪽 줄")
        ctx = browser.new_context(viewport={"width": 1600, "height": 900}, reduced_motion="no-preference")
        ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        page.wait_for_function("() => window.SK && SK.App", timeout=20000)
        page.wait_for_timeout(400)
        check("Patch 배지 1.0.74", "1.0.74" in (page.evaluate("() => document.querySelector('#patchRefresh').textContent") or ""))

        page.evaluate("() => { try { SK.rhythm.sync(0); } catch (e) {} }")
        page.evaluate(f"""() => SK.rhythm.startVersus({{ immediate: true, chart: {{
          title: '오른발 먼저 시험', track: 'custom', bpm: 120, durationMs: 18000, offsetMs: 0,
          notes: {json.dumps(LAYOUT_NOTES)}, demo: true }} }})""")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=14000)
        # 1·2번 노트가 함께 보이는 순간(첫 박 8초의 2초 전 + 두 번째 박이 7초 전)까지 기다린 뒤 멈춥니다
        page.wait_for_function("() => SK.rhythm.songMs() >= 7050", timeout=14000)
        page.evaluate("() => { try { SK.rhythm.pause(); } catch (e) {} }")
        page.wait_for_timeout(150)
        st = page.evaluate(MAIN)
        print("   · 상태: " + json.dumps(st, ensure_ascii=False))
        check("2인: 화면 2줄 그대로", st["lanes"] == 2, str(st["lanes"]))
        check("2인: 노트 7개", st["notes"] == 7, str(st["notes"]))
        check("2인: 청 캐비닛도 표시", page.evaluate("() => getComputedStyle(document.querySelector('#rhythmCabBlue')).display !== 'none'"))

        lay = page.evaluate(LAYOUT)
        for team in ("red", "blue"):
            L = lay[team]
            print(f"   · {team}: " + json.dumps(L, ensure_ascii=False))
            notes = L["notes"]
            check(f"2인 {team}: 1번 노트 = 오른쪽 줄(1) · left 56%", notes[0]["lane"] == 1 and abs(notes[0]["leftPct"] - 56) < 0.6,
                  json.dumps(notes[0]))
            check(f"2인 {team}: 2번 노트 = 왼쪽 줄(0) · left 6%", notes[1]["lane"] == 0 and abs(notes[1]["leftPct"] - 6) < 0.6,
                  json.dumps(notes[1]))
            check(f"2인 {team}: 1번 노트가 화면 오른쪽 절반(cx > 50%)", notes[0]["cxPct"] > 50, str(notes[0]["cxPct"]))
            check(f"2인 {team}: 2번 노트가 화면 왼쪽 절반(cx < 50%)", notes[1]["cxPct"] < 50, str(notes[1]["cxPct"]))
            check(f"2인 {team}: 6개 노트가 오른→왼 16박자 무늬 (v89)", [n["lane"] for n in notes] == [1, 0, 1, 1, 0, 0],
                  str([n["lane"] for n in notes]))
            check(f"2인 {team}: 노트 폭 38% · 두툼한 막대", all(abs(n["wPct"] - 38) < 0.6 for n in notes),
                  str([n["wPct"] for n in L["notes"]]))
            check(f"2인 {team}: 노트가 판 안(6% ~ 94%)", all(n["leftPct"] >= 5.5 and n["leftPct"] + n["wPct"] <= 94.5 for n in notes),
                  str(lane_positions(L)))
            check(f"2인 {team}: 줄 구분선 2칸 · 히트 페달 2칸", L["dividers"] == 2 and L["pads"] == 2,
                  f'{L["dividers"]}/{L["pads"]}')

        # 캡처 — 1번 노트(오른쪽)가 먼저 내려오고 2번 노트(왼쪽)가 뒤따르는 순간
        page.screenshot(path=SHOT)
        check("캡처 저장 (downloads/smart-kicker-v74-right-first.png)", os.path.exists(SHOT))
        page.evaluate("() => { try { SK.rhythm.hardStop(); } catch (e) {} }")
        page.wait_for_timeout(400)

        # 다시 시작 — 노트를 실제로 차서 판정 확인 (멈춰 둔 화면과 별개로 새 판)
        page.evaluate(f"""() => SK.rhythm.startVersus({{ immediate: true, chart: {{
          title: '오른발 먼저 시험', track: 'custom', bpm: 120, durationMs: 14000, offsetMs: 0,
          notes: {json.dumps(CHART_NOTES)}, demo: true }} }})""")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=14000)

        # 첫 노트(오른쪽) → 빔·페달이 오른쪽 줄
        h1 = page.evaluate(HIT_PROBE)
        print("   · 1번 노트 타격: " + json.dumps(h1, ensure_ascii=False))
        check("첫 노트는 오른쪽 줄(1)", h1 and h1["lane"] == 1, json.dumps(h1))
        check("오른쪽 줄 노트를 차면 PERFECT", h1 and h1["perfect"] == 1 and h1["miss"] == 0, json.dumps(h1))
        check("빔이 오른쪽 줄(50%)에서 솟음", h1 and abs(float((h1["beamLeft"] or "0%").replace("%", "")) - 50) < 0.6,
              str(h1 and h1["beamLeft"]))
        check("히트 페달이 오른쪽 칸에서 켜짐", h1 and h1["padsOn"] == [False, True], str(h1 and h1["padsOn"]))
        # 두 번째 노트(왼쪽)
        h2 = page.evaluate(HIT_PROBE)
        print("   · 2번 노트 타격: " + json.dumps(h2, ensure_ascii=False))
        check("2번 노트는 왼쪽 줄(0)", h2 and h2["lane"] == 0, json.dumps(h2))
        check("왼쪽 줄 노트도 똑같이 PERFECT", h2 and h2["perfect"] == 1 and h2["miss"] == 0, json.dumps(h2))
        check("빔이 왼쪽 줄(0%)로 옮겨감", h2 and abs(float((h2["beamLeft"] or "0%").replace("%", "")) - 0) < 0.6,
              str(h2 and h2["beamLeft"]))
        check("히트 페달이 왼쪽 칸에서 켜짐", h2 and h2["padsOn"] == [True, False], str(h2 and h2["padsOn"]))

        # 화면 캡처 — 오른쪽·왼쪽 줄을 차서 점수·빔이 오른 캐비닛
        page.wait_for_timeout(500)
        page.screenshot(path=SHOT_HIT)
        check("캡처 저장 (오른발 먼저 타격 · smart-kicker-v74-right-first-hit.png)", os.path.exists(SHOT_HIT))
        check("2인: JS 오류 0건", not errs, "; ".join(errs[:3]))
        page.evaluate("() => { try { SK.rhythm.hardStop(); } catch (e) {} }")
        ctx.close()

        # ---------------------------------------------------------- 1인 단독
        section("4. 1인 단독 — 1번 노트 오른쪽 · 2번 노트 왼쪽")
        sctx = browser.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="no-preference")
        sctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        sp = sctx.new_page()
        serrs = []
        sp.on("pageerror", lambda e: serrs.append("pageerror: " + str(e)))
        sp.on("console", lambda m: serrs.append("console: " + m.text) if m.type == "error" else None)
        sp.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        sp.wait_for_function("() => window.SK && SK.App", timeout=20000)
        sp.wait_for_timeout(400)
        sp.evaluate(f"""() => SK.rhythm.startSolo({{ immediate: true, chart: {{
          title: '오른발 먼저 1인', track: 'custom', bpm: 120, durationMs: 14000, offsetMs: 0,
          notes: {json.dumps(CHART_NOTES)}, demo: true }} }})""")
        sp.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=14000)
        sp.wait_for_function("() => SK.rhythm.songMs() >= 2200", timeout=8000)
        sp.wait_for_timeout(150)
        sts = sp.evaluate(MAIN)
        print("   · 1인 상태: " + json.dumps(sts, ensure_ascii=False))
        check("1인: 단독 모드", sts["solo"] is True, json.dumps(sts))
        lays = sp.evaluate(LAYOUT)
        notes = lays["red"]["notes"]
        print("   · 1인: " + json.dumps(notes, ensure_ascii=False))
        check("1인: 1번 노트 오른쪽 줄 · left 56%", notes[0]["lane"] == 1 and abs(notes[0]["leftPct"] - 56) < 0.6, json.dumps(notes[0]))
        check("1인: 2번 노트 왼쪽 줄 · left 6%", notes[1]["lane"] == 0 and abs(notes[1]["leftPct"] - 6) < 0.6, json.dumps(notes[1]))
        check("1인: 6개 노트가 오른→왼 16박자 무늬 (v89)", [n["lane"] for n in notes] == [1, 0, 1, 1, 0, 0],
              str([n["lane"] for n in notes]))
        check("1인: 캐비닛 한 대 가운데", sp.evaluate("""() => {
          const r = document.querySelector('#rhythmCabRed').getBoundingClientRect();
          return Math.abs((r.left + r.right) / 2 - innerWidth / 2) < 30; }"""))
        check("1인: JS 오류 0건", not serrs, "; ".join(serrs[:3]))
        sp.evaluate("() => { try { SK.rhythm.hardStop(); } catch (e) {} }")
        sctx.close()

        # ---------------------------------------------------------- 가이드 미리보기
        section("5. 🎮 가이드 미리보기 — 1번 노트 56% · 2번 노트 6%")
        mctx = browser.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="no-preference")
        mctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        mp = mctx.new_page()
        merrs = []
        mp.on("pageerror", lambda e: merrs.append("pageerror: " + str(e)))
        mp.on("console", lambda m: merrs.append("console: " + m.text) if m.type == "error" else None)
        mp.goto(f"{BASE}/smart-kicker/rhythm-maker.html", wait_until="load")
        mp.wait_for_function("() => !!window.RM", timeout=15000)
        mp.set_input_files("#audioFile", WAV)
        mp.wait_for_function("() => RM.ready()", timeout=8000)
        mp.fill("#title", "12월 음악몸풀기")
        mp.evaluate(f"() => {{ {json.dumps(NOTES)}.forEach(function (t) {{ RM.addNote(t); }}); }}")
        mp.click("#gameBtn")
        mp.wait_for_selector("#pv.open", timeout=5000)
        mp.wait_for_timeout(300)
        stp = mp.evaluate("() => RM.pv.state()")
        print("   · 미리보기 상태: " + json.dumps(stp, ensure_ascii=False))
        check("미리보기 2줄 · 노트 5개", stp["lanes"] == 2 and stp["notes"] == 5, json.dumps(stp))
        lefts = mp.evaluate("() => [...document.querySelectorAll('.pv-note')].map(n => n.style.left)")
        print("   · 노트 줄 위치: " + json.dumps(lefts))
        check("1번 노트 56%(오른쪽) · 2번 노트 6%(왼쪽) · 4번 노트도 오른쪽(v89)",
              lefts == ["56%", "6%", "56%", "56%", "6%"], json.dumps(dict(enumerate(lefts))))
        check("RM.pv.lane 16박자 무늬 = [1, 0, 1, 1, 0, 0] (v89)",
              mp.evaluate("() => [0,1,2,3,4,5].map(i => RM.pv.lane(i))") == [1, 0, 1, 1, 0, 0],
              str(mp.evaluate("() => [0,1,2,3,4,5].map(i => RM.pv.lane(i))")))
        cx = mp.evaluate("""() => {
          const road = document.querySelector('#pvRoad').getBoundingClientRect();
          const notes = [...document.querySelectorAll('.pv-note')].filter(n => n.style.display !== 'none');
          return notes.slice(0, 2).map(n => {
            const r = n.getBoundingClientRect();
            return +(((r.left + r.width / 2) - road.left) / road.width * 100).toFixed(1);
          }); }""")
        print("   · 노트 중심: " + json.dumps(cx))
        check("화면에서도 1번 노트 중심 > 50% · 2번 노트 중심 < 50%",
              len(cx) >= 2 and cx[0] > 50 and cx[1] < 50, json.dumps(cx))
        # 화면 캡처 — 1번 노트(오른쪽) · 2번 노트(왼쪽)가 떨어지는 순간 (치기 전)
        mp.wait_for_timeout(200)
        mp.screenshot(path=SHOT_MAKER)
        check("가이드 캡처 저장", os.path.exists(SHOT_MAKER))
        # 오른쪽 줄 타격 = 1번 노트(1000ms) PERFECT / 왼쪽 줄 타격 = 2번 노트(2000ms) PERFECT
        g1 = mp.evaluate("() => RM.pv.tap(1, 1005)")
        s1 = mp.evaluate("() => RM.pv.state()")
        check("오른쪽 줄 타격 → 1번 노트 PERFECT", g1 == "perfect" and s1["perfect"] == 1 and s1["miss"] == 0,
              json.dumps([g1, s1["perfect"], s1["miss"]]))
        wrong = mp.evaluate("() => RM.pv.tap(0, 1005)")
        check("엉뚱한 왼쪽 줄 타격은 판정 없음(벌점 없음)", wrong is None and mp.evaluate("() => RM.pv.state().miss") == 0,
              str(wrong))
        g2 = mp.evaluate("() => RM.pv.tap(0, 2005)")
        s2 = mp.evaluate("() => RM.pv.state()")
        check("왼쪽 줄 타격 → 2번 노트 PERFECT", g2 == "perfect" and s2["perfect"] == 2, json.dumps([g2, s2["perfect"]]))
        g3 = mp.evaluate("() => RM.pv.tap(1, 3005)")
        check("다시 오른쪽 줄 타격 → 3번 노트 PERFECT", g3 == "perfect" and mp.evaluate("() => RM.pv.state().perfect") == 3,
              str(g3))
        check("가이드: JS 오류 0건", not merrs, "; ".join(merrs[:3]))
        mp.click("#pvClose")
        check("미리보기 닫힘 · 찍은 박자 그대로", mp.evaluate("() => RM.notes()") == NOTES,
              mp.evaluate("() => JSON.stringify(RM.notes())"))
        mctx.close()
        browser.close()

    # ---------------------------------------------------------- 요약
    section("결과")
    fails = [r for r in results if not r[1]]
    print(f"  통과 {len(results) - len(fails)} / {len(results)}" + (f" · 실패 {len(fails)}" if fails else " · 전부 통과"))
    if fails:
        for name, _, detail in fails:
            print("   ✗ " + name + (f"  << {detail}" if detail else ""))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
