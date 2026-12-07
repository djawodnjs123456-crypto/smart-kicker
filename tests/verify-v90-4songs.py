#!/usr/bin/env python3
"""SMART KICKER v90 — 🥂 APT. · 💫 Supernova · 🖤 BAD · 🥤 SODA POP 신곡 4곡 추가 + v90 배포 검증
--------------------------------------------------------------------------------
A. 문법(esprima) · 버전(Patch 1.0.90 · ?v=90 · sw.js smartkick-v90) · 표지/음원 등록
B. 구현 확인 — core.js RHYTHM_* 배열이 tmp/4songs/charts.json 과 **한 값도 다르지 않은지** ·
   곡 정보(bpm·길이·음원·미리듣기) · 표지 표 · 홈 카드 버튼 · 도움말 · 박자 격자 정렬
C. 게임 규칙 단위 테스트 (tests/index.html)
D. 전광판 데스크톱(1366×768) — **도장코드 test_v90(정규화 0090) 전용 방**에서만 확인
   D0. 도장코드가 0000 이 아님(0090) — 실사용 방 보호
   D1. 홈 🎵 리듬 카드에 신곡 4곡 버튼 (넘침·잘림 없음)
   D2. 곡 선택 — 16곡 · ◀▶ 스와이프로 표지가 모두 512×512 로 로드
   D3. 신곡 난이도 ★1/★2/★3 · 박자 수
   D4. 🎧 1초 멈추면 미리듣기 — 신곡 하이라이트부터 · 🎧 배지
   D5. ▶ 게임 시작 — APT. 어려움 123박 · 음원 재생 · 첫 노트 · 플레이 캡처
E. 폰(390×844) — 신곡 곡 이름·표지·별점 · 넘침 0 · 캡처
F. 홈 레이아웃 — 1366×768 에서 세로 스크롤 없이 홈이 한 화면

⚠️ 이 테스트는 절대 도장코드 0000 방에 붙지 않습니다: 주소에 ?room=test_v90 을 붙이고
   (앱의 4자리 정규화로 0090 방), 시작 전에 방 코드를 확인합니다.

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v90-4songs.py
"""
import http.server
import json
import os
import re
import socketserver
import struct
import subprocess
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8890
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_HOME = os.path.join(SHOTS, "smart-kicker-v90-home.png")
SHOT_SELECT = os.path.join(SHOTS, "smart-kicker-v90-4songs.png")
SHOT_PLAY = os.path.join(SHOTS, "smart-kicker-v90-play.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v90-mobile.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
TEST_ROOM_PARAM = "test_v90"
TEST_ROOM_CODE = "0090"          # 4자리 정규화 결과 (test_v90 → 90 → 0090)
CHARTS_JSON = os.path.join(WS, "tmp", "4songs", "charts.json")

# slug, 한글 이름, 라벨, bpm, 길이(초), 미리듣기(초), 음원, (초급, 중간, 어려움) 박자 수, 차트 제목
SONGS = [
    ("apt", "APT.", "🥂 APT.", 149, 57, 28, "audio/apt-57s.mp3", (61, 91, 123),
     "🥂 APT. (로제 & 브루노 마스) · 57초"),
    ("supernova", "Supernova", "💫 Supernova", 120, 56, 40, "audio/supernova-56s.mp3", (49, 97, 124),
     "💫 Supernova (에스파) · 56초"),
    ("bad", "BAD", "🖤 BAD", 123, 54, 23, "audio/bad-54s.mp3", (34, 76, 99),
     "🖤 BAD (ATEEZ) · 54초"),
    ("sodapop", "SODA POP", "🥤 SODA POP", 126, 39, 16, "audio/sodapop-39s.mp3", (34, 67, 78),
     "🥤 SODA POP (사자보이즈) · 39초"),
]
CH = {s["key"]: s for s in json.load(open(CHARTS_JSON, encoding="utf-8"))}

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
        if os.path.isfile(path) and self.path.endswith((".mp3", ".wav")):
            size = os.path.getsize(path)
            rng = self.headers.get("Range")
            f = open(path, "rb")
            if rng:
                m = re.match(r"bytes=(\d*)-(\d*)", rng)
                start = int(m.group(1) or 0)
                end = int(m.group(2)) if m.group(2) else size - 1
                end = min(end, size - 1)
                self.send_response(206)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(end - start + 1))
                self.end_headers()
                f.seek(start)
                return Limited(f, end - start + 1)
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size))
            self.end_headers()
            return f
        return super().send_head()


