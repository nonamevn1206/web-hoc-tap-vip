/**
 * Zopalish V25.6 — 40-State Character Animation State Machine (Duolingo-caliber Living Mascot Engine).
 * Shared across Web UI, ZopaCompanion, ZopaMascot3D (Pet Room) & Android WebView.
 *
 * Implements 40 distinct, meaningful animation states with layered choreography:
 *   - Base concept-locked Pixar-3D pose sprite
 *   - Anticipation -> Peak -> Follow-Through squash & stretch keyframes
 *   - Secondary motion (graduation cap tassel & neckerchief sway, fin flutter, tail arc)
 *   - Eye-tracking gain & facial blend-shape overlays (blink, mouth viseme, blush, brow, props)
 */

export type ZopaAnimCategory = 'IDLE' | 'EMOTIONS' | 'LEARNING' | 'REWARDS' | 'INTERACTION';

export type ZopaPoseAssetKey =
  | 'idle_wave'
  | 'front'
  | 'encouraging'
  | 'thinking'
  | 'celebrating'
  | 'listening'
  | 'speaking'
  | 'comforting'
  | 'sleepy'
  | 'back';

export type ZopaFaceOverlayMode =
  | 'natural'
  | 'blink_soft'
  | 'happy_squint'
  | 'laugh_wide'
  | 'wow_o'
  | 'thinking_up'
  | 'gentle_sad'
  | 'viseme_talk'
  | 'sleep_closed'
  | 'blush_shy';

export type ZopaParticleKind =
  | 'none'
  | 'bubbles'
  | 'sparkles'
  | 'hearts'
  | 'confetti'
  | 'music_notes'
  | 'lightbulb'
  | 'zzz'
  | 'trophy_glow'
  | 'xp_orb';

export interface ZopaKeyframePose {
  scaleX: number;
  scaleY: number;
  translateY: number;
  rotateDeg: number;
  secondarySwayDeg: number;
  durationMs: number;
}

export interface ZopaAnimationStateSpec {
  id: number;
  key: string;
  category: ZopaAnimCategory;
  label_vi: string;
  poseAsset: ZopaPoseAssetKey;
  faceMode: ZopaFaceOverlayMode;
  particles: ZopaParticleKind;
  eyeTrackingGain: number;
  visemeEnabled: boolean;
  loop: boolean;
  fallbackNext: string;
  /** Layered anticipation -> peak action -> follow-through keyframes (squash & stretch + secondary motion). */
  phases: [ZopaKeyframePose, ZopaKeyframePose, ZopaKeyframePose];
}

export const ZOPA_POSE_ASSETS: Record<ZopaPoseAssetKey, string> = {
  idle_wave: '/assets/zola/clips/zola_clip_greeting.webp',
  front: '/assets/zola/turnaround/front.webp',
  encouraging: '/assets/zola/expressions/zola_expr_encouraging.webp',
  thinking: '/assets/zola/expressions/zola_expr_thinking.webp',
  celebrating: '/assets/zola/poses/zola_pose_celebration.webp',
  listening: '/assets/zola/poses/zola_pose_listening.webp',
  speaking: '/assets/zola/expressions/zola_expr_speaking.webp',
  comforting: '/assets/zola/expressions/zola_expr_smile.webp',
  sleepy: '/assets/zola/poses/zola_pose_resting.webp',
  back: '/assets/zola/turnaround/back.webp',
};

const s = (
  id: number,
  key: string,
  category: ZopaAnimCategory,
  label_vi: string,
  poseAsset: ZopaPoseAssetKey,
  faceMode: ZopaFaceOverlayMode,
  particles: ZopaParticleKind,
  eyeTrackingGain: number,
  visemeEnabled: boolean,
  loop: boolean,
  fallbackNext: string,
  phases: [ZopaKeyframePose, ZopaKeyframePose, ZopaKeyframePose]
): ZopaAnimationStateSpec => ({
  id,
  key,
  category,
  label_vi,
  poseAsset,
  faceMode,
  particles,
  eyeTrackingGain,
  visemeEnabled,
  loop,
  fallbackNext,
  phases,
});

