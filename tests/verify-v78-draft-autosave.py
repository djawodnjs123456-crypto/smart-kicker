#!/usr/bin/env python3
"""SMART KICKER v78 — 💾 박자 찍기 임시 저장(localStorage) · 폰 뒤로가기 캐비닛 닫기 검증
------------------------------------------------
1) 문법(esprima) · 버전(Patch 1.0.78 · ?v=78) · sw.js(smartkick-v78)
2) 게임 규칙 단위 테스트 (tests/index.html)
3) 데스크톱 — 4개 찍기 → localStorage 초안(제목·길이·offset·notes·updatedAt)
   → 새로고침 → 4개·제목·도장·타임라인·💾 저장 버튼 복원 · '임시 저장된 박자 4개를 불러왔어요'
   → 다른 페이지 갔다가 뒤로 → 그대로 → 다시 노래 고르기 → 박자 안 지워짐(길이만 갱신)
4) 캐비닛(2줄) 열고 폰 뒤로가기 → 캐비닛만 닫힘 · 페이지 안 떠남 · 박자·초안 그대로
5) 🗑 전체 지우기 → 초안 삭제 → 새로고침 → notes 0
6) 폰(390×844) 가로 넘침 0 · 초안 복원 · 뒤로가기로 캐비닛 닫기
7) 히트바가 더 두껍게(26~30px) — 판정선(hitY)이 히트바 '가운데'와 일치 · 노트도 두툼(22~26px)
8) 캡처(downloads/smart-kicker-v78-draft-autosave*.png) · JS 오류 0건

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v78-draft-autosave.py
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
PORT = 8878
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v78-draft-autosave.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v78-draft-autosave-mobile.png")
SHOT_BAR = os.path.join(SHOTS, "smart-kicker-v78-hitbar-desktop.png")
SHOT_BAR_MOBILE = os.path.join(SHOTS, "smart-kicker-v78-hitbar-mobile.png")
SHOT_BAR_RM = os.path.join(SHOTS, "smart-kicker-v78-hitbar-cabinet.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
WAV8 = os.path.join(WS, "tmp", "v78-draft-8s.wav")
WAV6 = os.path.join(WS, "tmp", "v78-draft-6s.wav")
KEY = "sk_rhythm_maker_draft_v1"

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
    check("sw.js CACHE = smartkick-v78", "'smartkick-v78'" in sw, sw.splitlines()[4])
    check("sw.js 에 rhythm-maker.html 포함", "./rhythm-maker.html" in sw)
    check("sw.js js ?v=78", all(f"./js/{n}.js?v=78" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    check("index.html Patch 1.0.78", "Patch 1.0.78" in idx)
    check("index.html js ?v=78", "js/core.js?v=78" in idx)
    check("sensor.html Patch 1.0.78", "Patch 1.0.78" in sen)
    check("sensor.html js ?v=78", "js/core.js?v=78" in sen)
    check("sensor.html 센서 스크립트 ?v=78", "js/sensor-core.js?v=78" in sen)
    check("rhythm-maker.html owner-gate ?v=78", "js/owner-gate.js?v=78" in mk)
    check("v77 표기 남음 없음", not any("?v=77" in t or "Patch 1.0.77" in t or "smartkick-v77" in t
                                         for t in (idx, sen, mk, sw)))
    # 구현 확인
    check("localStorage 키 = sk_rhythm_maker_draft_v1", "'sk_rhythm_maker_draft_v1'" in mk)
    check("초안에 title·durationMs·offsetMs·notes·updatedAt 저장",
          all(k in mk for k in ("title:", "durationMs:", "offsetMs:", "notes: notes.slice(0)", "updatedAt: Date.now()")))
    check("박자가 바뀔 때마다 refresh() 안에서 자동 저장", "saveDraft();" in mk and "박자가 바뀔 때마다 자동 저장" in mk)
    check("페이지 열 때 초안 복원 (restoreDraft)", "var restoredDraft = restoreDraft();" in mk)
    check("복원 알림 문구", "임시 저장된 박자 ' + restoredDraft.notes.length + '개를 불러왔어요'" in mk)
    check("🗑 전체 지우기만 초안 삭제", "clearDraft();" in mk and "clearDraft" in mk.split("function reset()")[1][:400])
    check("노래를 고를 때 notes 를 건드리지 않음", "notes = []" not in re.search(r"function loadFile\(file\)\s*\{(.*?)\n  \}", mk, re.S).group(1))
    check("캐비닛 열 때 history.pushState", "history.pushState({ skRhythmCabinet: 1 }" in mk)
    check("popstate → 캐비닛만 닫기", "window.addEventListener('popstate'" in mk)


def overflow(page):
    return page.evaluate("""() => ({
      doc: document.documentElement.scrollWidth - window.innerWidth,
      body: document.body.scrollWidth - window.innerWidth,
      pv: (function(){ const p = document.getElementById('pv');
        return p && p.classList.contains('open') ? p.scrollWidth - p.clientWidth : 0; })(),
      road: (function(){ const r = document.getElementById('pvRoad');
        return r ? Math.round(r.scrollWidth - r.clientWidth) : 0; })()
    })""")


def draft(page):
    return page.evaluate("() => RM.draft()")


def raw_draft(page):
    return page.evaluate(f"() => localStorage.getItem('{KEY}')")


def main():
    serve()
    make_wav(WAV8, 8.0)
    make_wav(WAV6, 6.0, freq=330)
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

        # ---------------------------------------------------------- 데스크톱 저장/복원
        section("3. 4개 찍기 → 초안 저장 → 새로고침 복원")
        ctx = browser.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="no-preference",
                                 accept_downloads=True)
        ctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)

        def open_rm(pg):
            pg.goto(f"{BASE}/smart-kicker/rhythm-maker.html", wait_until="load")
            pg.wait_for_function("() => !!window.RM", timeout=15000)

        open_rm(page)
        page.wait_for_timeout(200)
        check("처음 열면 박자 0개 · 초안 없음", page.evaluate("() => RM.count()") == 0 and raw_draft(page) is None,
              page.evaluate("() => [RM.count(), localStorage.getItem('sk_rhythm_maker_draft_v1')]"))
        check("처음 열면 자동 저장 표시줄 숨김", page.evaluate(
            "() => !document.querySelector('#draftNote').classList.contains('show')"))

        page.set_input_files("#audioFile", WAV8)
        page.wait_for_function("() => RM.ready()", timeout=8000)
        page.fill("#title", "78 자동 저장")
        page.wait_for_timeout(450)
        page.evaluate("() => document.activeElement && document.activeElement.blur()")   # 제목칸에서 빠져나와야 Space 가 찍기로 감
        page.evaluate("() => { document.querySelector('#audio').play(); }")
        page.wait_for_function("() => document.querySelector('#audio').currentTime > 0.9", timeout=6000)
        counts = []
        for i in range(4):
            page.keyboard.press("Space")
            page.wait_for_timeout(80)
            counts.append(page.evaluate("() => document.querySelector('#count').textContent"))
            page.wait_for_timeout(340)
        page.evaluate("() => { document.querySelector('#audio').pause(); }")
        page.wait_for_timeout(250)
        notes4 = page.evaluate("() => RM.notes()")
        print("   · 찍힌 박자: " + json.dumps(notes4) + " / 개수 표시 " + json.dumps(counts))
        check("박자 4개 찍힘 · 개수 표시 1·2·3·4", len(notes4) == 4 and counts == ["1", "2", "3", "4"],
              json.dumps([notes4, counts]))

        d = draft(page)
        print("   · 초안: " + json.dumps(d, ensure_ascii=False)[:300])
        check("localStorage 초안 자동 저장됨", d is not None, str(d))
        check("초안 항목 = title·durationMs·offsetMs·notes·updatedAt",
              d is not None and set(d.keys()) == {"title", "durationMs", "offsetMs", "notes", "updatedAt"},
              str(d and sorted(d.keys())))
        check("초안 notes 4개 · 오름차순 · 화면 박자와 동일",
              d and d["notes"] == notes4 and d["notes"] == sorted(d["notes"]), json.dumps(d and d["notes"]))
        check("초안 제목 = 78 자동 저장", d and d["title"] == "78 자동 저장", d and d["title"])
        check("초안 길이 = 노래 길이(≈8000ms) · offsetMs 0",
              d and 7900 <= d["durationMs"] <= 8100 and d["offsetMs"] == 0, json.dumps(d and [d["durationMs"], d["offsetMs"]]))
        check("초안 updatedAt 있음", d and d["updatedAt"] > 0, str(d and d["updatedAt"]))
        check("자동 저장 표시줄 '자동 저장됨 · 박자 4개'", page.evaluate(
            "() => document.querySelector('#draftNoteTxt').textContent").startswith("자동 저장됨 · 박자 4개"),
              page.evaluate("() => document.querySelector('#draftNoteTxt').textContent"))

        # ---------- 새로고침
        page.reload(wait_until="load")
        page.wait_for_function("() => !!window.RM", timeout=15000)
        toast_txt = page.evaluate("() => document.querySelector('#toast').textContent")
        page.wait_for_timeout(150)
        n2 = page.evaluate("() => RM.notes()")
        print("   · 새로고침 뒤: " + json.dumps(n2) + " / 알림: " + toast_txt)
        check("새로고침해도 박자 4개 그대로", n2 == notes4, json.dumps(n2))
        check("새로고침 뒤 복원 알림", "임시 저장된 박자 4개를 불러왔어요" in toast_txt, toast_txt)
        check("새로고침 뒤 제목 복원", page.evaluate("() => document.querySelector('#title').value") == "78 자동 저장",
              page.evaluate("() => document.querySelector('#title').value"))
        check("새로고침 뒤 개수 표시 4", page.evaluate("() => document.querySelector('#count').textContent") == "4",
              page.evaluate("() => document.querySelector('#count').textContent"))
        check("새로고침 뒤 도장(stamp) 4개", page.evaluate("() => document.querySelectorAll('#stamps .stamp').length") == 4,
              str(page.evaluate("() => document.querySelectorAll('#stamps .stamp').length")))
        check("새로고침 뒤 타임라인 눈금 4개", page.evaluate("() => document.querySelectorAll('#timeline .tick').length") == 4,
              str(page.evaluate("() => document.querySelectorAll('#timeline .tick').length")))
        check("새로고침 뒤 💾 가이드 저장 버튼 열림", page.evaluate(
            "() => !document.querySelector('#saveBtn').disabled"))
        check("새로고침 뒤 🗑 전체 지우기 버튼 열림", page.evaluate(
            "() => !document.querySelector('#resetBtn').disabled"))
        check("새로고침 뒤 자동 저장 표시줄 보임", page.evaluate(
            "() => document.querySelector('#draftNote').classList.contains('show')"
            " && document.querySelector('#draftNoteTxt').textContent.indexOf('박자 4개') >= 0"),
              page.evaluate("() => document.querySelector('#draftNoteTxt').textContent"))
        check("새로고침 뒤 노래 파일 안내도 복원 상태 안내", "찍어 둔 박자 4개는 그대로 있어요" in page.evaluate(
            "() => document.querySelector('#fileInfo').textContent"),
              page.evaluate("() => document.querySelector('#fileInfo').textContent"))
        page.click("#previewBtn")
        page.wait_for_timeout(120)
        chart = json.loads(page.evaluate("() => document.querySelector('#preview').textContent"))
        print("   · 미리보기: " + json.dumps(chart, ensure_ascii=False))
        check("새로고침 뒤 미리보기 .json = 4개 · 제목 · 길이",
              len(chart["notes"]) == 4 and chart["title"] == "78 자동 저장" and 7900 <= chart["durationMs"] <= 8100,
              json.dumps(chart, ensure_ascii=False)[:220])

        # ---------- 다른 페이지 갔다가 뒤로
        page.goto(f"{BASE}/smart-kicker/index.html", wait_until="load")
        page.wait_for_timeout(400)
        page.go_back()
        page.wait_for_function("() => !!window.RM", timeout=15000)
        page.wait_for_timeout(300)
        n3 = page.evaluate("() => RM.notes()")
        check("다른 페이지 갔다가 뒤로 와도 박자 4개", n3 == notes4, json.dumps(n3))
        check("돌아온 화면 도장 4개 · 저장 버튼 열림",
              page.evaluate("() => document.querySelectorAll('#stamps .stamp').length") == 4
              and page.evaluate("() => !document.querySelector('#saveBtn').disabled"))

        # ---------- 복원 뒤 다른 노래를 고르기
        page.set_input_files("#audioFile", WAV6)
        page.wait_for_function("() => RM.ready()", timeout=8000)
        page.wait_for_timeout(400)
        n4 = page.evaluate("() => RM.notes()")
        d2 = draft(page)
        print("   · 노래 다시 고른 뒤: " + json.dumps(n4) + " / 초안 길이 " + str(d2 and d2["durationMs"]))
        check("노래를 다시 골라도 찍은 박자 안 지워짐", n4 == notes4, json.dumps(n4))
        check("노래를 다시 골라도 제목 유지(파일 이름으로 덮지 않음)",
              page.evaluate("() => document.querySelector('#title').value") == "78 자동 저장",
              page.evaluate("() => document.querySelector('#title').value"))
        check("노래 길이는 새 파일 기준(≈6000ms)으로 갱신", d2 and 5900 <= d2["durationMs"] <= 6100,
              json.dumps(d2 and d2["durationMs"]))
        page.click("#previewBtn")
        page.wait_for_timeout(120)
        chart2 = json.loads(page.evaluate("() => document.querySelector('#preview').textContent"))
        check("미리보기 길이도 새 노래 기준 · 박자 4개", 5900 <= chart2["durationMs"] <= 6100 and len(chart2["notes"]) == 4,
              json.dumps(chart2, ensure_ascii=False)[:200])

        # ---------------------------------------------------------- 뒤로가기 = 캐비닛만 닫기
        section("4. 캐비닛 열고 폰 뒤로가기 → 캐비닛만 닫힘 · 박자 유지")
        page.click("#gameRecBtn")
        page.wait_for_selector("#pv.open", timeout=5000)
        page.wait_for_timeout(300)
        hist_state = page.evaluate("() => history.state")
        check("캐비닛을 열면 history 에 자리 하나 생김", hist_state == {"skRhythmCabinet": 1}, json.dumps(hist_state))
        page.wait_for_function("() => RM.pv.state().songMs > 700", timeout=6000)
        page.keyboard.press("Space")
        page.wait_for_timeout(420)
        page.keyboard.press("Space")
        page.wait_for_timeout(250)
        n5 = page.evaluate("() => RM.count()")
        check("캐비닛 안에서 2개 더 찍힘 (총 6개)", n5 == 6, str(n5))
        page.go_back()
        page.wait_for_timeout(500)
        check("뒤로가기해도 페이지를 떠나지 않음", "rhythm-maker.html" in page.url, page.url)
        check("뒤로가기로 캐비닛이 닫힘", page.evaluate(
            "() => !document.querySelector('#pv').classList.contains('open')"))
        check("뒤로가기 뒤 박자 6개 그대로", page.evaluate("() => RM.count()") == 6,
              str(page.evaluate("() => RM.notes()")))
        check("뒤로가기 뒤 개수 표시 6 · 초안 6개", page.evaluate(
            "() => document.querySelector('#count').textContent") == "6" and len(draft(page)["notes"]) == 6,
              str(page.evaluate("() => [document.querySelector('#count').textContent, RM.draft().notes.length]")))
        check("뒤로가기 뒤 history 자리 정리됨", page.evaluate("() => history.state") in (None, {}),
              json.dumps(page.evaluate("() => history.state")))
        # ■ 그만 보기로 닫아도 history 가 쌓이지 않는지
        page.click("#gameRecBtn")
        page.wait_for_selector("#pv.open", timeout=5000)
        page.wait_for_timeout(250)
        page.click("#pvClose")
        page.wait_for_timeout(400)
        check("■ 그만 보기로 닫아도 캐비닛 닫힘 · 페이지 유지", page.evaluate(
            "() => !document.querySelector('#pv').classList.contains('open')") and "rhythm-maker.html" in page.url)
        check("■ 그만 보기 뒤 history 자리 정리됨", page.evaluate("() => history.state") in (None, {}),
              json.dumps(page.evaluate("() => history.state")))
        check("■ 그만 보기 뒤에도 박자 6개", page.evaluate("() => RM.count()") == 6)

        ov = overflow(page)
        print("   · 넘침: " + json.dumps(ov))
        check("데스크톱(1366×768) 가로 넘침 없음", ov["doc"] <= 0 and ov["pv"] <= 0 and ov["road"] <= 0, json.dumps(ov))

        # 캡처 — 복원된 박자 + 자동 저장 표시
        page.wait_for_function("() => !document.querySelector('#toast').classList.contains('show')", timeout=6000)
        page.wait_for_timeout(300)
        page.evaluate("() => { document.querySelector('#toast').style.display = 'none'; }")
        page.screenshot(path=SHOT)
        check("캡처 저장 (downloads/smart-kicker-v78-draft-autosave.png)", os.path.exists(SHOT))

        # ---------------------------------------------------------- 🗑 전체 지우기
        section("5. 🗑 전체 지우기 → 초안까지 삭제")
        page.once("dialog", lambda dlg: dlg.accept())
        page.click("#resetBtn")
        page.wait_for_timeout(300)
        check("🗑 뒤 박자 0개", page.evaluate("() => RM.count()") == 0, str(page.evaluate("() => RM.notes()")))
        check("🗑 뒤 localStorage 초안 삭제", raw_draft(page) is None, str(raw_draft(page)))
        check("🗑 뒤 개수 표시 0 · 저장 버튼 잠김", page.evaluate(
            "() => document.querySelector('#count').textContent") == "0"
            and page.evaluate("() => document.querySelector('#saveBtn').disabled"))
        check("🗑 뒤 자동 저장 표시줄 숨김", page.evaluate(
            "() => !document.querySelector('#draftNote').classList.contains('show')"))
        page.wait_for_timeout(500)
        check("🗑 뒤 잠시 기다려도 초안이 되살아나지 않음", raw_draft(page) is None, str(raw_draft(page)))
        page.reload(wait_until="load")
        page.wait_for_function("() => !!window.RM", timeout=15000)
        page.wait_for_timeout(250)
        check("지우고 새로고침 → notes.length 0", page.evaluate("() => RM.count()") == 0,
              str(page.evaluate("() => RM.notes()")))
        check("지우고 새로고침 → 제목도 빈칸", page.evaluate("() => document.querySelector('#title').value") == "",
              page.evaluate("() => document.querySelector('#title').value"))
        check("지우고 새로고침 → 복원 알림 없음", "임시 저장된" not in page.evaluate(
            "() => document.querySelector('#toast').textContent"),
              page.evaluate("() => document.querySelector('#toast').textContent"))
        check("데스크톱 JS 오류 0건", not errs, "; ".join(errs[:3]))
        ctx.close()

        # ---------------------------------------------------------- 폰 (390×844)
        section("6. 폰(390×844) — 초안 복원 · 뒤로가기로 캐비닛 닫기 · 넘침 0")
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                   is_mobile=True, has_touch=True, reduced_motion="no-preference")
        mctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        mp = mctx.new_page()
        merrs = []
        mp.on("pageerror", lambda e: merrs.append("pageerror: " + str(e)))
        mp.on("console", lambda m: merrs.append("console: " + m.text) if m.type == "error" else None)
        open_rm(mp)
        mp.set_input_files("#audioFile", WAV8)
        mp.wait_for_function("() => RM.ready()", timeout=8000)
        mp.fill("#title", "78 폰 임시저장")
        mp.wait_for_timeout(400)
        mp.click("#gameRecBtn")
        mp.wait_for_selector("#pv.open", timeout=5000)
        mp.wait_for_function("() => RM.pv.state().songMs > 600", timeout=6000)
        box = mp.evaluate("""() => { const r = document.getElementById('pvRoad').getBoundingClientRect();
          return {x: r.x, y: r.y, w: r.width, h: r.height}; }""")
        for frac in (0.75, 0.25, 0.75):
            mp.mouse.click(box["x"] + box["w"] * frac, box["y"] + box["h"] * 0.55)
            mp.wait_for_timeout(330)
        nm = mp.evaluate("() => RM.notes()")
        print("   · 폰에서 찍힘: " + json.dumps(nm))
        check("폰 터치로 3개 찍힘", len(nm) == 3, json.dumps(nm))
        ovm = overflow(mp)
        check("폰 캐비닛 가로 넘침 없음", ovm["doc"] <= 0 and ovm["pv"] <= 0 and ovm["road"] <= 0, json.dumps(ovm))
        mp.go_back()
        mp.wait_for_timeout(500)
        check("폰 뒤로가기 → 캐비닛만 닫힘 · 페이지 유지", "rhythm-maker.html" in mp.url
              and mp.evaluate("() => !document.querySelector('#pv').classList.contains('open')"),
              mp.url)
        check("폰 뒤로가기 뒤 박자 3개 그대로 · 초안 3개", mp.evaluate("() => RM.count()") == 3
              and len(draft(mp)["notes"]) == 3,
              str(mp.evaluate("() => [RM.count(), RM.draft().notes.length]")))
        mp.reload(wait_until="load")
        mp.wait_for_function("() => !!window.RM", timeout=15000)
        toast_m = mp.evaluate("() => document.querySelector('#toast').textContent")
        mp.wait_for_timeout(200)
        check("폰 새로고침 뒤 3개 복원", mp.evaluate("() => RM.count()") == 3, str(mp.evaluate("() => RM.notes()")))
        check("폰 새로고침 뒤 복원 알림", "임시 저장된 박자 3개" in toast_m, toast_m)
        check("폰 새로고침 뒤 제목 복원", mp.evaluate("() => document.querySelector('#title').value") == "78 폰 임시저장",
              mp.evaluate("() => document.querySelector('#title').value"))
        ovm2 = overflow(mp)
        check("폰 본 화면 가로 넘침 없음", ovm2["doc"] <= 0 and ovm2["body"] <= 0, json.dumps(ovm2))
        check("폰 자동 저장 표시줄이 화면 안에 들어감", mp.evaluate("""() => {
          const el = document.getElementById('draftNote');
          const r = el.getBoundingClientRect();
          return el.classList.contains('show') && r.right <= innerWidth + 1 && r.left >= -1;
        }"""), mp.evaluate("() => { const r = document.getElementById('draftNote').getBoundingClientRect(); return [r.left, r.right, innerWidth]; }"))
        mp.wait_for_function("() => !document.querySelector('#toast').classList.contains('show')", timeout=6000)
        mp.wait_for_timeout(300)
        mp.evaluate("() => { document.querySelector('#toast').style.display = 'none'; }")
        mp.screenshot(path=SHOT_MOBILE)
        check("폰 캡처 저장", os.path.exists(SHOT_MOBILE))
        check("폰 JS 오류 0건", not merrs, "; ".join(merrs[:3]))
        mctx.close()

        # ---------------------------------------------------------- 히트바 두께·판정선 정렬
        section("7. 히트바 더 두껍게 (26~30px) — 판정선 정렬 · 노트도 두툼 — index.html + rhythm-maker.html")
        idx_h = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        mk_h = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
        check("index: 히트바 두께 26~30px", "--hb:clamp(26px,3.2vh,30px)" in idx_h)
        check("index: 히트바 가운데 = 판정선 86%", "top:calc(86% - var(--hb) * .5)" in idx_h)
        check("index: 판정선 hitY 는 그대로 h*0.86", "var hitY = h * 0.86;" in idx_h)
        check("index: 노트 두께 22~26px", "--nh:clamp(22px,2.4vh,26px)" in idx_h)
        check("index: 노트 가운데를 판정선에 (margin 반만큼 올림)", "margin-top:calc(var(--nh) * -.5)" in idx_h)
        check("index: 세로 폰은 20px/16px 로 살짝 줄임", ".rc-hitbar{--hb:20px}" in idx_h and ".rc-note{--nh:16px}" in idx_h)
        check("rhythm-maker: 히트바 두께 26~30px", "--hb:clamp(26px,3.4vh,30px)" in mk_h)
        check("rhythm-maker: 히트바 가운데 = 판정선 87.5%", "top:calc(87.5% - var(--hb) * .5)" in mk_h)
        check("rhythm-maker: 판정선 hitY 는 그대로 h*0.875", "var hitY = h * 0.875;" in mk_h)
        check("rhythm-maker: 노트 두께 22~26px · 가운데 정렬",
              "--nh:clamp(22px,2.8vh,26px)" in mk_h and "margin-top:calc(var(--nh) * -.5)" in mk_h)

        GEO_IDX = """() => {
          const road = document.querySelector('#rhythmRoadRed');
          const bar = document.querySelector('#rhythmHitbarRed');
          if (!road || !bar) return null;
          const rr = road.getBoundingClientRect(), br = bar.getBoundingClientRect();
          const notes = [...document.querySelectorAll('#rhythmNotesRed .rc-note')]
            .filter(n => n.style.display !== 'none').slice(0, 4)
            .map(n => { const r = n.getBoundingClientRect();
              return { h: +r.height.toFixed(1), cy: +((r.top + r.height/2) - rr.top).toFixed(1),
                       tr: n.style.transform }; });
          return { roadH: road.clientHeight, roadW: Math.round(rr.width), barH: +br.height.toFixed(1),
                   barCenter: +((br.top + br.height/2) - rr.top).toFixed(1), hitY: +(road.clientHeight*0.86).toFixed(1),
                   notes: notes, over: document.documentElement.scrollWidth - innerWidth };
        }"""
        RM_GEO = """() => {
          const road = document.getElementById('pvRoad');
          const bar = document.getElementById('pvHitbar');
          const rr = road.getBoundingClientRect(), br = bar.getBoundingClientRect();
          const notes = [...document.querySelectorAll('#pvNotes .pv-note')]
            .filter(n => n.style.display !== 'none').slice(0, 4)
            .map(n => { const r = n.getBoundingClientRect();
              return { h: +r.height.toFixed(1), cy: +((r.top + r.height/2) - rr.top).toFixed(1),
                       tr: n.style.transform }; });
          const pv = document.getElementById('pv');
          return { roadH: road.clientHeight, barH: +br.height.toFixed(1),
                   barCenter: +((br.top + br.height/2) - rr.top).toFixed(1), hitY: +(road.clientHeight*0.875).toFixed(1),
                   notes: notes, over: document.documentElement.scrollWidth - innerWidth,
                   pvOver: pv.scrollWidth - pv.clientWidth };
        }"""

        def geo_ok(g, tol=1.6):
            if not g:
                return False, "no geometry"
            ok = abs(g["barCenter"] - g["hitY"]) <= tol
            bad = [n for n in g["notes"] if abs(n["cy"] - float(re.sub(r"[^0-9.\-]", "", n["tr"]) or 0)) > 1.0]
            return ok and not bad, json.dumps(g, ensure_ascii=False)[:300]

        # index.html — 진짜 게임 화면(2줄 캐비닛)
        for w, hgt, tag, shot in ((1600, 900, "desktop", SHOT_BAR), (390, 844, "mobile", SHOT_BAR_MOBILE)):
            gctx = browser.new_context(viewport={"width": w, "height": hgt}, reduced_motion="no-preference",
                                       is_mobile=(tag == "mobile"), has_touch=(tag == "mobile"),
                                       device_scale_factor=2 if tag == "mobile" else 1)
            gctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}');"
                                 "localStorage.removeItem('sk_settings_v1');}catch(e){}")
            gp = gctx.new_page()
            gerrs = []
            gp.on("pageerror", lambda e: gerrs.append(str(e)))
            gp.goto(f"{BASE}/smart-kicker/index.html?room=9879", wait_until="load")
            gp.wait_for_function("() => window.SK && SK.App", timeout=25000)
            gp.wait_for_timeout(600)
            gp.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'arrest', lanes: 2, maxMiss: 0 })")
            gp.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running' && SK.App.run.mode === 'rhythm'", timeout=25000)
            gp.wait_for_timeout(4200)
            g = gp.evaluate(GEO_IDX)
            print(f"   · index {tag}: " + json.dumps(g, ensure_ascii=False)[:260])
            lo, hi = (26, 30) if tag == "desktop" else (18, 26)
            check(f"index {tag}: 히트바 두께 {lo}~{hi}px", g and lo <= g["barH"] <= hi, g and g["barH"])
            okg, det = geo_ok(g)
            check(f"index {tag}: 판정선이 히트바 가운데와 일치 · 노트 가운데도 판정선", okg, det)
            nl = (22, 26) if tag == "desktop" else (14, 18)
            check(f"index {tag}: 노트 두께 {nl[0]}~{nl[1]}px", g and g["notes"] and all(
                nl[0] <= n["h"] <= nl[1] for n in g["notes"]), json.dumps(g and [n["h"] for n in g["notes"]]))
            check(f"index {tag}: 가로 넘침 없음", g and g["over"] <= 0, g and g["over"])
            gp.screenshot(path=shot)
            check(f"index {tag}: 캡처 저장", os.path.exists(shot))
            check(f"index {tag}: JS 오류 0건", not gerrs, "; ".join(gerrs[:2]))
            gp.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
            gp.wait_for_timeout(300)
            gctx.close()

        # rhythm-maker.html — 2줄 캐비닛(노래 고르고 박자 몇 개)
        rctx = browser.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="no-preference")
        rctx.add_init_script(f"try{{localStorage.setItem('sk_owner_gate_v2','{GATE_HASH}')}}catch(e){{}}")
        rp = rctx.new_page()
        rerrs = []
        rp.on("pageerror", lambda e: rerrs.append(str(e)))
        open_rm(rp)
        rp.set_input_files("#audioFile", WAV8)
        rp.wait_for_function("() => RM.ready()", timeout=8000)
        for ms in (1200, 2000, 2800, 3600, 4400, 5200):
            rp.evaluate(f"() => RM.addNote({ms})")
        rp.evaluate("() => RM.pv.open('test')")
        rp.wait_for_selector("#pv.open", timeout=5000)
        rp.wait_for_function("() => RM.pv.state().songMs > 900 && RM.pv.state().songMs < 2400", timeout=8000)
        rpg = rp.evaluate(RM_GEO)
        print("   · rhythm-maker 캐비닛: " + json.dumps(rpg, ensure_ascii=False)[:260])
        check("rhythm-maker: 히트바 두께 26~30px", rpg and 26 <= rpg["barH"] <= 30, rpg and rpg["barH"])
        okr, detr = geo_ok(rpg)
        check("rhythm-maker: 판정선이 히트바 가운데와 일치 · 노트 가운데도 판정선", okr, detr)
        check("rhythm-maker: 노트 두께 22~26px", rpg and rpg["notes"] and all(
            22 <= n["h"] <= 26 for n in rpg["notes"]), json.dumps(rpg and [n["h"] for n in rpg["notes"]]))
        check("rhythm-maker: 가로 넘침 없음", rpg and rpg["over"] <= 0 and rpg["pvOver"] <= 0,
              json.dumps(rpg and [rpg["over"], rpg["pvOver"]]))
        rp.evaluate("() => { document.querySelector('#toast').style.display = 'none'; }")
        rp.screenshot(path=SHOT_BAR_RM)
        check("rhythm-maker: 캐비닛 캡처 저장", os.path.exists(SHOT_BAR_RM))
        check("rhythm-maker: JS 오류 0건", not rerrs, "; ".join(rerrs[:2]))
        rctx.close()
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
