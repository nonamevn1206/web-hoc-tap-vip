/**
 * Zopalish V25.6 — Adaptive Zopa Personality Engine.
 * Delivers witty, encouraging, empathetic, non-repetitive bilingual dialogue matched to
 * user progress, learning mode, route context, and Zopa AI chat.
 */

export interface ZopaPersonalityContext {
  route: string;
  streakDays?: number;
  correctStreak?: number;
  level?: number;
  strictExam?: boolean;
  lastOutcome?: 'correct' | 'wrong' | 'complete' | 'touch' | 'idle';
}

const POOL_GREETINGS = [
  'Chào bạn! Hôm nay mình cùng chinh phục 10 từ mới thật nhẹ nhàng nhé?',
  'Hi there! Ready to unlock one more English milestone together today?',
  'Chào người bạn đồng hành! Chọn một chủ đề bạn thích để mình hỗ trợ nhé!',
  'Mỗi 5 phút luyện tập đều tích lũy phản xạ tự nhiên — cùng bắt đầu nào!',
];

const POOL_CORRECT = [
  'Chuẩn xác luôn! Nhịp phản xạ của bạn đang lên rõ rệt đấy!',
  'Spot on! Bạn nắm ý rất nhanh đó!',
  'Quá tuyệt vời! Giữ vững nhịp này để mở thêm huy hiệu nha!',
  'Chính xác! Cứ bình tĩnh tự tin như thế nhé!',
];

const POOL_STREAK_HIGH = [
  'Chuỗi trả lời đúng ấn tượng thật sự! Bạn xứng đáng một tràng pháo tay!',
  'Unstoppable! Phản xạ tiếng Anh của bạn đang mượt như gió biển!',
];

const POOL_COMFORT_WRONG = [
  'Không sao hết, sai một câu giúp mình nhớ lâu gấp đôi ở lần sau!',
  'Cứ từ từ nhé! Mình cùng đọc kỹ lại từ khóa để gỡ câu này nha.',
  'Good try! Mỗi lỗi sai chỉ là một bước đệm để hiểu sâu hơn thôi!',
];

const POOL_IDLE_TOUCH = [
  'Hihi, nhột quá! Hôm nay bạn muốn ôn Nghe, Từ vựng hay thử Game tiếng Anh nào?',
  'Có mình ở đây cổ vũ bạn nè! Bất cứ khi nào cần gợi ý cứ gọi Zopa nha.',
  'Thư giãn một chút rồi mình tiếp tục với tốc độ thoải mái của riêng bạn nhé!',
];

function pickNonRepeating(pool: string[], seedOffset = 0): string {
  if (!pool.length) return '';
  const slot = (new Date().getMinutes() + new Date().getHours() + seedOffset) % pool.length;
  return pool[Math.abs(slot) % pool.length];
}

export function buildZopaPersonalityLine(ctx: ZopaPersonalityContext): string {
  if (ctx.strictExam) {
    return 'Chế độ thi nghiêm túc — Zopa giữ im lặng hoàn toàn để bạn tập trung làm bài.';
  }
  if (ctx.lastOutcome === 'complete') {
    return 'Chúc mừng bạn vừa hoàn thành trọn vẹn! Thành quả rất xứng đáng!';
  }
  if (ctx.lastOutcome === 'correct') {
    if ((ctx.correctStreak || 0) >= 3) return pickNonRepeating(POOL_STREAK_HIGH, ctx.correctStreak || 0);
    return pickNonRepeating(POOL_CORRECT, ctx.correctStreak || 0);
  }
  if (ctx.lastOutcome === 'wrong') {
    return pickNonRepeating(POOL_COMFORT_WRONG, 1);
  }
  if (ctx.lastOutcome === 'touch') {
    return pickNonRepeating(POOL_IDLE_TOUCH, ctx.level || 1);
  }

  const r = (ctx.route || 'home').toLowerCase();
  if (r.includes('game')) return 'Vừa phiêu lưu vừa mở khóa ZopaQuest tiếng Anh — chọn game bạn thích nào!';
  if (r.includes('music') || r.includes('video')) return 'Đeo tai nghe cùng mình nghe rõ từng câu thoại & giai điệu nhé!';
  if (r.includes('roadmap')) return 'Mình đang theo sát lộ trình riêng cùng bạn — từng bước vững chắc!';
  if (r.includes('story')) return 'Hôm nay đọc một mẩu truyện song ngữ nhẹ nhàng cùng mình nha!';
  if (r.includes('vocab') || r.includes('grammar')) return 'Ôn lại vài thẻ từ vựng cốt lõi sẽ giúp bạn nhớ sâu rất lâu đấy!';
  if ((ctx.streakDays || 0) >= 3) {
    return `Bạn đã duy trì ${ctx.streakDays} ngày học đều đặn rồi — quá đáng tự hào!`;
  }
  return pickNonRepeating(POOL_GREETINGS, ctx.level || 0);
}
