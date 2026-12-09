import { type ZopaBusSnapshot } from './zopaBus';

export type ZolaStateId =
  | 'reduced_motion'
  | 'exam_mode'
  | 'speaking_started'
  | 'listening_started'
  | 'lesson_complete'
  | 'streak_earned'
  | 'correct'
  | 'wrong'
  | 'onboarding'
  | 'tap'
  | 'app_background'
  | 'idle';

export interface ZolaPresentation {
  state: ZolaStateId;
  imageSrc: string;
  isAnimatedClip: boolean;
  caption: string;
  soundCue: string | null;
  paused: boolean;
}

const TAP_DEBOUNCE_MS = 350;

const STATE_ASSET_MAP: Record<
  ZolaStateId,
  { clip?: string; expr?: string; pose?: string; caption: string; cue: string | null }
> = {
  reduced_motion: {
    expr: '/assets/zola/zola_master_256.webp',
    caption: 'ZOLA đang đồng hành cùng bạn',
    cue: null,
  },
  exam_mode: {
    pose: '/assets/zola/poses/zola_pose_exam_focus.webp',
    caption: 'Chế độ thi nghiêm túc',
    cue: null,
  },
  speaking_started: {
    expr: '/assets/zola/expressions/zola_expr_speaking.webp',
    caption: 'Đang luyện nói cùng bạn',
    cue: 'voice_start',
  },
  listening_started: {
    pose: '/assets/zola/poses/zola_pose_listening.webp',
    caption: 'Đang lắng nghe cẩn thận',
    cue: null,
  },
  lesson_complete: {
    clip: '/assets/zola/clips/zola_clip_celebrate.webp',
    pose: '/assets/zola/poses/zola_pose_achievement.webp',
    caption: 'Hoàn thành xuất sắc!',
    cue: 'achievement',
  },
  streak_earned: {
    clip: '/assets/zola/clips/zola_clip_celebrate.webp',
    pose: '/assets/zola/poses/zola_pose_celebration.webp',
    caption: 'Tuyệt vời! Giữ vững chuỗi ngày học!',
    cue: 'achievement',
  },
  correct: {
    expr: '/assets/zola/expressions/zola_expr_excited.webp',
    caption: 'Chính xác! Tiếp tục phát huy nhé!',
    cue: 'correct',
  },
  wrong: {
    expr: '/assets/zola/expressions/zola_expr_encouraging.webp',
    caption: 'Không sao đâu, cùng thử lại nhé!',
    cue: 'retry',
  },
  onboarding: {
    clip: '/assets/zola/clips/zola_clip_greeting.webp',
    pose: '/assets/zola/poses/zola_pose_welcome.webp',
    caption: 'Chào bạn! Mình là ZOLA, sao la học tiếng Anh.',
    cue: 'greeting',
  },
  tap: {
    expr: '/assets/zola/expressions/zola_expr_curious.webp',
    caption: 'Mình sẵn sàng hỗ trợ bạn học ngay!',
    cue: 'tap',
  },
  app_background: {
    expr: '/assets/zola/expressions/zola_expr_sleepy.webp',
    caption: 'Tạm nghỉ một chút...',
    cue: null,
  },
  idle: {
    clip: '/assets/zola/clips/zola_clip_idle_breathe_blink.webp',
    expr: '/assets/zola/zola_master_256.webp',
    caption: 'ZOLA đang đồng hành cùng bạn',
    cue: null,
  },
};

export function mapBusEventToZolaState(
  snap: ZopaBusSnapshot,
  reducedMotion: boolean,
  isBackground: boolean
): ZolaStateId {
  // Deterministic priority: reduced_motion > background > speaking/listening/exam > feedback > interaction > idle
  if (reducedMotion || snap.settings.reducedMotion) return 'reduced_motion';
  if (isBackground) return 'app_background';
  if (snap.strictExam) return 'exam_mode';
  if (snap.aiState === 'speaking') return 'speaking_started';
  if (snap.aiState === 'listening' || snap.audioPlaying) return 'listening_started';

  const evType = String(snap.lastEvent?.type || '').toLowerCase();
  const recent = snap.lastEvent && Date.now() - snap.lastEvent.timestamp < 5500;
  if (recent) {
    if (evType === 'lesson_complete' || evType === 'game_win') return 'lesson_complete';
    if (evType === 'streak_earned' || evType === 'level_up') return 'streak_earned';
    if (evType === 'answer_correct' || evType === 'correct') return 'correct';
    if (evType === 'answer_incorrect' || evType === 'wrong') return 'wrong';
    if (evType === 'onboarding' || evType === 'greeting') return 'onboarding';
    if (evType === 'pet' || evType === 'tap') return 'tap';
  }
  return 'idle';
}

export class ZolaStateMachine {
  private lastTapAt = 0;

  public canAcceptTap(now = Date.now()): boolean {
    if (now - this.lastTapAt < TAP_DEBOUNCE_MS) return false;
    this.lastTapAt = now;
    return true;
  }

  public resolvePresentation(
    state: ZolaStateId,
    reducedMotion: boolean,
    paused: boolean
  ): ZolaPresentation {
    const spec = STATE_ASSET_MAP[state] || STATE_ASSET_MAP.idle;
    const allowClip = !reducedMotion && !paused && Boolean(spec.clip);
    const imageSrc = allowClip
      ? (spec.clip as string)
      : spec.pose || spec.expr || '/assets/zola/zola_master_256.webp';
    return {
      state,
      imageSrc,
      isAnimatedClip: allowClip,
      caption: spec.caption,
      soundCue: paused || state === 'exam_mode' ? null : spec.cue,
      paused,
    };
  }
}

export const sharedZolaStateMachine = new ZolaStateMachine();
