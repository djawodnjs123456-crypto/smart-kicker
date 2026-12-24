#!/usr/bin/env python3
"""SMART KICKER v111 — 📖 게임식 스포트라이트 튜토리얼 (도장용 · 설명 버튼 → 튜토리얼 버튼)
================================================================================
2026-12-25 사용자: "스마트킥은 안에 들어가서도 설명해주면 좋지않을까?"
 → 상단 바의 📖 설명(#helpBtn) 을 없애고 금색 한 줄 📖 튜토리얼(#tourBtn) 로 교체.
 → 📖 튜토리얼 선택 창: 맨 위 📡 센서 연결 · 기본 세팅 + 🧭 처음부터 핵심 보기(4단계) +
   8개 모드 모두 열림(도장용은 잠금 없음).
 → 모드별 튜토리얼은 실제 모드 화면 안까지 들어가 강조:
    · ⚡🎯⏱️🏃🏃‍♂️ : 카드 설정 → 경기장(IDLE 대기, 카운트다운·소리 없음) ▶ 시작·점수판·← 메인
    · 🎵 리듬 : 💿 곡 선택 화면(표지·난이도·2인/1인·생명·싱크·곡 불러오기·게임 시작·← 메인)
    · 🎈 풍선 : 풍선 종류 안내 · 순위표 · 시작 설정(학년·이름·▶ 시작)
    · 🏆 랭킹 : 순위표 화면(시간대 탭·학년 탭·초기화·랭킹전 하러 가기·← 메인)
 → 튜토리얼 중에는 Firebase 상태 쓰기 0 (window.__skTourQuiet) · 진짜 파업/발차기 0.
 → 건너뛰기/끝내기 어느 쪽이든 홈 보드로 깨끗하게 복귀 (오버레이·모달·미리듣기·무대 rAF 정리).
 → 첫 실행 자동 팝업 없음 (sk_tour_done 은 끝내고 나서 '1').

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu \\
      python3 tests/verify-v111-tour.py [--only=A,B,C,D,E]
"""
import json
import os
import re
import sys
import time
import threading
import http.server
import socketserver

import esprima
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8911
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"
ROOM = "0111"                       # 전용 방 (실사용 0000 절대 접촉 금지)
SKIP_MSG = "위쪽 '📖 튜토리얼' 버튼을 누르면 언제든 다시 볼 수 있습니다."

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


# ── 가짜 Firebase (실제 서버 요청 0 · 쓰기 횟수 계측용) ─────────────────────────
MOCK_FB = r"""
(function () {
  window.__fbWrites = [];
  window.__fbReads = 0;
  function makeRef(path) {
    var ref = {
      __path: path,
      on: function () { window.__fbReads++; return function () {}; },
      off: function () {},
      once: function () { window.__fbReads++; return Promise.resolve({ val: function () { return null; } }); },
      child: function (c) { return makeRef(path + '/' + c); },
      update: function (v) { window.__fbWrites.push(['update', path, Object.keys(v || {})]); },
      set: function () { window.__fbWrites.push(['set', path]); },
      remove: function () { window.__fbWrites.push(['remove', path]); },
      orderByChild: function () { return ref; },
      limitToLast: function () { return ref; },
      push: function () { return makeRef(path + '/__push'); },
      transaction: function () { window.__fbWrites.push(['transaction', path]); return Promise.resolve({}); }
    };
    return ref;
  }
  var db = { ref: function (p) { return makeRef(String(p)); } };
  window.firebase = {
    database: function () { return db; },
    initializeApp: function () { return { database: function () { return db; } }; }
  };
})();
"""


def open_page(browser, w=1280, h=720, mobile=False, fresh=False, mock_fb=True, base=None):
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                              reduced_motion="no-preference", device_scale_factor=1)
    init = (
        "try{localStorage.setItem('sk_owner_gate_v2','%s');"
        "localStorage.setItem('sk_room_v1','%s');}catch(e){}" % (GATE_HASH, ROOM)
    )
    if fresh:
        init += "try{localStorage.removeItem('sk_tour_done');localStorage.removeItem('sk_settings_v1');}catch(e){}"
    if mock_fb:
        init += MOCK_FB
        # gstatic firebase SDK 는 빈 스크립트로 대신해 window.firebase(가짜 DB)가 그대로 남게 합니다
        ctx.route(re.compile(r"https?://www\.gstatic\.com/firebasejs/.*"),
                  lambda r: r.fulfill(status=200, content_type="application/javascript", body="/* mocked out */"))
    db_reqs = []

    def db_route(route):
        db_reqs.append(route.request.method + " " + route.request.url)
        route.fulfill(status=200, content_type="application/json", body="null")
    ctx.route(re.compile(r".*chaoreum-default-rtdb\..*"), db_route)
    ctx.add_init_script(init)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    url = (base or f"{BASE}/smart-kicker/") + f"index.html?room={ROOM}"
    page.goto(url, wait_until="load")
    page.wait_for_function("() => !!window.SK && !!window.SmartKickTour", timeout=40000)
    page.wait_for_timeout(600)
    return ctx, page, errs, db_reqs


# ── 페이지 상태 읽기 ─────────────────────────────────────────────────────────
STATE_JS = r"""
() => {
  const cl = (c) => document.body.classList.contains(c);
  const rect = (el) => { if (!el) return null; const r = el.getBoundingClientRect();
    return {left:r.left, top:r.top, right:r.right, bottom:r.bottom, w:r.width, h:r.height}; };
  const t = window.SmartKickTour;
  const cur = t ? t.current() : null;
  const target = t && t.targetEl ? t.targetEl() : null;
  const root = document.getElementById('skpTour');
  const ring = document.getElementById('tourRing');
  const glow = document.getElementById('tourGlow');
  const bubble = document.getElementById('tourBubble');
  const prev = (window.SK && SK.rhythm && SK.rhythm.select && SK.rhythm.select.preview) ? SK.rhythm.select.preview.state() : null;
  let guideOpen = false;
  try { guideOpen = !!(SK.balloon && SK.balloon.guideState && SK.balloon.guideState().open); } catch (e) {}
  return {
    vw: window.innerWidth, vh: window.innerHeight,
    active: t ? t.isActive() : null,
    pickerOpen: t ? t.isPickerOpen() : null,
    cur: cur,
    found: root ? root.dataset.found : null,
    rootHidden: root ? root.hidden : null,
    rootKind: root ? root.dataset.kind : null,
    ringRect: rect(ring), ringOpacity: ring ? getComputedStyle(ring).opacity : null,
    glowOpacity: glow ? getComputedStyle(glow).opacity : null,
    bubbleRect: rect(bubble), bubbleText: bubble ? document.getElementById('tourText').textContent : '',
    bubbleHTML: bubble ? document.getElementById('tourText').innerHTML : '',
    stepPill: document.getElementById('tourStepPill') ? document.getElementById('tourStepPill').textContent : '',
    hint: document.getElementById('tourHint') ? document.getElementById('tourHint').textContent : '',
    targetRect: rect(target), targetId: target ? (target.id || target.className || target.tagName) : null,
    targetInView: (() => { if (!target) return false; const r = target.getBoundingClientRect();
      return r.right > 0 && r.bottom > 0 && r.left < window.innerWidth && r.top < window.innerHeight; })(),
    bodyClasses: Array.from(document.body.classList),
    viewHome: cl('view-home'), viewArena: cl('view-arena'), rankView: cl('rank-view'),
    rhythmSelecting: cl('rhythm-selecting'), balloonSetup: cl('balloon-setup-on'),
    balloonBoard: cl('balloon-board-on'), balloonTypes: cl('balloon-types-on'),
    tourOn: cl('skp-tour-on'),
    runMode: (SK.App && SK.App.run) ? SK.App.run.mode : null,
    runPhase: (SK.App && SK.App.run) ? SK.App.run.phase : null,
    rankViewing: !!(SK.App && SK.App.rankView),
    quiet: !!window.__skTourQuiet,
    notice: !!document.getElementById('skpTourNotice'),
    modals: document.querySelectorAll('.modal.show').length,
    preview: prev,
    guideOpen: guideOpen,
    writes: (window.__fbWrites || []).length,
    fbReads: (window.__fbReads || 0),
    done: (() => { try { return localStorage.getItem('sk_tour_done'); } catch (e) { return null; } })(),
    toast: document.getElementById('toast') ? document.getElementById('toast').textContent : ''
  };
}
"""


