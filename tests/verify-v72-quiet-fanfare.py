#!/usr/bin/env python3
"""SMART KICKER v72 — 🔇 리듬 끝 나레이션 제거 · 🎺 팡파르/점수 효과음 또렷하게
----------------------------------------------------------------------
① 제보: "끝나고 나레이션때매 팡파레가 안들리거든? 나레이션 필요없어 팡파레랑 점수 효과음이랑 잘들리게"
   → 리듬이 끝나면 5줄 → '또로로로롱~' → 등급 '쾅!' → 팡파르로 이어지는데, 등급 직후
     안내 음성("홍코너 승리! 450점!")이 팡파르 위로 겹쳐 팡파르가 묻혔습니다.
② fanfare.mp3 는 최대 진폭이 0.40 으로 아주 작게 마스터돼 있어 result-roll.mp3(0.85)보다
   약 7dB 작게 들립니다. 최대 진폭을 0.9 로 맞춘 게인으로 틀어 또렷하게.
③ 등급 순간 '또로로로롱~' 을 파형째 뚝 끊던 것을 140ms 페이드아웃(duck)으로 바꿔
   '팟' 잡음·겹침 없이 팡파르가 올라오게.

1) 문법(esprima) · 버전(v72) · sw.js 캐시 · 소스 규칙(리듬 결과 무음성 · 다른 모드 음성 유지 · 볼륨 보정)
2) 게임 규칙 단위 테스트 (tests/index.html)
3) ⭐ 2인 — 홍 S · 청 FAIL → 끝나고 TTS 0회 · result-roll 1회 · 팡파르 1회
4) 1인 S  → TTS 0회 · 팡파르 1회 / 5) 1인 FAIL → TTS 0회 · 팡파르 0회
6) 음량 — 팡파르 게인 보정 후 RMS 가 result-roll 과 비슷(±2.5dB) · 팡파르는 0.14초 페이드로 비켜 줌
7) 다른 모드는 그대로 — 러닝 완주 음성('완주!') 이 실제로 나옴(음성 기능 자체는 살아 있음)
8) 캡처 · JS 오류 0건 · 테스트 방 정리

실행: LD_LIBRARY_PATH=/workspace/.cache/deb/libs/usr/lib/x86_64-linux-gnu python3 tests/verify-v72-quiet-fanfare.py
"""
import http.server
import json
import math
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
PORT = 8872
BASE = f"http://127.0.0.1:{PORT}"
ROOM = "9872"
SHOTS = os.path.join(WS, "downloads")
os.makedirs(SHOTS, exist_ok=True)
SHOT_RESULT = os.path.join(SHOTS, "smart-kicker-v72-rhythm-result.png")
SHOT_GRADE = os.path.join(SHOTS, "smart-kicker-v72-grade-fanfare.png")
SHOT_PROJ = os.path.join(SHOTS, "smart-kicker-v72-result-1280x720.png")
GATE_HASH = "082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78"

# 🚓 체포하겠어 — 사용자가 올린 원본 .json 의 notes (한 값도 바꾸지 않고 쓰는지 대조)
ARREST_SRC = {
    "easy": "체포하겠어 초급-fec13c63322b44f191148b8fb40d4273.json",
    "normal": "체포하겠어 중급-0ddc75c45d7d4e5dae84aa157a189464.json",
    "hard": "체포하겠어 어려움-7ab947242e1d4f1e83cb261ad51dd986.json",
}
ARREST_RAW = {}
for _k, _f in ARREST_SRC.items():
    _p = os.path.join(WS, "attachments", "2026-12-05", _f)
    ARREST_RAW[_k] = json.load(open(_p, encoding="utf-8"))["notes"]

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  OK  " if cond else "  FAIL") + " " + name + ("" if cond else f"   << {detail}"))
    return bool(cond)


def section(t):
    print("\n" + "=" * 74 + "\n" + t + "\n" + "=" * 74)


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