const kf = (
  scaleX: number,
  scaleY: number,
  translateY: number,
  rotateDeg: number,
  secondarySwayDeg: number,
  durationMs: number
): ZopaKeyframePose => ({
  scaleX,
  scaleY,
  translateY,
  rotateDeg,
  secondarySwayDeg,
  durationMs,
});

export const ZOPA_40_ANIMATION_STATES: readonly ZopaAnimationStateSpec[] = [
  // IDLE (1..7)
  s(1, 'idle_breathe', 'IDLE', 'Thở nhẹ thư giãn', 'front', 'natural', 'bubbles', 0.85, false, true, 'idle_breathe', [
    kf(1.01, 0.99, 1, 0, -1, 1400),
    kf(0.99, 1.02, -3, 0.8, 2, 1500),
    kf(1.0, 1.0, 0, -0.5, 0, 1300),
  ]),
  s(2, 'idle_blink', 'IDLE', 'Chớp mắt tự nhiên', 'front', 'blink_soft', 'none', 0.9, false, false, 'idle_breathe', [
    kf(1.0, 1.0, 0, 0, 0, 90),
    kf(1.02, 0.98, 1, -1, 1, 160),
    kf(1.0, 1.0, 0, 0, 0, 180),
  ]),
  s(3, 'idle_look_around', 'IDLE', 'Nhìn xung quanh tò mò', 'idle_wave', 'natural', 'sparkles', 1.0, false, false, 'idle_breathe', [
    kf(1.0, 1.0, 0, -5, -4, 420),
    kf(0.98, 1.02, -2, 6, 5, 620),
    kf(1.0, 1.0, 0, 0, 0, 420),
  ]),
  s(4, 'idle_fin_wave', 'IDLE', 'Vẫy vây thân thiện', 'idle_wave', 'natural', 'bubbles', 0.9, false, false, 'idle_breathe', [
    kf(1.03, 0.96, 2, -3, -3, 180),
    kf(0.97, 1.04, -5, 4, 6, 360),
    kf(1.0, 1.0, 0, 0, 0, 320),
  ]),
  s(5, 'idle_gentle_swim', 'IDLE', 'Bơi nhẹ trong làn nước', 'idle_wave', 'natural', 'bubbles', 0.7, false, true, 'idle_gentle_swim', [
    kf(1.02, 0.98, 2, -4, -6, 950),
    kf(0.98, 1.03, -6, 4, 6, 950),
    kf(1.0, 1.0, 0, -1, -2, 850),
  ]),
  s(6, 'idle_yawn', 'IDLE', 'Ngáp nhẹ dễ thương', 'comforting', 'sleep_closed', 'none', 0.25, false, false, 'idle_nod_off', [
    kf(0.97, 1.03, -1, -2, -1, 320),
    kf(1.04, 0.95, 2, 3, 2, 780),
    kf(1.0, 1.0, 0, 0, 0, 420),
  ]),
  s(7, 'idle_nod_off', 'IDLE', 'Ngủ gật bình yên', 'sleepy', 'sleep_closed', 'zzz', 0.0, false, true, 'idle_nod_off', [
    kf(1.02, 0.97, 2, -2, -2, 1600),
    kf(0.99, 1.02, -1, 2, 3, 1700),
    kf(1.01, 0.98, 1, -1, 0, 1400),
  ]),

  // EMOTIONS (8..18)
  s(8, 'emotion_happy', 'EMOTIONS', 'Vui vẻ rạng rỡ', 'encouraging', 'happy_squint', 'sparkles', 0.8, false, false, 'idle_breathe', [
    kf(1.05, 0.93, 3, -2, -4, 150),
    kf(0.95, 1.06, -9, 3, 6, 320),
    kf(1.01, 0.99, 0, 0, -1, 260),
  ]),
  s(9, 'emotion_laugh', 'EMOTIONS', 'Cười lớn sảng khoái', 'celebrating', 'laugh_wide', 'confetti', 0.5, false, false, 'idle_breathe', [
    kf(1.06, 0.92, 4, -4, -5, 140),
    kf(0.94, 1.08, -11, 5, 7, 360),
    kf(1.02, 0.98, 1, -2, 2, 280),
  ]),
  s(10, 'emotion_surprised', 'EMOTIONS', 'Ngạc nhiên thích thú', 'front', 'wow_o', 'sparkles', 1.0, false, false, 'idle_breathe', [
    kf(1.06, 0.92, 4, 0, -2, 110),
    kf(0.91, 1.11, -12, -3, 6, 260),
    kf(1.0, 1.0, 0, 0, 0, 280),
  ]),
  s(11, 'emotion_thinking', 'EMOTIONS', 'Đang suy nghĩ sâu sắc', 'thinking', 'thinking_up', 'lightbulb', 0.4, false, true, 'emotion_thinking', [
    kf(0.99, 1.01, 0, -4, -2, 700),
    kf(1.01, 0.99, -2, -7, 3, 950),
    kf(1.0, 1.0, 0, -3, 0, 750),
  ]),
  s(12, 'emotion_confused', 'EMOTIONS', 'Bối rối nghiêng đầu', 'thinking', 'wow_o', 'none', 0.95, false, false, 'idle_breathe', [
    kf(1.02, 0.98, 1, -9, -6, 240),
    kf(0.98, 1.02, -2, 8, 5, 480),
    kf(1.0, 1.0, 0, -3, 0, 320),
  ]),
  s(13, 'emotion_sad_mild', 'EMOTIONS', 'Buồn nhẹ đồng cảm', 'comforting', 'gentle_sad', 'none', 0.4, false, false, 'emotion_comfort', [
    kf(0.98, 1.02, -1, 0, 0, 180),
    kf(1.04, 0.94, 5, -5, -3, 650),
    kf(1.01, 0.98, 2, -2, 0, 420),
  ]),
  s(14, 'emotion_comfort', 'EMOTIONS', 'An ủi dịu dàng', 'comforting', 'natural', 'hearts', 0.9, true, false, 'idle_breathe', [
    kf(1.03, 0.97, 2, -3, -2, 220),
    kf(0.98, 1.03, -4, 3, 4, 480),
    kf(1.0, 1.0, 0, 0, 0, 320),
  ]),
  s(15, 'emotion_playful', 'EMOTIONS', 'Tinh nghịch nháy mắt', 'idle_wave', 'happy_squint', 'sparkles', 1.0, false, false, 'idle_breathe', [
    kf(1.04, 0.95, 2, -6, -5, 160),
    kf(0.96, 1.05, -7, 7, 7, 320),
    kf(1.0, 1.0, 0, 0, 0, 260),
  ]),
  s(16, 'emotion_shy', 'EMOTIONS', 'Xấu hổ má hồng', 'comforting', 'blush_shy', 'hearts', 0.6, false, false, 'idle_breathe', [
    kf(1.02, 0.97, 2, -4, -3, 240),
    kf(0.99, 1.01, 1, 3, 4, 480),
    kf(1.0, 1.0, 0, 0, 0, 320),
  ]),
  s(17, 'emotion_proud', 'EMOTIONS', 'Tự hào về bạn', 'encouraging', 'happy_squint', 'trophy_glow', 0.85, false, false, 'idle_breathe', [
    kf(1.04, 0.95, 3, -2, -3, 170),
    kf(0.96, 1.06, -8, 2, 5, 420),
    kf(1.0, 1.0, 0, 0, 0, 300),
  ]),
  s(18, 'emotion_excited', 'EMOTIONS', 'Hào hứng bùng nổ', 'celebrating', 'laugh_wide', 'sparkles', 0.9, false, false, 'idle_breathe', [
    kf(1.07, 0.91, 4, -5, -6, 130),
    kf(0.93, 1.09, -13, 5, 8, 300),
    kf(1.02, 0.98, 1, -2, -2, 240),
  ]),

  // LEARNING (19..31)
  s(19, 'learn_greet', 'LEARNING', 'Chào người học nồng nhiệt', 'idle_wave', 'natural', 'sparkles', 1.0, true, false, 'idle_breathe', [
    kf(1.05, 0.94, 3, -4, -4, 150),
    kf(0.95, 1.06, -8, 5, 6, 380),
    kf(1.0, 1.0, 0, 0, 0, 300),
  ]),
  s(20, 'learn_read_book', 'LEARNING', 'Đang đọc sách tập trung', 'thinking', 'natural', 'none', 0.55, false, true, 'learn_read_book', [
    kf(1.0, 1.0, 0, -2, -2, 950),
    kf(0.99, 1.02, -2, 1, 2, 950),
    kf(1.01, 0.99, 1, -1, 0, 850),
  ]),
  s(21, 'learn_write_notes', 'LEARNING', 'Viết bài & ghi chú', 'thinking', 'thinking_up', 'sparkles', 0.5, false, true, 'learn_write_notes', [
    kf(1.02, 0.98, 1, -3, -3, 420),
    kf(0.98, 1.02, -2, 2, 4, 420),
    kf(1.0, 1.0, 0, -1, 0, 380),
  ]),
  s(22, 'learn_put_headphones', 'LEARNING', 'Đeo tai nghe chuẩn bị nghe', 'listening', 'natural', 'music_notes', 0.75, false, false, 'learn_listening', [
    kf(1.05, 0.94, 3, -4, -4, 180),
    kf(0.96, 1.05, -7, 3, 5, 360),
    kf(1.0, 1.0, 0, 0, 0, 260),
  ]),
  s(23, 'learn_listening', 'LEARNING', 'Đang chăm chú lắng nghe', 'listening', 'natural', 'music_notes', 0.65, false, true, 'learn_listening', [
    kf(1.01, 0.99, 1, -3, -4, 520),
    kf(0.99, 1.02, -3, 3, 4, 520),
    kf(1.0, 1.0, 0, 0, 0, 480),
  ]),
  s(24, 'learn_speaking', 'LEARNING', 'Đang nói & nhép khẩu hình', 'speaking', 'viseme_talk', 'sparkles', 0.9, true, true, 'idle_breathe', [
    kf(1.01, 0.99, 1, -1.5, -2, 320),
    kf(0.99, 1.02, -3, 1.5, 2, 320),
    kf(1.0, 1.0, 0, 0, 0, 280),
  ]),
  s(25, 'learn_explain', 'LEARNING', 'Giải thích kiến thức rõ ràng', 'idle_wave', 'viseme_talk', 'lightbulb', 0.95, true, false, 'idle_breathe', [
    kf(1.03, 0.96, 2, -3, -3, 200),
    kf(0.97, 1.04, -5, 3, 4, 420),
    kf(1.0, 1.0, 0, 0, 0, 300),
  ]),
  s(26, 'learn_wait_answer', 'LEARNING', 'Chờ bạn chọn đáp án', 'front', 'natural', 'none', 1.0, false, true, 'learn_wait_answer', [
    kf(1.0, 1.0, 0, -2, -1, 800),
    kf(0.99, 1.02, -2, 2, 2, 850),
    kf(1.0, 1.0, 0, 0, 0, 750),
  ]),
  s(27, 'learn_give_hint', 'LEARNING', 'Gợi ý thông minh', 'thinking', 'thinking_up', 'lightbulb', 0.8, true, false, 'idle_breathe', [
    kf(1.03, 0.96, 2, -4, -3, 180),
    kf(0.97, 1.05, -6, 3, 5, 380),
    kf(1.0, 1.0, 0, 0, 0, 280),
  ]),
  s(28, 'learn_cheer', 'LEARNING', 'Cổ vũ bạn cố lên', 'encouraging', 'happy_squint', 'sparkles', 0.9, true, false, 'idle_breathe', [
    kf(1.05, 0.94, 3, -3, -4, 150),
    kf(0.95, 1.07, -9, 3, 6, 340),
    kf(1.0, 1.0, 0, 0, 0, 260),
  ]),
  s(29, 'learn_answer_correct', 'LEARNING', 'Trả lời chính xác!', 'encouraging', 'laugh_wide', 'confetti', 0.85, false, false, 'idle_breathe', [
    kf(1.08, 0.9, 4, -4, -5, 130),
    kf(0.92, 1.1, -12, 4, 7, 300),
    kf(1.02, 0.98, 2, -1, -1, 240),
  ]),
  s(30, 'learn_answer_wrong', 'LEARNING', 'Động viên khi làm sai', 'comforting', 'gentle_sad', 'hearts', 0.9, true, false, 'idle_breathe', [
    kf(1.02, 0.97, 2, -4, -3, 200),
    kf(0.98, 1.02, -2, 2, 3, 420),
    kf(1.0, 1.0, 0, 0, 0, 300),
  ]),
  s(31, 'learn_complete', 'LEARNING', 'Hoàn thành bài học xuất sắc', 'celebrating', 'laugh_wide', 'confetti', 0.75, false, false, 'reward_confetti', [
    kf(1.08, 0.89, 5, -5, -6, 150),
    kf(0.92, 1.11, -14, 5, 8, 360),
    kf(1.02, 0.98, 1, -1, -2, 260),
  ]),

  // REWARDS (32..37)
  s(32, 'reward_jump_celebrate', 'REWARDS', 'Nhảy lên ăn mừng', 'celebrating', 'laugh_wide', 'confetti', 0.6, false, false, 'idle_breathe', [
    kf(1.1, 0.87, 6, 0, -6, 140),
    kf(0.9, 1.13, -18, 4, 9, 340),
    kf(1.04, 0.95, 3, -2, -3, 260),
  ]),
  s(33, 'reward_confetti', 'REWARDS', 'Tung hoa chúc mừng', 'celebrating', 'happy_squint', 'confetti', 0.65, false, false, 'idle_breathe', [
    kf(1.06, 0.92, 4, -5, -5, 160),
    kf(0.94, 1.08, -12, 6, 8, 380),
    kf(1.0, 1.0, 0, 0, 0, 280),
  ]),
  s(34, 'reward_hold_trophy', 'REWARDS', 'Nâng cúp chiến thắng', 'celebrating', 'happy_squint', 'trophy_glow', 0.75, false, false, 'idle_breathe', [
    kf(1.05, 0.94, 3, -2, -4, 180),
    kf(0.95, 1.07, -10, 3, 6, 440),
    kf(1.0, 1.0, 0, 0, 0, 320),
  ]),
  s(35, 'reward_gain_xp', 'REWARDS', 'Nhận điểm kinh nghiệm XP', 'encouraging', 'happy_squint', 'xp_orb', 0.85, false, false, 'idle_breathe', [
    kf(1.04, 0.95, 2, -2, -3, 140),
    kf(0.96, 1.06, -8, 2, 5, 300),
    kf(1.0, 1.0, 0, 0, 0, 240),
  ]),
  s(36, 'reward_level_up', 'REWARDS', 'Thăng cấp rực rỡ!', 'celebrating', 'laugh_wide', 'trophy_glow', 0.5, false, false, 'reward_confetti', [
    kf(1.11, 0.86, 6, -4, -7, 160),
    kf(0.89, 1.14, -18, 5, 9, 420),
    kf(1.03, 0.97, 2, -1, -2, 300),
  ]),
  s(37, 'reward_streak', 'REWARDS', 'Ăn mừng chuỗi ngày học', 'celebrating', 'happy_squint', 'confetti', 0.75, false, false, 'idle_breathe', [
    kf(1.07, 0.91, 4, -4, -5, 160),
    kf(0.93, 1.09, -13, 4, 7, 380),
    kf(1.0, 1.0, 0, 0, 0, 280),
  ]),

  // INTERACTION (38..40)
  s(38, 'interact_touch', 'INTERACTION', 'Phản ứng khi được chạm', 'idle_wave', 'wow_o', 'sparkles', 1.0, false, false, 'idle_breathe', [
    kf(1.09, 0.9, 4, -3, -5, 110),
    kf(0.92, 1.09, -10, 4, 6, 260),
    kf(1.0, 1.0, 0, 0, 0, 240),
  ]),
  s(39, 'interact_pet', 'INTERACTION', 'Thích thú khi được vuốt ve', 'comforting', 'happy_squint', 'hearts', 0.75, false, false, 'idle_breathe', [
    kf(1.04, 0.95, 2, -4, -4, 180),
    kf(0.97, 1.04, -5, 4, 5, 420),
    kf(1.0, 1.0, 0, 0, 0, 300),
  ]),
  s(40, 'interact_wave_goodbye', 'INTERACTION', 'Vẫy tay tạm biệt hẹn gặp lại', 'idle_wave', 'happy_squint', 'sparkles', 0.9, true, false, 'idle_breathe', [
    kf(1.03, 0.96, 2, -3, -4, 180),
    kf(0.97, 1.04, -6, 5, 7, 420),
    kf(1.0, 1.0, 0, 0, 0, 320),
  ]),
] as const;

