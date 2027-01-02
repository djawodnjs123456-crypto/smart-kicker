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
  /* 시작 전(대기·카운트다운) 타격은 엄격하게 제외 — startGraceMs 0 */
  eq('시작 전 타격 제외(엄격)', C.countHits({ a: { t: startAt - 120 } }, startAt, endAt, 200, 0), 0);
  eq('시작 전 타격 제외(카운트다운 3초 전)', C.countHits({ a: { t: startAt - 3000 } }, startAt, endAt, 200, 0), 0);
  eq('시작 정각 타격은 포함', C.countHits({ a: { t: startAt } }, startAt, endAt, 200, 0), 1);
  eq('시작 직후 타격 포함', C.countHits({ a: { t: startAt + 30 } }, startAt, endAt, 200, 0), 1);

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
  eq('모드 목록 8종', C.MODE_LIST.join(','), 'speed,reaction,target,relay,run,rhythm,balloon,ranking');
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
  eq('인원 하한 보정: 1 → 1 (1팀 협동)', C.sanitizeRelayTeamSize(1), 1);
  eq('인원 상한 보정: 50 → 30', C.sanitizeRelayTeamSize(50), 30);
  eq('인원 보정: 0 → 1', C.sanitizeRelayTeamSize(0), 1);
  eq('인원 보정: 빈 값 → 5', C.sanitizeRelayTeamSize(undefined), 5);
  eq('목표 자유 설정: 12 → 12', C.sanitizeRelayHits(12), 12);
  eq('목표 1,000개 허용', C.sanitizeRelayHits(1000), 1000);
  eq('목표 상한 보정: 1200 → 1,000', C.sanitizeRelayHits(1200), 1000);
  eq('목표 상한 보정: 150 → 150', C.sanitizeRelayHits(150), 150);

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

  /* ---------------- 팀 이어발차기 · 1팀 협동 (v39) ---------------- */
  eq('1팀 협동 판정: 인원 1', C.relayIsCoop(1), true);
  eq('1팀 협동 판정: 인원 5', C.relayIsCoop(5), false);
  eq('목표 프리셋', C.RELAY_GOAL_PRESETS.join(','), '10,50,100,200,500,1000');
  eq('목표 최대 1,000개', C.RELAY_MAX_HITS, 1000);
  eq('목표 걸음: 10 → 5', C.relayGoalStep(10), 5);
  eq('목표 걸음: 50 → 10', C.relayGoalStep(50), 10);
  eq('목표 걸음: 200 → 50', C.relayGoalStep(200), 50);
  eq('목표 걸음: 1,000 → 100', C.relayGoalStep(1000), 100);
  eq('이정표 걸음: 30개 목표 → 6', C.relayMileStep(30), 6);
  eq('이정표 걸음: 100개 목표 → 25', C.relayMileStep(100), 25);
  eq('이정표 걸음: 300개 목표 → 50', C.relayMileStep(300), 50);
  eq('이정표 걸음: 1,000개 목표 → 100', C.relayMileStep(1000), 100);
  eq('이정표 넘김', C.relayMilestone(95, 105, 1000), 100);
  eq('이정표 안 넘김', C.relayMilestone(95, 99, 1000), 0);
  eq('이정표 여러 칸 넘김도 한 번', C.relayMilestone(10, 240, 1000), 200);

  var coop = C.createRelayCoop(500);
  eq('협동 초기 상태 인원 1', coop.teamSize, 1);
  eq('협동 초기 목표 500', coop.hitsPerRunner, 500);
  var c1 = C.relayCoopHit(coop, 1000, 500);
  eq('협동 첫 타격 카운트', c1.counted, true);
  eq('협동 첫 타격 총 1개', c1.team.currentHits, 1);
  eq('협동 교대 없음', c1.runnerDone, false);
  eq('협동 완주 아님', c1.finished, false);
  eq('협동 주자 번호 그대로 1', c1.team.runner, 1);

  /* 초당 10개씩 142개: 쿨다운 없이 그대로 올라갑니다 */
  var coopState = coop, coopHits = 0;
  for (var ci = 0; ci < 142; ci++) {
    var cr = C.relayCoopHit(coopState, 1000 + ci * 100, 500);
    coopState = cr.team;
    if (cr.counted) coopHits++;
  }
  eq('협동 142개 모두 카운트 (교대 멈춤 없음)', coopHits, 142);
  var cprog = C.relayCoopProgress(coopState, 500);
  eq('협동 진행 총 개수', cprog.totalHits, 142);
  eq('협동 진행 목표', cprog.goal, 500);
  eq('협동 남은 개수', cprog.remain, 358);
  eq('협동 진행률 28%', cprog.teamPercent, 28);
  eq('협동 완주 아님', cprog.finished, false);

  var coopFull = { runner: 1, currentHits: 499, switchUntil: 0, finishedAt: 0 };
  var cfin = C.relayCoopHit(coopFull, 9000, 500);
  eq('협동 목표 달성', cfin.finished, true);
  eq('협동 달성 시각', cfin.team.finishedAt, 9000);
  var cfinProg = C.relayCoopProgress(cfin.team, 500);
  eq('협동 달성 후 남은 0', cfinProg.remain, 0);
  eq('협동 달성 후 100%', cfinProg.teamPercent, 100);
  eq('협동 달성 후 타격 무시', C.relayCoopHit(cfin.team, 9500, 500).counted, false);
  eq('협동 달성 후 사유', C.relayCoopHit(cfin.team, 9500, 500).reason, 'finished');
  eq('협동 결과 문구', C.describeRelayCoop({ goal: 500, elapsed: 47.85 }), '🎉 목표 500개 달성! · 47.85초');
  eq('협동 결과 문구 1,000개', C.describeRelayCoop({ goal: 1000, elapsed: 120 }), '🎉 목표 1000개 달성! · 120.00초');
  eq('협동 buildState 인원 1 유지', C.buildState({ relayTeamSize: 1 }).relayTeamSize, 1);
  eq('협동 buildState 목표 1,000 유지', C.buildState({ relayHits: 1000 }).relayHits, 1000);
  eq('2팀 대결은 그대로 (인원 3, 교대 1.5초)', C.relayHit(C.createRelayTeam(3, 5), 1000, { teamSize: 3, hitsPerRunner: 5 }).counted, true);

  /* ---------------- 스피드 랭킹 ---------------- */
  eq('랭킹 모드 허용', C.sanitizeMode('ranking'), 'ranking');
  ok('랭킹 모드 이름', /스피드 랭킹/.test(C.MODE_LABEL.ranking), C.MODE_LABEL.ranking);
  eq('랭킹 시간대 3종 (10·30·60초)', C.RANKING_DURATIONS.join(','), '10,30,60');
  eq('랭킹 시간대는 스피드 발차기 시간대의 일부', C.RANKING_DURATIONS.every(function (d) { return C.SPEED_DURATIONS.indexOf(d) >= 0; }), true);
  eq('스피드 발차기는 여전히 7종', C.SPEED_DURATIONS.join(','), '10,15,20,30,45,60,90');
  eq('랭킹 기본 시간 30초', C.DEFAULTS.rankingDuration, 30);
  eq('랭킹 기본 코너 홍', C.DEFAULTS.rankingCorner, 'red');
  eq('랭킹 시간 보정: 30', C.sanitizeRankingDuration(30), 30);
  eq('랭킹 시간 보정: 문자열 60', C.sanitizeRankingDuration('60'), 60);
  eq('랭킹 시간 보정: 15 → 10', C.sanitizeRankingDuration(15), 10);
  eq('랭킹 시간 보정: 문자열 20 → 10', C.sanitizeRankingDuration('20'), 10);
  eq('랭킹 시간 보정: 45 → 30', C.sanitizeRankingDuration(45), 30);
  eq('랭킹 시간 보정: 90 → 60', C.sanitizeRankingDuration(90), 60);
  eq('랭킹 시간 보정: 33 → 30', C.sanitizeRankingDuration(33), 30);
  eq('랭킹 시간 보정: 빈 값 → 30', C.sanitizeRankingDuration(undefined), 30);
  eq('랭킹 시간 보정: 3 → 10', C.sanitizeRankingDuration(3), 10);
  eq('랭킹 코너 보정: blue', C.sanitizeRankingCorner('blue'), 'blue');
  eq('랭킹 코너 보정: 이상한 값 → red', C.sanitizeRankingCorner('green'), 'red');
  eq('랭킹 시간 이름 10초', C.rankDurationLabel(10), '10초');
  eq('랭킹 시간 이름 30초', C.rankDurationLabel(30), '30초');
  eq('랭킹 시간 이름 60초 → 1분', C.rankDurationLabel(60), '1분');
  eq('랭킹 시간 이름 = 10초,30초,1분',
    C.RANKING_DURATIONS.map(function (d) { return C.rankDurationLabel(d); }).join(','),
    '10초,30초,1분');

  /* ---------------- 🎓 학년/나이 (16단계 · v115 드롭다운 선택칸) ---------------- */
  eq('학년/나이 16단계', C.GRADES.join(','), '5세,6세,7세,1학년,2학년,3학년,4학년,5학년,6학년,중1,중2,중3,고1,고2,고3,성인');
  eq('학년: 5세 → 5세', C.normalizeGrade('5세'), '5세');
  eq('학년: 6세 → 6세', C.normalizeGrade('6세'), '6세');
  eq('학년: 7살 → 7세', C.normalizeGrade('7살'), '7세');
  eq('학년: 유5 → 5세', C.normalizeGrade('유5'), '5세');
  eq('학년: 유치부7세 → 7세', C.normalizeGrade('유치부7세'), '7세');
  eq('학년: 초5는 5세가 아니라 5학년', C.normalizeGrade('초5'), '5학년');
  eq('학년: 5(숫자)는 여전히 5학년', C.normalizeGrade('5'), '5학년');
  eq('학년: 옛 유치부 그대로 보존', C.normalizeGrade('유치부'), '유치부');
  eq('학년: 유치부는 새 선택(activeGrade)에선 기본값', C.activeGrade('유치부'), '1학년');
  eq('학년: 선택칸(keepGrade)은 옛 유치부를 그대로 보여 줌', C.keepGrade('유치부'), '유치부');
  eq('학년: keepGrade 5세', C.keepGrade('5세'), '5세');
  eq('학년: keepGrade 이상한 값 → 기본 1학년', C.keepGrade('abc'), '1학년');
  eq('학년: 옛 유치부 기록은 7세 바로 뒤 칸', C.gradeFilters({ a: { grade: '유치부' } })[3], '유치부');
  eq('학년: 옛 기록 없으면 유치부 칸 없음', C.gradeFilters({ a: { grade: '5세' } }).indexOf('유치부'), -1);
  eq('학년: 0 → 유치부', C.normalizeGrade('0'), '유치부');
  eq('학년: 유 → 유치부', C.normalizeGrade('유'), '유치부');
  eq('학년: 유치 → 유치부', C.normalizeGrade('유치'), '유치부');
  eq('학년: 유치부 → 유치부', C.normalizeGrade('유치부'), '유치부');
  eq('학년: 3 → 3학년', C.normalizeGrade('3'), '3학년');
  eq('학년: 초3 → 3학년', C.normalizeGrade('초3'), '3학년');
  eq('학년: 3학년 → 3학년', C.normalizeGrade('3학년'), '3학년');
  eq('학년: 6 → 6학년', C.normalizeGrade('6'), '6학년');
  eq('학년: 초6 → 6학년', C.normalizeGrade('초6'), '6학년');
  eq('학년: 초등6 → 6학년', C.normalizeGrade('초등6'), '6학년');
  eq('학년: 중1 → 중1', C.normalizeGrade('중1'), '중1');
  eq('학년: 중2 → 중2', C.normalizeGrade('중2'), '중2');
  eq('학년: 중3 → 중3', C.normalizeGrade('중3'), '중3');
  eq('학년: 중학교2학년 → 중2', C.normalizeGrade('중학교2학년'), '중2');
  eq('학년: 중 → 중1', C.normalizeGrade('중'), '중1');
  eq('학년: 중고 → 중1', C.normalizeGrade('중고'), '중1');
  eq('학년: 고1 → 고1', C.normalizeGrade('고1'), '고1');
  eq('학년: 고등3 → 고3', C.normalizeGrade('고등3'), '고3');
  eq('학년: 고 → 고1', C.normalizeGrade('고'), '고1');
  eq('학년: 성인 → 성인', C.normalizeGrade('성인'), '성인');
  eq('학년: 대학생 → 성인', C.normalizeGrade('대학생'), '성인');
  eq('학년: 옛 6·중고 그대로 보존', C.normalizeGrade('6·중고'), '6·중고');
  eq('학년: 빈 값 → 없음', C.normalizeGrade(''), '');
  eq('학년: 이상한 값 → 없음', C.normalizeGrade('abc'), '');
  eq('학년: 옛 값은 새 선택에서 기본값으로', C.activeGrade('6·중고'), '1학년');
  eq('학년: 새 값은 그대로', C.activeGrade('중2'), '중2');
  eq('학년: 학년 필터 16단계만', C.gradeFilters({}).join(','), C.GRADES.join(','));
  eq('학년: 옛 6·중고 기록이 있으면 옛 칸 추가', C.gradeFilters({ a: { grade: '6·중고' } }).slice(-1)[0], '6·중고');
  eq('학년: 기본 학년 1학년', C.DEFAULTS.rankGrade, '1학년');
  eq('학년: 표기 없으면 학년없음', C.gradeLabel(undefined), '학년없음');

  eq('메달: 1등 금', C.medalForRank(1), 'gold');
  eq('메달: 2등 은', C.medalForRank(2), 'silver');
  eq('메달: 3등 동', C.medalForRank(3), 'bronze');
  eq('메달: 4등 없음', C.medalForRank(4), '');
  eq('메달: 0등 없음', C.medalForRank(0), '');
  eq('순위 표기: 단독', C.rankLabel(2, false), '2등');
  eq('순위 표기: 공동', C.rankLabel(1, true), '공동 1등');

  var rankEntries = {
    a: { name: '김지훈', hits: 42, at: 1000 },
    b: { name: '이서준', hits: 38, at: 2000 },
    c: { name: '박도윤', hits: 38, at: 3000 },
    d: { name: '최하늘', hits: 30, at: 4000 }
  };
  var board1 = C.computeLeaderboard(rankEntries);
  eq('랭킹: 참가 인원', board1.total, 4);
  eq('랭킹: 1위 이름', board1.rows[0].name, '김지훈');
  eq('랭킹: 1위 등수·금메달', board1.rows[0].rank + '/' + board1.rows[0].medal, '1/gold');
  eq('랭킹: 공동 2등 두 명', board1.rows[1].rank + ',' + board1.rows[2].rank, '2,2');
  eq('랭킹: 공동 2등 표시', board1.rows[1].shared, true);
  eq('랭킹: 공동 2등은 은메달', board1.rows[1].medal, 'silver');
  eq('랭킹: 공동 2등 다음은 4등', board1.rows[3].rank, 4);
  eq('랭킹: 4등은 메달 없음', board1.rows[3].medal, '');
  eq('랭킹: 최고 기록', board1.topHits, 42);
  eq('랭킹: 같은 개수는 먼저 세운 기록이 위', board1.rows[1].name, '이서준');
  eq('랭킹: 배열도 허용', C.computeLeaderboard([{ name: 'A', hits: 3 }, { name: 'B', hits: 5 }]).rows[0].name, 'B');
  eq('랭킹: 빈 보드', C.computeLeaderboard(null).total, 0);
  eq('랭킹: 숫자 아닌 기록 무시', C.computeLeaderboard({ x: { name: 'X' }, y: { name: 'Y', hits: 4 } }).total, 1);
  eq('랭킹: 음수 기록 무시', C.computeLeaderboard({ x: { name: 'X', hits: -2 } }).total, 0);
  eq('랭킹: 이름 없는 기록', C.computeLeaderboard({ x: { hits: 7 } }).rows[0].name, '이름없음');
  eq('랭킹: limit', C.computeLeaderboard(rankEntries, { limit: 2 }).rows.length, 2);

  var tieTop = C.computeLeaderboard({
    a: { name: 'A', hits: 10, at: 1 }, b: { name: 'B', hits: 10, at: 2 }, c: { name: 'C', hits: 5, at: 3 }
  });
  eq('동점 1등: 둘 다 1등', tieTop.rows[0].rank + ',' + tieTop.rows[1].rank, '1,1');
  eq('동점 1등: 둘 다 공동 표시', tieTop.rows[0].shared && tieTop.rows[1].shared, true);
  eq('동점 1등: 다음은 3등', tieTop.rows[2].rank, 3);
  eq('동점 1등: 둘 다 금메달', tieTop.rows[0].medal + ',' + tieTop.rows[1].medal, 'gold,gold');
  eq('동점 1등: 3등은 동메달(은메달 없음)', tieTop.rows[2].medal, 'bronze');
  eq('동점 1등: 금메달 명단', tieTop.medals.gold.join(','), 'A,B');
  eq('동점 1등: 은메달 없음', tieTop.medals.silver.length, 0);

  var pj = C.projectRank(rankEntries, 40);
  eq('예상 순위: 40개 → 2위', pj.rank, 2);
  eq('예상 순위: 40개 → 은메달', pj.medal, 'silver');
  eq('예상 순위: 1위까지 3개', pj.needed, 3);
  eq('예상 순위: 1위 아님', pj.first, false);
  eq('예상 순위: 43개 → 1위', C.projectRank(rankEntries, 43).rank, 1);
  eq('예상 순위: 1위면 남은 개수 0', C.projectRank(rankEntries, 43).needed, 0);
  var tiePj = C.projectRank(rankEntries, 38);
  eq('예상 순위: 동점이면 같은 등수', tiePj.rank, 2);
  eq('예상 순위: 동점이면 공동', tiePj.shared, true);
  eq('예상 순위: 동점 2위 → 1위까지 5개', tiePj.needed, 5);
  var topTie = C.projectRank({ a: { name: 'A', hits: 10, at: 1 }, b: { name: 'B', hits: 10, at: 2 } }, 10);
  eq('예상 순위: 동점 1위 → 단독 1위까지 1개', topTie.needed, 1);
  eq('예상 순위: 동점 1위도 1등', topTie.rank, 1);
  eq('예상 순위: 최하위보다 적으면 5위', C.projectRank(rankEntries, 3).rank, 5);
  eq('예상 순위: 최하위보다 1개 많으면 4위', C.projectRank(rankEntries, 31).rank, 4);
  eq('예상 순위: 빈 보드 첫 도전은 1위', C.projectRank(null, 0).rank, 1);
  eq('예상 순위: 참가 인원에 나 포함', C.projectRank(rankEntries, 40).total, 5);

  var many = {};
  for (var mi = 0; mi < 8; mi++) many['k' + mi] = { name: 'N' + mi, hits: mi, at: mi };
  var pruned = C.pruneLeaderboard(many, 5);
  eq('랭킹 정리: 5개 유지', pruned.keep.length, 5);
  eq('랭킹 정리: 3개 삭제', pruned.drop.length, 3);
  eq('랭킹 정리: 낮은 기록부터 삭제', pruned.drop.sort().join(','), 'k0,k1,k2');
  eq('랭킹 정리: 5개 이하면 삭제 없음', C.pruneLeaderboard(rankEntries, 10).drop.length, 0);
  eq('랭킹 정리: 유지 목록은 1위부터', pruned.keep[0].name, 'N7');

  /* ⚡ 스피드 발차기의 🏆 랭킹 기록 스위치와 경기 중 순위 배지 */
  eq('랭킹 기록 기본 OFF', C.DEFAULTS.rankRecord, false);
  eq('랭킹 기록: 빈 값 → OFF', C.sanitizeRankRecord(undefined), false);
  eq('랭킹 기록: true', C.sanitizeRankRecord(true), true);
  eq('랭킹 기록: false', C.sanitizeRankRecord(false), false);
  eq('랭킹 기록: "on"', C.sanitizeRankRecord('on'), true);
  eq('랭킹 기록: "1"', C.sanitizeRankRecord('1'), true);
  eq('랭킹 기록: 0 → OFF', C.sanitizeRankRecord(0), false);
  eq('랭킹 기록: "off" → OFF', C.sanitizeRankRecord('off'), false);

  /* 학년별 순위표 */
  var gradeEntries = {
    a: { name: '김지훈', grade: '3학년', hits: 42, at: 1000 },
    b: { name: '이서준', grade: '2학년', hits: 38, at: 2000 },
    c: { name: '박도윤', grade: '3학년', hits: 38, at: 3000 },
    d: { name: '최하늘', grade: '초3', hits: 30, at: 4000 },
    e: { name: '강민준', grade: '6', hits: 20, at: 5000 }
  };
  eq('학년 저장: 초3 → 3학년', C.computeLeaderboard(gradeEntries).rows.filter(function (r) { return r.name === '최하늘'; })[0].grade, '3학년');
  eq('학년 저장: 6 → 6학년', C.computeLeaderboard(gradeEntries).rows.filter(function (r) { return r.name === '강민준'; })[0].grade, '6학년');
  eq('학년 저장: 학년 없으면 빈 값', C.computeLeaderboard(rankEntries).rows[0].grade, '');
  var b3 = C.computeLeaderboard(gradeEntries, { grade: '3학년' });
  eq('3학년 필터 인원', b3.total, 3);
  eq('3학년 1등', b3.rows[0].name, '김지훈');
  eq('3학년 안에서 2·3등', b3.rows[1].rank + ',' + b3.rows[2].rank, '2,3');
  eq('3학년 필터 밖 학생 제외', b3.rows.some(function (r) { return r.name === '이서준'; }), false);
  eq('2학년 필터 1등', C.computeLeaderboard(gradeEntries, { grade: '2학년' }).rows[0].name, '이서준');
  eq('6학년 필터 1등', C.computeLeaderboard(gradeEntries, { grade: '6학년' }).rows[0].name, '강민준');
  /* 옛 기록 '6·중고' — 전체 순위에 그대로 남고(사라지지 않음) 그 이름으로도 걸러집니다 */
  var legacyEntries = {
    a: { name: '김지훈', grade: '3학년', hits: 42, at: 1000 },
    b: { name: '옛학생', grade: '6·중고', hits: 25, at: 2000 }
  };
  eq('옛 6·중고 기록이 전체 순위에 남음', C.computeLeaderboard(legacyEntries).total, 2);
  eq('옛 6·중고 기록은 학년 등수에서 빠지지 않음(순위 2등)', C.computeLeaderboard(legacyEntries).rows.filter(function (r) { return r.name === '옛학생'; })[0].rank, 2);
  eq('옛 6·중고 필터 1등', C.computeLeaderboard(legacyEntries, { grade: '6·중고' }).rows[0].name, '옛학생');
  eq('옛 기록이 있으면 필터에 6·중고 칸', C.gradeFilters(legacyEntries).slice(-1)[0], '6·중고');
  /* 🎈 풍선 랭킹도 같은 14단계 · 옛 기록 보존 */
  var blLegacy = {
    a: { name: '옛풍선', grade: '6·중고', score: 500, duration: 30, at: 1 },
    b: { name: '중학생', grade: '중2', score: 900, duration: 30, at: 2 }
  };
  eq('풍선: 옛 6·중고 기록이 전체 순위에 남음', C.balloonLeaderboard(blLegacy).total, 2);
  eq('풍선: 중2 필터 1등', C.balloonLeaderboard(blLegacy, { grade: '중2' }).rows[0].name, '중학생');
  eq('풍선: 옛 6·중고 필터 1등', C.balloonLeaderboard(blLegacy, { grade: '6·중고' }).rows[0].name, '옛풍선');
  eq('빈 학년 필터는 전체', C.computeLeaderboard(gradeEntries, { grade: '' }).total, 5);
  eq('3학년 예상 순위: 40개 → 2등', C.projectRank(gradeEntries, 40, { grade: '3학년' }).rank, 2);
  eq('3학년 예상 순위: 43개 → 1등', C.projectRank(gradeEntries, 43, { grade: '3학년' }).rank, 1);
  eq('전체 예상 순위: 40개 → 2등', C.projectRank(gradeEntries, 40).rank, 2);
  eq('학년 예상 순위: 없는 학년은 1등', C.projectRank(gradeEntries, 1, { grade: '5학년' }).rank, 1);
  var badge3 = C.rankBadge(C.projectRank(gradeEntries, 43, { grade: '3학년' }), { scope: '3학년' });
  eq('학년 배지 문구', badge3.text, '🥇 3학년 1등!');
  eq('전체 배지 문구', C.rankBadge(C.projectRank(gradeEntries, 40), { scope: '전체' }).text, '🥈 전체 2등!');

  /* 10명씩 순위표 페이지 */
  eq('12등 → 2페이지(11~20위)', C.pageForRank(12, 10), 1);
  eq('10등 → 1페이지(1~10위)', C.pageForRank(10, 10), 0);
  eq('11등 → 2페이지', C.pageForRank(11, 10), 1);
  eq('21등 → 3페이지', C.pageForRank(21, 10), 2);
  eq('1등 → 1페이지', C.pageForRank(1, 10), 0);
  eq('0등도 1페이지', C.pageForRank(0, 10), 0);
  var pg1 = C.rankPageWindow(1, 12, 10);
  eq('12명 2페이지 범위', pg1.label, '11~12위');
  eq('12명 2페이지 이전 있음', pg1.hasPrev, true);
  eq('12명 2페이지 다음 없음', pg1.hasNext, false);
  eq('12명 2페이지 총 페이지', pg1.pages, 2);
  var pg0 = C.rankPageWindow(0, 12, 10);
  eq('12명 1페이지 범위', pg0.label, '1~10위');
  eq('12명 1페이지 다음 있음', pg0.hasNext, true);
  eq('페이지 범위 벗어나면 마지막', C.rankPageWindow(9, 12, 10).page, 1);
  eq('빈 순위표 1페이지', C.rankPageWindow(0, 0, 10).label, '0명');
  eq('빈 순위표 페이지 수 1', C.rankPageWindow(0, 0, 10).pages, 1);
  eq('55명 3페이지 범위', C.rankPageWindow(2, 55, 10).label, '21~30위');
  eq('50명 마지막 페이지', C.rankPageWindow(4, 50, 10).label, '41~50위');
  eq('50명 마지막 페이지 다음 없음', C.rankPageWindow(4, 50, 10).hasNext, false);

  /* 결과 화면 스포트라이트: 바로 위 · 나 · 바로 아래 */
  var spotBoard = C.computeLeaderboard({
    a: { name: 'A', grade: '1학년', hits: 50, at: 1 },
    b: { name: 'B', grade: '1학년', hits: 40, at: 2 },
    c: { name: 'C', grade: '1학년', hits: 30, at: 3 },
    d: { name: 'D', grade: '1학년', hits: 20, at: 4 },
    e: { name: 'E', grade: '1학년', hits: 10, at: 5 }
  }).rows;
  var spotC = C.getRankSpotlight(spotBoard, spotBoard[2].id);
  eq('스포트라이트: 위', spotC.above.name, 'B');
  eq('스포트라이트: 나', spotC.current.name, 'C');
  eq('스포트라이트: 아래', spotC.below.name, 'D');
  eq('스포트라이트: 내 순위', spotC.current.rank, 3);
  eq('스포트라이트: 1등은 위가 없음', C.getRankSpotlight(spotBoard, spotBoard[0].id).above, null);
  eq('스포트라이트: 마지막은 아래가 없음', C.getRankSpotlight(spotBoard, spotBoard[4].id).below, null);
  eq('스포트라이트: 없는 id', C.getRankSpotlight(spotBoard, 'zzz').current, null);
  eq('스포트라이트: 인덱스', C.getRankSpotlight(spotBoard, spotBoard[3].id).index, 3);
  eq('스포트라이트: 빈 목록', C.getRankSpotlight(null, 'x').above, null);

  /* 결과창 10단위 묶음: 내가 속한 구간을 처음부터 끝까지 */
  var bandSeed = {};
  for (var bi = 0; bi < 25; bi++) {
    bandSeed['p' + bi] = { name: 'P' + bi, grade: '1학년', hits: 100 - bi, at: bi + 1 };
  }
  var bandRows = C.computeLeaderboard(bandSeed).rows;
  var band3 = C.rankBand(bandRows, bandRows[2].id, 10);
  eq('묶음: 3등은 1~10등 구간', band3.band, 0);
  eq('묶음: 1~10등 줄 수', band3.rows.length, 10);
  eq('묶음: 첫 줄이 1등', band3.rows[0].rank, 1);
  eq('묶음: 마지막 줄이 10등', band3.rows[9].rank, 10);
  eq('묶음: 구간 표기', band3.label, '1~10등');
  eq('묶음: 내 줄', band3.current.name, 'P2');
  eq('묶음: 내 위치', band3.index, 2);
  var band8 = C.rankBand(bandRows, bandRows[7].id, 10);
  eq('묶음: 8등도 1~10등 구간', band8.rows[0].rank, 1);
  eq('묶음: 8등이 구간 안에 있음', band8.rows[7].name, 'P7');
  var band15 = C.rankBand(bandRows, bandRows[14].id, 10);
  eq('묶음: 15등은 11~20등 구간', band15.band, 1);
  eq('묶음: 11~20등 첫 줄', band15.rows[0].rank, 11);
  eq('묶음: 11~20등 줄 수', band15.rows.length, 10);
  eq('묶음: 구간 표기(11~20)', band15.label, '11~20등');
  var bandLast = C.rankBand(bandRows, bandRows[24].id, 10);
  eq('묶음: 마지막 구간은 남은 만큼', bandLast.rows.length, 5);
  eq('묶음: 마지막 구간 표기', bandLast.label, '21~25등');
  eq('묶음: 없는 id는 빈 목록', C.rankBand(bandRows, 'zzz', 10).rows.length, 0);
  eq('묶음: 없는 id 표기 없음', C.rankBand(bandRows, 'zzz', 10).label, '');
  eq('묶음: 빈 순위표', C.rankBand(null, 'x', 10).band, -1);
  (function () {
    /* 공동 순위가 있어도 내 줄은 반드시 묶음 안에 들어와야 합니다 */
    var tieSeed = {};
    for (var ti = 0; ti < 20; ti++) tieSeed['t' + ti] = { name: 'T' + ti, grade: '1학년', hits: 50 - Math.floor(ti / 2), at: ti + 1 };
    var tieRows = C.computeLeaderboard(tieSeed).rows;
    var okAll = true;
    for (var k = 0; k < tieRows.length; k++) {
      var b = C.rankBand(tieRows, tieRows[k].id, 10);
      var inside = b.rows.some(function (r) { return r.id === tieRows[k].id; });
      if (!inside || b.rows.length > 10) okAll = false;
    }
    ok('묶음: 공동 순위여도 내 줄 포함 · 최대 10줄', okAll);
  })();

  var badge1 = C.rankBadge(C.projectRank(rankEntries, 43));
  eq('순위 배지: 1등 문구', badge1.text, '🥇 현재 1등!');
  eq('순위 배지: 1등 사수', badge1.hint, '1등 사수!');
  eq('순위 배지: 1등 금메달', badge1.medal, 'gold');
  var badge2 = C.rankBadge(C.projectRank(rankEntries, 40));
  eq('순위 배지: 2등 문구', badge2.text, '🥈 현재 2등!');
  eq('순위 배지: 1등까지 3개', badge2.hint, '바로 위까지 3개');
  var badgeTie = C.rankBadge(C.projectRank(rankEntries, 38));
  eq('순위 배지: 공동 표기', badgeTie.text, '🥈 현재 공동 2등!');
  eq('순위 배지: 공동 2위는 은메달', badgeTie.medal, 'silver');
  eq('순위 배지: 0개 1등은 첫 기록', C.rankBadge(C.projectRank(null, 0)).hint, '첫 기록 도전!');
  eq('순위 배지: 메달 밖', C.rankBadge(C.projectRank(rankEntries, 3)).medal, '');
  eq('순위 목표: 1등까지 43개', C.rankGoal(rankEntries, 30).text, '🥇 1등까지 43개');
  eq('순위 목표: 기록 없으면 첫 도전', C.rankGoal(null, 30).text, '🏆 첫 기록 도전!');
  eq('순위 목표: 참가 인원', C.rankGoal(rankEntries, 30).total, 4);

  eq('랭킹 buildState 시간', C.buildState({ mode: 'ranking', rankingDuration: 10 }).rankingDuration, 10);
  eq('랭킹 buildState 코너', C.buildState({ mode: 'ranking', rankingCorner: 'blue' }).rankingCorner, 'blue');
  eq('랭킹 buildState 기본값', C.buildState({ mode: 'ranking' }).rankingDuration, 30);
  eq('랭킹 buildState endsAt', C.buildState({ mode: 'ranking', rankingDuration: 10, startAt: 5000 }).endsAt, 15000);
  eq('랭킹 phaseFromClock 카운트다운', C.phaseFromClock({ mode: 'ranking', phase: 'countdown', startAt: 1000 }, 500), 'countdown');
  eq('랭킹 phaseFromClock 진행', C.phaseFromClock({ mode: 'ranking', phase: 'countdown', startAt: 1000 }, 1500), 'running');

  /* ---------------- 1팀 협동 제한 시간 (v40) ---------------- */
  eq('제한시간: 기본값 무제한', C.sanitizeCoopTimeLimit(undefined), 0);
  eq('제한시간: 0은 무제한', C.sanitizeCoopTimeLimit(0), 0);
  eq('제한시간: 문자열 무제한', C.sanitizeCoopTimeLimit('무제한'), 0);
  eq('제한시간: 음수는 무제한', C.sanitizeCoopTimeLimit(-30), 0);
  eq('제한시간: 없음 문자열', C.sanitizeCoopTimeLimit('없음'), 0);
  eq('제한시간: 45초 그대로 (프리셋 스냅 없음)', C.sanitizeCoopTimeLimit(45), 45);
  eq('제한시간: 90초 그대로', C.sanitizeCoopTimeLimit(90), 90);
  eq('제한시간: 1초도 허용', C.sanitizeCoopTimeLimit(1), 1);
  eq('제한시간: 17초도 그대로', C.sanitizeCoopTimeLimit(17), 17);
  eq('제한시간: 61초도 그대로', C.sanitizeCoopTimeLimit(61), 61);
  eq('제한시간: 분·초 합계 90초', C.sanitizeCoopTimeLimit(60 + 30), 90);
  eq('제한시간: 소수는 반올림', C.sanitizeCoopTimeLimit(45.7), 46);
  eq('제한시간: 최대 1시간', C.sanitizeCoopTimeLimit(99999), 3600);
  eq('제한시간: 3661초 → 3600초', C.sanitizeCoopTimeLimit(3661), 3600);
  eq('제한시간 최대 상수 3600초', C.COOP_TIME_MAX, 3600);
  eq('제한시간 이름: 무제한', C.coopLimitLabel(0), '무제한');
  eq('제한시간 이름: 30초', C.coopLimitLabel(30), '30초');
  eq('제한시간 이름: 60초', C.coopLimitLabel(60), '1분');
  eq('제한시간 이름: 90초', C.coopLimitLabel(90), '1분30초');
  eq('제한시간 이름: 120초', C.coopLimitLabel(120), '2분');
  eq('제한시간 이름: 300초', C.coopLimitLabel(300), '5분');
  eq('제한시간 이름: 75초', C.coopLimitLabel(75), '1분15초');
  eq('제한시간 마감시각', C.coopDeadline(1000, 60), 61000);
  eq('제한시간 마감시각: 무제한', C.coopDeadline(1000, 0), 0);
  eq('제한시간 마감시각: 시작 전', C.coopDeadline(0, 60), 0);

  var ts1 = C.coopTimeState({ timeLimit: 60, startAt: 1000, now: 31000 });
  eq('시간상태: 30초 경과', ts1.elapsed, 30);
  eq('시간상태: 30초 남음', ts1.remaining, 30);
  eq('시간상태: 남은 시간 표시', ts1.clock, '0:30');
  ok('시간상태: 아직 안 끝남', ts1.expired === false);
  ok('시간상태: 아직 긴박하지 않음', ts1.urgent === false);
  var ts2 = C.coopTimeState({ timeLimit: 60, startAt: 1000, now: 56000 });
  eq('시간상태: 5초 남음', ts2.remaining, 5);
  ok('시간상태: 10초 이하 긴박', ts2.urgent === true);
  eq('시간상태: 5초 남음 표시', ts2.clock, '0:05');
  var ts3 = C.coopTimeState({ timeLimit: 60, startAt: 1000, now: 61000 });
  ok('시간상태: 0초에 시간 초과', ts3.expired === true);
  eq('시간상태: 남은 시간 0', ts3.remaining, 0);
  eq('시간상태: 0:00 표시', ts3.clock, '0:00');
  var ts4 = C.coopTimeState({ timeLimit: 60, startAt: 1000, now: 90000, finishedAt: 40000 });
  ok('시간상태: 완주했으면 시간 초과 아님', ts4.expired === false);
  eq('시간상태: 완주 시각 기준 경과', ts4.elapsed, 39);
  var ts5 = C.coopTimeState({ timeLimit: 0, startAt: 1000, now: 31000 });
  ok('시간상태: 무제한은 제한 없음', ts5.limitOn === false);
  eq('시간상태: 무제한 경과', ts5.elapsed, 30);
  ok('시간상태: 무제한은 시간 초과 없음', ts5.expired === false);
  var ts6 = C.coopTimeState({ timeLimit: 90, startAt: 0, now: 50000 });
  eq('시간상태: 시작 전 경과 0', ts6.elapsed, 0);

  var oc1 = C.coopOutcome({ goal: 500, hits: 500, timeLimit: 60, elapsed: 47.85 });
  ok('결과판정: 목표 달성 성공', oc1.success === true && oc1.fail === false);
  eq('결과판정: 성공 상태', oc1.status, 'success');
  var oc2 = C.coopOutcome({ goal: 500, hits: 380, timeLimit: 60, elapsed: 60 });
  ok('결과판정: 시간 초과 실패', oc2.fail === true && oc2.success === false);
  eq('결과판정: 실패 상태', oc2.status, 'fail');
  eq('결과판정: 남은 개수 120', oc2.remain, 120);
  var oc3 = C.coopOutcome({ goal: 500, hits: 380, timeLimit: 0, elapsed: 600 });
  ok('결과판정: 무제한은 실패 없음', oc3.fail === false && oc3.status === 'running');
  var oc4 = C.coopOutcome({ goal: 50, hits: 80, timeLimit: 30, elapsed: 10 });
  eq('결과판정: 목표보다 많이 치면 목표까지만', oc4.hits, 50);
  ok('결과판정: 목표 초과는 성공', oc4.success === true);
  eq('실패 문구', C.describeRelayCoopFail({ goal: 500, hits: 380 }), '😢 시간 초과! 실패... · 달성 380 / 500개 (남은 120개)');
  eq('실패 음성', C.coopFailSpeech(), '시간 종료! 아쉽지만 실패!');
  eq('협동 buildState 제한시간', C.buildState({ mode: 'relay', relayTimeLimit: 90 }).relayTimeLimit, 90);
  eq('협동 buildState 제한시간 기본 무제한', C.buildState({ mode: 'relay' }).relayTimeLimit, 0);

  /* ---------------- 🙋 1인 단독 (v43) ---------------- */
  ok('1인: 스피드 지원', C.soloSupported('speed') === true);
  ok('1인: 반응속도 지원', C.soloSupported('reaction') === true);
  ok('1인: 타임어택 지원', C.soloSupported('target') === true);
  ok('1인: 이어발차기는 협동으로 따로', C.soloSupported('relay') === false);
  ok('1인: 랭킹은 2인 대결 유지', C.soloSupported('ranking') === false);
  eq('1인 고정값: 자동', C.sanitizeSoloLock(''), '');
  eq('1인 고정값: 1인', C.sanitizeSoloLock('solo'), 'solo');
  eq('1인 고정값: 2인', C.sanitizeSoloLock('versus'), 'versus');
  eq('1인 고정값: 이상한 값은 자동', C.sanitizeSoloLock('coop'), '');
  eq('1인 고정값: undefined는 자동', C.sanitizeSoloLock(undefined), '');
  ok('센서: 홍만 연결 → 1인', C.soloFromSensors(true, false, true, false) === true);
  ok('센서: 청만 연결 → 1인', C.soloFromSensors(false, true, false, true) === true);
  ok('센서: 둘 다 연결 → 2인', C.soloFromSensors(true, true, true, true) === false);
  ok('센서: 하나도 없음 → 2인 (키보드 대결)', C.soloFromSensors(false, false, false, false) === false);
  ok('센서: 둘 다였다가 하나 끊김 → 2인 유지', C.soloFromSensors(true, false, true, true) === false);
  ok('센서: 청은 있었고 홍만 새로 연결 → 1인', C.soloFromSensors(true, false, true, false) === true);

  (function () {
    var a = { a: { t: 1000 }, b: { t: 1500 }, c: { t: 2100 } };
    var b = { x: { t: 1200 }, y: { t: 1900 }, z: { t: 3000 } };
    eq('1인 타격 합계: 홍+청 합쳐 5개 (시작전·종료후 제외)', C.countHitsBoth(a, b, 1000, 2000, 200, 0), 5);
    eq('1인 타격 합계: 한쪽만 3개', C.countHitsBoth(a, null, 1000, 2000, 200, 0), 3);
    eq('1인 타격 합계: 시작 전 제외', C.countHitsBoth({ p: { t: 500 } }, { q: { t: 900 } }, 1000, 2000, 200, 0), 0);
    eq('1인 타격 합계: 종료 후 제외', C.countHitsBoth({ p: { t: 4000 } }, {}, 1000, 2000, 200, 0), 0);
  })();

  eq('1인 스피드 문구', C.describeSoloSpeed(87, 30), '🙋 30초 동안 87개!');
  eq('1인 스피드 문구: 0개', C.describeSoloSpeed(0, 10), '🙋 10초 동안 0개!');
  eq('1인 최고 기록: 더 많은 개수', C.soloBestHits(12, 15), 15);
  eq('1인 최고 기록: 지난 기록 유지', C.soloBestHits(20, 15), 20);
  eq('1인 최고 기록: 첫 기록', C.soloBestHits(0, 7), 7);
  eq('1인 반응 최고: 더 빠른 기록', C.soloBestTime(0.241, 0.198), 0.198);
  eq('1인 반응 최고: 느린 기록은 무시', C.soloBestTime(0.198, 0.32), 0.198);
  eq('1인 반응 최고: 첫 기록', C.soloBestTime(null, 0.241), 0.241);
  ok('1인 반응 최고: 기록 없음', C.soloBestTime(null, null) === null);

  eq('정밀도: 0.02초 완벽', C.targetRating(0.02).level, 'perfect');
  eq('정밀도: 완벽 문구', C.targetRating(0.02).text, '완벽해요!');
  eq('정밀도: -0.02도 완벽 (절댓값)', C.soloSupported('target') && C.targetRating(-0.02).level, 'perfect');
  eq('정밀도: 0.08초 정확', C.targetRating(0.08).level, 'great');
  eq('정밀도: 0.20초 잘함', C.targetRating(0.20).level, 'good');
  eq('정밀도: 0.40초 아쉬움', C.targetRating(0.40).level, 'ok');
  eq('정밀도: 0.80초 아쉬움', C.targetRating(0.80).level, 'weak');
  eq('정밀도: 2.00초 다시 도전', C.targetRating(2.00).level, 'far');
  eq('정밀도: 기록 없음', C.targetRating(null).level, 'none');
  eq('오차 표시: +0.12', C.signedDiff(5.12, 5), '+0.12');
  eq('오차 표시: -0.08', C.signedDiff(4.92, 5), '-0.08');
  eq('오차 표시: 0.00', C.signedDiff(5, 5), '0.00');
  ok('오차 표시: 기록 없음', C.signedDiff(null, 5) === null);

  /* ---------------- 집계 ---------------- */
  /* ---------------- ⚡ 스피드 시간 직접 입력 ---------------- */
  eq('스피드 시간: 45초 그대로', C.sanitizeSpeedDuration(45), 45);
  eq('스피드 시간: 75초 (1분15초)', C.sanitizeSpeedDuration('75'), 75);
  eq('스피드 시간: 600초 최대', C.sanitizeSpeedDuration(600), 600);
  eq('스피드 시간: 999초 → 600', C.sanitizeSpeedDuration(999), 600);
  eq('스피드 시간: 0 → 기본 30', C.sanitizeSpeedDuration(0), 30);
  eq('스피드 시간: 빈값 → 기본 30', C.sanitizeSpeedDuration(''), 30);
  eq('스피드 시간: 12.6 → 13 (반올림)', C.sanitizeSpeedDuration(12.6), 13);
  eq('시간 표시: 45초', C.durationLabel(45), '45초');
  eq('시간 표시: 60초', C.durationLabel(60), '1분');
  eq('시간 표시: 75초', C.durationLabel(75), '1분15초');
  eq('시간 표시: 600초', C.durationLabel(600), '10분');

  /* ---------------- ⏱️ 타임어택 목표 시간 직접 입력 ---------------- */
  eq('타겟 시간: 12.5 그대로', C.sanitizeTargetTime(12.5), 12.5);
  eq('타겟 시간: 4.567 → 4.57', C.sanitizeTargetTime(4.567), 4.57);
  eq('타겟 시간: 0.3 → 1.00 (최소)', C.sanitizeTargetTime(0.3), 1);
  eq('타겟 시간: 99 → 60 (최대)', C.sanitizeTargetTime(99), 60);
  eq('타겟 시간: 빈값 → 기본 5', C.sanitizeTargetTime(''), 5);
  eq('타겟 표시: 12.5 → 12.50초', C.targetTimeLabel(12.5), '12.50초');

  /* ---------------- 🏃 발차기 러닝 ---------------- */
  ok('러닝 모드가 MODE_LIST 에 있음', C.MODE_LIST.indexOf('run') >= 0);
  eq('러닝 이름', C.MODE_LABEL.run, '🏃 발차기 러닝');
  eq('러닝 목표: 기본 50', C.sanitizeRunGoal(''), 50);
  eq('러닝 목표: 0 → 1', C.sanitizeRunGoal(0), 1);
  eq('러닝 목표: 5000 → 1000', C.sanitizeRunGoal(5000), 1000);
  eq('러닝 목표: 37 그대로', C.sanitizeRunGoal('37'), 37);
  eq('러닝 목표 걸음: 10 → 5', C.runGoalStep(10), 5);
  eq('러닝 목표 걸음: 60 → 10', C.runGoalStep(60), 10);
  eq('러닝 목표 걸음: 300 → 50', C.runGoalStep(300), 50);
  eq('결승선 등장: 목표 50 → 40개', C.runFinishAt(50), 40);
  eq('결승선 등장: 목표 20 → 16개', C.runFinishAt(20), 16);
  eq('결승선 등장: 목표 3 → 3개(최소 1)', C.runFinishAt(3), 3);
  (function () {
    var p0 = C.runProgress(0, 50);
    eq('진행 0/50: 0%', p0.pct, 0);
    eq('진행 0/50: 남은 50', p0.remain, 50);
    ok('진행 0/50: 결승선 아직 없음', p0.finishLineOn === false);
    var p79 = C.runProgress(39, 50);
    eq('진행 39/50: 78%', p79.pct, 78);
    ok('진행 39/50: 결승선 아직 없음', p79.finishLineOn === false);
    var p80 = C.runProgress(40, 50);
    eq('진행 40/50: 80%', p80.pct, 80);
    ok('진행 40/50: 결승선 등장', p80.finishLineOn === true);
    eq('결승선 위치(80%): 0', C.runFinishFrac(40, 50), 0);
    eq('결승선 위치(90%): 0.5', C.runFinishFrac(45, 50), 0.5);
    eq('결승선 위치(100%): 1', C.runFinishFrac(50, 50), 1);
    eq('결승선 위치(50%): 숨김(-1)', C.runFinishFrac(25, 50), -1);
    var pDone = C.runProgress(55, 50);
    eq('목표를 넘게 차도 50/50 으로 멈춤', pDone.hits, 50);
    ok('목표 도달 = 완주', pDone.finished === true && pDone.pct === 100);
  })();
  eq('달리기 단계: 0번/초 → 0', C.runSpeedLevel(0), 0);
  eq('달리기 단계: 0.8번/초 → 1', C.runSpeedLevel(0.8), 1);
  eq('달리기 단계: 2.0번/초 → 2', C.runSpeedLevel(2.0), 2);
  eq('달리기 단계: 3.5번/초 → 3', C.runSpeedLevel(3.5), 3);
  (function () {
    var w = C.runWinner(50, 30, 50);
    eq('2인: 목표 먼저 채운 홍 승리', w.winner, 'red');
    ok('2인: 홍 완주', w.redDone === true && w.blueDone === false);
    var w2 = C.runWinner(30, 50, 50);
    eq('2인: 청 승리', w2.winner, 'blue');
    var w3 = C.runWinner(20, 20, 50);
    eq('2인: 아직 승자 없음', w3.winner, 'none');
    ok('2인: 아직 완주 없음', w3.done === false);
  })();
  ok('결과 문구(1인): 완주 + 시간', C.describeRun({ solo: true, goal: 50, elapsed: 21.35 }).indexOf('완주! 50개') >= 0,
    C.describeRun({ solo: true, goal: 50, elapsed: 21.35 }));
  ok('결과 문구(2인): 홍 완주', C.describeRun({ winner: 'red', goal: 50, elapsed: 19.4 }).indexOf('🔴 홍코너') >= 0,
    C.describeRun({ winner: 'red', goal: 50, elapsed: 19.4 }));
  ok('결과 문구(시간 초과)', C.describeRun({ fail: true, goal: 50, hits: 37 }).indexOf('시간 초과') >= 0,
    C.describeRun({ fail: true, goal: 50, hits: 37 }));
  (function () {
    var st = C.buildState({ mode: 'run', runGoal: 30, runTimeLimit: 90, startAt: 1000 });
    eq('러닝 상태: 모드', st.mode, 'run');
    eq('러닝 상태: 목표', st.runGoal, 30);
    eq('러닝 상태: 제한 시간', st.runTimeLimit, 90);
    eq('러닝 상태: 제한 시간이 있으면 endsAt 계산', st.endsAt, 91000);
    var st2 = C.buildState({ mode: 'run', runGoal: 30, startAt: 1000 });
    eq('러닝 상태: 무제한이면 endsAt 0', st2.endsAt, 0);
  })();

  /* ---------------- 🎵 리듬 발차기 ---------------- */
  ok('리듬: MODE_LIST 에 rhythm', C.MODE_LIST.indexOf('rhythm') >= 0, C.MODE_LIST.join(','));
  ok('리듬: 모드 이름', C.modeLabel('rhythm').indexOf('리듬 발차기') >= 0, C.modeLabel('rhythm'));
  eq('리듬: 싱크 기본 0', C.sanitizeRhythmSync(undefined), 0);
  eq('리듬: 싱크 10ms 단위 반올림', C.sanitizeRhythmSync(37), 40);
  eq('리듬: 싱크 +300 상한', C.sanitizeRhythmSync(999), 300);
  eq('리듬: 싱크 -300 하한', C.sanitizeRhythmSync(-999), -300);
  eq('리듬: 싱크 표기 +40ms', C.rhythmSyncLabel(40), '+40ms');
  eq('리듬: 싱크 표기 0ms', C.rhythmSyncLabel(0), '0ms');
  eq('리듬: 싱크 표기 -100ms', C.rhythmSyncLabel(-100), '-100ms');
  eq('리듬: 늦은 타격 +100 보정 → PERFECT', (function () {
    var rows = C.judgeRhythm([2000], [{ t: 102200 }], 100000, { sync: 100, now: 5000 });
    return rows[0].grade;
  })(), 'perfect');
  eq('리듬: 늦은 타격 보정 없으면 MISS (v92 — +200ms 는 판정 밖)', (function () {
    var rows = C.judgeRhythm([2000], [{ t: 102200 }], 100000, { sync: 0, now: 5000 });
    return rows[0].grade;
  })(), 'miss');
  eq('리듬: 빠른 타격 -100 보정 → PERFECT', (function () {
    var rows = C.judgeRhythm([2000], [{ t: 101800 }], 100000, { sync: -100, now: 5000 });
    return rows[0].grade;
  })(), 'perfect');
  eq('리듬: 판정 기본값 ±110/±180 (v92)', [C.RHYTHM_PERFECT_MS, C.RHYTHM_GOOD_MS], [110, 180]);
  eq('리듬: 판정 ±110 PERFECT', C.rhythmJudge(-110), 'perfect');
  eq('리듬: 판정 111 GOOD', C.rhythmJudge(111), 'good');
  eq('리듬: 판정 ±180 GOOD', C.rhythmJudge(180), 'good');
  eq('리듬: 판정 181 MISS', C.rhythmJudge(181), 'miss');
  /* 🆕 v92 — 너무 빨리 차거나 노트가 지나간 뒤에 차면 인식되지 않습니다(엉뚱한 노트를 당겨 먹지 않음) */
  (function () {
    var st = 100000, win = { now: 5000, perfectMs: C.rhythmPerfectMs(2), goodMs: C.rhythmGoodMs(2) };
    eq('v92 중간: -250ms 너무 빨리 차면 그 노트는 MISS',
      C.judgeRhythm([1000], [{ t: st + 1000 - 250 }], st, win)[0].grade, 'miss');
    eq('v92 중간: +250ms 너무 늦게 차면 그 노트는 MISS',
      C.judgeRhythm([1000], [{ t: st + 1000 + 250 }], st, win)[0].grade, 'miss');
    eq('v92 중간: -180ms 경계는 GOOD',
      C.judgeRhythm([1000], [{ t: st + 1000 - 180 }], st, win)[0].grade, 'good');
    eq('v92 중간: +180ms 경계는 GOOD',
      C.judgeRhythm([1000], [{ t: st + 1000 + 180 }], st, win)[0].grade, 'good');
    eq('v92 중간: -181ms 는 한 발짝만 넘어도 MISS',
      C.judgeRhythm([1000], [{ t: st + 1000 - 181 }], st, win)[0].grade, 'miss');
    /* 너무 빨리 찬 발차기가 뒤 노트를 미리 먹지 않습니다 */
    var early = C.judgeRhythm([2000], [{ t: st + 1750 }, { t: st + 2000 }], st, win);
    eq('v92 중간: -250ms 헛발차기를 쳐도 다음 제 박자(+0ms)는 PERFECT', early[0].grade, 'perfect');
    eq('v92 중간: 그 노트는 제 박자에 맞았음(delta 0)', early[0].delta, 0);
    /* 노트 사이 허공을 크게 벗어난 발차기는 앞 노트도 뒤 노트도 당기지 않습니다 */
    var late = C.judgeRhythm([1000, 1600], [{ t: st + 1300 }], st, win);
    eq('v92 중간: 노트 300ms 뒤 허공을 찬 발차기는 앞 노트로도 뒤 노트로도 안 붙음',
      [late[0].grade, late[1].grade], ['miss', 'miss']);
    /* 지나간 노트를 늦게 쫓아찬 발차기는 그 노트를 살리지 못합니다 */
    var chase = C.judgeRhythm([1000], [{ t: st + 1000 + 300 }], st, win);
    eq('v92 중간: 300ms 늦게 쫓아찬 발차기는 이미 지나간 노트를 살리지 못함', chase[0].grade, 'miss');
    eq('v92: 너무 빨리/늦게 차도 벌점 규칙은 그대로 — 노트만 MISS(빈 발차기 벌점 없음)',
      C.rhythmStats([{ grade: 'miss' }]).miss, 1);
  })();
  /* 🔁 v81 → v91 — 센서 반동(이중 인식) 230ms 거르기 */
  eq('반동: 기본 230ms', C.RHYTHM_REBOUND_MS, 230);
  eq('반동: 90ms 뒤 두 번째는 버림', C.debounceHitTimes([1000, 1090], 230), [1000]);
  eq('반동: 180ms 뒤 반동은 버림', C.debounceHitTimes([1000, 1180], 230), [1000]);
  eq('반동: 220ms 뒤 반동은 버림', C.debounceHitTimes([1000, 1220], 230), [1000]);
  eq('반동: 240ms 뒤는 진짜 두 번째 발차기', C.debounceHitTimes([1000, 1240], 230), [1000, 1240]);
  eq('반동: 350ms 간격(가장 빠른 차트)은 그대로', C.debounceHitTimes([1000, 1350, 1700], 230), [1000, 1350, 1700]);
  eq('반동: 한 발차기가 세 번 찍혀도 하나', C.debounceHitTimes([1000, 1060, 1120, 1400], 230), [1000, 1400]);
  eq('반동: 들어온 순서가 뒤죽박죽이어도 시간순으로', C.debounceHitTimes([1700, 1000, 1090, 1350], 230), [1000, 1350, 1700]);
  eq('반동: 빈 목록·숫자 아닌 값 정리', C.debounceHitTimes([null, 'x', 1000], 230), [1000]);
  eq('반동: {t} 객체도 받음', C.debounceHitTimes([{ t: 1000 }, { t: 1080 }], 230), [1000]);
  eq('반동: 0이면 그대로', C.debounceHitTimes([1000, 1000], 0), [1000, 1000]);
  (function () {
    /* 120ms 반동이 다음 노트를 가짜로 먹는지 — 노트 300ms 간격 */
    var start = 100000;
    var notes = [1000, 1300];
    var raw = [{ t: start + 1000 }, { t: start + 1120 }];
    var rows = C.judgeRhythm(notes, raw, start, { now: 5000 });
    var rows2 = C.judgeRhythm(notes, C.debounceHitTimes(raw, 230), start, { now: 5000 });
    eq('반동: 거르기 전에는 다음 노트가 GOOD 으로 끌려감', rows[1].grade, 'good');
    eq('반동: 거르면 다음 노트는 헛손질(MISS)', rows2[1].grade, 'miss');
    eq('반동: 거르면 찬 노트는 그대로 PERFECT', rows2[0].grade, 'perfect');
  })();
  (function () {
    /* 🆕 v91 — 붙어 있는 두 노트(250ms 간격)에 1번 발차기 + 180ms 반동:
     * 한 번 찼을 뿐이므로 앞 노트만 PERFECT, 뒤 노트는 반동에게 먹히지 않고 MISS */
    var start = 200000;
    var notes = [1000, 1250];
    var raw = [{ t: start + 1000 }, { t: start + 1180 }];
    var before = C.judgeRhythm(notes, raw, start, { now: 5000 });
    var after = C.judgeRhythm(notes, C.debounceHitTimes(raw, 230), start, { now: 5000 });
    eq('붙은 노트: 반동을 안 거르면 두 노트가 다 맞음(옛 동작)', [before[0].grade, before[1].grade], ['perfect', 'perfect']);
    eq('붙은 노트: 230ms 거르면 앞 노트만 맞음', after[0].grade, 'perfect');
    eq('붙은 노트: 뒤 노트는 반동에게 먹히지 않음', after[1].grade, 'miss');
    eq('붙은 노트: 230ms 거르면 타격은 1개만 남음', C.debounceHitTimes(raw, 230).length, 1);
    /* 같은 붙은 노트를 진짜로 두 번 찼을 때(1번째 + 450ms 뒤 2번째) — 뒤 노트도 들어감 */
    var two = [{ t: start + 1000 }, { t: start + 1430 }];
    var rows = C.judgeRhythm(notes, C.debounceHitTimes(two, 230), start, { now: 5000 });
    eq('붙은 노트: 진짜 두 번 차면 앞 노트 PERFECT', rows[0].grade, 'perfect');
    eq('붙은 노트: 진짜 두 번 차면 뒤 노트도 GOOD(+180ms 경계)', rows[1].grade, 'good');
  })();
  (function () {
    var a = C.buildDemoChart('basic'), b = C.buildDemoChart('basic'), f = C.buildDemoChart('fast');
    ok('데모 차트: 기본 비트 40개 이상', a.notes.length >= 40, String(a.notes.length));
    ok('데모 차트: 빠른 비트 60개 이상', f.notes.length >= 60, String(f.notes.length));
    ok('데모 차트: 언제나 같은 박자', JSON.stringify(a.notes) === JSON.stringify(b.notes));
    ok('데모 차트: 오름차순', a.notes.every(function (v, i) { return i === 0 || v >= a.notes[i - 1]; }));
    ok('데모 차트: 30초 안', a.notes[a.notes.length - 1] <= 30000 && a.durationMs === 30000, String(a.notes[a.notes.length - 1]));
    ok('데모 차트: 2박 쉬고 시작', a.notes[0] >= 900, String(a.notes[0]));
    ok('데모 차트: 노트 간격 120ms 이상', a.notes.every(function (v, i) { return i === 0 || v - a.notes[i - 1] >= 120; }));
    eq('데모 차트: 110 BPM', a.bpm, 110);
    eq('데모 차트: 130 BPM', f.bpm, 130);
  })();
  (function () {
    var ch = C.normalizeRhythmChart({ title: ' <내 노래> ', notes: [1200, 500, 505, 0, -3, 'x', 2400], durationMs: 3000 });
    eq('차트 정리: 0 이상만·정렬·중복 제거', ch.notes, [0, 500, 1200, 2400]);
    eq('차트 정리: 제목 정리', ch.title, '내 노래');
    eq('차트 정리: 길이 유지', ch.durationMs, 3000);
    var ch2 = C.normalizeRhythmChart({ notes: [1000, 2000] });
    eq('차트 정리: 길이 없으면 마지막+2초', ch2.durationMs, 4000);
    var ch3 = C.normalizeRhythmChart({ notes: [1000], durationMs: 200 });
    eq('차트 정리: 길이가 노트보다 짧으면 늘림', ch3.durationMs, 2000);
    eq('차트 정리: custom 표시', ch3.track, 'custom');
    /* ▶ v81 — 노래 시작 위치 */
    eq('차트 정리: startMs 보존', C.normalizeRhythmChart({ notes: [1000], startMs: 3000 }).startMs, 3000);
    eq('차트 정리: startMs 없으면 0', C.normalizeRhythmChart({ notes: [1000] }).startMs, 0);
    eq('차트 정리: startMs 음수는 0', C.normalizeRhythmChart({ notes: [1000], startMs: -500 }).startMs, 0);
    eq('난이도 차트: startMs 내려감', C.rhythmChartForDifficulty({ notes: [1000, 2000], startMs: 4500 }, 2).startMs, 4500);
  })();
  (function () {
    var notes = [1000, 2000, 3000, 4000];
    var start = 100000;
    var hits = [{ t: start + 1005 }, { t: start + 2180 }, { t: start + 3900 }];
    var rows = C.judgeRhythm(notes, hits, start, { now: 3000 });
    eq('판정: PERFECT', rows[0].grade, 'perfect');
    eq('판정: GOOD(+180ms)', rows[1].grade, 'good');
    eq('판정: 아직 안 지난 노트는 pending', rows[2].grade, 'pending');
    eq('판정: 가까운 노트에 붙음(+3900 → 4000)', rows[3].grade, 'perfect');
    var rows2 = C.judgeRhythm(notes, hits, start, { now: 99999 });
    eq('판정: 지나면 MISS', rows2[2].grade, 'miss');
    eq('판정: 네 번째는 PERFECT 유지', rows2[3].grade, 'perfect');
    var rows3 = C.judgeRhythm(notes, [{ t: start + 1000 + 250 }], start, { now: 5000, sync: 150 });
    eq('판정: 싱크 +150 보정하면 PERFECT', rows3[0].grade, 'perfect');
    var rows4 = C.judgeRhythm(notes, [{ t: start + 1000 + 250 }], start, { now: 5000 });
    eq('판정: 싱크 0 이면 +250ms 는 MISS (v92 — 많이 늦으면 인식 안 됨)', rows4[0].grade, 'miss');
    var rows5 = C.judgeRhythm(notes, [{ t: start + 1000 + 180 }], start, { now: 5000 });
    eq('판정: 싱크 0 이면 +180ms 는 GOOD', rows5[0].grade, 'good');
    var one = C.judgeRhythm([5000], [{ t: start + 4000 }, { t: start + 5050 }], start, { now: 9000 });
    eq('판정: 가까운 타격을 고름', one[0].delta, 50);
    var s = C.rhythmStats(rows2);
    eq('집계: PERFECT 2', s.perfect, 2);
    eq('집계: GOOD 1', s.good, 1);
    eq('집계: MISS 1', s.miss, 1);
    eq('집계: 점수 250', s.score, 250);
    eq('집계: 최대 콤보 2', s.maxCombo, 2);
    eq('집계: 정확도 (2 + 0.5) / 4 = 62.5%', s.accuracy, 62.5);
    eq('집계: 남은 노트 없음', s.pending, 0);
    var pend = C.rhythmStats(C.judgeRhythm([1000, 2000], [], 100000, { now: 0 }));
    eq('집계: 아직 안 찍었으면 정확도 100%', pend.accuracy, 100);
  })();
  (function () {
    var a = C.rhythmStats([{ grade: 'perfect' }, { grade: 'perfect' }, { grade: 'miss' }, { grade: 'perfect' }]);
    var b = C.rhythmStats([{ grade: 'good' }, { grade: 'good' }, { grade: 'good' }]);
    eq('리듬 승자: 점수 높은 쪽', C.rhythmWinner(a, b).winner, 'red');
    var c = C.rhythmStats([{ grade: 'perfect' }, { grade: 'miss' }]);
    eq('리듬 승자: 동점이면 PERFECT 많은 쪽', C.rhythmWinner(a, c).winner, 'red');
    eq('리듬 승자: 완전 동점', C.rhythmWinner(a, a).winner, 'tie');
    var hf = C.rhythmStats([{ grade: 'perfect' }, { grade: 'perfect' }, { grade: 'perfect' }]);
    var lf = C.rhythmStats([{ grade: 'good' }]);
    eq('리듬 승자: 아웃된 쪽이 점수가 더 많아도 살아남은 쪽 승리', C.rhythmWinnerWithFail(hf, lf, true, false).winner, 'blue');
    eq('리듬 승자: 청코너 아웃이면 점수가 리더라도 홍코너 승리', C.rhythmWinnerWithFail(lf, hf, false, true).winner, 'red');
    eq('리듬 승자: 둘 다 아웃이면 승자 없음', C.rhythmWinnerWithFail(hf, lf, true, true).winner, 'none');
    eq('리듬 승자: 아웃 없으면 점수대로', C.rhythmWinnerWithFail(hf, lf, false, false).winner, 'red');
    ok('리듬 결과 문구', C.describeRhythm({ winner: 'blue', blue: b }).indexOf('🔵 청코너 승리') >= 0,
      C.describeRhythm({ winner: 'blue', blue: b }));
    eq('리듬 등급 S', C.rhythmRank(98).code, 'S');
    eq('리듬 등급 D', C.rhythmRank(10).code, 'D');
    var st = C.buildState({ mode: 'rhythm', startAt: 1000, rhythmDurationMs: 30000 });
    eq('리듬 상태: endsAt = 시작 + 30초', st.endsAt, 31000);
    eq('리듬 상태: 모드 유지', st.mode, 'rhythm');
  })();

  /* ---------------- 💿 곡 선택 앨범 표지 · 🎯 싱크 테스트 ---------------- */
  (function () {
    var tracks = C.rhythmTracks();
    eq('곡 선택: 내장 곡 16개 (데모 2 + 실제 음원 14)', tracks.length, 16);
    tracks.forEach(function (t) {
      ok('곡 선택: ' + t.id + ' 앨범 표지 경로', /^art\/album-[a-z0-9]+\.png$/.test(t.cover), t.cover);
    });
    eq('곡 선택: 기본 비트 표지', C.rhythmCover('basic'), 'art/album-basic110.png');
    eq('곡 선택: 빠른 비트 표지', C.rhythmCover('fast'), 'art/album-fast130.png');
    eq('곡 선택: 케이팝 표지', C.rhythmCover('kpop'), 'art/album-kpop60.png');
    eq('곡 선택: 체포하겠어 표지', C.rhythmCover('arrest'), 'art/album-arrest.png');
    eq('곡 선택: Must Have Love 표지', C.rhythmCover('musthavelove'), 'art/album-musthavelove.png');
    eq('곡 선택: 퇴사할게요 표지', C.rhythmCover('quit'), 'art/album-quit.png');
    eq('곡 선택: 내 노래 표지', C.rhythmCover('custom'), 'art/album-custom.png');
    eq('곡 선택: 모르는 곡은 기본 표지', C.rhythmCover('nope'), 'art/album-basic110.png');
  })();

  /* ---------------- 🎧 곡 선택 2초 멈춤 미리듣기 — 곡마다의 하이라이트 시작(초) ---------------- */
  (function () {
    var byId = {};
    C.rhythmTracks().forEach(function (t) { byId[t.id] = t.previewStartSec; });
    eq('미리듣기: 기본 비트는 0초부터', byId.basic, 0);
    eq('미리듣기: 빠른 비트는 0초부터', byId.fast, 0);
    eq('미리듣기: 케이팝 60초는 42초(드롭)', byId.kpop, 42);
    eq('미리듣기: 체포하겠어는 62초(마지막 후렴)', byId.arrest, 62);
    eq('미리듣기: Must Have Love는 21초(후렴)', byId.musthavelove, 21);
    eq('미리듣기: 퇴사할게요는 39초(마지막 후렴)', byId.quit, 39);
    ok('미리듣기: 모든 내장 곡이 0 이상 정수', C.rhythmTracks().every(function (t) {
      return t.previewStartSec >= 0 && t.previewStartSec === Math.round(t.previewStartSec);
    }), JSON.stringify(byId));
    ok('미리듣기: 모든 내장 곡이 곡 길이 안', C.rhythmTracks().every(function (t) {
      return t.previewStartSec * 1000 < t.durationMs;
    }), JSON.stringify(byId));
    eq('미리듣기: 곡 id 만 줘도 시작점', C.rhythmPreviewStartSec('arrest'), 62);
    eq('미리듣기: 모르는 id 는 기본(0초)', C.rhythmPreviewStartSec('nope'), 0);
    eq('미리듣기: 케이팝 차트도 42초', C.rhythmTrackChart('kpop', 2).previewStartSec, 42);
    eq('미리듣기: 체포하겠어 차트도 62초', C.rhythmTrackChart('arrest', 2).previewStartSec, 62);
    eq('미리듣기: 퇴사할게요 차트도 39초', C.rhythmTrackChart('quit', 2).previewStartSec, 39);
    eq('미리듣기: 기본 비트 차트 0초', C.rhythmTrackChart('basic', 2).previewStartSec, 0);
    eq('미리듣기: 차트에 정한 값이 우선', C.rhythmPreviewStartSec({ track: 'kpop', previewStartSec: 12 }), 12);
    /* 내 노래(불러온 곡) — 시작 지점 + 곡 길이의 1/3(최대 20초) */
    eq('미리듣기: 내 노래 30초 · 시작 3초 → 13초',
      C.rhythmPreviewStartSec({ track: 'custom', startMs: 3000, durationMs: 30000 }), 13);
    eq('미리듣기: 내 노래 90초 · 시작 3초 → 23초(최대 20초)',
      C.rhythmPreviewStartSec({ track: 'custom', startMs: 3000, durationMs: 90000 }), 23);
    eq('미리듣기: 내 노래 시작점 없으면 곡 길이 1/3(10초)',
      C.rhythmPreviewStartSec({ track: 'custom', durationMs: 30000 }), 10);
    eq('미리듣기: 난이도별 차트에도 시작점이 따라감',
      C.rhythmChartForDifficulty({ track: 'custom', startMs: 0, durationMs: 30000, notes: [1000, 2000] }, 3).previewStartSec, 10);
    ok('미리듣기: 시작점은 늘 0 이상', C.rhythmPreviewStartSec({ track: 'custom', startMs: -5000, durationMs: 30000 }) >= 0);
  })();
  /* ---------------- 💼 퇴사할게요 (v87) — 초급 46 · 중간 78 · 어려움 99 (완급·콤보) ---------------- */
  (function () {
    var t = C.rhythmTrack('quit');
    eq('퇴사할게요: BPM 120', t.bpm, 120);
    eq('퇴사할게요: 곡 길이 1분 18초', t.durationMs, 78000);
    eq('퇴사할게요: 음원 경로', t.audio, 'audio/quit-78s.mp3');
    eq('퇴사할게요: 곡 이름', t.label, '💼 퇴사할게요');
    var e = C.rhythmTrackChart('quit', 1), n = C.rhythmTrackChart('quit', 2), h = C.rhythmTrackChart('quit', 3);
    eq('퇴사할게요: 초급 46개', e.notes.length, 46);
    eq('퇴사할게요: 중간 78개', n.notes.length, 78);
    eq('퇴사할게요: 어려움 99개', h.notes.length, 99);
    eq('퇴사할게요: 첫 노트 8.29초(인트로 뒤)', e.notes[0], 8290);
    eq('퇴사할게요: 마지막 노트 74.29초', h.notes[h.notes.length - 1], 74292);
    ok('퇴사할게요: 초급 46개를 중간이 모두 품음', e.notes.every(function (x) { return n.notes.indexOf(x) >= 0; }),
      '중간에 없는 초급 노트 ' + e.notes.filter(function (x) { return n.notes.indexOf(x) < 0; }).join(','));
    ok('퇴사할게요: 중간 78개를 어려움이 모두 품음', n.notes.every(function (x) { return h.notes.indexOf(x) >= 0; }),
      '어려움에 없는 중간 노트 ' + n.notes.filter(function (x) { return h.notes.indexOf(x) < 0; }).join(','));
    ok('퇴사할게요: 모든 노트가 곡(78초) 안', h.notes.every(function (x) { return x > 0 && x < 78000; }));
    /* v87 → v91: 후렴 2연타는 120 BPM 8분음표(250ms) 자리 — 반동 걸러내기(230ms)보다 20ms 넉넉해 살아남습니다 */
    ok('퇴사할게요: 어려움도 최소 간격 240ms 이상(반동 230ms 보다 넉넉)', h.notes.every(function (x, i) {
      return i === 0 || x - h.notes[i - 1] >= 240;
    }), String(Math.min.apply(null, h.notes.map(function (x, i) { return i ? x - h.notes[i - 1] : 9999; }))));
    var hGaps = h.notes.map(function (x, i) { return i ? x - h.notes[i - 1] : 0; }).slice(1);
    eq('퇴사할게요: 어려움 2연타 콤보 9곳(간격 300ms 미만)', hGaps.filter(function (g) { return g < 300; }).length, 9);
    eq('퇴사할게요: 어려움 1~2초 쉬어가는 구간 13곳', hGaps.filter(function (g) { return g >= 1000; }).length, 13);
    var hRun = 0, hMaxRun = 0;
    hGaps.forEach(function (g) { if (g < 1000) { hRun++; if (hRun > hMaxRun) hMaxRun = hRun; } else { hRun = 0; } });
    ok('퇴사할게요: 어려움은 24박 넘게 쉬지 않고 이어지지 않음(쉼표 13곳)', hMaxRun + 1 <= 24, String(hMaxRun + 1));
    var pairRows = C.judgeRhythm([41285, 41538], [41290, 41540], 0,
      { perfectMs: C.rhythmPerfectMs(3), goodMs: C.rhythmGoodMs(3), now: 60000 });
    ok('퇴사할게요: 후렴 2연타(253ms)는 두 번 모두 판정', pairRows.length === 2 &&
      pairRows[0].grade !== 'miss' && pairRows[1].grade !== 'miss',
      JSON.stringify(pairRows.map(function (r) { return r.grade; })));
    eq('퇴사할게요: 230ms 반동 거르기에서도 2연타(253ms) 두 번 살아남음',
      C.debounceHitTimes([41290, 41540], C.RHYTHM_REBOUND_MS).length, 2);
    var nGaps = n.notes.map(function (x, i) { return i ? x - n.notes[i - 1] : 0; }).slice(1);
    eq('퇴사할게요: 중간 1~2초 숨돌릴 틈 17곳', nGaps.filter(function (g) { return g >= 1000; }).length, 17);
    ok('퇴사할게요: 중간도 2연타 있음(간격 520ms 미만 10곳 이상)',
      nGaps.filter(function (g) { return g < 520; }).length >= 10,
      String(nGaps.filter(function (g) { return g < 520; }).length));
    eq('퇴사할게요: 초급 별점 ★1', e.starInfo.stars, 1);
    eq('퇴사할게요: 중간 별점 ★2', n.starInfo.stars, 2);
    eq('퇴사할게요: 어려움 별점 ★3', h.starInfo.stars, 3);
    ok('퇴사할게요: 난이도가 올라가면 별점도 오름', e.starInfo.stars < n.starInfo.stars && n.starInfo.stars < h.starInfo.stars,
      [e.starInfo.stars, n.starInfo.stars, h.starInfo.stars].join(' < '));
    eq('퇴사할게요: 차트 제목', e.title, '💼 퇴사할게요 (SOYEON) · 1분 18초');
    eq('퇴사할게요: 모르는 곡 id 로 바꾸지 않음', C.sanitizeRhythmTrack('quit'), 'quit');
  })();
  /* ---------------- 🆕 v88 — 새 6곡 (👋 안녕 · 🐰 Hype Boy · 🎻 베토벤 바이러스 · 💚 NEON · 💎 아주 NICE · 🔥 REDRED) ---------------- */
  (function () {
    var NAMES = ['안녕', 'Hype Boy', '베토벤 바이러스', 'NEON', '아주 NICE', 'REDRED'];
    var IDS = ['hello', 'hypeboy', 'beethoven', 'neon', 'ajunice', 'redred'];
    var LABELS = ['👋 안녕', '🐰 Hype Boy', '🎻 베토벤 바이러스', '💚 NEON', '💎 아주 NICE', '🔥 REDRED'];
    var BPMS = [92, 100, 154, 87, 123, 120];
    var DURS = [109000, 90000, 80000, 67000, 55000, 72000];
    var AUDIO = ['audio/hello-109s.mp3', 'audio/hypeboy-90s.mp3', 'audio/beethoven-80s.mp3', 'audio/neon-67s.mp3', 'audio/ajunice-55s.mp3', 'audio/redred-72s.mp3'];
    var PREVIEWS = [89, 67, 17, 50, 16, 37];
    var TITLES = ['👋 안녕 · 1분 49초', '🐰 Hype Boy · 1분 30초', '🎻 베토벤 바이러스 · 1분 20초', '💚 NEON · 1분 7초', '💎 아주 NICE · 55초', '🔥 REDRED · 1분 12초'];
    var COUNTS = [[75, 133, 171], [66, 110, 145], [64, 99, 131], [41, 73, 94], [45, 68, 82], [60, 89, 109]];
    var EASY = [4931, 5150, 4859, 5267, 5040, 5088];
    var LAST = [[106120, 106768, 106768], [87785, 87785, 88084], [77233, 77233, 77622], [64441, 65129, 65129], [52962, 52962, 52962], [69925, 69925, 69925]];
    var ids = C.rhythmTracks().map(function (t) { return t.id; });
    eq('새 6곡: 곡 목록 순서대로 모두 들어감', ids.slice(6, 12).join(','), IDS.join(','));
    ok('새 6곡: 곡 선택 화면은 12곡 이상 (기본·빠른·케이팝·체포·MHL·퇴사 + 새 6곡 + v90 4곡)', C.rhythmTracks().length >= 12, String(C.rhythmTracks().length));
    IDS.forEach(function (id, i) {
      var nm = NAMES[i] + ': ';
      var t = C.rhythmTrack(id);
      eq(nm + '곡 목록에 있음', t.id, id);
      eq(nm + '곡 이름', t.label, LABELS[i]);
      eq(nm + 'BPM ' + BPMS[i], t.bpm, BPMS[i]);
      eq(nm + '곡 길이', t.durationMs, DURS[i]);
      eq(nm + '음원 경로', t.audio, AUDIO[i]);
      eq(nm + '미리듣기 시작(초)', t.previewStartSec, PREVIEWS[i]);
      eq(nm + '표지 경로', C.rhythmCover(id), 'art/album-' + id + '.png');
      eq(nm + '모르는 곡 id 로 바꾸지 않음', C.sanitizeRhythmTrack(id), id);
      var e = C.rhythmTrackChart(id, 1), n = C.rhythmTrackChart(id, 2), h = C.rhythmTrackChart(id, 3);
      eq(nm + '초급 ' + COUNTS[i][0] + '개', e.notes.length, COUNTS[i][0]);
      eq(nm + '중간 ' + COUNTS[i][1] + '개', n.notes.length, COUNTS[i][1]);
      eq(nm + '어려움 ' + COUNTS[i][2] + '개', h.notes.length, COUNTS[i][2]);
      ok(nm + '세 난이도 모두 노트가 점점 늘어남', COUNTS[i][0] < COUNTS[i][1] && COUNTS[i][1] < COUNTS[i][2],
        COUNTS[i].join(' < '));
      eq(nm + '첫 노트(준비할 텀)', e.notes[0], EASY[i]);
      ok(nm + '첫 노트는 4초 뒤 (자세 잡을 시간)', e.notes[0] >= 4000, String(e.notes[0]));
      eq(nm + '초급 마지막 노트', e.notes[e.notes.length - 1], LAST[i][0]);
      eq(nm + '중간 마지막 노트', n.notes[n.notes.length - 1], LAST[i][1]);
      eq(nm + '어려움 마지막 노트', h.notes[h.notes.length - 1], LAST[i][2]);
      [e, n, h].forEach(function (ch, k) {
        var kr = ['초급', '중간', '어려움'][k];
        ok(nm + kr + ' 오름차순·중복 없음', ch.notes.every(function (v, j) { return j === 0 || v > ch.notes[j - 1]; }),
          kr + ' ' + ch.notes.length + '개');
        ok(nm + kr + ' 모든 노트가 곡 안 (마지막 0.4초 전까지)', ch.notes[ch.notes.length - 1] <= DURS[i] - 400,
          String(ch.notes[ch.notes.length - 1]) + ' / ' + DURS[i]);
        var g = [];
        for (var q = 1; q < ch.notes.length; q++) g.push(ch.notes[q] - ch.notes[q - 1]);
        ok(nm + kr + ' 최소 간격 240ms 이상 (반동 230ms 보다 넉넉)', Math.min.apply(null, g) >= 240,
          String(Math.min.apply(null, g)));
        ok(nm + kr + ' 간격이 4초를 넘지 않음 (계속 이어짐)', Math.max.apply(null, g) < 4000, String(Math.max.apply(null, g)));
      });
      eq(nm + '차트 제목', e.title, TITLES[i]);
      eq(nm + '차트 곡 길이', e.durationMs, DURS[i]);
      eq(nm + '차트 미리듣기 시작', e.previewStartSec, PREVIEWS[i]);
      ok(nm + '미리듣기 시작이 곡 안 (하이라이트 15초가 곡을 넘지 않음)',
        PREVIEWS[i] * 1000 + 15000 <= DURS[i] + 5000, PREVIEWS[i] + ' / ' + DURS[i] / 1000);
      ok(nm + '별점 1~5 안', [e, n, h].every(function (ch) { return ch.starInfo.stars >= 1 && ch.starInfo.stars <= 5; }),
        [e.starInfo.stars, n.starInfo.stars, h.starInfo.stars].join(','));
      ok(nm + '난이도가 올라가면 별점도 오름', e.starInfo.stars <= n.starInfo.stars && n.starInfo.stars <= h.starInfo.stars,
        [e.starInfo.stars, n.starInfo.stars, h.starInfo.stars].join(' <= '));
      ok(nm + '노트가 빽빽할수록 별점이 높음 (초급 < 어려움)', e.starInfo.nps < h.starInfo.nps,
        e.starInfo.nps + ' < ' + h.starInfo.nps);
    });
    /* 난이도를 오가도 노트가 솎아지거나 늘지 않음 (직접 만든 차트는 그대로) */
    IDS.forEach(function (id, i) {
      var nm = NAMES[i] + ': ';
      eq(nm + '어려움 → 초급 다시 계산해도 ' + COUNTS[i][0], C.rhythmChartForDifficulty(C.rhythmTrackChart(id, 3), 1).notes.length, COUNTS[i][0]);
      eq(nm + '초급 → 어려움 다시 계산해도 ' + COUNTS[i][2], C.rhythmChartForDifficulty(C.rhythmTrackChart(id, 1), 3).notes.length, COUNTS[i][2]);
    });
  })();
  /* ---------------- 🎻 v89 — 베토벤 바이러스 완급 개편 차트 + 2줄 양발 혼합 패턴 ---------------- */
  (function () {
    var e = C.rhythmTrackChart('beethoven', 1), n = C.rhythmTrackChart('beethoven', 2), h = C.rhythmTrackChart('beethoven', 3);
    eq('베토벤 v89: 초급 64개', e.notes.length, 64);
    eq('베토벤 v89: 중간 99개', n.notes.length, 99);
    eq('베토벤 v89: 어려움 131개', h.notes.length, 131);
    eq('베토벤 v89: 곡 정보의 기본 차트도 99개(중간)', C.rhythmTrack('beethoven').notes.length, 99);
    eq('베토벤 v89: 첫 노트 4.86초로 셋 다 같음', [e.notes[0], n.notes[0], h.notes[0]], [4859, 4859, 4859]);
    eq('베토벤 v89: 마지막 노트 초급·중간 77.23초', [e.notes[e.notes.length - 1], n.notes[n.notes.length - 1]], [77233, 77233]);
    eq('베토벤 v89: 마지막 노트 어려움 77.62초', h.notes[h.notes.length - 1], 77622);
    function gaps(ch) {
      var g = [];
      for (var i = 1; i < ch.notes.length; i++) g.push(ch.notes[i] - ch.notes[i - 1]);
      return g;
    }
    var ge = gaps(e), gn = gaps(n), gh = gaps(h);
    eq('베토벤 v89: 초급 가장 짧은 간격 778ms', Math.min.apply(null, ge), 778);
    eq('베토벤 v89: 중간 가장 짧은 간격 389ms', Math.min.apply(null, gn), 389);
    eq('베토벤 v89: 어려움 가장 짧은 간격 389ms', Math.min.apply(null, gh), 389);
    ok('베토벤 v89: 모든 간격이 센서 반동(230ms)과 같거나 넉넉', [ge, gn, gh].every(function (g) {
      return Math.min.apply(null, g) >= 240;
    }), [Math.min.apply(null, ge), Math.min.apply(null, gn), Math.min.apply(null, gh)].join(','));
    eq('베토벤 v89: 중간 가장 긴 쉼표 3.11초(브레이크다운)', Math.max.apply(null, gn), 3112);
    eq('베토벤 v89: 어려움 가장 긴 쉼표 1.95초', Math.max.apply(null, gh), 1945);
    ok('베토벤 v89: 기계적 0.78초 반복이 아님 (초급에 778ms 간격만 있는 게 아님)',
      ge.indexOf(1556) >= 0 && ge.indexOf(1557) >= 0 && ge.indexOf(778) >= 0, ge.join(','));
    ok('베토벤 v89: 중간에 2연타 콤보(389ms) 30개 이상', gn.filter(function (v) { return v === 389 || v === 390; }).length >= 30,
      String(gn.filter(function (v) { return v === 389 || v === 390; }).length));
    ok('베토벤 v89: 어려움에 2연타 콤보(389ms) 70개 이상', gh.filter(function (v) { return v === 389 || v === 390; }).length >= 70,
      String(gh.filter(function (v) { return v === 389 || v === 390; }).length));
    ok('베토벤 v89: 세 난이도 모두 오름차순·중복 없음', [e, n, h].every(function (ch) {
      return ch.notes.every(function (v, i) { return i === 0 || v > ch.notes[i - 1]; });
    }));
    ok('베토벤 v89: 모든 노트가 곡(80초) 안', [e, n, h].every(function (ch) {
      return ch.notes[ch.notes.length - 1] <= 80000 - 400;
    }));
    eq('베토벤 v89: 난이도를 바꿔도 64·99·131 그대로',
      [C.rhythmChartForDifficulty(C.rhythmTrackChart('beethoven', 3), 1).notes.length,
       C.rhythmChartForDifficulty(C.rhythmTrackChart('beethoven', 1), 2).notes.length,
       C.rhythmChartForDifficulty(C.rhythmTrackChart('beethoven', 1), 3).notes.length], [64, 99, 131]);
  })();
  /* ---------------- 🆕 v90 — 신곡 4곡 (🥂 APT. · 💫 Supernova · 🖤 BAD · 🥤 SODA POP) ---------------- */
  (function () {
    var NAMES = ['APT.', 'Supernova', 'BAD', 'SODA POP'];
    var IDS = ['apt', 'supernova', 'bad', 'sodapop'];
    var LABELS = ['🥂 APT.', '💫 Supernova', '🖤 BAD', '🥤 SODA POP'];
    var BPMS = [149, 120, 123, 126];
    var DURS = [57000, 56000, 54000, 39000];
    var AUDIO = ['audio/apt-57s.mp3', 'audio/supernova-56s.mp3', 'audio/bad-54s.mp3', 'audio/sodapop-39s.mp3'];
    var PREVIEWS = [28, 40, 23, 16];
    var TITLES = ['🥂 APT. (로제 & 브루노 마스) · 57초', '💫 Supernova (에스파) · 56초',
      '🖤 BAD (ATEEZ) · 54초', '🥤 SODA POP (사자보이즈) · 39초'];
    var COUNTS = [[61, 91, 123], [49, 97, 124], [34, 76, 99], [34, 67, 78]];
    var EASY = [5192, 5480, 6109, 5050];
    var LAST = [[55089, 55089, 55089], [53441, 53952, 54207], [51908, 51908, 51908], [36455, 36931, 36931]];
    var MINGAP = [[775, 394, 383], [952, 452, 185], [906, 418, 185], [929, 453, 186]];
    var ids = C.rhythmTracks().map(function (t) { return t.id; });
    eq('v90 4곡: 곡 목록 맨 뒤에 요청 순서대로 들어감', ids.slice(-4).join(','), IDS.join(','));
    ok('v90 4곡: 곡 선택 화면 16곡 (기본·빠른 + 실제 음원 14)', C.rhythmTracks().length === 16, String(C.rhythmTracks().length));
    IDS.forEach(function (id, i) {
      var nm = NAMES[i] + ': ';
      var t = C.rhythmTrack(id);
      eq(nm + '곡 목록에 있음', t.id, id);
      eq(nm + '곡 이름', t.label, LABELS[i]);
      eq(nm + 'BPM ' + BPMS[i], t.bpm, BPMS[i]);
      eq(nm + '곡 길이', t.durationMs, DURS[i]);
      eq(nm + '음원 경로', t.audio, AUDIO[i]);
      eq(nm + '미리듣기 시작(초)', t.previewStartSec, PREVIEWS[i]);
      eq(nm + '표지 경로', C.rhythmCover(id), 'art/album-' + id + '.png');
      eq(nm + '모르는 곡 id 로 바꾸지 않음', C.sanitizeRhythmTrack(id), id);
      var e = C.rhythmTrackChart(id, 1), n = C.rhythmTrackChart(id, 2), h = C.rhythmTrackChart(id, 3);
      eq(nm + '초급 ' + COUNTS[i][0] + '개', e.notes.length, COUNTS[i][0]);
      eq(nm + '중간 ' + COUNTS[i][1] + '개', n.notes.length, COUNTS[i][1]);
      eq(nm + '어려움 ' + COUNTS[i][2] + '개', h.notes.length, COUNTS[i][2]);
      ok(nm + '세 난이도 모두 노트가 점점 늘어남', COUNTS[i][0] < COUNTS[i][1] && COUNTS[i][1] < COUNTS[i][2],
        COUNTS[i].join(' < '));
      eq(nm + '첫 노트(준비할 텀)', e.notes[0], EASY[i]);
      ok(nm + '첫 노트는 4.5초 뒤 (자세 잡을 시간)', e.notes[0] >= 4500, String(e.notes[0]));
      eq(nm + '초급 마지막 노트', e.notes[e.notes.length - 1], LAST[i][0]);
      eq(nm + '중간 마지막 노트', n.notes[n.notes.length - 1], LAST[i][1]);
      eq(nm + '어려움 마지막 노트', h.notes[h.notes.length - 1], LAST[i][2]);
      [e, n, h].forEach(function (ch, k) {
        var kr = ['초급', '중간', '어려움'][k];
        ok(nm + kr + ' 오름차순·중복 없음', ch.notes.every(function (v, j) { return j === 0 || v > ch.notes[j - 1]; }),
          kr + ' ' + ch.notes.length + '개');
        ok(nm + kr + ' 모든 노트가 곡 안 (마지막 0.4초 전까지)', ch.notes[ch.notes.length - 1] <= DURS[i] - 400,
          String(ch.notes[ch.notes.length - 1]) + ' / ' + DURS[i]);
        var g = [];
        for (var q = 1; q < ch.notes.length; q++) g.push(ch.notes[q] - ch.notes[q - 1]);
        ok(nm + kr + ' 최소 간격 ' + MINGAP[i][k] + 'ms (v91 반동 230ms — 더 짧은 185~186ms 붙은 노트는 두 번 차면 각각 들어감)', Math.min.apply(null, g) === MINGAP[i][k],
          String(Math.min.apply(null, g)));
        ok(nm + kr + ' 간격이 2초를 넘지 않음 (계속 이어짐)', Math.max.apply(null, g) < 2000, String(Math.max.apply(null, g)));
      });
      eq(nm + '차트 제목', e.title, TITLES[i]);
      eq(nm + '차트 곡 길이', e.durationMs, DURS[i]);
      eq(nm + '차트 미리듣기 시작', e.previewStartSec, PREVIEWS[i]);
      ok(nm + '미리듣기 시작이 곡 안 (하이라이트 15초가 곡을 넘지 않음)',
        PREVIEWS[i] * 1000 + 15000 <= DURS[i] + 5000, PREVIEWS[i] + ' / ' + DURS[i] / 1000);
      ok(nm + '별점 1~5 안', [e, n, h].every(function (ch) { return ch.starInfo.stars >= 1 && ch.starInfo.stars <= 5; }),
        [e.starInfo.stars, n.starInfo.stars, h.starInfo.stars].join(','));
      ok(nm + '난이도가 올라가면 별점도 오름', e.starInfo.stars <= n.starInfo.stars && n.starInfo.stars <= h.starInfo.stars,
        [e.starInfo.stars, n.starInfo.stars, h.starInfo.stars].join(' <= '));
      ok(nm + '노트가 빽빽할수록 별점이 높음 (초급 < 어려움)', e.starInfo.nps < h.starInfo.nps,
        e.starInfo.nps + ' < ' + h.starInfo.nps);
    });
    /* 난이도를 오가도 노트가 솎아지거나 늘지 않음 (직접 만든 차트는 그대로) */
    IDS.forEach(function (id, i) {
      var nm = NAMES[i] + ': ';
      eq(nm + '어려움 → 초급 다시 계산해도 ' + COUNTS[i][0], C.rhythmChartForDifficulty(C.rhythmTrackChart(id, 3), 1).notes.length, COUNTS[i][0]);
      eq(nm + '초급 → 어려움 다시 계산해도 ' + COUNTS[i][2], C.rhythmChartForDifficulty(C.rhythmTrackChart(id, 1), 3).notes.length, COUNTS[i][2]);
      eq(nm + '중간 → 초급 다시 계산해도 ' + COUNTS[i][0], C.rhythmChartForDifficulty(C.rhythmTrackChart(id, 2), 1).notes.length, COUNTS[i][0]);
    });
  })();
  (function () {
    var r = C.rhythmSyncFromSamples([60, 70, 40, 80]);
    eq('싱크 테스트: 4회 +60/+70/+40/+80 → 가운데 65 → +70', r.sync, 70);
    eq('싱크 테스트: 가운데값 65', r.median, 65);
    eq('싱크 테스트: 쓴 값 4개', r.used, 4);
    eq('싱크 테스트: 빈 회차는 버림', C.rhythmSyncFromSamples([60, null, undefined, 70]).used, 2);
    eq('싱크 테스트: 한 박자 어긋난 값(-500)은 버림', C.rhythmSyncFromSamples([60, -500, 70, 50]).used, 3);
    eq('싱크 테스트: 버린 뒤 가운데값 +60', C.rhythmSyncFromSamples([60, -500, 70, 50]).sync, 60);
    eq('싱크 테스트: 10ms 단위 반올림 (64 → 60)', C.rhythmSyncFromSamples([64, 64, 64, 64]).sync, 60);
    eq('싱크 테스트: 10ms 단위 반올림 (65 → 70)', C.rhythmSyncFromSamples([65, 65]).sync, 70);
    eq('싱크 테스트: +300 위는 +300', C.rhythmSyncFromSamples([380, 400]).sync, 300);
    eq('싱크 테스트: -300 아래는 -300', C.rhythmSyncFromSamples([-380, -400]).sync, -300);
    eq('싱크 테스트: 모두 버리면 0', C.rhythmSyncFromSamples([null, -900, 900]).sync, 0);
    eq('싱크 테스트: 값 없으면 0', C.rhythmSyncFromSamples([]).sync, 0);
    eq('싱크 테스트: 음수 오차도 그대로', C.rhythmSyncFromSamples([-120, -130, -110, -125]).sync, -120);
  })();

  /* ---------------- 🎚 난이도(쉬움·중간·어려움) · ★ 별점 · 🫧 노트 솎기 (v69) ---------------- */
  (function () {
    eq('난이도: 쉬움 표기', C.rhythmLanesLabel(1), '쉬움');
    eq('난이도: 중간 표기', C.rhythmLanesLabel(2), '중간');
    eq('난이도: 어려움 표기', C.rhythmLanesLabel(3), '어려움');
    eq('난이도: 화면은 늘 2줄', C.rhythmVisualLanes(), 2);
    /* 🔁 v76 — 떨어지는 속도는 세 난이도 모두 2.0초 ("속도는 그대로 두고 개수만 많이 하는 거지") */
    eq('난이도: 쉬움 낙하 2000ms', C.rhythmApproachMs(1), 2000);
    eq('난이도: 중간 낙하 2000ms', C.rhythmApproachMs(2), 2000);
    eq('난이도: 어려움 낙하 2000ms', C.rhythmApproachMs(3), 2000);
    eq('난이도: 세 난이도 낙하 속도가 모두 같음',
      [C.rhythmApproachMs(1), C.rhythmApproachMs(2), C.rhythmApproachMs(3)], [2000, 2000, 2000]);
    eq('난이도: 어려움 표기 부제도 고속 표현 없음', C.rhythmDiff(3).sub, '도전');
    eq('난이도: 난이도별 설정의 approachMs 도 모두 2000',
      [C.rhythmDiff(1).approachMs, C.rhythmDiff(2).approachMs, C.rhythmDiff(3).approachMs], [2000, 2000, 2000]);
    eq('난이도: 쉬움 판정 ±140/±220', [C.rhythmPerfectMs(1), C.rhythmGoodMs(1)], [140, 220]);
    eq('난이도: 중간 판정 ±110/±180', [C.rhythmPerfectMs(2), C.rhythmGoodMs(2)], [110, 180]);
    eq('난이도: 어려움 판정 ±90/±140', [C.rhythmPerfectMs(3), C.rhythmGoodMs(3)], [90, 140]);
    eq('난이도: 세 난이도 판정 폭이 예전보다 좁아짐(v92)',
      [C.rhythmGoodMs(1) < 380, C.rhythmGoodMs(2) < 320, C.rhythmGoodMs(3) < 250], [true, true, true]);
    /* 같은 +150ms 차이도 난이도마다 판정이 달라집니다 */
    var songStart = 100000;
    function gradeAt(lanes, delta) {
      var rows = C.judgeRhythm([1000], [{ t: songStart + 1000 + delta }], songStart, {
        now: 5000, perfectMs: C.rhythmPerfectMs(lanes), goodMs: C.rhythmGoodMs(lanes)
      });
      return rows[0].grade;
    }
    eq('판정 폭: 쉬움 +150ms → GOOD', gradeAt(1, 150), 'good');
    eq('판정 폭: 중간 +150ms → GOOD', gradeAt(2, 150), 'good');
    eq('판정 폭: 어려움 +150ms → MISS', gradeAt(3, 150), 'miss');
    eq('판정 폭: 쉬움 +100ms → PERFECT', gradeAt(1, 100), 'perfect');
    eq('판정 폭: 중간 +100ms → PERFECT', gradeAt(2, 100), 'perfect');
    eq('판정 폭: 어려움 +100ms → GOOD', gradeAt(3, 100), 'good');
    eq('판정 폭: 쉬움 +230ms → MISS', gradeAt(1, 230), 'miss');
    eq('판정 폭: 중간 +200ms → MISS', gradeAt(2, 200), 'miss');
    eq('판정 폭: 어려움 +141ms → MISS', gradeAt(3, 141), 'miss');
    eq('판정 폭: 어려움 -141ms → MISS(빠른 쪽도 똑같이)', gradeAt(3, -141), 'miss');
    eq('판정 폭: 중간 -200ms → MISS', gradeAt(2, -200), 'miss');
    eq('난이도 설정: 모르는 값은 중간', C.rhythmDiff(9).lanes, 2);
    eq('난이도 설정: 쉬움 열쇠', C.rhythmDiffKey(1), 'easy');
    /* v74 — 첫 노트는 오른발(오른쪽 줄) / v89 — 2줄은 16박자 혼합 무늬(번갈기·2연타·3연타) */
    var P2 = [1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1, 0, 0, 0, 1, 0];
    eq('줄 배치: 1번 노트는 오른쪽 줄(1)', C.rhythmLaneAt(0, 2), 1);
    eq('줄 배치: 2번 노트는 왼쪽 줄(0)', C.rhythmLaneAt(1, 2), 0);
    eq('줄 배치: 2줄 무늬 16박자 그대로',
      [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15].map(function (i) { return C.rhythmLaneAt(i, 2); }),
      P2);
    eq('줄 배치: 16박자 무늬가 한 바퀴 돌면 처음으로',
      [16, 17, 18, 19].map(function (i) { return C.rhythmLaneAt(i, 2); }), [1, 0, 1, 1]);
    eq('줄 배치: 20번 노트도 다시 오른쪽(주기 16)', C.rhythmLaneAt(20, 2), C.rhythmLaneAt(4, 2));
    eq('줄 배치: 32번째 노트는 1번 노트와 같은 줄', C.rhythmLaneAt(32, 2), C.rhythmLaneAt(0, 2));
    eq('줄 배치: 2연타 오른·오른(오→오)',
      [C.rhythmLaneAt(2, 2), C.rhythmLaneAt(3, 2)], [1, 1]);
    eq('줄 배치: 2연타 왼·왼(왼→왼)',
      [C.rhythmLaneAt(4, 2), C.rhythmLaneAt(5, 2)], [0, 0]);
    eq('줄 배치: 3연타 오른·오른·오른',
      [C.rhythmLaneAt(8, 2), C.rhythmLaneAt(9, 2), C.rhythmLaneAt(10, 2)], [1, 1, 1]);
    eq('줄 배치: 3연타 왼·왼·왼',
      [C.rhythmLaneAt(11, 2), C.rhythmLaneAt(12, 2), C.rhythmLaneAt(13, 2)], [0, 0, 0]);
    /* 실제로 화면에 그려질 줄들을 이어 붙여 같은 발 연속 구간을 세어 봅니다 */
    var runs = [];
    var drawn = [];
    for (var q = 0; q < 16; q++) drawn.push(C.rhythmLaneAt(q, 2));
    for (var r = 0; r < drawn.length;) {
      var j = r;
      while (j + 1 < drawn.length && drawn[j + 1] === drawn[r]) j++;
      runs.push(drawn[r] + 'x' + (j - r + 1));
      r = j + 1;
    }
    ok('줄 배치: 화면 줄에 오른·오른(1x2) 구간이 있음', runs.indexOf('1x2') >= 0, runs.join(','));
    ok('줄 배치: 화면 줄에 왼·왼(0x2) 구간이 있음', runs.indexOf('0x2') >= 0, runs.join(','));
    ok('줄 배치: 화면 줄에 오른·오른·오른(1x3) 구간이 있음', runs.indexOf('1x3') >= 0, runs.join(','));
    ok('줄 배치: 화면 줄에 왼·왼·왼(0x3) 구간이 있음', runs.indexOf('0x3') >= 0, runs.join(','));
    var kept = drawn.map(function (v) { return v === 0 || v === 1; });
    ok('줄 배치: 2줄에서는 0(왼)·1(오른)만 나옴', kept.every(Boolean), drawn.join(','));
    eq('줄 배치: 오른쪽 줄 중심 75% · 왼쪽 줄 중심 25%',
      [C.rhythmLaneCenter(1, 2), C.rhythmLaneCenter(0, 2)], [75, 25]);
    eq('줄 배치: 노트 폭 38% 이면 left 56% · 6%',
      [C.rhythmLaneCenter(1, 2) - C.rhythmNoteWidth(2) / 2,
       C.rhythmLaneCenter(0, 2) - C.rhythmNoteWidth(2) / 2], [56, 6]);
    eq('줄 배치: 무늬는 복사해서 바꿔도 원본이 안 바뀜',
      (function () { var a = C.rhythmLanePattern(2); a[0] = 9; return C.rhythmLaneAt(0, 2); })(), 1);
  })();
  (function () {
    var all = C.rhythmTrackChart('basic').notes;
    var easy = C.rhythmTrackChart('basic', 1);
    var normal = C.rhythmTrackChart('basic', 2);
    var hard = C.rhythmTrackChart('basic', 3);
    ok('쉬움: 노트를 솎아 냄(중간보다 적음)', easy.notes.length < normal.notes.length,
      easy.notes.length + ' vs ' + normal.notes.length);
    var ratio = easy.notes.length / normal.notes.length;
    ok('쉬움: 노트 50~68%', ratio >= 0.5 && ratio <= 0.68, String(ratio.toFixed(3)));
    eq('중간: 전체 노트 그대로', normal.notes.length, all.length);
    eq('어려움: 전체 노트 그대로', hard.notes.length, all.length);
    ok('쉬움: 오름차순', easy.notes.every(function (v, i) { return i === 0 || v > easy.notes[i - 1]; }));
    ok('쉬움: 남은 노트 간격 120ms 이상', easy.notes.every(function (v, i) { return i === 0 || v - easy.notes[i - 1] >= 120; }));
    ok('쉬움: 첫 박·마지막 박은 살아 있음', easy.notes[0] === normal.notes[0] &&
      easy.notes[easy.notes.length - 1] === normal.notes[normal.notes.length - 1]);
    var beat = 60000 / normal.bpm;
    var onBeat = easy.notes.filter(function (t) { return Math.abs(t - Math.round(t / beat) * beat) <= beat * 0.25; }).length;
    ok('쉬움: 남은 노트의 90% 이상이 박 위', onBeat / easy.notes.length >= 0.9, onBeat + '/' + easy.notes.length);
    ok('쉬움: 같은 곡이면 늘 같은 노트', JSON.stringify(C.rhythmTrackChart('basic', 1).notes) === JSON.stringify(easy.notes));
    /* 같은 차트를 다시 난이도에 맞춰도 두 번 솎이지 않습니다 */
    eq('쉬움: 다시 만들어도 노트 그대로', C.rhythmChartForDifficulty(easy, 1).notes.length, easy.notes.length);
    eq('쉬움 차트 → 중간은 전체 노트로 복원', C.rhythmChartForDifficulty(easy, 2).notes.length, all.length);
    eq('쉬움 차트 → 어려움은 전체 노트로 복원', C.rhythmChartForDifficulty(easy, 3).notes.length, all.length);
    var fastN = C.rhythmTrackChart('fast').notes.length;
    var fastEasy = C.rhythmTrackChart('fast', 1).notes.length;
    ok('쉬움: 빠른 곡도 50~68%', fastEasy / fastN >= 0.5 && fastEasy / fastN <= 0.68, fastEasy + '/' + fastN);
    var kpopN = C.rhythmTrackChart('kpop', 2).notes.length;
    var kpopEasy = C.rhythmTrackChart('kpop', 1).notes.length;
    var kpopHard = C.rhythmTrackChart('kpop', 3).notes.length;
    ok('난이도별 차트: 케이팝 60초는 쉬움 < 중간 < 어려움', kpopEasy < kpopN && kpopN < kpopHard, [kpopEasy, kpopN, kpopHard].join(','));
    ok('난이도별 차트: 케이팝 60초는 솎지 않고 그대로', kpopEasy === 32 && kpopN === 63 && kpopHard === 105, [kpopEasy, kpopN, kpopHard].join(','));
    eq('차트 길이: 쉬움도 곡 길이 그대로', easy.durationMs, normal.durationMs);
  })();
  (function () {
    /* 난이도별 차트가 있는 곡은 그 차트를 그대로 씁니다 */
    var multi = {
      title: '멀티', track: 'custom', bpm: 120, durationMs: 10000,
      notes: [500, 1000, 1500, 2000],
      charts: {
        easy: [500, 2000],
        normal: [500, 1000, 1500, 2000],
        hard: [500, 750, 1000, 1250, 1500, 1750, 2000]
      }
    };
    var mEasy = C.rhythmChartForDifficulty(multi, 1);
    eq('멀티차트: 쉬움은 charts.easy 그대로', mEasy.notes, [500, 2000]);
    eq('멀티차트: 중간은 charts.normal 그대로', C.rhythmChartForDifficulty(multi, 2).notes, [500, 1000, 1500, 2000]);
    eq('멀티차트: 어려움은 charts.hard 그대로', C.rhythmChartForDifficulty(multi, 3).notes, [500, 750, 1000, 1250, 1500, 1750, 2000]);
    eq('멀티차트: 쉬움 → 어려움도 charts.hard', C.rhythmChartForDifficulty(mEasy, 3).notes.length, 7);
    eq('멀티차트: 객체형 차트의 길이·오프셋', (function () {
      var ch = C.rhythmChartForDifficulty({ bpm: 120, notes: [100, 900], charts: { easy: { notes: [100], durationMs: 8000, offsetMs: 40 } } }, 1);
      return [ch.notes, ch.durationMs, ch.offsetMs];
    })(), [[100], 8000, 40]);
    var nc = C.normalizeRhythmChart({ notes: [100, 200], charts: { easy: [100], hard: { notes: [100, 200, 300], stars: 5 } }, stars: 4 });
    ok('멀티차트: 불러온 JSON 의 charts 를 살림', !!(nc.charts && nc.charts.easy && nc.charts.hard), JSON.stringify(nc.charts));
    eq('멀티차트: charts 안의 수동 별점 유지', nc.charts.hard.stars, 5);
    eq('멀티차트: 차트 전체 수동 별점 유지', nc.stars, 4);
  })();
  /* ---------------- 🚓 체포하겠어 (v76 · v79 · v80) — 초급 54(사용자가 찍어 올린 .json 그대로) · 중급 80 · 어려움 112 ---------------- */
  (function () {
    var BEAT = 60000 / 145.98, PHASE = 42, BAR = BEAT * 4;
    /* v79: '체포하겠어_초급_다듬음.json' 의 notes 54개 — 타임라인을 옮기지 않고 한 값도 바꾸지 않음 */
    var EASY_SRC = [
      6276, 7094, 7917, 8740, 9563, 11614, 13308, 14846, 16493, 18164, 19849, 21421,
      23068, 24739, 26360, 28056, 29698, 31344, 32965, 34533, 36253, 37919, 39560, 41146,
      42823, 44474, 46115, 47781, 49418, 51014, 51887, 52726, 54406, 55229, 56079, 57659,
      59699, 60083, 61341, 61755, 62996, 64573, 66249, 66683, 67962, 68325, 69956, 71638,
      73244, 74885, 76531, 78187, 79829, 81465
    ];
    var tr = C.rhythmTracks().filter(function (t) { return t.id === 'arrest'; })[0];
    ok('체포하겠어: 곡 목록에 있음', !!tr, JSON.stringify(C.rhythmTracks().map(function (t) { return t.id; })) );
    eq('체포하겠어: 이름', tr && tr.label, '🚓 체포하겠어');
    eq('체포하겠어: 표지', tr && tr.cover, 'art/album-arrest.png');
    eq('체포하겠어: BPM 145.98', tr && tr.bpm, 145.98);
    eq('체포하겠어: 곡 길이 83.1초', tr && tr.durationMs, 83100);
    eq('체포하겠어: 오디오 경로', tr && tr.audio, 'audio/arrest-83s.mp3');
    var easy = C.rhythmTrackChart('arrest', 1);
    var normal = C.rhythmTrackChart('arrest', 2);
    var hard = C.rhythmTrackChart('arrest', 3);
    eq('체포하겠어: 쉬움 노트 54개', C.rhythmNoteCount(easy), 54);
    eq('체포하겠어: 중간 노트 80개', C.rhythmNoteCount(normal), 80);
    eq('체포하겠어: 어려움 노트 112개', C.rhythmNoteCount(hard), 112);
    ok('체포하겠어: 세 난이도 모두 솎지 않고 그 차트 그대로',
      easy.notes.length === 54 && normal.notes.length === 80 && hard.notes.length === 112);
    /* v80 — 중급은 초급 54개를 모두 품고 26개를 더, 어려움은 중급 80개를 모두 품고 32개를 더 */
    (function () {
      function setDiff(a, b) {
        var seen = {};
        var out = [];
        for (var i = 0; i < b.length; i++) seen[b[i]] = 1;
        for (var j = 0; j < a.length; j++) if (!seen[a[j]]) out.push(a[j]);
        return out;
      }
      var addN = setDiff(normal.notes, easy.notes);
      var addH = setDiff(hard.notes, normal.notes);
      eq('체포하겠어 v80: 중급 = 초급 54 + 26', addN.length, 26);
      eq('체포하겠어 v80: 어려움 = 중급 80 + 32', addH.length, 32);
      ok('체포하겠어 v80: 쉬움 노트가 중급에 한 개도 빠짐없이 들어 있음', addN.length + easy.notes.length === normal.notes.length,
        [easy.notes.length, addN.length, normal.notes.length].join('+'));
      ok('체포하겠어 v80: 중급 노트가 어려움에 한 개도 빠짐없이 들어 있음', addH.length + normal.notes.length === hard.notes.length,
        [normal.notes.length, addH.length, hard.notes.length].join('+'));
      /* 더한 노트는 실제 타격 위 — 8분음표 격자에서 65ms 안 */
      [['중급', addN], ['어려움', addH]].forEach(function (p) {
        ok('체포하겠어 v80: ' + p[0] + '에 더한 ' + p[1].length + '개가 모두 8분음표 격자 65ms 안',
          p[1].every(function (t) {
            var step = BEAT / 2;
            return Math.abs(t - (PHASE + Math.round((t - PHASE) / step) * step)) <= 65;
          }));
      });
    })();
    /* v79 — 쉬움은 사용자가 올린 .json 과 '한 값도' 다르지 않아야 합니다 */
    eq('체포하겠어: 쉬움 = 올린 .json 54개 그대로', JSON.stringify(easy.notes), JSON.stringify(EASY_SRC));
    eq('체포하겠어: 쉬움 첫 노트 6276ms', easy.notes[0], 6276);
    eq('체포하겠어: 쉬움 마지막 노트 81465ms', easy.notes[easy.notes.length - 1], 81465);
    /* [이름, 차트, 첫 노트(ms), 격자 검사에 넣을 '추가한 노트'인가] */
    [['쉬움', easy, 6276, false], ['중간', normal, 6276, false], ['어려움', hard, 6276, false]].forEach(function (p) {
      var n = p[1].notes, g = [];
      for (var i = 1; i < n.length; i++) g.push(n[i] - n[i - 1]);
      var minGap = Math.min.apply(null, g), maxGap = Math.max.apply(null, g);
      ok('체포하겠어 ' + p[0] + ': 오름차순·중복 없음', n.every(function (v, i) { return i === 0 || v > n[i - 1]; }));
      ok('체포하겠어 ' + p[0] + ': 첫 노트가 3.5초 이후(겨루기 자세 잡을 텀) — ' + n[0] + 'ms',
        n[0] >= 3500 && n[0] <= 6500, String(n[0]));
      ok('체포하겠어 ' + p[0] + ': 처음부터 나오지 않음(' + p[2] + 'ms)', n[0] === p[2], String(n[0]));
      ok('체포하겠어 ' + p[0] + ': 마지막 노트가 곡 길이 − 400ms 안 (' + n[n.length - 1] + 'ms)',
        n[n.length - 1] <= p[1].durationMs - 400, String(n[n.length - 1]));
      /* 작곡한 중급·어려움의 '추가한 노트'만 8분음표 격자에 붙어 있습니다 — 쉬움은 사용자가 직접 찍은 값 그대로입니다. */
      if (p[3]) {
        ok('체포하겠어 ' + p[0] + ': 노트마다 8분음표 격자 65ms 안(실제 타격 위)',
          n.every(function (t) {
            var step = BEAT / 2;
            return Math.abs(t - (PHASE + Math.round((t - PHASE) / step) * step)) <= 65;
          }));
      }
      ok('체포하겠어 ' + p[0] + ': 한 마디 반(2.6초)보다 짧은 간격', maxGap < BAR + 1200, String(Math.round(maxGap)));
      p[1]._minGap = minGap;
    });
    ok('체포하겠어: 초급 최소 간격 300ms 이상(사람이 차기 충분)', easy._minGap >= 300, String(easy._minGap));
    ok('체포하겠어: 중간·어려움 최소 간격 300ms 이상(사람이 차기 충분)', normal._minGap >= 300 && hard._minGap >= 300,
      [normal._minGap, hard._minGap].join(' / '));
    ok('체포하겠어: 어려움이 초급보다 촘촘함(초당 박자)',
      C.rhythmStarInfo(hard, 3).nps > C.rhythmStarInfo(easy, 1).nps * 1.8,
      [C.rhythmStarInfo(easy, 1).nps, C.rhythmStarInfo(hard, 3).nps].join(' vs '));
    /* 난이도를 올리면 노트가 늘고 별점도 오름차순 */
    var s1 = C.rhythmStarInfo(easy, 1).stars, s2 = C.rhythmStarInfo(normal, 2).stars, s3 = C.rhythmStarInfo(hard, 3).stars;
    ok('체포하겠어: 난이도별 별점 오름차순', s1 < s2 && s2 <= s3, [s1, s2, s3].join(','));
    eq('체포하겠어: 쉬움 → 어려움 다시 계산해도 112', C.rhythmChartForDifficulty(easy, 3).notes.length, 112);
    eq('체포하겠어: 어려움 → 쉬움도 54', C.rhythmChartForDifficulty(hard, 1).notes.length, 54);
  })();
  /* ---------------- 🔥 케이팝 60초 (v71) — 초급 32 · 중간 63 · 어려움 105 ---------------- */
  (function () {
    var tr = C.rhythmTracks().filter(function (t) { return t.id === 'kpop'; })[0];
    ok('케이팝 60초: 곡 목록에 있음', !!tr, JSON.stringify(C.rhythmTracks().map(function (t) { return t.id; })));
    eq('케이팝 60초: 이름', tr && tr.label, '🔥 케이팝 60초');
    eq('케이팝 60초: 표지', tr && tr.cover, 'art/album-kpop60.png');
    eq('케이팝 60초: BPM 135', tr && tr.bpm, 135);
    eq('케이팝 60초: 60.44초', tr && tr.durationMs, 60444);
    eq('케이팝 60초: 오디오 경로', tr && tr.audio, 'audio/kpop-max-60s.mp3');
    eq('케이팝 60초: 옛 43초 곡은 사라짐', C.rhythmTracks().filter(function (t) { return t.durationMs === 45000; }).length, 0);
    eq('케이팝 60초: 표지도 옛 43초 파일 아님', C.rhythmCover('kpop') === 'art/album-kpop43.png', false);
    var easy = C.rhythmTrackChart('kpop', 1);
    var normal = C.rhythmTrackChart('kpop', 2);
    var hard = C.rhythmTrackChart('kpop', 3);
    eq('케이팝 60초: 쉬움 32개', C.rhythmNoteCount(easy), 32);
    eq('케이팝 60초: 중간 63개', C.rhythmNoteCount(normal), 63);
    eq('케이팝 60초: 어려움 105개', C.rhythmNoteCount(hard), 105);
    [['쉬움', easy], ['중간', normal], ['어려움', hard]].forEach(function (p) {
      var n = p[1].notes;
      ok('케이팝 60초 ' + p[0] + ': 오름차순', n.every(function (v, i) { return i === 0 || v > n[i - 1]; }));
      ok('케이팝 60초 ' + p[0] + ': 60.44초 안(마지막 400ms 전)', n[0] >= 0 && n[n.length - 1] <= 60444 - 400, n[0] + '~' + n[n.length - 1]);
      ok('케이팝 60초 ' + p[0] + ': 곡 길이 60.44초', p[1].durationMs === 60444, String(p[1].durationMs));
      ok('케이팝 60초 ' + p[0] + ': 앨범·오디오 경로', p[1].audio === 'audio/kpop-max-60s.mp3', p[1].audio);
      ok('케이팝 60초 ' + p[0] + ': 노트 간격 200ms 이상(사람이 찰 수 있게)', n.every(function (v, i) { return i === 0 || v - n[i - 1] >= 200; }));
    });
    /* 135 BPM 8분음표 격자(1박 444.44ms · 16분 111.11ms)에 노트가 ±40ms 안으로 붙어 있음 */
    var step = 60000 / 135 / 4;
    ['쉬움', '중간', '어려움'].forEach(function (lab, i) {
      var n = C.rhythmTrackChart('kpop', i + 1).notes;
      var on = n.filter(function (t) { return Math.abs(t - Math.round(t / step) * step) <= 40; }).length;
      ok('케이팝 60초 ' + lab + ': 노트 95% 이상 135 BPM 격자 위', on / n.length >= 0.95, on + '/' + n.length);
    });
    /* 첫 노트는 곡이 시작되고 약 0.9초(3박) 뒤 — 바로 칠 준비가 되도록 */
    ok('케이팝 60초: 첫 노트는 0.8~1.0초', easy.notes[0] >= 800 && easy.notes[0] <= 1000, String(easy.notes[0]));
    /* 34마디(60.444초) 기준 마디마다 노트가 한 개 이상 — 중간 난이도 */
    var bars = 34, barMs = 60000 / 135 * 4, empty = 0;
    for (var b = 1; b < bars - 1; b++) {
      if (!normal.notes.some(function (t) { return t >= b * barMs && t < (b + 1) * barMs; })) empty++;
    }
    ok('케이팝 60초: 중간은 곡 중간에 빈 마디가 거의 없음(1개 이하)', empty <= 1, String(empty));
    var s1 = C.rhythmStarInfo(easy, 1).stars, s2 = C.rhythmStarInfo(normal, 2).stars, s3 = C.rhythmStarInfo(hard, 3).stars;
    ok('케이팝 60초: 난이도별 별점 오름차순', s1 < s2 && s2 < s3, [s1, s2, s3].join(','));
    eq('케이팝 60초: 쉬움 → 어려움 다시 계산해도 105', C.rhythmChartForDifficulty(easy, 3).notes.length, 105);
    eq('케이팝 60초: 중간 → 쉬움도 32', C.rhythmChartForDifficulty(normal, 1).notes.length, 32);
  })();
  /* ---------------- ❄️ Must Have Love (v82) — 초급 41(사용자가 찍은 차트) · 중간 68 · 어려움 98 ---------------- */
  (function () {
    var tr = C.rhythmTracks().filter(function (t) { return t.id === 'musthavelove'; })[0];
    ok('Must Have Love: 곡 목록에 있음', !!tr, JSON.stringify(C.rhythmTracks().map(function (t) { return t.id; })));
    eq('Must Have Love: 이름', tr && tr.label, '❄️ Must Have Love');
    eq('Must Have Love: 표지', tr && tr.cover, 'art/album-musthavelove.png');
    eq('Must Have Love: BPM 150', tr && tr.bpm, 150);
    eq('Must Have Love: 78초', tr && tr.durationMs, 78000);
    eq('Must Have Love: 오디오 경로', tr && tr.audio, 'audio/must-have-love-78s.mp3');
    var easy = C.rhythmTrackChart('musthavelove', 1);
    var normal = C.rhythmTrackChart('musthavelove', 2);
    var hard = C.rhythmTrackChart('musthavelove', 3);
    eq('Must Have Love: 쉬움 41개', C.rhythmNoteCount(easy), 41);
    eq('Must Have Love: 중간 68개', C.rhythmNoteCount(normal), 68);
    eq('Must Have Love: 어려움 98개', C.rhythmNoteCount(hard), 98);
    ok('Must Have Love: 세 난이도 모두 솔지 않고 그 차트 그대로',
      easy.notes.length === 41 && normal.notes.length === 68 && hard.notes.length === 98);
    /* 쉬움 ⊂ 중간 ⊂ 어려움 — 난이도를 올려도 쉬움에서 찍은 박자가 남습니다 */
    (function () {
      function diff(a, b) {
        var seen = {}, out = [];
        for (var i = 0; i < b.length; i++) seen[b[i]] = 1;
        for (var j = 0; j < a.length; j++) if (!seen[a[j]]) out.push(a[j]);
        return out;
      }
      var addN = diff(normal.notes, easy.notes);
      var addH = diff(hard.notes, normal.notes);
      eq('Must Have Love: 중간 = 쉬움 41 + 27', addN.length, 27);
      eq('Must Have Love: 어려움 = 중간 68 + 30', addH.length, 30);
      ok('Must Have Love: 쉬움 노트가 중간에 하나도 안 빠짐', addN.length + easy.notes.length === normal.notes.length,
        [easy.notes.length, addN.length, normal.notes.length].join('+'));
      ok('Must Have Love: 중간 노트가 어려움에 하나도 안 빠짐', addH.length + normal.notes.length === hard.notes.length,
        [normal.notes.length, addH.length, hard.notes.length].join('+'));
    })();
    [['쉬움', easy], ['중간', normal], ['어려움', hard]].forEach(function (p) {
      var n = p[1].notes, g = [];
      for (var i = 1; i < n.length; i++) g.push(n[i] - n[i - 1]);
      var minGap = Math.min.apply(null, g), maxGap = Math.max.apply(null, g);
      ok('Must Have Love ' + p[0] + ': 오름차순·중복 없음', n.every(function (v, i) { return i === 0 || v > n[i - 1]; }));
      ok('Must Have Love ' + p[0] + ': 첫 노트 6.55초(준비할 텀)', n[0] === 6550, String(n[0]));
      ok('Must Have Love ' + p[0] + ': 마지막 노트 75.5초 · 곡 78초 안', n[n.length - 1] === 75503 && n[n.length - 1] <= p[1].durationMs - 400, String(n[n.length - 1]));
      ok('Must Have Love ' + p[0] + ': 최소 간격 300ms 이상(반동 230ms 보다 넉넉)', minGap >= 300, String(minGap));
      ok('Must Have Love ' + p[0] + ': 노래가 비는 구간 외에는 간격이 3.4초 미만', maxGap < 3400, String(Math.round(maxGap)));
      ok('Must Have Love ' + p[0] + ': 곡 길이 78초', p[1].durationMs === 78000, String(p[1].durationMs));
      ok('Must Have Love ' + p[0] + ': 오디오 경로', p[1].audio === 'audio/must-have-love-78s.mp3', p[1].audio);
    });
    /* ★ 앨범 표지 별점 — 쉬움 ★1 · 중간 ★2 · 어려움 ★3 (한눈에 단계가 보이게) */
    var s1 = C.rhythmStarInfo(easy, 1).stars, s2 = C.rhythmStarInfo(normal, 2).stars, s3 = C.rhythmStarInfo(hard, 3).stars;
    eq('Must Have Love: 별점 쉬움 ★1', s1, 1);
    eq('Must Have Love: 별점 중간 ★2', s2, 2);
    eq('Must Have Love: 별점 어려움 ★3', s3, 3);
    eq('Must Have Love: 별점 글자', C.rhythmStarText(s3), '★★★☆☆');
    eq('Must Have Love: 쉬움 → 어려움 다시 계산해도 98', C.rhythmChartForDifficulty(easy, 3).notes.length, 98);
    eq('Must Have Love: 어려움 → 쉬움도 41', C.rhythmChartForDifficulty(hard, 1).notes.length, 41);
    eq('Must Have Love: 곡 고르기에서 고를 수 있음', C.sanitizeRhythmTrack('musthavelove'), 'musthavelove');
  })();
  (function () {
    var basic = C.rhythmTrackChart('basic');
    var s1 = C.rhythmStarInfo(C.rhythmTrackChart('basic', 1), 1).stars;
    var s2 = C.rhythmStarInfo(C.rhythmTrackChart('basic', 2), 2).stars;
    var s3 = C.rhythmStarInfo(C.rhythmTrackChart('basic', 3), 3).stars;
    ok('별점: 1~5 안', [s1, s2, s3].every(function (n) { return n >= 1 && n <= 5; }), [s1, s2, s3].join(','));
    ok('별점: 쉬움 < 중간 <= 어려움', s1 < s2 && s2 <= s3, [s1, s2, s3].join(','));
    ['basic', 'fast', 'kpop'].forEach(function (id) {
      var a = C.rhythmStarInfo(C.rhythmTrackChart(id, 1), 1).stars;
      var b = C.rhythmStarInfo(C.rhythmTrackChart(id, 2), 2).stars;
      var c = C.rhythmStarInfo(C.rhythmTrackChart(id, 3), 3).stars;
      ok('별점: ' + id + ' 난이도를 올리면 별도 오름차순', a <= b && b <= c, [a, b, c].join(','));
    });
    ok('별점: 빽빽한 곡이 성긴 곡보다 높음',
      C.rhythmStarInfo(C.rhythmTrackChart('fast', 2), 2).stars >= C.rhythmStarInfo(C.rhythmTrackChart('kpop', 2), 2).stars);
    eq('별점 글자 5칸', C.rhythmStarText(3), '★★★☆☆');
    eq('별점 글자 1', C.rhythmStarText(1), '★☆☆☆☆');
    eq('별점 글자 5', C.rhythmStarText(5), '★★★★★');
    eq('별점 글자 범위 밖은 1~5 로', C.rhythmStarText(9), '★★★★★');
    eq('별점 수동 지정(숫자)', C.rhythmStarInfo(basic, 2, 5).stars, 5);
    eq('별점 수동 지정(난이도별)', C.rhythmStarInfo(basic, 2, { easy: 1, normal: 2, hard: 3 }).stars, 2);
    eq('별점 차트의 stars 가 우선', C.rhythmStarInfo({ notes: basic.notes, durationMs: basic.durationMs, stars: 4 }, 1).stars, 4);
    eq('별점: 노트가 없으면 가장 쉬움', C.rhythmStarInfo({ notes: [], durationMs: 30000 }, 1).stars, 1);
    ok('별점: 계산 근거(밀도·속도·판정)를 함께 돌려줌', (function () {
      var si = C.rhythmStarInfo(C.rhythmTrackChart('basic', 3), 3);
      return si.density >= 0 && si.speed > 0 && si.tightness > 0 && si.nps > 0 && si.lanes === 3;
    })());
  })();

  /* ---------------- ❤️ 생명(허용 미스) · 💀 FAIL ---------------- */
  eq('생명: 기본 10미스', C.sanitizeRhythmMaxMiss(undefined), 10);
  eq('생명: 5미스 그대로', C.sanitizeRhythmMaxMiss(5), 5);
  eq('생명: 15미스 그대로', C.sanitizeRhythmMaxMiss('15'), 15);
  eq('생명: 0 은 무제한', C.sanitizeRhythmMaxMiss(0), 0);
  eq('생명: 7 같은 값은 기본 10', C.sanitizeRhythmMaxMiss(7), 10);
  eq('생명: 표기 10미스', C.rhythmMaxMissLabel(10), '10미스');
  eq('생명: 표기 무제한', C.rhythmMaxMissLabel(0), '무제한');
  eq('생명: 미스 0 이면 가득', C.rhythmHp(10, 0), 1);
  eq('생명: 10미스 중 3미스 = 70%', Math.round(C.rhythmHp(10, 3) * 100), 70);
  eq('생명: 5미스 중 1미스 = 80%', Math.round(C.rhythmHp(5, 1) * 100), 80);
  eq('생명: 5미스 중 4미스 = 20%', Math.round(C.rhythmHp(5, 4) * 100), 20);
  eq('생명: 다 닳으면 0', C.rhythmHp(10, 10), 0);
  eq('생명: 무제한은 늘 가득', C.rhythmHp(0, 99), 1);
  ok('생명: 5미스에 5번 미스면 아웃', C.rhythmFailed(5, 5));
  ok('생명: 10미스는 5번 미스로 아웃 아님', !C.rhythmFailed(10, 5));
  ok('생명: 무제한은 아웃 없음', !C.rhythmFailed(0, 99));
  eq('생명: 선택지 5·10·15·20·무제한', C.RHYTHM_MAX_MISS_OPTIONS.slice().sort(function (a, b) { return a - b; }).join(','), '0,5,10,15,20');

  /* ---------------- 🎈 v101 — 화살 속도 · 폭탄 밸런스 ---------------- */
  eq('v101 화살 속도 기본 = 보통', C.sanitizeBalloonSwing(undefined), 'normal');
  eq('v101 화살 속도 slow', C.sanitizeBalloonSwing('slow'), 'slow');
  eq('v101 화살 속도 fast', C.sanitizeBalloonSwing('fast'), 'fast');
  eq('v101 화살 속도 이상한 값은 보통', C.sanitizeBalloonSwing('turbo'), 'normal');
  eq('v101 느림 배율 0.68', Math.round(C.balloonSwingMult('slow') * 100), 68);
  eq('v101 보통 배율 1', C.balloonSwingMult('normal'), 1);
  eq('v101 빠름 배율 1.5', C.balloonSwingMult('fast'), 1.5);
  eq('v101 속도 이름 느림', C.balloonSwingLabel('slow'), '느림');
  eq('v101 속도 이름 보통', C.balloonSwingLabel('normal'), '보통');
  eq('v101 속도 이름 빠름', C.balloonSwingLabel('fast'), '빠름');
  eq('v101 좌우로! 5초', C.balloonType('movebomb').seconds, 5);
  eq('v101 아이템 3종 모두 같은 골드색',
    [C.balloonType('triple').color, C.balloonType('guide').color, C.balloonType('rapid').color].join(','),
    '#f0b400,#f0b400,#f0b400');
  eq('v101 아이템 이모지 구분',
    [C.balloonType('triple').icon, C.balloonType('guide').icon, C.balloonType('rapid').icon].join(','),
    '🏹,🎯,⚡');
  /* ---------------- 🎈 v105 — 아이템 지속 시간 5초로 단축 ---------------- */
  eq('v105 유도 화살 5초 (8→5)', C.balloonType('guide').seconds, 5);
  eq('v105 속사 5초 (7→5)', C.balloonType('rapid').seconds, 5);
  eq('v105 속도업 5초 (6→5)', C.balloonType('speedup').seconds, 5);
  eq('v105 3발 화살은 8초 그대로', C.balloonType('triple').seconds, 8);
  eq('v105 좌우로! 5초 그대로', C.balloonType('movebomb').seconds, 5);
  eq('v105 -3초 폭탄 3초 그대로', C.balloonType('timebomb').seconds, 3);
  eq('v105 아이템 풍선 3종은 모두 5초 아니면 8초',
    ['triple', 'guide', 'rapid'].every(function (k) { return C.balloonType(k).seconds >= 5; }), true);
  eq('v105 속도업도 5초라 폭탄 도화선과 같은 길이',
    C.balloonType('speedup').seconds, 5);
  /* 🔍 v107 — 대왕 풍선 (맞히면 5초 동안 점수 풍선만 1.5배, 폭탄은 그대로) */
  eq('v107 대왕 풍선은 노란 아이템 · 5초', [C.balloonType('big').kind, C.balloonType('big').seconds], ['item', 5]);
  eq('v107 대왕 풍선 색은 노란 아이템 골드', C.balloonType('big').color, '#f0b400');
  eq('v107 대왕 풍선 이름', C.balloonType('big').label, '대왕 풍선');
  eq('v107 대왕 풍선 배율 1.5배', C.BALLOON_BIG_MULT, 1.5);
  eq('v107 대왕 풍선 지속 5000ms', C.BALLOON_BIG_MS, 5000);
  eq('v107 효과 중 점수 풍선은 1.5배', C.balloonBigScale(true, 'score', 1), 1.5);
  eq('v107 효과 중 폭탄은 그대로', C.balloonBigScale(true, 'bomb', 1), 1);
  eq('v107 효과 중 -3초도 그대로', C.balloonBigScale(true, 'time', 1), 1);
  eq('v107 효과 중 아이템 풍선도 그대로', C.balloonBigScale(true, 'item', 1), 1);
  eq('v107 효과가 없으면 1배', C.balloonBigScale(false, 'score', 1), 1);
  near('v107 커지는 중간값은 부드럽게', C.balloonBigScale(true, 'score', 0.5), 1.25);
  ok('v107 10·30·60초 판 모두 대왕 풍선이 나옴',
    [10, 30, 60].every(function (d) {
      return C.balloonTypePool(d).some(function (t) { return t.key === 'big'; });
    }));
  ok('v107 화면에 대왕 풍선이 이미 있으면 allowBig=false 로 빠짐',
    (function () {
      for (var i = 0; i < 200; i++) {
        if (C.balloonPickType(i / 200, 60, true, true, true, true, false).key === 'big') return false;
      }
      return true;
    })());
  ok('v107 대왕 풍선을 빼지 않으면 200번 중 한 번은 나옴',
    (function () {
      for (var i = 0; i < 200; i++) {
        if (C.balloonPickType(i / 200, 60).key === 'big') return true;
      }
      return false;
    })());
  eq('v101 동시 폭탄 상한 1인 2개', C.balloonBombMax('solo'), 2);
  eq('v101 동시 폭탄 상한 청홍 코너 1개', C.balloonBombMax('versus'), 1);
  (function () {
    var BOMBS = { bomb200: 1, bomb300: 1, speedup: 1, movebomb: 1 };
    var HINDER = { bomb200: 1, bomb300: 1, speedup: 1, movebomb: 1, timebomb: 1 };
    function bombShare(dur) {
      var pool = C.balloonTypePool(dur), total = 0, bomb = 0;
      pool.forEach(function (t) { total += t.weight; if (HINDER[t.key]) bomb += t.weight; });
      return bomb / total * 100;
    }
    var s10 = bombShare(10), s30 = bombShare(30), s60 = bombShare(60);
    ok('v101 1분판 폭탄 비중 15~20%', s60 >= 15 && s60 <= 20, s60.toFixed(1) + '%');
    ok('v101 30초판 폭탄 비중 15~20%', s30 >= 15 && s30 <= 20, s30.toFixed(1) + '%');
    ok('v101 10초판 폭탄 비중 15~20%', s10 >= 15 && s10 <= 20, s10.toFixed(1) + '%');
    ok('v101 v100(31%)보다 폭탄이 확실히 줄어듦', s60 < 25, s60.toFixed(1) + '%');
    var seen = {};
    for (var i = 0; i < 4000; i++) seen[C.balloonPickType(Math.random(), 60, true, true, true, false).key] = 1;
    ok('v101 allowBomb=false 면 폭탄(-200·-300·속도업·좌우로!)이 한 번도 안 나옴',
      !Object.keys(seen).some(function (k) { return BOMBS[k]; }), Object.keys(seen).join(','));
    ok('v101 allowBomb=false 면 -3초도 안 나옴 (같은 상한으로 세)', !seen.timebomb, Object.keys(seen).join(','));
    ok('v101 allowBomb=false 여도 점수·아이템은 나옴',
      Object.keys(seen).some(function (k) { return !HINDER[k]; }), Object.keys(seen).join(','));
    ok('v101 balloonBombish: -3초도 폭탄으로 세', C.balloonBombish(C.balloonType('timebomb'))
      && C.balloonBombish(C.balloonType('movebomb')) && !C.balloonBombish(C.balloonType('triple'))
      && !C.balloonBombish(C.balloonType('green')));
    var back = C.balloonPickType(0.999, 60, true, true, true, true);
    ok('v101 allowBomb=true 면 폭탄도 다시 나옴 (pool 끝값은 -3초)', back.key === 'timebomb', back.key);
  })();

  /* ---------------- 💣 v102 — 폭탄 5초 자동 소멸 (도화선) ---------------- */
  (function () {
    function ball(key, born, fallDur) {
      return { type: C.balloonType(key), born: born, fallDur: fallDur === undefined ? 0 : fallDur };
    }
    eq('v102 도화선 5초', C.BALLOON_BOMB_FUSE_MS, 5000);
    eq('v102 마지막 경고 1.3초', C.BALLOON_BOMB_FUSE_WARN_MS, 1300);
    /* 내려오는 시간(fallDur)이 끝나 자리를 잡은 때부터 셉니다 */
    eq('v102 도화선 시작 = 안착 시각 (born + fallDur)', C.balloonBombFuseStart(ball('bomb200', 1000, 800)), 1800);
    eq('v102 경기 시작 전에 떠 있던 시간은 안 셈', C.balloonBombFuseStart(ball('bomb200', 0, 800), 20000), 20000);
    eq('v102 안착보다 늦으면 안착부터', C.balloonBombFuseStart(ball('bomb200', 100000, 800), 20000), 100800);
    ok('v102 폭탄이 아니면 도화선 없음 (점수·아이템)',
      C.balloonBombFuse(ball('green', 0), 0) === null && C.balloonBombFuse(ball('triple', 0), 0) === null
      && C.balloonBombFuse(null, 0) === null);
    ['bomb200', 'bomb300', 'speedup', 'movebomb', 'timebomb'].forEach(function (k) {
      ok('v102 ' + k + ' 은 도화선이 있음', !!C.balloonBombFuse(ball(k, 0), 0));
    });
    var f0 = C.balloonBombFuse(ball('bomb300', 1000), 1000);
    eq('v102 안착 직후 남은 5초', f0.leftMs, 5000);
    eq('v102 안착 직후 비율 1', f0.ratio, 1);
    ok('v102 안착 직후에는 아직 경고 아님', !f0.warning && !f0.expired);
    var fMid = C.balloonBombFuse(ball('bomb300', 1000), 3500);
    eq('v102 2.5초 뒤 남은 2.5초', fMid.leftMs, 2500);
    eq('v102 2.5초 뒤 비율 0.5', Math.round(fMid.ratio * 100), 50);
    ok('v102 2.5초 남았을 때는 아직 경고 아님', !fMid.warning);
    var fWarn = C.balloonBombFuse(ball('bomb300', 1000), 4700);
    ok('v102 마지막 1.3초 안이면 경고', fWarn.warning && !fWarn.expired);
    eq('v102 1.3초 남았을 때 경고 시작', C.balloonBombFuse(ball('bomb300', 1000), 4700).leftMs, 1300);
    ok('v102 1.31초 남았을 때는 경고 아님', C.balloonBombFuse(ball('bomb300', 1000), 4699).warning === false);
    var fEnd = C.balloonBombFuse(ball('bomb300', 1000), 6000);
    ok('v102 정확히 5초 뒤 소멸', fEnd.expired && fEnd.leftMs === 0);
    ok('v102 5초 뒤에는 경고 아님(이미 소멸)', !fEnd.warning);
    var fOver = C.balloonBombFuse(ball('bomb300', 1000), 9000);
    ok('v102 5초를 넘겨도 남은 시간은 0', fOver.expired && fOver.leftMs === 0);
    /* 내려오는 중(안착 전)에는 도화선이 타지 않습니다 */
    var fFall = C.balloonBombFuse(ball('bomb200', 1000, 900), 1500);
    eq('v102 내려오는 중에는 5초 그대로', fFall.leftMs, 5000);
    ok('v102 내려오는 중에는 경고 아님', !fFall.warning && !fFall.expired);
    /* 폭탄 5종 모두 같은 5초 */
    ok('v102 폭탄 5종 모두 5초 뒤 소멸',
      ['bomb200', 'bomb300', 'speedup', 'movebomb', 'timebomb'].every(function (k) {
        return C.balloonBombFuse(ball(k, 0), 5000).expired;
      }));
  })();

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
