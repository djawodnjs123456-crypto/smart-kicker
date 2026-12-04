#!/usr/bin/env python3
"""SMART KICKER v39 검증
------------------------------------------------
1) 인라인 스크립트 문법 검사 (esprima) — index/sensor/sw
2) 게임 규칙·센서 단위 테스트 (tests/index.html, 1팀 협동·1,000개 포함)
3) 1280x720 · 🤝 1팀 협동
   - 홍·청 좌우가 사라지고 가운데 큰 카드 하나로 표시
   - 큰 "현재 / 목표" 개수 · 진행 바 · 경과 · 남은 개수
   - 홍/청 어느 쪽 타격이든 총 개수에 합산 (R·B 키)
   - ▶ 시작 전 목표 빠른 선택(10~1000), 경기 중엔 숨김
   - 목표 달성 → 🎉 목표 달성! 결과 바 + 폭죽 + ↻ 다시 하기
4) 🔴🔵 2팀 대결은 그대로 (좌우 코너 · 인원 스테퍼 · 1.5초 교대)
5) 목표 1,000개 설정/보정
6) 모바일 412x900 협동 화면 잘림 없음
7) JS 오류 0건 + downloads/smart-kicker-v39-coop.png 등 캡처

실행: python3 tests/verify-v39.py
"""
import http.server
import json
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../smart-kicker
WS = os.path.dirname(ROOT)
PORT = 8833
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9973"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v39-coop.png")
SHOT_DONE = os.path.join(SHOTS, "smart-kicker-v39-coop-done.png")
SHOT_VERSUS = os.path.join(SHOTS, "smart-kicker-v39-versus.png")
SHOT_MOBILE = os.path.join(SHOTS, "smart-kicker-v39-coop-mobile.png")

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 70 + "\n" + t + "\n" + "=" * 70)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WS, **kw)


