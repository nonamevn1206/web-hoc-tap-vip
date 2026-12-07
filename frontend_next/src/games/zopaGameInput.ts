export type ZopaLearningMode = 'CASUAL' | 'LEARNING' | 'CHALLENGE' | 'EXAM';

export type ZopaTouchLayoutType =
  | 'action_platformer'
  | 'topdown_arpg'
  | 'story_adventure'
  | 'racing_wheel'
  | 'pointer_grid'
  | 'card_tactics'
  | 'rhythm_lanes';

export interface ZopaTouchActionSpec {
  id: string;
  label: string;
  key: string;
  code: string;
  keyCode: number;
  accentCls: string;
}

export interface ZopaGameControlProfile {
  game_id: string;
  genre: string;
  supported_inputs: Array<'keyboard' | 'mouse' | 'touch' | 'gamepad'>;
  game_action_ids: string[];
  bindings: Record<string, string>;
  menu_bindings: string[];
  orientation: 'landscape' | 'portrait' | 'any';
  touch_layout: ZopaTouchLayoutType;
  has_numeric_choices: boolean;
  tutorial_summary_vi: string;
  tutorial_steps: string[];
  touch_actions: ZopaTouchActionSpec[];
  has_dpad: boolean;
}

const DEFAULT_PROFILE: ZopaGameControlProfile = {
  game_id: 'default',
  genre: 'Arcade',
  supported_inputs: ['keyboard', 'mouse', 'touch'],
  game_action_ids: ['move', 'primary_action', 'interact', 'pause'],
  bindings: { move: 'ArrowKeys / WASD', primary_action: 'Space / Z', interact: 'E / Enter', pause: 'Esc' },
  menu_bindings: ['Enter', 'Space', 'Tap'],
  orientation: 'any',
  touch_layout: 'pointer_grid',
  has_numeric_choices: false,
  tutorial_summary_vi: 'Chạm hoặc dùng phím điều hướng theo từng trò chơi.',
  tutorial_steps: ['Di chuyển hoặc chạm trực tiếp trên màn hình.', 'Hoàn thành thử thách tiếng Anh tại điểm dừng an toàn.'],
  touch_actions: [
    { id: 'act', label: 'Thao tác', key: ' ', code: 'Space', keyCode: 32, accentCls: 'bg-sky-600/90' },
  ],
  has_dpad: true,
};

