#!/usr/bin/env python3
"""SMART KICKER v112 — 🎓 학년 14단계 버튼 + 직접 입력·이름 뒤 학년 자동 선택
================================================================================
2026-12-30 사용자:
  "그리고 유치부 1 2 3 4 5 6 하고 중 1부터 고3 성인까지 쭉 나열해줘 걍 선택하게"
  "그리고 직접 입력하면 자동으로 학년 기입되게"
  "혹시 스마트 킥에도 그 기능넣어줄수있니"

 → 학년 14단계: 유치부 · 1~6학년 · 중1~중3 · 고1~고3 · 성인 (점프픽과 같은 체계)
 → 모든 학년 선택·필터: ⚡ 스피드 랭킹전 준비(홍·청) · 저장 모달(홍·청) · 순위표 학년 필터 ·
    🎈 풍선 터트리기 시작 설정(1인·홍·청) · 풍선 순위표 학년 필터
 → 직접 입력(초6 · 초등6 · 중2 · 고1 · 유치 · 성인) → 그 칩이 바로 켜짐
 → 이름 칸 끝에 학년을 붙여 적으면(김민준 6 · 박서연 중2) 이름만 남기고 학년 자동 선택
 → 옛 기록 보존: '유치' → 유치부, '6·중고' 는 그대로 남아 전체 순위에 보이고
    옛 기록이 있을 때만 학년 필터에 '6·중고' 칸이 하나 더 생김 (사라지는 기록 0)
 → 검증: 1280×720 · 390×844 넘침/잘림 0 · 가짜 Firebase(실제 쓰기 0) · JS 오류 0

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v112-grade14.py [--live]
"""
import http.server
import json
import os
import re
import socketserver
import sys
import threading
import urllib.request

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8912
BASE = f"http://127.0.0.1:{PORT}"
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM = "0112"                       # 전용 방 이름 (가짜 Firebase 라 실제 서버 쓰기 0)
GRADES = ["유치부", "1학년", "2학년", "3학년", "4학년", "5학년", "6학년",
          "중1", "중2", "중3", "고1", "고2", "고3", "성인"]
GRADE_CSV = ",".join(GRADES)

SHOT_1280 = os.path.join(SHOTS, "smartkick_grade14_setup_1280.png")
SHOT_390 = os.path.join(SHOTS, "smartkick_grade14_setup_390.png")

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 78 + "\n" + t + "\n" + "=" * 78)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WS, **kw)


