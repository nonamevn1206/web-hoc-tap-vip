"""FastAPI routers (/api/v25/gamehub & hardened /api/v24/gamehub) for Zopalish V25.0 verified open-source games.

All legacy games are permanently retired (410 Gone); preserves read-only legacy XP history separately,
enforces server-signed HMAC session nonces, idempotent event_id deduplication, and minimum gameplay telemetry thresholds.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import time
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_MANIFEST_PATH = PROJECT_ROOT / "frontend_next" / "dist" / "games" / "NEW_GAME_MANIFEST.json"
MANIFEST_PATH = PROJECT_ROOT / "frontend_next" / "public" / "games" / "NEW_GAME_MANIFEST.json"

router = APIRouter(prefix="/api/v24/gamehub", tags=["zopagamehub"])
router_v25 = APIRouter(prefix="/api/v25/gamehub", tags=["zopagamehub-v25"])

_cloud_db: Any = None
_resolve_user_id: Callable[[Request], str] | None = None

_RETIRED_LEGACY_GAME_IDS: frozenset[str] = frozenset(
    {
        "neverwell_moor",
        "gothicvania_cemetery",
        "lexicon_hollow",
        "aether_village",
        "typeemup",
        "word_sokoban",
        "memory_safari",
        "typeblaster",
        "blob_knight",
        "arcade_memory",
        "arcade_sentence",
        "arcade_spelling",
        "arcade_listening",
        "odyssey",
        "typing_rush",
        "sentence_builder",
        "spelling_kingdom",
        "english_life",
        "listening_adventure",
        "little_explorers",
    }
)

_QUEST_BANK: dict[str, list[dict[str, Any]]] = {
    "hellshard": [
        {
            "id": "hs_q1_vessel",
            "cefr": "B1",
            "title_en": "Awaken at Cinder Cemetery",
            "objective_en": "Select one of the 4 Vessels, descend into Cinder Cemetery, and defeat your first skeletons.",
            "objective_vi": "Chọn 1 trong 4 lớp nhân vật, tiến vào Cinder Cemetery và hạ gục nhóm quái đầu tiên.",
            "clue_en": "Notice the Vessel stats: Vitality, Swiftness, Resonance and Glacial Snare.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "vessel", "ipa": "/ˈves.əl/", "vi": "chiến binh chứa sức mạnh"},
                {"word": "resilient", "ipa": "/rɪˈzɪl.jənt/", "vi": "kiên cường"},
                {"word": "warden", "ipa": "/ˈwɔː.dən/", "vi": "người canh giữ"},
            ],
            "reward_xp": 35,
        },
        {
            "id": "hs_q2_cathedral",
            "cefr": "B2",
            "title_en": "Claim the First Hellshard",
            "objective_en": "Collect XP crystals, activate an upgrade, and survive combat to confront Mourning Maw.",
            "objective_vi": "Thu thập tinh thể XP, mở khóa nâng cấp và đối đầu trùm Mourning Maw.",
            "clue_en": "Use Shift (Dash) for i-frames when Mourning Maw telegraphs a sweep.",
            "min_play_sec": 12,
            "min_actions": 8,
            "vocab": [
                {"word": "shard", "ipa": "/ʃɑːd/", "vi": "mảnh vỡ"},
                {"word": "cathedral", "ipa": "/kəˈθiː.drəl/", "vi": "đại giáo đường"},
                {"word": "oblivion", "ipa": "/əˈblɪv.i.ən/", "vi": "sự lãng quên"},
            ],
            "reward_xp": 50,
        },
    ],
    "infernal_ascent": [
        {
            "id": "ia_q1_chronicler",
            "cefr": "A2",
            "title_en": "Speak with the Chronicler",
            "objective_en": "Explore The Hub town, visit the Healing Fountain, and interact with the Chronicler or Shopkeeper.",
            "objective_vi": "Khám phá thị trấn The Hub, thăm Đài hồi máu và trò chuyện cùng Chronicler hoặc Cửa hàng.",
            "clue_en": "Move with WASD and press R near NPCs or glowing portals in The Hub.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "chronicler", "ipa": "/ˈkrɒn.ɪ.klər/", "vi": "người chép sử"},
                {"word": "fountain", "ipa": "/ˈfaʊn.tɪn/", "vi": "đài phun nước"},
                {"word": "inventory", "ipa": "/ˈɪn.vən.tər.i/", "vi": "túi đồ"},
            ],
            "reward_xp": 30,
        },
        {
            "id": "ia_q2_sin_realm",
            "cefr": "B1",
            "title_en": "Enter the First Sin Realm",
            "objective_en": "Step into one of the seven portals (Wrath, Lust, Greed, etc.), dodge traps, and loot gear.",
            "objective_vi": "Bước vào cổng thế giới hầm ngục, né đòn bằng Space và thu thập chiến lợi phẩm.",
            "clue_en": "Press E to equip stronger items and L to allocate level-up stats.",
            "min_play_sec": 12,
            "min_actions": 8,
            "vocab": [
                {"word": "ascend", "ipa": "/əˈsend/", "vi": "leo lên, thăng tiến"},
                {"word": "rarity", "ipa": "/ˈreə.rə.ti/", "vi": "độ hiếm"},
                {"word": "labyrinth", "ipa": "/ˈlæb.ər.ɪnθ/", "vi": "mê cung"},
            ],
            "reward_xp": 45,
        },
    ],
    "embervale": [
        {
            "id": "ev_q1_brookhollow",
            "cefr": "A1",
            "title_en": "Visit Brookhollow & Meet the Elder",
            "objective_en": "Walk from Rua's Meadow into Brookhollow village and talk to the Elder inside the cottage.",
            "objective_vi": "Đi từ Đồng cỏ vào làng Brookhollow và trò chuyện cùng Già làng (Elder).",
            "clue_en": "Follow the stone road north to Brookhollow and press Z or Space to speak with villagers.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "meadow", "ipa": "/ˈmed.əʊ/", "vi": "đồng cỏ"},
                {"word": "village", "ipa": "/ˈvɪl.ɪdʒ/", "vi": "ngôi làng"},
                {"word": "elder", "ipa": "/ˈel.dər/", "vi": "bô lão / già làng"},
            ],
            "reward_xp": 25,
        },
        {
            "id": "ev_q2_verdant_blade",
            "cefr": "A2",
            "title_en": "Claim the Elder's Blade",
            "objective_en": "Receive the Elder's Blade and clear the slimes blocking the forest road toward Hollow Ruins.",
            "objective_vi": "Nhận Thanh kiếm cổ từ Elder và đánh bại slime cản đường tới phế tích Hollow Ruins.",
            "clue_en": "Press Z to swing your sword and M anytime to toggle chiptune audio.",
            "min_play_sec": 10,
            "min_actions": 6,
            "vocab": [
                {"word": "crown", "ipa": "/kraʊn/", "vi": "vương miện"},
                {"word": "ruins", "ipa": "/ˈruː.ɪnz/", "vi": "tàn tích"},
                {"word": "courage", "ipa": "/ˈkʌr.ɪdʒ/", "vi": "lòng can đảm"},
            ],
            "reward_xp": 40,
        },
    ],
}

_DEFAULT_EXPANSION_QUESTS: dict[str, list[dict[str, Any]]] = {
    "hexgl": [
        {
            "id": "hx_q1_circuit",
            "cefr": "A2",
            "title_en": "Clear Lap 1 on Cityscape",
            "objective_en": "Pilot the starship through tight futuristic bends without depleting shield integrity.",
            "objective_vi": "Lái phi thuyền 3D vượt qua các khúc cua neon và hoàn thành vòng đua đầu tiên.",
            "clue_en": "Steer early into sweeping turns using Arrow Keys or A/D air brakes.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "velocity", "ipa": "/vəˈlɒs.ə.ti/", "vi": "vận tốc có hướng"},
                {"word": "circuit", "ipa": "/ˈsɜː.kɪt/", "vi": "vòng đua khép kín"},
                {"word": "trajectory", "ipa": "/trəˈdʒek.tər.i/", "vi": "quỹ đạo bay"},
            ],
            "reward_xp": 35,
        }
    ],
    "server_survival": [
        {
            "id": "sv_q1_cloud",
            "cefr": "B1",
            "title_en": "Deploy Cloud Perimeter & Routing",
            "objective_en": "Place Firewall and Load Balancer nodes to route clean traffic and block DDoS packets.",
            "objective_vi": "Đặt Firewall và Load Balancer 3D để định tuyến truy cập sạch và chặn gói tin độc hại.",
            "clue_en": "Connect GeoDNS -> Firewall -> Storage/Database nodes before increasing RPS speed.",
            "min_play_sec": 6,
            "min_actions": 3,
            "vocab": [
                {"word": "latency", "ipa": "/ˈleɪ.tən.si/", "vi": "độ trễ mạng"},
                {"word": "redundancy", "ipa": "/rɪˈdʌn.dən.si/", "vi": "dự phòng hệ thống"},
                {"word": "throughput", "ipa": "/ˈθruː.pʊt/", "vi": "lưu lượng xử lý"},
            ],
            "reward_xp": 40,
        }
    ],
    "astray": [
        {
            "id": "as_q1_labyrinth",
            "cefr": "A2",
            "title_en": "Navigate Level 1 Labyrinth",
            "objective_en": "Control momentum carefully in the 3D physics maze to guide the marble to the exit.",
            "objective_vi": "Kiểm soát quán tính viên bi trong mê cung gạch 3D và tìm đường tới cổng thoát.",
            "clue_en": "Feather directional inputs gently before narrow 90-degree corners.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "momentum", "ipa": "/məˈmen.təm/", "vi": "động lượng, đà di chuyển"},
                {"word": "labyrinth", "ipa": "/ˈlæb.ə.rɪnθ/", "vi": "mê cung"},
                {"word": "friction", "ipa": "/ˈfrɪk.ʃən/", "vi": "lực ma sát"},
            ],
            "reward_xp": 30,
        }
    ],
    "tower_bloxx": [
        {
            "id": "tb_q1_skyline",
            "cefr": "A1",
            "title_en": "Build a 5-Floor Skyscraper",
            "objective_en": "Drop crane floors cleanly on target to raise a steady 5-story tower.",
            "objective_vi": "Thả chuẩn nhịp 5 tầng nhà thẳng hàng để dựng tòa tháp đầu tiên.",
            "clue_en": "Release when the crane swings past the center of the roof.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "foundation", "ipa": "/faʊnˈdeɪ.ʃən/", "vi": "nền móng công trình"},
                {"word": "skyscraper", "ipa": "/ˈskaɪˌskreɪ.pər/", "vi": "tòa nhà chọc trời"},
                {"word": "balance", "ipa": "/ˈbæl.əns/", "vi": "sự thăng bằng"},
            ],
            "reward_xp": 25,
        }
    ],
    "radius_raid": [
        {
            "id": "rr_q1_starfighter",
            "cefr": "A2",
            "title_en": "Survive Wave 1 Starfighter Swarm",
            "objective_en": "Keep moving across the starfield and clear enemy waves without shield overload.",
            "objective_vi": "Điều khiển phi thuyền neon cơ động và tiêu diệt đội hình địch ở đợt 1.",
            "clue_en": "Strafe around incoming projectiles and collect glowing power-ups.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "starfield", "ipa": "/ˈstɑː.fiːld/", "vi": "vùng không gian đầy sao"},
                {"word": "evade", "ipa": "/ɪˈveɪd/", "vi": "né tránh"},
                {"word": "overload", "ipa": "/ˌəʊ.vəˈləʊd/", "vi": "quá tải"},
            ],
            "reward_xp": 35,
        }
    ],
    "chess_ai": [
        {
            "id": "ch_q1_opening",
            "cefr": "B1",
            "title_en": "Control the Center & Defeat Depth-2",
            "objective_en": "Open with center pawns, develop minor pieces, and outthink the AI.",
            "objective_vi": "Kiểm soát khu trung tâm bàn cờ bằng Tốt/Mã và phản đòn trước thuật toán AI.",
            "clue_en": "Adjust Search Depth to challenge the Minimax alpha-beta engine.",
            "min_play_sec": 6,
            "min_actions": 3,
            "vocab": [
                {"word": "strategy", "ipa": "/ˈstræt.ə.dʒi/", "vi": "chiến lược"},
                {"word": "checkmate", "ipa": "/ˈtʃek.meɪt/", "vi": "chiếu hết"},
                {"word": "capture", "ipa": "/ˈkæp.tʃər/", "vi": "ăn quân cờ"},
            ],
            "reward_xp": 35,
        }
    ],
    "rapscallion": [
        {
            "id": "rp_q1_deck",
            "cefr": "B1",
            "title_en": "Read Card Synergies",
            "objective_en": "Inspect card descriptions carefully and chain attack and shield combos in dungeon battle.",
            "objective_vi": "Đọc kỹ mô tả hiệu ứng bài bằng tiếng Anh để phối hợp công thủ hạ quái.",
            "clue_en": "Read conditional keywords (if, block, draw, discard) before playing your hand.",
            "min_play_sec": 6,
            "min_actions": 3,
            "vocab": [
                {"word": "synergy", "ipa": "/ˈsɪn.ə.dʒi/", "vi": "hiệu ứng cộng hưởng"},
                {"word": "draw", "ipa": "/drɔː/", "vi": "rút bài"},
                {"word": "counter", "ipa": "/ˈkaʊn.tər/", "vi": "phản đòn"},
            ],
            "reward_xp": 35,
        }
    ],
    "puzzle_2048": [
        {
            "id": "p2048_q1_merge",
            "cefr": "A1",
            "title_en": "Forge the 128 Tile",
            "objective_en": "Keep highest-value tiles anchored in one corner and merge ascending powers of two.",
            "objective_vi": "Gom các ô số lớn về một góc cố định để ghép tới ô 128 hoặc cao hơn.",
            "clue_en": "Avoid sliding upward if your largest tile rests in the bottom corner.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "merge", "ipa": "/mɜːdʒ/", "vi": "gộp lại, hợp nhất"},
                {"word": "double", "ipa": "/ˈdʌb.əl/", "vi": "tăng gấp đôi"},
                {"word": "pattern", "ipa": "/ˈpæt.ən/", "vi": "quy luật sắp xếp"},
            ],
            "reward_xp": 25,
        }
    ],
    "zopa_sky_voyage": [
        {
            "id": "zsv_q1_gates",
            "cefr": "A1",
            "title_en": "Clear 4 English Word Gates",
            "objective_en": "Steer Zopa smoothly through matching synonym, listening, and grammar gates in the sky.",
            "objective_vi": "Điều khiển cá heo Zopa bay xuyên qua các cổng từ vựng & nghe tiếng Anh chính xác trên bầu trời.",
            "clue_en": "Listen to the audio cue or read the top banner before steering into the upper or lower gate.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "voyage", "ipa": "/ˈvɔɪ.ɪdʒ/", "vi": "chuyến hải trình / hành trình"},
                {"word": "altitude", "ipa": "/ˈæl.tɪ.tʃuːd/", "vi": "độ cao so với mặt đất"},
                {"word": "resilient", "ipa": "/rɪˈzɪl.jənt/", "vi": "kiên cường, bền bỉ"},
            ],
            "reward_xp": 30,
        }
    ],
    "zopa_wordle_quest": [
        {
            "id": "zwq_q1_deduce",
            "cefr": "B1",
            "title_en": "Decode a 5-Letter CEFR Word",
            "objective_en": "Use the English clue and green/amber letter feedback to solve the 5-letter target word.",
            "objective_vi": "Đọc gợi ý tiếng Anh và suy luận chữ cái để giải mã từ vựng 5 chữ cái.",
            "clue_en": "Green tiles mark exact positions; amber tiles belong elsewhere in the word.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "lucid", "ipa": "/ˈluː.sɪd/", "vi": "rõ ràng, minh mẫn"},
                {"word": "quest", "ipa": "/kwest/", "vi": "hành trình khám phá"},
                {"word": "adapt", "ipa": "/əˈdæpt/", "vi": "thích nghi"},
            ],
            "reward_xp": 35,
        }
    ],
    "zopa_match3_reef": [
        {
            "id": "zm3_q1_blast",
            "cefr": "A2",
            "title_en": "Charge Reef Blast via Vocab",
            "objective_en": "Match 3+ ocean pearls and answer a vocabulary prompt above the board to trigger a Reef Blast.",
            "objective_vi": "Ghép ngọc san hô và trả lời đúng từ vựng phía trên để kích hoạt Reef Blast.",
            "clue_en": "Tap adjacent gems or drag cleanly, then pick the Vietnamese meaning of the target word.",
            "min_play_sec": 6,
            "min_actions": 3,
            "vocab": [
                {"word": "reef", "ipa": "/riːf/", "vi": "rạn san hô"},
                {"word": "thrive", "ipa": "/θraɪv/", "vi": "phát triển mạnh"},
                {"word": "harmony", "ipa": "/ˈhɑː.mə.ni/", "vi": "sự hài hòa"},
            ],
            "reward_xp": 30,
        }
    ],
    "zopa_bubble_words": [
        {
            "id": "zbw_q1_synonym",
            "cefr": "A2",
            "title_en": "Pop Matching English Synonyms",
            "objective_en": "Aim your bubble launcher cleanly to pop synonym clusters matching the top cue.",
            "objective_vi": "Ngắm bắn cụm bóng chứa từ đồng nghĩa tiếng Anh khớp với gợi ý phía trên.",
            "clue_en": "Check both the color and synonym word label (e.g. FAST -> QUICK).",
            "min_play_sec": 6,
            "min_actions": 3,
            "vocab": [
                {"word": "synonym", "ipa": "/ˈsɪn.ə.nɪm/", "vi": "từ đồng nghĩa"},
                {"word": "swift", "ipa": "/swɪft/", "vi": "nhanh chóng"},
                {"word": "bold", "ipa": "/bəʊld/", "vi": "táo bạo, dũng cảm"},
            ],
            "reward_xp": 30,
        }
    ],
    "t_rex_runner": [
        {
            "id": "trex_q1_sprint",
            "cefr": "A1",
            "title_en": "Master the Desert Sprint",
            "objective_en": "Jump cleanly over cacti and adapt as horizon speed rises.",
            "objective_vi": "Nhảy vượt chướng ngại vật xương rồng và giữ nhịp phản xạ.",
            "clue_en": "Tap slightly early as obstacles accelerate.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "sprint", "ipa": "/sprɪnt/", "vi": "chạy nước rút"},
                {"word": "obstacle", "ipa": "/ˈɒb.stə.kəl/", "vi": "chướng ngại vật"},
                {"word": "reflex", "ipa": "/ˈriː.fleks/", "vi": "phản xạ"},
            ],
            "reward_xp": 25,
        }
    ],
    "javascript_tetris": [
        {
            "id": "tet_q1_lines",
            "cefr": "A2",
            "title_en": "Clear Complete Horizontal Rows",
            "objective_en": "Rotate polyominoes cleanly and clear horizontal rows without gaps.",
            "objective_vi": "Xoay khối gạch hợp lý và lấp đầy hàng ngang để ghi điểm.",
            "clue_en": "Reserve one side lane for a 4-line vertical bar.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "rotate", "ipa": "/rəʊˈteɪt/", "vi": "xoay tròn"},
                {"word": "align", "ipa": "/əˈlaɪn/", "vi": "căn thẳng hàng"},
                {"word": "row", "ipa": "/rəʊ/", "vi": "hàng ngang"},
            ],
            "reward_xp": 30,
        }
    ],
    "retro_highway": [
        {
            "id": "rh_q1_apex",
            "cefr": "B1",
            "title_en": "Overtake Highway Traffic",
            "objective_en": "Steer smoothly through hills and sharp curves without colliding with traffic.",
            "objective_vi": "Lái xe mượt qua khúc cua gắt và vượt các xe cùng chiều trên cao tốc.",
            "clue_en": "Ease off gas briefly before tight blind curves.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "overtake", "ipa": "/ˌəʊ.vəˈteɪk/", "vi": "vượt xe"},
                {"word": "accelerate", "ipa": "/əkˈsel.ə.reɪt/", "vi": "tăng tốc"},
                {"word": "curve", "ipa": "/kɜːv/", "vi": "khúc cua"},
            ],
            "reward_xp": 30,
        }
    ],
    "tower_platformer": [
        {
            "id": "tp_q1_climb",
            "cefr": "A2",
            "title_en": "Ascend the Rotating Tower",
            "objective_en": "Collect golden coins and climb ladders up the rotating castle tower.",
            "objective_vi": "Thu thập xu vàng và leo thang lên tầng cao của tòa tháp.",
            "clue_en": "Watch monster patrol timing before stepping onto narrow ledges.",
            "min_play_sec": 6,
            "min_actions": 4,
            "vocab": [
                {"word": "ascend", "ipa": "/əˈsend/", "vi": "leo lên, tiến lên"},
                {"word": "ladder", "ipa": "/ˈlæd.ər/", "vi": "cái thang"},
                {"word": "ledge", "ipa": "/ledʒ/", "vi": "gờ tường / bục đứng"},
            ],
            "reward_xp": 30,
        }
    ],
}

_QUEST_BANK.update(_DEFAULT_EXPANSION_QUESTS)

_ZOPAQUEST_CHALLENGES: list[dict[str, Any]] = [
    {
        "challenge_id": "zq_cond2_sword",
        "games": ["hellshard", "infernal_ascent", "radius_raid"],
        "cefr": "B1",
        "skill": "grammar",
        "prompt_en": "The Ancient Shrine: 'If I had enough gold, I ___ a legendary sword.'",
        "context_vi": "Thử thách mở khóa phần thưởng tại điểm nâng cấp",
        "options": ["will buy", "would buy", "bought", "have bought"],
        "correct_index": 1,
        "explanation_vi": "Câu điều kiện loại 2 giả định trái với hiện tại: If + S + V2/ed, S + would + V nguyên mẫu ('would buy').",
        "tts_word": "legendary",
        "source_provenance": "ZopaQuest Verified Grammar Bank (CEFR B1)",
        "reward_xp": 20,
    },
    {
        "challenge_id": "zq_vocab_resilient",
        "games": ["hellshard", "chess_ai"],
        "cefr": "B2",
        "skill": "vocabulary",
        "prompt_en": "Choose the closest synonym for 'resilient' when your hero survives heavy damage:",
        "context_vi": "Từ vựng hành động & chiến thuật",
        "options": ["fragile", "tough and quick to recover", "invisible", "hesitant"],
        "correct_index": 1,
        "explanation_vi": "'Resilient' nghĩa là kiên cường, nhanh chóng hồi phục sau khó khăn hoặc sát thương.",
        "tts_word": "resilient",
        "source_provenance": "ZopaQuest Verified Vocabulary Bank (CEFR B2)",
        "reward_xp": 20,
    },
    {
        "challenge_id": "zq_td_strategy",
        "games": ["server_survival", "rapscallion"],
        "cefr": "B1",
        "skill": "reading",
        "prompt_en": "System Briefing: 'Unless the firewall ___ configured before peak traffic, packets will overload the server.'",
        "context_vi": "Đọc hiểu vận hành hệ thống & chiến thuật",
        "options": ["is", "are", "was being", "had been"],
        "correct_index": 0,
        "explanation_vi": "Trong mệnh đề điều kiện hiện tại với 'Unless' (= If ... not) + danh từ số ít 'the firewall', dùng hiện tại đơn 'is configured'.",
        "tts_word": "configure",
        "source_provenance": "ZopaQuest Verified Grammar Bank (CEFR B1)",
        "reward_xp": 20,
    },
    {
        "challenge_id": "zq_story_village",
        "games": ["embervale", "infernal_ascent", "astray"],
        "cefr": "A2",
        "skill": "dialogue",
        "prompt_en": "The village Elder asks: 'Could you tell me ___ to the exit gate?'",
        "context_vi": "Hội thoại khám phá & chỉ đường",
        "options": ["where is the gate", "which path leads", "how far is", "what going"],
        "correct_index": 1,
        "explanation_vi": "Mệnh đề danh ngữ sau 'Could you tell me...' không đảo trợ động từ: 'which path leads to the exit gate'.",
        "tts_word": "labyrinth",
        "source_provenance": "ZopaQuest Dialogue Bank (CEFR A2)",
        "reward_xp": 15,
    },
    {
        "challenge_id": "zq_racing_sign",
        "games": ["hexgl", "retro_highway", "t_rex_runner"],
        "cefr": "A2",
        "skill": "reading",
        "prompt_en": "Race Telemetry: 'Sharp hairpin curve ahead — ___ down slightly before entering turn three!'",
        "context_vi": "Chỉ dẫn đường đua & phản xạ tốc độ cao",
        "options": ["slow", "slowing", "slowed", "to slow"],
        "correct_index": 0,
        "explanation_vi": "Câu mệnh lệnh chỉ dẫn trực tiếp bắt đầu bằng động từ nguyên mẫu: 'slow down'.",
        "tts_word": "velocity",
        "source_provenance": "ZopaQuest Action Listening/Reading (CEFR A2)",
        "reward_xp": 15,
    },
    {
        "challenge_id": "zq_puzzle_logic",
        "games": ["puzzle_2048", "tower_bloxx", "javascript_tetris", "zopa_match3_reef"],
        "cefr": "A1",
        "skill": "vocabulary",
        "prompt_en": "In physics and puzzle games, to ___ two matching blocks means joining them into a stronger single piece.",
        "context_vi": "Từ vựng kiến trúc & tư duy logic",
        "options": ["merge", "freeze", "hide", "erase"],
        "correct_index": 0,
        "explanation_vi": "'Merge' nghĩa là gộp hai phần tử giống nhau thành một khối thống nhất.",
        "tts_word": "merge",
        "source_provenance": "ZopaQuest Foundation Bank (CEFR A1)",
        "reward_xp": 15,
    },
    {
        "challenge_id": "zq_sky_adventure",
        "games": ["zopa_sky_voyage", "zopa_wordle_quest", "zopa_bubble_words", "tower_platformer"],
        "cefr": "A1",
        "skill": "context_comprehension",
        "prompt_en": "Flight Tip: 'Keep a steady ___ when moving across obstacles and word gates.'",
        "context_vi": "Từ vựng chuyển động & ngôn ngữ",
        "options": ["rhythm", "rusty hammer", "quietly sleep", "broken pencil"],
        "correct_index": 0,
        "explanation_vi": "'Steady rhythm' nghĩa là nhịp độ ổn định — giúp duy trì kiểm soát chính xác.",
        "tts_word": "altitude",
        "source_provenance": "ZopaQuest Daily Life Bank (CEFR A1)",
        "reward_xp": 15,
    },
]

def _get_active_ids() -> frozenset[str]:
    ids = set(_QUEST_BANK.keys())
    manifest_file = DIST_MANIFEST_PATH if DIST_MANIFEST_PATH.is_file() else MANIFEST_PATH
    if manifest_file.is_file():
        try:
            data = json.loads(manifest_file.read_text(encoding="utf-8"))
            for g in data.get("games") or []:
                gid = str(g.get("id") or "").strip().lower()
                if gid and gid not in _RETIRED_LEGACY_GAME_IDS:
                    ids.add(gid)
        except Exception:
            pass
    return frozenset(ids)


def _hmac_secret() -> bytes:
    sec = os.environ.get("JWT_SECRET", "").strip()
    if sec:
        return sec.encode("utf-8")
    key_file = PROJECT_ROOT / ".cache" / "dev_jwt_secret.key"
    if key_file.is_file():
        return key_file.read_bytes()
    return b"zopalish-v25-local-ephemeral-hmac-key"


def _sign_session_token(uid: str, game_id: str, build_sha: str, exp: int, nonce: str) -> str:
    payload = f"{uid}|{game_id}|{build_sha}|{exp}|{nonce}"
    sig = hmac.new(_hmac_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{exp}.{nonce}.{sig}"


def _verify_session_token(token: str, uid: str, game_id: str) -> dict[str, Any] | None:
    parts = (token or "").strip().split(".")
    if len(parts) != 3:
        return None
    exp_s, nonce, sig = parts
    try:
        exp = int(exp_s)
    except ValueError:
        return None
    if exp < int(time.time()):
        return None
    manifest = _load_manifest()
    game_meta = next((g for g in manifest.get("games", []) if g.get("id") == game_id), {})
    build_sha = str(game_meta.get("commit_sha") or "v25")
    expected_payload = f"{uid}|{game_id}|{build_sha}|{exp}|{nonce}"
    expected_sig = hmac.new(_hmac_secret(), expected_payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    return {"exp": exp, "nonce": nonce, "build_sha": build_sha}


def init_zopagamehub_routes(cloud_db: Any, resolve_user_id: Callable[[Request], str]) -> None:
    global _cloud_db, _resolve_user_id
    _cloud_db = cloud_db
    _resolve_user_id = resolve_user_id


class GameSessionRequest(BaseModel):
    game_id: str = Field(..., min_length=2, max_length=64)


class GameHubEventPayload(BaseModel):
    game_id: str = Field(..., min_length=2, max_length=64)
    event_type: str = Field(default="heartbeat", max_length=48)  # ready | heartbeat | quest_complete | vocab_srs | save
    event_id: str = Field(default="", max_length=128)
    session_token: str = Field(default="", max_length=256)
    cefr: str = Field(default="B1", max_length=16)
    quest_id: str = Field(default="", max_length=64)
    vocab_word: str = Field(default="", max_length=64)
    playtime_sec: float = Field(default=0.0, ge=0.0, le=86400.0)
    actions_count: int = Field(default=0, ge=0, le=1000000)
    canvas_active: bool = Field(default=False)
    save_snapshot: dict[str, Any] = Field(default_factory=dict)


def _uid(request: Request) -> str:
    if _resolve_user_id is not None:
        return str(_resolve_user_id(request))
    return "guest"


def _guard_game_id(game_id: str) -> str:
    gid = (game_id or "").strip().lower()
    if gid in _RETIRED_LEGACY_GAME_IDS:
        raise HTTPException(
            status_code=410,
            detail=f"Legacy game '{gid}' was retired in Zopalish V25.0. Historical XP remains preserved under legacy history.",
        )
    if gid not in _get_active_ids():
        raise HTTPException(status_code=404, detail=f"Unknown or unapproved game_id '{gid}'.")
    return gid


def _load_manifest() -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema": "zopalish-new-game-manifest-v25.0",
        "owner_accepted": 0,
        "active_legacy_games": 0,
        "games": [],
    }
    manifest_file = DIST_MANIFEST_PATH if DIST_MANIFEST_PATH.is_file() else MANIFEST_PATH
    if manifest_file.is_file():
        data = json.loads(manifest_file.read_text(encoding="utf-8"))
    # Strictly filter out any legacy IDs as defense-in-depth
    allowed = _get_active_ids()
    filtered = [
        g for g in (data.get("games") or [])
        if str(g.get("id") or "") in allowed and str(g.get("id") or "") not in _RETIRED_LEGACY_GAME_IDS
    ]
    for g in filtered:
        gid = g.get("id", "")
        g["quests"] = _QUEST_BANK.get(gid, [])
    data["games"] = filtered
    data["active_legacy_games"] = 0
    return data


@router.get("/catalog")
@router_v25.get("/catalog")
async def gamehub_catalog(response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = "public, max-age=300, s-maxage=600, stale-while-revalidate=1800"
    return {"ok": True, **_load_manifest()}


@router_v25.post("/session")
async def create_game_session(payload: GameSessionRequest, request: Request) -> dict[str, Any]:
    gid = _guard_game_id(payload.game_id)
    uid = _uid(request)
    manifest = _load_manifest()
    game_meta = next((g for g in manifest.get("games", []) if g.get("id") == gid), {})
    build_sha = str(game_meta.get("commit_sha") or "v25")
    exp = int(time.time()) + 14400  # 4h play session window
    nonce = secrets.token_hex(12)
    token = _sign_session_token(uid, gid, build_sha, exp, nonce)
    return {
        "ok": True,
        "game_id": gid,
        "build_sha": build_sha,
        "session_token": token,
        "expires_at": exp,
    }


class QuestChallengeVerifyRequest(BaseModel):
    game_id: str = Field(..., min_length=2, max_length=64)
    challenge_id: str = Field(..., min_length=2, max_length=64)
    challenge_token: str = Field(..., min_length=8, max_length=256)
    session_token: str = Field(..., min_length=8, max_length=256)
    event_id: str = Field(..., min_length=4, max_length=128)
    selected_index: int = Field(..., ge=0, le=5)
    playtime_sec: float = Field(default=0.0, ge=0.0, le=86400.0)
    actions_count: int = Field(default=0, ge=0, le=1000000)
    canvas_active: bool = Field(default=False)


def _sign_challenge_token(game_id: str, challenge_id: str, correct_index: int, reward_xp: int, exp: int, nonce: str) -> str:
    payload = f"zq|{game_id}|{challenge_id}|{correct_index}|{reward_xp}|{exp}|{nonce}"
    sig = hmac.new(_hmac_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{exp}.{nonce}.{sig}"


def _verify_challenge_token(token: str, game_id: str, challenge_id: str, correct_index: int, reward_xp: int) -> bool:
    parts = (token or "").strip().split(".")
    if len(parts) != 3:
        return False
    exp_s, nonce, sig = parts
    try:
        exp = int(exp_s)
    except ValueError:
        return False
    if exp < int(time.time()):
        return False
    payload = f"zq|{game_id}|{challenge_id}|{correct_index}|{reward_xp}|{exp}|{nonce}"
    expected_sig = hmac.new(_hmac_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected_sig)


@router_v25.get("/quest-challenge")
async def get_zopaquest_challenge(
    game_id: str = Query(..., min_length=2, max_length=64),
    trigger: str = Query(default="gameplay_milestone", max_length=64),
    mode: str = Query(default="LEARNING", max_length=24),
) -> dict[str, Any]:
    gid = _guard_game_id(game_id)
    pool = [c for c in _ZOPAQUEST_CHALLENGES if gid in c.get("games", [])] or _ZOPAQUEST_CHALLENGES
    pick = secrets.choice(pool)
    exp = int(time.time()) + 1800
    nonce = secrets.token_hex(8)
    ctok = _sign_challenge_token(gid, pick["challenge_id"], int(pick["correct_index"]), int(pick["reward_xp"]), exp, nonce)
    return {
        "ok": True,
        "challenge": {
            "challenge_id": pick["challenge_id"],
            "challenge_token": ctok,
            "trigger": trigger,
            "mode": mode,
            "cefr": pick["cefr"],
            "skill": pick["skill"],
            "prompt_en": pick["prompt_en"],
            "context_vi": pick["context_vi"],
            "options": list(pick["options"]),
            "tts_word": pick.get("tts_word"),
            "source_provenance": pick["source_provenance"],
            "reward_xp": int(pick["reward_xp"]),
        },
    }


@router_v25.post("/quest-challenge/verify")
async def verify_zopaquest_challenge(payload: QuestChallengeVerifyRequest, request: Request) -> dict[str, Any]:
    gid = _guard_game_id(payload.game_id)
    uid = _uid(request)

    if not _verify_session_token(payload.session_token, uid, gid):
        raise HTTPException(status_code=403, detail="Invalid or missing server-signed game session_token.")

    item = next((c for c in _ZOPAQUEST_CHALLENGES if c["challenge_id"] == payload.challenge_id), None)
    if not item:
        raise HTTPException(status_code=404, detail=f"Unknown challenge_id '{payload.challenge_id}'.")

    correct_idx = int(item["correct_index"])
    reward_xp = int(item["reward_xp"])
    if not _verify_challenge_token(payload.challenge_token, gid, payload.challenge_id, correct_idx, reward_xp):
        raise HTTPException(status_code=403, detail="Forged or expired ZopaQuest challenge_token.")

    # Reject fake zero-play / route-mount calls cleanly
    if float(payload.playtime_sec) < 2.0 or int(payload.actions_count) < 1 or not payload.canvas_active:
        raise HTTPException(
            status_code=422,
            detail="ZopaQuest reward requires verified active gameplay (playtime>=2s, actions>=1, canvas_active=True).",
        )

    correct = payload.selected_index == correct_idx
    cur = await get_gamehub_state(request, game_id=gid)
    xp = int(cur.get("xp") or 0)
    completed = list(cur.get("completed_quests") or [])
    completed_events = list(cur.get("completed_events") or [])
    inventory = list(cur.get("inventory") or ["Zopa Lexicon Tome"])
    srs_words = list(cur.get("srs_words") or [])
    save_snap = dict(cur.get("save_snapshot") or {})

    duplicate = payload.event_id in completed_events
    xp_awarded = 0
    if correct and not duplicate:
        xp_awarded = reward_xp
        xp += xp_awarded
        completed_events.append(payload.event_id)
        tts_w = str(item.get("tts_word") or "").strip().lower()
        if tts_w and tts_w not in srs_words:
            srs_words.append(tts_w)

    if _cloud_db is not None and xp_awarded > 0:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        meta = {
            "xp": xp,
            "cefr": item["cefr"],
            "last_event": "zopaquest_verify",
            "playtime_sec": max(float(cur.get("playtime_sec") or 0.0), float(payload.playtime_sec)),
            "completed_quests": completed[-30:],
            "completed_events": completed_events[-80:],
            "inventory": inventory[-30:],
            "srs_words": srs_words[-80:],
            "save_snapshot": save_snap,
        }
        await _cloud_db.execute(
            """
            INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
            VALUES (?, 'gamehub_v25_state', ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
              completed = excluded.completed,
              best_score = excluded.best_score,
              meta_json = excluded.meta_json,
              updated_at = excluded.updated_at
            """,
            (uid, gid, len(completed), xp, json.dumps(meta, ensure_ascii=False), now),
        )

    return {
        "ok": True,
        "correct": correct,
        "correct_index": correct_idx,
        "explanation_vi": item["explanation_vi"],
        "xp": xp,
        "xp_awarded": xp_awarded,
        "idempotent_duplicate": duplicate,
    }


@router_v25.get("/legacy-history")
async def get_legacy_game_history(request: Request) -> dict[str, Any]:
    """Read-only view of preserved legacy XP/progress from retired games."""
    uid = _uid(request)
    if _cloud_db is None:
        return {"ok": True, "total_legacy_xp": 0, "items": []}
    rows = await _cloud_db.query_all(
        "SELECT kind, item_key, completed, best_score, meta_json, updated_at FROM user_progress "
        "WHERE user_id = ? AND kind IN ('gamehub_state', 'game_stats') ORDER BY updated_at DESC",
        (uid,),
    )
    items: list[dict[str, Any]] = []
    total_xp = 0
    for r in rows or []:
        key = str(r.get("item_key") or "").lower()
        if key in _RETIRED_LEGACY_GAME_IDS or r.get("kind") == "game_stats":
            xp_val = int(r.get("best_score") or 0)
            total_xp += xp_val
            items.append(
                {
                    "legacy_id": key,
                    "kind": r.get("kind"),
                    "best_score": xp_val,
                    "completed": int(r.get("completed") or 0),
                    "updated_at": r.get("updated_at") or "",
                    "playable": False,
                    "status": "RETIRED_PRESERVED_READONLY",
                }
            )
    return {"ok": True, "total_legacy_xp": total_xp, "items": items}


@router.get("/state")
@router_v25.get("/state")
async def get_gamehub_state(
    request: Request,
    game_id: str = Query(..., min_length=2, max_length=64),
) -> dict[str, Any]:
    gid = _guard_game_id(game_id)
    uid = _uid(request)
    default_state = {
        "game_id": gid,
        "xp": 0,
        "completed_quests": [],
        "completed_events": [],
        "inventory": ["Zopa Lexicon Tome"],
        "srs_words": [],
        "save_snapshot": {},
        "playtime_sec": 0.0,
        "quests": _QUEST_BANK.get(gid, []),
    }
    if _cloud_db is None:
        return {"ok": True, **default_state}
    row = await _cloud_db.query_one(
        "SELECT best_score, meta_json, updated_at FROM user_progress WHERE user_id = ? AND kind = 'gamehub_v25_state' AND item_key = ?",
        (uid, gid),
    )
    if not row:
        return {"ok": True, **default_state}
    try:
        meta = json.loads(row["meta_json"] or "{}")
    except Exception:
        meta = {}
    return {
        "ok": True,
        "game_id": gid,
        "xp": int(row["best_score"] or meta.get("xp") or 0),
        "completed_quests": list(meta.get("completed_quests") or []),
        "completed_events": list(meta.get("completed_events") or []),
        "inventory": list(meta.get("inventory") or ["Zopa Lexicon Tome"]),
        "srs_words": list(meta.get("srs_words") or []),
        "save_snapshot": dict(meta.get("save_snapshot") or {}),
        "playtime_sec": float(meta.get("playtime_sec") or 0.0),
        "updated_at": row.get("updated_at") or "",
        "quests": _QUEST_BANK.get(gid, []),
    }


@router.post("/event")
@router_v25.post("/event")
async def record_gamehub_event(payload: GameHubEventPayload, request: Request) -> dict[str, Any]:
    gid = _guard_game_id(payload.game_id)
    uid = _uid(request)

    if not _verify_session_token(payload.session_token, uid, gid):
        raise HTTPException(
            status_code=403,
            detail="Invalid or missing server-signed game session_token. Start a verified game session first.",
        )

    cur = await get_gamehub_state(request, game_id=gid)
    xp = int(cur.get("xp") or 0)
    completed = list(cur.get("completed_quests") or [])
    completed_events = list(cur.get("completed_events") or [])
    inventory = list(cur.get("inventory") or ["Zopa Lexicon Tome"])
    srs_words = list(cur.get("srs_words") or [])
    save_snap = dict(cur.get("save_snapshot") or {})
    best_playtime = max(float(cur.get("playtime_sec") or 0.0), float(payload.playtime_sec or 0.0))

    xp_awarded = 0
    duplicate_event = False

    if payload.event_type == "quest_complete":
        if not payload.quest_id or not payload.event_id:
            raise HTTPException(status_code=422, detail="quest_complete requires non-empty quest_id and event_id.")
        quest = next((q for q in _QUEST_BANK.get(gid, []) if q["id"] == payload.quest_id), None)
        if not quest:
            raise HTTPException(status_code=404, detail=f"Quest '{payload.quest_id}' not found for game '{gid}'.")

        min_sec = float(quest.get("min_play_sec") or 5)
        min_act = int(quest.get("min_actions") or 3)
        if float(payload.playtime_sec) < min_sec or int(payload.actions_count) < min_act or not payload.canvas_active:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Insufficient real gameplay proof for quest '{payload.quest_id}': "
                    f"need playtime>={min_sec}s, actions>={min_act}, canvas_active=True."
                ),
            )

        if payload.event_id in completed_events or payload.quest_id in completed:
            duplicate_event = True
        else:
            xp_awarded = int(quest["reward_xp"])
            xp += xp_awarded
            completed.append(payload.quest_id)
            completed_events.append(payload.event_id)
            relic = f"Relic:{payload.quest_id}"
            if relic not in inventory:
                inventory.append(relic)
    elif payload.event_type == "vocab_srs":
        w = (payload.vocab_word or "").strip().lower()
        if not w or len(w) > 48:
            raise HTTPException(status_code=422, detail="Invalid vocab_word for vocab_srs.")
        if w not in srs_words:
            srs_words.append(w)

    if payload.save_snapshot and len(json.dumps(payload.save_snapshot)) <= 16384:
        save_snap.update(payload.save_snapshot)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    meta = {
        "xp": xp,
        "cefr": payload.cefr,
        "last_event": payload.event_type,
        "playtime_sec": round(best_playtime, 1),
        "completed_quests": completed[-30:],
        "completed_events": completed_events[-60:],
        "inventory": inventory[-30:],
        "srs_words": srs_words[-80:],
        "save_snapshot": save_snap,
    }
    if _cloud_db is not None and not duplicate_event:
        await _cloud_db.execute(
            """
            INSERT INTO user_progress(user_id, kind, item_key, completed, best_score, meta_json, updated_at)
            VALUES (?, 'gamehub_v25_state', ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, kind, item_key) DO UPDATE SET
              completed = excluded.completed,
              best_score = excluded.best_score,
              meta_json = excluded.meta_json,
              updated_at = excluded.updated_at
            """,
            (uid, gid, len(completed), xp, json.dumps(meta, ensure_ascii=False), now),
        )
    return {
        "ok": True,
        "game_id": gid,
        "xp": xp,
        "xp_awarded": xp_awarded,
        "idempotent_duplicate": duplicate_event,
        "completed_quests": meta["completed_quests"],
        "inventory": meta["inventory"],
        "srs_words": meta["srs_words"],
        "save_snapshot": meta["save_snapshot"],
    }
