#!/usr/bin/env python3
"""SMART KICKER v87 — 💼 퇴사할게요 완급·콤보 박자 개편 (중간 78 · 어려움 99)
---------------------------------------------------------------------
사용자 요청: "그게 아니고 지루하잖아 계속차면" — 같은 속도로 쉬지 않고 계속 나오는
             어려움(116개)을, 쉬어가는 틈과 연속 콤보가 살아 있는 완급 조절 차트로 교체.

A. 문법(esprima) · 버전(Patch 1.0.87 · ?v=87 · sw.js smartkick-v87) · 표지/음원 등록
B. 구현 확인 — core.js RHYTHM_QUIT_EASY 46(유지) · NORMAL 78 · HARD 99 · bpm 120 · 78000ms ·
   초급 ⊂ 중급 ⊂ 어려움 · 2연타 9곳(244ms) · 1~2초 쉼표 13곳 · previewStartSec 39
C. 게임 규칙 단위 테스트 (tests/index.html) — 퇴사할게요 단위 테스트 포함
D. 전광판 데스크톱(1366×768) — **도장코드 test_v87(정규화 0087) 전용 방**에서만 확인
   D0. 도장코드가 0000 이 아님(0087) — 실사용 방 보호
   D1. 홈 🎵 리듬 카드에 💼 퇴사할게요 버튼 (어려움 99박 안내)
   D2. 곡 선택 — 6곡 · 표지 512×512 로드 · BPM 120 · 1:18 · 박자 46개
   D3. 난이도 ★1/★2/★3 · 박자 46/78/99
   D4. 🎧 1초 멈추면 미리듣기 — 39초(마지막 후렴)부터 15초 · 볼륨 0.32
   D5. ▶ 게임 시작(어려움) — quit-78s.mp3 재생 · 99박자 · 첫 노트 8.29초 · 플레이 캡처
E. 폰(390×844) — 표지·별점·곡 이름 · 어려움 99 · 넘침 0 · 캡처

⚠️ 이 테스트는 절대 도장코드 0000 방에 붙지 않습니다: 주소에 ?room=test_v87 을 붙이고
   (앱의 4자리 정규화로 0087 방), 시작 전에 방 코드를 확인합니다. 리셋 버튼은 누르지 않습니다.

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v87-quit.py
"""
import http.server
import json
import os
import re
import socketserver
import struct
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8887
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_SELECT = os.path.join(SHOTS, "smart-kicker-v87-quit-select.png")
SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v87-quit-play.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v87-quit-mobile.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
TEST_ROOM_PARAM = "test_v87"
TEST_ROOM_CODE = "0087"          # 4자리 정규화 결과 (test_v87 → 87 → 0087)

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 74 + "\n" + t + "\n" + "=" * 74)


class Limited:
    """Range 응답용 파일 리더 (브라우저가 mp3 를 seek 할 수 있게 — GitHub Pages 와 같은 동작)"""

    def __init__(self, f, n):
        self.f, self.n = f, n

    def read(self, amt=-1):
        if self.n <= 0:
            return b""
        if amt is None or amt < 0:
            amt = self.n
        data = self.f.read(min(amt, self.n))
        self.n -= len(data)
        return data

    def close(self):
        self.f.close()


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WS, **kw)

    def send_head(self):
        path = self.translate_path(self.path)
        if not os.path.isfile(path):
            return super().send_head()
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", "").strip())
        if not m:
            return super().send_head()
        size = os.path.getsize(path)
        start = int(m.group(1)) if m.group(1) else 0
        end = int(m.group(2)) if m.group(2) else size - 1
        end = min(end, size - 1)
        if start > end or start >= size:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        return Limited(f, end - start + 1)


