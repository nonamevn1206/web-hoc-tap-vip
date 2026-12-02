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
    let commercialCfg = { google_client_id: '' };
    try {
      commercialCfg = await window.OmniAPI.get('/api/public/commercial-config');
    } catch (_) {}

    box.innerHTML = `
      <div class="space-y-5">
        <div class="flex items-center justify-between gap-3">
          <div class="flex items-center gap-2.5">
            <img src="/favicon.svg" alt="OmniEnglish" class="w-8 h-8 rounded-xl shrink-0" />
            <div>
              <h3 class="text-lg font-bold tracking-tight text-theme-primary">Tài khoản OmniEnglish</h3>
              <p class="text-xs text-theme-muted">Đồng bộ tiến độ học, thẻ nhớ &amp; kết quả thi trên mọi thiết bị.</p>
            </div>
          </div>
          <button id="auth-close-btn" class="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-theme-muted">
            <i data-lucide="x" class="w-5 h-5"></i>
          </button>
        </div>

        ${user ? `
          <div class="p-4 rounded-2xl border border-emerald-500/35 bg-emerald-500/[0.07] space-y-3">
            <div class="flex items-center justify-between gap-3">
              <div>
                <div class="text-sm font-bold text-theme-primary">${esc(user.display_name || user.username)}</div>
                <div class="text-xs text-theme-muted">${esc(user.email || user.username)} • Vai trò: <strong>${user.role === 'admin' ? 'Quản trị viên' : user.role === 'teacher' ? 'Giáo viên' : 'Học viên'}</strong></div>
              </div>
              <button id="auth-logout-btn" class="px-3.5 py-1.5 rounded-full bg-rose-500/15 text-rose-600 border border-rose-500/30 text-xs font-bold whitespace-nowrap">Đăng xuất</button>
            </div>
            <div class="flex flex-wrap gap-2">
              <button id="auth-sync-now-btn" class="px-3.5 py-1.5 rounded-full bg-carbon text-white text-xs font-semibold">Đồng bộ dữ liệu ngay</button>
              <button id="auth-pricing-jump" class="px-3.5 py-1.5 rounded-full surface-subtle text-xs font-semibold text-theme-primary">Xem gói thành viên</button>
              ${user.role === 'admin' ? `<button id="auth-admin-jump" class="px-3.5 py-1.5 rounded-full bg-rose-600 text-white text-xs font-semibold">Mở Bảng Quản Trị Admin</button>` : ''}
            </div>
          </div>
        ` : `
          <div class="grid grid-cols-3 gap-1.5 p-1 rounded-2xl bg-[var(--bg-subtle)] hairline-border">
            <button id="auth-tab-login" class="auth-sw-tab py-1.5 rounded-xl text-xs font-semibold bg-[var(--bg-elevated-solid)] text-theme-primary shadow-sm">Đăng nhập</button>
            <button id="auth-tab-register" class="auth-sw-tab py-1.5 rounded-xl text-xs font-semibold text-theme-muted">Đăng ký</button>
            <button id="auth-tab-forgot" class="auth-sw-tab py-1.5 rounded-xl text-xs font-semibold text-theme-muted">Quên mật khẩu</button>
          </div>

          <!-- Google Sign-In Block -->
          <div class="space-y-2">
            <div id="auth-gsi-container" class="${commercialCfg.google_client_id ? '' : 'hidden'} flex justify-center"></div>
            <button id="auth-google-btn" type="button" class="w-full py-2.5 px-4 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border hover:border-carbon flex items-center justify-center gap-2.5 text-xs font-semibold text-theme-primary transition ${commercialCfg.google_client_id ? 'hidden' : ''}">
              <svg class="w-4 h-4" viewBox="0 0 24 24"><path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.5h6.5c-.3 1.5-1.1 2.7-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.8z"/><path fill="#34A853" d="M12 24c3.2 0 6-1.1 8-2.9l-3.9-3c-1.1.7-2.5 1.2-4.1 1.2-3.2 0-5.9-2.1-6.9-5H1.1v3.1C3.1 21.3 7.2 24 12 24z"/><path fill="#FBBC05" d="M5.1 14.3c-.2-.7-.4-1.5-.4-2.3s.1-1.6.4-2.3V6.6H1.1C.4 8.2 0 10 0 12s.4 3.8 1.1 5.4l4-3.1z"/><path fill="#EA4335" d="M12 4.7c1.8 0 3.4.6 4.6 1.8l3.5-3.5C18 1.1 15.2 0 12 0 7.2 0 3.1 2.7 1.1 6.6l4 3.1c1-2.9 3.7-5 6.9-5z"/></svg>
              <span>Tiếp tục với Google</span>
            </button>
            <form id="auth-google-quick-form" class="hidden p-3 rounded-2xl surface-subtle space-y-2.5">
              <div class="text-[11px] font-semibold text-theme-primary">Xác nhận tài khoản Google của bạn</div>
              <input id="auth-g-email" type="email" required placeholder="Email Google (vd: tenban@gmail.com)" class="studio-input w-full px-3 py-2 text-xs" />
              <input id="auth-g-name" type="text" placeholder="Họ tên hiển thị (tuỳ chọn)" class="studio-input w-full px-3 py-2 text-xs" />
              <button type="submit" class="w-full py-2 rounded-xl bg-carbon text-white text-xs font-semibold">Đăng nhập bằng Google ngay</button>
            </form>
            <div class="flex items-center gap-2 text-[11px] text-theme-muted">
              <div class="flex-1 h-px bg-[var(--border-glass)]"></div>
              <span>hoặc dùng Email / Tên tài khoản</span>
              <div class="flex-1 h-px bg-[var(--border-glass)]"></div>
            </div>
          </div>

          <form id="auth-login-form" class="space-y-3">
            <input id="auth-login-user" type="text" required placeholder="Email hoặc tên đăng nhập" class="studio-input w-full px-3.5 py-2.5 text-sm" />
            <div class="relative">
              <input id="auth-login-pass" type="password" required placeholder="Mật khẩu" class="studio-input w-full px-3.5 py-2.5 pr-10 text-sm" />
              <button type="button" class="auth-eye-btn absolute right-3 top-1/2 -translate-y-1/2 text-theme-muted hover:text-theme-primary" data-target="auth-login-pass" aria-label="Hiện mật khẩu">
                <i data-lucide="eye" class="w-4 h-4"></i>
              </button>
            </div>
            <button type="submit" class="btn-primary-gradient w-full py-2.5 text-sm">Đăng nhập</button>
          </form>

          <form id="auth-reg-form" class="hidden space-y-3">
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <input id="auth-reg-user" type="text" required placeholder="Tên tài khoản (vd: minh_ielts)" class="studio-input px-3.5 py-2 text-sm" />
              <input id="auth-reg-name" type="text" placeholder="Họ và tên hiển thị" class="studio-input px-3.5 py-2 text-sm" />
            </div>
            <input id="auth-reg-email" type="email" required placeholder="Email (vd: tenban@gmail.com)" class="studio-input w-full px-3.5 py-2 text-sm" />
            <div class="relative">
              <input id="auth-reg-pass" type="password" required minlength="6" placeholder="Mật khẩu (tối thiểu 6 ký tự)" class="studio-input w-full px-3.5 py-2 pr-10 text-sm" />
              <button type="button" class="auth-eye-btn absolute right-3 top-1/2 -translate-y-1/2 text-theme-muted hover:text-theme-primary" data-target="auth-reg-pass" aria-label="Hiện mật khẩu">
                <i data-lucide="eye" class="w-4 h-4"></i>
              </button>
            </div>
            <div class="grid grid-cols-3 gap-2">
              <select id="auth-reg-role" class="studio-input px-2.5 py-2 text-xs">
                <option value="student" selected>Vai trò: Học viên</option>
                <option value="teacher">Vai trò: Giáo viên</option>
              </select>
              <select id="auth-reg-cefr" class="studio-input px-2.5 py-2 text-xs">
                <option value="A2">Trình độ: A2</option>
                <option value="B1" selected>Trình độ: B1</option>
                <option value="B2">Trình độ: B2</option>
                <option value="C1">Trình độ: C1+</option>
              </select>
              <select id="auth-reg-exam" class="studio-input px-2.5 py-2 text-xs">
                <option value="IELTS">IELTS</option>
                <option value="TOEIC">TOEIC</option>
                <option value="APTIS">Aptis</option>
                <option value="SCHOOL">THPTQG</option>
              </select>
            </div>
            <button type="submit" class="btn-primary-gradient w-full py-2.5 text-sm">Tạo tài khoản</button>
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

          <button id="auth-guest-btn" class="w-full py-2 rounded-xl surface-subtle text-xs font-semibold text-theme-secondary hover:text-theme-primary">
            Tiếp tục trải nghiệm ngay
          </button>
        `}
      </div>
    `;

    const close = () => {
      modal.classList.add('hidden');
      modal.classList.remove('flex');
    };
    const finishLoginSuccess = async (data, msg) => {
      if (data.token) localStorage.setItem(TOKEN_KEY, data.token);
      if (data.user) localStorage.setItem(USER_KEY, JSON.stringify(data.user));
      updateUserBadge();
      window.OmniRouter?.syncAdminNavVisibility?.();
      await syncWithCloud(true);
      window.OmniSFX?.play('success');
      window.OmniUI?.toast?.(msg, 'success');
      close();
    };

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
      const map = { login: 'auth-tab-login', register: 'auth-tab-register', forgot: 'auth-tab-forgot' };
      Object.entries(map).forEach(([k, id]) => {
        const b = document.getElementById(id);
        if (!b) return;
        b.className = k === tabName
          ? 'auth-sw-tab py-1.5 rounded-xl text-xs font-semibold bg-[var(--bg-elevated-solid)] text-theme-primary shadow-sm'
          : 'auth-sw-tab py-1.5 rounded-xl text-xs font-semibold text-theme-muted';
      });
      document.getElementById('auth-login-form')?.classList.toggle('hidden', tabName !== 'login');
      document.getElementById('auth-reg-form')?.classList.toggle('hidden', tabName !== 'register');
      document.getElementById('auth-forgot-pane')?.classList.toggle('hidden', tabName !== 'forgot');
    };
    document.getElementById('auth-tab-login')?.addEventListener('click', () => switchTab('login'));
    document.getElementById('auth-tab-register')?.addEventListener('click', () => switchTab('register'));
    document.getElementById('auth-tab-forgot')?.addEventListener('click', () => switchTab('forgot'));

    if (commercialCfg.google_client_id && window.google?.accounts?.id) {
      try {
        window.google.accounts.id.initialize({
          client_id: commercialCfg.google_client_id,
          callback: async (resp) => {
            try {
              const data = await window.OmniAPI.post('/api/auth/google', { credential: resp.credential });
              await finishLoginSuccess(data, 'Đăng nhập Google thành công!');
            } catch (err) {
              window.OmniUI?.toast?.(err.message, 'error');
            }
          },
        });
        const gsiBox = document.getElementById('auth-gsi-container');
        if (gsiBox) window.google.accounts.id.renderButton(gsiBox, { theme: 'outline', size: 'large', width: 320 });
      } catch (_) {}
    }

    document.getElementById('auth-google-btn')?.addEventListener('click', () => {
      document.getElementById('auth-google-quick-form')?.classList.toggle('hidden');
    });

    document.getElementById('auth-google-quick-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        const email = document.getElementById('auth-g-email').value.trim();
        const name = document.getElementById('auth-g-name').value.trim();
        const data = await window.OmniAPI.post('/api/auth/google', { email, name });
        await finishLoginSuccess(data, 'Đăng nhập với Google thành công!');
      } catch (err) {
        window.OmniUI?.toast?.(err.message, 'error');
      }
    });

    document.getElementById('auth-login-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        const username = document.getElementById('auth-login-user').value.trim();
        const password = document.getElementById('auth-login-pass').value;
        const data = await window.OmniAPI.post('/api/auth/login', { username, password });
        await finishLoginSuccess(data, 'Đăng nhập thành công!');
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
          role: document.getElementById('auth-reg-role').value,
          cefr_level: document.getElementById('auth-reg-cefr').value,
          target_exam: document.getElementById('auth-reg-exam').value,
        };
        const data = await window.OmniAPI.post('/api/auth/register', payload);
        await finishLoginSuccess(data, 'Đăng ký tài khoản thành công!');
      } catch (err) {
        window.OmniUI?.toast?.(`Lỗi đăng ký: ${err.message}`, 'error');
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

    document.getElementById('auth-logout-btn')?.addEventListener('click', () => {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
      updateUserBadge();
      window.OmniRouter?.syncAdminNavVisibility?.();
      window.OmniUI?.toast?.('Đã đăng xuất tài khoản.', 'info');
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
