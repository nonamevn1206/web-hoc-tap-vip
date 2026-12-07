import React from 'react';
import { X } from 'lucide-react';
import { GlassSurface as CoreGlassSurface } from './ZopaGlassOpticsPrimitives';

export {
  GlassButton,
  GlassLens,
  GlassNavigation,
  GlassScrollEdge,
  GlassSearch,
  GlassSurface,
  GlassToolbar,
  GlassTransition,
  type GlassButtonProps,
  type GlassLensProps,
  type GlassNavigationProps,
  type GlassScrollEdgeProps,
  type GlassSearchProps,
  type GlassSurfaceProps,
} from './ZopaGlassOpticsPrimitives';

export {
  GlassBottomSheet,
  GlassContextMenu,
  GlassMiniPlayer,
  GlassPopover,
  GlassSegmentedControl,
  GlassSlider,
  GlassSwitch,
  GlassTabBar,
  type GlassBottomSheetProps,
  type GlassContextMenuItem,
  type GlassMiniPlayerProps,
  type GlassSegmentedControlProps,
  type GlassSliderProps,
  type GlassSwitchProps,
  type GlassTabBarItem,
  type GlassTabBarProps,
  type SegmentedOption,
} from './ZopaGlassInteractive';

export {
  detectGlassQualityTier,
  getOpticsCacheSize,
  reportGlassFrameTimeMs,
  type GlassQualityTier,
} from './zopaGlassOptics';

export {
  createVelocityTracker,
  isGestureConflictTarget,
  resolveMomentumSnapIndex,
  rubberBand,
  triggerHaptic,
  useSwipeNavigation,
} from './zopaGestures';

export type GlassLevel = 1 | 2 | 3;

const LEVEL_CLASS: Record<GlassLevel, string> = {
  1: 'zopa-glass-l1',
  2: 'zopa-glass-l2',
  3: 'zopa-glass-l3',
};

export interface GlassCardProps extends React.HTMLAttributes<HTMLDivElement> {
  level?: GlassLevel;
  interactive?: boolean;
  padding?: string;
}

export const GlassCard: React.FC<GlassCardProps> = ({
  level = 1,
  interactive = false,
  padding = 'p-5',
  className = '',
  children,
  ...rest
}) => (
  <CoreGlassSurface
    level={level}
    rounded="rounded-3xl"
    optical={level >= 2}
    className={`${padding} ${interactive ? 'zopa-card-interactive' : ''} ${className}`}
    {...rest}
  >
    {children}
  </CoreGlassSurface>
);

export const GlassSidebar: React.FC<React.HTMLAttributes<HTMLElement>> = ({
  className = '',
  children,
  ...rest
}) => (
  <aside
    data-glass-primitive="sidebar"
    className={`zopa-glass-l2 rounded-3xl ${className}`}
    {...rest}
  >
    {children}
  </aside>
);

export interface GlassNavItemProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  active?: boolean;
  icon?: React.ReactNode;
}

export const GlassNavItem: React.FC<GlassNavItemProps> = ({
  active = false,
  icon,
  className = '',
  children,
  ...rest
}) => (
  <button
    type="button"
    data-glass-primitive="nav-item"
    data-active={active ? 'true' : 'false'}
    className={`zopa-focus-ring flex w-full items-center gap-2.5 rounded-2xl px-3 py-2 text-left text-xs font-bold transition ${
      active
        ? 'bg-indigo-600 text-white shadow-sm dark:bg-sky-500 dark:text-slate-950'
        : 'text-[var(--glass-text-primary)] hover:bg-indigo-500/10'
    } ${className}`}
    {...rest}
  >
    {icon && <span className="shrink-0">{icon}</span>}
    <span className="min-w-0 flex-1 truncate">{children}</span>
  </button>
);

export interface GlassTabOption<T extends string = string> {
  id: T;
  label: string;
  badge?: string | number;
}

