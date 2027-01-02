'use strict';
/* ==========================================================================
 * 📖 SMART KICKER (도장용) — 게임식 스포트라이트 튜토리얼 (tour.js · Patch 1.0.112)
 *
 *  1) 📖 튜토리얼 선택 창 (상단 바 오른쪽 📖 튜토리얼 버튼 · #tourBtn)
 *      · 맨 위 [📡 센서 연결 · 기본 세팅] (3단계)
 *      · 그 아래 [🧭 처음부터 핵심 보기] (4단계 — 첫 실행에 자동으로 뜨지 않고, 원할 때만!)
 *      · 모드 8가지 — 도장용 smart-kicker 는 모두 열림 (잠금·이용권 없음)
 *        누르면 그 모드의 카드 설정 → 실제 모드 화면 안까지 들어가 하나씩 안내
 *  2) 모드 안으로 들어가며 보여 주는 것
 *      · ⚡ 스피드 · 🎯 반응속도 · ⏱️ 타임어택 · 🏃 팀 이어발차기 · 🏃‍♂️ 발차기 러닝
 *        → 홈 카드 설정을 본 뒤 대기 화면(경기장)으로 들어가 ▶ 시작·점수판·← 메인을 안내
 *        (startGame(mode) 는 IDLE 대기 — 카운트다운·소리 없음)
 *      · 🎵 리듬 발차기 → 💿 곡 선택 화면(표지·난이도·2인/1인·생명·싱크·곡 불러오기·게임 시작)
 *      · 🎈 풍선 터트리기 → 풍선 종류 안내 · 순위표 · 시작 전 설정(학년·이름·▶ 시작)
 *      · 🏆 스피드 랭킹 → 순위표 화면(시간대 탭·학년 탭·초기화·랭킹전 하러 가기)
 *  3) 조용한 튜토리얼 — 실제 데이터를 건드리지 않습니다
 *      · window.__skTourQuiet 를 켜 둔 동안 전광판의 Firebase 상태 쓰기(pushState·정지 리셋)를
 *        건너뜁니다 → 튜토리얼이 방 상태/기록을 바꾸지 않음.
 *      · 끝내기·건너뛰기 어느 쪽이든 항상 홈 보드로 깨끗하게 돌아오고
 *        오버레이·모달·곡 미리듣기·풍선 종류 무대(rAF)를 모두 정리합니다.
 *  4) 스포트라이트 엔진 (point-pick/tour.js · PRO tour.js 와 같은 방식)
 *      · 어두운 가림막 + 노란 발광 컷아웃 링 + 흰 말풍선(STEP X / Y · 점 진행바 · 건너뛰기)
 *      · 매 프레임 requestAnimationFrame 으로 위치 재계산 · 위/아래 자동 배치 · 자동 스크롤
 *      · 390×844 · 844×390 · 1280×720 모두 화면 밖으로 잘리지 않음
 *      · 건너뛰기 → 안내 카드 "위쪽 '📖 튜토리얼' 버튼을 누르면 언제든 다시 볼 수 있습니다."
 *
 *  ⚠️ 이 파일은 index.html 의 인라인 스크립트 뒤에 defer 로 로드됩니다.
 *     실제 데이터(기록·설정)는 하나도 바꾸지 않습니다 — 보여 주기만 합니다.
 * ========================================================================== */