export const GAME_CONTROL_PROFILES: Record<string, ZopaGameControlProfile> = {
  hellshard: {
    game_id: 'hellshard',
    genre: 'Action Roguelite',
    supported_inputs: ['keyboard', 'mouse', 'touch'],
    game_action_ids: ['move', 'jump', 'attack', 'heavy_attack', 'skill', 'dash', 'upgrade_1_2_3', 'pause'],
    bindings: {
      move: 'A / D / Left / Right',
      jump: 'Space / W',
      attack: 'J',
      heavy_attack: 'K',
      skill: 'L',
      dash: 'Shift',
      upgrade_1_2_3: '1 / 2 / 3 hoặc chạm thẻ',
      pause: 'Esc',
    },
    menu_bindings: ['1', '2', '3', 'Enter', 'Click/Tap Card'],
    orientation: 'landscape',
    touch_layout: 'action_platformer',
    has_numeric_choices: true,
    tutorial_summary_vi: 'Di chuyển A/D, nhảy Space, đánh J/K, kỹ năng L, lướt Shift. Khi lên cấp chọn thẻ 1/2/3 bằng chạm trực tiếp hoặc phím số.',
    tutorial_steps: [
      'Chọn 1 trong 4 Vessel bằng chuột/chạm rồi nhấn Enter hoặc chạm vào nút Bắt đầu.',
      'Né đòn bằng Lướt (Shift) và thu thập tinh thể XP từ quái vật.',
      'Khi hiện bảng THE SHARD SPEAKS, chọn 1/2/3 bằng ngón tay hoặc phím 1/2/3 để nâng cấp.',
    ],
    touch_actions: [
      { id: 'jump', label: 'Nhảy', key: ' ', code: 'Space', keyCode: 32, accentCls: 'bg-sky-600/90' },
      { id: 'attack', label: 'Đánh (J)', key: 'j', code: 'KeyJ', keyCode: 74, accentCls: 'bg-rose-600/90' },
      { id: 'heavy', label: 'Mạnh (K)', key: 'k', code: 'KeyK', keyCode: 75, accentCls: 'bg-amber-600/90' },
      { id: 'skill', label: 'Kỹ năng (L)', key: 'l', code: 'KeyL', keyCode: 76, accentCls: 'bg-indigo-600/90' },
      { id: 'dash', label: 'Lướt', key: 'Shift', code: 'ShiftLeft', keyCode: 16, accentCls: 'bg-emerald-600/90' },
    ],
    has_dpad: true,
  },
  infernal_ascent: {
    game_id: 'infernal_ascent',
    genre: 'Action RPG',
    supported_inputs: ['keyboard', 'mouse', 'touch'],
    game_action_ids: ['move', 'attack_pointer', 'dash', 'interact_npc', 'inventory', 'stats', 'pause'],
    bindings: {
      move: 'WASD / Arrows',
      attack_pointer: 'Left Click / Tap',
      dash: 'Space',
      interact_npc: 'R',
      inventory: 'E',
      stats: 'L',
    },
    menu_bindings: ['Click', 'Tap', 'E', 'L'],
    orientation: 'landscape',
    touch_layout: 'topdown_arpg',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Chạm NEW GAME trong canvas, đi quanh The Hub bằng D-pad/WASD và nhấn R nói chuyện Chronicler hoặc bước vào cổng hầm ngục.',
    tutorial_steps: [
      'Nhấn NEW GAME trực tiếp trên canvas.',
      'Gặp Chronicler (phím R) hoặc ghé Cửa hàng / Đài hồi máu.',
      'Vào cổng hầm ngục và mở túi đồ (E) trang bị vũ khí mới.',
    ],
    touch_actions: [
      { id: 'dash', label: 'Lướt (Space)', key: ' ', code: 'Space', keyCode: 32, accentCls: 'bg-emerald-600/90' },
      { id: 'interact', label: 'Nói chuyện (R)', key: 'r', code: 'KeyR', keyCode: 82, accentCls: 'bg-sky-600/90' },
      { id: 'inventory', label: 'Túi đồ (E)', key: 'e', code: 'KeyE', keyCode: 69, accentCls: 'bg-amber-600/90' },
      { id: 'stats', label: 'Chỉ số (L)', key: 'l', code: 'KeyL', keyCode: 76, accentCls: 'bg-indigo-600/90' },
    ],
    has_dpad: true,
  },
  embervale: {
    game_id: 'embervale',
    genre: 'Interactive Story',
    supported_inputs: ['keyboard', 'touch'],
    game_action_ids: ['move', 'talk_sword', 'use_item', 'menu', 'audio_toggle'],
    bindings: { move: 'Arrows / WASD', talk_sword: 'Z / Space', use_item: 'X', menu: 'Enter', audio_toggle: 'M' },
    menu_bindings: ['Z', 'Enter', 'Tap'],
    orientation: 'landscape',
    touch_layout: 'story_adventure',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Đi lên phía bắc vào làng Brookhollow, nhấn Z để trò chuyện với Elder và nhận kiếm.',
    tutorial_steps: [
      'Bấm Enter hoặc chạm Z để bắt đầu hành trình.',
      'Di chuyển dọc đường đá về phía bắc để nói chuyện với dân làng.',
      'Đọc hội thoại tiếng Anh và mở thử thách ZopaQuest.',
    ],
    touch_actions: [
      { id: 'talk', label: 'Kiếm / Nói (Z)', key: 'z', code: 'KeyZ', keyCode: 90, accentCls: 'bg-emerald-600/90' },
      { id: 'item', label: 'Vật phẩm (X)', key: 'x', code: 'KeyX', keyCode: 88, accentCls: 'bg-sky-600/90' },
      { id: 'menu', label: 'Menu (Enter)', key: 'Enter', code: 'Enter', keyCode: 13, accentCls: 'bg-amber-600/90' },
    ],
    has_dpad: true,
  },
  stolen_sword: {
    game_id: 'stolen_sword',
    genre: 'Platformer',
    supported_inputs: ['keyboard', 'touch'],
    game_action_ids: ['move_left_right', 'climb_ladder', 'jump', 'pause'],
    bindings: { move: 'Left / Right', climb: 'Up / Down', jump: 'Space', pause: 'P' },
    menu_bindings: ['Space', 'Enter', 'Tap'],
    orientation: 'landscape',
    touch_layout: 'action_platformer',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Chạy Trái/Phải, leo thang Lên/Xuống và bấm Space để nhảy qua các tầng tháp.',
    tutorial_steps: ['Dùng Trái/Phải hoặc D-pad để chạy quanh tháp.', 'Nhấn Space để bật nhảy vượt vực thẳm và leo thang lên đỉnh.'],
    touch_actions: [
      { id: 'jump', label: 'Nhảy (Space)', key: ' ', code: 'Space', keyCode: 32, accentCls: 'bg-sky-600/90' },
    ],
    has_dpad: true,
  },
  canvas_td: {
    game_id: 'canvas_td',
    genre: 'Tower Defense',
    supported_inputs: ['mouse', 'touch', 'keyboard'],
    game_action_ids: ['select_tower', 'place_upgrade_tap', 'next_wave', 'pause'],
    bindings: { place_upgrade_tap: 'Click / Tap Map', next_wave: 'Space / UI Button' },
    menu_bindings: ['Click', 'Tap'],
    orientation: 'landscape',
    touch_layout: 'pointer_grid',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Chạm trực tiếp trên bản đồ để đặt và nâng cấp tháp canh giữa các đợt quái.',
    tutorial_steps: ['Chọn loại tháp phòng thủ ở thanh công cụ và chạm vào ô xây trên bản đồ.', 'Trả lời câu hỏi ZopaQuest giữa wave để tăng tài nguyên.'],
    touch_actions: [],
    has_dpad: false,
  },
  out_run_racer: {
    game_id: 'out_run_racer',
    genre: 'Racing',
    supported_inputs: ['keyboard', 'touch'],
    game_action_ids: ['steer_left', 'steer_right', 'accelerate', 'brake'],
    bindings: { steer: 'Left / Right / A / D', accelerate: 'Up / W', brake: 'Down / S' },
    menu_bindings: ['Enter', 'Tap'],
    orientation: 'landscape',
    touch_layout: 'racing_wheel',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Điều khiển vô lăng Trái/Phải và Ga/Phanh bằng bàn phím hoặc nút cảm ứng tốc độ cao.',
    tutorial_steps: ['Giữ nút Ga (Lên) để tăng tốc qua các khúc cua.', 'Lách xe qua đối thủ và nghe chỉ dẫn đường đua.'],
    touch_actions: [
      { id: 'accel', label: 'Ga (↑)', key: 'ArrowUp', code: 'ArrowUp', keyCode: 38, accentCls: 'bg-emerald-600/90' },
      { id: 'brake', label: 'Phanh (↓)', key: 'ArrowDown', code: 'ArrowDown', keyCode: 40, accentCls: 'bg-rose-600/90' },
    ],
    has_dpad: true,
  },
  black_hole_square: {
    game_id: 'black_hole_square',
    genre: 'Puzzle & Hidden Objects',
    supported_inputs: ['keyboard', 'mouse', 'touch'],
    game_action_ids: ['move_slide', 'undo', 'reset_level'],
    bindings: { move_slide: 'WASD / Arrows / Swipe', undo: 'Z', reset: 'R' },
    menu_bindings: ['Tap', 'Enter'],
    orientation: 'any',
    touch_layout: 'pointer_grid',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Đẩy khối vào đúng hố đen bằng phím mũi tên hoặc nút D-pad/vuốt cảm ứng.',
    tutorial_steps: ['Di chuyển khối vuông quanh bẫy trọng lực.', 'Nhấn Z để đi lại bước vừa rồi hoặc R để chơi lại màn.'],
    touch_actions: [
      { id: 'undo', label: 'Hoàn tác (Z)', key: 'z', code: 'KeyZ', keyCode: 90, accentCls: 'bg-amber-600/90' },
      { id: 'reset', label: 'Làm lại (R)', key: 'r', code: 'KeyR', keyCode: 82, accentCls: 'bg-indigo-600/90' },
    ],
    has_dpad: true,
  },
  last_spartan: {
    game_id: 'last_spartan',
    genre: 'Survival & Crafting',
    supported_inputs: ['keyboard', 'mouse', 'touch'],
    game_action_ids: ['move', 'aim_strike', 'roll_dodge', 'craft_upgrade'],
    bindings: { move: 'WASD / Arrows', strike: 'Click / Space', dodge: 'Shift' },
    menu_bindings: ['Click', 'Tap', 'Space'],
    orientation: 'landscape',
    touch_layout: 'topdown_arpg',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Sinh tồn giữa vòng vây, thu thập nguyên liệu và rèn trang bị chống lại đợt tấn công.',
    tutorial_steps: ['Di chuyển linh hoạt và chém lướt để tránh bị bao vây.', 'Nhặt nguyên liệu để chế tạo nâng cấp sinh tồn.'],
    touch_actions: [
      { id: 'strike', label: 'Tấn công (Space)', key: ' ', code: 'Space', keyCode: 32, accentCls: 'bg-rose-600/90' },
      { id: 'dodge', label: 'Né đòn (Shift)', key: 'Shift', code: 'ShiftLeft', keyCode: 16, accentCls: 'bg-emerald-600/90' },
    ],
    has_dpad: true,
  },
  farm_simulator: {
    game_id: 'farm_simulator',
    genre: 'Farming Simulator',
    supported_inputs: ['mouse', 'touch', 'keyboard'],
    game_action_ids: ['select_seed', 'plant_water_harvest', 'trade_market'],
    bindings: { interact: 'Click / Tap Tile', hotbar: '1-5 / Tap Toolbar' },
    menu_bindings: ['Click', 'Tap'],
    orientation: 'any',
    touch_layout: 'pointer_grid',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Chạm trực tiếp vào ô đất để gieo hạt, tưới nước, thu hoạch và giao dịch nông sản bằng tiếng Anh.',
    tutorial_steps: ['Chọn hạt giống hoặc công cụ và chạm lên ô đất.', 'Thu hoạch mùa vụ để mở thử thách từ vựng nông trại.'],
    touch_actions: [],
    has_dpad: false,
  },
  rapscallion: {
    game_id: 'rapscallion',
    genre: 'Card Battle',
    supported_inputs: ['mouse', 'touch', 'keyboard'],
    game_action_ids: ['select_card', 'play_card', 'end_turn', 'inspect_keyword'],
    bindings: { play_card: 'Click / Tap Card', end_turn: 'Space / Tap Button' },
    menu_bindings: ['Click', 'Tap'],
    orientation: 'any',
    touch_layout: 'card_tactics',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Chạm chọn lá bài phép/vũ khí để công phá quái vật hầm ngục và đọc hiểu hiệu ứng bài.',
    tutorial_steps: ['Đọc chỉ số sát thương & hiệu ứng bằng tiếng Anh trên mỗi lá bài.', 'Chạm vào lá bài muốn đánh và theo dõi lượt phản công.'],
    touch_actions: [],
    has_dpad: false,
  },
  neon_noodle_stall: {
    game_id: 'neon_noodle_stall',
    genre: 'Cooking Simulator',
    supported_inputs: ['mouse', 'touch', 'keyboard'],
    game_action_ids: ['read_order', 'pick_ingredient', 'cook_serve'],
    bindings: { cook: 'Click / Tap Ingredients', serve: 'Tap Order / Bowl' },
    menu_bindings: ['Click', 'Tap'],
    orientation: 'any',
    touch_layout: 'pointer_grid',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Đọc order tiếng Anh của thực khách, chọn đúng nguyên liệu, chế biến và phục vụ đúng món.',
    tutorial_steps: ['Đọc kỹ yêu cầu món mì & topping trên phiếu order.', 'Chạm chọn nguyên liệu và hoàn thành đơn nhanh để ghi điểm.'],
    touch_actions: [],
    has_dpad: false,
  },
  finger_dancer: {
    game_id: 'finger_dancer',
    genre: 'Rhythm & Music',
    supported_inputs: ['keyboard', 'touch'],
    game_action_ids: ['lane_1', 'lane_2', 'lane_3', 'lane_4', 'pause'],
    bindings: { lanes: 'D / F / J / K hoặc chạm 4 làn nhịp' },
    menu_bindings: ['Click', 'Tap', 'Space'],
    orientation: 'any',
    touch_layout: 'rhythm_lanes',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Chạm trực tiếp hoặc gõ phím D-F-J-K đúng nhịp nốt nhạc rơi xuống.',
    tutorial_steps: ['Chọn bài hát trên giao diện và căn chuẩn nốt vào vạch nhịp.', 'Giữ combo nhịp điệu để mở thử thách từ vựng âm nhạc.'],
    touch_actions: [
      { id: 'l1', label: 'D', key: 'd', code: 'KeyD', keyCode: 68, accentCls: 'bg-rose-600/90' },
      { id: 'l2', label: 'F', key: 'f', code: 'KeyF', keyCode: 70, accentCls: 'bg-amber-600/90' },
      { id: 'l3', label: 'J', key: 'j', code: 'KeyJ', keyCode: 74, accentCls: 'bg-sky-600/90' },
      { id: 'l4', label: 'K', key: 'k', code: 'KeyK', keyCode: 75, accentCls: 'bg-emerald-600/90' },
    ],
    has_dpad: false,
  },
};

export function resolveGameControlProfile(gameId: string): ZopaGameControlProfile {
  return (
    GAME_CONTROL_PROFILES[gameId] || {
      ...DEFAULT_PROFILE,
      game_id: gameId,
    }
  );
}
