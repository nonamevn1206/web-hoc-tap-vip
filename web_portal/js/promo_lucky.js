(function () {
function fmtDateVi(iso) {
if (!iso) return 'Không giới hạn';
const d = new Date(iso);
if (isNaN(d.getTime())) return iso.slice(0, 16);
return d.toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric' });
}
async function mountCustomerPromoWidget() {
const pricingHost = document.getElementById('ws-pricing') || document.querySelector('[data-view="pricing"]');
if (!pricingHost) return;
let bar = document.getElementById('zopa-smart-promo-hub');
if (!bar) {
bar = document.createElement('div');
bar.id = 'zopa-smart-promo-hub';
bar.className = 'mb-6 space-y-4';
pricingHost.prepend(bar);
}
try {
const data = await window.OmniAPI.get('/api/promos/active');
window.ZOPA_ACCESS = data;
const gt = data.global_trial || {};
const holidays = data.holiday_promos || [];
const pubAdmin = data.public_admin_promos || [];
const pv = data.personal_voucher;
const allEvents = [...holidays, ...pubAdmin];
bar.innerHTML = ${gt.active ?


🎁 Sự kiện mở cửa dùng thử
Đang mở khóa miễn phí 100% đặc quyền Zopalish ProMax cho toàn bộ thành viên!
Tự động kết thúc & chuyển về giới hạn gói tiêu chuẩn lúc: ${fmtDateVi(gt.ends_at)}
:

🔒 Gói hiện tại của bạn: ${data.user_access?.effective_plan || 'FREE'} ${data.user_access?.plan_expires_at ? (Hạn đến: ${fmtDateVi(data.user_access.plan_expires_at)}) : ''}

`}
🎲 TÚI MÙ NHÂN PHẨM CÁ NHÂN
Mỗi tài khoản 1 mã độc quyền

${pv ? `

${pv.rarity || 'LUCKY'}
${pv.label_vi}
${pv.type === 'trial' ? <button data-redeem-trial="${pv.code}" class="px-3 py-1 rounded-lg bg-emerald-600 text-white text-xs font-bold hover:opacity-90">Kích hoạt ${pv.trial_days} ngày ngay →</button> : <button onclick="navigator.clipboard.writeText('${pv.code}'); alert('Đã sao chép mã ${pv.code}! Hãy bấm Chọn Gói bên dưới và dán mã vào ô thanh toán.');" class="px-3 py-1 rounded-lg bg-indigo-600 text-white text-xs font-bold">Sao chép mã giảm ${pv.discount_pct}%</button>}

⏳ Hết hạn sau 48h: ${fmtDateVi(pv.expires_at)} (Tài khoản khác không thể dùng mã này)

:
Thử vận may dành riêng cho tài khoản của bạn! Cơ hội nổ hũ Sale 50% – 75%, tặng 20 ngày Pro hoặc độc đắc 1 tháng Full ProMax miễn phí!
🎁 Bốc Mã May Mắn Của Riêng Tôi
`}
🎉 SỰ KIỆN & LỄ HỘI TỰ ĐỘNG
Nhập mã trải nghiệm hoặc săn sale


${allEvents.length ? allEvents.map(ev => `


${ev.badge || 'ƯU ĐÃI'}:
 ${ev.title}
Hạn: ${fmtDateVi(ev.expires_at)}

${ev.type === 'trial' ? <button data-redeem-trial="${ev.code}" class="px-2.5 py-1 rounded bg-emerald-600 text-white font-bold text-[11px]">Nhận ngay</button> : <button onclick="navigator.clipboard.writeText('${ev.code}');" class="px-2 py-1 rounded border text-[11px] font-semibold">Copy</button>}


).join('') : Các dịp lễ lớn (12/12, Giáng Sinh, Tết, 30/4, 2/9, 20/11...) hệ thống sẽ tự động tung mã giảm 50%–75% tại đây!} </div> <div class="flex gap-2 pt-1"> <input id="direct-trial-code-inp" type="text" placeholder="Nhập mã tặng ngày dùng thử (VD: NOELPRO20)..." class="studio-input flex-1 px-3 py-1.5 text-xs uppercase" /> <button id="btn-redeem-direct-trial" class="px-3.5 py-1.5 rounded-xl bg-emerald-600 text-white text-xs font-bold shrink-0">Kích hoạt</button> </div> </div> </div> ;
document.getElementById('btn-spin-lucky-voucher')?.addEventListener('click', async () => {
try {
await window.OmniAPI.post('/api/promos/spin-lucky', {});
await mountCustomerPromoWidget();
} catch (err) {
alert(err?.message || 'Vui lòng đăng nhập tài khoản trước khi quay mã may mắn!');
}
});
const redeemFn = async (code) => {
if (!code) return;
try {
const r = await window.OmniAPI.post('/api/promos/redeem-trial', { code });
alert(r.message_vi || 'Kích hoạt thành công!');
location.reload();
} catch (err) {
alert(err?.message || 'Không thể kích hoạt mã này!');
}
};
bar.querySelectorAll('[data-redeem-trial]').forEach(b => b.addEventListener('click', () => redeemFn(b.dataset.redeemTrial)));
document.getElementById('btn-redeem-direct-trial')?.addEventListener('click', () => {
redeemFn(document.getElementById('direct-trial-code-inp')?.value?.trim());
});
} catch (e) {
console.warn('Promo widget load skipped:', e);
}
}
async function mountAdminPromoManager() {
const adminHost = document.getElementById('ws-admin');
if (!adminHost || adminHost.offsetParent === null) return;
if (document.getElementById('zopa-admin-promo-scheduler')) return;
try {
const ov = await window.OmniAPI.get('/api/admin/overview');
const cfg = ov.commercial_config || {};
const promos = cfg.admin_promos_v2 || [];
const users = ov.users || [];
const panel = document.createElement('div');
panel.id = 'zopa-admin-promo-scheduler';
panel.className = 'luxury-card p-6 mt-6 space-y-5 border-2 border-indigo-500/25';
panel.innerHTML = `


⏱️ Quản Lý Hẹn Giờ Khuyến Mãi, Mã Giảm Giá & Dùng Thử User
Hẹn giờ tự động kết thúc 2 tuần dùng thử ProMax chung, tạo mã giảm % / tặng ngày trải nghiệm và cấp thử gói có thời hạn cho từng User.
1. Hẹn giờ Đợt Mở Khóa ProMax Toàn Bộ User (Mặc định 14 ngày)
Bật mở khóa ProMax toàn sàn
Đặt đúng 14 ngày từ hôm nay
Lưu hẹn giờ toàn sàn
Khi hết giờ (hoặc bỏ tích ô trên), toàn bộ tài khoản Free sẽ lập tức bị khóa các tính năng Pro / ProMax.
2. Tạo Mã Giảm Giá (50%, 75%...) Hoặc Mã Trải Nghiệm (Pro 20 ngày, ProMax 30 ngày)



Giảm % tiền
Tặng ngày dùng thử



Áp cho gói Pro
Áp cho gói ProMax


+ Tạo / Cập nhật mã


${promos.map(p => `

—
${p.type === 'trial' ? Tặng ${p.trial_days} ngày ${p.trial_plan.toUpperCase()} : Giảm ${p.discount_pct}%}
 • Hết hạn: ${fmtDateVi(p.expires_at)} • Đã dùng: ${p.used_count || 0}

Xóa mã

`).join('') || 'Chưa có mã hẹn giờ thủ công nào (Mã tự động Lễ Tết vẫn đang tự chạy ngầm!).'}

3. Cấp Thử Gói Có Hẹn Giờ Tự Thu Hồi Cho Từng Học Viên


${users.map(u => <option value="${u.id}">${u.email || u.username} (${u.plan || 'free'})</option>).join('')}


Mở ProMax
Mở Pro
Hạ về Free ngay


ngày (0 = vĩnh viễn)
Áp dụng cho User này


`;
adminHost.appendChild(panel);
document.getElementById('adm-gt-14d')?.addEventListener('click', () => {
const d = new Date(Date.now() + 14 * 86400000);
const pad = n => String(n).padStart(2, '0');
document.getElementById('adm-gt-end').value = ${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T23:59;
});
document.getElementById('adm-gt-save')?.addEventListener('click', async () => {
const enabled = document.getElementById('adm-gt-enabled').checked;
const rawEnd = document.getElementById('adm-gt-end').value;
await window.OmniAPI.post('/api/admin/promo-engine', { action: 'set_global_trial', enabled, ends_at: rawEnd ? ${rawEnd}:00+07:00 : '' });
alert('✅ Đã lưu hẹn giờ đợt dùng thử toàn sàn!');
panel.remove(); mountAdminPromoManager();
});
document.getElementById('adm-pm-add')?.addEventListener('click', async () => {
const code = document.getElementById('adm-pm-code').value.trim();
const type = document.getElementById('adm-pm-type').value;
const val = Number(document.getElementById('adm-pm-val').value || 50);
const plan = document.getElementById('adm-pm-plan').value;
const rawExp = document.getElementById('adm-pm-exp').value;
if (!code) return alert('Hãy nhập tên mã!');
await window.OmniAPI.post('/api/admin/promo-engine', {
action: 'upsert_promo',
code, type,
discount_pct: type === 'discount' ? val : 100,
trial_plan: plan,
trial_days: type === 'trial' ? val : 0,
expires_at: rawExp ? ${rawExp}:00+07:00 : '',
title: type === 'trial' ? Tặng ${val} ngày gói ${plan.toUpperCase()} : Giảm ${val}% nâng cấp tài khoản,
public: true
});
panel.remove(); mountAdminPromoManager();
});
panel.querySelectorAll('[data-del-promo]').forEach(b => b.addEventListener('click', async () => {
await window.OmniAPI.post('/api/admin/promo-engine', { action: 'delete_promo', code: b.dataset.delPromo });
panel.remove(); mountAdminPromoManager();
}));
document.getElementById('adm-u-grant')?.addEventListener('click', async () => {
const user_id = document.getElementById('adm-u-id').value;
const plan = document.getElementById('adm-u-plan').value;
const days = Number(document.getElementById('adm-u-days').value || 0);
await window.OmniAPI.post('/api/admin/promo-engine', { action: 'grant_user_trial', user_id, plan, days });
alert(✅ Đã cập nhật gói ${plan.toUpperCase()} (${days ? days + ' ngày' : 'vĩnh viễn'}) cho học viên!);
});
} catch (e) {}
}
// Guard khóa tính năng cao cấp khi hết hạn dùng thử và gói là Free
window.ZopalishRequireTier = async function (featureKey) {
try {
const res = await window.OmniAPI.get(/api/access/check?feature=${encodeURIComponent(featureKey)});
if (!res.allowed) {
alert(🔒 ${res.message_vi});
document.querySelector('[data-route="pricing"], [href="#pricing"]')?.click();
return false;
}
return true;
} catch (_) {
return true;
}
};
setInterval(() => {
mountCustomerPromoWidget();
mountAdminPromoManager();
}, 1800);
document.addEventListener('DOMContentLoaded', () => setTimeout(mountCustomerPromoWidget, 600));
})();