(function () {
  var TOUR_DONE_KEY = 'sk_tour_done';
  var HOLE_PAD = 6;   /* 강조 영역 바깥 여유(px) */
  var GAP = 14;       /* 강조 영역 ↔ 말풍선 간격 */
  var VM = 10;        /* 화면 가장자리 여유 */

  var CORE_FINISH_MSG = '🎉 튜토리얼 완료! 수업을 시작해 보세요!';
  var DEFAULT_FINISH_MSG = '🎉 튜토리얼 완료! 이제 수업에서 바로 써 보세요!';
  var SENSOR_FINISH_MSG = '🎉 센서 연결 준비 완료! 바로 수업을 시작해 보세요!';
  var SKIP_MSG = "위쪽 '📖 튜토리얼' 버튼을 누르면 언제든 다시 볼 수 있습니다.";
  var HINT_NEXT = '화면을 터치하면 다음으로 넘어가요';
  var HINT_LAST = '화면을 터치하면 튜토리얼이 끝나고 홈으로 돌아가요';

  /* 모드 8가지 — 보드 홈 카드와 같은 순서 · 이름 · 설명 */
  var MODES = [
    { id: 'speed',    ico: '⚡',   title: '스피드 발차기', sub: '제한시간 동안 누가 더 많이 차나?',   tint: 'rgba(255,216,61,.24)' },
    { id: 'reaction', ico: '🎯',   title: '반응속도',      sub: '초록불이 켜지면 즉시 발차기!',       tint: 'rgba(47,139,255,.26)' },
    { id: 'target',   ico: '⏱️',  title: '타임어택',      sub: '목표 시간에 가장 가깝게!',           tint: 'rgba(255,46,85,.24)' },
    { id: 'relay',    ico: '🏃',   title: '팀 이어발차기', sub: '한 줄로 서서 차례로 발차기!',         tint: 'rgba(53,224,138,.24)' },
    { id: 'run',      ico: '🏃‍♂️', title: '발차기 러닝',   sub: '찰 때마다 캐릭터가 앞으로!',         tint: 'rgba(120,200,255,.24)' },
    { id: 'rhythm',   ico: '🎵',   title: '리듬 발차기',   sub: '노래 박자에 맞춰 정확하게!',         tint: 'rgba(178,128,255,.26)' },
    { id: 'balloon',  ico: '🎈',   title: '풍선 터트리기', sub: '타이밍에 맞춰 차면 화살이 날아가요!', tint: 'rgba(255,120,180,.26)' },
    { id: 'ranking',  ico: '🏆',   title: '스피드 랭킹',   sub: '시간대별 순위표 확인 · 초기화',       tint: 'rgba(168,120,255,.26)' }
  ];

  var Tour = {
    active: false,
    kind: 'core',
    steps: [],
    total: 0,
    stepIndex: -1,
    finishMsg: DEFAULT_FINISH_MSG,
    raf: 0,
    busy: false,
    needScroll: false,
    needSize: true,
    vpKey: '',
    lastKey: '',
    bubbleSize: { w: 340, h: 140 },
    root: null,
    ring: null,
    glow: null,
    bubble: null,
    arrow: null,
    panes: null
  };

  var pickerOpen = false;
  var pickerEl = null;
  var noticeKeyHandler = null;

  /* ───────────────────────── 작은 도우미 ───────────────────────── */
  function $(s, root) { try { return (root || document).querySelector(s); } catch (e) { return null; } }
  function $$(s, root) { try { return Array.prototype.slice.call((root || document).querySelectorAll(s)); } catch (e) { return []; } }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function readDone() { try { return localStorage.getItem(TOUR_DONE_KEY) === '1'; } catch (e) { return false; } }
  function markDone() { try { localStorage.setItem(TOUR_DONE_KEY, '1'); } catch (e) {} }
  function bodyHas(c) { try { return document.body.classList.contains(c); } catch (e) { return false; } }
  function shown(el) {
    if (!el) return false;
    try {
      var r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return false;
      var cs = getComputedStyle(el);
      return cs.visibility !== 'hidden' && cs.display !== 'none' && cs.opacity !== '0';
    } catch (e) { return false; }
  }
  function vis(sel) { var el = typeof sel === 'string' ? $(sel) : sel; return shown(el) ? el : null; }

  /* 도장용은 모든 모드가 늘 열려 있습니다 (잠금·이용권 없음) */
  function isTrialOnly() { return false; }
  function modeAllowed() { return true; }

  function boardCode() {
    try {
      var c = '';
      var el = document.getElementById('roomText'); if (el) c = String(el.textContent || '').trim();
      if (!c) { var big = document.getElementById('roomBig'); if (big) c = String(big.textContent || '').trim(); }
      return c || '—';
    } catch (e) { return '—'; }
  }

  /* ───────────────────────── 화면 이동 도우미 ───────────────────────── */
  function stopPreview() {
    try {
      if (window.SK && SK.rhythm && SK.rhythm.select && SK.rhythm.select.preview && typeof SK.rhythm.select.preview.stop === 'function') {
        SK.rhythm.select.preview.stop();
      }
    } catch (e) {}
  }
  function closeBalloonGuide() {
    try { if (window.SK && SK.balloon && typeof SK.balloon.guideClose === 'function') SK.balloon.guideClose(); } catch (e) {}
  }
  function closeBalloonBoard() {
    try { if (window.SK && SK.balloon && typeof SK.balloon.boardClose === 'function') SK.balloon.boardClose(); } catch (e) {}
  }
  function closeBoardModals() {
    try {
      $$('.modal.show').forEach(function (m) {
        var x = m.querySelector('[data-close]');
        if (x) { try { x.click(); } catch (e) {} }
        else m.classList.remove('show');
      });
    } catch (e) {}
  }
  function isHomeShown() {
    return bodyHas('view-home') && !bodyHas('view-arena');
  }
  /* 홈 보드로 — 경기장·순위표·곡 선택·풍선 화면 어디서든 깨끗하게 */
  function ensureHome() {
    try {
      if (!isHomeShown()) {
        var th = document.getElementById('topHome');
        if (th) { try { th.click(); } catch (e) {} }
        if (!isHomeShown() && window.SK && typeof SK.stopGame === 'function') {
          try { SK.stopGame(); } catch (e2) {}
        }
      }
      closeBalloonGuide();
      closeBalloonBoard();
      closeBoardModals();
      stopPreview();
    } catch (e) {}
  }

  function runMode() {
    try { return (window.SK && SK.App && SK.App.run) ? SK.App.run.mode : ''; } catch (e) { return ''; }
  }

  /* 대기 화면(경기장)으로 들어갑니다 — startGame(mode) 는 IDLE 이라 카운트다운·소리가 없습니다 */
  function enterArena(mode) {
    var inArena = bodyHas('view-arena') && runMode() === mode && !bodyHas('rhythm-selecting') && !bodyHas('rank-view');
    if (!inArena) {
      ensureHome();
      try { if (window.SK && typeof SK.startGame === 'function') SK.startGame(mode); } catch (e) {}
    }
    stopPreview();
  }

  function inRhythmSelect() {
    return bodyHas('rhythm-selecting') && runMode() === 'rhythm';
  }
  function enterRhythmSelect() {
    if (!inRhythmSelect()) {
      ensureHome();
      try { if (window.SK && typeof SK.startGame === 'function') SK.startGame('rhythm'); } catch (e) {}
    }
    stopPreview();
  }

  function inBalloonMode() { return runMode() === 'balloon' && bodyHas('mode-balloon'); }
  function enterBalloonTypes() {
    closeBalloonBoard();
    if (!inBalloonMode()) {
      ensureHome();
      try { if (window.SK && typeof SK.startGame === 'function') SK.startGame('balloon'); } catch (e) {}
    }
    try { if (window.SK && SK.balloon && typeof SK.balloon.guideOpen === 'function') SK.balloon.guideOpen(); } catch (e) {}
  }
  function enterBalloonBoard() {
    closeBalloonGuide();
    if (!inBalloonMode()) {
      ensureHome();
      try { if (window.SK && typeof SK.startGame === 'function') SK.startGame('balloon'); } catch (e) {}
    }
    try { if (window.SK && SK.balloon && typeof SK.balloon.boardOpen === 'function') SK.balloon.boardOpen(); } catch (e) {}
  }
  function enterBalloonSetup() {
    closeBalloonGuide();
    closeBalloonBoard();
    if (!(inBalloonMode() && bodyHas('balloon-setup-on'))) {
      ensureHome();
      try { if (window.SK && typeof SK.startGame === 'function') SK.startGame('balloon'); } catch (e) {}
    }
  }

  function enterRankView() {
    if (!bodyHas('rank-view')) {
      ensureHome();
      try { if (window.SK && SK.rank && typeof SK.rank.openView === 'function') SK.rank.openView(); } catch (e) {}
    }
  }

  /* ───────────────────────── 스포트라이트 단계들 ───────────────────────── */
  function tapNext() { next(); }

  function buildSensorSteps() {
    var code = boardCode();
    return [
      {
        id: 'sensor-qr', radius: 14,
        target: function () { return vis('#qrBtn'); },
        html: '미트 폰에 <b>센서 앱</b>을 열고, 여기 <b>📱 QR 버튼</b>을 찍으면 <b>전광판</b>과 바로 연결돼요!',
        hint: HINT_NEXT, onTap: tapNext
      },
      {
        id: 'sensor-code', radius: 14,
        target: function () {
          var b = document.getElementById('roomBig');
          return b && b.closest ? b.closest('.roundcode') : null;
        },
        html: '전광판과 센서 폰은 <b>같은 코드</b>로 연결돼요. 지금 코드는 <b class="tour-code-inline">' + esc(code) + '</b> — 센서 폰에 같은 코드를 넣어도 돼요!',
        hint: HINT_NEXT, onTap: tapNext
      },
      {
        id: 'sensor-sens', radius: 12,
        target: function () { return vis('#pillRed'); },
        html: '홍코너·청코너 버튼을 누르면 <b>센서 감도</b>를 바꿀 수 있어요. 추천은 <b>유치부 18 · 초등부 30 · 중·고등 40</b>!',
        hint: HINT_LAST, onTap: function () { finishTour(SENSOR_FINISH_MSG); }
      }
    ];
  }

  function buildCoreSteps() {
    var code = boardCode();
    return [
      {
        id: 'core-code', radius: 14,
        target: function () {
          var b = document.getElementById('roomBig');
          return b && b.closest ? b.closest('.roundcode') : null;
        },
        html: '먼저 <b>센서 폰</b>을 전광판에 연결해요! 미트 폰에 <b>센서 앱</b>을 열고 이 코드(<b class="tour-code-inline">' + esc(code) + '</b>)를 넣거나, 오른쪽 위 <b>📱 QR</b>을 찍으면 돼요.',
        hint: HINT_NEXT, onTap: tapNext
      },
      {
        id: 'core-speed', radius: 22,
        target: function () { return vis('.mode-card[data-mode="speed"]'); },
        html: '준비됐으면 여기 <b>⚡ 스피드 발차기</b>부터! 카드를 누르면 경기장으로 들어가고, <b>▶ 시작</b>을 누르면 <b>3·2·1</b> 뒤 제한시간 동안 누가 더 많이 차는지 겨뤄요.',
        hint: HINT_NEXT, onTap: tapNext
      },
      {
        id: 'core-reaction', radius: 22,
        target: function () { return vis('.mode-card[data-mode="reaction"]'); },
        html: '다음은 <b>🎯 반응속도 대결</b>! <b>"준비"</b> 뒤 초록불이 켜지면 미트를 먼저 차는 쪽이 이겨요. 부정 출발은 자동으로 걸러져요.',
        hint: HINT_NEXT, onTap: tapNext
      },
      {
        id: 'core-tour-btn', radius: 14,
        target: function () { return vis('#tourBtn'); },
        html: '나머지 기능들은 여기 <b>📖 튜토리얼</b>에서 언제든 하나씩 볼 수 있어요!',
        hint: '강조된 버튼을 눌러 튜토리얼을 마쳐요',
        onTap: function () { finishTour(CORE_FINISH_MSG); }
      }
    ];
  }

  /* 단계 만들기 — homeStep 은 홈 카드에서, enter 는 화면에 들어가며 실행 */
  function homeStep(mode, sel, id, html, hint, radius) {
    return {
      id: id, radius: radius || (sel ? 14 : 22),
      target: function () { return vis('.mode-card[data-mode="' + mode + '"]' + (sel ? ' ' + sel : '')); },
      html: html, hint: hint || HINT_NEXT, onTap: tapNext,
      onEnter: function () { ensureHome(); }
    };
  }
  function screenStep(id, targetFn, html, hint, onEnter, onLeave, radius) {
    return {
      id: id, radius: radius || 14,
      target: targetFn,
      html: html, hint: hint || HINT_NEXT, onTap: tapNext,
      onEnter: onEnter,
      onLeave: onLeave
    };
  }
  function homeBtn(mode, sel, id, html, hint, radius) {
    return {
      id: id, radius: radius || 14,
      target: function () { return vis(sel); },
      html: html, hint: hint || HINT_NEXT, onTap: tapNext,
      onEnter: function () { ensureHome(); }
    };
  }

  function buildModeSteps(mode) {
    var m = null;
    for (var i = 0; i < MODES.length; i++) if (MODES[i].id === mode) m = MODES[i];
    if (!m) return [];

    /* ── ⚡ 스피드 발차기 ── */
    if (mode === 'speed') {
      return [
        homeStep('speed', '', 'speed-card', '<b>⚡ 스피드 발차기 대결</b>은 제한시간 동안 홍·청 코너가 누가 더 많이 차는지 겨루는 기본 모드예요. 연타 콤보로 점수가 확 올라가요!'),
        homeStep('speed', '.mc-set[data-set="duration"]', 'speed-time', '수업에 맞게 <b>10초 ~ 1분 30초</b> 중에서 시간을 고르세요. 기본은 <b>30초</b>예요.'),
        homeStep('speed', '[data-start="speed"]', 'speed-go', '<b>시작 ▶</b>을 누르면 경기장으로 들어가요. 경기장에서 <b>▶ 시작</b>을 누르면 <b>3·2·1</b> 뒤 시작! 동점이면 타임어택으로 이어서 승부를 가려요.'),
        screenStep('speed-arena-start', function () { return vis('#btnStart'); },
          '경기장에 들어왔어요! 초록색 <b>▶ 시작(키보드 Enter)</b>을 누르면 <b>3·2·1</b> 뒤 시작해요. 튜토리얼에서는 눌러도 경기가 시작되지 않아요.',
          HINT_NEXT, function () { enterArena('speed'); }),
        screenStep('speed-arena-score', function () { return vis('#cMain') || vis('.center'); },
          '가운데 <b>타이머</b>와 양쪽 <b>홍·청 점수</b>가 실시간으로 올라가요. 센서가 없어도 아래 <b>🔴 홍 타격 · 🔵 청 타격</b>(키보드 <b>Space</b>·<b>B</b>)으로 테스트할 수 있어요.',
          HINT_NEXT, function () { enterArena('speed'); }),
        screenStep('speed-arena-home', function () { return vis('#btnHome'); },
          '정지·리셋·빠른 설정은 아래 바에 있고, <b>← 메인 모드 선택</b>을 누르면 홈으로 돌아가요. 튜토리얼이 끝나면 자동으로 홈으로 돌아갑니다.',
          HINT_LAST, function () { enterArena('speed'); })
      ];
    }

    /* ── 🎯 반응속도 ── */
    if (mode === 'reaction') {
      return [
        homeStep('reaction', '', 'reaction-card', '<b>🎯 반응속도 대결</b>은 "준비" 뒤 <b>초록불</b>이 켜지는 순간 미트를 먼저 차는 쪽이 이기는 경기예요.'),
        homeStep('reaction', '.mc-set[data-set="bestOf"]', 'reaction-round', '<b>단판 · 3판 2선승 · 5판 3선승</b> 중에서 라운드 방식을 고르세요. 부정 출발은 자동으로 걸러져요.'),
        homeStep('reaction', '[data-start="reaction"]', 'reaction-go', '<b>시작 ▶</b>을 누르면 경기장으로 들어가요. 경기장에서 <b>▶ 시작</b>을 누르면 라운드가 이어져요.'),
        screenStep('reaction-arena-start', function () { return vis('#btnStart'); },
          '경기장에 들어왔어요! <b>▶ 시작(Enter)</b>을 누르면 3·2·1 뒤 <b>"준비…"</b> → 2~5초 사이 <b>초록불 ⚡ 차!</b>가 켜져요.',
          HINT_NEXT, function () { enterArena('reaction'); }),
        screenStep('reaction-arena-status', function () { return vis('#cStatus') || vis('.center'); },
          '지금 <b>준비</b>인지 <b>초록불</b>인지 여기에 크게 나와요. 신호가 켜지기 전에 차면 <b>부정 출발</b>로 걸러져요.',
          HINT_NEXT, function () { enterArena('reaction'); }),
        screenStep('reaction-arena-home', function () { return vis('#btnHome'); },
          '<b>← 메인 모드 선택</b>을 누르면 홈으로 돌아가요. 튜토리얼이 끝나면 자동으로 홈으로 돌아갑니다.',
          HINT_LAST, function () { enterArena('reaction'); })
      ];
    }

    /* ── ⏱️ 타임어택 ── */
    if (mode === 'target') {
      return [
        homeStep('target', '', 'target-card', '<b>⏱️ 타임어택</b>은 목표 시간에 가장 가깝게 미트를 차는 정확도 경기예요. 스피드 대결이 동점일 때 연장전으로도 이어져요!'),
        homeStep('target', '.mc-set[data-set="targetTime"]', 'target-time', '<b>3초 · 5초 · 7초 · 10초</b> 중에서 목표 시간을 고르세요.'),
        homeStep('target', '#blindOpt', 'target-blind', '<b>🙈 블라인드 모드</b>를 켜면 1.5초 뒤 시간이 가려져요. 마음속으로 세어야 해서 더 어려워요!'),
        homeStep('target', '[data-start="target"]', 'target-go', '<b>시작 ▶</b>을 누르면 경기장으로 들어가요. 경기장에서 <b>▶ 시작</b>을 누르면 목표 시간이 시작돼요.'),
        screenStep('target-arena-start', function () { return vis('#btnStart'); },
          '경기장에 들어왔어요! <b>▶ 시작(Enter)</b>을 누르면 3·2·1 뒤 목표 시간이 카운트돼요.',
          HINT_NEXT, function () { enterArena('target'); }),
        screenStep('target-arena-timer', function () { return vis('#cMain') || vis('.center'); },
          '가운데 <b>목표 시간</b>이 흐르고, 마음속으로 세면서 <b>목표에 딱 맞춰 차세요!</b> 오차가 가장 작은 코너가 이겨요.',
          HINT_NEXT, function () { enterArena('target'); }),
        screenStep('target-arena-home', function () { return vis('#btnHome'); },
          '<b>← 메인 모드 선택</b>을 누르면 홈으로 돌아가요. 튜토리얼이 끝나면 자동으로 홈으로 돌아갑니다.',
          HINT_LAST, function () { enterArena('target'); })
      ];
    }

    /* ── 🏃 팀 이어발차기 ── */
    if (mode === 'relay') {
      return [
        homeStep('relay', '', 'relay-card', '<b>🏃 팀 이어발차기</b>는 한 줄로 서서 정한 개수를 채우면 다음 주자로 넘어가는 단체전이에요.'),
        homeStep('relay', '.mc-set.relay-steppers', 'relay-set', '<b>인원수</b>와 <b>목표 개수</b>를 정하세요. 인원을 <b>1명</b>으로 두면 다 같이 채우는 <b>🤝 1팀 협동</b>이 돼요!'),
        homeStep('relay', '[data-start="relay"]', 'relay-go', '<b>시작 ▶</b>을 누르면 경기장으로 들어가요. 경기장에서 <b>▶ 시작</b>을 누르면 시작!'),
        screenStep('relay-arena-start', function () { return vis('#btnStart'); },
          '경기장에 들어왔어요! <b>▶ 시작(Enter)</b>을 누르면 3·2·1 뒤 시작하고, 주자가 바뀔 때는 1.5초 쉬었다가 다음 사람이 이어서 차요.',
          HINT_NEXT, function () { enterArena('relay'); }),
        screenStep('relay-arena-panel', function () { return vis('#relayPanelRed') || vis('#coopPanel') || vis('.score-row'); },
          '지금 차는 <b>주자</b>와 <b>남은 개수</b>, <b>팀 전체 진행 바</b>가 여기 보여요. 1팀 협동이면 가운데 한 화면으로 바뀌어요.',
          HINT_NEXT, function () { enterArena('relay'); }),
        screenStep('relay-arena-home', function () { return vis('#btnHome'); },
          '<b>← 메인 모드 선택</b>을 누르면 홈으로 돌아가요. 튜토리얼이 끝나면 자동으로 홈으로 돌아갑니다.',
          HINT_LAST, function () { enterArena('relay'); })
      ];
    }

    /* ── 🏃‍♂️ 발차기 러닝 ── */
    if (mode === 'run') {
      return [
        homeStep('run', '', 'run-card', '<b>🏃 발차기 러닝</b>은 찰 때마다 캐릭터가 앞으로 달리는 레이스예요. 80%부터 결승선이 보여서 마지막까지 신나요!'),
        homeStep('run', '.mc-set.relay-steppers', 'run-set', '<b>목표 개수</b>와 <b>제한 시간</b>을 정하세요. 시간 없이 <b>먼저 들어온 코너</b>가 이기는 2인 대결도 돼요.'),
        homeStep('run', '[data-start="run"]', 'run-go', '<b>시작 ▶</b>을 누르면 경기장으로 들어가요. 경기장에서 <b>▶ 시작</b>을 누르면 달리기 시작!'),
        screenStep('run-arena-start', function () { return vis('#btnStart'); },
          '경기장에 들어왔어요! <b>▶ 시작(Enter)</b>을 누르면 3·2·1 뒤 달리기 시작! 센서 1개면 1인 질주, 2개면 홍·청 대결이에요.',
          HINT_NEXT, function () { enterArena('run'); }),
        screenStep('run-arena-stage', function () { return vis('#runStage') || vis('#runLaneRed') || vis('.center'); },
          '찰 때마다 <b>캐릭터가 앞으로</b> 달리고, 목표의 80%부터 <b>결승선</b>이 보여요. 먼저 결승선을 끊는 코너가 이겨요!',
          HINT_NEXT, function () { enterArena('run'); }),
        screenStep('run-arena-home', function () { return vis('#btnHome'); },
          '<b>← 메인 모드 선택</b>을 누르면 홈으로 돌아가요. 튜토리얼이 끝나면 자동으로 홈으로 돌아갑니다.',
          HINT_LAST, function () { enterArena('run'); })
      ];
    }

    /* ── 🎵 리듬 발차기 (곡 선택 화면 안까지) ── */
    if (mode === 'rhythm') {
      return [
        homeStep('rhythm', '', 'rhythm-card', '<b>🎵 리듬 발차기</b>는 노래 박자에 맞춰 정확하게 미트를 차는 모드예요. <b>쉬움 · 중간 · 어려움</b> 난이도가 있어요.'),
        homeStep('rhythm', '[data-start="rhythm"]', 'rhythm-go', '<b>시작 ▶</b>을 누르면 앨범 표지로 곡을 고르는 <b>💿 곡 선택</b> 화면이 나와요.'),
        screenStep('rhythm-cover', function () { return vis('#rselFrame') || vis('#rselCoverBtn'); },
          '<b>◀ ▶</b>로 곡을 넘기고, 표지 위 <b>★</b>는 난이도 별점이에요. 1초 멈추면 이 곡의 하이라이트를 <b>미리 들려줘요</b>.',
          HINT_NEXT, function () { enterRhythmSelect(); }, stopPreview),
        screenStep('rhythm-diff', function () { return vis('#rselDiff'); },
          '<b>🟢 쉬움 · 🔵 중간 · 🔴 어려움</b> — 난이도마다 노트 개수와 판정 폭이 달라져요.',
          HINT_NEXT, function () { enterRhythmSelect(); }, stopPreview),
        screenStep('rhythm-mode', function () { return vis('#rselMode'); },
          '<b>🔴🔵 2인 대결 / 🙋 1인</b>을 고르세요. 옆의 <b>❤️ 생명</b>(허용 미스)과 <b>🎯 싱크</b>(자동 맞춤) 칩도 여기서 바꿔요.',
          HINT_NEXT, function () { enterRhythmSelect(); }, stopPreview),
        screenStep('rhythm-load', function () { return vis('#rselLoad'); },
          '<b>📁 곡 불러오기</b> — 내 MP3 노래와 가이드 <b>.json</b> 박자를 불러와 우리 도장 노래로 차요.',
          HINT_NEXT, function () { enterRhythmSelect(); }, stopPreview),
        screenStep('rhythm-start', function () { return vis('#rselStart'); },
          '<b>▶ 게임 시작</b>을 누르면 이 화면이 닫히고 <b>3·2·1</b> 뒤 노래가 시작돼요!',
          HINT_NEXT, function () { enterRhythmSelect(); }, stopPreview),
        screenStep('rhythm-home', function () { return vis('#rselHome'); },
          '<b>← 메인</b>을 누르면 곡 선택을 닫고 홈으로 돌아가요. 튜토리얼이 끝나면 자동으로 홈으로 돌아갑니다.',
          HINT_LAST, function () { enterRhythmSelect(); }, stopPreview)
      ];
    }

    /* ── 🎈 풍선 터트리기 (풍선 종류·순위표·시작 설정 안까지) ── */
    if (mode === 'balloon') {
      return [
        homeStep('balloon', '', 'balloon-card', '<b>🎈 풍선 터트리기</b>는 타이밍에 맞춰 차면 화살이 날아가 풍선을 터뜨리는 게임이에요.'),
        homeStep('balloon', '.mc-set[data-set="balloonDuration"]', 'balloon-time', '<b>10초 · 30초 · 1분</b> 중에서 시간을 고르세요.'),
        homeStep('balloon', '.mc-set[data-set="balloonSwing"]', 'balloon-swing', '<b>화살 흔들림 속도</b> — 느림 · 보통 · 빠름 중에서 고르세요.'),
        screenStep('balloon-types', function () { return vis('#bltCards') || vis('#balloonTypes .blt-body'); },
          '<b>🎈 풍선 종류</b> 화면이에요. 🟢 점수 풍선 · 🟡 노란 아이템(5초 힘!) · 💣 검은 폭탄 — 카드를 누르면 무대에서 어떻게 되는지 보여 줘요. <b>💣 폭탄은 피하세요!</b>',
          HINT_NEXT, function () { enterBalloonTypes(); }, closeBalloonGuide),
        screenStep('balloon-board', function () { return vis('#balloonDurTabs') || vis('#balloonBoard .bl-board-panel'); },
          '<b>🏆 순위표 보기</b> — <b>10초·30초·1분</b> 시간대별, 학년별로 순위를 볼 수 있어요. <b>🗑️ 랭킹 초기화</b>도 여기 있어요.',
          HINT_NEXT, function () { enterBalloonBoard(); }, closeBalloonBoard),
        screenStep('balloon-setup-name', function () { return vis('#balloonSetup .bl-card') && (vis('#balloonNameRow') || vis('#balloonName')); },
          '시작 화면이에요. <b>이름</b>을 쓰고 <b>학년/나이 ▼</b> 선택칸에서 골라요. 끝나면 순위표에 올라가요. <b>⚔️ 청홍 대결</b> 모드도 여기서 골라요.',
          HINT_NEXT, function () { enterBalloonSetup(); }),
        screenStep('balloon-setup-start', function () { return vis('#balloonStart'); },
          '<b>▶ 시작</b>을 누르면 화살대가 좌우로 흔들려요. 타이밍에 맞춰 <b>차거나 화면을 탭</b>해서 풍선을 터뜨려요! 튜토리얼이 끝나면 홈으로 돌아갑니다.',
          HINT_LAST, function () { enterBalloonSetup(); })
      ];
    }

    /* ── 🏆 스피드 랭킹 (순위표 화면 안까지) ── */
    if (mode === 'ranking') {
      return [
        homeStep('ranking', '', 'ranking-card', '<b>🏆 스피드 랭킹</b>은 시간대(10초·30초·1분)마다 학년별 순위를 모아 보여 주는 곳이에요.'),
        homeBtn('ranking', '#btnRankView', 'ranking-view', '<b>🏆 순위표 보기</b>를 누르면 지금까지의 기록 순위를 금·은·동 메달과 함께 볼 수 있어요.'),
        screenStep('ranking-tabs', function () { return vis('#rkTabs'); },
          '<b>10초 · 30초 · 1분</b> 시간대마다 순위표가 따로예요. 탭을 눌러 바꿔 보세요. 같은 개수는 <b>공동 순위</b>!',
          HINT_NEXT, function () { enterRankView(); }),
        screenStep('ranking-grades', function () { return vis('#rkGrades'); },
          '<b>학년별</b>로만 골라서 볼 수도 있어요.',
          HINT_NEXT, function () { enterRankView(); }),
        screenStep('ranking-reset', function () { return vis('#btnRankReset'); },
          '<b>🗑️ 랭킹 초기화</b> — 지우면 되돌릴 수 없어요. 현재 시간대만 지울지, 모든 시간대를 지울지 골라요.',
          HINT_NEXT, function () { enterRankView(); }),
        screenStep('ranking-go', function () { return vis('#btnRankGo'); },
          '<b>⚡ 랭킹전 하러 가기</b>를 누르면 <b>이름</b>을 쓰고 <b>학년/나이 ▼</b>를 골라 새 기록에 도전할 수 있어요!',
          HINT_NEXT, function () { enterRankView(); }),
        screenStep('ranking-home', function () { return vis('#btnRankHomeView'); },
          '<b>← 메인 모드 선택</b>을 누르면 홈으로 돌아가요. 튜토리얼이 끝나면 자동으로 홈으로 돌아갑니다.',
          HINT_LAST, function () { enterRankView(); })
      ];
    }
    return [];
  }

  function buildDef(kind) {
    if (kind === 'core') return { steps: buildCoreSteps(), finishMsg: CORE_FINISH_MSG };
    if (kind === 'sensor') return { steps: buildSensorSteps(), finishMsg: SENSOR_FINISH_MSG };
    return { steps: buildModeSteps(kind), finishMsg: DEFAULT_FINISH_MSG };
  }

  /* ───────────────────────── 오버레이 DOM ───────────────────────── */
  function ensureOverlay() {
    if (Tour.root) return;
    var root = document.createElement('div');
    root.id = 'skpTour';
    root.className = 'tour-root';
    root.hidden = true;
    root.innerHTML =
      '<div class="tour-pane" data-pane="top"></div>' +
      '<div class="tour-pane" data-pane="bottom"></div>' +
      '<div class="tour-pane" data-pane="left"></div>' +
      '<div class="tour-pane" data-pane="right"></div>' +
      '<div class="tour-glow" id="tourGlow" aria-hidden="true"></div>' +
      '<div class="tour-ring" id="tourRing" aria-hidden="true"></div>' +
      '<div class="tour-bubble" id="tourBubble" role="dialog" aria-label="스마트킥 사용법 안내" data-place="below">' +
        '<div class="tour-arrow" id="tourArrow" aria-hidden="true"></div>' +
        '<div class="tour-top">' +
          '<span class="tour-step-pill" id="tourStepPill">STEP 1 / 4</span>' +
          '<button type="button" class="tour-skip" id="tourSkip">건너뛰기</button>' +
        '</div>' +
        '<div class="tour-text" id="tourText"></div>' +
        '<div class="tour-hint" id="tourHint"></div>' +
        '<div class="tour-dots" id="tourDots" aria-hidden="true"></div>' +
      '</div>';
    document.body.appendChild(root);
    Tour.root = root;
    Tour.ring = document.getElementById('tourRing');
    Tour.glow = document.getElementById('tourGlow');
    Tour.bubble = document.getElementById('tourBubble');
    Tour.arrow = document.getElementById('tourArrow');
    Tour.panes = {
      top: root.querySelector('[data-pane="top"]'),
      bottom: root.querySelector('[data-pane="bottom"]'),
      left: root.querySelector('[data-pane="left"]'),
      right: root.querySelector('[data-pane="right"]')
    };
    Object.keys(Tour.panes).forEach(function (k) {
      Tour.panes[k].addEventListener('click', function (e) {
        e.preventDefault(); e.stopPropagation();
        activateStep();
      });
    });
    Tour.bubble.addEventListener('click', function (e) {
      if (e.target && e.target.closest && e.target.closest('#tourSkip')) return;
      e.preventDefault(); e.stopPropagation();
      activateStep();
    });
    document.getElementById('tourSkip').addEventListener('click', function (e) {
      e.preventDefault(); e.stopPropagation();
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      skipTour();
    });
  }

  function renderStep(step) {
    document.getElementById('tourStepPill').textContent = 'STEP ' + step.num + ' / ' + Tour.total;
    document.getElementById('tourText').innerHTML = step.html || '';
    document.getElementById('tourHint').textContent = step.hint || HINT_NEXT;
    var d = '';
    for (var i = 1; i <= Tour.total; i++) {
      d += '<span class="tour-dot' + (i < step.num ? ' done' : (i === step.num ? ' on' : '')) + '"></span>';
    }
    document.getElementById('tourDots').innerHTML = d;
    if (Tour.ring && Tour.glow) {
      var r = (step.radius || 18) + 'px';
      Tour.ring.style.borderRadius = r;
      Tour.glow.style.borderRadius = ((step.radius || 18) + 4) + 'px';
    }
    Tour.root.dataset.step = step.id;
    Tour.root.dataset.num = String(step.num);
    Tour.root.dataset.total = String(Tour.total);
  }

  /* ───────────────────────── 위치 계산 엔진 ───────────────────────── */
  function setRect(el, x, y, w, h) {
    el.style.left = Math.round(x) + 'px';
    el.style.top = Math.round(y) + 'px';
    el.style.width = Math.max(0, Math.round(w)) + 'px';
    el.style.height = Math.max(0, Math.round(h)) + 'px';
  }

  function measureBubble() {
    var b = Tour.bubble;
    b.style.visibility = 'hidden';
    b.style.animation = 'none';
    b.style.width = '';
    var r = b.getBoundingClientRect();
    Tour.bubbleSize = { w: r.width || 340, h: r.height || 140 };
    b.style.visibility = '';
    b.style.animation = '';
  }

  /* 스크롤 가능한 가장 가까운 조상 찾기 (홈 보드 · 풍선 설정 카드 · 풍선 종류 카드 등) */
  function scrollableAncestor(el) {
    var p = el && el.parentElement;
    while (p && p !== document.body && p !== document.documentElement) {
      var cs = null;
      try { cs = getComputedStyle(p); } catch (e) {}
      if (cs && (/(auto|scroll)/.test(cs.overflowY) || /(auto|scroll)/.test(cs.overflowX))) {
        if (p.scrollHeight > p.clientHeight + 4 || p.scrollWidth > p.clientWidth + 4) return p;
      }
      p = p.parentElement;
    }
    return null;
  }

  /* 홈 보드(#home) 안쪽 대상: 화면 안으로 가져오고, 말풍선 자리까지 확보하도록 스크롤을 살짝 조정 */
  function scrollHomeTarget(el, sc) {
    var cr = sc.getBoundingClientRect();
    var er = el.getBoundingClientRect();
    var vh = window.innerHeight || document.documentElement.clientHeight;
    var margin = 6;
    if (er.top < cr.top + margin || er.bottom > cr.bottom - margin || er.left < cr.left || er.right > cr.right) {
      try { el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'auto' }); }
      catch (e) { try { el.scrollIntoView(); } catch (e2) {} }
      er = el.getBoundingClientRect();
    }
    var bh = (Tour.bubbleSize && Tour.bubbleSize.h) || 140;
    var need = bh + GAP + 8;
    var sa = er.top - VM;
    var sb = vh - er.bottom - VM;
    if (sa >= need || sb >= need) return;
    var maxScroll = Math.max(0, sc.scrollHeight - sc.clientHeight);
    /* 아래쪽에 자리 만들기 (헤더 밑으로 들어가지 않는 선에서) */
    var wantBottom = vh - VM - GAP - bh;
    var deltaDown = er.bottom - wantBottom;
    var roomDown = Math.max(0, (er.top - cr.top) - 4);
    var stepDown = Math.min(Math.max(0, deltaDown), roomDown);
    if (stepDown > 0 && sc.scrollTop + stepDown <= maxScroll && (er.bottom - stepDown) <= wantBottom + 1) {
      sc.scrollTop = Math.min(maxScroll, sc.scrollTop + stepDown);
      return;
    }
    /* 위쪽에 자리 만들기 */
    var wantTop = VM + GAP + bh;
    var deltaUp = wantTop - er.top;
    if (deltaUp > 0 && sc.scrollTop - deltaUp >= 0) {
      sc.scrollTop = Math.max(0, sc.scrollTop - deltaUp);
    }
  }

  function scrollTargetIntoView(el) {
    var sc = scrollableAncestor(el);
    if (!sc) return;
    if (sc.id === 'home') { scrollHomeTarget(el, sc); return; }
    /* 그 밖의 스크롤 영역(풍선 설정 카드·풍선 종류 카드 등) */
    var cr = sc.getBoundingClientRect();
    var er = el.getBoundingClientRect();
    var vh = window.innerHeight || document.documentElement.clientHeight;
    var bh = (Tour.bubbleSize && Tour.bubbleSize.h) || 140;
    var need = bh + GAP + 8;
    var tight = (er.top - cr.top < 8 || er.bottom > cr.bottom - 8);
    var noRoom = ((er.top - VM) < need && (vh - er.bottom - VM) < need);
    if (tight || noRoom) {
      try { el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'auto' }); }
      catch (e) { try { el.scrollIntoView(); } catch (e2) {} }
    }
  }

  function layoutOverlay(el, step) {
    var vw = window.innerWidth || document.documentElement.clientWidth;
    var vh = window.innerHeight || document.documentElement.clientHeight;
    var r = el.getBoundingClientRect();
    var x0 = clamp(r.left - HOLE_PAD, 0, vw);
    var y0 = clamp(r.top - HOLE_PAD, 0, vh);
    var x1 = clamp(r.right + HOLE_PAD, 0, vw);
    var y1 = clamp(r.bottom + HOLE_PAD, 0, vh);
    var w = Math.max(0, x1 - x0), h = Math.max(0, y1 - y0);

    var key = [Math.round(x0), Math.round(y0), Math.round(w), Math.round(h), vw, vh, step.id, Tour.bubbleSize.h].join('|');
    if (key === Tour.lastKey) return;
    Tour.lastKey = key;

    setRect(Tour.ring, x0, y0, w, h);
    setRect(Tour.glow, x0 - 3, y0 - 3, w + 6, h + 6);
    setRect(Tour.panes.top, 0, 0, vw, y0);
    setRect(Tour.panes.bottom, 0, y1, vw, Math.max(0, vh - y1));
    setRect(Tour.panes.left, 0, y0, x0, h);
    setRect(Tour.panes.right, x1, y0, Math.max(0, vw - x1), h);

    var bw = Tour.bubbleSize.w, bh = Tour.bubbleSize.h;
    var spaceBelow = vh - y1 - VM;
    var spaceAbove = y0 - VM;
    var place;
    if (step.placement === 'below') place = 'below';
    else if (step.placement === 'above') place = 'above';
    else if (spaceBelow >= bh + GAP) place = 'below';
    else if (spaceAbove >= bh + GAP) place = 'above';
    else place = (spaceBelow >= spaceAbove) ? 'below' : 'above';

    var top = place === 'below' ? (y1 + GAP) : (y0 - GAP - bh);
    top = clamp(top, VM, Math.max(VM, vh - VM - bh));
    var overlaps = !(top + bh <= y0 - 2 || top >= y1 + 2);
    if (overlaps) {
      var other = place === 'below' ? 'above' : 'below';
      var raw = other === 'below' ? (y1 + GAP) : (y0 - GAP - bh);
      var otop = clamp(raw, VM, Math.max(VM, vh - VM - bh));
      if (otop + bh <= y0 - 2 || otop >= y1 + 2) { place = other; top = otop; }
    }
    var left = clamp((r.left + r.right) / 2 - bw / 2, VM, Math.max(VM, vw - VM - bw));

    Tour.bubble.dataset.place = place;
    Tour.bubble.style.left = Math.round(left) + 'px';
    Tour.bubble.style.top = Math.round(top) + 'px';

    var cx = clamp((r.left + r.right) / 2 - left, 22, Math.max(22, bw - 22));
    var ax = clamp(cx - 8, 12, Math.max(12, bw - 26));
    Tour.arrow.style.left = Math.round(ax) + 'px';
    if (place === 'below') { Tour.arrow.style.top = '-8px'; Tour.arrow.style.bottom = ''; }
    else { Tour.arrow.style.bottom = '-8px'; Tour.arrow.style.top = ''; }
  }

  function tick() {
    if (!Tour.active) return;
    var vk = (window.innerWidth || 0) + 'x' + (window.innerHeight || 0);
    if (vk !== Tour.vpKey) { Tour.vpKey = vk; Tour.needSize = true; Tour.needScroll = true; Tour.lastKey = ''; }
    var step = Tour.steps[Tour.stepIndex];
    if (step) {
      var el = null;
      try { el = step.target && step.target(); } catch (e) { el = null; }
      if (el) {
        if (Tour.needSize) { measureBubble(); Tour.needSize = false; }
        if (Tour.needScroll) { Tour.needScroll = false; scrollTargetIntoView(el); }
        layoutOverlay(el, step);
        Tour.root.dataset.found = '1';
        Tour.ring.style.opacity = '1';
        Tour.glow.style.opacity = '';
      } else {
        Tour.root.dataset.found = '0';
        Tour.ring.style.opacity = '0';
        Tour.glow.style.opacity = '0';
      }
    }
    Tour.raf = requestAnimationFrame(tick);
  }

  /* ───────────────────────── 흐름 제어 ───────────────────────── */
  function curStep() {
    if (!Tour.active) return null;
    return Tour.steps[Tour.stepIndex] || null;
  }
  function activateStep() {
    if (!Tour.active || Tour.busy) return;
    var step = curStep();
    if (!step) return;
    Tour.busy = true;
    try {
      if (step.onTap) step.onTap();
      else next();
    } catch (e) {}
    setTimeout(function () { Tour.busy = false; }, 70);
  }
  function next() {
    if (!Tour.active) return;
    gotoStep(Tour.stepIndex + 1);
  }
  function gotoStep(index) {
    if (!Tour.active) return;
    if (index >= Tour.steps.length) { finishTour(Tour.finishMsg); return; }
    if (index < 0) index = 0;
    var prev = Tour.steps[Tour.stepIndex];
    Tour.stepIndex = index;
    var step = Tour.steps[index];
    /* 이전 단계가 남긴 화면 정리(풍선 종류 무대 rAF·곡 미리듣기 등) */
    try { if (prev && prev.onLeave) prev.onLeave(); } catch (e) {}
    try { if (step.onEnter) step.onEnter(); } catch (e) {}
    renderStep(step);
    Tour.lastKey = '';
    Tour.needScroll = true;
    Tour.needSize = true;
  }

  function startTour(kind) {
    if (Tour.active) return;
    var def = buildDef(kind);
    if (!def.steps.length) return;
    /* 튜토리얼이 방 상태(Firebase)를 쓰지 않도록 조용히 — 정리 후 해제 */
    try { window.__skTourQuiet = true; } catch (e) {}
    closePicker(true);
    ensureHome();
    var t = document.getElementById('toast');
    if (t) { clearTimeout(t._tm); t.classList.remove('show'); }
    ensureOverlay();
    Tour.kind = kind;
    Tour.finishMsg = def.finishMsg;
    Tour.steps = def.steps;
    Tour.steps.forEach(function (s, i) { s.num = i + 1; });
    Tour.total = def.steps.length;
    Tour.active = true;
    Tour.stepIndex = -1;
    Tour.busy = false;
    Tour.lastKey = '';
    Tour.vpKey = '';
    Tour.needSize = true;
    Tour.needScroll = true;
    Tour.root.hidden = false;
    Tour.root.dataset.kind = kind;
    Tour.root.dataset.found = '0';
    document.body.classList.add('skp-tour-on');
    gotoStep(0);
    cancelAnimationFrame(Tour.raf);
    Tour.raf = requestAnimationFrame(tick);
  }

  function hideOverlay() {
    if (Tour.root) Tour.root.hidden = true;
    cancelAnimationFrame(Tour.raf);
    Tour.raf = 0;
  }

  function cleanupTour() {
    var step = curStep();
    try { if (step && step.onLeave) step.onLeave(); } catch (e) {}
    Tour.active = false;
    Tour.stepIndex = -1;
    Tour.busy = false;
    hideOverlay();
    document.body.classList.remove('skp-tour-on');
    /* 어디에 있었든 항상 홈 보드로 깨끗하게 복귀 — 오디오·미리듣기·무대 rAF·모달까지 정리 */
    try { ensureHome(); } catch (e) {}
    stopPreview();
    closeBalloonGuide();
    closeBalloonBoard();
    try { window.__skTourQuiet = false; } catch (e) {}
    markDone();
  }

  function showToast(msg) {
    try {
      var t = document.getElementById('toast');
      if (!t) return;
      clearTimeout(t._tm);
      t.textContent = msg;
      t.classList.add('show');
      t._tm = setTimeout(function () { t.classList.remove('show'); }, 2800);
    } catch (e) {}
  }

  function finishTour(msg) {
    if (!Tour.active) return;
    var m = msg || Tour.finishMsg || DEFAULT_FINISH_MSG;
    cleanupTour();
    showToast(m);
    confetti();
  }

  function skipTour() {
    if (!Tour.active) return;
    cleanupTour();
    showSkipNotice();
  }

  /* ───────────────────────── 건너뛰기 안내 카드 · 축하 색종이 ───────────────────────── */
  function removeSkipNotice() {
    var old = document.getElementById('skpTourNotice');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    if (noticeKeyHandler) {
      try { window.removeEventListener('keydown', noticeKeyHandler, true); } catch (e) {}
      noticeKeyHandler = null;
    }
  }
  function showSkipNotice() {
    removeSkipNotice();
    var wrap = document.createElement('div');
    wrap.id = 'skpTourNotice';
    wrap.className = 'pnotice-root';
    wrap.innerHTML =
      '<div class="pnotice-backdrop" id="skpNoticeBackdrop"></div>' +
      '<div class="pnotice-card" role="dialog" aria-modal="true" aria-labelledby="skpNoticeMsg">' +
        '<div class="pnotice-ico" aria-hidden="true">📖</div>' +
        '<p class="pnotice-msg" id="skpNoticeMsg">' + SKIP_MSG + '</p>' +
        '<button type="button" class="pnotice-ok" id="skpNoticeOk">확인</button>' +
      '</div>';
    document.body.appendChild(wrap);
    function close() { removeSkipNotice(); }
    var ok = document.getElementById('skpNoticeOk');
    if (ok) ok.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); close(); });
    var bg = document.getElementById('skpNoticeBackdrop');
    if (bg) bg.addEventListener('click', function (e) { e.preventDefault(); close(); });
    noticeKeyHandler = function (e) {
      if (e.key === 'Escape' || e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); close(); }
    };
    window.addEventListener('keydown', noticeKeyHandler, true);
  }

  function confetti() {
    try {
      var old = document.getElementById('skpConfetti');
      if (old && old.parentNode) old.parentNode.removeChild(old);
      var wrap = document.createElement('div');
      wrap.id = 'skpConfetti';
      wrap.className = 'confetti-root';
      wrap.setAttribute('aria-hidden', 'true');
      var colors = ['#ffd60a', '#ff2e55', '#2f8bff', '#35e08a', '#ff9ecb', '#cbaaff'];
      var html = '';
      for (var i = 0; i < 42; i++) {
        var l = 6 + Math.random() * 88;
        var d = 0.9 + Math.random() * 0.9;
        var dl = Math.random() * 0.25;
        var c = colors[i % colors.length];
        var rot = Math.round(Math.random() * 360);
        var w = 6 + Math.round(Math.random() * 5);
        var h = 9 + Math.round(Math.random() * 6);
        html += '<i style="left:' + l.toFixed(1) + 'vw;width:' + w + 'px;height:' + h + 'px;background:' + c +
          ';animation-duration:' + d.toFixed(2) + 's;animation-delay:' + dl.toFixed(2) + 's;transform:rotate(' + rot + 'deg)"></i>';
      }
      wrap.innerHTML = html;
      document.body.appendChild(wrap);
      setTimeout(function () { try { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); } catch (e) {} }, 2400);
    } catch (e) {}
  }

  /* ───────────────────────── 📖 튜토리얼 선택 창 ───────────────────────── */
  function ensurePicker() {
    if (pickerEl) return pickerEl;
    var wrap = document.createElement('div');
    wrap.id = 'skpTourPicker';
    wrap.className = 'skp-picker';
    wrap.setAttribute('role', 'dialog');
    wrap.setAttribute('aria-modal', 'true');
    wrap.setAttribute('aria-label', '튜토리얼 선택');
    wrap.innerHTML =
      '<div class="skp-picker-bg" data-tp-close="1"></div>' +
      '<div class="skp-picker-card" role="document">' +
        '<button type="button" class="skp-picker-x" data-tp-close="1" aria-label="튜토리얼 닫기">✕</button>' +
        '<div class="skp-picker-head">' +
          '<h2>📖 튜토리얼</h2>' +
          '<p>보고 싶은 기능을 눌러 주세요. 화면에서 반짝이는 곳을 따라가면 쉬워요!</p>' +
        '</div>' +
        '<div id="skpPickerBody"></div>' +
        '<div class="skp-picker-foot"><button type="button" class="skp-picker-close" data-tp-close="1">닫기</button></div>' +
      '</div>';
    document.body.appendChild(wrap);
    pickerEl = wrap;
    wrap.addEventListener('click', function (e) {
      var t = e.target && e.target.closest ? e.target.closest('[data-tp-close], #tpkQuick, #tpkCore, [data-tpk-mode]') : null;
      if (!t || !wrap.contains(t)) return;
      if (t.hasAttribute('data-tp-close')) { e.preventDefault(); closePicker(); return; }
      if (t.id === 'tpkQuick') {
        e.preventDefault(); closePicker();
        setTimeout(function () { if (!Tour.active) startTour('sensor'); }, 140);
        return;
      }
      if (t.id === 'tpkCore') {
        e.preventDefault(); closePicker();
        setTimeout(function () { if (!Tour.active) startTour('core'); }, 140);
        return;
      }
      var mode = t.getAttribute('data-tpk-mode');
      if (!mode) return;
      e.preventDefault();
      closePicker();
      setTimeout(function () { if (!Tour.active) startTour(mode); }, 140);
    });
    return wrap;
  }

  function renderPicker() {
    if (!pickerEl) return;
    var body = pickerEl.querySelector('#skpPickerBody');
    if (!body) return;
    var html = '';
    /* 맨 위: 📡 센서 연결 · 기본 세팅 */
    html += '<button type="button" class="tpk-quick" id="tpkQuick" data-tpk-quick="1">' +
      '<span class="tpk-qico" aria-hidden="true">📡</span>' +
      '<span class="tpk-body"><b>센서 연결 · 기본 세팅</b><small>미트 폰(센서 앱) 연결과 감도 맞추기 — 바로 볼 수 있어요!</small></span>' +
      '<span class="tpk-always">추천</span>' +
      '<span class="tpk-chev" aria-hidden="true">›</span>' +
      '</button>';
    /* 그 아래: 처음부터 핵심 보기 (자동으로 뜨지 않으니 여기서 원할 때만!) */
    html += '<button type="button" class="tpk-quick tpk-core" id="tpkCore" data-tpk-core="1">' +
      '<span class="tpk-qico core" aria-hidden="true">🧭</span>' +
      '<span class="tpk-body"><b>처음부터 핵심 보기</b><small>4단계로 스마트킥 기본 흐름만 빠르게 둘러보기</small></span>' +
      '<span class="tpk-always core">4단계</span>' +
      '<span class="tpk-chev" aria-hidden="true">›</span>' +
      '</button>';
    /* 모드 8가지 — 도장용은 모두 열림 */
    html += '<div class="tpk-sec"><span>모드 ' + MODES.length + '가지</span><span class="tpk-line"></span>' +
      '<span class="tpk-state paid">✅ 도장용 · ' + MODES.length + '개 모두 열림</span></div>';
    html += '<div class="tpk-grid">';
    for (var i = 0; i < MODES.length; i++) {
      var m = MODES[i];
      html += '<button type="button" class="tpk-tile is-open"' +
        ' data-tpk-mode="' + m.id + '" data-locked="0"' +
        ' aria-label="' + m.title + ' 사용법 보기"' +
        ' title="' + m.title + ' 사용법 보기"' +
        ' style="--tint:' + m.tint + '">' +
        '<span class="tpk-ico" aria-hidden="true">' + m.ico + '</span>' +
        '<span class="tpk-body"><b>' + m.ico + ' ' + m.title + '</b><small>' + m.sub + '</small></span>' +
        '<span class="tpk-chev" aria-hidden="true">›</span>' +
        '</button>';
    }
    html += '</div>';
    body.innerHTML = html;
    pickerEl.dataset.openCount = String(MODES.length);
  }

  function openPicker() {
    if (Tour.active) return;
    ensurePicker();
    renderPicker();
    closeBoardModals();
    pickerOpen = true;
    pickerEl.classList.add('show');
    var card = pickerEl.querySelector('.skp-picker-card');
    if (card) card.scrollTop = 0;
  }
  function closePicker() {
    if (!pickerEl) { pickerOpen = false; return; }
    pickerOpen = false;
    pickerEl.classList.remove('show');
  }

  /* ───────────────────────── 전역 이벤트 ───────────────────────── */
  function bindGlobal() {
    /* 클릭 (캡처 단계): 튜토리얼 중 강조 대상 클릭 가로채기 · 📖 튜토리얼 버튼 열기 */
    document.addEventListener('click', function (e) {
      var t = e.target;
      if (!t || !t.closest) return;

      if (Tour.active) {
        if (t.closest('#skpTour')) return;   /* 말풍선·건너뛰기는 자기 리스너가 처리 */
        var step = curStep();
        if (!step) return;
        var el = null;
        try { el = step.target && step.target(); } catch (err) { el = null; }
        if (el && (t === el || (el.contains && el.contains(t)))) {
          e.preventDefault();
          if (e.stopPropagation) e.stopPropagation();
          if (e.stopImmediatePropagation) e.stopImmediatePropagation();
          activateStep();
          return;
        }
        if (!t.closest('#skpTourNotice')) {
          e.preventDefault();
          if (e.stopPropagation) e.stopPropagation();
          if (e.stopImmediatePropagation) e.stopImmediatePropagation();
        }
        return;
      }
      if (pickerOpen) return;  /* 선택 창 안 클릭은 선택 창 리스너가 처리 */
      if (t.closest('#tourBtn')) {
        e.preventDefault();
        if (e.stopPropagation) e.stopPropagation();
        openPicker();
      }
    }, true);

    /* 키보드 (캡처 단계): 튜토리얼·선택 창이 열려 있으면 경기 단축키가 새지 않게 */
    window.addEventListener('keydown', function (e) {
      if (noticeKeyHandler) return;
      if (pickerOpen) {
        if (e.key === 'Escape') {
          e.preventDefault();
          if (e.stopPropagation) e.stopPropagation();
          if (e.stopImmediatePropagation) e.stopImmediatePropagation();
          closePicker();
        } else if (e.key.length === 1 || e.key === 'Enter' || e.key === 'Backspace' || e.key.indexOf('Arrow') === 0) {
          if (e.stopPropagation) e.stopPropagation();
          if (e.stopImmediatePropagation) e.stopImmediatePropagation();
        }
        return;
      }
      if (!Tour.active) return;
      if (e.key === 'Escape') {
        e.preventDefault();
        if (e.stopPropagation) e.stopPropagation();
        if (e.stopImmediatePropagation) e.stopImmediatePropagation();
        skipTour();
        return;
      }
      if (e.key.length === 1 || e.key === 'Enter' || e.key === 'Backspace' || e.key.indexOf('Arrow') === 0) {
        e.preventDefault();
        if (e.stopPropagation) e.stopPropagation();
        if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      }
    }, true);
  }

  /* ───────────────────────── 시작 ───────────────────────── */
  function boot() {
    ensureOverlay();
    bindGlobal();
  }

  window.SmartKickTour = {
    start: function (kind) { startTour(kind || 'core'); },
    skip: function () { skipTour(); },
    finish: function () { finishTour(Tour.finishMsg); },
    openPicker: function () { openPicker(); },
    closePicker: function () { closePicker(); },
    isActive: function () { return Tour.active; },
    isPickerOpen: function () { return pickerOpen; },
    isDone: readDone,
    current: function () {
      var s = curStep();
      return s ? { id: s.id, num: s.num, total: Tour.total, kind: Tour.kind } : null;
    },
    targetEl: function () {
      var s = curStep();
      try { return (s && s.target) ? s.target() : null; } catch (e) { return null; }
    },
    isTrialOnly: isTrialOnly,
    modeAllowed: modeAllowed,
    modes: MODES.map(function (m) { return m.id; }),
    modeInfo: function (id) {
      for (var i = 0; i < MODES.length; i++) if (MODES[i].id === id) return MODES[i];
      return null;
    }
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
