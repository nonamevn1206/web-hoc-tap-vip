import React, { useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  LogIn,
  Sparkles,
  UserPlus,
  X,
} from 'lucide-react';
import { apiPost, clearAuthSession, setAuthSession } from '../lib/api';
import { usePrefersReducedMotion } from '../lib/motion';
import type { AuthState, UserProfile } from '../types';

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

const LiquidTabPill: React.FC<{
  layoutId: string;
  reducedMotion: boolean;
  className: string;
}> = ({ layoutId, reducedMotion, className }) => {
  if (reducedMotion) {
    return <span aria-hidden="true" className={className} />;
  }
  return (
    <motion.span
      layoutId={layoutId}
      aria-hidden="true"
      className={className}
      transition={{ type: 'spring', stiffness: 460, damping: 36, mass: 0.8 }}
    />
  );
};

export type AuthModalMode = 'login' | 'register' | 'forgot' | 'change_password';

interface AuthPanelProps {
  initialMode?: AuthModalMode;
  googleOAuthEnabled?: boolean;
  hasActiveUser?: boolean;
  isGuest?: boolean;
  onAuthSuccess: (payload: {
    user: UserProfile;
    authState: AuthState;
    hasGuestProgress?: boolean;
    message?: string;
  }) => void;
  onContinueAsGuest?: () => void;
  onClose?: () => void;
  compact?: boolean;
}

