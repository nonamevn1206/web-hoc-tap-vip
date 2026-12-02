/* ==========================================================================
   OmniEnglish AI — 44-Sound IPA Chart, Phonics Breakdown & Spelling Bee Lab
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, wrapClickableWords, cefrClass, toast, confetti, renderLucide } = window.OmniUI;

  let activeTab = 'chart'; // 'chart' | 'syllables' | 'spelling'
  let phonemes = [];
  let selectedPhoneme = null;
  let accentMode = 'UK';

  // Syllable Trainer state
  let currentBreakdown = null;
  let sylStream = null;
  let sylRecorder = null;
  let sylChunks = [];
  let sylSelfUrl = null;
  let sylAnalyser = null;
  let sylAnimId = null;
  let sylSpeechRec = null;
  let sylIsRec = false;

  // Spelling Arena state
  let spellingItems = [];
  let spellingIdx = 0;
  let spellingCombo = 1;
  let spellingScore = 0;
  let spellingMistakes = [];
  let spellingHintLevel = 0;

  async function renderIpaLab() {
    const container = document.getElementById('view-ipa');
    if (!container) return;

    stopSylMicResources();
    container.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang tải Phòng Lab IPA 44 Âm, Phonics & Spelling Bee...</div>`;

    try {
      const res = await window.OmniAPI.get('/api/ipa/phonemes');
      phonemes = Array.isArray(res) ? res : (res.phonemes || res.items || []);
      if (!selectedPhoneme && phonemes.length) selectedPhoneme = phonemes[0];

      container.innerHTML = `
        <div class="glass-card p-6 space-y-4">
          <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div>
              <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-cyan-500/15 text-cyan-400 border border-cyan-500/30 mb-2 whitespace-nowrap">
                <i data-lucide="audio-waveform" class="w-3.5 h-3.5"></i>
                <span>Phòng Lab Phát Âm Chuẩn Quốc Tế (44 Âm IPA + Neural TTS)</span>
              </span>
              <h1 class="text-xl sm:text-2xl font-extrabold text-theme-primary">IPA, Phonics & Đấu Trường Chính Tả</h1>
              <p class="text-xs sm:text-sm text-theme-muted mt-1">Làm chủ 44 âm IPA với sơ đồ khẩu hình SVG, tách âm tiết đánh vần tốc độ chậm 0.6x và đấu trường nghe viết chính tả.</p>
            </div>
            <div class="flex items-center gap-2">
              <span class="text-xs text-theme-muted font-semibold">Giọng mẫu:</span>
              <button class="ipa-acc-btn pill-tab ${accentMode === 'UK' ? 'active' : ''}" data-acc="UK">🇬🇧 UK</button>
              <button class="ipa-acc-btn pill-tab ${accentMode === 'US' ? 'active' : ''}" data-acc="US">🇺🇸 US</button>
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <button class="ipa-tab-btn pill-tab ${activeTab === 'chart' ? 'active' : ''}" data-tab="chart">🔤 Bảng 44 Âm IPA & Khẩu hình</button>
            <button class="ipa-tab-btn pill-tab ${activeTab === 'syllables' ? 'active' : ''}" data-tab="syllables">🔬 Tách Âm Tiết & Sóng Âm Micro</button>
            <button class="ipa-tab-btn pill-tab ${activeTab === 'spelling' ? 'active' : ''}" data-tab="spelling">🐝 Spelling Bee Arena</button>
          </div>
        </div>

        <div id="ipa-subview"></div>
      `;

      container.querySelectorAll('.ipa-tab-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          window.OmniSFX.play('click');
          stopSylMicResources();
          activeTab = btn.dataset.tab;
          container.querySelectorAll('.ipa-tab-btn').forEach((b) => b.classList.toggle('active', b === btn));
          renderSubTab();
        });
      });

      container.querySelectorAll('.ipa-acc-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          window.OmniSFX.play('click');
          accentMode = btn.dataset.acc;
          container.querySelectorAll('.ipa-acc-btn').forEach((b) => b.classList.toggle('active', b === btn));
        });
      });

      await renderSubTab();
      renderLucide();
    } catch (err) {
      container.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải IPA Lab: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function renderSubTab() {
    if (activeTab === 'chart') return renderIpaChartTab();
    if (activeTab === 'syllables') return renderSyllableTrainerTab();
    return renderSpellingArenaTab();
  }

  /* ---------------- TAB 1: Interactive 44-Sound IPA Chart ---------------- */
  function classifyPhonemes(list) {
    const monophthongs = [];
    const diphthongs = [];
    const consonants = [];
    list.forEach((p) => {
      const cat = String(p.category || p.group || p.type || '').toLowerCase();
      if (cat.includes('diph')) diphthongs.push(p);
      else if (cat.includes('mono') || cat.includes('short') || cat.includes('long') || cat === 'vowel') monophthongs.push(p);
      else consonants.push(p);
    });
    return { monophthongs, diphthongs, consonants };
  }

  function renderIpaChartTab() {
    const host = document.getElementById('ipa-subview');
    if (!host) return;
    const { monophthongs, diphthongs, consonants } = classifyPhonemes(phonemes);

    const tileHtml = (p) => {
      const sym = p.symbol || p.ipa || '';
      const exList = parseArr(p.example_words || p.example_words_json || p.examples || p.examples_json);
      const ex = p.example_word || (exList[0] ? (typeof exList[0] === 'string' ? exList[0] : exList[0].word) : '') || '';
      const isAct = selectedPhoneme && (selectedPhoneme.symbol === sym || selectedPhoneme.id === p.id);
      return `
        <button class="ipa-tile ${isAct ? 'active' : ''}" data-sym="${escapeHtml(sym)}">
          <span class="font-mono text-lg sm:text-xl font-extrabold text-theme-primary">${escapeHtml(sym)}</span>
          <span class="text-[11px] text-theme-muted mt-0.5 truncate max-w-full">${escapeHtml(ex)}</span>
        </button>
      `;
    };

    host.innerHTML = `
      <div class="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <!-- Left: 44-Sound Matrix -->
        <div class="xl:col-span-7 glass-card p-5 space-y-5">
          <div>
            <div class="flex items-center justify-between mb-2.5">
              <h2 class="text-xs font-extrabold uppercase tracking-wider text-indigo-400">12 Nguyên âm đơn (Monophthongs)</h2>
              <span class="text-[11px] font-mono text-theme-muted">${monophthongs.length} âm</span>
            </div>
            <div class="grid grid-cols-4 sm:grid-cols-6 gap-2">
              ${monophthongs.map(tileHtml).join('')}
            </div>
          </div>

          <div>
            <div class="flex items-center justify-between mb-2.5">
              <h2 class="text-xs font-extrabold uppercase tracking-wider text-cyan-400">8 Nguyên âm đôi (Diphthongs)</h2>
              <span class="text-[11px] font-mono text-theme-muted">${diphthongs.length} âm</span>
            </div>
            <div class="grid grid-cols-4 sm:grid-cols-4 gap-2">
              ${diphthongs.map(tileHtml).join('')}
            </div>
          </div>

          <div>
            <div class="flex items-center justify-between mb-2.5">
              <h2 class="text-xs font-extrabold uppercase tracking-wider text-emerald-400">24 Phụ âm (Consonants)</h2>
              <span class="text-[11px] font-mono text-theme-muted">${consonants.length} âm</span>
            </div>
            <div class="grid grid-cols-4 sm:grid-cols-6 md:grid-cols-8 gap-2">
              ${consonants.map(tileHtml).join('')}
            </div>
          </div>

          <!-- Phonics Patterns Quick Reference -->
          <div class="pt-3 border-t border-[var(--border-glass)] space-y-2.5">
            <h3 class="text-xs font-extrabold uppercase tracking-wider text-amber-400">Quy tắc Phonics & Đánh vần Cốt lõi</h3>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
              <div class="p-3 rounded-xl surface-subtle">
                <div class="font-mono font-bold text-indigo-400">-tion / -sion → /ʃən/ hoặc /ʒən/</div>
                <div class="text-theme-muted mt-0.5">na<strong class="text-theme-primary">tion</strong>, educa<strong class="text-theme-primary">tion</strong>, vi<strong class="text-theme-primary">sion</strong></div>
              </div>
              <div class="p-3 rounded-xl surface-subtle">
                <div class="font-mono font-bold text-cyan-400">Magic-E (V + C + e) → Nguyên âm dài</div>
                <div class="text-theme-muted mt-0.5">cap /æ/ → c<strong class="text-theme-primary">a</strong>p<strong class="text-theme-primary">e</strong> /eɪ/, bit → b<strong class="text-theme-primary">i</strong>t<strong class="text-theme-primary">e</strong> /aɪ/</div>
              </div>
              <div class="p-3 rounded-xl surface-subtle">
                <div class="font-mono font-bold text-emerald-400">-ough (6 cách đọc đặc biệt)</div>
                <div class="text-theme-muted mt-0.5">th<strong class="text-theme-primary">ough</strong> /oʊ/, thr<strong class="text-theme-primary">ough</strong> /uː/, en<strong class="text-theme-primary">ough</strong> /ʌf/, th<strong class="text-theme-primary">ought</strong> /ɔːt/</div>
              </div>
              <div class="p-3 rounded-xl surface-subtle">
                <div class="font-mono font-bold text-rose-400">Âm câm (Silent Letters)</div>
                <div class="text-theme-muted mt-0.5"><strong class="text-theme-primary">k</strong>now, <strong class="text-theme-primary">p</strong>sychology, de<strong class="text-theme-primary">b</strong>t, i<strong class="text-theme-primary">s</strong>land, <strong class="text-theme-primary">w</strong>rite</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Right: Articulatory SVG Diagram & Minimal Pairs -->
        <div class="xl:col-span-5 glass-card p-5 space-y-4" id="ipa-detail-pane"></div>
      </div>
    `;

    host.querySelectorAll('.ipa-tile').forEach((btn) => {
      btn.addEventListener('click', () => {
        const sym = btn.dataset.sym;
        const found = phonemes.find((x) => (x.symbol || x.ipa) === sym);
        if (!found) return;
        selectedPhoneme = found;
        host.querySelectorAll('.ipa-tile').forEach((b) => b.classList.toggle('active', b === btn));
        window.OmniSFX.play('click');
        renderPhonemeDetail(found, true);
      });
    });

    if (selectedPhoneme) renderPhonemeDetail(selectedPhoneme, false);
    renderLucide();
  }

  function buildFallbackMouthSvg(p) {
    const sym = p.symbol || '';
    const voiced = String(p.voicing || p.category || '').toLowerCase().includes('voiced');
    return `
      <svg viewBox="0 0 240 160" class="rounded-xl bg-slate-950/60 border border-[var(--border-glass)] p-2">
        <path d="M35 120 Q55 35 140 35 Q195 35 205 80 Q210 115 170 128" fill="none" stroke="#64748B" stroke-width="3" />
        <path d="M60 118 Q105 70 165 92" fill="none" stroke="#06B6D4" stroke-width="6" stroke-linecap="round" />
        <circle cx="155" cy="65" r="8" fill="${voiced ? '#10B981' : '#F59E0B'}" opacity="0.85" />
        <text x="18" y="28" font-size="14" font-family="JetBrains Mono, monospace" font-weight="bold" fill="#A5B4FC">${escapeHtml(sym)}</text>
        <text x="18" y="148" font-size="10" fill="#94A3B8">Lưỡi (Xanh) • Điểm chạm khẩu hình</text>
      </svg>
    `;
  }

  function renderPhonemeDetail(p, autoSpeak = false) {
    const pane = document.getElementById('ipa-detail-pane');
    if (!pane || !p) return;

    const sym = p.symbol || p.ipa || '';
    const patterns = parseArr(p.spelling_patterns || p.spelling_patterns_json || p.graphemes);
    const minimalPairs = parseArr(p.minimal_pairs || p.minimal_pairs_json);
    const examples = parseArr(p.example_words || p.example_words_json || p.examples || p.examples_json);
    const exWord = p.example_word || (examples[0] ? (typeof examples[0] === 'string' ? examples[0] : examples[0].word) : '') || '';
    const tipVi = p.tongue_lip_guide_vi || p.tip_vi || p.placement_vi || p.articulation_vi || p.description_vi || '';
    const svgDiagram = p.mouth_diagram_svg || buildFallbackMouthSvg(p);

    if (autoSpeak && exWord) {
      window.OmniTTS.playWordAccent(exWord, accentMode, false);
    }

    pane.innerHTML = `
      <div class="flex items-start justify-between gap-3 pb-3 border-b border-[var(--border-glass)]">
        <div>
          <div class="flex items-center gap-2.5">
            <span class="font-mono text-3xl font-extrabold text-cyan-400">${escapeHtml(sym)}</span>
            <span class="px-2.5 py-0.5 rounded-full surface-subtle text-[11px] font-bold text-indigo-400 whitespace-nowrap">${escapeHtml(p.name_vi || p.category_vi || p.category || p.type || 'IPA')}</span>
          </div>
          <div class="text-sm font-bold text-theme-primary mt-1">Từ mẫu: <span class="word-clickable text-emerald-400" data-word="${escapeHtml(exWord)}">${escapeHtml(exWord)}</span></div>
        </div>
        <div class="flex items-center gap-1.5">
          <button id="ipa-play-normal" class="btn-primary-gradient px-3 py-1.5 text-xs flex items-center gap-1 whitespace-nowrap">
            <i data-lucide="volume-2" class="w-3.5 h-3.5"></i> Nghe mẫu
          </button>
          <button id="ipa-play-slow" class="px-2.5 py-1.5 rounded-xl surface-subtle text-xs font-bold text-cyan-400 whitespace-nowrap" title="Đọc chậm -35%">
            🐢 0.6x
          </button>
        </div>
      </div>

      <!-- Articulatory Mouth / Tongue SVG -->
      <div class="p-3 rounded-2xl surface-subtle text-center space-y-2">
        <div class="text-[11px] font-bold uppercase tracking-wider text-theme-muted">Sơ đồ Khẩu hình & Vị trí Lưỡi</div>
        <div class="ipa-svg-wrap">${svgDiagram}</div>
      </div>

      <!-- Embedded YouTube Mouth-Position Video Player -->
      ${p.youtube_video_id ? `
        <div class="p-3 rounded-2xl surface-subtle space-y-2">
          <div class="flex items-center justify-between gap-2">
            <span class="text-[11px] font-bold uppercase tracking-wider text-rose-400 flex items-center gap-1.5">
              <i data-lucide="play-circle" class="w-3.5 h-3.5"></i>
              <span>Video Khẩu hình Phát âm Thực tế</span>
            </span>
            <span class="text-[10px] font-mono text-theme-muted">ID: ${escapeHtml(p.youtube_video_id)}</span>
          </div>
          <div class="aspect-video w-full rounded-xl overflow-hidden bg-slate-900 border border-[var(--border-glass)]">
            <iframe
              src="https://www.youtube.com/embed/${encodeURIComponent(p.youtube_video_id)}?rel=0&playsinline=1"
              title="Video khẩu hình âm ${escapeHtml(sym)}"
              class="w-full h-full"
              frameborder="0"
              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
              allowfullscreen
              loading="lazy"></iframe>
          </div>
        </div>
      ` : ''}

      <!-- Vietnamese Placement Tip -->
      <div class="p-3.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 space-y-1">
        <div class="text-xs font-bold text-emerald-400 flex items-center gap-1.5">
          <i data-lucide="lightbulb" class="w-4 h-4"></i> Hướng dẫn đặt lưỡi & môi (Tiếng Việt)
        </div>
        <p class="text-xs sm:text-sm text-theme-secondary leading-relaxed">${escapeHtml(tipVi)}</p>
      </div>

      <!-- Spelling / Phonics Patterns -->
      ${patterns.length ? `
        <div class="space-y-1.5">
          <div class="text-xs font-bold text-theme-muted uppercase tracking-wider">Mặt chữ & Quy tắc Phonics thường gặp</div>
          <div class="flex flex-wrap gap-1.5">
            ${patterns.map((pat) => `<span class="px-2.5 py-1 rounded-lg bg-indigo-500/15 border border-indigo-500/30 font-mono text-xs font-bold text-indigo-300">${escapeHtml(pat)}</span>`).join('')}
          </div>
        </div>
      ` : ''}

      <!-- Clickable Minimal Pairs -->
      ${minimalPairs.length ? `
        <div class="space-y-2">
          <div class="text-xs font-bold text-theme-muted uppercase tracking-wider">Cặp từ dễ nhầm (Minimal Pairs — Bấm để nghe so sánh)</div>
          <div class="space-y-1.5">
            ${minimalPairs.map((mp) => {
              const w1 = mp.word_a || mp.a || mp[0] || '';
              const w2 = mp.word_b || mp.b || mp[1] || '';
              const note = mp.note_vi || mp.ipa_pair || '';
              return `
                <div class="p-2.5 rounded-xl surface-subtle flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div class="flex items-center gap-2">
                    <button class="mp-speak-btn px-2.5 py-1 rounded-lg bg-cyan-500/15 text-cyan-400 font-bold hover:bg-cyan-500/25" data-word="${escapeHtml(w1)}">🔊 ${escapeHtml(w1)}</button>
                    <span class="text-theme-muted font-mono">vs</span>
                    <button class="mp-speak-btn px-2.5 py-1 rounded-lg bg-rose-500/15 text-rose-400 font-bold hover:bg-rose-500/25" data-word="${escapeHtml(w2)}">🔊 ${escapeHtml(w2)}</button>
                  </div>
                  ${note ? `<span class="text-[11px] text-theme-muted">${escapeHtml(note)}</span>` : ''}
                </div>
              `;
            }).join('')}
          </div>
        </div>
      ` : ''}

      <!-- Example words -->
      ${examples.length ? `
        <div class="flex flex-wrap gap-1.5 pt-1">
          ${examples.map((w) => `<button class="mp-speak-btn px-2.5 py-1 rounded-full surface-subtle text-xs font-semibold text-theme-primary hover:border-[var(--border-accent)]" data-word="${escapeHtml(typeof w === 'string' ? w : (w.word || ''))}">🔊 ${escapeHtml(typeof w === 'string' ? w : (w.word || ''))}</button>`).join('')}
        </div>
      ` : ''}
    `;

    document.getElementById('ipa-play-normal')?.addEventListener('click', () => {
      if (exWord) window.OmniTTS.playWordAccent(exWord, accentMode, false);
    });
    document.getElementById('ipa-play-slow')?.addEventListener('click', () => {
      if (exWord) window.OmniTTS.playWordAccent(exWord, accentMode, true);
    });
    pane.querySelectorAll('.mp-speak-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        window.OmniTTS.playWordAccent(btn.dataset.word, accentMode, false);
      });
    });

    renderLucide();
  }

  /* ---------------- TAB 2: Syllable & Phonics Breakdown Trainer ---------------- */
  async function renderSyllableTrainerTab() {
    const host = document.getElementById('ipa-subview');
    if (!host) return;

    const presets = ['international', 'pronunciation', 'entrepreneur', 'architecture', 'psychology', 'infrastructure'];

    host.innerHTML = `
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div class="lg:col-span-7 glass-card p-6 space-y-5">
          <div>
            <h2 class="text-lg font-extrabold text-theme-primary">Bộ Phân Tích Âm Tiết & Phonics Tức Thì</h2>
            <p class="text-xs text-theme-muted mt-0.5">Nhập bất kỳ từ tiếng Anh nào để tách âm tiết, xác định trọng âm và nghe đọc chậm từng âm tiết (-35%).</p>
          </div>

          <form id="syl-search-form" class="flex gap-2">
            <input id="syl-word-input" type="text" value="${escapeHtml(currentBreakdown?.word || 'international')}" placeholder="Nhập từ tiếng Anh (vd: pronunciation)..." class="studio-input flex-1 px-4 py-2.5 text-sm font-mono" />
            <button type="submit" class="btn-primary-gradient px-5 py-2.5 text-xs sm:text-sm whitespace-nowrap">Phân tích ngay</button>
          </form>

          <div class="flex flex-wrap gap-1.5">
            ${presets.map((w) => `<button class="syl-preset-btn px-2.5 py-1 rounded-full surface-subtle text-xs font-mono text-theme-secondary hover:border-[var(--border-accent)]" data-word="${w}">${w}</button>`).join('')}
          </div>

          <div id="syl-breakdown-result" class="space-y-4"></div>
        </div>

        <!-- Right: Live Mic + Waveform + Speech Scoring -->
        <div class="lg:col-span-5 glass-card p-6 space-y-4">
          <div class="flex items-center justify-between">
            <h3 class="text-base font-extrabold text-theme-primary">Luyện Đọc Qua Micro & Sóng Âm</h3>
            <span id="syl-rec-badge" class="px-2.5 py-0.5 rounded-full surface-subtle text-[11px] font-mono text-theme-muted">Sẵn sàng</span>
          </div>

          <div class="rounded-2xl border border-[var(--border-glass)] bg-slate-950/60 p-3">
            <canvas id="syl-waveform-canvas" height="84" class="w-full h-[84px] rounded-xl bg-black/30"></canvas>
          </div>

          <div class="flex flex-wrap gap-2">
            <button id="syl-rec-btn" class="btn-primary-gradient px-4 py-2.5 text-xs flex items-center gap-1.5">
              <i data-lucide="mic" class="w-4 h-4"></i>
              <span>Thu âm phát âm từ</span>
            </button>
            <button id="syl-play-self-btn" class="hidden px-3.5 py-2.5 rounded-xl surface-subtle text-xs font-bold text-emerald-400 border border-emerald-500/35">
              ▶ Nghe lại giọng mình
            </button>
          </div>

          <div class="space-y-1.5">
            <label class="text-xs font-bold text-theme-muted">Từ nhận diện được (hoặc nhập để test chấm điểm):</label>
            <div class="flex gap-2">
              <input id="syl-spoken-input" type="text" placeholder="SpeechRecognition sẽ điền tại đây..." class="studio-input flex-1 px-3 py-2 text-xs font-mono" />
              <button id="syl-check-btn" class="px-3.5 py-2 rounded-xl surface-subtle hover:border-[var(--border-accent)] text-xs font-bold text-theme-primary">Chấm</button>
            </div>
          </div>

          <div id="syl-score-box" class="hidden p-4 rounded-xl surface-subtle space-y-1.5"></div>
        </div>
      </div>
    `;

    const analyzeWord = async (word) => {
      const clean = String(word || '').trim().toLowerCase();
      if (!clean) return;
      const box = document.getElementById('syl-breakdown-result');
      if (box) box.innerHTML = `<div class="text-xs text-theme-muted">Đang tách âm tiết "${escapeHtml(clean)}"...</div>`;
      try {
        const data = await window.OmniAPI.get(`/api/ipa/breakdown/${encodeURIComponent(clean)}`);
        currentBreakdown = data;
        renderBreakdownResult(data);
      } catch (err) {
        if (box) box.innerHTML = `<div class="text-xs text-rose-400">Không phân tích được: ${escapeHtml(err.message)}</div>`;
      }
    };

    document.getElementById('syl-search-form')?.addEventListener('submit', (e) => {
      e.preventDefault();
      analyzeWord(document.getElementById('syl-word-input')?.value);
    });
    host.querySelectorAll('.syl-preset-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const w = btn.dataset.word;
        const inp = document.getElementById('syl-word-input');
        if (inp) inp.value = w;
        analyzeWord(w);
      });
    });

    document.getElementById('syl-rec-btn')?.addEventListener('click', toggleSylRecording);
    document.getElementById('syl-play-self-btn')?.addEventListener('click', () => {
      if (sylSelfUrl) new Audio(sylSelfUrl).play().catch(() => {});
    });
    document.getElementById('syl-check-btn')?.addEventListener('click', evaluateSylSpoken);

    await analyzeWord(currentBreakdown?.word || 'international');
    renderLucide();
  }

  function renderBreakdownResult(data) {
    const box = document.getElementById('syl-breakdown-result');
    if (!box) return;

    const sylStr = data.syllables || data.word || '';
    const parts = Array.isArray(data.syllable_list) && data.syllable_list.length
      ? data.syllable_list
      : String(sylStr).split(/[·.-]+/).filter(Boolean);
    const stressIdx = Number(data.stress_index ?? -1);
    const palette = [
      'bg-indigo-500/20 text-indigo-300 border-indigo-500/40',
      'bg-cyan-500/20 text-cyan-300 border-cyan-500/40',
      'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
      'bg-amber-500/20 text-amber-300 border-amber-500/40',
      'bg-rose-500/20 text-rose-300 border-rose-500/40',
    ];

    box.innerHTML = `
      <div class="p-5 rounded-2xl surface-subtle space-y-4 border border-[var(--border-strong)]">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div class="text-2xl font-extrabold text-theme-primary">${escapeHtml(data.word)}</div>
            <div class="text-xs font-mono text-theme-muted mt-0.5">${escapeHtml(data.ipa_uk || '')} ${data.ipa_us ? `• US ${escapeHtml(data.ipa_us)}` : ''}</div>
          </div>
          <div class="flex flex-wrap gap-1.5">
            <button id="syl-play-uk" class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold text-theme-primary hover:border-[var(--border-accent)]">🇬🇧 UK</button>
            <button id="syl-play-us" class="px-3 py-1.5 rounded-xl surface-subtle text-xs font-bold text-theme-primary hover:border-[var(--border-accent)]">🇺🇸 US</button>
            <button id="syl-play-slow" class="btn-primary-gradient px-3.5 py-1.5 text-xs">🐢 0.6x Tách âm</button>
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-2 pt-1">
          ${parts.map((part, idx) => {
            const stressed = idx === stressIdx;
            return `<span class="syl-chip ${palette[idx % palette.length]} ${stressed ? 'syl-stressed ring-2 ring-amber-400' : ''}">${stressed ? 'ˈ' : ''}${escapeHtml(part)}</span>`;
          }).join('<span class="text-theme-muted font-bold">·</span>')}
        </div>

        ${data.phonics_breakdown ? `
          <div class="p-3 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)] text-xs font-mono text-cyan-400">
            <strong>Phonics:</strong> ${escapeHtml(data.phonics_breakdown)}
          </div>
        ` : ''}

        ${data.meaning_vi ? `<div class="text-xs sm:text-sm font-semibold text-emerald-400">${escapeHtml(data.meaning_vi)}</div>` : ''}
      </div>
    `;

    document.getElementById('syl-play-uk')?.addEventListener('click', () => window.OmniTTS.playWordAccent(data.word, 'UK', false));
    document.getElementById('syl-play-us')?.addEventListener('click', () => window.OmniTTS.playWordAccent(data.word, 'US', false));
    document.getElementById('syl-play-slow')?.addEventListener('click', () => window.OmniTTS.playWordAccent(data.word, accentMode, true));
  }

  async function toggleSylRecording() {
    const btn = document.getElementById('syl-rec-btn');
    const badge = document.getElementById('syl-rec-badge');
    const inputEl = document.getElementById('syl-spoken-input');

    if (sylIsRec) {
      stopSylMicResources();
      if (btn) btn.innerHTML = '<i data-lucide="mic" class="w-4 h-4"></i><span>Thu âm phát âm từ</span>';
      if (badge) { badge.textContent = 'Đã thu xong'; badge.className = 'px-2.5 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 text-[11px] font-mono'; }
      renderLucide();
      if (inputEl?.value?.trim()) evaluateSylSpoken();
      return;
    }

    try {
      sylStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      sylChunks = [];
      sylRecorder = new MediaRecorder(sylStream);
      sylRecorder.ondataavailable = (ev) => { if (ev.data.size > 0) sylChunks.push(ev.data); };
      sylRecorder.onstop = () => {
        if (sylChunks.length) {
          const blob = new Blob(sylChunks, { type: 'audio/webm' });
          if (sylSelfUrl) URL.revokeObjectURL(sylSelfUrl);
          sylSelfUrl = URL.createObjectURL(blob);
          document.getElementById('syl-play-self-btn')?.classList.remove('hidden');
        }
      };
      sylRecorder.start();

      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const actx = new AudioCtx();
      const src = actx.createMediaStreamSource(sylStream);
      sylAnalyser = actx.createAnalyser();
      sylAnalyser.fftSize = 256;
      src.connect(sylAnalyser);
      drawSylWave();

      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (SR) {
        sylSpeechRec = new SR();
        sylSpeechRec.lang = accentMode === 'UK' ? 'en-GB' : 'en-US';
        sylSpeechRec.interimResults = true;
        sylSpeechRec.onresult = (ev) => {
          let txt = '';
          for (let i = 0; i < ev.results.length; i++) txt += ev.results[i][0].transcript + ' ';
          if (inputEl) inputEl.value = txt.trim();
        };
        try { sylSpeechRec.start(); } catch (_) {}
      }

      sylIsRec = true;
      if (btn) btn.innerHTML = '<i data-lucide="square" class="w-4 h-4"></i><span>Dừng thu âm</span>';
      if (badge) { badge.textContent = 'Đang nghe...'; badge.className = 'px-2.5 py-0.5 rounded-full bg-rose-500/20 text-rose-400 text-[11px] font-mono animate-pulse'; }
      renderLucide();
    } catch (_) {
      toast('Không truy cập được Micro — hãy gõ từ vào ô bên dưới để kiểm tra.', 'warning');
    }
  }

  function drawSylWave() {
    const canvas = document.getElementById('syl-waveform-canvas');
    if (!canvas || !sylAnalyser) return;
    const ctx = canvas.getContext('2d');
    const buf = new Uint8Array(sylAnalyser.frequencyBinCount);
    function tick() {
      if (!sylAnalyser) return;
      sylAnimId = requestAnimationFrame(tick);
      sylAnalyser.getByteTimeDomainData(buf);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.lineWidth = 2.4;
      ctx.strokeStyle = '#06B6D4';
      ctx.beginPath();
      const step = canvas.width / buf.length;
      for (let i = 0; i < buf.length; i++) {
        const y = ((buf[i] / 128) * canvas.height) / 2;
        if (i === 0) ctx.moveTo(0, y);
        else ctx.lineTo(i * step, y);
      }
      ctx.stroke();
    }
    tick();
  }

  function evaluateSylSpoken() {
    const target = String(currentBreakdown?.word || '').toLowerCase().replace(/[^a-z]/g, '');
    const spoken = String(document.getElementById('syl-spoken-input')?.value || '').toLowerCase().replace(/[^a-z]/g, '');
    const box = document.getElementById('syl-score-box');
    if (!box || !target) return;

    const dist = levenshtein(target, spoken);
    const pct = spoken ? Math.max(0, Math.round((1 - dist / Math.max(target.length, spoken.length)) * 100)) : 0;
    const cls = pct >= 85 ? 'text-emerald-400' : (pct >= 55 ? 'text-amber-400' : 'text-rose-400');

    window.OmniSFX.play(pct >= 80 ? 'success' : 'thud');
    box.classList.remove('hidden');
    box.innerHTML = `
      <div class="flex items-center justify-between">
        <span class="text-xs font-bold text-theme-secondary">Độ khớp phát âm:</span>
        <span class="font-mono text-lg font-extrabold ${cls}">${pct}%</span>
      </div>
      <div class="text-xs text-theme-muted">
        ${pct >= 85 ? 'Tuyệt vời! Bạn phát âm rất chuẩn trọng âm & âm cuối.' : 'Mẹo: Bấm nút 🐢 0.6x Tách âm để nghe kỹ từng âm tiết rồi thử lại.'}
      </div>
    `;
  }

  /* ---------------- TAB 3: Spelling Bee & Audio Spelling Arena ---------------- */
  async function renderSpellingArenaTab() {
    const host = document.getElementById('ipa-subview');
    if (!host) return;
    host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Đang chuẩn bị Đấu trường Spelling Bee...</div>`;

    try {
      const res = await window.OmniAPI.get('/api/spelling/arena');
      spellingItems = Array.isArray(res) ? res : (res.items || res.words || []);
      spellingIdx = 0;
      spellingCombo = 1;
      spellingScore = 0;
      spellingMistakes = [];
      spellingHintLevel = 0;

      if (!spellingItems.length) {
        host.innerHTML = `<div class="glass-card p-6 text-sm text-theme-muted">Chưa có danh sách từ Spelling Bee.</div>`;
        return;
      }
      drawSpellingCard(host);
    } catch (err) {
      host.innerHTML = `<div class="glass-card p-6 text-rose-400 text-sm">Lỗi tải Spelling Bee: ${escapeHtml(err.message)}</div>`;
    }
  }

  function drawSpellingCard(host) {
    if (spellingIdx >= spellingItems.length) {
      confetti();
      window.OmniSFX.play('levelup');
      window.OmniAPI.post('/api/study/log', { skill: 'spelling_arena', minutes_spent: 4, xp_earned: spellingScore }).catch(() => {});
      host.innerHTML = `
        <div class="glass-card p-8 max-w-xl mx-auto text-center space-y-4">
          <div class="text-4xl">🐝🏆</div>
          <h3 class="text-2xl font-extrabold text-theme-primary">Hoàn thành Spelling Bee Arena!</h3>
          <div class="grid grid-cols-2 gap-3 max-w-xs mx-auto">
            <div class="p-3 rounded-xl surface-subtle">
              <div class="text-xs text-theme-muted">Điểm XP</div>
              <div class="text-xl font-extrabold text-amber-400 font-mono">+${spellingScore} XP</div>
            </div>
            <div class="p-3 rounded-xl surface-subtle">
              <div class="text-xs text-theme-muted">Từ đã lưu SRS</div>
              <div class="text-xl font-extrabold text-rose-400 font-mono">${spellingMistakes.length} từ</div>
            </div>
          </div>
          <button id="sp-restart-btn" class="btn-primary-gradient px-6 py-2.5 text-sm">Chơi lượt mới</button>
        </div>
      `;
      document.getElementById('sp-restart-btn')?.addEventListener('click', renderSpellingArenaTab);
      return;
    }

    const item = spellingItems[spellingIdx];
    const word = String(item.word || '').trim();
    const hintText = spellingHintLevel === 0
      ? `${word.length} chữ cái`
      : (spellingHintLevel === 1 ? `Âm tiết: ${item.syllables || word.slice(0, 2) + '...'}` : `Phonics: ${item.phonics_breakdown || item.ipa_uk || word[0] + '...'}`);

    host.innerHTML = `
      <div class="glass-card p-6 max-w-2xl mx-auto space-y-5">
        <div class="flex items-center justify-between">
          <span class="text-xs font-mono text-theme-muted">Từ ${spellingIdx + 1} / ${spellingItems.length}</span>
          <div class="flex items-center gap-2">
            <span class="px-2.5 py-1 rounded-full bg-amber-500/20 text-amber-400 font-mono text-xs font-extrabold">Combo x${spellingCombo}</span>
            <span class="px-2.5 py-1 rounded-full bg-indigo-500/20 text-indigo-400 font-mono text-xs font-extrabold">${spellingScore} XP</span>
          </div>
        </div>

        <div class="p-5 rounded-2xl surface-subtle text-center space-y-3">
          <div class="flex items-center justify-center gap-2">
            <span class="badge-cefr ${cefrClass(item.cefr)}">${escapeHtml(item.cefr || 'B2')}</span>
            <span class="text-xs font-mono text-indigo-400">${escapeHtml(item.pos || '')}</span>
          </div>
          <div class="text-lg sm:text-xl font-extrabold text-emerald-400">${escapeHtml(item.meaning_vi || item.meaning_en || 'Nghe và đánh vần từ tiếng Anh')}</div>
          <div class="flex flex-wrap items-center justify-center gap-2">
            <button id="sp-play-uk" class="btn-primary-gradient px-4 py-2 text-xs">🇬🇧 Nghe UK</button>
            <button id="sp-play-us" class="px-4 py-2 rounded-xl surface-subtle text-xs font-bold text-theme-primary hover:border-[var(--border-accent)]">🇺🇸 Nghe US</button>
            <button id="sp-play-slow" class="px-4 py-2 rounded-xl bg-cyan-500/15 border border-cyan-500/35 text-cyan-400 text-xs font-bold">🐢 Chậm -35%</button>
          </div>
          <div class="text-xs font-mono text-theme-muted">${escapeHtml(hintText)}</div>
        </div>

        <!-- Letter-by-letter live slots -->
        <div id="sp-letter-slots" class="flex flex-wrap items-center justify-center gap-1.5">
          ${Array.from({ length: word.length }).map(() => `<span class="spelling-slot">_</span>`).join('')}
        </div>

        <form id="sp-answer-form" class="space-y-3">
          <input id="sp-answer-input" type="text" autocomplete="off" spellcheck="false" placeholder="Gõ từng chữ cái của từ vừa nghe..." class="studio-input w-full px-4 py-3 text-center text-lg font-mono font-bold tracking-widest" />
          <div class="flex flex-wrap items-center justify-between gap-2">
            <button type="button" id="sp-hint-btn" class="px-3.5 py-2 rounded-xl surface-subtle text-xs font-bold text-amber-400">
              💡 Gợi ý âm tiết / Phonics
            </button>
            <button type="submit" class="btn-primary-gradient px-6 py-2.5 text-xs sm:text-sm">
              Kiểm tra chính tả (Enter)
            </button>
          </div>
        </form>

        <div id="sp-feedback" class="hidden p-3.5 rounded-xl text-xs sm:text-sm"></div>
      </div>
    `;

    // Auto-play audio on card load
    window.OmniTTS.playWordAccent(word, accentMode, false);

    const inputEl = document.getElementById('sp-answer-input');
    inputEl?.focus();
    inputEl?.addEventListener('input', () => {
      const val = inputEl.value;
      const slots = document.querySelectorAll('#sp-letter-slots .spelling-slot');
      slots.forEach((slot, i) => {
        const ch = val[i] || '';
        slot.textContent = ch ? ch : '_';
        if (ch && word[i] && ch.toLowerCase() !== word[i].toLowerCase()) {
          slot.classList.add('border-rose-500', 'text-rose-400');
          slot.classList.remove('border-emerald-500', 'text-emerald-400');
        } else if (ch && word[i] && ch.toLowerCase() === word[i].toLowerCase()) {
          slot.classList.add('border-emerald-500', 'text-emerald-400');
          slot.classList.remove('border-rose-500', 'text-rose-400');
        } else {
          slot.classList.remove('border-rose-500', 'text-rose-400', 'border-emerald-500', 'text-emerald-400');
        }
      });
    });

    document.getElementById('sp-play-uk')?.addEventListener('click', () => window.OmniTTS.playWordAccent(word, 'UK', false));
    document.getElementById('sp-play-us')?.addEventListener('click', () => window.OmniTTS.playWordAccent(word, 'US', false));
    document.getElementById('sp-play-slow')?.addEventListener('click', () => window.OmniTTS.playWordAccent(word, accentMode, true));
    document.getElementById('sp-hint-btn')?.addEventListener('click', () => {
      spellingHintLevel = (spellingHintLevel + 1) % 3;
      drawSpellingCard(host);
    });

    document.getElementById('sp-answer-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const typed = (inputEl?.value || '').trim();
      if (!typed) return;
      const isCorrect = typed.toLowerCase() === word.toLowerCase();
      const fb = document.getElementById('sp-feedback');

      if (isCorrect) {
        window.OmniSFX.combo(spellingCombo);
        spellingScore += 15 * spellingCombo;
        spellingCombo = Math.min(4, spellingCombo + 1);
        if (fb) {
          fb.classList.remove('hidden');
          fb.className = 'p-3.5 rounded-xl text-xs sm:text-sm bg-emerald-500/15 border border-emerald-500/35 text-emerald-400';
          fb.innerHTML = `<strong>✓ Chính xác tuyệt đối!</strong> "${escapeHtml(word)}" (${escapeHtml(item.syllables || '')}) +${15 * (spellingCombo - 1 || 1)} XP`;
        }
      } else {
        window.OmniSFX.thud();
        spellingCombo = 1;
        spellingMistakes.push(word);
        // Auto-log mistake to SRS
        window.OmniAPI.post('/api/srs/add', {
          vocab_id: item.id || null,
          word,
          deck_id: 1,
        }).catch(() => {});
        if (fb) {
          fb.classList.remove('hidden');
          fb.className = 'p-3.5 rounded-xl text-xs sm:text-sm bg-rose-500/15 border border-rose-500/35 text-rose-400';
          fb.innerHTML = `<strong>✗ Chưa đúng!</strong> Đáp án đúng là <strong class="font-mono text-theme-primary">${escapeHtml(word)}</strong> (${escapeHtml(item.syllables || '')}). Đã tự động lưu vào thẻ SRS để ôn lại!`;
        }
      }

      setTimeout(() => {
        spellingIdx++;
        spellingHintLevel = 0;
        drawSpellingCard(host);
      }, 1250);
    });
  }

  function stopSylMicResources() {
    if (sylAnimId) { cancelAnimationFrame(sylAnimId); sylAnimId = null; }
    sylAnalyser = null;
    if (sylSpeechRec) { try { sylSpeechRec.stop(); } catch (_) {} sylSpeechRec = null; }
    if (sylRecorder && sylRecorder.state !== 'inactive') { try { sylRecorder.stop(); } catch (_) {} }
    if (sylStream) { sylStream.getTracks().forEach((t) => t.stop()); sylStream = null; }
    sylIsRec = false;
  }

  function levenshtein(a, b) {
    const dp = Array.from({ length: a.length + 1 }, () => Array(b.length + 1).fill(0));
    for (let i = 0; i <= a.length; i++) dp[i][0] = i;
    for (let j = 0; j <= b.length; j++) dp[0][j] = j;
    for (let i = 1; i <= a.length; i++) {
      for (let j = 1; j <= b.length; j++) {
        dp[i][j] = Math.min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      }
    }
    return dp[a.length][b.length];
  }

  function parseArr(raw) {
    if (Array.isArray(raw)) return raw;
    if (typeof raw === 'string') {
      try {
        const parsed = JSON.parse(raw);
        return Array.isArray(parsed) ? parsed : [];
      } catch (_) {
        return raw.split(/[|,]/).map((s) => s.trim()).filter(Boolean);
      }
    }
    return [];
  }

  window.OmniIpaLab = { renderIpaLab };
})();
