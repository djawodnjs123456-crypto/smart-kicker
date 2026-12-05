/*!
 * SMART KICKER - 센서 감지 로직 단위 테스트
 * 브라우저(tests/index.html)와 Node(node tests/test-sensor-core.js) 양쪽에서 실행됩니다.
 */
(function (root) {
  'use strict';

  var isNode = typeof module === 'object' && module.exports;
  var S = isNode ? require('../js/sensor-core.js') : root.SensorCore;

  var results = [];
  function ok(name, cond, detail) {
    results.push({ name: name, pass: !!cond, detail: cond ? '' : (detail || '') });
  }
  function eq(name, actual, expected) {
    var a = JSON.stringify(actual), b = JSON.stringify(expected);
    results.push({ name: name, pass: a === b, detail: a === b ? '' : ('기대 ' + b + ' / 실제 ' + a) });
  }
  function near(name, actual, expected, tol) {
    var t = tol === undefined ? 0.01 : tol;
    var pass = Math.abs(Number(actual) - Number(expected)) <= t;
    results.push({ name: name, pass: pass, detail: pass ? '' : ('기대 ' + expected + ' / 실제 ' + actual) });
  }

  /* 중력만 있는 정지 상태 */
  var REST = { x: 0.2, y: 0.1, z: 9.79 };
  /* 발차기 충격 (z축으로 크게 튐) */
  var SPIKE = { x: 0.4, y: 6.5, z: 26.0 };

  near('가속도 크기', S.magnitude(0, 0, 9.81), 9.81);
  near('가속도 크기 3축', S.magnitude(3, 4, 12), 13);
  near('충격 점수(정지 시 0)', S.impactScore(9.81, 9.81), 0);
  near('충격 점수(스파이크)', S.impactScore(26.9, 9.8), 17.1, 0.05);
  eq('기준선 초기값', S.nextBaseline(null, 9.8, 0.02), 9.8);
  near('기준선 천천히 따라감', S.nextBaseline(9.8, 19.6, 0.1), 10.78, 0.01);
  near('기준선 유지(알파 0)', S.nextBaseline(9.8, 19.6, 0.0001), 9.80098, 0.01);

  /* 프리셋 순서: 유치부 < 초등부 < 중고등부 */
  ok('프리셋 임계값 순서', S.PRESETS.kids.threshold < S.PRESETS.elem.threshold && S.PRESETS.elem.threshold < S.PRESETS.teen.threshold);
  eq('프리셋 이름으로 찾기', S.presetOf('kids').key, 'kids');
  eq('모르는 프리셋은 초등부', S.presetOf('???').key, 'elem');
  eq('임계값으로 프리셋 찾기(7)', S.presetForThreshold(7).key, 'kids');
  /* v60: 프리셋을 유치부 18 · 초등부 30 · 중·고등 40 으로 상향 */
  eq('임계값으로 프리셋 찾기(18)', S.presetForThreshold(18).key, 'kids');
  eq('임계값으로 프리셋 찾기(30)', S.presetForThreshold(30).key, 'elem');
  eq('임계값으로 프리셋 찾기(40)', S.presetForThreshold(40).key, 'teen');

  /* ---------- 감지기 기본 동작 ---------- */
  (function () {
    var d = S.createDetector({ threshold: 11, cooldownMs: 130 });
    var t = 0, fired = 0, lastScore = 0;
    for (var i = 0; i < 30; i++) {
      t += 16;
      var r = d.feed(REST, t);
      lastScore = r.score;
      if (r.fired) fired++;
    }
    eq('정지 상태에서는 감지 안 됨', fired, 0);
    ok('정지 상태 충격 점수 작음', lastScore < 1, 'score=' + lastScore);

    var hit = d.feed(SPIKE, t + 16);
    eq('강한 충격 감지', hit.fired, true);
    ok('충격 점수가 임계값보다 큼', hit.score > 11, 'score=' + hit.score);
    eq('감지 횟수 누적', d.hitCount, 1);

    var again = d.feed(SPIKE, t + 40);
    eq('쿨다운(130ms) 중 중복 감지 차단', again.fired, false);

    d.feed(REST, t + 120);   // 충격이 잠잠해지는 구간 (실제 60Hz 스트림과 동일)
    var afterCd = d.feed(SPIKE, t + 200);
    eq('쿨다운 지나면 다시 감지', afterCd.fired, true);
    eq('감지 횟수 2', d.hitCount, 2);
  })();

  /* ---------- 약한 충격은 무시 ---------- */
  (function () {
    var d = S.createDetector({ threshold: 17, cooldownMs: 130 });
    var t = 0;
    for (var i = 0; i < 20; i++) { t += 16; d.feed(REST, t); }
    var weak = d.feed({ x: 0, y: 0, z: 22 }, t + 16); // 점수 약 12
    eq('중고등부 감도에서 약한 충격 무시', weak.fired, false);
  })();

  /* ---------- 감도 변경 ---------- */
  (function () {
    var d = S.createDetector({ threshold: 17, cooldownMs: 130 });
    var t = 0;
    for (var i = 0; i < 20; i++) { t += 16; d.feed(REST, t); }
    d.setThreshold(7);
    var mid = d.feed({ x: 0, y: 0, z: 22 }, t + 200);
    eq('감도를 낮추면 같은 충격도 감지', mid.fired, true);
    eq('setThreshold 반영', d.threshold, 7);
  })();

  /* ---------- 연속 타격(쿨다운) 시뮬레이션 ---------- */
  (function () {
    var d = S.createDetector({ threshold: 11, cooldownMs: 130 });
    var t = 0, detected = 0;
    // 100ms 간격으로 10번 스파이크 (연타) → 130ms 쿨다운이면 최대 8번 정도
    for (var i = 0; i < 10; i++) {
      d.feed(REST, t + 8);
      var r = d.feed(SPIKE, t + 16);
      if (r.fired) detected++;
      t += 100;
    }
    ok('100ms 연타는 일부만 감지(쿨다운 동작)', detected >= 5 && detected <= 8, 'detected=' + detected);
  })();

  /* ---------- 손으로 톡톡 (약한 연속) ---------- */
  (function () {
    var d = S.createDetector({ threshold: 7, cooldownMs: 130 });
    var t = 0, fired = 0;
    for (var i = 0; i < 60; i++) { t += 16; if (d.feed(REST, t).fired) fired++; }
    for (var j = 0; j < 5; j++) {
      t += 200;
      if (d.feed({ x: 1, y: 1, z: 18 }, t).fired) fired++;
      t += 34; d.feed(REST, t);
      t += 16; d.feed(REST, t);
    }
    eq('유치부 감도: 손 톡톡 5번 모두 감지', fired, 5);
  })();

  /* ---------- 중력 방향이 바뀌어도 동작 ---------- */
  (function () {
    var d = S.createDetector({ threshold: 10, cooldownMs: 130 });
    var t = 0, i;
    // 폰이 눕거나 세워져도 기준선이 따라가야 함
    for (i = 0; i < 40; i++) { t += 16; d.feed({ x: 9.7, y: 0.1, z: 0.2 }, t); }
    var hit = d.feed({ x: 9.8, y: 20, z: 0.2 }, t + 16);
    eq('폰 방향이 달라도 충격 감지', hit.fired, true);
  })();

  /* ---------- 리셋 ---------- */
  (function () {
    var d = S.createDetector({ threshold: 11 });
    d.feed(SPIKE, 0);
    d.feed(SPIKE, 100);
    d.reset();
    eq('리셋 후 감지 횟수 0', d.hitCount, 0);
    eq('리셋 후 기준선 초기화', d.baseline, null);
    eq('리셋 후 샘플 0', d.snapshot().samples, 0);
  })();

  /* ---------- 피크(게이지) 감쇠 ---------- */
  (function () {
    var d = S.createDetector({ threshold: 11 });
    var t = 0, i;
    for (i = 0; i < 10; i++) { t += 16; d.feed(REST, t); }   // 기준선 잡기
    d.feed({ x: 0, y: 0, z: 30 }, t + 16);                    // 강한 충격
    var p1 = d.peak;
    for (i = 1; i <= 30; i++) d.feed(REST, t + 16 + i * 16);
    ok('피크는 서서히 줄어든다', d.peak < p1 && d.peak > 0, p1 + ' → ' + d.peak);
  })();

  /* ---------------- 집계 ---------------- */
  var pass = 0, fail = 0, fails = [];
  results.forEach(function (r) {
    if (r.pass) pass++;
    else { fail++; fails.push(r.name + (r.detail ? ' — ' + r.detail : '')); }
  });
  var summary = { suite: 'sensor-core', pass: pass, fail: fail, total: results.length, failures: fails, results: results };

  if (isNode) {
    results.forEach(function (r) {
      console.log((r.pass ? '  ✓ ' : '  ✗ ') + r.name + (r.pass ? '' : '  << ' + r.detail));
    });
    console.log('\n[sensor-core] ' + pass + '/' + results.length + ' 통과' + (fail ? ' · 실패 ' + fail : ''));
    if (fail) process.exitCode = 1;
  } else {
    root.__TEST_SENSOR = summary;
    root.__TEST_RESULTS = (root.__TEST_RESULTS || []).concat([summary]);
    root.dispatchEvent(new Event('test-suite-done'));
  }
  if (isNode) module.exports = summary;
})(typeof globalThis !== 'undefined' ? globalThis : this);
