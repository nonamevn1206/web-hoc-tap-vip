/* ==========================================================================
   OmniEnglish AI — App Shell, Theme, Ctrl+K Spotlight, Word Popup & AI Router
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, cefrClass, toast, renderLucide, updateTopbarProfile } = window.OmniUI;

  let spotlightTimer = null;
  let spotlightItems = [];
  let spotlightSelectedIdx = 0;
  let activeLookupWord = null;

  function applyTheme(theme) {
    const isLight = theme === 'daylight';
    window.OmniState.theme = isLight ? 'daylight' : 'aurora';
    localStorage.setItem('omni_theme', window.OmniState.theme);
    document.documentElement.classList.toggle('theme-daylight', isLight);
    document.documentElement.classList.toggle('dark', !isLight);

    const icon = document.getElementById('theme-icon');
    const label = document.getElementById('theme-label');
    if (icon) icon.setAttribute('data-lucide', isLight ? 'moon' : 'sun');
    if (label) label.textContent = isLight ? 'Daylight' : 'Aurora';
    renderLucide();
  }

  function applySfxState() {
    const muted = window.OmniSFX ? window.OmniSFX.isMuted() : window.OmniState.sfxMuted;
    window.OmniState.sfxMuted = muted;
    const icon = document.getElementById('sfx-icon');
    if (icon) {
      icon.setAttribute('data-lucide', muted ? 'volume-x' : 'volume-2');
      icon.classList.toggle('text-rose-400', muted);
      icon.classList.toggle('text-emerald-400', !muted);
    }
    renderLucide();
  }

  async function navigateTo(view, subArg = null) {
    let target = view;
    if (target === 'ielts' || target === 'toeic' || target === 'aptis') {
      subArg = target.toUpperCase();
      target = 'exams';
    }
    const valid = ['dashboard', 'ipa', 'youtube', 'vocab', 'grammar', 'tracks', 'exams', 'analytics'];
    if (!valid.includes(target)) target = 'dashboard';

    window.OmniState.activeView = target;
    localStorage.setItem('omni_active_view', target);

    document.querySelectorAll('.nav-item').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.view === target);
    });

    document.querySelectorAll('.view-section').forEach((sec) => {
      sec.classList.toggle('hidden', sec.id !== `view-${target}`);
    });

    document.getElementById('sidebar')?.classList.remove('mobile-open');
    document.getElementById('sidebar-backdrop')?.classList.add('hidden');

    if (target === 'dashboard' && window.OmniDashboard) await window.OmniDashboard.renderDashboard();
    else if (target === 'ipa' && window.OmniIpaLab) await window.OmniIpaLab.renderIpaLab();
    else if (target === 'youtube' && window.OmniYouTube) await window.OmniYouTube.renderYouTubeStudio();
    else if (target === 'vocab' && window.OmniVocab) await window.OmniVocab.renderVocabView();
    else if (target === 'grammar' && window.OmniGrammar) await window.OmniGrammar.renderGrammarView();
    else if (target === 'tracks' && window.OmniTracks) await window.OmniTracks.renderTracksView();
    else if (target === 'exams' && window.OmniExams) await window.OmniExams.renderExamsLobby(subArg || 'IELTS');
    else if (target === 'analytics' && window.OmniAnalytics) await window.OmniAnalytics.renderAnalyticsView();
  }

  /* ---------------- Decks Cache for Spotlight & Word Popup ---------------- */
  async function loadDecksDropdowns() {
    try {
      const res = await window.OmniAPI.get('/api/decks');
      const decks = res.decks || res.items || (Array.isArray(res) ? res : []);
      window.OmniState.decks = decks;
      const html = decks.map((d) => `<option value="${d.id}">${escapeHtml(d.name)}</option>`).join('');
      const s1 = document.getElementById('spotlight-deck-select');
      const s2 = document.getElementById('wp-deck-select');
      if (s1 && html) s1.innerHTML = html;
      if (s2 && html) s2.innerHTML = html;
    } catch (_) {}
  }

  /* ---------------- Global Ctrl+K Spotlight Drawer ---------------- */
  function openSpotlight() {
    const modal = document.getElementById('spotlight-modal');
    const input = document.getElementById('spotlight-input');
    if (!modal || !input) return;
    loadDecksDropdowns();
    modal.classList.remove('hidden');
    modal.classList.add('flex');
    input.focus();
    input.select();
    runSpotlightSearch(input.value.trim());
  }

  function closeSpotlight() {
    const modal = document.getElementById('spotlight-modal');
    if (!modal) return;
    modal.classList.add('hidden');
    modal.classList.remove('flex');
  }

  async function runSpotlightSearch(q) {
    const box = document.getElementById('spotlight-results');
    const meta = document.getElementById('spotlight-meta');
    if (!box) return;

    try {
      let tagParam = '';
      let qParam = q;
      const tagMatch = q.match(/#[a-z0-9_-]+/i);
      if (tagMatch) {
        tagParam = tagMatch[0];
        qParam = q.replace(tagMatch[0], '').trim();
      }
      const params = new URLSearchParams({ q: qParam, tag: tagParam, limit: '20' });
      const res = await window.OmniAPI.get(`/api/search?${params.toString()}`);
      spotlightItems = res.items || res.results || (Array.isArray(res) ? res : []);
      spotlightSelectedIdx = 0;

      if (meta) {
        meta.textContent = `${spotlightItems.length} kết quả • ${res.elapsed_ms ?? '<5'}ms (FTS5)`;
      }

      if (!spotlightItems.length) {
        box.innerHTML = `<div class="p-6 text-center text-xs text-theme-muted">Không tìm thấy từ phù hợp. Hãy thử gõ từ tiếng Anh hoặc tag như <code class="font-mono text-indigo-400">#ielts</code>, <code class="font-mono text-indigo-400">#toeic</code>.</div>`;
        return;
      }

      renderSpotlightItems();
    } catch (err) {
      box.innerHTML = `<div class="p-4 text-xs text-rose-400">Lỗi tìm kiếm: ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderSpotlightItems() {
    const box = document.getElementById('spotlight-results');
    if (!box) return;
    box.innerHTML = spotlightItems.map((item, idx) => `
      <div class="sp-row p-3 rounded-xl flex items-start justify-between gap-3 transition ${idx === spotlightSelectedIdx ? 'bg-indigo-500/15 border border-indigo-500/35' : 'hover:bg-[var(--bg-hover)]'}" data-idx="${idx}">
        <div class="min-w-0 flex-1">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="text-sm sm:text-base font-extrabold text-theme-primary">${escapeHtml(item.word)}</span>
            ${item.syllables ? `<span class="text-xs font-mono text-cyan-400">${escapeHtml(item.syllables)}</span>` : ''}
            <span class="text-xs font-mono text-indigo-400">${escapeHtml(item.pos || '')}</span>
            <span class="badge-cefr ${cefrClass(item.cefr)}">${escapeHtml(item.cefr || 'B2')}</span>
            <span class="text-xs font-mono text-theme-muted">${escapeHtml(item.ipa_uk || item.ipa_us || '')}</span>
          </div>
          ${item.phonics_breakdown ? `<div class="text-[11px] font-mono text-indigo-300 mt-0.5">${escapeHtml(item.phonics_breakdown)}</div>` : ''}
          <div class="text-xs font-semibold text-emerald-400 mt-0.5">${escapeHtml(item.meaning_vi || item.meaning_en || item.definition_en || '')}</div>
          ${item.tags ? `<div class="text-[11px] font-mono text-theme-muted mt-0.5 truncate">${escapeHtml(item.tags)}</div>` : ''}
        </div>
        <div class="flex items-center gap-1 shrink-0">
          <button class="sp-uk-btn px-2 py-1 rounded-lg surface-subtle text-[11px] font-bold hover:border-indigo-400/50" data-idx="${idx}" title="Giọng Anh-Anh (UK)">🇬🇧</button>
          <button class="sp-us-btn px-2 py-1 rounded-lg surface-subtle text-[11px] font-bold hover:border-indigo-400/50" data-idx="${idx}" title="Giọng Anh-Mỹ (US)">🇺🇸</button>
          <button class="sp-slow-btn px-2 py-1 rounded-lg bg-cyan-500/15 text-cyan-400 text-[11px] font-bold hover:bg-cyan-500/25" data-idx="${idx}" title="Đọc chậm tách âm tiết">🐢</button>
          <button class="sp-add-btn px-2.5 py-1.5 rounded-lg bg-indigo-500/20 text-indigo-300 border border-indigo-500/35 hover:bg-indigo-500/30 text-xs font-bold whitespace-nowrap" data-idx="${idx}">
            ${item.in_srs ? '✓ Đã lưu' : '+ SRS'}
          </button>
        </div>
      </div>
    `).join('');

    box.querySelectorAll('.sp-uk-btn').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const item = spotlightItems[Number(btn.dataset.idx)];
        if (item) window.OmniTTS.playWordAccent(item.word, 'UK', false);
      });
    });

    box.querySelectorAll('.sp-us-btn').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const item = spotlightItems[Number(btn.dataset.idx)];
        if (item) window.OmniTTS.playWordAccent(item.word, 'US', false);
      });
    });

    box.querySelectorAll('.sp-slow-btn').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const item = spotlightItems[Number(btn.dataset.idx)];
        if (item) window.OmniTTS.playWordAccent(item.word, 'US', true);
      });
    });

    box.querySelectorAll('.sp-add-btn').forEach((btn) => {
      btn.addEventListener('click', async (e) => {
        e.stopPropagation();
        const item = spotlightItems[Number(btn.dataset.idx)];
        const deckId = Number(document.getElementById('spotlight-deck-select')?.value || 1);
        if (!item) return;
        try {
          await window.OmniAPI.post('/api/srs/add', { vocab_id: item.id, word: item.word, deck_id: deckId });
          window.OmniSFX.play('success');
          btn.textContent = '✓ Đã lưu';
          toast(`Đã lưu "${item.word}" vào bộ thẻ SRS`, 'success');
        } catch (err) {
          toast(err.message, 'error');
        }
      });
    });

    renderLucide();
  }

  /* ---------------- Click-Any-Word Floating Dictionary Popup ---------------- */
  async function openWordPopup(word, anchorEl) {
    const popup = document.getElementById('word-popup');
    if (!popup || !word) return;

    const clean = word.replace(/[^A-Za-z'-]/g, '').trim();
    if (!clean || clean.length < 2) return;

    loadDecksDropdowns();
    popup.classList.remove('hidden');

    const rect = anchorEl.getBoundingClientRect();
    const popW = Math.min(400, window.innerWidth - 24);
    let left = Math.min(window.innerWidth - popW - 12, Math.max(12, rect.left));
    let top = rect.bottom + 8;
    if (top + 320 > window.innerHeight) {
      top = Math.max(12, rect.top - 310);
    }
    popup.style.left = `${left}px`;
    popup.style.top = `${top}px`;

    document.getElementById('wp-word').textContent = clean;
    document.getElementById('wp-pos').textContent = '...';
    document.getElementById('wp-ipa').textContent = 'Đang tra cứu...';
    const sylEl = document.getElementById('wp-syllables');
    const phEl = document.getElementById('wp-phonics');
    if (sylEl) { sylEl.textContent = ''; sylEl.classList.add('hidden'); }
    if (phEl) { phEl.textContent = ''; phEl.classList.add('hidden'); }
    document.getElementById('wp-meaning-vi').textContent = '';
    document.getElementById('wp-def-en').textContent = '';
    document.getElementById('wp-example').textContent = '';
    document.getElementById('wp-synonyms').innerHTML = '';

    activeLookupWord = { word: clean };

    try {
      const data = await window.OmniAPI.get(`/api/vocab/lookup/${encodeURIComponent(clean)}`);
      activeLookupWord = data;
      document.getElementById('wp-word').textContent = data.word || clean;
      document.getElementById('wp-pos').textContent = data.pos || '';

      const cefrEl = document.getElementById('wp-cefr');
      if (cefrEl) {
        cefrEl.textContent = data.cefr || 'B2';
        cefrEl.className = `badge-cefr ${cefrClass(data.cefr)} whitespace-nowrap`;
      }

      if (sylEl && data.syllables) {
        sylEl.textContent = `Âm tiết: ${data.syllables}`;
        sylEl.classList.remove('hidden');
      }
      if (phEl && data.phonics_breakdown) {
        phEl.textContent = `Phonics: ${data.phonics_breakdown}`;
        phEl.classList.remove('hidden');
      }

      const ipaStr = [data.ipa_uk ? `UK ${data.ipa_uk}` : '', data.ipa_us ? `US ${data.ipa_us}` : ''].filter(Boolean).join(' • ');
      document.getElementById('wp-ipa').textContent = ipaStr || data.ipa_uk || data.ipa_us || '';
      document.getElementById('wp-meaning-vi').textContent = data.meaning_vi || 'Chưa có nghĩa tiếng Việt';
      document.getElementById('wp-def-en').textContent = data.meaning_en || data.definition_en || '';

      const exEl = document.getElementById('wp-example');
      const exText = data.example || data.example_en || '';
      if (exEl) {
        exEl.textContent = exText ? `"${exText}"` : '';
        exEl.classList.toggle('hidden', !exText);
      }
      const synsEl = document.getElementById('wp-synonyms');
      if (synsEl) {
        synsEl.innerHTML = (data.synonyms || []).slice(0, 5).map((s) => `<span class="px-2 py-0.5 rounded-full surface-subtle text-[10px] font-mono text-theme-secondary">${escapeHtml(s)}</span>`).join('');
      }
      renderLucide();
    } catch (err) {
      document.getElementById('wp-ipa').textContent = 'Không tìm thấy trong từ điển';
      document.getElementById('wp-def-en').textContent = err.message;
    }
  }

  function closeWordPopup() {
    document.getElementById('word-popup')?.classList.add('hidden');
  }

  /* ---------------- AI Router Settings Modal ---------------- */
  async function openAiModal() {
    const modal = document.getElementById('ai-modal');
    if (!modal) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');

    try {
      const [settingsRes, proofRes] = await Promise.all([
        window.OmniAPI.get('/api/settings'),
        window.OmniAPI.get('/api/db/proof').catch(() => null),
      ]);
      const s = settingsRes.settings || {};
      const setVal = (id, val) => { const el = document.getElementById(id); if (el) el.value = val || ''; };
      setVal('ai-provider', s.ai_provider || 'offline');
      setVal('ai-ollama-url', s.ollama_url || 'http://localhost:11434');
      setVal('ai-ollama-model', s.ollama_model || 'qwen2.5:3b');
      setVal('ai-cloud-url', s.openai_base_url || 'https://api.groq.com/openai/v1');
      setVal('ai-cloud-model', s.groq_model || s.openrouter_model || s.openai_model || 'llama-3.3-70b-versatile');
      setVal('ai-api-key', '');

      if (proofRes && proofRes.counts) {
        const c = proofRes.counts;
        const proofEl = document.getElementById('db-proof-content');
        if (proofEl) {
          const vocabCnt = c.vocab ?? c.vocabulary ?? 0;
          const videoCnt = c.videos ?? c.youtube_lessons ?? 0;
          const trackCnt = c.skill_tracks ?? 0;
          const ipaCnt = c.ipa_phonemes ?? 44;
          proofEl.innerHTML = `Vocab: <strong>${vocabCnt.toLocaleString('vi-VN')}</strong> • IPA: <strong>${ipaCnt}</strong> • Grammar: <strong>${c.grammar_modules || 0}</strong> • Tracks: <strong>${trackCnt}</strong> • YouTube: <strong>${videoCnt}</strong> • Exams: <strong>${c.exam_sets || 0}</strong> • WAL: <strong>${escapeHtml(proofRes.journal_mode || 'wal')}</strong>`;
        }
      }
      refreshOllamaModels();
    } catch (err) {
      toast(`Lỗi tải cấu hình AI: ${err.message}`, 'error');
    }
  }

  async function refreshOllamaModels() {
    const url = document.getElementById('ai-ollama-url')?.value?.trim() || 'http://localhost:11434';
    try {
      const res = await window.OmniAPI.get(`/api/ai/ollama-models?url=${encodeURIComponent(url)}`);
      const dl = document.getElementById('ollama-model-list');
      if (dl && Array.isArray(res.models)) {
        dl.innerHTML = res.models.map((m) => `<option value="${escapeHtml(m)}"></option>`).join('');
      }
      if (res.online && res.models?.length) {
        toast(`Đã kết nối Ollama (${res.models.length} models)`, 'success');
      }
    } catch (_) {}
  }

  async function saveAiSettings() {
    const provider = document.getElementById('ai-provider')?.value || 'offline';
    const cloudUrl = document.getElementById('ai-cloud-url')?.value?.trim() || '';
    const cloudModel = document.getElementById('ai-cloud-model')?.value?.trim() || '';
    const apiKey = document.getElementById('ai-api-key')?.value?.trim() || '';

    const payload = {
      ai_provider: provider,
      ollama_url: document.getElementById('ai-ollama-url')?.value?.trim() || 'http://localhost:11434',
      ollama_model: document.getElementById('ai-ollama-model')?.value?.trim() || 'qwen2.5:3b',
      openai_base_url: cloudUrl,
      openai_model: cloudModel,
    };

    if (provider === 'groq') {
      if (apiKey) payload.groq_api_key = apiKey;
      if (cloudModel) payload.groq_model = cloudModel;
    } else if (provider === 'openrouter') {
      if (apiKey) payload.openrouter_api_key = apiKey;
      if (cloudModel) payload.openrouter_model = cloudModel;
    } else if (provider === 'gemini') {
      if (apiKey) payload.gemini_api_key = apiKey;
      if (cloudModel) payload.gemini_model = cloudModel;
    } else if (provider === 'openai') {
      if (apiKey) payload.openai_api_key = apiKey;
    }

    try {
      await window.OmniAPI.post('/api/settings', payload);
      window.OmniSFX.play('success');
      toast('Đã lưu cấu hình AI Router!', 'success');
      document.getElementById('ai-modal')?.classList.add('hidden');
      document.getElementById('ai-modal')?.classList.remove('flex');
    } catch (err) {
      toast(`Lỗi lưu cấu hình: ${err.message}`, 'error');
    }
  }

  /* ---------------- Boot & Global Listeners ---------------- */
  function initApp() {
    applyTheme(window.OmniState.theme);
    applySfxState();

    document.querySelectorAll('.nav-item').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniSFX.play('click');
        navigateTo(btn.dataset.view);
      });
    });

    document.getElementById('btn-collapse-sidebar')?.addEventListener('click', () => {
      document.getElementById('sidebar')?.classList.toggle('collapsed');
    });

    document.getElementById('btn-mobile-menu')?.addEventListener('click', () => {
      document.getElementById('sidebar')?.classList.add('mobile-open');
      document.getElementById('sidebar-backdrop')?.classList.remove('hidden');
    });
    document.getElementById('sidebar-backdrop')?.addEventListener('click', () => {
      document.getElementById('sidebar')?.classList.remove('mobile-open');
      document.getElementById('sidebar-backdrop')?.classList.add('hidden');
    });

    document.getElementById('btn-toggle-theme')?.addEventListener('click', () => {
      window.OmniSFX.play('click');
      applyTheme(window.OmniState.theme === 'aurora' ? 'daylight' : 'aurora');
      if (window.OmniState.activeView === 'vocab' && window.OmniVocab) window.OmniVocab.renderVocabView();
      if (window.OmniState.activeView === 'analytics' && window.OmniAnalytics) window.OmniAnalytics.renderAnalyticsView();
    });

    document.getElementById('btn-toggle-sfx')?.addEventListener('click', () => {
      if (window.OmniSFX && typeof window.OmniSFX.toggleMute === 'function') {
        window.OmniSFX.toggleMute();
      }
      applySfxState();
    });

    document.getElementById('btn-open-spotlight')?.addEventListener('click', openSpotlight);
    document.getElementById('spotlight-modal')?.addEventListener('click', (e) => {
      if (e.target.id === 'spotlight-modal') closeSpotlight();
    });
    document.getElementById('spotlight-input')?.addEventListener('input', (e) => {
      clearTimeout(spotlightTimer);
      spotlightTimer = setTimeout(() => runSpotlightSearch(e.target.value.trim()), 120);
    });
    document.getElementById('spotlight-input')?.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown' && spotlightItems.length) {
        e.preventDefault();
        spotlightSelectedIdx = (spotlightSelectedIdx + 1) % spotlightItems.length;
        renderSpotlightItems();
      } else if (e.key === 'ArrowUp' && spotlightItems.length) {
        e.preventDefault();
        spotlightSelectedIdx = (spotlightSelectedIdx - 1 + spotlightItems.length) % spotlightItems.length;
        renderSpotlightItems();
      } else if (e.key === 'Enter' && spotlightItems[spotlightSelectedIdx]) {
        e.preventDefault();
        const item = spotlightItems[spotlightSelectedIdx];
        window.OmniTTS.playWordAccent(item.word, 'US', false);
      }
    });

    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        openSpotlight();
      } else if (e.key === 'Escape') {
        closeSpotlight();
        closeWordPopup();
        window.OmniYouTube?.closeModal?.();
        const dm = document.getElementById('drill-modal');
        if (dm && !dm.classList.contains('hidden')) {
          dm.classList.add('hidden');
          dm.classList.remove('flex');
        }
      }
    });

    document.getElementById('drill-modal')?.addEventListener('click', (e) => {
      if (e.target.id === 'drill-modal') {
        e.target.classList.add('hidden');
        e.target.classList.remove('flex');
      }
    });

    document.addEventListener('click', (e) => {
      const target = e.target.closest('.word-clickable');
      if (target) {
        e.stopPropagation();
        window.OmniSFX.play('click');
        openWordPopup(target.dataset.word || target.textContent, target);
        return;
      }
      const popup = document.getElementById('word-popup');
      if (popup && !popup.classList.contains('hidden') && !popup.contains(e.target)) {
        closeWordPopup();
      }
    });

    document.getElementById('wp-close-btn')?.addEventListener('click', closeWordPopup);
    document.getElementById('wp-uk-btn')?.addEventListener('click', () => {
      if (activeLookupWord?.word) window.OmniTTS.playWordAccent(activeLookupWord.word, 'UK', false);
    });
    document.getElementById('wp-us-btn')?.addEventListener('click', () => {
      if (activeLookupWord?.word) window.OmniTTS.playWordAccent(activeLookupWord.word, 'US', false);
    });
    document.getElementById('wp-slow-btn')?.addEventListener('click', () => {
      if (activeLookupWord?.word) window.OmniTTS.playWordAccent(activeLookupWord.word, 'US', true);
    });
    document.getElementById('wp-add-srs-btn')?.addEventListener('click', async () => {
      if (!activeLookupWord) return;
      const deckId = Number(document.getElementById('wp-deck-select')?.value || 1);
      try {
        await window.OmniAPI.post('/api/srs/add', {
          vocab_id: activeLookupWord.id || null,
          word: activeLookupWord.word,
          deck_id: deckId,
        });
        window.OmniSFX.play('success');
        toast(`Đã thêm "${activeLookupWord.word}" vào bộ thẻ SRS!`, 'success');
      } catch (err) {
        toast(`Lỗi thêm thẻ: ${err.message}`, 'error');
      }
    });

    document.getElementById('btn-open-ai-modal')?.addEventListener('click', openAiModal);
    document.getElementById('btn-close-ai-modal')?.addEventListener('click', () => {
      document.getElementById('ai-modal')?.classList.add('hidden');
      document.getElementById('ai-modal')?.classList.remove('flex');
    });
    document.getElementById('btn-cancel-ai-modal')?.addEventListener('click', () => {
      document.getElementById('ai-modal')?.classList.add('hidden');
      document.getElementById('ai-modal')?.classList.remove('flex');
    });
    document.getElementById('btn-refresh-ollama')?.addEventListener('click', refreshOllamaModels);
    document.getElementById('btn-save-ai-settings')?.addEventListener('click', saveAiSettings);

    window.OmniAPI.get('/api/analytics/dashboard')
      .then((dash) => updateTopbarProfile(dash.profile))
      .catch(() => {});

    navigateTo(window.OmniState.activeView);
    renderLucide();
  }

  window.OmniApp = { navigateTo };
  document.addEventListener('DOMContentLoaded', initApp);
})();
