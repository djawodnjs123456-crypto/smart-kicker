/* SMART KICKER 서비스 워커 - 오프라인/설치용 캐시
 * 파일을 고치면 CACHE 버전을 올려 주세요. (예: smartkick-v2)
 * ▸ v76 뒤에 문구·차트만 고친 업데이트도 기기에 내려가도록, 설치는 cache:'reload' 로 새로 받습니다.
 */
const CACHE = 'smartkick-v111';
/* 파일을 고칠 때는 CACHE 와 아래 ?v= 번호를 함께 올려 주세요.
 * (index.html/sensor.html 의 script 주소와 같은 번호여야 오프라인 캐시가 맞습니다) */
const ASSETS = [
  './',
  './index.html',
  './sensor.html',
  './rhythm-maker.html',
  './manifest.json',
  './manifest-sensor.json',
  './icon.svg',
  './icon-192.png',
  './icon-512.png',
  './icon-sensor-192.png',
  './icon-sensor-512.png',
  './js/core.js?v=111',
  './js/sensor-core.js?v=111',
  './js/sfx.js?v=111',
  './js/owner-gate.js?v=111',
  './tour.js?v=111',
  './vendor/qrcode.min.js',
  './art/run-bg-wide.jpg',
  './art/run-ground-wide.jpg',
  './art/run-finish.png',
  './art/run-red.png',
  './art/run-blue.png',
  './art/run-red-2.png',
  './art/run-blue-2.png',
  './art/album-basic110.png',
  './art/album-fast130.png',
  './art/album-kpop60.png',
  './art/album-custom.png',
  './art/album-arrest.png',
  './art/album-musthavelove.png',
  './art/album-quit.png',
  './art/album-hello.png',
  './art/album-hypeboy.png',
  './art/album-beethoven.png',
  './art/album-neon.png',
  './art/album-ajunice.png',
  './art/album-redred.png',
  './art/album-apt.png',
  './art/album-supernova.png',
  './art/album-bad.png',
  './art/album-sodapop.png',
  './audio/fanfare.mp3',
  './audio/kick.wav',
  './audio/swipe.mp3',
  './audio/result-roll.mp3',
  './audio/result-grade.mp3',
  './audio/fail.mp3',
  './audio/diff-select.mp3',
  './audio/kpop-max-60s.mp3',
  './audio/arrest-83s.mp3',
  './audio/must-have-love-78s.mp3',
  './audio/quit-78s.mp3',
  './audio/hello-109s.mp3',
  './audio/hypeboy-90s.mp3',
  './audio/beethoven-80s.mp3',
  './audio/neon-67s.mp3',
  './audio/ajunice-55s.mp3',
  './audio/redred-72s.mp3',
  './audio/apt-57s.mp3',
  './audio/supernova-56s.mp3',
  './audio/bad-54s.mp3',
  './audio/sodapop-39s.mp3',
  './vendor/fonts/NanumSquareRoundR.woff2',
  './vendor/fonts/NanumSquareRoundB.woff2',
  './vendor/fonts/NanumSquareRoundEB.woff2'
];

self.addEventListener('install', function (e) {
  e.waitUntil(
    caches.open(CACHE)
      .then(function (c) {
        /* addAll 은 브라우저 HTTP 캐시에 이미 받아 둔 사본을 다시 쓸 수 있어서,
         * 캐시 이름을 그대로 둔 업데이트(예: v76 안에서 차트·문구만 고친 경우)가
         * 기기에 안 내려갈 수 있습니다. 그래서 cache:'reload' 로 하나씩 새로 받아 덮어씁니다.
         * (하나라도 실패해도 설치는 끝나게 .catch 로 감쌈) */
        return Promise.all(ASSETS.map(function (u) {
          return fetch(new Request(u, { cache: 'reload' }))
            .then(function (res) { if (res && res.ok) return c.put(u, res); })
            .catch(function () {});
        }));
      })
      .catch(function () {})
      .then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function (e) {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // Firebase / 음성 등 외부 요청은 그대로 네트워크로
  if (url.origin !== location.origin) return;

  // 문서는 네트워크 우선(새 버전 반영), 실패하면 캐시
  if (req.mode === 'navigate' || /\.html?$/.test(url.pathname)) {
    e.respondWith(
      fetch(req).then(function (res) {
        const copy = res.clone();
        caches.open(CACHE).then(function (c) { c.put(req, copy); }).catch(function () {});
        return res;
      }).catch(function () { return caches.match(req).then(function (r) { return r || caches.match('./index.html'); }); })
    );
    return;
  }

  // 정적 파일은 캐시 우선
  e.respondWith(
    caches.match(req).then(function (hit) {
      if (hit) return hit;
      return fetch(req).then(function (res) {
        const copy = res.clone();
        caches.open(CACHE).then(function (c) { c.put(req, copy); }).catch(function () {});
        return res;
      });
    })
  );
});