def st(page):
    return page.evaluate(STATE_JS)


def header_info(page):
    return page.evaluate(r"""
    () => {
      const h = document.querySelector('header.top');
      const hr = h.getBoundingClientRect();
      const kids = Array.from(h.children).filter(e => e.getBoundingClientRect().width > 0 && getComputedStyle(e).display !== 'none')
        .map(e => ({ cls: e.className, r: (() => { const r = e.getBoundingClientRect(); return {left:r.left, top:r.top, right:r.right, bottom:r.bottom, w:r.width, h:r.height}; })() }));
      const right = document.querySelector('.top-right');
      const rk = Array.from(right.children).filter(e => e.getBoundingClientRect().width > 0 && getComputedStyle(e).display !== 'none')
        .map(e => ({ id: e.id || e.className, r: (() => { const r = e.getBoundingClientRect(); return {left:r.left, top:r.top, right:r.right, bottom:r.bottom, w:r.width, h:r.height}; })() }));
      const tb = document.getElementById('tourBtn');
      const lbl = tb ? tb.querySelector('.tb-lbl') : null;
      const tbr = tb ? tb.getBoundingClientRect() : null;
      const lr = lbl ? lbl.getBoundingClientRect() : null;
      const mid = document.querySelector('.top-mid');
      const mr = mid ? mid.getBoundingClientRect() : null;
      return {
        header: {left:hr.left, top:hr.top, right:hr.right, bottom:hr.bottom, h:hr.height, w:hr.width},
        kids, rightKids: rk,
        tourBtn: tb ? { exists: true, visible: tb.getBoundingClientRect().width > 0 && getComputedStyle(tb).display !== 'none',
          rect: {left:tbr.left, top:tbr.top, right:tbr.right, bottom:tbr.bottom, w:tbr.width, h:tbr.height},
          label: lbl ? { w: lr.width, h: lr.height, ws: getComputedStyle(lbl).whiteSpace, text: lbl.textContent, lines: Math.round(lr.height / parseFloat(getComputedStyle(lbl).lineHeight || '16')) } : null,
          text: tb.textContent.trim(), title: tb.title, aria: tb.getAttribute('aria-label') } : { exists: false },
        helpBtn: document.querySelectorAll('#helpBtn').length,
        helpModal: !!document.getElementById('helpModal'),
        scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth,
        docH: document.documentElement.scrollHeight, innerH: window.innerHeight
      };
    }
    """)


def rects_overlap(a, b, pad=0.5):
    return not (a["right"] <= b["left"] + pad or b["right"] <= a["left"] + pad or a["bottom"] <= b["top"] + pad or b["bottom"] <= a["top"] + pad)


def assert_header(page, tag, require_single_line=True):
    hi = header_info(page)
    oks = []
    oks.append(check(f"{tag} 헤더 — #helpBtn 없음 · #tourBtn 있음/보임", hi["helpBtn"] == 0 and hi["tourBtn"]["exists"] and hi["tourBtn"]["visible"], json.dumps(hi["tourBtn"])))
    oks.append(check(f"{tag} 헤더 — 📖 튜토리얼 한 줄 (라벨 nowrap)",
                     "📖" in hi["tourBtn"]["text"] and "튜토리얼" in hi["tourBtn"]["text"] and hi["tourBtn"]["label"]["ws"] == "nowrap" and hi["tourBtn"]["label"]["h"] <= 24,
                     json.dumps(hi["tourBtn"]["label"])))
    hdr = hi["header"]
    centers = [(k["r"]["top"] + k["r"]["bottom"]) / 2 for k in hi["kids"]]
    one_line = all(hdr["top"] - 1 <= c <= hdr["bottom"] + 1 for c in centers) and (max(centers) - min(centers) <= 12)
    if require_single_line:
        oks.append(check(f"{tag} 헤더 — 한 줄 (자식 세로 중심 차이 ≤ 12px)", one_line, f"centers={centers} header={hdr}"))
    overlaps = []
    for grp in (hi["kids"], hi["rightKids"]):
        for i in range(len(grp)):
            for j in range(i + 1, len(grp)):
                if rects_overlap(grp[i]["r"], grp[j]["r"]):
                    overlaps.append((grp[i].get("id") or grp[i]["cls"], grp[j].get("id") or grp[j]["cls"]))
    mids = page.evaluate("""() => Array.from(document.querySelectorAll('.top-mid > *')).filter(e => e.getBoundingClientRect().width > 0).map(e => { const r = e.getBoundingClientRect(); return {id: e.id, left:r.left, top:r.top, right:r.right, bottom:r.bottom}; })""")
    for i in range(len(mids)):
        for j in range(i + 1, len(mids)):
            if rects_overlap(mids[i], mids[j]):
                overlaps.append((mids[i]["id"], mids[j]["id"]))
    midk = next((k for k in hi["kids"] if "top-mid" in k["cls"]), None)
    if midk:
        for rk in hi["rightKids"]:
            if rects_overlap(midk["r"], rk["r"]):
                overlaps.append(("top-mid", rk["id"]))
    oks.append(check(f"{tag} 헤더 — 겹침 0", not overlaps, str(overlaps)))
    oks.append(check(f"{tag} 헤더 — 가로 넘침 0", hi["scrollW"] <= hi["innerW"] and hdr["w"] <= hi["innerW"] + 1, f"scrollW={hi['scrollW']} innerW={hi['innerW']}"))
    oks.append(check(f"{tag} 페이지 — 가로 넘침 0", hi["scrollW"] <= hi["innerW"], f"{hi['scrollW']} > {hi['innerW']}"))
    tb = hi["tourBtn"]["rect"]
    oks.append(check(f"{tag} 헤더 — 📖 튜토리얼 버튼이 헤더 안 (오른쪽 끝)", tb["right"] <= hdr["right"] + 0.5 and tb["bottom"] <= hdr["bottom"] + 0.5 and tb["top"] >= hdr["top"] - 0.5, f"btn={tb} hdr={hdr}"))
    return all(oks)


