/* ==========================================================================
   Blob Knight — Zopalish English Quest RPG Adapter
   - Replaces steam.js cleanly (no Steamworks / no unguarded storage)
   - Strict postMessage lifecycle (ZOPA_INIT_PACK, ZOPA_PAUSE, ZOPA_RESUME,
     ZOPA_MUTE, ZOPA_SET_CEFR, ZOPA_RESTART, ZOPA_EVENT_RUN, ZOPA_EVENT_WORD)
   - Integrates contextual CEFR English challenges into Gate Seals, Secret
     Vaults, and Campfire Merchant Scrolls without blocking core RPG combat!
   ========================================================================== */
"use strict";

/* Safe Steamworks no-op stub so omitted steam.js never breaks game.js/meta.js */
const STEAM = {
  available: false,
  unlock() { return false; },
  save() { return false; },
  load() { return null; },
};

(function initZopaBlobKnightAdapter() {
  const STARTER_PACK = [
    { word: "courage", vi: "lòng dũng cảm", ipa: "/ˈkʌr.ɪdʒ/", pos: "n", cefr: "B1", example: "The knight showed great courage in the dark forest." },
    { word: "shield", vi: "chiếc khiên", ipa: "/ʃiːld/", pos: "n", cefr: "A2", example: "Raise your shield to block the incoming arrows." },
    { word: "treasure", vi: "kho báu", ipa: "/ˈtreʒ.ər/", pos: "n", cefr: "A2", example: "Ancient treasure rests behind the locked vault." },
    { word: "victory", vi: "chiến thắng", ipa: "/ˈvɪk.tər.i/", pos: "n", cefr: "B1", example: "Teamwork and patience led the hero to victory." },
    { word: "merchant", vi: "thương nhân", ipa: "/ˈmɜː.tʃənt/", pos: "n", cefr: "B2", example: "A traveling merchant sells potions by the campfire." },
    { word: "fortress", vi: "pháo đài", ipa: "/ˈfɔː.trəs/", pos: "n", cefr: "B2", example: "They crossed the stone bridge toward the fortress." },
    { word: "resilient", vi: "kiên cường", ipa: "/rɪˈzɪl.i.ənt/", pos: "adj", cefr: "C1", example: "A resilient explorer recovers quickly after setbacks." },
    { word: "elixir", vi: "thuốc tiên", ipa: "/ɪˈlɪk.sər/", pos: "n", cefr: "C1", example: "Drink this healing elixir before facing the boss." },
    { word: "shadow", vi: "bóng tối", ipa: "/ˈʃæd.əʊ/", pos: "n", cefr: "A2", example: "Something moved quietly inside the shadow." },
    { word: "restore", vi: "khôi phục", ipa: "/rɪˈstɔːr/", pos: "v", cefr: "B1", example: "Resting at the shrine will restore your strength." },
    { word: "ambush", vi: "phục kích", ipa: "/ˈæm.bʊʃ/", pos: "n", cefr: "B2", example: "Watch the cracked walls for a hidden ambush." },
    { word: "wisdom", vi: "sự thông thái", ipa: "/ˈwɪz.dəm/", pos: "n", cefr: "B1", example: "True wisdom helps a warrior choose the right path." },
  ];

  const state = {
    cefr: "ALL",
    words: [...STARTER_PACK],
    sentences: [],
    highScore: 0,
    questTotal: 0,
    questCorrect: 0,
    usedWords: new Set(),
    merchantDiscountedDepth: -1,
    activeQuiz: false,
  };

  function emitToHost(type, payload) {
    try {
      if (window.parent && window.parent !== window) {
        window.parent.postMessage(
          {
            source: "zopalish-game",
            gameId: "blob_knight",
            type,
            payload: payload || {},
          },
          "*"
        );
      }
    } catch (_) {}
  }

  function sanitizeWord(item) {
    if (!item || typeof item !== "object") return null;
    const word = String(item.word || "").trim();
    const vi = String(item.vi || item.meaning_vi || item.answer || "").trim();
    if (!word || !vi) return null;
    return {
      word: word.slice(0, 48),
      vi: vi.slice(0, 100),
      ipa: String(item.ipa || item.ipa_us || item.ipa_uk || "").trim().slice(0, 48),
      pos: String(item.pos || "").trim().slice(0, 16),
      cefr: String(item.cefr || state.cefr || "B1").trim().toUpperCase().slice(0, 6),
      example: String(item.example || "").trim().slice(0, 200),
    };
  }

  function computeRunScore() {
    const kills = Number(typeof G !== "undefined" ? G.kills : 0) || 0;
    const level = Math.max(1, Number(typeof G !== "undefined" ? G.level : 1) || 1);
    const wonBonus = typeof G !== "undefined" && G.phase === "won" ? 500 : 0;
    return kills * 15 + (level - 1) * 120 + state.questCorrect * 40 + wonBonus;
  }

  function emitRunUpdate(reason) {
    const score = computeRunScore();
    state.highScore = Math.max(state.highScore, score);
    const acc =
      state.questTotal > 0
        ? Math.round((state.questCorrect / state.questTotal) * 100)
        : 100;
    emitToHost("ZOPA_EVENT_RUN", {
      gameId: "blob_knight",
      score,
      bestScore: state.highScore,
      depth: typeof G !== "undefined" ? G.level : 1,
      kills: typeof G !== "undefined" ? G.kills : 0,
      gold: typeof G !== "undefined" ? G.gold : 0,
      defeatedBosses:
        typeof G !== "undefined" && Array.isArray(G.defeatedBosses)
          ? G.defeatedBosses
          : [],
      wordsCompleted: state.questCorrect,
      questTotal: state.questTotal,
      accuracy: acc,
      maxCombo: typeof STATS !== "undefined" ? STATS.bestCombo || 0 : 0,
      durationSec: Math.round(typeof G !== "undefined" ? G.playtime || 0 : 0),
      cefr: state.cefr,
      reason: reason || "progress",
    });
    updateQuestChip();
  }

  function updateQuestChip() {
    let chip = document.getElementById("zopaQuestChip");
    if (!chip) {
      chip = document.createElement("div");
      chip.id = "zopaQuestChip";
      const wrap = document.getElementById("gameWrap") || document.body;
      wrap.appendChild(chip);
    }
    const cefrTxt = state.cefr === "ALL" ? "A1–C2" : state.cefr;
    const depth = typeof G !== "undefined" ? G.level : 1;
    chip.textContent = `📖 CEFR ${cefrTxt} · Quest ${state.questCorrect}/${state.questTotal} · Depth ${depth}/10`;
  }

  function getPool() {
    if (state.cefr === "ALL") return state.words;
    const filtered = state.words.filter((w) => w.cefr === state.cefr);
    return filtered.length >= 4 ? filtered : state.words;
  }

  function buildChallenge() {
    const pool = getPool();
    let unused = pool.filter((w) => !state.usedWords.has(w.word.toLowerCase()));
    if (unused.length === 0) {
      state.usedWords.clear();
      unused = pool;
    }
    const target = unused[Math.floor(Math.random() * unused.length)];
    state.usedWords.add(target.word.toLowerCase());

    // Build 3 distinct distractors
    const distractors = [];
    const shuffled = [...pool].sort(() => Math.random() - 0.5);
    const canCloze =
      target.example &&
      new RegExp(`\\b${target.word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`, "i").test(
        target.example
      );
    const mode = canCloze && Math.random() < 0.45 ? "cloze" : Math.random() < 0.5 ? "meaning" : "reverse";

    if (mode === "meaning") {
      for (const item of shuffled) {
        if (item.vi.toLowerCase() !== target.vi.toLowerCase() && !distractors.includes(item.vi)) {
          distractors.push(item.vi);
          if (distractors.length >= 3) break;
        }
      }
      const opts = [target.vi, ...distractors].sort(() => Math.random() - 0.5);
      return {
        mode,
        target,
        promptTitle: `<b>${target.word}</b> ${target.ipa ? `<span style="color:#93c5fd">${target.ipa}</span>` : ""} ${target.pos ? `<span style="color:#c084fc">[${target.pos}]</span>` : ""}`,
        promptSub: "Chọn nghĩa tiếng Việt đúng để mở phong ấn:",
        correctValue: target.vi,
        options: opts,
      };
    }

    if (mode === "cloze") {
      const blanked = target.example.replace(
        new RegExp(`\\b${target.word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`, "i"),
        "______"
      );
      for (const item of shuffled) {
        if (item.word.toLowerCase() !== target.word.toLowerCase() && !distractors.includes(item.word)) {
          distractors.push(item.word);
          if (distractors.length >= 3) break;
        }
      }
      const opts = [target.word, ...distractors].sort(() => Math.random() - 0.5);
      return {
        mode,
        target,
        promptTitle: `"${blanked}"`,
        promptSub: `Gợi ý: <b>${target.vi}</b> ${target.ipa ? `(${target.ipa})` : ""}`,
        correctValue: target.word,
        options: opts,
      };
    }

    // reverse mode: Vietnamese -> English word
    for (const item of shuffled) {
      if (item.word.toLowerCase() !== target.word.toLowerCase() && !distractors.includes(item.word)) {
        distractors.push(item.word);
        if (distractors.length >= 3) break;
      }
    }
    const opts = [target.word, ...distractors].sort(() => Math.random() - 0.5);
    return {
      mode,
      target,
      promptTitle: `<b>${target.vi}</b> ${target.ipa ? `<span style="color:#93c5fd">${target.ipa}</span>` : ""}`,
      promptSub: "Chọn từ tiếng Anh tương ứng:",
      correctValue: target.word,
      options: opts,
    };
  }

  function runEnglishChallenge({ title, rewardDesc, onSuccess, onFail }) {
    if (state.activeQuiz) return;
    state.activeQuiz = true;
    const challenge = buildChallenge();
    const prevPhase = typeof G !== "undefined" ? G.phase : "play";
    if (typeof G !== "undefined") G.phase = "shop";

    const finishChoice = (picked) => {
      state.activeQuiz = false;
      state.questTotal += 1;
      const isRight = picked === challenge.correctValue;
      if (isRight) {
        state.questCorrect += 1;
        if (typeof SFX !== "undefined") SFX.levelup?.();
      } else {
        if (typeof SFX !== "undefined") SFX.hurt?.();
      }
      emitToHost("ZOPA_EVENT_WORD", {
        word: challenge.target.word,
        vi: challenge.target.vi,
        ipa: challenge.target.ipa,
        pos: challenge.target.pos,
        cefr: challenge.target.cefr,
        correct: isRight,
      });
      emitRunUpdate("quest");

      if (isRight) {
        if (typeof flash === "function") {
          flash(`✓ ${challenge.target.word} = ${challenge.target.vi}`, "#6bff9a");
        }
        onSuccess?.(challenge.target);
      } else {
        if (typeof flash === "function") {
          flash(`✗ Đáp án: ${challenge.target.word} (${challenge.target.vi})`, "#fbbf24");
        }
        if (typeof G !== "undefined" && G.phase === "shop") G.phase = prevPhase;
        onFail?.(challenge.target);
      }
    };

    const buttons = challenge.options.map((opt, idx) => ({
      label: `${["A", "B", "C", "D"][idx]}. ${opt}`,
      primary: false,
      fn: () => finishChoice(opt),
    }));

    const body = `
      <div style="margin:6px 0 10px;padding:10px 12px;border-radius:10px;background:rgba(15,23,42,.72);border:1px solid rgba(192,132,252,.45)">
        <div style="font-size:15px;color:#f8fafc;margin-bottom:4px">${challenge.promptTitle}</div>
        <div style="font-size:12px;color:#cbd5e1">${challenge.promptSub}</div>
      </div>
      <span class="merchant">${rewardDesc}</span>
    `;

    if (typeof showOverlay === "function") {
      showOverlay(title, body, null, null, buttons);
    }
  }

  /* ---- Hook into Blob Knight lifecycle functions ---- */
  function installRpgHooks() {
    // 1) Wrap nextLevel: Ancient Gate Seal English Challenge between depths
    if (typeof window.nextLevel === "function" && !window.__zopaNextLevelWrapped) {
      const origNextLevel = window.nextLevel;
      window.__zopaNextLevelWrapped = true;
      window.nextLevel = function zopaNextLevelWrapper() {
        const curLevel = typeof G !== "undefined" ? G.level : 1;
        if (curLevel >= 1 && curLevel < (typeof MAX_LEVEL !== "undefined" ? MAX_LEVEL : 10)) {
          runEnglishChallenge({
            title: `📜 GATE SEAL — DEPTH ${curLevel} → ${curLevel + 1}`,
            rewardDesc: "Giải đúng: +45 Gold, +15 HP & +1 ATK cho tầng kế tiếp!",
            onSuccess() {
              if (typeof G !== "undefined") {
                G.gold += 45;
                G.atk += 1;
                G.hp = Math.min(G.maxHp, G.hp + 15);
              }
              origNextLevel();
              emitRunUpdate("depth_clear");
            },
            onFail() {
              if (typeof G !== "undefined") G.gold += 10;
              origNextLevel();
              emitRunUpdate("depth_clear");
            },
          });
          return;
        }
        origNextLevel();
        emitRunUpdate("depth_clear");
      };
    }

    // 2) Wrap openSecret: English Vault Riddle for bonus loot
    if (typeof window.openSecret === "function" && !window.__zopaSecretWrapped) {
      const origOpenSecret = window.openSecret;
      window.__zopaSecretWrapped = true;
      window.openSecret = function zopaOpenSecretWrapper(s) {
        if (!s || s.found) return;
        runEnglishChallenge({
          title: "🗝️ SECRET VAULT SEAL",
          rewardDesc: "Trả lời đúng để nhận thêm +40 Gold & +1 Potion!",
          onSuccess() {
            if (typeof G !== "undefined") {
              G.gold += 40;
              G.potions += 1;
              G.phase = "play";
            }
            if (typeof hideOverlay === "function") hideOverlay();
            if (typeof setTouchUI === "function") setTouchUI(true);
            origOpenSecret(s);
          },
          onFail() {
            if (typeof G !== "undefined") G.phase = "play";
            if (typeof hideOverlay === "function") hideOverlay();
            if (typeof setTouchUI === "function") setTouchUI(true);
            origOpenSecret(s);
          },
        });
      };
    }

    // 3) Wrap openShop: Inject Scholar's Scroll button in Campfire Merchant
    if (typeof window.openShop === "function" && !window.__zopaShopWrapped) {
      const origOpenShop = window.openShop;
      window.__zopaShopWrapped = true;
      window.openShop = function zopaOpenShopWrapper() {
        origOpenShop();
        const foot = document.querySelector("#overlay .shop-foot");
        const curDepth = typeof G !== "undefined" ? G.level : 1;
        if (foot && state.merchantDiscountedDepth !== curDepth) {
          const quizBtn = document.createElement("button");
          quizBtn.className = "btn zopa-scroll-btn";
          quizBtn.textContent = "📜 SCHOLAR SCROLL (-25% + 35g)";
          quizBtn.onclick = () => {
            runEnglishChallenge({
              title: "📜 MERCHANT'S SCHOLAR SCROLL",
              rewardDesc: "Giải đúng nhận ngay giảm giá 25% toàn bộ shop + 35g!",
              onSuccess() {
                state.merchantDiscountedDepth = curDepth;
                if (typeof G !== "undefined") G.gold += 35;
                if (typeof rerolled !== "undefined") {
                  try { rerolled = true; } catch (_) {}
                }
                origOpenShop();
              },
              onFail() {
                state.merchantDiscountedDepth = curDepth;
                origOpenShop();
              },
            });
          };
          foot.prepend(quizBtn);
        }
      };
    }

    // 4) Wrap die / winGame / killEnemy (bosses) for immediate run telemetry
    if (typeof window.die === "function" && !window.__zopaDieWrapped) {
      const origDie = window.die;
      window.__zopaDieWrapped = true;
      window.die = function zopaDieWrapper() {
        origDie();
        emitRunUpdate("gameover");
      };
    }

    if (typeof window.winGame === "function" && !window.__zopaWinWrapped) {
      const origWin = window.winGame;
      window.__zopaWinWrapped = true;
      window.winGame = function zopaWinWrapper() {
        origWin();
        emitRunUpdate("victory");
      };
    }

    if (typeof window.killEnemy === "function" && !window.__zopaKillWrapped) {
      const origKill = window.killEnemy;
      window.__zopaKillWrapped = true;
      window.killEnemy = function zopaKillWrapper(e, silent) {
        const wasBoss = Boolean(e && e.isBoss && !e.dead);
        origKill(e, silent);
        if (wasBoss) {
          emitRunUpdate("boss_slain");
        }
      };
    }
  }

  /* ---- Parent postMessage Bridge ---- */
  function handleParentMessage(event) {
    if (window.parent && window.parent !== window && event.source !== window.parent) {
      return;
    }
    const msg = event.data;
    if (!msg || typeof msg !== "object" || typeof msg.type !== "string") {
      return;
    }

    switch (msg.type) {
      case "ZOPA_INIT_PACK": {
        if (typeof msg.cefr === "string" && msg.cefr.trim()) {
          state.cefr = msg.cefr.trim().toUpperCase();
        }
        if (Array.isArray(msg.words)) {
          const parsed = msg.words.map(sanitizeWord).filter(Boolean);
          if (parsed.length > 0) {
            state.words = parsed;
          }
        }
        if (typeof msg.highScore === "number" && Number.isFinite(msg.highScore) && msg.highScore >= 0) {
          state.highScore = Math.max(state.highScore, Math.floor(msg.highScore));
        }
        if (typeof msg.muted === "boolean" && typeof G !== "undefined") {
          G.mute = msg.muted;
        }
        updateQuestChip();
        break;
      }
      case "ZOPA_SET_CEFR": {
        if (typeof msg.cefr === "string" && msg.cefr.trim()) {
          state.cefr = msg.cefr.trim().toUpperCase();
        }
        if (Array.isArray(msg.words)) {
          const parsed = msg.words.map(sanitizeWord).filter(Boolean);
          if (parsed.length > 0) {
            state.words = parsed;
          }
        }
        updateQuestChip();
        break;
      }
      case "ZOPA_PAUSE": {
        if (typeof G !== "undefined" && G.phase === "play" && typeof togglePause === "function") {
          togglePause();
        }
        break;
      }
      case "ZOPA_RESUME": {
        if (typeof G !== "undefined" && G.phase === "paused" && typeof resumePaused === "function") {
          resumePaused();
        }
        break;
      }
      case "ZOPA_RESTART": {
        state.questTotal = 0;
        state.questCorrect = 0;
        state.merchantDiscountedDepth = -1;
        state.activeQuiz = false;
        if (typeof resetGame === "function" && typeof beginGame === "function") {
          resetGame();
          beginGame();
        }
        updateQuestChip();
        break;
      }
      case "ZOPA_MUTE": {
        if (typeof G !== "undefined") {
          G.mute = Boolean(msg.muted);
          if (typeof flash === "function") {
            flash(G.mute ? "🔇 SOUND OFF" : "🔊 SOUND ON", "#9a90b8");
          }
        }
        break;
      }
      default:
        break;
    }
  }

  window.addEventListener("message", handleParentMessage);

  function bootBlobKnight() {
    installRpgHooks();
    if (typeof applyZoom === "function") applyZoom();
    if (typeof resetGame === "function") resetGame();
    updateQuestChip();
    emitToHost("ZOPA_GAME_READY", { gameId: "blob_knight" });
    setInterval(() => {
      if (typeof G !== "undefined" && G.phase === "play") {
        emitRunUpdate("heartbeat");
      }
    }, 30000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootBlobKnight);
  } else {
    bootBlobKnight();
  }
})();
