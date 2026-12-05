#!/usr/bin/env python3
"""SMART KICKER v62 — 🎵 리듬 발차기 1·2·3줄 난이도 · 짧은 블록 노트 · 🔥 케이팝 43초 검증
------------------------------------------------
1) 문법(esprima) · 버전 배지 · sw.js 캐시/에셋 (🔥 케이팝 43초 음원 포함)
2) 게임 규칙 단위 테스트 (tests/index.html)
3) 홈 7카드 배치 — 1920x1080 / 1366x768 / 390x844 (겹침·가로스크롤·잘림 없음)
4) 리듬 발차기 2인 대결 — 리듬스타 캐비닛(9:14) 2대 나란히, 노트 낙하, 키보드 판정
   PERFECT/GOOD/MISS · 점수 · 콤보 · 배수 · 게이지 · LED 점수판 · 빔
4b) 🎚 난이도 1·2·3줄 — 짧은 블록 노트 폭(46/38/28%) · 줄 구분선 · 히트 페달 칸 수 ·
    규칙적인 줄 배치(무작위 아님) · 맞은 줄에서만 빔 · 어느 줄이든 판정은 발차기 시각 하나
4c) 🔥 케이팝 43초 — 카드·퀵바 선택 · 37박자/45초 차트 · 135 BPM 8분음표 그리드(444.3ms) ·
    실제 음원 재생(src·길이 45초·재생 진행) · sw.js 캐시 에셋
5) 싱크 조절 ±300ms — 늦은 타격 +100 → PERFECT, 버튼 ±50, localStorage 저장
6) 1인 단독 — 캐비닛 1대 가운데, 9:14 비율
7) 결과 화면 — 점수/PERFECT/GOOD/MISS/최대콤보/정확도 + 승자 배너
8) 가이드 박자 찍기(rhythm-maker.html) — 노래 불러오기 · 박자 · 취소 · .json 저장
9) sensor.html — ph === 'rhythm' 로 타격 전송 (전광판 점수 반영)
10) JS 오류 0건 · 스크린샷 · 테스트 방 정리

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v62-rhythm-lanes.py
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
PORT = 8862
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9862"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v62-rhythm-play.png")
SHOT_MAKER = os.path.join(SHOTS, "smart-kicker-v62-rhythm-maker.png")
SHOT_SOLO = os.path.join(SHOTS, "smart-kicker-v62-rhythm-solo.png")
SHOT_HOME_MOBILE = os.path.join(SHOTS, "smart-kicker-v62-home-mobile.png")
SHOT_LANES = os.path.join(SHOTS, "smart-kicker-v62-rhythm-lanes.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
WAV = os.path.join(WS, "tmp", "v62-guide.wav")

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
    check("sw.js CACHE = smartkick-v62", "'smartkick-v62'" in sw, sw.splitlines()[3])
    check("sw.js 에 rhythm-maker.html 포함", "./rhythm-maker.html" in sw)
    check("sw.js js ?v=62", all(f"./js/{n}.js?v=62" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    check("index.html Patch 1.0.62", "Patch 1.0.62" in idx)
    check("index.html js/core.js?v=62", "js/core.js?v=62" in idx)
    check("sensor.html js/core.js?v=62", "js/core.js?v=62" in sen)
    check("sensor.html Patch 1.0.62", "Patch 1.0.62" in sen)
    check("rhythm-maker.html owner-gate 보호", "js/owner-gate.js" in mk)
    check("index.html 리듬 카드 7번째", idx.count('class="mode-card') == 7, str(idx.count('class="mode-card')))
    check("index.html 가이드 녹음기 링크 버튼", 'id="btnRhythmMaker"' in idx and "rhythm-maker.html" in idx)
    check("sw.js 에 🔥 케이팝 43초 음원 포함", "./audio/kpop-max-43s.mp3" in sw)
    kpop = os.path.join(ROOT, "audio", "kpop-max-43s.mp3")
    check("케이팝 음원 파일 있음(600KB~1.2MB)",
          os.path.exists(kpop) and 600_000 < os.path.getsize(kpop) < 1_200_000,
          str(os.path.getsize(kpop) if os.path.exists(kpop) else "missing"))
    check("index.html 리듬 카드에 케이팝 칩", 'data-set="rhythmTrack"' in idx and 'data-v="kpop"' in idx)
    core_js = open(os.path.join(ROOT, "js", "core.js"), encoding="utf-8").read()
    check("core.js 내장 곡 kpop(135 BPM · 45초 · 37박자)",
          "id: 'kpop'" in core_js and "durationMs: 45000" in core_js and "14610" in core_js and "43045" in core_js)


def main():
    srv = serve()
    make_wav(WAV)
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("2. 게임 규칙 단위 테스트")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        terrs = []
        tp.on("pageerror", lambda e: terrs.append(str(e)))
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=40000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 600개 이상", summ and summ["total"] >= 600, str(summ and summ["total"]))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        # ---------------------------------------------------------- 홈 7카드
        section("3. 홈 7카드 배치 (1920 · 1366 · 390)")
        layouts = {}
        for w, h, tag in ((1920, 1080, "desktop"), (1366, 768, "projector"), (390, 844, "mobile")):
            ctx = browser.new_context(viewport={"width": w, "height": h}, reduced_motion="no-preference")
            ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
            page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
            page.wait_for_function("() => window.SK && SK.App", timeout=20000)
            page.wait_for_timeout(500)
            info = page.evaluate("""() => {
              const home = document.querySelector('#home');
              const cards = [...document.querySelectorAll('.mode-card')].map(c => {
                const r = c.getBoundingClientRect();
                return { mode: c.dataset.mode, x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
                         bottom: Math.round(r.bottom), right: Math.round(r.right) };
              });
              let overlap = 0;
              for (let i = 0; i < cards.length; i++) for (let j = i + 1; j < cards.length; j++) {
                const a = cards[i], b = cards[j];
                const ix = Math.max(0, Math.min(a.right, b.right) - Math.max(a.x, b.x));
                const iy = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y));
                if (ix > 1 && iy > 1) overlap++;
              }
              return { cards, overlap,
                docW: document.documentElement.scrollWidth, winW: window.innerWidth,
                homeScroll: home.scrollHeight, homeClient: home.clientHeight,
                rhythmCard: !!document.querySelector('.mode-card.rhythm'),
                rhythmBtn: !!document.querySelector('#btnRhythmMaker') };
            }""")
            layouts[tag] = info
            modes = [c["mode"] for c in info["cards"]]
            check(f"{tag} {w}x{h}: 카드 7개", len(info["cards"]) == 7, str(len(info["cards"])))
            check(f"{tag}: 리듬 카드 포함", "rhythm" in modes, str(modes))
            check(f"{tag}: 카드 겹침 없음", info["overlap"] == 0, str(info["overlap"]))
            check(f"{tag}: 가로 스크롤 없음", info["docW"] <= info["winW"] + 1, f"{info['docW']} > {info['winW']}")
            check(f"{tag}: 카드가 화면 안(가로)", all(c["x"] >= -1 and c["right"] <= w + 1 for c in info["cards"]))
            if tag != "mobile":
                check(f"{tag}: 세로 스크롤 없이 7카드", info["homeScroll"] <= info["homeClient"] + 1,
                      f"{info['homeScroll']} > {info['homeClient']}")
                check(f"{tag}: 카드가 한 화면 안", all(c["bottom"] <= h for c in info["cards"]),
                      str(max(c["bottom"] for c in info["cards"])))
            else:
                page.screenshot(path=SHOT_HOME_MOBILE)
            check(f"{tag}: 리듬 카드에 가이드 버튼", info["rhythmBtn"])
            check(f"{tag}: JS 오류 0건", not errs, "; ".join(errs[:2]))
            page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            ctx.close()

        # ---------------------------------------------------------- 2인 대결
        section("4. 리듬 발차기 — 2인 대결 (리듬스타 캐비닛)")
        ctx = browser.new_context(viewport={"width": 1600, "height": 900}, reduced_motion="no-preference")
        ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        page.wait_for_function("() => window.SK && SK.App", timeout=20000)
        page.evaluate(HELPERS)
        page.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
        page.wait_for_timeout(500)
        has_db = page.evaluate("() => !!SK.App.db")
        print("   · Firebase: " + str(has_db))

        page.evaluate("() => { SK.rhythm.sync(0); }")
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true })")
        page.wait_for_timeout(600)
        check("2인: 카드 두 대 표시", page.evaluate("() => getComputedStyle(document.querySelector('#rhythmCabBlue')).display !== 'none'"))
        cab = page.evaluate(CAB_PROBE)
        print("   · 캐비닛: " + json.dumps(cab, ensure_ascii=False))
        check("2인: 9:14 세로 비율 (홍)", abs(cab["red"]["w"] / cab["red"]["h"] - 9 / 14) < 0.02, str(cab["red"]))
        check("2인: 9:14 세로 비율 (청)", abs(cab["blue"]["w"] / cab["blue"]["h"] - 9 / 14) < 0.02, str(cab["blue"]))
        check("2인: 나란히 (청이 홍 오른쪽)", cab["blue"]["x"] > cab["red"]["right"] - 2, json.dumps(cab))
        check("2인: 같은 크기", abs(cab["red"]["w"] - cab["blue"]["w"]) <= 1 and abs(cab["red"]["h"] - cab["blue"]["h"]) <= 1, json.dumps(cab))
        check("2인: 화면 안에 들어옴", cab["red"]["x"] >= 0 and cab["blue"]["right"] <= cab["vw"] and cab["blue"]["bottom"] <= cab["vh"],
              json.dumps(cab))
        check("2인: 캐비닛 폭 300~400", 300 <= cab["red"]["w"] <= 400, str(cab["red"]["w"]))
        st = page.evaluate("() => SK.rhythm.state()")
        print("   · 시작 상태: " + json.dumps({k: st.get(k) for k in ("phase", "solo", "track", "notes", "songMs")}, ensure_ascii=False))
        check("2인: 곡 노트 40개 이상", st["notes"] >= 40, str(st["notes"]))
        check("2인: 데모 비트 차트", "기본 비트" in (st["title"] or ""), st["title"])
        check("2인: 카운트다운 → 시작", page.evaluate("() => SK.App.run.phase") in ("countdown", "running"),
              page.evaluate("() => SK.App.run.phase"))
        # 골드 프레임 · LED · 게이지 · 피버
        look = page.evaluate("""() => {
          const f = document.querySelector('#rhythmCabRed .rc-frame');
          const led = document.querySelector('#rhythmScoreRed');
          const g = document.querySelector('#rhythmGaugeRed');
          const cs = getComputedStyle(f);
          return { bg: cs.backgroundImage, led: led.textContent, ledFont: getComputedStyle(led).fontFamily,
                   gauge: g ? g.children.length : 0, road: !!document.querySelector('#rhythmRoadRed'),
                   notes: document.querySelectorAll('#rhythmNotesRed .rc-note').length };
        }""")
        print("   · 캐비닛: " + json.dumps({k: look[k] for k in ("led", "gauge", "notes")}, ensure_ascii=False))
        check("LED 점수판 7자리(zero-pad)", re.fullmatch(r"\d{7}", look["led"] or "") is not None, look["led"])
        check("오른쪽 세로 게이지 20칸", look["gauge"] == 20, str(look["gauge"]))
        check("노트 요소 생성", look["notes"] >= 40, str(look["notes"]))

        # 시작까지 대기
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=12000)
        page.wait_for_timeout(600)
        # 실제 키보드(스페이스) 한 번 — 키 경로 확인
        page.keyboard.press("Space")
        page.wait_for_timeout(250)
        hits0 = page.evaluate("() => { const h = SK.App.data.red && SK.App.data.red.hits || {}; return Object.keys(h).length; }")
        check("키보드 Space 로 타격 기록", hits0 > 0, str(hits0))

        # 정밀 자동 타격 (앱의 키보드 핸들러를 그대로 사용) — 6개 중 5개, 하나는 일부러 건너뜀
        page.evaluate("() => Promise.all([rhythmAutoHit('red', 7, { skipIndex: 3 }), rhythmAutoHit('blue', 5, {})])")
        stat = page.evaluate("() => SK.rhythm.state()")
        ui = page.evaluate("""() => ({
          led: document.querySelector('#rhythmScoreRed').textContent,
          combo: document.querySelector('#rhythmComboRed').textContent,
          mult: document.querySelector('#rhythmMultRed').className,
          judge: document.querySelector('#rhythmJudgeRed').textContent,
          stats: document.querySelector('#rhythmStatRed').textContent,
          acc: document.querySelector('#rhythmAccRed').textContent
        })""")
        page.screenshot(path=SHOT_PLAY)
        r, b = stat["red"], stat["blue"]
        print("   · 홍: " + json.dumps({k: r[k] for k in ("score", "perfect", "good", "miss", "maxCombo", "accuracy")}, ensure_ascii=False))
        print("   · 청: " + json.dumps({k: b[k] for k in ("score", "perfect", "good", "miss", "maxCombo")}, ensure_ascii=False))
        check("홍: PERFECT 로 판정", r["perfect"] >= 1, str(r["perfect"]))
        check("홍: 점수 발생", r["score"] > 0, str(r["score"]))
        check("홍: 콤보 발생", r["maxCombo"] >= 2, str(r["maxCombo"]))
        check("홍: 건너뛴 노트는 MISS", r["miss"] >= 1, str(r["miss"]))
        check("청: 점수 발생", b["score"] > 0, str(b["score"]))
        print("   · 화면: " + json.dumps(ui, ensure_ascii=False))
        check("LED 점수가 실제 점수로 갱신", ui["led"] == str(r["score"]).zfill(7), ui["led"])
        check("COMBO 숫자 표시", ui["combo"].isdigit() and int(ui["combo"]) >= 2, ui["combo"])
        check("PERFECT/GOOD/MISS 판정 문구", ui["judge"] in ("PERFECT", "GOOD", "MISS"), ui["judge"])
        check("P/G/M 카운터 표시", "P " in ui["stats"] and "M " in ui["stats"], ui["stats"])

        # 빈 타격은 벌점 없음 — 노트가 4초 떨어진 시험용 차트로 확인
        page.evaluate("""() => SK.rhythm.start({ immediate: true, chart: {
          title: '빈 타격 시험', track: 'custom', bpm: 120, durationMs: 9000, offsetMs: 0, notes: [2000, 6000], demo: true
        } })""")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=12000)
        page.wait_for_timeout(2700)
        empty = page.evaluate("""() => {
          const b = SK.rhythm.judge('red');
          const song = SK.rhythm.songMs();
          SK.testHit('red');
          return new Promise(function (resolve) {
            setTimeout(function () {
              const a = SK.rhythm.judge('red');
              resolve({ song: Math.round(song),
                        before: { score: b.score, miss: b.miss, combo: b.combo },
                        after: { score: a.score, miss: a.miss, combo: a.combo } });
            }, 150);
          });
        }""")
        print("   · 빈 타격: " + json.dumps(empty, ensure_ascii=False))
        check("빈 타격(노트 없음)은 점수·콤보·MISS 변화 없음",
              empty and empty["before"] == empty["after"],
              json.dumps(empty, ensure_ascii=False))
        # 시험용 차트는 끝까지 두 노트만 (한 타격이 두 노트를 먹지 않음)
        alone = page.evaluate("""() => {
          const C = window.GameCore;
          const rows = C.judgeRhythm([1000, 1200], [{ t: 101040 }], 100000, { now: 99999 });
          return rows.map(r => r.grade);
        }""")
        check("한 타격은 가장 가까운 노트 하나만 판정(중복 MISS 없음)", alone == ["perfect", "miss"], str(alone))

        # ---------------------------------------------------------- 난이도 1·2·3줄
        section("4b. 난이도 1·2·3줄 — 짧은 블록 노트 · 줄 구분선 · 히트 페달")
        page.evaluate("() => SK.rhythm.sync(0)")
        page.evaluate("() => SK.rhythm.startVersus({ immediate: false })")
        page.wait_for_timeout(400)
        chips = page.evaluate("""() => [...document.querySelectorAll('.mode-card.rhythm [data-set="rhythmLanes"] .opt')].map(b => b.textContent)""")
        check("리듬 카드 난이도 칩 = 초급 1줄 / 중급 2줄 / 상급 3줄", chips == ["초급 1줄", "중급 2줄", "상급 3줄"], str(chips))
        check("기본 난이도 = 중급 2줄", page.evaluate("() => SK.rhythm.lanes()") == 2, str(page.evaluate("() => SK.rhythm.lanes()")))
        page.click('[data-quick="rhythmLanes"][data-v="3"]')
        page.wait_for_timeout(350)
        check("퀵바 [상급 3줄] → 3줄", page.evaluate("() => SK.rhythm.lanes()") == 3)
        page.click('[data-quick="rhythmLanes"][data-v="1"]')
        page.wait_for_timeout(350)
        check("퀵바 [초급 1줄] → 1줄", page.evaluate("() => SK.rhythm.lanes()") == 1)
        page.click('[data-quick="rhythmLanes"][data-v="2"]')
        page.wait_for_timeout(350)
        check("퀵바 [중급 2줄] → 2줄", page.evaluate("() => SK.rhythm.lanes()") == 2)
        page.click('[data-quick="rhythmLanes"][data-v="3"]')
        page.wait_for_timeout(350)
        check("난이도가 localStorage 에 저장",
              page.evaluate("() => { try { return JSON.parse(localStorage.getItem('sk_settings_v1') || '{}').rhythmLanes; } catch (e) { return null; } }") == 3,
              str(page.evaluate("() => { try { return JSON.parse(localStorage.getItem('sk_settings_v1') || '{}').rhythmLanes; } catch (e) { return null; } }")))
        page.evaluate("() => document.getElementById('btnStart').click()")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=14000)
        page.wait_for_timeout(500)

        lane_expect = {1: (46, [0, 0, 0, 0, 0, 0]), 2: (38, [0, 1, 0, 1, 0, 1]), 3: (28, [0, 1, 2, 1, 0, 1])}
        for n in (1, 2, 3):
            page.click(f'[data-quick="rhythmLanes"][data-v="{n}"]')
            page.wait_for_timeout(450)
            lay = page.evaluate("() => SK.rhythm.notesLayout('red')")
            want_w, want_lanes = lane_expect[n]
            shown = [x for x in lay["notes"] if x["shown"]]
            print(f"   · {n}줄: " + json.dumps({k: lay[k] for k in ("lanes", "pads", "dividers", "roadW")}, ensure_ascii=False)
                  + f" 폭 {lay['notes'][0]['wPct']}% 높이 {shown[0]['h'] if shown else '-'}px")
            check(f"{n}줄: 노트 줄 {n}개", lay["lanes"] == n, str(lay["lanes"]))
            check(f"{n}줄: 히트 페달 {n}칸", lay["pads"] == n, str(lay["pads"]))
            check(f"{n}줄: 세로 구분선 {n}칸", lay["dividers"] == n, str(lay["dividers"]))
            check(f"{n}줄: 짧은 막대 폭 {want_w}%", all(abs(x["wPct"] - want_w) < 0.5 for x in lay["notes"]), str(lay["notes"][0]["wPct"]))
            check(f"{n}줄: 줄 배치 {want_lanes}", [x["lane"] for x in lay["notes"][:6]] == want_lanes,
                  str([x["lane"] for x in lay["notes"][:6]]))
            center_ok = all(abs(x["leftPct"] + want_w / 2 - (x["lane"] + 0.5) * 100 / n) < 0.5 for x in lay["notes"])
            check(f"{n}줄: 막대가 줄 가운데", center_ok, json.dumps(lay["notes"][:3], ensure_ascii=False))
            if shown:
                check(f"{n}줄: 두툼한 높이(14~22px)", all(14 <= x["h"] <= 22 for x in shown), str([x["h"] for x in shown][:4]))
                check(f"{n}줄: 긴 막대(70%) 아님", all(x["wPct"] <= 46 for x in shown), str([x["wPct"] for x in shown][:4]))

        # 어느 줄에서 떨어져도 판정은 발차기 시각 하나 — 왼쪽/오른쪽 노트 모두 PERFECT
        lanes_judge = page.evaluate("""() => new Promise(resolve => {
          const run = SK.App.run, ch = SK.rhythm.chart();
          const C = window.GameCore;
          const song = SK.now() - run.startAt;
          const idxL = ch.notes.findIndex((n, i) => n > song + 500 && C.rhythmLaneAt(i, 3) === 0);
          const idxR = ch.notes.findIndex((n, i) => n > song + 500 && C.rhythmLaneAt(i, 3) === 2);
          const snap = () => { const s = SK.rhythm.judge('red'); return { perfect: s.perfect, miss: s.miss }; };
          const hitAt = (idx) => new Promise(done => {
            setTimeout(() => {
              const before = snap();
              document.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', code: 'Space', bubbles: true }));
              setTimeout(() => done({ before, after: snap() }), 90);
            }, Math.max(0, run.startAt + ch.notes[idx] - SK.now()));
          });
          hitAt(idxL).then((dl) => hitAt(idxR).then((dr) => {
            resolve({ idxL, idxR,
                      laneL: C.rhythmLaneAt(idxL, 3), laneR: C.rhythmLaneAt(idxR, 3),
                      deltaL: { perfect: dl.after.perfect - dl.before.perfect, miss: dl.after.miss - dl.before.miss },
                      deltaR: { perfect: dr.after.perfect - dr.before.perfect, miss: dr.after.miss - dr.before.miss },
                      beamLeft: document.querySelector('#rhythmBeamRed').style.left,
                      padsOn: [...document.querySelectorAll('#rhythmHitbarRed i')].map(x => x.classList.contains('on')) });
          }));
        })""")
        print("   · 줄별 판정: " + json.dumps(lanes_judge, ensure_ascii=False))
        check("왼쪽(0번) 줄 노트를 치면 PERFECT", lanes_judge["laneL"] == 0 and lanes_judge["deltaL"]["perfect"] == 1
              and lanes_judge["deltaL"]["miss"] == 0, json.dumps(lanes_judge))
        check("오른쪽(2번) 줄 노트를 치면 똑같이 PERFECT", lanes_judge["laneR"] == 2 and lanes_judge["deltaR"]["perfect"] == 1
              and lanes_judge["deltaR"]["miss"] == 0, json.dumps(lanes_judge))
        check("빔이 마지막으로 맞춘 오른쪽 줄에서 솟음", abs(float((lanes_judge["beamLeft"] or "0%").replace("%", "")) - 2 * 100 / 3) < 0.6,
              str(lanes_judge["beamLeft"]))
        check("히트 페달이 맞은 줄에서 켜짐", lanes_judge["padsOn"] and lanes_judge["padsOn"][2] is True, str(lanes_judge["padsOn"]))

        # ---------------------------------------------------------- 🔥 케이팝 43초
        section("4c. 🔥 케이팝 43초 — 내장 실음원 곡")
        quick_chips = page.evaluate("""() => [...document.querySelectorAll('#quickSet [data-quick="rhythmTrack"]')].map(b => b.dataset.v)""")
        check("퀵바에 kpop 곡 있음", "kpop" in quick_chips, str(quick_chips))
        page.evaluate("() => SK.rhythm.startVersus({ immediate: false })")
        page.wait_for_timeout(300)
        page.click('[data-quick="rhythmTrack"][data-v="kpop"]')
        page.wait_for_timeout(300)
        kst = page.evaluate("() => SK.rhythm.state()")
        kch = page.evaluate("() => SK.rhythm.chart()")
        print("   · 케이팝 차트: " + json.dumps({k: kch[k] for k in ("title", "durationMs", "bpm", "track")}, ensure_ascii=False))
        check("퀵바에서 kpop 곡 선택", kst["track"] == "kpop", str(kst["track"]))
        check("케이팝 제목 표시", "케이팝" in (kch["title"] or ""), kch["title"])
        check("케이팝 37박자 그대로", len(kch["notes"]) == 37, str(len(kch["notes"])))
        check("케이팝 곡 길이 45초", kch["durationMs"] == 45000, str(kch["durationMs"]))
        check("케이팝 첫 박 14.6초 · 끝 박 43.0초",
              abs(kch["notes"][0] - 14610) <= 5 and abs(kch["notes"][-1] - 43045) <= 5,
              f"{kch['notes'][0]} ~ {kch['notes'][-1]}")
        diffs = [kch["notes"][i + 1] - kch["notes"][i] for i in range(len(kch["notes"]) - 1)]
        off_grid = [d for d in diffs if abs(d - round(d / 444.3) * 444.3) > 3]
        check("135 BPM 그리드(444.3ms 배수)로 정리됨", not off_grid, str(off_grid[:5]))
        check("정리 후에도 한 박(444ms)·두 박(888ms) 리듬 유지",
              all(abs(d - 444.3) < 3 or abs(d - 888.6) < 3 for d in diffs), str(sorted(set(diffs))[:8]))
        page.click('[data-quick="rhythmLanes"][data-v="3"]')
        page.wait_for_timeout(250)
        page.evaluate("() => document.getElementById('btnStart').click()")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=14000)
        page.wait_for_timeout(1600)
        aud = page.evaluate("""() => {
          const a = document.getElementById('rhythmAudioEl');
          return { src: a.getAttribute('src'), cur: +a.currentTime.toFixed(2), dur: +(a.duration || 0).toFixed(1),
                   paused: a.paused, muted: a.muted, ready: a.readyState };
        }""")
        print("   · 음원: " + json.dumps(aud, ensure_ascii=False))
        check("실제 MP3 를 재생(kpop-max-43s.mp3)", str(aud["src"]).endswith("audio/kpop-max-43s.mp3"), str(aud["src"]))
        check("음원 길이 45.0초", abs(aud["dur"] - 45.0) < 0.2, str(aud["dur"]))
        check("재생 중(멈춤·음소거 아님)", aud["paused"] is False and aud["muted"] is False and aud["cur"] > 0.3, json.dumps(aud))
        check("음원 로드 완료(readyState 4)", aud["ready"] == 4, str(aud["ready"]))
        # 첫 박(14.6초)이 들릴 때까지 기다린 뒤, 박자에 맞춰 쳐서 PERFECT 인지
        page.wait_for_timeout(13500)
        kres = page.evaluate("""() => new Promise(resolve => {
          const run = SK.App.run, ch = SK.rhythm.chart();
          const song = SK.now() - run.startAt;
          const idx = ch.notes.findIndex(n => n > song + 400);
          const s0 = SK.rhythm.judge('red');
          setTimeout(() => {
            document.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', code: 'Space', bubbles: true }));
            setTimeout(() => {
              const s1 = SK.rhythm.judge('red');
              resolve({ idx, note: ch.notes[idx], perfectBefore: s0.perfect, perfectAfter: s1.perfect,
                        audio: +document.getElementById('rhythmAudioEl').currentTime.toFixed(2) });
            }, 120);
          }, Math.max(0, run.startAt + ch.notes[idx] - SK.now()));
        })""")
        print("   · 첫 박 판정: " + json.dumps(kres, ensure_ascii=False))
        check("음원 첫 박(14.6초)에 맞춰 치면 PERFECT", kres["perfectAfter"] > kres["perfectBefore"], json.dumps(kres))
        check("음원과 박자가 같이 흐름(14.5~17초)", 14.4 <= kres["audio"] <= 17.5, str(kres["audio"]))
        page.screenshot(path=SHOT_LANES)
        check("3줄 스크린샷 저장", os.path.exists(SHOT_LANES) and os.path.getsize(SHOT_LANES) > 20000, str(SHOT_LANES))

        section("5. 싱크 조절 (±300ms · 50ms 버튼 · 저장)")
        core = page.evaluate("""() => {
          const C = window.GameCore;
          const late = 102250;   /* 곡 2.0초 노트를 250ms 늦게 찍은 타격 */
          return {
            plus: C.judgeRhythm([2000], [{ t: late }], 100000, { sync: 150, now: 5000 })[0].grade,
            none: C.judgeRhythm([2000], [{ t: late }], 100000, { sync: 0, now: 5000 })[0].grade,
            minus: C.judgeRhythm([2000], [{ t: 101750 }], 100000, { sync: -250, now: 5000 })[0].grade,
            clampHi: C.sanitizeRhythmSync(9999),
            clampLo: C.sanitizeRhythmSync(-9999),
            max: C.RHYTHM_SYNC_MAX
          };
        }""")
        print("   · 코어: " + json.dumps(core, ensure_ascii=False))
        check("싱크 +150 이면 250ms 늦은 타격도 PERFECT", core["plus"] == "perfect", core["plus"])
        check("싱크 0 이면 같은 타격은 GOOD", core["none"] == "good", core["none"])
        check("싱크 -250 이면 250ms 빠른 타격도 PERFECT", core["minus"] == "perfect", core["minus"])
        check("싱크 범위 ±300", core["max"] == 300 and core["clampHi"] == 300 and core["clampLo"] == -300, json.dumps(core))
        page.evaluate("() => SK.rhythm.sync(0)")
        step = page.evaluate("""() => {
          const before = SK.rhythm.sync();
          const hit = () => document.querySelector('[data-quick="rhythmSyncStep"][data-v="1"]');
          const mis = () => document.querySelector('[data-quick="rhythmSyncStep"][data-v="-1"]');
          hit().click(); const a = SK.rhythm.sync();
          hit().click(); const b = SK.rhythm.sync();
          mis().click(); const c = SK.rhythm.sync();
          return { before, a, b, c, label: document.querySelector('[data-rhythm-sync]').textContent };
        }""")
        print("   · ±50 버튼: " + json.dumps(step, ensure_ascii=False))
        check("퀵바 +50 버튼", step["a"] == 50 and step["b"] == 100, json.dumps(step))
        check("퀵바 −50 버튼", step["c"] == 50, json.dumps(step))
        check("현재 싱크 표시", step["label"] == "+50ms", step["label"])
        page.evaluate("() => SK.rhythm.sync(150)")
        page.wait_for_timeout(200)
        saved = page.evaluate("() => { try { return JSON.parse(localStorage.getItem('sk_settings_v1') || '{}').rhythmSync; } catch (e) { return null; } }")
        if saved is None:
            saved = page.evaluate("() => { try { const k = Object.keys(localStorage).find(k => /sk|kick/i.test(k)); return k ? JSON.parse(localStorage.getItem(k) || '{}').rhythmSync : null; } catch (e) { return null; } }")
        check("싱크가 localStorage 에 저장", saved == 150, str(saved))

        section("7. 결과 화면")
        page.evaluate("() => SK.rhythm.finish()")
        page.wait_for_timeout(900)
        res = page.evaluate("() => SK.rhythm.lastResult()")
        check("결과: 모드 rhythm", res and res.get("mode") == "rhythm", str(res and res.get("mode")))
        check("결과: 점수·판정 수 포함", res and "score" in res["red"] and "perfect" in res["red"], str(res and res["red"])[:120])
        panel = page.evaluate("""() => ({
          done: document.body.classList.contains('rhythm-done'),
          title: document.querySelector('#rrTitle').textContent,
          sub: document.querySelector('#rrSub').textContent,
          score: document.querySelector('#rrScoreRed').textContent,
          perfect: document.querySelector('#rrPerfectRed').textContent,
          good: document.querySelector('#rrGoodRed').textContent,
          miss: document.querySelector('#rrMissRed').textContent,
          combo: document.querySelector('#rrComboRed').textContent,
          acc: document.querySelector('#rrAccRed').textContent,
          bar: document.querySelector('#rbTitle').textContent
        })""")
        print("   · 결과: " + json.dumps(panel, ensure_ascii=False))
        check("결과 패널 표시", panel["done"])
        check("결과: 승자 배너", ("승리" in panel["title"]) or ("동점" in panel["title"]), panel["title"])
        check("결과: PERFECT/GOOD/MISS/콤보/정확도", panel["perfect"].isdigit() and panel["good"].isdigit()
              and panel["miss"].isdigit() and panel["combo"].isdigit() and panel["acc"].endswith("%"),
              json.dumps(panel, ensure_ascii=False))
        check("결과: 아래 결과바 문구", any(w in panel["bar"] for w in ("리듬", "홍코너", "청코너", "동점")), panel["bar"])

        # ---------------------------------------------------------- 1인 단독
        section("6. 1인 단독 — 캐비닛 1대 가운데 + 자동/1인/2인 토글")
        page.evaluate("() => SK.startGame('rhythm', { rhythmSolo: false })")
        page.wait_for_timeout(500)
        page.click('[data-quick="solo"][data-v="1"]')
        page.wait_for_timeout(500)
        check("퀵바 🙋 1인(단독) 칩 → 1인 레인", page.evaluate("() => SK.rhythm.state().solo"))
        solo = page.evaluate(CAB_PROBE)
        print("   · 캐비닛: " + json.dumps(solo, ensure_ascii=False))
        check("1인: 청코너 캐비닛 숨김", solo["blue"]["w"] == 0, str(solo["blue"]))
        check("1인: 9:14 세로 비율", abs(solo["red"]["w"] / solo["red"]["h"] - 9 / 14) < 0.02, str(solo["red"]))
        check("1인: 가운데 정렬", abs((solo["red"]["x"] + solo["red"]["w"] / 2) - solo["vw"] / 2) <= 3, json.dumps(solo["red"]))
        check("1인: 폭 300~400", 300 <= solo["red"]["w"] <= 400, str(solo["red"]["w"]))
        page.click('[data-quick="solo"][data-v="0"]')
        page.wait_for_timeout(400)
        two = page.evaluate(CAB_PROBE)
        check("퀵바 🔴🔵 2인 칩 → 캐비닛 두 대", two["blue"]["w"] > 100 and not page.evaluate("() => SK.rhythm.state().solo"), json.dumps(two, ensure_ascii=False))
        page.click('[data-quick="solo"][data-v="1"]')
        page.wait_for_timeout(400)
        check("다시 🙋 1인 칩 → 한 대", page.evaluate("() => SK.rhythm.state().solo"))
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=14000)
        page.wait_for_timeout(400)
        page.evaluate("() => rhythmAutoHit('red', 6, {})")
        page.wait_for_timeout(200)
        page.screenshot(path=SHOT_SOLO)
        ss = page.evaluate("() => SK.rhythm.state()")
        check("1인: 점수 발생", ss["red"]["score"] > 0, str(ss["red"]["score"]))

        # ---------------------------------------------------------- 센서
        section("9. sensor.html — ph === 'rhythm'")
        check("sensor.html 에 rhythm 모드 판정", "m === 'rhythm'" in open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read())
        check("sensor.html 타격 전송에 rhythm 포함",
              re.search(r"ph === 'speed' \|\| ph === 'relay' \|\| ph === 'ranking' \|\| ph === 'run' \|\| ph === 'rhythm'",
                        open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()) is not None)
        if has_db:
            sp = ctx.new_page()
            sp.on("pageerror", lambda e: errs.append("sensor pageerror: " + str(e)))
            sp.goto(f"{BASE}/smart-kicker/sensor.html?team=blue&room={ROOM}", wait_until="load")
            sp.wait_for_function("() => window.SKSensor && window.SKSensor.App.db", timeout=15000)
            page.evaluate("() => SK.rhythm.startVersus({ immediate: true })")
            page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=12000)
            sp.wait_for_timeout(400)
            ph = sp.evaluate("() => SKSensor.phase()")
            print("   · 센서 단계: " + str(ph))
            check("센서가 rhythm 단계를 인식", ph == "rhythm", str(ph))
            before_b = page.evaluate("() => { const h = SK.App.data.blue && SK.App.data.blue.hits || {}; return Object.keys(h).length; }")
            sp.evaluate("() => SKSensor.hit()")
            sp.wait_for_timeout(1200)
            after_b = page.evaluate("() => { const h = SK.App.data.blue && SK.App.data.blue.hits || {}; return Object.keys(h).length; }")
            check("센서 타격이 전광판 hits 로 전송", after_b > before_b, f"{before_b} → {after_b}")
            sp.close()
        else:
            print("   · Firebase 없음 — 정적 확인만")

        # ---------------------------------------------------------- 가이드 녹음기
        section("8. 가이드 박자 찍기 (rhythm-maker.html)")
        mp = ctx.new_page()
        mp.on("pageerror", lambda e: errs.append("maker pageerror: " + str(e)))
        mp.goto(f"{BASE}/smart-kicker/rhythm-maker.html", wait_until="load")
        mp.wait_for_function("() => !!window.RM", timeout=15000)
        check("녹음기: owner-gate 뒤에 열림", mp.evaluate("() => !!document.querySelector('.wrap')"))
        mp.set_input_files("#audioFile", WAV)
        mp.wait_for_function("() => RM.ready()", timeout=8000)
        mp.fill("#title", "12월 음악몸풀기")
        mp.evaluate("() => { RM.addNote(1000); RM.addNote(2000); RM.addNote(2050); RM.addNote(3000); }")
        cnt = mp.evaluate("() => RM.count()")
        check("박자 3개 기록(60ms 중복 제거)", cnt == 3, str(cnt))
        mp.evaluate("() => RM.undo()")
        check("마지막 취소", mp.evaluate("() => RM.count()") == 2)
        mp.evaluate("() => RM.addNote(3000)")
        data = mp.evaluate("() => RM.chart()")
        print("   · 저장 데이터: " + json.dumps(data, ensure_ascii=False))
        check("가이드 형식(title/durationMs/offsetMs/notes)", set(["title", "durationMs", "offsetMs", "notes"]).issubset(data.keys()), str(data.keys()))
        check("가이드 제목", data.get("title") == "12월 음악몸풀기", str(data.get("title")))
        check("가이드 노트 [1000,2000,3000]", data.get("notes") == [1000, 2000, 3000], str(data.get("notes")))
        check("가이드 offsetMs 0", data.get("offsetMs") == 0)
        check("가이드 길이 5초 이상", data.get("durationMs", 0) > 5000, str(data.get("durationMs")))
        # 큰 버튼(포인터)으로도 찍힘
        mp.evaluate("() => { document.querySelector('#audio').currentTime = 4.2; }")
        mp.evaluate("() => { const b = document.querySelector('#tapBtn'); b.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true })); }")
        check("큰 버튼(터치)으로 박자 추가", mp.evaluate("() => RM.count()") == 4, str(mp.evaluate("() => RM.count()")))
        mp.evaluate("() => { document.querySelector('#audio').currentTime = 4.8; }")
        mp.click("h1")
        mp.keyboard.press("Space")
        check("스페이스바로 박자 추가", mp.evaluate("() => RM.count()") == 5, str(mp.evaluate("() => RM.count()")))
        mp.evaluate("() => RM.test()")
        mp.wait_for_timeout(300)
        mp.evaluate("() => RM.stop()")
        with mp.expect_download(timeout=8000) as dl:
            mp.click("#saveBtn")
        d = dl.value
        path = d.path()
        saved_json = json.load(open(path, encoding="utf-8"))
        print("   · 내려받은 파일: " + str(d.suggested_filename) + " · " + json.dumps(saved_json, ensure_ascii=False)[:160])
        check("저장 파일 이름 .json", str(d.suggested_filename).endswith(".json"), d.suggested_filename)
        check("저장 파일 내용 = 화면 데이터", saved_json.get("notes") == mp.evaluate("() => RM.chart().notes"), json.dumps(saved_json)[:160])
        check("저장 파일에 5개 박자", len(saved_json.get("notes", [])) == 5, str(len(saved_json.get("notes", []))))
        mp.evaluate("() => { RM.reset(); }")
        check("전체 지우기", mp.evaluate("() => RM.count()") == 0)
        mp.evaluate("() => { const a = document.querySelector('#audio'); a.currentTime = 1.4; }")
        mp.evaluate("() => { RM.addNote(1400); RM.addNote(2200); RM.addNote(3100); RM.addNote(4000); }")
        mp.wait_for_timeout(200)
        mp.evaluate("() => window.scrollTo(0, 0)")
        mp.wait_for_timeout(150)
        mp.screenshot(path=SHOT_MAKER, full_page=True)
        check("녹음기 JS 오류 0건", not [e for e in errs if "maker" in e], str([e for e in errs if "maker" in e][:2]))
        mp.close()

        section("11. 기존 모드 회귀 (스피드)")
        page.bring_to_front()
        page.wait_for_timeout(300)
        page.evaluate("() => SK.solo.setLock('')")   # 6절에서 고른 1인 고정을 풀고 자동으로
        page.evaluate("() => SK.startGame('speed', { immediate: true, duration: 10 })")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=12000)
        page.wait_for_timeout(300)
        page.evaluate("() => document.activeElement && document.activeElement.blur")
        page.keyboard.press("Space")
        page.wait_for_timeout(400)
        sp = page.evaluate("() => ({ score: document.querySelector('#scoreRed').textContent, mode: document.querySelector('#cMode').textContent })")
        print("   · 스피드 상태: " + json.dumps(page.evaluate("() => ({ phase: SK.App.run && SK.App.run.phase, startAt: SK.App.run && SK.App.run.startAt, now: SK.now(), local: Object.keys(SK.App.local.hits.red||{}).length, data: Object.keys((SK.App.data.red&&SK.App.data.red.hits)||{}).length, active: document.activeElement && document.activeElement.id })"), ensure_ascii=False))
        check("회귀: 스피드 발차기가 그대로 동작", sp["score"] == "1" and "스피드" in sp["mode"], json.dumps(sp, ensure_ascii=False))
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)
        check("회귀: 리듬 → 메인 복귀 시 리듬 클래스 정리",
              page.evaluate("() => !document.body.classList.contains('mode-rhythm')"))

        section("10. 정리")
        check("JS 오류 0건", not errs, "; ".join(errs[:4]))
        if has_db:
            page.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
            page.wait_for_timeout(200)
            page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            page.wait_for_timeout(600)
            left = page.evaluate("() => SK.App.roomRef.once('value').then(s => s.val())")
            left = left or {}
            check("테스트 방 정리(결과·타격 삭제)", left.get("result") is None and not (left.get("red") or {}).get("hits"),
                  str(left)[:160])
        ctx.close()
        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, okk, d in results if not okk]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_PLAY, SHOT_LANES, SHOT_SOLO, SHOT_MAKER, SHOT_HOME_MOBILE)))
    sys.exit(1 if failed else 0)


HELPERS = r"""
window.__sensorPings = window.__sensorPings || {};
window.clearTestRoom = function () {
  try {
    if (SK.App.roomRef) SK.App.roomRef.update({
      state: { mode: 'speed', phase: 'idle', updatedAt: SK.now(), matchId: '' },
      red: null, blue: null, result: null, settings: null, presets: null,
      trigger: { cmd: 'reset', at: SK.now(), seq: 99 }
    });
  } catch (e) {}
};
/* 실제 키보드 핸들러(document keydown)를 그대로 타격 신호로 씁니다.
   delayMs 뒤에 차도록 예약해서 싱크 오차 없이 판정을 확인합니다. */