export const ZOPA_STATES_BY_KEY: Record<string, ZopaAnimationStateSpec> = Object.fromEntries(
  ZOPA_40_ANIMATION_STATES.map((st) => [st.key, st])
);

export type ZopaAppTriggerEvent =
  | 'APP_OPEN'
  | 'LESSON_START'
  | 'ANSWER_CORRECT'
  | 'ANSWER_WRONG'
  | 'CORRECT_STREAK_3'
  | 'CORRECT_STREAK_5'
  | 'LESSON_COMPLETE'
  | 'LEVEL_UP'
  | 'STREAK_COMPLETE'
  | 'LISTENING_START'
  | 'SPEAKING_START'
  | 'AI_THINKING'
  | 'AI_SPEAKING'
  | 'USER_TOUCH'
  | 'USER_IDLE';

export const ZOPA_EVENT_TO_STATE: Record<ZopaAppTriggerEvent, string> = {
  APP_OPEN: 'learn_greet',
  LESSON_START: 'emotion_excited',
  ANSWER_CORRECT: 'learn_answer_correct',
  ANSWER_WRONG: 'learn_answer_wrong',
  CORRECT_STREAK_3: 'learn_cheer',
  CORRECT_STREAK_5: 'reward_jump_celebrate',
  LESSON_COMPLETE: 'learn_complete',
  LEVEL_UP: 'reward_level_up',
  STREAK_COMPLETE: 'reward_streak',
  LISTENING_START: 'learn_listening',
  SPEAKING_START: 'learn_speaking',
  AI_THINKING: 'emotion_thinking',
  AI_SPEAKING: 'learn_speaking',
  USER_TOUCH: 'interact_touch',
  USER_IDLE: 'idle_yawn',
};