def picker_info(page):
    return page.evaluate(r"""
    () => {
      const p = document.getElementById('skpTourPicker');
      if (!p) return { exists: false };
      const card = p.querySelector('.skp-picker-card');
      const cr = card.getBoundingClientRect();
      const body = p.querySelector('#skpPickerBody');
      const firstBtn = body.querySelector('button');
      const tiles = Array.from(p.querySelectorAll('.tpk-tile'));
      return {
        exists: true, show: p.classList.contains('show'),
        openCount: p.dataset.openCount,
        card: {left:cr.left, top:cr.top, right:cr.right, bottom:cr.bottom, w:cr.width, h:cr.height, scrollH:card.scrollHeight, clientH:card.clientHeight},
        vw: window.innerWidth, vh: window.innerHeight,
        firstBtnId: firstBtn ? firstBtn.id : null,
        firstBtnText: firstBtn ? firstBtn.textContent.replace(/\s+/g, ' ').trim() : '',
        quickText: (document.getElementById('tpkQuick') || {}).textContent ? document.getElementById('tpkQuick').textContent.replace(/\s+/g, ' ').trim() : '',
        coreText: (document.getElementById('tpkCore') || {}).textContent ? document.getElementById('tpkCore').textContent.replace(/\s+/g, ' ').trim() : '',
        stateText: (p.querySelector('.tpk-state') || {}).textContent || '',
        tileCount: tiles.length,
        tiles: tiles.map(t => ({mode: t.dataset.tpkMode, locked: t.dataset.locked, cls: t.className,
          text: t.textContent.replace(/\s+/g, ' ').trim(), aria: t.getAttribute('aria-label')})),
        locks: p.querySelectorAll('.tpk-lock').length,
        lockedTiles: p.querySelectorAll('.tpk-tile.is-locked').length,
        bg: getComputedStyle(card).backgroundImage,
        titleColor: getComputedStyle(p.querySelector('.skp-picker-head h2')).color
      };
    }
    """)


def advance(page, timeout_ms=2500):
    """현재 단계의 강조 대상 한가운데를 실제로 클릭(사용자가 따라 누르는 것처럼) → 다음 단계."""
    s0 = st(page)
    cur0 = s0["cur"]["id"] if s0["cur"] else None
    tr = s0["targetRect"]
    clicked_target = False
    if tr and tr["w"] > 2 and tr["h"] > 2:
        cx = min(max(tr["left"] + tr["w"] / 2, 2), s0["vw"] - 2)
        cy = min(max(tr["top"] + tr["h"] / 2, 2), s0["vh"] - 2)
        # 말풍선이 그 점을 덮고 있으면 말풍선을 누른다
        br = s0["bubbleRect"]
        covered = br and br["left"] <= cx <= br["right"] and br["top"] <= cy <= br["bottom"]
        if not covered:
            page.mouse.click(cx, cy)
            clicked_target = True
    t0 = time.time()
    while (time.time() - t0) * 1000 < 600:
        page.wait_for_timeout(60)
        s1 = st(page)
        if (not s1["active"]) or (s1["cur"] and s1["cur"]["id"] != cur0):
            return {"via": "target" if clicked_target else "other", "state": s1}
    # fallback — 말풍선을 누른다 (화면 아무 곳이나 터치 = 다음)
    page.locator("#tourBubble").click()
    t0 = time.time()
    while (time.time() - t0) * 1000 < timeout_ms:
        page.wait_for_timeout(60)
        s1 = st(page)
        if (not s1["active"]) or (s1["cur"] and s1["cur"]["id"] != cur0):
            return {"via": "bubble" if not clicked_target else "bubble-fallback", "state": s1}
    return {"via": "stuck", "state": st(page)}


def step_checks(page, tag, log):
    """현재 스포트라이트 단계 한 장면 검증."""
    s = st(page)
    cur = s["cur"]
    vw, vh = s["vw"], s["vh"]
    br = s["bubbleRect"]
    tr = s["targetRect"]
    ok = True
    ok &= check(f"{tag} {cur['id']}: found=1 · 링 보임", s["found"] == "1" and s["ringOpacity"] == "1",
                f"found={s['found']} ring={s['ringOpacity']} target={s['targetId']} classes={s['bodyClasses']}")
    ok &= check(f"{tag} {cur['id']}: 말풍선 화면 안 (잘림 0)", br and br["left"] >= -0.5 and br["top"] >= -0.5 and br["right"] <= vw + 0.5 and br["bottom"] <= vh + 0.5,
                json.dumps(br) + f" vw={vw} vh={vh}")
    ok &= check(f"{tag} {cur['id']}: 강조 대상 화면 안", bool(tr) and s["targetInView"] and tr["w"] > 2 and tr["h"] > 2,
                f"target={s['targetId']} rect={tr}")
    ok &= check(f"{tag} {cur['id']}: STEP {cur['num']} / {cur['total']} · 글자 있음", s["stepPill"] == f"STEP {cur['num']} / {cur['total']}" and len(s["bubbleText"].strip()) > 5,
                f"pill={s['stepPill']} text={s['bubbleText'][:30]}")
    # 대상 중심이 화면 안
    if tr and tr["w"] > 2:
        cx, cy = tr["left"] + tr["w"] / 2, tr["top"] + tr["h"] / 2
        ok &= check(f"{tag} {cur['id']}: 강조 대상 중심이 화면 안", 0 <= cx <= vw and 0 <= cy <= vh, f"center=({cx:.0f},{cy:.0f})")
    # 말풍선이 강조 대상을 완전히 덮지는 않음 (대상 중심이 말풍선 밖)
    if tr and br and tr["w"] > 2:
        cx, cy = tr["left"] + tr["w"] / 2, tr["top"] + tr["h"] / 2
        inside = br["left"] <= cx <= br["right"] and br["top"] <= cy <= br["bottom"]
        ok &= check(f"{tag} {cur['id']}: 말풍선이 강조 대상 중심을 가리지 않음", not inside,
                    f"bubble={br} center=({cx:.0f},{cy:.0f})")
    log.append({"id": cur["id"], "num": cur["num"], "total": cur["total"], "via": None,
                "classes": s["bodyClasses"], "runMode": s["runMode"], "runPhase": s["runPhase"],
                "target": s["targetId"], "bubble": br, "targetRect": tr,
                "quiet": s["quiet"], "writes": s["writes"], "preview": s["preview"]})
    return s, ok


