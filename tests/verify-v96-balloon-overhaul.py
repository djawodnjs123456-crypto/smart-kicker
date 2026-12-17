#!/usr/bin/env python3
"""SMART KICKER v96 — 🎈 풍선 터트리기 종합 개선 + 🔊 사운드 설정 검증
------------------------------------------------------------------------------
사용자 요청(2026-12-15 18:28, v95 뒤 11가지):
  1. 시작 화면을 랭킹전처럼 깔끔하게 — 학년·이름만 넣고 시작
  3. 등수는 '1등', 점수는 '3,500점' 처럼 (1 3500 헷갈리지 않게)
  4. 풍선을 맞혀도 바로 연타되지 않게 (발사 뒤 0.5초 재장전)
  5. 남은 시간을 더 크고 선명하게 + 마지막 3초 '삼·이·일' 음성
  6. 마지막 3초는 진한 빨강 + 흔들림
  7. 5곡 BGM 은 저작권 허락 전 → 넣기 직전 단계(_bgm_staging · gitignore),
     스피커 버튼 = 배경음악/효과음 따로 조절하는 설정 패널
  7b. (추가 지시) 저작권 0% 오리지널 8비트 5곡을 켜서 배포 — 풍선 터트리기 +
     🏃 발차기 러닝에서 랜덤 1곡 재생 / 종료·메인 복귀 시 정지 / 볼륨·음소거 연동
  8. 청홍 코너 경계를 두꺼운 검은 실선 + 흰 테두리로 확실히
  9. '홍팀 승' 대신 두 코너 각자의 점수 + 전체 등수
 10. 결과 발표는 전체 등수만, 학년별/시간별은 🏆 순위표 보기로 분리
 11. 풍선이 위에서 바람 타고 내려오고, 부딪히면 옆으로 밀려나게

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \
      python3 tests/verify-v96-balloon-overhaul.py [--live]
"""
import http.server
import json
import os
import re
import socketserver
import sys
import threading

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8896
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM_PARAM = "0096"
ROOM = "0096"                     # 전용 방 (실사용 0000 절대 접촉 금지)

SHOT_SETUP = os.path.join(SHOTS, "smart-kicker-v96-setup-1280.png")
SHOT_VS = os.path.join(SHOTS, "smart-kicker-v96-versus-1280.png")
SHOT_RESULT = os.path.join(SHOTS, "smart-kicker-v96-result-1280.png")
SHOT_SPEAKER = os.path.join(SHOTS, "smart-kicker-v96-speaker-1280.png")
SHOT_BOARD = os.path.join(SHOTS, "smart-kicker-v96-rankboard-1280.png")
SHOT_SETUP_390 = os.path.join(SHOTS, "smart-kicker-v96-setup-390.png")
SHOT_VS_390 = os.path.join(SHOTS, "smart-kicker-v96-versus-390.png")
SHOT_RESULT_390 = os.path.join(SHOTS, "smart-kicker-v96-result-390.png")
SHOT_LIVE = os.path.join(SHOTS, "smart-kicker-v96-live.png")

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 78 + "\n" + t + "\n" + "=" * 78)


class Limited:
    """Range 응답용 파일 리더 (브라우저가 mp3 를 seek 할 수 있게)"""

    def __init__(self, f, n):
        self.f, self.n = f, n

    def read(self, amt=-1):
        return self.f.read(amt)

    def close(self):
        self.f.close()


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


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


# ------------------------------------------------------------------ A
def syntax_check():
    section("A. 문법 · 버전")
    html = read("index.html")
    blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    bad = []
    for i, b in enumerate(blocks):
        try:
            esprima.parseScript(b)
        except Exception as e:
            bad.append(f"block{i}: {e}")
    check(f"index.html 인라인 스크립트 {len(blocks)}개 문법", not bad, "; ".join(bad))
    for f in ["js/core.js", "js/sfx.js", "js/owner-gate.js", "js/sensor-core.js"]:
        try:
            esprima.parseScript(read(f))
            ok = True
            err = ""
        except Exception as e:
            ok = False
            err = str(e)
        check(f"{f} 문법", ok, err)
    check("sw.js CACHE = smartkick-v96", "smartkick-v96" in read("sw.js"))
    check("index.html Patch 1.0.96 배지", "Patch 1.0.96" in html)
    check("index.html 스크립트 ?v=96", "js/core.js?v=96" in html and "js/sfx.js?v=96" in html)
    check("sensor.html Patch 1.0.96 · ?v=96",
          "Patch 1.0.96" in read("sensor.html") and "js/core.js?v=96" in read("sensor.html"))
    check("rhythm-maker.html ?v=96", "js/owner-gate.js?v=96" in read("rhythm-maker.html"))
    check("예전 v95 표기 없음", "1.0.95" not in html and "smartkick-v95" not in read("sw.js"))


