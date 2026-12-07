/* ZopaGameHub Safe Origin-Checked Telemetry Bridge (Zero Tokens, Zero Auth Secrets) */
(function () {
  var scriptEl = document.currentScript;
  var gameId = (scriptEl && scriptEl.getAttribute('data-game-id')) || 'unknown_game';
  var parentOrigin = window.location.origin;
  var startAt = Date.now();
  var actionCount = 0;
  var lastEmit = 0;

  function safePost(payload) {
    if (!window.parent || window.parent === window) return;
    try {
      window.parent.postMessage(
        Object.assign({ source: 'zopa-gamehub', gameId: gameId, ts: Date.now() }, payload),
        parentOrigin
      );
    } catch (_e) {}
  }

  // Forward safe gameplay activity milestones (never transmit credentials or PII)
  function bumpAction(kind) {
    actionCount += 1;
    var now = Date.now();
    if (now - lastEmit >= 2500) {
      lastEmit = now;
      safePost({
        type: 'ZOPA_GAME_HEARTBEAT',
        actionCount: actionCount,
        elapsedSec: Math.round((now - startAt) / 1000),
        lastAction: kind,
      });
    }
  }

  window.addEventListener('keydown', function (ev) {
    if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space', 'Enter', 'KeyZ', 'KeyX', 'KeyW', 'KeyA', 'KeyS', 'KeyD'].indexOf(ev.code) >= 0) {
      bumpAction('key_' + ev.code);
    }
  });

  window.addEventListener('pointerdown', function () {
    bumpAction('pointer');
  });

  window.addEventListener('message', function (ev) {
    if (ev.origin !== parentOrigin) return;
    var msg = ev.data || {};
    if (msg && msg.type === 'ZOPA_HOST_CONTROL') {
      if (msg.action === 'focus') {
        window.focus();
      } else if (msg.action === 'pressKey' && msg.code) {
        try {
          window.dispatchEvent(new KeyboardEvent('keydown', { key: msg.key || msg.code, code: msg.code, bubbles: true }));
          setTimeout(function () {
            window.dispatchEvent(new KeyboardEvent('keyup', { key: msg.key || msg.code, code: msg.code, bubbles: true }));
          }, 90);
        } catch (_err) {}
      }
    }
  });

  window.addEventListener('load', function () {
    safePost({ type: 'ZOPA_GAME_READY', title: document.title });
  });
})();