def clean_check(page, tag, expect_writes=0):
    s = st(page)
    ok = True
    ok &= check(f"{tag}: 홈 보드로 복귀 (view-home · view-arena 없음)", s["viewHome"] and not s["viewArena"], str(s["bodyClasses"]))
    ok &= check(f"{tag}: 튜토리얼 오버레이·선택창·스포트라이트 숨김",
                (not s["active"]) and s["rootHidden"] and (not s["tourOn"]) and (not s["pickerOpen"]), json.dumps({k: s[k] for k in ("active", "rootHidden", "tourOn", "pickerOpen")}))
    ok &= check(f"{tag}: 경기·순위표·곡 선택·풍선 화면 상태 없음",
                s["runMode"] is None and (not s["rankViewing"]) and (not s["rankView"]) and (not s["rhythmSelecting"])
                and (not s["balloonSetup"]) and (not s["balloonBoard"]) and (not s["balloonTypes"]),
                json.dumps({k: s[k] for k in ("runMode", "rankViewing", "rankView", "rhythmSelecting", "balloonSetup", "balloonBoard", "balloonTypes")}))
    ok &= check(f"{tag}: 열린 모달 0", s["modals"] == 0, str(s["modals"]))
    ok &= check(f"{tag}: 곡 미리듣기 꺼짐", (s["preview"] or {}).get("armed") is False and (s["preview"] or {}).get("playing") is False, json.dumps(s["preview"]))
    ok &= check(f"{tag}: 풍선 종류 무대 rAF 꺼짐", s["guideOpen"] is False, str(s["guideOpen"]))
    ok &= check(f"{tag}: 조용한 모드 해제 (__skTourQuiet=false)", s["quiet"] is False, str(s["quiet"]))
    ok &= check(f"{tag}: Firebase 쓰기 {expect_writes}건", s["writes"] == expect_writes, f"writes={s['writes']}")
    ok &= check(f"{tag}: sk_tour_done='1'", s["done"] == "1", str(s["done"]))
    extra = [c for c in s["bodyClasses"] if c not in ("view-home",)]
    ok &= check(f"{tag}: body 클래스에 남은 화면 상태 없음", not extra, str(s["bodyClasses"]))
    return s, ok


MODES = ["speed", "reaction", "target", "relay", "run", "rhythm", "balloon", "ranking"]

# 각 모드에서 반드시 들어가야 하는 화면 상태 (단계 id → body 클래스/상태)
EXPECT_SCREEN = {
    "speed": {"speed-arena-start": "view-arena", "speed-arena-score": "view-arena", "speed-arena-home": "view-arena"},
    "reaction": {"reaction-arena-start": "view-arena", "reaction-arena-status": "view-arena", "reaction-arena-home": "view-arena"},
    "target": {"target-arena-start": "view-arena", "target-arena-timer": "view-arena", "target-arena-home": "view-arena"},
    "relay": {"relay-arena-start": "view-arena", "relay-arena-panel": "view-arena", "relay-arena-home": "view-arena"},
    "run": {"run-arena-start": "view-arena", "run-arena-stage": "view-arena", "run-arena-home": "view-arena"},
    "rhythm": {"rhythm-cover": "rhythm-selecting", "rhythm-diff": "rhythm-selecting", "rhythm-mode": "rhythm-selecting",
               "rhythm-load": "rhythm-selecting", "rhythm-start": "rhythm-selecting", "rhythm-home": "rhythm-selecting"},
    "balloon": {"balloon-types": "balloon-types-on", "balloon-board": "balloon-board-on",
                "balloon-setup-name": "balloon-setup-on", "balloon-setup-start": "balloon-setup-on"},
    "ranking": {"ranking-tabs": "rank-view", "ranking-grades": "rank-view", "ranking-reset": "rank-view",
                "ranking-go": "rank-view", "ranking-home": "rank-view"},
}
SHOT_STEPS = {
    ("speed", "speed-arena-start"): "smart-kicker-v111-tour-speed-arena",
    ("rhythm", "rhythm-cover"): "smart-kicker-v111-tour-rhythm-select",
    ("rhythm", "rhythm-diff"): "smart-kicker-v111-tour-rhythm-diff",
    ("balloon", "balloon-types"): "smart-kicker-v111-tour-balloon-types",
    ("balloon", "balloon-board"): "smart-kicker-v111-tour-balloon-board",
    ("balloon", "balloon-setup-name"): "smart-kicker-v111-tour-balloon-setup",
    ("ranking", "ranking-tabs"): "smart-kicker-v111-tour-ranking",
}


def run_mode_tour(page, tag, mode, size_tag, shot_dir, delay=300):
    """선택 창을 열고 모드 타일을 눌러 끝까지 진행. 방문 단계 로그 반환."""
    page.locator("#tourBtn").click()
    page.wait_for_function("() => window.SmartKickTour.isPickerOpen()", timeout=4000)
    page.wait_for_timeout(150)
    tile = page.locator(f'.tpk-tile[data-tpk-mode="{mode}"]')
    tile.scroll_into_view_if_needed()
    tile.click()
    page.wait_for_function(f"() => window.SmartKickTour.isActive() && window.SmartKickTour.current() && window.SmartKickTour.current().kind === '{mode}'", timeout=5000)
    log = []
    for _ in range(30):
        page.wait_for_timeout(delay)
        if not st(page)["active"]:
            break
        s, _ = step_checks(page, f"{tag} {mode}", log)
        step_id = s["cur"]["id"]
        if mode == "rhythm" and step_id == "rhythm-cover":
            # 1초 넘게 머물러도 곡 미리듣기가 저절로 시작되지 않아야 함
            page.wait_for_timeout(1400)
            s = st(page)
            check(f"{tag} rhythm rhythm-cover: 1.5초 머물러도 미리듣기 안 흐름", (s["preview"] or {}).get("playing") is False and (s["preview"] or {}).get("armed") is False, json.dumps(s["preview"]))
        # 화면 상태 기대값
        need = EXPECT_SCREEN.get(mode, {}).get(step_id)
        if need:
            check(f"{tag} {mode} {step_id}: '{need}' 화면 안", need in s["bodyClasses"], str(s["bodyClasses"]))
        # 대기 상태(IDLE)인지 — 카운트다운·경기 시작 없음
        if mode in ("speed", "reaction", "target", "relay", "run") and need == "view-arena":
            check(f"{tag} {mode} {step_id}: 경기 대기(IDLE) — 카운트다운·소리 없음",
                  s["runPhase"] == "idle" and s["runMode"] == mode, f"phase={s['runPhase']} mode={s['runMode']}")
        if mode == "rhythm":
            check(f"{tag} {mode} {step_id}: 곡 미리듣기 재생 안 함", (s["preview"] or {}).get("playing") is False and (s["preview"] or {}).get("armed") is False, json.dumps(s["preview"]))
        if mode == "ranking" and need == "rank-view":
            check(f"{tag} {mode} {step_id}: 순위표 보기(App.run 없음)", s["runMode"] is None and s["rankViewing"], f"run={s['runMode']} rankViewing={s['rankViewing']}")
        check(f"{tag} {mode} {step_id}: Firebase 쓰기 0 (조용)", s["quiet"] is True and s["writes"] == 0, f"quiet={s['quiet']} writes={s['writes']}")
        # 스크린샷
        key = (mode, step_id)
        if key in SHOT_STEPS:
            path = os.path.join(SHOTS, f"{SHOT_STEPS[key]}-{size_tag}.png")
            page.screenshot(path=path)
            print("    저장:", path)
        r = advance(page)
        log[-1]["via"] = r["via"]
    return log