export interface GlassTabsProps<T extends string = string> {
  options: GlassTabOption<T>[];
  value: T;
  onChange: (next: T) => void;
  className?: string;
}

export function GlassTabs<T extends string = string>({
  options,
  value,
  onChange,
  className = '',
}: GlassTabsProps<T>): React.ReactElement {
  return (
    <div
      role="tablist"
      data-glass-primitive="tabs"
      className={`zopa-glass-l1 inline-flex flex-wrap gap-1 rounded-2xl p-1 ${className}`}
    >
      {options.map((opt) => {
        const active = opt.id === value;
        return (
          <button
            key={opt.id}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onChange(opt.id)}
            className={`zopa-focus-ring inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition ${
              active
                ? 'bg-indigo-600 text-white shadow-sm dark:bg-sky-500 dark:text-slate-950'
                : 'text-[var(--glass-text-secondary)] hover:text-[var(--glass-text-primary)]'
            }`}
          >
            <span>{opt.label}</span>
            {opt.badge !== undefined && (
              <span className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] ${active ? 'bg-white/20' : 'bg-slate-500/15'}`}>
                {opt.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export interface GlassChipProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  selected?: boolean;
}

export const GlassChip: React.FC<GlassChipProps> = ({
  selected = false,
  className = '',
  children,
  ...rest
}) => (
  <button
    type="button"
    data-glass-primitive="chip"
    aria-pressed={selected}
    className={`zopa-focus-ring inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold transition ${
      selected
        ? 'border-indigo-500 bg-indigo-600 text-white shadow-sm dark:border-sky-400 dark:bg-sky-500 dark:text-slate-950'
        : 'zopa-glass-l1 text-[var(--glass-text-secondary)] hover:text-[var(--glass-text-primary)]'
    } ${className}`}
    {...rest}
  >
    {children}
  </button>
);

export interface GlassInputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  icon?: React.ReactNode;
}

export const GlassInput: React.FC<GlassInputProps> = ({ icon, className = '', ...rest }) => (
  <div className="relative flex items-center" data-glass-primitive="input">
    {icon && <span className="pointer-events-none absolute left-3 text-slate-400">{icon}</span>}
    <input
      className={`zopa-glass-l1 zopa-focus-ring w-full rounded-xl py-2 pr-3 text-xs font-semibold text-[var(--glass-text-primary)] placeholder:text-slate-400 ${
        icon ? 'pl-8' : 'pl-3'
      } ${className}`}
      {...rest}
    />
  </div>
);

export interface GlassDialogProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  maxWidthClass?: string;
}

export const GlassDialog: React.FC<GlassDialogProps> = ({
  open,
  title,
  onClose,
  children,
  maxWidthClass = 'max-w-lg',
}) => {
  if (!open) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      data-glass-primitive="dialog"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className={`zopa-glass-l3 w-full ${maxWidthClass} rounded-3xl p-5 shadow-2xl`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center justify-between gap-2 border-b border-[var(--glass-border-subtle)] pb-2.5">
          <h3 className="text-sm font-extrabold text-[var(--glass-text-primary)]">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng hộp thoại"
            className="zopa-focus-ring rounded-full p-1 text-slate-500 hover:bg-slate-500/15"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
};

export const GlassPlayer: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className = '',
  children,
  ...rest
}) => (
  <div data-glass-primitive="player" className={`zopa-glass-l2 rounded-3xl p-4 ${className}`} {...rest}>
    {children}
  </div>
);

export const GlassTooltip: React.FC<{ label: string; children: React.ReactNode }> = ({ label, children }) => (
  <span className="group relative inline-flex" data-glass-primitive="tooltip">
    {children}
    <span
      role="tooltip"
      className="pointer-events-none absolute bottom-full left-1/2 z-40 mb-1.5 -translate-x-1/2 whitespace-nowrap rounded-lg zopa-glass-l3 px-2 py-1 text-[10px] font-bold opacity-0 transition group-hover:opacity-100"
    >
      {label}
    </span>
  </span>
);

export const GlassToast: React.FC<{ message: string | null; tone?: 'info' | 'success' | 'warning' }> = ({
  message,
  tone = 'info',
}) => {
  if (!message) return null;
  const ring =
    tone === 'success'
      ? 'border-emerald-400/50'
      : tone === 'warning'
        ? 'border-amber-400/50'
        : 'border-indigo-400/50';
  return (
    <div
      role="status"
      aria-live="polite"
      data-glass-primitive="toast"
      className={`zopa-glass-l3 rounded-2xl border px-4 py-2.5 text-xs font-bold ${ring}`}
    >
      {message}
    </div>
  );
};

export const GlassSkeleton: React.FC<{ className?: string }> = ({ className = 'h-6 w-full' }) => (
  <div data-glass-primitive="skeleton" className={`zopa-skeleton ${className}`} aria-hidden="true" />
);

export const GlassProgress: React.FC<{ value: number; max?: number; className?: string }> = ({
  value,
  max = 100,
  className = '',
}) => {
  const pct = max > 0 ? Math.max(0, Math.min(100, Math.round((value / max) * 100))) : 0;
  return (
    <div
      role="progressbar"
      aria-valuenow={pct}
      aria-valuemin={0}
      aria-valuemax={100}
      data-glass-primitive="progress"
      className={`h-2 w-full overflow-hidden rounded-full bg-slate-500/20 ${className}`}
    >
      <div
        className="h-full rounded-full bg-gradient-to-r from-sky-400 via-indigo-500 to-violet-500 transition-all duration-300"
        style={{ width: `${pct}%` }}
      />
    </div>
  );
};

export const GlassBottomNav: React.FC<React.HTMLAttributes<HTMLElement>> = ({
  className = '',
  children,
  ...rest
}) => (
  <nav
    data-glass-primitive="bottom-nav"
    className={`zopa-glass-l3 fixed bottom-2 left-3 right-3 z-40 flex items-center justify-around rounded-2xl px-2 py-1.5 lg:hidden ${className}`}
    {...rest}
  >
    {children}
  </nav>
);

export interface CommandPaletteItem {
  id: string;
  label: string;
  subtitle?: string;
  onSelect: () => void;
}

export const GlassCommandPalette: React.FC<{
  open: boolean;
  onClose: () => void;
  items: CommandPaletteItem[];
  placeholder?: string;
}> = ({ open, onClose, items, placeholder = 'Tìm nhanh trang, công cụ, bài học...' }) => {
  const [q, setQ] = React.useState('');
  const filtered = React.useMemo(() => {
    const clean = q.trim().toLowerCase();
    if (!clean) return items.slice(0, 12);
    return items.filter((i) => i.label.toLowerCase().includes(clean) || (i.subtitle || '').toLowerCase().includes(clean)).slice(0, 12);
  }, [items, q]);

  return (
    <GlassDialog open={open} title="Command Palette (Ctrl/Cmd+K)" onClose={onClose}>
      <div data-glass-primitive="command-palette" className="space-y-3">
        <GlassInput value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder} autoFocus />
        <div className="zopa-scrollbar max-h-64 space-y-1.5 overflow-y-auto pr-1">
          {filtered.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                item.onSelect();
                onClose();
              }}
              className="zopa-glass-l1 zopa-focus-ring flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs font-bold hover:border-indigo-400/50"
            >
              <span>{item.label}</span>
              {item.subtitle && <span className="text-[11px] font-normal text-[var(--glass-text-secondary)]">{item.subtitle}</span>}
            </button>
          ))}
          {filtered.length === 0 && <p className="py-4 text-center text-xs text-[var(--glass-text-secondary)]">Không có kết quả phù hợp.</p>}
        </div>
      </div>
    </GlassDialog>
  );
};