# ---------------------------------------------------------------- 1. 문법·버전
def syntax_check():
    section("1. 문법 · 버전(v72) · 서비스워커 · 소스 규칙")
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
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sen = open(os.path.join(ROOT, "sensor.html"), encoding="utf-8").read()
    mk = open(os.path.join(ROOT, "rhythm-maker.html"), encoding="utf-8").read()
    sfx = open(os.path.join(ROOT, "js", "sfx.js"), encoding="utf-8").read()

    check("sw.js CACHE = smartkick-v72", "'smartkick-v72'" in sw, sw.splitlines()[3])
    check("sw.js js ?v=72", all(f"./js/{n}.js?v=72" in sw for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("index.html Patch 1.0.72", "Patch 1.0.72" in idx)
    check("sensor.html Patch 1.0.72", "Patch 1.0.72" in sen)
    check("index.html js ?v=72", all(f"js/{n}.js?v=72" in idx for n in ("core", "sfx", "owner-gate")))
    check("sensor.html js ?v=72", all(f"js/{n}.js?v=72" in sen for n in ("core", "sensor-core", "sfx", "owner-gate")))
    check("rhythm-maker.html owner-gate ?v=72", "js/owner-gate.js?v=72" in mk)
    check("v71 표기가 남지 않음",
          "1.0.71" not in idx and "1.0.71" not in sen and "smartkick-v71" not in sw
          and "?v=71" not in idx and "?v=71" not in sen and "?v=71" not in sw and "?v=71" not in mk)
    check("sw.js 에 팡파르·결과 연출 음원이 캐시됨",
          "'./audio/fanfare.mp3'" in sw and "'./audio/result-roll.mp3'" in sw)
    check("sw.js 설치가 cache:'reload' 로 새로 받음(같은 캐시 이름 업데이트도 내려감)",
          "fetch(new Request(u, { cache: 'reload' }))" in sw and "c.addAll(ASSETS)" not in sw)

    # 🔇 리듬 결과에는 음성 없음
    body = idx[idx.index("function finishRhythm()"):idx.index("/* ---------------- 🎵 결과 연출")]
    check("finishRhythm 안에 Sfx.speak 호출이 없음", "Sfx.speak(" not in body, "Sfx.speak( 가 남아 있음")
    check("finishRhythm 끝에서 남은 발화를 끊음", "try { Sfx.cancelSpeech(); } catch (e) {}" in body)
    check("리듬 승리/점수 안내 문구(\"승리! \" + 점수) 생성 코드 제거",
          "speak = (win.winner === 'tie'" not in idx and "둘 다 아웃! FAIL!" not in idx)
    reveal = idx[idx.index("function startRhythmReveal(result)"):idx.index("function fillRhythmResult")]
    check("결과 연출 시작에서도 음성을 끊음", "Sfx.cancelSpeech();" in reveal)
    check("연출 도중 예약 발화(rhythmRevealLater … Sfx.speak) 없음", "Sfx.speak(" not in reveal)
    check("등급 순간 팡파르는 그대로", "try { Sfx.fanfare(); } catch (e) {}" in reveal)
    check("등급 순간 '또로로로롱~' 은 140ms 페이드아웃", "Sfx.duckResultRoll(0.14)" in reveal)
    check("등급 순간 딱 끊던 stopResultRoll 호출 제거", "try { Sfx.stopResultRoll(); } catch (e) {}\n      /* 🏆 S 등급" not in reveal)

    # 🎺 볼륨 보정 · duck 구현
    check("sfx.js: 팡파르 최대 진폭 목표 0.9", "var FANFARE_PEAK = 0.9;" in sfx)
    check("sfx.js: peakGain 헬퍼(1~3배 클램프)", "function peakGain(buf, target)" in sfx and "clamp(num(target, 0.9) / peak, 1, 3)" in sfx)
    check("sfx.js: 팡파르 버퍼 디코딩 때 게인 계산", "fanfareGain = peakGain(buf, FANFARE_PEAK);" in sfx)
    check("sfx.js: 팡파르 재생에 보정 게인 사용", "g.gain.value = fanfareGain;" in sfx)
    check("sfx.js: duckResultRoll 구현(gain 램프 후 stop)", "duckResultRoll: function (sec)" in sfx and
          "rollGain.gain.exponentialRampToValueAtTime(0.0001, t + d);" in sfx)
    check("sfx.js: 결과 연출 게인 추적(rollGain)", "rollGain = g;" in sfx and "rollGain = null;" in sfx)
    check("sfx.js: fanfareInfo 진단 함수", "fanfareInfo: function ()" in sfx)
    check("sfx.js: resultRollInfo 에 gain 포함", "gain: rollGain ? rollGain.gain.value : 0" in sfx)

    # 🔊 다른 모드의 음성은 그대로
    check("스피드 종료 음성 유지", "Sfx.speak('종료!'" in idx)
    check("반응속도 음성 유지", "Sfx.speak(reactionSpeech" in idx)
    check("러닝 완주 음성 유지", "' 완주!'), { rate: 1.03 })" in idx)
    check("타임어택/이어발차기 음성 유지", "Sfx.speak(C.resultSpeech(result.winner)" in idx and "C.coopFailSpeech()" in idx)
    check("리듬 중 '아웃!' 판정 음성은 유지", "try { Sfx.speak('아웃!', { interrupt: true, rate: 1.05 }); } catch (e) {}" in idx)


# ---------------------------------------------------------------- 헬퍼 (페이지 안)
HELPERS = r"""
/* 🎙 TTS 계측 — 실제 발화 대신 텍스트와 시각을 기록합니다 */
window.__tts = { speak: [], cancel: 0 };
window.__ttsOf = function (since) {
  return window.__tts.speak.filter(function (s) { return s.at >= since; });
};
window.__ttsText = function (since) {
  return window.__ttsOf(since).map(function (s) { return s.text; });
};
/* '결과로 넘어간 뒤'의 발화만 (window.__narrationFrom 기준) */
window.__tts = window.__tts || { speak: [], cancel: 0 };
window.__tts.textFrom = function () {
  var from = window.__narrationFrom || 0;
  return window.__tts.speak.filter(function (s) { return s.at >= from; }).map(function (s) { return s.text; });
};
window.__clearTts = function () { window.__tts.speak = []; window.__tts.cancel = 0; return true; };
/* 팡파르·결과 연출 호출 계측 (음소거와 무관하게 '호출' 자체를 셉니다) */
window.armSfx = function () {
  window.__sf = window.__sf || { fanfare: [], roll: [], duck: [], slam: [] };
  if (!window.__sfWrapped) {
    var fa = Sfx.fanfare, ro = Sfx.resultRoll, du = Sfx.duckResultRoll, sl = Sfx.revealSlam;
    Sfx.fanfare = function () { window.__sf.fanfare.push({ at: performance.now() }); return fa.apply(Sfx, arguments); };
    Sfx.resultRoll = function () { window.__sf.roll.push({ at: performance.now() }); return ro.apply(Sfx, arguments); };
    Sfx.duckResultRoll = function (s) { window.__sf.duck.push({ at: performance.now(), sec: s }); return du.apply(Sfx, arguments); };
    Sfx.revealSlam = function (g) { window.__sf.slam.push(g); return sl.apply(Sfx, arguments); };
    window.__sfWrapped = true;
  }
  window.__sf.fanfare = []; window.__sf.roll = []; window.__sf.duck = []; window.__sf.slam = [];
  return true;
};
window.clearHits = function () { (window.__hitTimers || []).forEach(function (id) { clearTimeout(id); }); window.__hitTimers = []; };
window.clearTestRoom = function () {
  try {
    if (SK.App.roomRef) SK.App.roomRef.update({
      state: { mode: 'speed', phase: 'idle', updatedAt: SK.now(), matchId: '' },
      red: null, blue: null, result: null, settings: null, presets: null, syncTest: null,
      trigger: { cmd: 'reset', at: SK.now(), seq: 99 }
    });
  } catch (e) {}
};
/* 곡의 모든 노트에 맞춰 팀별로 찹니다. skipByTeam = { red: {…}, blue: {…} } */
window.schedHits = function (teams, skip, skipByTeam) {
  window.__hitTimers = window.__hitTimers || [];
  var run = SK.App.run;
  if (!run) return 0;
  var ch = SK.rhythm.chart();
  var skipMap = skip || {};
  var byTeam = skipByTeam || {};
  var n = 0;
  ch.notes.forEach(function (note, i) {
    if (run.startAt + note - SK.now() < -1200) return;
    teams.forEach(function (tm) {
      var m = byTeam[tm] || skipMap;
      if (m[i]) return;
      window.__hitTimers.push(setTimeout(function () { try { SK.testHit(tm); } catch (e) {} },
        Math.max(0, run.startAt + note - SK.now())));
      n++;
    });
  });
  return n;
};
/* 음원 RMS·최대 진폭 (볼륨 균형 확인용) */
window.audioStats = function (files) {
  return new Promise(function (resolve) {
    var c = new (window.AudioContext || window.webkitAudioContext)();
    var out = {};
    var list = files.slice(0);
    (function next() {
      if (!list.length) { try { c.close(); } catch (e) {} resolve(out); return; }
      var f = list.shift();
      fetch('/smart-kicker/audio/' + f).then(function (r) { return r.arrayBuffer(); })
        .then(function (ab) { return c.decodeAudioData(ab); })
        .then(function (buf) {
          var peak = 0, sum = 0, n = 0;
          for (var ch = 0; ch < buf.numberOfChannels; ch++) {
            var d = buf.getChannelData(ch);
            for (var i = 0; i < d.length; i++) {
              var v = d[i] < 0 ? -d[i] : d[i];
              if (v > peak) peak = v;
              sum += d[i] * d[i]; n++;
            }
          }
          out[f] = { dur: Math.round(buf.duration * 1000), peak: peak, rms: Math.sqrt(sum / n) };
          next();
        }).catch(function () { out[f] = null; next(); });
    })();
  });
};
/* 등급·폭죽 상태 */
window.bursts = function () {
  var out = {};
  ['Red', 'Blue'].forEach(function (s) {
    var col = document.querySelector('#rrCol' + s);
    out[s] = {
      n: col ? col.querySelectorAll('.rr-burst i').length : -1,
      sBurst: !!(col && col.classList.contains('s-burst')),
      grade: (function () { var g = document.querySelector('#rrRank' + s + ' .rr-grade'); return g ? g.textContent : ''; })(),
      failed: !!(col && col.classList.contains('failed')),
      shown: !!(col && col.style.display !== 'none')
    };
  });
  return out;
};
"""


def open_page(browser, w, h):
    ctx = browser.new_context(viewport={"width": w, "height": h}, reduced_motion="no-preference")
    # 🎙 TTS 스텁 — 실제 발화 대신 텍스트/시각을 기록 (페이지 스크립트보다 먼저 심습니다)
    ctx.add_init_script(r"""
      (function () {
        window.__tts = { speak: [], cancel: 0 };
        var SS = {
          speaking: false, pending: false, paused: false,
          getVoices: function () { return [{ lang: 'ko-KR', name: 'Yuna', default: true }]; },
          addEventListener: function () {}, removeEventListener: function () {},
          speak: function (u) {
            window.__tts.speak.push({ text: String((u && u.text) || ''), at: performance.now() });
            if (u && typeof u.onend === 'function') setTimeout(function () { try { u.onend(); } catch (e) {} }, 10);
          },
          cancel: function () { window.__tts.cancel++; },
          pause: function () {}, resume: function () {}
        };
        try {
          Object.defineProperty(window, 'speechSynthesis', { value: SS, configurable: true, writable: true });
        } catch (e) { window.speechSynthesis = SS; }
        window.SpeechSynthesisUtterance = function (t) {
          this.text = String(t); this.lang = ''; this.rate = 1; this.pitch = 1; this.volume = 1;
          this.onend = null; this.onerror = null; this.voice = null;
        };
        try {
          localStorage.setItem('sk_owner_gate_v2', '%s');
          localStorage.removeItem('sk_settings_v1');
        } catch (e) {}
      })();
    """ % GATE_HASH)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"{BASE}/smart-kicker/index.html?room={ROOM}", wait_until="load")
    page.wait_for_function("() => window.SK && SK.App", timeout=20000)
    page.evaluate(HELPERS)
    page.wait_for_timeout(450)
    return ctx, page, errs


def wait_running(page, timeout=15000):
    page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running' && SK.App.run.mode === 'rhythm'",
                           timeout=timeout)