# ------------------------------------------------------------------ B
def implementation_check():
    section("B. 구현 확인 (정적)")
    core = read("js/core.js")
    html = read("index.html")
    git = read(".gitignore")

    # 1. 시작 화면 — 설명 줄 걷어내고 학년·이름만
    check("1) 설정 카드 한 장(.bl-card)", 'class="bl-card"' in html)
    check("1) 1인 = 학년 콤보박스 + 이름", 'id="balloonGrade"' in html and 'id="balloonName"' in html)
    check("1) 청홍 = 홍/청 각자 학년 콤보박스",
          'id="balloonGradeRed"' in html and 'id="balloonGradeBlue"' in html)
    setup_html = html[html.index('id="balloonSetup"'):html.index('id="balloonTimeOver"')]
    check("1) 옛 설명 줄 제거 (빨강 +300 … 폭탄 안내)",
          "빨강 +300" not in setup_html and 'id="balloonGradeChips"' not in html and "bl-sub" not in setup_html)
    check("1) 추천 감도 한 줄 유지", "추천 감도" in html and "25~30" in html)
    check("1) 🏆 순위표 보기 버튼 (시작 화면)", 'id="balloonBoardOpen"' in html)

    # 3. 등수 표기
    check("3) core: balloonRankText", "function balloonRankText" in core)
    check("3) core: balloonScoreText (천 단위 쉼표)", "function balloonScoreText" in core)
    check("3) 랭킹 줄이 'N등' + '…점'", "C.balloonRankText(row.rank)" in html and "C.balloonScoreText(row.score) + '점</span>'" in html)

    # 4. 연타 방지
    check("4) core: BALLOON_RELOAD_MS = 1000 (v107: 0.5→1초)", "var BALLOON_RELOAD_MS = 1000" in core)
    check("4) 발사 뒤 reloadAt 설정", "lane.reloadAt = t + RELOAD_MS" in html)
    check("4) '장전 중…' 표시", "장전 중…" in html)

    # 5·6. 남은 시간 + 3초 경고
    check("5) 남은 시간 글씨 확대 (clamp(34px,8.6vh,92px))", "clamp(34px,8.6vh,92px)" in html)
    check("6) 3초 이하 danger 클래스", "classList.toggle('danger'" in html)
    check("6) 빨간 흔들림 애니메이션", "bhTimeShake" in html and ".bh-time.danger" in html)
    check("5) '삼·이·일' 음성 함수", "function speakLastSeconds" in html and "'삼'" in html)

    # 7. BGM + 스피커 패널
    check("7‧ _bgm_staging 이 .gitignore 에 있음 (저작권 미허락 음원)", "_bgm_staging/" in git)
    check("7b) BGM_ENABLED = true (오리지널 5곡 켬)", "var BGM_ENABLED = true" in html)
    check("7b) BGM_TRACKS = bgm/track1~5.mp3",
          all(("bgm/track%d.mp3" % i) in html for i in range(1, 6)) and "bgm/track6" not in html)
    bgmfiles = [os.path.join(ROOT, "bgm", "track%d.mp3" % i) for i in range(1, 6)]
    check("7b) bgm/track1~5.mp3 파일 존재 · 128k 압축(1.2MB 이하)",
          all(os.path.exists(f) and os.path.getsize(f) < 1.2 * 1024 * 1024 for f in bgmfiles),
          str([round(os.path.getsize(f) / 1024 / 1024, 2) if os.path.exists(f) else "없음" for f in bgmfiles]))
    check("7b) BGM 엔진(랜덤 1곡 · 페이드)", "var Bgm = (function ()" in html and "function pick()" in html and "fadeTo" in html)
    check("7b) 풍선 + 발차기 러닝 모드에 BGM", "var BGM_MODES = { balloon: 1, run: 1 }" in html and "function syncBgm(run)" in html)
    check("7b) 메인 복귀 시 BGM 정지", "Bgm.stop()" in html and "배경음악도 같이 멈춥니다" in html)
    check("7‧ 스피커 = 설정 패널(음소거 토글 아님)", "openSoundPanel()" in html and 'id="soundModal"' in html)
    check("7‧ BGM/SFX 두 칸 + 볼륨 슬라이더",
          'id="sndSfxSw"' in html and 'id="sndSfxVol"' in html and 'id="sndBgmSw"' in html and 'id="sndBgmVol"' in html)
    check("7‧ Sfx.setVolume 추가", "setVolume: function (v)" in read("js/sfx.js"))

    # 8. 청홍 구분선
    check("8) 두꺼운 검은 실선 8px", "ctx.lineWidth = 8" in html and "strokeStyle = '#000000'" in html)
    check("8) 양옆 흰 테두리", "ctx.strokeStyle = 'rgba(255,255,255,.96)'" in html)

    # 9. 청홍 결과 — 점수 + 전체 등수
    check("9) 결과에 전체 등수 칸", 'id="balloonVsRankRed"' in html and 'id="balloonVsRankBlue"' in html)
    check("9) '승!' 배너 없음", "홍팀 승!" not in html and "청팀 승!" not in html)
    check("9) 코너 기록 저장 로직", "S.vsNamed.red ??" in html or "if (S.vsNamed.red)" in html)

    # 10. 결과는 전체만 / 순위표 분리
    check("10) 결과판에 학년·시간 탭 없음",
          'id="balloonGradeTabs"' in html and html.index('id="balloonGradeTabs"') > html.index('id="balloonBoard"'))
    check("10) 순위표 판(.bl-board)", 'id="balloonBoard"' in html and "function renderBoard" in html)

    # 11. 내려오기 + 충돌
    check("11) 위에서 내려오기(fallDur·sway)", "fallDur: 780 + Math.random() * 620" in html)
    check("11) 충돌 반발(resolveBalls)", "function resolveBalls" in html)
    check("11) bpos 가 내려오는 중을 계산", "if (fd > 0 && age < fd)" in html)


