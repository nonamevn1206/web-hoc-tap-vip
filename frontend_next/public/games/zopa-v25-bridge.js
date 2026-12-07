/* Zopalish V25.3 Origin-Checked Game Bridge — Zero raw auth tokens, stuck-key guard, 1/2/3 offer detection, ZopaQuest hooks & touch relay. */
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
  var pressedKeys = {};
  var lastOfferSignature = '';
  var readySent = false;
  var nextAutoCheckpointMs = 38000;
  var autoCheckpointCount = 0;

  function detectCanvasActive() {
    try {
      var canvases = document.querySelectorAll('canvas');
      for (var i = 0; i < canvases.length; i++) {
        var r = canvases[i].getBoundingClientRect();
        if (r.width >= 90 && r.height >= 70) return true;
      }
      if (document.body && document.body.innerText.trim().length > 40) {
        return Boolean(document.querySelector('[data-zopa-game-stage], #stage, #game, #app, main, button'));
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

  function dispatchSyntheticKey(kind, key, code, keyCode) {
    try {
      var evt = new KeyboardEvent(kind, {
        key: key,
        code: code || key,
        keyCode: keyCode || 0,
        which: keyCode || 0,
        bubbles: true,
        cancelable: true,
      });
      (document.activeElement || document.body || window).dispatchEvent(evt);
      window.dispatchEvent(evt);
    } catch (_) {}
  }

  function releaseAllPressedKeys() {
    var keys = Object.keys(pressedKeys);
    for (var i = 0; i < keys.length; i++) {
      var info = pressedKeys[keys[i]];
      if (info) {
        dispatchSyntheticKey('keyup', info.key, info.code, info.keyCode);
      }
    }
    pressedKeys = {};
  }

  function inspectUiState() {
    try {
      var lvl = document.querySelector('.levelup-screen');
      var offerBtns = document.querySelectorAll('.levelup-screen .level-card[data-offer], [data-zopa-offer]');
      var visible = false;
      if (lvl) {
        var st = window.getComputedStyle(lvl);
        visible = st.display !== 'none' && st.visibility !== 'hidden' && st.opacity !== '0';
      }
      if (visible && offerBtns && offerBtns.length > 0) {
        var choices = [];
        for (var i = 0; i < offerBtns.length; i++) {
          var b = offerBtns[i];
          var t = b.querySelector('.card-title');
          choices.push({
            index: Number(b.getAttribute('data-offer') || i),
            label: (t ? t.textContent : b.textContent || '').trim().slice(0, 48),
          });
        }
        var sig = 'offer:' + choices.map(function (c) { return c.index + ':' + c.label; }).join('|');
        if (sig !== lastOfferSignature) {
          lastOfferSignature = sig;
          postToHost({
            type: 'zopa_v25_state',
            state: 'levelup_choice',
            offerCount: choices.length,
            choices: choices,
          });
        }
        return;
      }
      if (lastOfferSignature !== '') {
        lastOfferSignature = '';
        postToHost({
          type: 'zopa_v25_state',
          state: 'playing',
          offerCount: 0,
          choices: [],
        });
      }
    } catch (_) {}
  }

  window.addEventListener('keydown', function (ev) {
    if (!ev) return;
    if (ev.isTrusted) {
      keyActions += 1;
      pressedKeys[ev.code || ev.key] = { key: ev.key, code: ev.code, keyCode: ev.keyCode };
    }
    if (document.hasFocus() && (ev.code === 'Space' || ev.code === 'ArrowUp' || ev.code === 'ArrowDown' || ev.code === 'ArrowLeft' || ev.code === 'ArrowRight')) {
      ev.preventDefault();
    }
  }, true);

  window.addEventListener('keyup', function (ev) {
    if (ev && (ev.code || ev.key)) {
      delete pressedKeys[ev.code || ev.key];
    }
  }, true);

  window.addEventListener('pointerdown', function (ev) {
    if (ev && ev.isTrusted) pointerActions += 1;
    setTimeout(inspectUiState, 60);
  }, true);

  window.addEventListener('blur', releaseAllPressedKeys);
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) releaseAllPressedKeys();
  });

  window.__ZOPA_TRIGGER_QUEST__ = function (detail) {
    pointerActions += 1;
    postToHost({
      type: 'zopa_v25_quest_trigger',
      trigger: (detail && detail.trigger) || 'gameplay_milestone',
      context: (detail && detail.context) || '',
      score: Number((detail && detail.score) || 0),
    });
  };

  window.addEventListener('message', function (ev) {
    if (!ev || ev.origin !== parentOrigin || !ev.data || typeof ev.data !== 'object') return;
    var msg = ev.data;
    if (msg.type === 'zopa_v25_input' && typeof msg.key === 'string') {
      var kind = msg.kind === 'up' ? 'keyup' : 'keydown';
      var code = typeof msg.code === 'string' ? msg.code : msg.key;
      var keyCode = Number(msg.keyCode || 0);
      if (kind === 'keydown') {
        pressedKeys[code || msg.key] = { key: msg.key, code: code, keyCode: keyCode };
        keyActions += 1;
      } else {
        delete pressedKeys[code || msg.key];
      }
      dispatchSyntheticKey(kind, msg.key, code, keyCode);
      setTimeout(inspectUiState, 60);
    } else if (msg.type === 'zopa_v25_choice') {
      var idx = Number(msg.index || 0);
      var btn =
        document.querySelector('.levelup-screen .level-card[data-offer="' + idx + '"]') ||
        document.querySelector('[data-zopa-offer="' + idx + '"]');
      if (btn && typeof btn.click === 'function') {
        btn.click();
      }
      var digit = String(idx + 1);
      dispatchSyntheticKey('keydown', digit, 'Digit' + digit, 49 + idx);
      setTimeout(function () {
        dispatchSyntheticKey('keyup', digit, 'Digit' + digit, 49 + idx);
        inspectUiState();
      }, 40);
      keyActions += 1;
    } else if (msg.type === 'zopa_v25_pause') {
      paused = Boolean(msg.paused);
      if (paused) releaseAllPressedKeys();
      try {
        var stageMedia = document.querySelectorAll('audio,video');
        for (var j = 0; j < stageMedia.length; j++) {
          if (paused) stageMedia[j].pause();
        }
      } catch (_) {}
      window.dispatchEvent(new CustomEvent('zopa:host-pause', { detail: { paused: paused } }));
    } else if (msg.type === 'zopa_v25_mute') {
      muted = Boolean(msg.muted);
      try {
        var media = document.querySelectorAll('audio,video');
        for (var i = 0; i < media.length; i++) {
          media[i].muted = muted;
        }
      } catch (_) {}
      window.dispatchEvent(new CustomEvent('zopa:host-mute', { detail: { muted: muted } }));
    } else if (msg.type === 'zopa_v25_fit_mode') {
      var stage = document.getElementById('stage');
      if (stage) {
        stage.style.objectFit = msg.mode === 'fill' ? 'cover' : 'contain';
      }
    }
  });

  function emitTelemetry(type) {
    var now = Date.now();
    if (!paused && !document.hidden) {
      activeMs += Math.min(2500, Math.max(0, now - lastTick));
    }
    lastTick = now;
    inspectUiState();
    var activeCanvas = detectCanvasActive();
    if (activeCanvas && !readySent) {
      readySent = true;
      postToHost({ type: 'zopa_v25_ready', canvasActive: true, title: document.title || gameId });
    }
    if (
      activeCanvas &&
      !paused &&
      activeMs >= nextAutoCheckpointMs &&
      keyActions + pointerActions >= 6 &&
      autoCheckpointCount < 4
    ) {
      autoCheckpointCount += 1;
      nextAutoCheckpointMs = activeMs + 48000;
      postToHost({
        type: 'zopa_v25_quest_trigger',
        trigger: 'gameplay_english_checkpoint',
        context: gameId,
        playtimeSec: Math.round((activeMs / 1000) * 10) / 10,
      });
    }
    postToHost({
      type: type || 'zopa_v25_telemetry',
      playtimeSec: Math.round((activeMs / 1000) * 10) / 10,
      wallElapsedSec: Math.round(((now - startedAt) / 1000) * 10) / 10,
      actionsCount: keyActions + pointerActions,
      keyActions: keyActions,
      pointerActions: pointerActions,
      canvasActive: activeCanvas,
      paused: paused,
      title: document.title || gameId,
    });
  }

  window.addEventListener('DOMContentLoaded', function () {
    setTimeout(function () {
      if (!readySent && detectCanvasActive()) {
        readySent = true;
        emitTelemetry('zopa_v25_ready');
      }
    }, 90);
  });

  window.addEventListener('load', function () {
    emitTelemetry('zopa_v25_ready');
    try {
      window.focus();
      var canvas = document.querySelector('canvas');
      if (canvas && canvas.setAttribute) {
        if (!canvas.hasAttribute('tabindex')) canvas.setAttribute('tabindex', '0');
      }
      if (typeof MutationObserver !== 'undefined' && document.body) {
        var mo = new MutationObserver(function () {
          inspectUiState();
        });
        mo.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class'] });
      }
    } catch (_) {}
  });

  window.__zopaV25Bridge = {
    reportScore: function (score, eventType, meta) {
      pointerActions += 1;
      postToHost({
        type: 'zopa_v25_telemetry',
        eventType: eventType || 'score',
        score: Number(score || 0),
        meta: meta || {},
        playtimeSec: Math.round((activeMs / 1000) * 10) / 10,
        actionsCount: keyActions + pointerActions,
        canvasActive: detectCanvasActive(),
      });
    },
    triggerEnglishCheckpoint: function (triggerName) {
      postToHost({
        type: 'zopa_v25_quest_trigger',
        trigger: triggerName || 'gameplay_english_checkpoint',
        context: gameId,
        playtimeSec: Math.round((activeMs / 1000) * 10) / 10,
      });
    },
  };

  setInterval(function () {
    emitTelemetry('zopa_v25_telemetry');
  }, 650);
})();