def reset_round(page):
    page.evaluate("() => { try { clearHits(); } catch (e) {} }")
    page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
    page.wait_for_timeout(280)
    page.evaluate("() => armSfx()")


def wait_reveal_done(page, timeout=12000):
    page.wait_for_function("() => SK.rhythm.reveal.state().done === true", timeout=timeout)


def end_rhythm(page):
    """리듬을 끝내고 '끝나고 나레이션' 구간을 계측합니다."""
    page.evaluate("() => { window.__narrationFrom = performance.now(); }")
    page.evaluate("() => SK.rhythm.finish()")
    page.wait_for_timeout(80)
    early = page.evaluate("() => ({ roll: Sfx.resultRollInfo(), fanfareCalls: window.__sf.fanfare.length, "
                          "rollCalls: window.__sf.roll.length })")
    page.wait_for_function("() => SK.rhythm.reveal.state().gradeOn === true", timeout=12000)
    page.wait_for_timeout(60)
    grade = page.evaluate("""() => ({
      at: performance.now(), tts: __tts.textFrom(),
      fanfare: window.__sf.fanfare.slice(0), roll: window.__sf.roll.slice(0),
      duck: window.__sf.duck.slice(0), slam: window.__sf.slam.slice(0),
      rollInfo: Sfx.resultRollInfo(), fanfareInfo: Sfx.fanfareInfo(),
      grade: (function () { var g = document.querySelector('#rrRankRed .rr-grade'); return g ? g.textContent : ''; })()
    })""")
    wait_reveal_done(page)
    page.wait_for_timeout(420)
    after = page.evaluate("""() => ({
      tts: __tts.textFrom(),
      rollInfo: Sfx.resultRollInfo(), finishAt: window.__narrationFrom
    })""")
    res = page.evaluate("() => SK.rhythm.lastResult()")
    bs = page.evaluate("() => bursts()")
    return res, bs, early, grade, after


