/* TypeEmUp Main Controller — MIT License (c) 2025 Michael Binder, adapted for Zopalish */
import { Game } from './game.js';
import { AudioManager } from './audio.js';

let game = null;
let audioManager = null;

function renderTargetGloss(entry) {
    const box = document.getElementById('targetGloss');
    if (!box) return;
    if (!entry) {
        box.classList.add('hidden');
        return;
    }
    box.classList.remove('hidden');
    document.getElementById('glossWord').textContent = entry.word || '';
    document.getElementById('glossIpa').textContent = entry.ipa || '';
    const posEl = document.getElementById('glossPos');
    if (entry.pos) {
        posEl.textContent = entry.pos;
        posEl.classList.remove('hidden');
    } else {
        posEl.classList.add('hidden');
    }
    document.getElementById('glossVi').textContent = entry.vi ? `→ ${entry.vi}` : '';
}

document.addEventListener('DOMContentLoaded', () => {
    const canvas = document.getElementById('gameCanvas');
    const wordInput = document.getElementById('wordInput');
    const audioToggle = document.getElementById('audioToggle');
    const audioIcon = document.getElementById('audioIcon');
    const cefrBadge = document.getElementById('cefrBadge');
    const unlockBtn = document.getElementById('unlockTargetBtn');

    audioManager = new AudioManager();
    game = new Game(canvas, audioManager, {
        onTargetChange: (entry) => renderTargetGloss(entry),
    });
    game.start();
    wordInput.focus();

    let previousInput = '';
    let isComposing = false;

    function clearLock() {
        if (game.activeEnemy) {
            game.removeLockOnIndicator(game.activeEnemy);
            game.activeEnemy.active = false;
            game.activeEnemy.typedChars = 0;
            game.activeEnemy = null;
        }
        wordInput.value = '';
        previousInput = '';
        renderTargetGloss(null);
    }

    function processInputValue(rawValue) {
        if (game.gameState !== 'playing') {
            wordInput.value = '';
            previousInput = '';
            return;
        }
        const inputValue = rawValue.toLowerCase().replace(/[^a-z]/g, '');
        if (inputValue !== rawValue.toLowerCase()) {
            wordInput.value = inputValue;
        }

        if (inputValue.length === 0) {
            clearLock();
            return;
        }

        const isTyping = inputValue.length > previousInput.length;
        if (isTyping) audioManager.playClick();

        if (game.activeEnemy) {
            const word = game.activeEnemy.word.toLowerCase();
            if (word.startsWith(inputValue)) {
                game.activeEnemy.typedChars = inputValue.length;
                if (isTyping) game.trackTyping(true);
                if (inputValue === word) {
                    game.shootEnemy(game.activeEnemy);
                    wordInput.value = '';
                    previousInput = '';
                    return;
                }
            } else {
                let switched = false;
                for (const enemy of game.enemies) {
                    if (enemy !== game.activeEnemy && enemy.word.toLowerCase().startsWith(inputValue)) {
                        game.removeLockOnIndicator(game.activeEnemy);
                        game.activeEnemy.active = false;
                        game.activeEnemy.typedChars = 0;

                        enemy.active = true;
                        enemy.typedChars = inputValue.length;
                        game.activeEnemy = enemy;
                        game.createLockOnIndicator(enemy);
                        renderTargetGloss(enemy.entry);
                        if (isTyping) game.trackTyping(true);
                        switched = true;
                        if (inputValue === enemy.word.toLowerCase()) {
                            game.shootEnemy(enemy);
                            wordInput.value = '';
                            previousInput = '';
                            return;
                        }
                        break;
                    }
                }
                if (!switched) {
                    if (isTyping) {
                        game.trackTyping(false);
                        audioManager.playError();
                        window.ZopaAdapter?.emitWord(game.activeEnemy.entry, game.round, 0, false);
                    }
                    clearLock();
                    return;
                }
            }
        } else {
            let found = false;
            for (const enemy of game.enemies) {
                if (enemy.word.toLowerCase().startsWith(inputValue)) {
                    enemy.active = true;
                    enemy.typedChars = inputValue.length;
                    game.activeEnemy = enemy;
                    game.createLockOnIndicator(enemy);
                    renderTargetGloss(enemy.entry);
                    if (isTyping) game.trackTyping(true);
                    found = true;
                    if (inputValue === enemy.word.toLowerCase()) {
                        game.shootEnemy(enemy);
                        wordInput.value = '';
                        previousInput = '';
                        return;
                    }
                    break;
                }
            }
            if (!found) {
                if (isTyping) {
                    game.trackTyping(false);
                    audioManager.playError();
                }
                wordInput.value = '';
                previousInput = '';
                return;
            }
        }
        previousInput = inputValue;
    }

    wordInput.addEventListener('compositionstart', () => {
        isComposing = true;
    });
    wordInput.addEventListener('compositionend', (e) => {
        isComposing = false;
        processInputValue(e.target.value);
    });
    wordInput.addEventListener('input', (e) => {
        if (isComposing || e.isComposing) return;
        processInputValue(e.target.value);
    });

    canvas.addEventListener('click', () => {
        if (game.gameState === 'start') {
            game.startGame();
        }
        wordInput.focus();
    });

    unlockBtn?.addEventListener('click', () => {
        clearLock();
        wordInput.focus();
    });

    const mobileKb = document.getElementById('mobileKb');
    const toggleMobileKbBtn = document.getElementById('toggleMobileKbBtn');
    const isCoarsePointer = typeof window.matchMedia === 'function' && window.matchMedia('(pointer: coarse)').matches;
    if (isCoarsePointer && mobileKb) {
        mobileKb.classList.remove('hidden');
    }
    toggleMobileKbBtn?.addEventListener('click', () => {
        mobileKb?.classList.toggle('hidden');
        wordInput.focus();
    });
    mobileKb?.addEventListener('click', (e) => {
        const btn = e.target instanceof Element ? e.target.closest('button[data-key], button[data-action]') : null;
        if (!btn) return;
        const action = btn.getAttribute('data-action');
        const keyChar = btn.getAttribute('data-key');
        if (action === 'start') {
            if (game.gameState === 'start') game.startGame();
            else if (game.gameState === 'roundComplete') { clearLock(); game.nextRound(); }
            else if (game.gameState === 'gameOver') { clearLock(); game.restart(); }
            return;
        }
        if (action === 'backspace') {
            wordInput.value = wordInput.value.slice(0, -1);
            processInputValue(wordInput.value);
            return;
        }
        if (keyChar) {
            if (game.gameState === 'start') game.startGame();
            wordInput.value = (wordInput.value || '') + keyChar;
            processInputValue(wordInput.value);
        }
    });

    document.getElementById('resumeBtn')?.addEventListener('click', () => {
        game.resume();
        wordInput.focus();
    });
    document.getElementById('restartFromPauseBtn')?.addEventListener('click', () => {
        clearLock();
        game.restart();
        wordInput.focus();
    });
    document.getElementById('restartBtn')?.addEventListener('click', () => {
        clearLock();
        game.restart();
        wordInput.focus();
    });
    document.getElementById('nextRoundBtn')?.addEventListener('click', () => {
        clearLock();
        game.nextRound();
        wordInput.focus();
    });

    document.addEventListener('keydown', (e) => {
        if (e.isComposing || e.key === 'Process') return;
        if (e.key === 'Escape') {
            e.preventDefault();
            if (game.gameState === 'playing') game.pause();
            else if (game.gameState === 'paused') {
                game.resume();
                wordInput.focus();
            }
            return;
        }
        if (e.key === 'Tab' && game.gameState === 'playing') {
            e.preventDefault();
            clearLock();
            wordInput.focus();
            return;
        }
        if (e.code === 'Space') {
            if (game.gameState === 'start') {
                e.preventDefault();
                game.startGame();
                wordInput.focus();
            } else if (game.gameState === 'roundComplete') {
                e.preventDefault();
                clearLock();
                game.nextRound();
                wordInput.focus();
            } else if (game.gameState === 'gameOver') {
                e.preventDefault();
                clearLock();
                game.restart();
                wordInput.focus();
            }
        }
    });

    function updateAudioIcon() {
        const st = audioManager.getState();
        if (st === 'off') {
            audioToggle.classList.add('muted');
            audioIcon.textContent = '🔇 MUTE';
        } else {
            audioToggle.classList.remove('muted');
            audioIcon.textContent = '🔊 SFX';
        }
    }

    audioToggle.addEventListener('click', () => {
        audioManager.toggle();
        updateAudioIcon();
        wordInput.focus();
    });
    updateAudioIcon();

    if (window.ZopaAdapter) {
        window.ZopaAdapter.registerHandlers({
            onPause: () => game.pause(),
            onResume: () => {
                game.resume();
                wordInput.focus();
            },
            onRestart: () => {
                clearLock();
                game.restart();
                wordInput.focus();
            },
            onCefrChanged: (nextCefr) => {
                if (cefrBadge) cefrBadge.textContent = `CEFR ${nextCefr}`;
            },
            onMuteChanged: (muted) => {
                audioManager.setMuted(muted);
                updateAudioIcon();
            },
        });
        window.ZopaAdapter.emitReady();
    }
});

window.addEventListener('beforeunload', () => {
    if (game) game.stop();
});