class Srv(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve():
    srv = Srv(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


# ── 가짜 Firebase (실제 서버 요청 0 · 메모리 안에서만 읽고 씀) ──────────────────
MOCK_FB = r"""
(function () {
  window.__fbWrites = [];
  window.__fbReads = 0;
  window.__fbStore = {};
  window.__fbListeners = [];
  try {
    HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };
  } catch (e) {}
  function clone(v) { return v === undefined ? null : JSON.parse(JSON.stringify(v)); }
  function snap(v) { return { val: function () { return clone(v); } }; }
  function get(path) {
    var parts = String(path).split('/').filter(Boolean), cur = window.__fbStore;
    for (var i = 0; i < parts.length; i++) {
      if (cur == null || typeof cur !== 'object') return null;
      cur = cur[parts[i]];
    }
    return cur === undefined ? null : cur;
  }
  function setp(path, val) {
    var parts = String(path).split('/').filter(Boolean), cur = window.__fbStore;
    for (var i = 0; i < parts.length - 1; i++) {
      if (typeof cur[parts[i]] !== 'object' || cur[parts[i]] == null) cur[parts[i]] = {};
      cur = cur[parts[i]];
    }
    var k = parts[parts.length - 1];
    if (val == null) delete cur[k]; else cur[k] = clone(val);
  }
  function notify(path) {
    window.__fbListeners.forEach(function (l) {
      if (l.path === path || l.path.indexOf(path + '/') === 0 || path.indexOf(l.path + '/') === 0 || l.path === '') {
        try { l.cb(snap(get(l.path))); } catch (e) {}
      }
    });
  }
  function makeRef(path) {
    path = String(path || '').replace(/^\/+|\/+$/g, '');
    var ref = {
      __path: path,
      on: function (ev, cb) {
        if (ev === 'value') {
          window.__fbListeners.push({ path: path, cb: cb });
          setTimeout(function () { try { cb(snap(get(path))); } catch (e) {} }, 0);
        }
        return cb;
      },
      off: function () {},
      once: function (ev, cb) {
        window.__fbReads++;
        var s = snap(get(path));
        if (typeof cb === 'function') { setTimeout(function () { cb(s); }, 0); return; }
        return Promise.resolve(s);
      },
      child: function (c) { return makeRef(path ? path + '/' + c : String(c)); },
      update: function (v) {
        window.__fbWrites.push(['update', path]);
        Object.keys(v || {}).forEach(function (k) { setp(path ? path + '/' + k : k, v[k]); });
        notify(path);
      },
      set: function (v) {
        window.__fbWrites.push(['set', path]);
        setp(path, v); notify(path); return Promise.resolve();
      },
      remove: function () {
        window.__fbWrites.push(['remove', path]);
        setp(path, null); notify(path); return Promise.resolve();
      },
      orderByChild: function () { return ref; },
      limitToLast: function () { return ref; },
      startAt: function () { return ref; },
      endAt: function () { return ref; },
      equalTo: function () { return ref; },
      push: function (v) {
        var key = 'k' + Math.random().toString(36).slice(2, 8);
        var r = makeRef(path + '/' + key);
        if (v !== undefined) r.set(v);
        return r;
      },
      transaction: function (fn, cb) {
        window.__fbWrites.push(['transaction', path]);
        var cur = get(path), next = fn(cur);
        if (next === undefined) { if (cb) cb(null, { committed: false }); return Promise.resolve({ committed: false }); }
        setp(path, next); notify(path);
        if (cb) cb(null, { committed: true });
        return Promise.resolve({ committed: true, snapshot: snap(next) });
      },
      keepSynced: function () {}
    };
    return ref;
  }
  var db = { ref: function (p) { return makeRef(p); } };
  window.firebase = {
    apps: [],
    initializeApp: function (cfg, name) { var a = { name: name, database: function () { return db; } }; this.apps.push(a); return a; },
    database: function () { return db; }
  };
})();
"""


def open_page(browser, w=1280, h=720, mobile=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference", device_scale_factor=1)
    ctx.route(re.compile(r"https?://www\.gstatic\.com/firebasejs/.*"),
              lambda r: r.fulfill(status=200, content_type="application/javascript", body="/* mocked */"))
    ctx.route(re.compile(r".*chaoreum-default-rtdb\..*"),
              lambda r: r.fulfill(status=200, content_type="application/json", body="null"))
    init = MOCK_FB + """
      try {
        localStorage.clear();
        localStorage.setItem('sk_owner_gate_v2', '%s');
        localStorage.setItem('sk_room_v1', '%s');
        localStorage.setItem('sk_tour_done', '1');
        localStorage.setItem('skp_tour_done', '1');
      } catch (e) {}
    """ % (GATE_HASH, ROOM)
    ctx.add_init_script(init)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    pg.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="domcontentloaded")
    pg.wait_for_function("() => !!window.SK && !!SK.App", timeout=30000)
    pg.wait_for_timeout(900)
    return ctx, pg, errs


OVER_JS = """() => {
  const d = document.scrollingElement;
  const out = { bodyX: d.scrollWidth - innerWidth, boxes: {} };
  document.querySelectorAll('.bl-card, .rank-setup, .rank-name-card').forEach(el => {
    if (getComputedStyle(el).display === 'none') return;
    const b = el.getBoundingClientRect();
    const key = el.className.split(' ')[0];
    out.boxes[key] = { x: el.scrollWidth - el.clientWidth, l: Math.round(b.left), r: Math.round(b.right), t: Math.round(b.top), b: Math.round(b.bottom), vw: innerWidth, vh: innerHeight };
  });
  const vis = el => el.offsetParent !== null && el.getBoundingClientRect().width > 0;
  out.chipClip = [...document.querySelectorAll('.gchip, .rn-grade-pill')].filter(vis)
    .map(b => [b.textContent.trim(), b.scrollWidth - b.clientWidth]).filter(x => x[1] > 1);
  out.chipMinH = Math.min(...[...document.querySelectorAll('.gchip')].filter(vis).map(b => b.getBoundingClientRect().height));
  out.chipMinW = Math.min(...[...document.querySelectorAll('.gchip')].filter(vis).map(b => b.getBoundingClientRect().width));
  return out;
}"""


def no_overflow(ov):
    boxes = ov.get("boxes", {})
    ok_y = all(b["x"] <= 1 for b in boxes.values())
    return ov["bodyX"] <= 1 and ok_y and not ov["chipClip"]


# ── A. 정적 검사 ───────────────────────────────────────────────────────────────
def static_check():
    section("A. 정적 검사 (구문 · 버전 · 캐시 · 학년 14단계)")
    html = read("index.html")
    core = read("js/core.js")
    sw = read("sw.js")
    sensor = read("sensor.html")

    def parse(name, src):
        try:
            esprima.parseScript(src)
            return check(f"A {name} JS 구문 OK", True)
        except Exception as e:
            return check(f"A {name} JS 구문 OK", False, str(e))

    parse("js/core.js", core)
    parse("sw.js", sw)
    parse("tour.js", read("tour.js"))
    for i, b in enumerate(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)):
        parse(f"index.html 인라인[{i}]", b)

    check("A 배지 Patch 1.0.112", "Patch 1.0.112 🔄" in html)
    check("A sw 캐시 smartkick-v112", "const CACHE = 'smartkick-v112';" in sw)
    check("A index core.js?v=112", 'js/core.js?v=112' in html and './js/core.js?v=112' in sw)
    check("A sensor.html ?v=112", 'js/core.js?v=112' in sensor)
    check("A core GRADES 14단계", "var GRADES = ['유치부', '1학년', '2학년', '3학년', '4학년', '5학년', '6학년', '중1', '중2', '중3', '고1', '고2', '고3', '성인'];" in core)
    check("A 옛 6·중고 보존 상수", "var LEGACY_GRADES = ['6·중고'];" in core)
    check("A normalizeGrade 14단계 규칙", "성인|성인부|어른|일반|대학생" in core and "c === '6·중고'" in core)
    check("A 학년 <select> 제거", not re.search(r'<select[^>]+id="(balloonGrade|balloonGradeRed|balloonGradeBlue|rsGradeRed|rsGradeBlue)"', html))
    for cid in ["balloonGradeChips", "balloonGradeRedChips", "balloonGradeBlueChips", "rsGradeRedChips", "rsGradeBlueChips"]:
        check(f"A 칩 상자 #{cid}", f'id="{cid}"' in html)
    check("A 직접 입력 칸", all(f'id="{i}"' in html for i in ["balloonGradeQuick", "balloonGradeRedQuick", "balloonGradeBlueQuick", "rsGradeRedQuick", "rsGradeBlueQuick"]))
    check("A RN_GRADE_LABELS = 14단계", "var RN_GRADE_LABELS = C.GRADES.map(function (g) { return [g, g]; });" in html)
    check("A 이름 뒤 학년 파서(takeNameGrade·takeTrailingGrade)", "function takeNameGrade(input)" in html and "function takeTrailingGrade(input)" in html)
    check("A 학년 필터 gradeFilters 사용", "C.gradeFilters(rankingEntries(" in html and "C.gradeFilters(balloonEntries(" in html and "C.gradeFilters(entries)" in html)
    check("A 옛 기록 6·중고 필터 칸은 있을 때만", "LEGACY_GRADES.filter" in core)
    check("A .rs-corners 좁은 화면 1열", ".rn-corners, .rs-corners{grid-template-columns:1fr}" in html)
    check("A 문서 상단 주석 v112 갱신", "Patch 1.0.112 · tour.js" in html or "Patch 1.0.112" in html)


# ── B. 단위 테스트 ─────────────────────────────────────────────────────────────
def unit_tests(browser):
    section("B. 단위 테스트 (tests/index.html · 브라우저)")
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    pg = ctx.new_page()
    pg.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
    pg.wait_for_function("() => window.__TEST_RESULTS && window.__TEST_RESULTS.length >= 2", timeout=30000)
    res = pg.evaluate("() => window.__TEST_RESULTS")
    tot = sum(r["total"] for r in res)
    pas = sum(r["pass"] for r in res)
    fail = sum(r["fail"] for r in res)
    fails = [f"{r['suite']}: {x['name']} ({x.get('detail','')})" for r in res for x in r["results"] if not x["pass"]]
    check(f"B 단위 테스트 전부 통과 ({pas}/{tot})", fail == 0 and tot > 1400, " / ".join(fails[:4]))
    ctx.close()
    return tot


# ── C. 풍선 1인 설정 ──────────────────────────────────────────────────────────
def balloon_solo(browser, w, h, mobile=False, shot=None):
    section(f"C. 🎈 풍선 1인 시작 설정 — 14칸 · 직접 입력 · 이름 뒤 학년 ({w}×{h})")
    ctx, pg, errs = open_page(browser, w, h, mobile)
    pg.evaluate("() => SK.startGame('balloon', {duration: 30, mode: 'solo'})")
    pg.wait_for_timeout(700)
    check("C 설정 화면 열림", pg.evaluate("() => SK.balloon.setupOn()"))

    chips = pg.evaluate("() => [...document.querySelectorAll('#balloonGradeChips .gchip')].map(b => b.textContent.trim())")
    check("C 학년 칩 14개 (정확히 14단계 순서)", chips == GRADES, str(chips))
    check("C 1인 학년 칸 보임 · 청홍 칸 숨김", pg.evaluate("() => SK.balloon.setupTexts().gradeRow === true && SK.balloon.setupTexts().teamRow === false"))

    ov = pg.evaluate(OVER_JS)
    check("C 가로 넘침 0", no_overflow(ov), json.dumps(ov, ensure_ascii=False)[:400])
    check("C 칩 글자 잘림 0", not ov["chipClip"], str(ov["chipClip"]))
    check("C 칩 높이 ≥ 20px (손가락으로 누르기)", ov["chipMinH"] >= 20, str(ov["chipMinH"]))

    # 1탭 선택
    pg.click('#balloonGradeChips [data-bl-grade="중2"]')
    pg.wait_for_timeout(150)
    st = pg.evaluate("() => ({on: [...document.querySelectorAll('#balloonGradeChips .gchip.on')].map(b=>b.textContent.trim()), sel: document.getElementById('balloonGradeSel').textContent, hid: document.getElementById('balloonGrade').value, s: SK.App.settings.balloonGrade})")
    check("C 칩 '중2' 누르면 그 칩만 켜짐 · 값/배지/설정 반영", st == {"on": ["중2"], "sel": "중2", "hid": "중2", "s": "중2"}, str(st))

    # 직접 입력 자동 선택
    for raw, want in [("초6", "6학년"), ("초등6", "6학년"), ("6", "6학년"), ("중2", "중2"), ("고1", "고1"), ("유치", "유치부"), ("성인", "성인"), ("대학생", "성인")]:
        pg.fill("#balloonGradeQuick", raw)
        pg.wait_for_timeout(90)
        r = pg.evaluate("() => ({on: document.querySelector('#balloonGradeChips .gchip.on')?.textContent, sel: document.getElementById('balloonGradeSel').textContent, s: SK.App.settings.balloonGrade})")
        check(f"C 직접 입력 '{raw}' → '{want}' 자동 선택", r["on"] == want and r["sel"] == want and r["s"] == want, str(r))
    pg.fill("#balloonGradeQuick", "이상한말")
    pg.wait_for_timeout(100)
    check("C 없는 학년 입력은 마지막 선택 유지", pg.evaluate("() => SK.App.settings.balloonGrade") == "성인")
    pg.fill("#balloonGradeQuick", "")

    # 이름 칸 끝 학년 자동
    pg.fill("#balloonName", "박서연 중2")
    pg.wait_for_timeout(150)
    r = pg.evaluate("() => ({name: document.getElementById('balloonName').value, on: document.querySelector('#balloonGradeChips .gchip.on')?.textContent, s: SK.App.settings.balloonGrade})")
    check("C 이름 '박서연 중2' → 이름만 남고 중2 선택", r == {"name": "박서연", "on": "중2", "s": "중2"}, str(r))
    pg.fill("#balloonName", "김민준 5")
    pg.wait_for_timeout(150)
    r = pg.evaluate("() => ({name: document.getElementById('balloonName').value, on: document.querySelector('#balloonGradeChips .gchip.on')?.textContent, s: SK.App.settings.balloonGrade})")
    check("C 이름 '김민준 5' → 이름만 남고 5학년 선택", r == {"name": "김민준", "on": "5학년", "s": "5학년"}, str(r))
    check("C 이름 저장값 = '김민준'", pg.evaluate("() => SK.balloon.name()") == "김민준")
    pg.click('#balloonGradeChips [data-bl-grade="5학년"]')
    pg.wait_for_timeout(100)

    # 칩을 누르면 직접 입력 칸은 비워 다시 적을 수 있게
    pg.fill("#balloonGradeQuick", "중3"); pg.wait_for_timeout(80)
    pg.click('#balloonGradeChips [data-bl-grade="5학년"]'); pg.wait_for_timeout(80)
    check("C 칩을 다시 누르면 직접 입력 칸 비움(다음 입력 바로 가능)", pg.evaluate("() => document.getElementById('balloonGradeQuick').value") == "")

    if shot:
        pg.wait_for_timeout(200)
        pg.screenshot(path=shot)
        check(f"C 캡처 저장 {os.path.basename(shot)}", os.path.exists(shot))
    check("C JS 오류 0", not errs, str(errs[:3]))
    ctx.close()


# ── D. 풍선 청홍 설정 ─────────────────────────────────────────────────────────
def balloon_versus(browser, w, h, mobile=False, shot=None):
    section(f"D. 🎈 풍선 청홍 대결 시작 설정 — 홍·청 각 14칸 ({w}×{h})")
    ctx, pg, errs = open_page(browser, w, h, mobile)
    pg.evaluate("() => SK.startGame('balloon', {duration: 30, mode: 'versus'})")
    pg.wait_for_timeout(600)
    pg.click('#balloonModeRow [data-bl-mode="versus"]')
    pg.wait_for_timeout(500)
    check("D 청홍 모드 켜짐", pg.evaluate("() => SK.balloon.versusOn() && SK.balloon.setupTexts().teamRow === true"))
    for sfx in ["Red", "Blue"]:
        chips = pg.evaluate("(s) => [...document.querySelectorAll('#balloonGrade' + s + 'Chips .gchip')].map(b => b.textContent.trim())", sfx)
        check(f"D {sfx} 학년 칩 14개", chips == GRADES, str(chips))
    ov = pg.evaluate(OVER_JS)
    check("D 가로 넘침 0", no_overflow(ov), json.dumps(ov, ensure_ascii=False)[:400])
    pg.fill("#balloonTeamRed", "서연 중2")
    pg.fill("#balloonTeamBlue", "지훈 고1")
    pg.wait_for_timeout(200)
    r = pg.evaluate("() => ({r: SK.balloon.teamGrade('red'), b: SK.balloon.teamGrade('blue'), rn: document.getElementById('balloonTeamRed').value, bn: document.getElementById('balloonTeamBlue').value, rOn: document.querySelector('#balloonGradeRedChips .gchip.on')?.textContent, bOn: document.querySelector('#balloonGradeBlueChips .gchip.on')?.textContent})")
    check("D 홍: 이름 뒤 학년 '서연 중2' → 중2", r["r"] == "중2" and r["rn"] == "서연" and r["rOn"] == "중2", str(r))
    check("D 청: 이름 뒤 학년 '지훈 고1' → 고1", r["b"] == "고1" and r["bn"] == "지훈" and r["bOn"] == "고1", str(r))
    pg.click('#balloonGradeRedChips [data-bl-grade="중3"]')
    pg.wait_for_timeout(120)
    check("D 홍: 칩 '중3' 1탭 변경", pg.evaluate("() => SK.balloon.teamGrade('red')") == "중3" and pg.evaluate("() => document.querySelector('#balloonGradeRedChips .gchip.on')?.textContent") == "중3")
    pg.fill("#balloonGradeBlueQuick", "고2")
    pg.wait_for_timeout(150)
    r = pg.evaluate("() => ({b: SK.balloon.teamGrade('blue'), bOn: document.querySelector('#balloonGradeBlueChips .gchip.on')?.textContent})")
    check("D 청: 직접 입력 '고2' → 고2 자동 선택", r["b"] == "고2" and r["bOn"] == "고2", str(r))
    pg.fill("#balloonTeamBlue", "지훈 고1"); pg.wait_for_timeout(150)
    check("D 청: 이름 뒤 학년 다시 '고1' → 고1", pg.evaluate("() => SK.balloon.teamGrade('blue')") == "고1" and pg.evaluate("() => document.getElementById('balloonTeamBlue').value") == "지훈")
    pg.fill("#balloonTeamRed", "서연 중2"); pg.wait_for_timeout(120)
    pg.fill("#balloonTeamBlue", "지훈 고1"); pg.wait_for_timeout(120)
    if shot:
        pg.wait_for_timeout(150)
        pg.screenshot(path=shot)
    check("D JS 오류 0", not errs, str(errs[:3]))
    ctx.close()


# ── E. 스피드 랭킹 준비 ────────────────────────────────────────────────────────
def rank_setup(browser, w, h, mobile=False, shot=None):
    section(f"E. 🏆 스피드 랭킹전 준비 — 홍·청 각 14칸 ({w}×{h})")
    ctx, pg, errs = open_page(browser, w, h, mobile)
    pg.evaluate("() => SK.startGame('speed', {rankOn: true, duration: 10})")
    pg.wait_for_timeout(700)
    check("E 랭킹 준비 화면", pg.evaluate("() => document.body.classList.contains('rank-ready') && !!(SK.App.run && SK.App.run.rankPlayers)"))
    for sfx in ["Red", "Blue"]:
        chips = pg.evaluate("(s) => [...document.querySelectorAll('#rsGrade' + s + 'Chips .gchip')].map(b => b.textContent.trim())", sfx)
        check(f"E {sfx} 학년 칩 14개", chips == GRADES, str(chips))
    ov = pg.evaluate(OVER_JS)
    check("E 가로 넘침 0", no_overflow(ov), json.dumps(ov, ensure_ascii=False)[:400])
    pg.click('#rsGradeRedChips [data-rs-grade="4학년"]')
    pg.fill("#rsGradeBlueQuick", "중2")
    pg.fill("#rsNameRed", "김민준 5")
    pg.fill("#rsNameBlue", "박서연 중2")
    pg.wait_for_timeout(200)
    r = pg.evaluate("() => ({rn: document.getElementById('rsNameRed').value, rg: document.getElementById('rsGradeRed').value, rOn: document.querySelector('#rsGradeRedChips .gchip.on')?.textContent, bn: document.getElementById('rsNameBlue').value, bg: document.getElementById('rsGradeBlue').value, players: SK.App.run.rankPlayers}))" if False else "() => ({rn: document.getElementById('rsNameRed').value, rg: document.getElementById('rsGradeRed').value, rOn: document.querySelector('#rsGradeRedChips .gchip.on')?.textContent, bn: document.getElementById('rsNameBlue').value, bg: document.getElementById('rsGradeBlue').value, players: SK.App.run.rankPlayers})")
    check("E 홍: '김민준 5' → 이름 김민준 · 5학년", r["rn"] == "김민준" and r["rg"] == "5학년" and r["rOn"] == "5학년" and r["players"]["red"] == {"name": "김민준", "grade": "5학년"}, str(r))
    check("E 청: '박서연 중2' → 이름 박서연 · 중2", r["bn"] == "박서연" and r["bg"] == "중2" and r["players"]["blue"] == {"name": "박서연", "grade": "중2"}, str(r))
    pg.click('#rsGradeRedChips [data-rs-grade="고3"]'); pg.wait_for_timeout(120)
    check("E 홍 칩 '고3' 1탭 변경", pg.evaluate("() => SK.App.run.rankPlayers.red.grade") == "고3" and pg.evaluate("() => document.getElementById('rsGradeRed').value") == "고3")
    pg.fill("#rsGradeBlueQuick", "성인"); pg.wait_for_timeout(120)
    check("E 청 직접 입력 '성인'", pg.evaluate("() => SK.App.run.rankPlayers.blue.grade") == "성인")
    if shot:
        pg.wait_for_timeout(150)
        pg.screenshot(path=shot)
    check("E JS 오류 0", not errs, str(errs[:3]))
    ctx.close()


# ── F. 저장 모달 ───────────────────────────────────────────────────────────────
def rank_save_modal(browser, w, h, mobile=False, shot=None):
    section(f"F. 🏆 랭킹 저장 모달 — 14칩 · 직접 입력 · 이름 뒤 학년 ({w}×{h})")
    ctx, pg, errs = open_page(browser, w, h, mobile)
    pg.evaluate("() => SK.startGame('speed', {rankOn: true, duration: 10})")
    pg.wait_for_timeout(600)
    pg.click("#rsStart")
    pg.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=8000)
    pg.evaluate("() => { SK.testHit('red'); SK.testHit('red'); SK.testHit('blue'); SK.testHit('blue'); SK.testHit('blue'); }")
    pg.wait_for_function("() => SK.App.run && SK.App.run.phase === 'ended'", timeout=18000)
    pg.wait_for_timeout(1500)
    check("F 이름 없는 두 코너 저장 모달 열림", pg.evaluate("() => document.getElementById('rankNameModal').classList.contains('show')"))
    for sfx in ["Red", "Blue"]:
        pills = pg.evaluate("(s) => [...document.querySelectorAll('#rnGrades' + s + ' .rn-grade-pill')].map(b => b.textContent.trim())", sfx)
        check(f"F {sfx} 학년 칩 14개", pills == GRADES, str(pills))
    pg.click('#rnGradesRed [data-rngrade="고2"]')
    pg.fill("#rnGradeBlue", "중3")
    pg.fill("#rnNameBlue", "박서연 중2")
    pg.wait_for_timeout(250)
    r = pg.evaluate("() => ({gRed: document.getElementById('rnGradeRed').value, redOn: [...document.querySelectorAll('#rnGradesRed .rn-grade-pill.on')].map(b=>b.textContent.trim()), bName: document.getElementById('rnNameBlue').value, bGrade: document.getElementById('rnGradeBlue').value, blueOn: [...document.querySelectorAll('#rnGradesBlue .rn-grade-pill.on')].map(b=>b.textContent.trim())})")
    check("F 홍: 칩 '고2' → 입력칸·칩 반영", r["gRed"] == "고2" and r["redOn"] == ["고2"], str(r))
    check("F 청: 이름 뒤 '중2' → 이름 박서연 · 칩 중2(직접 입력한 중3을 덮음)", r["bName"] == "박서연" and r["bGrade"] == "중2" and r["blueOn"] == ["중2"], str(r))
    pg.fill("#rnGradeBlue", "중3"); pg.wait_for_timeout(200)
    check("F 청: 학년 칸에 '중3' 직접 입력 → 칩 중3", pg.evaluate("() => [...document.querySelectorAll('#rnGradesBlue .rn-grade-pill.on')].map(b=>b.textContent.trim())") == ["중3"])
    ov = pg.evaluate(OVER_JS)
    check("F 모달 가로 넘침 0 · 칩 잘림 0", no_overflow(ov), json.dumps(ov, ensure_ascii=False)[:400])
    if shot:
        pg.screenshot(path=shot)
    pg.fill("#rnNameRed", "홍길동")
    pg.click("#rnSave")
    pg.wait_for_timeout(1500)
    saved = pg.evaluate("() => { const out=[]; const d=window.__fbStore['dojangs']||{}; Object.keys(d).forEach(k=>{ const r=d[k]&&d[k].rankings; if(!r) return; Object.keys(r).forEach(dur=>Object.keys(r[dur]||{}).forEach(id=>{ const e=r[dur][id]; if(e&&e.grade) out.push([e.name,e.grade]); })); }); return out; }")
    check("F 저장된 기록: 홍길동 고2 · 박서연 중3(마지막에 고른 값)", ["홍길동", "고2"] in saved and ["박서연", "중3"] in saved, str(saved))
    check("F JS 오류 0", not errs, str(errs[:3]))
    ctx.close()