class Srv(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve():
    srv = Srv(("127.0.0.1", PORT), QuietHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


# ------------------------------------------------------------------ A
def syntax_check():
    section("A. 문법 · 버전 · 서비스워커 · 에셋 등록")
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
    check("sw.js CACHE = smartkick-v87", "'smartkick-v87'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=87", all(f"./js/{n}.js?v=87" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.87", "Patch 1.0.87" in idx)
    check("index.html js ?v=87", all(f"js/{n}.js?v=87" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.87", "Patch 1.0.87" in sen)
    check("sensor.html js ?v=87", "js/core.js?v=87" in sen and "js/sensor-core.js?v=87" in sen)
    check("rhythm-maker.html owner-gate ?v=87", "js/owner-gate.js?v=87" in mk)
    check("v86 표기 남음 없음", not any("?v=86" in t or "Patch 1.0.86" in t or "smartkick-v86" in t
                                        for t in (idx, sen, mk, sw)))
    check("sw.js 에 퇴사할게요 표지", "./art/album-quit.png" in sw)
    check("sw.js 에 퇴사할게요 음원", "./audio/quit-78s.mp3" in sw)

    cover = os.path.join(ROOT, "art", "album-quit.png")
    check("표지 파일 있음 art/album-quit.png", os.path.isfile(cover))
    check("표지 512×512 PNG", os.path.isfile(cover) and png_size(cover) == (512, 512), str(png_size(cover) if os.path.isfile(cover) else None))
    check("표지 파일 크기 5KB~1MB", os.path.isfile(cover) and 5000 < os.path.getsize(cover) < 1024 * 1024,
          str(os.path.getsize(cover) if os.path.isfile(cover) else 0))
    audio = os.path.join(ROOT, "audio", "quit-78s.mp3")
    check("음원 파일 있음 audio/quit-78s.mp3", os.path.isfile(audio))
    check("음원 크기 1MB 이상", os.path.isfile(audio) and os.path.getsize(audio) > 1024 * 1024,
          str(os.path.getsize(audio) if os.path.isfile(audio) else 0))


# ------------------------------------------------------------------ B
def js_array(core, name):
    m = re.search(r"var %s = \[(.*?)\];" % name, core, re.S)
    if not m:
        return None
    body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    return [int(x) for x in re.findall(r"-?\d+", body)]


def _runs(gaps, limit):
    """limit 이상 쉼표로 끊어지는 '연속으로 차는 구간'들의 길이 목록"""
    cur = []
    for g in gaps:
        if g >= limit:
            yield cur
            cur = []
        else:
            cur.append(g)
    yield cur


def implementation_check():
    section("B. 구현 확인 — 퇴사할게요 차트·곡 정보·표지·미리듣기")
    core, idx = read("js/core.js"), read("index.html")

    easy = js_array(core, "RHYTHM_QUIT_EASY")
    normal = js_array(core, "RHYTHM_QUIT_NORMAL")
    hard = js_array(core, "RHYTHM_QUIT_HARD")
    check("RHYTHM_QUIT_EASY 46개", easy is not None and len(easy) == 46, str(len(easy or [])))
    check("RHYTHM_QUIT_NORMAL 78개", normal is not None and len(normal) == 78, str(len(normal or [])))
    check("RHYTHM_QUIT_HARD 99개", hard is not None and len(hard) == 99, str(len(hard or [])))
    if easy and normal and hard:
        check("초급 ⊂ 중간 ⊂ 어려움 (초급 박자 그대로)", set(easy) <= set(normal) <= set(hard),
              f"{len(set(easy) - set(normal))} / {len(set(normal) - set(hard))} 개 어긋남")
        check("초급 첫 노트 8.29초 · 마지막 74.29초", easy[0] == 8290 and easy[-1] == 74292,
              f"{easy[0]} / {easy[-1]}")
        gaps = [b - a for a, b in zip(hard, hard[1:])]
        check("어려움 최소 간격 240ms 이상 (2연타 · 반동 140ms 보다 넉넉)", min(gaps) >= 240, str(min(gaps)))
        check("어려움 2연타 콤보 9곳 (간격 244~255ms)", sum(1 for g in gaps if g < 300) == 9,
              str(sum(1 for g in gaps if g < 300)))
        check("어려움 1~2초 쉬어가는 구간 13곳", sum(1 for g in gaps if g >= 1000) == 13,
              str(sum(1 for g in gaps if g >= 1000)))
        check("어려움이 v86처럼 계속 이어지지 않음 (24박 넘게 쉼표 없음)",
              max(len(gp) for gp in _runs(gaps, 1000)) <= 24,
              str(max(len(gp) for gp in _runs(gaps, 1000))))
        ngaps = [b - a for a, b in zip(normal, normal[1:])]
        check("중간 1~2초 숨돌릴 틈 17곳", sum(1 for g in ngaps if g >= 1000) == 17,
              str(sum(1 for g in ngaps if g >= 1000)))
        check("모든 노트가 곡 길이(78000ms) 안", max(hard) < 78000, str(max(hard)))

    m = re.search(r"\{ id: 'quit',(.*?)\},?\n", core, re.S)
    track = m.group(1) if m else ""
    check("RHYTHM_TRACKS 에 id: 'quit'", bool(m))
    check("퇴사할게요 곡 이름 💼 퇴사할게요", "label: '💼 퇴사할게요'" in track, track[:160])
    check("퇴사할게요 bpm 120", "bpm: 120" in track)
    check("퇴사할게요 durationMs 78000", "durationMs: 78000" in track)
    check("퇴사할게요 음원 audio/quit-78s.mp3", "'audio/quit-78s.mp3'" in track)
    check("퇴사할게요 previewStartSec 39", "previewStartSec: 39" in track)
    check("퇴사할게요 charts easy/normal/hard 연결",
          "easy: RHYTHM_QUIT_EASY" in track and "normal: RHYTHM_QUIT_NORMAL" in track
          and "hard: RHYTHM_QUIT_HARD" in track)
    check("표지 표 RHYTHM_COVERS.quit", "quit: 'art/album-quit.png'" in core)
    check("미리듣기 표 RHYTHM_PREVIEW_SEC.quit = 39",
          "quit: 39 }" in core or "quit: 39}" in core)
    check("곡 설명에 SOYEON · 1분 18초", "퇴사할게요 (SOYEON) · 1분 18초" in core)

    check("홈 리듬 카드에 💼 퇴사할게요 버튼", 'data-v="quit"' in idx and "💼 퇴사할게요" in idx)
    check("도움말에 퇴사할게요 박자 46·78·99", "퇴사할게요</b> — 초급 46·중간 78·어려움 99박" in idx)


# ------------------------------------------------------------------ helpers
def open_page(browser, w=1366, h=768, mobile=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(
        "try{localStorage.setItem('sk_owner_gate_v2','%s');"
        "localStorage.removeItem('sk_settings_v1');"
        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, TEST_ROOM_CODE))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"{BASE}/smart-kicker/index.html?room={TEST_ROOM_PARAM}", wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=20000)
    return ctx, page, errs


def pv(page):
    return page.evaluate("() => SK.rhythm.select.preview.state()")


def playing_now(page):
    return page.evaluate("() => { const s = SK.rhythm.select.preview.state(); return !!(s.playing && s.paused === false); }")


def waiting_playing(page, timeout=6000):
    page.wait_for_function(
        "() => { const s = SK.rhythm.select.preview.state(); return !!(s.playing && s.paused === false); }",
        timeout=timeout)


def no_overflow(page):
    return page.evaluate("""() => {
        const d = document.documentElement;
        return { sw: d.scrollWidth, cw: d.clientWidth,
                 wide: Array.from(document.querySelectorAll('body *')).filter(el => {
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.right > d.clientWidth + 1.5;
                 }).slice(0, 4).map(el => el.id || el.className || el.tagName) };
    }""")


def open_select(page, track=None):
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(120)
    page.evaluate("() => SK.rhythm.start({ select: true })")
    page.wait_for_timeout(120)
    if track:
        page.evaluate("(id) => SK.rhythm.select.pick(id)", track)
        page.wait_for_timeout(100)


# ------------------------------------------------------------------ D
def desktop(browser):
    section("D. 전광판 데스크톱(1366×768) — 💼 퇴사할게요")
    ctx, page, errs = open_page(browser)

    # ---- D0. 실사용 방(0000) 보호
    room = page.evaluate("() => SK.App.settings.roomCode")
    print(f"   · 접속 방: {room} (주소 ?room={TEST_ROOM_PARAM})")
    check("D0 테스트 방 0087 으로 접속 (0000 아님)", room == TEST_ROOM_CODE, str(room))
    check("D0 화면 도장코드도 0087", page.evaluate("() => (document.querySelector('#roomText')||{}).textContent") == TEST_ROOM_CODE,
          page.evaluate("() => (document.querySelector('#roomText')||{}).textContent"))

    # ---- D1. 홈 카드 버튼
    btn = page.query_selector('.mc-set[data-set="rhythmTrack"] [data-v="quit"]')
    check("D1 홈 리듬 카드에 💼 퇴사할게요 버튼 있음", btn is not None)
    if btn:
        check("D1 버튼 글자 · 박자 안내", "💼 퇴사할게요" in btn.inner_text() and "99" in (btn.get_attribute("title") or ""),
              btn.get_attribute("title"))

    # ---- D2. 곡 선택 — 표지·곡 정보
    open_select(page, "quit")
    page.evaluate("() => SK.rhythm.select.lanes(1)")      # 초급 기준으로 먼저 읽습니다
    page.wait_for_timeout(150)
    st = page.evaluate("() => SK.rhythm.select.state()")
    print("   · 곡 선택: " + json.dumps({k: st[k] for k in ("count", "id", "song", "meta", "stars", "starsText", "noteCount", "cover")},
                                        ensure_ascii=False))
    check("D2 곡 선택 화면이 떠 있음", page.evaluate("() => SK.rhythm.select.showing()"))
    check("D2 곡 6개 (기본·빠른·케이팝·체포·MHL·퇴사)", st["count"] == 6, str(st["count"]))
    check("D2 목록에 quit 포함", "quit" in st["ids"], ",".join(st["ids"]))
    check("D2 고른 곡 = quit", st["id"] == "quit", st["id"])
    check("D2 곡 이름 💼 퇴사할게요", st["song"].strip() == "💼 퇴사할게요", st["song"])
    check("D2 안내 BPM 120 · 1:18 · 박자 46개", "BPM 120" in st["meta"] and "1:18" in st["meta"] and "박자 46개" in st["meta"],
          st["meta"])
    check("D2 표지 경로 art/album-quit.png", st["cover"] == "art/album-quit.png", st["cover"])
    cover_info = page.evaluate("""() => {
        const el = document.querySelector('#rselCover');
        return el ? { src: el.getAttribute('src'), w: el.naturalWidth, h: el.naturalHeight,
                      complete: el.complete, shown: el.getBoundingClientRect().width } : null;
    }""")
    print("   · 표지: " + json.dumps(cover_info, ensure_ascii=False))
    check("D2 표지가 실제로 로드됨 (naturalWidth 512)", cover_info and cover_info["w"] == 512 and cover_info["h"] == 512,
          json.dumps(cover_info, ensure_ascii=False))
    check("D2 표지가 화면에 보임 (폭 100px 이상)", cover_info and cover_info["shown"] >= 100, str(cover_info and cover_info["shown"]))
    # 표지 픽셀이 새 표지인지 — 이전 곡(MHL)과 다른 파일
    check("D2 이전/다음 표지 미리보기와 구분", st["prevCover"] != st["cover"] and st["nextCover"] != st["cover"],
          f'{st["prevCover"]} / {st["nextCover"]}')

    # ---- D3. 난이도 ★1/★2/★3 · 46/78/99
    for lanes, notes, stars in ((1, 46, 1), (2, 78, 2), (3, 99, 3)):
        page.evaluate("(v) => SK.rhythm.select.lanes(v)", lanes)
        page.wait_for_timeout(120)
        ch = page.evaluate("(v) => SK.rhythm.diff.chart('quit', v)", lanes)
        sel = page.evaluate("() => SK.rhythm.select.state()")
        print(f"   · 난이도 {ch['label']}: 박자 {ch['notes']} · 별점 {ch['text']} · 안내 {sel['meta']}")
        check(f"D3 {ch['label']} 박자 {notes}개", ch["notes"] == notes, str(ch["notes"]))
        check(f"D3 {ch['label']} 별점 ★{stars}", ch["stars"] == stars and ch["text"] == "★" * stars + "☆" * (5 - stars),
              f'{ch["stars"]} {ch["text"]}')
        check(f"D3 {ch['label']} 화면 안내도 박자 {notes}개", f"박자 {notes}개" in sel["meta"], sel["meta"])
        check(f"D3 {ch['label']} 표지 위 별점 배지", sel["stars"] == stars and sel["starsText"].strip().startswith("★" * stars),
              f'{sel["stars"]} {sel["starsText"]}')
    badge = page.evaluate("() => SK.rhythm.diff.badge()")
    check("D3 별점 배지가 표지 안(위쪽)에 붙어 있음", badge and 0 <= badge["top"] <= 40, json.dumps(badge, ensure_ascii=False)[:200])
    page.evaluate("() => SK.rhythm.select.lanes(2)")

    # ---- D4. 1초 멈추면 미리듣기 — 39초부터
    page.evaluate("() => { try { SK.rhythm.select.preview.stop(); } catch (e) {} }")
    page.wait_for_timeout(80)
    page.evaluate("() => { window.__t0 = performance.now(); SK.rhythm.select.preview.arm(); }")
    page.wait_for_timeout(400)
    p0 = pv(page)
    check("D4 1초 전에는 조용함", p0["paused"] is True and not p0["playing"], json.dumps(p0, ensure_ascii=False)[:200])
    waiting_playing(page)
    t = page.evaluate("() => performance.now() - window.__t0")
    p1 = pv(page)
    print(f"   · 멈춤 → 미리듣기 {t:.0f}ms: " + json.dumps({k: p1[k] for k in ("trackId", "currentTime", "volume", "src", "badge", "badgeText")},
                                                           ensure_ascii=False))
    check("D4 약 1.0~1.5초 뒤 미리듣기 시작", 950 <= t <= 1600, f"{t:.0f}ms")
    check("D4 미리듣기 곡 = quit", p1["trackId"] == "quit", str(p1["trackId"]))
    check("D4 하이라이트 39초 부근부터 (39~42초)", 39 <= p1["currentTime"] <= 42.5, str(p1["currentTime"]))
    check("D4 소리 파일이 quit-78s.mp3", "quit-78s.mp3" in (p1["src"] or ""), p1["src"])
    check("D4 미리듣기 볼륨 0.32", abs((p1["volume"] or 0) - 0.32) < 0.001, str(p1["volume"]))
    check("D4 🎧 미리듣기 배지", p1["badge"] is True, str(p1["badge"]))
    # 표지 위 별점과 함께 곡 선택 캡처
    page.wait_for_function("""() => {
        const el = document.querySelector('#rselPreview');
        return el && el.classList.contains('on') && Number(getComputedStyle(el).opacity) > 0.9;
    }""", timeout=3000)
    page.screenshot(path=SHOT_SELECT)
    check("D4 곡 선택 캡처 저장", os.path.exists(SHOT_SELECT), SHOT_SELECT)

    # ---- D5. ▶ 게임 시작(어려움 99박) — 실제 재생
    page.evaluate("() => SK.rhythm.select.lanes(3)")
    page.wait_for_timeout(150)
    page.click("#rselStart")
    page.wait_for_timeout(300)
    check("D5 게임 시작하면 곡 선택 닫힘", page.evaluate("() => SK.rhythm.select.showing()") is False)
    check("D5 미리듣기 정지 · 볼륨 1.0",
          pv(page)["paused"] is True and abs((pv(page)["volume"] or 0) - 1.0) < 0.01,
          json.dumps(pv(page), ensure_ascii=False)[:200])
    rn = page.evaluate("() => SK.rhythm.state()")
    check("D5 경기 곡 = quit · 99박자 · 어려움 난이도", rn and rn["track"] == "quit" and rn["notes"] == 99 and rn["diffLanes"] == 3,
          json.dumps({k: rn[k] for k in ("track", "notes", "diffLanes", "title")}, ensure_ascii=False) if rn else "None")
    page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=15000)
    page.wait_for_function("() => (SK.rhythm.state()||{}).songMs >= 7000", timeout=20000)
    page.wait_for_timeout(250)
    dbg = page.evaluate("() => SK.rhythm.audio.debug()")
    el = page.evaluate("() => SK.rhythm.audio.el()")
    print("   · 경기 오디오: " + json.dumps({"debug": {k: dbg[k] for k in ("paused", "volume", "src", "previewOn") if k in dbg},
                                              "el": el}, ensure_ascii=False))
    check("D5 경기 음악이 quit-78s.mp3 로 재생 중", (el and "quit-78s.mp3" in (el["src"] or "") and el["paused"] is False),
          json.dumps(el, ensure_ascii=False))
    check("D5 경기 중 볼륨 1.0 (미리듣기 아님)", abs((dbg["volume"] or 0) - 1.0) < 0.01, str(dbg.get("volume")))
    chart = page.evaluate("() => SK.rhythm.chart()")
    check("D5 차트 첫 노트 8.29초 · 마지막 74.29초",
          chart["notes"][0] == 8290 and chart["notes"][-1] == 74292,
          f'{chart["notes"][0]} / {chart["notes"][-1]}')
    check("D5 차트 제목 · 곡 길이", "퇴사할게요" in chart["title"] and chart["durationMs"] == 78000,
          f'{chart["title"]} / {chart["durationMs"]}')
    page.screenshot(path=SHOT_PLAY)
    check("D5 플레이 캡처 저장", os.path.exists(SHOT_PLAY), SHOT_PLAY)

    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")   # 정지 (리셋 아님)
    page.wait_for_timeout(200)
    check("D5 정지 후 홈으로", page.evaluate("() => !SK.App.run || !SK.rhythm.active()"))

    # ---- D6. 넘침·오류
    ov = no_overflow(page)
    check("D6 가로 넘침 0 (1366×768)", ov["sw"] <= ov["cw"] and not ov["wide"], json.dumps(ov, ensure_ascii=False)[:200])
    js_errs = [e for e in errs if "firebase" not in e.lower() and "websocket" not in e.lower()]
    print(f"   · 콘솔 오류 {len(errs)}건" + (" (firebase 제외 " + str(len(js_errs)) + "건)" if errs else ""))
    check("D6 JS 오류 0건", not js_errs, "; ".join(js_errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ E
def mobile(browser):
    section("E. 전광판 폰(390×844)")
    ctx, page, errs = open_page(browser, 390, 844, mobile=True)
    check("E 폰도 테스트 방 0087", page.evaluate("() => SK.App.settings.roomCode") == TEST_ROOM_CODE,
          page.evaluate("() => SK.App.settings.roomCode"))
    open_select(page, "quit")
    page.evaluate("() => SK.rhythm.select.lanes(3)")
    page.wait_for_timeout(200)
    st = page.evaluate("() => SK.rhythm.select.state()")
    cover_info = page.evaluate("""() => {
        const el = document.querySelector('#rselCover');
        return el ? { w: el.naturalWidth, shown: el.getBoundingClientRect().width } : null;
    }""")
    check("E 폰 곡 이름 · 박자 99개", st["song"].strip() == "💼 퇴사할게요" and "박자 99개" in st["meta"],
          f'{st["song"]} / {st["meta"]}')
    check("E 폰 표지 로드 · 보임", cover_info and cover_info["w"] == 512 and cover_info["shown"] > 80,
          json.dumps(cover_info, ensure_ascii=False))
    check("E 폰 별점 ★3", st["stars"] == 3, str(st["stars"]))
    ov = no_overflow(page)
    check("E 가로 넘침 0 (390×844)", ov["sw"] <= ov["cw"] and not ov["wide"], json.dumps(ov, ensure_ascii=False)[:200])
    page.screenshot(path=SHOT_MOBILE)
    check("E 폰 캡처 저장", os.path.exists(SHOT_MOBILE), SHOT_MOBILE)
    js_errs = [e for e in errs if "firebase" not in e.lower() and "websocket" not in e.lower()]
    check("E JS 오류 0건", not js_errs, "; ".join(js_errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ C
def unit_tests(browser):
    section("C. 게임 규칙 단위 테스트 (tests/index.html)")
    ctx = browser.new_context(viewport={"width": 900, "height": 900})
    tp = ctx.new_page()
    terrs = []
    tp.on("pageerror", lambda e: terrs.append(str(e)))
    tp.on("console", lambda m: terrs.append("console: " + m.text) if m.type == "error" else None)
    tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
    tp.wait_for_function("() => window.__TEST_DONE === true", timeout=120000)
    summ = tp.evaluate("() => window.__TEST_SUMMARY")
    names = tp.evaluate("() => (window.__TEST_RESULTS || []).reduce((a, s) => a.concat((s.results || []).map(r => r.name)), [])")
    print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
    check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:800])
    check("단위 테스트 800개 이상", summ and summ["total"] >= 800, str(summ and summ["total"]))
    quit_tests = [n for n in (names or []) if n.startswith("퇴사할게요:")]
    print(f"   · 퇴사할게요 단위 테스트 {len(quit_tests)}개: " + " | ".join(quit_tests[:8]))
    check("퇴사할게요 단위 테스트 20개 이상", len(quit_tests) >= 20, str(len(quit_tests)))
    for needle in ("퇴사할게요: 초급 46개", "퇴사할게요: 중간 78개", "퇴사할게요: 어려움 99개",
                   "퇴사할게요: 초급 별점 ★1", "퇴사할게요: 어려움 별점 ★3", "퇴사할게요: 마지막 노트 74.29초"):
        check("단위 테스트 포함 — " + needle, needle in (names or []))
    check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
    ctx.close()


def main():
    serve()
    syntax_check()
    implementation_check()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])
        unit_tests(browser)
        desktop(browser)
        mobile(browser)
        browser.close()

    ok = sum(1 for r in results if r[1])
    bad = [r for r in results if not r[1]]
    print("\n" + "=" * 74)
    print(f"[verify-v87] {ok}/{len(results)} 통과" + (f" · 실패 {len(bad)}" if bad else ""))
    for r in bad:
        print("  ✗ " + r[0] + (f"  << {r[2]}" if r[2] else ""))
    print("  · 캡처: " + SHOT_SELECT)
    print("  · 캡처: " + SHOT_PLAY)
    print("  · 캡처: " + SHOT_MOBILE)
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