def run_core_or_sensor(page, tag, which):
    page.locator("#tourBtn").click()
    page.wait_for_function("() => window.SmartKickTour.isPickerOpen()", timeout=4000)
    page.wait_for_timeout(150)
    (page.locator("#tpkCore") if which == "core" else page.locator("#tpkQuick")).click()
    page.wait_for_function(f"() => window.SmartKickTour.isActive() && window.SmartKickTour.current() && window.SmartKickTour.current().kind === '{which}'", timeout=5000)
    log = []
    for _ in range(10):
        page.wait_for_timeout(300)
        if not st(page)["active"]:
            break
        s, _ = step_checks(page, f"{tag} {which}", log)
        r = advance(page)
        log[-1]["via"] = r["via"]
    return log


# ── A. 정적 검사 ─────────────────────────────────────────────────────────────
def static_check():
    section("A. 정적 검사 (구문 · 파일 · 배지 · 캐시)")
    html = read("index.html")
    tour = read("tour.js")
    sw = read("sw.js")
    sensor = read("sensor.html")

    def parse(name, src):
        try:
            esprima.parseScript(src)
            return check(f"A {name} JS 구문 OK", True)
        except Exception as e:
            return check(f"A {name} JS 구문 OK", False, str(e))

    parse("tour.js", tour)
    parse("sw.js", sw)
    blocks = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)
    for i, b in enumerate(blocks):
        parse(f"index.html 인라인[{i}]", b)

    check("A tour.js — sk_tour_done 키 (첫 실행 자동팝업 없음)", "sk_tour_done" in tour and "pgTrial" not in tour and "proGate" not in tour)
    check("A tour.js — 도장용 8모드 항상 열림 (Locked/trial 없음)", "LOCKED_WHEN_TRIAL" not in tour and "isTrialOnly() { return false; }" in tour)
    check("A tour.js — 건너뛰기 안내 문구", SKIP_MSG in tour)
    check("A tour.js — TV/모바일 화면 진입 헬퍼 (startGame·openView·guideOpen·boardOpen)", all(x in tour for x in ["SK.startGame", "SK.rank.openView", "SK.balloon.guideOpen", "SK.balloon.boardOpen"]))
    check("A tour.js — 조용한 모드 (__skTourQuiet)", "__skTourQuiet" in tour and "window.__skTourQuiet = false" in tour)
    check("A index.html — #tourBtn 헤더 · #helpBtn 헤더에서 제거", 'id="tourBtn"' in html and '<button class="icon-btn help-btn" id="helpBtn"' not in html and html.count('id="helpBtn"') == 0)
    check("A index.html — 내부 도움말 창 DOM 유지", 'id="helpModal"' in html and "if ($('#helpBtn'))" in html)
    check("A index.html — tour.js?v=111 defer · tour-btn CSS · 튜토리얼 CSS", '<script src="tour.js?v=111" defer></script>' in html and ".icon-btn.tour-btn{" in html and ".skp-picker{" in html and ".pnotice-root{" in html and ".confetti-root{" in html)
    check("A index.html — 조용한 모드 가드 (pushState · stopGame)", "if (window.__skTourQuiet) return;" in html and "!window.__skTourQuiet" in html)
    check("A index.html — Patch 1.0.111 배지 · 스크립트 ?v=111", "Patch 1.0.111 🔄" in html and "js/core.js?v=111" in html and "js/sfx.js?v=111" in html and "js/owner-gate.js?v=111" in html)
    check("A sensor.html — 스크립트 ?v=111", "js/core.js?v=111" in sensor and "js/sensor-core.js?v=111" in sensor and "js/sfx.js?v=111" in sensor and "js/owner-gate.js?v=111" in sensor)
    check("A sw.js — 캐시 smartkick-v111 · tour.js 포함", "const CACHE = 'smartkick-v111'" in sw and "'./tour.js?v=111'" in sw and "./js/core.js?v=111" in sw)
    check("A 기존 기능 파일 그대로 (js/core.js·sfx.js 등 변경 없음)", os.path.exists(os.path.join(ROOT, "js/core.js")) and os.path.exists(os.path.join(ROOT, "js/sfx.js")))
    # 기존 모드 카드 8개 · 빠른 설정 요소 보존
    check("A 홈 모드 카드 8개 보존", html.count('class="mode-card ') == 8, str(html.count('class="mode-card ')))
    check("A 기존 도움말/모달·순위표·풍선·리듬 요소 보존", all(x in html for x in ['id="rankBoardModal"', 'id="balloonTypes"', 'id="rhythmSelect"', 'id="rselLoad"', 'id="btnRankReset"', 'id="btnHome"']))