export function resolveStateFromBusEvent(rawType: string, detail?: Record<string, unknown>): string {
  const upper = rawType.trim().toUpperCase() as ZopaAppTriggerEvent;
  if (upper in ZOPA_EVENT_TO_STATE) {
    return ZOPA_EVENT_TO_STATE[upper];
  }
  const low = rawType.trim().toLowerCase();
  if (low in ZOPA_STATES_BY_KEY) return low;
  if (low === 'answer_correct') {
    const streak = Number(detail?.streak || 0);
    if (streak >= 5) return 'reward_jump_celebrate';
    if (streak >= 3) return 'learn_cheer';
    return 'learn_answer_correct';
  }
  if (low === 'answer_incorrect') return 'learn_answer_wrong';
  if (low === 'lesson_complete') return 'learn_complete';
  if (low === 'level_up') return 'reward_level_up';
  if (low === 'game_win') return 'reward_hold_trophy';
  if (low === 'pet') return 'interact_pet';
  if (low === 'bubble_pop') return 'emotion_playful';
  if (low === 'story_read') return 'learn_read_book';
  if (low === 'music_listen' || low === 'exam_listening_start') return 'learn_listening';
  if (low === 'exam_speaking_start') return 'learn_wait_answer';
  if (low === 'ai_reply') return 'learn_speaking';
  return 'idle_breathe';
}

