/*!
 * SMART KICKER - 충격 감지 엔진 (순수 로직)
 * 가속도 센서 값을 받아 "미트를 찼는가"만 판단합니다.
 * DOM, DeviceMotionEvent, Firebase와 분리되어 있어 브라우저와 테스트에서 그대로 씁니다.
 *
 * 단위: m/s² (DeviceMotionEvent.accelerationIncludingGravity)
 * 점수 = |현재 가속도 크기 - 중력 기준선|  → 손으로 톡톡 쳐도, 발로 차도 방향과 상관없이 잡힙니다.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.SensorCore = factory();
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var GRAVITY = 9.80665;

  /* 감도 프리셋 (m/s², 기준선에서 튄 정도) */
  var PRESETS = {
    kids: { key: 'kids', label: '유치부', short: '유치부', hint: '가벼운 충격도 인정', threshold: 18, cooldownMs: 130 },
    elem: { key: 'elem', label: '초등부', short: '초등부', hint: '보통 충격', threshold: 30, cooldownMs: 130 },
    teen: { key: 'teen', label: '중고등부·성인', short: '중·고등', hint: '강한 충격만', threshold: 40, cooldownMs: 140 }
  };
  var PRESET_LIST = [PRESETS.kids, PRESETS.elem, PRESETS.teen];
  var THRESHOLD_MIN = 3;
  var THRESHOLD_MAX = 60;

  function num(v, d) {
    var n = typeof v === 'number' ? v : parseFloat(v);
    return isFinite(n) ? n : (d === undefined ? 0 : d);
  }
  function clamp(v, min, max) { return Math.min(max, Math.max(min, v)); }
  function round1(v) { return Math.round(num(v) * 10) / 10; }

  function magnitude(x, y, z) {
    var a = num(x), b = num(y), c = num(z);
    return Math.sqrt(a * a + b * b + c * c);
  }

  /* 기기별 중력 기준선(9.8 근처)을 천천히 따라갑니다. */
  function nextBaseline(baseline, mag, alpha) {
    if (baseline === null || baseline === undefined || !isFinite(baseline)) return mag;
    var a = clamp(num(alpha, 0.02), 0.001, 1);
    return baseline + (mag - baseline) * a;
  }

  function impactScore(mag, baseline) {
    if (!isFinite(mag)) return 0;
    var base = isFinite(baseline) && baseline > 0 ? baseline : GRAVITY;
    return Math.abs(mag - base);
  }

  /* 감도 프리셋 찾기: 이름이든 숫자든 */
  function presetOf(key) {
    var k = String(key || '').toLowerCase();
    for (var i = 0; i < PRESET_LIST.length; i++) {
      if (PRESET_LIST[i].key === k) return PRESET_LIST[i];
    }
    return PRESETS.elem;
  }
  function presetForThreshold(threshold) {
    var t = num(threshold, PRESETS.elem.threshold);
    var best = PRESETS.elem, gap = 1e9;
    for (var i = 0; i < PRESET_LIST.length; i++) {
      var g = Math.abs(PRESET_LIST[i].threshold - t);
      if (g < gap) { gap = g; best = PRESET_LIST[i]; }
    }
    return best;
  }

  /**
   * 충격 감지기.
   *   var d = createDetector({ threshold: 11, cooldownMs: 130 });
   *   d.feed({x:0,y:0,z:9.8}, t)      -> { fired:false, score:0.0, ... }
   *   d.feed({x:0,y:0,z:34.0}, t+50)  -> { fired:true,  score:24.2, ... }
   * 한 번 인식하면 cooldownMs 동안은 다시 인식하지 않습니다(중복 타격 방지).
   */
  function createDetector(opts) {
    opts = opts || {};
    var threshold = clamp(num(opts.threshold, PRESETS.elem.threshold), THRESHOLD_MIN, THRESHOLD_MAX);
    var cooldownMs = Math.max(30, num(opts.cooldownMs, 130));
    var alpha = clamp(num(opts.baselineAlpha, 0.02), 0.001, 1);
    var decay = clamp(num(opts.peakDecay, 0.94), 0.5, 1);

    var baseline = null;
    var lastHitAt = -1e9;
    var peak = 0;
    var lastScore = 0;
    var hitCount = 0;
    var samples = 0;
    var recovering = false;
    var recoveryFrom = 0;

    function feed(sample, t) {
      var time = num(t, 0);
      var mag = magnitude(sample && sample.x, sample && sample.y, sample && sample.z);
      if (baseline === null) baseline = mag;

      var score = impactScore(mag, baseline);
      lastScore = score;
      peak = Math.max(peak * decay, score);
      samples++;

      var since = time - lastHitAt;
      var cooling = since < cooldownMs;
      var fired = false;

      if (!cooling && !recovering) {
        if (score >= threshold) {
          fired = true;
          lastHitAt = time;
          recovering = true;
          recoveryFrom = time;
          hitCount++;
        } else {
          baseline = nextBaseline(baseline, mag, alpha);
        }
      } else if (recovering) {
        // 충격이 잠잠해지면 다음 타격을 받을 준비를 합니다.
        var settled = score < threshold * 0.5;
        var stuck = (time - recoveryFrom) > 450;
        if (settled || stuck) {
          recovering = false;
          baseline = nextBaseline(baseline, mag, stuck ? 1 : 0.3);
        }
      }

      return {
        fired: fired,
        score: score,
        baseline: baseline,
        threshold: threshold,
        cooling: cooling,
        recovering: recovering,
        ratio: threshold > 0 ? score / threshold : 0,
        peak: peak,
        hitCount: hitCount,
        samples: samples
      };
    }

    return {
      feed: feed,
      get threshold() { return threshold; },
      setThreshold: function (v) { threshold = clamp(num(v, threshold), THRESHOLD_MIN, THRESHOLD_MAX); },
      get cooldownMs() { return cooldownMs; },
      setCooldown: function (v) { cooldownMs = Math.max(30, num(v, cooldownMs)); },
      get baseline() { return baseline; },
      get peak() { return peak; },
      get hitCount() { return hitCount; },
      resetPeak: function () { peak = 0; },
      reset: function () {
        baseline = null; lastHitAt = -1e9; peak = 0;
        lastScore = 0; hitCount = 0; samples = 0; recovering = false;
      },
      snapshot: function () {
        return {
          threshold: threshold, baseline: baseline, peak: peak,
          lastScore: lastScore, hitCount: hitCount, samples: samples,
          cooldownMs: cooldownMs
        };
      }
    };
  }

  return {
    GRAVITY: GRAVITY,
    PRESETS: PRESETS, PRESET_LIST: PRESET_LIST,
    THRESHOLD_MIN: THRESHOLD_MIN, THRESHOLD_MAX: THRESHOLD_MAX,
    num: num, clamp: clamp, round1: round1,
    magnitude: magnitude, nextBaseline: nextBaseline, impactScore: impactScore,
    presetOf: presetOf, presetForThreshold: presetForThreshold,
    createDetector: createDetector
  };
});