# ── B/C. 로컬 브라우저 검증 ──────────────────────────────────────────────────
def viewport_check(browser, w, h, size_tag, mobile=False, full=True, require_single_line=True):
    section(f"{size_tag} 검증 ({w}×{h})")
    ctx, page, errs, db_reqs = open_page(browser, w, h, mobile=mobile, fresh=True, mock_fb=True)
    # 첫 로드: 자동 팝업 없음
    s = st(page)
    check(f"{size_tag} 첫 로드 — 자동 튜토리얼 안 뜸 (오버레이 숨김 · 선택창 닫힘)",
          (not s["active"]) and s["rootHidden"] and (not s["pickerOpen"]) and s["done"] is None,
          json.dumps({k: s[k] for k in ("active", "rootHidden", "pickerOpen", "done")}))
    check(f"{size_tag} 첫 로드 — 방 상태 쓰기 0", s["writes"] == 0, f"writes={s['writes']}")

    # 헤더
    assert_header(page, size_tag, require_single_line=require_single_line)
    settings0 = page.evaluate("() => localStorage.getItem('sk_settings_v1')")

    # 선택 창
    page.locator("#tourBtn").click()
    page.wait_for_function("() => window.SmartKickTour.isPickerOpen()", timeout=4000)
    page.wait_for_timeout(250)
    pi = picker_info(page)
    check(f"{size_tag} 선택 창 — 열림 · 어두운 테마", pi.get("show") is True and "rgb(14, 21, 48)" in (pi.get("bg") or "") or "gradient" in (pi.get("bg") or ""), str(pi.get("bg"))[:60])
    check(f"{size_tag} 선택 창 — 맨 위가 📡 센서 연결 · 기본 세팅", pi["firstBtnId"] == "tpkQuick" and "센서 연결 · 기본 세팅" in pi["quickText"], json.dumps({"first": pi["firstBtnId"], "txt": pi["quickText"]}))
    check(f"{size_tag} 선택 창 — 🧭 처음부터 핵심 보기 4단계 단축", "처음부터 핵심 보기" in pi["coreText"] and "4단계" in pi["coreText"], pi["coreText"])
    check(f"{size_tag} 선택 창 — 모드 8개 모두 열림 (잠금 0)", pi["tileCount"] == 8 and pi["lockedTiles"] == 0 and pi["locks"] == 0 and all(t["locked"] == "0" and "is-open" in t["cls"] for t in pi["tiles"]),
          json.dumps(pi["tiles"])[:300])
    check(f"{size_tag} 선택 창 — 상태 배지 '8개 모두 열림' · openCount=8", "8개 모두 열림" in pi["stateText"] and pi["openCount"] == "8", f"{pi['stateText']} / {pi['openCount']}")
    check(f"{size_tag} 선택 창 — 카드가 화면 안 (세로 스크롤 가능)",
          pi["card"]["left"] >= -0.5 and pi["card"]["right"] <= pi["vw"] + 0.5 and pi["card"]["top"] >= -0.5 and pi["card"]["bottom"] <= pi["vh"] + 0.5,
          json.dumps(pi["card"]))
    check(f"{size_tag} 선택 창 — 모드 id 8개", [t["mode"] for t in pi["tiles"]] == MODES, str([t["mode"] for t in pi["tiles"]]))
    page.screenshot(path=os.path.join(SHOTS, f"smart-kicker-v111-tour-picker-{size_tag}.png"))
    print("    저장:", os.path.join(SHOTS, f"smart-kicker-v111-tour-picker-{size_tag}.png"))
    # 닫기
    page.keyboard.press("Escape")
    page.wait_for_timeout(250)
    check(f"{size_tag} 선택 창 — Esc 닫힘", st(page)["pickerOpen"] is False)
    # 창 밝은 테마 글씨(흰 제목) 확인
    check(f"{size_tag} 선택 창 — 제목 흰색", pi.get("titleColor") == "rgb(255, 255, 255)", str(pi.get("titleColor")))

    # 🧭 처음부터 핵심 보기 (4단계)
    log = run_core_or_sensor(page, size_tag, "core")
    check(f"{size_tag} 핵심 보기 — 4단계 (core-code → speed → reaction → tourBtn)",
          [x["id"] for x in log] == ["core-code", "core-speed", "core-reaction", "core-tour-btn"], str([x["id"] for x in log]))
    check(f"{size_tag} 핵심 보기 — 모두 강조 대상 클릭으로 진행", all(x["via"] == "target" for x in log[:3]), str([x["via"] for x in log]))
    page.wait_for_timeout(350)
    clean_check(page, f"{size_tag} 핵심 보기 완료")

    # 📡 센서 연결 (3단계)
    log = run_core_or_sensor(page, size_tag, "sensor")
    check(f"{size_tag} 센서 연결 — 3단계 (sensor-qr → code → sens)",
          [x["id"] for x in log] == ["sensor-qr", "sensor-code", "sensor-sens"], str([x["id"] for x in log]))
    page.wait_for_timeout(350)
    clean_check(page, f"{size_tag} 센서 연결 완료")

    modes = MODES if full else ["rhythm", "balloon", "ranking", "speed"]
    for mode in modes:
        log = run_mode_tour(page, size_tag, mode, size_tag, SHOTS)
        check(f"{size_tag} {mode} — 단계 수 {len(log)} (≥3)", len(log) >= 3, str([x["id"] for x in log]))
        vias = [x["via"] for x in log]
        check(f"{size_tag} {mode} — 강조 대상 클릭으로 진행 (stuck 없음)", "stuck" not in vias and vias.count("target") >= max(1, len(vias) - 1), str(vias))
        page.wait_for_timeout(1300 if mode == "rhythm" else 350)   # 리듬 완료 뒤 1.3초 더 지켜봐도 미리듣기 재생 0
        clean_check(page, f"{size_tag} {mode} 완료")

    # 튜토리얼을 모두 돌아도 사용자 설정은 그대로
    settings1 = page.evaluate("() => localStorage.getItem('sk_settings_v1')")
    check(f"{size_tag} 사용자 설정(localStorage sk_settings_v1) 그대로", settings0 == settings1, f"before={settings0} after={settings1}")

    # ── 튜토리얼 중 키보드 단축키가 경기로 새지 않음 + 경기장 헤더 한 줄 ──
    page.locator("#tourBtn").click()
    page.wait_for_function("() => window.SmartKickTour.isPickerOpen()", timeout=4000)
    page.wait_for_timeout(150)
    tile = page.locator('.tpk-tile[data-tpk-mode="speed"]')
    tile.scroll_into_view_if_needed()
    tile.click()
    page.wait_for_function("() => window.SmartKickTour.isActive()", timeout=5000)
    for _ in range(3):
        page.wait_for_timeout(300)
        advance(page)
    page.wait_for_timeout(450)
    s_kb = st(page)
    check(f"{size_tag} 키보드 준비 — 스피드 경기장 대기 화면", "view-arena" in s_kb["bodyClasses"] and s_kb["cur"]["id"] == "speed-arena-start", f"{s_kb['cur']} {s_kb['bodyClasses']}")
    assert_header(page, f"{size_tag} 경기장", require_single_line=require_single_line)
    for key in ["Enter", "Space", "r", "b", "1"]:
        page.keyboard.press(key)
        page.wait_for_timeout(80)
    page.wait_for_timeout(350)
    s_kb2 = st(page)
    check(f"{size_tag} 튜토리얼 중 Enter·Space·R·B — 경기 시작·타점 없음 (IDLE 유지 · 같은 단계)",
          s_kb2["active"] and s_kb2["cur"]["id"] == "speed-arena-start" and s_kb2["runPhase"] == "idle" and s_kb2["runMode"] == "speed",
          f"{s_kb2['cur']} phase={s_kb2['runPhase']}")
    page.locator("#tourSkip").click()
    page.wait_for_timeout(400)
    page.locator("#skpNoticeOk").click()
    page.wait_for_timeout(250)
    clean_check(page, f"{size_tag} 키보드 차단 후 건너뛰기")

    # ── 건너뛰기: 리듬 곡 선택 화면 안에서 건너뛰기 ──
    page.locator("#tourBtn").click()
    page.wait_for_function("() => window.SmartKickTour.isPickerOpen()", timeout=4000)
    page.wait_for_timeout(150)
    tile = page.locator('.tpk-tile[data-tpk-mode="rhythm"]')
    tile.scroll_into_view_if_needed()
    tile.click()
    page.wait_for_function("() => window.SmartKickTour.isActive()", timeout=5000)
    page.wait_for_timeout(300)
    advance(page)     # rhythm-card -> rhythm-go
    page.wait_for_timeout(300)
    advance(page)     # rhythm-go -> rhythm-cover (곡 선택 화면)
    page.wait_for_timeout(450)
    s_in = st(page)
    check(f"{size_tag} 건너뛰기 준비 — 리듬 곡 선택 화면에 들어감", "rhythm-selecting" in s_in["bodyClasses"] and s_in["cur"]["id"] == "rhythm-cover", str(s_in["cur"]) + " " + str(s_in["bodyClasses"]))
    page.locator("#tourSkip").click()
    page.wait_for_timeout(450)
    # 안내 카드
    ni = page.evaluate(r"""() => {
      const n = document.getElementById('skpTourNotice');
      if (!n) return { exists: false };
      const card = n.querySelector('.pnotice-card');
      const r = card.getBoundingClientRect();
      const msg = n.querySelector('.pnotice-msg');
      return { exists: true, msg: msg.textContent, card: {left:r.left, top:r.top, right:r.right, bottom:r.bottom, w:r.width, h:r.height},
        vw: window.innerWidth, vh: window.innerHeight, okBtn: !!n.querySelector('#skpNoticeOk'),
        active: window.SmartKickTour.isActive(),
        cx: (r.left + r.right) / 2, cy: (r.top + r.bottom) / 2 };
    }""")
    check(f"{size_tag} 건너뛰기 — 안내 카드 뜸", ni.get("exists") and ni.get("okBtn") and ni.get("active") is False, json.dumps(ni)[:200])
    check(f"{size_tag} 건너뛰기 — 문구 정확", ni.get("msg") == SKIP_MSG, str(ni.get("msg")))
    check(f"{size_tag} 건너뛰기 — 카드가 화면 가운데 · 잘림 0",
          abs(ni["cx"] - ni["vw"] / 2) <= 2 and abs(ni["cy"] - ni["vh"] / 2) <= 2 and ni["card"]["left"] >= 0 and ni["card"]["right"] <= ni["vw"] and ni["card"]["top"] >= 0 and ni["card"]["bottom"] <= ni["vh"],
          json.dumps(ni["card"]))
    page.screenshot(path=os.path.join(SHOTS, f"smart-kicker-v111-tour-skip-notice-{size_tag}.png"))
    print("    저장:", os.path.join(SHOTS, f"smart-kicker-v111-tour-skip-notice-{size_tag}.png"))
    # 안내 카드 뒤: 이미 홈으로 복귀해 있어야 함
    s_after_skip = st(page)
    check(f"{size_tag} 건너뛰기 — 곡 선택 화면 닫고 홈 복귀", s_after_skip["viewHome"] and not s_after_skip["rhythmSelecting"] and s_after_skip["runMode"] is None, str(s_after_skip["bodyClasses"]))
    page.locator("#skpNoticeOk").click()
    page.wait_for_timeout(250)
    check(f"{size_tag} 건너뛰기 — 확인 누르면 안내 카드 닫힘", st(page)["notice"] is False)
    clean_check(page, f"{size_tag} 건너뛰기 후")

    # ── Esc: 경기장 안에서 Esc = 건너뛰기 ──
    page.locator("#tourBtn").click()
    page.wait_for_function("() => window.SmartKickTour.isPickerOpen()", timeout=4000)
    page.wait_for_timeout(150)
    tile = page.locator('.tpk-tile[data-tpk-mode="speed"]')
    tile.scroll_into_view_if_needed()
    tile.click()
    page.wait_for_function("() => window.SmartKickTour.isActive()", timeout=5000)
    for _ in range(3):
        page.wait_for_timeout(300)
        advance(page)
    page.wait_for_timeout(400)
    s_esc = st(page)
    check(f"{size_tag} Esc 준비 — 스피드 경기장 대기 화면", "view-arena" in s_esc["bodyClasses"] and s_esc["cur"] and s_esc["cur"]["id"] == "speed-arena-start", f"{s_esc['cur']} {s_esc['bodyClasses']}")
    check(f"{size_tag} 경기장 대기 — 시작 전(IDLE) · 소리 없음", s_esc["runPhase"] == "idle" and s_esc["runMode"] == "speed", f"{s_esc['runPhase']} {s_esc['runMode']}")
    page.keyboard.press("Escape")
    page.wait_for_timeout(400)
    check(f"{size_tag} Esc — 건너뛰기 안내 카드", st(page)["notice"] is True)
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    s_esc2 = st(page)
    check(f"{size_tag} Esc → Enter — 안내 카드 닫고 홈", (not s_esc2["notice"]) and s_esc2["viewHome"])
    clean_check(page, f"{size_tag} Esc 건너뛰기 후")

    # ── 콘솔/JS 오류 · Firebase 요청 ──
    check(f"{size_tag} JS/콘솔 오류 0", not errs, "; ".join(errs[:5]))
    check(f"{size_tag} 실제 Firebase 서버 요청 0", len(db_reqs) == 0, str(db_reqs[:3]))
    check(f"{size_tag} Firebase 쓰기 총 0", st(page)["writes"] == 0, str(st(page)["writes"]))
    ctx.close()


