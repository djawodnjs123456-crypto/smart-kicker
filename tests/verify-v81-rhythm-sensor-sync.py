#!/usr/bin/env python3
"""SMART KICKER v81 — 리듬 발차기 폰 센서의 ① 시계 오차 ② 반동(이중 인식) 수정
------------------------------------------------
사용자 신고: "컴퓨터 터치로 하면 잘 되는데 폰에서 센서앱 켜서 하면 중간에 막 타이밍 맞게 했는데
미스나고 중간에 블럭 사라지고 그러는데 와이파이 때문인가?" (와이파이 4칸)

1) 문법(esprima) · 버전(Patch 1.0.81 · ?v=81 · sw.js smartkick-v81)
2) 구현 확인 — ingestRoom 수신 경로 · applyLiveHitStamps · liveHitStampOn · 140ms 반동 걸르기
   · core.debounceHitTimes · syncTestTick 반동 걸르기 · 내가 보낸 PC 타격은 그대로(pushOwnHit)
3) 게임 규칙 단위 테스트 (tests/index.html) — debounceHitTimes 포함
4) 시계 오차(-350ms) 재현 — 노트 2,850ms 에 딱 맞춰 찬 센서 타격이 폰 시계로 2,500ms 로 찍혀 도착
   · 고치기 전(원래 t)이면 2,500ms 노트를 PERFECT 로 먹고 정작 찬 노트는 MISS (사용자 증상 재현)
   · 고친 뒤(수신 시각)에는 찬 노트 PERFECT · 앞 노트 MISS · 다음 블럭은 화면에 그대로(.rc-note.hit 아님)
5) 반동 재현 — 90ms 뒤 두 번째 신호가 다음 블럭을 먹지 못함 · 판정 타격 목록에 140ms 안 중복 없음
6) 수신 시각으로 바꾸지 않는 경우 — 경기 밖 · 이미 본(과거) 타격 · 내가 보낸 PC 타격 · 3초보다 오래된 t
7) 싱크 테스트 중에도 같은 보정이 켜짐
8) 폰(390×844) — 넘침 0 · 캡처 · JS 오류 0건

＋ v81 추가 요구: ▶ 노래 시작 위치(startMs)
9) 리듬메이커 — MP3/WAV 를 고르면 슬라이더 최대(끝 5초 남김) · 0:03 으로 옮기면
   박자는 그 지점이 0ms · 저장 .json 에 "startMs": 3000 · durationMs = 파일길이−3000
   · 임시 저장(localStorage) · 새로고침 뒤 복원 · 게임 화면(녹음)도 0:03 부터 흐름
10) 스마트킥 — 그 .json 을 불러오면 chart.startMs 보존 · 실제 재생이 0:03 으로 seek

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v81-rhythm-sensor-sync.py
"""
import http.server
import json
import os
import re
import socketserver
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8881
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_HIT = os.path.join(SHOTS, "smart-kicker-v81-skew-hit.png")
SHOT_AFTER = os.path.join(SHOTS, "smart-kicker-v81-skew-next-block.png")
SHOT_REBOUND = os.path.join(SHOTS, "smart-kicker-v81-rebound.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v81-mobile.png")
SHOT_MAKER = os.path.join(SHOTS, "smart-kicker-v81-maker-start.png")
SHOT_MAKER_MOBILE = os.path.join(SHOTS, "smart-kicker-v81-maker-start-mobile.png")
SHOT_START_PLAY = os.path.join(SHOTS, "smart-kicker-v81-start-play.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"

# 검증용 차트 — 노트 간격 350ms (가장 빠른 실제 차트 '체포하겠어 어려움'과 같은 최소 간격)
NOTES = [2500, 2850, 3200, 3900, 4500, 5200]
CHART = {"title": "v81 검증 비트", "bpm": 120, "durationMs": 7000, "notes": NOTES}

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


def make_wav(path, seconds=12, rate=8000):
    """검증용 짧은 WAV (조용한 440Hz 톤) — duration 을 실제로 읽게 합니다."""
    import math
    import struct
    import wave
    os.makedirs(os.path.dirname(path), exist_ok=True)
    frames = bytearray()
    for i in range(rate * seconds):
        frames += struct.pack('<h', int(5000 * math.sin(2 * math.pi * 440 * i / rate)))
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


def syntax_check():
    section("1. 문법 · 버전 · 서비스워커")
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
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    check("sw.js CACHE = smartkick-v81", "'smartkick-v81'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=81", all(f"./js/{n}.js?v=81" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.81", "Patch 1.0.81" in idx)
    check("index.html js ?v=81", all(f"js/{n}.js?v=81" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.81", "Patch 1.0.81" in sen)
    check("sensor.html js ?v=81", "js/core.js?v=81" in sen and "js/sensor-core.js?v=81" in sen)
    check("rhythm-maker.html owner-gate ?v=81", "js/owner-gate.js?v=81" in mk)
    check("v80 표기 남음 없음", not any("?v=80" in t or "Patch 1.0.80" in t or "smartkick-v80" in t
                                        for t in (idx, sen, mk, sw)))


def implementation_check():
    section("2. 구현 확인 — 수신 시각 보정 · 반동 걸르기 (v81 140ms → v91 230ms)")
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    core = open(os.path.join(ROOT, "js/core.js"), encoding="utf-8").read()
    tjs = open(os.path.join(ROOT, "tests/test-game-logic.js"), encoding="utf-8").read()

    check("core.js RHYTHM_REBOUND_MS = 230 (v81 140 → v91 230)", "var RHYTHM_REBOUND_MS = 230;" in core)
    check("core.js debounceHitTimes 함수", "function debounceHitTimes(times, withinMs)" in core
          and "debounceHitTimes: debounceHitTimes" in core)
    check("단위 테스트도 230ms 반동을 기대", "반동: 90ms 뒤 두 번째는 버림" in tjs and "C.RHYTHM_REBOUND_MS, 230" in tjs)

    # Firebase 수신 경로
    check("ingestRoom — 방 스냅샷 한 장 반영 함수", "function ingestRoom(raw)" in idx)
    check("value 콜백이 ingestRoom 을 부름", "ingestRoom(snap.val() || {});" in idx)
    check("ingestRoom 안에서 applyLiveHitStamps 호출",
          "applyLiveHitStamps(App.data)" in idx.split("function ingestRoom")[1][:600])
    check("liveHitStampOn — 리듬·싱크 테스트 중에만", "function liveHitStampOn()" in idx
          and "App.run.mode === 'rhythm'" in idx.split("function liveHitStampOn")[1][:260]
          and "SyncTest.active" in idx.split("function liveHitStampOn")[1][:260])
    m = re.search(r"function applyLiveHitStamps\(data\) \{(.*?)\n  \}\n  function teamHits", idx, re.S)
    body = m.group(1) if m else ""
    check("applyLiveHitStamps — 3초 안에 도착한 새 타격만 수신 시각으로",
          "Math.abs(t - ht) < 3000" in body and "hitSeen" in body and "hitRecv" in body, body[:200])
    check("applyLiveHitStamps — 내가 보낸 PC 타격(App.hitOwn)은 그대로", "App.hitOwn[k] === undefined" in body)
    check("pushOwnHit — PC 터치 타격 키를 기억", "function pushOwnHit(team, t)" in idx
          and "App.hitOwn[ref.key] = t" in idx)
    check("리듬 타격 주입이 pushOwnHit 을 씀", idx.count("pushOwnHit(team, tR)") == 2)

    # 반동
    m = re.search(r"function rhythmHits\(team, run\) \{(.*?)\n  \}", idx, re.S)
    rh = m.group(1) if m else ""
    check("rhythmHits 가 반동(RHYTHM_REBOUND_MS = 230ms)을 거름", "C.debounceHitTimes(list, C.RHYTHM_REBOUND_MS)" in rh, rh[-200:])
    m = re.search(r"function syncTestTick\(\) \{(.*?)\n  \}", idx, re.S)
    st = m.group(1) if m else ""
    check("싱크 테스트도 반동(RHYTHM_REBOUND_MS = 230ms)을 거름", "C.debounceHitTimes(fresh, C.RHYTHM_REBOUND_MS)" in st, st[:200])
    # ▶ 노래 시작 위치 (v81 추가 요구)
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    check("리듬메이커: ▶ 노래 시작 위치 슬라이더", 'id="startSec"' in mk and 'type="range"' in mk)
    check("리듬메이커: 시작 위치를 0ms 로 보는 곡 시계", "function songMsFromAudio()" in mk
          and "function chartDurationMs()" in mk and "setStartSec(" in mk)
    check("리듬메이커: 저장 .json 에 startMs", "startMs: startMs()," in mk)
    check("리듬메이커: 임시 저장에도 startMs", "startMs: startMs(),\n      offsetMs" in mk.replace("\r", ""))
    check("리듬메이커: 틀고 찍기·게임 화면 모두 시작 위치로 seek",
          "audio.currentTime = startMs() / 1000" in mk and "(startMs() + PV.startMs) / 1000" in mk)
    check("스마트킥: 재생이 startMs 만큼 seek", "C.num(chart.startMs, 0)" in idx)
    check("core: normalizeRhythmChart 가 startMs 보존", "startMs: Math.max(0, Math.round(num(o.startMs, 0)))" in core)
    check("검증용 훅(SK.room·SK.rhythm.rows·SK.rhythm.hits) 있음",
          "sensorHit: function (team, t, key)" in idx and "rows: function (team)" in idx
          and "hits: function (team) { return rhythmHits" in idx)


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
    """검증용 차트로 리듬 발차기를 바로 시작하고 RUNNING 까지 기다립니다."""
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(200)
    opts = {"chart": CHART, "lanes": 2, "sync": 0, "immediate": True, "select": False,
            "rhythmSolo": False}
    if extra:
        opts.update(extra)
    page.evaluate("(opts) => { SK.rhythm.start(opts); }", opts)
    page.wait_for_function("() => window.SK.App.run && window.SK.App.run.phase === 'running'", timeout=15000)
    return page.evaluate("() => ({ startAt: SK.App.run.startAt, notes: SK.rhythm.chart().notes,"
                         " perfectMs: SK.rhythm.state().perfectMs, goodMs: SK.rhythm.state().goodMs,"
                         " sync: SK.App.run.rhythmSync })")


FIRE_JS = """({team, atMs, skewMs, delayMs}) => new Promise((res) => {
  const run = SK.App.run;
  const target = run.startAt + atMs + (delayMs || 0);
  const wait = Math.max(0, target - SK.now());
  setTimeout(() => {
    const phoneT = SK.now() - skewMs;         /* 폰 시계가 skewMs 만큼 뒤처져 찍은 시각 */
    const key = SK.room.sensorHit(team, phoneT);
    res({ key: key, phoneT: phoneT, arrival: SK.now(), target: target });
  }, wait);
})"""


def fire(page, team, at_ms, skew_ms, delay_ms=0):
    return page.evaluate(FIRE_JS, {"team": team, "atMs": at_ms, "skewMs": skew_ms, "delayMs": delay_ms})


def rows_of(page, team="red"):
    return page.evaluate("(t) => SK.rhythm.rows(t)", team)


def grades(rows):
    return [r["grade"] for r in rows]


def main():
    serve()
    syntax_check()
    implementation_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("3. 게임 규칙 단위 테스트 (tests/index.html)")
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

        # ---------------------------------------------------------- ① 시계 오차
        section("4. 폰 시계 오차(-350ms) — 노트에 딱 맞춰 찬 센서 타격이 앞 블럭을 훔치지 않는가")
        ctx, page, errs = open_page(browser)
        st = start_chart_run(page)
        print("   · 시작: " + json.dumps(st, ensure_ascii=False))
        check("검증 차트 노트 = " + str(NOTES), st["notes"][:6] == NOTES, str(st["notes"]))
        check("싱크 0ms 로 시작", st["sync"] == 0, str(st["sync"]))

        # 사용자 증상 재현(고치기 전 계산): 폰이 350ms 뒤처져 찍은 시각 그대로 판정하면?
        ctrl = page.evaluate("""(p) => {
          const C = window.GameCore;
          const run = SK.App.run;
          const raw = p.at - p.skew;      /* 폰이 찍어 보낸 시각(곡 시각 기준) */
          const rows = C.judgeRhythm(run.rhythmChart.notes, [{ t: raw }], 0,
            { now: 9999, sync: 0, perfectMs: p.perfectMs, goodMs: p.goodMs });
          return rows.slice(0, 3).map(r => ({ index: r.index, grade: r.grade, delta: r.delta }));
        }""", {"at": 2850, "skew": 350, "perfectMs": st["perfectMs"], "goodMs": st["goodMs"]})
        print("   · 고치기 전(원래 t) 판정: " + json.dumps(ctrl, ensure_ascii=False))
        check("재현: 폰 시계 오차 그대로면 2,500ms 노트를 PERFECT 로 먹음", ctrl[0]["grade"] == "perfect", json.dumps(ctrl))
        check("재현: 정작 찬 2,850ms 노트는 MISS", ctrl[1]["grade"] == "miss", json.dumps(ctrl))

        # 실제 경로로 센서 타격 도착 (2,850ms 노트에 딱 맞춰 찬 것으로)
        got = fire(page, "red", 2850, 350)
        page.wait_for_timeout(160)
        detail = page.evaluate("""(p) => {
          const hits = SK.room.hits('red');
          const rec = hits[p.key] || null;
          return { rec: rec, stamps: SK.room.stamps().red, live: SK.room.liveStampOn() };
        }""", {"key": got["key"]})
        print("   · 도착: " + json.dumps({"fired": got, "rec": detail["rec"]}, ensure_ascii=False))
        stamp = detail["stamps"].get(got["key"])
        check("경기 중에는 수신 시각 보정이 켜짐(liveStampOn)", detail["live"] is True, str(detail["live"]))
        check("새로 온 센서 타격에 전광판 수신 시각이 찍힘", stamp is not None, json.dumps(detail["stamps"]))
        if stamp is not None:
            lag_arrival = abs(stamp - got["arrival"])
            print(f"   · 수신 시각 {stamp} vs 도착 {got['arrival']} (차 {lag_arrival}ms) · 폰 t {got['phoneT']}")
            check("찍힌 시각 ≈ 도착 시각(±60ms)", lag_arrival <= 60, str(lag_arrival))
            check("찍힌 시각이 폰이 보낸 t 보다 300ms 이상 뒤(보정됨)",
                  stamp - detail["rec"]["raw"] >= 300, json.dumps(detail["rec"]))
        check("폰이 보낸 원래 t 는 raw 로 남겨 둠", detail["rec"] and abs(detail["rec"]["raw"] - got["phoneT"]) <= 2,
              json.dumps(detail["rec"]))

        rows = rows_of(page)
        print("   · 고친 뒤 판정: " + json.dumps(grades(rows[:4])))
        check("고친 뒤: 찬 2,850ms 노트가 PERFECT", rows[1]["grade"] == "perfect",
              json.dumps([r for r in rows[:3]], ensure_ascii=False))
        check("고친 뒤: 안 찬 2,500ms 노트는 MISS", rows[0]["grade"] == "miss", rows[0]["grade"])
        check("고친 뒤: PERFECT 오차 180ms 안", rows[1]["delta"] is not None and abs(rows[1]["delta"]) <= 180,
              str(rows[1]["delta"]))

        # 다음 블럭이 미리 사라지지 않는가 (사용자 증상: 중간에 블럭 사라짐)
        dom = page.evaluate("""() => {
          const host = document.querySelector('#rhythmNotesRed');
          const els = Array.prototype.slice.call(host.children);
          const shown = els.map((el, i) => ({
            i: i, cls: el.className, display: el.style.display,
            op: el.style.display === 'none' ? null : parseFloat(getComputedStyle(el).opacity)
          }));
          const hitIdx = shown.filter(s => /\\bhit\\b/.test(s.cls)).map(s => s.i);
          const pastIdx = shown.filter(s => /\\bpast\\b/.test(s.cls)).map(s => s.i);
          return { hitIdx: hitIdx, pastIdx: pastIdx, notes: shown.slice(0, 5) };
        }""")
        print("   · 화면 노트: " + json.dumps(dom, ensure_ascii=False))
        check("화면에서 '찬 노트'는 2,850ms 한 개뿐", dom["hitIdx"] == [1], str(dom["hitIdx"]))
        check("2,500ms 노트는 '지나감(past)' 표시 (v83: 히트바가 바닥이라 이미 판 밖으로 잘렸으면 통과)",
              dom["pastIdx"] == [0] or dom["notes"][0]["display"] == "none",
              json.dumps({"past": dom["pastIdx"], "note0": dom["notes"][0]}, ensure_ascii=False))
        nxt = dom["notes"][2] if len(dom["notes"]) > 2 else None
        check("다음 블럭(3,200ms)은 화면에 그대로 보임(hit 아님·보임)",
              nxt is not None and "hit" not in nxt["cls"] and (nxt["op"] is None or nxt["op"] > 0.5),
              json.dumps(nxt, ensure_ascii=False))
        over = page.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        check("경기 화면 가로 넘침 0", over <= 0, str(over))
        page.screenshot(path=SHOT_HIT)
        check("시계 오차 보정 캡처 저장", os.path.exists(SHOT_HIT), SHOT_HIT)
        check("① JS 오류 0건", not errs, "; ".join(errs[:3]))

        # ---------------------------------------------------------- ② 반동
        section("5. 센서 반동 — 90ms 뒤 두 번째 신호가 다음 블럭을 먹지 않는가")
        st2 = start_chart_run(page)
        print("   · 시작: " + json.dumps({k: st2[k] for k in ("startAt", "sync")}))
        h1 = fire(page, "red", 2850, 0)
        page.wait_for_timeout(90)
        h2 = fire(page, "red", 2850, 0, 90)      # 반동: 90ms 뒤 한 번 더
        # 3,200ms 노트가 GOOD 판정범위(±320ms)를 지나 MISS 로 확정될 때까지 기다립니다
        page.wait_for_function("() => SK.rhythm.state().songMs > 3650", timeout=6000)

        rebound = page.evaluate("""(p) => {
          const hits = SK.room.hits('red');
          const judged = SK.rhythm.hits('red');
          const gates = judged.map((t, i) => i ? t - judged[i - 1] : null).filter(v => v !== null);
          return {
            rawKeys: Object.keys(hits), rawT: Object.values(hits).map(h => h.t - SK.App.run.startAt),
            judged: judged.map(t => t - SK.App.run.startAt), minGap: gates.length ? Math.min(...gates) : null,
            stamps: SK.room.stamps().red
          };
        }""", {"key": h1["key"]})
        print("   · 반동: " + json.dumps(rebound, ensure_ascii=False))
        check("방에는 두 신호가 모두 도착", len(rebound["rawKeys"]) == 2, str(rebound["rawKeys"]))
        check("두 신호 모두 수신 시각으로 보정됨",
              len(rebound["stamps"]) == 2 and all(rebound["stamps"].get(k) for k in rebound["rawKeys"]),
              json.dumps(rebound["stamps"]))
        check("판정에는 한 번만 남음(반동 걸러짐)", len(rebound["judged"]) == 1, str(rebound["judged"]))
        check("판정 타격 사이 간격 140ms 미만 없음",
              rebound["minGap"] is None or rebound["minGap"] >= 140, str(rebound["minGap"]))

        rows2 = rows_of(page)
        print("   · 판정: " + json.dumps(grades(rows2[:4])))
        check("찬 2,850ms 노트는 PERFECT", rows2[1]["grade"] == "perfect", rows2[1]["grade"])
        check("다음 3,200ms 노트를 반동이 먹지 않음(MISS)", rows2[2]["grade"] == "miss", rows2[2]["grade"])
        ctrl2 = page.evaluate("""(p) => {
          const C = window.GameCore;
          const rows = C.judgeRhythm(SK.App.run.rhythmChart.notes, [{ t: 2850 }, { t: 2940 }], 0,
            { now: 9999, sync: 0, perfectMs: p.perfectMs, goodMs: p.goodMs });
          return rows.slice(0, 3).map(r => ({ index: r.index, grade: r.grade, delta: r.delta }));
        }""", {"perfectMs": st2["perfectMs"], "goodMs": st2["goodMs"]})
        print("   · 반동을 안 걸렀다면: " + json.dumps(ctrl2, ensure_ascii=False))
        check("재현: 반동을 안 걸렀다면 3,200ms 노트가 GOOD 으로 끌려감", ctrl2[2]["grade"] == "good",
              json.dumps(ctrl2))
        page.screenshot(path=SHOT_REBOUND)
        check("반동 캡처 저장", os.path.exists(SHOT_REBOUND), SHOT_REBOUND)
        check("② JS 오류 0건", not errs, "; ".join(errs[:3]))

        # ---------------------------------------------------------- 보정하지 않는 경우
        section("6. 수신 시각으로 바꾸지 않는 경우 — 경기 밖 · 과거 타격 · 내가 보낸 PC 타격")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(300)
        outside = page.evaluate("""() => {
          const key = SK.room.sensorHit('blue', SK.now() - 40);
          const hits = SK.room.hits('blue');
          return { key: key, live: SK.room.liveStampOn(), stamp: SK.room.stamps().blue[key] || null,
                   t: hits[key] ? hits[key].t : null };
        }""")
        print("   · 경기 밖 센서 타격: " + json.dumps(outside))
        check("경기 밖에서는 보정이 꺼짐", outside["live"] is False, str(outside["live"]))
        check("경기 밖 타격은 폰이 보낸 t 그대로", outside["stamp"] is None, json.dumps(outside))

        # 경기 중에 '이미 본(과거) 타격'이 다시 실려 와도 바꾸지 않습니다
        page.wait_for_timeout(50)
        st3 = start_chart_run(page)
        again = page.evaluate("""(p) => {
          const key = p.key;
          const cur = SK.room.hits('blue')[key];
          const before = cur ? cur.t : p.t;
          SK.room.sensorHit('blue', before, key);     /* 같은 키로 다시 들어온 스냅샷 */
          const after = SK.room.hits('blue')[key] ? SK.room.hits('blue')[key].t : null;
          return { key: key, before: before, after: after,
                   stamp: SK.room.stamps().blue[key] || null, live: SK.room.liveStampOn() };
        }""", {"key": outside["key"], "t": outside["t"]})
        print("   · 과거 타격 재수신: " + json.dumps(again))
        check("경기 중이라도 이미 본 타격은 보정하지 않음", again["stamp"] is None and again["before"] == again["after"],
              json.dumps(again))

        # 3초보다 오래된 t 는 손대지 않습니다 (페이지에 처음 실려 온 과거 기록)
        old = page.evaluate("""() => {
          const key = SK.room.sensorHit('red', SK.now() - 8000);
          return { key: key, stamp: SK.room.stamps().red[key] || null, t: SK.room.hits('red')[key].t };
        }""")
        print("   · 8초 전 t: " + json.dumps(old))
        check("3초보다 오래된 t 는 그대로 둠", old["stamp"] is None, json.dumps(old))

        # 내가 보낸 PC 터치 타격은 방을 돌아와도 정확한 시각 유지
        own = page.evaluate("""() => {
          const run = SK.App.run;
          const t = SK.now();
          SK.testHit('red');                       /* PC 터치/스페이스와 같은 길 */
          const own = Object.keys(SK.App.hitOwn || {});
          return { ownKeys: own.length, live: SK.room.liveStampOn(), runPhase: run.phase };
        }""")
        print("   · PC 타격: " + json.dumps(own))
        check("PC 터치 타격은 App.hitOwn 에 기억됨", own["ownKeys"] >= 1, json.dumps(own))
        check("⑥ JS 오류 0건", not errs, "; ".join(errs[:3]))

        # ---------------------------------------------------------- 싱크 테스트
        section("7. 싱크 테스트 중에도 같은 보정이 켜지는가")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        page.evaluate("() => { SK.rhythm.syncTest.start(); }")
        page.wait_for_timeout(300)
        syncst = page.evaluate("""() => {
          const key = SK.room.sensorHit('red', SK.now() - 300);
          return { active: SK.rhythm.syncTest.state().active, live: SK.room.liveStampOn(),
                   stamp: SK.room.stamps().red[key] || null, key: key };
        }""")
        print("   · 싱크 테스트: " + json.dumps(syncst))
        check("싱크 테스트 중 보정 켜짐", syncst["active"] and syncst["live"] is True, json.dumps(syncst))
        check("싱크 테스트 중 도착한 센서 타격도 보정", syncst["stamp"] is not None, json.dumps(syncst))
        page.evaluate("() => { SK.rhythm.syncTest.close(); }")
        page.wait_for_timeout(300)
        closed = page.evaluate("() => ({ live: SK.room.liveStampOn(), active: SK.rhythm.syncTest.state().active })")
        check("싱크 테스트를 닫으면 보정 꺼짐", closed["live"] is False and not closed["active"], json.dumps(closed))
        check("⑦ JS 오류 0건", not errs, "; ".join(errs[:3]))
        ctx.close()

        # ---------------------------------------------------------- 폰
        section("8. 폰(390×844) — 화면·넘침·오류")
        mctx, mp, merrs = open_page(browser, 390, 844, mobile=True)
        mst = start_chart_run(mp)
        mgot = fire(mp, "red", 2850, 350)
        mp.wait_for_timeout(200)
        mstate = mp.evaluate("""(p) => {
          const hits = SK.room.hits('red');
          const rows = SK.rhythm.rows('red');
          const doc = document.documentElement;
          return {
            stamp: SK.room.stamps().red[p.key] || null, arrival: p.arrival,
            rec: hits[p.key] || null,
            grade0: rows[0] ? rows[0].grade : null, grade1: rows[1] ? rows[1].grade : null,
            over: doc.scrollWidth - innerWidth,
            bodyOver: document.body.scrollWidth - innerWidth
          };
        }""", {"key": mgot["key"], "arrival": mgot["arrival"]})
        print("   · 폰: " + json.dumps(mstate, ensure_ascii=False))
        check("폰에서도 센서 타격이 수신 시각으로 보정", mstate["stamp"] is not None
              and abs(mstate["stamp"] - mstate["arrival"]) <= 60, json.dumps(mstate))
        check("폰에서도 찬 노트 PERFECT · 앞 노트 MISS",
              mstate["grade1"] == "perfect" and mstate["grade0"] == "miss",
              json.dumps([mstate["grade0"], mstate["grade1"]]))
        check("폰 가로 넘침 0", mstate["over"] <= 0 and mstate["bodyOver"] <= 0, json.dumps(mstate))
        mp.screenshot(path=SHOT_MOBILE)
        check("폰 캡처 저장", os.path.exists(SHOT_MOBILE), SHOT_MOBILE)
        check("⑧ 폰 JS 오류 0건", not merrs, "; ".join(merrs[:3]))
        mctx.close()

        # ---------------------------------------------------------- 9. 노래 시작 위치 (리듬메이커)
        section("9. 리듬메이커 — ▶ 노래 시작 위치 · 저장 .json · 게임 화면(녹음)")
        wav = make_wav(os.path.join(WS, "tmp", "v81-tone.wav"), 12)
        mctx2, mk, mkerrs = open_maker(browser)
        init = mk.evaluate("""() => ({
          disabled: document.querySelector('#startSec').disabled,
          max: Number(document.querySelector('#startSec').max),
          label: document.querySelector('#startLabel').textContent,
          hint: document.querySelector('#startHint').textContent
        })""")
        print("   · 노래 고르기 전: " + json.dumps(init, ensure_ascii=False))
        check("노래를 고르기 전에는 시작 위치를 옮길 수 없음", init["disabled"] is True, json.dumps(init))

        mk.set_input_files("#audioFile", wav)
        mk.wait_for_function("() => RM.durationMs() >= 11000", timeout=15000)
        loaded = mk.evaluate("""() => ({
          durationMs: RM.durationMs(), max: RM.start.max(),
          sliderMax: Number(document.querySelector('#startSec').max),
          disabled: document.querySelector('#startSec').disabled,
          value: Number(document.querySelector('#startSec').value)
        })""")
        print("   · 노래 불러온 뒤: " + json.dumps(loaded, ensure_ascii=False))
        check("노래 길이를 읽어 슬라이더 최대 = 끝 5초 빼고(7초)",
              loaded["durationMs"] >= 11000 and loaded["max"] == 7 and loaded["sliderMax"] == 7, json.dumps(loaded))
        check("노래를 고르면 슬라이더가 켜짐", loaded["disabled"] is False and loaded["value"] == 0, json.dumps(loaded))

        # 실제 슬라이더 조작(input 이벤트) — 0:03
        mk.evaluate("""() => {
          const el = document.querySelector('#startSec');
          el.value = '3';
          el.dispatchEvent(new Event('input', { bubbles: true }));
        }""")
        mk.wait_for_timeout(120)
        at3 = mk.evaluate("""() => ({
          startMs: RM.start.get(), sec: RM.start.sec(), label: RM.start.label(),
          sliderValue: Number(document.querySelector('#startSec').value),
          chartDur: RM.chartDurationMs(), hint: document.querySelector('#startHint').textContent
        })""")
        print("   · 0:03 으로 옮김: " + json.dumps(at3, ensure_ascii=False))
        check("슬라이더를 옮기면 시작 위치 3,000ms", at3["startMs"] == 3000 and at3["sliderValue"] == 3, json.dumps(at3))
        check("표시가 0:03", at3["label"] == "0:03", at3["label"])
        check("들리는 길이 = 파일 길이 − 시작 위치", at3["chartDur"] <= 9100 and at3["chartDur"] >= 8900,
              str(at3["chartDur"]))

        # 박자는 '시작 위치 기준 0ms' — 노래 5.0초 지점에서 찍으면 2,000ms
        rec = mk.evaluate("""() => {
          const a = document.querySelector('#audio');
          a.pause();
          a.currentTime = 5.0;
          const t = RM.addNote();
          RM.addNote(3500);
          RM.addNote(5000);
          a.currentTime = 0;
          return { first: t, notes: RM.notes(), songMs: RM.songMs() };
        }""")
        print("   · 녹음(상대 시각): " + json.dumps(rec))
        check("노래 5.0초 지점에서 찍으면 박자 2,000ms", rec["first"] == 2000, str(rec["first"]))
        check("박자는 시작 위치 기준 값으로 쌓임", rec["notes"] == [2000, 3500, 5000], str(rec["notes"]))

        chart = mk.evaluate("() => RM.chart()")
        js = mk.evaluate("() => RM.json()")
        print("   · 저장할 차트: " + json.dumps(chart, ensure_ascii=False))
        check("저장 .json 에 startMs 3000", chart.get("startMs") == 3000, json.dumps(chart))
        check("저장 .json 문자열에도 \"startMs\": 3000", '"startMs": 3000' in js, js[:120])
        check("durationMs = 파일 길이 − 시작 위치(≈9,000)",
              isinstance(chart.get("durationMs"), (int, float)) and 8900 <= chart["durationMs"] <= 9100,
              str(chart.get("durationMs")))
        check("박자는 0ms 부터 시작(2,000ms 가 첫 박자)", chart["notes"][0] == 2000, str(chart["notes"]))

        draft = mk.evaluate("() => RM.draft()")
        print("   · 임시 저장: " + json.dumps(draft, ensure_ascii=False)[:200])
        check("임시 저장에도 시작 위치가 들어감", draft and draft.get("startMs") == 3000, json.dumps(draft)[:200])

        # 새로고침해도 시작 위치가 살아남는가
        mk.reload(wait_until="load")
        mk.wait_for_function("() => !!window.RM", timeout=20000)
        mk.wait_for_timeout(300)
        after = mk.evaluate("""() => ({
          startMs: RM.start.get(), label: RM.start.label(), notes: RM.notes().length,
          draft: RM.draft() ? RM.draft().startMs : null
        })""")
        print("   · 새로고침 뒤: " + json.dumps(after, ensure_ascii=False))
        check("새로고침해도 시작 위치 0:03 이 복원됨", after["startMs"] == 3000 and after["label"] == "0:03",
              json.dumps(after))
        check("새로고침해도 찍은 박자 3개가 남음", after["notes"] == 3, str(after["notes"]))

        # 🎮 게임 화면(녹음)도 0:03 부터 — 노래가 실제로 그 지점에서 흐르는가
        mk.set_input_files("#audioFile", wav)
        mk.wait_for_function("() => RM.durationMs() >= 11000", timeout=15000)
        mk.wait_for_timeout(200)
        pv = mk.evaluate("""() => {
          RM.pv.open('record');
          return RM.pv.state();
        }""")
        mk.wait_for_timeout(420)
        pv2 = mk.evaluate("() => RM.pv.state()")
        print("   · 게임 화면(녹음): " + json.dumps({k: pv2.get(k) for k in ("mode", "audioSec", "songMs", "songStartMs", "chartDurationMs", "paused")}, ensure_ascii=False))
        check("게임 화면은 시작 위치(3초)부터 재생", 2.7 <= (pv2.get("audioSec") or 0) <= 4.2, str(pv2.get("audioSec")))
        check("게임 화면의 곡 시각은 0:00 부터", -50 <= (pv2.get("songMs") or 0) <= 1200, str(pv2.get("songMs")))
        check("게임 화면도 시작 위치를 알고 있음", pv2.get("songStartMs") == 3000, str(pv2.get("songStartMs")))
        chip = mk.evaluate("() => document.querySelector('#pvChip').textContent")
        check("게임 화면 머리말이 0:03 부터라고 알려 줌", "0:03" in (chip or ""), str(chip))
        mk.evaluate("() => RM.pv.close(false)")
        mk.wait_for_timeout(250)

        ov_mk = mk.evaluate("""() => ({
          doc: document.documentElement.scrollWidth - innerWidth,
          body: document.body.scrollWidth - innerWidth,
          sliderW: Math.round(document.querySelector('#startSec').getBoundingClientRect().width),
          sliderWrapped: document.querySelector('#startSec').getBoundingClientRect().right <= innerWidth + 1
        })""")
        print("   · 리듬메이커 넘침: " + json.dumps(ov_mk))
        check("리듬메이커 가로 넘침 0", ov_mk["doc"] <= 0 and ov_mk["body"] <= 0, json.dumps(ov_mk))
        check("슬라이더가 화면 안에 있음", ov_mk["sliderW"] > 80 and ov_mk["sliderWrapped"], json.dumps(ov_mk))
        mk.screenshot(path=SHOT_MAKER)
        check("리듬메이커 캡처 저장", os.path.exists(SHOT_MAKER), SHOT_MAKER)
        check("⑨ 리듬메이커 JS 오류 0건", not mkerrs, "; ".join(mkerrs[:3]))
        mctx2.close()

        # ---------------------------------------------------------- 10. 스마트킥이 그 .json 을 쓰는가
        section("10. 스마트킥 — startMs 가 있는 .json 을 불러오면 그 지점부터 재생")
        guide = os.path.join(WS, "tmp", "v81-guide.json")
        with open(guide, "w", encoding="utf-8") as f:
            json.dump(chart, f, ensure_ascii=False, indent=2)
        cctx, cp, cerrs = open_page(browser)
        cp.evaluate("() => { try { SK.stopGame(); } catch (e) {} SK.rhythm.select.open(); }")
        cp.wait_for_timeout(250)
        cp.click("#rselLoad")
        cp.wait_for_timeout(200)
        cp.set_input_files("#rhythmAudioInput", wav)
        cp.wait_for_function("() => !!(SK.App.customRhythm && SK.App.customRhythm.url)", timeout=15000)
        cp.set_input_files("#rhythmChartInput", guide)
        cp.wait_for_function("() => !!(SK.App.customRhythm && SK.App.customRhythm.chart && SK.App.customRhythm.chart.notes.length)",
                             timeout=15000)
        cp.wait_for_timeout(200)
        got = cp.evaluate("""() => {
          const ch = SK.App.customRhythm.chart;
          return { startMs: ch.startMs, durationMs: ch.durationMs, notes: ch.notes.slice(0, 3),
                   title: ch.title, track: SK.App.settings.rhythmTrack };
        }""")
        print("   · 불러온 차트: " + json.dumps(got, ensure_ascii=False))
        check("불러온 .json 의 startMs 가 살아 있음", got["startMs"] == 3000, json.dumps(got))
        check("곡 목록이 내 노래로 바뀜", got["track"] == "custom", str(got["track"]))

        cp.evaluate("() => { document.querySelector('#rhythmLoadModal').classList.remove('show'); SK.rhythm.start({ immediate: true, select: false }); }")
        cp.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=15000)
        cp.wait_for_timeout(700)
        play = cp.evaluate("""() => {
          const a = document.querySelector('#rhythmAudioEl');
          return { startMs: SK.App.run.rhythmChart.startMs, durationMs: SK.App.run.rhythmChart.durationMs,
                   audioSec: Number(a.currentTime) || 0, paused: !!a.paused,
                   songMs: Math.round(SK.rhythm.songMs()) };
        }""")
        print("   · 재생: " + json.dumps(play, ensure_ascii=False))
        check("경기에 쓰는 차트도 startMs 를 들고 있음", play["startMs"] == 3000, json.dumps(play))
        check("실제 노래가 0:03 지점으로 seek 됨(3.0~5.0초)",
              play["paused"] is False and 3.0 <= play["audioSec"] <= 5.0, json.dumps(play))
        check("곡 시각은 0:00 부터 흐름", 0 <= play["songMs"] <= 1500, str(play["songMs"]))
        ov_cp = cp.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        check("스마트킥 경기 화면 가로 넘침 0", ov_cp <= 0, str(ov_cp))
        cp.screenshot(path=SHOT_START_PLAY)
        check("시작 위치 재생 캡처 저장", os.path.exists(SHOT_START_PLAY), SHOT_START_PLAY)
        check("⑩ 스마트킥 JS 오류 0건", not cerrs, "; ".join(cerrs[:3]))
        cctx.close()

        # ---------------------------------------------------------- 리듬메이커 폰
        section("11. 리듬메이커 폰(390×844) — 슬라이더·넘침")
        mctx3, mp2, mp2errs = open_maker(browser, 390, 844, mobile=True)
        mp2.set_input_files("#audioFile", wav)
        mp2.wait_for_function("() => RM.durationMs() >= 11000", timeout=15000)
        mp2.evaluate("""() => {
          const el = document.querySelector('#startSec');
          el.value = '5';
          el.dispatchEvent(new Event('input', { bubbles: true }));
        }""")
        mp2.wait_for_timeout(150)
        mob = mp2.evaluate("""() => {
          const el = document.querySelector('#startSec');
          const r = el.getBoundingClientRect();
          return { startMs: RM.start.get(), label: RM.start.label(), max: RM.start.max(),
                   doc: document.documentElement.scrollWidth - innerWidth,
                   body: document.body.scrollWidth - innerWidth,
                   right: Math.round(r.right), w: Math.round(r.width),
                   chart: RM.chart() };
        }""")
        print("   · 폰: " + json.dumps({k: mob[k] for k in ("startMs", "label", "max", "doc", "body", "w")}, ensure_ascii=False))
        check("폰에서도 시작 위치를 옮길 수 있음", mob["startMs"] == 5000 and mob["label"] == "0:05", json.dumps(mob))
        check("폰 가로 넘침 0", mob["doc"] <= 0 and mob["body"] <= 0, json.dumps(mob))
        check("폰에서 슬라이더가 화면 안(넓이 80px 이상)", mob["w"] > 80 and mob["right"] <= 391, json.dumps(mob))
        mp2.screenshot(path=SHOT_MAKER_MOBILE)
        check("리듬메이커 폰 캡처 저장", os.path.exists(SHOT_MAKER_MOBILE), SHOT_MAKER_MOBILE)
        check("⑪ 폰 JS 오류 0건", not mp2errs, "; ".join(mp2errs[:3]))
        mctx3.close()

        browser.close()

    # ---------------------------------------------------------- 요약
    section("결과")
    passed = sum(1 for _, okc, _ in results if okc)
    failed = [n for n, okc, _ in results if not okc]
    print(f"  총 {len(results)}개 · 통과 {passed} · 실패 {len(failed)}")
    for n in failed:
        print("   ✗ " + n)
    print("\n  캡처: " + ", ".join(p for p in (SHOT_HIT, SHOT_REBOUND, SHOT_MOBILE, SHOT_MAKER,
                                             SHOT_MAKER_MOBILE, SHOT_START_PLAY) if os.path.exists(p)))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
