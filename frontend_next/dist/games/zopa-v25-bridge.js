/* Zopalish V25.0 Origin-Checked Game Bridge — Zero raw auth tokens, honest telemetry & parent touch relay. */
(function () {
  'use strict';
  if (typeof window === 'undefined') return;
  var scriptEl = document.currentScript;
  var gameId = (scriptEl && scriptEl.getAttribute('data-game-id')) || '';
  var parentOrigin = window.location.origin;

  var startedAt = Date.now();
  var activeMs = 0;
  var lastTick = Date.now();
  var keyActions = 0;
  var pointerActions = 0;
  var muted = false;
  var paused = false;

  function detectCanvasActive() {
    try {
      var canvases = document.querySelectorAll('canvas');
      for (var i = 0; i < canvases.length; i++) {
        var r = canvases[i].getBoundingClientRect();
        if (r.width >= 120 && r.height >= 90) return true;
      }
    } catch (_) {}
    return false;
  }

  function postToHost(payload) {
    try {
      if (window.parent && window.parent !== window) {
        window.parent.postMessage(
          Object.assign({ source: 'zopa_v25_game_bridge', gameId: gameId }, payload),
          parentOrigin
        );
      }
    } catch (_) {}
  }

  window.addEventListener('keydown', function (ev) {
    if (ev && ev.isTrusted) keyActions += 1;
  }, true);

  window.addEventListener('pointerdown', function (ev) {
    if (ev && ev.isTrusted) pointerActions += 1;
  }, true);

  // Also count trusted touch/mouse input triggered via parent D-pad / Action buttons
  window.addEventListener('message', function (ev) {
    if (!ev || ev.origin !== parentOrigin || !ev.data || typeof ev.data !== 'object') return;
    var msg = ev.data;
    if (msg.type === 'zopa_v25_input' && typeof msg.key === 'string') {
      var kind = msg.kind === 'up' ? 'keyup' : 'keydown';
      var code = typeof msg.code === 'string' ? msg.code : msg.key;
      var keyCode = Number(msg.keyCode || 0);
      try {
        var evt = new KeyboardEvent(kind, {
          key: msg.key,
          code: code,
          keyCode: keyCode,
          which: keyCode,
          bubbles: true,
          cancelable: true,
        });
        (document.activeElement || document.body || window).dispatchEvent(evt);
        window.dispatchEvent(evt);
        if (kind === 'keydown') keyActions += 1;
      } catch (_) {}
    } else if (msg.type === 'zopa_v25_pause') {
      paused = Boolean(msg.paused);
    } else if (msg.type === 'zopa_v25_mute') {
      muted = Boolean(msg.muted);
      try {
        var media = document.querySelectorAll('audio,video');
        for (var i = 0; i < media.length; i++) {
          media[i].muted = muted;
        }
      } catch (_) {}
    }
  });

  function emitTelemetry(type) {
    var now = Date.now();
    if (!paused && !document.hidden) {
      activeMs += Math.min(2500, Math.max(0, now - lastTick));
    }
    lastTick = now;
    postToHost({
      type: type || 'zopa_v25_telemetry',
      playtimeSec: Math.round((activeMs / 1000) * 10) / 10,
      wallElapsedSec: Math.round(((now - startedAt) / 1000) * 10) / 10,
      actionsCount: keyActions + pointerActions,
      keyActions: keyActions,
      pointerActions: pointerActions,
      canvasActive: detectCanvasActive(),
      paused: paused,
      title: document.title || gameId,
    });
  }

  window.addEventListener('load', function () {
    emitTelemetry('zopa_v25_ready');
    try {
      window.focus();
      var canvas = document.querySelector('canvas');
      if (canvas && canvas.setAttribute) {
        if (!canvas.hasAttribute('tabindex')) canvas.setAttribute('tabindex', '0');
      }
    } catch (_) {}
  });

  setInterval(function () {
    emitTelemetry('zopa_v25_telemetry');
  }, 1000);
})();