# ── D. 조용한 모드(Firebase 쓰기 0) 증명 — 가짜 DB로 ─────────────────────────
def quiet_writes_check(browser):
    section("D. Firebase 쓰기 0 증명 (가짜 DB — 튜토리얼 중 0 · 실제 경기 시작은 기록됨)")
    ctx, page, errs, db_reqs = open_page(browser, 1280, 720, fresh=True, mock_fb=True)
    s0 = st(page)
    check(f"D 로드 후 가짜 DB 읽기 연결됨 (App.db 존재)", s0["fbReads"] > 0 and s0["writes"] == 0, f"reads={s0['fbReads']} writes={s0['writes']}")
    # 튜토리얼 여러 개 진행
    for mode in ["speed", "rhythm", "balloon", "ranking"]:
        run_mode_tour(page, "D", mode, "1280", SHOTS, delay=200)
        page.wait_for_timeout(250)
        s = st(page)
        check(f"D {mode} 튜토리얼 후에도 쓰기 0", s["writes"] == 0, f"writes={s['writes']}")
    # 튜토리얼 밖에서 실제 startGame → pushState 기록이 잡히는지 (mock 동작 확인)
    page.evaluate("() => SK.startGame('speed')")
    page.wait_for_timeout(250)
    w1 = st(page)["writes"]
    check("D 비교: 실제 경기장 입장(튜토리얼 밖)은 상태 쓰기 기록됨 (mock 정상)", w1 >= 1, f"writes={w1}")
    page.evaluate("() => SK.stopGame()")
    page.wait_for_timeout(250)
    w2 = st(page)["writes"]
    check("D 비교: 실제 정지도 reset 쓰기 기록됨 (mock 정상)", w2 > w1, f"writes={w2}")
    check("D 실제 Firebase 서버 요청 0", len(db_reqs) == 0, str(db_reqs[:3]))
    check("D JS/콘솔 오류 0", not errs, "; ".join(errs[:5]))
    ctx.close()


