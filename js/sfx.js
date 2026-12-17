/*!
 * SMART KICKER - 사운드 & 음성
 * 외부 mp3 없이 Web Audio API로 모든 소리를 합성합니다.
 * 음성은 Web Speech API(한국어)로 읽어 줍니다.
 */
(function (root) {
  'use strict';

  var ctx = null;
  var master = null;
  /* 🔊 v105 — 도장 스피커에서 "효과음이 작다"는 말을 듣고 **마스터 게인을 2배 이상**으로 올렸습니다.
   *   · MASTER_GAIN 2.3 = 예전 1.15 의 2배 (+7dB). 조용한 합성음(비프·클릭·휘슬)이 확실히 커집니다.
   *   · 출력 바로 앞에 DynamicsCompressor 를 **리미터**로 걸어(문턱 -4dB · 비율 9:1 · 빠른 어택)
   *     커진 소리가 찢어지거나 클리핑되지 않게 잡습니다. (예전엔 문턱 -10dB · 6:1 의 완만한 압축) */
  var MASTER_GAIN = 2.3;
  var LIMIT_THRESHOLD = -4;
  var LIMIT_KNEE = 6;
  var LIMIT_RATIO = 9;
  var noiseBuf = null;
  var satCurve = null;
  var enabled = true;
  var volume = 1;                 /* 🔊 효과음 볼륨 (0~1) — 스피커 메뉴의 슬라이더 */
  var voiceOn = true;
  /* 🌙 v97 — 화면 밖(바탕화면·다른 탭·다른 앱)으로 나가면 모든 소리를 끕니다.
   *   WebAudio 는 suspend 로 한 번에 멈추고, <audio> 로 내는 소리는 하나씩 pause() 합니다. */
  var bgMuted = false;
  var koVoice = null;
  /* 팡파르 음원 (사용자가 고른 fanfare.mp3) — 미리 받아 디코딩해 두고 0ms로 재생 */
  var FANFARE_URL = 'audio/fanfare.mp3';
  var fanfareBuf = null;
  var fanfareLoading = null;
  var fanfareEl = null;
  var fanfareSrc = null;
  /* 팡파르 음량 보정 — 사용자가 넣은 fanfare.mp3 는 최대 진폭이 0.40 정도로 아주 작게
   * 마스터돼 있어, 그대로 틀면 result-roll.mp3(최대 0.85)보다 7dB쯤 작게 들립니다.
   * 그래서 버퍼를 받으면 최대 진폭을 FANFARE_PEAK 로 맞춰 팡파르가 묻히지 않게 합니다. */
  var FANFARE_PEAK = 0.9;
  var fanfareGain = 1;
  /* 타격 효과음 (사용자가 0ms로 앞 무음을 잘라 준 kick.wav) — 미리 디코딩해 즉시 재생 */
  var KICK_URL = 'audio/kick.wav';
  var kickBuf = null;
  var kickLoading = null;
  var kickVoices = [];            /* 지금 울리고 있는 타격음 보이스 */
  var KICK_MAX_VOICES = 3;        /* 연타 때 겹쳐 뭉개지지 않게 최근 3개만 */
  /* 실패 효과음 (사용자가 고른 1번 브라스 fail.mp3) — 미리 디코딩해 즉시 재생 */
  var FAIL_URL = 'audio/fail.mp3';
  var failBuf = null;
  var failLoading = null;
  var failEl = null;
  /* 곡 선택 스와이프 효과음 (사용자가 고른 펌프 잇 업식 '위잉-칙!' swipe.mp3)
   * — 미리 받아 디코딩해 두고, ◀ ▶·스와이프·←→ 마다 0ms로 재생합니다. */
  var SWIPE_URL = 'audio/swipe.mp3';
  var swipeBuf = null;
  var swipeLoading = null;
  var swipeEl = null;
  var swipeVoices = [];             /* 지금 울리고 있는 스와이프 보이스 */
  var SWIPE_MAX_VOICES = 4;         /* 빠르게 여러 번 넘겨도 뭉개지지 않게 최근 4개만 */
  /* 결과 연출 '또로로로롱~' (사용자가 보내 준 펌프 잇 업 결과 연출 음원) — 1.66초 */
  var ROLL_URL = 'audio/result-roll.mp3';
  var rollBuf = null;
  var rollLoading = null;
  var rollEl = null;
  var rollSrc = null;
  var rollGain = null;            /* 지금 울리는 '또로로로롱~' 의 게인 (팡파르 직전 140ms 페이드아웃용) */
  /* 등급 배지 '띠리링~' (사용자가 보낸 result_7560_clean.mp3 → audio/result-grade.mp3 · 1.77초)
   * ▸ v79: '또로로로롱~' 은 **점수 합산** 소리, 이건 **S/A/B/C/D 등급이 박히는 순간** 소리입니다.
   *   두 소리는 자리가 다릅니다 — 점수 롤이 끝나고 배지가 '쾅' 박힐 때 result-grade 가 울립니다. */
  var GRADE_URL = 'audio/result-grade.mp3';
  var gradeBuf = null;
  var gradeLoading = null;
  var gradeEl = null;
  var gradeSrc = null;
  var gradeGain = null;
  /* 난이도 선택 효과음 (사용자가 보낸 5번 사이버 사운드 diff_5_cyber.mp3 → audio/diff-select.mp3)
   * — 쉬움·중간·어려움 을 누를 때마다 미리 디코딩한 버퍼로 0ms 재생합니다. */
  var DIFF_URL = 'audio/diff-select.mp3';
  var diffBuf = null;
  var diffLoading = null;
  var diffEl = null;
  var diffVoices = [];             /* 지금 울리고 있는 난이도 선택음 보이스 */
  var DIFF_MAX_VOICES = 3;

  /* 🖱️ v104 — UI 클릭음(버튼·탭·칩) 상태
   *   lastLoudAt  : 앱의 '큰 소리'(타격음·휘슬·팡파르·곡 넘김…)가 마지막으로 난 시각(ms)
   *   CLICK_SKIP_MS: 그 큰 소리가 같은 클릭에서 났으면 클릭음은 생략 (겹쳐 시끄럽지 않게)
   *   CLICK_MIN_GAP_MS: 아주 빠른 중복 클릭(더블 이벤트)으로 '톡톡' 겹치지 않게 최소 간격 */
  var lastLoudAt = 0;
  var CLICK_SKIP_MS = 110;
  var CLICK_MIN_GAP_MS = 35;
  var clickLog = { played: 0, skipped: 0, lastAt: 0, lastReason: '', lastTarget: '' };
  /* 🖱️ v105 — 클릭음도 마스터 상향(2.3배)에 맞춰 0.17 → 0.32 (예전 체감의 약 1.9배) */
  var CLICK_GAIN = 0.32;
  var CLICK_NOISE_GAIN = 0.14;
  var CLICK_SHINE_GAIN = 0.09;

  function num(v, d) { var n = parseFloat(v); return isFinite(n) ? n : (d || 0); }
  function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }

  /* 버퍼의 최대 진폭을 target 에 맞추는 게인 (1배 ~ 3배).
   * 음원을 바꿔도 같은 크기로 들리게 하는 보정입니다. */
  function peakGain(buf, target) {
    if (!buf) return 1;
    var peak = 0;
    try {
      for (var ch = 0; ch < buf.numberOfChannels; ch++) {
        var d = buf.getChannelData(ch);
        for (var i = 0; i < d.length; i++) {
          var v = d[i] < 0 ? -d[i] : d[i];
          if (v > peak) peak = v;
        }
      }
    } catch (e) { return 1; }
    if (!(peak > 0.001)) return 1;
    return clamp(num(target, 0.9) / peak, 1, 3);
  }

  function makeNoise(c) {
    var len = Math.floor(c.sampleRate * 0.5);
    var buf = c.createBuffer(1, len, c.sampleRate);
    var data = buf.getChannelData(0);
    for (var i = 0; i < len; i++) data[i] = Math.random() * 2 - 1;
    return buf;
  }

  function makeSatCurve() {
    var n = 256;
    var curve = new Float32Array(n);
    for (var i = 0; i < n; i++) {
      var x = (i * 2) / n - 1;
      curve[i] = ((3 + 12) * x * 20 * (Math.PI / 180)) / (Math.PI + 12 * Math.abs(x));
    }
    return curve;
  }

  function ensure() {
    if (bgMuted) return ctx;          /* 화면 밖에서는 오디오를 깨우지 않습니다 */
    if (ctx) {
      if (ctx.state === 'suspended' && ctx.resume) { try { ctx.resume(); } catch (e) {} }
      return ctx;
    }
    var AC = root.AudioContext || root.webkitAudioContext;
    if (!AC) return null;
    try {
      ctx = new AC();
      master = ctx.createGain();
      master.gain.value = enabled ? MASTER_GAIN * volume : 0;
      if (ctx.createDynamicsCompressor) {
        var comp = ctx.createDynamicsCompressor();
        /* v105 — 리미터: 커진 마스터 출력이 찢어지지 않게 문턱을 올리고 비율을 세게 */
        comp.threshold.value = LIMIT_THRESHOLD;
        comp.knee.value = LIMIT_KNEE;
        comp.ratio.value = LIMIT_RATIO;
        comp.attack.value = 0.0015;
        comp.release.value = 0.14;
        master.connect(comp);
        comp.connect(ctx.destination);
      } else {
        master.connect(ctx.destination);
      }
      noiseBuf = makeNoise(ctx);
      satCurve = makeSatCurve();
      return ctx;
    } catch (e) {
      ctx = null;
      return null;
    }
  }

  function now() { return ctx ? ctx.currentTime : 0; }

  /* 지금 시각(ms) — 클릭음·큰 소리의 선후를 비교하는 데만 씁니다 */
  function nowMs() {
    try {
      if (root.performance && root.performance.now) return root.performance.now();
    } catch (e) {}
    return Date.now();
  }
  /* 앱의 큰 소리가 났다는 표시 — 이 시각 직후의 UI 클릭음은 생략됩니다 */
  function markLoud() { lastLoudAt = nowMs(); }

  /* 🔊 마스터 게인 — 음소거·볼룸을 한 군데서 반영합니다 */
  function applyMaster() {
    if (!master) return;
    try { master.gain.cancelScheduledValues(0); } catch (e) {}
    try { master.gain.value = enabled ? MASTER_GAIN * volume : 0; } catch (e) {}
  }

  /* 팡파르 mp3 를 미리 받아 AudioBuffer 로 디코딩해 둡니다. */
  function loadFanfare() {
    if (fanfareBuf || fanfareLoading) return fanfareLoading;
    var c = ensure();
    if (!c || !root.fetch) return null;
    try {
      fanfareLoading = root.fetch(FANFARE_URL, { cache: 'force-cache' })
        .then(function (res) { return res.arrayBuffer(); })
        .then(function (ab) {
          return new Promise(function (resolve, reject) {
            var p = c.decodeAudioData(ab, function (b) { resolve(b); }, function () { reject(new Error('decode')); });
            if (p && typeof p.then === 'function') p.then(resolve, reject);
          });
        })
        .then(function (buf) {
          fanfareBuf = buf;
          fanfareGain = peakGain(buf, FANFARE_PEAK);   /* 팡파르가 작게 마스터돼 있어도 또렷하게 */
          fanfareLoading = null;
          return buf;
        })
        .catch(function () { fanfareLoading = null; return null; });
    } catch (e) { fanfareLoading = null; }
    return fanfareLoading;
  }
  /* 디코딩이 늦어도 소리는 나도록 <audio> 폴백을 준비합니다 */
  function fanfareAudio() {
    if (fanfareEl) return fanfareEl;
    try {
      var A = root.Audio;
      if (!A) return null;
      fanfareEl = new A(FANFARE_URL);
      fanfareEl.preload = 'auto';
    } catch (e) { fanfareEl = null; }
    return fanfareEl;
  }
  /* result-roll.mp3 를 미리 받아 AudioBuffer 로 디코딩해 둡니다. (결과 연출 시작과 동시에 0ms 재생) */
  function loadRoll() {
    if (rollBuf || rollLoading) return rollLoading;
    var c = ensure();
    if (!c || !root.fetch) return null;
    try {
      rollLoading = root.fetch(ROLL_URL, { cache: 'force-cache' })
        .then(function (res) { return res.arrayBuffer(); })
        .then(function (ab) {
          return new Promise(function (resolve, reject) {
            var p = c.decodeAudioData(ab, function (b) { resolve(b); }, function () { reject(new Error('decode')); });
            if (p && typeof p.then === 'function') p.then(resolve, reject);
          });
        })
        .then(function (buf) { rollBuf = buf; rollLoading = null; return buf; })
        .catch(function () { rollLoading = null; return null; });
    } catch (e) { rollLoading = null; }
    return rollLoading;
  }
  /* 디코딩이 늦어도 소리는 나도록 <audio> 폴백을 준비합니다 */
  function rollAudio() {
    if (rollEl) return rollEl;
    try {
      var A = root.Audio;
      if (!A) return null;
      rollEl = new A(ROLL_URL);
      rollEl.preload = 'auto';
    } catch (e) { rollEl = null; }
    return rollEl;
  }

  /* result-grade.mp3 를 미리 받아 AudioBuffer 로 디코딩해 둡니다. (등급 배지 순간 0ms 재생) */
  function loadGrade() {
    if (gradeBuf || gradeLoading) return gradeLoading;
    var c = ensure();
    if (!c || !root.fetch) return null;
    try {
      gradeLoading = root.fetch(GRADE_URL, { cache: 'force-cache' })
        .then(function (res) { return res.arrayBuffer(); })
        .then(function (ab) {
          return new Promise(function (resolve, reject) {
            var p = c.decodeAudioData(ab, function (b) { resolve(b); }, function () { reject(new Error('decode')); });
            if (p && typeof p.then === 'function') p.then(resolve, reject);
          });
        })
        .then(function (buf) { gradeBuf = buf; gradeLoading = null; return buf; })
        .catch(function () { gradeLoading = null; return null; });
    } catch (e) { gradeLoading = null; }
    return gradeLoading;
  }
  function gradeAudio() {
    if (gradeEl) return gradeEl;
    try {
      var A = root.Audio;
      if (!A) return null;
      gradeEl = new A(GRADE_URL);
      gradeEl.preload = 'auto';
    } catch (e) { gradeEl = null; }
    return gradeEl;
  }

  function loadFail() {
    if (failBuf || failLoading) return failLoading;
    var c = ensure();
    if (!c || !root.fetch) return null;
    try {
      failLoading = root.fetch(FAIL_URL, { cache: 'force-cache' })
        .then(function (res) { return res.arrayBuffer(); })
        .then(function (ab) {
          return new Promise(function (resolve, reject) {
            var p = c.decodeAudioData(ab, function (b) { resolve(b); }, function () { reject(new Error('decode')); });
            if (p && typeof p.then === 'function') p.then(resolve, reject);
          });
        })
        .then(function (buf) { failBuf = buf; failLoading = null; return buf; })
        .catch(function () { failLoading = null; return null; });
    } catch (e) { failLoading = null; }
    return failLoading;
  }
  function failAudio() {
    if (failEl) return failEl;
    try {
      var A = root.Audio;
      if (!A) return null;
      failEl = new A(FAIL_URL);
      failEl.preload = 'auto';
    } catch (e) { failEl = null; }
    return failEl;
  }

  function loadSwipe() {
    if (swipeBuf || swipeLoading) return swipeLoading;
    var c = ensure();
    if (!c || !root.fetch) return null;
    try {
      swipeLoading = root.fetch(SWIPE_URL, { cache: 'force-cache' })
        .then(function (res) { return res.arrayBuffer(); })
        .then(function (ab) {
          return new Promise(function (resolve, reject) {
            var p = c.decodeAudioData(ab, function (b) { resolve(b); }, function () { reject(new Error('decode')); });
            if (p && typeof p.then === 'function') p.then(resolve, reject);
          });
        })
        .then(function (buf) { swipeBuf = buf; swipeLoading = null; return buf; })
        .catch(function () { swipeLoading = null; return null; });
    } catch (e) { swipeLoading = null; }
    return swipeLoading;
  }
  /* 디코딩이 늦어도 소리는 나도록 <audio> 폴백을 준비합니다 */
  function swipeAudio() {
    if (swipeEl) return swipeEl;
    try {
      var A = root.Audio;
      if (!A) return null;
      swipeEl = new A(SWIPE_URL);
      swipeEl.preload = 'auto';
    } catch (e) { swipeEl = null; }
    return swipeEl;
  }
  /* 가장 오래된 스와이프 보이스를 20ms 페이드아웃으로 정리합니다 */
  function fadeSwipeVoice(c, rec) {
    if (!rec) return;
    try {
      var t = c.currentTime;
      rec.g.gain.cancelScheduledValues(t);
      rec.g.gain.setValueAtTime(Math.max(0.0001, rec.g.gain.value), t);
      rec.g.gain.linearRampToValueAtTime(0.0001, t + 0.02);
      rec.src.stop(t + 0.025);
    } catch (e) {}
  }
  /* 미리 디코딩한 스와이프 버퍼를 0ms 지연으로 재생 (연속 넘김은 최근 4개만) */
  function playSwipeBuffer(c) {
    var src, g, rec;
    markLoud();                                      /* 곡 넘김음 — 클릭음과 겹치지 않게 */
    try {
      src = c.createBufferSource();
      src.buffer = swipeBuf;
      /* 연속으로 넘길 때 기계처럼 들리지 않도록 아주 미세한 피치 변주(±3%) */
      src.playbackRate.value = 0.97 + Math.random() * 0.06;
      g = c.createGain();
      g.gain.value = 0.95;
      src.connect(g);
      g.connect(master);
      src.start(0);
    } catch (e) { return false; }
    rec = { src: src, g: g };
    swipeVoices.push(rec);
    src.onended = function () {
      var i = swipeVoices.indexOf(rec);
      if (i >= 0) swipeVoices.splice(i, 1);
    };
    while (swipeVoices.length > SWIPE_MAX_VOICES) fadeSwipeVoice(c, swipeVoices.shift());
    return true;
  }

  /* 난이도 선택음(diff-select.mp3)을 미리 받아 디코딩해 둡니다 */
  function loadDiff() {
    if (diffBuf || diffLoading) return diffLoading;
    var c = ensure();
    if (!c || !root.fetch) return null;
    try {
      diffLoading = root.fetch(DIFF_URL, { cache: 'force-cache' })
        .then(function (res) { return res.arrayBuffer(); })
        .then(function (ab) {
          return new Promise(function (resolve, reject) {
            var p = c.decodeAudioData(ab, function (b) { resolve(b); }, function () { reject(new Error('decode')); });
            if (p && typeof p.then === 'function') p.then(resolve, reject);
          });
        })
        .then(function (buf) { diffBuf = buf; diffLoading = null; return buf; })
        .catch(function () { diffLoading = null; return null; });
    } catch (e) { diffLoading = null; }
    return diffLoading;
  }
  /* 디코딩이 늦어도 소리는 나도록 <audio> 폴백을 준비합니다 */
  function diffAudio() {
    if (diffEl) return diffEl;
    try {
      var A = root.Audio;
      if (!A) return null;
      diffEl = new A(DIFF_URL);
      diffEl.preload = 'auto';
    } catch (e) { diffEl = null; }
    return diffEl;
  }
  function fadeDiffVoice(c, rec) {
    if (!rec) return;
    try {
      var t = c.currentTime;
      rec.g.gain.cancelScheduledValues(t);
      rec.g.gain.setValueAtTime(Math.max(0.0001, rec.g.gain.value), t);
      rec.g.gain.linearRampToValueAtTime(0.0001, t + 0.02);
      rec.src.stop(t + 0.025);
    } catch (e) {}
  }
  /* 미리 디코딩한 난이도 선택음을 0ms 지연으로 재생 (연속 선택은 최근 3개만) */
  function playDiffBuffer(c) {
    var src, g, rec;
    markLoud();                                      /* 난이도 선택음 — 클릭음과 겹치지 않게 */
    try {
      src = c.createBufferSource();
      src.buffer = diffBuf;
      g = c.createGain();
      g.gain.value = 0.95;
      src.connect(g);
      g.connect(master);
      src.start(0);
    } catch (e) { return false; }
    rec = { src: src, g: g };
    diffVoices.push(rec);
    src.onended = function () {
      var i = diffVoices.indexOf(rec);
      if (i >= 0) diffVoices.splice(i, 1);
    };
    while (diffVoices.length > DIFF_MAX_VOICES) fadeDiffVoice(c, diffVoices.shift());
    return true;
  }

  /* kick.wav 를 미리 받아 AudioBuffer 로 디코딩해 둡니다. (첫 타격부터 0ms 재생) */
  function loadKick() {
    if (kickBuf || kickLoading) return kickLoading;
    var c = ensure();
    if (!c || !root.fetch) return null;
    try {
      kickLoading = root.fetch(KICK_URL, { cache: 'force-cache' })
        .then(function (res) { return res.arrayBuffer(); })
        .then(function (ab) {
          return new Promise(function (resolve, reject) {
            var p = c.decodeAudioData(ab, function (b) { resolve(b); }, function () { reject(new Error('decode')); });
            if (p && typeof p.then === 'function') p.then(resolve, reject);
          });
        })
        .then(function (buf) { kickBuf = buf; kickLoading = null; return buf; })
        .catch(function () { kickLoading = null; return null; });
    } catch (e) { kickLoading = null; }
    return kickLoading;
  }
  /* 가장 오래된 타격음 보이스를 25ms 페이드아웃으로 정리합니다 */
  function fadeKickVoice(c, rec) {
    if (!rec) return;
    try {
      var t = c.currentTime;
      rec.g.gain.cancelScheduledValues(t);
      rec.g.gain.setValueAtTime(Math.max(0.0001, rec.g.gain.value), t);
      rec.g.gain.linearRampToValueAtTime(0.0001, t + 0.025);
      rec.src.stop(t + 0.03);
    } catch (e) {}
  }
  /* 미리 디코딩한 버퍼를 0ms 지연으로 재생 (연타 시 최근 3개만 유지) */
  function playKickBuffer(c, p) {
    var src, g, rec;
    markLoud();                                      /* 타격음 — 클릭음과 겹치지 않게 */
    try {
      src = c.createBufferSource();
      src.buffer = kickBuf;
      /* 연타가 기계음처럼 들리지 않도록 아주 미세한 피치 변주(±2%) */
      src.playbackRate.value = 0.98 + Math.random() * 0.04;
      g = c.createGain();
      g.gain.value = clamp(0.9 * (0.7 + 0.3 * p), 0.35, 1.1);
      src.connect(g);
      g.connect(master);
      src.start(0);                     /* 지금 바로 (앞 무음 0ms 파일) */
    } catch (e) { return false; }
    rec = { src: src, g: g };
    kickVoices.push(rec);
    src.onended = function () {
      var i = kickVoices.indexOf(rec);
      if (i >= 0) kickVoices.splice(i, 1);
    };
    while (kickVoices.length > KICK_MAX_VOICES) fadeKickVoice(c, kickVoices.shift());
    return true;
  }

  function tone(o) {
    if (!enabled || bgMuted) return;                 /* 음소거: 새 소리를 아예 만들지 않습니다 */
    markLoud();                                      /* 큰 소리 — 바로 뒤 UI 클릭음은 생략 */
    var c = ensure();
    if (!c) return;
    var t = now() + num(o.delay, 0);
    var osc = c.createOscillator();
    var g = c.createGain();
    osc.type = o.type || 'sine';
    var f = num(o.freq, 440);
    osc.frequency.setValueAtTime(f, t);
    if (o.to && o.to !== f) {
      var glide = num(o.glide, o.dur || 0.2);
      osc.frequency.exponentialRampToValueAtTime(Math.max(20, o.to), t + glide);
    }
    var peak = clamp(num(o.gain, 0.3), 0.0001, 1.5);
    var dur = clamp(num(o.dur, 0.2), 0.02, 4);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + clamp(num(o.attack, 0.008), 0.001, dur * 0.5));
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    var tail = o.filter ? c.createBiquadFilter() : null;
    if (tail) {
      tail.type = o.filter;
      tail.frequency.value = num(o.filterFreq, 1200);
      tail.Q.value = num(o.q, 1);
      osc.connect(tail); tail.connect(g);
    } else {
      osc.connect(g);
    }
    g.connect(master);
    osc.start(t);
    osc.stop(t + dur + 0.05);
  }

  function noise(o) {
    if (!enabled || bgMuted) return;                 /* 음소거: 새 소리를 아예 만들지 않습니다 */
    markLoud();                                      /* 큰 소리 — 바로 뒤 UI 클릭음은 생략 */
    var c = ensure();
    if (!c || !noiseBuf) return;
    var t = now() + num(o.delay, 0);
    var src = c.createBufferSource();
    src.buffer = noiseBuf;
    var f = c.createBiquadFilter();
    f.type = o.filter || 'bandpass';
    f.frequency.setValueAtTime(num(o.freq, 1800), t);
    if (o.to) f.frequency.exponentialRampToValueAtTime(Math.max(60, o.to), t + num(o.dur, 0.1));
    f.Q.value = num(o.q, 0.9);
    var g = c.createGain();
    var peak = clamp(num(o.gain, 0.4), 0.0001, 1.5);
    var dur = clamp(num(o.dur, 0.1), 0.02, 3);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + 0.005);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    src.connect(f); f.connect(g); g.connect(master);
    src.start(t);
    src.stop(t + dur + 0.05);
  }

  /* ---------- 🖱️ UI 클릭음 (v104) ----------
   * 버튼·탭·칩을 누를 때마다 나는 짧고 경쾌한 '톡' 입니다.
   *   1) 맑은 사인 블립 40ms — 귀에 꽂히는 '톡'
   *   2) 고역 노이즈 8ms — 손끝이 닿는 '칙'
   *   3) 아주 여린 2배음 — 반짝하는 기분
   * ▸ master 로 나기므로 🔊 효과음 켜기·끄기와 볼륨을 그대로 따릅니다.
   * ▸ 누를 때마다 피치를 ±4% 흔들어 연타해도 기계음처럼 들리지 않습니다. */
  function playUiClick(weight) {
    var c = ensure();
    if (!c) return false;
    var t = now();
    var w = clamp(num(weight, 1), 0.5, 1.3);
    var f = 1240 * (0.96 + Math.random() * 0.08);
    try {
      /* 1) '톡' — 40ms 안에 사라지는 맑은 사인 */
      var osc = c.createOscillator();
      var g = c.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(f, t);
      osc.frequency.exponentialRampToValueAtTime(f * 0.58, t + 0.038);
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(CLICK_GAIN * w, t + 0.002);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.052);
      osc.connect(g); g.connect(master);
      osc.start(t); osc.stop(t + 0.06);

      /* 2) '칙' — 순간 고역 노이즈 (손끝이 닿는 어택) */
      if (noiseBuf) {
        var n = c.createBufferSource();
        n.buffer = noiseBuf;
        var hp = c.createBiquadFilter();
        hp.type = 'highpass';
        hp.frequency.value = 3600;
        hp.Q.value = 0.7;
        var ng = c.createGain();
        ng.gain.setValueAtTime(0.0001, t);
        ng.gain.exponentialRampToValueAtTime(CLICK_NOISE_GAIN * w, t + 0.0015);
        ng.gain.exponentialRampToValueAtTime(0.0001, t + 0.016);
        n.connect(hp); hp.connect(ng); ng.connect(master);
        n.start(t, Math.random() * 0.2); n.stop(t + 0.02);
      }

      /* 3) 반짝 — 아주 여린 2배음 */
      var osc2 = c.createOscillator();
      var g2 = c.createGain();
      osc2.type = 'triangle';
      osc2.frequency.setValueAtTime(f * 2.02, t);
      g2.gain.setValueAtTime(0.0001, t);
      g2.gain.exponentialRampToValueAtTime(CLICK_SHINE_GAIN * w, t + 0.002);
      g2.gain.exponentialRampToValueAtTime(0.0001, t + 0.03);
      osc2.connect(g2); g2.connect(master);
      osc2.start(t); osc2.stop(t + 0.04);
    } catch (e) { return false; }
    return true;
  }

  var Sfx = {
    init: function () { var ok = !!ensure(); loadFanfare(); loadKick(); loadFail(); loadSwipe(); loadRoll(); loadGrade(); loadDiff(); return ok; },

    unlock: function () {
      var c = ensure();
      if (!c) return;
      var wasRunning = false;
      try { wasRunning = c.state === 'running'; } catch (e) {}
      if (c.state === 'suspended' && c.resume) { try { c.resume(); } catch (e) {} }
      /* 무음 1샘플 재생 — iOS·사파리에서 오디오 잠금을 확실히 푸는 방법 */
      if (!wasRunning) {
        try {
          var b = c.createBuffer(1, 1, c.sampleRate || 22050);
          var s = c.createBufferSource();
          s.buffer = b;
          s.connect(c.destination);
          s.start(0);
        } catch (e) {}
      }
      loadFanfare();          /* 잠금이 풀리면 팡파르 음원도 미리 디코딩 */
      loadKick();             /* 타격음도 미리 디코딩해 첫 타격부터 0ms */
      loadFail();             /* 실패 효과음도 미리 디코딩 */
      loadSwipe();            /* 곡 선택 스와이프음도 미리 디코딩(0ms) */
      loadRoll();             /* 결과 연출 '또로로로롱~' 도 미리 디코딩 */
      loadGrade();            /* 등급 배지 '띠리링~' 도 미리 디코딩 */
      loadDiff();             /* 난이도 선택음도 미리 디코딩(0ms) */
    },

    setEnabled: function (v) {
      enabled = !!v;
      applyMaster();
      if (!enabled) { Sfx.cancelSpeech(); Sfx.stopFanfare(); Sfx.stopResultRoll(); Sfx.stopResultGrade(); }
    },
    /* 🌙 v97 — 화면 밖(바탕화면)으로 나갔을 때 / 돌아왔을 때.
     *   true: 음성·팡파르·결과음·타격음까지 전부 즉시 멈춤 (AudioContext suspend)
     *   false: 다시 소리를 낼 수 있게 풀어 줌 (WebAudio resume) — 음악 재개는 화면 쪽에서 판단 */
    backgroundMute: function (on) {
      bgMuted = !!on;
      if (!bgMuted) {
        if (ctx && ctx.state === 'suspended' && ctx.resume) { try { ctx.resume(); } catch (e) {} }
        return;
      }
      Sfx.cancelSpeech();
      Sfx.stopFanfare();
      Sfx.stopResultRoll();
      Sfx.stopResultGrade();
      [fanfareEl, rollEl, gradeEl, failEl, swipeEl, diffEl].forEach(function (el) {
        if (!el) return;
        try { el.pause(); el.currentTime = 0; el.volume = 1; } catch (e) {}
      });
      kickVoices.length = 0; swipeVoices.length = 0; diffVoices.length = 0;
      if (ctx && ctx.suspend && ctx.state === 'running') { try { ctx.suspend(); } catch (e) {} }
    },
    isBackgroundMuted: function () { return bgMuted; },
    /* 🔊 효과음 볼룸 (0~1) — 0.5 면 절반 크기. 음소거 상태면 그대로 무음 */
    setVolume: function (v) {
      volume = clamp(num(v, 1), 0, 1);
      applyMaster();
    },
    getVolume: function () { return volume; },
    isEnabled: function () { return enabled; },
    /* 진단용: 지금 울리고 있는 타격음 보이스 수 · 파일 준비 여부 */
    kickInfo: function () { return { ready: !!kickBuf, voices: kickVoices.length, max: KICK_MAX_VOICES }; },

    /* 💿 곡 선택 스와이프 — 사용자가 고른 heavy '위잉-칙!' swipe.mp3 를 0ms로 재생.
     * 아직 디코딩 전/실패하면 <audio> 폴백으로 바로 내고, 그것도 안 되면 조용히 넘어갑니다. */
    swipe: function () {
      if (!enabled || bgMuted) return false;                 /* 음소거면 무음 */
      markLoud();
      var c = ensure();
      if (c && swipeBuf) { if (playSwipeBuffer(c)) return true; }
      else if (c) loadSwipe();
      var el = swipeAudio();
      if (el) {
        try {
          el.currentTime = 0;
          el.volume = 1;
          var p = el.play();
          if (p && p.catch) p.catch(function () {});
          return true;
        } catch (e) {}
      }
      return false;
    },
    swipeInfo: function () { return { ready: !!swipeBuf, dur: swipeBuf ? Math.round(swipeBuf.duration * 1000) : 0, voices: swipeVoices.length, max: SWIPE_MAX_VOICES }; },

    /* 🟢🔵🔴 난이도 선택 — 쉬움·중간·어려움(1·2·3 키)을 누를 때마다 diff-select.mp3 를 0ms로 재생.
     * 음소거(Sfx.setEnabled(false))면 조용히 넘어갑니다. */
    diffSelect: function () {
      if (!enabled || bgMuted) return false;                 /* 음소거면 무음 */
      markLoud();
      var c = ensure();
      if (c && diffBuf) { if (playDiffBuffer(c)) return true; }
      else if (c) { loadDiff(); }
      var el = diffAudio();
      if (el) {
        try {
          el.currentTime = 0;
          el.volume = 1;
          var p = el.play();
          if (p && p.catch) p.catch(function () {});
          return true;
        } catch (e) {}
      }
      return false;
    },
    diffSelectInfo: function () { return { ready: !!diffBuf, dur: diffBuf ? Math.round(diffBuf.duration * 1000) : 0, voices: diffVoices.length, max: DIFF_MAX_VOICES }; },

    /* 🎵 결과 연출 '또로로로롱~' — 사용자가 보내 준 result-roll.mp3(1.66초)를 0ms로 재생.
     * ▸ v80: 집계 연출이 2.8초로 길어지면서, 1.66초 짜리 클립이 중간에 끊기고 침묵하던 문제가 있었습니다.
     *   이제 loop 로 이어서 재생해 집계가 끝날 때까지 '또로로롱~'이 계속 깔립니다(등급 순간 140ms 페이드아웃). */
    resultRoll: function (opts) {
      if (!enabled || bgMuted) return false;                 /* 음소거면 무음 */
      var loop = !(opts && opts.once === true);   /* 기본은 반복 — 긴 집계 동안 끊김 없음 */
      markLoud();
      Sfx.stopResultRoll();
      var c = ensure();
      if (c && rollBuf) {
        try {
          var src = c.createBufferSource();
          src.buffer = rollBuf;
          src.loop = loop;
          var g = c.createGain();
          g.gain.value = 1;
          src.connect(g);
          g.connect(master);
          src.start(0);
          rollSrc = src;
          rollGain = g;
          src.onended = function () {
            if (rollSrc === src) { rollSrc = null; rollGain = null; }
          };
          return true;
        } catch (e) {}
      } else if (c) { loadRoll(); }
      var el = rollAudio();
      if (el) {
        try {
          el.loop = loop;
          el.currentTime = 0;
          el.volume = 1;
          var p = el.play();
          if (p && p.catch) p.catch(function () {});
          return true;
        } catch (e) {}
      }
      return false;
    },
    /* '또로로로롱~' 을 sec 초 동안 부드럽게 줄이며 멈춤니다 (팡파르가 박히는 순간용).
     * ▸ 파형을 뚝 끊으면 '팟' 하는 잡음이 생기고, 팡파르 첫 소리와 겹쳐 들립니다.
     * ▸ gain 램프로 0 에 가깝게 내려 주면 끊김 없이 팡파르가 주인공이 됩니다. */
    duckResultRoll: function (sec) {
      var d = clamp(num(sec, 0.14), 0.02, 1);
      var c = ctx;
      if (c && rollSrc) {
        try {
          var t = c.currentTime;
          if (rollGain) {
            rollGain.gain.cancelScheduledValues(t);
            rollGain.gain.setValueAtTime(Math.max(0.0001, rollGain.gain.value), t);
            rollGain.gain.exponentialRampToValueAtTime(0.0001, t + d);
          }
          rollSrc.stop(t + d + 0.02);
          return true;
        } catch (e) {}
      }
      if (rollEl) {
        /* <audio> 폴백 — 볼륨을 짧게 내리고 정지 */
        try {
          var el = rollEl;
          var v0 = el.volume;
          var steps = 4, k = 0;
          var iv = setInterval(function () {
            k++;
            try { el.volume = Math.max(0, v0 * (1 - k / steps)); } catch (e) {}
            if (k >= steps) {
              clearInterval(iv);
              try { el.pause(); el.currentTime = 0; el.volume = 1; } catch (e) {}
            }
          }, Math.max(16, Math.round((d * 1000) / steps)));
          return true;
        } catch (e) {}
      }
      Sfx.stopResultRoll();
      return false;
    },
    stopResultRoll: function () {
      if (rollSrc) { try { rollSrc.stop(0); } catch (e) {} rollSrc = null; }
      rollGain = null;
      if (rollEl) { try { rollEl.pause(); rollEl.currentTime = 0; rollEl.volume = 1; } catch (e) {} }
    },
    resultRollInfo: function () {
      return { ready: !!rollBuf, dur: rollBuf ? Math.round(rollBuf.duration * 1000) : 0, playing: !!rollSrc,
        loop: !!(rollSrc && rollSrc.loop) || !!(rollEl && rollEl.loop && !rollEl.paused),
        gain: rollGain ? rollGain.gain.value : 0 };
    },

    /* 🏅 등급 배지 '띠리링~' — S/A/B/C/D 가 '쾅' 박히는 순간 0ms로 재생합니다.
     * ▸ 점수 합산은 resultRoll(또로로롱~), 등급은 resultGrade(띠리링~) 로 자리가 나뉩니다 (v79). */
    resultGrade: function () {
      if (!enabled || bgMuted) return false;                 /* 음소거면 무음 */
      markLoud();
      Sfx.stopResultGrade();
      var c = ensure();
      if (c && gradeBuf) {
        try {
          var src = c.createBufferSource();
          src.buffer = gradeBuf;
          var g = c.createGain();
          g.gain.value = 1;
          src.connect(g);
          g.connect(master);
          src.start(0);
          gradeSrc = src;
          gradeGain = g;
          src.onended = function () {
            if (gradeSrc === src) { gradeSrc = null; gradeGain = null; }
          };
          return true;
        } catch (e) {}
      } else if (c) { loadGrade(); }
      var el = gradeAudio();
      if (el) {
        try {
          el.currentTime = 0;
          el.volume = 1;
          var p = el.play();
          if (p && p.catch) p.catch(function () {});
          return true;
        } catch (e) {}
      }
      return false;
    },
    stopResultGrade: function () {
      if (gradeSrc) { try { gradeSrc.stop(0); } catch (e) {} gradeSrc = null; }
      gradeGain = null;
      if (gradeEl) { try { gradeEl.pause(); gradeEl.currentTime = 0; gradeEl.volume = 1; } catch (e) {} }
    },
    resultGradeInfo: function () {
      return { ready: !!gradeBuf, dur: gradeBuf ? Math.round(gradeBuf.duration * 1000) : 0, playing: !!gradeSrc };
    },
    /* 검증·외부 호출용 이름 별칭 (v79 요구사항의 playResultRoll / playResultGrade) */
    playResultRoll: function () { return Sfx.resultRoll(); },
    playResultGrade: function () { return Sfx.resultGrade(); },
    setVoice: function (v) { voiceOn = !!v; if (!voiceOn) Sfx.cancelSpeech(); },
    isVoice: function () { return voiceOn; },
    get state() { return ctx ? ctx.state : 'none'; },

    /* 미트 타격음 — 사용자가 고른 kick.wav(앞 무음 0ms)를 미리 디코딩해 즉시 재생합니다.
     * 아직 디코딩 전이거나 실패했을 때만 아래 합성 타격음으로 대신합니다. */
    hit: function (power) {
      if (!enabled) return;
      var c = ensure();
      if (!c) return;
      var p = clamp(num(power, 1), 0.55, 1.45);
      if (kickBuf) { if (playKickBuffer(c, p)) return; }
      else loadKick();                  /* 아직이면 지금이라도 받아 둡니다 */
      // 연타 시 기계음처럼 들리지 않도록 타격마다 미세한 자연 변주(±7%)
      var v = 0.93 + Math.random() * 0.14;
      var t = now();

      // 타격 전용 소프트 새추레이션(두툼하고 실감나는 펀치감)
      var bus = c.createGain();
      bus.gain.value = 1.0;
      if (c.createWaveShaper && satCurve) {
        var ws = c.createWaveShaper();
        ws.curve = satCurve;
        ws.oversample = '2x';
        bus.connect(ws);
        ws.connect(master);
      } else {
        bus.connect(master);
      }

      // 1) 미트 내부 공기 압축 '퍽!' (초단기 바디 임팩트, 전자음 피치 슬라이드 제거)
      var body = c.createOscillator();
      var bodyG = c.createGain();
      body.type = 'sine';
      body.frequency.setValueAtTime(165 * v, t);
      body.frequency.exponentialRampToValueAtTime(58, t + 0.045);
      bodyG.gain.setValueAtTime(0.001, t);
      bodyG.gain.linearRampToValueAtTime(1.15 * p, t + 0.002);
      bodyG.gain.exponentialRampToValueAtTime(0.001, t + 0.07);
      body.connect(bodyG); bodyG.connect(bus);
      body.start(t); body.stop(t + 0.08);

      // 2) 미트 몸통 타격 노이즈 '퍽' (220~420Hz 중저역대 공기 울림)
      if (noiseBuf) {
        var nLow = c.createBufferSource();
        nLow.buffer = noiseBuf;
        var fLow = c.createBiquadFilter();
        fLow.type = 'bandpass';
        fLow.frequency.setValueAtTime(360 * v, t);
        fLow.frequency.exponentialRampToValueAtTime(180, t + 0.06);
        fLow.Q.value = 0.85;
        var gLow = c.createGain();
        gLow.gain.setValueAtTime(0.001, t);
        gLow.gain.linearRampToValueAtTime(1.35 * p, t + 0.002);
        gLow.gain.exponentialRampToValueAtTime(0.001, t + 0.065);
        nLow.connect(fLow); fLow.connect(gLow); gLow.connect(bus);
        nLow.start(t, Math.random() * 0.2); nLow.stop(t + 0.075);

        // 3) 가죽 표면 마찰 '짝!' 스냅 (2200~3400Hz 고역대 어택)
        var nSnap = c.createBufferSource();
        nSnap.buffer = noiseBuf;
        var fSnap = c.createBiquadFilter();
        fSnap.type = 'bandpass';
        fSnap.frequency.setValueAtTime(2700 * v * (0.9 + 0.1 * p), t);
        fSnap.frequency.exponentialRampToValueAtTime(1350, t + 0.038);
        fSnap.Q.value = 0.7;
        var gSnap = c.createGain();
        gSnap.gain.setValueAtTime(0.001, t);
        gSnap.gain.linearRampToValueAtTime(1.25 * p, t + 0.001);
        gSnap.gain.exponentialRampToValueAtTime(0.001, t + 0.042);
        nSnap.connect(fSnap); fSnap.connect(gSnap); gSnap.connect(bus);
        nSnap.start(t, Math.random() * 0.2); nSnap.stop(t + 0.05);

        // 4) 도장 공간감(짧은 잔향 꼬리)
        var nRoom = c.createBufferSource();
        nRoom.buffer = noiseBuf;
        var fRoom = c.createBiquadFilter();
        fRoom.type = 'lowpass';
        fRoom.frequency.value = 950;
        var gRoom = c.createGain();
        gRoom.gain.setValueAtTime(0.001, t + 0.01);
        gRoom.gain.linearRampToValueAtTime(0.28 * p, t + 0.018);
        gRoom.gain.exponentialRampToValueAtTime(0.001, t + 0.11);
        nRoom.connect(fRoom); fRoom.connect(gRoom); gRoom.connect(master);
        nRoom.start(t, Math.random() * 0.2); nRoom.stop(t + 0.12);
      }
    },
    softHit: function () {
      if (!enabled) return;
      tone({ type: 'sine', freq: 320, to: 180, dur: 0.09, gain: 0.28 });
      noise({ freq: 2400, dur: 0.04, gain: 0.14 });
    },

    /* 카운트다운 비프 */
    beep: function (freq, dur, gain) {
      if (!enabled) return;
      tone({ type: 'square', freq: num(freq, 880), dur: num(dur, 0.12), gain: num(gain, 0.22), attack: 0.005 });
    },
    countdown: function (step) {
      if (!enabled) return;
      var n = num(step, 3);
      tone({ type: 'triangle', freq: n <= 1 ? 1046 : 700, dur: 0.16, gain: 0.32 });
      tone({ type: 'sine', freq: n <= 1 ? 1568 : 1400, dur: 0.1, gain: 0.1 });
    },
    /* 끝나기 5초 전 카운트다운 (5·4·3·2·1) — 숫자가 줄수록 조금씩 높아집니다 */
    finalCountdown: function (step) {
      if (!enabled) return;
      var n = clamp(num(step, 5), 1, 5);
      var base = 620 + (5 - n) * 90;
      tone({ type: 'triangle', freq: base, dur: 0.15, gain: 0.34 });
      tone({ type: 'sine', freq: base * 2, dur: 0.09, gain: 0.1 });
      if (n <= 1) tone({ type: 'triangle', freq: 1244, dur: 0.26, gain: 0.3, delay: 0.02 });
    },
    go: function () {
      if (!enabled) return;
      noise({ freq: 900, to: 4000, dur: 0.18, gain: 0.28, filter: 'highpass' });
      tone({ type: 'triangle', freq: 523, dur: 0.16, gain: 0.3, delay: 0.02 });
      tone({ type: 'triangle', freq: 784, dur: 0.2, gain: 0.3, delay: 0.08 });
      tone({ type: 'triangle', freq: 1046, dur: 0.3, gain: 0.34, delay: 0.16 });
    },

    /* 휘슬 (시작/종료) */
    whistleStart: function () {
      if (!enabled) return;
      tone({ type: 'sine', freq: 1500, to: 2300, dur: 0.28, gain: 0.24, glide: 0.2 });
      tone({ type: 'sine', freq: 1560, to: 2380, dur: 0.26, gain: 0.12, delay: 0.01 });
      noise({ freq: 3000, dur: 0.22, gain: 0.08, filter: 'highpass' });
    },
    whistleEnd: function () {
      if (!enabled) return;
      tone({ type: 'sine', freq: 2200, to: 1400, dur: 0.22, gain: 0.26, glide: 0.2 });
      whistleBlast(0.26);
    },

    /* 종료 버저 */
    buzzer: function () {
      if (!enabled) return;
      tone({ type: 'square', freq: 120, dur: 0.55, gain: 0.35, filter: 'lowpass', filterFreq: 900 });
      tone({ type: 'square', freq: 124, dur: 0.55, gain: 0.25, filter: 'lowpass', filterFreq: 900, delay: 0.02 });
      noise({ freq: 300, dur: 0.4, gain: 0.16, filter: 'lowpass' });
    },

    /* ⏰ TIME OVER — 심판 호루라기 '삑-!' (v97)
     *   높은 휘슬(2.9~3.2kHz)에 빠른 떨림(콩 완두알 트릴)을 얹어 진짜 호루라기처럼,
     *   끝에 공기가 빠지는 '쉬익' 을 붙입니다. 바로 뒤에 '타임오버!' 음성이 이어집니다. */
    timeoverWhistle: function () {
      if (!enabled || bgMuted) return false;
      for (var i = 0; i < 7; i++) {
        tone({ type: 'sine', freq: 2880 + (i % 2) * 230, to: 3120, dur: 0.055, gain: 0.2, glide: 0.045, delay: i * 0.048 });
      }
      tone({ type: 'sine', freq: 3100, to: 2350, dur: 0.3, gain: 0.2, glide: 0.26, delay: 0.33 });
      noise({ freq: 3200, to: 1500, dur: 0.34, gain: 0.06, filter: 'bandpass', q: 5, delay: 0.3 });
      return true;
    },

    /* 승리 팡파르 — 사용자가 고른 fanfare.mp3 를 0ms 딜레이로 즉시 재생
     * ▸ v72: 음원이 작게 마스터돼 있어도 또렷하게 들리도록 최대 진폭을 0.9 로 맞춤 게인(fanfareGain)을 씁니다. */
    fanfare: function (winner) {
      if (!enabled || bgMuted) return false;           /* 음소거면 무음 */
      markLoud();
      var c = ensure();
      if (c) {
        if (fanfareBuf) {
          try {
            var src = c.createBufferSource();
            src.buffer = fanfareBuf;
            var g = c.createGain();
            g.gain.value = fanfareGain;
            src.connect(g);
            g.connect(master);
            src.start(0);                   /* 즉시 */
            fanfareSrc = src;
            src.onended = function () { if (fanfareSrc === src) fanfareSrc = null; };
            return true;
          } catch (e) {}
        } else {
          loadFanfare();                    /* 아직 디코딩 전이면 지금이라도 받아 둡니다 */
        }
      }
      /* 디코딩 전/실패: <audio> 폴백으로라도 바로 */
      var el = fanfareAudio();
      if (el) {
        try {
          el.currentTime = 0;
          el.volume = 1;                    /* <audio> 볼륨은 1 이 상한 — 보정은 디코딩한 버퍼에서만 */
          var p = el.play();
          if (p && p.catch) p.catch(function () {});
          return true;
        } catch (e) {}
      }
      return false;
    },
    fanfareInfo: function () {
      return {
        ready: !!fanfareBuf, dur: fanfareBuf ? Math.round(fanfareBuf.duration * 1000) : 0,
        gain: fanfareGain, peak: peakGain(fanfareBuf, FANFARE_PEAK), playing: !!fanfareSrc
      };
    },
    stopFanfare: function () {
      if (fanfareSrc) { try { fanfareSrc.stop(0); } catch (e) {} fanfareSrc = null; }
      if (fanfareEl) { try { fanfareEl.pause(); fanfareEl.currentTime = 0; } catch (e) {} }
    },
    tieSignal: function () {
      if (!enabled) return;
      tone({ type: 'square', freq: 880, dur: 0.14, gain: 0.26 });
      tone({ type: 'square', freq: 660, dur: 0.14, gain: 0.26, delay: 0.16 });
      tone({ type: 'square', freq: 880, dur: 0.14, gain: 0.26, delay: 0.32 });
      tone({ type: 'square', freq: 660, dur: 0.3, gain: 0.24, delay: 0.48 });
    },
    tiebreakStart: function () {
      if (!enabled) return;
      tone({ type: 'sawtooth', freq: 300, to: 1200, dur: 0.5, gain: 0.2, glide: 0.4 });
      tone({ type: 'triangle', freq: 880, dur: 0.2, gain: 0.24, delay: 0.3 });
      tone({ type: 'triangle', freq: 1174, dur: 0.3, gain: 0.26, delay: 0.45 });
    },
    /* 주자 완주 → 다음 주자 교대 (밝게 올라가는 종소리) */
    runnerDone: function () {
      if (!enabled) return;
      var notes = [880, 1108.73, 1318.51, 1760];
      for (var i = 0; i < notes.length; i++) {
        tone({ type: 'triangle', freq: notes[i], dur: 0.16, gain: 0.24, delay: i * 0.075 });
        tone({ type: 'sine', freq: notes[i] * 2, dur: 0.1, gain: 0.07, delay: i * 0.075 });
      }
      tone({ type: 'triangle', freq: 1760, dur: 0.32, gain: 0.22, delay: 0.3 });
      noise({ freq: 6000, dur: 0.24, gain: 0.045, filter: 'highpass', delay: 0.3 });
    },
    /* 룰렛이 한 칸 넘어갈 때의 가벼운 '틱' (주파수·크기를 살짝 바꿀 수 있습니다) */
    tick: function (freq, gain) {
      if (!enabled) return;
      tone({ type: 'square', freq: num(freq, 1600), dur: 0.03, gain: num(gain, 0.09) });
    },

    /* 🖱️ v104 — UI 클릭음. 버튼·탭·칩을 누를 때 '톡' (음소거면 무음).
     *   weight: 1 = 보통, 0.8 = 작은 칩, 1.15 = 큰 버튼 */
    click: function (weight) {
      if (!enabled || bgMuted) return false;
      if (!playUiClick(weight)) return false;
      clickLog.played++;
      clickLog.lastAt = nowMs();
      clickLog.lastReason = '';
      return true;
    },
    /* 🔊 v105 — 마스터 게인·리미터 진단 (검증용) */
    audioInfo: function () {
      return {
        masterGain: MASTER_GAIN, volume: volume, enabled: enabled,
        limiter: { threshold: LIMIT_THRESHOLD, knee: LIMIT_KNEE, ratio: LIMIT_RATIO },
        clickGain: CLICK_GAIN, state: ctx ? ctx.state : 'none', bgMuted: bgMuted
      };
    },
    /* 진단용 — 클릭음이 몇 번 났고/생략됐는지 */
    clickInfo: function () {
      return {
        played: clickLog.played,
        skipped: clickLog.skipped,
        lastAt: clickLog.lastAt,
        lastReason: clickLog.lastReason,
        lastTarget: clickLog.lastTarget,
        enabled: enabled,
        muted: bgMuted,
        volume: volume,
        skipMs: CLICK_SKIP_MS
      };
    },
    /* ---------- 🎈 풍선 터트리기 ---------- */
    /* 풍선 '빵!/펑!' — 진짜 고무풍선이 터지는 소리 (v97)
     *   1) 짧은 화이트노이즈 버스트 — 공기가 '빵' 하고 터지는 부분
     *   2) 저음 펀치 — 배에 '퍽' 하고 오는 힘
     *   3) 빠른 피치 하강 — 고무가 쫘아악 찢어지는 잔향
     * pitch(0~1)로 풍선 점수마다 조금씩 다르게 해서 연타해도 지겹지 않게 합니다. */
    pop: function (pitch) {
      if (!enabled || bgMuted) return;
      var p = clamp(num(pitch, 0.5), 0, 1);
      /* 1) 터지는 순간의 '빵!' — 넓은 대역 노이즈가 순식간에 낮게 내려앉습니다 */
      noise({ freq: 2300 + p * 1100, to: 260, dur: 0.075, gain: 0.34, filter: 'bandpass', q: 0.7 });
      noise({ freq: 6000, dur: 0.035, gain: 0.12, filter: 'highpass' });
      /* 2) 저음 펀치 — 가슴에 오는 '퍽' */
      tone({ type: 'sine', freq: 168 + p * 46, to: 58, dur: 0.15, gain: 0.28, glide: 0.09 });
      /* 3) 고무가 찢어지는 빠른 피치 하강 */
      tone({ type: 'square', freq: 1500 + p * 500, to: 190, dur: 0.1, gain: 0.11, glide: 0.08, filter: 'lowpass', filterFreq: 4200 });
      /* 4) 작은 '칩' 잔향 — 터진 조각이 흩어지는 느낌 */
      noise({ freq: 5200, dur: 0.05, gain: 0.07, filter: 'highpass', delay: 0.03 });
    },
    /* 화살 발사 '슉!' */
    arrowShot: function () {
      if (!enabled) return;
      noise({ freq: 900, to: 4200, dur: 0.1, gain: 0.2, filter: 'highpass' });
      tone({ type: 'sawtooth', freq: 380, to: 90, dur: 0.09, gain: 0.1 });
    },
    /* 💣 폭탄 경고음 — 화면이 빨갛게 번쩍일 때 나는 '삐- 삐- 붕' */
    bombWarn: function () {
      if (!enabled) return;
      tone({ type: 'square', freq: 300, to: 208, dur: 0.16, gain: 0.3, filter: 'lowpass', filterFreq: 1500 });
      tone({ type: 'square', freq: 244, to: 164, dur: 0.16, gain: 0.3, filter: 'lowpass', filterFreq: 1500, delay: 0.2 });
      tone({ type: 'sawtooth', freq: 130, dur: 0.4, gain: 0.2, filter: 'lowpass', filterFreq: 700, delay: 0.02 });
      noise({ freq: 420, dur: 0.34, gain: 0.15, filter: 'lowpass' });
    },
    /* 🏹 3발 화살 아이템 — 반짝 올라가는 4음 */
    tripleGet: function () {
      if (!enabled) return;
      var notes = [784, 988, 1175, 1568];
      for (var i = 0; i < notes.length; i++) {
        tone({ type: 'triangle', freq: notes[i], dur: 0.13, gain: 0.22, delay: i * 0.06 });
        tone({ type: 'sine', freq: notes[i] * 2, dur: 0.08, gain: 0.06, delay: i * 0.06 });
      }
    },
    /* 🎯 유도 화살 아이템 — 부드럽게 감기는 상승음 + 정량한 배음 */    guideGet: function () {
      if (!enabled) return;
      tone({ type: 'sine', freq: 660, to: 1180, dur: 0.26, gain: 0.2, glide: 0.22 });
      tone({ type: 'triangle', freq: 990, to: 1760, dur: 0.3, gain: 0.12, glide: 0.26, delay: 0.05 });
      tone({ type: 'sine', freq: 1320, dur: 0.12, gain: 0.08, delay: 0.26 });
    },
    /* ⚡ 속사 아이템 — 빠른 연타 느낌의 짧은 3음 */
    rapidGet: function () {
      if (!enabled) return;
      var notes = [880, 1174, 1318, 1760];
      for (var i = 0; i < notes.length; i++) {
        tone({ type: 'square', freq: notes[i], dur: 0.06, gain: 0.16, delay: i * 0.045 });
      }
      tone({ type: 'triangle', freq: 1760, dur: 0.18, gain: 0.1, delay: 0.19 });
    },
    /* 🔍 대왕 풍선 아이템 (v107) — 풍선이 '부풀어 오르는' 느낌의 낮은 글라이드 상승음 */
    bigGet: function () {
      if (!enabled) return;
      tone({ type: 'sine', freq: 392, to: 784, dur: 0.34, gain: 0.22, glide: 0.3 });
      tone({ type: 'triangle', freq: 588, to: 1176, dur: 0.36, gain: 0.12, glide: 0.32, delay: 0.04 });
      tone({ type: 'sine', freq: 1568, dur: 0.14, gain: 0.09, delay: 0.34 });
      noise({ freq: 520, dur: 0.22, gain: 0.06, filter: 'lowpass' });
    },
    /* ⚡ 속도업 — 빨라지는 느낌의 상승음 */
    speedUp: function () {
      if (!enabled) return;
      tone({ type: 'sawtooth', freq: 260, to: 1240, dur: 0.42, gain: 0.2, glide: 0.36 });
      tone({ type: 'square', freq: 520, to: 1660, dur: 0.3, gain: 0.12, glide: 0.26, delay: 0.06 });
    },
    /* ⏰ 시간 감소 폭탄 '뚜뚜-' */
    timeBomb: function () {
      if (!enabled) return;
      tone({ type: 'triangle', freq: 900, dur: 0.09, gain: 0.26 });
      tone({ type: 'triangle', freq: 700, dur: 0.12, gain: 0.26, delay: 0.11 });
      tone({ type: 'square', freq: 150, dur: 0.24, gain: 0.18, filter: 'lowpass', filterFreq: 800, delay: 0.02 });
    },
    /* 순위별 결과 연출 — 1등은 사용자가 고른 팡파르(아주 화려), 2등은 그보다 가볍게, 3등은 더 가볍게, 4등 이하는 종료음 */
    cheer: function (place) {
      if (!enabled || bgMuted) return false;
      var p = Math.max(1, Math.round(num(place, 4)));
      if (p === 1) {
        Sfx.fanfare();
        tone({ type: 'triangle', freq: 1046, dur: 0.3, gain: 0.18, delay: 0.9 });
        tone({ type: 'triangle', freq: 1568, dur: 0.4, gain: 0.16, delay: 1.0 });
        return true;
      }
      if (p === 2) {
        var up2 = [784, 988, 1175, 1568];
        for (var i = 0; i < up2.length; i++) {
          tone({ type: 'triangle', freq: up2[i], dur: 0.16, gain: 0.22, delay: i * 0.11 });
          tone({ type: 'sine', freq: up2[i] * 2, dur: 0.1, gain: 0.06, delay: i * 0.11 });
        }
        noise({ freq: 6000, dur: 0.4, gain: 0.05, filter: 'highpass', delay: 0.1 });
        return true;
      }
      if (p === 3) {
        var up3 = [659, 880];
        for (var j = 0; j < up3.length; j++) {
          tone({ type: 'triangle', freq: up3[j], dur: 0.15, gain: 0.2, delay: j * 0.12 });
        }
        return true;
      }
      /* 4등 이하 — 가벼운 종료음 */
      tone({ type: 'triangle', freq: 523, dur: 0.18, gain: 0.2 });
      tone({ type: 'sine', freq: 392, dur: 0.28, gain: 0.16, delay: 0.14 });
      return false;
    },
    /* 랭킹 한 칸이 올라올 때 '톡' */
    climbTick: function (step) {
      if (!enabled) return;
      var n = Math.max(0, Math.round(num(step, 0)));
      tone({ type: 'square', freq: 900 + Math.min(10, n) * 70, dur: 0.045, gain: 0.1 });
    },
    /* ---------- 🎵 리듬 결과 연출 (펌프 잇 업식 순차 공개) ---------- */
    /* '탁!' — 한 줄이 튀어나올 때의 청량하고 단단한 아케이드 타격음.
     * 줄마다 반음씩 올라가서 아래로 갈수록 기분 좋게 쌓입니다. */
    revealTick: function (step) {
      if (!enabled) return;
      var n = clamp(num(step, 0), 0, 8);
      var base = 784 * Math.pow(2, n / 12);
      noise({ freq: 4600, to: 2400, dur: 0.032, gain: 0.30, filter: 'highpass', q: 0.7 });
      tone({ type: 'square', freq: base, to: base * 0.5, dur: 0.05, gain: 0.19, glide: 0.035 });
      tone({ type: 'sine', freq: base * 2, dur: 0.045, gain: 0.10 });
      /* 두툼한 몸통 — '탁!' 의 무게 */
      tone({ type: 'sine', freq: 195, to: 74, dur: 0.1, gain: 0.30, glide: 0.075 });
    },
    /* '또로로로롱~' 은 사용자가 보내 준 result-roll.mp3 가 맡습니다 (위 resultRoll). */
    /* 등급 배지 '쾅!' — 서브 베이스 임팩트 + S/A/B/C 는 밝은 팡파르 화음, D 는 가라앉는 화음 */
    revealSlam: function (grade) {
      if (!enabled) return;
      var g = String(grade || 'A').toUpperCase();
      var good = (g === 'S' || g === 'A' || g === 'B' || g === 'C');
      tone({ type: 'sine', freq: 155, to: 38, dur: 0.46, gain: 0.62, glide: 0.38 });
      tone({ type: 'triangle', freq: 92, to: 34, dur: 0.5, gain: 0.32, glide: 0.42 });
      noise({ freq: 520, to: 90, dur: 0.24, gain: 0.32, filter: 'lowpass' });
      noise({ freq: 3800, dur: 0.045, gain: 0.24, filter: 'highpass' });
      if (good) {
        var sets = {
          S: [523.25, 659.25, 783.99, 1046.5],
          A: [523.25, 659.25, 783.99],
          B: [493.88, 587.33, 739.99],
          C: [440, 554.37, 659.25]
        };
        var notes = sets[g] || sets.A;
        for (var i = 0; i < notes.length; i++) {
          tone({ type: 'triangle', freq: notes[i], dur: 0.44 - i * 0.05, gain: 0.30 - i * 0.025, delay: 0.05 + i * 0.08 });
          tone({ type: 'sine', freq: notes[i] * 2, dur: 0.18, gain: 0.085, delay: 0.05 + i * 0.08 });
        }
        if (g === 'S') tone({ type: 'triangle', freq: 1568, dur: 0.8, gain: 0.22, delay: 0.4 });
      } else {
        /* D — 극적으로 가라앉는 단조 화음 */
        tone({ type: 'sawtooth', freq: 220, to: 110, dur: 0.85, gain: 0.22, glide: 0.72, filter: 'lowpass', filterFreq: 1500 });
        tone({ type: 'triangle', freq: 164.81, to: 82.41, dur: 0.9, gain: 0.22, glide: 0.78 });
        tone({ type: 'sine', freq: 65.41, dur: 1.05, gain: 0.28, delay: 0.12 });
      }
    },

    /* 메달 반짝임 (2·3등이 룰렛에서 멈출 때) */
    shine: function () {
      if (!enabled) return;
      tone({ type: 'triangle', freq: 1568, dur: 0.16, gain: 0.16 });
      tone({ type: 'sine', freq: 2093, dur: 0.2, gain: 0.1, delay: 0.05 });
      tone({ type: 'sine', freq: 2637, dur: 0.26, gain: 0.075, delay: 0.11 });
    },
    miss: function () {
      if (!enabled) return;
      tone({ type: 'sawtooth', freq: 300, to: 120, dur: 0.22, gain: 0.18 });
    },
    /* 실패(시간 초과) — 사용자가 고른 브라스 fail.mp3 재생 (폴백: 하강음) */
    fail: function () {
      if (!enabled || bgMuted) return false;
      markLoud();
      var c = ensure();
      if (c) {
        if (failBuf) {
          try {
            var src = c.createBufferSource();
            src.buffer = failBuf;
            var g = c.createGain();
            g.gain.value = 1;
            src.connect(g);
            g.connect(master);
            src.start(0);
            return true;
          } catch (e) {}
        } else {
          loadFail();
        }
      }
      var el = failAudio();
      if (el) {
        try {
          el.currentTime = 0;
          el.volume = 1;
          var p = el.play();
          if (p && p.catch) p.catch(function () {});
          return true;
        } catch (e) {}
      }
      tone({ type: 'triangle', freq: 392, to: 330, dur: 0.24, gain: 0.22 });
      tone({ type: 'triangle', freq: 311, to: 262, dur: 0.28, gain: 0.22, delay: 0.2 });
      tone({ type: 'sine', freq: 196, to: 147, dur: 0.6, gain: 0.18, delay: 0.46 });
      noise({ freq: 700, dur: 0.24, gain: 0.05, filter: 'lowpass', delay: 0.46 });
      return true;
    },

    /* ---------- 음성 ---------- */
    _voices: function () {
      if (!root.speechSynthesis || !root.speechSynthesis.getVoices) return [];
      try { return root.speechSynthesis.getVoices() || []; } catch (e) { return []; }
    },
    pickVoice: function () {
      if (koVoice) return koVoice;
      var list = Sfx._voices();
      for (var i = 0; i < list.length; i++) {
        var v = list[i];
        if (v && /^ko/i.test(v.lang || '')) {
          if (/Yuna|유나|Korean|한국/i.test(v.name || '') || !koVoice) { koVoice = v; if (/Yuna/i.test(v.name || '')) break; }
        }
      }
      return koVoice;
    },
    speak: function (text, opts) {
      opts = opts || {};
      if (!enabled || !voiceOn || bgMuted || !text) return false;   /* 음소거·화면 밖이면 음성도 내지 않습니다 */
      var ss = root.speechSynthesis;
      if (!ss || typeof root.SpeechSynthesisUtterance !== 'function') return false;
      try {
        var wasBusy = !!(ss.speaking || ss.pending);
        if (opts.interrupt !== false) ss.cancel();
        var u = new root.SpeechSynthesisUtterance(String(text));
        u.lang = 'ko-KR';
        var v = Sfx.pickVoice();
        if (v) u.voice = v;
        u.rate = num(opts.rate, 1.05);
        u.pitch = num(opts.pitch, 1);
        u.volume = num(opts.volume, 1);
        if (typeof opts.onEnd === 'function') {
          var fired = false;
          var done = function () { if (fired) return; fired = true; opts.onEnd(); };
          u.onend = done;
          u.onerror = done;
        }
        /* Windows Chrome/Edge에서 cancel 직후 바로 speak하면 첫 글자가 씹히는 문제 방지 */
        var fire = function () {
          if (wasBusy && opts.interrupt !== false) {
            setTimeout(function () { try { ss.speak(u); } catch (e) {} }, 45);
          } else {
            try { ss.speak(u); } catch (e) {}
          }
        };
        /* delayMs — 호루라기 같은 효과음이 끝난 뒤에 말하도록 시작을 늦춥니다 */
        var wait = clamp(num(opts.delayMs, 0), 0, 2500);
        if (wait > 0) setTimeout(fire, wait); else fire();
        return true;
      } catch (e) { return false; }
    },
    cancelSpeech: function () {
      try { if (root.speechSynthesis) root.speechSynthesis.cancel(); } catch (e) {}
    }
  };

  /* 휘슬 한 번(내부 도우미) */
  function whistleBlast(gain) {
    tone({ type: 'sine', freq: 2400, to: 1700, dur: 0.16, gain: num(gain, 0.2), glide: 0.14 });
  }

  /* 음성 목록은 늦게 도착할 수 있습니다. */
  if (root.speechSynthesis) {
    try {
      root.speechSynthesis.addEventListener('voiceschanged', function () { koVoice = null; Sfx.pickVoice(); });
    } catch (e) {}
    setTimeout(function () { Sfx.pickVoice(); }, 300);
  }

  /* 첫 터치/키 입력 뿐 아니라 어느 입력에서든 오디오 잠금이 풀리도록 계속 지켜봅니다 */
  if (typeof document !== 'undefined') {
    var unlockOnce = function () { Sfx.unlock(); };
    try {
      document.addEventListener('pointerdown', unlockOnce, { passive: true, capture: true });
    } catch (e) {
      document.addEventListener('pointerdown', unlockOnce, true);
    }
    document.addEventListener('touchstart', unlockOnce, { passive: true, capture: true });
    document.addEventListener('mousedown', unlockOnce, true);
    document.addEventListener('keydown', unlockOnce, true);
    window.addEventListener('focus', unlockOnce);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) Sfx.unlock(); });
  }

  /* ---------- 🖱️ v104 — 버튼·탭·칩 클릭음 자동 연결 (이벤트 위임) ----------
   * 앱 어디에 있는 버튼이든 한 곳에서 받아 '톡' 을 냅니다.
   *   ▸ 대상: <button>, [role="button"], 모드 카드(.mode-card), 선택 칩(.opt)
   *   ▸ 제외: 잠긴 버튼(disabled·aria-disabled), data-ui-click="off", 게임 터치판(#stBig)
   *   ▸ 같은 클릭으로 앱이 자기 효과음(타격·휘슬·팡파르·곡 넘김·난이도…)을 냈으면 생략
   *   ▸ 🔊 효과음 켜기·끄기와 볼륨은 master 게인을 그대로 따라갑니다 */
  if (typeof document !== 'undefined') {
    var CLICK_SELECTOR = 'button,[role="button"],.mode-card,[data-ui-click]';
    var lastClickAt = 0;

    var closestClickable = function (el) {
      var depth = 0;
      while (el && el.nodeType === 1 && depth < 8) {
        if (el.matches && el.matches(CLICK_SELECTOR)) return el;
        el = el.parentNode;
        depth++;
      }
      return null;
    };
    var clickName = function (el) {
      if (!el) return '';
      return el.id || (el.className && String(el.className)) || el.tagName || '';
    };
    var clickBlocked = function (el) {
      try {
        if (el.disabled) return true;
        if (el.getAttribute('aria-disabled') === 'true') return true;
        if (el.getAttribute('data-ui-click') === 'off') return true;
        if (el.id === 'stBig') return true;        /* 👊 게임 화면 터치 판 — 자체 타격음만 */
      } catch (e) {}
      return false;
    };
    var skipClick = function (reason, el) {
      clickLog.skipped++;
      clickLog.lastReason = reason;
      clickLog.lastTarget = clickName(el);
    };

    document.addEventListener('click', function (ev) {
      var el = closestClickable(ev.target);
      if (!el || clickBlocked(el)) return;
      var t0 = nowMs();
      if (t0 - lastClickAt < CLICK_MIN_GAP_MS) return;   /* 중복 이벤트로 '톡톡' 겹치지 않게 */
      lastClickAt = t0;
      /* 앱이 이 클릭을 처리하며 자기 효과음을 낼 수 있으니, 그 처리가 끝난 뒤(setTimeout 0)에
       * 판단합니다 — 카운트다운·팡파르·휘슬·타격음과 겹쳐 들리지 않게 하려는 것. */
      setTimeout(function () {
        if (!enabled || bgMuted) { skipClick('음소거', el); return; }
        if (lastLoudAt && (nowMs() - lastLoudAt) <= CLICK_SKIP_MS) { skipClick('다른 효과음', el); return; }
        var small = !!(el.classList && (el.classList.contains('opt') || el.classList.contains('mini')));
        if (playUiClick(small ? 0.82 : 1)) {
          clickLog.played++;
          clickLog.lastAt = nowMs();
          clickLog.lastReason = '';
          clickLog.lastTarget = clickName(el);
        }
      }, 0);
    }, true);   /* capture — 칩이 stopPropagation() 을 불러도 클릭음을 놓치지 않게 */
  }

  root.Sfx = Sfx;
})(typeof window !== 'undefined' ? window : this);
