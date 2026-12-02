/*!
 * SMART KICKER - 게임 규칙 단위 테스트
 * 브라우저(tests/index.html)와 Node(node tests/test-game-logic.js) 양쪽에서 실행됩니다.
 */
(function (root) {
  'use strict';

  var isNode = typeof module === 'object' && module.exports;
  var C = isNode ? require('../js/core.js') : root.GameCore;

  var results = [];
  function ok(name, cond, detail) {
    results.push({ name: name, pass: !!cond, detail: cond ? '' : (detail || '') });
  }
  function eq(name, actual, expected) {
    var a = JSON.stringify(actual), b = JSON.stringify(expected);
    results.push({ name: name, pass: a === b, detail: a === b ? '' : ('기대 ' + b + ' / 실제 ' + a) });
  }
  function near(name, actual, expected, tol) {
    var t = tol === undefined ? 0.001 : tol;
    var pass = Math.abs(Number(actual) - Number(expected)) <= t;
    results.push({ name: name, pass: pass, detail: pass ? '' : ('기대 ' + expected + ' / 실제 ' + actual) });
  }

  /* ---------------- 방 코드 ---------------- */
  eq('방코드: 기본 0000', C.normalizeRoomCode(''), '0000');
  eq('방코드: 숫자만 추출', C.normalizeRoomCode('12a3'), '0123');
  eq('방코드: 4자리 유지', C.normalizeRoomCode('4321'), '4321');
  eq('방코드: 앞자리 0 채움', C.normalizeRoomCode('7'), '0007');
  eq('방코드: 5자리 자름', C.normalizeRoomCode('12345'), '1234');
  eq('방 경로', C.roomPath('12'), 'dojangs/kick_battle_0012');

  /* ---------------- 숫자/시간 ---------------- */
  eq('round2: 5.15-5 → 0.15', C.round2(5.15 - 5), 0.15);
  eq('fixed2: 4.9 → 4.90', C.fixed2(4.9), '4.90');
  eq('formatClock 65초', C.formatClock(65000), '1:05');
  eq('formatClock 0', C.formatClock(0), '0:00');
  ok('blindVisible 1.0초', C.blindVisible(1.0, 1.5) === true);
  ok('blindVisible 1.6초', C.blindVisible(1.6, 1.5) === false);
  eq('pickSignalDelay 최소', C.pickSignalDelay(function () { return 0; }), 2000);
  eq('pickSignalDelay 최대', C.pickSignalDelay(function () { return 0.999999; }), 5000);
  (function () {
    var ds = [];
    for (var i = 0; i < 200; i++) ds.push(C.pickSignalDelay());
    var inRange = ds.every(function (d) { return d >= 2000 && d <= 5000; });
    ok('pickSignalDelay 2~5초 범위', inRange, ds.slice(0, 5).join(','));
  })();

  /* ---------------- 콤보 문구 ---------------- */
  eq('콤보 1 (없음)', C.comboLabel(1), '');
  eq('콤보 3', C.comboLabel(3), '3연타!');
  eq('콤보 5', C.comboLabel(5), '5연타! 불붙었다!');
  ok('콤보 10 폭풍 발차기', C.comboLabel(10).indexOf('폭풍 발차기') >= 0, C.comboLabel(10));
  ok('콤보 20 전설', C.comboLabel(20).indexOf('전설') >= 0, C.comboLabel(20));

  /* ---------------- 연타 집계 ---------------- */
  var startAt = 1000000, endAt = startAt + 30000;
  var hits = {
    a: { t: startAt - 500 },      // 시작 전(허용 오차 200ms 밖) → 제외
    b: { t: startAt + 10 },
    c: { t: startAt + 15000 },
    d: { t: endAt },
    e: { t: endAt + 900 }         // 종료 후 → 제외
  };
  eq('연타 집계: 구간 내 3개', C.countHits(hits, startAt, endAt), 3);
  eq('연타 집계: 빈 데이터', C.countHits(null, startAt, endAt), 0);
  eq('연타 집계: 오차 허용(100ms)', C.countHits({ x: { t: endAt + 120 } }, startAt, endAt), 1);

  var sw1 = C.speedWinner(31, 28);
  eq('연타 승자: 홍', sw1.winner, 'red');
  eq('연타 차이', sw1.margin, 3);
  eq('연타 동점', C.speedWinner(20, 20).winner, 'tie');
  eq('연타 동점 플래그', C.speedWinner(20, 20).tie, true);
  eq('연타 0:0', C.speedWinner(0, 0).winner, 'tie');
  eq('연타 음수 보정', C.speedWinner(-3, 0).redHits, 0);

  /* ---------------- 목표 시간 ---------------- */
  eq('오차 4.92 → 0.08', C.targetDiff(4.92, 5), 0.08);
  eq('오차 5.15 → 0.15', C.targetDiff(5.15, 5), 0.15);
  eq('오차 기록 없음', C.targetDiff(null, 5), null);

  var t1 = C.targetWinner(5, 4.92, 5.15);
  eq('목표 승자: 홍', t1.winner, 'red');
  eq('목표 홍 오차', t1.redDiff, 0.08);
  eq('목표 청 오차', t1.blueDiff, 0.15);
  eq('목표 결과 문구', C.describeTarget(t1), '🔴 홍코너 승리! 오차 0.08초');

  var t2 = C.targetWinner(5, 5.10, 4.92);
  eq('목표 승자: 청', t2.winner, 'blue');
  ok('목표 청 문구', C.describeTarget(t2).indexOf('0.08') >= 0, C.describeTarget(t2));

  eq('목표 동률', C.targetWinner(5, 4.9, 5.1).winner, 'tie');
  eq('목표 동률 플래그', C.targetWinner(5, 4.9, 5.1).tie, true);
  eq('목표: 홍 기록없음', C.targetWinner(5, null, 5.2).winner, 'blue');
  eq('목표: 청 기록없음', C.targetWinner(5, 5.3, null).winner, 'red');
  eq('목표: 둘 다 없음', C.targetWinner(5, null, null).winner, 'none');
  eq('목표: 0은 무효', C.targetWinner(5, 0, null).winner, 'none');

  /* ---------------- 반응속도 ---------------- */
  var r1 = C.reactionWinner(0.312, 0.385);
  eq('반응 승자: 홍', r1.winner, 'red');
  eq('반응 홍 기록', r1.redTime, 0.31);
  eq('반응 문구', C.describeReaction(r1), '🔴 홍코너 라운드 승리! 0.31초');
  eq('반응 승자: 청', C.reactionWinner(0.4, 0.28).winner, 'blue');
  eq('반응: 홍 부정출발', C.reactionWinner(0.2, 0.4, { redFalseStart: true }).winner, 'blue');
  eq('반응: 청 부정출발', C.reactionWinner(0.2, 0.4, { blueFalseStart: true }).winner, 'red');
  eq('반응: 둘 다 부정출발', C.reactionWinner(0.2, 0.3, { redFalseStart: true, blueFalseStart: true }).winner, 'none');
  eq('반응: 기록 없음', C.reactionWinner(null, null).winner, 'none');
  eq('반응: 한쪽만', C.reactionWinner(null, 0.4).winner, 'blue');
  eq('반응: 동시', C.reactionWinner(0.31, 0.31).tie, true);
  eq('반응: 음수 기록 무효', C.reactionWinner(-0.1, 0.4).winner, 'blue');

  /* ---------------- 다전제 ---------------- */
  eq('단판 필요승', C.neededWins(1), 1);
  eq('3판 필요승', C.neededWins(3), 2);
  eq('5판 필요승', C.neededWins(5), 3);
  eq('3판 2-0 종료', C.matchWinner(2, 0, 3).done, true);
  eq('3판 2-0 승자', C.matchWinner(2, 0, 3).winner, 'red');
  eq('3판 1-1 미종료', C.matchWinner(1, 1, 3).done, false);
  eq('5판 2-1 미종료', C.matchWinner(2, 1, 5).done, false);
  eq('5판 3-2 종료', C.matchWinner(3, 2, 5).winner, 'red');
  eq('5판 2-3 종료', C.matchWinner(2, 3, 5).winner, 'blue');

  /* ---------------- 상태 ---------------- */
  var st = C.buildState({});
  eq('기본 모드', st.mode, 'speed');
  eq('기본 제한시간', st.duration, 30);
  eq('기본 목표시간', st.targetTime, 5);
  eq('기본 블라인드', st.blind, true);
  eq('기본 상태', st.phase, 'idle');
  eq('잘못된 모드 보정', C.buildState({ mode: 'xxx' }).mode, 'speed');
  eq('잘못된 상태 보정', C.buildState({ phase: 'zzz' }).phase, 'idle');
  eq('endsAt 자동 계산', C.buildState({ mode: 'speed', duration: 10, startAt: 5000 }).endsAt, 15000);
  eq('반올림 목표시간', C.buildState({ targetTime: 5.666 }).targetTime, 5.67);
  eq('다전제 보정', C.buildState({ bestOf: 4 }).bestOf, 1);
  eq('라운드 최소 1', C.buildState({ round: 0 }).round, 1);

  eq('phaseFromClock: 카운트다운', C.phaseFromClock({ mode: 'speed', phase: 'countdown', startAt: 1000 }, 500), 'countdown');
  eq('phaseFromClock: 진행', C.phaseFromClock({ mode: 'speed', phase: 'countdown', startAt: 1000 }, 1500), 'running');
  eq('phaseFromClock: 종료 유지', C.phaseFromClock({ mode: 'speed', phase: 'ended', startAt: 1000 }, 1500), 'ended');

  eq('승자 문구 홍', C.winnerText('red'), '🔴 홍코너 승리!');
  eq('승자 문구 동점', C.winnerText('tie'), '⚡ 무승부! 동점입니다!');
  eq('반대 코너', C.opposite('red'), 'blue');
  ok('PHASE.SIGNAL 정의됨', C.PHASE.SIGNAL === 'signal', String(C.PHASE.SIGNAL));
  eq('상태값 보존(signal)', C.sanitizePhase('signal'), 'signal');
  ok('모드 이름 3종', C.MODE_LABEL.speed && C.MODE_LABEL.reaction && C.MODE_LABEL.target);

  /* ---------------- 팀 이어발차기 ---------------- */
  eq('모드 목록 4종', C.MODE_LIST.join(','), 'speed,reaction,target,relay');
  eq('relay 모드 허용', C.sanitizeMode('relay'), 'relay');
  ok('relay 모드 이름', /이어발차기/.test(C.MODE_LABEL.relay), C.MODE_LABEL.relay);
  eq('relay 기본 인원', C.DEFAULTS.relayTeamSize, 5);
  eq('relay 기본 목표', C.DEFAULTS.relayHits, 10);
  eq('인원 선택지', C.RELAY_TEAM_SIZES.join(','), '3,5,7,10');
  eq('목표 선택지', C.RELAY_HITS_PER_RUNNER.join(','), '5,10,15,20');
  eq('교대 대기 1.5초', C.RELAY_COOLDOWN_MS, 1500);
  eq('인원 보정: 5 그대로', C.sanitizeRelayTeamSize(5), 5);
  eq('인원 자유 설정: 4 → 4', C.sanitizeRelayTeamSize(4), 4);
  eq('인원 자유 설정: 9 → 9', C.sanitizeRelayTeamSize(9), 9);
  eq('인원 하한 보정: 1 → 2', C.sanitizeRelayTeamSize(1), 2);
  eq('인원 상한 보정: 50 → 30', C.sanitizeRelayTeamSize(50), 30);
  eq('인원 보정: 빈 값 → 5', C.sanitizeRelayTeamSize(undefined), 5);
  eq('목표 자유 설정: 12 → 12', C.sanitizeRelayHits(12), 12);
  eq('목표 상한 보정: 150 → 100', C.sanitizeRelayHits(150), 100);

  var rteam = C.createRelayTeam(3, 5);
  eq('주자 초기값', rteam.runner, 1);
  eq('타격 초기값', rteam.currentHits, 0);
  eq('완주 전 finishedAt', rteam.finishedAt, 0);

  var ROPT = { teamSize: 3, hitsPerRunner: 5 };
  var h1 = C.relayHit(rteam, 1000, ROPT);
  eq('첫 타격 카운트', h1.counted, true);
  eq('첫 타격 1개', h1.team.currentHits, 1);
  eq('첫 타격 주자 유지', h1.team.runner, 1);
  eq('첫 타격 완료 아님', h1.runnerDone, false);
  eq('원본 상태 불변', rteam.currentHits, 0);

  function relayRun(state, times, opts) {
    var last = null;
    for (var i = 0; i < times.length; i++) {
      last = C.relayHit(state, times[i], opts);
      state = last.team;
    }
    return last;
  }
  var h5 = relayRun(rteam, [1000, 1100, 1200, 1300, 1400], ROPT);
  eq('5개째 주자 완료', h5.runnerDone, true);
  eq('5개째 완료 주자 번호', h5.runnerFinished, 1);
  eq('다음 주자 2번', h5.team.runner, 2);
  eq('카운터 0으로 복귀', h5.team.currentHits, 0);
  eq('교대 종료 시각 1.5초 뒤', h5.team.switchUntil, 1400 + 1500);
  eq('완주는 아직', h5.finished, false);

  var hcd = C.relayHit(h5.team, 1400 + 1000, ROPT);
  eq('교대 대기 중 타격 무시', hcd.counted, false);
  eq('교대 대기 사유', hcd.reason, 'cooldown');
  eq('교대 중 카운터 그대로', hcd.team.currentHits, 0);
  eq('교대 중 주자 그대로', hcd.team.runner, 2);
  var hcd2 = C.relayHit(h5.team, 1400 + 1500, ROPT);
  eq('교대 끝나면 다시 카운트', hcd2.counted, true);
  eq('교대 후 주자 2번 첫 타', hcd2.team.currentHits, 1);

  // 2번 주자 5개(3000~3400) → 교대 → 3번 주자 5개(5000~5400) → 완주
  var h10 = relayRun(h5.team, [3000, 3100, 3200, 3300, 3400, 5000, 5100, 5200, 5300, 5400], ROPT);
  eq('마지막 주자 완주', h10.finished, true);
  eq('완주 시각', h10.team.finishedAt, 5400);
  eq('완주 시 주자 3번', h10.team.runner, 3);
  eq('완주 시 카운터 목표만큼', h10.team.currentHits, 5);
  eq('완주 뒤 타격 무시', C.relayHit(h10.team, 6000, ROPT).counted, false);
  eq('완주 뒤 사유', C.relayHit(h10.team, 6000, ROPT).reason, 'finished');

  var prog = C.relayProgress({ runner: 2, currentHits: 3, switchUntil: 0, finishedAt: 0 }, { teamSize: 5, hitsPerRunner: 10 });
  eq('진행: 팀 누적', prog.totalHits, 13);
  eq('진행: 팀 전체 목표', prog.maxHits, 50);
  eq('진행: 완료 주자', prog.doneRunners, 1);
  eq('진행: 전체 %', prog.teamPercent, 26);
  eq('진행: 현재 주자 %', prog.runnerPercent, 30);
  var progF = C.relayProgress({ runner: 3, currentHits: 5, switchUntil: 0, finishedAt: 1234 }, { teamSize: 3, hitsPerRunner: 5 });
  eq('완주 진행: 완료 주자 전원', progF.doneRunners, 3);
  eq('완주 진행: 100%', progF.teamPercent, 100);

  var rw1 = C.relayWinner({ finishedAt: 5000 }, { finishedAt: 0 });
  eq('이어발차기 승자: 먼저 골인한 홍', rw1.winner, 'red');
  eq('이어발차기 종료', rw1.done, true);
  eq('이어발차기 승자: 청', C.relayWinner({ finishedAt: 9000 }, { finishedAt: 7000 }).winner, 'blue');
  eq('이어발차기 둘 다 미완주', C.relayWinner({}, {}).done, false);
  eq('이어발차기 결과 문구', C.describeRelay({ winner: 'red', teamSize: 5, elapsed: 12.34 }), '🔴 홍코너 승리! 5명 완주 · 12.34초');
  eq('이어발차기 buildState 기본 인원', C.buildState({}).relayTeamSize, 5);
  eq('이어발차기 buildState 기본 목표', C.buildState({}).relayHits, 10);
  eq('이어발차기 buildState 보정', C.buildState({ relayTeamSize: 7, relayHits: 15 }).relayHits, 15);
  eq('이어발차기 phaseFromClock 카운트다운', C.phaseFromClock({ mode: 'relay', phase: 'countdown', startAt: 1000 }, 500), 'countdown');
  eq('이어발차기 phaseFromClock 진행', C.phaseFromClock({ mode: 'relay', phase: 'countdown', startAt: 1000 }, 1500), 'running');

  /* ---------------- 집계 ---------------- */
  var pass = 0, fail = 0, fails = [];
  results.forEach(function (r) {
    if (r.pass) pass++;
    else { fail++; fails.push(r.name + (r.detail ? ' — ' + r.detail : '')); }
  });
  var summary = { suite: 'game-logic', pass: pass, fail: fail, total: results.length, failures: fails, results: results };

  if (isNode) {
    results.forEach(function (r) {
      console.log((r.pass ? '  ✓ ' : '  ✗ ') + r.name + (r.pass ? '' : '  << ' + r.detail));
    });
    console.log('\n[game-logic] ' + pass + '/' + results.length + ' 통과' + (fail ? ' · 실패 ' + fail : ''));
    if (fail) process.exitCode = 1;
  } else {
    root.__TEST_GAME = summary;
    root.__TEST_RESULTS = (root.__TEST_RESULTS || []).concat([summary]);
    if (root.__TEST_FINISHED) {
      // 이미 계산되었으면 아무것도 하지 않음
    }
    root.dispatchEvent(new Event('test-suite-done'));
  }
  if (isNode) module.exports = summary;
})(typeof globalThis !== 'undefined' ? globalThis : this);