export class ZopaAnimationController {
  private currentKey = 'idle_breathe';
  private phaseIdx: 0 | 1 | 2 = 0;
  private listeners = new Set<(state: ZopaAnimationStateSpec, phase: ZopaKeyframePose, phaseIdx: number) => void>();
  private phaseTimer: number | null = null;
  private reducedMotion = false;

  constructor(initialState = 'idle_breathe') {
    if (initialState in ZOPA_STATES_BY_KEY) {
      this.currentKey = initialState;
    }
  }

  public getState(): ZopaAnimationStateSpec {
    return ZOPA_STATES_BY_KEY[this.currentKey] || ZOPA_40_ANIMATION_STATES[0];
  }

  public getAllStates(): readonly ZopaAnimationStateSpec[] {
    return ZOPA_40_ANIMATION_STATES;
  }

  public setReducedMotion(val: boolean): void {
    this.reducedMotion = val;
  }

  public transitionTo(stateKeyOrEvent: string, detail?: Record<string, unknown>): ZopaAnimationStateSpec {
    const resolved =
      stateKeyOrEvent in ZOPA_STATES_BY_KEY ? stateKeyOrEvent : resolveStateFromBusEvent(stateKeyOrEvent, detail);
    this.currentKey = resolved;
    this.phaseIdx = 0;
    this.clearTimer();
    this.notify();
    if (typeof window !== 'undefined' && !this.reducedMotion) {
      this.scheduleNextPhase();
    }
    return this.getState();
  }