def brief(res):
    if not res:
        return "결과 없음"
    return json.dumps({k: res.get(k) for k in ("solo", "winner", "tie", "redFailed", "blueFailed", "anyFail")},
                      ensure_ascii=False) + f" · 점수 {res['red']['score']}:{res['blue']['score']}" + \
        f" · 정확도 {res['red']['accuracy']}%/{res['blue']['accuracy']}%"


def main():
    serve()
    syntax_check()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])

        # ---------------------------------------------------------- 단위 테스트
        section("2. 게임 규칙 단위 테스트")
        tctx = browser.new_context(viewport={"width": 900, "height": 900})
        tp = tctx.new_page()
        tp.goto(f"{BASE}/smart-kicker/tests/index.html", wait_until="load")
        tp.wait_for_function("() => window.__TEST_DONE === true", timeout=60000)
        summ = tp.evaluate("() => window.__TEST_SUMMARY")
        print("   · " + json.dumps(summ, ensure_ascii=False)[:260])
        check("단위 테스트 전부 통과", summ and summ["fail"] == 0, json.dumps(summ, ensure_ascii=False)[:400])
        check("단위 테스트 690개 이상", summ and summ["total"] >= 690, str(summ and summ["total"]))
        tctx.close()

        ctx, page, errs = open_page(browser, 1600, 900)
        page.evaluate("() => { try { Sfx.setEnabled(true); Sfx.setVoice(true); Sfx.unlock(); } catch (e) {} }")
        page.wait_for_timeout(500)
        # 음원 디코딩 확인 (result-roll 길이로 결과 연출 타이밍이 정해집니다)
        page.wait_for_function("() => Sfx.resultRollInfo().ready === true && Sfx.fanfareInfo().ready === true",
                               timeout=15000)
        info = page.evaluate("() => ({ roll: Sfx.resultRollInfo(), fan: Sfx.fanfareInfo(), "
                            "voice: Sfx.isVoice(), enabled: Sfx.isEnabled() })")
        print("   · 음원: " + json.dumps(info, ensure_ascii=False))
        check("result-roll · 팡파르 모두 디코딩됨", info["roll"]["ready"] and info["fan"]["ready"], json.dumps(info))
        check("팡파르 볼륨 보정이 걸림(최대 진폭 0.9 기준 · 2.0배 이상)", info["fan"]["gain"] >= 2.0,
              str(info["fan"]["gain"]))
        check("음성·소리 켜짐(테스트 조건)", info["voice"] and info["enabled"], json.dumps(info))

        # ------------------------------------- 3. ⭐ 2인 홍 S · 청 FAIL
        section("3. ⭐ 2인 — 홍 S · 청 FAIL: 끝나고 TTS 0회 · result-roll 1회 · 팡파르 1회")
        reset_round(page)
        page.evaluate("() => __clearTts()")
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        page.evaluate("() => schedHits(['red', 'blue'], {}, { blue: {3: true, 7: true, 11: true, 15: true, 19: true, 23: true, 27: true} })")
        page.wait_for_function("() => { var l = SK.rhythm.life.state(); return l && l.blue.failed; }", timeout=30000)
        page.wait_for_timeout(400)
        mid_tts = page.evaluate("() => __ttsText(0)")
        print("   · 경기 중 음성(참고): " + json.dumps(mid_tts, ensure_ascii=False))
        res3, bs3, early3, grade3, after3 = end_rhythm(page)
        print("   · 결과: " + brief(res3))
        print("   · 끝난 뒤 음성: " + json.dumps(after3["tts"], ensure_ascii=False))
        print("   · 등급: 홍 " + bs3["Red"]["grade"] + " · 청 " + bs3["Blue"]["grade"] +
              " · 팡파르 " + str(len(grade3["fanfare"])) + "회 · roll " + str(len(grade3["roll"])) + "회" +
              " · duck " + json.dumps(grade3["duck"], ensure_ascii=False))
        check("홍코너 S(98% 이상) · 청코너 FAIL", bs3["Red"]["grade"] == "S" and bs3["Blue"]["failed"], brief(res3))
        check("⭐ 리듬이 끝난 뒤 TTS 발화 0회", len(after3["tts"]) == 0,
              json.dumps(after3["tts"], ensure_ascii=False))
        check("결과 연출 시작 직후 '또로로로롱~' 이 울리는 중", early3["roll"]["playing"] is True and
              early3["rollCalls"] == 1, json.dumps(early3, ensure_ascii=False))
        check("결과 연출 시작 때 result-roll 게인 1.0", abs(early3["roll"]["gain"] - 1.0) < 0.001, str(early3["roll"]["gain"]))
        check("등급 순간 팡파르 1회", len(grade3["fanfare"]) == 1, str(len(grade3["fanfare"])))
        check("팡파르는 '또로로로롱~' 뒤에 온다(등급 순간)",
              0 < (grade3["fanfare"][0]["at"] - grade3["roll"][0]["at"]) < 2200,
              json.dumps([grade3["roll"][0]["at"], grade3["fanfare"][0]["at"]]))
        check("등급 순간 '또로로로롱~' 을 0.14초 페이드아웃으로 비켜 줌",
              len(grade3["duck"]) == 1 and abs(grade3["duck"][0]["sec"] - 0.14) < 0.001,
              json.dumps(grade3["duck"], ensure_ascii=False))
        check("등급 '쾅!' 소리도 1회", len(grade3["slam"]) == 1, json.dumps(grade3["slam"]))
        check("페이드가 끝나면 '또로로로롱~' 은 멈춤", after3["rollInfo"]["playing"] is False,
              json.dumps(after3["rollInfo"]))
        check("S 등급 금빛 폭죽은 그대로", bs3["Red"]["n"] >= 20, str(bs3["Red"]["n"]))
        page.wait_for_timeout(300)
        page.screenshot(path=SHOT_GRADE)
        check("등급·팡파르 순간 캡처 저장", os.path.exists(SHOT_GRADE))

        # ------------------------------------------- 4. 1인 S
        section("4. 1인 — 만점 S: 끝나고 TTS 0회 · 팡파르 1회")
        reset_round(page)
        page.evaluate("() => __clearTts()")
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false, track: 'basic', maxMiss: 0 })")
        wait_running(page)
        page.evaluate("() => schedHits(['red'], {})")
        page.wait_for_timeout(6000)
        res4, bs4, early4, grade4, after4 = end_rhythm(page)
        print("   · 결과: " + brief(res4) + " · 홍 " + bs4["Red"]["grade"] +
              " · 팡파르 " + str(len(grade4["fanfare"])) + "회")
        print("   · 끝난 뒤 음성: " + json.dumps(after4["tts"], ensure_ascii=False))
        check("1인 S 등급", bs4["Red"]["grade"] == "S", bs4["Red"]["grade"])
        check("1인 S — 끝난 뒤 TTS 0회", len(after4["tts"]) == 0, json.dumps(after4["tts"], ensure_ascii=False))
        check("1인 S — 팡파르 1회", len(grade4["fanfare"]) == 1, str(len(grade4["fanfare"])))
        page.screenshot(path=SHOT_RESULT)
        check("결과 카드 캡처 저장", os.path.exists(SHOT_RESULT))

        # ------------------------------------------- 5. 1인 FAIL
        section("5. 1인 — FAIL: 끝나고 TTS 0회 · 팡파르 0회")
        reset_round(page)
        page.evaluate("() => __clearTts()")
        page.evaluate("() => SK.rhythm.startSolo({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        # 결과로 넘어가는 순간을 잽니다(아무 동작 없이 5미스로 자동 FAIL 되는 경로)
        page.evaluate("""() => {
          window.__narrationFrom = 0;
          if (window.__endTimer) clearInterval(window.__endTimer);
          window.__endTimer = setInterval(function () {
            if (!window.__narrationFrom && SK.App.run && SK.App.run.phase === 'ended') {
              window.__narrationFrom = performance.now(); clearInterval(window.__endTimer);
            }
          }, 20);
        }""")
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'ended'", timeout=25000)
        wait_reveal_done(page)
        page.wait_for_timeout(420)
        res5 = page.evaluate("() => SK.rhythm.lastResult()")
        bs5 = page.evaluate("() => bursts()")
        tts5 = page.evaluate("() => __tts.textFrom()")
        sf5 = page.evaluate("() => ({ fanfare: window.__sf.fanfare.length, duck: window.__sf.duck.length })")
        print("   · 결과: " + brief(res5) + " · 팡파르 " + str(sf5["fanfare"]) + "회")
        print("   · 끝난 뒤 음성: " + json.dumps(tts5, ensure_ascii=False))
        check("1인 FAIL 결과", res5["redFailed"] and res5["winner"] == "none", brief(res5))
        check("1인 FAIL — 끝난 뒤 TTS 0회", len(tts5) == 0, json.dumps(tts5, ensure_ascii=False))
        check("1인 FAIL — 팡파르 0회", sf5["fanfare"] == 0, str(sf5["fanfare"]))
        check("1인 FAIL — 등급 D", bs5["Red"]["grade"] == "D", bs5["Red"]["grade"])

        # ------------------------------------- 6. 음량 균형 · 페이드
        section("6. 음량 — 보정한 팡파르가 '또로로로롱~' 과 비슷한 크기(±2.5dB)")
        stats = page.evaluate("() => audioStats(['fanfare.mp3', 'result-roll.mp3'])")
        gain = page.evaluate("() => Sfx.fanfareInfo().gain")
        fan_rms = stats["fanfare.mp3"]["rms"] * gain
        roll_rms = stats["result-roll.mp3"]["rms"]
        db = 20 * math.log10(fan_rms / roll_rms)
        print(f"   · 팡파르 원본 RMS {stats['fanfare.mp3']['rms']:.4f} × 게인 {gain:.2f} = {fan_rms:.4f} "
              f"· result-roll RMS {roll_rms:.4f} · 차이 {db:+.1f}dB")
        check("팡파르 보정 후 '또로로로롱~' 과 ±2.5dB 안", abs(db) <= 2.5, f"{db:+.1f}dB")
        check("보정 후에도 최대 진폭이 1.0 미만(찌그러짐 없음)",
              stats["fanfare.mp3"]["peak"] * gain <= 1.0,
              json.dumps({k: round(v, 3) for k, v in stats["fanfare.mp3"].items()}))
        check("'또로로로롱~' 게인은 1.0 그대로(점수 효과음도 작아지지 않음)",
              page.evaluate("() => { var i = Sfx.resultRollInfo(); return i.gain === 0 || Math.abs(i.gain - 1) < 0.001; }"))

        # ------------------------------------- 7. 다른 모드는 음성 유지
        section("7. 다른 모드 — 음성은 그대로 (러닝 완주 안내가 실제로 나옴)")
        reset_round(page)
        page.evaluate("() => __clearTts()")
        page.evaluate("() => { SK.App.settings.soloLock = 'solo'; SK.run.startSolo(3); }")
        page.wait_for_timeout(400)
        page.click("#btnStart")
        page.wait_for_function("() => SK.App.run && SK.App.run.mode === 'run' && SK.App.run.phase === 'countdown'",
                               timeout=10000)
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'running'", timeout=12000)
        page.evaluate("() => { window.__narrationFrom = 0; }")
        for _ in range(4):
            page.evaluate("() => SK.testHit('red')")
            page.wait_for_timeout(90)
        page.wait_for_function("() => SK.App.run && SK.App.run.phase === 'ended'", timeout=8000)
        page.wait_for_timeout(600)
        run_tts = page.evaluate("() => __ttsText(0)")
        print("   · 러닝 완주 음성: " + json.dumps(run_tts, ensure_ascii=False))
        check("러닝 완주 음성이 그대로 나옴('완주' 포함)",
              any("완주" in t for t in run_tts), json.dumps(run_tts, ensure_ascii=False))
        check("리듬에서만 음성을 뺐음(음성 기능 자체는 살아 있음)", len(run_tts) > 0)

        # ------------------------------------- 8. 🚓 체포하겠어 — 원본 그대로
        section("8. 🚓 체포하겠어 — 올린 .json 노트를 한 값도 바꾸지 않고 그대로 사용")
        reset_round(page)
        arrest = page.evaluate("""() => ({
          easy: SK.rhythm.diff.chart('arrest', 1).noteList,
          normal: SK.rhythm.diff.chart('arrest', 2).noteList,
          hard: SK.rhythm.diff.chart('arrest', 3).noteList,
          audio: (GameCore.rhythmTracks().filter(function (t) { return t.id === 'arrest'; })[0] || {}).audio || '',
          title: SK.rhythm.diff.chart('arrest', 2).track
        })""")
        for lab, key in (("쉬움", "easy"), ("중간", "normal"), ("어려움", "hard")):
            raw = ARREST_RAW[key]
            got = arrest[key]
            same = got == raw
            print(f"   · {lab}: {len(got)}/{len(raw)}개 · 일치 {same} · 첫 {got[:3]}")
            check(f"체포하겠어 {lab} — 원본 .json 값과 완전히 일치({len(raw)}개)", same,
                  f"{got[:6]} vs {raw[:6]}")
            check(f"체포하겠어 {lab} — 오프셋 이동 없음(첫 {raw[0]}ms)", got and got[0] == raw[0], str(got[:1]))
        check("체포하겠어 — 노트가 83초 안", all(0 <= v < 83000 for v in arrest["hard"]), str(arrest["hard"][-1:]))
        check("체포하겠어 — 오디오는 audio/arrest-83s.mp3", arrest["audio"] == "audio/arrest-83s.mp3", str(arrest["audio"]))
        # 기기에 내려가는 캐시에도 새 차트가 들어갔는지 (서비스 워커 캐시 실측)
        # ▸ 앱은 https 에서만 SW 를 등록하므로, 로컬(http://127.0.0.1 = secure context)에서는 직접 등록해 확인합니다.
        page.evaluate("() => { try { navigator.serviceWorker.register('sw.js', { scope: './' }); } catch (e) {} }")
        swc = None
        for _ in range(40):
            swc = page.evaluate("""async () => {
              const regs = await navigator.serviceWorker.getRegistrations();
              let hit = '';
              try { const c = await caches.open('smartkick-v72'); const r = await c.match('js/core.js?v=72'); hit = r ? await r.text() : ''; } catch (e) {}
              return { regs: regs.length, hasRaw: hit.indexOf('6781, 8437, 10077') >= 0, len: hit.length };
            }""")
            if swc and swc["hasRaw"]:
                break
            page.wait_for_timeout(500)
        print("   · 서비스 워커 캐시: " + json.dumps(swc, ensure_ascii=False))
        check("서비스 워커 등록됨", swc and swc["regs"] >= 1, json.dumps(swc))
        check("기기 캐시(v72)의 core.js 도 원본 차트로 갱신됨", swc and swc["hasRaw"], json.dumps(swc))

        # ------------------------------------- 9. 1280x720 + 마무리
        section("9. 1280x720(빔프로젝터) · JS 오류 · 테스트 방 정리")
        page.set_viewport_size({"width": 1280, "height": 720})
        page.wait_for_timeout(400)
        reset_round(page)
        page.evaluate("() => __clearTts()")
        page.evaluate("() => SK.rhythm.startVersus({ immediate: true, select: false, track: 'basic', maxMiss: 5 })")
        wait_running(page)
        page.evaluate("() => schedHits(['red', 'blue'], {}, { blue: {3: true, 7: true, 11: true, 15: true, 19: true, 23: true, 27: true} })")
        page.wait_for_function("() => { var l = SK.rhythm.life.state(); return l && l.blue.failed; }", timeout=30000)
        page.wait_for_timeout(400)
        res8, bs8, early8, grade8, after8 = end_rhythm(page)
        proj = page.evaluate("""() => {
          var res = document.querySelector('#rhythmResult');
          return { scrollW: res.scrollWidth, clientW: res.clientWidth,
                   scrollH: res.scrollHeight, clientH: res.clientHeight };
        }""")
        print("   · 1280x720 음성: " + json.dumps(after8["tts"], ensure_ascii=False) +
              " · 팡파르 " + str(len(grade8["fanfare"])) + "회")
        check("1280x720: 홍 S · 팡파르 1회 · TTS 0회",
              bs8["Red"]["grade"] == "S" and len(grade8["fanfare"]) == 1 and len(after8["tts"]) == 0,
              json.dumps([bs8["Red"]["grade"], len(grade8["fanfare"]), len(after8["tts"])]))
        check("1280x720: 결과 카드 가로 넘침 없음", proj["scrollW"] <= proj["clientW"] + 1, json.dumps(proj))
        page.wait_for_timeout(400)
        page.screenshot(path=SHOT_PROJ)
        check("1280x720 캡처 저장", os.path.exists(SHOT_PROJ))

        check("JS 오류 0건", not errs, "; ".join(errs[:5]))
        has_db = page.evaluate("() => !!SK.App.db")
        page.evaluate("() => { try { clearHits(); } catch (e) {} }")
        page.evaluate("() => { try { SK.stopGame(); } catch (e) {} }")
        page.wait_for_timeout(200)
        if has_db:
            page.evaluate("() => { try { clearTestRoom(); } catch (e) {} }")
            page.wait_for_timeout(400)
            page.evaluate("() => { try { SK.App.roomRef.remove(); } catch (e) {} }")
            page.wait_for_timeout(500)
            left = page.evaluate("() => SK.App.roomRef.once('value').then(function (s) { return s.val(); })") or {}
            check("테스트 방 정리", left.get("result") is None, str(left)[:160])
        ctx.close()
        browser.close()

    section("결과")
    passed = sum(1 for r in results if r[1])
    failed = [(n, d) for n, ok, d in results if not ok]
    print(f"   {passed}/{len(results)} 통과" + (f" · 실패 {len(failed)}" if failed else ""))
    for n, d in failed:
        print("   ✗ " + n + (f"  << {d}" if d else ""))
    print("   캡처: " + ", ".join(os.path.basename(p) for p in (SHOT_RESULT, SHOT_GRADE, SHOT_PROJ)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
