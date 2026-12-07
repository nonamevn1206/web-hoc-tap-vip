import React, { useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Lock,
  LogIn,
  Mail,
  Sparkles,
  UserCheck,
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
  googleOAuthEnabled = false,
  hasActiveUser = false,
  isGuest = false,
  onAuthSuccess,
  onContinueAsGuest,
  onClose,
  compact = false,
}) => {
  const prefersReducedMotion = usePrefersReducedMotion();
  const [mode, setMode] = useState<AuthModalMode>(initialMode);
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [password, setPassword] = useState('');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [resetCode, setResetCode] = useState('');
  const [resetCodeSent, setResetCodeSent] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [remember, setRemember] = useState(true);
  const [busy, setBusy] = useState(false);
  const [guestBusy, setGuestBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [googleNotice, setGoogleNotice] = useState<string | null>(null);

  const switchMode = (next: AuthModalMode) => {
    setMode(next);
    setErrorMsg(null);
    setSuccessMsg(null);
    setGoogleNotice(null);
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
          remember,
        });
        setAuthSession(res.token, res.user, remember, res.refresh_token);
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
          email: email.trim(),
          password,
          display_name: (displayName || username).trim(),
          cefr_level: '',
          target_exam: 'IELTS',
        });
        setAuthSession(res.token, res.user, true, res.refresh_token);
        setPassword('');
        setSuccessMsg('Đăng ký tài khoản thành công!');
        onAuthSuccess({
          user: { ...res.user, is_guest: false, auth_state: 'AUTHENTICATED_USER' },
          authState: 'AUTHENTICATED_USER',
          hasGuestProgress: Boolean(res.has_guest_progress),
          message: 'Đăng ký tài khoản thành công!',
        });
      } else if (mode === 'forgot') {
        if (!resetCodeSent) {
          const res = await apiPost<{ message_vi?: string }>('/api/auth/forgot-password', {
            email: email.trim(),
          });
          setResetCodeSent(true);
          setSuccessMsg(res.message_vi || 'Nếu email tồn tại, mã xác nhận đã được gửi.');
        } else {
          const res = await apiPost<{ message_vi?: string }>('/api/auth/reset-password', {
            email: email.trim(),
            code: resetCode.trim(),
            new_password: newPassword,
          });
          setSuccessMsg(res.message_vi || 'Đặt lại mật khẩu thành công!');
          setMode('login');
          setResetCode('');
          setNewPassword('');
          setResetCodeSent(false);
        }
      } else if (mode === 'change_password') {
        const res = await apiPost<{ token: string; message_vi?: string }>(
          '/api/auth/change-password',
          {
            current_password: currentPassword,
            new_password: newPassword,
          }
        );
        if (res.token) {
          setAuthSession(res.token, undefined, remember);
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
              { id: 'forgot', label: 'Quên MK', icon: KeyRound },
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

      <form onSubmit={handleSubmit} className="space-y-3">
        {(mode === 'login' || mode === 'register') && (
          <div>
            <label className="mb-1 block text-[11px] font-bold text-slate-600 dark:text-slate-300">
              {mode === 'login' ? 'Email hoặc tên đăng nhập' : 'Tên đăng nhập'}
            </label>
            <input
              type="text"
              required
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder={mode === 'login' ? 'name@example.com hoặc minhanh99' : 'minhanh99'}
              className="w-full rounded-xl border border-slate-200 bg-white/90 px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-800/90 dark:text-white"
            />
          </div>
        )}

        {(mode === 'register' || mode === 'forgot') && (
          <div>
            <label className="mb-1 block text-[11px] font-bold text-slate-600 dark:text-slate-300">
              {mode === 'forgot' ? 'Email đăng ký' : 'Email (dùng đăng nhập & khôi phục)'}
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <input
                type="email"
                required={mode === 'forgot'}
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="hocvien@example.com"
                className="w-full rounded-xl border border-slate-200 bg-white/90 py-2.5 pl-9 pr-3.5 text-sm text-slate-900 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-800/90 dark:text-white"
              />
            </div>
          </div>
        )}

        {mode === 'register' && (
          <div>
            <label className="mb-1 block text-[11px] font-bold text-slate-600 dark:text-slate-300">
              Tên hiển thị
            </label>
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Ví dụ: Minh Anh"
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
                required
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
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

        {mode === 'forgot' && resetCodeSent && (
          <>
            <input
              type="text"
              required
              value={resetCode}
              onChange={(e) => setResetCode(e.target.value)}
              placeholder="Mã xác nhận 6 chữ số từ email"
              className="w-full rounded-xl border border-slate-200 bg-white/90 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800/90 dark:text-white"
            />
            <input
              type="password"
              required
              minLength={6}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Mật khẩu mới (tối thiểu 6 ký tự)"
              className="w-full rounded-xl border border-slate-200 bg-white/90 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800/90 dark:text-white"
            />
          </>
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

        {mode === 'login' && (
          <div className="flex items-center justify-between text-xs">
            <label className="inline-flex cursor-pointer items-center gap-2 text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
              <span>Ghi nhớ phiên đăng nhập</span>
            </label>
            <button
              type="button"
              onClick={() => switchMode('forgot')}
              className="font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Quên mật khẩu?
            </button>
          </div>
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
                : mode === 'forgot'
                  ? resetCodeSent
                    ? 'Xác nhận đặt lại mật khẩu'
                    : 'Gửi mã khôi phục'
                  : 'Cập nhật mật khẩu'}
          </span>
        </button>
      </form>

      {mode !== 'change_password' && (
        <div className="space-y-2 border-t border-slate-200/70 pt-3 dark:border-slate-700/70">
          {googleOAuthEnabled ? (
            <a
              href="/api/auth/google/start"
              className={`inline-flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-bold text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700 ${FOCUS_RING}`}
            >
              <UserCheck className="h-4 w-4 text-indigo-500" />
              <span>Tiếp tục với Google</span>
            </a>
          ) : (
            <button
              type="button"
              onClick={() =>
                setGoogleNotice(
                  'Đăng nhập Google cho học viên yêu cầu cấu hình GOOGLE_CLIENT_ID & GOOGLE_CLIENT_SECRET trên máy chủ Render (tách biệt hoàn toàn với Google Drive sao lưu của chủ sở hữu).'
                )
              }
              className={`inline-flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200/80 bg-slate-50 px-4 py-2 text-xs font-semibold text-slate-600 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300 ${FOCUS_RING}`}
            >
              <UserCheck className="h-4 w-4 text-slate-400" />
              <span>Tiếp tục với Google (Chưa bật OAuth học viên)</span>
            </button>
          )}

          {googleNotice && (
            <p className="rounded-xl border border-amber-200 bg-amber-50/80 px-3 py-2 text-[11px] text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200">
              {googleNotice}
            </p>
          )}

          {(!hasActiveUser || isGuest) && (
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
          )}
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