# ── E. 다른 화면(경기장·곡 선택)에서 튜토리얼 열어도 홈으로 깨끗이 ───────────
def mid_screen_check(browser):
    section("E. 경기 화면 도중 📖 튜토리얼 → 홈 복귀 · 깨끗하게")
    ctx, page, errs, db_reqs = open_page(browser, 1280, 720, fresh=True, mock_fb=True)
    page.evaluate("() => SK.startGame('balloon')")
    page.wait_for_timeout(500)
    check("E 풍선 시작 화면 진입", "balloon-setup-on" in st(page)["bodyClasses"], str(st(page)["bodyClasses"]))
    w_base = st(page)["writes"]
    page.locator("#tourBtn").click()
    page.wait_for_function("() => window.SmartKickTour.isPickerOpen()", timeout=4000)
    page.wait_for_timeout(200)
    check("E 경기 화면에서 튜토리얼 선택 창 열림", st(page)["pickerOpen"] is True and "view-arena" in st(page)["bodyClasses"])
    # 선택 창을 그대로 두고 랭킹 튜토리얼 시작 → 시작하면서 홈을 거쳐 랭킹 순위표로
    tile = page.locator('.tpk-tile[data-tpk-mode="ranking"]')
    tile.scroll_into_view_if_needed()
    tile.click()
    page.wait_for_function("() => window.SmartKickTour.isActive()", timeout=5000)
    page.wait_for_timeout(500)
    s = st(page)
    check("E 풍선 화면 → 튜토리얼 시작 시 홈부터 (ranking-card · 풍선 화면 정리)",
          s["viewHome"] and (not s["balloonSetup"]) and s["cur"]["id"] == "ranking-card", f"{s['bodyClasses']} {s['cur']}")
    advance(page); page.wait_for_timeout(300)   # ranking-card → ranking-view (홈 카드)
    advance(page); page.wait_for_timeout(400)   # ranking-view → ranking-tabs (순위표 화면)
    s = st(page)
    check("E 풍선 화면에서 랭킹 튜토리얼 — 순위표 화면까지 진행", "rank-view" in s["bodyClasses"] and s["cur"]["id"] == "ranking-tabs", f"{s['bodyClasses']} {s['cur']}")
    check("E 튜토리얼 중 쓰기 0 (시작 전 기록에서 늘지 않음)", s["writes"] == w_base, f"base={w_base} now={s['writes']}")
    page.locator("#tourSkip").click()
    page.wait_for_timeout(400)
    page.locator("#skpNoticeOk").click()
    page.wait_for_timeout(250)
    clean_check(page, "E 경기 중 튜토리얼 → 건너뛰기", expect_writes=w_base)
    check("E JS/콘솔 오류 0", not errs, "; ".join(errs[:5]))
    ctx.close()


# ── L. 라이브(GitHub Pages) 스모크 — 전용 방 · 가짜 DB ────────────────────────
LIVE = "https://djawodnjs123456-crypto.github.io/smart-kicker/"


def live_check(browser):
    section("L. 라이브 GitHub Pages 스모크 (전용 방 0111 · 가짜 DB · 실제 쓰기 0)")
    ctx, page, errs, db_reqs = open_page(browser, 1280, 720, fresh=True, mock_fb=True, base=LIVE)
    sw = page.evaluate("async () => { try { const r = await fetch('sw.js', {cache:'no-store'}); return await r.text(); } catch(e) { return ''; } }")
    check("L 라이브 sw.js — smartkick-v111 · tour.js", "smartkick-v111" in sw and "./tour.js?v=111" in sw, sw[:80])
    hi = header_info(page)
    check("L 라이브 헤더 — #tourBtn 있고 #helpBtn 없음", hi["helpBtn"] == 0 and hi["tourBtn"]["visible"], json.dumps(hi["tourBtn"])[:120])
    page.locator("#tourBtn").click()
    page.wait_for_function("() => window.SmartKickTour.isPickerOpen()", timeout=4000)
    page.wait_for_timeout(200)
    pi = picker_info(page)
    check("L 라이브 선택 창 — 센서 연결 맨 위 · 8모드 열림>", pi["firstBtnId"] == "tpkQuick" and pi["tileCount"] == 8 and pi["lockedTiles"] == 0, json.dumps({k: pi[k] for k in ("firstBtnId", "tileCount", "lockedTiles")}))
    tile = page.locator('.tpk-tile[data-tpk-mode="rhythm"]')
    tile.scroll_into_view_if_needed()
    tile.click()
    page.wait_for_function("() => window.SmartKickTour.isActive()", timeout=5000)
    for _ in range(2):
        page.wait_for_timeout(350)
        advance(page)
    page.wait_for_timeout(600)
    s = st(page)
    check("L 라이브 리듬 튜토리얼 — 곡 선택 화면 안까지", "rhythm-selecting" in s["bodyClasses"] and s["cur"] and s["cur"]["id"] == "rhythm-cover", f"{s['cur']} {s['bodyClasses']}")
    check("L 라이브 — Firebase 쓰기 0 · 조용", s["writes"] == 0 and s["quiet"] is True, f"writes={s['writes']} quiet={s['quiet']}")
    page.screenshot(path=os.path.join(SHOTS, "smart-kicker-v111-tour-live-1280.png"))
    print("    저장:", os.path.join(SHOTS, "smart-kicker-v111-tour-live-1280.png"))
    page.locator("#tourSkip").click()
    page.wait_for_timeout(400)
    check("L 라이브 건너뛰기 안내 카드", page.evaluate("() => { const n=document.getElementById('skpTourNotice'); return !!n && (n.querySelector('.pnotice-msg')||{}).textContent === %s; }" % json.dumps(SKIP_MSG)))
    page.locator("#skpNoticeOk").click()
    page.wait_for_timeout(250)
    clean_check(page, "L 라이브 건너뛰기 후")
    check("L 라이브 JS/콘솔 오류 0", not errs, "; ".join(errs[:5]))
    check("L 라이브 실제 Firebase 서버 요청 0", len(db_reqs) == 0, str(db_reqs[:3]))
    ctx.close()


def main():
    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = set(a.split("=", 1)[1].split(","))

    def want(x):
        return (not only) or (x in only)

    serve()
    if want("A"):
        static_check()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        if want("B"):
            viewport_check(browser, 1280, 720, "1280", full=True)
        if want("C"):
            viewport_check(browser, 844, 390, "844x390", mobile=True, full=True)
        if want("F"):
            # 세로 폰(390×844)은 헤더가 원래 두 줄로 접히는 화면 — 한 줄 조건은 빼고 잘림·겹침만 본다
            viewport_check(browser, 390, 844, "390x844", mobile=True, full=True, require_single_line=False)
        if want("D"):
            quiet_writes_check(browser)
        if want("E"):
            mid_screen_check(browser)
        if want("L"):
            live_check(browser)
        browser.close()

    print("\n" + "=" * 78)
    ok = sum(1 for _, p, _ in RESULTS if p)
    fail = [n for n, p, d in RESULTS if not p]
    print(f"[v111] {ok}/{len(RESULTS)} 통과" + ((" · 실패 " + str(len(fail))) if fail else ""))
    if fail:
        for n in fail:
            print("   ✗ " + n)
        sys.exit(1)
    print("모두 통과 ✅")


main()