export const AuthPanel: React.FC<AuthPanelProps> = ({
  initialMode = 'login',
  googleOAuthEnabled: _googleOAuthEnabled = false,
  hasActiveUser = false,
  isGuest = false,
  onAuthSuccess,
  onContinueAsGuest,
  onClose,
  compact = false,
}) => {
  const prefersReducedMotion = usePrefersReducedMotion();
  const [mode, setMode] = useState<AuthModalMode>(initialMode === 'forgot' ? 'login' : initialMode);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [guestBusy, setGuestBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const isPhoneOrEmailIdentifier = (raw: string): boolean => {
    const s = raw.trim();
    if (!s) return false;
    if (s.includes('@')) return true;
    const digits = s.replace(/\D/g, '');
    return digits.length >= 8 && digits.length <= 15 && /^\+?[\d\s\-().]+$/.test(s);
  };

  const switchMode = (next: AuthModalMode) => {
    setMode(next);
    setErrorMsg(null);
    setSuccessMsg(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy || guestBusy) return;
    setBusy(true);
    setErrorMsg(null);
    setSuccessMsg(null);

    try {
      if (mode === 'login') {
        const res = await apiPost<{
          token: string;
          refresh_token?: string;
          user: UserProfile;
          auth_state?: AuthState;
          has_guest_progress?: boolean;
        }>('/api/auth/login', {
          username: username.trim(),
          password,
          remember: false,
        });
        setAuthSession(res.token, res.user, false, res.refresh_token);
        const nextState: AuthState =
          res.auth_state || (res.user?.role === 'admin' ? 'ADMIN' : 'AUTHENTICATED_USER');
        setPassword('');
        setSuccessMsg('Đăng nhập thành công!');
        onAuthSuccess({
          user: { ...res.user, is_guest: false, auth_state: nextState },
          authState: nextState,
          hasGuestProgress: Boolean(res.has_guest_progress),
          message: 'Đăng nhập thành công!',
        });
      } else if (mode === 'register') {
        if (isPhoneOrEmailIdentifier(username)) {
          throw new Error(
            'Không sử dụng số điện thoại hoặc email làm tên đăng nhập. Vui lòng dùng biệt danh ẩn danh (ví dụ: hocvien_01).'
          );
        }
        if (password.length < 6) {
          throw new Error('Mật khẩu cần ít nhất 6 ký tự.');
        }
        const res = await apiPost<{
          token: string;
          refresh_token?: string;
          user: UserProfile;
          auth_state?: AuthState;
          has_guest_progress?: boolean;
        }>('/api/auth/register', {
          username: username.trim(),
          email: '',
          password,
          display_name: '',
          cefr_level: '',
          target_exam: 'IELTS',
        });
        setAuthSession(res.token, res.user, false, res.refresh_token);
        setPassword('');
        setSuccessMsg('Đăng ký tài khoản thành công!');
        onAuthSuccess({
          user: { ...res.user, is_guest: false, auth_state: 'AUTHENTICATED_USER' },
          authState: 'AUTHENTICATED_USER',
          hasGuestProgress: Boolean(res.has_guest_progress),
          message: 'Đăng ký tài khoản thành công!',
        });
      } else if (mode === 'change_password') {
        const res = await apiPost<{ token: string; message_vi?: string }>(
          '/api/auth/change-password',
          {
            current_password: currentPassword,
            new_password: newPassword,
          }
        );
        if (res.token) {
          setAuthSession(res.token, undefined, false);
        }
        setCurrentPassword('');
        setNewPassword('');
        setSuccessMsg(res.message_vi || 'Đã cập nhật mật khẩu an toàn.');
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Xác thực không thành công. Vui lòng thử lại.'
      );
    } finally {
      setBusy(false);
    }
  };

  const handleGuestMode = async () => {
    if (busy || guestBusy) return;
    setGuestBusy(true);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      clearAuthSession();
      const res = await apiPost<{ user: UserProfile; auth_state?: AuthState }>('/api/auth/guest', {});
      onAuthSuccess({
        user: {
          ...res.user,
          is_guest: true,
          display_name: 'Khách — Chưa đăng nhập',
          username: '',
          auth_state: 'GUEST',
        },
        authState: 'GUEST',
        hasGuestProgress: false,
      });
      onContinueAsGuest?.();
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Không thể khởi tạo phiên học thử.'
      );
    } finally {
      setGuestBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      {mode !== 'change_password' && (
        <div className="flex gap-1 rounded-2xl border border-slate-200/80 bg-slate-100/85 p-1 dark:border-slate-700/80 dark:bg-slate-800/80">
          {(
            [
              { id: 'login', label: 'Đăng nhập', icon: LogIn },
              { id: 'register', label: 'Đăng ký', icon: UserPlus },
            ] as const
          ).map((t) => {
            const Icon = t.icon;
            const active = mode === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => switchMode(t.id)}
                className={`relative flex-1 rounded-xl px-2 py-2 text-xs font-bold transition-colors ${FOCUS_RING} ${
                  active ? 'text-white' : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                }`}
              >
                {active && (
                  <LiquidTabPill
                    layoutId={compact ? 'settings-auth-pill' : 'modal-auth-pill'}
                    reducedMotion={prefersReducedMotion}
                    className="pointer-events-none absolute inset-0 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 shadow-sm"
                  />
                )}
                <span className="relative z-10 inline-flex items-center justify-center gap-1">
                  <Icon className="h-3.5 w-3.5" />
                  <span>{t.label}</span>
                </span>
              </button>
            );
          })}
        </div>
      )}

      <form onSubmit={handleSubmit} autoComplete="off" className="space-y-3">
        {(mode === 'login' || mode === 'register') && (
          <div>
            <label className="mb-1 block text-[11px] font-bold text-slate-600 dark:text-slate-300">
              {mode === 'login'
                ? 'Biệt danh tài khoản'
                : 'Biệt danh ẩn danh (không dùng SĐT / email)'}
            </label>
            <input
              type="text"
              name="zopa_anon_alias"
              required
              autoComplete="off"
              autoCorrect="off"
              autoCapitalize="none"
              spellCheck={false}
              data-lpignore="true"
              data-1p-ignore="true"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="hocvien_01"
              className="w-full rounded-xl border border-slate-200 bg-white/90 px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-800/90 dark:text-white"
            />
          </div>
        )}

        {(mode === 'login' || mode === 'register') && (
          <div>
            <label className="mb-1 block text-[11px] font-bold text-slate-600 dark:text-slate-300">
              Mật khẩu
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <input
                type={showPassword ? 'text' : 'password'}
                name="zopa_anon_pass"
                required
                autoComplete="off"
                data-lpignore="true"
                data-1p-ignore="true"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-xl border border-slate-200 bg-white/90 py-2.5 pl-9 pr-10 text-sm text-slate-900 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-800/90 dark:text-white"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                className="absolute right-2.5 top-2 rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-700 dark:hover:text-slate-200"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>
        )}

        {mode === 'change_password' && (
          <>
            <input
              type={showPassword ? 'text' : 'password'}
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Mật khẩu hiện tại"
              className="w-full rounded-xl border border-slate-200 bg-white/90 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800/90 dark:text-white"
            />
            <input
              type={showPassword ? 'text' : 'password'}
              required
              minLength={6}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Mật khẩu mới (tối thiểu 6 ký tự)"
              className="w-full rounded-xl border border-slate-200 bg-white/90 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800/90 dark:text-white"
            />
          </>
        )}

        {mode !== 'change_password' && (
          <p className="rounded-xl border border-slate-200/80 bg-slate-50/90 px-3 py-2 text-[11px] font-medium text-slate-600 dark:border-slate-700/80 dark:bg-slate-800/60 dark:text-slate-300">
            Zopalish không thu thập hay lưu trữ số điện thoại, email hoặc thông tin cá nhân.
          </p>
        )}

        {errorMsg && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-700 dark:border-rose-900/70 dark:bg-rose-950/50 dark:text-rose-300"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {successMsg && (
          <div
            role="status"
            className="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-700 dark:border-emerald-900/70 dark:bg-emerald-950/50 dark:text-emerald-300"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{successMsg}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={busy || guestBusy}
          className={`inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:brightness-105 disabled:opacity-60 ${FOCUS_RING}`}
        >
          {busy && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>
            {mode === 'login'
              ? 'Đăng nhập'
              : mode === 'register'
                ? 'Tạo tài khoản'
                : 'Cập nhật mật khẩu'}
          </span>
        </button>
      </form>

      {mode !== 'change_password' && (!hasActiveUser || isGuest) && (
        <div className="space-y-2 border-t border-slate-200/70 pt-3 dark:border-slate-700/70">
          <button
            type="button"
            disabled={busy || guestBusy}
            onClick={() => void handleGuestMode()}
            className={`inline-flex w-full items-center justify-center gap-2 rounded-xl border border-teal-200/80 bg-teal-50/70 px-4 py-2 text-xs font-bold text-teal-800 transition hover:bg-teal-100/80 disabled:opacity-60 dark:border-teal-800/60 dark:bg-teal-950/35 dark:text-teal-200 ${FOCUS_RING}`}
          >
            {guestBusy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" />
            )}
            <span>Học thử không cần tài khoản</span>
          </button>
        </div>
      )}

      {onClose && mode === 'change_password' && (
        <button
          type="button"
          onClick={onClose}
          className="w-full rounded-xl border border-slate-200 py-2 text-xs font-bold text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
        >
          Hủy
        </button>
      )}
    </div>
  );
};

