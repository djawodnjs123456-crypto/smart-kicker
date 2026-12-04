/*!
 * SMART KICKER - 사운드 & 음성
 * 외부 mp3 없이 Web Audio API로 모든 소리를 합성합니다.
 * 음성은 Web Speech API(한국어)로 읽어 줍니다.
 */
(function (root) {
  'use strict';

  var ctx = null;
  var master = null;
  var noiseBuf = null;
  var satCurve = null;
  var enabled = true;
  var voiceOn = true;
  var koVoice = null;
  /* 팡파르 음원 (사용자가 고른 fanfare.mp3) — 미리 받아 디코딩해 두고 0ms로 재생 */
  var FANFARE_URL = 'audio/fanfare.mp3';
  var fanfareBuf = null;
  var fanfareLoading = null;
  var fanfareEl = null;
  var fanfareSrc = null;

  function num(v, d) { var n = parseFloat(v); return isFinite(n) ? n : (d || 0); }
  function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }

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
    if (ctx) {
      if (ctx.state === 'suspended' && ctx.resume) { try { ctx.resume(); } catch (e) {} }
      return ctx;
    }
    var AC = root.AudioContext || root.webkitAudioContext;
    if (!AC) return null;
    try {
      ctx = new AC();
      master = ctx.createGain();
      master.gain.value = enabled ? 1.15 : 0;
      if (ctx.createDynamicsCompressor) {
        var comp = ctx.createDynamicsCompressor();
        comp.threshold.value = -10;
        comp.knee.value = 12;
        comp.ratio.value = 6;
        comp.attack.value = 0.002;
        comp.release.value = 0.12;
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
        .then(function (buf) { fanfareBuf = buf; fanfareLoading = null; return buf; })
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

  function tone(o) {
    if (!enabled) return;                 /* 음소거: 새 소리를 아예 만들지 않습니다 */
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
    if (!enabled) return;                 /* 음소거: 새 소리를 아예 만들지 않습니다 */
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

  var Sfx = {
    init: function () { var ok = !!ensure(); loadFanfare(); return ok; },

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
    },

    setEnabled: function (v) {
      enabled = !!v;
      if (master) {
        try { master.gain.cancelScheduledValues(0); } catch (e) {}
        master.gain.value = enabled ? 1.15 : 0;
      }
      if (!enabled) { Sfx.cancelSpeech(); Sfx.stopFanfare(); }
    },
    isEnabled: function () { return enabled; },
    setVoice: function (v) { voiceOn = !!v; if (!voiceOn) Sfx.cancelSpeech(); },
    isVoice: function () { return voiceOn; },
    get state() { return ctx ? ctx.state : 'none'; },

    /* 미트 타격음 (실제 가죽 미트 '퍽! 짝!' 다층 음향 모델링) */
    hit: function (power) {
      if (!enabled) return;
      var c = ensure();
      if (!c) return;
      var p = clamp(num(power, 1), 0.55, 1.45);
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

    /* 승리 팡파르 — 사용자가 고른 fanfare.mp3 를 0ms 딜레이로 즉시 재생 */
    fanfare: function (winner) {
      if (!enabled) return false;           /* 음소거면 무음 */
      var c = ensure();
      if (c) {
        if (fanfareBuf) {
          try {
            var src = c.createBufferSource();
            src.buffer = fanfareBuf;
            var g = c.createGain();
            g.gain.value = 1;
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
          el.volume = 1;
          var p = el.play();
          if (p && p.catch) p.catch(function () {});
          return true;
        } catch (e) {}
      }
      return false;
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
    /* 실패(시간 초과) — 내려가는 아쉬운 소리 */
    fail: function () {
      if (!enabled) return;
      tone({ type: 'triangle', freq: 392, to: 330, dur: 0.24, gain: 0.22 });
      tone({ type: 'triangle', freq: 311, to: 262, dur: 0.28, gain: 0.22, delay: 0.2 });
      tone({ type: 'sine', freq: 196, to: 147, dur: 0.6, gain: 0.18, delay: 0.46 });
      noise({ freq: 700, dur: 0.24, gain: 0.05, filter: 'lowpass', delay: 0.46 });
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
      if (!enabled || !voiceOn || !text) return false;   /* 음소거면 음성도 내지 않습니다 */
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
        if (wasBusy && opts.interrupt !== false) {
          setTimeout(function () { try { ss.speak(u); } catch (e) {} }, 45);
        } else {
          ss.speak(u);
        }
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

  root.Sfx = Sfx;
})(typeof window !== 'undefined' ? window : this);
