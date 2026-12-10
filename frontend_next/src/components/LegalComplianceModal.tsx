import React, { useEffect, useState } from 'react';
import { Baby, BookOpen, Copyright, Scale, ShieldCheck, X } from 'lucide-react';

export type LegalTabId = 'privacy' | 'terms' | 'children' | 'copyright';

interface LegalComplianceModalProps {
  open: boolean;
  initialTab?: LegalTabId;
  onClose: () => void;
}

const TABS: Array<{ id: LegalTabId; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: 'privacy', label: 'Bảo mật & Dữ liệu', icon: ShieldCheck },
  { id: 'terms', label: 'Điều khoản & Thương hiệu', icon: Scale },
  { id: 'children', label: 'An toàn trẻ em', icon: Baby },
  { id: 'copyright', label: 'Bản quyền & Gỡ bỏ', icon: Copyright },
];

export const LegalComplianceModal: React.FC<LegalComplianceModalProps> = ({
  open,
  initialTab = 'privacy',
  onClose,
}) => {
  const [tab, setTab] = useState<LegalTabId>(initialTab);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab, open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Thông tin pháp lý và quyền riêng tư Zopalish"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-md"
    >
      <div className="aurora-glass-card relative flex max-h-[88vh] w-full max-w-2xl flex-col overflow-hidden rounded-3xl border border-white/40 bg-white/95 shadow-2xl dark:border-slate-700/70 dark:bg-slate-900/95">
        <div className="flex items-start justify-between gap-3 border-b border-slate-200/80 px-5 py-4 dark:border-slate-800">
          <div>
            <p className="text-[11px] font-extrabold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
              Zopalish · zopalish.id.vn · Minh bạch &amp; Tuân thủ
            </p>
            <h2 className="mt-0.5 text-base font-extrabold text-slate-900 dark:text-white sm:text-lg">
              Quyền riêng tư, Bản quyền &amp; Điều khoản sử dụng
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng thông tin pháp lý"
            className="rounded-xl p-1.5 text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex gap-1.5 overflow-x-auto border-b border-slate-200/70 bg-slate-50/80 px-4 py-2.5 dark:border-slate-800 dark:bg-slate-950/40">
          {TABS.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition-colors ${
                  active
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'bg-white/80 text-slate-700 hover:bg-slate-200/70 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4 text-xs leading-relaxed text-slate-700 dark:text-slate-300 sm:text-sm">
          {tab === 'privacy' && (
            <>
              <p className="font-bold text-slate-900 dark:text-white">
                1. Chính sách Không thu thập dữ liệu cá nhân (Zero-PII · Định hướng Nghị định 13/2023/NĐ-CP)
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  Zopalish <strong>không yêu cầu và không lưu trữ</strong> số điện thoại, email, họ tên thật, ngày sinh, số CCCD hay địa chỉ nhà của người học.
                </li>
                <li>
                  Hệ thống chặn dùng số điện thoại hoặc email làm tên đăng nhập; chỉ dùng biệt danh ẩn danh, nhật ký tiến độ học tập (SRS, bài làm, ghi chú) và cookie phiên kỹ thuật bắt buộc (`HttpOnly`).
                </li>
                <li>
                  Không bật tự động lưu tài khoản trên bộ nhớ dài hạn (`localStorage`) và tắt tự điền form nhạy cảm trên Web &amp; ứng dụng Android.
                </li>
                <li>
                  <strong>Quyền xóa vĩnh viễn dữ liệu:</strong> Người học đã đăng nhập có thể tự xóa toàn bộ tài khoản, bài làm và dữ liệu học tập bất cứ lúc nào tại mục <em>Cá nhân → Cài đặt → Xóa vĩnh viễn tài khoản &amp; dữ liệu</em>.
                </li>
                <li>
                  Hạ tầng xử lý kỹ thuật (Cloudflare Workers, Hugging Face Spaces, Turso DB) chỉ lưu dữ liệu tiến độ học gắn với mã ẩn danh.
                </li>
              </ul>
            </>
          )}

          {tab === 'terms' && (
            <>
              <p className="font-bold text-slate-900 dark:text-white">
                2. Điều khoản sử dụng, Phi thương mại &amp; Miễn trừ thương hiệu
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  <strong>Hoạt động miễn phí &amp; phi thương mại:</strong> Zopalish hiện không thu phí, không bán khóa học/gói thành viên và không tích hợp cổng thanh toán trực tuyến.
                </li>
                <li>
                  <strong>Miễn trừ thương hiệu khảo thí:</strong> <em>IELTS®, TOEIC®, ETS®, Aptis®, British Council®, Cambridge English®</em> là các nhãn hiệu thuộc sở hữu của các tổ chức khảo thí tương ứng. Zopalish là công cụ ôn luyện độc lập, không liên kết hay đại diện cho các tổ chức này.
                </li>
                <li>
                  <strong>Điểm chấm tự động / AI mang tính tham khảo:</strong> Điểm ước lượng Writing/Speaking được tính theo rubric tham chiếu phục vụ tự học, không thay thế kết quả thi chứng chỉ chính thức.
                </li>
                <li>
                  <strong>Không phải mạng xã hội công cộng:</strong> Zopalish không mở diễn đàn hay phòng chat công khai giữa người lạ; tính năng lớp học chỉ dùng nội bộ theo mã lớp riêng.
                </li>
                <li>
                  <strong>Phân khu Trò chơi &amp; Đấu trường:</strong> Toàn bộ mini-game là bài tập tương tác ôn luyện từ vựng/ngữ pháp miễn phí, không nạp tiền và không quy đổi giá trị vật chất.
                </li>
              </ul>
            </>
          )}

          {tab === 'children' && (
            <>
              <p className="font-bold text-slate-900 dark:text-white">
                3. Bảo vệ trẻ em trên môi trường mạng (Luật Trẻ em 2016 &amp; Nghị định 13/2023/NĐ-CP)
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  Phân khu <strong>Mầm non (3–6 tuổi)</strong> và <strong>K12</strong> được thiết kế học cùng phụ huynh hoặc người giám hộ, không thu thập bất kỳ thông tin định danh cá nhân nào của trẻ em.
                </li>
                <li>
                  Phụ huynh nên trực tiếp hướng dẫn trẻ dưới 16 tuổi khi sử dụng thiết bị, kiểm soát thời lượng học và không nhập họ tên thật hay thông tin liên hệ vào các ô ghi chú tự do.
                </li>
                <li>
                  Chế độ <em>Học thử không cần tài khoản</em> luôn sẵn sàng để trẻ học mà không cần tạo tài khoản.
                </li>
              </ul>
            </>
          )}

          {tab === 'copyright' && (
            <>
              <p className="font-bold text-slate-900 dark:text-white">
                4. Quyền sở hữu trí tuệ &amp; Quy trình tiếp nhận gỡ bỏ nội dung (Notice &amp; Takedown)
              </p>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  Hệ thống phân tách rõ bộ đề mô phỏng tự biên soạn (`original_simulation`), học liệu mở (CC0 / Public Domain / Wikimedia ghi rõ tác giả &amp; giấy phép) và chỉ phát video/nhạc nhúng chính thức từ nguồn cho phép.
                </li>
                <li>
                  Không tự động sao chép sách giáo khoa, báo chí hay ngân hàng đề thương mại có bản quyền.
                </li>
                <li>
                  Nếu bạn là chủ sở hữu quyền tác giả và phát hiện nội dung cần rà soát hoặc gỡ bỏ trên <span className="font-mono font-semibold">zopalish.id.vn</span>, vui lòng gửi thông báo tới quản trị viên vận hành tên miền kèm đường dẫn và bằng chứng sở hữu; hệ thống sẽ tạm khóa hiển thị và xử lý trong vòng <strong>24–72 giờ</strong>.
                </li>
              </ul>
              <div className="flex items-center gap-2 rounded-xl border border-indigo-200/80 bg-indigo-50/70 px-3 py-2 text-[11px] font-semibold text-indigo-800 dark:border-indigo-800/60 dark:bg-indigo-950/40 dark:text-indigo-200">
                <BookOpen className="h-4 w-4 shrink-0" />
                <span>Tài liệu kiểm định nội bộ &amp; danh sách nguồn mở được công bố minh bạch trong kho dự án.</span>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