# ── G. 순위표 (새 14단계 · 옛 6·중고 보존) ────────────────────────────────────
def leaderboards(browser, w=1280, h=720):
    section("G. 순위표 — 새 14단계 + 옛 '6·중고' 기록 보존 · 학년 필터")
    ctx, pg, errs = open_page(browser, w, h)
    # ⚡ 스피드 랭킹 기록 심기 (앱의 저장 함수 그대로 — 가짜 Firebase 메모리)
    pg.evaluate("""() => {
      SK.App.settings.rankingDuration = 10; SK.App.rankGrade = 'all';
      const rows = [['옛학생', 33, '6·중고'], ['중학생', 44, '중2'], ['초등생', 55, '초6'], ['유치원생', 22, '유치'], ['성인분', 30, '성인']];
      rows.forEach((x, i) => SK.rank.save(x[0], x[1], 10, i % 2 ? 'blue' : 'red', x[2]));
    }""")
    pg.wait_for_timeout(800)
    pg.evaluate("() => SK.rank.openView()")
    pg.wait_for_timeout(800)
    check("G 랭킹 순위표 열림", pg.evaluate("() => SK.rank.viewing()"))
    tabs = pg.evaluate("() => [...document.querySelectorAll('#rkGrades .rk-grade-chip')].map(b => b.textContent.trim())")
    check("G 학년 필터 = 전체 + 14단계 + 옛 6·중고 (16칸)", tabs == ["전체"] + GRADES + ["6·중고"], str(tabs))
    rows = pg.evaluate("() => [...document.querySelectorAll('#rkList .rk-row, #rkPodium .rk-card')].map(e => e.textContent.replace(/\\s+/g,' ').trim())")
    alltxt = " ".join(rows)
    check("G 전체 순위에 옛 '6·중고' 기록 그대로 보이고 배지도 6·중고", "옛학생" in alltxt and "6·중고" in alltxt, alltxt[:300])
    check("G '초6' 기록은 6학년으로 저장됨", "6학년" in alltxt and "초등생" in alltxt, alltxt[:300])
    check("G '유치' 기록은 유치부로 저장됨", "유치부" in alltxt and "유치원생" in alltxt, alltxt[:300])
    # 중2 필터
    pg.click('#rkGrades .rk-grade-chip[data-rkgrade="중2"]'); pg.wait_for_timeout(500)
    t = pg.evaluate("() => document.querySelector('#rkPodium').textContent + ' ' + document.querySelector('#rkList').textContent")
    check("G '중2' 필터: 중학생만", "중학생" in t and "옛학생" not in t and "초등생" not in t, t[:200])
    # 옛 6·중고 필터
    pg.click('#rkGrades .rk-grade-chip[data-rkgrade="6·중고"]'); pg.wait_for_timeout(500)
    t = pg.evaluate("() => document.querySelector('#rkPodium').textContent + ' ' + document.querySelector('#rkList').textContent")
    check("G '6·중고' 필터: 옛학생만", "옛학생" in t and "중학생" not in t, t[:200])
    # 전체로
    pg.click('#rkGrades .rk-grade-chip[data-rkgrade="all"]'); pg.wait_for_timeout(500)
    check("G 전체 필터 인원 5명", pg.evaluate("() => document.getElementById('rkCount').textContent.trim()") == "5명", pg.evaluate("() => document.getElementById('rkCount').textContent"))

    # 🎈 풍선 순위표
    pg.evaluate("() => SK.stopGame()")
    pg.wait_for_timeout(400)
    pg.evaluate("""() => {
      SK.balloon.saveEntry('옛풍선', '6·중고', 500, 30);
      SK.balloon.saveEntry('중학생풍선', '중2', 900, 30);
      SK.balloon.saveEntry('고등학생풍선', '고등2', 700, 30);
    }""")
    pg.wait_for_timeout(800)
    pg.evaluate("() => { SK.balloon.enter(30); }")
    pg.wait_for_timeout(500)
    pg.evaluate("() => SK.balloon.boardOpen()")
    pg.wait_for_timeout(600)
    btabs = pg.evaluate("() => [...document.querySelectorAll('#balloonGradeTabs .rk-grade-chip')].map(b => b.textContent.trim())")
    check("G 풍선 순위표 학년 필터 = 전체 + 14 + 옛 6·중고", btabs == ["전체"] + GRADES + ["6·중고"], str(btabs))
    btxt = pg.evaluate("() => document.getElementById('balloonBoardList').textContent.replace(/\\s+/g, ' ')")
    check("G 풍선 전체 순위에 옛 6·중고·중2·고2 기록 모두 보임", "옛풍선" in btxt and "중학생풍선" in btxt and "고등학생풍선" in btxt and "고2" in btxt, btxt[:300])
    pg.click('#balloonGradeTabs [data-bl-tab-grade="6·중고"]'); pg.wait_for_timeout(400)
    btxt = pg.evaluate("() => document.getElementById('balloonBoardList').textContent")
    check("G 풍선 '6·중고' 필터: 옛풍선만", "옛풍선" in btxt and "중학생풍선" not in btxt, btxt[:200])
    pg.click('#balloonGradeTabs [data-bl-tab-grade="중2"]'); pg.wait_for_timeout(400)
    btxt = pg.evaluate("() => document.getElementById('balloonBoardList').textContent")
    check("G 풍선 '중2' 필터: 중학생풍선만", "중학생풍선" in btxt and "옛풍선" not in btxt, btxt[:200])

    # 옛 기록이 하나도 없을 때는 15칸(전체+14)만 — 새 방에서 확인
    ctx2, pg2, errs2 = open_page(browser, w, h)
    pg2.evaluate("() => { SK.App.settings.rankingDuration = 10; SK.rank.save('새학생', 50, 10, 'red', '중1'); }")
    pg2.wait_for_timeout(600)
    pg2.evaluate("() => SK.rank.openView()")
    pg2.wait_for_timeout(600)
    tabs2 = pg2.evaluate("() => [...document.querySelectorAll('#rkGrades .rk-grade-chip')].map(b => b.textContent.trim())")
    check("G 옛 기록 없으면 학년 필터 = 전체 + 14단계 (15칸)", tabs2 == ["전체"] + GRADES, str(tabs2))
    ctx2.close()
    check("G JS 오류 0", not errs, str(errs[:3]))
    ctx.close()


