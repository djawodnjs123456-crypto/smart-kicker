(function () {
  var KEY = 'sk_owner_gate_v2';
  var HASH = '082ece951b55b61f0b6be6f0a45195a5ec8dabd948ad05ce507daf8f80f24e78';
  var SALT = 'sk_jw_salt_2026:';

  try {
    if (localStorage.getItem(KEY) === HASH) return;
  } catch (e) {}

  function sha256Hex(str, cb) {
    if (window.crypto && crypto.subtle && window.TextEncoder) {
      crypto.subtle.digest('SHA-256', new TextEncoder().encode(str)).then(function (buf) {
        var b = new Uint8Array(buf), out = '';
        for (var i = 0; i < b.length; i++) out += ('0' + b[i].toString(16)).slice(-2);
        cb(out);
      }, function () { cb(''); });
    } else {
      cb('');
    }
  }

  function mountGate() {
    if (document.getElementById('skOwnerGate')) return;
    var el = document.createElement('div');
    el.id = 'skOwnerGate';
    el.style.cssText = 'position:fixed;inset:0;z-index:999999;background:radial-gradient(900px 520px at 50% -10%,rgba(255,46,85,.24),transparent 62%),radial-gradient(800px 480px at 50% 115%,rgba(56,120,255,.20),transparent 62%),#05070f;display:flex;align-items:center;justify-content:center;padding:24px;font-family:"NanumSquareRound","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;color:#eef2ff';
    el.innerHTML =
      '<div style="width:100%;max-width:380px;background:#0d1322;border:1px solid rgba(255,255,255,.14);border-radius:24px;padding:30px 24px;text-align:center;box-shadow:0 24px 60px rgba(0,0,0,.6)">' +
        '<div style="font-size:34px;margin-bottom:8px">🔐</div>' +
        '<div style="font-size:21px;font-weight:800;margin-bottom:6px">우리 도장 전용 스마트킥</div>' +
        '<div style="font-size:14px;color:#94a0c0;margin-bottom:20px">비밀번호를 입력해 주세요 (1회 인증 후 저장됩니다)</div>' +
        '<form id="skOwnerGateForm" style="display:flex;flex-direction:column;gap:12px">' +
          '<input id="skOwnerGateInput" type="password" inputmode="numeric" autocomplete="off" placeholder="비밀번호 입력" style="width:100%;box-sizing:border-box;padding:14px 16px;border-radius:14px;border:1px solid rgba(255,255,255,.18);background:#070b16;color:#fff;font-size:18px;font-weight:700;text-align:center;outline:none" />' +
          '<button type="submit" style="width:100%;padding:14px;border:0;border-radius:14px;background:linear-gradient(135deg,#ff3b60,#ff1f4c);color:#fff;font-size:16px;font-weight:800;cursor:pointer">잠금 해제</button>' +
        '</form>' +
        '<div id="skOwnerGateErr" style="min-height:18px;margin-top:10px;font-size:13px;color:#ff6b81"></div>' +
      '</div>';
    document.body.appendChild(el);

    var form = document.getElementById('skOwnerGateForm');
    var input = document.getElementById('skOwnerGateInput');
    var err = document.getElementById('skOwnerGateErr');
    setTimeout(function () { try { input.focus(); } catch (e) {} }, 60);

    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var v = (input.value || '').trim();
      if (!v) { err.textContent = '비밀번호를 입력해 주세요'; return; }
      sha256Hex(SALT + v, function (h) {
        if (h === HASH) {
          try { localStorage.setItem(KEY, HASH); } catch (e) {}
          el.remove();
        } else {
          err.textContent = '비밀번호가 맞지 않습니다';
          input.value = '';
          try { input.focus(); } catch (e) {}
        }
      });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mountGate);
  else mountGate();
})();