interface AuthModalProps {
  open: boolean;
  initialMode?: AuthModalMode;
  googleOAuthEnabled?: boolean;
  hasActiveUser?: boolean;
  isGuest?: boolean;
  onClose: () => void;
  onAuthSuccess: AuthPanelProps['onAuthSuccess'];
  onContinueAsGuest?: () => void;
}

export const AuthModal: React.FC<AuthModalProps> = ({
  open,
  initialMode = 'login',
  googleOAuthEnabled = false,
  hasActiveUser = false,
  isGuest = false,
  onClose,
  onAuthSuccess,
  onContinueAsGuest,
}) => {
  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Xác thực tài khoản Zopalish"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/55 p-4 backdrop-blur-md"
    >
      <div className="aurora-glass-card relative w-full max-w-md rounded-3xl border border-white/40 bg-white/95 p-6 shadow-2xl dark:border-slate-700/70 dark:bg-slate-900/95">
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng cửa sổ đăng nhập"
          className="absolute right-4 top-4 rounded-xl p-1.5 text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="mb-4 pr-8">
          <p className="text-[11px] font-extrabold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
            Zopalish · zopalish.id.vn
          </p>
          <h2 className="mt-1 text-lg font-extrabold text-slate-900 dark:text-white">
            Tài khoản &amp; Đồng bộ tiến độ
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Lưu tiến độ SRS, bài thi và ghi chú an toàn trên Turso Cloud.
          </p>
        </div>

        <AuthPanel
          key={initialMode}
          initialMode={initialMode}
          googleOAuthEnabled={googleOAuthEnabled}
          hasActiveUser={hasActiveUser}
          isGuest={isGuest}
          onAuthSuccess={(payload) => {
            onAuthSuccess(payload);
            onClose();
          }}
          onContinueAsGuest={() => {
            onContinueAsGuest?.();
            onClose();
          }}
        />
      </div>
    </div>
  );
};