# ── L. 라이브 ──────────────────────────────────────────────────────────────────
def live_check():
    section("L. 라이브 (GitHub Pages) HTTP 200 · 로컬과 MD5 일치")
    import hashlib
    for rel in ["index.html", "js/core.js", "sw.js"]:
        local = open(os.path.join(ROOT, rel), "rb").read()
        lm = hashlib.md5(local).hexdigest()
        try:
            req = urllib.request.Request(LIVE + rel + "?cb=" + str(int(__import__('time').time())), headers={"Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read()
                code = r.status
            rm = hashlib.md5(body).hexdigest()
            check(f"L {rel} HTTP 200", code == 200, str(code))
            check(f"L {rel} MD5 로컬=라이브", rm == lm, f"{lm} != {rm}")
        except Exception as e:
            check(f"L {rel} 접속", False, str(e))


def main():
    live = "--live" in sys.argv
    srv = serve()
    results_shot = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        static_check()
        unit_total = unit_tests(browser)
        balloon_solo(browser, 1280, 720, False, SHOT_1280)
        balloon_solo(browser, 390, 844, True, SHOT_390)
        balloon_versus(browser, 1280, 720, False, os.path.join(SHOTS, "smartkick_grade14_versus_1280.png"))
        balloon_versus(browser, 390, 844, True, os.path.join(SHOTS, "smartkick_grade14_versus_390.png"))
        rank_setup(browser, 1280, 720, False, os.path.join(SHOTS, "smartkick_grade14_rank_setup_1280.png"))
        rank_setup(browser, 390, 844, True, os.path.join(SHOTS, "smartkick_grade14_rank_setup_390.png"))
        rank_save_modal(browser, 1280, 720, False, os.path.join(SHOTS, "smartkick_grade14_rank_modal_1280.png"))
        rank_save_modal(browser, 390, 844, True, os.path.join(SHOTS, "smartkick_grade14_rank_modal_390.png"))
        leaderboards(browser)
        browser.close()
    if live:
        live_check()
    srv.shutdown()
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print("\n" + "=" * 78)
    print(f"결과: {passed}/{total} 통과 · 단위 테스트 {unit_total}개 포함")
    fails = [n for n, ok, _ in RESULTS if not ok]
    if fails:
        print("실패: " + " | ".join(fails))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