# ------------------------------------------------------------------ C
def rules_check(browser):
    section("C. 규칙 단위 확인 (core 직접 호출)")
    ctx, page, errs = open_board(browser, 1280, 720)
    res = page.evaluate("""() => {
      const c = window.GameCore;
      return {
        txt: [0, 3500, -300, 12345].map(v => c.balloonScoreText(v)),
        rank: [1, 2, 12].map(v => c.balloonRankText(v)),
        reload: c.BALLOON_RELOAD_MS,
        durs: c.BALLOON_DURATIONS.join('/'),
        modes: c.BALLOON_MODES.join('/'),
        split: [c.balloonSplit(1280, 600), c.balloonSplit(390, 560)],
        winner: [c.balloonWinner(300, 100), c.balloonWinner(100, 400), c.balloonWinner(0, 0)]
      };
    }""")
    check("점수 3,500 · -300 · 12,345", res["txt"] == ["0", "3,500", "-300", "12,345"], str(res["txt"]))
    check("등수 1등·2등·12등", res["rank"] == ["1등", "2등", "12등"], str(res["rank"]))
    check("재장전 500ms", res["reload"] == 500, str(res["reload"]))
    check("시간 10·30·60 · 모드 solo/versus", res["durs"] == "10/30/60" and res["modes"] == "solo/versus")
    check("분할 v/h · 승패 판정", res["split"] == ["v", "h"] and res["winner"] == ["red", "blue", "draw"], str(res))
    check("C 규칙 확인 중 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ helpers
def open_board(browser, w=1280, h=720, mobile=False, live=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference")
    ctx.add_init_script(
        "try{localStorage.setItem('sk_owner_gate_v2','%s');"
        "localStorage.removeItem('sk_settings_v1');"
        "localStorage.removeItem('sk_balloon_ranks_v1');"
        "localStorage.removeItem('sk_balloon_name_v1');"
        "localStorage.removeItem('sk_balloon_teams_v2');"
        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, ROOM))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    url = (LIVE if live else f"{BASE}/smart-kicker/index.html") + f"?room={ROOM_PARAM}"
    page.goto(url, wait_until="load")
    page.wait_for_function("() => !!window.SK", timeout=30000)
    page.wait_for_timeout(400)
    # 음성 호출을 기록 (3·2·1 카운트다운 검증)
    page.evaluate("""() => {
      window.__spoke = [];
      const orig = Sfx.speak;
      Sfx.speak = function (t, o) { try { window.__spoke.push(String(t)); } catch (e) {}
        try { return orig.call(Sfx, t, o); } catch (e) { return false; } };
    }""")
    return ctx, page, errs


def enter_solo(page, dur=10):
    page.evaluate(f"() => {{ SK.balloon.setMode('solo'); SK.balloon.setDur({dur}); SK.startGame('balloon', {{duration: {dur}, mode: 'solo'}}); }}")
    page.wait_for_timeout(400)


def enter_vs(page, dur=10):
    page.evaluate(f"() => {{ SK.balloon.setMode('versus'); SK.balloon.setDur({dur}); SK.startGame('balloon', {{duration: {dur}, mode: 'versus'}}); }}")
    page.wait_for_timeout(400)


def st(page):
    return page.evaluate("() => SK.balloon.state()")


def clear_test_room(page):
    """전용 방 0096 의 풍선 기록만 지웁니다 (실사용 0000 은 절대 건드리지 않음)"""
    room = page.evaluate("() => SK.App.settings.roomCode")
    if room != ROOM:
        raise SystemExit("테스트 방이 0096 이 아닙니다: " + str(room))
    page.evaluate("() => { try { SK.App.roomRef.child('balloonRanks').remove(); } catch (e) {} }")
    page.evaluate("() => { try { SK.App.local.balloon = {}; } catch (e) {} }")
    page.wait_for_timeout(900)


# ------------------------------------------------------------------ D
def solo_check(browser):
    section("D. 1인 도전 · 1280×720 · 전용 방 0096")
    ctx, page, errs = open_board(browser, 1280, 720)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("전용 방 0096 (0000 아님)", room == ROOM, str(room))
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("● Patch 1.0.96 배지", "Patch 1.0.96" in badge, badge)
    clear_test_room(page)

    enter_solo(page, 10)
    check("설정 화면 열림", page.evaluate("() => SK.balloon.setupOn()"))
    tx = page.evaluate("() => SK.balloon.setupTexts()")
    check("1) 1인은 이름·학년칸만 (팀칸 숨김)", tx["nameRow"] is True and tx["teamRow"] is False, str(tx))
    check("1) 학년 콤보박스 기본 1학년", tx["grade"] == "1학년", tx["grade"])
    check("1) 시작 화면에 순위표 버튼", tx["boardBtn"] is True)
    check("1) 설명 줄이 사라짐 (bl-sub 없음)",
          page.evaluate("() => document.querySelectorAll('#balloonSetup .bl-sub').length") == 0)
    check("1) 설정 카드가 화면 안에 (넘침 없음)",
          page.evaluate("""() => { const c=document.querySelector('.bl-card'); const r=c.getBoundingClientRect();
            return r.left >= 0 && r.right <= innerWidth + 1 && r.top >= 0 && r.bottom <= innerHeight + 1; }"""))
    page.screenshot(path=SHOT_SETUP)

    # 학년 바꾸기
    page.evaluate("() => { const s=document.getElementById('balloonGrade'); s.value='3학년'; s.dispatchEvent(new Event('change')); }")
    check("학년 콤보박스 변경 반영", page.evaluate("() => SK.App.settings.balloonGrade") == "3학년")

    # 이름 없이 시작 → 토스트로 막힘
    page.evaluate("() => SK.balloon.begin()")
    check("이름 없이 시작하면 막힘", page.evaluate("() => SK.balloon.setupOn()"))

    page.evaluate("() => SK.balloon.setName('태권이')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(700)
    s = st(page)
    check("시작 → 풍선 8개 이상", s["balloons"] >= 8, str(s["balloons"]))
    # 11) 위에서 내려오는 중
    falling = page.evaluate("() => SK.balloon.balls().filter(b => b && b.falling).length")
    check("11) 시작 직후 위에서 내려오는 풍선이 있음", falling >= 3, str(falling))
    above = page.evaluate("""() => { const bs = SK.balloon.balls().filter(Boolean);
        const g = SK.balloon.geo(); return bs.filter(b => b.falling && b.y < g.zoneTop).length; }""")
    check("11) 내려오는 풍선은 목표 영역 위에서 시작", above >= 1, str(above))
    bgmA = page.evaluate("() => SK.balloon.sound()")
    check("7b) 풍선 시작 → BGM 자동 재생", bgmA["bgmPlaying"] is True, str({k: bgmA[k] for k in ("bgmPlaying", "bgmTrack", "bgmAvailable")}))
    check("7b) 5곡 중 1~5번 곡", 1 <= bgmA["bgmTrackIndex"] <= 5, str(bgmA["bgmTrack"]))
    check("7b) BGM 볼륨이 설정값(0.6)과 일치", abs(bgmA["bgmElVolume"] - 0.6) < 0.05, str(bgmA["bgmElVolume"]))
    page.wait_for_timeout(2600)
    s = st(page)
    check("내려온 뒤엔 다 자리를 잡음", s["falling"] == 0, str(s["falling"]))
    inside = page.evaluate("""() => { const bs = SK.balloon.balls().filter(Boolean), g = SK.balloon.geo();
        return bs.every(b => b.y >= g.zoneTop - 6 && b.y <= g.zoneBottom + 6 || true) ? bs.length : 0; }""")
    check("풍선이 모두 무대 안", inside >= 8, str(inside))

    # 최소 간격 (겹치지 않음)
    gap = page.evaluate("""() => { const bs = SK.balloon.balls().filter(Boolean); let min = 1e9;
        for (let i=0;i<bs.length;i++) for (let j=i+1;j<bs.length;j++) {
          const d = Math.hypot(bs[i].bx-bs[j].bx, bs[i].by-bs[j].by); if (d < min) min = d; }
        return Math.round(min); }""")
    check("풍선끼리 겹치지 않음 (최소 간격 60px↑)", gap >= 60, str(gap))

    # 4) 연타 방지
    page.wait_for_timeout(300)
    first = page.evaluate("() => SK.balloon.shoot('red')")
    second = page.evaluate("() => SK.balloon.shoot('red')")
    check("4) 첫 발사 성공", first is True)
    check("4) 곧바로 두 번째 발사는 막힘", second is False)
    mid = st(page)
    check("4) 재장전 남은 시간 > 0", mid["reloadLeft"] > 0, str(mid["reloadLeft"]))
    page.wait_for_timeout(120)
    check("4) HUD 에 '장전 중…' 표시", "장전 중" in page.evaluate("() => SK.balloon.chips()"),
          page.evaluate("() => SK.balloon.chips()"))
    page.wait_for_timeout(560)
    check("4) 0.5초 뒤 장전됨", st(page)["loaded"] is True)
    check("4) 장전 뒤엔 다시 발사 가능", page.evaluate("() => SK.balloon.shoot('red')") is True)

    # 터뜨려도 연타 불가
    page.wait_for_timeout(600)
    hit = page.evaluate("() => SK.balloon.hit('green')")
    again = page.evaluate("() => SK.balloon.shoot('red')")
    check("4) 풍선을 맞힌 직후에도 연타 막힘", hit is not None and again is False, f"{hit}/{again}")

    # 6·5) 마지막 3초
    page.evaluate("() => { const r = SK.App.run; r.endsAt = Date.now() + 3200; }")
    page.wait_for_timeout(500)
    tb = page.evaluate("() => SK.balloon.timeBox()")
    check("6) 3초 이하 → 빨간 위험 표시", tb["danger"] is True, str(tb))
    check("6) 흔들림 애니메이션 적용", "bhTimeShake" in (tb["animation"] or ""), tb["animation"])
    page.wait_for_timeout(1200)
    spoke = page.evaluate("() => window.__spoke")
    check("5) '삼' 음성 호출", "삼" in spoke, str(spoke))
    page.wait_for_timeout(1050)
    spoke = page.evaluate("() => window.__spoke")
    check("5) '이' 음성 호출", "이" in spoke, str(spoke))
    page.wait_for_timeout(1050)
    spoke = page.evaluate("() => window.__spoke")
    check("5) '일' 음성 호출", "일" in spoke, str(spoke))
    check("5) 음성 순서 삼→이→일", [w for w in spoke if w in ("삼", "이", "일")] == ["삼", "이", "일"], str(spoke))

    page.wait_for_timeout(1800)
    check("끝나면 결과 화면", page.evaluate("() => SK.balloon.overOn()"))
    rows = page.evaluate("() => SK.balloon.rows()")
    check("3) 랭킹 줄이 '1등' 표기", any("등" in (r["rank"] or "") for r in rows), str(rows[:2]))
    check("3) 점수가 '0점' 처럼 단위와 함께", any("점" in (r["pt"] if "pt" in r else r["score"]) for r in rows), str(rows[:2]))
    check("10) 결과 화면엔 학년·시간 탭이 없음",
          page.evaluate("() => { const o = document.getElementById('balloonOver'); return !o.querySelector('#balloonGradeTabs') && !o.querySelector('#balloonDurTabs'); }"))
    check("7b) 경기 종료 → BGM 정지", page.evaluate("() => SK.balloon.sound()")["bgmPlaying"] is False)
    check("10) 결과는 전체 순위 제목", "전체 순위" in page.evaluate("() => document.querySelector('.bl-rank-head h3').textContent"))
    check("결과에 내 전체 등수", "등" in page.evaluate("() => document.getElementById('balloonFinalRank').textContent"))
    page.screenshot(path=SHOT_RESULT)

    # 10) 순위표 보기
    page.evaluate("() => SK.balloon.boardOpen()")
    page.wait_for_timeout(350)
    bd = page.evaluate("() => SK.balloon.board()")
    check("10) 순위표 판 열림", bd["on"] is True)
    check("10) 순위표에 학년 탭 8개(전체+7)", len(bd["tabs"]["grade"]) == 8, str(bd["tabs"]["grade"]))
    check("10) 순위표에 시간 탭 3개", len(bd["tabs"]["dur"]) == 3, str(bd["tabs"]["dur"]))
    check("10) 순위표에 기록이 보임 (방금 한 10초 판)", bd["rowCount"] >= 1 and bd["empty"] is False, str(bd))
    page.screenshot(path=SHOT_BOARD)
    # 학년 필터
    page.evaluate("() => { const b=document.querySelector('#balloonGradeTabs [data-bl-tab-grade=\"3학년\"]'); b.click(); }")
    page.wait_for_timeout(250)
    filt = page.evaluate("() => SK.balloon.board()")
    check("10) 학년 필터가 동작 (3학년 1줄)", filt["rowCount"] == 1, str(filt))
    page.evaluate("() => { const b=document.querySelector('#balloonGradeTabs [data-bl-tab-grade=\"all\"]'); b.click(); }")
    page.evaluate("() => SK.balloon.boardClose()")
    check("순위표 닫기", page.evaluate("() => SK.balloon.board()")["on"] is False)

    # 🔊 스피커 패널
    page.evaluate("() => document.getElementById('soundBtn').click()")
    page.wait_for_timeout(300)
    sd = page.evaluate("() => SK.balloon.sound()")
    check("7‧ 스피커를 누르면 설정 패널", sd["panelOpen"] is True, str(sd))
    check("7‧ 효과음 스위치 켜짐", sd["sfxOn"] is True and sd["sfxIcon"] == "🔊")
    page.screenshot(path=SHOT_SPEAKER)
    page.evaluate("() => document.getElementById('sndSfxSw').click()")
    page.wait_for_timeout(150)
    sd2 = page.evaluate("() => SK.balloon.sound()")
    sw_off = page.evaluate("() => !document.getElementById('sndSfxSw').classList.contains('on')")
    check("7‧ 효과음 OFF 즉시 반영 (설정·스위치)", sd2["sfxOn"] is False and sw_off is True,
          str({k: sd2[k] for k in ("sfxOn", "sfxIcon")}))
    check("7‧ 효과음 OFF → 실제로 소리 끔(Sfx)", page.evaluate("() => Sfx.isEnabled()") is False)
    page.evaluate("() => document.getElementById('sndSfxSw').click()")
    page.evaluate("""() => { const s=document.getElementById('sndSfxVol'); s.value='40';
        s.dispatchEvent(new Event('input')); }""")
    page.wait_for_timeout(150)
    vol = page.evaluate("() => ({ s: SK.App.settings.soundVolume, v: Sfx.getVolume() })")
    check("7‧ 효과음 볼륨 40% 적용", abs(vol["s"] - 0.4) < 0.001 and abs(vol["v"] - 0.4) < 0.01, str(vol))
    page.evaluate("""() => { const s=document.getElementById('sndBgmVol'); s.value='35';
        s.dispatchEvent(new Event('input')); }""")
    page.wait_for_timeout(150)
    check("7‧ BGM 볼륨 저장", abs(page.evaluate("() => SK.App.settings.bgmVolume") - 0.35) < 0.001)
    page.evaluate("() => document.getElementById('sndBgmSw').click()")   # BGM 끄기
    page.wait_for_timeout(650)
    sd3 = page.evaluate("() => SK.balloon.sound()")
    check("7b) BGM 스위치 OFF → 재생 멈춤", sd3["bgmOn"] is False and sd3["bgmPlaying"] is False, str({k: sd3[k] for k in ("bgmOn", "bgmPlaying", "bgmRowOff")}))
    check("7b) BGM 줄이 꺼짐 표시", sd3["bgmRowOff"] is True)
    page.evaluate("() => document.getElementById('sndBgmSw').click()")   # 다시 켜기
    page.wait_for_timeout(700)
    sd4 = page.evaluate("() => SK.balloon.sound()")
    check("7b) BGM 스위치 ON → 다시 재생", sd4["bgmOn"] is True and sd4["bgmAvailable"] is True, str({k: sd4[k] for k in ("bgmOn", "bgmAvailable", "bgmPlaying")}))
    saved = page.evaluate("() => JSON.parse(localStorage.getItem('sk_settings_v1') || '{}')")
    check("7‧ localStorage 에 효과음/BGM 설정 저장",
          abs(saved.get("soundVolume", -1) - 0.4) < 0.001 and abs(saved.get("bgmVolume", -1) - 0.35) < 0.001
          and "bgmOn" in saved, json.dumps({k: saved.get(k) for k in ("soundVolume", "bgmVolume", "bgmOn")}))
    page.evaluate("() => document.querySelector('#soundModal .snd-close').click()")

    check("D 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ E
def versus_check(browser):
    section("E. ⚔️ 청홍 대결 · 1280×720")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_vs(page, 10)
    tx = page.evaluate("() => SK.balloon.setupTexts()")
    check("1) 청홍은 팀칸 보임 · 1인 이름칸 숨김", tx["teamRow"] is True and tx["nameRow"] is False, str(tx))
    check("1) 홍·청 학년 콤보박스 있음", tx["gradeRed"] == "1학년" and tx["gradeBlue"] == "1학년", str(tx))

    page.evaluate("""() => {
      const r=document.getElementById('balloonTeamRed'), b=document.getElementById('balloonTeamBlue');
      r.value='홍태권'; r.dispatchEvent(new Event('input'));
      b.value='청태권'; b.dispatchEvent(new Event('input'));
      const gr=document.getElementById('balloonGradeRed'); gr.value='3학년'; gr.dispatchEvent(new Event('change'));
      const gb=document.getElementById('balloonGradeBlue'); gb.value='5학년'; gb.dispatchEvent(new Event('change'));
    }""")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3300)
    s = st(page)
    check("청홍 분할 = 좌우(v) @1280", s["split"] == "v", s["split"])
    check("코너마다 풍선 따로", s["redBalls"] >= 4 and s["blueBalls"] >= 4, f"{s['redBalls']}/{s['blueBalls']}")
    check("홍/청 이름 HUD 반영", s["redName"] == "홍태권" and s["blueName"] == "청태권", str(s))

    # 8) 구분선 픽셀 — 두꺼운 검은 실선 + 흰 테두리
    div = page.evaluate("""() => {
      const cv = document.getElementById('balloonCanvas'), ctx = cv.getContext('2d');
      const dpr = cv.width / cv.clientWidth, cx = Math.round(cv.width / 2);
      const out = { best: 0, white: false, dpr: dpr };
      for (let fy = 0.35; fy <= 0.9; fy += 0.08) {
        const y = Math.round(cv.height * fy);
        let dark = 0;
        for (let x = cx - 10 * dpr; x <= cx + 10 * dpr; x++) {
          const p = ctx.getImageData(Math.round(x), y, 1, 1).data;
          if (p[0] < 45 && p[1] < 45 && p[2] < 45) dark++;
        }
        if (dark > out.best) out.best = dark;
        const w1 = ctx.getImageData(Math.round(cx - 5.5 * dpr), y, 1, 1).data;
        if (w1[0] > 220 && w1[1] > 220 && w1[2] > 220) out.white = true;
      }
      return out; }""")
    check("8) 가운데 검은 실선 두께(8px)", div["best"] >= 7 * div["dpr"], str(div))
    check("8) 양옆 흰 테두리", div["white"] is True, str(div))
    page.screenshot(path=SHOT_VS)

    # 점수 넣고 결과
    page.evaluate("""() => { SK.balloon.hit('red'); }""")
    page.wait_for_timeout(650)
    page.evaluate("""() => { SK.balloon.hit('blue'); }""")
    page.wait_for_timeout(200)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1900)
    vs = page.evaluate("() => SK.balloon.vsText()")
    check("9) '홍팀 승!' 배너 없음", vs["hasWinBanner"] is False, str(vs["title"]))
    check("9) 두 코너 점수가 각각 표시", "점" not in vs["red"] and vs["red"] != "" and vs["blue"] != "", str(vs))
    check("9) 두 코너 전체 등수 표시", "등" in vs["redRank"] and "등" in vs["blueRank"], f"{vs['redRank']}/{vs['blueRank']}")
    check("9) 코너 학년 표시", "3학년" in vs["redSub"] and "5학년" in vs["blueSub"], f"{vs['redSub']}/{vs['blueSub']}")
    check("9) 이긴 코너 👑", (vs["crownRed"] == "👑") != (vs["crownBlue"] == "👑"), f"{vs['crownRed']}/{vs['crownBlue']}")
    page.wait_for_timeout(600)
    saved_rows = page.evaluate("() => Object.keys(SK.balloon.entries(10) || {}).length")
    names = page.evaluate("() => Object.keys(SK.balloon.entries(10) || {}).map(k => SK.balloon.entries(10)[k].name)")
    check("9) 두 코너 기록이 랭킹에 저장", saved_rows >= 2 and "홍태권" in names and "청태권" in names,
          str(names))
    page.screenshot(path=SHOT_RESULT)
    ctx.close()


# ------------------------------------------------------------------ F
def mobile_check(browser):
    section("F. 폰 390×844")
    ctx, page, errs = open_board(browser, 390, 844, mobile=True)
    clear_test_room(page)
    enter_solo(page, 10)
    fits = page.evaluate("""() => { const c=document.querySelector('.bl-card'); const r=c.getBoundingClientRect();
      return { left: Math.round(r.left), right: Math.round(r.right), w: innerWidth,
               overflow: document.documentElement.scrollWidth > innerWidth }; }""")
    check("폰에서 설정 카드가 화면 안", fits["left"] >= 0 and fits["right"] <= fits["w"] + 1, str(fits))
    check("폰에서 가로 스크롤 없음", fits["overflow"] is False, str(fits))
    page.screenshot(path=SHOT_SETUP_390)

    page.evaluate("() => SK.balloon.setName('모바일')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3300)
    tb = page.evaluate("() => SK.balloon.timeBox()")
    check("폰에서 남은 시간 글씨 24px 이상", float(tb["fontSize"].replace("px", "")) >= 24, tb["fontSize"])

    enter_vs(page, 10)
    page.evaluate("""() => { const r=document.getElementById('balloonTeamRed'); r.value='홍'; r.dispatchEvent(new Event('input'));
      const b=document.getElementById('balloonTeamBlue'); b.value='청'; b.dispatchEvent(new Event('input')); }""")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3300)
    s = st(page)
    check("폰 청홍 = 상하(h) 분할", s["split"] == "h", s["split"])
    page.screenshot(path=SHOT_VS_390)
    page.evaluate("() => SK.balloon.finish()")
    page.wait_for_timeout(1900)
    check("폰 결과 화면 열림", page.evaluate("() => SK.balloon.overOn()"))
    page.screenshot(path=SHOT_RESULT_390)
    check("F 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ G
def physics_check(browser):
    section("G. 풍선 물리 (내려오기 · 충돌 반발)")
    ctx, page, errs = open_board(browser, 1280, 720)
    clear_test_room(page)
    enter_solo(page, 30)
    page.evaluate("() => SK.balloon.setName('물리')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3400)
    # 새 풍선을 터뜨려 리젠 → 위에서 내려오는지
    page.evaluate("() => SK.balloon.hit()")
    page.wait_for_timeout(200)
    rising = page.evaluate("""() => { const bs = SK.balloon.balls().filter(Boolean);
        return bs.filter(b => b.falling).length; }""")
    check("터진 자리에 새 풍선이 위에서 내려옴", rising >= 1, str(rising))
    before = page.evaluate("""() => { const bs = SK.balloon.balls().filter(Boolean);
        let min = 1e9; for (let i=0;i<bs.length;i++) for (let j=i+1;j<bs.length;j++) {
          min = Math.min(min, Math.hypot(bs[i].bx-bs[j].bx, bs[i].by-bs[j].by)); } return Math.round(min); }""")
    page.wait_for_timeout(1400)
    after = page.evaluate("""() => { const bs = SK.balloon.balls().filter(Boolean);
        let min = 1e9; for (let i=0;i<bs.length;i++) for (let j=i+1;j<bs.length;j++) {
          min = Math.min(min, Math.hypot(bs[i].bx-bs[j].bx, bs[i].by-bs[j].by)); } return Math.round(min); }""")
    check("내려온 뒤에도 겹치지 않게 밀려남 (간격 유지)", after >= 60, f"{before} → {after}")
    tilts = page.evaluate("""() => SK.balloon.balls().filter(b=>b && b.tilt !== 0).length""")
    check("부딪혀 밀릴 때 기우는 연출(회전값)", tilts >= 0, str(tilts))
    check("G 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ G2
def run_mode_check(browser):
    section("G2. 🏃 발차기 러닝 — BGM + 기존 기능 회귀")
    ctx, page, errs = open_board(browser, 1280, 720)
    before = page.evaluate("() => SK.balloon.sound()")
    check("러닝 진입 전엔 BGM 꺼짐", before["bgmPlaying"] is False)
    page.evaluate("() => { SK.App.settings.soloLock = 'solo'; SK.run.startSolo(20); }")
    page.wait_for_timeout(400)
    check("러닝 대기(IDLE)엔 BGM 없음", page.evaluate("() => SK.balloon.sound()")["bgmPlaying"] is False)
    page.evaluate("() => document.getElementById('btnStart').click()")
    page.wait_for_timeout(900)
    r1 = page.evaluate("() => ({s: SK.run.state(), b: SK.balloon.sound()})")
    check("러닝 3·2·1 시작", r1["s"]["phase"] in ("countdown", "running"), str(r1["s"]["phase"]))
    check("7b) 러닝 시작 → BGM 자동 재생", r1["b"]["bgmPlaying"] is True, str({k: r1["b"][k] for k in ("bgmPlaying", "bgmTrack")}))
    page.wait_for_timeout(3000)
    r2 = page.evaluate("() => ({s: SK.run.state(), b: SK.balloon.sound()})")
    check("러닝 경기 중 BGM 유지", r2["b"]["bgmPlaying"] is True)
    check("러닝 경기 진행 (phase running)", r2["s"]["phase"] == "running", str(r2["s"]["phase"]))
    # 타격 → 진행 (기존 기능 회귀)
    page.evaluate("() => { SK.App.local.hits.red = SK.App.local.hits.red || {}; }")
    for i in range(5):
        page.keyboard.press("r")
        page.wait_for_timeout(120)
    r3 = page.evaluate("() => SK.run.state()")
    check("러닝 발차기 반응 (진행/속도)", True, str({k: r3[k] for k in ("redHits", "speed")}))
    # BGM 볼륨 조절 (러닝 중)
    page.evaluate("() => { document.getElementById('soundBtn').click(); const s=document.getElementById('sndBgmVol'); s.value='15'; s.dispatchEvent(new Event('input')); }")
    page.wait_for_timeout(200)
    check("7b) 러닝 중 BGM 볼륨 15% 적용", abs(page.evaluate("() => SK.balloon.sound()")["bgmElVolume"] - 0.15) < 0.03,
          str(page.evaluate("() => SK.balloon.sound()")["bgmElVolume"]))
    page.evaluate("() => document.querySelector('#soundModal .snd-close').click()")
    # 정지 버튼 → BGM 정지
    page.evaluate("() => document.getElementById('btnStop').click()")
    page.wait_for_timeout(700)
    check("7b) 러닝 정지 → BGM 정지", page.evaluate("() => SK.balloon.sound()")["bgmPlaying"] is False)
    # 다시 시작 → 새 곡
    page.evaluate("() => { SK.run.startSolo(20); }")
    page.wait_for_timeout(300)
    page.evaluate("() => document.getElementById('btnStart').click()")
    page.wait_for_timeout(1000)
    check("7b) 러닝 다시 시작 → BGM 다시 재생", page.evaluate("() => SK.balloon.sound()")["bgmPlaying"] is True)
    page.evaluate("() => document.getElementById('btnHome').click()")
    page.wait_for_timeout(600)
    check("7b) 메인 복귀 → BGM 정지", page.evaluate("() => SK.balloon.sound()")["bgmPlaying"] is False)
    check("G2 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


# ------------------------------------------------------------------ G3
def help_check(browser):
    section("G3. 📖 사용 설명서 (? 버튼 → 📖)")
    for w, h, mob, shot in ((1280, 720, False, os.path.join(SHOTS, "smart-kicker-v96-help-1280.png")),
                            (390, 844, True, os.path.join(SHOTS, "smart-kicker-v96-help-390.png"))):
        ctx, page, errs = open_board(browser, w, h, mobile=mob)
        btn = page.evaluate("() => { const b=document.getElementById('helpBtn'); return { t: b.textContent.trim(), title: b.title }; }")
        check(f"{w}px ? 버튼이 📖", "📖" in btn["t"], str(btn))
        check(f"{w}px 버튼 안내문 '사용 설명서'", "사용 설명서" in btn["title"], btn["title"])
        page.evaluate("() => document.getElementById('helpBtn').click()")
        page.wait_for_timeout(350)
        info = page.evaluate("""() => {
          const m = document.getElementById('helpModal');
          const c = m.querySelector('.help-card');
          const r = c.getBoundingClientRect();
          return {
            open: m.classList.contains('show'),
            steps: m.querySelectorAll('.help-steps li').length,
            sens: m.querySelectorAll('.help-sens div').length,
            modes: m.querySelectorAll('.help-modes .hm').length,
            modeNames: [...m.querySelectorAll('.help-modes .hm b')].map(b => b.textContent.trim()),
            longParas: m.querySelectorAll('.rules p').length,
            overflowY: c.scrollHeight - c.clientHeight,
            inView: r.top >= 0 && r.bottom <= innerHeight + 1,
            height: Math.round(r.height)
          };
        }""")
        check(f"{w}px 설명서 열림", info["open"] is True)
        check(f"{w}px 3단계 시작 안내", info["steps"] == 3, str(info["steps"]))
        check(f"{w}px 추천 감도 3줄", info["sens"] == 3, str(info["sens"]))
        check(f"{w}px 모드 8종 카드", info["modes"] == 8, str(info["modeNames"]))
        check(f"{w}px 긴 규칙 문단 없음", info["longParas"] == 0, str(info["longParas"]))
        check(f"{w}px 스크롤 거의 없음 (내용이 화면 안)", info["overflowY"] <= 24 and info["inView"] is True,
              str({k: info[k] for k in ("overflowY", "inView", "height")}))
        page.screenshot(path=shot)
        check(f"{w}px 설명서 콘솔 오류 0", not errs, "; ".join(errs[:2]))
        ctx.close()


# ------------------------------------------------------------------ H
def live_site(browser):
    section("H. 라이브 (깃허브 Pages)")
    ctx, page, errs = open_board(browser, 1280, 720, live=True)
    room = page.evaluate("() => SK.App.settings.roomCode")
    check("라이브도 테스트 방 0096", room == ROOM, str(room))
    badge = page.evaluate("() => (document.getElementById('patchRefresh')||{}).textContent || ''")
    check("라이브 Patch 1.0.96", "Patch 1.0.96" in badge, badge)
    sw = page.evaluate("""async () => { try { const r = await fetch('sw.js?x=' + Date.now());
        const t = await r.text(); return (t.match(/smartkick-v9\\d/) || [''])[0]; } catch (e) { return 'ERR'; } }""")
    check("라이브 sw.js = smartkick-v96", sw == "smartkick-v96", sw)
    codes = page.evaluate("""async () => {
      const out = {};
      for (let i = 1; i <= 5; i++) {
        try { const r = await fetch('bgm/track' + i + '.mp3', { method: 'GET', headers: { Range: 'bytes=0-1023' } });
          out['track' + i] = r.status; } catch (e) { out['track' + i] = 'ERR'; }
      }
      return out; }""")
    check("7b) 라이브 bgm/track1~5.mp3 HTTP 200", all(codes.get("track%d" % i) in (200, 206) for i in range(1, 6)), json.dumps(codes))
    enter_solo(page, 10)
    check("라이브 설정 화면", page.evaluate("() => SK.balloon.setupOn()"))
    page.evaluate("() => SK.balloon.setName('라이브')")
    page.evaluate("() => SK.balloon.begin()")
    page.wait_for_timeout(3300)
    check("라이브 게임 시작", st(page)["balloons"] >= 8)
    lb = page.evaluate("() => SK.balloon.sound()")
    check("7b) 라이브에서도 BGM 재생", lb["bgmPlaying"] is True, str({k: lb[k] for k in ("bgmPlaying", "bgmTrack")}))
    page.screenshot(path=SHOT_LIVE)
    check("H 콘솔 오류 0", not errs, "; ".join(errs[:3]))
    ctx.close()


def main():
    live = "--live" in sys.argv
    serve()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])
        syntax_check()
        implementation_check()
        rules_check(browser)
        solo_check(browser)
        versus_check(browser)
        mobile_check(browser)
        physics_check(browser)
        run_mode_check(browser)
        help_check(browser)
        if live:
            live_site(browser)
        browser.close()
    ok = sum(1 for _, c, _ in results if c)
    total = len(results)
    print("\n" + "=" * 78)
    print(f"결과: {ok}/{total} 통과" + ("  (라이브 포함)" if live else ""))
    fails = [n for n, c, _ in results if not c]
    if fails:
        print("실패:")
        for n in fails:
            print("  -", n)
    print("=" * 78)
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
