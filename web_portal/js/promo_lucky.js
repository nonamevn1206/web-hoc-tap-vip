/* ==========================================================================
   Zopalish V20 — Holiday Promos, Personal 48h Lucky Box ("Túi Mù"),
   14-Day Global Trial Countdown, Tier Guard & Admin Promo Engine
   ========================================================================== */
(function () {
  'use strict';

  const { escapeHtml, toast, confetti, renderLucide } = window.OmniUI || {
    escapeHtml: (s) => String(s || ''),
    toast: () => {},
    confetti: () => {},
    renderLucide: () => {},
  };

  let countdownTimerId = null;

  function clearCountdowns() {
    if (countdownTimerId) {
      clearInterval(countdownTimerId);
      countdownTimerId = null;
    }
  }

  function formatCountdown(targetIso) {
    if (!targetIso) return '';
    const endMs = Date.parse(targetIso);
    if (!Number.isFinite(endMs)) return '';
    const diff = endMs - Date.now();
    if (diff <= 0) return 'Đã hết hạn';
    const d = Math.floor(diff / 86400000);
    const h = Math.floor((diff % 86400000) / 3600000);
    const m = Math.floor((diff % 3600000) / 60000);
    const s = Math.floor((diff % 60000) / 1000);
    const pad = (n) => String(n).padStart(2, '0');
    return d > 0 ? `${d} ngày ${pad(h)}:${pad(m)}:${pad(s)}` : `${pad(h)}:${pad(m)}:${pad(s)}`;
  }

  function startCountdownLoop(rootEl) {
    clearCountdowns();
    const tick = () => {
      if (!rootEl || !document.body.contains(rootEl)) {
        clearCountdowns();
        return;
      }
      rootEl.querySelectorAll('[data-countdown-iso]').forEach((el) => {
        const iso = el.getAttribute('data-countdown-iso') || '';
        el.textContent = formatCountdown(iso) || 'Đang mở';
      });
    };
    tick();
    countdownTimerId = setInterval(tick, 1000);
  }

  function applyPromoCodeToInput(code, autoNotify = true) {
    const clean = String(code || '').trim().toUpperCase();
    if (!clean) return;
    const inp = document.getElementById('pricing-promo-input');
    if (inp) {
      inp.value = clean;
      inp.focus();
    }
    try {
      navigator.clipboard?.writeText(clean);
    } catch (_) {}
    if (autoNotify) {
      toast(`Đã sao chép & điền mã ${clean} vào ô kích hoạt!`, 'success');
    }
  }

  function isTrialVoucher(v) {
    if (!v) return false;
    return v.type === 'trial' || v.kind === 'trial_days' || Number(v.trial_days || 0) > 0;
  }

  async function syncUserAfterTrialRedeem(res) {
    if (res && res.user) {
      try {
        localStorage.setItem('omni_auth_user', JSON.stringify(res.user));
      } catch (_) {}
      window.OmniRouter?.syncAdminNavVisibility?.();
    }
    await window.OmniVault?.pullFromCloudOnly?.();
  }

  async function handleRedeemOrApplyCode(codeRaw, onRefresh) {
    const code = String(codeRaw || '').trim().toUpperCase();
    if (!code) {
      toast('Vui lòng nhập mã ưu đãi hoặc mã dùng thử.', 'warning');
      return;
    }
    try {
      const res = await window.OmniAPI.post('/api/promos/redeem-trial', { code });
      if (res && (res.redeemed || res.ok || res.trial_activated)) {
        await syncUserAfterTrialRedeem(res);
        window.OmniSFX?.play?.('success');
        confetti?.();
        toast(res.message_vi || `Kích hoạt thành công ưu đãi ${code}!`, 'success');
        if (typeof onRefresh === 'function') await onRefresh();
        else await window.OmniModulesV12?.renderPricingView?.();
        return;
      }
      if (res && (res.is_discount || res.kind === 'percent' || res.type === 'discount')) {
        applyPromoCodeToInput(code, false);
        toast(res.message_vi || `Mã ${code} là mã giảm giá — chọn gói nâng cấp để áp dụng ngay!`, 'info');
        window.OmniModulesV12?.openCheckoutModal?.('promax', code);
        return;
      }
      toast(res?.message_vi || `Đã áp dụng mã ${code}.`, 'info');
    } catch (err) {
      const msg = String(err?.message || '');
      if (msg.toLowerCase().includes('giảm giá') || msg.toLowerCase().includes('discount')) {
        applyPromoCodeToInput(code, false);
        toast(msg, 'info');
        window.OmniModulesV12?.openCheckoutModal?.('promax', code);
      } else {
        toast(msg || 'Mã ưu đãi không hợp lệ hoặc đã hết hạn.', 'error');
      }
    }
  }

  function renderLuckyCardHtml(voucher) {
    if (!voucher || !voucher.code) {
      return `
        <div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 min-w-0">
          <div class="space-y-1.5 min-w-0">
            <div class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/15 text-amber-700 border border-amber-500/30 whitespace-nowrap">
              <span>🎁 TÚI MÙ ƯU ĐÃI ĐỘC QUYỀN</span>
            </div>
            <h3 class="text-base sm:text-lg font-bold text-theme-primary">Thử vận may — Săn Voucher 30%–75% hoặc 30 ngày ProMax!</h3>
            <p class="text-xs text-theme-muted">Mỗi tài khoản nhận 1 mã ngẫu nhiên độc quyền có hiệu lực trong 48 giờ. Tài khoản khác không thể dùng chung.</p>
          </div>
          <button id="lucky-spin-btn" type="button" class="btn-primary-gradient px-5 py-2.5 rounded-full text-xs sm:text-sm font-bold whitespace-nowrap shrink-0 shadow-md hover:scale-[1.02] transition-transform">
            Mở Túi Mù Ngay ✨
          </button>
        </div>
      `;
    }

    const trialVoucher = isTrialVoucher(voucher);
    const redeemed = Boolean(voucher.redeemed);
    return `
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4 min-w-0">
        <div class="space-y-2 min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <span class="px-2.5 py-0.5 rounded-full text-[11px] font-extrabold bg-indigo-600 text-white whitespace-nowrap">${escapeHtml(voucher.rarity || 'GIFT 🎁')}</span>
            <span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-500/15 text-emerald-700 border border-emerald-500/25 whitespace-nowrap">🔒 Độc quyền tài khoản</span>
            <span class="px-2.5 py-0.5 rounded-full text-[11px] font-mono bg-amber-500/15 text-amber-700 whitespace-nowrap">
              ⏳ <span data-countdown-iso="${escapeHtml(voucher.expires_at || '')}">48h</span>
            </span>
          </div>
          <div class="text-sm sm:text-base font-bold text-theme-primary">${escapeHtml(voucher.label_vi || 'Quà tặng may mắn của riêng bạn!')}</div>
          <div class="flex flex-wrap items-center gap-2">
            <code class="px-3 py-1 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border font-mono text-xs sm:text-sm font-extrabold text-indigo-600 select-all">${escapeHtml(voucher.code)}</code>
            <button type="button" id="lucky-copy-btn" data-code="${escapeHtml(voucher.code)}" class="px-3 py-1.5 rounded-full surface-subtle text-xs font-semibold text-theme-primary hover:border-carbon transition whitespace-nowrap">
              Sao chép mã
            </button>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2 shrink-0">
          ${trialVoucher
            ? (redeemed
              ? `<span class="px-4 py-2 rounded-full bg-emerald-500/15 text-emerald-700 text-xs font-bold whitespace-nowrap">✓ Đã kích hoạt</span>`
              : `<button type="button" id="lucky-redeem-trial-btn" data-code="${escapeHtml(voucher.code)}" class="btn-primary-gradient px-4 py-2.5 rounded-full text-xs font-bold whitespace-nowrap">Kích hoạt dùng thử</button>`)
            : `<button type="button" id="lucky-apply-discount-btn" data-code="${escapeHtml(voucher.code)}" class="btn-primary-gradient px-4 py-2.5 rounded-full text-xs font-bold whitespace-nowrap">Dùng mã giảm ${Number(voucher.discount_pct || 0)}%</button>`
          }
        </div>
      </div>
    `;
  }

  async function renderPricingPromoWidgets(container) {
    if (!window.MONETIZATION_ENABLED) return;
    if (!container) return;
    let data = {};
    try {
      data = await window.OmniAPI.get('/api/promos/active');
    } catch (_) {
      data = {};
    }

    const gt = data.global_trial || {
      enabled: Boolean(data.global_trial_active ?? data.free_trial_promax_enabled),
      ends_at: data.global_trial_ends_at || data.free_trial_ends_at || '',
      days: data.global_trial_days || 14,
    };
    const holidayPromos = data.holiday_promos || data.holidays || [];
    const customPromos = (data.admin_promos || data.custom_promos || []).filter((p) => p && p.code);
    const allPromos = [...holidayPromos, ...customPromos];
    let personalVoucher = data.personal_voucher || data.lucky_voucher || null;
    const effMeta = data.effective_plan_meta || {};

    container.innerHTML = `
      <div class="space-y-4 min-w-0">
        ${gt.enabled ? `
          <div class="luxury-card p-4 sm:p-5 border border-emerald-500/35 bg-gradient-to-r from-emerald-500/12 via-indigo-500/10 to-cyan-500/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3 min-w-0">
            <div class="space-y-1 min-w-0">
              <div class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-600 text-white whitespace-nowrap">
                <span>⚡ TRẢI NGHIỆM PROMAX MIỄN PHÍ ${Number(gt.days || 14)} NGÀY</span>
              </div>
              <div class="text-sm sm:text-base font-bold text-theme-primary">
                Toàn bộ tính năng AI Red-Pen, Phòng thi IELTS/TOEIC &amp; Lumix Voice đang mở khóa cho bạn!
              </div>
              ${effMeta.effective_plan ? `<div class="text-xs text-theme-secondary">Gói hiệu lực hiện tại: <strong class="uppercase text-emerald-700">${escapeHtml(effMeta.effective_plan)}</strong></div>` : ''}
            </div>
            ${gt.ends_at ? `
              <div class="px-3.5 py-2 rounded-2xl bg-[var(--bg-elevated-solid)]/90 hairline-border text-center shrink-0">
                <div class="text-[10px] uppercase tracking-wider text-theme-muted font-mono">Đếm ngược kết thúc</div>
                <div class="text-sm font-extrabold font-mono text-indigo-600" data-countdown-iso="${escapeHtml(gt.ends_at)}">--:--:--</div>
              </div>
            ` : ''}
          </div>
        ` : ''}

        <!-- Lucky Box ("Túi Mù Ưu Đãi Độc Quyền") -->
        <div id="lucky-box-card" class="luxury-card p-4 sm:p-5 border border-indigo-500/30 bg-gradient-to-br from-indigo-500/[0.07] via-transparent to-amber-500/[0.06] min-w-0">
          ${renderLuckyCardHtml(personalVoucher)}
        </div>

        <!-- Active Holiday & Special Promos -->
        ${allPromos.length ? `
          <div class="space-y-2.5 min-w-0">
            <div class="flex items-center justify-between gap-2">
              <h2 class="text-sm font-bold text-theme-primary flex items-center gap-1.5">
                <span>🎉</span>
                <span>Ưu Đãi Lễ Hội &amp; Sự Kiện Đang Diễn Ra (${allPromos.length})</span>
              </h2>
              <span class="text-[11px] text-theme-muted">Chạm vào thẻ để điền mã</span>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 min-w-0">
              ${allPromos.map((p) => {
                const isTrial = isTrialVoucher(p);
                return `
                  <div class="holiday-promo-card luxury-card p-3.5 sm:p-4 space-y-2.5 cursor-pointer hover:border-indigo-500/50 transition min-w-0" data-promo-code="${escapeHtml(p.code)}">
                    <div class="flex items-center justify-between gap-2 min-w-0">
                      <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-indigo-500/12 text-indigo-700 truncate">${escapeHtml(p.badge || '🎁 ƯU ĐÃI')}</span>
                      <span class="px-2 py-0.5 rounded-full text-[10px] font-extrabold ${isTrial ? 'bg-emerald-500/15 text-emerald-700' : 'bg-rose-500/15 text-rose-600'} whitespace-nowrap shrink-0">
                        ${isTrial ? `+${Number(p.trial_days || 14)} ngày ${String(p.trial_plan || 'pro').toUpperCase()}` : `-${Number(p.discount_pct || 0)}%`}
                      </span>
                    </div>
                    <div class="text-xs font-semibold text-theme-primary line-clamp-2">${escapeHtml(p.title || p.label_vi || p.code)}</div>
                    <div class="flex items-center justify-between gap-2 pt-1">
                      <code class="px-2.5 py-1 rounded-lg surface-subtle font-mono text-xs font-bold text-indigo-600">${escapeHtml(p.code)}</code>
                      ${isTrial
                        ? `<button type="button" class="promo-quick-redeem-btn px-3 py-1 rounded-full bg-emerald-600 text-white text-[11px] font-bold hover:bg-emerald-700 whitespace-nowrap" data-code="${escapeHtml(p.code)}">Kích hoạt</button>`
                        : `<button type="button" class="promo-quick-fill-btn px-3 py-1 rounded-full surface-subtle text-[11px] font-bold text-theme-primary hover:border-carbon whitespace-nowrap" data-code="${escapeHtml(p.code)}">Dùng mã</button>`
                      }
                    </div>
                  </div>
                `;
              }).join('')}
            </div>
          </div>
        ` : ''}

        <!-- Direct Promo / Trial Activation Input Bar -->
        <div class="luxury-card p-4 flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5 min-w-0">
          <div class="flex items-center gap-2 shrink-0">
            <span class="text-base">🎟️</span>
            <span class="text-xs font-bold text-theme-primary whitespace-nowrap">Nhập mã ưu đãi / Dùng thử:</span>
          </div>
          <div class="flex flex-1 items-center gap-2 min-w-0">
            <input id="pricing-promo-input" type="text" placeholder="VD: NOELPRO20 hoặc mã Túi Mù..." class="studio-input flex-1 min-w-0 px-3.5 py-2 text-xs font-mono uppercase" />
            <button id="pricing-promo-apply-btn" type="button" class="px-4 py-2 rounded-full bg-carbon text-white text-xs font-bold hover:opacity-90 transition whitespace-nowrap shrink-0">
              Kích hoạt
            </button>
          </div>
        </div>
      </div>
    `;

    const bindLuckyActions = () => {
      document.getElementById('lucky-spin-btn')?.addEventListener('click', async (e) => {
        const btn = e.currentTarget;
        btn.disabled = true;
        btn.textContent = 'Đang mở Túi Mù...';
        try {
          const spinRes = await window.OmniAPI.post('/api/promos/spin-lucky', {});
          personalVoucher = spinRes.voucher || spinRes.personal_voucher || spinRes;
          const card = document.getElementById('lucky-box-card');
          if (card) {
            card.innerHTML = renderLuckyCardHtml(personalVoucher);
            bindLuckyActions();
            startCountdownLoop(container);
          }
          window.OmniSFX?.play?.('success');
          confetti?.();
          toast('Chúc mừng! Bạn vừa mở được mã ưu đãi độc quyền!', 'success');
        } catch (err) {
          toast(err.message || 'Không thể mở Túi Mù lúc này.', 'error');
          btn.disabled = false;
          btn.textContent = 'Mở Túi Mù Ngay ✨';
        }
      });

      document.getElementById('lucky-copy-btn')?.addEventListener('click', (e) => {
        applyPromoCodeToInput(e.currentTarget.dataset.code, true);
      });

      document.getElementById('lucky-redeem-trial-btn')?.addEventListener('click', async (e) => {
        const code = e.currentTarget.dataset.code;
        await handleRedeemOrApplyCode(code, () => window.OmniModulesV12?.renderPricingView?.());
      });

      document.getElementById('lucky-apply-discount-btn')?.addEventListener('click', (e) => {
        const code = e.currentTarget.dataset.code;
        applyPromoCodeToInput(code, false);
        window.OmniModulesV12?.openCheckoutModal?.('promax', code);
      });
    };

    bindLuckyActions();

    container.querySelectorAll('.holiday-promo-card').forEach((card) => {
      card.addEventListener('click', (ev) => {
        if (ev.target.closest('button')) return;
        applyPromoCodeToInput(card.dataset.promoCode, true);
      });
    });

    container.querySelectorAll('.promo-quick-fill-btn').forEach((btn) => {
      btn.addEventListener('click', () => applyPromoCodeToInput(btn.dataset.code, true));
    });

    container.querySelectorAll('.promo-quick-redeem-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        await handleRedeemOrApplyCode(btn.dataset.code, () => window.OmniModulesV12?.renderPricingView?.());
      });
    });

    document.getElementById('pricing-promo-apply-btn')?.addEventListener('click', async () => {
      const code = document.getElementById('pricing-promo-input')?.value?.trim() || '';
      await handleRedeemOrApplyCode(code, () => window.OmniModulesV12?.renderPricingView?.());
    });

    startCountdownLoop(container);
    renderLucide?.();
  }

  async function renderAdminPromoControl(container, opts = {}) {
    if (!window.MONETIZATION_ENABLED) return;
    if (!container) return;
    let activeData = {};
    try {
      activeData = await window.OmniAPI.get('/api/promos/active');
    } catch (_) {
      activeData = {};
    }

    const gt = activeData.global_trial || {
      enabled: Boolean(activeData.global_trial_active ?? activeData.free_trial_promax_enabled),
      ends_at: activeData.global_trial_ends_at || activeData.free_trial_ends_at || '',
      days: activeData.global_trial_days || 14,
    };
    const customPromos = activeData.admin_promos || activeData.custom_promos || [];
    const users = Array.isArray(opts.users) ? opts.users : [];

    container.innerHTML = `
      <div class="luxury-card p-5 sm:p-6 border border-indigo-500/30 bg-indigo-500/[0.03] space-y-5 min-w-0">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 class="text-base font-bold text-theme-primary">🎯 Điều Khiển Khuyến Mãi, Dùng Thử 14 Ngày &amp; Cấp Gói</h2>
            <p class="text-xs text-theme-muted mt-0.5">Hẹn lịch mở khóa ProMax toàn sàn, tạo mã giảm giá/dùng thử và tặng ngày trải nghiệm cho từng học viên.</p>
          </div>
          ${gt.enabled && gt.ends_at ? `<span class="px-3 py-1 rounded-full text-xs font-mono font-bold bg-emerald-500/15 text-emerald-700 whitespace-nowrap">Còn <span data-countdown-iso="${escapeHtml(gt.ends_at)}">--</span></span>` : ''}
        </div>

        <!-- 1. Global Trial Scheduler -->
        <div class="p-4 rounded-2xl surface-subtle space-y-3 min-w-0">
          <div class="text-xs font-bold uppercase tracking-wider text-indigo-600">1. Lịch Dùng Thử ProMax Toàn Hệ Thống</div>
          <div class="flex flex-wrap items-center gap-3">
            <label class="inline-flex items-center gap-2 text-xs font-semibold text-theme-primary cursor-pointer">
              <input id="adm-pe-global-enabled" type="checkbox" class="w-4 h-4 accent-indigo-600" ${gt.enabled ? 'checked' : ''} />
              <span>Bật dùng thử ProMax toàn cầu</span>
            </label>
            <div class="flex items-center gap-1.5">
              <span class="text-xs text-theme-muted">Số ngày:</span>
              <input id="adm-pe-global-days" type="number" min="1" max="365" value="${Number(gt.days || 14)}" class="studio-input w-20 px-2.5 py-1.5 text-xs font-mono" />
            </div>
            <button id="adm-pe-global-apply" type="button" class="px-3.5 py-1.5 rounded-full bg-carbon text-white text-xs font-bold hover:opacity-90 whitespace-nowrap">Áp dụng</button>
            <button id="adm-pe-global-14d" type="button" class="px-3.5 py-1.5 rounded-full bg-emerald-600 text-white text-xs font-bold hover:bg-emerald-700 whitespace-nowrap">🚀 Bắt đầu 14 ngày ngay</button>
          </div>
        </div>

        <!-- 2. Custom Promo Creator & List -->
        <div class="p-4 rounded-2xl surface-subtle space-y-3 min-w-0">
          <div class="text-xs font-bold uppercase tracking-wider text-indigo-600">2. Tạo &amp; Quản Lý Mã Ưu Đãi Riêng</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5">
            <input id="adm-pe-code" type="text" placeholder="MÃ (VD: VIP50)" class="studio-input px-3 py-1.5 text-xs font-mono uppercase" />
            <select id="adm-pe-kind" class="studio-input px-2.5 py-1.5 text-xs">
              <option value="percent">Giảm giá (%)</option>
              <option value="trial_days">Tặng ngày dùng thử</option>
            </select>
            <input id="adm-pe-pct" type="number" min="1" max="100" value="50" placeholder="% giảm" class="studio-input px-3 py-1.5 text-xs font-mono" />
            <input id="adm-pe-tdays" type="number" min="1" max="365" value="14" placeholder="Số ngày thử" class="studio-input px-3 py-1.5 text-xs font-mono hidden" />
            <select id="adm-pe-tplan" class="studio-input px-2.5 py-1.5 text-xs hidden">
              <option value="pro">Gói Pro</option>
              <option value="promax">Gói ProMax</option>
            </select>
            <button id="adm-pe-add-promo" type="button" class="btn-primary-gradient px-3.5 py-1.5 rounded-full text-xs font-bold whitespace-nowrap">+ Tạo mã</button>
          </div>

          ${customPromos.length ? `
            <div class="space-y-2 pt-1">
              ${customPromos.map((cp) => {
                const isTrial = isTrialVoucher(cp);
                return `
                  <div class="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-[var(--bg-elevated-solid)] hairline-border text-xs">
                    <div class="flex flex-wrap items-center gap-2 min-w-0">
                      <code class="font-mono font-bold text-indigo-600">${escapeHtml(cp.code)}</code>
                      <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${isTrial ? 'bg-emerald-500/15 text-emerald-700' : 'bg-blue-500/15 text-blue-700'}">
                        ${isTrial ? `Dùng thử ${Number(cp.trial_days || 0)}d (${escapeHtml(cp.trial_plan || 'pro')})` : `Giảm ${Number(cp.discount_pct || 0)}%`}
                      </span>
                    </div>
                    <button type="button" class="adm-pe-del-promo px-2.5 py-1 rounded-full bg-rose-500/15 text-rose-600 hover:bg-rose-600 hover:text-white text-[11px] font-bold transition" data-code="${escapeHtml(cp.code)}">Xóa</button>
                  </div>
                `;
              }).join('')}
            </div>
          ` : `<div class="text-xs text-theme-muted">Chưa có mã tùy chỉnh nào (mã Ngày Lễ &amp; Túi Mù vẫn tự động hoạt động).</div>`}
        </div>

        <!-- 3. Grant Trial to Specific User -->
        <div class="p-4 rounded-2xl surface-subtle space-y-3 min-w-0">
          <div class="text-xs font-bold uppercase tracking-wider text-indigo-600">3. Tặng Gói Dùng Thử Cho Học Viên Cụ Thể</div>
          <div class="grid grid-cols-1 sm:grid-cols-4 gap-2.5">
            ${users.length ? `
              <select id="adm-pe-grant-uid" class="studio-input px-2.5 py-1.5 text-xs sm:col-span-2">
                ${users.map((u) => `<option value="${escapeHtml(u.id)}">${escapeHtml(u.display_name || u.username)} (${escapeHtml(u.email || u.id)})</option>`).join('')}
              </select>
            ` : `
              <input id="adm-pe-grant-uid" type="text" placeholder="User ID (vd: u_...)" class="studio-input px-3 py-1.5 text-xs font-mono sm:col-span-2" />
            `}
            <select id="adm-pe-grant-plan" class="studio-input px-2.5 py-1.5 text-xs">
              <option value="pro">Pro</option>
              <option value="promax" selected>ProMax</option>
            </select>
            <div class="flex items-center gap-2">
              <input id="adm-pe-grant-days" type="number" min="1" max="365" value="14" class="studio-input w-20 px-2.5 py-1.5 text-xs font-mono" />
              <button id="adm-pe-grant-btn" type="button" class="flex-1 px-3 py-1.5 rounded-full bg-indigo-600 text-white text-xs font-bold hover:bg-indigo-700 whitespace-nowrap">Cấp thử</button>
            </div>
          </div>
        </div>
      </div>
    `;

    const kindSel = document.getElementById('adm-pe-kind');
    const pctInp = document.getElementById('adm-pe-pct');
    const tDaysInp = document.getElementById('adm-pe-tdays');
    const tPlanSel = document.getElementById('adm-pe-tplan');
    const syncKindFields = () => {
      const isTrial = kindSel?.value === 'trial_days';
      pctInp?.classList.toggle('hidden', isTrial);
      tDaysInp?.classList.toggle('hidden', !isTrial);
      tPlanSel?.classList.toggle('hidden', !isTrial);
    };
    kindSel?.addEventListener('change', syncKindFields);
    syncKindFields();

    document.getElementById('adm-pe-global-apply')?.addEventListener('click', async () => {
      const enabled = Boolean(document.getElementById('adm-pe-global-enabled')?.checked);
      const days = Math.max(1, Number(document.getElementById('adm-pe-global-days')?.value || 14));
      try {
        await window.OmniAPI.post('/api/admin/promo-engine', { action: 'set_global_trial', enabled, days });
        toast(enabled ? `Đã bật dùng thử ProMax ${days} ngày toàn hệ thống!` : 'Đã tắt dùng thử toàn hệ thống.', 'success');
        await renderAdminPromoControl(container, opts);
      } catch (err) { toast(err.message, 'error'); }
    });

    document.getElementById('adm-pe-global-14d')?.addEventListener('click', async () => {
      try {
        await window.OmniAPI.post('/api/admin/promo-engine', { action: 'set_global_trial', enabled: true, days: 14 });
        toast('Đã kích hoạt dùng thử 14 ngày ProMax toàn hệ thống!', 'success');
        await renderAdminPromoControl(container, opts);
      } catch (err) { toast(err.message, 'error'); }
    });

    document.getElementById('adm-pe-add-promo')?.addEventListener('click', async () => {
      const code = (document.getElementById('adm-pe-code')?.value || '').trim().toUpperCase();
      const kind = kindSel?.value || 'percent';
      const discount_pct = Number(pctInp?.value || 0);
      const trial_days = Number(tDaysInp?.value || 14);
      const trial_plan = tPlanSel?.value || 'pro';
      if (!code) { toast('Vui lòng nhập mã ưu đãi.', 'warning'); return; }
      try {
        await window.OmniAPI.post('/api/admin/promo-engine', {
          action: 'add_custom_promo',
          code,
          kind,
          type: kind === 'trial_days' ? 'trial' : 'discount',
          discount_pct: kind === 'trial_days' ? 100 : discount_pct,
          trial_days: kind === 'trial_days' ? trial_days : 0,
          trial_plan: kind === 'trial_days' ? trial_plan : '',
        });
        toast(`Đã tạo mã ưu đãi ${code}!`, 'success');
        await renderAdminPromoControl(container, opts);
      } catch (err) { toast(err.message, 'error'); }
    });

    container.querySelectorAll('.adm-pe-del-promo').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const code = btn.dataset.code;
        if (!code) return;
        try {
          await window.OmniAPI.post('/api/admin/promo-engine', { action: 'delete_custom_promo', code });
          toast(`Đã xóa mã ${code}.`, 'info');
          await renderAdminPromoControl(container, opts);
        } catch (err) { toast(err.message, 'error'); }
      });
    });

    document.getElementById('adm-pe-grant-btn')?.addEventListener('click', async () => {
      const user_id = (document.getElementById('adm-pe-grant-uid')?.value || '').trim();
      const plan = document.getElementById('adm-pe-grant-plan')?.value || 'promax';
      const days = Math.max(1, Number(document.getElementById('adm-pe-grant-days')?.value || 14));
      if (!user_id) { toast('Vui lòng chọn tài khoản.', 'warning'); return; }
      try {
        await window.OmniAPI.post('/api/admin/promo-engine', { action: 'grant_user_trial', user_id, plan, days });
        toast(`Đã cấp ${days} ngày gói ${plan.toUpperCase()} cho tài khoản!`, 'success');
        await window.OmniModulesV12?.renderAdminView?.();
      } catch (err) { toast(err.message, 'error'); }
    });

    startCountdownLoop(container);
    renderLucide?.();
  }

  window.ZopalishRequireTier = async function ZopalishRequireTier(feature) {
    try {
      const res = await window.OmniAPI.get(`/api/access/check?feature=${encodeURIComponent(feature || '')}`);
      if (res && res.allowed === false) {
        toast(res.reason_vi || res.message_vi || 'Tính năng này yêu cầu nâng cấp gói thành viên.', 'warning');
        return false;
      }
      return true;
    } catch (_) {
      return true;
    }
  };

  window.ZopalishPromo = {
    renderPricingPromoWidgets,
    renderAdminPromoControl,
    applyPromoCodeToInput,
  };
})();