  public subscribe(
    fn: (state: ZopaAnimationStateSpec, phase: ZopaKeyframePose, phaseIdx: number) => void
  ): () => void {
    this.listeners.add(fn);
    const st = this.getState();
    fn(st, st.phases[this.phaseIdx], this.phaseIdx);
    return () => {
      this.listeners.delete(fn);
    };
  }

  public destroy(): void {
    this.clearTimer();
    this.listeners.clear();
  }

  private clearTimer(): void {
    if (this.phaseTimer !== null && typeof window !== 'undefined') {
      window.clearTimeout(this.phaseTimer);
      this.phaseTimer = null;
    }
  }

  private scheduleNextPhase(): void {
    if (typeof window === 'undefined') return;
    const st = this.getState();
    const curPhase = st.phases[this.phaseIdx];
    this.phaseTimer = window.setTimeout(() => {
      if (this.phaseIdx < 2) {
        this.phaseIdx = (this.phaseIdx + 1) as 0 | 1 | 2;
        this.notify();
        this.scheduleNextPhase();
      } else if (st.loop) {
        this.phaseIdx = 0;
        this.notify();
        this.scheduleNextPhase();
      } else {
        this.transitionTo(st.fallbackNext || 'idle_breathe');
      }
    }, curPhase.durationMs);
  }

  private notify(): void {
    const st = this.getState();
    const phase = this.reducedMotion ? st.phases[2] : st.phases[this.phaseIdx];
    for (const fn of this.listeners) {
      fn(st, phase, this.phaseIdx);
    }
  }
}

export const sharedZopaController = new ZopaAnimationController('idle_breathe');
