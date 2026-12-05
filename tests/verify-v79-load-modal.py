#!/usr/bin/env python3
"""SMART KICKER v79 — 📁 곡 불러오기 2단계 모달(폰 호환) · 🚓 체포하겠어 초급 54 검증
------------------------------------------------
1) 문법(esprima) · 버전(Patch 1.0.79 · ?v=79) · sw.js(smartkick-v79)
2) 구현 확인 — 자동으로 박자 선택창을 띄우던 코드가 사라졌는지 · 박자 입력 accept · 모달 2단계
3) 게임 규칙 단위 테스트 (tests/index.html) — 체포하겠어 쉬움 54개
4) 데스크톱(1366×768) — 📁 곡 불러오기 → #rhythmLoadModal
   → 1️⃣ 노래 label 을 '진짜 누른 것처럼' 클릭해 파일 선택창이 열리는지(file chooser)
   → WAV 선택 → 파일 이름·길이 표시 → 2️⃣ 박자 label → 올린 .json 선택
   → #rhythmSelect 가 🎵 내 노래 · 박자 54개로 바로 바뀜 → ▶ 바로 시작 → 실제로 노트가 떨어지고 재생
5) 폰(390×844) — 모달 가로 넘침 0 · 두 단계 버튼이 카드 안에 · 같은 흐름으로 불러오기
6) 🚓 체포하겠어 — 쉬움 54 / 중간 76 / 어려움 114 (곡 선택 화면에서 실제 노트 수)
7) 캡처(downloads/smart-kicker-v79-load-modal*.png) · JS 오류 0건

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v79-load-modal.py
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

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8879
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v79-load-modal.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v79-load-modal-mobile.png")
SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v79-load-modal-play.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
WAV = os.path.join(WS, "tmp", "v79-load-8s.wav")
CHART_SRC = os.path.join(WS, "downloads", "체포하겠어_초급_다듬음.json")
CHART_COPY = os.path.join(WS, "tmp", "체포하겠어_초급_다듬음.json")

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


def make_wav(path, seconds, rate=22050, freq=220):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    n = int(seconds * rate)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = bytearray()
        for i in range(n):
            frames += struct.pack("<h", int(6000 * math.sin(2 * math.pi * freq * i / rate)))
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
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    check("sw.js CACHE = smartkick-v79", "'smartkick-v79'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=79", all(f"./js/{n}.js?v=79" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.79", "Patch 1.0.79" in idx)
    check("index.html js ?v=79", "js/core.js?v=79" in idx)
    check("sensor.html Patch 1.0.79", "Patch 1.0.79" in sen)
    check("sensor.html js ?v=79", "js/core.js?v=79" in sen and "js/sensor-core.js?v=79" in sen)
    check("rhythm-maker.html owner-gate ?v=79", "js/owner-gate.js?v=79" in mk)
    check("v78 표기 남음 없음", not any("?v=78" in t or "Patch 1.0.78" in t or "smartkick-v78" in t
                                        for t in (idx, sen, mk, sw)))


def implementation_check():
    section("2. 구현 확인 — 2단계 모달 · 모바일에서 막히던 자동 팝업 제거")
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    check("모달 #rhythmLoadModal 있음", 'id="rhythmLoadModal"' in idx)
    check("1️⃣ 노래 단계 = <label for=rhythmAudioInput>",
          re.search(r'<label class="rl-step" id="rlAudioBtn" for="rhythmAudioInput"', idx) is not None)
    check("2️⃣ 박자 단계 = <label for=rhythmChartInput>",
          re.search(r'<label class="rl-step" id="rlChartBtn" for="rhythmChartInput"', idx) is not None)
    check("박자 파일 accept 가 .json 을 막지 않음(*/* 포함)",
          'id="rhythmChartInput" accept=".json,application/json,text/plain,*/*"' in idx)
    check("파일 입력이 화면 안 1px(모바일 선택창 호환)", idx.count("position:fixed; left:0; bottom:0; width:1px; height:1px") >= 2)

    m = re.search(r"function readRhythmAudioFile\(file\)\s*\{(.*?)\n  \}", idx, re.S)
    body = m.group(1) if m else ""
    check("readRhythmAudioFile 이 박자 선택창을 저절로 띄우지 않음",
          "rhythmChartInput" not in body and ".click()" not in body, body[-200:])
    check("openRhythmLoad 은 모달만 엽니다",
          "openModal('#rhythmLoadModal')" in re.search(r"function openRhythmLoad\(\)\s*\{(.*?)\n  \}", idx, re.S).group(1))
    check("#rhythmSelect 는 둘 다 준비되면 바로 custom 으로",
          "rhythmLoadApplyIfReady" in idx and "renderRhythmSelect();" in idx)
    check("#rlStart 는 노래+박자가 다 있어야 보입니다",
          "start.classList.toggle('hidden', !ready)" in idx)

    core = open(os.path.join(ROOT, "js/core.js"), encoding="utf-8").read()
    m = re.search(r"var RHYTHM_ARREST_EASY = \[(.*?)\];", core, re.S)
    easy = [int(x) for x in re.findall(r"\d+", m.group(1))] if m else []
    check("core.js 체포하겠어 쉬움 = 54개", len(easy) == 54, str(len(easy)))
    check("core.js 쉬움 첫 6276ms · 끝 81465ms", easy[:1] == [6276] and easy[-1:] == [81465], str(easy[:1] + easy[-1:]))
    if os.path.exists(CHART_SRC):
        src = json.load(open(CHART_SRC, encoding="utf-8"))["notes"]
        check("core.js 쉬움 = 올린 .json 과 한 값도 다르지 않음", easy == src,
              f"{len(easy)} vs {len(src)}")
        check("core.js 중간·어려움은 그대로", "var RHYTHM_ARREST_NORMAL = [" in core and "var RHYTHM_ARREST_HARD = [" in core)

    # ---------------------------------------------------------------- 결과 소리
    section("2-b. 결과 소리 — 점수 합산 '또로로롱~' · 등급 '띠리링~'")
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    sfx = open(os.path.join(ROOT, "js/sfx.js"), encoding="utf-8").read()
    roll = os.path.join(ROOT, "audio", "result-roll.mp3")
    grade = os.path.join(ROOT, "audio", "result-grade.mp3")
    check("audio/result-roll.mp3 있음", os.path.exists(roll) and os.path.getsize(roll) > 5000,
          str(os.path.getsize(roll) if os.path.exists(roll) else 0))
    check("audio/result-grade.mp3 있음", os.path.exists(grade) and os.path.getsize(grade) > 5000,
          str(os.path.getsize(grade) if os.path.exists(grade) else 0))
    check("sw.js ASSETS 에 result-grade.mp3", "./audio/result-grade.mp3" in sw)
    check("sw.js ASSETS 에 result-roll.mp3", "./audio/result-roll.mp3" in sw)
    check("Sfx 가 result-grade.mp3 를 미리 받음", "audio/result-grade.mp3" in sfx and "function loadGrade" in sfx)
    check("Sfx.playResultGrade / resultGrade 있음", "playResultGrade:" in sfx and "resultGrade: function" in sfx)
    check("Sfx.stopResultGrade 있음", "stopResultGrade: function" in sfx)
    check("연출 시작 = resultRoll", "try { Sfx.resultRoll(); } catch (e) {}" in idx)
    check("등급 박히는 순간 = resultGrade", "try { Sfx.resultGrade(); } catch (e) {}" in idx)
    check("나가면 result-grade 도 정지", "Sfx.stopResultGrade()" in idx.split("function clearRhythmReveal")[1][:1200])


def overflow_js(extra=""):
    return """() => {
      const card = document.querySelector('#rhythmLoadModal .rl-card');
      const steps = [...document.querySelectorAll('#rhythmLoadModal .rl-step')];
      return {
        doc: document.documentElement.scrollWidth - window.innerWidth,
        body: document.body.scrollWidth - window.innerWidth,
        cardOver: card ? Math.round(card.scrollWidth - card.clientWidth) : 0,
        stepOver: steps.map(s => Math.round(s.getBoundingClientRect().right - (card ? card.getBoundingClientRect().right : innerWidth))),
        cardW: card ? Math.round(card.getBoundingClientRect().width) : 0,
        vw: window.innerWidth,
        modal: !!document.querySelector('#rhythmLoadModal.show')
      };
    }"""


def modal_state(page):
    return page.evaluate("""() => {
      const q = s => document.querySelector(s);
      const vis = el => !!el && !el.classList.contains('hidden') && getComputedStyle(el).display !== 'none';
      const cr = (window.SK.App.customRhythm) || {};
      return {
        modal: !!q('#rhythmLoadModal.show'),
        audioInfo: (q('#rlAudioInfo') || {}).textContent,
        chartInfo: (q('#rlChartInfo') || {}).textContent,
        status: (q('#rlStatus') || {}).textContent,
        startVisible: vis(q('#rlStart')),
        audioDone: q('#rlAudioBtn') ? q('#rlAudioBtn').classList.contains('done') : false,
        chartDone: q('#rlChartBtn') ? q('#rlChartBtn').classList.contains('done') : false,
        audioNum: (q('#rlAudioNum') || {}).textContent,
        chartNum: (q('#rlChartNum') || {}).textContent,
        audioName: cr.audioName || '', chartName: cr.chartName || '',
        notes: cr.chart && cr.chart.notes ? cr.chart.notes.length : 0,
        track: window.SK.App.settings.rhythmTrack,
        song: (q('#rselSong') || {}).textContent,
        meta: (q('#rselMeta') || {}).textContent,
        badge: (q('#rselBadge') || {}).textContent
      };
    }""")


def pick_file(page, label, path, note=""):
    """실제 사용자 탭처럼 label 을 눌러 파일 선택창이 열리는지 확인하고 파일을 넣습니다."""
    try:
        with page.expect_file_chooser(timeout=4000) as fc:
            page.click(label)
        fc.value.set_files(path)
        return True
    except Exception as e:
        print(f"   · file chooser 실패({note}) — set_input_files 로 대체: {e}"[:220])
        page.set_input_files(label.replace("Btn", "Input").replace("rlAudio", "#rhythmAudioInput")
                             .replace("rlChart", "#rhythmChartInput") if False else
                             ("#rhythmAudioInput" if "Audio" in label else "#rhythmChartInput"), path)
        return False


def main():
    serve()
    make_wav(WAV, 8.0)
    os.makedirs(os.path.dirname(CHART_COPY), exist_ok=True)
    if os.path.exists(CHART_SRC):
        open(CHART_COPY, "wb").write(open(CHART_SRC, "rb").read())
    syntax_check()
    implementation_check()

    errs = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("3. 게임 규칙 단위 테스트")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        terrs = []
        tp.on("pageerror", lambda e: terrs.append(str(e)))
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=60000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:600])
        check("단위 테스트 790개 이상", summ and summ["total"] >= 790, str(summ and summ["total"]))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        # 체포하겠어 쉬움 54 관련 항목이 실제로 돌았는지
        names = tp.evaluate("() => (window.__TEST_RESULTS || []).flatMap(s => (s.results || []).map(r => r.name))")
        check("단위 테스트에 '체포하겠어: 쉬움 노트 54개' 포함", any("쉬움 노트 54개" in n for n in names),
              str(len(names)))
        check("단위 테스트에 '쉬움 = 올린 .json 54개 그대로' 포함",
              any("올린 .json 54개 그대로" in n for n in names))
        tctx.close()

        # ---------------------------------------------------------- 데스크톱
        section("4. 데스크톱 — 📁 곡 불러오기 2단계 모달 → 54개 → 실제 재생")
        ctx = browser.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="no-preference")
        ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        page.goto(f"{BASE}/smart-kicker/index.html", wait_until="load")
        page.wait_for_function("() => !!window.SK", timeout=20000)
        page.evaluate("() => { SK.rhythm.select.open(); }")
        page.wait_for_function("() => SK.rhythm.select.showing()", timeout=8000)
        page.wait_for_timeout(200)
        st0 = page.evaluate("() => SK.rhythm.select.state()")
        check("곡 선택 화면 열림 · 내 노래는 아직 없음", "custom" not in st0["ids"], json.dumps(st0["ids"]))

        page.click("#rselLoad")
        page.wait_for_timeout(300)
        m0 = modal_state(page)
        print("   · 모달 처음: " + json.dumps(m0, ensure_ascii=False)[:240])
        check("#rselLoad → #rhythmLoadModal 열림", m0["modal"])
        check("처음 안내 = 1단계 노래 파일부터", m0["status"].startswith("1단계") and "노래" in m0["status"], m0["status"])
        check("처음엔 노래·박자 모두 미선택", not m0["audioDone"] and not m0["chartDone"]
              and m0["audioNum"] == "1" and m0["chartNum"] == "2", json.dumps([m0["audioNum"], m0["chartNum"]]))
        check("처음엔 ▶ 바로 시작 숨김", not m0["startVisible"])

        used_chooser_a = pick_file(page, "#rlAudioBtn", WAV, "노래")
        page.wait_for_function("() => window.SK.App.customRhythm && window.SK.App.customRhythm.url", timeout=8000)
        page.wait_for_timeout(300)
        m1 = modal_state(page)
        print("   · 노래만 고른 뒤: " + json.dumps(m1, ensure_ascii=False)[:260])
        check("1️⃣ 노래 버튼을 누르면 파일 선택창이 열림(모바일과 같은 경로)", used_chooser_a)
        check("노래를 고르면 1단계 완료 표시(✓)", m1["audioDone"] and m1["audioNum"] == "✓", m1["audioNum"])
        check("노래 파일 이름 표시", "v79-load-8s.wav" in m1["audioInfo"], m1["audioInfo"])
        check("노래 길이 표시(0:08)", "0:08" in m1["audioInfo"], m1["audioInfo"])
        check("노래만 골랐을 때 '이제 2단계 — 박자' 안내", m1["status"].startswith("이제 2단계"), m1["status"])
        check("노래만 골랐을 땐 아직 시작 버튼 없음", not m1["startVisible"])
        check("노래만 골랐을 땐 곡 목록에 내 노래 없음", "custom" not in page.evaluate("() => SK.rhythm.select.state().ids"))
        check("노래만 골랐을 때 박자 선택창이 저절로 뜨지 않음(에러 없음)",
              not any("filechooser" in e.lower() for e in errs))

        used_chooser_c = pick_file(page, "#rlChartBtn", CHART_COPY, "박자")
        page.wait_for_function("() => window.SK.App.customRhythm && window.SK.App.customRhythm.chart", timeout=8000)
        page.wait_for_timeout(400)
        m2 = modal_state(page)
        print("   · 둘 다 고른 뒤: " + json.dumps(m2, ensure_ascii=False)[:320])
        check("2️⃣ 박자 버튼을 누르면 파일 선택창이 열림", used_chooser_c)
        check("박자 .json 54개 읽음", m2["notes"] == 54, str(m2["notes"]))
        check("박자 파일 이름·개수 표시", "체포하겠어_초급_다듬음.json" in m2["chartInfo"] and "54개" in m2["chartInfo"],
              m2["chartInfo"])
        check("2단계 완료 표시(✓)", m2["chartDone"] and m2["chartNum"] == "✓", m2["chartNum"])
        check("준비 완료 안내", m2["status"].startswith("✅"), m2["status"])
        check("▶ 바로 시작 버튼 나타남", m2["startVisible"])
        check("곡 목록이 '🎵 내 노래'로 바로 바뀜", m2["song"].startswith("🎵") and m2["badge"] == "MY SONG",
              json.dumps([m2["song"], m2["badge"]], ensure_ascii=False))
        check("#rhythmSelect 박자 수 = 54", "박자 54개" in m2["meta"], m2["meta"])
        check("설정 곡도 custom", m2["track"] == "custom", m2["track"])
        sel2 = page.evaluate("() => SK.rhythm.select.state()")
        check("곡 선택 목록에 custom 추가 · 현재 곡 custom", sel2["id"] == "custom" and "custom" in sel2["ids"],
              json.dumps(sel2["ids"]))
        check("데스크톱 가로 넘침 없음(모달 열림)", page.evaluate(overflow_js())["doc"] <= 0
              and page.evaluate(overflow_js())["cardOver"] <= 0, json.dumps(page.evaluate(overflow_js())))
        page.screenshot(path=SHOT)
        check("모달 캡처 저장", os.path.exists(SHOT), SHOT)

        page.click("#rlStart")
        page.wait_for_function("() => window.SK.App.run && window.SK.App.run.mode === 'rhythm'", timeout=8000)
        page.wait_for_function("() => window.SK.App.run.phase === 'running'", timeout=15000)
        page.wait_for_timeout(1500)
        run = page.evaluate("""() => ({
          phase: SK.App.run.phase, track: SK.App.run.rhythmTrack,
          notes: SK.App.run.rhythmChart ? SK.App.run.rhythmChart.notes.length : 0,
          title: SK.App.run.rhythmChart ? SK.App.run.rhythmChart.title : '',
          time: (document.querySelector('#rhythmTime') || {}).textContent,
          notesRed: document.querySelectorAll('#rhythmNotesRed .rc-note').length,
          modal: !!document.querySelector('#rhythmLoadModal.show'),
          body: document.body.className
        })""")
        print("   · 재생: " + json.dumps(run, ensure_ascii=False)[:300])
        check("▶ 바로 시작 → 리듬 발차기 경기 시작", run["phase"] == "running" and run["track"] == "custom", run["phase"])
        check("경기 차트 = 올린 내 노래 54개", run["notes"] == 54, str(run["notes"]))
        check("곡 선택 화면은 접히고 경기장으로", not run["modal"] and "rhythm-selecting" not in run["body"], run["body"])
        check("노트가 실제로 떨어지는 중", run["notesRed"] > 0, str(run["notesRed"]))
        check("경과 시간이 흐름", run["time"] and not run["time"].startswith("0:00.0 /"), run["time"])
        page.screenshot(path=SHOT_PLAY)
        check("재생 캡처 저장", os.path.exists(SHOT_PLAY), SHOT_PLAY)
        check("재생 중 JS 오류 0건", not errs, "; ".join(errs[:3]))

        # ------------------------------------------------ 퀵바 경로 + 잘못된 파일 거르기
        section("4-b. 경기장 퀵바 📂 불러오기 · .json 이 아닌 파일 거르기")
        page.evaluate("() => { SK.stopGame(); }")
        page.wait_for_timeout(300)
        page.evaluate("() => { SK.rhythm.select.open(); }")
        page.wait_for_timeout(300)
        page.evaluate("() => document.querySelector('[data-quick=\"rhythmLoad\"]').click()")
        page.wait_for_timeout(300)
        m3 = modal_state(page)
        check("퀵바 [data-quick=rhythmLoad] → 모달 열림", m3["modal"])
        check("이미 불러온 노래·박자가 그대로 표시됨",
              m3["audioDone"] and m3["chartDone"] and m3["notes"] == 54, json.dumps([m3["notes"]]))
        check("이미 준비된 상태라 ▶ 바로 시작 보임", m3["startVisible"])
        # .json 이 아닌 파일(노래)을 박자 자리에 넣으면 거르고 이전 박자를 지키는지
        page.set_input_files("#rhythmChartInput", WAV)
        page.wait_for_timeout(600)
        m4 = modal_state(page)
        print("   · mp3 를 박자 자리에: " + json.dumps([m4["status"], m4["notes"]], ensure_ascii=False)[:220])
        check(".json 이 아닌 파일은 거르고 경고", m4["status"].startswith("⚠"), m4["status"])
        check("잘못 골라도 원래 박자 54개는 그대로", m4["notes"] == 54, str(m4["notes"]))
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        check("Esc 로 모달 닫힘", not page.evaluate("() => !!document.querySelector('#rhythmLoadModal.show')"))

        # ---------------------------------------------------------- 체포하겠어 난이도
        section("4-c. 🚓 체포하겠어 — 쉬움 54 · 중간 76 · 어려움 114")
        page.evaluate("() => { SK.rhythm.select.pick('arrest'); }")
        page.wait_for_timeout(250)
        counts = {}
        for lanes, key in ((1, "easy"), (2, "normal"), (3, "hard")):
            page.evaluate(f"() => SK.rhythm.select.lanes({lanes})")
            page.wait_for_timeout(200)
            s = page.evaluate("() => SK.rhythm.select.state()")
            counts[key] = s["noteCount"]
            print(f"   · {s['label']}: {s['noteCount']}개 · {s['meta']}")
        check("체포하겠어 쉬움 54개", counts["easy"] == 54, json.dumps(counts))
        check("체포하겠어 중간 76개", counts["normal"] == 76, json.dumps(counts))
        check("체포하겠어 어려움 114개", counts["hard"] == 114, json.dumps(counts))
        page.evaluate("() => SK.rhythm.select.lanes(2)")
        page.wait_for_timeout(150)
        page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v79-arrest-easy.png"))

        # ---------------------------------------------------------- 결과 소리 (런타임)
        section("4-d. 결과 연출 — 점수 '또로로롱~' → 등급 '띠리링~' → (S) 팡파르")
        page.evaluate("() => { SK.rhythm.select.pick('arrest'); SK.rhythm.select.lanes(2); }")
        page.wait_for_timeout(200)
        page.click("#rselStart")
        page.wait_for_function("() => window.SK.App.run && window.SK.App.run.phase === 'running'", timeout=15000)
        page.wait_for_timeout(800)
        # 두 음원이 디코딩됐는지
        page.wait_for_function("() => { try { return Sfx.resultRollInfo().ready && Sfx.resultGradeInfo().ready; } catch (e) { return false; } }",
                               timeout=10000)
        info = page.evaluate("() => ({ roll: Sfx.resultRollInfo(), grade: Sfx.resultGradeInfo() })")
        print("   · 음원: " + json.dumps(info, ensure_ascii=False))
        check("result-roll.mp3 디코딩 · 1.66초대", info["roll"]["ready"] and 1500 <= info["roll"]["dur"] <= 1800, json.dumps(info["roll"]))
        check("result-grade.mp3 디코딩 · 1.77초대", info["grade"]["ready"] and 1600 <= info["grade"]["dur"] <= 1950, json.dumps(info["grade"]))

        page.evaluate("() => { SK.rhythm.finish(); }")
        page.wait_for_timeout(250)
        s1 = page.evaluate("() => SK.rhythm.reveal.state()")
        print("   · 0.25초: " + json.dumps({k: s1[k] for k in ('rollPlaying', 'gradePlaying', 'gradeOn', 'slam')}))
        check("연출이 시작되면 '또로로롱~'(result-roll) 이 울림", s1["rollPlaying"])
        check("아직 등급 전이라 '띠리링~' 은 조용", not s1["gradePlaying"])
        check("점수 롤 전 · 등급 배지 아직 안 박힘", not s1["gradeOn"], json.dumps(s1["gradeOn"]))

        # 등급 배지 순간을 기다립니다 (clip 1.66초의 94% ≈ 1.56초)
        fired = None
        t0 = page.evaluate("() => performance.now()")
        for _ in range(40):
            page.wait_for_timeout(100)
            s = page.evaluate("() => SK.rhythm.reveal.state()")
            if s["gradePlaying"]:
                fired = s
                break
        el = page.evaluate("() => performance.now()") - t0
        print(f"   · 등급음 {el:.0f}ms 뒤 울림: " + json.dumps({k: fired[k] for k in ('gradeOn', 'slam', 'grade', 'rollPlaying', 'gradePlaying')}, ensure_ascii=False))
        check("등급 배지 순간에 '띠리링~'(result-grade) 이 울림", fired is not None)
        check("등급음은 배지가 박힐 때(1.2~2.2초)", fired is not None and 1100 <= el <= 2300, f"{el:.0f}ms")
        check("등급음과 동시에 배지 slam", fired is not None and fired["gradeOn"] and fired["slam"],
              json.dumps(fired and {"gradeOn": fired["gradeOn"], "slam": fired["slam"]}))
        # duck 은 0.14초 페이드아웃이라 그 자리에서는 아직 rollSrc 가 살아 있습니다 — 잠시 뒤 완전히 멈춥니다
        page.wait_for_timeout(400)
        s_d = page.evaluate("() => SK.rhythm.reveal.state()")
        check("'또로로롱~' 은 등급음이 울린 뒤 0.4초 안에 멈춤(겹쳐 울리지 않음)",
              (not s_d["rollPlaying"]) and s_d["gradePlaying"],
              json.dumps([s_d["rollPlaying"], s_d["gradePlaying"]]))
        page.wait_for_timeout(500)
        s3 = page.evaluate("() => SK.rhythm.reveal.state()")
        check("등급음이 계속 울림(1.77초 클립)", s3["gradePlaying"])
        page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v79-result-grade.png"))
        # 나가면 등급음도 정지
        page.evaluate("() => { SK.rhythm.reveal.clear(); }")
        page.wait_for_timeout(200)
        s4 = page.evaluate("() => SK.rhythm.reveal.state()")
        check("중간에 나가면 result-grade 도 정지", not s4["gradePlaying"] and not s4["rollPlaying"],
              json.dumps([s4["gradePlaying"], s4["rollPlaying"]]))
        check("결과 소리 단계 JS 오류 0건", not errs, "; ".join(errs[:3]))
        page.evaluate("() => { SK.stopGame(); }")
        page.wait_for_timeout(300)
        ctx.close()

        # ---------------------------------------------------------- 폰 390×844
        section("5. 폰(390×844) — 모달 가로 넘침 0 · 같은 흐름")
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        mctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        mp = mctx.new_page()
        merrs = []
        mp.on("pageerror", lambda e: merrs.append(str(e)))
        mp.on("console", lambda m: merrs.append("console: " + m.text) if m.type == "error" else None)
        mp.goto(f"{BASE}/smart-kicker/index.html", wait_until="load")
        mp.wait_for_function("() => !!window.SK", timeout=20000)
        mp.evaluate("() => { SK.rhythm.select.open(); }")
        mp.wait_for_timeout(400)
        mp.click("#rselLoad")
        mp.wait_for_timeout(300)
        ov = mp.evaluate(overflow_js())
        print("   · 폰 모달: " + json.dumps(ov))
        check("폰에서 모달 열림", ov["modal"])
        check("폰 모달 카드 가로 넘침 0", ov["cardOver"] <= 0, str(ov["cardOver"]))
        check("폰 두 단계 버튼이 카드 안에 들어옴", all(x <= 0 for x in ov["stepOver"]), json.dumps(ov["stepOver"]))
        check("폰 문서 가로 넘침 0(모달 열림)", ov["doc"] <= 0 and ov["body"] <= 0, json.dumps(ov))
        check("폰 카드 폭이 화면보다 좁음(94vw)", ov["cardW"] <= ov["vw"] - 8, json.dumps([ov["cardW"], ov["vw"]]))
        mp.screenshot(path=SHOT_MOBILE)
        check("폰 캡처 저장", os.path.exists(SHOT_MOBILE), SHOT_MOBILE)

        mp.set_input_files("#rhythmAudioInput", WAV)
        mp.wait_for_function("() => window.SK.App.customRhythm && window.SK.App.customRhythm.url", timeout=8000)
        mp.set_input_files("#rhythmChartInput", CHART_COPY)
        mp.wait_for_function("() => window.SK.App.customRhythm && window.SK.App.customRhythm.chart", timeout=8000)
        mp.wait_for_timeout(400)
        mm = modal_state(mp)
        print("   · 폰에서 불러온 뒤: " + json.dumps(mm, ensure_ascii=False)[:260])
        check("폰에서도 54개 준비 완료", mm["notes"] == 54 and mm["status"].startswith("✅"), json.dumps([mm["notes"], mm["status"]]))
        check("폰에서도 곡 목록이 내 노래로", mm["song"].startswith("🎵") and "박자 54개" in mm["meta"], mm["meta"])
        ov2 = mp.evaluate(overflow_js())
        check("폰 문서 가로 넘침 0(불러온 뒤)", ov2["doc"] <= 0 and ov2["body"] <= 0, json.dumps(ov2))
        mp.screenshot(path=SHOT_MOBILE.replace(".png", "-loaded.png"))
        mp.click("#rlStart")
        mp.wait_for_function("() => window.SK.App.run && window.SK.App.run.phase === 'running'", timeout=15000)
        mp.wait_for_timeout(1200)
        mov = mp.evaluate("""() => ({
          over: document.documentElement.scrollWidth - innerWidth,
          body: document.body.scrollWidth - innerWidth,
          notes: document.querySelectorAll('#rhythmNotesRed .rc-note').length,
          phase: SK.App.run.phase
        })""")
        print("   · 폰 재생: " + json.dumps(mov))
        check("폰에서도 ▶ 바로 시작으로 경기 시작", mov["phase"] == "running" and mov["notes"] > 0, json.dumps(mov))
        check("폰 경기 화면 가로 넘침 0", mov["over"] <= 0 and mov["body"] <= 0, json.dumps(mov))
        check("폰 JS 오류 0건", not merrs, "; ".join(merrs[:3]))
        mctx.close()
        browser.close()

    # ---------------------------------------------------------- 요약
    section("요약")
    passed = sum(1 for _, ok_, _ in results if ok_)
    print(f"   {passed}/{len(results)} 통과")
    fails = [(n, d) for n, ok_, d in results if not ok_]
    for n, d in fails:
        print("   ✗ " + n + " — " + str(d)[:300])
    print("\nJS 오류: " + ("0건" if not errs else f"{len(errs)}건"))
    for e in errs[:5]:
        print("   " + e[:300])


if __name__ == "__main__":
    main()