class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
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


def mp3_duration(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                              "csv=p=0", path], capture_output=True, text=True, timeout=30)
        return float(out.stdout.strip())
    except Exception:
        return None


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
    check("sw.js CACHE = smartkick-v90", "'smartkick-v90'" in sw, sw.splitlines()[4])
    check("sw.js js ?v=90", all(f"./js/{n}.js?v=90" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.90", "Patch 1.0.90" in idx)
    check("index.html js ?v=90", all(f"js/{n}.js?v=90" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html Patch 1.0.90", "Patch 1.0.90" in sen)
    check("sensor.html js ?v=90", "js/core.js?v=90" in sen and "js/sensor-core.js?v=90" in sen)
    check("rhythm-maker.html owner-gate ?v=90", "js/owner-gate.js?v=90" in mk)
    check("v89 표기 남음 없음", not any("?v=89" in t or "Patch 1.0.89" in t or "smartkick-v89" in t
                                        for t in (idx, sen, mk, sw)))
    for slug, *_ in SONGS:
        check(f"sw.js 에 {slug} 표지", f"./art/album-{slug}.png" in sw)
        check(f"sw.js 에 {slug} 음원", f"./audio/{slug}-" in sw)

    for slug, kr, label, bpm, dur, preview, audio, *_ in SONGS:
        cover = os.path.join(ROOT, "art", f"album-{slug}.png")
        check(f"표지 파일 있음 art/album-{slug}.png", os.path.isfile(cover))
        check(f"표지 512×512 PNG ({kr})", os.path.isfile(cover) and png_size(cover) == (512, 512),
              str(png_size(cover) if os.path.isfile(cover) else None))
        apath = os.path.join(ROOT, audio)
        check(f"음원 파일 있음 {audio}", os.path.isfile(apath))
        check(f"음원 크기 300KB 이상 ({kr})", os.path.isfile(apath) and os.path.getsize(apath) > 300 * 1024,
              str(os.path.getsize(apath) if os.path.isfile(apath) else 0))
        d = mp3_duration(apath) if os.path.isfile(apath) else None
        check(f"음원 길이 {dur}초 ({kr})", d is not None and abs(d - dur) < 0.35, str(d))


# ------------------------------------------------------------------ B
def js_array(core, name):
    m = re.search(r"var %s = \[(.*?)\];" % name, core, re.S)
    if not m:
        return None
    body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    return [int(x) for x in re.findall(r"-?\d+", body)]


def grid_alignment(notes, bpm):
    """1/8박자 격자(곡마다 위상 한 칸)에 노트가 얼마나 붙어 있는지 — 노래 실제 박과의 정렬"""
    step = 60000.0 / bpm / 2
    best = None
    for ph10 in range(0, int(step * 10)):
        ph = ph10 / 10.0
        offs = []
        for n in notes:
            m = (n - ph) % step
            offs.append(min(m, step - m))
        med = sorted(offs)[len(offs) // 2]
        mx = max(offs)
        if best is None or med < best[1]:
            best = (ph, med, mx)
    return best


def implementation_check():
    section("B. 구현 확인 — 신곡 4곡 차트·곡 정보·표지·미리듣기")
    core, idx = read("js/core.js"), read("index.html")

    for slug, kr, label, bpm, dur, preview, audio, counts, title in SONGS:
        data = CH[slug]
        check(f"{kr}: charts.json 곡 길이 {dur}초 · BPM {bpm}",
              data["duration"] == dur and int(data["bpm"]) == bpm, f'{data["duration"]} / {data["bpm"]}')
        check(f"{kr}: charts.json 미리듣기 {preview}초", float(data["highlightStart"]) == preview,
              str(data["highlightStart"]))
        for diff, js, want_n in (("easy", "EASY", counts[0]), ("normal", "NORMAL", counts[1]), ("hard", "HARD", counts[2])):
            got = js_array(core, "RHYTHM_%s_%s" % (slug.upper(), js))
            want = data[diff]
            check(f"{kr}: RHYTHM_{slug.upper()}_{js} = charts.json {diff} {want_n}개 (한 값도 다르지 않음)",
                  got == want and len(want) == want_n, f"got {len(got or [])} / want {len(want)}")
            ph, med, mx = grid_alignment(want, bpm)
            check(f"{kr}: {diff} 노트가 노래 박자(1/8 격자)에 붙음 — 중간값 {med:.0f}ms · 최대 {mx:.0f}ms",
                  med <= 25 and mx <= 80, f"phase {ph} / med {med:.1f} / max {mx:.1f}")
        m = re.search(r"\{ id: '%s',(.*?)\},\n" % slug, core, re.S)
        track = m.group(1) if m else ""
        check(f"{kr}: RHYTHM_TRACKS 에 id: '{slug}'", bool(m))
        check(f"{kr}: 곡 이름 {label}", f"label: '{label}'" in track, track[:180])
        check(f"{kr}: bpm {bpm}", f"bpm: {bpm}" in track)
        check(f"{kr}: durationMs {dur * 1000}", f"durationMs: {dur * 1000}" in track)
        check(f"{kr}: 음원 {audio}", f"'{audio}'" in track)
        check(f"{kr}: previewStartSec {preview}", f"previewStartSec: {preview}" in track)
        check(f"{kr}: 차트 제목 {title}", f"desc: '{title}'" in track, track[:200])
        check(f"{kr}: charts easy/normal/hard 연결",
              f"easy: RHYTHM_{slug.upper()}_EASY" in track and f"normal: RHYTHM_{slug.upper()}_NORMAL" in track
              and f"hard: RHYTHM_{slug.upper()}_HARD" in track)
        check(f"{kr}: 표지 표 RHYTHM_COVERS.{slug}", f"{slug}: 'art/album-{slug}.png'" in core)
        check(f"{kr}: 미리듣기 표 {preview}초",
              re.search(r"%s: %d[,}\s]" % (slug, preview), core) is not None)
        check(f"{kr}: 홈 리듬 카드 버튼 data-v=\"{slug}\"", f'data-v="{slug}"' in idx)
        check(f"{kr}: 홈 버튼 글자 {label}", f">{label}</button>" in idx)

    check("홈 카드에 신곡 4곡이 요청 순서대로 붙음",
          [idx.index(f'data-v="{s[0]}"') for s in SONGS] == sorted(idx.index(f'data-v="{s[0]}"') for s in SONGS))
    check("도움말에 APT. 박자 예시(61·91·123박) 안내", "🥂 APT.</b> 61·91·123박" in idx)
    check("도움말이 실제 음원 14곡을 가리킴", "실제 음원 14곡 모두" in idx)
    check("RHYTHM_TRACKS 곡 수 16", len(re.findall(r"\{ id: '", core.split("var RHYTHM_TRACKS = [")[1].split("];")[0])) == 16)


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


def waiting_playing(page, timeout=8000):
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
    page.wait_for_timeout(150)
    if track:
        page.evaluate("(id) => SK.rhythm.select.pick(id)", track)
        page.wait_for_timeout(120)


# ------------------------------------------------------------------ D
def desktop(browser):
    section("D. 전광판 데스크톱(1366×768) — 신곡 4곡")
    ctx, page, errs = open_page(browser)

    # ---- D0. 실사용 방(0000) 보호
    room = page.evaluate("() => SK.App.settings.roomCode")
    print(f"   · 접속 방: {room} (주소 ?room={TEST_ROOM_PARAM})")
    check("D0 테스트 방 0090 으로 접속 (0000 아님)", room == TEST_ROOM_CODE, str(room))
    check("D0 화면 도장코드도 0090",
          page.evaluate("() => (document.querySelector('#roomText')||{}).textContent") == TEST_ROOM_CODE,
          page.evaluate("() => (document.querySelector('#roomText')||{}).textContent"))

    # ---- D1. 홈 카드 버튼 · 잘림
    for slug, kr, label, *_ in SONGS:
        btn = page.query_selector(f'.mc-set[data-set="rhythmTrack"] [data-v="{slug}"]')
        check(f"D1 홈 리듬 카드에 {label} 버튼 있음", btn is not None)
        if btn:
            box = btn.bounding_box()
            inside = page.evaluate("""(el) => {
                const card = el.closest('.mode-card').getBoundingClientRect();
                const r = el.getBoundingClientRect();
                return r.top >= card.top - 1 && r.bottom <= card.bottom + 1 && r.height > 10;
            }""", btn)
            check(f"D1 {kr} 버튼이 카드 안에 다 보임", inside and box and box["height"] > 10,
                  json.dumps(box))
    page.screenshot(path=SHOT_HOME)
    check("D1 홈 캡처 저장", os.path.exists(SHOT_HOME), SHOT_HOME)

    # ---- D2. 곡 선택 — 16곡 · 표지 로드
    open_select(page, "apt")
    page.evaluate("() => SK.rhythm.select.lanes(1)")
    page.wait_for_timeout(150)
    st = page.evaluate("() => SK.rhythm.select.state()")
    print("   · 곡 선택: " + json.dumps({k: st[k] for k in ("count", "id", "song", "meta", "stars", "starsText",
                                                          "noteCount", "cover")}, ensure_ascii=False))
    check("D2 곡 선택 화면이 떠 있음", page.evaluate("() => SK.rhythm.select.showing()"))
    check("D2 곡 16개 (데모 2 + 실제 음원 14)", st["count"] == 16, str(st["count"]))
    check("D2 목록 끝 4곡이 신곡 순서대로", st["ids"][-4:] == [s[0] for s in SONGS], ",".join(st["ids"]))
    check("D2 고른 곡 = apt", st["id"] == "apt", st["id"])
    check("D2 곡 이름 🥂 APT.", st["song"].strip() == "🥂 APT.", st["song"])
    check("D2 안내 BPM 149 · 0:57 · 박자 61개",
          "BPM 149" in st["meta"] and "0:57" in st["meta"] and "박자 61개" in st["meta"], st["meta"])
    check("D2 표지 경로 art/album-apt.png", st["cover"] == "art/album-apt.png", st["cover"])

    cover_info = page.evaluate("""() => {
        const el = document.querySelector('#rselCover');
        return el ? { w: el.naturalWidth, h: el.naturalHeight, shown: el.getBoundingClientRect().width } : null;
    }""")
    check("D2 표지가 실제로 로드됨 (512×512)", cover_info and cover_info["w"] == 512 and cover_info["h"] == 512,
          json.dumps(cover_info, ensure_ascii=False))
    check("D2 표지가 화면에 보임 (폭 100px 이상)", cover_info and cover_info["shown"] >= 100,
          str(cover_info and cover_info["shown"]))

    # ---- D2b. ◀▶ 스와이프로 16곡을 한 바퀴 돌며 표지·곡 이름·미리듣기 시작 확인
    print("   · ◀▶ 16곡 한 바퀴:")
    seen = []
    for step in range(16):
        cur = page.evaluate("() => SK.rhythm.select.state()")
        info = page.evaluate("""() => {
            const el = document.querySelector('#rselCover');
            return { w: el.naturalWidth, src: el.getAttribute('src') };
        }""")
        seen.append(cur["id"])
        match = [s for s in SONGS if s[0] == cur["id"]]
        if match:
            slug, kr, label, bpm, dur, preview, audio, counts, title = match[0]
            okk = (cur["cover"] == f"art/album-{slug}.png" and info["w"] == 512
                   and label in (cur["song"] or "") and cur["previewStartSec"] == preview)
            print(f"     {step + 1:2d}. {cur['id']:12s} {cur['song'].strip()[:18]:20s} ★{cur['stars']} "
                  f"박자 {cur['noteCount']:3d} · 미리듣기 {cur['previewStartSec']}초 · 표지 {info['w']}px")
            check(f"D2b {kr}: 스와이프로 나옴 · 표지 512 · 곡 이름 · 미리듣기 {preview}초", okk,
                  f'{cur["cover"]} / {info["src"]} / {cur["song"]} / {cur["previewStartSec"]}')
        page.evaluate("() => SK.rhythm.select.step(1)")
        page.wait_for_timeout(140)
    check("D2b 16곡이 겹침 없이 한 바퀴 돌아 처음 곡 앞에서 끝남",
          len(set(seen)) == 16 and set(seen) == set(st["ids"]), ",".join(seen))

    # ---- D3. 신곡 난이도 ★ · 박자 수
    for slug, kr, label, bpm, dur, preview, audio, counts, title in SONGS:
        page.evaluate("(id) => SK.rhythm.select.pick(id)", slug)
        page.wait_for_timeout(120)
        stars = []
        for lanes in (1, 2, 3):
            page.evaluate("(v) => SK.rhythm.select.lanes(v)", lanes)
            page.wait_for_timeout(110)
            ch = page.evaluate("(a) => SK.rhythm.diff.chart(a[0], a[1])", [slug, lanes])
            sel = page.evaluate("() => SK.rhythm.select.state()")
            want = len(CH[slug][["easy", "normal", "hard"][lanes - 1]])
            stars.append(ch["stars"])
            check(f"D3 {kr} {ch['label']}: 박자 {want}개 · 별점 ★{ch['stars']}",
                  ch["notes"] == want and f"박자 {want}개" in sel["meta"] and sel["stars"] == ch["stars"],
                  f'{ch["notes"]} / {sel["meta"]} / {sel["stars"]}')
            check(f"D3 {kr} {ch['label']}: 표지 위 별점 배지",
                  sel["starsText"].strip().startswith("★" * ch["stars"]),
                  f'{sel["starsText"]}')
        check(f"D3 {kr}: 쉬움 < 중간 <= 어려움 별점", stars[0] < stars[1] <= stars[2], ",".join(map(str, stars)))
        check(f"D3 {kr}: 별점이 1~5 안", all(1 <= s <= 5 for s in stars), ",".join(map(str, stars)))

    # ---- D4. 미리듣기 — 신곡 하이라이트부터
    page.evaluate("() => SK.rhythm.select.lanes(2)")
    page.evaluate("(id) => SK.rhythm.select.pick(id)", "apt")
    page.wait_for_timeout(150)
    page.evaluate("() => { try { SK.rhythm.select.preview.stop(); } catch (e) {} }")
    page.wait_for_timeout(100)
    page.evaluate("() => { window.__t0 = performance.now(); SK.rhythm.select.preview.arm(); }")
    page.wait_for_timeout(350)
    p0 = pv(page)
    check("D4 1초 전에는 조용함", p0["paused"] is True and not p0["playing"], json.dumps(p0, ensure_ascii=False)[:200])
    waiting_playing(page)
    t = page.evaluate("() => performance.now() - window.__t0")
    p1 = pv(page)
    print(f"   · 멈춤 → 미리듣기 {t:.0f}ms: " + json.dumps({k: p1[k] for k in ("trackId", "currentTime", "volume",
                                                                              "src", "badge", "badgeText")},
                                                             ensure_ascii=False))
    check("D4 약 1.0~1.6초 뒤 미리듣기 시작", 950 <= t <= 1700, f"{t:.0f}ms")
    check("D4 미리듣기 곡 = apt", p1["trackId"] == "apt", str(p1["trackId"]))
    check("D4 하이라이트 28초 부근부터 (28~31.5초)", 28 <= p1["currentTime"] <= 31.5, str(p1["currentTime"]))
    check("D4 소리 파일이 apt-57s.mp3", "apt-57s.mp3" in (p1["src"] or ""), p1["src"])
    check("D4 미리듣기 볼륨 0.32", abs((p1["volume"] or 0) - 0.32) < 0.001, str(p1["volume"]))
    check("D4 🎧 미리듣기 배지", p1["badge"] is True, str(p1["badge"]))
    page.wait_for_function("""() => {
        const el = document.querySelector('#rselPreview');
        return el && el.classList.contains('on') && Number(getComputedStyle(el).opacity) > 0.9;
    }""", timeout=3000)
    page.screenshot(path=SHOT_SELECT)
    check("D4 신곡 곡 선택 캡처 저장", os.path.exists(SHOT_SELECT), SHOT_SELECT)

    # ---- D4b. 다른 곡으로 넘기면 미리듣기가 그 곡 하이라이트로 바뀜
    page.evaluate("() => SK.rhythm.select.pick('sodapop')")
    page.wait_for_timeout(200)
    check("D4b 곡을 바꾸면 미리듣기는 멈춤(1초 다시 셈)", pv(page)["paused"] is True,
          json.dumps(pv(page), ensure_ascii=False)[:160])
    waiting_playing(page)
    p2 = pv(page)
    print("   · SODA POP 미리듣기: " + json.dumps({k: p2[k] for k in ("trackId", "currentTime", "src")},
                                                 ensure_ascii=False))
    check("D4b SODA POP 은 16초 부근부터", p2["trackId"] == "sodapop" and 16 <= p2["currentTime"] <= 19.5,
          f'{p2["trackId"]} / {p2["currentTime"]}')
    check("D4b SODA POP 소리 파일", "sodapop-39s.mp3" in (p2["src"] or ""), p2["src"])
    page.evaluate("() => { try { SK.rhythm.select.preview.stop(); } catch (e) {} }")

    # ---- D5. ▶ 게임 시작 — APT. 어려움 123박
    page.evaluate("(id) => SK.rhythm.select.pick(id)", "apt")
    page.evaluate("() => SK.rhythm.select.lanes(3)")
    page.wait_for_timeout(200)
    page.click("#rselStart")
    page.wait_for_timeout(350)
    check("D5 게임 시작하면 곡 선택 닫힘", page.evaluate("() => SK.rhythm.select.showing()") is False)
    check("D5 미리듣기 정지 · 볼륨 1.0",
          pv(page)["paused"] is True and abs((pv(page)["volume"] or 0) - 1.0) < 0.01,
          json.dumps(pv(page), ensure_ascii=False)[:200])
    rn = page.evaluate("() => SK.rhythm.state()")
    check("D5 경기 곡 = apt · 123박자 · 어려움",
          rn and rn["track"] == "apt" and rn["notes"] == 123 and rn["diffLanes"] == 3,
          json.dumps({k: rn[k] for k in ("track", "notes", "diffLanes", "title")}, ensure_ascii=False) if rn else "None")
    page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=15000)
    page.wait_for_function("() => (SK.rhythm.state()||{}).songMs >= 6500", timeout=20000)
    page.wait_for_timeout(250)
    dbg = page.evaluate("() => SK.rhythm.audio.debug()")
    el = page.evaluate("() => SK.rhythm.audio.el()")
    print("   · 경기 오디오: " + json.dumps({"el": el}, ensure_ascii=False))
    check("D5 경기 음악이 apt-57s.mp3 로 재생 중",
          (el and "apt-57s.mp3" in (el["src"] or "") and el["paused"] is False),
          json.dumps(el, ensure_ascii=False))
    check("D5 경기 중 볼륨 1.0 (미리듣기 아님)", abs((dbg["volume"] or 0) - 1.0) < 0.01, str(dbg.get("volume")))
    chart = page.evaluate("() => SK.rhythm.chart()")
    check("D5 차트 첫 노트 5.19초 · 마지막 55.09초",
          chart["notes"][0] == 5192 and chart["notes"][-1] == 55089,
          f'{chart["notes"][0]} / {chart["notes"][-1]}')
    check("D5 차트 제목 · 곡 길이", "APT." in chart["title"] and chart["durationMs"] == 57000,
          f'{chart["title"]} / {chart["durationMs"]}')
    page.screenshot(path=SHOT_PLAY)
    check("D5 플레이 캡처 저장", os.path.exists(SHOT_PLAY), SHOT_PLAY)

    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(200)
    check("D5 정지 후 홈으로", page.evaluate("() => !SK.App.run || !SK.rhythm.active()"))

    # ---- D6. 넘침·레이아웃·오류
    ov = no_overflow(page)
    check("D6 가로 넘침 0 (1366×768)", ov["sw"] <= ov["cw"] and not ov["wide"], json.dumps(ov, ensure_ascii=False)[:200])
    layout = page.evaluate("""() => {
        const d = document.documentElement;
        const cards = Array.from(document.querySelectorAll('.mode-card')).map(el => ({
            cls: el.className.split(' ').pop(), h: Math.round(el.getBoundingClientRect().height),
            clipped: el.scrollHeight > el.clientHeight + 1}));
        const home = document.querySelector('#home');
        return { docScroll: d.scrollHeight, docClient: d.clientHeight,
                 homeScroll: home ? home.scrollHeight : 0, homeClient: home ? home.clientHeight : 0, cards };
    }""")
    print("   · 레이아웃: " + json.dumps(layout, ensure_ascii=False))
    check("D6 1366×768 에서 세로 스크롤 없이 홈이 한 화면", layout["docScroll"] <= layout["docClient"] + 1,
          f'{layout["docScroll"]} / {layout["docClient"]}')
    check("D6 카드 안 내용이 잘리지 않음", not any(c["clipped"] for c in layout["cards"]),
          json.dumps([c for c in layout["cards"] if c["clipped"]], ensure_ascii=False))
    js_errs = [e for e in errs if "firebase" not in e.lower() and "websocket" not in e.lower()]
    print(f"   · 콘솔 오류 {len(errs)}건" + (" (firebase 제외 " + str(len(js_errs)) + "건)" if errs else ""))
    check("D6 JS 오류 0건", not js_errs, "; ".join(js_errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ E
def mobile(browser):
    section("E. 전광판 폰(390×844) — 신곡")
    ctx, page, errs = open_page(browser, 390, 844, mobile=True)
    check("E 폰도 테스트 방 0090", page.evaluate("() => SK.App.settings.roomCode") == TEST_ROOM_CODE,
          page.evaluate("() => SK.App.settings.roomCode"))
    open_select(page, "sodapop")
    page.evaluate("() => SK.rhythm.select.lanes(3)")
    page.wait_for_timeout(200)
    st = page.evaluate("() => SK.rhythm.select.state()")
    cover_info = page.evaluate("""() => {
        const el = document.querySelector('#rselCover');
        return el ? { w: el.naturalWidth, shown: el.getBoundingClientRect().width } : null;
    }""")
    ch = page.evaluate("(a) => SK.rhythm.diff.chart(a[0], a[1])", ["sodapop", 3])
    check("E 폰 신곡 이름 · 박자 78개", st["song"].strip() == "🥤 SODA POP" and "박자 78개" in st["meta"],
          f'{st["song"]} / {st["meta"]}')
    check("E 폰 표지 로드 · 보임", cover_info and cover_info["w"] == 512 and cover_info["shown"] > 80,
          json.dumps(cover_info, ensure_ascii=False))
    check("E 폰 별점 = 어려움 별점 ★%d" % ch["stars"], st["stars"] == ch["stars"], str(st["stars"]))
    check("E 폰 미리듣기 시작 16초", st["previewStartSec"] == 16, str(st["previewStartSec"]))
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
    tp.wait_for_function("() => window.__TEST_DONE === true", timeout=180000)
    summ = tp.evaluate("() => window.__TEST_SUMMARY")
    names = tp.evaluate("() => (window.__TEST_RESULTS || []).reduce((a, s) => a.concat((s.results || []).map(r => r.name)), [])")
    print("   · " + json.dumps(summ, ensure_ascii=False)[:300])
    check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:800])
    check("단위 테스트 1300개 이상", summ and summ["total"] >= 1300, str(summ and summ["total"]))
    new_tests = [n for n in (names or []) if any(n.startswith(k + ":") for k in ("APT.", "Supernova", "BAD", "SODA POP"))]
    print(f"   · 신곡 4곡 단위 테스트 {len(new_tests)}개")
    check("신곡 4곡 단위 테스트 150개 이상", len(new_tests) >= 150, str(len(new_tests)))
    for needle in ("v90 4곡: 곡 목록 맨 뒤에 요청 순서대로 들어감", "APT.: 초급 61개", "APT.: 어려움 123개",
                   "Supernova: 중간 97개", "Supernova: 어려움 124개", "BAD: 어려움 99개",
                   "SODA POP: 초급 34개", "SODA POP: 어려움 78개",
                   "곡 선택: 내장 곡 16개 (데모 2 + 실제 음원 14)"):
        check("단위 테스트 포함 — " + needle, needle in (names or []))
    check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
    ctx.close()
    return names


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
    print(f"[verify-v90] {ok}/{len(results)} 통과" + (f" · 실패 {len(bad)}" if bad else ""))
    for r in bad:
        print("  ✗ " + r[0] + (f"  << {r[2]}" if r[2] else ""))
    print("  · 캡처: " + SHOT_HOME)
    print("  · 캡처: " + SHOT_SELECT)
    print("  · 캡처: " + SHOT_PLAY)
    print("  · 캡처: " + SHOT_MOBILE)
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
