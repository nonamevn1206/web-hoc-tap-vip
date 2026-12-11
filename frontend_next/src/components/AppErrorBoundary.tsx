import React from 'react';
import { Home, RefreshCw, RotateCcw, ShieldAlert } from 'lucide-react';
import { isChunkLoadError, recoverFromStaleChunk } from '../lib/chunkRecovery';

export interface AppErrorBoundaryProps {
  scope?: 'root' | 'route' | 'widget';
  resetKey?: string;
  silent?: boolean;
  onGoHome?: () => void;
  children: React.ReactNode;
}

interface AppErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
  recovering: boolean;
}

export class AppErrorBoundary extends React.Component<AppErrorBoundaryProps, AppErrorBoundaryState> {
  constructor(props: AppErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null, recovering: false };
  }

  static getDerivedStateFromError(error: Error): Partial<AppErrorBoundaryState> {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, _info: React.ErrorInfo): void {
    if (this.props.silent) return;
    if (isChunkLoadError(error)) {
      void recoverFromStaleChunk(`error-boundary-${this.props.scope || 'route'}`);
    }
  }

  componentDidUpdate(prevProps: Readonly<AppErrorBoundaryProps>): void {
    if (this.state.hasError && this.props.resetKey !== undefined && prevProps.resetKey !== this.props.resetKey) {
      this.setState({ hasError: false, error: null, recovering: false });
    }
  }

  private handleRetry = () => {
    this.setState({ hasError: false, error: null, recovering: false });
  };

  private handleHardReload = () => {
    this.setState({ recovering: true });
    void recoverFromStaleChunk('manual-boundary-reload', true);
  };

  private handleGoHome = () => {
    this.setState({ hasError: false, error: null, recovering: false });
    if (this.props.onGoHome) {
      this.props.onGoHome();
      return;
    }
    if (typeof window !== 'undefined') {
      window.location.hash = '#home';
    }
  };

  render(): React.ReactNode {
    if (!this.state.hasError) {
      return this.props.children;
    }
    if (this.props.silent || this.props.scope === 'widget') {
      return null;
    }

    const chunkErr = isChunkLoadError(this.state.error);
    const title = chunkErr
      ? 'Zopalish vừa cập nhật phiên bản mới'
      : 'Phân hệ này gặp sự cố hiển thị tạm thời';
    const description = chunkErr
      ? 'Trình duyệt đang giữ tệp giao diện cũ nên chưa tải được trang này. Nhấn “Cập nhật & tải lại trang” để đồng bộ bản mới nhất.'
      : 'Không sao — dữ liệu học tập của bạn vẫn an toàn. Bạn có thể thử tải lại phân hệ hoặc quay về Trang chủ.';

    return (
      <div
        data-testid="zopa-error-boundary"
        role="alert"
        className={
          this.props.scope === 'root'
            ? 'flex min-h-screen items-center justify-center p-6'
            : 'flex min-h-[55vh] items-center justify-center p-4 sm:p-6'
        }
      >
        <div className="w-full max-w-lg rounded-3xl border border-indigo-200/70 bg-white/95 p-6 shadow-xl backdrop-blur-md dark:border-slate-700/80 dark:bg-slate-900/95">
          <div className="mb-4 flex items-center gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950/70 dark:text-indigo-300">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-extrabold text-slate-900 dark:text-slate-100">{title}</h2>
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Phạm vi: {this.props.scope === 'root' ? 'Ứng dụng' : 'Trang hiện tại'}
              </p>
            </div>
          </div>

          <p className="mb-5 text-sm leading-relaxed text-slate-600 dark:text-slate-300">{description}</p>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={this.handleRetry}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white shadow-sm transition hover:bg-indigo-700"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Thử lại ngay</span>
            </button>

            <button
              type="button"
              disabled={this.state.recovering}
              onClick={this.handleHardReload}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-bold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${this.state.recovering ? 'animate-spin' : ''}`} />
              <span>{this.state.recovering ? 'Đang cập nhật...' : 'Cập nhật & tải lại trang'}</span>
            </button>

            {this.props.scope !== 'root' && (
              <button
                type="button"
                onClick={this.handleGoHome}
                className="inline-flex items-center gap-1.5 rounded-xl border border-transparent bg-slate-100 px-4 py-2 text-xs font-bold text-slate-700 transition hover:bg-slate-200 dark:bg-slate-800/80 dark:text-slate-200 dark:hover:bg-slate-700"
              >
                <Home className="h-3.5 w-3.5" />
                <span>Về Trang chủ</span>
              </button>
            )}
          </div>
        </div>
      </div>
    );
  }
}

export default AppErrorBoundary;
