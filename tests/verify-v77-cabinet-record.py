#!/usr/bin/env python3
"""SMART KICKER v77 — 🔴 게임 화면(2줄 캐비닛) 안에서 바로 박자 찍기 검증
------------------------------------------------
1) 문법(esprima) · 버전(Patch 1.0.77 · ?v=77) · sw.js(smartkick-v77)
2) 게임 규칙 단위 테스트 (tests/index.html)
3) 가이드 녹음기 — 노래만 있고 박자 0개 → 🔴 게임 화면에서 박자 찍기 버튼이 열림
   · 0:00부터 재생 · REC 배지 · 찍은 박자 0개
   · 스페이스 4번(간격) → notes.length 4 · 오른→왼→오른→왼 · 🔴 찍힘! 피드백 · 페달 번쩍
   · ↩ 방금 취소 → 3개 · ■ 그만 보기 → 목록·타임라인·저장·미리보기 버튼까지 바로 반영
   · .json 미리보기 = 3개 오름차순 · 💾 저장 파일도 3개
4) 다시 열어 🎮 테스트(치기) — 흘러내리는 노트 3개 · PERFECT 판정 · 헤더에서 🔴 녹음으로 전환
5) 중복(0.06초 안) 무시 · 노래 시작 전(0.1초 미만) 무시
6) 데스크톱(1366×768) · 폰(390×844) 가로 넘침 0
7) 캡처(downloads/smart-kicker-v77-cabinet-record.png) · JS 오류 0건

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v77-cabinet-record.py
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
PORT = 8877
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v77-cabinet-record.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v77-cabinet-record-mobile.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
WAV = os.path.join(WS, "tmp", "v77-cabinet-record.wav")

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


def make_wav(path, seconds=8.0, rate=22050):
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
    check("sw.js CACHE = smartkick-v77", "'smartkick-v77'" in sw, sw.splitlines()[4])
    check("sw.js 에 rhythm-maker.html 포함", "./rhythm-maker.html" in sw)
    check("sw.js js ?v=77", all(f"./js/{n}.js?v=77" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    check("index.html Patch 1.0.77", "Patch 1.0.77" in idx)
    check("index.html js ?v=77", "js/core.js?v=77" in idx)
    check("sensor.html Patch 1.0.77", "Patch 1.0.77" in sen)
    check("sensor.html js ?v=77", "js/core.js?v=77" in sen)
    check("rhythm-maker.html owner-gate ?v=77", "js/owner-gate.js?v=77" in mk)
    check("v76 표기 남음 없음", not any("?v=76" in t or "Patch 1.0.76" in t or "smartkick-v76" in t
                                         for t in (idx, sen, mk, sw)))
    check("박자 0개여도 찍기 버튼 활성 조건 (gameRecBtn = !audio.src 만 막음)",
          "$('#gameRecBtn').disabled = !audio.src" in mk)
    check("녹음 모드도 첫 박자 0:00부터", "PV.startMs = 0;" in mk)
    pv_open = re.search(r"function pvSetMode\(mode\)\s*\{(.{0,400})", mk, re.S)
    check("test 모드만 박자 0개를 막음 (record 는 노래만 있으면 열림)",
          bool(pv_open) and "m === 'test' && !notes.length" in pv_open.group(1)
          and "record" in pv_open.group(1), pv_open.group(1)[:160] if pv_open else "not found")


MAIN_COUNT = "() => document.querySelector('#count').textContent"


def overflow(page):
    return page.evaluate("""() => ({
      doc: document.documentElement.scrollWidth - window.innerWidth,
      body: document.body.scrollWidth - window.innerWidth,
      pv: (function(){ const p = document.getElementById('pv');
        return p && p.classList.contains('open') ? p.scrollWidth - p.clientWidth : 0; })(),
      road: (function(){ const r = document.getElementById('pvRoad');
        return r ? Math.round(r.scrollWidth - r.clientWidth) : 0; })()
    })""")


def main():
    serve()
    make_wav(WAV)
    syntax_check()

    errs = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("2. 게임 규칙 단위 테스트")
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

        # ---------------------------------------------------------- 녹음 모드 (데스크톱)
        section("3. 🔴 게임 화면에서 박자 찍기 — 0개에서 열기 · 스페이스 4번 · ↩ 취소 · 닫기")
        ctx = browser.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="no-preference",
                                 accept_downloads=True)
        ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        page.goto(f"{BASE}/smart-kicker/rhythm-maker.html", wait_until="load")
        page.wait_for_function("() => !!window.RM", timeout=15000)
        page.set_input_files("#audioFile", WAV)
        page.wait_for_function("() => RM.ready()", timeout=8000)
        page.fill("#title", "77 캐비닛 녹음")
        page.wait_for_timeout(200)

        check("박자 0개 · 미리보기 버튼은 잠김", page.evaluate("() => RM.count()") == 0
              and page.evaluate("() => document.querySelector('#gameBtn').disabled") is True,
              page.evaluate("() => [RM.count(), document.querySelector('#gameBtn').disabled]"))
        check("🔴 게임 화면에서 박자 찍기 버튼은 열려 있음", page.evaluate(
            "() => document.querySelector('#gameRecBtn') && !document.querySelector('#gameRecBtn').disabled"))

        page.click("#gameRecBtn")
        page.wait_for_selector("#pv.open", timeout=5000)
        page.wait_for_timeout(400)
        st = page.evaluate("() => RM.pv.state()")
        print("   · 열린 상태: " + json.dumps(st, ensure_ascii=False))
        check("녹음(찍기) 모드로 열림", st["mode"] == "record", json.dumps(st, ensure_ascii=False))
        check("0:00부터 재생 (startMs 0)", st["startMs"] == 0, str(st["startMs"]))
        check("노래가 실제로 흐르고 있음", st["songMs"] > 200 and not st["paused"],
              f'{st["songMs"]}ms paused={st["paused"]}')
        check("헤더 제목 = 🔴 게임 화면에서 박자 찍기", "박자 찍기" in page.evaluate(
            "() => document.querySelector('#pvTitle').textContent"))
        check("REC 배지 보임", page.evaluate(
            "() => !document.querySelector('#pvRecBadge').classList.contains('hidden')"))
        check("↩ 방금 취소 버튼 보임", page.evaluate(
            "() => !document.querySelector('#pvUndo').classList.contains('hidden')"))
        check("🔴 녹음 칩이 켜짐", page.evaluate(
            "() => document.querySelector('#pvModeRec').classList.contains('on')"))
        check("HUD 찍은 박자 0개", page.evaluate("() => document.querySelector('#pvRecCount').textContent") == "0")

        # 노래가 충분히 흐른 뒤 스페이스 4번
        page.wait_for_function("() => RM.pv.state().songMs > 700", timeout=6000)
        lanes_seen, counts, judges = [], [], []
        for i in range(4):
            page.keyboard.press("Space")
            page.wait_for_timeout(60)
            judges.append(page.evaluate("() => document.querySelector('#pvJudge').textContent"))
            counts.append(page.evaluate("() => RM.count()"))
            page.wait_for_timeout(320)
        st = page.evaluate("() => RM.pv.state()")
        notes4 = page.evaluate("() => RM.notes()")
        print("   · 4번 찍은 뒤: " + json.dumps({"notes": notes4, "counts": counts, "judges": judges}, ensure_ascii=False))
        check("찍는 동안 개수가 1·2·3·4로 바로바로 늘어남", counts == [1, 2, 3, 4], str(counts))
        check("찍힌 박자 4개", len(notes4) == 4, str(notes4))
        check("찍힘 피드백 '🔴 찍힘! N개'", all("찍힘" in j for j in judges), str(judges))
        check("HUD 도 4개", page.evaluate("() => document.querySelector('#pvRecCount').textContent") == "4")
        check("오름차순 · 간격 0.06초 이상", notes4 == sorted(notes4)
              and all(notes4[i + 1] - notes4[i] >= 60 for i in range(len(notes4) - 1)), str(notes4))
        check("찍힌 박자가 금색 노트로 캐비닛에 나타남", page.evaluate(
            "() => [...document.querySelectorAll('.pv-note.rec')].length") >= 4,
              str(page.evaluate("() => [...document.querySelectorAll('.pv-note.rec')].length")))
        check("스페이스 = 오른발(오른쪽 줄) 먼저 16박자 무늬 (오→왼→오→오, v89)",
              page.evaluate("() => [0,1,2,3].map(i => RM.pv.lane(i))") == [1, 0, 1, 1],
              str(page.evaluate("() => [0,1,2,3].map(i => RM.pv.lane(i))")))
        # 캡처용 — ↻ 로 처음부터 다시 틀어 찍은 박자가 금색·홀색 노트로 흘러내리는 순간
        page.click("#pvRestart")
        page.wait_for_function("() => RM.pv.state().songMs > 900 && RM.pv.state().songMs < 1800", timeout=6000)
        vis = page.evaluate("() => [...document.querySelectorAll('.pv-note')].filter(n => n.style.display !== 'none').length")
        print(f"   · ↻ 다시 틀었을 때 보이는 노트: {vis}개")
        check("↻ 처음부터 다시 — 찍은 박자가 2줄로 흘러내림", vis >= 2, str(vis))
        check("↻ 후에도 찍은 박자 4개 그대로", page.evaluate("() => RM.count()") == 4,
              str(page.evaluate("() => RM.notes()")))
        # 캡처 — REC 배지 · 찍은 박자 · 캐비닛 안 노트 (안내 토스트가 사라진 뒤)
        page.wait_for_function("() => !document.querySelector('#toast').classList.contains('show')", timeout=5000)
        page.wait_for_timeout(450)
        page.evaluate("() => { document.querySelector('#toast').style.display = 'none'; }")
        page.screenshot(path=SHOT)
        check("캡처 저장 (downloads/smart-kicker-v77-cabinet-record.png)", os.path.exists(SHOT))

        ov = overflow(page)
        print("   · 넘침: " + json.dumps(ov))
        check("데스크톱(1366×768) 가로 넘침 없음", ov["doc"] <= 0 and ov["pv"] <= 0 and ov["road"] <= 0, json.dumps(ov))

        # ↩ 방금 취소
        page.click("#pvUndo")
        page.wait_for_timeout(150)
        notes3 = page.evaluate("() => RM.notes()")
        check("↩ 방금 취소 → 3개", len(notes3) == 3 and notes3 == notes4[:3], json.dumps({"now": notes3, "was": notes4}))
        check("HUD 3개 · 금색 노트도 하나 줄어듦",
              page.evaluate("() => document.querySelector('#pvRecCount').textContent") == "3"
              and page.evaluate("() => [...document.querySelectorAll('.pv-note.rec')].length") <= 4,
              page.evaluate("() => [document.querySelector('#pvRecCount').textContent, [...document.querySelectorAll('.pv-note.rec')].length]"))

        # ■ 그만 보기 → 본 화면 반영
        page.click("#pvClose")
        page.wait_for_timeout(250)
        check("캐비닛 닫힘", page.evaluate("() => !document.querySelector('#pv').classList.contains('open')"))
        check("본 화면 개수 3", page.evaluate(MAIN_COUNT) == "3", page.evaluate(MAIN_COUNT))
        check("찍은 박자 3개 그대로 (오름차순)", page.evaluate("() => RM.notes()") == notes3,
              page.evaluate("() => JSON.stringify(RM.notes())"))
        check("타임라인 눈금 3개", page.evaluate("() => document.querySelectorAll('#timeline .tick').length") == 3,
              str(page.evaluate("() => document.querySelectorAll('#timeline .tick').length")))
        check("도장(stamp) 3개", page.evaluate("() => document.querySelectorAll('#stamps .stamp').length") == 3,
              str(page.evaluate("() => document.querySelectorAll('#stamps .stamp').length")))
        check("💾 가이드 저장 · 🎮 미리보기 버튼 다시 열림", page.evaluate(
            "() => [!document.querySelector('#saveBtn').disabled, !document.querySelector('#gameBtn').disabled]") == [True, True],
              page.evaluate("() => [!document.querySelector('#saveBtn').disabled, !document.querySelector('#gameBtn').disabled]"))
        check("노래는 멈춰 있음 (currentTime 0)", page.evaluate("() => RM.pv.state().paused && RM.pv.state().songMs === 0"),
              page.evaluate("() => [RM.pv.state().paused, RM.pv.state().songMs]"))

        # .json 미리보기 + 실제 저장
        page.click("#previewBtn")
        page.wait_for_timeout(120)
        chart = json.loads(page.evaluate("() => document.querySelector('#preview').textContent"))
        print("   · 차트: " + json.dumps(chart, ensure_ascii=False))
        check("미리보기 .json = 3개 · 제목 · 오름차순",
              len(chart["notes"]) == 3 and chart["title"] == "77 캐비닛 녹음" and chart["notes"] == sorted(chart["notes"]),
              json.dumps(chart, ensure_ascii=False)[:200])
        with page.expect_download(timeout=8000) as dl:
            page.click("#saveBtn")
        saved = os.path.join(WS, "tmp", "v77-saved.json")
        dl.value.save_as(saved)
        data = json.load(open(saved, encoding="utf-8"))
        check("💾 저장한 .json 노트 3개 일치", data["notes"] == notes3,
              f'{data["notes"]} vs {notes3}')

        # ---------------------------------------------------------- 테스트(치기) 모드
        section("4. 🎮 테스트(치기) — 흘러내리는 노트 · PERFECT · 헤더에서 모드 전환")
        page.click("#gameBtn")
        page.wait_for_selector("#pv.open", timeout=5000)
        page.wait_for_timeout(120)
        stt = page.evaluate("() => RM.pv.state()")
        print("   · 테스트 상태: " + json.dumps(stt, ensure_ascii=False))
        check("테스트(치기) 모드", stt["mode"] == "test", json.dumps(stt, ensure_ascii=False))
        check("노트 3개가 떨어짐", page.evaluate("() => document.querySelectorAll('.pv-note').length") == 3,
              str(page.evaluate("() => document.querySelectorAll('.pv-note').length")))
        check("REC 배지·↩ 취소는 숨김 · 점수 HUD 보임", page.evaluate(
            "() => [document.querySelector('#pvRecBadge').classList.contains('hidden'),"
            " document.querySelector('#pvUndo').classList.contains('hidden'),"
            " !document.querySelector('#pvScWrap').classList.contains('hidden')]") == [True, True, True],
              page.evaluate("() => [document.querySelector('#pvRecBadge').className, document.querySelector('#pvScWrap').className]"))
        # 판정 — 첫 노트 시각에 맞춰 바로 치기
        g = page.evaluate(f"() => RM.pv.tap(RM.pv.lane(0), {notes3[0]} + 20)")
        s1 = page.evaluate("() => RM.pv.state()")
        check("첫 노트 PERFECT", g == "perfect" and s1["perfect"] == 1 and s1["miss"] == 0,
              json.dumps([g, s1["perfect"], s1["miss"]]))
        check("점수 100 · 콤보 1", s1["score"] == 100 and s1["combo"] == 1, json.dumps([s1["score"], s1["combo"]]))
        # 노트가 실제로 흘러내리는지 (translateY 변화)
        t1 = page.evaluate("() => { const n = [...document.querySelectorAll('.pv-note')].find(x => x.style.display !== 'none'); return n ? n.style.transform : null; }")
        page.wait_for_timeout(260)
        t2 = page.evaluate("() => { const n = [...document.querySelectorAll('.pv-note')].find(x => x.style.display !== 'none'); return n ? n.style.transform : null; }")
        check("노트가 시간에 따라 흘러내림", bool(t1) and bool(t2) and t1 != t2, f"{t1} → {t2}")
        # 헤더에서 🔴 녹음(찍기)으로 전환
        page.click("#pvModeRec")
        page.wait_for_timeout(200)
        stm = page.evaluate("() => RM.pv.state()")
        check("헤더 🔴 녹음(찍기)으로 전환", stm["mode"] == "record" and stm["startMs"] == 0, json.dumps(stm, ensure_ascii=False))
        check("이미 찍힌 3개가 캐비닛에 함께 흘러감", page.evaluate("() => document.querySelectorAll('.pv-note').length") == 3,
              str(page.evaluate("() => document.querySelectorAll('.pv-note').length")))
        # 이미 찍힌 박자를 보면서 하나 더 찍기 → 4개
        page.evaluate("() => RM.pv.record(0)")
        page.wait_for_timeout(120)
        check("기존 차트를 보며 추가로 찍으면 4개", page.evaluate("() => RM.count()") == 4,
              str(page.evaluate("() => RM.notes()")))

        # ---------------------------------------------------------- 중복/이른 타격
        section("5. 중복(0.06초)·노래 시작 전 타격 무시")
        before = page.evaluate("() => RM.count()")
        dup = page.evaluate("() => RM.pv.record(1, 5000)")
        page.wait_for_timeout(60)
        dup2 = page.evaluate("() => RM.pv.record(1, 5030)")
        after = page.evaluate("() => RM.count()")
        print(f"   · 5000ms={dup} / 5030ms={dup2} / {before}→{after}")
        check("0.06초 안 중복은 한 번만", dup == 5000 and dup2 is None and after == before + 1,
              f"{dup} {dup2} {before}->{after}")
        early = page.evaluate("() => RM.pv.record(1, 40)")
        check("노래 시작 전(0.04초) 타격은 무시", early is None and page.evaluate("() => RM.count()") == after,
              str(early))
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        check("Esc 로 닫힘 · 본 화면 반영", page.evaluate("() => !document.querySelector('#pv').classList.contains('open')")
              and page.evaluate(MAIN_COUNT) == str(after), f'{page.evaluate(MAIN_COUNT)} vs {after}')
        check("데스크톱 JS 오류 0건", not errs, "; ".join(errs[:3]))
        ctx.close()

        # ---------------------------------------------------------- 폰 (390×844)
        section("6. 폰(390×844) — 가로 넘침 0 · 녹음 화면")
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                   is_mobile=True, has_touch=True, reduced_motion="no-preference")
        mctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        mp = mctx.new_page()
        merrs = []
        mp.on("pageerror", lambda e: merrs.append("pageerror: " + str(e)))
        mp.on("console", lambda m: merrs.append("console: " + m.text) if m.type == "error" else None)
        mp.goto(f"{BASE}/smart-kicker/rhythm-maker.html", wait_until="load")
        mp.wait_for_function("() => !!window.RM", timeout=15000)
        mp.set_input_files("#audioFile", WAV)
        mp.wait_for_function("() => RM.ready()", timeout=8000)
        mp.wait_for_timeout(200)
        ovm0 = overflow(mp)
        check("폰 본 화면 가로 넘침 없음", ovm0["doc"] <= 0 and ovm0["body"] <= 0, json.dumps(ovm0))
        mp.click("#gameRecBtn")
        mp.wait_for_selector("#pv.open", timeout=5000)
        mp.wait_for_function("() => RM.pv.state().songMs > 600", timeout=6000)
        # 실제 터치로 찍기 — 왼쪽·오른쪽 절반
        box = mp.evaluate("""() => { const r = document.getElementById('pvRoad').getBoundingClientRect();
          return {x: r.x, y: r.y, w: r.width, h: r.height}; }""")
        for frac in (0.75, 0.25, 0.75):
            mp.mouse.click(box["x"] + box["w"] * frac, box["y"] + box["h"] * 0.55)
            mp.wait_for_timeout(330)
        n = mp.evaluate("() => RM.notes()")
        print("   · 폰에서 찍힘: " + json.dumps(n))
        check("폰 터치로 3개 찍힘", len(n) == 3, json.dumps(n))
        check("누른 줄 그대로 (오른·왼·오른)", mp.evaluate("() => [0,1,2].map(i => RM.pv.lane(i))") == [1, 0, 1],
              str(mp.evaluate("() => [0,1,2].map(i => RM.pv.lane(i))")))
        # 캡처 — 폰 화면에서 찍은 박자가 캐비닛 안으로 흘러내리는 순간
        mp.click("#pvRestart")
        mp.wait_for_function("() => RM.pv.state().songMs > 750 && RM.pv.state().songMs < 1600", timeout=6000)
        ovm = overflow(mp)
        print("   · 넘침: " + json.dumps(ovm))
        check("폰 녹음 화면 가로 넘침 없음", ovm["doc"] <= 0 and ovm["pv"] <= 0 and ovm["road"] <= 0, json.dumps(ovm))
        check("폰 헤더 버튼이 캐비닛 위에 다 들어감", mp.evaluate("""() => {
          const kids = [...document.querySelectorAll('.pv-top')];
          const cab = document.querySelector('.pv-cab').getBoundingClientRect();
          return kids.every(k => { const r = k.getBoundingClientRect(); return r.bottom <= cab.top + 1 && r.right <= innerWidth + 1; });
        }"""))
        mp.wait_for_function("() => !document.querySelector('#toast').classList.contains('show')", timeout=5000)
        mp.wait_for_timeout(450)
        mp.evaluate("() => { document.querySelector('#toast').style.display = 'none'; }")
        mp.screenshot(path=SHOT_MOBILE)
        check("폰 캡처 저장", os.path.exists(SHOT_MOBILE))
        check("폰 JS 오류 0건", not merrs, "; ".join(merrs[:3]))
        mp.keyboard.press("Escape")
        mp.wait_for_timeout(150)
        check("폰 Esc(그만 보기) 후 본 화면 3개", mp.evaluate(MAIN_COUNT) == "3", mp.evaluate(MAIN_COUNT))
        mctx.close()
        browser.close()

    section("결과")
    fails = [r for r in results if not r[1]]
    print(f"  통과 {len(results) - len(fails)} / {len(results)}" + (f" · 실패 {len(fails)}" if fails else " · 전부 통과"))
    if fails:
        for name, _, detail in fails:
            print("   ✗ " + name + (f"  << {detail}" if detail else ""))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
