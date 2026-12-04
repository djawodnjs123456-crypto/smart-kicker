#!/usr/bin/env python3
"""SMART KICKER v38 검증
------------------------------------------------
1) 인라인 스크립트 문법 검사 (esprima)
2) 1280x720 랭킹 결과창 (홍·청 2인):
   - 모달·코너·등수 박스·3줄 칸이 화면 오른쪽 밖으로 넘치지 않음 (잘림 0)
   - 왼쪽 학년(시안) / 오른쪽 전체(골드) 색이 실제로 다름
   - 위 등수 박스와 중복되는 '3등 / 4명' 소제목이 사라짐
   - 글씨 크기·굵기 확대 확인 (빔프로젝터 가독성)
3) 모바일 412x900 에서도 오른쪽 잘림 없음
4) JS 오류 0건 + downloads/smart-kicker-v38-spot-2p.png 캡처

실행: python3 tests/verify-v38.py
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
PORT = 8832
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9972"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT = os.path.join(SHOTS, "smart-kicker-v38-spot-2p.png")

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


# ---- 결과창에 뿌릴 랭킹 기록 (1학년 4명 + 다른 학년 2명) -------------------
SEED = [
    ("김민준", 20, "1학년", "red"),
    ("이서준", 18, "1학년", "blue"),
    ("엄재원", 15, "1학년", "red"),      # 홍코너 = 1학년 3등 / 전체 4등
    ("정우진", 12, "1학년", "blue"),      # 청코너 = 1학년 4등 / 전체 5등
    ("강하늘", 16, "2학년", "red"),
    ("오세훈", 11, "3학년", "blue"),
]

GEOM_JS = """() => {
  var out = { vw: window.innerWidth, vh: window.innerHeight, over: [] };
  function probe(sel) {
    return [...document.querySelectorAll(sel)].map(function (el) {
      var r = el.getBoundingClientRect();
      return { sel: sel, left: +r.left.toFixed(1), right: +r.right.toFixed(1), w: +r.width.toFixed(1) };
    });
  }
  ['#rankBoardModal .rank-board-card', '#rbdPlayers', '.rbd-player', '.rbd-hero', '.rbd-spotcol', '.rbd-spot', '.rbd-bandtitle'].forEach(function (s) {
    probe(s).forEach(function (p) { if (p.right > out.vw + 0.5 || p.left < -0.5) out.over.push(p); });
  });
  var box = document.querySelector('#rbdPlayers');
  out.scrollW = box ? box.scrollWidth : -1;
  out.clientW = box ? box.clientWidth : -1;
  out.docScrollW = document.documentElement.scrollWidth;
  return out;
}"""

STYLE_JS = """() => {
  function cs(el, prop) { return getComputedStyle(el).getPropertyValue(prop); }
  function px(el, prop) { return parseFloat(cs(el, prop)) || 0; }
  var gradeHero = document.querySelector('.rbd-hero.grade');
  var allHero = document.querySelector('.rbd-hero.all');
  var gradeCol = document.querySelector('.rbd-spotcol.grade');
  var allCol = document.querySelector('.rbd-spotcol.all');
  var out = {
    gradeHeroBg: gradeHero ? cs(gradeHero, 'background-image') : '',
    allHeroBg: allHero ? cs(allHero, 'background-image') : '',
    gradeHeroBorder: gradeHero ? cs(gradeHero, 'border-top-color') : '',
    allHeroBorder: allHero ? cs(allHero, 'border-top-color') : '',
    gradeColBg: gradeCol ? cs(gradeCol, 'background-image') : '',
    allColBg: allCol ? cs(allCol, 'background-image') : '',
    gradeColBorder: gradeCol ? cs(gradeCol, 'border-top-color') : '',
    allColBorder: allCol ? cs(allCol, 'border-top-color') : '',
    gradePill: gradeCol ? Math.round(px(gradeCol.querySelector('.rbd-scope'), 'font-size')) : 0,
    heroLabel: gradeHero ? Math.round(px(gradeHero.querySelector('em'), 'font-size')) : 0,
    heroRank: gradeHero ? Math.round(px(gradeHero.querySelector('b'), 'font-size')) : 0,
    pname: Math.round(px(document.querySelector('.rbd-pname'), 'font-size')),
    spotName: Math.round(px(document.querySelector('.rbd-spot:not(.me) .sp-name'), 'font-size')),
    spotRank: Math.round(px(document.querySelector('.rbd-spot:not(.me) .sp-rank'), 'font-size')),
    meName: Math.round(px(document.querySelector('.rbd-spot.me .sp-name'), 'font-size')),
    meRank: Math.round(px(document.querySelector('.rbd-spot.me .sp-rank'), 'font-size')),
    emptyFont: (function () {
      var e = document.querySelector('.rbd-spot.empty');
      return e ? Math.round(px(e, 'font-size')) : 0;
    })(),
    spotWeight: document.querySelector('.rbd-spot:not(.me) .sp-name') ? cs(document.querySelector('.rbd-spot:not(.me) .sp-name'), 'font-weight') : '',
    titles: [...document.querySelectorAll('.rbd-bandtitle')].map(function (t) { return t.textContent.replace(/\\s+/g, ' ').trim(); }),
    modalTop: Math.round(document.querySelector('.rank-board-card').getBoundingClientRect().top),
    modalBottom: Math.round(document.querySelector('.rank-board-card').getBoundingClientRect().bottom),
    modalH: Math.round(document.querySelector('.rank-board-card').getBoundingClientRect().height),
  };
  return out;
}"""


def syntax_check():
    section("1. 인라인 스크립트 문법 검사 (esprima)")
    try:
        import esprima
    except ImportError:
        check("esprima 사용 가능", False, "pip install esprima")
        return
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    ok = True
    for i, b in enumerate(blocks):
        try:
            esprima.parseScript(b)
        except Exception as e:
            ok = False
            print(f"   script[{i}] 문법 오류: {e}")
    check(f"index.html 인라인 스크립트 {len(blocks)}개 문법 통과", ok)
    sh = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    try:
        esprima.parseScript(sh)
        check("sw.js 문법 통과", True)
    except Exception as e:
        check("sw.js 문법 통과", False, str(e))


def seed_page(page):
    page.evaluate("""(rows) => {
      SK.rank.clear('all');
      var saved = [];
      rows.forEach(function (r) {
        var res = SK.rank.save(r[0], r[1], 10, r[3], r[2]);
        saved.push({ team: r[3], id: res.id, name: res.entry.name, grade: res.entry.grade, hits: r[1] });
      });
      window.__saved = saved;
      return saved.length;
    }""", SEED)


def open_board(page):
    page.evaluate("""() => {
      var saved = window.__saved.filter(function (s) { return s.name === '엄재원' || s.name === '정우진'; });
      SK.App.run = { duration: 10, rankSaved: saved, phase: 'idle', mode: 'speed', rankOn: true };
      SK.rank.openInstant(saved);
      return true;
    }""")


def main():
    srv = serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])

        # ---------------------------------------------------------- 2) 1280x720
        section("2. 1280x720 — 홍·청 2인 결과창")
        ctx = browser.new_context(viewport={"width": 1280, "height": 720}, reduced_motion="reduce")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)

        page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        page.wait_for_function("() => window.SK && SK.App", timeout=15000)
        page.wait_for_timeout(900)
        seed_page(page)
        open_board(page)
        page.wait_for_selector("#rankBoardModal.show .rbd-hero.grade", timeout=8000)
        page.wait_for_timeout(1200)          # 룰렛 정지 + 폭죽 정리

        geo = page.evaluate(GEOM_JS)
        check("모달·코너·칸이 화면 밖으로 넘치지 않음 (잘림 0)", not geo["over"], json.dumps(geo["over"][:6], ensure_ascii=False))
        check("결과창 가로 스크롤 없음", geo["scrollW"] <= geo["clientW"] + 1, f"scrollW={geo['scrollW']} clientW={geo['clientW']}")
        check("페이지 가로 스크롤 없음", geo["docScrollW"] <= geo["vw"], f"docScrollW={geo['docScrollW']} vw={geo['vw']}")

        st = page.evaluate(STYLE_JS)
        print("   · 글씨 크기(px): " + json.dumps({k: st[k] for k in ("heroLabel", "heroRank", "pname", "spotName", "spotRank", "meName", "meRank", "gradePill", "emptyFont")}, ensure_ascii=False))
        print("   · 칸 제목: " + json.dumps(st["titles"], ensure_ascii=False))

        check("학년(시안) vs 전체(골드) 등수 박스 색이 다름",
              st["gradeHeroBorder"] != st["allHeroBorder"] and st["gradeHeroBg"] != st["allHeroBg"],
              f"{st['gradeHeroBorder']} / {st['allHeroBorder']}")
        check("학년 vs 전체 3줄 칸 색이 다름",
              st["gradeColBorder"] != st["allColBorder"] and st["gradeColBg"] != st["allColBg"],
              f"{st['gradeColBorder']} / {st['allColBorder']}")
        check("중복 소제목('3등 / 4명') 제거됨", all("등 /" not in t and "/" not in t for t in st["titles"]), json.dumps(st["titles"], ensure_ascii=False))
        check("위 등수 박스 라벨 크기 ≥ 17px", st["heroLabel"] >= 17, f"{st['heroLabel']}px")
        check("등수 숫자 ≥ 40px", st["heroRank"] >= 40, f"{st['heroRank']}px")
        check("이름 ≥ 28px", st["pname"] >= 28, f"{st['pname']}px")
        check("위·아래 줄 이름  22px", st["spotName"] >= 22, f"{st['spotName']}px")
        check("위·아래 줄 등수 ≥ 20px", st["spotRank"] >= 20, f"{st['spotRank']}px")
        check("내 줄 이름 ≥ 30px", st["meName"] >= 30, f"{st['meName']}px")
        check("내 줄 등수 ≥ 32px", st["meRank"] >= 32, f"{st['meRank']}px")
        check("글씨 굵기 900", st["spotWeight"] in ("900", "bold"), st["spotWeight"])
        check("결과창이 화면 높이 안에 들어옴", st["modalTop"] >= 0 and st["modalBottom"] <= 720, f"top={st['modalTop']} bottom={st['modalBottom']} h={st['modalH']}")

        page.screenshot(path=SHOT)
        print(f"   · 캡처: {SHOT}")

        check("JS 오류 0건", not errors, "; ".join(errors[:3]))

        # ---------------------------------------------------------- 2-b) 1920x1080 + 1등 연출
        section("2-b) 1920x1080 — 1등(왕관·금빛) + 싱글 결과창")
        hctx = browser.new_context(viewport={"width": 1920, "height": 1080}, reduced_motion="reduce")
        hp = hctx.new_page()
        herr = []
        hp.on("pageerror", lambda e: herr.append(str(e)))
        hp.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        hp.wait_for_function("() => window.SK && SK.App", timeout=15000)
        hp.wait_for_timeout(900)
        hp.evaluate("""() => {
          SK.rank.clear('all');
          var rows = [['엄재원', 24, '1학년', 'red'], ['이서준', 18, '1학년', 'blue'],
                      ['강하늘', 16, '2학년', 'red'], ['정우진', 12, '1학년', 'blue'],
                      ['오세훈', 11, '3학년', 'blue'], ['김민준', 9, '1학년', 'red']];
          var saved = rows.map(function (r) {
            var x = SK.rank.save(r[0], r[1], 10, r[3], r[2]);
            return { team: r[3], id: x.id, name: x.entry.name, grade: x.entry.grade, hits: r[1] };
          });
          window.__saved = saved;
        }""")
        hp.evaluate("""() => {
          var s = window.__saved.filter(function (x) { return x.name === '엄재원' || x.name === '이서준'; });
          SK.App.run = { duration: 10, rankSaved: s };
          SK.rank.openInstant(s);
        }""")
        hp.wait_for_selector("#rankBoardModal.show .rbd-hero.top", timeout=8000)
        hp.wait_for_timeout(1200)
        hgeo = hp.evaluate(GEOM_JS)
        check("1080p: 넘침 0", not hgeo["over"], json.dumps(hgeo["over"][:4], ensure_ascii=False))
        check("1080p: 1등 왕관/금빛(top) 표시", hp.evaluate("() => document.querySelectorAll('.rbd-hero.top').length") >= 1)
        hp.screenshot(path=os.path.join(SHOTS, "smart-kicker-v38-spot-1080p.png"))

        # 싱글(한 명만) 결과창
        hp.evaluate("""() => {
          var s = [window.__saved[0]];
          SK.App.run = { duration: 10, rankSaved: s };
          SK.rank.openInstant(s);
        }""")
        hp.wait_for_timeout(900)
        sgeo = hp.evaluate(GEOM_JS)
        check("싱글 결과창: 넘침 0", not sgeo["over"], json.dumps(sgeo["over"][:4], ensure_ascii=False))
        check("싱글 결과창: 한 칸(.single)으로 표시", hp.evaluate("() => document.querySelectorAll('.rbd-players.single .rbd-player').length") == 1)
        hp.screenshot(path=os.path.join(SHOTS, "smart-kicker-v38-spot-single.png"))
        check("1080p/싱글: JS 오류 0건", not herr, "; ".join(herr[:2]))

        # ---------------------------------------------------------- 3) 모바일
        section("3. 모바일 412x900 — 잘림 없음")
        mctx = browser.new_context(viewport={"width": 412, "height": 900}, is_mobile=True, has_touch=True, reduced_motion="reduce")
        mp = mctx.new_page()
        merr = []
        mp.on("pageerror", lambda e: merr.append(str(e)))
        mp.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
        mp.wait_for_function("() => window.SK && SK.App", timeout=15000)
        mp.wait_for_timeout(700)
        seed_page(mp)
        open_board(mp)
        mp.wait_for_selector("#rankBoardModal.show .rbd-hero.grade", timeout=8000)
        mp.wait_for_timeout(900)
        mgeo = mp.evaluate(GEOM_JS)
        check("모바일: 가로 넘침 0", not mgeo["over"], json.dumps(mgeo["over"][:5], ensure_ascii=False))
        check("모바일: JS 오류 0건", not merr, "; ".join(merr[:2]))
        mp.screenshot(path=os.path.join(SHOTS, "smart-kicker-v38-spot-mobile.png"))

        browser.close()

    print("\n" + "=" * 70)
    bad = [r for r in results if not r[1]]
    print(f"결과: {len(results) - len(bad)}/{len(results)} 통과")
    for name, ok, detail in bad:
        print(f"  FAIL {name}  {detail}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
