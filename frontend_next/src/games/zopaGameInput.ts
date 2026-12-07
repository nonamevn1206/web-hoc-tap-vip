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
  hexgl: {
    game_id: 'hexgl',
    genre: '3D Sci-Fi Racing',
    supported_inputs: ['keyboard', 'touch'],
    game_action_ids: ['steer_left', 'steer_right', 'accelerate', 'air_brake'],
    bindings: { steer: 'Left / Right / A / D', accelerate: 'Up / W / Touch' },
    menu_bindings: ['Click', 'Tap'],
    orientation: 'landscape',
    touch_layout: 'racing_wheel',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Lái phi thuyền 3D nghiêng mình qua khúc cua neon, giữ ga và mở khóa thử thách từ vựng tốc độ.',
    tutorial_steps: ['Bấm Start -> Click/Touch để vào đường đua 3D.', 'Dùng phím Mũi tên hoặc A/D bẻ lái phi thuyền.', 'Hoàn thành vòng đua để mở ZopaQuest tiếng Anh.'],
    touch_actions: [
      { id: 'accel', label: 'Tăng tốc (↑)', key: 'ArrowUp', code: 'ArrowUp', keyCode: 38, accentCls: 'bg-emerald-600/90' },
      { id: 'brake_l', label: 'Phanh trái (A)', key: 'a', code: 'KeyA', keyCode: 65, accentCls: 'bg-sky-600/90' },
      { id: 'brake_r', label: 'Phanh phải (D)', key: 'd', code: 'KeyD', keyCode: 68, accentCls: 'bg-amber-600/90' },
    ],
    has_dpad: true,
  },
  server_survival: {
    game_id: 'server_survival',
    genre: '3D Cloud Defense',
    supported_inputs: ['mouse', 'touch', 'keyboard'],
    game_action_ids: ['place_service', 'link_traffic', 'demolish', 'speed_toggle'],
    bindings: { interact: 'Click / Tap Grid', tools: 'V (Select) • C (Link) • X (Delete)' },
    menu_bindings: ['Click', 'Tap'],
    orientation: 'landscape',
    touch_layout: 'pointer_grid',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Đặt GeoDNS, CDN, Firewall và Server 3D để định tuyến traffic thật và chặn tấn công DDoS.',
    tutorial_steps: ['Chạm START SURVIVAL rồi chọn công cụ ở thanh dưới.', 'Nối tuyến từ Traffic Source qua Firewall / Server.', 'Đọc thuật ngữ Cloud tiếng Anh và trả lời ZopaQuest.'],
    touch_actions: [],
    has_dpad: false,
  },
  astray: {
    game_id: 'astray',
    genre: '3D Marble Maze',
    supported_inputs: ['keyboard', 'touch'],
    game_action_ids: ['roll_up', 'roll_down', 'roll_left', 'roll_right'],
    bindings: { roll: 'Arrow Keys / WASD / D-pad' },
    menu_bindings: ['Arrows', 'D-pad'],
    orientation: 'landscape',
    touch_layout: 'topdown_arpg',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Lăn viên bi vật lý 3D vượt qua các bức tường gạch mê cung để tìm đường ra ánh sáng.',
    tutorial_steps: ['Dùng D-pad hoặc phím mũi tên tạo lực lăn cho viên bi.', 'Tìm điểm thoát màu xanh ở cuối mê cung.'],
    touch_actions: [],
    has_dpad: true,
  },
  tower_bloxx: {
    game_id: 'tower_bloxx',
    genre: 'City Tower Arcade',
    supported_inputs: ['mouse', 'touch', 'keyboard'],
    game_action_ids: ['drop_block', 'restart'],
    bindings: { drop: 'Click / Tap / Space' },
    menu_bindings: ['Click', 'Tap', 'Space'],
    orientation: 'any',
    touch_layout: 'pointer_grid',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Canh chuẩn nhịp cần cẩu đung đưa và chạm màn hình hoặc Space để thả chồng từng tầng nhà thật thẳng.',
    tutorial_steps: ['Nhấn nút Start ở màn hình chào.', 'Chạm đúng lúc tầng nhà ở chính giữa mái dưới để đạt combo hoàn hảo.'],
    touch_actions: [
      { id: 'drop', label: 'Thả tầng (Space)', key: ' ', code: 'Space', keyCode: 32, accentCls: 'bg-sky-600/90' },
    ],
    has_dpad: false,
  },
  radius_raid: {
    game_id: 'radius_raid',
    genre: 'Neon Space Shooter',
    supported_inputs: ['keyboard', 'mouse', 'touch'],
    game_action_ids: ['thrust_move', 'aim_fire', 'pause'],
    bindings: { move: 'WASD / Arrows / D-pad', fire: 'Mouse / Hold Click', pause: 'P' },
    menu_bindings: ['Click', 'Tap'],
    orientation: 'landscape',
    touch_layout: 'topdown_arpg',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Lái phi thuyền neon né hạm đội địch và nhắm bắn bằng chuột hoặc cảm ứng.',
    tutorial_steps: ['Nhấn PLAY trên màn hình.', 'Di chuyển bằng D-pad / WASD và nhắm bắn toàn hướng.'],
    touch_actions: [
      { id: 'fire', label: 'Bắn (Space)', key: ' ', code: 'Space', keyCode: 32, accentCls: 'bg-rose-600/90' },
    ],
    has_dpad: true,
  },
  chess_ai: {
    game_id: 'chess_ai',
    genre: 'Board Strategy',
    supported_inputs: ['mouse', 'touch'],
    game_action_ids: ['drag_piece', 'select_depth'],
    bindings: { move_piece: 'Drag Piece / Touch Square' },
    menu_bindings: ['Drag', 'Tap'],
    orientation: 'any',
    touch_layout: 'pointer_grid',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Kéo thả quân cờ trắng để đối đầu trí tuệ nhân tạo Minimax và tùy chọn độ sâu tính toán.',
    tutorial_steps: ['Kéo quân cờ trắng tới ô hợp lệ để khai cuộc.', 'Quan sát số thế cờ AI đánh giá và đọc thuật ngữ cờ vua tiếng Anh.'],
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
  puzzle_2048: {
    game_id: 'puzzle_2048',
    genre: 'Tile Strategy',
    supported_inputs: ['keyboard', 'touch'],
    game_action_ids: ['slide_tiles', 'new_game'],
    bindings: { slide: 'Arrow Keys / WASD / Swipe / D-pad' },
    menu_bindings: ['Swipe', 'Arrows'],
    orientation: 'any',
    touch_layout: 'pointer_grid',
    has_numeric_choices: false,
    tutorial_summary_vi: 'Vuốt 4 hướng hoặc nhấn phím mũi tên để gộp các ô số giống nhau tiến tới 2048.',
    tutorial_steps: ['Vuốt trực tiếp trên bảng 4x4 hoặc bấm D-pad.', 'Gộp cặp số giống nhau và mở khóa ZopaQuest toán – logic tiếng Anh.'],
    touch_actions: [],
    has_dpad: true,
  },
  zopa_sky_voyage: {
    game_id: 'zopa_sky_voyage',
    genre: 'Word-Gate Flyer',
    supported_inputs: ['mouse', 'touch', 'keyboard'],
    game_action_ids: ['flap', 'lane_1', 'lane_2', 'mute'],
    bindings: { flap: 'Space / Click / Tap', lane_1: '1 (Cổng trên)', lane_2: '2 (Cổng dưới)', mute: 'M' },
    menu_bindings: ['Click', 'Tap', 'Space'],
    orientation: 'landscape',
    touch_layout: 'action_platformer',
    has_numeric_choices: true,
    tutorial_summary_vi: 'Chạm hoặc nhấn Space để Zopa lượn qua cổng từ vựng/ngữ pháp tiếng Anh chính xác.',
    tutorial_steps: ['Nghe phát âm hoặc đọc gợi ý trên thanh kính trên cùng.', 'Lượn vào cổng tiếng Anh đúng (hoặc bấm 1/2) để nhận khiên combo và XP.'],
    touch_actions: [
      { id: 'flap', label: 'Lượn lên (Space)', key: ' ', code: 'Space', keyCode: 32, accentCls: 'bg-sky-600/90' },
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
