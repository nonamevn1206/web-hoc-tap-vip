/* ==========================================================================
   OmniEnglish AI V9.0 — IndexedDB Browser Vault, Auth & CloudUserDB Sync
   IndexedDB: omni_client_vault (profile, srs_cards, progress, notes, meta)
   ========================================================================== */
(function () {
  'use strict';

  const DB_NAME = 'omni_client_vault';
  const DB_VERSION = 1;
  const GUEST_KEY = 'omni_guest_id';
  const TOKEN_KEY = 'omni_jwt_token';
  const USER_KEY = 'omni_auth_user';

  let dbPromise = null;
  let cloudStatusTimer = null;
  let lastCloudStatus = { backend: 'tmp_sqlite_fallback', connected: true };

  function getOrCreateGuestId() {
    let gid = localStorage.getItem(GUEST_KEY);
    if (!gid) {
      gid = 'guest_' + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
      localStorage.setItem(GUEST_KEY, gid);
    }
    return gid;
  }

  function getAuthUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  function getToken() {
    return localStorage.getItem(TOKEN_KEY) || '';
  }

  function getActiveUserId() {
    const u = getAuthUser();
    if (u && u.id) return String(u.id);
    return getOrCreateGuestId();
  }

  function getAuthHeaders() {
    const headers = {
      'X-User-Id': getActiveUserId(),
    };
    const token = getToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    return headers;
  }

  function openVaultDb() {
    if (dbPromise) return dbPromise;
    dbPromise = new Promise((resolve) => {
      if (!('indexedDB' in window)) {
        resolve(null);
        return;
      }
      const req = indexedDB.open(DB_NAME, DB_VERSION);
      req.onupgradeneeded = (e) => {
        const db = e.target.result;
        if (!db.objectStoreNames.contains('profile')) db.createObjectStore('profile', { keyPath: 'key' });
        if (!db.objectStoreNames.contains('srs_cards')) db.createObjectStore('srs_cards', { keyPath: 'key' });
        if (!db.objectStoreNames.contains('progress')) db.createObjectStore('progress', { keyPath: 'key' });
        if (!db.objectStoreNames.contains('notes')) db.createObjectStore('notes', { keyPath: 'key' });
        if (!db.objectStoreNames.contains('meta')) db.createObjectStore('meta', { keyPath: 'key' });
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => resolve(null);
    });
    return dbPromise;
  }

  async function idbPut(storeName, value) {
    const db = await openVaultDb();
    if (!db) return false;
    return new Promise((resolve) => {
      try {
        const tx = db.transaction(storeName, 'readwrite');
        tx.objectStore(storeName).put(value);
        tx.oncomplete = () => resolve(true);
        tx.onerror = () => resolve(false);
      } catch (_) {
        resolve(false);
      }
    });
  }

  async function idbGetAll(storeName) {
    const db = await openVaultDb();
    if (!db) return [];
    return new Promise((resolve) => {
      try {
        const tx = db.transaction(storeName, 'readonly');
        const req = tx.objectStore(storeName).getAll();
        req.onsuccess = () => resolve(req.result || []);
        req.onerror = () => resolve([]);
      } catch (_) {
        resolve([]);
      }
    });
  }

  async function idbDelete(storeName, key) {
    const db = await openVaultDb();
    if (!db) return false;
    return new Promise((resolve) => {
      try {
        const tx = db.transaction(storeName, 'readwrite');
        tx.objectStore(storeName).delete(key);
        tx.oncomplete = () => resolve(true);
        tx.onerror = () => resolve(false);
      } catch (_) {
        resolve(false);
      }
    });
  }

  async function saveProfileSnapshot(profile) {
    if (!profile) return;
    await idbPut('profile', {
      key: 'active_profile',
      ...profile,
      updated_at: new Date().toISOString(),
    });
  }

  async function saveProgressLocal(kind, itemKey, completed = 1, bestScore = 100, meta = {}) {
    await idbPut('progress', {
      key: `${kind}:${itemKey}`,
      kind,
      item_key: String(itemKey),
      completed: Number(completed),
      best_score: Number(bestScore || 0),
      meta_json: JSON.stringify(meta || {}),
      updated_at: new Date().toISOString(),
    });
  }

  async function saveNoteLocal(note) {
    const key = note.id ? `id_${note.id}` : `local_${Date.now()}`;
    await idbPut('notes', {
      key,
      word_or_title: note.word_or_title || note.title || 'Ghi chú',
      content: note.content || '',
      tags: note.tags || '',
      updated_at: note.updated_at || new Date().toISOString(),
    });
  }

  async function saveSrsSnapshot(cards = []) {
    for (const c of cards.slice(0, 150)) {
      const k = String(c.vocab_id || c.word || c.id);
      await idbPut('srs_cards', {
        key: k,
        vocab_id: c.vocab_id || null,
        word: c.word || '',
        ease_factor: c.ease_factor || 2.5,
        interval: c.interval || 0,
        repetitions: c.repetitions || 0,
        next_review_date: c.next_review_date || '',
        status: c.status || 'learning',
      });
    }
  }

  function updateUserBadge() {
    const u = getAuthUser();
    const label = document.getElementById('topbar-user-label');
    if (label) {
      label.textContent = u ? (u.display_name || u.username || 'Thành viên') : 'Khách';
    }
  }

  async function pollCloudStatus() {
    const badgeText = document.getElementById('cloud-status-text');
    try {
      const res = await fetch('/api/cloud/status', { headers: getAuthHeaders() });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      lastCloudStatus = data;
      if (badgeText) {
        if (data.backend === 'turso' && data.connected) {
          badgeText.textContent = 'Turso Cloud';
        } else if (data.backend === 'postgres' && data.connected) {
          badgeText.textContent = 'Postgres Cloud';
        } else {
          badgeText.textContent = 'Cloud Fallback';
        }
      }
      return data;
    } catch (_) {
      if (badgeText) badgeText.textContent = 'Vault Offline';
      return lastCloudStatus;
    }
  }

  async function syncWithCloud(silent = true) {
    try {
      const [profiles, srsCards, progressList, notesList] = await Promise.all([
        idbGetAll('profile'),
        idbGetAll('srs_cards'),
        idbGetAll('progress'),
        idbGetAll('notes'),
      ]);
      const localProfile = profiles.find((p) => p.key === 'active_profile') || window.OmniState?.profile || {};
      const payload = {
        user_id: getActiveUserId(),
        profile: localProfile,
        srs_cards: srsCards,
        user_progress: progressList,
        notes: notesList,
      };
      const res = await fetch('/api/auth/cloud-sync', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...getAuthHeaders(),
        },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.profile) {
        await saveProfileSnapshot(data.profile);
        window.OmniUI?.updateTopbarProfile?.(data.profile);
      }
      if (Array.isArray(data.srs_cards)) {
        await saveSrsSnapshot(data.srs_cards);
      }
      await idbPut('meta', { key: 'last_sync', at: new Date().toISOString() });
      if (!silent) {
        window.OmniUI?.toast?.('Đã đồng bộ IndexedDB <-> CloudUserDB thành công!', 'success');
      }
      return data;
    } catch (err) {
      if (!silent) {
        window.OmniUI?.toast?.(`Đồng bộ lưu cục bộ (Offline Vault): ${err.message}`, 'warning');
      }
      return null;
    }
  }

  async function openAuthModal() {
    const modal = document.getElementById('auth-modal');
    const box = document.getElementById('auth-modal-box');
    if (!modal || !box) return;

    modal.classList.remove('hidden');
    modal.classList.add('flex');

    const user = getAuthUser();
    const guestId = getOrCreateGuestId();
    const [srsCards, progressList, notesList, metaList, cloud] = await Promise.all([
      idbGetAll('srs_cards'),
      idbGetAll('progress'),
      idbGetAll('notes'),
      idbGetAll('meta'),
      pollCloudStatus(),
    ]);
    const lastSync = metaList.find((m) => m.key === 'last_sync')?.at || 'Chưa đồng bộ';
    const esc = window.OmniUI?.escapeHtml || ((s) => String(s || ''));

    box.innerHTML = `
      <div class="space-y-5">
        <div class="flex items-center justify-between gap-3">
          <div>
            <h3 class="text-lg font-extrabold text-theme-primary">Tài khoản & Cloud Browser Vault</h3>
            <p class="text-xs text-theme-muted mt-0.5">Lưu offline an toàn trong IndexedDB và đồng bộ đa thiết bị với CloudUserDB.</p>
          </div>
          <button id="auth-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted">
            <i data-lucide="x" class="w-5 h-5"></i>
          </button>
        </div>

        <!-- Cloud & Vault Status -->
        <div class="p-3.5 rounded-2xl surface-subtle space-y-2 text-xs">
          <div class="flex items-center justify-between gap-2">
            <span class="font-bold text-theme-primary flex items-center gap-1.5">
              <i data-lucide="cloud" class="w-4 h-4 text-cyan-400"></i>
              <span>Trạng thái Cloud DB</span>
            </span>
            <span class="px-2 py-0.5 rounded-full font-mono text-[11px] font-bold ${cloud.connected ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'}">
              ${esc(cloud.backend || 'fallback')} • ${cloud.connected ? 'Connected' : 'Local'}
            </span>
          </div>
          <div class="grid grid-cols-3 gap-2 pt-1 text-center font-mono">
            <div class="p-2 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)]">
              <div class="text-[10px] text-theme-muted">Thẻ SRS</div>
              <div class="font-bold text-indigo-400">${srsCards.length}</div>
            </div>
            <div class="p-2 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)]">
              <div class="text-[10px] text-theme-muted">Tiến độ</div>
              <div class="font-bold text-emerald-400">${progressList.length}</div>
            </div>
            <div class="p-2 rounded-xl bg-[var(--bg-elevated-solid)] border border-[var(--border-glass)]">
              <div class="text-[10px] text-theme-muted">Sổ tay</div>
              <div class="font-bold text-amber-400">${notesList.length}</div>
            </div>
          </div>
          <div class="flex items-center justify-between text-[11px] text-theme-muted pt-1">
            <span class="truncate">ID: <code class="font-mono">${esc(user ? user.username : guestId)}</code></span>
            <button id="auth-sync-now-btn" class="text-indigo-400 font-bold hover:underline whitespace-nowrap">↻ Đồng bộ ngay</button>
          </div>
          <div class="text-[10px] text-theme-muted">Lần cuối: ${esc(String(lastSync).slice(0, 19).replace('T', ' '))}</div>
        </div>

        ${user ? `
          <div class="p-4 rounded-2xl border border-emerald-500/35 bg-emerald-500/10 flex items-center justify-between gap-3">
            <div>
              <div class="text-sm font-extrabold text-theme-primary">${esc(user.display_name || user.username)}</div>
              <div class="text-xs text-theme-muted">${esc(user.email || 'Đã đăng nhập Cloud')} • Trình độ: <strong>${esc(user.cefr_level || 'B1')}</strong></div>
            </div>
            <button id="auth-logout-btn" class="px-3 py-1.5 rounded-xl bg-rose-500/15 text-rose-400 border border-rose-500/30 text-xs font-bold whitespace-nowrap">Đăng xuất</button>
          </div>
        ` : `
          <div class="flex items-center gap-2">
            <button id="auth-tab-login" class="pill-tab active flex-1">Đăng nhập</button>
            <button id="auth-tab-register" class="pill-tab flex-1">Đăng ký mới</button>
          </div>

          <form id="auth-login-form" class="space-y-3">
            <input id="auth-login-user" type="text" required placeholder="Tên đăng nhập hoặc Email" class="studio-input w-full px-3.5 py-2.5 text-sm" />
            <input id="auth-login-pass" type="password" required placeholder="Mật khẩu" class="studio-input w-full px-3.5 py-2.5 text-sm" />
            <button type="submit" class="btn-primary-gradient w-full py-2.5 text-sm">Đăng nhập & Đồng bộ</button>
          </form>

          <form id="auth-reg-form" class="hidden space-y-3">
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <input id="auth-reg-user" type="text" required placeholder="Tên đăng nhập (vd: minh_ielts)" class="studio-input px-3.5 py-2 text-sm" />
              <input id="auth-reg-name" type="text" placeholder="Tên hiển thị (vd: Minh Nguyễn)" class="studio-input px-3.5 py-2 text-sm" />
            </div>
            <input id="auth-reg-email" type="email" placeholder="Email (tuỳ chọn)" class="studio-input w-full px-3.5 py-2 text-sm" />
            <input id="auth-reg-pass" type="password" required minlength="4" placeholder="Mật khẩu (tối thiểu 4 ký tự)" class="studio-input w-full px-3.5 py-2 text-sm" />
            <div class="grid grid-cols-2 gap-2.5">
              <select id="auth-reg-cefr" class="studio-input px-3 py-2 text-xs">
                <option value="A2">Mục tiêu / Trình độ: A2</option>
                <option value="B1" selected>Trình độ: B1 (IELTS 5.0)</option>
                <option value="B2">Trình độ: B2 (IELTS 6.5)</option>
                <option value="C1">Trình độ: C1 (IELTS 7.5+)</option>
              </select>
              <select id="auth-reg-exam" class="studio-input px-3 py-2 text-xs">
                <option value="IELTS">Mục tiêu: IELTS</option>
                <option value="TOEIC">Mục tiêu: TOEIC</option>
                <option value="APTIS">Mục tiêu: Aptis</option>
                <option value="SCHOOL">Mục tiêu: THPTQG / HSG</option>
              </select>
            </div>
            <button type="submit" class="btn-primary-gradient w-full py-2.5 text-sm">Tạo tài khoản Cloud</button>
          </form>

          <button id="auth-guest-btn" class="w-full py-2 rounded-xl surface-subtle text-xs font-semibold text-theme-secondary hover:text-theme-primary">
            Tiếp tục dùng Chế độ Khách (${esc(guestId)})
          </button>
        `}
      </div>
    `;

    const close = () => {
      modal.classList.add('hidden');
      modal.classList.remove('flex');
    };
    document.getElementById('auth-close-btn')?.addEventListener('click', close);
    document.getElementById('auth-guest-btn')?.addEventListener('click', close);
    document.getElementById('auth-sync-now-btn')?.addEventListener('click', () => syncWithCloud(false));

    document.getElementById('auth-tab-login')?.addEventListener('click', (e) => {
      e.target.classList.add('active');
      document.getElementById('auth-tab-register')?.classList.remove('active');
      document.getElementById('auth-login-form')?.classList.remove('hidden');
      document.getElementById('auth-reg-form')?.classList.add('hidden');
    });

    document.getElementById('auth-tab-register')?.addEventListener('click', (e) => {
      e.target.classList.add('active');
      document.getElementById('auth-tab-login')?.classList.remove('active');
      document.getElementById('auth-reg-form')?.classList.remove('hidden');
      document.getElementById('auth-login-form')?.classList.add('hidden');
    });

    document.getElementById('auth-login-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        const username = document.getElementById('auth-login-user').value.trim();
        const password = document.getElementById('auth-login-pass').value;
        const data = await window.OmniAPI.post('/api/auth/login', { username, password });
        if (data.token) localStorage.setItem(TOKEN_KEY, data.token);
        if (data.user) localStorage.setItem(USER_KEY, JSON.stringify(data.user));
        updateUserBadge();
        await syncWithCloud(true);
        window.OmniSFX?.play('success');
        window.OmniUI?.toast?.('Đăng nhập thành công!', 'success');
        close();
      } catch (err) {
        window.OmniUI?.toast?.(`Lỗi đăng nhập: ${err.message}`, 'error');
      }
    });

    document.getElementById('auth-reg-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        const payload = {
          username: document.getElementById('auth-reg-user').value.trim(),
          display_name: document.getElementById('auth-reg-name').value.trim(),
          email: document.getElementById('auth-reg-email').value.trim(),
          password: document.getElementById('auth-reg-pass').value,
          cefr_level: document.getElementById('auth-reg-cefr').value,
          target_exam: document.getElementById('auth-reg-exam').value,
        };
        const data = await window.OmniAPI.post('/api/auth/register', payload);
        if (data.token) localStorage.setItem(TOKEN_KEY, data.token);
        if (data.user) localStorage.setItem(USER_KEY, JSON.stringify(data.user));
        updateUserBadge();
        await syncWithCloud(true);
        window.OmniSFX?.play('success');
        window.OmniUI?.toast?.('Đăng ký & đồng bộ Cloud thành công!', 'success');
        close();
      } catch (err) {
        window.OmniUI?.toast?.(`Lỗi đăng ký: ${err.message}`, 'error');
      }
    });

    document.getElementById('auth-logout-btn')?.addEventListener('click', () => {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
      updateUserBadge();
      window.OmniUI?.toast?.('Đã chuyển về chế độ Khách.', 'info');
      close();
    });

    window.OmniUI?.renderLucide?.();
  }

  function initVault() {
    getOrCreateGuestId();
    openVaultDb();
    updateUserBadge();
    pollCloudStatus();
    if (cloudStatusTimer) clearInterval(cloudStatusTimer);
    cloudStatusTimer = setInterval(pollCloudStatus, 30000);
    // Gentle background sync after boot
    setTimeout(() => syncWithCloud(true), 2500);
  }

  window.OmniVault = {
    initVault,
    getAuthHeaders,
    getActiveUserId,
    getAuthUser,
    pollCloudStatus,
    syncWithCloud,
    openAuthModal,
    saveProfileSnapshot,
    saveProgressLocal,
    saveNoteLocal,
    saveSrsSnapshot,
    idbGetAll,
    idbDelete,
  };
})();
