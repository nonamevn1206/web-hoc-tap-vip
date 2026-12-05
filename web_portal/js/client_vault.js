/* ==========================================================================
   OmniEnglish AI V9.0 — IndexedDB Browser Vault, Auth & CloudUserDB Sync
   IndexedDB: omni_client_vault (profile, srs_cards, progress, notes, meta)
   ========================================================================== */
(function () {
  'use strict';

  const DB_NAME = 'omni_client_vault';
  const DB_VERSION = 2;
  const GUEST_KEY = 'omni_guest_id';
  const TOKEN_KEY = 'omni_jwt_token';
  const USER_KEY = 'omni_auth_user';
  const VAULT_OWNER_KEY = 'zopalish_vault_owner_uid';

  let dbPromise = null;
  let cloudStatusTimer = null;
  let silentHealAttempted = false;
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

  function scopedKey(base) {
    return `${base}:${getActiveUserId()}`;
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
        if (!db.objectStoreNames.contains('pending_sync_queue')) db.createObjectStore('pending_sync_queue', { keyPath: 'key' });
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

  async function idbClear(storeName) {
    const db = await openVaultDb();
    if (!db) return false;
    return new Promise((resolve) => {
      try {
        const tx = db.transaction(storeName, 'readwrite');
        tx.objectStore(storeName).clear();
        tx.oncomplete = () => resolve(true);
        tx.onerror = () => resolve(false);
      } catch (_) {
        resolve(false);
      }
    });
  }

  async function clearLocalUserVault() {
    await Promise.all([
      idbClear('profile'),
      idbClear('srs_cards'),
      idbClear('progress'),
      idbClear('notes'),
      idbClear('pending_sync_queue'),
    ]);
    if (window.OmniState) {
      window.OmniState.profile = null;
    }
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
    const dotEl = document.getElementById('cloud-status-dot');
    try {
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), 7000);
      const res = await fetch('/api/cloud/status', { headers: getAuthHeaders(), signal: ctrl.signal });
      clearTimeout(t);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      lastCloudStatus = data;

      if (!data.connected && !silentHealAttempted) {
        silentHealAttempted = true;
        fetch('/api/system/self-heal', { method: 'POST', headers: getAuthHeaders() }).catch(() => {});
      } else if (data.connected) {
        silentHealAttempted = false;
      }

      if (badgeText) {
        if (data.backend === 'turso' && data.connected) {
          badgeText.textContent = '🟢 Cloud Đã Đồng Bộ';
        } else if (data.backend === 'postgres' && data.connected) {
          badgeText.textContent = '🟢 Cloud Đã Đồng Bộ';
        } else {
          badgeText.textContent = '🟡 Đang đồng bộ nền';
        }
      }
      if (dotEl) {
        dotEl.className = data.connected ? 'w-1.5 h-1.5 rounded-full bg-emerald-500' : 'w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse';
      }
      return data;
    } catch (_) {
      if (badgeText) badgeText.textContent = '🟡 Đang đồng bộ nền';
      if (dotEl) dotEl.className = 'w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse';
      return lastCloudStatus;
    }
  }

  async function enqueuePendingWrite(kind, itemKey, payload) {
    await idbPut('pending_sync_queue', {
      key: `${kind}:${itemKey}:${Date.now()}`,
      kind,
      itemKey,
      payload,
      queued_at: new Date().toISOString(),
    });
  }

  async function flushPendingQueue() {
    const pending = await idbGetAll('pending_sync_queue');
    if (!pending.length) return;
    const synced = await syncWithCloud(true);
    if (synced) {
      for (const item of pending) {
        await idbDelete('pending_sync_queue', item.key);
      }
    }
  }

  async function applyCloudSnapshotToLocal(data, uid) {
    if (!data || typeof data !== 'object') return;
    if (data.user) {
      try { localStorage.setItem(USER_KEY, JSON.stringify(data.user)); } catch (_) {}
      updateUserBadge();
      window.OmniRouter?.syncAdminNavVisibility?.();
    }
    const profileObj = data.profile || (data.user ? {
      xp: data.user.xp ?? 0,
      level: data.user.level ?? 1,
      streak_days: data.user.streak_days ?? 1,
      total_minutes: data.user.total_minutes ?? 0,
      display_name: data.user.display_name || data.user.username || '',
    } : null);
    if (profileObj) {
      await saveProfileSnapshot(profileObj);
      if (window.OmniState) window.OmniState.profile = { ...profileObj };
      window.OmniUI?.updateTopbarProfile?.(profileObj);
    }
    if (Array.isArray(data.srs_cards)) {
      await saveSrsSnapshot(data.srs_cards);
    }
    if (Array.isArray(data.user_progress)) {
      for (const p of data.user_progress) {
        if (!p) continue;
        let meta = {};
        try { meta = p.meta_json ? (typeof p.meta_json === 'string' ? JSON.parse(p.meta_json) : p.meta_json) : {}; } catch (_) {}
        await saveProgressLocal(p.kind || 'general', p.item_key || p.key || '', p.completed ?? 1, p.best_score ?? 0, meta);
      }
    }
    if (Array.isArray(data.notes)) {
      for (const n of data.notes) {
        if (n) await saveNoteLocal(n);
      }
    }
    if (uid) {
      try { localStorage.setItem(VAULT_OWNER_KEY, uid); } catch (_) {}
    }
    await idbPut('meta', { key: 'last_sync', at: new Date().toISOString() });
  }

  function refreshActiveUserUi(reRenderView = false) {
    try {
      const scopedCefr = localStorage.getItem(scopedKey('zopalish_cefr')) || '';
      if (window.OmniState) {
        window.OmniState.globalCefr = ['PRE-A1', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'].includes(scopedCefr.toUpperCase())
          ? scopedCefr.toUpperCase()
          : '';
      }
      window.dispatchEvent(new CustomEvent('zopalish:cefr-change', { detail: { cefr: window.OmniState?.globalCefr || '' } }));
    } catch (_) {}
    window.OmniEditorial?.loadSavedChecklist?.();
    window.OmniEditorial?.renderChecklist?.();
    window.OmniEditorial?.renderCefrRoadmapHub?.();
    window.OmniEditorial?.hydrateHubDashboard?.();
    window.OmniDashboard?.loadDashboard?.();
    if (reRenderView) {
      const curView = window.OmniState?.activeView || 'dashboard';
      window.OmniRouter?.go?.(curView);
    }
  }

  async function pullFromCloudOnly() {
    const activeUid = getActiveUserId();
    try {
      const res = await fetch('/api/auth/cloud-sync', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...getAuthHeaders(),
        },
        body: JSON.stringify({
          user_id: activeUid,
          source_user_id: activeUid,
          pull_only: true,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      await applyCloudSnapshotToLocal(data, activeUid);
      const pending = await idbGetAll('pending_sync_queue');
      for (const p of pending) await idbDelete('pending_sync_queue', p.key);
      refreshActiveUserUi(false);
      return data;
    } catch (_) {
      return null;
    }
  }

  async function syncWithCloud(silent = true) {
    const activeUid = getActiveUserId();
    const owner = localStorage.getItem(VAULT_OWNER_KEY) || '';
    if (owner && owner !== activeUid) {
      await clearLocalUserVault();
      const pulled = await pullFromCloudOnly();
      if (!silent && pulled) {
        window.OmniUI?.toast?.('Đã tải dữ liệu tài khoản từ Cloud!', 'success');
      }
      return pulled;
    }

    try {
      const [profiles, srsCards, progressList, notesList] = await Promise.all([
        idbGetAll('profile'),
        idbGetAll('srs_cards'),
        idbGetAll('progress'),
        idbGetAll('notes'),
      ]);
      const localProfile = profiles.find((p) => p.key === 'active_profile') || window.OmniState?.profile || {};
      const payload = {
        user_id: activeUid,
        source_user_id: owner || activeUid,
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
      await applyCloudSnapshotToLocal(data, activeUid);
      const pending = await idbGetAll('pending_sync_queue');
      for (const p of pending) await idbDelete('pending_sync_queue', p.key);
      if (!silent) {
        window.OmniUI?.toast?.('Đã đồng bộ tài khoản lên Cloud thành công!', 'success');
      }
      return data;
    } catch (err) {
      await enqueuePendingWrite('snapshot', 'auto', { at: Date.now() });
      if (!silent) {
        window.OmniUI?.toast?.('Đã lưu tạm trên thiết bị, sẽ tự đồng bộ khi có mạng.', 'warning');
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
    const esc = window.OmniUI?.escapeHtml || ((s) => String(s || ''));
    let commercialCfg = {
      google_client_id: '',
      google_oauth_enabled: false,
      facebook_oauth_enabled: false,
      google_callback_url: `${window.location.origin}/api/auth/google/callback`,
      facebook_callback_url: `${window.location.origin}/api/auth/facebook/callback`,
    };
    try {
      const fetched = await window.OmniAPI.get('/api/public/commercial-config');
      if (fetched && typeof fetched === 'object') commercialCfg = { ...commercialCfg, ...fetched };
    } catch (_) {}

    box.innerHTML = `
      <div class="space-y-4">
        <div class="flex items-start justify-between gap-3">
          <div class="flex items-center gap-3">
            <img src="/favicon.svg" alt="Zopalish" class="w-9 h-9 rounded-xl shrink-0 shadow-sm" />
            <div>
              <h3 class="text-[17px] font-bold tracking-tight text-theme-primary leading-snug">Tài khoản Zopalish</h3>
              <p class="text-[11.5px] text-theme-muted mt-0.5">Đồng bộ tiến độ học, thẻ nhớ &amp; kết quả thi trên mọi thiết bị.</p>
            </div>
          </div>
          <button id="auth-close-btn" type="button" class="p-1.5 rounded-full hover:bg-[var(--bg-hover)] text-theme-muted transition" aria-label="Đóng">
            <i data-lucide="x" class="w-5 h-5"></i>
          </button>
        </div>

        <div id="auth-inline-error" class="hidden p-3 rounded-2xl border border-rose-500/35 bg-rose-500/10 text-xs font-medium text-rose-700 leading-relaxed"></div>

        ${user ? `
          <div class="p-4 rounded-2xl border border-emerald-500/35 bg-emerald-500/[0.08] space-y-3">
            <div class="flex items-center justify-between gap-3">
              <div class="min-w-0">
                <div class="text-sm font-bold text-theme-primary truncate">${esc(user.display_name || user.username)}</div>
                <div class="text-xs text-theme-muted truncate">${esc(user.email || user.username)} • Vai trò: <strong>${user.role === 'admin' ? 'Quản trị viên' : user.role === 'teacher' ? 'Giáo viên' : 'Học viên'}</strong></div>
              </div>
              <button id="auth-logout-btn" type="button" class="px-3.5 py-1.5 rounded-full bg-rose-500/15 text-rose-600 border border-rose-500/30 text-xs font-bold whitespace-nowrap shrink-0">Đăng xuất</button>
            </div>
            <div class="flex flex-wrap gap-2">
              <button id="auth-sync-now-btn" type="button" class="px-3.5 py-1.5 rounded-full bg-carbon text-white text-xs font-semibold">Đồng bộ dữ liệu ngay</button>
              <button id="auth-pricing-jump" type="button" class="px-3.5 py-1.5 rounded-full surface-subtle text-xs font-semibold text-theme-primary">Xem gói thành viên</button>
              ${user.role === 'admin' ? `<button id="auth-admin-jump" type="button" class="px-3.5 py-1.5 rounded-full bg-rose-600 text-white text-xs font-semibold">Mở Bảng Quản Trị Admin</button>` : ''}
            </div>
          </div>
        ` : `
          <div id="auth-mode-pills" class="liquid-pill-group grid grid-cols-3 w-full">
            <button id="auth-tab-login" type="button" class="liquid-pill-btn is-active text-center" data-auth-tab="login">Đăng nhập</button>
            <button id="auth-tab-register" type="button" class="liquid-pill-btn text-center" data-auth-tab="register">Đăng ký</button>
            <button id="auth-tab-forgot" type="button" class="liquid-pill-btn text-center" data-auth-tab="forgot">Quên mật khẩu</button>
          </div>

          <!-- Social OAuth 2.0 Sign-In (Google & Facebook Redirect) -->
          <div class="space-y-2.5">
            <div id="auth-gsi-container" class="hidden flex justify-center"></div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <button id="auth-google-btn" type="button" class="w-full py-2.5 px-3.5 rounded-xl bg-white text-slate-900 border border-slate-200 hover:border-slate-400 hover:shadow-sm flex items-center justify-center gap-2 text-xs font-semibold transition">
                <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24"><path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.5h6.5c-.3 1.5-1.1 2.7-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.8z"/><path fill="#34A853" d="M12 24c3.2 0 6-1.1 8-2.9l-3.9-3c-1.1.7-2.5 1.2-4.1 1.2-3.2 0-5.9-2.1-6.9-5H1.1v3.1C3.1 21.3 7.2 24 12 24z"/><path fill="#FBBC05" d="M5.1 14.3c-.2-.7-.4-1.5-.4-2.3s.1-1.6.4-2.3V6.6H1.1C.4 8.2 0 10 0 12s.4 3.8 1.1 5.4l4-3.1z"/><path fill="#EA4335" d="M12 4.7c1.8 0 3.4.6 4.6 1.8l3.5-3.5C18 1.1 15.2 0 12 0 7.2 0 3.1 2.7 1.1 6.6l4 3.1c1-2.9 3.7-5 6.9-5z"/></svg>
                <span>Tiếp tục với Google</span>
              </button>
              <button id="auth-facebook-btn" type="button" class="w-full py-2.5 px-3.5 rounded-xl bg-[#1877F2] hover:bg-[#166FE5] text-white border border-[#1877F2] flex items-center justify-center gap-2 text-xs font-semibold shadow-sm transition">
                <svg class="w-4 h-4 shrink-0 fill-current" viewBox="0 0 24 24"><path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/></svg>
                <span>Tiếp tục với Facebook</span>
              </button>
            </div>
            <div id="auth-oauth-setup-hint" class="hidden p-3 rounded-2xl bg-amber-500/10 border border-amber-500/30 text-[11px] text-theme-secondary space-y-1"></div>
            <div class="flex items-center gap-2.5 text-[11px] text-theme-muted pt-0.5">
              <div class="flex-1 h-px bg-[var(--border-glass)]"></div>
              <span>hoặc dùng Email / Tên tài khoản</span>
              <div class="flex-1 h-px bg-[var(--border-glass)]"></div>
            </div>
          </div>

          <form id="auth-login-form" class="space-y-3">
            <div class="space-y-1">
              <label class="text-[11px] font-semibold text-theme-muted ml-1">Email hoặc tên đăng nhập</label>
              <input id="auth-login-user" type="text" required autocomplete="username" placeholder="vd: hocvien@gmail.com" class="studio-input w-full px-3.5 py-2.5 text-sm" />
            </div>
            <div class="space-y-1">
              <label class="text-[11px] font-semibold text-theme-muted ml-1">Mật khẩu</label>
              <div class="relative">
                <input id="auth-login-pass" type="password" required autocomplete="current-password" placeholder="Nhập mật khẩu" class="studio-input w-full px-3.5 py-2.5 pr-10 text-sm" />
                <button type="button" class="auth-eye-btn absolute right-3 top-1/2 -translate-y-1/2 text-theme-muted hover:text-theme-primary" data-target="auth-login-pass" aria-label="Hiện mật khẩu">
                  <i data-lucide="eye" class="w-4 h-4"></i>
                </button>
              </div>
            </div>
            <button id="auth-login-submit" type="submit" class="btn-primary-gradient w-full py-2.5 text-sm font-semibold">Đăng nhập</button>
          </form>

          <form id="auth-reg-form" class="hidden space-y-3">
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <input id="auth-reg-user" type="text" required autocomplete="username" placeholder="Tên tài khoản (vd: minh_ielts)" class="studio-input px-3.5 py-2 text-sm" />
              <input id="auth-reg-name" type="text" autocomplete="name" placeholder="Họ và tên hiển thị" class="studio-input px-3.5 py-2 text-sm" />
            </div>
            <input id="auth-reg-email" type="email" required autocomplete="email" placeholder="Email (vd: tenban@gmail.com)" class="studio-input w-full px-3.5 py-2 text-sm" />
            <div class="relative">
              <input id="auth-reg-pass" type="password" required minlength="6" autocomplete="new-password" placeholder="Mật khẩu (tối thiểu 6 ký tự)" class="studio-input w-full px-3.5 py-2 pr-10 text-sm" />
              <button type="button" class="auth-eye-btn absolute right-3 top-1/2 -translate-y-1/2 text-theme-muted hover:text-theme-primary" data-target="auth-reg-pass" aria-label="Hiện mật khẩu">
                <i data-lucide="eye" class="w-4 h-4"></i>
              </button>
            </div>
            <div class="grid grid-cols-3 gap-2">
              <select id="auth-reg-role" class="studio-input px-2.5 py-2 text-xs">
                <option value="student" selected>Học viên</option>
                <option value="teacher">Giáo viên</option>
              </select>
              <select id="auth-reg-cefr" class="studio-input px-2.5 py-2 text-xs">
                <option value="A1">Mức A1</option>
                <option value="A2">Mức A2</option>
                <option value="B1" selected>Mức B1</option>
                <option value="B2">Mức B2</option>
                <option value="C1">Mức C1+</option>
              </select>
              <select id="auth-reg-exam" class="studio-input px-2.5 py-2 text-xs">
                <option value="IELTS">IELTS</option>
                <option value="TOEIC">TOEIC</option>
                <option value="APTIS">Aptis</option>
                <option value="SCHOOL">THPTQG</option>
              </select>
            </div>
            <button id="auth-reg-submit" type="submit" class="btn-primary-gradient w-full py-2.5 text-sm font-semibold">Tạo tài khoản</button>
          </form>

          <div id="auth-forgot-pane" class="hidden space-y-3">
            <form id="auth-forgot-req-form" class="space-y-2.5">
              <input id="auth-fg-email" type="email" required placeholder="Nhập Email đã đăng ký" class="studio-input w-full px-3.5 py-2 text-sm" />
              <button type="submit" class="w-full py-2 rounded-xl bg-carbon text-white text-xs font-semibold">Gửi mã khôi phục 6 số</button>
            </form>
            <div id="auth-fg-hint" class="hidden p-2.5 rounded-xl bg-amber-500/12 border border-amber-500/25 text-xs text-amber-800"></div>
            <form id="auth-reset-form" class="hidden space-y-2.5 pt-2 border-t border-[var(--border-glass)]">
              <input id="auth-fg-code" type="text" required placeholder="Nhập mã 6 số" class="studio-input w-full px-3.5 py-2 text-sm font-mono" />
              <input id="auth-fg-newpass" type="password" required minlength="6" placeholder="Mật khẩu mới (>= 6 ký tự)" class="studio-input w-full px-3.5 py-2 text-sm" />
              <button type="submit" class="btn-primary-gradient w-full py-2 text-xs">Xác nhận đổi mật khẩu</button>
            </form>
          </div>

          <button id="auth-guest-btn" type="button" class="w-full py-2 rounded-xl surface-subtle text-xs font-semibold text-theme-secondary hover:text-theme-primary transition">
            Tiếp tục trải nghiệm ngay (Khách)
          </button>
        `}
      </div>
    `;

    const close = () => {
      modal.classList.add('hidden');
      modal.classList.remove('flex');
    };
    const showAuthError = (msg) => {
      const boxErr = document.getElementById('auth-inline-error');
      if (boxErr) {
        if (msg) {
          boxErr.textContent = msg;
          boxErr.classList.remove('hidden');
        } else {
          boxErr.classList.add('hidden');
        }
      }
      if (msg) window.OmniUI?.toast?.(msg, 'error');
    };
    const finishLoginSuccess = async (data, msg) => {
      window.ZopaMediaController?.stopAll?.();
      await clearLocalUserVault();
      if (data.token) localStorage.setItem(TOKEN_KEY, data.token);
      if (data.user) localStorage.setItem(USER_KEY, JSON.stringify(data.user));
      localStorage.setItem(VAULT_OWNER_KEY, String(data.user?.id || getActiveUserId()));
      window.dispatchEvent(new CustomEvent('zopalish:user-changed', { detail: { uid: getActiveUserId(), authenticated: true } }));
      updateUserBadge();
      window.OmniRouter?.syncAdminNavVisibility?.();
      await pullFromCloudOnly();
      refreshActiveUserUi(true);
      window.OmniSFX?.play('success');
      window.OmniUI?.toast?.(msg, 'success');
      close();
    };

    modal.onclick = (ev) => {
      if (ev.target === modal) close();
    };
    const onEsc = (ev) => {
      if (ev.key === 'Escape' && !modal.classList.contains('hidden')) {
        close();
        document.removeEventListener('keydown', onEsc);
      }
    };
    document.addEventListener('keydown', onEsc);

    document.getElementById('auth-close-btn')?.addEventListener('click', close);
    document.getElementById('auth-guest-btn')?.addEventListener('click', close);
    document.getElementById('auth-sync-now-btn')?.addEventListener('click', () => syncWithCloud(false));
    document.getElementById('auth-pricing-jump')?.addEventListener('click', () => { close(); window.OmniRouter?.go?.('pricing'); });
    document.getElementById('auth-admin-jump')?.addEventListener('click', () => { close(); window.OmniRouter?.go?.('admin'); });

    box.querySelectorAll('.auth-eye-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const inp = document.getElementById(btn.dataset.target);
        if (!inp) return;
        inp.type = inp.type === 'password' ? 'text' : 'password';
      });
    });

    const switchTab = (tabName) => {
      showAuthError('');
      box.querySelectorAll('#auth-mode-pills .liquid-pill-btn').forEach((b) => {
        b.classList.toggle('is-active', b.dataset.authTab === tabName);
      });
      window.OmniUI?.mountLiquidPills?.(document.getElementById('auth-mode-pills'));
      document.getElementById('auth-login-form')?.classList.toggle('hidden', tabName !== 'login');
      document.getElementById('auth-reg-form')?.classList.toggle('hidden', tabName !== 'register');
      document.getElementById('auth-forgot-pane')?.classList.toggle('hidden', tabName !== 'forgot');
    };
    document.getElementById('auth-tab-login')?.addEventListener('click', () => switchTab('login'));
    document.getElementById('auth-tab-register')?.addEventListener('click', () => switchTab('register'));
    document.getElementById('auth-tab-forgot')?.addEventListener('click', () => switchTab('forgot'));
    window.OmniUI?.mountLiquidPills?.(document.getElementById('auth-mode-pills'));

    document.getElementById('auth-google-btn')?.addEventListener('click', () => {
      if (commercialCfg.google_oauth_enabled) {
        window.location.href = '/api/auth/google/start';
        return;
      }
      const hint = document.getElementById('auth-oauth-setup-hint');
      if (hint) {
        hint.innerHTML = `
          <div class="font-bold text-amber-800">Google OAuth chưa gắn Client ID/Secret trên server</div>
          <div>Quản trị viên đăng nhập → <strong>Quản trị</strong> → dán Google Client ID &amp; Secret, hoặc đặt biến môi trường Render với Redirect URI:</div>
          <code class="block px-2 py-1 rounded bg-white/80 font-mono text-[10px] break-all">${esc(commercialCfg.google_callback_url)}</code>
        `;
        hint.classList.remove('hidden');
      }
    });

    document.getElementById('auth-facebook-btn')?.addEventListener('click', () => {
      if (commercialCfg.facebook_oauth_enabled) {
        window.location.href = '/api/auth/facebook/start';
        return;
      }
      const hint = document.getElementById('auth-oauth-setup-hint');
      if (hint) {
        hint.innerHTML = `
          <div class="font-bold text-amber-800">Facebook Login chưa gắn App ID/Secret trên server</div>
          <div>Admin đăng nhập → <strong>Quản trị</strong> → dán Facebook App ID &amp; App Secret, thêm Valid OAuth Redirect URI trong Meta Developers:</div>
          <code class="block px-2 py-1 rounded bg-white/80 font-mono text-[10px] break-all">${esc(commercialCfg.facebook_callback_url)}</code>
        `;
        hint.classList.remove('hidden');
      }
    });

    document.getElementById('auth-login-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      showAuthError('');
      const btn = document.getElementById('auth-login-submit');
      if (btn) { btn.disabled = true; btn.textContent = 'Đang đăng nhập...'; }
      try {
        const username = document.getElementById('auth-login-user').value.trim();
        const password = document.getElementById('auth-login-pass').value;
        const data = await window.OmniAPI.post('/api/auth/login', { username, password });
        await finishLoginSuccess(data, 'Đăng nhập thành công!');
      } catch (err) {
        showAuthError(`Lỗi đăng nhập: ${err.message}`);
      } finally {
        if (btn) { btn.disabled = false; btn.textContent = 'Đăng nhập'; }
      }
    });

    document.getElementById('auth-reg-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      showAuthError('');
      const btn = document.getElementById('auth-reg-submit');
      if (btn) { btn.disabled = true; btn.textContent = 'Đang tạo tài khoản...'; }
      try {
        const payload = {
          username: document.getElementById('auth-reg-user').value.trim(),
          display_name: document.getElementById('auth-reg-name').value.trim(),
          email: document.getElementById('auth-reg-email').value.trim(),
          password: document.getElementById('auth-reg-pass').value,
          role: document.getElementById('auth-reg-role').value,
          cefr_level: document.getElementById('auth-reg-cefr').value,
          target_exam: document.getElementById('auth-reg-exam').value,
        };
        const data = await window.OmniAPI.post('/api/auth/register', payload);
        await finishLoginSuccess(data, 'Đăng ký tài khoản thành công!');
      } catch (err) {
        showAuthError(`Lỗi đăng ký: ${err.message}`);
      } finally {
        if (btn) { btn.disabled = false; btn.textContent = 'Tạo tài khoản'; }
      }
    });

    document.getElementById('auth-forgot-req-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        const email = document.getElementById('auth-fg-email').value.trim();
        const res = await window.OmniAPI.post('/api/auth/forgot-password', { email });
        const hint = document.getElementById('auth-fg-hint');
        if (hint) {
          hint.textContent = res.message_vi;
          hint.classList.remove('hidden');
        }
        document.getElementById('auth-reset-form')?.classList.remove('hidden');
      } catch (err) {
        window.OmniUI?.toast?.(err.message, 'error');
      }
    });

    document.getElementById('auth-reset-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        const email = document.getElementById('auth-fg-email').value.trim();
        const code = document.getElementById('auth-fg-code').value.trim();
        const new_password = document.getElementById('auth-fg-newpass').value;
        const res = await window.OmniAPI.post('/api/auth/reset-password', { email, code, new_password });
        window.OmniUI?.toast?.(res.message_vi || 'Đổi mật khẩu thành công!', 'success');
        switchTab('login');
      } catch (err) {
        window.OmniUI?.toast?.(err.message, 'error');
      }
    });

    document.getElementById('auth-logout-btn')?.addEventListener('click', async () => {
      window.ZopaMediaController?.stopAll?.();
      await clearLocalUserVault();
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
      localStorage.removeItem(VAULT_OWNER_KEY);
      localStorage.removeItem(GUEST_KEY);
      getOrCreateGuestId();
      if (window.OmniState) {
        window.OmniState.globalCefr = '';
      }
      window.dispatchEvent(new CustomEvent('zopalish:user-changed', { detail: { uid: getActiveUserId(), authenticated: false } }));
      updateUserBadge();
      window.OmniRouter?.syncAdminNavVisibility?.();
      window.OmniUI?.updateTopbarProfile?.({ streak_days: 1, xp: 0, level: 1, total_minutes: 0 });
      refreshActiveUserUi(false);
      await window.OmniRouter?.go?.('dashboard');
      window.OmniUI?.toast?.('Đã đăng xuất tài khoản.', 'info');
      close();
    });

    window.OmniUI?.renderLucide?.();
  }

  async function handleOAuthReturn() {
    try {
      const sp = new URLSearchParams(window.location.search);
      const tok = sp.get('oauth_token');
      const prov = sp.get('oauth_provider') || 'OAuth';
      const errCode = sp.get('oauth_error');
      if (tok) {
        await clearLocalUserVault();
        localStorage.setItem(TOKEN_KEY, tok);
        window.history.replaceState({}, '', window.location.pathname + window.location.hash);
        const meRes = await fetch('/api/auth/me', { headers: { Authorization: `Bearer ${tok}` } });
        if (meRes.ok) {
          const meJson = await meRes.json();
          if (meJson.user) {
            localStorage.setItem(USER_KEY, JSON.stringify(meJson.user));
            localStorage.setItem(VAULT_OWNER_KEY, String(meJson.user.id || getActiveUserId()));
          }
        }
        updateUserBadge();
        window.OmniRouter?.syncAdminNavVisibility?.();
        await pullFromCloudOnly();
        refreshActiveUserUi(true);
        const label = prov === 'google' ? 'Google' : prov === 'facebook' ? 'Facebook' : prov;
        setTimeout(() => window.OmniUI?.toast?.(`Đăng nhập bằng ${label} thành công!`, 'success'), 350);
      } else if (errCode) {
        window.history.replaceState({}, '', window.location.pathname + window.location.hash);
        const errMap = {
          google_not_configured: 'Google OAuth chưa được cấu hình Client ID / Secret trên máy chủ.',
          facebook_not_configured: 'Facebook Login chưa được cấu hình App ID / Secret trên máy chủ.',
          google_invalid_state: 'Phiên đăng nhập Google đã hết hạn, vui lòng thử lại.',
          facebook_invalid_state: 'Phiên đăng nhập Facebook đã hết hạn, vui lòng thử lại.',
        };
        const msg = errMap[errCode] || `Đăng nhập mạng xã hội thất bại (${errCode}).`;
        setTimeout(() => window.OmniUI?.toast?.(msg, 'error'), 350);
      }
    } catch (_) {}
  }

  function initVault() {
    getOrCreateGuestId();
    openVaultDb();
    const activeUid = getActiveUserId();
    const owner = localStorage.getItem(VAULT_OWNER_KEY) || '';
    if (owner && owner !== activeUid) {
      clearLocalUserVault().then(() => pullFromCloudOnly());
    }
    updateUserBadge();
    handleOAuthReturn();
    pollCloudStatus();
    if (cloudStatusTimer) clearInterval(cloudStatusTimer);
    cloudStatusTimer = setInterval(pollCloudStatus, 30000);
    window.addEventListener('online', () => {
      pollCloudStatus();
      flushPendingQueue();
    });
    setTimeout(() => flushPendingQueue(), 2200);
  }

  window.OmniVault = {
    initVault,
    getAuthHeaders,
    getActiveUserId,
    scopedKey,
    getAuthUser,
    clearLocalUserVault,
    pullFromCloudOnly,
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