window.rhythmAutoHit = function (team, count, opts) {
  opts = opts || {};
  return new Promise(function (resolve) {
    var run = SK.App.run;
    if (!run || run.mode !== 'rhythm') { resolve(0); return; }
    var ch = SK.rhythm.chart();
    var song = SK.now() - run.startAt;
    var list = ch.notes.filter(function (n) { return n > song + 260; }).slice(0, count);
    if (!list.length) { resolve(0); return; }
    var left = list.length;
    list.forEach(function (n, i) {
      if (opts.skipIndex !== undefined && i === opts.skipIndex) { left--; if (left === 0) resolve(list.length); return; }
      var at = run.startAt + n;
      var delay = Math.max(0, at - SK.now());
      setTimeout(function () {
        var key = team === 'blue' ? 'b' : ' ';
        document.dispatchEvent(new KeyboardEvent('keydown', { key: key, code: team === 'blue' ? 'KeyB' : 'Space', bubbles: true }));
        left--;
        if (left <= 0) setTimeout(function () { resolve(list.length); }, 60);
      }, delay);
    });
  });
};
/* 빈 타격 시험: 노트와 600ms 이상 떨어진 순간에 한 번 차 보고, 판정 변화를 돌려줍니다 */
window.rhythmEmptyKick = function () {
  return new Promise(function (resolve) {
    var run = SK.App.run;
    if (!run || run.mode !== 'rhythm') { resolve(null); return; }
    var ch = SK.rhythm.chart();
    var t0 = Date.now();
    (function step() {
      var song = SK.now() - run.startAt;
      var near = ch.notes.reduce(function (m, n) { return Math.min(m, Math.abs(n - song)); }, 1e9);
      if (near > 600 || Date.now() - t0 > 15000) {
        var before = SK.rhythm.judge('red');
        var hitAt = SK.now() - run.startAt;
        SK.testHit('red');
        setTimeout(function () {
          var after = SK.rhythm.judge('red');
          resolve({ near: Math.round(near), song: Math.round(hitAt), gapOk: near > 600,
                    before: { score: before.score, miss: before.miss, combo: before.combo },
                    after: { score: after.score, miss: after.miss, combo: after.combo } });
        }, 150);
      } else setTimeout(step, 25);
    })();
  });
};
"""

CAB_PROBE = r"""
() => {
  const box = s => { const e = document.querySelector(s); if (!e) return { x: 0, y: 0, w: 0, h: 0, right: 0, bottom: 0 };
    const r = e.getBoundingClientRect();
    return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), bottom: Math.round(r.bottom) }; };
  return { red: box('#rhythmCabRed'), blue: box('#rhythmCabBlue'), vw: innerWidth, vh: innerHeight };
}
"""

if __name__ == "__main__":
    main()
