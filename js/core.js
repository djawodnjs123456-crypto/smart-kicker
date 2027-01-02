/*!
 * SMART KICKER - 게임 규칙 엔진 (순수 로직)
 * 브라우저(window.GameCore)와 Node(module.exports)에서 함께 씁니다.
 * 여기에는 DOM도, Firebase도, 시간 측정도 없습니다. 숫자만 받아 규칙만 계산합니다.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.GameCore = factory();
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var MODE = { SPEED: 'speed', REACTION: 'reaction', TARGET: 'target', RELAY: 'relay', RUN: 'run', RHYTHM: 'rhythm', BALLOON: 'balloon', RANKING: 'ranking' };  
  var PHASE = {
    IDLE: 'idle',
    COUNTDOWN: 'countdown',
    WAITING: 'waiting',   // 반응속도: 신호 대기
    SIGNAL: 'signal',     // 반응속도: 신호 켜짐
    RUNNING: 'running',
    ENDED: 'ended'
  };
  var MODE_LIST = [MODE.SPEED, MODE.REACTION, MODE.TARGET, MODE.RELAY, MODE.RUN, MODE.RHYTHM, MODE.BALLOON, MODE.RANKING];

  var SPEED_DURATIONS = [10, 15, 20, 30, 45, 60, 90];
  /* ⚡ 스피드 발차기 시간은 프리셋(10~90초) 말고도 [ ]분 [ ]초 로 직접 넣을 수 있습니다.
   * 1초~10분(600초). 랭킹전은 10·30·1분 세 가지만 그대로 씁니다. */
  var SPEED_MIN_SEC = 1;
  var SPEED_MAX_SEC = 600;
  var TARGET_TIMES = [3, 5, 7, 10];
  /* ⏱️ 타임어택 목표 시간도 직접 입력할 수 있습니다. 1.00~60.00초, 0.01초 단위. */
  var TARGET_MIN_SEC = 1;
  var TARGET_MAX_SEC = 60;
  var BEST_OF = [1, 3, 5];
  /* 팀 이어발차기: 팀 인원 / 1인당 목표 발차기 수 / 주자 교대 대기시간
   * 인원을 1명으로 두면 '1팀 협동' — 센서 하나로 다 같이 목표 개수를 채웁니다.
   * 그때는 교대가 없고 버튼 없이 총 개수만 올라갑니다. 목표는 1~1,000개. */
  var RELAY_TEAM_SIZES = [3, 5, 7, 10];
  var RELAY_HITS_PER_RUNNER = [5, 10, 15, 20];
  var RELAY_COOLDOWN_MS = 1500;
  var RELAY_MAX_HITS = 1000;
  var RELAY_GOAL_PRESETS = [10, 50, 100, 200, 500, 1000];
  /* 1팀 협동 제한 시간: 0 = 없음(무제한). 1초~최대 1시간(3,600초) 사이 임의의 정수.
   * 제한 시간을 정하면 그 안에 목표를 못 채웠을 때 실패합니다. */
  var COOP_TIME_MAX = 3600;
  /* 스피드 랭킹: 시간대마다 따로 매기는 순위표
   * 랭킹은 10초·30초·1분 세 가지만 씁니다. (⚡ 스피드 발차기의 시간 선택은 그대로)
   */
  var RANKING_DURATIONS = [10, 30, 60];
  var RANKING_MAX_ENTRIES = 50;
  /* 🎓 학년/나이 16단계 — 5·6·7세 · 1~6학년 · 중1~중3 · 고1~고3 · 성인 (v115)
   * 유치부는 5세·6세·7세로 나눠 고릅니다. 옛 기록·옛 설정의 '유치부' 와
   * 새 단계로 나눌 수 없는 옛 '6·중고' 묶음은 그 이름 그대로 '옛 기록'으로 남겨 둡니다.
   * (전체 순위·정렬에는 그대로 들어가고, 옛 기록이 있을 때만 학년 필터에 그 칸이 더 보입니다) */
  var GRADES = ['5세', '6세', '7세', '1학년', '2학년', '3학년', '4학년', '5학년', '6학년', '중1', '중2', '중3', '고1', '고2', '고3', '성인'];
  var LEGACY_GRADES = ['유치부', '6·중고'];

  var MODE_LABEL = {
    speed: '⚡ 스피드 발차기 대결',
    reaction: '🎯 반응속도 대결',
    target: '⏱️ 타임어택',
    relay: '🏃 팀 이어발차기',
    run: '🏃 발차기 러닝',
    rhythm: '🎵 리듬 발차기',
    balloon: '🎈 풍선 터트리기',
    ranking: '🏆 스피드 랭킹'
  };
  var TEAM_LABEL = { red: '홍코너', blue: '청코너' };

  var DEFAULTS = {
    roomCode: '0000',
    speedDuration: 30,
    runGoal: 50,
    runTimeLimit: 0,
    rhythmTrack: 'basic',
    rhythmSync: 0,
    rhythmLanes: 2,
    rhythmMaxMiss: 10,
    targetTime: 5,
    blind: true,
    bestOf: 1,
    relayTeamSize: 5,
    relayHits: 10,
    relayTimeLimit: 0,
    balloonDuration: 30,
    balloonGrade: '1학년',
    /* 🎈 v101 — 화살대(활)가 좌우로 흔들리는 속도 — 'slow'·'normal'·'fast' (입구에서 고름) */
    balloonSwing: 'normal',
    /* 🎈 풍선 터트리기 모드 — 'solo'(👤 1인 도전) · 'versus'(⚔️ 청홍 대결) */
    balloonMode: 'solo',
    balloonTeamRed: '홍팀',
    balloonTeamBlue: '청팀',
    balloonGradeRed: '1학년',
    balloonGradeBlue: '1학년',
    /* 🔊 사운드 — 효과음(SFX)과 배경음악(BGM)을 따로 맞춥니다
     * ▸ v97: BGM 기본 35% — 슬라이더 100% 도 실제 audio.volume 0.45 까지만 올라가
     *   효과음·음성(풍선 팝·호루라기·삼이일·타임오버)이 항상 위로 들립니다. */
    soundVolume: 1,
    bgmOn: true,
    bgmVolume: 0.35,
    soloLock: '',
    rankingDuration: 30,
    rankingCorner: 'red',
    rankRecord: false,
    rankGrade: '1학년',
    sound: true,
    voice: true,
    testMode: true
  };

  /* ---------- 숫자 도우미 ---------- */
  function num(v, d) {
    var n = typeof v === 'number' ? v : parseFloat(v);
    return isFinite(n) ? n : (d === undefined ? 0 : d);
  }
  function clamp(v, min, max) { return Math.min(max, Math.max(min, v)); }
  function round2(v) { return Math.round(num(v) * 100) / 100; }
  function fixed2(v) { return round2(v).toFixed(2); }
  function finiteOrNull(v) {
    var n = typeof v === 'number' ? v : parseFloat(v);
    return isFinite(n) ? n : null;
  }

  /* ---------- 방(도장) 코드 ---------- */
  function normalizeRoomCode(raw) {
    var s = String(raw == null ? '' : raw).replace(/[^0-9]/g, '').slice(0, 4);
    if (!s) return '0000';
    while (s.length < 4) s = '0' + s;
    return s;
  }
  function roomPath(code) { return 'dojangs/kick_battle_' + normalizeRoomCode(code); }

  /* ---------- 시간 ---------- */
  function secondsBetween(a, b) { return round2(Math.abs(num(a) - num(b))); }
  function formatClock(ms) {
    var s = Math.max(0, Math.ceil(num(ms) / 1000));
    var m = Math.floor(s / 60);
    var r = s % 60;
    return m + ':' + (r < 10 ? '0' + r : r);
  }
  function formatSeconds(v) {
    var n = Math.max(0, num(v));
    return fixed2(n);
  }
  /* 블라인드 모드: 시작 후 lead초까지만 숫자를 보여줍니다. */
  function blindVisible(elapsed, lead) {
    var l = lead === undefined ? 1.5 : num(lead, 1.5);
    return num(elapsed) <= l;
  }
  /* 반응속도 신호 지연: 2.0~5.0초 사이 무작위 */
  function pickSignalDelay(rand, minMs, maxMs) {
    var r = typeof rand === 'function' ? rand() : Math.random();
    r = clamp(num(r, 0), 0, 0.999999);
    var lo = num(minMs, 2000), hi = num(maxMs, 5000);
    if (hi <= lo) return lo;
    return Math.round(lo + (hi - lo) * r);
  }

  /* ---------- ⚡ 스피드 발차기 시간 직접 입력 ----------
   * 퀵바의 [ ]분 [ ]초 로 1초~10분(600초) 사이 아무 값이나 넣을 수 있습니다.
   * 프리셋(10·15·20·30·45·60·90초)은 그대로 버튼으로 남아 있습니다.
   */
  function sanitizeSpeedDuration(v) {
    if (v === undefined || v === null || v === '') return DEFAULTS.speedDuration;
    var n = num(v, NaN);
    if (!isFinite(n) || n <= 0) return DEFAULTS.speedDuration;
    return clamp(Math.round(n), SPEED_MIN_SEC, SPEED_MAX_SEC);
  }
  /* 시간 표시: 45 → '45초' · 60 → '1분' · 90 → '1분30초' · 75 → '1분15초' */
  function durationLabel(sec) {
    var n = Math.max(0, Math.floor(num(sec, DEFAULTS.speedDuration)));
    var m = Math.floor(n / 60), r = n % 60;
    if (!m) return n + '초';
    return m + '분' + (r ? r + '초' : '');
  }
  /* ⏱️ 타임어택 목표 시간 직접 입력: 1.00~60.00초 (0.01초 단위) */
  function sanitizeTargetTime(v) {
    if (v === undefined || v === null || v === '') return DEFAULTS.targetTime;
    var n = num(v, NaN);
    if (!isFinite(n) || n <= 0) return DEFAULTS.targetTime;
    return clamp(round2(n), TARGET_MIN_SEC, TARGET_MAX_SEC);
  }
  function targetTimeLabel(v) { return fixed2(sanitizeTargetTime(v)) + '초'; }

  /* ---------- 연타 콤보 문구 ---------- */
  function comboLabel(n) {
    n = Math.floor(num(n));
    if (n < 2) return '';
    if (n >= 20) return n + '연타! 전설의 발차기!';
    if (n >= 15) return n + '연타! 미트가 불탄다!';
    if (n >= 10) return n + '연타 폭풍 발차기!';
    if (n === 5) return '5연타! 불붙었다!';
    return n + '연타!';
  }

  /* ---------- 연타 모드 ---------- */
  /* 구간 안의 타격만 셉니다.
   * graceMs  : 종료 직후 늦게 도착한 타격 허용(기본 200ms)
   * startGraceMs : 시작 전 타격 허용. 0을 주면 시작(카운트다운) 전 타격은 절대 세지 않습니다.
   *                생략하면 예전처럼 graceMs를 그대로 씁니다. */
  function countHits(hits, startAt, endAt, graceMs, startGraceMs) {
    if (!hits || typeof hits !== 'object') return 0;
    var s = num(startAt), e = num(endAt);
    var g = num(graceMs, 200);
    var gs = (startGraceMs === undefined || startGraceMs === null) ? g : Math.max(0, num(startGraceMs, 0));
    var count = 0;
    Object.keys(hits).forEach(function (k) {
      var item = hits[k];
      var t = num(item && item.t, NaN);
      if (!isFinite(t)) return;
      if (t < s - gs) return;                 /* 시작 전(대기· 카운트다운) 타격은 제외 */
      if (t > e + g) return;                  /* 종료 후 타격도 제외 */
      count++;
    });
    return count;
  }
  function speedWinner(redHits, blueHits) {
    var r = Math.max(0, Math.floor(num(redHits)));
    var b = Math.max(0, Math.floor(num(blueHits)));
    var tie = r === b;
    return {
      winner: tie ? 'tie' : (r > b ? 'red' : 'blue'),
      tie: tie,
      redHits: r,
      blueHits: b,
      margin: Math.abs(r - b)
    };
  }

  /* ---------- 목표 시간 맞히기 ---------- */
  function targetDiff(hitTime, targetTime) {
    var h = finiteOrNull(hitTime);
    if (h === null || h <= 0) return null;
    return round2(Math.abs(h - num(targetTime)));
  }
  function targetWinner(targetTime, redHit, blueHit) {
    var t = num(targetTime, 5);
    var r = finiteOrNull(redHit), b = finiteOrNull(blueHit);
    if (r !== null && r <= 0) r = null;
    if (b !== null && b <= 0) b = null;
    var rd = r === null ? null : round2(Math.abs(r - t));
    var bd = b === null ? null : round2(Math.abs(b - t));
    var winner = 'none', reason = '', tie = false;

    if (rd === null && bd === null) { winner = 'none'; reason = 'nohit'; }
    else if (rd === null) { winner = 'blue'; reason = 'nohit-red'; }
    else if (bd === null) { winner = 'red'; reason = 'nohit-blue'; }
    else if (rd === bd) { winner = 'tie'; tie = true; reason = 'same-diff'; }
    else if (rd < bd) { winner = 'red'; reason = 'closer'; }
    else { winner = 'blue'; reason = 'closer'; }

    return {
      winner: winner, tie: tie, reason: reason,
      redHit: r, blueHit: b,
      redDiff: rd, blueDiff: bd,
      targetTime: t,
      margin: (rd === null || bd === null) ? null : round2(Math.abs(rd - bd))
    };
  }
  /* 결과 문구: "🔴 홍코너 승리! 오차 0.08초" */
  function describeTarget(result) {
    var r = result || {};
    if (r.reason === 'nohit') return '양쪽 모두 목표 시간 안에 타격하지 못했습니다.';
    if (r.reason === 'nohit-red') return '🔵 청코너 승리! 홍코너 기록 없음';
    if (r.reason === 'nohit-blue') return '🔴 홍코너 승리! 청코너 기록 없음';
    if (r.reason === 'same-diff') return '또 동률! 오차가 똑같습니다. 한 번 더!';
    var who = r.winner === 'red' ? '🔴 홍코너' : '🔵 청코너';
    var diff = r.winner === 'red' ? r.redDiff : r.blueDiff;
    return who + ' 승리! 오차 ' + fixed2(diff) + '초';
  }

  /* ---------- 반응속도 ---------- */
  function reactionWinner(redTime, blueTime, opts) {
    opts = opts || {};
    var r = finiteOrNull(redTime), b = finiteOrNull(blueTime);
    if (r !== null && r < 0) r = null;
    if (b !== null && b < 0) b = null;
    var rfs = !!opts.redFalseStart, bfs = !!opts.blueFalseStart;

    if (rfs && bfs) return { winner: 'none', tie: true, reason: 'both-false-start', redTime: r, blueTime: b };
    if (rfs) return { winner: 'blue', reason: 'false-start-red', redTime: r, blueTime: b };
    if (bfs) return { winner: 'red', reason: 'false-start-blue', redTime: r, blueTime: b };
    if (r === null && b === null) return { winner: 'none', reason: 'nohit', redTime: null, blueTime: null };
    if (r === null) return { winner: 'blue', reason: 'nohit-red', redTime: null, blueTime: b };
    if (b === null) return { winner: 'red', reason: 'nohit-blue', redTime: r, blueTime: null };
    if (Math.abs(r - b) < 0.0005) return { winner: 'tie', tie: true, reason: 'same-time', redTime: round2(r), blueTime: round2(b) };
    return {
      winner: r < b ? 'red' : 'blue',
      reason: 'faster',
      redTime: round2(r), blueTime: round2(b),
      margin: round2(Math.abs(r - b))
    };
  }
  function describeReaction(result) {
    var r = result || {};
    if (r.reason === 'both-false-start') return '양쪽 모두 부정 출발! 다시 합니다.';
    if (r.reason === 'false-start-red') return '🔴 홍코너 부정 출발! 🔵 청코너 라운드 승리';
    if (r.reason === 'false-start-blue') return '🔵 청코너 부정 출발! 🔴 홍코너 라운드 승리';
    if (r.reason === 'nohit') return '양쪽 모두 타격이 없습니다.';
    if (r.reason === 'nohit-red') return '🔵 청코너 라운드 승리 (홍코너 기록 없음)';
    if (r.reason === 'nohit-blue') return '🔴 홍코너 라운드 승리 (청코너 기록 없음)';
    if (r.reason === 'same-time') return '빛처럼 동시! 다시 합니다.';
    var who = r.winner === 'red' ? '🔴 홍코너' : '🔵 청코너';
    var t = r.winner === 'red' ? r.redTime : r.blueTime;
    return who + ' 라운드 승리! ' + fixed2(t) + '초';
  }

  /* ---------- 팀 이어발차기 ----------
   * 한 팀의 상태: runner(1..teamSize) · currentHits(0..hitsPerRunner)
   *   switchUntil: 주자가 끝나고 다음 주자가 들어올 때까지의 대기(미트 흔들림 오인 방지)
   *   finishedAt : 마지막 주자가 완주한 시각(경기 종료)
   * 규칙 계산만 하고, 시간·소리·화면은 부르는 쪽(index.html)이 맡습니다.
   */
  function pickAllowed(list, v, dflt) {
    var n = typeof v === 'number' ? v : parseFloat(v);
    if (!isFinite(n)) return dflt;
    n = Math.floor(n);
    if (list.indexOf(n) >= 0) return n;
    var best = dflt, bestD = Infinity;
    for (var i = 0; i < list.length; i++) {
      var d = Math.abs(list[i] - n);
      if (d < bestD) { bestD = d; best = list[i]; }
    }
    return best;
  }
  function sanitizeRelayTeamSize(v) {
    if (v === undefined || v === null || v === '') return DEFAULTS.relayTeamSize;
    var n = Math.floor(num(v, DEFAULTS.relayTeamSize));
    return clamp(n, 1, 30);
  }
  function sanitizeRelayHits(v) {
    if (v === undefined || v === null || v === '') return DEFAULTS.relayHits;
    var n = Math.floor(num(v, DEFAULTS.relayHits));
    return clamp(n, 1, RELAY_MAX_HITS);
  }
  /* 인원 1명 = 1팀 협동 (센서 하나로 다 같이) */
  function relayIsCoop(teamSize) { return sanitizeRelayTeamSize(teamSize) === 1; }
  /* 목표 개수를 올리고 내릴 때의 걸음: 작을 땐 5, 100까지 10, 500까지 50, 그 위는 100 */
  function relayGoalStep(v) {
    var n = sanitizeRelayHits(v);
    if (n < 20) return 5;
    if (n < 100) return 10;
    if (n < 500) return 50;
    return 100;
  }
  /* 1팀 협동 이정표: 목표의 10% 단위 (작은 목표도 촘촘하게) */
  function relayMileStep(goal) {
    var g = sanitizeRelayHits(goal);
    if (g <= 50) return Math.max(1, Math.round(g / 5));
    if (g <= 200) return 25;
    if (g <= 500) return 50;
    return 100;
  }
  /* prev → cur 사이에 새로 넘은 이정표 값 (없으면 0) */
  function relayMilestone(prev, cur, goal) {
    var step = relayMileStep(goal);
    var a = Math.floor(Math.max(0, num(prev, 0)) / step);
    var b = Math.floor(Math.max(0, num(cur, 0)) / step);
    return b > a ? b * step : 0;
  }

  function normalizeRelayTeam(t) {
    var s = (t && typeof t === 'object') ? t : {};
    var out = {
      runner: Math.max(1, Math.floor(num(s.runner, 1))),
      currentHits: Math.max(0, Math.floor(num(s.currentHits, 0))),
      switchUntil: Math.max(0, num(s.switchUntil, 0)),
      finishedAt: Math.max(0, num(s.finishedAt, 0))
    };
    if (s.teamSize !== undefined) out.teamSize = sanitizeRelayTeamSize(s.teamSize);
    if (s.hitsPerRunner !== undefined) out.hitsPerRunner = sanitizeRelayHits(s.hitsPerRunner);
    return out;
  }
  function createRelayTeam(teamSize, hitsPerRunner) {
    var st = normalizeRelayTeam(null);
    st.teamSize = sanitizeRelayTeamSize(teamSize);
    st.hitsPerRunner = sanitizeRelayHits(hitsPerRunner);
    return st;
  }
  /* 발차기 1개를 반영합니다. 결과는 새 상태 + 이번 타격이 무엇을 끝냈는지.
   * counted=false 인 이유: 'cooldown'(교대 대기 중) · 'finished'(이미 완주)
   */
  function relayHit(team, now, opts) {
    var o = opts || {};
    var size = sanitizeRelayTeamSize(o.teamSize);
    var hits = sanitizeRelayHits(o.hitsPerRunner);
    var cd = Math.max(0, num(o.cooldownMs, RELAY_COOLDOWN_MS));
    var st = normalizeRelayTeam(team);
    var t = num(now, 0);
    var out = {
      team: st, counted: false, reason: '',
      runnerDone: false, finished: false, runnerFinished: 0,
      teamSize: size, hitsPerRunner: hits
    };
    if (st.finishedAt > 0) { out.reason = 'finished'; return out; }
    if (t < st.switchUntil) { out.reason = 'cooldown'; return out; }

    var next = {
      runner: Math.min(size, st.runner),
      currentHits: Math.min(hits, st.currentHits) + 1,
      switchUntil: st.switchUntil,
      finishedAt: 0,
      teamSize: size,
      hitsPerRunner: hits
    };
    out.counted = true;
    if (next.currentHits >= hits) {
      out.runnerFinished = next.runner;
      if (next.runner >= size) {
        next.currentHits = hits;
        next.finishedAt = t;
        out.finished = true;
      } else {
        next.runner = next.runner + 1;
        next.currentHits = 0;
        next.switchUntil = t + cd;
        out.runnerDone = true;
      }
    }
    out.team = next;
    return out;
  }
  /* 화면 표시용 진행률 */
  function relayProgress(team, opts) {
    var o = opts || {};
    var size = sanitizeRelayTeamSize(o.teamSize !== undefined ? o.teamSize : (team && team.teamSize));
    var hits = sanitizeRelayHits(o.hitsPerRunner !== undefined ? o.hitsPerRunner : (team && team.hitsPerRunner));
    var st = normalizeRelayTeam(team);
    var runner = Math.min(size, st.runner);
    var cur = Math.min(hits, st.currentHits);
    var finished = st.finishedAt > 0;
    var totalHits = (runner - 1) * hits + cur;
    var maxHits = size * hits;
    return {
      runner: runner, teamSize: size, currentHits: cur, hitsPerRunner: hits,
      totalHits: totalHits, maxHits: maxHits,
      doneRunners: finished ? size : Math.min(size - 1, runner - 1),
      finished: finished, finishedAt: st.finishedAt, switchUntil: st.switchUntil,
      runnerPercent: Math.round(clamp((cur / hits) * 100, 0, 100)),
      teamPercent: Math.round(clamp((totalHits / maxHits) * 100, 0, 100))
    };
  }
  function relayWinner(redTeam, blueTeam) {
    var r = Math.max(0, num(redTeam && redTeam.finishedAt, 0));
    var b = Math.max(0, num(blueTeam && blueTeam.finishedAt, 0));
    var done = !!(r || b);
    var winner = null, tie = false;
    if (done) {
      if (r && b) {
        if (r === b) { tie = true; winner = 'tie'; }
        else winner = r < b ? 'red' : 'blue';
      } else winner = r ? 'red' : 'blue';
    }
    return { winner: winner, tie: tie, done: done, redFinishedAt: r, blueFinishedAt: b };
  }
  /* 결과 문구: "🔴 홍코너 승리! 5명 완주 12.34초" */
  function describeRelay(result) {
    var r = result || {};
    if (r.winner !== 'red' && r.winner !== 'blue') return '아직 완주한 팀이 없습니다.';
    var who = r.winner === 'red' ? '🔴 홍코너' : '🔵 청코너';
    var el = finiteOrNull(r.elapsed);
    return who + ' 승리! ' + num(r.teamSize, DEFAULTS.relayTeamSize) + '명 완주 · ' + formatSeconds(el === null ? 0 : el) + '초';
  }

  /* ---------- 1팀 협동 (인원 1명 = 센서 하나로 다 같이) ----------
   * 한 팀 상태를 그대로 쓰되 인원 1명이면 교대가 없어 총 개수만 올라갑니다.
   * 홍·청 어느 센서로 차든 부르는 쪽이 한 줄로 모아 넘기면 됩니다.
   */
  function createRelayCoop(goal) { return createRelayTeam(1, goal); }
  function relayCoopHit(team, nowT, goal) {
    return relayHit(team, nowT, { teamSize: 1, hitsPerRunner: sanitizeRelayHits(goal), cooldownMs: 0 });
  }
  function relayCoopProgress(team, goal) {
    var p = relayProgress(team, { teamSize: 1, hitsPerRunner: sanitizeRelayHits(goal) });
    p.goal = p.maxHits;
    p.remain = Math.max(0, p.maxHits - p.totalHits);
    return p;
  }
  /* 결과 문구: "🎉 목표 500개 달성! · 47.85초" */
  function describeRelayCoop(result) {
    var r = result || {};
    var goal = sanitizeRelayHits(r.goal);
    var el = finiteOrNull(r.elapsed);
    return '🎉 목표 ' + goal + '개 달성! · ' + formatSeconds(el === null ? 0 : el) + '초';
  }

  /* ---------- 1팀 협동 제한 시간 ----------
   * 0(없음·무제한)이면 목표를 채울 때까지 계속하고,
   * 제한 시간을 정하면 그 시각에 목표를 못 채웠을 때 실패합니다.
   * 프리셋에 맞춰 반올림하지 않고 1~3,600초 임의의 정수를 그대로 씁니다.
   */
  function sanitizeCoopTimeLimit(v) {
    if (v === undefined || v === null || v === '') return DEFAULTS.relayTimeLimit;
    var s = String(v).trim();
    if (!s) return DEFAULTS.relayTimeLimit;
    if (/^(무제한|없음|unlimited|none|off)$/i.test(s)) return 0;
    var n = num(v, NaN);
    if (!isFinite(n) || n <= 0) return 0;
    return clamp(Math.round(n), 1, COOP_TIME_MAX);
  }
  /* 표시용: 0 → '없음' · 60 → '1분' · 90 → '1분30초' · 120 → '2분' · 75 → '1분15초' */
  function coopLimitLabel(sec) {
    var n = sanitizeCoopTimeLimit(sec);
    if (!n) return '무제한';
    var m = Math.floor(n / 60), r = n % 60;
    if (!m) return n + '초';
    return m + '분' + (r ? r + '초' : '');
  }
  /* 제한 시간이 끝나는 시각(ms). 무제한이거나 아직 시작 전이면 0 */
  function coopDeadline(startAt, timeLimit) {
    var limit = sanitizeCoopTimeLimit(timeLimit);
    var s = Math.max(0, num(startAt, 0));
    return (limit > 0 && s > 0) ? s + limit * 1000 : 0;
  }
  /* 남은 시간/경과 시간 계산 (화면·폰이 같은 숫자를 보도록 한곳에서)
   * opts: {timeLimit, startAt, now, finishedAt}
   *   clock     : 'M:SS' 남은 시간 (무제한이면 '0:00')
   *   urgent    : 남은 10초 이하 (빨간 강조)
   *   expired   : 제한 시간을 넘겼고 아직 완주 전
   */
  function coopTimeState(opts) {
    var o = opts || {};
    var limit = sanitizeCoopTimeLimit(o.timeLimit);
    var startAt = Math.max(0, num(o.startAt, 0));
    var finishedAt = Math.max(0, num(o.finishedAt, 0));
    var t = num(o.now, 0);
    var limitOn = limit > 0;
    var deadline = coopDeadline(startAt, limit);
    var endT = finishedAt > 0 ? finishedAt : t;
    var elapsed = startAt > 0 ? Math.max(0, (endT - startAt) / 1000) : 0;
    var remaining = limitOn ? Math.max(0, limit - elapsed) : 0;
    return {
      limit: limit, limitOn: limitOn, label: coopLimitLabel(limit),
      startAt: startAt, deadline: deadline,
      elapsed: round2(elapsed), remaining: round2(remaining),
      clock: formatClock(remaining * 1000),
      urgent: !!(limitOn && remaining <= 10),
      expired: !!(limitOn && deadline > 0 && finishedAt <= 0 && t >= deadline)
    };
  }
  /* 목표 달성 / 시간 초과 실패 판정 */
  function coopOutcome(opts) {
    var o = opts || {};
    var goal = sanitizeRelayHits(o.goal);
    var hits = clamp(Math.floor(num(o.hits, 0)), 0, goal);
    var limit = sanitizeCoopTimeLimit(o.timeLimit);
    var elapsed = Math.max(0, num(o.elapsed, 0));
    var done = hits >= goal;
    var timedOut = !done && limit > 0 && elapsed >= limit - 0.0001;
    return {
      goal: goal, hits: hits, remain: Math.max(0, goal - hits),
      limit: limit, limitOn: limit > 0, elapsed: round2(elapsed),
      success: done, fail: timedOut,
      status: done ? 'success' : (timedOut ? 'fail' : 'running')
    };
  }
  /* 실패 문구: "😢 시간 초과! 실패... · 달성 380 / 500개 (남은 120개)" */
  function describeRelayCoopFail(result) {
    var r = result || {};
    var goal = sanitizeRelayHits(r.goal);
    var hits = clamp(Math.floor(num(r.hits, 0)), 0, goal);
    return '😢 시간 초과! 실패... · 달성 ' + hits + ' / ' + goal + '개 (남은 ' + Math.max(0, goal - hits) + '개)';
  }
  /* 실패 안내 음성 */
  function coopFailSpeech() { return '시간 종료! 아쉽지만 실패!'; }

  /* ---------- 🙋 1인 단독 (센서 1개) ----------
   * ⚡ 스피드 · 🎯 반응속도 · ⏱️ 타임어택에서 센서가 1개만 연결되면
   * 홍·청 좌우 분할을 숨기고 가운데 큰 1인 화면으로 바꿉니다.
   * 화면 방식은 '자동'(센서를 보고 알아서) / '1인' / '2인' 셋 중에서 고릅니다.
   */
  var SOLO_MODES = [MODE.SPEED, MODE.REACTION, MODE.TARGET];
  function soloSupported(mode) { return SOLO_MODES.indexOf(mode) >= 0; }
  /* 화면 방식 고정값: ''(자동) · 'solo'(1인) · 'versus'(2인) */
  function sanitizeSoloLock(v) { return (v === 'solo' || v === 'versus') ? v : ''; }
  /* 센서가 정확히 1개만 살아 있고, 다른 쪽은 한 번도 연결된 적이 없을 때만 1인 단독.
   * 둘 다 연결됐다가 하나가 꺼진 경우(잠깐 끊김)는 2인 대결을 유지합니다. */
  function soloFromSensors(redAlive, blueAlive, redSeen, blueSeen) {
    var r = !!redAlive, b = !!blueAlive;
    if (r === b) return false;
    return !(r ? !!blueSeen : !!redSeen);
  }
  /* 1인 화면에서는 홍·청 어느 센서로 차든 한 사람 기록으로 합칩니다. */
  function countHitsBoth(redHits, blueHits, startAt, endAt, graceMs, startGraceMs) {
    return countHits(redHits, startAt, endAt, graceMs, startGraceMs) +
           countHits(blueHits, startAt, endAt, graceMs, startGraceMs);
  }
  /* 1인 스피드 결과 문구: "🙋 30초 동안 87개!" */
  function describeSoloSpeed(hits, duration) {
    var d = Math.max(1, Math.floor(num(duration, DEFAULTS.speedDuration)));
    return '🙋 ' + d + '초 동안 ' + Math.max(0, Math.floor(num(hits, 0))) + '개!';
  }
  /* 1인 반응속도 최고 기록: 더 빠른(작은) 기록을 남깁니다. 없으면 null */
  /* 1인 반응속도 최고 기록: 더 빠른(작은) 기록을 남깁니다. 없으면 null
   * 반응속도는 0.001초(밀리초)까지 살려 두고, 화면에는 소수 둘째 자리로 보여 줍니다. */
  function soloBestTime(prev, cur) {
    var a = finiteOrNull(prev), b = finiteOrNull(cur);
    if (a !== null && a <= 0) a = null;
    if (b !== null && b <= 0) b = null;
    var ms = function (v) { return Math.round(v * 1000) / 1000; };
    if (a === null) return b === null ? null : ms(b);
    if (b === null) return ms(a);
    return ms(Math.min(a, b));
  }
  /* 1인 스피드 최고 기록: 더 많은(큰) 개수를 남깁니다. */
  function soloBestHits(prev, cur) {
    return Math.max(0, Math.floor(num(prev, 0)), Math.floor(num(cur, 0)));
  }
  /* 1인 타임어택 정밀도 평가 (오차의 절댓값 기준) */
  function targetRating(diff) {
    var d = finiteOrNull(diff);
    if (d === null) return { level: 'none', emoji: '—', text: '기록 없음' };
    d = Math.abs(d);
    if (d <= 0.03) return { level: 'perfect', emoji: '🏆', text: '완벽해요!' };
    if (d <= 0.10) return { level: 'great', emoji: '🎯', text: '정말 정확해요!' };
    if (d <= 0.25) return { level: 'good', emoji: '👍', text: '잘했어요!' };
    if (d <= 0.50) return { level: 'ok', emoji: '🙂', text: '조금 아쉬워요' };
    if (d <= 1.00) return { level: 'weak', emoji: '😅', text: '아쉬워요' };
    return { level: 'far', emoji: '💨', text: '다시 도전!' };
  }
  /* 부호 있는 오차 표시: +0.12 / -0.08 / 0.00 */
  function signedDiff(hitTime, targetTime) {
    var h = finiteOrNull(hitTime), t = finiteOrNull(targetTime);
    if (h === null || t === null) return null;
    var d = round2(h - t);
    if (d > 0) return '+' + fixed2(d);
    if (d < 0) return '-' + fixed2(Math.abs(d));
    return '0.00';
  }

  /* ---------- 🏃 발차기 러닝 (러닝 레이스) ----------
   * 발차기 1번 = 캐릭터가 앞으로 한 걸음. 정해 놓은 목표 개수를 채우면 결승선 통과!
   * ▸ 센서 1개(또는 1인 선택): 한 트랙에서 혼자 결승선까지
   * ▸ 센서 2개(또는 2인 선택): 홍·청이 위·아래 레인에서 동시에 달려 먼저 들어온 쪽 승리
   * 목표의 약 80%에 가까워지면 오른쪽 멀리서 결승선이 나타나 점점 가까워집니다.
   */
  var RUN_GOAL_MIN = 1;
  var RUN_GOAL_MAX = 1000;
  var RUN_GOAL_DEFAULT = 50;
  var RUN_FINISH_PCT = 80;          /* 이 진행률부터 결승선이 보입니다 (목표의 80%) */

  function sanitizeRunGoal(v) {
    if (v === undefined || v === null || v === '') return RUN_GOAL_DEFAULT;
    var n = num(v, NaN);
    if (!isFinite(n)) return RUN_GOAL_DEFAULT;
    return clamp(Math.floor(n), RUN_GOAL_MIN, RUN_GOAL_MAX);
  }
  /* 목표 개수 올리고 내릴 때 걸음: 20 미만 1, 50 미만 5, 100 미만 10, 500 미만 50, 그 위 100 */
  function runGoalStep(v) {
    var n = sanitizeRunGoal(v);
    if (n < 20) return 5;
    if (n < 100) return 10;
    if (n < 500) return 50;
    return 100;
  }
  /* 결승선이 나타나기 시작하는 개수 (목표의 80%, 최소 1개) */
  function runFinishAt(goal) {
    var g = sanitizeRunGoal(goal);
    return Math.max(1, Math.ceil(g * RUN_FINISH_PCT / 100));
  }
  /* 진행 상태: 개수 → 퍼센트·남은 개수·결승선 표시 여부 */
  function runProgress(hits, goal) {
    var g = sanitizeRunGoal(goal);
    var h = clamp(Math.floor(num(hits, 0)), 0, g);
    var pctRaw = g > 0 ? (h / g) * 100 : 0;
    return {
      hits: h, goal: g,
      pct: Math.round(clamp(pctRaw, 0, 100)),
      pctRaw: round2(pctRaw),
      remain: Math.max(0, g - h),
      finishAt: runFinishAt(g),
      finishLineOn: pctRaw >= RUN_FINISH_PCT,
      finished: h >= g
    };
  }
  /* 결승선 위치 0~1 (0 = 오른쪽 멀리, 1 = 캐릭터 바로 앞). 80% 전이면 -1 */
  function runFinishFrac(hits, goal) {
    var p = runProgress(hits, goal);
    if (!p.finishLineOn) return -1;
    if (p.finished) return 1;
    return clamp((p.pctRaw - RUN_FINISH_PCT) / (100 - RUN_FINISH_PCT), 0, 1);
  }
  /* 발차기 속도(초당 몇 번) → 달리기 단계 0(서 있음)~3(전력 질주) */
  function runSpeedLevel(kicksPerSec) {
    var k = Math.max(0, num(kicksPerSec, 0));
    if (k <= 0.15) return 0;
    if (k < 1.2) return 1;
    if (k < 2.4) return 2;
    return 3;
  }
  /* 먼저 목표를 채운 쪽이 승리. 한 명(1인 단독)도 같은 함수를 씁니다. */
  function runWinner(redHits, blueHits, goal) {
    var g = sanitizeRunGoal(goal);
    var r = clamp(Math.floor(num(redHits, 0)), 0, g);
    var b = clamp(Math.floor(num(blueHits, 0)), 0, g);
    var rd = r >= g, bd = b >= g;
    var winner = 'none', tie = false;
    if (rd || bd) {
      if (rd && bd) { winner = 'tie'; tie = true; }
      else winner = rd ? 'red' : 'blue';
    }
    return { winner: winner, tie: tie, done: rd || bd, redHits: r, blueHits: b, goal: g, redDone: rd, blueDone: bd };
  }
  /* 결과 문구: "🏁 🔴 홍코너 완주! 47 / 50개 · 21.35초" */
  function describeRun(result) {
    var r = result || {};
    var g = sanitizeRunGoal(r.goal);
    var el = finiteOrNull(r.elapsed);
    var time = el === null ? '' : ' · ' + formatSeconds(el) + '초';
    if (r.fail) {
      return '😢 시간 초과! ' + clamp(Math.floor(num(r.hits, 0)), 0, g) + ' / ' + g + '개 · 결승선까지 ' +
        Math.max(0, g - Math.floor(num(r.hits, 0))) + '개 남았어요';
    }
    if (r.solo) return '🏁 완주! ' + g + '개' + time;
    if (r.winner === 'red' || r.winner === 'blue') {
      return '🏁 ' + (r.winner === 'red' ? '🔴 홍코너' : '🔵 청코너') + ' 완주! ' +
        g + '개' + time;
    }
    return '🏁 완주! ' + g + '개' + time;
  }

  /* ---------- 🎈 풍선 터트리기 ---------
   * 하단 화살대가 좌우로 흔들리고, 발차기(센서·화면 터치) 타이밍에 그 각도로 화살이 날아갑니다.
   * 풍선마다 점수가 적혀 있고, 폭탄 풍선은 감점·속도업 같은 방해를 답니다.
   * 시간은 관리하기 쉽게 10초·30초·1분 세 가지만 씁니다. 결과는 시간대별 랭킹으로 쌓입니다.
   */
  var BALLOON_DURATIONS = [10, 30, 60];
  var BALLOON_SCORE_MIN = -100000;
  var BALLOON_SCORE_MAX = 100000;
  /* 풍선 종류 표
   *   kind  score = 점수 풍선 · bomb = 폭탄(감점·속도업) · item = 3발 화살 · time = 시간 감소
   *   weight = 나올 확률 무게 · seconds = 효과가 이어지는 시간
   * 폭탄은 풍선 위에 빨간 글씨로 적습니다. (감점 -200/-300, 방해 '속도업') */
  var BALLOON_TYPES = {
    green:    { key: 'green',    kind: 'score', score: 100,  weight: 28, label: '+100',    color: '#35e08a' },
    blue:     { key: 'blue',     kind: 'score', score: 200,  weight: 24, label: '+200',    color: '#2f8bff' },
    red:      { key: 'red',      kind: 'score', score: 300,  weight: 20, label: '+300',    color: '#ff2e55' },
    /* 💣 v101 폭탄 밸런스 — 폭탄이 한 판에 5개씩 나와 게임이 막히던 문제로 폭탄 무게를 내렸습니다.
     *   전체 스폰 중 폭탄 비중 약 16% (v100 은 약 31%) · 화면 동시 폭탄 상한은 BALLOON_BOMB_MAX */
    bomb200:  { key: 'bomb200',  kind: 'bomb',  score: -200, weight: 5,  label: '-200',    color: '#2a2f45', seconds: 0 },
    bomb300:  { key: 'bomb300',  kind: 'bomb',  score: -300, weight: 3,  label: '-300',    color: '#20243a', seconds: 0 },
    /* ⏱️ v105 — 아이템·속도업 지속 시간을 모두 5초로 맞췄습니다 (유도 8→5 · 속사 7→5 · 속도업 6→5) */
    speedup:  { key: 'speedup',  kind: 'bomb',  score: 0,    weight: 3,  label: '속도업',  color: '#2a2f45', seconds: 5 },
    /* ↔ v101 — '좌우로!' 폭탄: 5초 동안 활 발사대가 바닥에서 크게(반폭 ~37% 화면) 좌우로 왕복합니다 */
    movebomb: { key: 'movebomb', kind: 'bomb',  score: 0,    weight: 3,  label: '좌우로!', color: '#2a2f45', seconds: 5 },
    /* 🏹 v98 — 3발 화살이 너무 자주 나와 보너스 느낌이 없었습니다. 무게 6(약 6%) → 2(약 2%, 1/3 수준)
     * 🎁 v101 — 아이템 풍선(3발·유도·속사)은 모두 같은 노란색(골드)으로 통일하고 이모지·글씨로 구분합니다 */
    triple:   { key: 'triple',   kind: 'item',  score: 0,    weight: 2,  label: '3발 화살', color: '#f0b400', icon: '🏹', seconds: 8 },
    /* ⚡ 속사 — 맞히면 5초 동안 재장전 0.08초 (3발·유도 화살과 같은 보너스 희귀도)
     * ⏱️ v105 — 7초 → 5초 (아이들이 한 판에 여러 번 쓰도록 짧게) */
    rapid:    { key: 'rapid',    kind: 'item',  score: 0,    weight: 2,  label: '속사',     color: '#f0b400', icon: '⚡', seconds: 5 },
    /* 🏹 v100 — 유도 화살 아이템: 맞히면 폭탄을 피해 목표 풍선으로 곡선 유도
     *   · 3발 화살과 같은 보너스 희귀도 · 화면에 동시에 1개 · 30초·1분 판에서만
     * ⏱️ v105 — 8초 → 5초 (3발 화살만 8초 그대로) */
    guide:    { key: 'guide',    kind: 'item',  score: 0,    weight: 2,  label: '유도 화살', color: '#f0b400', icon: '🎯', seconds: 5 },
    /* 🔍 v107 — 대왕 풍선: 맞히면 5초 동안 '점수 풍선'만 1.5배로 커집니다 (폭탄은 그대로!)
     *   · 노란 아이템 풍선 규칙 그대로 — 같은 골드색 + 글씨 없이 그림만 */
    big:      { key: 'big',      kind: 'item',  score: 0,    weight: 2,  label: '대왕 풍선', color: '#f0b400', icon: '🔍', seconds: 5 },
    timebomb: { key: 'timebomb', kind: 'time',  score: 0,    weight: 2,  label: '-3초',    color: '#20243a', seconds: 3 }
  };
  var BALLOON_TYPE_ORDER = ['green', 'blue', 'red', 'bomb200', 'bomb300', 'speedup', 'movebomb', 'triple', 'guide', 'rapid', 'big', 'timebomb'];
  /* 화살이 절대 맞히지 않아야 하는 풍선 (유도 화살 모드) */
  var BALLOON_DODGE_KINDS = { bomb: 1, time: 1 };
  /* 속도업일 때 화살대가 흔들리는 배속 */
  var BALLOON_SPEEDUP_MULT = 2.0;
  /* 🔍 v107 — 대왕 풍선: 점수 풍선 반지름 배율(1.5배) · 지속 시간(5초)
   *   ▸ 폭탄·아이템 풍선은 절대 커지지 않습니다 (화면에 섞여 있을 때 크기로 구분되게) */
  var BALLOON_BIG_MULT = 1.5;
  var BALLOON_BIG_MS = 5000;
  /* -3초 폭탄은 30초·1분 판에서만 나옵니다 (10초 판에서는 3초가 너무 큽니다) */
  var BALLOON_TIME_BOMB_MIN_DUR = 30;

  function sanitizeBalloonDuration(v) {
    if (v === undefined || v === null || v === '') return DEFAULTS.balloonDuration;
    return pickAllowed(BALLOON_DURATIONS, v, DEFAULTS.balloonDuration);
  }
  function balloonDurationLabel(sec) {
    var n = sanitizeBalloonDuration(sec);
    return n === 60 ? '1분' : n + '초';
  }
  function balloonType(key) { return BALLOON_TYPES[key] || BALLOON_TYPES.green; }
  /* 🎈 v101 — 화살대 흔들림 속도 — 입구에서 '느림 · 보통 · 빠름' 중에 고릅니다.
   *   배율은 '보통'을 1로 본 상대 속도 (느림 ≈ 0.68배 · 빠름 ≈ 1.5배).
   *   '속도업' 폭탄은 고른 속도에 2배를 곱해 더 빨라집니다. */
  var BALLOON_SWINGS = ['slow', 'normal', 'fast'];
  var BALLOON_SWING_MULT = { slow: 0.68, normal: 1, fast: 1.5 };
  var BALLOON_SWING_LABEL = { slow: '느림', normal: '보통', fast: '빠름' };
  function sanitizeBalloonSwing(v) {
    var s = String(v === undefined || v === null ? '' : v).toLowerCase();
    return BALLOON_SWINGS.indexOf(s) >= 0 ? s : DEFAULTS.balloonSwing;
  }
  function balloonSwingMult(v) { return BALLOON_SWING_MULT[sanitizeBalloonSwing(v)]; }
  function balloonSwingLabel(v) { return BALLOON_SWING_LABEL[sanitizeBalloonSwing(v)]; }
  /* 💣 v101 — 화면에 동시에 떠 있을 수 있는 폭탄 수
   *   1인 도전 2개 · 청홍 대결 코너당 1개 (코너 6개 중 폭탄 1개) */
  var BALLOON_BOMB_MAX = { solo: 2, versus: 1 };
  function balloonBombMax(mode) {
    return sanitizeBalloonMode(mode) === 'versus' ? BALLOON_BOMB_MAX.versus : BALLOON_BOMB_MAX.solo;
  }
  /* 동시 개수 상한에 함께 세는 '방해 풍선' — 검은 폭탄(감점·속도업·좌우로!)과 -3초.
   *   화면에 까만 폭탄이 몇 개씩 쌓이던 문제라, 눈에 폭탄으로 보이는 것은 다 함께 셉니다. */
  function balloonBombish(t) { return !!t && (t.kind === 'bomb' || t.kind === 'time'); }
  /* 🔍 v107 — 대왕 풍선 효과 중 풍선 반지름 배율
   *   · kind==='score' 만 1.5배 · 폭탄·-3초·아이템 풍선은 그대로(1)
   *   · grow 는 0~1 (켜질 때 220ms 커지고, 끝나기 300ms 전부터 줄어드는 부드러운 값) */
  function balloonBigScale(active, kind, grow) {
    if (!active || kind !== 'score') return 1;
    var g = clamp(num(grow, 1), 0, 1);
    return 1 + (BALLOON_BIG_MULT - 1) * g;
  }
  /* 💣 v102 — 폭탄 풍선 도화선 (5초 자동 소멸)
   *   폭탄이 점수 풍선 앞길을 막고 있으면 아무도 안 맞히고 피해 다녀 그 구역이 계속 막힙니다.
   *   그래서 풍선이 자리를 잡고 5초 동안 맞지 않으면 감점·페널티 없이 스스로 사라집니다.
   *   마지막 1.3초는 도화선 불꽃이 커지고 풍선 테두리가 은은하게 깜빡여 곧 사라짐을 알립니다. */
  var BALLOON_BOMB_FUSE_MS = 5000;
  var BALLOON_BOMB_FUSE_WARN_MS = 1300;
  /* 도화선이 타기 시작하는 시각 — 화면에 안착한 순간 (위에서 내려오는 중이면 다 내려온 때).
   *   ▸ 경기 시작 전(이름·학년 고르는 대기 화면)에 떠 있던 시간은 세지 않습니다.
   *     startAt 이 더 늦으면 그때부터 셉니다. */
  function balloonBombFuseStart(b, startAt) {
    var settle = num(b && b.born, 0) + Math.max(0, num(b && b.fallDur, 0));
    var s = num(startAt, 0);
    return s > settle ? s : settle;
  }
  /* 남은 도화선 — 폭탄이 아니면 null
   *   { start, leftMs, expired, warning, ratio } (ratio 1 → 0) */
  function balloonBombFuse(b, t, startAt) {
    if (!balloonBombish(b && b.type)) return null;
    var start = balloonBombFuseStart(b, startAt);
    var left = start + BALLOON_BOMB_FUSE_MS - num(t, 0);
    return {
      start: start,
      leftMs: clamp(left, 0, BALLOON_BOMB_FUSE_MS),
      expired: left <= 0,
      warning: left > 0 && left <= BALLOON_BOMB_FUSE_WARN_MS,
      ratio: clamp(left / BALLOON_BOMB_FUSE_MS, 0, 1)
    };
  }
  /* 그 판에 나올 수 있는 풍선 목록 (-3초 폭탄·유도 화살은 30초 이상 판에서만) */
  function balloonTypePool(duration) {
    var d = sanitizeBalloonDuration(duration);
    var out = [];
    for (var i = 0; i < BALLOON_TYPE_ORDER.length; i++) {
      var t = BALLOON_TYPES[BALLOON_TYPE_ORDER[i]];
      if (t.key === 'timebomb' && d < BALLOON_TIME_BOMB_MIN_DUR) continue;
      if (t.key === 'guide' && d < BALLOON_TIME_BOMB_MIN_DUR) continue;
      out.push(t);
    }
    return out;
  }
  /* rand(0~1) 하나로 풍선 종류를 뽑습니다 — 같은 rand 면 언제나 같은 종류(검증용)
   * 🏹 v98 — allowTriple=false 면 3발 화살을 빼고 뽑습니다.
   *   화면에 3발 화살이 이미 떠 있을 때 부르면 한 번에 2개 이상 뜨지 않습니다.
   * 🎯 v100 — allowGuide=false 면 유도 화살도 같은 방식으로 뺍니다. */
  function balloonPickType(rand, duration, allowTriple, allowGuide, allowRapid, allowBomb, allowBig) {
    var pool = balloonTypePool(duration);
    var usable = [], total = 0, i;
    var allow = allowTriple !== false;
    var allowG = allowGuide !== false;
    var allowR = allowRapid !== false;
    var allowB = allowBomb !== false;
    var allowBg = allowBig !== false;
    for (i = 0; i < pool.length; i++) {
      if (!allow && pool[i].key === 'triple') continue;
      if (!allowG && pool[i].key === 'guide') continue;
      if (!allowR && pool[i].key === 'rapid') continue;
      if (!allowBg && pool[i].key === 'big') continue;
      if (!allowB && balloonBombish(pool[i])) continue;
      usable.push(pool[i]);
    }
    if (!usable.length) return pool[pool.length - 1];
    for (i = 0; i < usable.length; i++) total += usable[i].weight;
    var r = clamp(num(rand, 0), 0, 0.9999999) * total;
    for (i = 0; i < usable.length; i++) {
      r -= usable[i].weight;
      if (r < 0) return usable[i];
    }
    return usable[usable.length - 1];
  }
  /* 점수는 마이너스까지 내려갈 수 있습니다 (폭탄 감점) */
  function sanitizeBalloonScore(v) {
    var n = num(v, 0);
    if (!isFinite(n)) return 0;
    return clamp(Math.round(n), BALLOON_SCORE_MIN, BALLOON_SCORE_MAX);
  }
  function balloonScoreLabel(v) {
    var n = sanitizeBalloonScore(v);
    return (n > 0 ? '+' : '') + n;
  }
  /* 랭킹용 점수 글씨 — 3500 → '3,500' · -300 → '-300' (천 단위 쉼표) */
  function balloonScoreText(v) {
    var n = sanitizeBalloonScore(v);
    var s = String(Math.abs(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return (n < 0 ? '-' : '') + s;
  }
  /* 등수 글씨 — 1 → '1등' (점수와 붙어 '1 3500' 처럼 헷갈리지 않게) */
  function balloonRankText(rank) {
    var n = Math.max(1, Math.round(num(rank, 1)));
    return n + '등';
  }
  /* 발사 뒤 재장전까지 기다리는 시간 — 풍선을 맞혀도 바로 연타되지 않게
   * v107: 0.5초 → 1.0초. 연속으로 차면 거의 연타처럼 보여 발사 타이밍을 한 박자 늦췄습니다. */
  var BALLOON_RELOAD_MS = 1000;
  /* ⚡ 속사 — 5초 동안(v105) 재장전이 0.22초로 줄어 연속 발사 (v107: 0.08 → 0.22초) */
  var BALLOON_RAPID_RELOAD_MS = 220;
  /* ⚔️ 청홍 대결 — 화면을 좌(홍)/우(청) 두 코너로 나눠 서로 따로 쏩니다.
   * 모드는 'solo'(👤 1인 도전) · 'versus'(⚔️ 청홍 대결) 둘뿐입니다. */
  var BALLOON_MODES = ['solo', 'versus'];
  function sanitizeBalloonMode(v) {
    return String(v || '').toLowerCase() === 'versus' ? 'versus' : 'solo';
  }
  function balloonModeLabel(v) {
    return sanitizeBalloonMode(v) === 'versus' ? '⚔️ 청홍 대결' : '👤 1인 도전';
  }
  /* 팀 이름 — 앞뒤 공백·꺾쇠를 지우고 8자까지. 비면 홍팀/청팀 */
  function sanitizeBalloonTeam(v, fallback) {
    var s = String(v === undefined || v === null ? '' : v).replace(/[<>]/g, '').trim().slice(0, 8);
    return s || String(fallback || '');
  }
  /* 점수 비교 — 'red' · 'blue' · 'draw' */
  function balloonWinner(red, blue) {
    var r = sanitizeBalloonScore(red), b = sanitizeBalloonScore(blue);
    return r > b ? 'red' : (b > r ? 'blue' : 'draw');
  }
  /* 화면 나누기 — 가로가 길면 좌우('v'), 세로로 길면 상하('h').
   * 모바일 390 처럼 좁고 긴 화면에서는 상·하로 나눠야 활을 쏠 자리가 넓습니다. */
  function balloonSplit(w, h) {
    var ww = Math.max(1, num(w, 1)), hh = Math.max(1, num(h, 1));
    return (ww / hh) >= 1.02 ? 'v' : 'h';
  }
  /* 3발 화살이 퍼지는 각도(도) — 너무 넓지 않게 ±9도 */
  var BALLOON_TRIPLE_SPREAD_DEG = 9;
  function balloonTripleAngles(baseDeg) {
    var b = num(baseDeg, 0);
    return [b - BALLOON_TRIPLE_SPREAD_DEG, b, b + BALLOON_TRIPLE_SPREAD_DEG];
  }

  /* 🎈 랭킹 기록 한 줄 — 이름·학년·점수·시도한 시간·시각 */
  function normalizeBalloonEntries(entries) {
    var out = [];
    if (!entries || typeof entries !== 'object') return out;
    function push(key, item) {
      if (!item || typeof item !== 'object') return;
      var sc = finiteOrNull(item.score);
      if (sc === null) sc = finiteOrNull(item.hits);
      if (sc === null) return;
      var name = String(item.name === undefined || item.name === null ? '' : item.name).trim();
      out.push({
        id: String(item.id || key || ('#' + out.length)),
        name: name.slice(0, 12) || '이름없음',
        grade: sanitizeGrade(item.grade),
        score: sanitizeBalloonScore(sc),
        duration: sanitizeBalloonDuration(item.duration),
        at: num(item.at, 0)
      });
    }
    if (Object.prototype.toString.call(entries) === '[object Array]') {
      for (var i = 0; i < entries.length; i++) push('#' + i, entries[i]);
    } else {
      Object.keys(entries).forEach(function (k) { push(k, entries[k]); });
    }
    return out;
  }
  /* 점수 높은 순 → 먼저 기록한 순. 같은 점수는 '공동 순위'(1,1,3,4…) */
  function balloonLeaderboard(entries, opts) {
    var o = opts || {};
    var grade = sanitizeGrade(o.grade);
    var rows = normalizeBalloonEntries(entries);
    if (grade) rows = rows.filter(function (r) { return r.grade === grade; });
    rows.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      if (a.at !== b.at) return a.at - b.at;
      if (a.name !== b.name) return a.name < b.name ? -1 : 1;
      return 0;
    });
    var out = [], i = 0;
    while (i < rows.length) {
      var start = i; i++;
      while (i < rows.length && rows[i].score === rows[start].score) i++;
      for (var j = start; j < i; j++) {
        out.push({
          id: rows[j].id, name: rows[j].name, grade: rows[j].grade, score: rows[j].score,
          duration: rows[j].duration, at: rows[j].at,
          rank: start + 1, medal: medalForRank(start + 1), shared: (i - start) > 1, tieCount: i - start
        });
      }
    }
    var limit = Math.max(0, Math.floor(num(o.limit, 0)));
    return {
      rows: limit > 0 ? out.slice(0, limit) : out,
      total: out.length,
      topScore: out.length ? out[0].score : 0,
      grade: grade
    };
  }
  /* 내 점수가 전체에서 몇 등인지 (동점이면 그 등수) */
  function balloonRankOf(entries, score, opts) {
    var board = balloonLeaderboard(entries, opts);
    var s = sanitizeBalloonScore(score);
    for (var i = 0; i < board.rows.length; i++) {
      if (board.rows[i].score <= s) return board.rows[i].rank;
    }
    return board.rows.length + 1;
  }

  /* ---------- 스피드 랭킹 ----------
   * 한 명씩 도전해서 시간대(10·15·20·30·45·60·90초)별로 기록을 겨룹니다.
   * 같은 개수는 '공동 순위'로 묶고, 다음 사람은 그만큼 건너뜁니다. (1,1,3,4…) —
   *   동점 1등 두 명 → 둘 다 금메달, 그 다음 사람은 3등(동메달).
   */
  function sanitizeRankingDuration(v) {
    if (v === undefined || v === null || v === '') return DEFAULTS.rankingDuration;
    return pickAllowed(RANKING_DURATIONS, v, DEFAULTS.rankingDuration);
  }
  function sanitizeRankingCorner(v) { return v === 'blue' ? 'blue' : 'red'; }
  /* ⚡ 스피드 발차기의 '🏆 랭킹 기록' 스위치. 켜면 이번 경기가 랭킹 도전이 됩니다. */
  function sanitizeRankRecord(v) {
    if (v === undefined || v === null || v === '') return DEFAULTS.rankRecord;
    if (typeof v === 'boolean') return v;
    if (typeof v === 'number') return v !== 0;
    var s = String(v).trim().toLowerCase();
    return s === '1' || s === 'true' || s === 'on' || s === 'yes' || s === 'y';
  }
  /* 시간 이름은 ⚡ 스피드 발차기의 선택 버튼과 똑같이 씁니다. (60초 → '60초', 90초 → '1분30초') */
  function rankDurationLabel(sec) {
    var n = Math.max(0, Math.floor(num(sec, DEFAULTS.rankingDuration)));
    if (n === 60) return '1분';
    if (n === 90) return '1분30초';
    return n + '초';
  }
  /* 학년 입력을 14단계 중 하나로 바로 맞춥니다. (점프픽과 같은 규칙)
   * 0·유·유치·유치부·유치원 → 유치부 / 1~6·초1~초6·초등6 → N학년 / 6학년 → 6학년
   * 중1~중3 → 중N (중·중등 → 중1) / 고1~고3 → 고N (고·고등 → 고1) / 성인·어른·대학생 → 성인
   * 옛 기록의 '6·중고' 는 새 단계로 나눌 수 없어 그대로 '6·중고' 로 남깁니다(기록 보존).
   * 옛 기록처럼 학년이 없으면 ''입니다. */
  function normalizeGrade(raw) {
    var s = String(raw === undefined || raw === null ? '' : raw).trim();
    if (!s) return '';
    var c = s.replace(/\s+/g, '').replace(/학년/g, '');
    if (c === '6·중고' || c === '6중고' || c === '6·중고등' || c === '6중고등') return '6·중고';
    c = c.replace(/^초등학교/, '초').replace(/^초등/, '초')
         .replace(/^중학교/, '중').replace(/^고등학교/, '고').replace(/^고등/, '고');
    /* 🎓 5세·6세·7세 — 유치부는 나이로 나눠 고릅니다 (5세 · 6살 · 유5 · 유치부7세 · 만6세 모두) */
    if (/^(?:만|유|유치|유치부)?[5-7](?:세|살)$/.test(c) || /^(?:만|유|유치|유치부)[5-7]$/.test(c)) {
      return c.replace(/^(?:만|유치부|유치|유)/, '').replace(/살$/, '세').charAt(0) + '세';
    }
    if (/^(0|유|유치|유치부|유치원|유아|미취학)$/.test(c)) return '유치부';   /* 옛 기록·옛 설정 호환 */
    if (/^초?[1-6]$/.test(c)) return c.replace(/^초/, '') + '학년';
    if (/^중[1-3]$/.test(c)) return c;
    if (/^(중|중등|중등부|중학교|중학생|중고|중고등|중고생)$/.test(c)) return '중1';
    if (/^고[1-3]$/.test(c)) return c;
    if (/^(고|고등|고등부|고등학생)$/.test(c)) return '고1';
    if (/^(성인|성인부|어른|일반|대학생)$/.test(c)) return '성인';
    return '';
  }
  function sanitizeGrade(v) { return normalizeGrade(v); }
  function gradeLabel(v) {
    var g = sanitizeGrade(v);
    return g || '학년없음';
  }
  /* 새로 고르는 학년/나이 — 새 16단계 안의 값일 때만 그대로 쓰고, 옛 값('6·중고' 등)은 기본값으로 되돌립니다. */
  function activeGrade(raw, fallback) {
    var g = normalizeGrade(raw);
    return GRADES.indexOf(g) >= 0 ? g : (fallback || '1학년');
  }
  /* 화면 선택칸에 남길 학년/나이 — 새 16단계 + 옛 '유치부' 설정값은 그대로 둡니다
   * (기기에 유치부로 저장해 둔 값이 조용히 1학년으로 바뀌지 않게 — 교사가 5·6·7세 중에 고를 수 있음) */
  function keepGrade(raw, fallback) {
    var g = normalizeGrade(raw);
    return (GRADES.indexOf(g) >= 0 || LEGACY_GRADES.indexOf(g) >= 0) ? g : (fallback || '1학년');
  }
  /* 학년 필터 칸 목록 — 전체 칸은 화면에서 따로 붙이고, 여기는 16단계 + (옛 기록이 있을 때만) 옛 '유치부'·'6·중고' 칸 */
  function gradeFilters(entries) {
    var seen = {};
    function mark(it) {
      if (!it || typeof it !== 'object') return;
      var g = sanitizeGrade(it.grade);
      if (g) seen[g] = 1;
    }
    if (Object.prototype.toString.call(entries) === '[object Array]') {
      for (var i = 0; i < entries.length; i++) mark(entries[i]);
    } else if (entries && typeof entries === 'object') {
      Object.keys(entries).forEach(function (k) { mark(entries[k]); });
    }
    var extra = LEGACY_GRADES.filter(function (g) { return seen[g]; });
    /* 옛 '유치부' 기록이 있으면 7세 바로 뒤에, '6·중고' 는 맨 끝에 — 기록이 있을 때만 */
    var front = extra.indexOf('유치부') >= 0 ? ['유치부'] : [];
    var back = extra.filter(function (g) { return g !== '유치부'; });
    return GRADES.slice(0, 3).concat(front, GRADES.slice(3), back);
  }
  /* 기록 목록은 Firebase 객체(map)와 배열 둘 다 받습니다. */
  function normalizeRankEntries(entries) {
    var out = [];
    if (!entries || typeof entries !== 'object') return out;
    function push(key, item) {
      if (!item || typeof item !== 'object') return;
      var h = finiteOrNull(item.hits);
      if (h === null || h < 0) return;
      var name = String(item.name === undefined || item.name === null ? '' : item.name).trim();
      out.push({
        id: String(item.id || key || ('#' + out.length)),
        name: name.slice(0, 20) || '이름없음',
        grade: sanitizeGrade(item.grade),
        hits: Math.floor(h),
        at: num(item.at, 0),
        corner: item.corner === 'blue' ? 'blue' : (item.corner === 'red' ? 'red' : '')
      });
    }
    if (Object.prototype.toString.call(entries) === '[object Array]') {
      for (var i = 0; i < entries.length; i++) push('#' + i, entries[i]);
    } else {
      Object.keys(entries).forEach(function (k) { push(k, entries[k]); });
    }
    return out;
  }
  function medalForRank(rank) {
    var r = Math.floor(num(rank, 0));
    if (r === 1) return 'gold';
    if (r === 2) return 'silver';
    if (r === 3) return 'bronze';
    return '';
  }
  function rankLabel(rank, shared) {
    var r = Math.max(1, Math.floor(num(rank, 1)));
    return (shared ? '공동 ' : '') + r + '등';
  }
  /* 개수 많은 순 → 같은 개수면 먼저 세운 기록 순 */
  function compareRankRows(a, b) {
    if (b.hits !== a.hits) return b.hits - a.hits;
    if (a.at !== b.at) return a.at - b.at;
    if (a.name !== b.name) return a.name < b.name ? -1 : 1;
    return 0;
  }
  function computeLeaderboard(entries, opts) {
    var o = opts || {};
    var rows = normalizeRankEntries(entries);
    var grade = sanitizeGrade(o.grade);
    if (grade) rows = rows.filter(function (r) { return r.grade === grade; });
    rows.sort(compareRankRows);
    var out = [];
    var i = 0;
    while (i < rows.length) {
      var start = i;
      i++;
      while (i < rows.length && rows[i].hits === rows[start].hits) i++;
      var rank = start + 1;
      var tieCount = i - start;
      for (var j = start; j < i; j++) {
        out.push({
          id: rows[j].id, name: rows[j].name, grade: rows[j].grade, hits: rows[j].hits, at: rows[j].at, corner: rows[j].corner,
          rank: rank, medal: medalForRank(rank), shared: tieCount > 1, tieCount: tieCount
        });
      }
    }
    var limit = Math.max(0, Math.floor(num(o.limit, 0)));
    return {
      rows: limit > 0 ? out.slice(0, limit) : out,
      total: out.length,
      topHits: out.length ? out[0].hits : 0,
      grade: grade,
      medals: {
        gold: out.filter(function (r) { return r.medal === 'gold'; }).map(function (r) { return r.name; }),
        silver: out.filter(function (r) { return r.medal === 'silver'; }).map(function (r) { return r.name; }),
        bronze: out.filter(function (r) { return r.medal === 'bronze'; }).map(function (r) { return r.name; })
      }
    };
  }
  /* 경기 중 실시간 예상 순위 */
  function projectRank(entries, hits, opts) {
    var rows = normalizeRankEntries(entries);
    var grade = sanitizeGrade(opts && opts.grade);
    if (grade) rows = rows.filter(function (r) { return r.grade === grade; });
    var h = Math.max(0, Math.floor(num(hits, 0)));
    var above = 0, same = 0, nextAbove = null;
    for (var i = 0; i < rows.length; i++) {
      if (rows[i].hits > h) {
        above++;
        if (nextAbove === null || rows[i].hits < nextAbove) nextAbove = rows[i].hits;
      } else if (rows[i].hits === h) same++;
    }
    var rank = above + 1;
    var needed = nextAbove !== null ? (nextAbove - h + 1) : (same > 0 ? 1 : 0);
    return {
      rank: rank, medal: medalForRank(rank),
      shared: same > 0, tiedWith: same,
      ahead: above, needed: Math.max(0, needed),
      total: rows.length + 1, hits: h,
      first: rank === 1
    };
  }
  /* 경기 중 코너에 붙는 실시간 순위 배지 문구.
   * pj = projectRank(...) 결과. 예) {text:'🥇 현재 1등!', hint:'1등 사수!'}
   */
  function rankBadge(pj, opts) {
    var p = pj || {};
    var o = opts || {};
    var rank = Math.max(1, Math.floor(num(p.rank, 1)));
    var medal = p.medal || medalForRank(rank);
    var emoji = medal === 'gold' ? '🥇' : medal === 'silver' ? '🥈' : medal === 'bronze' ? '🥉' : '🏅';
    var mid = o.scope ? String(o.scope) + ' ' : '현재 ';
    var text = emoji + ' ' + mid + rankLabel(rank, !!p.shared) + '!';
    var hint = '';
    if (p.first && !p.shared) hint = num(p.hits, 0) > 0 ? '1등 사수!' : '첫 기록 도전!';
    else if (num(p.needed, 0) > 0) hint = (p.first ? '단독 1등까지 ' : '바로 위까지 ') + Math.floor(num(p.needed)) + '개';
    return {
      rank: rank, medal: medal, emoji: emoji, text: text, hint: hint,
      first: !!p.first, shared: !!p.shared, hits: Math.max(0, Math.floor(num(p.hits, 0)))
    };
  }
  /* 순위표 10명씩 페이지: 12등이면 11~20위 페이지(1)가 열립니다. */
  function pageForRank(rank, perPage) {
    var per = Math.max(1, Math.floor(num(perPage, 10)));
    var r = Math.max(1, Math.floor(num(rank, 1)));
    return Math.floor((r - 1) / per);
  }
  function rankPageWindow(page, total, perPage) {
    var per = Math.max(1, Math.floor(num(perPage, 10)));
    var t = Math.max(0, Math.floor(num(total, 0)));
    var pages = Math.max(1, Math.ceil(t / per));
    var p = Math.min(pages - 1, Math.max(0, Math.floor(num(page, 0))));
    var from = p * per;
    var to = Math.min(t, from + per);
    return {
      page: p, pages: pages, per: per, total: t,
      from: from, to: to,
      label: t ? ((from + 1) + '~' + to + '위') : '0명',
      hasPrev: p > 0, hasNext: p < pages - 1
    };
  }
  /* 한 선수를 중심으로 바로 위 · 나 · 바로 아래 3줄만 뽑습니다. (결과 화면 스포트라이트)
   * rows는 computeLeaderboard(...).rows 처럼 정렬된 목록입니다.
   */
  function getRankSpotlight(rows, targetId) {
    var list = Array.isArray(rows) ? rows : [];
    var id = String(targetId === undefined || targetId === null ? '' : targetId);
    var i = -1;
    for (var k = 0; k < list.length; k++) {
      if (String(list[k] && list[k].id) === id) { i = k; break; }
    }
    if (i < 0) return { index: -1, above: null, current: null, below: null };
    return {
      index: i,
      above: i > 0 ? list[i - 1] : null,
      current: list[i],
      below: i < list.length - 1 ? list[i + 1] : null
    };
  }
  /* 결과창 10단위 묶음: 내가 속한 10줄 구간(1~10등, 11~20등 …)을 통째로 돌려줍니다. */
  function rankBand(rows, targetId, size) {
    var list = Array.isArray(rows) ? rows : [];
    var n = Math.max(1, Math.floor(num(size, 10)));
    var id = String(targetId === undefined || targetId === null ? '' : targetId);
    var i = -1;
    for (var k = 0; k < list.length; k++) {
      if (String(list[k] && list[k].id) === id) { i = k; break; }
    }
    if (i < 0) return { index: -1, band: -1, from: 0, to: 0, current: null, rows: [], label: '', size: n };
    var band = Math.floor(i / n);
    var from = band * n;
    var to = Math.min(list.length, from + n);
    var page = list.slice(from, to);
    var first = page[0], last = page[page.length - 1];
    var label = '';
    if (first && last) {
      label = (first.rank === last.rank)
        ? rankLabel(first.rank, first.shared)
        : ((first.rank === 1 ? '1' : String(first.rank)) + '~' + last.rank + '등');
    }
    return { index: i, band: band, from: from, to: to, current: list[i], rows: page, label: label, size: n };
  }
  /* 아직 한 번도 안 찼을 때: 지금 1등 기록까지 몇 개 필요한지 */
  function rankGoal(entries, durationSec) {
    var board = computeLeaderboard(entries);
    var top = board.rows[0];
    return {
      duration: durationSec === undefined ? null : durationSec,
      total: board.total,
      topHits: board.topHits,
      topName: top ? top.name : '',
      need: top ? Math.max(1, board.topHits + 1) : 1,
      text: board.total ? ('🥇 1등까지 ' + Math.max(1, board.topHits + 1) + '개') : '🏆 첫 기록 도전!'
    };
  }
  /* 랭킹이 너무 길어지지 않게 낮은 기록부터 정리 */
  function pruneLeaderboard(entries, max) {
    var rows = normalizeRankEntries(entries).sort(compareRankRows);
    var keep = Math.max(1, Math.floor(num(max, RANKING_MAX_ENTRIES)));
    var drop = [];
    for (var i = keep; i < rows.length; i++) drop.push(rows[i].id);
    return { keep: rows.slice(0, keep), drop: drop, max: keep };
  }

  /* ---------- 다전제 ---------- */
  function neededWins(bestOf) {
    var n = Math.floor(num(bestOf, 1));
    if (n < 1) n = 1;
    return Math.ceil(n / 2);
  }
  function matchWinner(redWins, blueWins, bestOf) {
    var need = neededWins(bestOf);
    var r = Math.max(0, Math.floor(num(redWins)));
    var b = Math.max(0, Math.floor(num(blueWins)));
    var winner = null;
    if (r >= need && r > b) winner = 'red';
    else if (b >= need && b > r) winner = 'blue';
    return { winner: winner, done: !!winner, need: need, red: r, blue: b };
  }

  /* ---------- 상태 정리 ---------- */
  function sanitizeMode(m) { return MODE_LIST.indexOf(m) >= 0 ? m : MODE.SPEED; }
  function sanitizePhase(p) {
    var list = [PHASE.IDLE, PHASE.COUNTDOWN, PHASE.WAITING, PHASE.SIGNAL, PHASE.RUNNING, PHASE.ENDED];
    return list.indexOf(p) >= 0 ? p : PHASE.IDLE;
  }
  function buildState(input) {
    var s = input || {};
    var mode = sanitizeMode(s.mode);
    var duration = Math.floor(num(s.duration, DEFAULTS.speedDuration));
    if (duration < SPEED_MIN_SEC || duration > SPEED_MAX_SEC) duration = DEFAULTS.speedDuration;
    var targetTime = sanitizeTargetTime(s.targetTime);
    var bestOf = Math.floor(num(s.bestOf, DEFAULTS.bestOf));
    if (BEST_OF.indexOf(bestOf) < 0) bestOf = DEFAULTS.bestOf;
    var phase = sanitizePhase(s.phase);
    var relayTeamSize = sanitizeRelayTeamSize(s.relayTeamSize);
    var relayHits = sanitizeRelayHits(s.relayHits);
    var rankingDuration = sanitizeRankingDuration(s.rankingDuration);
    var rankingCorner = sanitizeRankingCorner(s.rankingCorner);
    var relayTimeLimit = sanitizeCoopTimeLimit(s.relayTimeLimit);
    var runGoal = sanitizeRunGoal(s.runGoal);
    var runTimeLimit = sanitizeCoopTimeLimit(s.runTimeLimit);
    var rhythmSync = sanitizeRhythmSync(s.rhythmSync);
    var rhythmDurationMs = Math.max(0, Math.round(num(s.rhythmDurationMs, RHYTHM_DEMO_MS)));
    var startAt = num(s.startAt, 0);
    var endsAt = num(s.endsAt, 0);
    if (!endsAt && startAt > 0) {
      if (mode === MODE.SPEED) endsAt = startAt + duration * 1000;
      else if (mode === MODE.RANKING) endsAt = startAt + rankingDuration * 1000;
      else if (mode === MODE.RUN && runTimeLimit > 0) endsAt = startAt + runTimeLimit * 1000;
      else if (mode === MODE.RHYTHM) endsAt = startAt + rhythmDurationMs;
    }
    return {
      mode: mode,
      phase: phase,
      round: Math.max(1, Math.floor(num(s.round, 1))),
      bestOf: bestOf,
      duration: duration,
      targetTime: round2(targetTime),
      blind: s.blind === undefined ? DEFAULTS.blind : !!s.blind,
      relayTeamSize: relayTeamSize,
      relayHits: relayHits,
      relayTimeLimit: relayTimeLimit,
      runGoal: runGoal,
      runTimeLimit: runTimeLimit,
      runSolo: !!s.runSolo,
      rhythmSync: rhythmSync,
      rhythmDurationMs: rhythmDurationMs,
      rankingDuration: rankingDuration,
      rankingCorner: rankingCorner,
      startAt: startAt,
      signalAt: num(s.signalAt, 0),
      endsAt: endsAt,
      seriesRed: Math.max(0, Math.floor(num(s.seriesRed, 0))),
      seriesBlue: Math.max(0, Math.floor(num(s.seriesBlue, 0))),
      matchId: String(s.matchId || ''),
      updatedAt: num(s.updatedAt, 0)
    };
  }
  function phaseFromClock(state, now) {
    var s = state || {};
    var t = num(now);
    if (s.phase === PHASE.ENDED) return PHASE.ENDED;
    if (s.phase === PHASE.IDLE) return PHASE.IDLE;
    if (s.mode === MODE.TARGET || s.mode === MODE.SPEED || s.mode === MODE.RELAY || s.mode === MODE.RUN || s.mode === MODE.RHYTHM || s.mode === MODE.RANKING) {
      if (!s.startAt) return s.phase;
      if (t < s.startAt) return PHASE.COUNTDOWN;
      return PHASE.RUNNING;
    }
    return s.phase;
  }

  /* ---------- 🎵 리듬 발차기 ----------
   * 노래(또는 내장 데모 비트)의 박자에 맞춰 미트를 차는 모드입니다.
   * 차트는 { title, durationMs, offsetMs, notes:[ms...] } 형태의 JSON 한 장입니다.
   * 판정: PERFECT ±110ms(+100점) · GOOD ±180ms(+50점) · 그 밖은 MISS(콤보 초기화)
   * ▸ v92 — 판정 폭을 크게 좁혔습니다. 예전 ±180/±320ms 는 노트가 판정선을 많이 지나간 뒤에
   *   차도 GOOD 으로 붙어, "많이 지나갔는데도 차면 인식된다"는 지적을 받았습니다.
   *   이제 GOOD 폭(기본 ±180ms) 밖은 어떤 노트에도 붙지 않고, 그 노트는 지나가는 순간 MISS 입니다.
   *   위 값은 기본값(중간)이고 실제 폭은 아래 RHYTHM_DIFFS 의 난이도 값이 씁니다.
   */
  var RHYTHM_PERFECT_MS = 110;
  var RHYTHM_GOOD_MS = 180;
  var RHYTHM_SYNC_MAX = 300;
  /* 🔁 센서 반동(이중 인식) — 미트를 한 번 차면 100~220ms 뒤에 신호가 한 번 더 잡힐 때가 있습니다.
   * 그 두 번째 신호가 붙어서 내려오는 다음 블럭을 미리 먹어 버리므로, 230ms 안에 찍힌 타격은 한 번으로 묶습니다.
   * v91 — 140ms 로는 180ms 안팎의 반동이 걸러지지 않아 "한 번 찼는데 붙어 있는 두 박자가 같이 판정" 되던 것을,
   *   반동이 잡히는 가장 늦은 구간(220ms)까지 덮도록 230ms 로 넓혔습니다.
   *   붙어 있는 노트(185~222ms 간격)도 진짜로 두 번 차서 첫 타격에서 230ms 뒤~판정 폭 안에 들어오면
   *   두 번째 노트로 그대로 들어갑니다 — 잃는 것은 반동뿐입니다. */
  var RHYTHM_REBOUND_MS = 230;
  /* 🎚 난이도 — 화면은 세 난이도 모두 깔끔한 2줄입니다 (인식은 늘 미트 1개 박자).
   * 실제로 달라지는 것은 두 가지: 노트 밀도(쉬움은 노트를 솎아 냄) · 판정 폭.
   * 🔁 v76 — 떨어지는 속도는 세 난이도 모두 2.0초로 **똑같습니다**(예전 2.4/2.0/1.5초).
   *   "왜 굳이 빨리 떨어지게 해? 속도는 그대로 두고 개수만 많이 하는 거지" → 난이도는 노트 개수로만.
   * 저장 값(App.settings.rhythmLanes / rhythmDiff)은 그대로 1(쉬움)·2(중간)·3(어려움)을 씁니다. */
  var RHYTHM_LANES = [1, 2, 3];
  var RHYTHM_LANES_DEFAULT = 2;
  /* 노트가 위에서 히트라인까지 떨어지는 시간 — 세 난이도 모두 2.0초 (rhythm-maker 미리보기와 같은 값) */
  /* 🎚 난이도별 설정 한 표 — 여기 값만 고치면 화면·판정·별점이 함께 따라갑니다
   * 🔁 v92 — 판정 폭을 좁혔습니다(쉬움 220/380 → 140/220 · 중간 180/320 → 110/180 · 어려움 140/250 → 90/140).
   *   너무 빨리 차거나 노트가 지나간 뒤에 차면 그 노트에 붙지 않습니다(그 노트는 MISS).
   * ▸ starTight — ★ 별점에 쓰는 '판정이 얼마나 칼같은가' 눈금(0=가장 넓음 · 1=가장 좁음).
   *   v91 까지는 폭(600·500·390ms)을 0~1 로 재던 계산식이었는데, v92 에서 폭을 좁히자
   *   세 난이도가 모두 1로 꽉 차 곡마다 ★ 가 달라졌습니다. 그래서 그때 눈금(0 · 0.48 · 1)을
   *   여기 그대로 옮겨 적었습니다 — 판정 폭을 또 고쳐도 이미 보던 별점은 흔들리지 않습니다. */
  var RHYTHM_DIFFS = {
    1: { lanes: 1, key: 'easy', label: '쉬움', sub: '여유', approachMs: 2000, perfectMs: 140, goodMs: 220, starTight: 0, color: '#22c55e', color2: '#4ade80', noteRatio: 0.58 },
    2: { lanes: 2, key: 'normal', label: '중간', sub: '기본', approachMs: 2000, perfectMs: 110, goodMs: 180, starTight: 0.48, color: '#3b82f6', color2: '#60a5fa', noteRatio: 1 },
    3: { lanes: 3, key: 'hard', label: '어려움', sub: '도전', approachMs: 2000, perfectMs: 90, goodMs: 140, starTight: 1, color: '#ef4444', color2: '#f87171', noteRatio: 1 }
  };
  var RHYTHM_DIFF_KEYS = ['easy', 'normal', 'hard'];
  /* 화면 노트 줄 수 — 난이도와 상관없이 늘 2줄 (어느 줄에서 떨어져도 미트 하나로 맞습니다) */
  var RHYTHM_VISUAL_LANES = 2;
  /* ❤️ 생명(허용 미스) — MISS 가 이 개수에 닿으면 그 코너는 아웃(FAIL) 입니다.
   * 0 = 무제한(생명바가 가득 찬 채 ∞). 미스 1개마다 100/maxMiss % 씩 줄어듭니다.
   * 예) 5미스는 한 번에 20%씩, 10미스는 10%씩 — 5가 10보다 눈에 띄게 확확 닳습니다. */
  var RHYTHM_MAX_MISS_OPTIONS = [5, 10, 15, 20, 0];   /* 0 = 무제한 (누를 때 5→10→15→20→무제한 순서) */
  var RHYTHM_MAX_MISS_DEFAULT = 10;
  var RHYTHM_LANE_LABEL = { 1: '쉬움', 2: '중간', 3: '어려움' };
  /* 노트 줄 배치 무늬 — 규칙적(무작위 아님).
   * ▸ 화면 2줄은 오른발(오른쪽 줄) 먼저 — 첫 노트 오른발(v74)은 그대로.
   *   v89 부터는 16박자 무늬로 2연타·3연타를 섞습니다 (오,왼,오,오,왼,왼,오,왼,오,오,오,왼,왼,왼,오,왼).
   *   ▸ 오른·오른 / 왼·왼 / 오른·오른·오른 / 왼·왼·왼 이 자연스럽게 나와
   *     같은 발을 두세 번 이어 차는 콤보가 생깁니다. */
  var RHYTHM_LANE_PATTERN = {
    1: [0],
    2: [1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1, 0, 0, 0, 1, 0],
    3: [0, 1, 2, 1]
  };
  /* 노트 폭(% of road) — 줄이 적을수록 조금 더 넓고 두툼하게 */
  var RHYTHM_LANE_WIDTH = { 1: 46, 2: 38, 3: 28 };
  var RHYTHM_SCORE_PERFECT = 100;
  var RHYTHM_SCORE_GOOD = 50;
  var RHYTHM_DEMO_MS = 30000;
  /* 🔥 케이팝 전투력MAX (60초) — 곡의 가장 신나는 1분(원곡 1:38.15 ~ 2:38.59)을 잘라 만든 내장 곡
   * ▸ 오디오: audio/kpop-max-60s.mp3 (128k · 60.44초 · 0.15초 페이드인 + 1.5초 페이드아웃)
   * ▸ 자른 곳: 135 BPM 34마디 = 딱 60.444초. 원곡 55마디(1:38.15) 다운비트에서 시작해
   *   89마디(2:38.59) 브레이크 직전에서 끝납니다 — 앞 15초 조용한 인트로 없이 바로 드럼이 들어오고,
   *   곡이 뚝 끊기는 브레이크 자리에서 노래가 끝나 마무리가 깔끔합니다.
   * ▸ 구성: 벌스(2마디) → 빌드업(7) → 클랩 브레이크(1) → 후렴 3(8) → 조용한 연결(1) →
   *   벌스(7) → 후렴 4(8) → 마무리(1)
   * ▸ 박자: 135.00 BPM (1박 444.44ms). 곡 첫 박이 372ms — 8분음표 격자에 노트를 붙이고,
   *   실제 어택(스펙트럴 플럭스 피크)이 ±22ms 안에 있으면 그 어택 시각으로 미세하게 당겼습니다.
   * ▸ 세 난이도 모두 노트가 실제 박/어택 위에 있습니다 (노트 위치 검증은 tests/verify-v71-kpop60.py). */
  /* 초급 — 32개. 한 마디에 한 번, 다운비트(킥) 위주로 1.8초 간격의 여유로운 박자.
   *   후렴 마지막 두 마디에서만 3박(클랩)을 한 번씩 더해 마무리 손뼉을 칩니다. */
  var RHYTHM_KPOP_EASY = [
    885, 1777, 3554, 5329, 7113, 8889, 10657, 12446, 14212, 15999,
    17777, 19556, 21331, 23112, 24891, 26673, 28451, 32000, 33759, 35556,
    37352, 39116, 40889, 42669, 44445, 46222, 48000, 49774, 51556, 53336,
    55109, 56890
  ];
  /* 중간 — 63개. 1·3박(킥·클랩)을 따라가는 0.9초 그루브 + 후렴 마무리 마디에서 2박까지.
   *   곡이 비는 자리(클랩 브레이크·조용한 연결)는 일부러 비워 두었습니다. */
  var RHYTHM_KPOP_NORMAL = [
    885, 1777, 2666, 3554, 4447, 5329, 6222, 7113, 8889, 9776,
    10657, 11553, 12446, 13331, 14212, 15127, 15999, 17777, 18668, 19556,
    20446, 21331, 22225, 23112, 23991, 24891, 25787, 26673, 27554, 28451,
    28887, 29338, 32000, 32890, 33759, 34667, 35556, 36444, 37352, 38223,
    39116, 40000, 40889, 41777, 42669, 43114, 43553, 44445, 45329, 46222,
    47115, 48000, 48891, 49774, 50668, 51556, 52447, 53336, 54228, 55109,
    56005, 56890, 57782
  ];
  /* 어려움 — 105개. 벌스는 1·3박, 후렴은 1박·1&·2박·3박·3& … 로 8분음표 두 번 차기(222ms)를 섞은 콤보.
   *   빌드업 마지막 두 마디와 후렴 끝에는 엇박(2&, 3&)을 넣어 다음 마디로 달려 들어갑니다. */
  var RHYTHM_KPOP_HARD = [
    885, 1777, 2666, 3554, 4447, 5329, 6222, 7113, 7998, 8889,
    9776, 10657, 11553, 12446, 13111, 13331, 14212, 14444, 15127, 15999,
    16441, 16884, 17777, 18008, 18228, 18668, 18893, 19556, 19785, 20006,
    20446, 21331, 21558, 21782, 22225, 22427, 23112, 23326, 23561, 23991,
    24230, 24891, 25113, 25337, 25787, 26000, 26673, 26891, 27118, 27554,
    28451, 28667, 28887, 29338, 29557, 32000, 32890, 33759, 34667, 35556,
    36444, 37352, 38223, 39116, 39784, 40000, 40889, 41777, 42669, 43114,
    43553, 44445, 44667, 44886, 45329, 45557, 46222, 46441, 46663, 47115,
    48000, 48222, 48441, 48891, 49112, 49774, 49998, 50221, 50668, 50886,
    51556, 52000, 52447, 52666, 53336, 53555, 53779, 54228, 55109, 55554,
    56005, 56890, 57110, 57782, 58668
  ];
  /* 🚓 체포하겠어 (ILLIT) — 초급·중급·어려움 세 차트를 **우리가 직접 작곡**했습니다 (v76)
   * ▸ 오디오: audio/arrest-83s.mp3 (원곡 0~83초 · 145.98 BPM · 1박 411ms · 1마디 1.644초 · 83.00초)
   * ▸ 🔁 v76 — "그러면 내가 너한테 맡겨보겠어 체포하겠어를 니가 초급 중급 어려움 다 만들어보는데
   *   대신 처음부터 나오지않게 조금 텀 뒀다가"
   *   음원을 직접 디코딩해 **스펙트럼 플럭스(타격) 피크**를 뽑고, 그 피크 위에 노트를 붙였습니다.
   *   노트마다 가장 가까운 타격 피크까지 거리 **중간값 0.3ms**, 박자 격자(145.98 BPM · 위상 42ms)에서
   *   **51ms 안**입니다 — 노래의 실제 드럼·클랩 소리에 맞춰 떨어집니다.
   * ▸ 처음 **4.98초**(v76 작곡 차트, 3마디째 강한 다운비트)까지 노트가 없습니다 — 겨루기 자세 잡을 시간.
   *   (v79 초급은 올린 파일 그대로라 첫 노트가 6.28초이고, v80 중급·어려움도 초급과 같이 6.28초에서 시작합니다)
   * ▸ 곡 구조: 인트로(3~7마디) → 후렴1(8~15) → 벌스(16~26) → 후렴2(27~31)
   *   → 클랩 브레이크(32~33) → 마지막 후렴(34~49).
   * ▸ 🔁 v79 — 초급은 사용자가 직접 찍어 올린 '체포하겠어_초급_다듬음.json' 의 노트 54개를
   *   **한 값도 바꾸지 않고** 그대로 씁니다(타임라인 이동 0 · 처음 6276ms · 끝 81465ms).
   * ▸ 🆕 v80 — "그러면 내가 지금 초급줬으니까 중급 어려움을 니가 만들어줘"
   *   초급 54개를 바탕으로 중급 80 · 어려움 112 를 새로 만들었습니다.
   *   · 중급 80 = **초급 54개를 한 값도 바꾸지 않고 모두 품고**, 그 사이에 강한 드럼 타격 26개를 더함.
   *   · 어려움 112 = **중급 80개를 모두 품고**, 후렴·드롭의 강한 1박 타격 32개를 더함.
   *   · 더한 노트는 모두 8분음표 격자(145.98 BPM · 위상 42ms)에서 **47ms 안** — 실제 타격 위에 떨어집니다.
   *   · 쉬움 ⊂ 중급 ⊂ 어려움 이라 난이도를 올려도 **초급에서 잡은 박자는 그대로** 남습니다.
   * ▸ 최소 간격 350ms(사람이 차기 충분) · 마지막 노트 81.5초(곡 83.1초 안). */
  var RHYTHM_ARREST_EASY = [
    6276, 7094, 7917, 8740, 9563, 11614, 13308, 14846, 16493, 18164,
    19849, 21421, 23068, 24739, 26360, 28056, 29698, 31344, 32965, 34533,
    36253, 37919, 39560, 41146, 42823, 44474, 46115, 47781, 49418, 51014,
    51887, 52726, 54406, 55229, 56079, 57659, 59699, 60083, 61341, 61755,
    62996, 64573, 66249, 66683, 67962, 68325, 69956, 71638, 73244, 74885,
    76531, 78187, 79829, 81465
  ];
  var RHYTHM_ARREST_NORMAL = [
    6276, 6660, 7094, 7917, 8740, 9563, 10561, 11614, 13308, 14063,
    14846, 15669, 16493, 17311, 18164, 18987, 19849, 20608, 21421, 22249,
    23068, 23886, 24739, 25532, 26360, 27178, 28056, 29698, 31344, 32142,
    32965, 33758, 34533, 35395, 36253, 37919, 38717, 39560, 40328, 41146,
    41970, 42823, 43621, 44474, 45262, 46115, 47781, 49418, 50191, 51014,
    51423, 51887, 52726, 54406, 55229, 56079, 57659, 59699, 60083, 61341,
    61755, 62996, 63755, 64573, 65401, 66249, 66683, 67962, 68325, 69956,
    71638, 72415, 73244, 74885, 75678, 76531, 78187, 78995, 79829, 81465
  ];
  var RHYTHM_ARREST_HARD = [
    6276, 6660, 7094, 7917, 8740, 9563, 10561, 11614, 13308, 14063,
    14437, 14846, 15260, 15669, 16083, 16493, 16907, 17311, 17725, 18164,
    18548, 18987, 19849, 20209, 20608, 20992, 21421, 21835, 22249, 22659,
    23068, 23482, 23886, 24300, 24739, 25123, 25532, 25946, 26360, 27178,
    28056, 29698, 31344, 32142, 32965, 33758, 34172, 34533, 34990, 35395,
    35809, 36253, 37919, 38717, 39560, 39914, 40328, 40737, 41146, 41561,
    41970, 42384, 42823, 43202, 43621, 44025, 44474, 44848, 45262, 46115,
    47781, 49418, 49777, 50191, 50600, 51014, 51423, 51887, 52726, 54406,
    55229, 56079, 57659, 59699, 60083, 61341, 61755, 62996, 63346, 63755,
    64159, 64573, 64987, 65401, 65805, 66249, 66683, 67962, 68325, 69956,
    71638, 72415, 72800, 73244, 74885, 75678, 76082, 76531, 78187, 78995,
    79829, 81465
  ];
  /* ❄️ Must Have Love (SG워너비 & 브라운아이드걸스) — v82
   * ▸ 오디오: audio/must-have-love-78s.mp3 (원곡 0:29 부터 78.0초 · 1.5초 페이드아웃 · 128k)
   * ▸ BPM 150 (원곡 공표 템포 150 · 1박 400ms) — 75 BPM 의 2배박으로도 잡히지만 곡 정보는 150 입니다.
   * ▸ 🆕 초급은 **사용자가 직접 노래를 들으며 찍은 차트**입니다(드럼 타격에 살짝 맞춰 다듬음 · 41개).
   *   중급 68 · 어려움 98 은 초급 41개를 **한 값도 바꾸지 않고 모두 품고** 그 사이에 박자를 더했습니다.
   *   · 중급 68 = 초급 41 + 27개 (초급 8분음표 사이의 드럼 타격)
   *   · 어려움 98 = 중급 68 + 30개 (16분음표 콤보 · 최소 간격 330ms — 반동 230ms 보다 넉넉)
   *   · 쉬움 ⊂ 중급 ⊂ 어려움 이라 난이도를 올려도 초급에서 잡은 박자는 그대로 남습니다.
   * ▸ 첫 노트 6.55초 · 마지막 노트 75.5초 (곡 78.0초). */
  var RHYTHM_MHL_EASY = [
    6550, 7398, 8411, 9086, 10352, 11551, 13453, 15022, 17051, 17861, 18702, 20287,
    21869, 23488, 25074, 26736, 28298, 30662, 33050, 34682, 36327, 37899, 39565, 41837,
    45033, 47393, 49817, 51459, 53059, 54701, 57848, 59350, 61116, 62683, 65085, 67407,
    69080, 70640, 72243, 73912, 75503
  ];
  var RHYTHM_MHL_NORMAL = [
    6550, 7398, 8411, 9086, 9748, 10352, 10950, 11551, 12497, 13453, 14268, 15022,
    16019, 17051, 17861, 18702, 20287, 21869, 22678, 23488, 24250, 25074, 25881, 26736,
    27532, 28298, 29104, 29852, 30662, 31459, 32272, 33050, 33898, 34682, 35509, 36327,
    37899, 39565, 41837, 43456, 44215, 45033, 45806, 47393, 48205, 48979, 49817, 51459,
    53059, 53848, 54701, 57848, 58567, 59350, 60218, 61116, 61924, 62683, 65085, 66619,
    67407, 68270, 69080, 70640, 72243, 73104, 73912, 75503
  ];
  var RHYTHM_MHL_HARD = [
    6550, 6974, 7398, 8411, 9086, 9748, 10352, 10950, 11551, 12003, 12497, 12946,
    13453, 13844, 14268, 14632, 15022, 16019, 16537, 17051, 17861, 18702, 20287, 21869,
    22304, 22678, 23078, 23488, 24250, 24654, 25074, 25452, 25881, 26315, 26736, 27532,
    28298, 28715, 29104, 29488, 29852, 30231, 30662, 31084, 31459, 31868, 32272, 33050,
    33898, 34682, 35100, 35509, 36327, 37899, 39565, 41837, 43456, 44215, 44594, 45033,
    45392, 45806, 47393, 47771, 48205, 48570, 48979, 49378, 49817, 51459, 53059, 53848,
    54282, 54701, 57848, 58178, 58567, 58941, 59350, 59774, 60218, 61116, 61550, 61924,
    62683, 65085, 65820, 66619, 67043, 67407, 67811, 68270, 69080, 70640, 72243, 73104,
    73912, 75503
  ];
  /* 💼 퇴사할게요 (SOYEON · 1st Full Album 'What a Wonderful Life!') — v86 · 박자 v87
   * ▸ 오디오: audio/quit-78s.mp3 (원곡 0초부터 78.0초 · 끝 1.5초 페이드아웃 · 192k)
   * ▸ BPM 120 (1박 500ms · 1마디 2초) — 처음 8.29초는 인트로라 노트가 없습니다(겨루기 자세 잡을 시간).
   * ▸ 🆕 초급은 **사용자가 직접 노래를 들으며 찍은 차트 46개** — v86 그대로입니다(한 값도 바꾸지 않음).
   * ▸ 🔁 v87 "계속 똑같이 차면 지루하다" → 중급·어려움을 **완급(쉼표)과 연속 콤보**가 살아 있는 차트로
   *   다시 짰습니다(tmp/quit_charts_v2.json 그대로).
   *   · 중급 78 = 초급 46 + 32개 — 리듬 타는 2연타를 넣고 **1~2초 쉬어가는 틈 17곳**
   *   · 어려움 99 = 중급 78 + 21개 — 후렴에서 **2~4연타 콤보**(가장 짧은 간격 244ms) ·
   *     **1~2초 쉬어가는 구간 13곳** (v86의 116개처럼 쉬지 않고 계속 차지 않습니다)
   *   · 쉬움 ⊂ 중급 ⊂ 어려움 이라 난이도를 올려도 초급에서 잡은 박자는 그대로 남습니다.
   *   · 244ms 는 120 BPM 8분음표(250ms) 자리 — 반동 걸러내기(230ms)보다 넉넉해 두 번 차면 각각 들어갑니다.
   * ▸ 첫 노트 8.29초 · 마지막 노트 74.29초 (곡 78.0초).
   * ▸ 🎧 미리듣기 하이라이트 39초 — 0~60초를 0.5초씩 훑어 RMS·타격 밀도가 가장 높은
   *   마지막 후렴(39.5초 시작)을 15초 들려줍니다.
   */
  var RHYTHM_QUIT_EASY = [
    8290, 9288, 10286, 11285, 12283, 13293, 14292, 16289, 18286, 20190,
    21281, 22291, 22909, 24288, 26285, 28282, 30290, 31289, 32287, 34284,
    36293, 37291, 38290, 38777, 40287, 42284, 44176, 46289, 48286, 49284,
    50283, 51293, 52291, 54288, 56285, 58294, 60291, 62288, 64284, 66281,
    68290, 69288, 70287, 72284, 73282, 74292
  ];
  var RHYTHM_QUIT_NORMAL = [
    8290, 9288, 10286, 11285, 12283, 13293, 14292, 16289, 18286, 19783,
    20190, 21281, 22291, 22909, 23788, 24288, 24787, 25786, 26285, 27283,
    28282, 28793, 29791, 30290, 31289, 32287, 32787, 33785, 34284, 35283,
    36293, 36792, 37291, 37790, 38290, 38777, 39253, 40287, 40786, 41784,
    42284, 42701, 44176, 44791, 46289, 46788, 47787, 48286, 48785, 49284,
    49784, 50283, 50794, 51293, 52291, 52791, 53789, 54288, 54787, 55786,
    56285, 56784, 58294, 58712, 59791, 60291, 60790, 61684, 62288, 62787,
    64284, 66281, 68290, 69288, 70287, 72284, 73282, 74292
  ];
  var RHYTHM_QUIT_HARD = [
    8290, 9288, 10286, 10786, 11285, 12283, 13293, 14292, 14791, 16289,
    18286, 18785, 19783, 20190, 21281, 22291, 22909, 23788, 24288, 24787,
    25786, 26285, 26784, 27283, 28282, 28793, 29791, 30290, 30790, 31289,
    32287, 32787, 33785, 34284, 34795, 35283, 36293, 36792, 37291, 37790,
    38290, 38777, 39253, 40287, 40786, 41285, 41538, 41784, 42284, 42701,
    43294, 43793, 44176, 44791, 46289, 46533, 46788, 47287, 47787, 48286,
    48785, 49284, 49538, 49784, 50283, 50794, 51293, 52291, 52791, 53290,
    53789, 54288, 54532, 54787, 55287, 55786, 56285, 56784, 58294, 58712,
    59222, 59791, 60291, 60790, 61289, 61684, 62288, 62787, 64284, 64784,
    65283, 65538, 66281, 68290, 69288, 70287, 72284, 73282, 74292
  ];
  /* 👋 안녕 — v88
   * ▸ 오디오: audio/hello-109s.mp3 (92 BPM · 1박 652ms · 1분 49초)
   * ▸ 초급 75 · 중간 133 · 어려움 171 박자 (tmp/6songs/charts.json 그대로 — 손대지 않음)
   * ▸ 첫 노트 4.93초 · 마지막 노트 초급 106.12초 / 중간 106.77초 / 어려움 106.77초 (곡 1분 49초)
   * ▸ 가장 짧은 간격 초급 1297ms · 중간 648ms · 어려움 324ms (센서 반동 230ms 보다 넉넉)
   * ▸ 🎧 미리듣기 하이라이트 89초부터 15초
   */
  var RHYTHM_HELLO_EASY = [
    4931, 6228, 7525, 8822, 10120, 11417, 12714, 14012, 15309, 16606,
    17904, 19201, 20498, 21795, 23093, 24390, 25687, 26985, 28282, 29579,
    30876, 32174, 33471, 34768, 36066, 37363, 38660, 39958, 41255, 42552,
    43849, 45147, 46444, 47741, 49039, 50336, 51633, 52931, 54228, 56822,
    58120, 59417, 62012, 63309, 64606, 67201, 68498, 69795, 72390, 73687,
    74985, 76282, 77579, 78876, 80174, 81471, 82768, 84066, 85363, 86660,
    87958, 89255, 90552, 91849, 93147, 94444, 95741, 97039, 98336, 99633,
    100931, 102228, 103525, 104822, 106120
  ];
  var RHYTHM_HELLO_NORMAL = [
    4931, 5579, 6228, 6876, 7525, 8174, 10120, 10768, 11417, 12066,
    12714, 13363, 15309, 15958, 16606, 17255, 17904, 18552, 20498, 21147,
    21795, 22444, 23093, 23741, 25687, 26336, 26985, 27633, 28282, 28931,
    30876, 31525, 32174, 32822, 33471, 34120, 34768, 35417, 36066, 36714,
    37363, 38012, 38660, 39309, 41255, 41904, 42552, 43201, 43849, 44498,
    45147, 45795, 46444, 47093, 47741, 48390, 49039, 49687, 50985, 51633,
    52282, 52931, 53579, 54228, 54876, 56822, 57471, 58120, 58768, 59417,
    60066, 62012, 62660, 63309, 63958, 64606, 65255, 67201, 67849, 68498,
    69147, 69795, 70444, 72390, 73039, 73687, 74336, 74985, 75633, 76282,
    77579, 78228, 78876, 79525, 80174, 80822, 81471, 82120, 82768, 83417,
    84066, 84714, 85363, 86012, 87958, 88606, 89255, 89904, 90552, 91201,
    92498, 93147, 93795, 94444, 95093, 95741, 96390, 97039, 97687, 98336,
    98985, 99633, 100282, 100931, 101579, 102228, 102876, 103525, 104174, 104822,
    105471, 106120, 106768
  ];
  var RHYTHM_HELLO_HARD = [
    4931, 5579, 6228, 6552, 6876, 7525, 8174, 8822, 9471, 10768,
    11417, 12714, 13363, 15309, 15958, 16606, 17255, 17904, 18552, 19201,
    19849, 20498, 21147, 21795, 22119, 22444, 23093, 23417, 23741, 25687,
    26011, 26336, 26985, 27309, 27633, 28282, 28931, 29579, 29903, 30228,
    30876, 31200, 31525, 32174, 32498, 32822, 34120, 34768, 35092, 35417,
    36066, 36714, 37363, 38012, 38660, 38984, 39958, 40282, 40606, 41904,
    42552, 43201, 43849, 44498, 45147, 45471, 45795, 46444, 47093, 47741,
    48065, 48390, 49039, 49363, 49687, 50336, 50985, 51633, 51957, 52282,
    52931, 53579, 54228, 54876, 57471, 58120, 58768, 59417, 60066, 61363,
    62012, 63309, 63958, 65255, 67201, 67849, 68498, 69147, 69795, 71093,
    71741, 72390, 73039, 73687, 74336, 74985, 75633, 76282, 76606, 77579,
    77903, 78228, 78876, 79200, 79525, 80174, 80498, 80822, 81471, 81795,
    82120, 82768, 83417, 84066, 84390, 84714, 85363, 85687, 87958, 88606,
    89255, 89579, 89904, 90552, 90876, 91201, 91849, 92173, 92498, 93147,
    93795, 94444, 94768, 95093, 95741, 96065, 96390, 97039, 97363, 97687,
    98336, 98660, 98985, 99633, 99957, 100282, 100931, 101255, 101579, 102228,
    102552, 102876, 103525, 103849, 104174, 104822, 105146, 105471, 106120, 106444,
    106768
  ];
  /* 🐰 Hype Boy — v88
   * ▸ 오디오: audio/hypeboy-90s.mp3 (100 BPM · 1박 600ms · 1분 30초)
   * ▸ 초급 66 · 중간 110 · 어려움 145 박자 (tmp/6songs/charts.json 그대로 — 손대지 않음)
   * ▸ 첫 노트 5.15초 · 마지막 노트 초급 87.78초 / 중간 87.78초 / 어려움 88.08초 (곡 1분 30초)
   * ▸ 가장 짧은 간격 초급 1197ms · 중간 598ms · 어려움 299ms (센서 반동 230ms 보다 넉넉)
   * ▸ 🎧 미리듣기 하이라이트 67초부터 15초
   */
  var RHYTHM_HYPEBOY_EASY = [
    5150, 6348, 7546, 9941, 11138, 12336, 14731, 15929, 17126, 18324,
    19522, 20719, 21917, 23114, 24312, 25510, 26707, 27905, 29103, 30300,
    31498, 32695, 33893, 35091, 36288, 37486, 38683, 39881, 41079, 43474,
    44671, 45869, 47067, 48264, 49462, 50659, 53055, 54252, 55450, 56647,
    57845, 59043, 60240, 61438, 62635, 63833, 65031, 66228, 67426, 68623,
    69821, 71019, 72216, 73414, 74611, 75809, 77007, 78204, 79402, 80600,
    81797, 82995, 84192, 85390, 86588, 87785
  ];
  var RHYTHM_HYPEBOY_NORMAL = [
    5150, 5749, 6348, 6947, 7546, 8144, 9941, 10540, 11138, 11737,
    12336, 12935, 14731, 15330, 15929, 16528, 17126, 17725, 19522, 20120,
    20719, 21318, 21917, 22516, 24312, 24911, 25510, 26109, 26707, 27306,
    27905, 29103, 29701, 30300, 30899, 31498, 32097, 33893, 34492, 35091,
    35689, 36288, 36887, 38683, 39282, 39881, 40480, 41079, 41677, 43474,
    44073, 44671, 45270, 45869, 46468, 48264, 48863, 49462, 50061, 50659,
    51258, 53055, 53653, 54252, 54851, 55450, 56049, 57246, 57845, 58444,
    59043, 59641, 60240, 60839, 62635, 63234, 63833, 64432, 65031, 65629,
    66827, 67426, 68025, 68623, 69222, 69821, 70420, 71019, 72216, 72815,
    73414, 74013, 74611, 75210, 77007, 77606, 78204, 78803, 79402, 80001,
    81198, 81797, 82396, 82995, 83594, 84192, 84791, 86588, 87186, 87785
  ];
  var RHYTHM_HYPEBOY_HARD = [
    5150, 5749, 6947, 7546, 8743, 9342, 10540, 11138, 12336, 12935,
    14731, 15929, 16528, 17725, 18324, 18923, 19522, 20120, 20719, 21018,
    21318, 21917, 22216, 22516, 24312, 24611, 24911, 25510, 25809, 26109,
    26707, 27006, 27306, 27905, 28204, 28504, 29103, 29402, 29701, 30300,
    30599, 30899, 31498, 31797, 32097, 33893, 34192, 34492, 35091, 35689,
    36288, 36587, 36887, 37486, 37785, 38085, 38683, 39282, 39881, 40480,
    41079, 41677, 43474, 44671, 45270, 46468, 47067, 48264, 48863, 50061,
    50659, 53653, 54252, 54551, 54851, 55450, 56049, 56647, 57246, 57845,
    58444, 59043, 59342, 59641, 60240, 60539, 60839, 62635, 63234, 63833,
    64132, 64432, 65031, 65629, 66228, 66527, 66827, 67426, 67725, 68025,
    68623, 68922, 69222, 69821, 70120, 70420, 71019, 71318, 72216, 72515,
    72815, 73414, 73713, 74013, 74611, 74910, 75210, 75809, 76408, 77007,
    77306, 77606, 78204, 78503, 78803, 79402, 79701, 80001, 81198, 81797,
    82096, 82396, 82995, 83294, 83594, 84192, 84491, 84791, 85390, 85989,
    86588, 86887, 87186, 87785, 88084
  ];
  /* 🎻 베토벤 바이러스 — v88 (차트는 v89 에서 완급 개편)
   * ▸ 오디오: audio/beethoven-80s.mp3 (154 BPM · 1박 390ms · 1분 20초)
   * ▸ 초급 64 · 중간 99 · 어려움 131 박자 (tmp/6songs/beethoven_v2.json 그대로 — v89 완급 개편 차트)
   *   기계적인 0.78초 반복 대신 조용한 도입·브레이크다운 쉼표와 후렴 2~3연타 콤보가 들어갔습니다.
   * ▸ 첫 노트 4.86초 · 마지막 노트 초급 77.23초 / 중간 77.23초 / 어려움 77.62초 (곡 1분 20초)
   * ▸ 가장 짧은 간격 초급 778ms · 중간 389ms · 어려움 389ms (센서 반동 230ms 보다 넉넉)
   * ▸ 가장 긴 쉼표 초급 1.56초 · 중간 3.11초 · 어려움 1.95초 (도입·브레이크다운)
   * ▸ 🎧 미리듣기 하이라이트 17초부터 15초
   */
  var RHYTHM_BEETHOVEN_EASY = [
    4859, 6416, 7972, 9529, 11085, 12641, 14198, 14976, 15754, 17311,
    18089, 18867, 20423, 21980, 23536, 25093, 26649, 28206, 29762, 31318,
    32875, 33653, 34431, 35988, 36766, 37544, 39101, 39879, 40657, 42213,
    42992, 43770, 45326, 46104, 46883, 48439, 49217, 49995, 51552, 53108,
    54665, 56221, 57778, 59334, 60890, 62447, 64003, 64781, 65560, 66338,
    67116, 67894, 68672, 69451, 70229, 71007, 71785, 72564, 73342, 74120,
    74898, 75676, 76455, 77233
  ];
  var RHYTHM_BEETHOVEN_NORMAL = [
    4859, 6416, 7972, 9529, 12641, 13420, 14198, 14587, 14976, 15754,
    16532, 17311, 17700, 18089, 18867, 19645, 20423, 21202, 21980, 23536,
    24315, 25093, 26649, 27427, 28206, 29762, 30540, 31318, 32097, 32875,
    33264, 34042, 34431, 35209, 35988, 36377, 37155, 37544, 38322, 39101,
    39490, 40268, 40657, 41435, 42213, 42602, 43381, 43770, 44548, 45326,
    45715, 46494, 46883, 47661, 48439, 48828, 49606, 49995, 50774, 51552,
    51941, 52330, 54665, 55443, 56221, 56999, 57778, 58556, 60890, 61669,
    62447, 63225, 64003, 64392, 64781, 65560, 65949, 66338, 67116, 67505,
    67894, 68672, 69062, 69451, 70229, 70618, 71007, 71785, 72174, 72564,
    73342, 73731, 74120, 74898, 75287, 75676, 76455, 76844, 77233
  ];
  var RHYTHM_BEETHOVEN_HARD = [
    4859, 5637, 6416, 7194, 7972, 8750, 9529, 10307, 12252, 13030,
    13420, 14198, 14587, 14976, 15365, 16143, 16532, 17311, 17700, 18089,
    18478, 19256, 19645, 20423, 20813, 21591, 22369, 22758, 23536, 23925,
    24704, 25482, 25871, 26649, 27038, 27816, 28595, 28984, 29762, 30151,
    30929, 31708, 32097, 32486, 32875, 33264, 33653, 34431, 34820, 35209,
    35599, 35988, 36377, 36766, 37544, 37933, 38322, 38711, 39101, 39490,
    39879, 40657, 41046, 41435, 41824, 42213, 42602, 42992, 43770, 44159,
    44548, 44937, 45326, 45715, 46104, 46883, 47272, 47661, 48050, 48439,
    48828, 49217, 49995, 50385, 50774, 51163, 51552, 51941, 52330, 53108,
    54665, 55443, 56221, 57778, 58556, 59334, 60890, 61669, 62447, 64003,
    64392, 64781, 65171, 65560, 65949, 66338, 67116, 67505, 67894, 68283,
    68672, 69062, 69451, 70229, 70618, 71007, 71396, 71785, 72174, 72564,
    73342, 73731, 74120, 74509, 74898, 75287, 75676, 76455, 76844, 77233,
    77622
  ];
  /* 💚 NEON — v88
   * ▸ 오디오: audio/neon-67s.mp3 (87 BPM · 1박 690ms · 1분 07초)
   * ▸ 초급 41 · 중간 73 · 어려움 94 박자 (tmp/6songs/charts.json 그대로 — 손대지 않음)
   * ▸ 첫 노트 5.27초 · 마지막 노트 초급 64.44초 / 중간 65.13초 / 어려움 65.13초 (곡 1분 07초)
   * ▸ 가장 짧은 간격 초급 1376ms · 중간 688ms · 어려움 344ms (센서 반동 230ms 보다 넉넉)
   * ▸ 🎧 미리듣기 하이라이트 50초부터 15초
   */
  var RHYTHM_NEON_EASY = [
    5267, 6643, 8019, 10771, 12147, 13523, 16276, 17652, 19028, 20404,
    21780, 23156, 24533, 27285, 28661, 30037, 31413, 32789, 34166, 35542,
    36918, 38294, 39670, 41046, 42422, 43799, 45175, 46551, 47927, 49303,
    50679, 52056, 53432, 54808, 56184, 57560, 58936, 60312, 61689, 63065,
    64441
  ];
  var RHYTHM_NEON_NORMAL = [
    5267, 5955, 6643, 7331, 8019, 8707, 10771, 11459, 12147, 12835,
    13523, 14211, 16276, 16964, 17652, 18340, 19028, 19716, 21780, 22468,
    23156, 23844, 24533, 25221, 27285, 27973, 28661, 29349, 30037, 30725,
    32789, 33478, 34166, 34854, 35542, 36230, 38294, 38982, 39670, 40358,
    41046, 41734, 43799, 44487, 45175, 45863, 46551, 47239, 47927, 49303,
    49991, 50679, 51367, 52056, 52744, 53432, 54120, 54808, 55496, 56184,
    56872, 57560, 58248, 58936, 59624, 60312, 61000, 61689, 62377, 63065,
    63753, 64441, 65129
  ];
  var RHYTHM_NEON_HARD = [
    5267, 5955, 7331, 8019, 9395, 10083, 11459, 12147, 13523, 14211,
    16276, 16964, 17652, 17996, 18340, 19716, 20404, 21092, 21780, 22468,
    23156, 23500, 23844, 24533, 27285, 27973, 28661, 29349, 30037, 30725,
    31413, 32101, 32789, 33478, 34166, 34510, 34854, 35542, 36230, 38294,
    38982, 39670, 40358, 41046, 41390, 41734, 42422, 42766, 43111, 44487,
    45175, 45519, 45863, 46551, 46895, 47239, 47927, 48271, 49303, 49647,
    49991, 50679, 51023, 51367, 52056, 52400, 52744, 53432, 53776, 54120,
    54808, 55152, 55496, 56184, 56528, 56872, 57560, 57904, 58248, 58936,
    59280, 59624, 60312, 60656, 61000, 61689, 62033, 62377, 63065, 63409,
    63753, 64441, 64785, 65129
  ];
  /* 💎 아주 NICE — v88
   * ▸ 오디오: audio/ajunice-55s.mp3 (123 BPM · 1박 488ms · 55초)
   * ▸ 초급 45 · 중간 68 · 어려움 82 박자 (tmp/6songs/charts.json 그대로 — 손대지 않음)
   * ▸ 첫 노트 5.04초 · 마지막 노트 초급 52.96초 / 중간 52.96초 / 어려움 52.96초 (곡 55초)
   * ▸ 가장 짧은 간격 초급 978ms · 중간 489ms · 어려움 340ms (센서 반동 230ms 보다 넉넉)
   * ▸ 🎧 미리듣기 하이라이트 16초부터 15초
   */
  var RHYTHM_AJUNICE_EASY = [
    5040, 6018, 6996, 7974, 8952, 9930, 10908, 11886, 12864, 13842,
    14820, 15798, 16776, 17754, 18732, 19710, 20688, 21666, 22644, 23622,
    24600, 25578, 26556, 27534, 28512, 29490, 30468, 32424, 33402, 34380,
    35358, 36336, 37314, 38292, 40248, 41226, 42204, 44160, 45138, 46116,
    48072, 49050, 50028, 51984, 52962
  ];
  var RHYTHM_AJUNICE_NORMAL = [
    5040, 5529, 6018, 6996, 7485, 7974, 8952, 9441, 9930, 10908,
    11397, 11886, 12864, 13353, 13842, 14820, 15309, 15798, 16776, 17265,
    17754, 18732, 19221, 19710, 20688, 21177, 21666, 22644, 23133, 23622,
    24600, 25089, 25578, 26556, 27045, 27534, 28512, 29001, 29490, 30468,
    30957, 31446, 32424, 33402, 34380, 34869, 35358, 36336, 37314, 38292,
    39270, 40248, 41226, 42204, 43182, 44160, 44649, 45138, 46116, 47094,
    48072, 49050, 50028, 50517, 51006, 51984, 52473, 52962
  ];
  var RHYTHM_AJUNICE_HARD = [
    5040, 5380, 6018, 6507, 6996, 7485, 7974, 8463, 8952, 9292,
    9930, 10419, 10908, 11397, 11886, 12375, 12864, 13204, 13842, 14331,
    14820, 15309, 15798, 16287, 16776, 17265, 17754, 18243, 18732, 19221,
    19710, 20688, 21177, 21666, 22155, 22644, 23133, 23622, 24111, 24600,
    25089, 25578, 26067, 26556, 27045, 28512, 29001, 29490, 29979, 30468,
    30957, 31446, 31935, 32913, 33402, 34380, 34869, 36336, 37314, 37803,
    38781, 39270, 39759, 40248, 40737, 41226, 41715, 42204, 44160, 44649,
    45138, 45627, 46116, 46605, 47583, 48072, 49050, 49539, 50517, 51984,
    52473, 52962
  ];
  /* 🔥 REDRED — v88
   * ▸ 오디오: audio/redred-72s.mp3 (120 BPM · 1박 500ms · 1분 12초)
   * ▸ 초급 60 · 중간 89 · 어려움 109 박자 (tmp/6songs/charts.json 그대로 — 손대지 않음)
   * ▸ 첫 노트 5.09초 · 마지막 노트 초급 69.92초 / 중간 69.92초 / 어려움 69.92초 (곡 1분 12초)
   * ▸ 가장 짧은 간격 초급 997ms · 중간 498ms · 어려움 340ms (센서 반동 230ms 보다 넉넉)
   * ▸ 🎧 미리듣기 하이라이트 37초부터 15초
   */
  var RHYTHM_REDRED_EASY = [
    5088, 6085, 7083, 9078, 10075, 11073, 13068, 14065, 15063, 17058,
    18055, 19053, 20050, 21048, 22045, 23043, 24040, 25038, 26035, 27033,
    28030, 29028, 30025, 31023, 32020, 33018, 34015, 35013, 36010, 37008,
    38005, 39003, 40000, 40998, 41995, 42993, 43990, 44988, 45985, 46983,
    47980, 48978, 49975, 50973, 51970, 52968, 53965, 54963, 55960, 56958,
    57955, 58953, 60948, 61945, 62943, 64938, 65935, 66933, 68928, 69925
  ];
  var RHYTHM_REDRED_NORMAL = [
    5088, 6085, 7083, 8080, 9078, 10075, 11073, 12070, 13068, 14065,
    15063, 16060, 17058, 18055, 19053, 19551, 20050, 21048, 21546, 22045,
    23043, 23541, 24040, 25038, 25536, 26035, 27033, 27531, 28030, 29028,
    29526, 30025, 31023, 31521, 32020, 33018, 33516, 34015, 35013, 35511,
    36010, 37008, 37506, 38005, 39003, 39501, 40000, 40998, 41497, 41995,
    42993, 43492, 43990, 44988, 45487, 45985, 46983, 47482, 47980, 48978,
    49477, 49975, 50973, 51472, 51970, 52968, 53467, 53965, 54963, 55462,
    55960, 56958, 57955, 58953, 59452, 59950, 60948, 61945, 62943, 63442,
    63940, 64938, 65935, 66933, 67432, 67930, 68928, 69427, 69925
  ];
  var RHYTHM_REDRED_HARD = [
    5088, 5586, 6584, 7083, 8080, 8579, 9576, 10075, 11073, 11571,
    13068, 14065, 14564, 15561, 16060, 17058, 17556, 18554, 19053, 19551,
    21048, 21546, 22045, 22544, 23043, 23541, 24040, 24539, 25038, 25536,
    26035, 26534, 27033, 27531, 28030, 29028, 29368, 30025, 30524, 31023,
    31521, 32020, 32519, 33018, 33358, 34015, 34514, 35013, 35511, 36010,
    36509, 37008, 37348, 38005, 38504, 39003, 39501, 40000, 40499, 40998,
    41338, 41995, 42494, 42993, 43492, 44988, 45487, 45985, 46484, 46983,
    47482, 47980, 48479, 48978, 49477, 49975, 50474, 50973, 51472, 52968,
    53467, 53965, 54464, 54963, 55462, 55960, 56459, 56958, 57457, 57955,
    58454, 58953, 59452, 60948, 61945, 62444, 62943, 63442, 63940, 64439,
    64938, 65437, 65935, 66434, 66933, 67432, 68928, 69427, 69925
  ];
  /* 🥂 로제 & 브루노 마스 - APT. — v90 (요청 곡 · 57초까지 컷 + 끝 1.5초 페이드아웃)
   * ▸ 오디오: audio/apt-57s.mp3 (149 BPM · 1박 402.68ms · 57초)
   * ▸ 초급 61 · 중간 91 · 어려움 123 박자 (tmp/4songs/charts.json 그대로 — 손대지 않음)
   * ▸ 첫 노트 초급 5.19초 · 마지막 노트 초급 55.09초 / 중간 55.09초 / 어려움 55.09초 (곡 57초)
   * ▸ 가장 짧은 간격 383ms (센서 반동 230ms 보다 큼)
   * ▸ 🎧 미리듣기 하이라이트 28초부터 15초
   */
  var RHYTHM_APT_EASY = [
    5192, 6792, 7605, 8406, 9207, 10008, 10797, 11598, 12411, 13212,
    14013, 14826, 15627, 16428, 17241, 18042, 18843, 19656, 20457, 21269,
    22071, 22872, 23684, 24485, 26099, 26900, 27701, 28514, 29315, 30128,
    30929, 31730, 32543, 33344, 34157, 34958, 35759, 36571, 37373, 38174,
    38986, 39787, 40600, 41401, 42202, 43003, 43851, 44655, 45430, 46231,
    47032, 47845, 48646, 49459, 50260, 51061, 51873, 52674, 53476, 54288,
    55089
  ];
  var RHYTHM_APT_NORMAL = [
    5192, 5595, 6792, 7605, 7999, 8406, 9207, 9613, 10008, 10797,
    11192, 11598, 12411, 12806, 13212, 14013, 14420, 14826, 15627, 16033,
    16428, 17241, 17636, 18042, 18843, 19249, 19656, 20457, 20863, 21269,
    22071, 22477, 22872, 23684, 24091, 24485, 25693, 26099, 26900, 27307,
    27701, 28514, 28909, 29315, 30128, 30523, 30929, 31730, 32136, 32543,
    33344, 33750, 34157, 34958, 35364, 35759, 36571, 36966, 37373, 38174,
    38580, 38986, 39787, 40194, 40600, 41401, 41796, 42202, 43003, 43410,
    43851, 44655, 45430, 45825, 46231, 47032, 47438, 47845, 48646, 49052,
    49459, 50260, 50654, 51061, 51873, 52268, 52674, 53476, 53882, 54288,
    55089
  ];
  var RHYTHM_APT_HARD = [
    5192, 5595, 6792, 7187, 7605, 7999, 8406, 8800, 9207, 9613,
    10008, 10391, 10797, 11192, 11598, 12005, 12411, 12806, 13212, 13607,
    14013, 14420, 14826, 15221, 15627, 16033, 16428, 16834, 17241, 17636,
    18042, 18448, 18843, 19249, 19656, 20050, 20457, 20863, 21269, 21664,
    22071, 22477, 22872, 23278, 23684, 24091, 24485, 24892, 25298, 25693,
    26099, 26494, 26900, 27307, 27701, 28108, 28514, 28909, 29315, 29722,
    30128, 30523, 30929, 31335, 31730, 32136, 32543, 32938, 33344, 33750,
    34157, 34551, 34958, 35364, 35759, 36165, 36571, 36966, 37373, 37779,
    38174, 38580, 38986, 39381, 39787, 40194, 40600, 40995, 41401, 41796,
    42202, 42609, 43003, 43410, 43851, 44269, 44655, 45047, 45430, 45825,
    46231, 46626, 47032, 47438, 47845, 48239, 48646, 49052, 49459, 49853,
    50260, 50654, 51061, 51467, 51873, 52268, 52674, 53069, 53476, 53882,
    54288, 54683, 55089
  ];

  /* 💫 에스파 - Supernova — v90 (요청 곡 · 56초까지 컷 + 끝 1.5초 페이드아웃)
   * ▸ 오디오: audio/supernova-56s.mp3 (120 BPM · 1박 500.0ms · 56초)
   * ▸ 초급 49 · 중간 97 · 어려움 124 박자 (tmp/4songs/charts.json 그대로 — 손대지 않음)
   * ▸ 첫 노트 초급 5.48초 · 마지막 노트 초급 53.44초 / 중간 53.95초 / 어려움 54.21초 (곡 56초)
   * ▸ 가장 짧은 간격 185ms (어려움 · v91 반동 거르기 230ms 보다 짧은 붙은 노트 —
   *   한 번 찼을 때는 앞 노트만 들어가고, 진짜로 두 번 차면 230ms 뒤~판정 폭 안에서 두 번째 노트로 들어갑니다)
   * ▸ 🎧 미리듣기 하이라이트 40초부터 15초
   */
  var RHYTHM_SUPERNOVA_EASY = [
    5480, 6502, 7454, 8452, 9451, 10449, 11447, 12446, 13444, 14443,
    15441, 16440, 17450, 18448, 19447, 20445, 21444, 22442, 23441, 24451,
    25449, 26448, 27446, 28444, 29443, 30441, 31451, 32450, 33448, 34447,
    35445, 36444, 37442, 38452, 39497, 40480, 41448, 42446, 43445, 44443,
    45441, 46440, 47450, 48448, 49447, 50445, 51444, 52442, 53441
  ];
  var RHYTHM_SUPERNOVA_NORMAL = [
    4992, 5480, 6502, 6954, 7454, 7953, 8452, 8951, 9451, 9950,
    10449, 10948, 11447, 11958, 12446, 12934, 13444, 13955, 14443, 14954,
    15441, 15952, 16440, 16951, 17450, 17949, 18448, 18947, 19447, 19958,
    20445, 20944, 21444, 21954, 22442, 22953, 23441, 23951, 24451, 24950,
    25449, 25948, 26448, 26958, 27446, 27957, 28444, 28955, 29443, 29954,
    30441, 30952, 31451, 31951, 32450, 32949, 33448, 33959, 34447, 34958,
    35445, 35956, 36444, 36955, 37442, 37953, 38452, 38951, 39497, 40480,
    40960, 41448, 41958, 42446, 42957, 43445, 43955, 44443, 44954, 45441,
    45952, 46440, 46951, 47450, 47949, 48448, 48959, 49447, 49958, 50445,
    50956, 51444, 51955, 52442, 52953, 53441, 53952
  ];
  var RHYTHM_SUPERNOVA_HARD = [
    4992, 5480, 5980, 6502, 6954, 7230, 7454, 7953, 8452, 8951,
    9218, 9451, 9950, 10449, 10948, 11204, 11447, 11958, 12446, 12934,
    13259, 13444, 13955, 14443, 14954, 15256, 15441, 15952, 16440, 16695,
    16951, 17450, 17949, 18448, 18947, 19203, 19447, 19958, 20445, 20944,
    21444, 21954, 22210, 22442, 22953, 23441, 23951, 24207, 24451, 24950,
    25449, 25948, 26227, 26448, 26958, 27446, 27957, 28444, 28735, 28955,
    29443, 29954, 30209, 30441, 30952, 31451, 31951, 32218, 32450, 32949,
    33448, 33959, 34447, 34958, 35236, 35445, 35956, 36444, 36746, 36955,
    37442, 37953, 38220, 38452, 38951, 39497, 40008, 40480, 40960, 41215,
    41448, 41958, 42446, 42957, 43212, 43445, 43955, 44443, 44710, 44954,
    45441, 45952, 46208, 46440, 46951, 47450, 47949, 48205, 48448, 48959,
    49447, 49737, 49958, 50445, 50956, 51212, 51444, 51955, 52442, 52709,
    52953, 53441, 53952, 54207
  ];

  /* 🖤 ATEEZ - BAD — v90 (요청 곡 · 54초까지 컷 + 끝 1.5초 페이드아웃)
   * ▸ 오디오: audio/bad-54s.mp3 (123 BPM · 1박 487.8ms · 54초)
   * ▸ 초급 34 · 중간 76 · 어려움 99 박자 (tmp/4songs/charts.json 그대로 — 손대지 않음)
   * ▸ 첫 노트 초급 6.11초 · 마지막 노트 초급 51.91초 / 중간 51.91초 / 어려움 51.91초 (곡 54초)
   * ▸ 가장 짧은 간격 185ms (어려움 · v91 반동 거르기 230ms 보다 짧은 붙은 노트 —
   *   한 번 찼을 때는 앞 노트만 들어가고, 진짜로 두 번 차면 230ms 뒤~판정 폭 안에서 두 번째 노트로 들어갑니다)
   * ▸ 🎧 미리듣기 하이라이트 23초부터 15초
   */
  var RHYTHM_BAD_EASY = [
    6109, 8034, 9079, 9985, 11981, 13932, 15859, 16823, 17810, 19725,
    21687, 23626, 24660, 25658, 27597, 28548, 29489, 31463, 32450, 33460,
    35341, 36353, 37361, 39323, 40298, 41262, 43201, 44164, 45128, 47067,
    48054, 49006, 50933, 51908
  ];
  var RHYTHM_BAD_NORMAL = [
    4645, 6109, 6560, 8034, 8548, 9079, 9567, 9985, 10499, 11505,
    11981, 12458, 13433, 13932, 14401, 15372, 15859, 16353, 16823, 17310,
    17810, 18304, 19249, 19725, 20255, 21177, 21687, 22198, 23626, 24207,
    24660, 25112, 25658, 26146, 27040, 27597, 28073, 28548, 29025, 29489,
    30012, 30964, 31463, 31951, 32450, 32891, 33460, 33878, 34842, 35341,
    35817, 36353, 36804, 37361, 37816, 39323, 39767, 40298, 40774, 41262,
    41749, 43201, 43688, 44164, 44652, 45128, 45616, 47067, 47554, 48054,
    48518, 49006, 49493, 50933, 51421, 51908
  ];
  var RHYTHM_BAD_HARD = [
    4645, 6109, 6560, 8034, 8548, 8847, 9079, 9567, 9985, 10298,
    10499, 11505, 11981, 12458, 12957, 13433, 13932, 14401, 15372, 15859,
    16353, 16823, 17310, 17810, 18304, 18762, 19249, 19725, 20255, 20701,
    21177, 21687, 22198, 22953, 23220, 23626, 24207, 24660, 24927, 25112,
    25658, 26146, 27040, 27597, 28073, 28548, 29025, 29279, 29489, 30012,
    30488, 30964, 31463, 31951, 32206, 32450, 32891, 33460, 33878, 34377,
    34842, 35341, 35608, 35817, 36353, 36804, 37082, 37361, 37816, 38359,
    38847, 39323, 39767, 40054, 40298, 40774, 41262, 41749, 42237, 42713,
    43201, 43688, 44164, 44652, 45128, 45616, 46103, 46579, 47067, 47554,
    48054, 48518, 49006, 49493, 49981, 50457, 50933, 51421, 51908
  ];

  /* 🥤 사자보이즈 - SODA POP — v90 (요청 곡 · 39초까지 컷 + 끝 1.5초 페이드아웃)
   * ▸ 오디오: audio/sodapop-39s.mp3 (126 BPM · 1박 476.19ms · 39초)
   * ▸ 초급 34 · 중간 67 · 어려움 78 박자 (tmp/4songs/charts.json 그대로 — 손대지 않음)
   * ▸ 첫 노트 초급 5.05초 · 마지막 노트 초급 36.45초 / 중간 36.93초 / 어려움 36.93초 (곡 39초)
   * ▸ 가장 짧은 간격 186ms (어려움 · v91 반동 거르기 230ms 보다 짧은 붙은 노트 —
   *   한 번 찼을 때는 앞 노트만 들어가고, 진짜로 두 번 차면 230ms 뒤~판정 폭 안에서 두 번째 노트로 들어갑니다)
   * ▸ 🎧 미리듣기 하이라이트 16초부터 15초
   */
  var RHYTHM_SODAPOP_EASY = [
    5050, 6014, 6954, 7895, 8858, 9799, 10762, 11703, 12666, 13607,
    14582, 15511, 16463, 17415, 18367, 19319, 20271, 21223, 22175, 23127,
    24079, 25031, 25983, 26935, 27887, 28839, 29791, 30755, 31695, 32647,
    33599, 34551, 35503, 36455
  ];
  var RHYTHM_SODAPOP_NORMAL = [
    4563, 5050, 6014, 6467, 6954, 7895, 8359, 8858, 9323, 9799,
    10275, 10762, 11227, 11703, 12190, 12666, 13131, 13607, 14083, 14582,
    15058, 15511, 15987, 16463, 16916, 17415, 17868, 18367, 18820, 19319,
    19772, 20271, 20724, 21223, 21676, 22175, 22628, 23127, 23580, 24079,
    24532, 25031, 25484, 25983, 26436, 26935, 27388, 27887, 28340, 28839,
    29292, 29791, 30267, 30755, 31231, 31695, 32171, 32647, 33123, 33599,
    34075, 34551, 35027, 35503, 35979, 36455, 36931
  ];
  var RHYTHM_SODAPOP_HARD = [
    4563, 5050, 5515, 6014, 6467, 6954, 7407, 7895, 8359, 8858,
    9323, 9799, 10275, 10530, 10762, 11227, 11703, 12190, 12666, 13131,
    13607, 14083, 14582, 15058, 15511, 15987, 16463, 16916, 17183, 17415,
    17868, 18367, 18820, 19087, 19319, 19772, 20271, 20724, 20991, 21223,
    21676, 22175, 22628, 22895, 23127, 23580, 24079, 24346, 24532, 25031,
    25484, 25751, 25983, 26436, 26935, 27388, 27655, 27887, 28340, 28839,
    29292, 29559, 29791, 30267, 30755, 31231, 31695, 32171, 32647, 33123,
    33599, 34075, 34551, 35027, 35503, 35979, 36455, 36931
  ];
  /* 앨범 표지 (곡 선택 화면) — art/ 아래 512×512 PNG */
  var RHYTHM_COVERS = {
    basic: 'art/album-basic110.png',
    fast: 'art/album-fast130.png',
    kpop: 'art/album-kpop60.png',
    arrest: 'art/album-arrest.png',
    musthavelove: 'art/album-musthavelove.png',
    quit: 'art/album-quit.png',
    hello: 'art/album-hello.png',
    hypeboy: 'art/album-hypeboy.png',
    beethoven: 'art/album-beethoven.png',
    neon: 'art/album-neon.png',
    ajunice: 'art/album-ajunice.png',
    redred: 'art/album-redred.png',
    apt: 'art/album-apt.png',
    supernova: 'art/album-supernova.png',
    bad: 'art/album-bad.png',
    sodapop: 'art/album-sodapop.png',
    custom: 'art/album-custom.png'
  };
  /* 🎧 곡 선택 '1초 멈추면 하이라이트' 미리듣기 — 곡마다 그 곡이 가장 좋은 대목의 시작(초)
   *   musthavelove 21초(후렴) · arrest 62초(마지막 후렴) · kpop 42초(드롭) · quit 39초(마지막 후렴)
   *   기본·빠른 비트는 합성 데모라 0초(처음)부터 들려줍니다.
   *   'custom'(내 노래)은 곡 정보로 계산합니다 — rhythmPreviewStartSec() 참고. */
  var RHYTHM_PREVIEW_SEC = {
    basic: 0, fast: 0, kpop: 42, arrest: 62, musthavelove: 21, quit: 39,
    hello: 89,
    hypeboy: 67,
    beethoven: 17,
    neon: 50,
    ajunice: 16,
    redred: 37,
    apt: 28,
    supernova: 40,
    bad: 23,
    sodapop: 16
  };
  /* 내장 곡 (외부 파일 없이 Web Audio 로 합성하는 데모 2곡 + 실제 음원 14곡) */
  var RHYTHM_TRACKS = [
    { id: 'basic', label: '🥁 기본 비트 110', bpm: 110, durationMs: RHYTHM_DEMO_MS, desc: '기본 비트 110 BPM (30초)',
      previewStartSec: 0 },
    { id: 'fast', label: '⚡ 빠른 비트 130', bpm: 130, durationMs: RHYTHM_DEMO_MS, desc: '빠른 비트 130 BPM (30초)',
      previewStartSec: 0 },
    { id: 'kpop', label: '🔥 케이팝 60초', bpm: 135, durationMs: 60444, offsetMs: 0,
      desc: '🔥 케이팝 전투력MAX (60초)', audio: 'audio/kpop-max-60s.mp3', notes: RHYTHM_KPOP_NORMAL,
      previewStartSec: 42,
      charts: { easy: RHYTHM_KPOP_EASY, normal: RHYTHM_KPOP_NORMAL, hard: RHYTHM_KPOP_HARD }, builtin: true },
    { id: 'arrest', label: '🚓 체포하겠어', bpm: 145.98, durationMs: 83100, offsetMs: 0,
      desc: '🚓 체포하겠어 (ILLIT) · 83초', audio: 'audio/arrest-83s.mp3', notes: RHYTHM_ARREST_NORMAL,
      previewStartSec: 62,
      charts: { easy: RHYTHM_ARREST_EASY, normal: RHYTHM_ARREST_NORMAL, hard: RHYTHM_ARREST_HARD }, builtin: true },
    { id: 'musthavelove', label: '❄️ Must Have Love', bpm: 150, durationMs: 78000, offsetMs: 0,
      desc: '❄️ Must Have Love (SG워너비·브아걸) · 1분 18초', audio: 'audio/must-have-love-78s.mp3', notes: RHYTHM_MHL_NORMAL,
      previewStartSec: 21,
      charts: { easy: RHYTHM_MHL_EASY, normal: RHYTHM_MHL_NORMAL, hard: RHYTHM_MHL_HARD }, builtin: true },
    { id: 'quit', label: '💼 퇴사할게요', bpm: 120, durationMs: 78000, offsetMs: 0,
      desc: '💼 퇴사할게요 (SOYEON) · 1분 18초', audio: 'audio/quit-78s.mp3', notes: RHYTHM_QUIT_NORMAL,
      previewStartSec: 39,
      charts: { easy: RHYTHM_QUIT_EASY, normal: RHYTHM_QUIT_NORMAL, hard: RHYTHM_QUIT_HARD }, builtin: true },
    { id: 'hello', label: '👋 안녕', bpm: 92, durationMs: 109000, offsetMs: 0,
      desc: '👋 안녕 · 1분 49초', audio: 'audio/hello-109s.mp3', notes: RHYTHM_HELLO_NORMAL,
      previewStartSec: 89,
      charts: { easy: RHYTHM_HELLO_EASY, normal: RHYTHM_HELLO_NORMAL, hard: RHYTHM_HELLO_HARD }, builtin: true },
    { id: 'hypeboy', label: '🐰 Hype Boy', bpm: 100, durationMs: 90000, offsetMs: 0,
      desc: '🐰 Hype Boy · 1분 30초', audio: 'audio/hypeboy-90s.mp3', notes: RHYTHM_HYPEBOY_NORMAL,
      previewStartSec: 67,
      charts: { easy: RHYTHM_HYPEBOY_EASY, normal: RHYTHM_HYPEBOY_NORMAL, hard: RHYTHM_HYPEBOY_HARD }, builtin: true },
    { id: 'beethoven', label: '🎻 베토벤 바이러스', bpm: 154, durationMs: 80000, offsetMs: 0,
      desc: '🎻 베토벤 바이러스 · 1분 20초', audio: 'audio/beethoven-80s.mp3', notes: RHYTHM_BEETHOVEN_NORMAL,
      previewStartSec: 17,
      charts: { easy: RHYTHM_BEETHOVEN_EASY, normal: RHYTHM_BEETHOVEN_NORMAL, hard: RHYTHM_BEETHOVEN_HARD }, builtin: true },
    { id: 'neon', label: '💚 NEON', bpm: 87, durationMs: 67000, offsetMs: 0,
      desc: '💚 NEON · 1분 7초', audio: 'audio/neon-67s.mp3', notes: RHYTHM_NEON_NORMAL,
      previewStartSec: 50,
      charts: { easy: RHYTHM_NEON_EASY, normal: RHYTHM_NEON_NORMAL, hard: RHYTHM_NEON_HARD }, builtin: true },
    { id: 'ajunice', label: '💎 아주 NICE', bpm: 123, durationMs: 55000, offsetMs: 0,
      desc: '💎 아주 NICE · 55초', audio: 'audio/ajunice-55s.mp3', notes: RHYTHM_AJUNICE_NORMAL,
      previewStartSec: 16,
      charts: { easy: RHYTHM_AJUNICE_EASY, normal: RHYTHM_AJUNICE_NORMAL, hard: RHYTHM_AJUNICE_HARD }, builtin: true },
    { id: 'redred', label: '🔥 REDRED', bpm: 120, durationMs: 72000, offsetMs: 0,
      desc: '🔥 REDRED · 1분 12초', audio: 'audio/redred-72s.mp3', notes: RHYTHM_REDRED_NORMAL,
      previewStartSec: 37,
      charts: { easy: RHYTHM_REDRED_EASY, normal: RHYTHM_REDRED_NORMAL, hard: RHYTHM_REDRED_HARD }, builtin: true },
    { id: 'apt', label: '🥂 APT.', bpm: 149, durationMs: 57000, offsetMs: 0,
      desc: '🥂 APT. (로제 & 브루노 마스) · 57초', audio: 'audio/apt-57s.mp3', notes: RHYTHM_APT_NORMAL,
      previewStartSec: 28,
      charts: { easy: RHYTHM_APT_EASY, normal: RHYTHM_APT_NORMAL, hard: RHYTHM_APT_HARD }, builtin: true },
    { id: 'supernova', label: '💫 Supernova', bpm: 120, durationMs: 56000, offsetMs: 0,
      desc: '💫 Supernova (에스파) · 56초', audio: 'audio/supernova-56s.mp3', notes: RHYTHM_SUPERNOVA_NORMAL,
      previewStartSec: 40,
      charts: { easy: RHYTHM_SUPERNOVA_EASY, normal: RHYTHM_SUPERNOVA_NORMAL, hard: RHYTHM_SUPERNOVA_HARD }, builtin: true },
    { id: 'bad', label: '🖤 BAD', bpm: 123, durationMs: 54000, offsetMs: 0,
      desc: '🖤 BAD (ATEEZ) · 54초', audio: 'audio/bad-54s.mp3', notes: RHYTHM_BAD_NORMAL,
      previewStartSec: 23,
      charts: { easy: RHYTHM_BAD_EASY, normal: RHYTHM_BAD_NORMAL, hard: RHYTHM_BAD_HARD }, builtin: true },
    { id: 'sodapop', label: '🥤 SODA POP', bpm: 126, durationMs: 39000, offsetMs: 0,
      desc: '🥤 SODA POP (사자보이즈) · 39초', audio: 'audio/sodapop-39s.mp3', notes: RHYTHM_SODAPOP_NORMAL,
      previewStartSec: 16,
      charts: { easy: RHYTHM_SODAPOP_EASY, normal: RHYTHM_SODAPOP_NORMAL, hard: RHYTHM_SODAPOP_HARD }, builtin: true },
  ];
  /* 🎧 미리듣기 시작 지점(초) — 차트(또는 곡 id)에서 골라 줍니다.
   *   ▸ 내장 곡: RHYTHM_PREVIEW_SEC 의 고정 값 (곡마다 정해 둔 하이라이트)
   *   ▸ 차트에 previewStartSec 가 있으면 그 값이 우선 (가이드에서 직접 정한 곡)
   *   ▸ 내 노래(custom): 시작 지점(startMs) + 곡 길이의 1/3(최대 20초) 들어간 곳 */
  function rhythmPreviewStartSec(chart) {
    if (chart && typeof chart === 'string') chart = rhythmTrack(chart);
    var o = (chart && typeof chart === 'object') ? chart : {};
    var fixedChart = num(o.previewStartSec, NaN);
    if (isFinite(fixedChart)) return Math.max(0, Math.round(fixedChart));
    var fixed = RHYTHM_PREVIEW_SEC[sanitizeRhythmTrack(o.track || o.id || 'basic')];
    if (fixed !== undefined) return Math.max(0, Math.round(fixed));
    var startMs = Math.max(0, num(o.startMs, 0));
    var durMs = num(o.durationMs, 30000);
    if (!(durMs > 0)) durMs = 30000;
    return Math.max(0, Math.round(startMs / 1000 + Math.min(20, durMs / 3000)));
  }

  /* 곡 id → 앨범 표지 경로 (모르는 id 는 내 노래 표지) */
  function rhythmCover(id) {
    return RHYTHM_COVERS[sanitizeRhythmTrack(id)] || RHYTHM_COVERS.basic;
  }
  function rhythmTracks() {
    return RHYTHM_TRACKS.map(function (t) {
      var o = { id: t.id, label: t.label, bpm: t.bpm, durationMs: t.durationMs, desc: t.desc, cover: rhythmCover(t.id) };
      o.previewStartSec = rhythmPreviewStartSec(t);      /* 🎧 1초 멈추면 흘릴 하이라이트 시작(초) */
      if (t.builtin) o.builtin = true;
      if (t.audio) o.audio = t.audio;
      return o;
    });
  }
  function rhythmTrack(id) {
    var key = String(id || '');
    for (var i = 0; i < RHYTHM_TRACKS.length; i++) {
      if (RHYTHM_TRACKS[i].id === key) return RHYTHM_TRACKS[i];
    }
    return RHYTHM_TRACKS[0];
  }
  /* 곡 고르기: 내장 곡(기본·빠른·케이팝 60초·체포하겠어·Must Have Love·퇴사할게요) 또는 직접 불러온 'custom' */
  function sanitizeRhythmTrack(v) {
    var s = String(v == null ? '' : v);
    if (s === 'custom') return s;
    for (var i = 0; i < RHYTHM_TRACKS.length; i++) if (RHYTHM_TRACKS[i].id === s) return s;
    return 'basic';
  }
  /* 노트 배열 정리 — 0 이상·오름차순·40ms 안에 붙은 중복은 버림 */
  function rhythmNormalizeNotes(raw) {
    var list = [];
    (Array.isArray(raw) ? raw : []).forEach(function (v) {
      var n = (v && typeof v === 'object') ? num(v.t !== undefined ? v.t : v.ms, NaN) : num(v, NaN);
      if (isFinite(n) && n >= 0) list.push(Math.round(n));
    });
    list.sort(function (a, b) { return a - b; });
    var notes = [];
    list.forEach(function (n) {
      if (!notes.length || n - notes[notes.length - 1] >= 40) notes.push(n);
    });
    return notes;
  }
  /* 난이도별 차트 묶음 { easy, normal, hard } 정리
   * ▸ 각 값은 노트 배열([ms…]) 또는 차트({ notes, durationMs, offsetMs, audio, stars }) 둘 다 됩니다. */
  function rhythmChartsMap(raw) {
    var o = (raw && typeof raw === 'object' && !Array.isArray(raw)) ? raw : {};
    var out = {}, any = false;
    RHYTHM_DIFF_KEYS.forEach(function (k) {
      var v = o[k];
      if (v === undefined || v === null) return;
      var src = Array.isArray(v) ? { notes: v } : v;
      var notes = rhythmNormalizeNotes(src.notes);
      if (!notes.length) return;
      var c = { notes: notes };
      if (!Array.isArray(v)) {
        if (src.durationMs !== undefined) c.durationMs = Math.max(notes[notes.length - 1] + 500, num(src.durationMs, 0));
        if (src.offsetMs !== undefined) c.offsetMs = Math.round(num(src.offsetMs, 0));
        if (src.audio) c.audio = String(src.audio);
        if (src.stars !== undefined) c.stars = src.stars;
        if (src.title) c.title = String(src.title).slice(0, 60);
      }
      out[k] = c; any = true;
    });
    return any ? out : null;
  }
  /* 🫧 쉬움 차트 — 노트를 솎아 냅니다(목표 약 58%).
   * ▸ 곡 전체에서 목표 개수만큼 고르게 띄엄띄엄 집습니다(같은 곡이면 언제나 같은 결과).
   * ▸ 집을 자리는 박(다운비트)에 붙은 노트를 먼저 고릅니다 — 박은 살아 있고 엇박만 빠집니다.
   * ▸ 남은 노트 사이는 최소 120ms 이상 띄웁니다. */
  function rhythmThinNotes(notes, bpm, ratio) {
    var list = Array.isArray(notes) ? notes.slice(0) : [];
    var r = num(ratio, RHYTHM_DIFFS[1].noteRatio);
    if (!(r > 0)) r = RHYTHM_DIFFS[1].noteRatio;
    if (r >= 1 || list.length < 4) return list;
    var bpmN = num(bpm, 0) > 0 ? num(bpm, 0) : 120;
    var beat = 60000 / bpmN;
    var n = list.length;
    var target = Math.max(2, Math.min(n, Math.round(n * r)));
    var onBeat = list.map(function (t) {
      var off = Math.abs(t - Math.round(t / beat) * beat);
      return off <= beat * 0.22;
    });
    var picked = {};
    var out = [];
    var step = target > 1 ? (n - 1) / (target - 1) : 0;
    var order = [0, -1, 1, -2, 2, -3, 3];
    for (var k = 0; k < target; k++) {
      var idx = Math.round(k * step);
      var best = -1;
      /* ① 그 자리 근처에서 박에 붙은 노트 먼저 */
      for (var a = 0; a < order.length; a++) {
        var j = idx + order[a];
        if (j < 0 || j >= n || picked[j]) continue;
        if (onBeat[j]) { best = j; break; }
      }
      /* ② 박에 붙은 노트가 없으면 가까운 아무 노트 */
      if (best < 0) {
        for (var b = 0; b < order.length; b++) {
          var j2 = idx + order[b];
          if (j2 >= 0 && j2 < n && !picked[j2]) { best = j2; break; }
        }
      }
      if (best >= 0) { picked[best] = 1; out.push(list[best]); }
    }
    out.sort(function (x, y) { return x - y; });
    var clean = [];
    out.forEach(function (t) {
      if (!clean.length || t - clean[clean.length - 1] >= 120) clean.push(t);
    });
    return clean;
  }
  /* ★ 난이도 별점(1~5) — 그 난이도에서 실제로 떨어지는 노트의 밀도(초당 개수) +
   * 판정이 얼마나 칼같은가(RHYTHM_DIFFS 의 starTight)를 함께 봅니다.
   * ▸ 초당 0.8개 이하면 가장 성기고, 4.0개면 가장 빽빽한 것으로 봅니다.
   * ▸ 🔁 v76: 떨어지는 속도가 세 난이도 모두 2.0초로 같아져서, 별점은 밀도 60% + 판정 폭 40% 로
   *   매깁니다(속도는 어느 난이도든 같으니 빼야 별점이 제값 — 예전 별점과 같은 값이 나옵니다).
   * ▸ 🔁 v92: 판정 폭(perfect+good)을 좁히면서, 그 폭을 0~1 로 재던 계산을 RHYTHM_DIFFS.starTight
   *   값으로 옮겼습니다 — v91 에서 보던 별점이 곡마다 그대로 나옵니다.
   * ▸ 차트·난이도에 stars 를 직접 적어 두면 그 값을 씁니다(수동 지정). */
  function rhythmManualStars(v, d) {
    if (v === undefined || v === null || v === '') return 0;
    var n = (v && typeof v === 'object')
      ? num(v[d.key] !== undefined ? v[d.key] : v[d.lanes], NaN)
      : num(v, NaN);
    if (!isFinite(n)) return 0;
    return Math.round(clamp(n, 1, 5));
  }
  function rhythmStarInfo(chart, lanes, trackStars) {
    var d = rhythmDiff(lanes);
    var c = (chart && typeof chart === 'object') ? chart : {};
    var notes = Array.isArray(c.notes) ? c.notes.length : 0;
    var durS = Math.max(1, num(c.durationMs, 30000) / 1000);
    var nps = round2(notes / durS);
    var dens = clamp((nps - 0.8) / (4.0 - 0.8), 0, 1);
    var spd = clamp((2400 - d.approachMs) / 900, 0, 1);   /* v76: 세 난이도 모두 0.44 (같음) */
    /* ★ 판정 폭 항 — 난이도 표의 starTight(0=가장 넓음 · 1=가장 좁음)를 그대로 씁니다.
     * ▸ v92 — 판정 폭을 좁혀도 이미 보던 ★ 가 그대로 나오도록, 예전 눈금(0 · 0.48 · 1)을
     *   RHYTHM_DIFFS 에 옮겨 적었습니다. */
    var tght = clamp(num(d.starTight, 0.48), 0, 1);
    var score = clamp(dens * 0.6 + tght * 0.4, 0, 1);
    var stars = clamp(Math.round(1 + score * 4), 1, 5);
    var manual = rhythmManualStars(c.stars !== undefined ? c.stars : trackStars, d);
    if (manual) stars = manual;
    return {
      stars: stars, manual: !!manual, nps: nps,
      density: round2(dens), speed: round2(spd), tightness: round2(tght), score: round2(score),
      lanes: d.lanes, key: d.key, label: d.label
    };
  }
  /* ★★★☆☆ 처럼 별 5칸 글자로 */
  function rhythmStarText(stars) {
    var n = clamp(Math.round(num(stars, 1)), 1, 5);
    var s = '';
    for (var i = 0; i < 5; i++) s += i < n ? '★' : '☆';
    return s;
  }
  /* 차트 + 난이도 → 그 난이도에서 실제로 떨어지는 노트
   * ▸ 난이도별 차트(charts.easy/normal/hard)가 있으면 그 차트를 그대로 씁니다(솎지 않음).
   * ▸ 한 장뿐인 차트는 쉬움에서만 노트를 솎아 내고(약 58%), 중간·어려움은 그대로입니다.
   * ▸ baseNotes 를 들고 있어서 같은 차트로 몇 번을 다시 만들어도(난이도 변경·다시 하기)
   *   이미 솎아 낸 노트를 또 솎아 내지 않습니다. */
  function rhythmChartForDifficulty(chart, lanes) {
    var src = (chart && typeof chart === 'object') ? chart : {};
    var d = rhythmDiff(lanes);
    var charts = src.charts ? rhythmChartsMap(src.charts) : null;
    var pick = (charts && charts[d.key]) ? charts[d.key] : null;
    /* allNotes = 이 곡의 전체 노트(낙이도와 상관없는 원본) — 낙이도를 오가도 기준이 흔들리지 않게 */
    var allNotes = Array.isArray(src.allNotes) ? src.allNotes.slice(0)
      : (Array.isArray(src.baseNotes) ? src.baseNotes.slice(0) : rhythmNormalizeNotes(src.notes));
    var baseNotes = pick ? pick.notes.slice(0) : allNotes.slice(0);
    /* 직접 만든 난이도별 차트가 있으면 그 노트를 그대로 씁니다 — 솎아 내지 않습니다 */
    var notes = (d.key === 'easy' && !pick) ? rhythmThinNotes(baseNotes, num(src.bpm, 0), d.noteRatio) : baseNotes.slice(0);
    var last = notes.length ? notes[notes.length - 1] : 0;
    var dur = num((pick && pick.durationMs) || src.durationMs, last + 2000);
    if (dur < last) dur = last + 1000;
    var out = {
      title: (pick && pick.title) || src.title || '내 노래',
      track: src.track || 'custom',
      bpm: num(src.bpm, 0),
      durationMs: Math.round(dur),
      offsetMs: Math.round(num(pick ? (pick.offsetMs !== undefined ? pick.offsetMs : src.offsetMs) : src.offsetMs, 0)),
      startMs: Math.max(0, Math.round(num(pick && pick.startMs !== undefined ? pick.startMs : src.startMs, 0))),
      notes: notes,
      baseNotes: baseNotes,
      allNotes: allNotes,
      demo: !!src.demo,
      builtin: !!src.builtin,
      audio: (pick && pick.audio) || src.audio || '',
      stars: (pick && pick.stars !== undefined) ? pick.stars : src.stars,
      diff: { lanes: d.lanes, key: d.key, label: d.label, sub: d.sub, approachMs: d.approachMs, perfectMs: d.perfectMs, goodMs: d.goodMs }
    };
    /* 🎧 곡 선택 미리듣기 시작 지점 — 차트가 정한 값 → 내장 곡 표 → 내 노래 계산 순서 */
    out.previewStartSec = rhythmPreviewStartSec(out);
    if (charts) out.charts = charts;
    out.starInfo = rhythmStarInfo(out, lanes);
    return out;
  }
  /* 내장 곡의 차트 — 실음원 곡은 저장된 박자를, 데모는 그 자리에서 합성한 차트를 돌려줍니다
   * lanes 를 주면 그 난이도의 노트로 맞춰 돌려줍니다(안 주면 중간 = 전체 노트).
   * 곡에 charts:easy/normal/hard 가 있으면 그 차트를, 아니면 전체 노트를 씁니다. */
  function rhythmTrackChart(id, lanes) {
    var t = rhythmTrack(id);
    var base;
    if (t && t.notes && t.notes.length) {
      base = {
        title: t.desc, track: t.id, bpm: t.bpm, durationMs: num(t.durationMs, 45000),
        offsetMs: num(t.offsetMs, 0), notes: t.notes.slice(0), audio: t.audio || '',
        demo: false, builtin: true
      };
      /* 🎧 곡마다 정해 둔 미리듣기 하이라이트 시작(초) */
      if (t.previewStartSec !== undefined) base.previewStartSec = Math.max(0, Math.round(num(t.previewStartSec, 0)));
    } else {
      base = buildDemoChart(t ? t.id : 'basic');
    }
    if (t && t.stars !== undefined) base.stars = t.stars;
    if (t && t.charts) base.charts = rhythmChartsMap(t.charts) || undefined;
    return rhythmChartForDifficulty(base, lanes);
  }
  /* 싱크 보정 — 센서·스피커 지연을 ±300ms 안에서 10ms 단위로 맞춥니다.
   * +값: 센서 신호가 늦게 올 때(늦은 타격을 박자 쪽으로 당겨 판정) */
  function sanitizeRhythmSync(v) {
    var n = Math.round(num(v, 0) / 10) * 10;
    return Math.round(clamp(n, -RHYTHM_SYNC_MAX, RHYTHM_SYNC_MAX));
  }
  /* 난이도(노트 줄 수) 1·2·3 만 허용 */
  function sanitizeRhythmLanes(v) {
    var n = Math.round(num(v, RHYTHM_LANES_DEFAULT));
    return RHYTHM_LANES.indexOf(n) >= 0 ? n : RHYTHM_LANES_DEFAULT;
  }
  function rhythmLanesLabel(v) {
    return RHYTHM_LANE_LABEL[sanitizeRhythmLanes(v)];
  }
  /* 난이도 한 벌 읽기 — 라벨·속도·판정 폭·색·노트 비율 */
  function rhythmDiff(v) {
    return RHYTHM_DIFFS[sanitizeRhythmLanes(v)] || RHYTHM_DIFFS[RHYTHM_LANES_DEFAULT];
  }
  function rhythmDiffKey(v) { return rhythmDiff(v).key; }
  function rhythmApproachMs(v) { return rhythmDiff(v).approachMs; }
  function rhythmPerfectMs(v) { return rhythmDiff(v).perfectMs; }
  function rhythmGoodMs(v) { return rhythmDiff(v).goodMs; }
  function rhythmVisualLanes() { return RHYTHM_VISUAL_LANES; }
  /* 허용 미스 0·5·10·15·20 만 허용 (기본 10 — 모르는 값은 기본으로) */
  function sanitizeRhythmMaxMiss(v) {
    var raw = String(v == null ? '' : v).trim();
    if (!raw) return RHYTHM_MAX_MISS_DEFAULT;
    var n = Math.round(num(raw, NaN));
    if (!isFinite(n)) return RHYTHM_MAX_MISS_DEFAULT;
    return RHYTHM_MAX_MISS_OPTIONS.indexOf(n) >= 0 ? n : RHYTHM_MAX_MISS_DEFAULT;
  }
  function rhythmMaxMissLabel(v) {
    var n = sanitizeRhythmMaxMiss(v);
    return n === 0 ? '무제한' : n + '미스';
  }
  /* 남은 생명 비율 0~1 — 무제한(0)이면 언제나 1(가득) */
  function rhythmHp(maxMiss, miss) {
    var m = sanitizeRhythmMaxMiss(maxMiss);
    if (!m) return 1;
    var left = m - Math.max(0, num(miss, 0));
    return clamp(left / m, 0, 1);
  }
  /* 허용 미스를 다 채워 아웃됐는지 (무제한이면 언제나 false) */
  function rhythmFailed(maxMiss, miss) {
    var m = sanitizeRhythmMaxMiss(maxMiss);
    return m > 0 && num(miss, 0) >= m;
  }
  function rhythmLanePattern(v) {
    return (RHYTHM_LANE_PATTERN[sanitizeRhythmLanes(v)] || RHYTHM_LANE_PATTERN[1]).slice(0);
  }
  /* 노트 순서 i → 화면 열(0..n-1). 같은 곡·같은 줄 수면 언제나 같은 자리 */
  function rhythmLaneAt(i, v) {
    var p = rhythmLanePattern(v);
    var k = Math.round(num(i, 0)) % p.length;
    if (k < 0) k += p.length;
    return p[k];
  }
  /* 노트 한 칸의 폭(%) — 줄 수에 따라 46 / 38 / 28 */
  function rhythmNoteWidth(v) {
    return RHYTHM_LANE_WIDTH[sanitizeRhythmLanes(v)] || RHYTHM_LANE_WIDTH[RHYTHM_VISUAL_LANES] || RHYTHM_LANE_WIDTH[1];
  }
  /* 열 번호 → 노트 중심 위치(%) */
  function rhythmLaneCenter(lane, v) {
    var n = sanitizeRhythmLanes(v);
    var k = clamp(Math.round(num(lane, 0)), 0, n - 1);
    return (k + 0.5) * 100 / n;
  }
  function rhythmSyncLabel(v) {
    var n = sanitizeRhythmSync(v);
    return (n > 0 ? '+' : '') + n + 'ms';
  }
  /* 🎯 싱크 테스트 — 4번째 박자에 찬 시각의 오차(ms) 여러 개 → 추천 싱크(ms)
   * ▸ 빈 회차(null/NaN)와 한 박자 이상 어긋난 값(±450ms 밖)은 버립니다
   * ▸ 남은 값의 가운데값(짝수면 가운데 둘의 평균)을 씁니다 — 한 번 크게 틀려도 흔들리지 않게
   * ▸ 결과는 실제 저장 값과 같은 10ms 단위 · ±300ms 안으로 맞춥니다 */
  var RHYTHM_SYNC_TEST_SPREAD = 450;
  function rhythmSyncFromSamples(list) {
    var vals = [];
    (Array.isArray(list) ? list : []).forEach(function (v) {
      if (v === null || v === undefined || v === '') return;
      var n = num(v, NaN);
      if (!isFinite(n)) return;
      if (Math.abs(n) > RHYTHM_SYNC_TEST_SPREAD) return;
      vals.push(Math.round(n));
    });
    if (!vals.length) return { sync: 0, median: 0, used: 0, dropped: (Array.isArray(list) ? list.length : 0) };
    vals.sort(function (a, b) { return a - b; });
    var mid = Math.floor(vals.length / 2);
    var med = vals.length % 2 ? vals[mid] : (vals[mid - 1] + vals[mid]) / 2;
    return {
      sync: sanitizeRhythmSync(med),
      median: Math.round(med),
      used: vals.length,
      dropped: (Array.isArray(list) ? list.length : 0) - vals.length
    };
  }
  /* 한 타격의 오차(ms)로 판정 */
  function rhythmJudge(deltaMs, perfectMs, goodMs) {
    var d = Math.abs(num(deltaMs, 1e9));
    var p = Math.max(1, num(perfectMs, RHYTHM_PERFECT_MS));
    var g = Math.max(p, num(goodMs, RHYTHM_GOOD_MS));
    if (d <= p) return 'perfect';
    if (d <= g) return 'good';
    return 'miss';
  }
  /* 내장 데모 비트의 차트를 만듭니다 (같은 곡이면 언제나 같은 박자) */
  function buildDemoChart(id, durationMs) {
    var track = rhythmTrack(id);
    var beat = 60000 / track.bpm;
    var total = Math.round(num(durationMs, track.durationMs));
    if (!(total > 0)) total = track.durationMs;
    /* 마디마다 쓰는 박자 모양 (박 단위) — 1/2박(엇박)까지 섞어 리듬을 만듭니다 */
    var patterns = track.id === 'fast'
      ? [[0, 1, 2, 3], [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5], [0, 1, 1.5, 2, 3], [0, 0.5, 1, 2, 2.5, 3]]
      : [[0, 1, 2, 3], [0, 1, 2, 2.5, 3], [0, 0.5, 1, 2, 3], [0, 1, 1.5, 2, 3, 3.5]];
    var bar = beat * 4;
    var start = beat * 2;                     /* 2박 쉬고 시작 */
    var notes = [];
    var i = 0;
    while (start + (i + 1) * bar <= total - beat * 0.5) {
      var pat = patterns[i % patterns.length];
      for (var k = 0; k < pat.length; k++) {
        notes.push(Math.round(start + i * bar + pat[k] * beat));
      }
      i++;
    }
    notes.sort(function (a, b) { return a - b; });
    var clean = [];
    notes.forEach(function (n) {
      if (!clean.length || n - clean[clean.length - 1] >= 120) clean.push(n);
    });
    return {
      title: track.desc, track: track.id, bpm: track.bpm,
      durationMs: total, offsetMs: 0, notes: clean, demo: true
    };
  }
  /* 불러온 차트 JSON 을 안전하게 정리합니다
   * ▸ charts:{easy,normal,hard} 가 들어 있으면 난이도별 차트로 함께 살립니다(v69).
   * ▸ stars 는 1~5 수동 별점(숫자 또는 {easy,normal,hard})입니다. */
  function normalizeRhythmChart(obj, fallbackTitle) {
    var o = (obj && typeof obj === 'object') ? obj : {};
    var notes = rhythmNormalizeNotes(o.notes);
    var last = notes.length ? notes[notes.length - 1] : 0;
    var dur = Math.round(num(o.durationMs, last + 2000));
    if (dur < last) dur = last + 1000;
    var title = String(o.title || fallbackTitle || '내 노래').replace(/[<>]/g, '').trim().slice(0, 60) || '내 노래';
    var out = {
      title: title, track: 'custom', bpm: num(o.bpm, 0),
      durationMs: dur, offsetMs: Math.round(num(o.offsetMs, 0)),
      /* ▶ 노래 시작 위치 — 박자(0ms)가 이 위치부터라고 보는 값 (v81) */
      startMs: Math.max(0, Math.round(num(o.startMs, 0))),
      notes: notes, demo: false
    };
    var charts = rhythmChartsMap(o.charts);
    if (charts) out.charts = charts;
    if (o.stars !== undefined) out.stars = o.stars;
    return out;
  }
  function rhythmNoteCount(chart) {
    return (chart && Array.isArray(chart.notes)) ? chart.notes.length : 0;
  }
  /* 노트와 타격을 짝지어 판정합니다.
   * notes   : 차트의 노트 시각(ms, 곡 시작 기준)
   * hits    : 타격 [{ t }] 또는 [t] (절대 시각 ms — 전광판/폰이 쓰는 서버 시각)
   * songStart : 곡 시작 절대 시각(ms)
   * opts.sync : 싱크 보정(ms), opts.now : 지금 곡 시각(ms) — 이 시각을 지난 노트만 MISS 로 확정
   */
  function judgeRhythm(notes, hits, songStart, opts) {
    var o = opts || {};
    var sync = sanitizeRhythmSync(o.sync);
    var perfect = Math.max(1, num(o.perfectMs, RHYTHM_PERFECT_MS));
    var good = Math.max(perfect, num(o.goodMs, RHYTHM_GOOD_MS));
    var songAt = num(songStart, 0);
    var nowSong = (o.now === undefined || o.now === null) ? Infinity : num(o.now);
    var times = [];
    (hits || []).forEach(function (h) {
      var t = (h && typeof h === 'object') ? num(h.t, NaN) : num(h, NaN);
      if (isFinite(t)) times.push(t);
    });
    times.sort(function (a, b) { return a - b; });
    var list = Array.isArray(notes) ? notes : [];
    var used = {};
    var rows = [];
    var cursor = 0;
    for (var i = 0; i < list.length; i++) {
      var noteMs = num(list[i], 0);
      var noteAt = songAt + noteMs + sync;
      var lo = noteAt - good;
      while (cursor < times.length && times[cursor] < lo) cursor++;
      var best = -1, bestAbs = Infinity;
      for (var j = cursor; j < times.length; j++) {
        if (times[j] > noteAt + good) break;
        if (used[j]) continue;
        var d = Math.abs(times[j] - noteAt);
        if (d < bestAbs) { bestAbs = d; best = j; }
      }
      if (best >= 0) {
        used[best] = 1;
        rows.push({
          index: i, note: noteMs, noteAt: noteAt, hitT: times[best],
          delta: times[best] - noteAt,
          grade: bestAbs <= perfect ? 'perfect' : 'good'
        });
      } else if (noteAt + good <= songAt + nowSong) {
        rows.push({ index: i, note: noteMs, noteAt: noteAt, hitT: null, delta: null, grade: 'miss' });
      } else {
        rows.push({ index: i, note: noteMs, noteAt: noteAt, hitT: null, delta: null, grade: 'pending' });
      }
    }
    return rows;
  }
  /* 🔁 반동 걸러내기 — 오름차순 타격 시각에서 withinMs(기본 230ms) 안의 두 번째부터는 버립니다.
   * 센서가 한 번의 발차기를 두 번 찍어도 노트 하나만 먹도록, 판정에 넣기 전에 한 번 거릅니다. */
  function debounceHitTimes(times, withinMs) {
    var w = Math.max(0, num(withinMs, RHYTHM_REBOUND_MS));
    var list = [];
    (times || []).forEach(function (v) {
      var t = (v && typeof v === 'object') ? num(v.t, NaN) : num(v, NaN);
      if (isFinite(t)) list.push(t);
    });
    list.sort(function (a, b) { return a - b; });
    var out = [];
    for (var i = 0; i < list.length; i++) {
      if (out.length && list[i] - out[out.length - 1] < w) continue;
      out.push(list[i]);
    }
    return out;
  }
  /* 판정 줄들을 점수·콤보·정확도로 모읍니다 */
  function rhythmStats(rows) {
    var list = Array.isArray(rows) ? rows : [];
    var perfect = 0, good = 0, miss = 0, pending = 0, combo = 0, maxCombo = 0;
    for (var i = 0; i < list.length; i++) {
      var g = list[i] && list[i].grade;
      if (g === 'perfect') { perfect++; combo++; }
      else if (g === 'good') { good++; combo++; }
      else if (g === 'miss') { miss++; combo = 0; }
      else pending++;
      if (combo > maxCombo) maxCombo = combo;
    }
    var total = list.length;
    var judged = perfect + good + miss;
    var score = perfect * RHYTHM_SCORE_PERFECT + good * RHYTHM_SCORE_GOOD;
    var accuracy = judged ? round2(((perfect + good * 0.5) / judged) * 100) : 100;
    return {
      notes: total, perfect: perfect, good: good, miss: miss, pending: pending,
      judged: judged, score: score, combo: combo, maxCombo: maxCombo,
      accuracy: accuracy, perfectRate: judged ? round2((perfect / judged) * 100) : 0
    };
  }
  /* 점수 → 등급 (결과 화면 문구) */
  function rhythmRank(accuracy) {
    var a = num(accuracy, 0);
    if (a >= 98) return { code: 'S', text: 'S · 완벽한 박자!', emoji: '🏆' };
    if (a >= 92) return { code: 'A', text: 'A · 박자가 살아 있어요', emoji: '🎵' };
    if (a >= 80) return { code: 'B', text: 'B · 좋아요!', emoji: '👏' };
    if (a >= 60) return { code: 'C', text: 'C · 조금 더 박자에 맞춰', emoji: '💪' };
    return { code: 'D', text: 'D · 다시 도전!', emoji: '🔁' };
  }
  /* 두 코너 점수 비교 — 점수 → PERFECT → GOOD → MISS 적은 쪽 */
  function rhythmWinner(red, blue) {
    var r = red || {}, b = blue || {};
    var rs = num(r.score), bs = num(b.score);
    if (rs !== bs) return { winner: rs > bs ? 'red' : 'blue', tie: false, margin: Math.abs(rs - bs) };
    if (num(r.perfect) !== num(b.perfect)) return { winner: num(r.perfect) > num(b.perfect) ? 'red' : 'blue', tie: false, margin: 0 };
    if (num(r.good) !== num(b.good)) return { winner: num(r.good) > num(b.good) ? 'red' : 'blue', tie: false, margin: 0 };
    if (num(r.miss) !== num(b.miss)) return { winner: num(r.miss) < num(b.miss) ? 'red' : 'blue', tie: false, margin: 0 };
    return { winner: 'tie', tie: true, margin: 0 };
  }
  /* 💀 아웃(FAIL)을 반영한 승자 — 살아남은 코너가 이깁니다.
   * 아웃된 코너가 아웃되기 전에 점수를 더 많이 냈더라도, 끝까지 버틴 쪽이 승리합니다.
   * 둘 다 아웃이면 winner:'none' (승자 없음). */
  function rhythmWinnerWithFail(red, blue, redFailed, blueFailed) {
    if (redFailed && blueFailed) return { winner: 'none', tie: false, margin: 0, bothFail: true };
    if (redFailed) return { winner: 'blue', tie: false, margin: 0 };
    if (blueFailed) return { winner: 'red', tie: false, margin: 0 };
    return rhythmWinner(red, blue);
  }
  function describeRhythm(result) {
    var r = result || {};
    if (r.tie) return '두 코너가 똑같아요! ' + num(r.red && r.red.score) + '점 동점';
    var who = r.winner === 'red' ? '🔴 홍코너' : (r.winner === 'blue' ? '🔵 청코너' : '결과 없음');
    var win = r.winner === 'red' ? r.red : r.blue;
    if (!win) return who;
    return who + ' 승리! ' + num(win.score) + '점 · PERFECT ' + num(win.perfect) + ' · 최대 콤보 ' + num(win.maxCombo);
  }

  /* ---------- 문자열/표시 도우미 ---------- */
  function modeLabel(m) { return MODE_LABEL[m] || MODE_LABEL.speed; }
  function teamLabel(t) { return TEAM_LABEL[t] || ''; }
  function opposite(t) { return t === 'red' ? 'blue' : 'red'; }
  function winnerText(w) {
    if (w === 'red') return '🔴 홍코너 승리!';
    if (w === 'blue') return '🔵 청코너 승리!';
    if (w === 'tie') return '⚡ 무승부! 동점입니다!';
    return '결과 없음';
  }
  function resultSpeech(w, mode) {
    if (w === 'tie') return '동점입니다! 타이브레이커 시작!';
    if (w === 'red') return '홍코너 승리!';
    if (w === 'blue') return '청코너 승리!';
    return '종료!';
  }

  return {
    MODE: MODE, PHASE: PHASE, MODE_LIST: MODE_LIST,
    RHYTHM_PERFECT_MS: RHYTHM_PERFECT_MS, RHYTHM_GOOD_MS: RHYTHM_GOOD_MS,
    RHYTHM_SYNC_MAX: RHYTHM_SYNC_MAX, RHYTHM_SCORE_PERFECT: RHYTHM_SCORE_PERFECT,
    RHYTHM_SCORE_GOOD: RHYTHM_SCORE_GOOD, RHYTHM_TRACKS: RHYTHM_TRACKS,
    rhythmTracks: rhythmTracks, rhythmTrack: rhythmTrack, sanitizeRhythmTrack: sanitizeRhythmTrack,
    rhythmTrackChart: rhythmTrackChart, rhythmCover: rhythmCover, RHYTHM_COVERS: RHYTHM_COVERS,
    rhythmPreviewStartSec: rhythmPreviewStartSec, RHYTHM_PREVIEW_SEC: RHYTHM_PREVIEW_SEC,
    sanitizeRhythmSync: sanitizeRhythmSync, rhythmSyncLabel: rhythmSyncLabel, rhythmJudge: rhythmJudge,
    rhythmSyncFromSamples: rhythmSyncFromSamples, RHYTHM_SYNC_TEST_SPREAD: RHYTHM_SYNC_TEST_SPREAD,
    RHYTHM_LANES: RHYTHM_LANES, RHYTHM_LANES_DEFAULT: RHYTHM_LANES_DEFAULT,
    sanitizeRhythmLanes: sanitizeRhythmLanes, rhythmLanesLabel: rhythmLanesLabel,
    RHYTHM_DIFFS: RHYTHM_DIFFS, RHYTHM_DIFF_KEYS: RHYTHM_DIFF_KEYS, RHYTHM_VISUAL_LANES: RHYTHM_VISUAL_LANES,
    rhythmDiff: rhythmDiff, rhythmDiffKey: rhythmDiffKey, rhythmVisualLanes: rhythmVisualLanes,
    rhythmApproachMs: rhythmApproachMs, rhythmPerfectMs: rhythmPerfectMs, rhythmGoodMs: rhythmGoodMs,
    rhythmNormalizeNotes: rhythmNormalizeNotes, rhythmChartsMap: rhythmChartsMap,
    rhythmThinNotes: rhythmThinNotes, rhythmChartForDifficulty: rhythmChartForDifficulty,
    rhythmStarInfo: rhythmStarInfo, rhythmStarText: rhythmStarText, rhythmManualStars: rhythmManualStars,
    RHYTHM_MAX_MISS_OPTIONS: RHYTHM_MAX_MISS_OPTIONS, RHYTHM_MAX_MISS_DEFAULT: RHYTHM_MAX_MISS_DEFAULT,
    sanitizeRhythmMaxMiss: sanitizeRhythmMaxMiss, rhythmMaxMissLabel: rhythmMaxMissLabel,
    rhythmHp: rhythmHp, rhythmFailed: rhythmFailed,
    rhythmLanePattern: rhythmLanePattern, rhythmLaneAt: rhythmLaneAt,
    rhythmNoteWidth: rhythmNoteWidth, rhythmLaneCenter: rhythmLaneCenter,
    buildDemoChart: buildDemoChart, normalizeRhythmChart: normalizeRhythmChart, rhythmNoteCount: rhythmNoteCount,
    judgeRhythm: judgeRhythm, rhythmStats: rhythmStats, rhythmRank: rhythmRank,
    RHYTHM_REBOUND_MS: RHYTHM_REBOUND_MS, debounceHitTimes: debounceHitTimes,
    rhythmWinner: rhythmWinner, describeRhythm: describeRhythm,
    rhythmWinnerWithFail: rhythmWinnerWithFail,
    SPEED_DURATIONS: SPEED_DURATIONS, TARGET_TIMES: TARGET_TIMES, BEST_OF: BEST_OF,
    SPEED_MIN_SEC: SPEED_MIN_SEC, SPEED_MAX_SEC: SPEED_MAX_SEC,
    TARGET_MIN_SEC: TARGET_MIN_SEC, TARGET_MAX_SEC: TARGET_MAX_SEC,
    RUN_GOAL_MIN: RUN_GOAL_MIN, RUN_GOAL_MAX: RUN_GOAL_MAX, RUN_GOAL_DEFAULT: RUN_GOAL_DEFAULT,
    RUN_FINISH_PCT: RUN_FINISH_PCT,
    RELAY_TEAM_SIZES: RELAY_TEAM_SIZES, RELAY_HITS_PER_RUNNER: RELAY_HITS_PER_RUNNER,
    RELAY_COOLDOWN_MS: RELAY_COOLDOWN_MS,
    RELAY_MAX_HITS: RELAY_MAX_HITS, RELAY_GOAL_PRESETS: RELAY_GOAL_PRESETS,
    COOP_TIME_MAX: COOP_TIME_MAX,
    RANKING_DURATIONS: RANKING_DURATIONS, RANKING_MAX_ENTRIES: RANKING_MAX_ENTRIES, GRADES: GRADES, LEGACY_GRADES: LEGACY_GRADES,
    DEFAULTS: DEFAULTS, MODE_LABEL: MODE_LABEL, TEAM_LABEL: TEAM_LABEL,
    num: num, clamp: clamp, round2: round2, fixed2: fixed2,
    normalizeRoomCode: normalizeRoomCode, roomPath: roomPath,
    secondsBetween: secondsBetween, formatClock: formatClock, formatSeconds: formatSeconds,
    blindVisible: blindVisible, pickSignalDelay: pickSignalDelay,
    sanitizeSpeedDuration: sanitizeSpeedDuration, durationLabel: durationLabel,
    sanitizeTargetTime: sanitizeTargetTime, targetTimeLabel: targetTimeLabel,
    sanitizeRunGoal: sanitizeRunGoal, runGoalStep: runGoalStep, runFinishAt: runFinishAt,
    runProgress: runProgress, runFinishFrac: runFinishFrac, runSpeedLevel: runSpeedLevel,
    runWinner: runWinner, describeRun: describeRun,
    /* 🎈 풍선 터트리기 */
    BALLOON_DURATIONS: BALLOON_DURATIONS, BALLOON_TYPES: BALLOON_TYPES,
    BALLOON_TYPE_ORDER: BALLOON_TYPE_ORDER, BALLOON_SPEEDUP_MULT: BALLOON_SPEEDUP_MULT,
    BALLOON_TIME_BOMB_MIN_DUR: BALLOON_TIME_BOMB_MIN_DUR, BALLOON_TRIPLE_SPREAD_DEG: BALLOON_TRIPLE_SPREAD_DEG,
    BALLOON_SCORE_MIN: BALLOON_SCORE_MIN, BALLOON_SCORE_MAX: BALLOON_SCORE_MAX,
    sanitizeBalloonDuration: sanitizeBalloonDuration, balloonDurationLabel: balloonDurationLabel,
    balloonType: balloonType, balloonTypePool: balloonTypePool, balloonPickType: balloonPickType,
    BALLOON_SWINGS: BALLOON_SWINGS, BALLOON_SWING_MULT: BALLOON_SWING_MULT, BALLOON_BOMB_MAX: BALLOON_BOMB_MAX,
    BALLOON_BIG_MULT: BALLOON_BIG_MULT, BALLOON_BIG_MS: BALLOON_BIG_MS, balloonBigScale: balloonBigScale,
    sanitizeBalloonSwing: sanitizeBalloonSwing, balloonSwingMult: balloonSwingMult,
    balloonSwingLabel: balloonSwingLabel, balloonBombMax: balloonBombMax, balloonBombish: balloonBombish,
    BALLOON_BOMB_FUSE_MS: BALLOON_BOMB_FUSE_MS, BALLOON_BOMB_FUSE_WARN_MS: BALLOON_BOMB_FUSE_WARN_MS,
    balloonBombFuseStart: balloonBombFuseStart, balloonBombFuse: balloonBombFuse,
    sanitizeBalloonScore: sanitizeBalloonScore, balloonScoreLabel: balloonScoreLabel,
    balloonScoreText: balloonScoreText, balloonRankText: balloonRankText,
    BALLOON_RELOAD_MS: BALLOON_RELOAD_MS, BALLOON_RAPID_RELOAD_MS: BALLOON_RAPID_RELOAD_MS,
    balloonTripleAngles: balloonTripleAngles, normalizeBalloonEntries: normalizeBalloonEntries,
    BALLOON_MODES: BALLOON_MODES, sanitizeBalloonMode: sanitizeBalloonMode,
    balloonModeLabel: balloonModeLabel, sanitizeBalloonTeam: sanitizeBalloonTeam,
    balloonWinner: balloonWinner, balloonSplit: balloonSplit,
    balloonLeaderboard: balloonLeaderboard, balloonRankOf: balloonRankOf,
    comboLabel: comboLabel, countHits: countHits, speedWinner: speedWinner,
    targetDiff: targetDiff, targetWinner: targetWinner, describeTarget: describeTarget,
    reactionWinner: reactionWinner, describeReaction: describeReaction,
    sanitizeRelayTeamSize: sanitizeRelayTeamSize, sanitizeRelayHits: sanitizeRelayHits,
    relayIsCoop: relayIsCoop, relayGoalStep: relayGoalStep,
    relayMileStep: relayMileStep, relayMilestone: relayMilestone,
    createRelayTeam: createRelayTeam, normalizeRelayTeam: normalizeRelayTeam,
    relayHit: relayHit, relayProgress: relayProgress, relayWinner: relayWinner,
    describeRelay: describeRelay,
    createRelayCoop: createRelayCoop, relayCoopHit: relayCoopHit,
    relayCoopProgress: relayCoopProgress, describeRelayCoop: describeRelayCoop,
    sanitizeCoopTimeLimit: sanitizeCoopTimeLimit, coopLimitLabel: coopLimitLabel,
    coopDeadline: coopDeadline, coopTimeState: coopTimeState, coopOutcome: coopOutcome,
    describeRelayCoopFail: describeRelayCoopFail, coopFailSpeech: coopFailSpeech,
    SOLO_MODES: SOLO_MODES, soloSupported: soloSupported, sanitizeSoloLock: sanitizeSoloLock,
    soloFromSensors: soloFromSensors, countHitsBoth: countHitsBoth,
    describeSoloSpeed: describeSoloSpeed, soloBestTime: soloBestTime, soloBestHits: soloBestHits,
    targetRating: targetRating, signedDiff: signedDiff,
    sanitizeRankingDuration: sanitizeRankingDuration, sanitizeRankingCorner: sanitizeRankingCorner,
    sanitizeRankRecord: sanitizeRankRecord, normalizeGrade: normalizeGrade, sanitizeGrade: sanitizeGrade, gradeLabel: gradeLabel,
    activeGrade: activeGrade, keepGrade: keepGrade, gradeFilters: gradeFilters,
    rankDurationLabel: rankDurationLabel, normalizeRankEntries: normalizeRankEntries,
    medalForRank: medalForRank, rankLabel: rankLabel, computeLeaderboard: computeLeaderboard,
    projectRank: projectRank, rankBadge: rankBadge, rankGoal: rankGoal,
    pageForRank: pageForRank, rankPageWindow: rankPageWindow, getRankSpotlight: getRankSpotlight, rankBand: rankBand,
    pruneLeaderboard: pruneLeaderboard,
    neededWins: neededWins, matchWinner: matchWinner,
    sanitizeMode: sanitizeMode, sanitizePhase: sanitizePhase,
    buildState: buildState, phaseFromClock: phaseFromClock,
    modeLabel: modeLabel, teamLabel: teamLabel, opposite: opposite,
    winnerText: winnerText, resultSpeech: resultSpeech
  };
});
