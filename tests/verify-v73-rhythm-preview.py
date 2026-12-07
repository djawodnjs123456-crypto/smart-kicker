#!/usr/bin/env python3
"""SMART KICKER v73 — 🎮 박자 찍기 '게임 화면 미리보기' 검증
------------------------------------------------
1) 문법(esprima) · 버전(Patch 1.0.73 · ?v=73) · sw.js(smartkick-v73)
2) 게임 규칙 단위 테스트 (tests/index.html)
3) rhythm-maker.html — 노래 불러오기 · 박자 5개
4) 🎮 게임 화면 미리보기 — 2줄 · 2.0초 낙하 · 홍/청 번갈아 · 노트가 아래로 떨어짐
5) 화면 터치 판정 — PERFECT / GOOD popup · 빈 타격 벌점 없음 · 놓친 노트 MISS
6) 🔔 박자 틱 토글
7) ■ 그만 보기 — 노래 정지 · 찍은 박자 5개 그대로 · .json 미리보기/저장 그대로 동작
8) 모바일 390x844 · 데스크톱 1366x768 — 가로 넘침 0 · 캐비닛이 화면 안
9) 홈(index.html) 회귀 — Patch 1.0.73 · 리듬 카드 · 가이드 버튼
10) 캡처 · JS 오류 0건

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v73-rhythm-preview.py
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
PORT = 8873
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v73-rhythm-preview.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v73-rhythm-preview-mobile.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
WAV = os.path.join(WS, "tmp", "v73-preview.wav")
NOTES = [1000, 2000, 3000, 4000, 5000]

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
    for f in ("js/core.js", "js/sfx.js", "js/sensor-core.js", "js/owner-gate.js", "sw.js"):
        try:
            esprima.parseScript(open(os.path.join(ROOT, f), encoding="utf-8").read())
            check(f"{f} 문법 통과", True)
        except Exception as e:
            check(f"{f} 문법 통과", False, str(e))

    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    check("sw.js CACHE = smartkick-v73", "'smartkick-v73'" in sw, sw.splitlines()[3])
    check("sw.js 에 rhythm-maker.html 포함", "./rhythm-maker.html" in sw)
    check("sw.js js ?v=73", all(f"./js/{n}.js?v=73" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    check("index.html Patch 1.0.73", "Patch 1.0.73" in idx)
    check("index.html js ?v=73", "js/core.js?v=73" in idx)
    check("sensor.html Patch 1.0.73", "Patch 1.0.73" in sen)
    check("sensor.html js ?v=73", "js/core.js?v=73" in sen)
    check("rhythm-maker.html owner-gate ?v=73", "js/owner-gate.js?v=73" in mk)
    check("rhythm-maker.html 🎮 게임 화면 미리보기 버튼", 'id="gameBtn"' in mk and "🎮 게임 화면 미리보기" in mk)
    check("rhythm-maker.html 에는 ?v=72 없음", "?v=72" not in mk and "?v=72" not in idx and "?v=72" not in sen)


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

        # ---------------------------------------------------------- 미리보기 기능
        section("3. 🎮 게임 화면 미리보기 — 노트 2줄 낙하 · 판정")
        ctx = browser.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="no-preference")
        ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        mp = ctx.new_page()
        mp.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        mp.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        mp.goto(f"{BASE}/smart-kicker/rhythm-maker.html", wait_until="load")
        mp.wait_for_function("() => !!window.RM", timeout=15000)
        check("녹음기: owner-gate 뒤에 열림", mp.evaluate("() => !!document.querySelector('.wrap')"))
        check("게임 미리보기 버튼 — 처음엔 잠김", mp.evaluate("() => document.querySelector('#gameBtn').disabled"))

        mp.set_input_files("#audioFile", WAV)
        mp.wait_for_function("() => RM.ready()", timeout=8000)
        mp.fill("#title", "12월 음악몸풀기")
        mp.evaluate(f"() => {{ {json.dumps(NOTES)}.forEach(function (t) {{ RM.addNote(t); }}); }}")
        cnt = mp.evaluate("() => RM.count()")
        check("박자 5개 기록", cnt == 5, str(cnt))
        check("게임 미리보기 버튼 — 박자 있으면 열림", not mp.evaluate("() => document.querySelector('#gameBtn').disabled"))

        mp.click("#gameBtn")
        mp.wait_for_selector("#pv.open", timeout=5000)
        st = mp.evaluate("() => RM.pv.state()")
        print("   · 미리보기 상태: " + json.dumps(st, ensure_ascii=False))
        check("미리보기 열림", st["open"] is True)
        check("2줄 · 2.0초 낙하 (게임 '중간'과 같은 값)", st["lanes"] == 2 and st["approachMs"] == 2000, json.dumps(st))
        check("판정 폭 PERFECT 180ms · GOOD 320ms", st["perfectMs"] == 180 and st["goodMs"] == 320, json.dumps(st))
        check("미리보기 노트 5개", st["notes"] == 5, str(st["notes"]))
        check("처음부터 재생 (첫 박자 1초)", st["startMs"] == 0, str(st["startMs"]))

        lanes = mp.evaluate("""() => [...document.querySelectorAll('.pv-note')].map(n => n.style.left)""")
        print("   · 노트 줄 위치: " + json.dumps(lanes))
        check("노트가 홍/청 두 줄로 섞여 (오른발 먼저 · 2연타 혼합, v89)",
              lanes == ["56%", "6%", "56%", "56%", "6%"], json.dumps(lanes))
        check("줄 구분선 2칸", mp.evaluate("() => document.querySelectorAll('#pvLanes .pv-lane').length") == 2)
        check("히트 페달 2칸 (홍·청)", mp.evaluate("() => document.querySelectorAll('#pvHitbar i').length") == 2)

        # 판정 — 노트 시각을 넘겨서 deterministic 하게
        g1 = mp.evaluate("() => RM.pv.tap(0, 1005)")
        j1 = mp.evaluate("() => ({ t: document.querySelector('#pvJudge').textContent, c: document.querySelector('#pvJudge').className })")
        s1 = mp.evaluate("() => RM.pv.state()")
        check("홍줄 1000ms 노트 +5ms → PERFECT", g1 == "perfect", str(g1))
        check("PERFECT popup 이 화면에 뜸", j1["t"] == "PERFECT" and "show" in j1["c"] and "perfect" in j1["c"], json.dumps(j1))
        check("PERFECT 점수 100 · 콤보 1", s1["perfect"] == 1 and s1["score"] == 100 and s1["combo"] == 1, json.dumps(s1))
        g2 = mp.evaluate("() => RM.pv.tap(1, 2210)")
        j2 = mp.evaluate("() => document.querySelector('#pvJudge').textContent")
        s2 = mp.evaluate("() => RM.pv.state()")
        check("청줄 2000ms 노트 +210ms → GOOD", g2 == "good", str(g2))
        check("GOOD popup", j2 == "GOOD", j2)
        check("GOOD 점수 +50 · 콤보 2", s2["good"] == 1 and s2["score"] == 150 and s2["combo"] == 2, json.dumps(s2))
        g3 = mp.evaluate("() => RM.pv.tap(0, 3000)")
        s3 = mp.evaluate("() => RM.pv.state()")
        check("홍줄 3000ms 노트 → PERFECT", g3 == "perfect", str(g3))
        check("점수 250 · 콤보 3", s3["score"] == 250 and s3["combo"] == 3, json.dumps(s3))
        empty = mp.evaluate("() => RM.pv.tap(0, 4500)")
        s4 = mp.evaluate("() => RM.pv.state()")
        check("빈 타격은 벌점 없음", empty is None and s4["score"] == 250 and s4["miss"] == 0, json.dumps([empty, s4]))

        # 노트가 실제로 아래로 떨어지는지 (↻ 처음부터 → 위치 비교)
        mp.click("#pvRestart")
        mp.wait_for_timeout(250)
        y1 = mp.evaluate("""() => {
          var n = [...document.querySelectorAll('.pv-note')].find(e => e.style.display !== 'none');
          return n ? n.getBoundingClientRect().top : null; }""")
        mp.wait_for_timeout(420)
        y2 = mp.evaluate("""() => {
          var n = [...document.querySelectorAll('.pv-note')].find(e => e.style.display !== 'none');
          return n ? n.getBoundingClientRect().top : null; }""")
        print(f"   · 노트 y: {y1} → {y2}")
        check("노트가 아래로 떨어짐 (속도 = 2.0초 낙하)", y1 is not None and y2 is not None and y2 > y1 + 20, f"{y1} -> {y2}")
        check("미리보기 다시 시작 — 점수 초기화", mp.evaluate("() => RM.pv.state().score") == 0)

        # 놓친 노트는 MISS
        mp.wait_for_function("() => RM.pv.state().miss >= 3", timeout=15000)
        s5 = mp.evaluate("() => RM.pv.state()")
        print("   · 4.5초 뒤 상태: " + json.dumps(s5, ensure_ascii=False))
        check("놓친 노트 3개 이상 MISS", s5["miss"] >= 3, json.dumps(s5))
        check("MISS 는 콤보를 끊음", s5["combo"] == 0, json.dumps(s5))

        # 🔔 박자 틱 토글
        check("박자 틱 기본 켜짐", mp.evaluate("() => document.querySelector('#pvTick').checked && RM.pv.state().tick"))
        mp.click("#pvTick")
        check("박자 틱 끄기", mp.evaluate("() => !RM.pv.state().tick"))
        mp.click("#pvTick")
        check("박자 틱 다시 켜기", mp.evaluate("() => RM.pv.state().tick"))

        # 캡처 — 노트가 떨어지는 순간 + PERFECT 판정
        mp.click("#pvRestart")
        mp.wait_for_timeout(950)
        mp.evaluate("() => RM.pv.tap(0, 1000)")
        mp.wait_for_timeout(130)
        mp.screenshot(path=SHOT)
        check("캡처 저장", os.path.exists(SHOT))

        # ■ 그만 보기 — 기록으로 복귀
        mp.click("#pvClose")
        mp.wait_for_timeout(200)
        stc = mp.evaluate("() => RM.pv.state()")
        check("미리보기 닫힘", stc["open"] is False and not mp.evaluate("() => document.querySelector('#pv').classList.contains('open')"))
        check("노래 정지 · 처음 위치", mp.evaluate("() => document.querySelector('#audio').paused && document.querySelector('#audio').currentTime < 0.05"))
        check("찍은 박자 5개 그대로", mp.evaluate("() => RM.notes()") == NOTES,
              mp.evaluate("() => JSON.stringify(RM.notes())"))
        check("화면 카운트도 5개", mp.evaluate("() => document.querySelector('#count').textContent") == "5")
        check("페이지 스크롤 잠금 해제", mp.evaluate("() => document.body.style.overflow === ''"))

        # 기존 버튼 회귀
        mp.evaluate("() => RM.addNote(6000)")   # 미리보기 뒤에도 편집이 이어짐
        check("닫은 뒤에도 박자 추가 가능", mp.evaluate("() => RM.count()") == 6, str(mp.evaluate("() => RM.count()")))
        mp.click("#testBtn")
        mp.wait_for_timeout(350)
        mp.evaluate("() => RM.stop()")
        check("▶ 테스트 재생 그대로 동작", mp.evaluate("() => document.querySelector('#audio').paused"))
        mp.click("#previewBtn")
        pvjson = mp.evaluate("() => document.querySelector('#preview').classList.contains('hidden')")
        check("👀 저장 내용 미리보기 그대로 동작", pvjson is False)
        with mp.expect_download(timeout=8000) as dl:
            mp.click("#saveBtn")
        saved = json.load(open(dl.value.path(), encoding="utf-8"))
        check("💾 .json 저장 — 6개 박자 그대로", saved.get("notes") == mp.evaluate("() => RM.notes()"), json.dumps(saved.get("notes")))

        # ---------------------------------------------------------- 넘침 없음
        section("4. 데스크톱 · 모바일 — 가로 넘침 0 · 캐비닛이 화면 안")
        def open_preview(page, w, h):
            page.wait_for_function("() => !!window.RM", timeout=15000)
            page.set_input_files("#audioFile", WAV)
            page.wait_for_function("() => RM.ready()", timeout=8000)
            page.evaluate(f"() => {{ {json.dumps(NOTES)}.forEach(function (t) {{ RM.addNote(t); }}); }}")
            page.click("#gameBtn")
            page.wait_for_selector("#pv.open", timeout=5000)
            page.wait_for_timeout(300)
            return page.evaluate("""() => {
              const road = document.querySelector('#pvRoad').getBoundingClientRect();
              const top = document.querySelector('.pv-top');
              const inner = document.querySelector('.pv-inner');
              return {
                winW: window.innerWidth, winH: window.innerHeight,
                docW: document.documentElement.scrollWidth,
                road: { x: Math.round(road.x), y: Math.round(road.y), w: Math.round(road.width), h: Math.round(road.height),
                        right: Math.round(road.right), bottom: Math.round(road.bottom) },
                topOverflow: top.scrollWidth - top.clientWidth,
                innerOverflow: inner.scrollWidth - inner.clientWidth,
                cabW: Math.round(document.querySelector('.pv-cab').getBoundingClientRect().width)
              };
            }""")

        desk = open_preview(mp, 1366, 768)
        print("   · 1366x768: " + json.dumps(desk, ensure_ascii=False))
        check("1366x768: 가로 넘침 0", desk["docW"] <= desk["winW"] + 1 and desk["topOverflow"] <= 1 and desk["innerOverflow"] <= 1, json.dumps(desk))
        check("1366x768: 캐비닛이 화면 안", desk["road"]["x"] >= -1 and desk["road"]["right"] <= desk["winW"] + 1 and desk["road"]["bottom"] <= desk["winH"] + 1, json.dumps(desk["road"]))
        check("1366x768: 노트 판이 9:14 세로 비율", abs(desk["road"]["w"] / desk["road"]["h"] - 9 / 14) < 0.03, json.dumps(desk["road"]))
        mp.click("#pvClose")
        check("데스크톱: JS 오류 0건", not errs, "; ".join(errs[:3]))
        ctx.close()

        mctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=False, has_touch=True, reduced_motion="no-preference")
        mctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        mob = mctx.new_page()
        merrs = []
        mob.on("pageerror", lambda e: merrs.append("pageerror: " + str(e)))
        mob.on("console", lambda m: merrs.append("console: " + m.text) if m.type == "error" else None)
        mob.goto(f"{BASE}/smart-kicker/rhythm-maker.html", wait_until="load")
        mobe = open_preview(mob, 390, 844)
        print("   · 390x844: " + json.dumps(mobe, ensure_ascii=False))
        check("390x844: 가로 넘침 0", mobe["docW"] <= mobe["winW"] + 1 and mobe["topOverflow"] <= 1 and mobe["innerOverflow"] <= 1, json.dumps(mobe))
        check("390x844: 캐비닛이 화면 안", mobe["road"]["x"] >= -1 and mobe["road"]["right"] <= mobe["winW"] + 1 and mobe["road"]["bottom"] <= mobe["winH"] + 1, json.dumps(mobe["road"]))
        # 터치(포인터)로 판정
        mob.wait_for_timeout(700)
        mob.evaluate("() => RM.pv.restart()")
        mob.wait_for_timeout(900)
        mob.click("#pvRoad", position={"x": 90, "y": 300})
        mob.click("#pvRoad", position={"x": 290, "y": 300})
        check("모바일: 화면 터치로 타격(빈 타격도 오류 없음)", not merrs, "; ".join(merrs[:2]))
        mob.evaluate("() => RM.pv.restart()")
        mob.wait_for_timeout(950)
        mob.evaluate("() => RM.pv.tap(1, 2000)")
        mob.wait_for_timeout(130)
        mob.screenshot(path=SHOT_MOBILE)
        check("모바일 캡처 저장", os.path.exists(SHOT_MOBILE))
        mob.click("#pvClose")
        check("390x844: JS 오류 0건", not merrs, "; ".join(merrs[:3]))
        mctx.close()

        # ---------------------------------------------------------- 홈 회귀
        section("5. 홈(index.html) 회귀 — Patch 1.0.73 · 리듬 카드")
        hctx = browser.new_context(viewport={"width": 1366, "height": 768})
        hctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        home = hctx.new_page()
        herrs = []
        home.on("pageerror", lambda e: herrs.append("pageerror: " + str(e)))
        home.goto(f"{BASE}/smart-kicker/index.html", wait_until="load")
        home.wait_for_function("() => window.SK && SK.App", timeout=25000)
        home.wait_for_timeout(600)
        info = home.evaluate("""() => ({
          patch: (document.querySelector('#patchRefresh') || {}).textContent || '',
          cards: document.querySelectorAll('.mode-card').length,
          rhythm: !!document.querySelector('.mode-card.rhythm'),
          maker: (document.querySelector('#btnRhythmMaker') || {}).tagName || '',
          href: (document.querySelector('#btnRhythmMaker') || {}).getAttribute ? document.querySelector('#btnRhythmMaker').getAttribute('href') : ''
        })""")
        print("   · 홈: " + json.dumps(info, ensure_ascii=False))
        check("홈 Patch 1.0.73", "1.0.73" in info["patch"], info["patch"])
        check("홈 리듬 카드 · 가이드 버튼 그대로", info["cards"] == 7 and info["rhythm"] and info["maker"] == "BUTTON", json.dumps(info))
        check("홈 JS 오류 0건", not herrs, "; ".join(herrs[:2]))
        home.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
        hctx.close()

        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, ok, d in results if not ok]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT, SHOT_MOBILE)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