def serve():
    class Srv(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    srv = Srv(("127.0.0.1", PORT), QuietHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def syntax_check():
    section("1. 문법 검사 (esprima)")
    try:
        import esprima
    except ImportError:
        check("esprima 사용 가능", False, "pip install esprima")
        return
    okall = True
    for name in ("index.html", "sensor.html"):
        html = open(os.path.join(ROOT, name), encoding="utf-8").read()
        blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
        ok = True
        for i, b in enumerate(blocks):
            try:
                esprima.parseScript(b)
            except Exception as e:
                ok = False
                okall = False
                print(f"   {name} script[{i}] 문법 오류: {e}")
        check(f"{name} 인라인 스크립트 {len(blocks)}개 문법 통과", ok)
    sh = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    try:
        esprima.parseScript(sh)
        check("sw.js 문법 통과", True)
    except Exception as e:
        okall = False
        check("sw.js 문법 통과", False, str(e))


PROBE_JS = """() => {
  var q = function (s) { return document.querySelector(s); };
  var r = function (s) { var el = q(s); if (!el) return null; var b = el.getBoundingClientRect(); return {l:+b.left.toFixed(1), r:+b.right.toFixed(1), t:+b.top.toFixed(1), b:+b.bottom.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1)}; };
  var css = function (s, p) { var el = q(s); return el ? getComputedStyle(el).getPropertyValue(p) : ''; };
  var px = function (s, p) { return parseFloat(css(s, p)) || 0; };
  var prog = window.SK.relay.progress();
  return {
    vw: window.innerWidth, vh: window.innerHeight,
    body: document.body.className,
    mode: window.SK.relay.mode(),
    goal: window.SK.relay.goal(),
    hitsText: (q('#coopHits') || {}).textContent,
    goalText: (q('#coopGoal') || {}).textContent,
    leftText: (q('#coopLeft') || {}).textContent,
    pctText: (q('#coopPct') || {}).textContent,
    timeText: (q('#coopTime') || {}).textContent,
    barWidth: (q('#coopBar') || {}).style ? q('#coopBar').style.width : '',
    panelDisplay: css('#coopPanel', 'display'),
    sideRedDisplay: css('#sideRed', 'display'),
    countFont: px('.coop-count b', 'font-size'),
    goalFont: px('.coop-count .coop-goal', 'font-size'),
    barH: r('.coop-bar') ? r('.coop-bar').h : 0,
    countBox: r('.coop-count'), panelBox: r('#coopPanel'),
    presets: [].map.call(document.querySelectorAll('#coopPresets button'), function (b) { return b.textContent.trim(); }),
    resultShown: document.querySelector('#resultBar').classList.contains('show'),
    rbTitle: (q('#rbTitle') || {}).textContent,
    rbSub: (q('#rbSub') || {}).textContent,
    againVisible: !document.querySelector('#rbAgain').classList.contains('hidden'),
    confettiOn: document.querySelector('#arenaConfetti').classList.contains('on'),
    quick: q('#quickSet') ? q('#quickSet').textContent.replace(/\\s+/g, ' ').trim() : '',
    docScrollW: document.documentElement.scrollWidth,
    progress: prog,
    phase: window.SK.App.run ? window.SK.App.run.phase : '',
  };
}"""


def inject_hits(page, n, gap=3, team='red'):
    """타격을 시간 순서대로 밀어 넣습니다. 시각은 지난 주입보다 항상 뒤로 갑니다."""
    return page.evaluate("""([n, gap, team]) => {
      var run = SK.App.run;
      var last = (run && run.lastHitT && run.lastHitT.coop) || 0;
      var start = Math.max(window.__injT || 0, last + 1, (run && run.startAt ? run.startAt : 0) + 20, SK.now() - 40);
      for (var i = 0; i < n; i++) {
        window.__inj = (window.__inj || 0) + 1;
        SK.App.local.hits[team]['x' + window.__inj] = { t: start + i * gap };
      }
      window.__injT = start + n * gap;
      return start;
    }""", [n, gap, team])


def main():
    srv = serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])

        # ---------------------------------------------------------- 2) 단위 테스트
        section("2. 게임 규칙·센서 단위 테스트")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        terrs = []
        tp.on("pageerror", lambda e: terrs.append(str(e)))
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=25000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ))
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ))
        check("단위 테스트 390개 이상 (1팀 협동 항목 포함)", summ and summ["total"] >= 390, json.dumps(summ))
        check("단위 테스트 JS 오류 0건", not terrs, "; ".join(terrs[:2]))
        tctx.close()

        # ---------------------------------------------------------- 3) 1280x720 협동
        section("3. 1280x720 — 🤝 1팀 협동 모드")
        ctx = browser.new_context(viewport={"width": 1280, "height": 720}, reduced_motion="no-preference")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)

        page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        page.wait_for_function("() => window.SK && SK.App", timeout=15000)
        page.wait_for_timeout(700)

        # 홈 카드: 인원 1 허용 · 목표 1,000 입력칸
        home = page.evaluate("""() => ({
          teamMin: document.querySelector('#inRelayTeam').min,
          teamMax: document.querySelector('#inRelayTeam').max,
          goalMin: document.querySelector('#inRelayHits').min,
          goalMax: document.querySelector('#inRelayHits').max,
          coopHint: document.querySelector('.mode-card.relay .mc-body').textContent.indexOf('1팀 협동') >= 0,
          cardH: Math.round(document.querySelector('.mode-card.relay').getBoundingClientRect().height),
          cardScrollH: document.querySelector('.mode-card.relay').scrollHeight
        })""")
        print("   · 홈 카드: " + json.dumps(home, ensure_ascii=False))
        check("홈 카드 인원 최소 1명 (1팀 협동)", home["teamMin"] == "1", home["teamMin"])
        check("홈 카드 목표 최대 1,000개", home["goalMax"] == "1000", home["goalMax"])
        check("홈 카드에 1팀 협동 안내 있음", home["coopHint"], "없음")
        check("홈 카드 내용이 잘리지 않음", home["cardScrollH"] <= home["cardH"] + 2, f"{home['cardScrollH']} > {home['cardH']}")

        page.evaluate("() => SK.relay.startCoop(500)")
        page.wait_for_timeout(700)
        st = page.evaluate(PROBE_JS)
        print("   · 시작 전: " + json.dumps({k: st[k] for k in ("mode", "goal", "hitsText", "leftText", "panelDisplay", "sideRedDisplay", "presets", "quick")}, ensure_ascii=False))
        check("본문에 mode-relay-coop 적용", "mode-relay-coop" in st["body"], st["body"])
        check("홍·청 좌우 코너 숨김", st["sideRedDisplay"] == "none", st["sideRedDisplay"])
        check("가운데 큰 협동 카드 표시", st["panelDisplay"] == "flex", st["panelDisplay"])
        check("패널이 화면 가로를 꽉 씀 (≥ 900px)", st["panelBox"] and st["panelBox"]["w"] >= 900, json.dumps(st["panelBox"]))
        check("현재/목표 표시 (0 / 500)", st["hitsText"] == "0" and st["goalText"] == "500", f"{st['hitsText']} / {st['goalText']}")
        check("남은 개수 500", st["leftText"] == "500", st["leftText"])
        check("시작 전 목표 빠른 선택 6개", st["presets"] == ["10", "50", "100", "200", "500", "1000"], json.dumps(st["presets"]))
        check("퀵바에 방식·목표 (1팀 협동 선택됨)", "1팀 협동" in st["quick"] and "목표" in st["quick"], st["quick"])
        page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v39-coop-ready.png"))

        # ▶ 시작 → 카운트다운 → 진행
        page.evaluate("() => SK.relay.startCoop(500)")   # 설정이 바뀌지 않았는지 한 번 더
        page.wait_for_timeout(300)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=8000)
        page.wait_for_timeout(1200)

        # 목표 빠른 선택은 경기 중 숨김
        mid = page.evaluate("() => ({presets: document.querySelectorAll('#coopPresets button').length, quick: document.querySelector('#quickSet').textContent.replace(/\\s+/g,' ').trim()})")
        check("경기 중 목표 빠른 선택 숨김", mid["presets"] == 0, str(mid["presets"]))
        check("경기 중 퀵바는 읽기 전용 목표", "500개" in mid["quick"], mid["quick"])

        # 홍 100 + 청 42 = 총 142 (양쪽 타격이 한 줄로 합산)
        inject_hits(page, 100, 3, "red")
        page.wait_for_timeout(450)
        inject_hits(page, 42, 3, "blue")
        page.wait_for_timeout(600)
        st = page.evaluate(PROBE_JS)
        pr = st["progress"] or {}
        print("   · 진행: " + json.dumps({k: st[k] for k in ("hitsText", "goalText", "leftText", "pctText", "timeText", "barWidth")}, ensure_ascii=False))
        check("홍·청 타격이 한 줄로 합산 (총 142개)", pr.get("totalHits") == 142, json.dumps(pr))
        check("큰 개수 표시 142", st["hitsText"] == "142", st["hitsText"])
        check("남은 개수 358", st["leftText"] == "358", st["leftText"])
        check("달성률 28%", st["pctText"] == "28", st["pctText"])
        check("진행 바 28%", st["barWidth"].startswith("28"), st["barWidth"])
        check("경과 시간이 흐름 (0.4초 이상)", float(st["timeText"] or 0) >= 0.4, st["timeText"])
        check("개수 글씨 ≥ 100px (멀리서 보이게)", st["countFont"] >= 100, f"{st['countFont']}px")
        check("진행 바 높이 ≥ 20px", st["barH"] >= 20, str(st["barH"]))
        check("큰 카드가 화면 세로 중앙에 (높이 ≥ 250px)", st["panelBox"] and st["panelBox"]["h"] >= 250, json.dumps(st["panelBox"]))
        check("페이지 가로 스크롤 없음", st["docScrollW"] <= st["vw"], f"{st['docScrollW']} > {st['vw']}")
        page.screenshot(path=SHOT)
        print(f"   · 캡처: {SHOT}")

        # 키보드 R / B 도 협동 합산
        before = page.evaluate("() => SK.relay.progress().totalHits")
        page.keyboard.press("r")
        page.wait_for_timeout(80)
        page.keyboard.press("b")
        page.wait_for_timeout(400)
        after = page.evaluate("() => SK.relay.progress().totalHits")
        check("키보드 R·B 타격도 총 개수에 반영", after >= before + 2, f"{before} → {after}")

        # 목표 달성
        goal = page.evaluate("() => SK.relay.goal()")
        before_fin = page.evaluate("() => SK.relay.progress().totalHits")
        for _ in range(8):
            total = page.evaluate("() => SK.relay.progress().totalHits")
            need = goal - total
            if need <= 0:
                break
            k = min(100, need)
            inject_hits(page, k, 3, "red")
            page.wait_for_timeout(k * 3 + 350)
        page.wait_for_timeout(900)
        done = page.evaluate(PROBE_JS)
        prd = done["progress"] or {}
        print("   · 달성: " + json.dumps({k: done[k] for k in ("resultShown", "rbTitle", "rbSub", "againVisible", "confettiOn", "hitsText", "leftText", "pctText", "phase")}, ensure_ascii=False))
        check("목표 달성: 결과 바 표시", done["resultShown"], done["body"])
        check("결과 제목 '🎉 목표 달성!'", "목표 달성" in (done["rbTitle"] or ""), done["rbTitle"])
        check("결과 요약에 목표 500개·기록 포함", "500" in (done["rbSub"] or "") and "초" in (done["rbSub"] or ""), done["rbSub"])
        check("↻ 다시 하기 버튼 보임", done["againVisible"], "숨김")
        check("축하 폭죽 터짐", done["confettiOn"], "폭죽 없음")
        check("완주 500/500 · 남은 0", prd.get("finished") and prd.get("totalHits") == 500 and prd.get("remain") == 0, json.dumps(prd))
        check("완주 화면 100%", done["pctText"] == "100", done["pctText"])
        page.screenshot(path=SHOT_DONE)
        print(f"   · 캡처: {SHOT_DONE}")

        # 달성 뒤 목표 1,000개로 다음 도전
        page.evaluate("""() => {
          var b = [].filter.call(document.querySelectorAll('#coopPresets button'), function (x) { return x.textContent.trim() === '1000'; })[0];
          if (b) b.click();
        }""")
        page.wait_for_timeout(600)
        again = page.evaluate(PROBE_JS)
        check("달성 뒤 목표 1,000개 선택 → 새 준비 화면", again["goal"] == 1000 and again["hitsText"] == "0", f"{again['goal']} / {again['hitsText']}")
        check("목표 1,000개도 칸에 맞게 표시", again["countBox"] and again["countBox"]["r"] <= 1280 and again["countBox"]["l"] >= 0, json.dumps(again["countBox"]))

        # ---------------------------------------------------------- 3-b) 센서 1개 자동
        section("3-b. 센서 1개만 연결 → 자동으로 1팀 협동")
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)
        auto = page.evaluate("""() => {
          window.__db = SK.App.db; window.__ref = SK.App.roomRef;
          SK.App.db = null; SK.App.roomRef = null;     /* 실제 센서 핑 대신 직접 넣은 값만 보게 */
          SK.App.settings.relayLock = '';
          SK.App.settings.relayTeamSize = 5;
          SK.App.data.red = { connected: true, lastPing: SK.now() };
          SK.App.data.blue = { connected: false };
          SK.startGame('relay');
          return { mode: SK.relay.mode(), db: !!SK.App.db };
        }""")
        page.wait_for_timeout(500)
        auto["mode2"] = page.evaluate("() => SK.relay.mode()")
        print("   · " + json.dumps(auto, ensure_ascii=False))
        check("홍 센서만 연결 → 시작할 때 자동 1팀 협동", auto["mode"] == "coop" and auto["mode2"] == "coop", json.dumps(auto))
        page.evaluate("() => { SK.App.data.blue = { connected: true, lastPing: SK.now() }; }")
        page.wait_for_timeout(1900)
        m2 = page.evaluate("() => SK.relay.mode()")
        check("둘째 센서까지 연결되면 대기 중 2팀 대결로 복귀", m2 == "versus", m2)
        page.evaluate("() => { SK.stopGame(); SK.App.db = window.__db; SK.App.roomRef = window.__ref; }")
        page.wait_for_timeout(300)

        # ---------------------------------------------------------- 4) 2팀 대결 유지
        section("4. 🔴🔵 2팀 대결은 그대로")
        page.evaluate("() => SK.relay.startVersus(10)")
        page.wait_for_timeout(600)
        vs = page.evaluate(PROBE_JS)
        print("   · 2팀: " + json.dumps({k: vs[k] for k in ("mode", "sideRedDisplay", "panelDisplay", "quick")}, ensure_ascii=False))
        check("2팀 모드: 좌우 코너 표시", vs["mode"] == "versus" and vs["sideRedDisplay"] != "none", f"{vs['mode']} / {vs['sideRedDisplay']}")
        check("2팀 모드: 협동 카드 숨김", vs["panelDisplay"] == "none", vs["panelDisplay"])
        check("2팀 모드: 퀵바에 인원 스테퍼", "인원" in vs["quick"], vs["quick"])
        page.screenshot(path=SHOT_VERSUS)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=8000)
        page.wait_for_timeout(1100)
        inject_hits(page, 10, 12, "red")
        page.wait_for_timeout(500)
        vs2 = page.evaluate("() => SK.relay.progress()")
        print("   · 2팀 진행: " + json.dumps(vs2, ensure_ascii=False))
        check("2팀: 목표 10개를 채우면 다음 주자로 교대", vs2["red"]["runner"] == 2 and vs2["red"]["currentHits"] == 0, json.dumps(vs2["red"]))
        check("2팀: 교대 대기(1.5초) 걸림", vs2["red"]["switchUntil"] > 0, json.dumps(vs2["red"]))

        # ---------------------------------------------------------- 5) 목표 1,000 보정
        section("5. 목표 개수 1~1,000 보정")
        page.evaluate("() => SK.stopGame()")
        page.wait_for_timeout(300)
        lim = page.evaluate("""() => {
          var out = {};
          var i = document.querySelector('#inRelayHits');
          i.value = '1200'; i.dispatchEvent(new Event('change'));
          out.over = SK.App.settings.relayHits;
          i.value = '1000'; i.dispatchEvent(new Event('change'));
          out.max = SK.App.settings.relayHits;
          i.value = '0'; i.dispatchEvent(new Event('change'));
          out.min = SK.App.settings.relayHits;
          var t = document.querySelector('#inRelayTeam');
          t.value = '1'; t.dispatchEvent(new Event('change'));
          out.team1 = SK.App.settings.relayTeamSize;
          out.lock1 = SK.App.settings.relayLock;
          t.value = '3'; t.dispatchEvent(new Event('change'));
          out.team3 = SK.App.settings.relayTeamSize;
          out.lock3 = SK.App.settings.relayLock;
          out.mv = document.querySelector('#mvRelay').textContent;
          return out;
        }""")
        print("   · " + json.dumps(lim, ensure_ascii=False))
        check("목표 1,200 입력 → 1,000으로 보정", lim["over"] == 1000, str(lim["over"]))
        check("목표 1,000 그대로", lim["max"] == 1000, str(lim["max"]))
        check("목표 0 입력 → 1로 보정", lim["min"] == 1, str(lim["min"]))
        check("인원 1 입력 → 1팀 협동 고정", lim["team1"] == 1 and lim["lock1"] == "coop", json.dumps(lim))
        check("인원 3 입력 → 2팀 대결 고정", lim["team3"] == 3 and lim["lock3"] == "versus", json.dumps(lim))

        check("1280x720: JS 오류 0건", not errors, "; ".join(errors[:3]))

        # ---------------------------------------------------------- 6) 모바일
        section("6. 모바일 412x900 — 협동 화면")
        mctx = browser.new_context(viewport={"width": 412, "height": 900}, is_mobile=True, has_touch=True, reduced_motion="reduce")
        mp = mctx.new_page()
        merr = []
        mp.on("pageerror", lambda e: merr.append(str(e)))
        mp.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        mp.wait_for_function("() => window.SK && SK.App", timeout=15000)
        mp.wait_for_timeout(600)
        mp.evaluate("() => SK.relay.startCoop(1000)")
        mp.wait_for_timeout(600)
        mob = mp.evaluate(PROBE_JS)
        print("   · 모바일: " + json.dumps({k: mob[k] for k in ("countFont", "countBox", "panelBox", "docScrollW", "vw", "presets")}, ensure_ascii=False))
        check("모바일: 가로 넘침 없음", mob["docScrollW"] <= mob["vw"], f"{mob['docScrollW']} > {mob['vw']}")
        check("모바일: 현재/목표 칸이 화면 안", mob["countBox"] and mob["countBox"]["r"] <= mob["vw"] and mob["countBox"]["l"] >= 0, json.dumps(mob["countBox"]))
        check("모바일: 1,000개 표시 유지", mob["goalText"] == "1000", mob["goalText"])
        check("모바일: 목표 빠른 선택 줄바꿈 표시", len(mob["presets"]) == 6, json.dumps(mob["presets"]))
        mp.screenshot(path=SHOT_MOBILE)
        check("모바일: JS 오류 0건", not merr, "; ".join(merr[:2]))

        # ---------------------------------------------------------- 7) 버전
        section("7. 버전 표기")
        sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
        idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
        check("sw.js 캐시 smartkick-v39", "smartkick-v39" in sw, "없음")
        check("index.html Patch 1.0.39", "Patch 1.0.39" in idx, "없음")
        check("index.html/sensor.html ?v=39", "js/core.js?v=39" in idx and "js/core.js?v=39" in sen, "없음")

        browser.close()

    print("\n" + "=" * 70)
    bad = [r for r in results if not r[1]]
    print(f"결과: {len(results) - len(bad)}/{len(results)} 통과")
    for name, ok, detail in bad:
        print(f"  FAIL {name}  {detail}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
