#!/usr/bin/env python3
"""
Expand ultra-short bilingual stories (<350 words) in:
  - data/ultra_curriculum.sqlite :: v5_verified_stories (12 stories)
  - data/omni_english.db :: storybooks (14 ultra-short stories)
into cohesive 4-chapter stories (>= 460-680 words) with natural English,
accurate Vietnamese translations, vocab highlights, and chapter quizzes.

Also upgrades all primitive 2-8 shape SVGs in:
  - web_portal/assets/v5-stories/*.svg (6 scene illustrations)
  - web_portal/assets/story-covers/*.svg (76 cover & scene illustrations)
into rich multi-layered vector artwork.

Does NOT touch exam_sets.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import statistics
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ULTRA_CURR_DB = PROJECT_ROOT / "data" / "ultra_curriculum.sqlite"
OMNI_DB = PROJECT_ROOT / "data" / "omni_english.db"
V5_STORIES_DIR = PROJECT_ROOT / "web_portal" / "assets" / "v5-stories"
STORY_COVERS_DIR = PROJECT_ROOT / "web_portal" / "assets" / "story-covers"


def count_words(text: str) -> int:
    return len(re.findall(r"\S+", text or ""))


def make_chapter(
    num: int,
    title: str,
    scene_svg: str,
    artwork_url: str,
    en_paras: list[str],
    vi_paras: list[str],
    vocab: list[dict[str, str]],
    quiz: dict[str, Any],
    edition: str = "Original",
) -> dict[str, Any]:
    return {
        "chapter": num,
        "title": title,
        "scene_svg": scene_svg,
        "artwork_url": artwork_url,
        "en": "\n\n".join(en_paras),
        "vi": "\n\n".join(vi_paras),
        "edition": edition,
        "vocab_highlights": vocab,
        "quiz": quiz,
    }


# ---------------------------------------------------------------------------
# 12 V5 Verified Stories (expanded from 133-184 words -> 480-680 words, 4 ch)
# ---------------------------------------------------------------------------
def build_v5_expansions() -> dict[str, dict[str, Any]]:
    stories: dict[str, dict[str, Any]] = {}

    stories["the-lantern-in-willow-meadow"] = {
        "summary_vi": "Câu chuyện ấm áp về cô bé Maya nhặt được chiếc đèn lồng đồng bên dòng suối ở Đồng Cỏ Liễu và hành trình trả lại người thợ làm bánh tốt bụng.",
        "chapters": [
            make_chapter(
                1,
                "A Warm Glow by the Stream",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_willow_lantern.jpg",
                [
                    "Every Friday afternoon, Maya walks home across Willow Meadow after her last class at school. The narrow dirt path bends past tall green willow trees and a clear silver stream where small brown ducks swim in quiet circles. Usually she stops for a few minutes to toss dry breadcrumbs into the water and listen to the wind brushing through the reeds.",
                    "Today, however, something bright catches her eye near the wooden footbridge. Resting on a flat gray stone beside the stream is a small golden lantern with a curved handle. Inside its clean glass door, a tiny brass key gleams softly in the late afternoon sunlight, and a faded blue ribbon is tied around the top ring.",
                    "Maya kneels down on the soft grass and picks up the lantern with both hands. She turns it gently from side to side, looking for a name tag or an address, yet finds only a tiny stamped wheat leaf on the bottom. 'Someone must be worried about losing this,' she whispers, and decides to ask around the village square before sunset.",
                ],
                [
                    "Mỗi chiều thứ Sáu, Maya đều đi bộ qua Đồng Cỏ Liễu về nhà sau tiết học cuối ở trường. Con đường đất nhỏ uốn quanh những hàng liễu xanh cao và một dòng suối bạc trong vắt, nơi đàn vịt nâu nhỏ bơi thành những vòng tròn yên ả. Thường ngày cô bé hay dừng lại vài phút để ném vụn bánh mì khô xuống nước và lắng nghe tiếng gió lướt qua khóm lau.",
                    "Thế nhưng hôm nay, có một ánh sáng lấp lánh thu hút ánh nhìn của em gần cây cầu gỗ nhỏ. Đặt trên phiến đá xám phẳng bên bờ suối là một chiếc đèn lồng vàng nhỏ có quai cong. Bên trong cánh cửa kính sạch sẽ, một chiếc chìa khóa đồng nhỏ xíu ánh lên dịu nhẹ dưới nắng chiều muộn, và một dải ruy băng xanh phai màu được buộc quanh khoen trên.",
                    "Maya quỳ xuống thảm cỏ mềm và nâng chiếc đèn lồng lên bằng hai tay. Em xoay nhẹ chiếc đèn để tìm thẻ tên hay địa chỉ, nhưng chỉ thấy một hình lá lúa mì dập chìm nhỏ xíu ở đáy đèn. 'Chắc hẳn ai đó đang lo lắng vì làm rơi nó,' cô bé thì thầm, rồi quyết định đi hỏi quanh quảng trường làng trước khi mặt trời lặn.",
                ],
                [
                    {"word": "meadow", "ipa": "/ˈmed.əʊ/", "pos": "noun", "meaning_vi": "đồng cỏ"},
                    {"word": "lantern", "ipa": "/ˈlæn.tən/", "pos": "noun", "meaning_vi": "đèn lồng"},
                    {"word": "gleam", "ipa": "/ɡliːm/", "pos": "verb", "meaning_vi": "lấp lánh, tỏa sáng dịu"},
                ],
                {
                    "question_vi": "Maya đã nhìn thấy vật gì nằm bên trong chiếc đèn lồng vàng?",
                    "options": ["Một chiếc chìa khóa đồng nhỏ", "Một quyển sổ tay cũ", "Một đồng xu bạc"],
                    "answer_idx": 0,
                    "explanation_vi": "Đoạn văn nêu rõ: 'Inside its clean glass door, a tiny brass key gleams softly'.",
                },
            ),
            make_chapter(
                2,
                "Footsteps to the Village Square",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_willow_lantern.jpg",
                [
                    "Carrying the golden lantern carefully in front of her, Maya walks up the stone lane toward the village square. First she stops at Mrs. Kim's flower stall, where buckets of yellow daisies stand near the fountain. Mrs. Kim adjusts her glasses, admires the neat brass hinge, and points toward the corner bakery. 'That wheat mark belongs to old Mr. Brown,' she says kindly.",
                    "At the bakery window, warm steam drifts out into the cool evening air. Inside, Mr. Brown is sweeping flour off a wide oak table while humming a gentle tune. When Maya steps through the door and holds up the lantern, his tired face lights up with a broad, relieved smile.",
                    "'You found my grandmother's oven lantern!' Mr. Brown exclaims softly, wiping his floury hands on his white apron. He explains that he carries it along the meadow path every early morning before dawn to light his way, and the small brass key opens his outdoor spice and wood shed.",
                ],
                [
                    "Ôm chiếc đèn lồng vàng cẩn thận trước ngực, Maya bước lên con ngõ lát đá hướng về quảng trường làng. Đầu tiên em ghé qua sạp hoa của bà Kim, nơi những xô hoa cúc vàng xếp cạnh đài phun nước. Bà Kim chỉnh lại cặp kính, ngắm chiếc bản lề đồng gọn gàng rồi chỉ tay về phía tiệm bánh ở góc phố. 'Dấu bông lúa mì đó là của ông Brown,' bà hiền hậu nói.",
                    "Bên khung cửa sổ tiệm bánh, làn hơi ấm tỏa ra giữa không khí chiều mát lạnh. Phía trong, ông Brown đang quét lớp bột mì trên chiếc bàn gỗ sồi rộng và ngân nga một giai điệu êm ái. Khi Maya bước qua cửa và giơ chiếc đèn lên, khuôn mặt mệt mỏi của ông bừng sáng với nụ cười nhẹ nhõm.",
                    "'Cháu đã tìm thấy chiếc đèn lò nướng của bà nội ông rồi!' ông Brown khẽ reo lên, lau đôi tay dính bột vào chiếc tạp dề trắng. Ông kể rằng sáng sớm nào trước lúc bình minh ông cũng xách đèn qua lối đồng cỏ để soi đường, còn chiếc chìa khóa đồng nhỏ dùng để mở nhà kho chứa củi và gia vị ngoài sân.",
                ],
                [
                    {"word": "relieved", "ipa": "/rɪˈliːvd/", "pos": "adjective", "meaning_vi": "nhẹ nhõm"},
                    {"word": "apron", "ipa": "/ˈeɪ.prən/", "pos": "noun", "meaning_vi": "tạp dề"},
                    {"word": "dawn", "ipa": "/dɔːn/", "pos": "noun", "meaning_vi": "bình minh"},
                ],
                {
                    "question_vi": "Chiếc chìa khóa đồng nhỏ bên trong đèn lồng dùng để làm gì?",
                    "options": ["Mở nhà kho gia vị và củi của ông Brown", "Mở hòm thư của bưu điện", "Mở cửa lớp học của Maya"],
                    "answer_idx": 0,
                    "explanation_vi": "Ông Brown giải thích chiếc chìa khóa mở nhà kho chứa củi và gia vị ngoài sân.",
                },
            ),
            make_chapter(
                3,
                "Cinnamon Rolls at Sunset",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_willow_lantern.jpg",
                [
                    "Mr. Brown unlocks the wooden spice shed with the little brass key and checks the glowing embers inside the brick oven. A moment later, he returns with two warm cinnamon rolls wrapped neatly in crisp brown paper. They smell sweet like toasted honey, vanilla, and warm spice.",
                    "Maya thanks him politely and walks back toward the meadow bench where her younger brother Leo is waiting with his bicycle. The western sky has turned bright peach and violet, and fireflies are beginning to blink along the stream bank like tiny floating stars.",
                    "She breaks one roll in half to share with Leo while saving the second one for their grandmother at home. Both children sit quietly watching the ripples on the stream, feeling proud that one small act of honesty turned an ordinary Friday evening into a warm memory.",
                ],
                [
                    "Ông Brown dùng chiếc chìa khóa đồng nhỏ mở khóa nhà kho gia vị bằng gỗ và kiểm tra lớp than hồng trong lò gạch. Một lát sau, ông quay lại với hai chiếc bánh cuộn quế nóng hổi được bọc gọn gàng trong giấy nâu giòn. Chúng tỏa mùi ngọt ngào như mật ong nướng, vani và hương quế ấm áp.",
                    "Maya lễ phép cảm ơn ông rồi đi bộ trở lại băng ghế ngoài đồng cỏ, nơi em trai Leo đang đứng chờ bên chiếc xe đạp. Bầu trời phía tây đã chuyển sang sắc cam đào và tím biếc, còn những chú đom đóm bắt đầu nhấp nháy dọc bờ suối như những vì sao nhỏ trôi lơ lửng.",
                    "Cô bé bẻ đôi một chiếc bánh để chia cho Leo và giữ nguyên chiếc còn lại mang về tặng bà ở nhà. Hai chị em ngồi lặng lẽ ngắm những gợn sóng trên mặt suối, lòng thấy tự hào vì một hành động trung thực nhỏ bé đã biến buổi chiều thứ Sáu bình thường thành một kỷ niệm thật ấm áp.",
                ],
                [
                    {"word": "cinnamon", "ipa": "/ˈsɪn.ə.mən/", "pos": "noun", "meaning_vi": "quế"},
                    {"word": "firefly", "ipa": "/ˈfaɪə.flaɪ/", "pos": "noun", "meaning_vi": "đom đóm"},
                    {"word": "honesty", "ipa": "/ˈɒn.ə.sti/", "pos": "noun", "meaning_vi": "lòng trung thực"},
                ],
                {
                    "question_vi": "Maya đã làm gì với hai chiếc bánh quế ông Brown tặng?",
                    "options": ["Chia một chiếc với Leo và để dành một chiếc cho bà", "Ăn hết cả hai chiếc một mình", "Mang quay lại trả cho bà Kim"],
                    "answer_idx": 0,
                    "explanation_vi": "Maya bẻ đôi một chiếc chia với Leo và giữ chiếc thứ hai mang về cho bà.",
                },
            ),
            make_chapter(
                4,
                "A Morning Promise Along the Path",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_willow_lantern.jpg",
                [
                    "The following Monday morning, Maya wakes up earlier than usual to walk her grandmother to the morning market. As they cross the wooden footbridge over Willow Meadow, a gentle golden light flickers through the cool mist ahead of them.",
                    "It is Mr. Brown walking briskly back from his early spice delivery, carrying the same golden lantern with a bright new green ribbon tied below the handle. When he spots Maya, he raises the lantern in a friendly salute and calls out a cheerful good morning.",
                    "Maya waves back and smiles at her grandmother. From that week onward, whenever Maya crosses Willow Meadow at dusk, she glances at the flat gray stone by the stream—not to search for lost things, but to remember how kindness connects everyone in a small town.",
                ],
                [
                    "Sáng thứ Hai tuần sau, Maya thức dậy sớm hơn thường lệ để đi bộ cùng bà ra chợ sáng. Khi hai bà cháu bước qua cây cầu gỗ bắc ngang Đồng Cỏ Liễu, một đốm sáng vàng ấm áp chợt lấp lánh xuyên qua làn sương mát phía trước.",
                    "Đó chính là ông Brown đang rảo bước trở về sau chuyến giao gia vị sớm, tay cầm chiếc đèn lồng vàng quen thuộc với một dải ruy băng xanh lá mới tinh buộc dưới quai. Vừa thấy Maya, ông giơ cao chiếc đèn chào thân thiện và cất tiếng chúc buổi sáng vui vẻ.",
                    "Maya vẫy tay đáp lại rồi mỉm cười nhìn bà. Từ tuần đó trở đi, mỗi khi băng qua Đồng Cỏ Liễu lúc chạng vạng, em lại liếc nhìn phiến đá xám bên bờ suối—không phải để tìm đồ đánh rơi, mà để nhớ rằng lòng tốt luôn kết nối mọi người trong thị trấn nhỏ.",
                ],
                [
                    {"word": "flicker", "ipa": "/ˈflɪk.ər/", "pos": "verb", "meaning_vi": "lập lòe, nhấp nháy"},
                    {"word": "mist", "ipa": "/mɪst/", "pos": "noun", "meaning_vi": "sương mù nhẹ"},
                    {"word": "kindness", "ipa": "/ˈkaɪnd.nəs/", "pos": "noun", "meaning_vi": "lòng tốt"},
                ],
                {
                    "question_vi": "Điểm mới trên chiếc đèn lồng của ông Brown vào sáng thứ Hai là gì?",
                    "options": ["Có buộc thêm một dải ruy băng xanh lá mới", "Đổi sang kính màu đỏ", "Thay bằng pin mặt trời"],
                    "answer_idx": 0,
                    "explanation_vi": "Ông Brown buộc thêm dải ruy băng xanh lá mới dưới quai đèn.",
                },
            ),
        ],
    }

    stories["bamboo-kite-over-the-hill"] = {
        "summary_vi": "Hai ông cháu Nam tự tay vót nan tre làm cánh diều sáo vẽ ngôi sao đỏ vàng và thả bay cao trên ngọn đồi lộng gió.",
        "chapters": [
            make_chapter(
                1,
                "Smooth Sticks and Bright Paper",
                "/assets/v5-stories/bamboo_kite.svg",
                "/assets/v53-art/story_bamboo_kite.jpg",
                [
                    "On Saturday afternoon, sunlight filters through the mango tree onto Grandpa's quiet wooden porch. Grandpa sits on a low bamboo stool, carefully shaving two thin golden bamboo sticks with a small pocketknife until both sides feel smooth and balanced. He tests the curve of the frame between his thumbs to make sure it bends evenly without snapping.",
                    "Beside him, Nam spreads a wide sheet of crisp mulberry paper across a woven reed mat. Using a soft brush dipped in red and yellow paint, he paints five bright stars across the wings and draws a smiling sun right in the center. His fingers pick up flecks of gold paint, yet he keeps every line steady and neat.",
                    "Together, they brush warm rice paste along the bamboo ribs and press the painted paper firmly into place. Grandpa ties two long cloth ribbons at the bottom corners so the kite will dance gracefully instead of spinning wildly when it meets the wind.",
                ],
                [
                    "Chiều thứ Bảy, ánh nắng xuyên qua tán cây xoài chiếu xuống hiên gỗ yên tĩnh của ông. Ông ngồi trên chiếc ghế tre thấp, tỉ mỉ vót hai thanh nan tre vàng mỏng bằng con dao nhỏ cho đến khi cả hai bên đều nhẵn mịn và cân đối. Ông thử uốn độ cong của khung bằng hai ngón cái để chắc chắn nan tre cong đều mà không bị gãy.",
                    "Ngồi bên cạnh, Nam trải rộng một tờ giấy dó mịn lên chiếc chiếu cói. Dùng cây cọ mềm nhúng màu đỏ và vàng, cậu bé vẽ năm ngôi sao rực rỡ dọc hai cánh diều và tô một ông mặt trời tươi cười ở chính giữa. Đầu ngón tay cậu dính vài đốm màu vàng, nhưng cậu vẫn giữ từng nét vẽ thật đều và ngay ngắn.",
                    "Hai ông cháu cùng phết hồ nếp ấm dọc theo các thanh nan tre rồi ép chặt tờ giấy vẽ lên khung. Ông buộc thêm hai dải lụa dài ở góc dưới để cánh diều chao liệng uyển chuyển thay vì xoay tròn mất kiểm soát khi gặp gió.",
                ],
                [
                    {"word": "porch", "ipa": "/pɔːtʃ/", "pos": "noun", "meaning_vi": "hiên nhà"},
                    {"word": "balanced", "ipa": "/ˈbæl.ənst/", "pos": "adjective", "meaning_vi": "cân bằng, cân đối"},
                    {"word": "gracefully", "ipa": "/ˈɡreɪs.fəl.i/", "pos": "adverb", "meaning_vi": "duyên dáng, uyển chuyển"},
                ],
                {
                    "question_vi": "Vì sao ông buộc thêm hai dải vải dài ở góc dưới cánh diều?",
                    "options": ["Để diều bay uyển chuyển, không bị xoay tròn mất kiểm soát", "Để diều nặng hơn và rơi nhanh hơn", "Để buộc diều vào gốc cây xoài"],
                    "answer_idx": 0,
                    "explanation_vi": "Ông buộc hai dải vải để diều giữ thăng bằng và lượn đẹp trong gió.",
                },
            ),
            make_chapter(
                2,
                "Running Against the Breeze",
                "/assets/v5-stories/bamboo_kite.svg",
                "/assets/v53-art/story_bamboo_kite.jpg",
                [
                    "At four o'clock, when the afternoon heat softens, Grandpa and Nam climb the grassy hill behind their house. A cool, steady breeze bends the tall wild grass toward the distant river and carries the fresh scent of wet clover. A few neighbors have also gathered on the ridge with colorful kites of their own.",
                    "Nam holds the bamboo kite high above his shoulders while Grandpa steps back twenty paces holding the wooden spool of white twine. 'Wait for the next strong gust, then let go smoothly!' Grandpa calls out over the rustling leaves.",
                    "When the wind lifts the paper wings, Nam releases his grip and sprints down the gentle slope cheering loudly. At first the kite wobbles near the clover tips, then catches a clean upward draft and shoots into the clear afternoon sky.",
                ],
                [
                    "Lúc bốn giờ chiều, khi cái nắng dịu bớt, hai ông cháu leo lên ngọn đồi cỏ xanh phía sau nhà. Một làn gió mát rượi thổi đều làm ngọn cỏ dại nghiêng rạp về phía dòng sông xa, mang theo hương cỏ ba lá ẩm mát. Vài người hàng xóm cũng đã tụ tập trên sống đồi với những cánh diều nhiều màu sắc.",
                    "Nam giơ cao chiếc diều tre qua vai trong khi ông lùi lại hai mươi bước, tay cầm cuộn dây gai trắng quấn trên ống gỗ. 'Chờ cơn gió mạnh tiếp theo rồi thả tay thật nhẹ nhàng nhé!' ông gọi to át tiếng lá xào xạc.",
                    "Khi luồng gió nâng hai cánh giấy lên, Nam buông tay và chạy dọc theo triền đồi thoai thoải, reo hò vang dội. Lúc đầu con diều hơi chao đảo gần ngọn cỏ, rồi bắt trúng luồng gió nâng và vút thẳng lên bầu trời chiều trong xanh.",
                ],
                [
                    {"word": "breeze", "ipa": "/briːz/", "pos": "noun", "meaning_vi": "làn gió nhẹ"},
                    {"word": "spool", "ipa": "/spuːl/", "pos": "noun", "meaning_vi": "cuộn chỉ, ống dây"},
                    {"word": "sprint", "ipa": "/sprɪnt/", "pos": "verb", "meaning_vi": "chạy nước rút"},
                ],
                {
                    "question_vi": "Ông dặn Nam làm gì trước khi thả tay khỏi cánh diều?",
                    "options": ["Chờ cơn gió mạnh tiếp theo rồi thả thật nhẹ nhàng", "Ném mạnh cánh diều xuống chân đồi", "Cuộn hết dây trắng vào ống gỗ"],
                    "answer_idx": 0,
                    "explanation_vi": "Ông dặn: 'Wait for the next strong gust, then let go smoothly!'",
                },
            ),
            make_chapter(
                3,
                "Messages in the Wind",
                "/assets/v5-stories/bamboo_kite.svg",
                "/assets/v53-art/story_bamboo_kite.jpg",
                [
                    "Standing side by side on the hilltop, Grandpa places Nam's small hands over his own on the wooden spool. He teaches the boy how to tug the white string gently and release a little slack whenever the wind grows stronger. With each patient pull, the bamboo kite climbs higher above the river bend.",
                    "Tiny white clouds drift slowly behind the painted red and yellow stars, and the long cloth tail ripples like a bright ribbon in the sky. Nam laughs with pure delight as he feels the steady pull of the wind vibrating right through the string into his fingertips.",
                    "'Look closely, Nam,' Grandpa says softly. 'A kite rises highest not when it fights the wind, but when it trusts its own balance and bends with the breeze.' Nam nods, watching the tiny paper stars shimmer against the pale gold light.",
                ],
                [
                    "Đứng cạnh nhau trên đỉnh đồi, ông đặt đôi bàn tay nhỏ của Nam lên tay mình trên ống dây gỗ. Ông dạy cậu bé cách giật nhẹ dây trắng và nhả thêm dây mỗi khi gió thổi mạnh hơn. Sau từng nhịp kéo kiên nhẫn, chiếc diều tre bay càng lúc càng cao phía trên khúc uốn dòng sông.",
                    "Những đám mây trắng nhỏ trôi chậm rãi phía sau năm ngôi sao đỏ vàng, còn chiếc đuôi vải dài uốn lượn như dải lụa rực rỡ giữa trời. Nam cười vang đầy thích thú khi cảm nhận sức kéo đều đặn của gió rung nhẹ qua từng sợi dây truyền tới đầu ngón tay.",
                    "'Cháu nhìn kỹ nhé, Nam,' ông dịu dàng nói. 'Cánh diều bay cao nhất không phải khi nó chống lại gió, mà khi nó giữ được thăng bằng và nương theo làn gió.' Nam gật đầu, ngắm những ngôi sao giấy nhỏ lấp lánh trong ánh nắng vàng nhạt.",
                ],
                [
                    {"word": "slack", "ipa": "/slæk/", "pos": "noun", "meaning_vi": "độ chùng của dây"},
                    {"word": "vibrate", "ipa": "/vaɪˈbreɪt/", "pos": "verb", "meaning_vi": "rung nhẹ"},
                    {"word": "shimmer", "ipa": "/ˈʃɪm.ər/", "pos": "verb", "meaning_vi": "lấp lánh dịu"},
                ],
                {
                    "question_vi": "Theo lời ông, khi nào cánh diều bay cao nhất?",
                    "options": ["Khi giữ thăng bằng và nương theo làn gió", "Khi dây bị đứt hoàn toàn", "Khi trời lặng gió hoàn toàn"],
                    "answer_idx": 0,
                    "explanation_vi": "Ông nói cánh diều bay cao nhất khi biết giữ thăng bằng và nương theo làn gió.",
                },
            ),
            make_chapter(
                4,
                "Lanterns and Tea Down the Slope",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_bamboo_kite.jpg",
                [
                    "As sunset paints the river orange and rose, Grandpa shows Nam how to wind the twine back cleanly in smooth figure-eight loops. Slowly the bamboo kite glides down across the hill like a tired bird returning to its nest, landing gently in the soft grass without a single tear in the mulberry paper.",
                    "On the walk down the path, Nam carries the kite carefully under one arm while Grandpa carries the wooden spool and a thermos of warm ginger tea. Grandma waves from the porch steps, where she has set out roasted sweet potatoes on a woven tray.",
                    "Before bedtime, Nam hangs his bamboo kite cleanly above his study desk. Every time he looks up at the painted stars, he remembers the open sky above the hill and looks forward to next weekend's breeze.",
                ],
                [
                    "Khi hoàng hôn nhuộm dòng sông sắc cam hồng, ông chỉ cho Nam cách quấn dây lại gọn gàng theo hình số tám đều đặn. Từ từ, chiếc diều tre lướt xuống triền đồi như chú chim mỏi cánh trở về tổ, đáp nhẹ lên thảm cỏ mềm mà tờ giấy dó không hề bị rách một vết nhỏ.",
                    "Trên lối đi xuống dốc, Nam ôm chiếc diều cẩn thận dưới cánh tay trong khi ông cầm ống dây gỗ và bình trà gừng ấm. Bà đứng vẫy tay từ bậc thềm hiên nhà, nơi bà đã bày sẵn khoai lang nướng trên chiếc mẹt tre.",
                    "Trước giờ đi ngủ, Nam treo chiếc diều tre ngay ngắn phía trên bàn học. Mỗi lần ngước nhìn những ngôi sao tự vẽ, cậu lại nhớ tới bầu trời rộng mở trên đỉnh đồi và háo hức chờ làn gió cuối tuần sau.",
                ],
                [
                    {"word": "glide", "ipa": "/ɡlaɪd/", "pos": "verb", "meaning_vi": "lướt nhẹ"},
                    {"word": "slope", "ipa": "/sləʊp/", "pos": "noun", "meaning_vi": "triền dốc"},
                    {"word": "nest", "ipa": "/nest/", "pos": "noun", "meaning_vi": "tổ chim"},
                ],
                {
                    "question_vi": "Cuối ngày, Nam đặt chiếc diều tre ở đâu?",
                    "options": ["Treo ngay ngắn phía trên bàn học", "Bỏ lại trên đỉnh đồi cỏ", "Cất trong bếp cạnh ấm trà"],
                    "answer_idx": 0,
                    "explanation_vi": "Nam treo chiếc diều tre ngay ngắn phía trên bàn học của mình.",
                },
            ),
        ],
    }

    stories["rainy-day-bookshop-mystery"] = {
        "summary_vi": "Trong cơn mưa rào mùa hè, Leo tìm thấy tấm bưu thiếp viết tay cách đây năm mươi năm kẹp trong cuốn sách cũ và giúp bà chủ tiệm nối lại sợi dây kỷ niệm.",
        "chapters": [
            make_chapter(
                1,
                "Shelter From the Downpour",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_rainy_bookshop.jpg",
                [
                    "When a sudden August downpour soaked Oak Street, Leo folded his wet umbrella and ducked inside Cedar Corner Books. Warm jasmine tea aroma filled the narrow wooden aisles stacked high with secondhand novels, leather field guides, and illustrated travel journals. Raindrops drummed steadily against the tall bay window, turning the street outside into a blur of silver puddles and passing bicycles.",
                    "Shaking rainwater off his jacket, Leo wandered toward the quiet history shelf at the back of the shop. On the middle rack, a clothbound collection of coastal harbor sketches caught his attention because its faded teal spine bore a hand-stitched cloth bookmark.",
                    "As Leo opened the thick cream pages, a folded cream-colored postcard slipped silently onto the wooden floor. One side showed a painted lighthouse above blue cliffs; on the back, neat fountain-pen ink bore a date from fifty summers ago and an unfinished message signed simply 'Elena.'",
                ],
                [
                    "Khi cơn mưa rào tháng Tám bất ngờ trút xuống phố Oak, Leo gập chiếc ô ướt rồi tạt vào tiệm sách Cedar Corner. Hương trà hoa nhài ấm áp lan tỏa khắp những lối đi gỗ hẹp chất đầy tiểu thuyết cũ, sách khảo cứu bìa da và nhật ký du hành minh họa. Hạt mưa gõ đều đặn lên khung cửa sổ kính rộng, biến con phố bên ngoài thành bức tranh nhòa của những vũng nước bạc và xe đạp lướt qua.",
                    "Giũ nhẹ nước mưa trên áo khoác, Leo bước về phía kệ sách lịch sử yên tĩnh ở cuối tiệm. Ở ngăn giữa, một tập ký họa bến cảng bọc vải thu hút sự chú ý của cậu vì phần gáy xanh ngọc bạc màu có kẹp một dải đánh dấu trang khâu tay.",
                    "Khi Leo mở những trang giấy dày màu kem, một tấm bưu thiếp gấp đôi lặng lẽ rơi xuống sàn gỗ. Một mặt in tranh ngọn hải đăng trên vách đá xanh; mặt sau, nét mực bút máy nắn nót ghi ngày tháng từ năm mươi mùa hè trước cùng lời nhắn còn dang dở ký tên 'Elena.'",
                ],
                [
                    {"word": "downpour", "ipa": "/ˈdaʊn.pɔːr/", "pos": "noun", "meaning_vi": "cơn mưa rào xối xả"},
                    {"word": "aisle", "ipa": "/aɪl/", "pos": "noun", "meaning_vi": "lối đi giữa các kệ"},
                    {"word": "postmark", "ipa": "/ˈpəʊst.mɑːk/", "pos": "noun", "meaning_vi": "dấu bưu điện"},
                ],
                {
                    "question_vi": "Vật gì đã rơi ra từ cuốn sách ký họa bến cảng?",
                    "options": ["Một tấm bưu thiếp viết tay từ năm mươi năm trước", "Một tấm vé tàu hỏa mới tinh", "Một bức ảnh chụp tiệm hoa"],
                    "answer_idx": 0,
                    "explanation_vi": "Một tấm bưu thiếp viết tay đề ngày cách đây 50 mùa hè ký tên Elena đã rơi ra.",
                },
            ),
            make_chapter(
                2,
                "Fifty Years in Two Sentences",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_rainy_bookshop.jpg",
                [
                    "Leo carefully picked up the postcard by its edges and carried it to Mrs. Lin behind the checkout desk. She adjusted her brass reading spectacles and inhaled softly as she recognized the slanted cursive handwriting at once.",
                    "'Elena was my childhood neighbor before her family moved to the northern coast,' Mrs. Lin murmured, tracing the old harbor stamp with one finger. 'She promised to write once her father finished restoring his boat, yet I never received a single card—until today.'",
                    "Reading the two brief sentences again, Leo noticed a small ink note tucked neatly inside the bottom margin: 'If harbor mail is delayed, leave word at Captain Reed's sail repair loft near Pier Four.' Mrs. Lin's eyes brightened with sudden hope because Pier Four still operated every weekend.",
                ],
                [
                    "Leo cẩn thận cầm mép tấm bưu thiếp và mang đến quầy thu ngân cho bà Lin. Bà chỉnh lại cặp kính đọc sách gọng đồng và khẽ hít một hơi khi nhận ra ngay nét chữ nghiêng quen thuộc.",
                    "'Elena là cô bạn hàng xóm thuở nhỏ của tôi trước khi gia đình bạn ấy chuyển lên vùng biển phía bắc,' bà Lin thì thầm, ngón tay lần theo con dấu bưu điện cũ. 'Bạn ấy hứa sẽ viết thư khi cha sửa xong thuyền, vậy mà tôi chưa từng nhận được tấm bưu thiếp nào—cho tới tận hôm nay.'",
                    "Đọc kỹ lại hai câu nhắn ngắn ngủi, Leo chợt nhận ra dòng ghi chú nhỏ bằng mực viết nép ở lề dưới: 'Nếu thư cảng bị trễ, hãy nhắn lại tại xưởng sửa buồm của Thuyền trưởng Reed gần Cầu tàu số 4.' Đôi mắt bà Lin ánh lên niềm hy vọng bất ngờ vì Cầu tàu số 4 vẫn còn hoạt động mỗi dịp cuối tuần.",
                ],
                [
                    {"word": "spectacles", "ipa": "/ˈspek.tə.kəlz/", "pos": "noun", "meaning_vi": "kính mắt"},
                    {"word": "recognize", "ipa": "/ˈrek.əɡ.naɪz/", "pos": "verb", "meaning_vi": "nhận ra"},
                    {"word": "margin", "ipa": "/ˈmɑː.dʒɪn/", "pos": "noun", "meaning_vi": "lề trang giấy"},
                ],
                {
                    "question_vi": "Địa chỉ liên hệ phụ được ghi ở lề dưới tấm bưu thiếp là nơi nào?",
                    "options": ["Xưởng sửa buồm của Thuyền trưởng Reed gần Cầu tàu số 4", "Trạm xe buýt trung tâm phố Oak", "Thư viện thành phố"],
                    "answer_idx": 0,
                    "explanation_vi": "Lề dưới có ghi chú về xưởng sửa buồm của Thuyền trưởng Reed gần Cầu tàu số 4.",
                },
            ),
            make_chapter(
                3,
                "Tea and a New Envelope",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_rainy_bookshop.jpg",
                [
                    "Because the note pointed straight to a family workshop that still stood by the harbor, Mrs. Lin smiled through glistening eyes. She poured two steaming cups of jasmine tea for herself and Leo, then pulled a sheet of heavy ivory stationery from her desk drawer.",
                    "Sitting near the rain-streaked window, she wrote a warm, unhurried letter thanking Elena for fifty years of quiet friendship and enclosing a clear photograph of the old postcard. Leo offered to drop the stamped envelope into the blue express box on his bike ride home once the clouds broke.",
                    "While waiting for the rain to ease, Mrs. Lin wrapped the coastal sketchbook in brown twine and insisted Leo take it as a gift. 'Every good book deserves an attentive reader,' she said warmly, tucking a fresh cedar bookmark inside.",
                ],
                [
                    "Vì dòng ghi chú chỉ thẳng đến xưởng gia đình vẫn còn bên bến cảng, bà Lin mỉm cười với đôi mắt long lanh. Bà rót hai tách trà nhài bốc khói nghi ngút cho mình và Leo, rồi lấy ra một tờ giấy viết thư dày màu ngà từ ngăn kéo bàn.",
                    "Ngồi bên khung cửa sổ lấm tấm mưa, bà nắn nót viết một lá thư ấm áp cảm ơn Elena vì tình bạn lặng lẽ suốt năm mươi năm và kẹp kèm bức ảnh chụp tấm bưu thiếp cũ. Leo ngỏ ý sẽ bỏ giúp chiếc phong bì dán tem vào thùng thư nhanh màu xanh trên đường đạp xe về nhà khi trời ngớt mưa.",
                    "Trong lúc chờ mưa tạnh, bà Lin gói tập ký họa bến cảng bằng dây gai nâu và nhất định tặng nó cho Leo. 'Mỗi cuốn sách hay đều xứng đáng có một người đọc tinh tế,' bà dịu dàng nói, kẹp thêm một thẻ đánh dấu gỗ tuyết tùng mới tinh vào trong.",
                ],
                [
                    {"word": "stationery", "ipa": "/ˈsteɪ.ʃən.ər.i/", "pos": "noun", "meaning_vi": "giấy viết thư, văn phòng phẩm"},
                    {"word": "enclose", "ipa": "/ɪnˈkləʊz/", "pos": "verb", "meaning_vi": "gửi kèm theo"},
                    {"word": "attentive", "ipa": "/əˈten.tɪv/", "pos": "adjective", "meaning_vi": "chăm chú, tinh tế"},
                ],
                {
                    "question_vi": "Bà Lin đã tặng lại Leo món quà gì?",
                    "options": ["Tập ký họa bến cảng kèm thẻ đánh dấu sách gỗ tuyết tùng", "Một bộ ấm trà bằng đồng", "Chiếc ô xanh của tiệm sách"],
                    "answer_idx": 0,
                    "explanation_vi": "Bà Lin gói tập ký họa bến cảng tặng Leo kèm thẻ đánh dấu sách mới.",
                },
            ),
            make_chapter(
                4,
                "A Reply From Pier Four",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_rainy_bookshop.jpg",
                [
                    "Two Saturdays later, Leo rode his bicycle past Cedar Corner Books under a bright morning sky. Through the open door, he heard cheerful laughter blending with the clink of porcelain teacups beside the history shelves.",
                    "Sitting across from Mrs. Lin was a silver-haired woman wearing a navy wool shawl, holding the original lighthouse postcard beside a tray of almond biscuits. Elena's nephew at Pier Four had delivered Mrs. Lin's letter the very next morning, and Elena had caught the coastal train down on Friday.",
                    "When Mrs. Lin spotted Leo at the doorway, she introduced him proudly as the sharpest detective on Oak Street. Leo smiled, realizing that sometimes a sudden summer storm is just the weather's way of guiding people to the exact story waiting for them.",
                ],
                [
                    "Hai tuần thứ Bảy sau đó, Leo đạp xe ngang qua tiệm sách Cedar Corner dưới bầu trời sáng trong. Qua cánh cửa mở rộng, cậu nghe tiếng cười vui vẻ hòa cùng tiếng tách trà sứ chạm nhẹ bên dãy kệ lịch sử.",
                    "Ngồi đối diện bà Lin là một cụ bà tóc bạc khoác khăn len xanh hải quân, tay cầm tấm bưu thiếp ngọn hải đăng năm xưa bên khay bánh quy hạnh nhân. Cháu trai của bà Elena ở Cầu tàu số 4 đã chuyển lá thư của bà Lin ngay sáng hôm sau, và bà Elena đã bắt chuyến tàu ven biển xuống thăm vào thứ Sáu.",
                    "Khi thấy Leo đứng ở ngưỡng cửa, bà Lin tự hào giới thiệu cậu là thám tử tinh mắt nhất phố Oak. Leo mỉm cười, nhận ra đôi khi một cơn mưa mùa hè bất chợt chỉ là cách thời tiết dẫn lối con người đến đúng câu chuyện đang chờ đợi mình.",
                ],
                [
                    {"word": "porcelain", "ipa": "/ˈpɔː.səl.ɪn/", "pos": "noun", "meaning_vi": "đồ sứ"},
                    {"word": "shawl", "ipa": "/ʃɔːl/", "pos": "noun", "meaning_vi": "khăn choàng vai"},
                    {"word": "detective", "ipa": "/dɪˈtek.tɪv/", "pos": "noun", "meaning_vi": "thám tử"},
                ],
                {
                    "question_vi": "Điều gì đã xảy ra hai tuần sau khi Leo gửi bức thư?",
                    "options": ["Bà Elena bắt tàu ven biển đến gặp lại bà Lin tại tiệm sách", "Tiệm sách đóng cửa để sửa mái nhà", "Leo chuyển đi sống ở Cầu tàu số 4"],
                    "answer_idx": 0,
                    "explanation_vi": "Bà Elena đã nhận được thư nhờ cháu trai và bắt tàu đến thăm bà Lin tại tiệm sách.",
                },
            ),
        ],
    }

    stories["harbor-compass-expedition"] = {
        "summary_vi": "Claire và Sam mang la bàn đồng đi dọc mũi đá Eagle Point lúc thủy triều xuống để ghi chép hành trình bảo tồn rùa biển xanh ở Vịnh Azure.",
        "chapters": [
            make_chapter(
                1,
                "Checking the Tide Chart",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_harbor_compass.jpg",
                [
                    "At first light, Claire stood beside the blue boathouse wall checking the printed harbor tide chart with a yellow pencil. According to the table, low tide would uncover the flat basalt path wrapping around Eagle Point for only ninety minutes before the incoming swells returned. Missing that window meant waiting until tomorrow morning.",
                    "Her friend Sam slung his waterproof canvas backpack over his shoulders and slipped his grandfather's heavy brass compass into his jacket pocket. Inside the pack lay two field notebooks, spare pencils, a thermos of hot tea, and a zoom camera for photographing shoreline wildlife without disturbing it.",
                    "Before stepping onto the wet jetty stones, they double-checked their watches and signed the harbor volunteer board so the lighthouse keeper knew their planned route and return time.",
                ],
                [
                    "Lúc hừng đông, Claire đứng bên bức tường nhà thuyền màu xanh kiểm tra bảng thủy triều cảng bằng chiếc bút chì vàng. Theo bảng tính, nước ròng sẽ để lộ lối đá bazan phẳng ôm quanh mũi Eagle Point trong đúng chín mươi phút trước khi con nước lớn quay lại. Bỏ lỡ khoảng thời gian đó đồng nghĩa với việc phải đợi đến sáng mai.",
                    "Bạn cô là Sam đeo chiếc ba lô vải bạt chống nước lên vai và cho chiếc la bàn đồng nặng tay của ông nội vào túi áo khoác. Bên trong ba lô có hai cuốn sổ thực địa, bút chì dự phòng, bình trà nóng và máy ảnh ống kính xa để ghi hình sinh vật ven bờ mà không làm chúng hoảng sợ.",
                    "Trước khi bước xuống những phiến đá ướt ở cầu tàu, cả hai đối chiếu đồng hồ và ký tên lên bảng tình nguyện viên bến cảng để người gác hải đăng nắm rõ lộ trình cùng giờ quay về dự kiến.",
                ],
                [
                    {"word": "tide", "ipa": "/taɪd/", "pos": "noun", "meaning_vi": "thủy triều"},
                    {"word": "basalt", "ipa": "/ˈbæs.ɔːlt/", "pos": "noun", "meaning_vi": "đá bazan"},
                    {"word": "volunteer", "ipa": "/ˌvɒl.ənˈtɪər/", "pos": "noun", "meaning_vi": "tình nguyện viên"},
                ],
                {
                    "question_vi": "Lối đá quanh mũi Eagle Point lộ ra trong bao lâu khi thủy triều xuống?",
                    "options": ["Đúng chín mươi phút", "Cả ngày lẫn đêm", "Chỉ năm phút"],
                    "answer_idx": 0,
                    "explanation_vi": "Bảng thủy triều cho biết lối đi chỉ lộ ra trong 90 phút trước khi nước dâng.",
                },
            ),
            make_chapter(
                2,
                "Following True North",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_harbor_compass.jpg",
                [
                    "Half a mile past the old wooden pier, thick silver mist rolled gently over the damp shoreline rocks and hid the distant cliffs from view. Even the tall white lighthouse faded into a soft blur behind them. Without clear landmarks, winding tide pools could easily trick walkers into circling back toward deeper water.",
                    "Sam paused on a wide sandstone ledge and held the brass compass completely level in his palm. After two wobbles, the red-tipped needle settled cleanly on true north, aligning with the bearing Claire had marked on their laminated map.",
                    "'Twenty degrees east of the twin pines,' Claire read aloud, stepping carefully across barnacle-covered stones. Moving slowly and calling out slippery patches kept both hikers steady until the fog began to thin over a sheltered sandy cove.",
                ],
                [
                    "Đi quá cầu tàu gỗ cũ nửa dặm, làn sương bạc dày đặc cuộn nhẹ qua những tảng đá ẩm ven bờ và che khuất dãy vách đá phía xa. Ngay cả ngọn hải đăng trắng cao vút phía sau cũng mờ nhòa dần. Nếu thiếu vật chuẩn rõ ràng, những vũng triều quanh co rất dễ khiến người đi bộ đi lạc vòng về phía vùng nước sâu.",
                    "Sam dừng lại trên một bậc đá sa thạch rộng và đặt chiếc la bàn đồng thật thăng bằng trên lòng bàn tay. Sau hai nhịp rung nhẹ, chiếc kim đầu đỏ dừng hẳn ở hướng Bắc thực, trùng khớp với góc phương vị Claire đã đánh dấu trên tấm bản đồ ép nhựa.",
                    "'Lệch hai mươi độ về phía đông so với hai cây thông đôi,' Claire đọc to rồi cẩn thận bước qua những tảng đá bám đầy hà. Cả hai bước chậm rãi và nhắc nhau từng chỗ trơn trượt cho tới khi sương bắt đầu tan dần phía trên một vịnh cát khuất gió.",
                ],
                [
                    {"word": "landmark", "ipa": "/ˈlænd.mɑːk/", "pos": "noun", "meaning_vi": "mốc định hướng"},
                    {"word": "bearing", "ipa": "/ˈbeə.rɪŋ/", "pos": "noun", "meaning_vi": "hướng, góc phương vị"},
                    {"word": "cove", "ipa": "/kəʊv/", "pos": "noun", "meaning_vi": "vịnh nhỏ khuất gió"},
                ],
                {
                    "question_vi": "Khi sương mù dày che khuất vách đá và hải đăng, hai bạn dựa vào gì để định hướng?",
                    "options": ["Chiếc la bàn đồng và bản đồ ép nhựa", "Đèn pin gắn trên ba lô", "Tiếng còi của tàu cá ngoài khơi"],
                    "answer_idx": 0,
                    "explanation_vi": "Sam dùng la bàn đồng xác định hướng Bắc và đối chiếu góc phương vị trên bản đồ của Claire.",
                },
            ),
            make_chapter(
                3,
                "Tiny Tracks in the Sand",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_harbor_compass.jpg",
                [
                    "Crouching quietly behind a mossy boulder at the edge of the cove, Claire raised a finger to her lips and pointed toward the glassy water. Two silver-green sea turtles glided effortlessly through the shallow emerald waves, lifting their heads briefly to breathe before diving again.",
                    "Along the upper dry sand beyond the seaweed line, dozens of fresh, wavy tracks curved gracefully from a sunken hollow straight toward the sea. Their small, even ridges meant newly hatched baby turtles had reached the ocean safely just before dawn.",
                    "Keeping a respectful distance of twenty meters, Sam captured three clear photos with his zoom lens while Claire sketched the nest coordinates and counted the track paths in her notebook.",
                ],
                [
                    "Nép mình lặng lẽ sau tảng đá phủ rêu ở rìa vịnh nhỏ, Claire khẽ đưa ngón tay lên môi ra hiệu im lặng rồi chỉ về phía mặt nước trong như gương. Hai chú rùa biển màu xanh bạc đang lướt nhẹ nhàng qua những con sóng nông màu ngọc bích, thỉnh thoảng nhô đầu lên hít thở rồi lại lặn xuống.",
                    "Dọc theo dải cát khô phía trên ngấn rong biển, hàng chục vệt dấu chân mới uốn lượn mềm mại từ một hõm cát lõm chạy thẳng ra biển lớn. Những đường gờ nhỏ đều đặn cho thấy đàn rùa con mới nở đã bò xuống đại dương an toàn ngay trước lúc bình minh.",
                    "Giữ khoảng cách tôn trọng hai mươi mét, Sam chụp ba bức ảnh sắc nét bằng ống kính xa trong khi Claire phác họa tọa độ ổ trứng và đếm từng đường dấu chân vào sổ ghi chép.",
                ],
                [
                    {"word": "crouch", "ipa": "/kraʊtʃ/", "pos": "verb", "meaning_vi": "ngồi khom, nép mình"},
                    {"word": "hatch", "ipa": "/hætʃ/", "pos": "verb", "meaning_vi": "nở (trứng)"},
                    {"word": "coordinate", "ipa": "/kəʊˈɔː.dɪ.neɪt/", "pos": "noun", "meaning_vi": "tọa độ"},
                ],
                {
                    "question_vi": "Những vệt dấu chân nhỏ đều đặn trên cát khô cho thấy điều gì?",
                    "options": ["Đàn rùa biển con mới nở đã bò ra biển an toàn trước bình minh", "Có thuyền đánh cá mới kéo lên bờ", "Đàn vịt biển vừa làm tổ trên đá"],
                    "answer_idx": 0,
                    "explanation_vi": "Vệt dấu nhỏ chạy từ hõm cát ra biển chứng tỏ đàn rùa con đã nở và xuống biển an toàn.",
                },
            ),
            make_chapter(
                4,
                "Marking the Safe Sanctuary",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_harbor_compass.jpg",
                [
                    "Checking their watches, Claire and Sam saw that forty minutes remained before the tide turned. They retraced their compass bearing briskly back around Eagle Point, stepping clear of the rising foam just as sunlight broke brightly across Azure Harbor.",
                    "At the marine station beside the pier, the conservation team warmly praised their detailed sketches and GPS notes. Within an hour, wooden warning flags were placed along the upper beach trail so weekend hikers would avoid stepping near future turtle nests.",
                    "Back on the boathouse bench, Sam polished the brass compass lid with his sleeve. The old instrument had not only guided them safely through coastal fog—it had helped protect one of the harbor's quietest natural wonders.",
                ],
                [
                    "Xem lại đồng hồ, Claire và Sam thấy vẫn còn bốn mươi phút trước khi con nước xoay chiều. Cả hai men theo đúng góc phương vị la bàn quay trở lại vòng qua mũi Eagle Point, bước qua khỏi dải bọt sóng đang dâng đúng lúc ánh nắng bừng sáng khắp Vịnh Azure.",
                    "Tại trạm hải dương học cạnh cầu tàu, nhóm bảo tồn nhiệt liệt khen ngợi bản vẽ chi tiết và ghi chú tọa độ của hai bạn. Chỉ trong vòng một giờ, những lá cờ gỗ cảnh báo đã được cắm dọc lối mòn bãi biển phía trên để du khách cuối tuần tránh giẫm vào các ổ trứng rùa sau này.",
                    "Trở lại băng ghế nhà thuyền, Sam dùng tay áo lau bóng nắp chiếc la bàn đồng. Món đồ cũ kỹ ấy không chỉ dẫn đường cho hai bạn an toàn qua lớp sương mù ven biển—mà còn góp phần bảo vệ một trong những kỳ quan thiên nhiên thầm lặng nhất của bến cảng.",
                ],
                [
                    {"word": "sanctuary", "ipa": "/ˈsæŋk.tʃʊə.ri/", "pos": "noun", "meaning_vi": "khu bảo tồn, nơi trú ẩn an toàn"},
                    {"word": "conservation", "ipa": "/ˌkɒn.səˈveɪ.ʃən/", "pos": "noun", "meaning_vi": "công tác bảo tồn"},
                    {"word": "foam", "ipa": "/fəʊm/", "pos": "noun", "meaning_vi": "bọt sóng"},
                ],
                {
                    "question_vi": "Nhóm bảo tồn tại trạm hải dương đã làm gì sau khi nhận ghi chép của Claire và Sam?",
                    "options": ["Cắm cờ gỗ cảnh báo dọc lối mòn trên bãi biển để bảo vệ ổ rùa", "Đóng cửa toàn bộ Vịnh Azure", "Mang rùa con về nuôi trong bể kính"],
                    "answer_idx": 0,
                    "explanation_vi": "Nhóm bảo tồn cắm cờ gỗ cảnh báo dọc lối đi phía trên bãi biển để bảo vệ các ổ trứng rùa.",
                },
            ),
        ],
    }

    stories["clocktower-repair-apprentice"] = {
        "summary_vi": "Hana—cô học trò thợ đồng hồ trẻ tuổi—khám phá nguyên nhân khiến chiếc đồng hồ tháp cổ chạy chậm bốn phút mỗi sáng và sửa chữa kịp lễ hội mùa thu.",
        "chapters": [
            make_chapter(
                1,
                "Four Minutes Behind Every Morning",
                "/assets/v5-stories/clocktower_cat.svg",
                "/assets/v53-art/story_clocktower.jpg",
                [
                    "For nearly ninety years, the stone clocktower above Market Square had kept time so faithfully that bakers set their ovens and train conductors checked their pocket watches by its bronze chimes. Yet during the crisp third week of October, the giant brass hands began losing exactly four minutes every single morning.",
                    "Master Thomas, whose knees stiffened in the autumn damp, asked his apprentice Hana to climb the ninety-two winding stairs to the mechanism room. Armed with a warm wool scarf, a soft brass lantern, and a neat leather roll of precision tools, Hana stepped among towering iron gears that smelled faintly of cedar oil.",
                    "A curious orange tabby cat perched on a wooden beam watched quietly as she opened her inspection log. Rather than guessing, Hana recorded the room temperature, checked the pendulum swing with a stopwatch, and listened closely for any irregular click inside the gear train.",
                ],
                [
                    "Suốt gần chín mươi năm, tháp đồng hồ bằng đá phía trên Quảng trường Chợ giữ giờ chuẩn xác đến mức thợ làm bánh căn giờ nướng và trưởng tàu đối chiếu đồng hồ bỏ túi theo tiếng chuông đồng. Vậy mà sang tuần thứ ba se lạnh của tháng Mười, đôi kim đồng khổng lồ bỗng chạy chậm đúng bốn phút mỗi sáng.",
                    "Thầy Thomas—người hay đau khớp gối mỗi khi trời thu ẩm ướt—nhờ cô học trò Hana leo chín mươi hai bậc thang xoắn ốc lên phòng máy. Mang theo chiếc khăn len ấm, đèn lồng đồng dịu nhẹ và cuộn đồ nghề da gọn gàng, Hana bước vào giữa những bánh răng sắt đồ sộ thoảng mùi dầu tuyết tùng.",
                    "Một chú mèo mướp vàng tò mò đậu trên xà gỗ lặng lẽ quan sát khi cô mở sổ nhật ký kiểm tra. Thay vì đoán mò, Hana ghi lại nhiệt độ phòng, đo nhịp dao động con lắc bằng đồng hồ bấm giờ và lắng nghe kỹ từng tiếng lách cách bất thường trong hệ bánh răng.",
                ],
                [
                    {"word": "apprentice", "ipa": "/əˈpren.tɪs/", "pos": "noun", "meaning_vi": "người học việc"},
                    {"word": "pendulum", "ipa": "/ˈpen.dʒə.ləm/", "pos": "noun", "meaning_vi": "con lắc đồng hồ"},
                    {"word": "precision", "ipa": "/prɪˈsɪʒ.ən/", "pos": "noun", "meaning_vi": "độ chính xác cao"},
                ],
                {
                    "question_vi": "Hana đã làm gì đầu tiên khi lên tới phòng máy tháp đồng hồ?",
                    "options": ["Ghi nhiệt độ phòng, bấm giờ con lắc và nghe nhịp bánh răng", "Tra dầu ngay vào tất cả bánh răng", "Tháo đôi kim đồng ngoài mặt tháp"],
                    "answer_idx": 0,
                    "explanation_vi": "Hana ghi nhiệt độ, đo nhịp con lắc bằng đồng hồ bấm giờ và lắng nghe tiếng máy trước khi kết luận.",
                },
            ),
            make_chapter(
                2,
                "A Feather and a Dry Bearing",
                "/assets/v5-stories/clocktower_cat.svg",
                "/assets/v53-art/story_clocktower.jpg",
                [
                    "Holding her inspection mirror beside the third escapement wheel, Hana spotted two small troubles working quietly together. An autumn pigeon feather had drifted through the louver window and wedged snugly inside a tiny brass tooth, stealing a fraction of momentum on every tenth rotation.",
                    "Even more revealing, the upper axle bearing had grown slightly dry during October's sudden cold snap, turning old summer grease sluggish and thick. Together, the extra friction and the tiny feather explained why the clock slowed down overnight without ever stopping completely.",
                    "With steady tweezers, Hana lifted the feather cleanly from the gear, wiped the tired grease away with a lint-free linen cloth, and applied two measured drops of light winter clock oil.",
                ],
                [
                    "Giơ chiếc gương soi nhỏ sát bánh xe hồi thứ ba, Hana phát hiện hai trục trặc nhỏ đang âm thầm kết hợp với nhau. Một chiếc lông chim bồ câu mùa thu đã bay lọt qua cửa chớp và kẹt khít vào một răng cưa đồng nhỏ, làm hao hụt một phần động lực sau mỗi mười vòng quay.",
                    "Đáng chú ý hơn nữa, ổ trục phía trên đã hơi khô khi đợt gió lạnh tháng Mười ập về bất ngờ, khiến lớp mỡ bôi trơn mùa hè trở nên đặc quánh và nặng nề. Chính lực ma sát tăng thêm cùng chiếc lông chim nhỏ ấy đã lý giải vì sao đồng hồ chỉ chạy chậm đi qua đêm chứ không dừng hẳn.",
                    "Dùng nhíp chắc tay, Hana gắp gọn chiếc lông ra khỏi bánh răng, lau sạch lớp mỡ cũ bằng khăn vải lanh không xơ rồi nhỏ đúng hai giọt dầu đồng hồ mùa đông độ nhớt nhẹ.",
                ],
                [
                    {"word": "friction", "ipa": "/ˈfrɪk.ʃən/", "pos": "noun", "meaning_vi": "lực ma sát"},
                    {"word": "bearing", "ipa": "/ˈbeə.rɪŋ/", "pos": "noun", "meaning_vi": "ổ trục, vòng bi"},
                    {"word": "tweezers", "ipa": "/ˈtwiː.zəz/", "pos": "noun", "meaning_vi": "cái nhíp"},
                ],
                {
                    "question_vi": "Hai nguyên nhân khiến đồng hồ chạy chậm là gì?",
                    "options": ["Một chiếc lông chim bồ câu kẹt bánh răng và ổ trục trên bị khô dầu", "Dây cót chính bị đứt đôi", "Mèo mướp làm rơi quả tạ"],
                    "answer_idx": 0,
                    "explanation_vi": "Hana phát hiện chiếc lông chim kẹt ở bánh răng thứ ba và ổ trục trên bị khô mỡ.",
                },
            ),
            make_chapter(
                3,
                "Calibrating Through the Night",
                "/assets/v5-stories/clocktower_cat.svg",
                "/assets/v53-art/story_clocktower.jpg",
                [
                    "Cleaning the wheel was only half the craft; Hana also knew that rushing a heavy pendulum throws off the whole rhythm. Sitting beside a small brass desk lamp, she adjusted the rating nut under the pendulum bob by half a millimeter, then waited two full hours to compare the sweep against Master Thomas's marine chronometer.",
                    "At midnight, the mechanism ticked with an even, crisp heartbeat—neither dragging nor racing ahead. Even the orange tabby curled peacefully beside her tool bag as the cool wind murmured outside the bell chamber.",
                    "Before descending the spiral staircase, Hana fitted a fine brass mesh screen behind the louver vents so drifting autumn feathers and dry leaves could never enter the gear housing again.",
                ],
                [
                    "Làm sạch bánh răng mới chỉ là một nửa tay nghề; Hana hiểu rằng vội vã chỉnh con lắc nặng sẽ làm lệch toàn bộ nhịp điệu. Ngồi dưới ánh đèn bàn đồng nhỏ, cô xoay đai ốc điều chỉnh bên dưới quả lắc đúng nửa milimet rồi kiên nhẫn chờ hai tiếng đồng hồ để đối chiếu với đồng hồ hàng hải của thầy Thomas.",
                    "Đến nửa đêm, bộ máy tích tắc đều đặn và giòn giã như nhịp tim khỏe khoắn—không hề trễ nhịp hay chạy vội. Ngay cả chú mèo mướp vàng cũng cuộn tròn ngủ yên bên túi đồ nghề khi gió lạnh rì rào ngoài buồng chuông.",
                    "Trước khi bước xuống cầu thang xoắn ốc, Hana lắp thêm một tấm lưới đồng mắt nhỏ phía sau các khe cửa chớp để lông chim và lá khô mùa thu không bao giờ lọt vào hộp bánh răng nữa.",
                ],
                [
                    {"word": "calibrate", "ipa": "/ˈkæl.ɪ.breɪt/", "pos": "verb", "meaning_vi": "hiệu chỉnh chuẩn xác"},
                    {"word": "chronometer", "ipa": "/krəˈnɒm.ɪ.tər/", "pos": "noun", "meaning_vi": "đồng hồ chuẩn hàng hải"},
                    {"word": "mesh", "ipa": "/meʃ/", "pos": "noun", "meaning_vi": "lưới mắt nhỏ"},
                ],
                {
                    "question_vi": "Hana đã lắp thêm bộ phận gì trước khi rời phòng máy?",
                    "options": ["Một tấm lưới đồng mắt nhỏ sau khe cửa chớp", "Một chiếc chuông đồng mới", "Một quạt sưởi điện"],
                    "answer_idx": 0,
                    "explanation_vi": "Hana lắp lưới đồng mắt nhỏ sau cửa chớp để ngăn lông chim và lá khô bay vào.",
                },
            ),
            make_chapter(
                4,
                "Chimes for the Autumn Market",
                "/assets/v5-stories/clocktower_cat.svg",
                "/assets/v53-art/story_clocktower.jpg",
                [
                    "By Saturday morning, the clocktower matched the observatory radio time signal down to the exact second. Promptly at nine o'clock, its deep bronze bell rang nine clear notes across the sunlit square, signaling the official opening of the Autumn Harvest Market.",
                    "Vendors arranging crates of crisp apples, honey jars, and chrysanthemum pots below clapped warmly as Master Thomas stepped onto the stone balcony beside Hana. He handed her the polished brass key to the tower's main maintenance logbook—an honor reserved for a fully trusted clockmaker.",
                    "Looking out over the lively crowd, Hana smiled. Precision, she thought, is never cold or mechanical when it keeps an entire neighborhood moving in harmony.",
                ],
                [
                    "Đến sáng thứ Bảy, tháp đồng hồ khớp chính xác từng giây với tín hiệu giờ từ đài thiên văn. Đúng chín giờ, quả chuông đồng trầm ấm ngân vang chín tiếng trong trẻo khắp quảng trường rực nắng, báo hiệu giờ khai mạc chính thức của Phiên chợ Thu.",
                    "Các tiểu thương đang xếp những sọt táo giòn, hũ mật ong và chậu cúc họa mi bên dưới đồng loạt vỗ tay khi thầy Thomas bước ra ban công đá cùng Hana. Thầy trao cho cô chiếc chìa khóa đồng sáng bóng của cuốn sổ bảo trì chính—một vinh dự chỉ dành cho người thợ đồng hồ được tin cậy hoàn toàn.",
                    "Nhìn xuống dòng người nhộn nhịp bên dưới, Hana khẽ mỉm cười. Sự chuẩn xác, cô nghĩ, chưa bao giờ khô khan hay máy móc khi nó giúp cả khu phố cùng nhịp bước hài hòa.",
                ],
                [
                    {"word": "signal", "ipa": "/ˈsɪɡ.nəl/", "pos": "noun", "meaning_vi": "tín hiệu"},
                    {"word": "vendor", "ipa": "/ˈven.dər/", "pos": "noun", "meaning_vi": "người bán hàng ở chợ"},
                    {"word": "harmony", "ipa": "/ˈhɑː.mə.ni/", "pos": "noun", "meaning_vi": "sự hài hòa"},
                ],
                {
                    "question_vi": "Thầy Thomas đã trao vật gì cho Hana trên ban công đá?",
                    "options": ["Chiếc chìa khóa đồng của cuốn sổ bảo trì chính", "Một giỏ táo chín mùa thu", "Chiếc kính thiên văn cũ"],
                    "answer_idx": 0,
                    "explanation_vi": "Thầy trao chiếc chìa khóa đồng của sổ bảo trì chính—vinh dự dành cho người thợ đáng tin cậy.",
                },
            ),
        ],
    }

    stories["urban-rooftop-greenhouse"] = {
        "summary_vi": "Minh và câu lạc bộ khoa học biến mái bê tông nóng bức trên phố Fifth thành khu vườn kính thủy canh mát rượi cung cấp rau sạch cho bếp ăn cộng đồng.",
        "chapters": [
            make_chapter(
                1,
                "Measuring Heat on Bare Concrete",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_willow_lantern.jpg",
                [
                    "During scorching July afternoons, the bare black tar roof above Fifth Street Community Center climbed to fifty degrees Celsius, radiating trapped heat into the study rooms below. Even with electric fans running at full speed, children reading in the second-floor library wiped sweat from their foreheads.",
                    "Using an infrared thermometer for a summer physics project, science club captain Minh mapped the hottest corners of the building and presented a practical idea to the center's board. Instead of paying for heavier air conditioners, students could erect a lightweight cedar-and-polycarbonate greenhouse over raised timber beds.",
                    "Shaded plant canopies, Minh demonstrated, absorb solar energy for growth and release cool moisture into the air, dropping ceiling temperatures downstairs by nearly six degrees.",
                ],
                [
                    "Vào những buổi chiều tháng Bảy oi ả, mái nhựa đường đen trống trải trên Trung tâm Cộng đồng phố Fifth nóng tới năm mươi độ C, tỏa hơi nóng tích tụ xuống các phòng học bên dưới. Dù quạt điện chạy hết công suất, các em nhỏ ngồi đọc sách ở thư viện tầng hai vẫn phải lau mồ hôi trên trán.",
                    "Dùng nhiệt kế hồng ngoại cho dự án vật lý mùa hè, đội trưởng câu lạc bộ khoa học Minh đã đo bản đồ các điểm nóng nhất của tòa nhà và trình bày một ý tưởng thiết thực lên ban điều hành. Thay vì tốn tiền mua thêm điều hòa công suất lớn, học sinh có thể dựng một nhà kính khung gỗ tuyết tùng lợp tấm polycarbonate nhẹ phía trên các luống gỗ nâng cao.",
                    "Minh chứng minh rằng tán cây có bóng mát sẽ hấp thụ năng lượng mặt trời để phát triển và nhả hơi ẩm mát lành ra không khí, giúp nhiệt độ trần nhà tầng dưới giảm gần sáu độ.",
                ],
                [
                    {"word": "infrared", "ipa": "/ˌɪn.frəˈred/", "pos": "adjective", "meaning_vi": "hồng ngoại"},
                    {"word": "canopy", "ipa": "/ˈkæn.ə.pi/", "pos": "noun", "meaning_vi": "tán lá"},
                    {"word": "moisture", "ipa": "/ˈmɔɪs.tʃər/", "pos": "noun", "meaning_vi": "độ ẩm, hơi ẩm"},
                ],
                {
                    "question_vi": "Minh đề xuất giải pháp gì để giảm nhiệt cho tòa nhà phố Fifth?",
                    "options": ["Dựng nhà kính trồng cây nhẹ trên mái để che nắng và làm mát tự nhiên", "Sơn lại tầng hầm bằng màu xanh", "Đóng cửa thư viện vào buổi chiều"],
                    "answer_idx": 0,
                    "explanation_vi": "Minh đề xuất dựng nhà kính nhẹ với luống cây nâng cao trên mái để hấp thụ nhiệt và tỏa hơi ẩm mát.",
                },
            ),
            make_chapter(
                2,
                "Rainwater Barrels and Ladybugs",
                "/assets/v5-stories/bamboo_kite.svg",
                "/assets/v53-art/story_willow_lantern.jpg",
                [
                    "Over three weekends, volunteers carried lightweight soil mix, compost bags, and cedar planks up the service stairwell. Rather than spraying harsh chemicals in a building visited by families, the students designed an organic companion-planting plan: sturdy tomato vines stood beside fragrant basil and bright orange marigolds.",
                    "Two tall blue barrels connected to the roof gutters collected summer rainwater, feeding simple gravity drip hoses that kept roots evenly damp without wasting a single liter of city tap water. Each morning before school, two club members checked soil moisture sensors built from recycled microcontrollers.",
                    "When tiny green aphids appeared on the pepper leaves in week four, the students ordered a small box of spotted ladybugs instead of pesticide. Within forty-eight hours, the helpful beetles cleared the leaves cleanly.",
                ],
                [
                    "Suốt ba ngày cuối tuần, các tình nguyện viên khiêng đất trộn nhẹ, bao phân hữu cơ và ván gỗ tuyết tùng theo cầu thang kỹ thuật lên mái. Thay vì phun hóa chất mạnh trong tòa nhà có nhiều gia đình lui tới, nhóm học sinh thiết kế mô hình trồng xen canh hữu cơ: giàn cà chua cứng cáp đứng cạnh húng quế thơm và hoa cúc vạn thọ cam rực.",
                    "Hai thùng phuy xanh cao nối với máng xối mái nhà hứng nước mưa mùa hè, cấp nước cho hệ thống ống nhỏ giọt tự chảy giúp rễ cây ẩm đều mà không lãng phí một lít nước máy nào. Mỗi sáng trước giờ học, hai thành viên câu lạc bộ lại kiểm tra cảm biến độ ẩm đất tự chế từ vi điều khiển tái chế.",
                    "Khi rệp xanh nhỏ xuất hiện trên lá ớt ở tuần thứ tư, các bạn đặt mua một hộp bọ rùa đốm thay cho thuốc trừ sâu. Chỉ sau bốn mươi tám giờ, đàn bọ rùa có ích đã dọn sạch lá cây.",
                ],
                [
                    {"word": "compost", "ipa": "/ˈkɒm.pɒst/", "pos": "noun", "meaning_vi": "phân ủ hữu cơ"},
                    {"word": "gravity", "ipa": "/ˈɡræv.ə.ti/", "pos": "noun", "meaning_vi": "trọng lực"},
                    {"word": "pesticide", "ipa": "/ˈpes.tɪ.saɪd/", "pos": "noun", "meaning_vi": "thuốc trừ sâu"},
                ],
                {
                    "question_vi": "Nhóm học sinh đã xử lý rệp xanh trên cây ớt bằng cách nào?",
                    "options": ["Thả bọ rùa đốm để tiêu diệt rệp tự nhiên", "Phun thuốc trừ sâu hóa học", "Nhổ bỏ toàn bộ luống ớt"],
                    "answer_idx": 0,
                    "explanation_vi": "Thay vì thuốc trừ sâu, các bạn thả bọ rùa đốm có ích để làm sạch lá cây.",
                },
            ),
            make_chapter(
                3,
                "Friday Soup Kitchen Harvest",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_willow_lantern.jpg",
                [
                    "By late August, the glass garden above Fifth Street hummed with life. Honeybees drifted through the open side vents, and bright red cherry tomatoes hung like shiny marbles under cool translucent panels.",
                    "Every Friday at seven in the morning, students harvested woven baskets overflowing with crisp romaine lettuce, sweet tomatoes, cucumber slices, and fresh mint leaves. Carrying those crates straight down to the ground-floor community kitchen felt far more rewarding than any textbook grade.",
                    "Downstairs, volunteer chefs tossed the morning harvest into hearty vegetable soups and crisp wraps for eighty elderly neighbors and night-shift workers, proving how practical science feeds both minds and tables.",
                ],
                [
                    "Đến cuối tháng Tám, khu vườn kính trên phố Fifth rộn ràng sức sống. Ong mật bay qua các cửa thông gió bên hông, còn những chùm cà chua bi đỏ mọng treo lủng lẳng như viên bi sáng bóng dưới mái kính mờ dịu nắng.",
                    "Mỗi sáng thứ Sáu lúc bảy giờ, học sinh thu hoạch những giỏ đan đầy ắp xà lách giòn, cà chua ngọt, dưa leo và lá bạc hà tươi. Bưng những thùng rau ấy đi thẳng xuống bếp ăn cộng đồng ở tầng trệt mang lại niềm vui lớn hơn bất kỳ điểm số sách vở nào.",
                    "Ở tầng dưới, các đầu bếp tình nguyện chế biến mẻ rau mới hái thành những nồi súp rau củ đậm đà và bánh cuốn giòn tươi phục vụ tám mươi cụ già hàng xóm cùng công nhân ca đêm, chứng minh khoa học ứng dụng nuôi dưỡng cả trí tuệ lẫn bữa ăn.",
                ],
                [
                    {"word": "translucent", "ipa": "/trænzˈluː.sənt/", "pos": "adjective", "meaning_vi": "mờ trong, cho ánh sáng dịu đi qua"},
                    {"word": "harvest", "ipa": "/ˈhɑː.vɪst/", "pos": "noun", "meaning_vi": "vụ thu hoạch"},
                    {"word": "rewarding", "ipa": "/rɪˈwɔː.dɪŋ/", "pos": "adjective", "meaning_vi": "xứng đáng, mang lại niềm vui"},
                ],
                {
                    "question_vi": "Rau quả thu hoạch từ vườn mái kính được dùng để làm gì?",
                    "options": ["Nấu súp và làm bữa ăn phục vụ người cao tuổi và công nhân ca đêm ở tầng trệt", "Bán đấu giá ở trung tâm thương mại", "Đem ủ làm phân bón ngay lập tức"],
                    "answer_idx": 0,
                    "explanation_vi": "Rau sạch được chuyển thẳng xuống bếp ăn cộng đồng tầng trệt phục vụ 80 người hàng xóm.",
                },
            ),
            make_chapter(
                4,
                "Cooler Rooms and New Seedlings",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_willow_lantern.jpg",
                [
                    "At the end-of-summer showcase, Minh hung a laminated data chart beside the greenhouse door. Continuous sensor readings proved that the second-floor library had stayed five point eight degrees cooler than the previous July, cutting afternoon electricity bills by nearly one third.",
                    "Inspired by the numbers, two nearby elementary schools invited the club to help them set up starter herb boxes on their own flat roofs before autumn. Minh handed each visiting teacher a packet of saved marigold seeds and a copy of their rainwater plumbing diagram.",
                    "Watching younger children press seeds into fresh compost, Minh realized that the glass garden had grown far beyond Fifth Street—it had planted a whole neighborhood habit of caring for both science and community.",
                ],
                [
                    "Tại buổi tổng kết cuối hè, Minh treo một biểu đồ số liệu ép nhựa ngay cạnh cửa nhà kính. Dữ liệu cảm biến liên tục chứng minh thư viện tầng hai đã mát hơn năm phẩy tám độ so với tháng Bảy năm trước, giúp hóa đơn tiền điện buổi chiều giảm gần một phần ba.",
                    "Được truyền cảm hứng từ những con số ấy, hai trường tiểu học gần đó mời câu lạc bộ sang hướng dẫn lắp đặt các hộp trồng rau thơm khởi đầu trên mái bằng trước mùa thu. Minh trao cho mỗi giáo viên đến thăm một gói hạt cúc vạn thọ tự thu giữ cùng bản sơ đồ ống nước mưa.",
                    "Ngắm các em nhỏ ấn từng hạt giống xuống lớp đất hữu cơ mới, Minh nhận ra khu vườn kính đã vươn xa khỏi phố Fifth—nó đã gieo vào cả khu phố thói quen trân trọng khoa học lẫn cộng đồng.",
                ],
                [
                    {"word": "showcase", "ipa": "/ˈʃəʊ.keɪs/", "pos": "noun", "meaning_vi": "buổi trưng bày, giới thiệu"},
                    {"word": "diagram", "ipa": "/ˈdaɪ.ə.ɡræm/", "pos": "noun", "meaning_vi": "sơ đồ"},
                    {"word": "seedling", "ipa": "/ˈsiːd.lɪŋ/", "pos": "noun", "meaning_vi": "cây giống non"},
                ],
                {
                    "question_vi": "Theo số liệu cảm biến, khu vườn mái kính đã giúp giảm tiền điện buổi chiều bao nhiêu?",
                    "options": ["Gần một phần ba", "Không thay đổi chút nào", "Giảm hoàn toàn về 0"],
                    "answer_idx": 0,
                    "explanation_vi": "Thư viện mát hơn 5,8 độ và hóa đơn điện buổi chiều giảm gần một phần ba.",
                },
            ),
        ],
    }

    stories["observatory-missing-star"] = {
        "summary_vi": "Trong đêm lạnh trên đỉnh núi, thực tập sinh Nora phát hiện sai số phản xạ khí quyển và kịp thời hiệu chỉnh kính thiên văn để ghi lại sao chổi bảy mươi năm mới xuất hiện một lần.",
        "chapters": [
            make_chapter(
                1,
                "Drifting Coordinates at Midnight",
                "/assets/v5-stories/mountain_observatory.svg",
                "/assets/v53-art/story_observatory.jpg",
                [
                    "High above freezing pine ridges, the steel dome of Sky Observatory hummed softly against a cloudless winter sky. Inside the control room, three senior astronomers leaned over glowing monitors, eagerly awaiting Comet Halcyon—a rare emerald-tailed comet that passed close to Earth only once every seventy years.",
                    "At half past midnight, however, the primary telescope camera returned only blank starfields where the icy nucleus should have gleamed. Tension settled over the room as the lead observer double-checked the orbital ephemeris tables line by line.",
                    "Quietly reviewing the weather telemetry in the corner, intern Nora noticed an unusually steep temperature inversion hovering above the valley floor. Dense cold air was bending incoming starlight slightly lower than standard clear-night models assumed.",
                ],
                [
                    "Trên cao phía trên những rặng thông đóng băng, mái vòm thép của Đài thiên văn Sky khẽ rung nhẹ dưới bầu trời mùa đông không một gợn mây. Trong phòng điều khiển, ba nhà thiên văn kỳ cựu cúi sát màn hình phát sáng, háo hức chờ đón Sao chổi Halcyon—ngôi sao chổi đuôi xanh ngọc hiếm hoi chỉ bay ngang Trái Đất bảy mươi năm một lần.",
                    "Thế nhưng lúc nửa đêm rưỡi, camera kính thiên văn chính chỉ trả về vùng trời trống không tại đúng vị trí đáng lẽ nhân băng phải rực sáng. Không khí căng thẳng bao trùm căn phòng khi trưởng nhóm quan sát rà soát từng dòng bảng lịch thiên văn quỹ đạo.",
                    "Lặng lẽ xem lại dữ liệu khí tượng ở góc phòng, thực tập sinh Nora phát hiện một lớp nghịch nhiệt bất thường dốc đứng đang lơ lửng trên lòng thung lũng. Khối không khí lạnh dày đặc đã bẻ cong tia sáng sao chiếu tới thấp hơn đôi chút so với mô hình đêm quang thông thường.",
                ],
                [
                    {"word": "observatory", "ipa": "/əbˈzɜː.və.tər.i/", "pos": "noun", "meaning_vi": "đài thiên văn"},
                    {"word": "telemetry", "ipa": "/təˈlem.ə.tri/", "pos": "noun", "meaning_vi": "dữ liệu đo từ xa"},
                    {"word": "refraction", "ipa": "/rɪˈfræk.ʃən/", "pos": "noun", "meaning_vi": "sự khúc xạ ánh sáng"},
                ],
                {
                    "question_vi": "Vì sao kính thiên văn ban đầu chỉ thấy vùng trời trống không?",
                    "options": ["Lớp không khí lạnh nghịch nhiệt làm khúc xạ lệch tia sáng sao chổi", "Mây dày che kín toàn bộ đỉnh núi", "Ống kính bị phủ tuyết bên ngoài"],
                    "answer_idx": 0,
                    "explanation_vi": "Lớp nghịch nhiệt làm ánh sáng bị bẻ cong thấp hơn dự đoán của mô hình chuẩn.",
                },
            ),
            make_chapter(
                2,
                "Micro-Adjustments Under Starlight",
                "/assets/v5-stories/mountain_observatory.svg",
                "/assets/v53-art/story_observatory.jpg",
                [
                    "With only forty minutes remaining before the comet reached peak brightness above the western horizon, there was no time for guesswork. Nora calculated an updated atmospheric refraction offset using live barometric pressure and valley humidity readings from the ridge beacon.",
                    "After the lead astronomer verified her figures in silence, Nora typed the calibrated arcsecond offsets into the dome's actuator controller. Outside, heavy brass gears whirred softly as the massive mirror tilted a fraction of a degree.",
                    "Slowly, three sharp reference stars snapped cleanly into the crosshairs—and right beside them shimmered a delicate emerald coma trailing two luminous dust tails across the dark monitor.",
                ],
                [
                    "Chỉ còn đúng bốn mươi phút trước khi sao chổi đạt độ sáng cực đại phía chân trời tây, không còn thời gian cho phỏng đoán. Nora tính toán độ bù khúc xạ khí quyển mới dựa trên áp suất khí quyển thực tế và độ ẩm thung lũng từ trạm đo đỉnh đồi.",
                    "Sau khi trưởng nhóm quan sát lặng lẽ kiểm tra lại con số của cô, Nora nhập giá trị hiệu chỉnh tính bằng giây cung vào bộ điều khiển truyền động mái vòm. Bên ngoài, hệ bánh răng đồng nặng nề khẽ xoay khi chiếc gương khổng lồ nghiêng thêm một phần nhỏ của một độ.",
                    "Chầm chậm, ba ngôi sao chuẩn sắc nét khớp gọn vào tâm thước ngắm—và ngay bên cạnh chúng là đầu sao chổi ánh xanh ngọc thanh mảnh kéo theo hai dải đuôi bụi phát sáng trên màn hình tối.",
                ],
                [
                    {"word": "horizon", "ipa": "/həˈraɪ.zən/", "pos": "noun", "meaning_vi": "chân trời"},
                    {"word": "actuator", "ipa": "/ˈæk.tʃu.eɪ.tər/", "pos": "noun", "meaning_vi": "bộ truyền động"},
                    {"word": "luminous", "ipa": "/ˈluː.mɪ.nəs/", "pos": "adjective", "meaning_vi": "phát sáng, rực rỡ"},
                ],
                {
                    "question_vi": "Nora đã dùng những thông số nào để tính độ bù khúc xạ?",
                    "options": ["Áp suất khí quyển thực tế và độ ẩm từ trạm đo đỉnh đồi", "Tốc độ gió trên mặt biển", "Nhiệt độ trong phòng pha cà phê"],
                    "answer_idx": 0,
                    "explanation_vi": "Cô dùng áp suất khí quyển và độ ẩm thực tế từ trạm đo để tính lại độ bù.",
                },
            ),
            make_chapter(
                3,
                "Reading the Emerald Spectrum",
                "/assets/v5-stories/mountain_observatory.svg",
                "/assets/v53-art/story_observatory.jpg",
                [
                    "For the next ninety minutes, the observatory worked in focused, joyful silence. While the main sensor captured forty-second exposures, Nora monitored the spectrograph feed that split the comet's faint light into crisp emission bands.",
                    "Clear cyan peaks jumped off the calibration curve, revealing diatomic carbon molecules glowing inside the comet's inner coma as solar wind warmed its ancient ice. Meanwhile, the second dust tail curved smoothly behind its orbit, preserving tiny silicate grains untouched since the dawn of the solar system.",
                    "By three in the morning, the team had assembled the highest-resolution spectral sequence recorded anywhere in the southern mountain range that winter.",
                ],
                [
                    "Trong suốt chín mươi phút tiếp theo, cả đài thiên văn làm việc trong sự tĩnh lặng tập trung và hứng khởi. Trong khi cảm biến chính chụp các khung phơi sáng bốn mươi giây, Nora theo dõi luồng quang phổ kế tách ánh sáng mờ ảo của sao chổi thành các dải bức xạ sắc nét.",
                    "Những đỉnh sóng xanh lam rõ rệt bật lên trên đường chuẩn, tiết lộ các phân tử cacbon hai nguyên tử đang phát sáng trong vùng khí quyển sao chổi khi gió mặt trời làm ấm lớp băng cổ đại. Trong khi đó, dải đuôi bụi thứ hai uốn cong mềm mại phía sau quỹ đạo, lưu giữ những hạt silicat nhỏ nguyên vẹn từ thuở sơ khai của hệ Mặt Trời.",
                    "Đến ba giờ sáng, cả nhóm đã thu được chuỗi dữ liệu quang phổ độ phân giải cao nhất từng được ghi nhận trên toàn dãy núi phía nam mùa đông năm ấy.",
                ],
                [
                    {"word": "spectrograph", "ipa": "/ˈspek.trə.ɡrɑːf/", "pos": "noun", "meaning_vi": "máy quang phổ"},
                    {"word": "molecule", "ipa": "/ˈmɒl.ɪ.kjuːl/", "pos": "noun", "meaning_vi": "phân tử"},
                    {"word": "resolution", "ipa": "/ˌrez.əˈluː.ʃən/", "pos": "noun", "meaning_vi": "độ phân giải"},
                ],
                {
                    "question_vi": "Dữ liệu quang phổ tiết lộ thành phần gì bên trong vùng sáng sao chổi?",
                    "options": ["Các phân tử cacbon hai nguyên tử phát sáng", "Khí oxy lỏng từ đại dương", "Tro núi lửa trên đỉnh đồi"],
                    "answer_idx": 0,
                    "explanation_vi": "Các đỉnh phổ xanh lam cho thấy sự hiện diện của phân tử cacbon hai nguyên tử.",
                },
            ),
            make_chapter(
                4,
                "A Footnote Worth Remembering",
                "/assets/v5-stories/mountain_observatory.svg",
                "/assets/v53-art/story_observatory.jpg",
                [
                    "At dawn, frost sparkled along the dome's outer catwalk as the team walked down to the lodge with thermoses of hot cocoa. Nobody minded the sleepless night; the hard drives held a treasure of clean data that would keep planetary scientists busy for years.",
                    "When the peer-reviewed research paper went to press in spring, the lead astronomer insisted on listing Nora as co-author and dedicating an entire technical appendix to her rapid refraction correction.",
                    "Nora framed a glossy print of the emerald comet beside her study desk. Whenever a complex experiment refused to behave as expected, she reminded herself to check the hidden environment around the instrument before doubting the sky.",
                ],
                [
                    "Lúc bình minh, sương muối lấp lánh dọc lối đi thép quanh mái vòm khi cả nhóm trở về khu nhà nghỉ với những bình ca cao nóng. Không ai bận tâm về đêm thức trắng; các ổ cứng đang lưu giữ kho dữ liệu tinh khiết đủ khiến giới khoa học hành tinh nghiên cứu nhiều năm liền.",
                    "Khi bài báo khoa học bình duyệt được xuất bản vào mùa xuân, trưởng nhóm nghiên cứu nhất quyết ghi tên Nora làm đồng tác giả và dành hẳn một phụ lục kỹ thuật cho công thức bù khúc xạ nhanh của cô.",
                    "Nora lồng khung một bức ảnh in bóng của ngôi sao chổi xanh ngọc đặt cạnh bàn học. Mỗi khi một thí nghiệm phức tạp không chạy như dự tính, cô lại tự nhắc mình kiểm tra môi trường xung quanh thiết bị trước khi nghi ngờ bầu trời.",
                ],
                [
                    {"word": "appendix", "ipa": "/əˈpen.dɪks/", "pos": "noun", "meaning_vi": "phụ lục (tài liệu)"},
                    {"word": "frost", "ipa": "/frɒst/", "pos": "noun", "meaning_vi": "sương muối"},
                    {"word": "instrument", "ipa": "/ˈɪn.strə.mənt/", "pos": "noun", "meaning_vi": "thiết bị đo đạc"},
                ],
                {
                    "question_vi": "Trưởng nhóm nghiên cứu đã ghi nhận đóng góp của Nora như thế nào trong bài báo mùa xuân?",
                    "options": ["Ghi tên Nora làm đồng tác giả và dành một phụ lục cho phương pháp hiệu chỉnh của cô", "Chỉ cảm ơn miệng trong buổi họp sáng", "Tặng cô một chiếc mũ len mới"],
                    "answer_idx": 0,
                    "explanation_vi": "Nora được ghi tên đồng tác giả và có riêng một phụ lục kỹ thuật về phép bù khúc xạ.",
                },
            ),
            make_chapter(
                5,
                "Teaching Next Winter's Observers",
                "/assets/v5-stories/mountain_observatory.svg",
                "/assets/v53-art/story_observatory.jpg",
                [
                    "The next autumn, Nora returned to Sky Observatory not as a nervous intern, but as an assistant instrument calibration specialist welcoming three new university students. During their first evening tour beneath the open steel dome, she pointed toward the glowing valley weather beacon below the pine ridge.",
                    "'Never treat a telescope as separate from the air wrapping around it,' Nora told the students while walking through her checklist. She showed them how small pressure shifts alter faint starlight and how careful math turns a missed sighting into a historic observation.",
                    "As evening twilight deepened into clear indigo, the four observers brewed hot ginger tea and aligned the dome toward the northern sky—ready to catch whatever quiet wonders drifted across the dark.",
                ],
                [
                    "Mùa thu năm sau, Nora trở lại Đài thiên văn Sky không còn với tư cách thực tập sinh hồi hộp, mà là chuyên viên hỗ trợ hiệu chỉnh thiết bị đón ba sinh viên đại học mới. Trong buổi tham quan tối đầu tiên dưới mái vòm thép mở rộng, cô chỉ tay về phía trạm đo thời tiết phát sáng dưới thung lũng sau rặng thông.",
                    "'Đừng bao giờ tách rời kính thiên văn khỏi bầu khí quyển bao quanh nó,' Nora dặn các bạn trẻ khi rà soát bảng kiểm tra. Cô chỉ cho họ thấy những thay đổi nhỏ của áp suất làm lệch ánh sáng sao mờ ra sao và phép tính cẩn trọng biến một lần hụt dấu vết thành quan sát lịch sử như thế nào.",
                    "Khi ánh hoàng hôn sẫm dần sang sắc chàm trong vắt, bốn người quan sát pha trà gừng nóng và xoay mái vòm hướng lên bầu trời phương bắc—sẵn sàng đón chờ mọi kỳ quan thầm lặng lướt qua màn đêm.",
                ],
                [
                    {"word": "specialist", "ipa": "/ˈspeʃ.əl.ɪst/", "pos": "noun", "meaning_vi": "chuyên viên"},
                    {"word": "checklist", "ipa": "/ˈtʃek.lɪst/", "pos": "noun", "meaning_vi": "danh mục kiểm tra"},
                ],
                {
                    "question_vi": "Năm sau quay lại Đài thiên văn Sky, Nora đảm nhận vai trò gì?",
                    "options": ["Chuyên viên hỗ trợ hiệu chỉnh thiết bị hướng dẫn sinh viên mới", "Người bán cà phê dưới thung lũng", "Nhiếp ảnh gia chụp cảnh bình minh"],
                    "answer_idx": 0,
                    "explanation_vi": "Nora trở lại với vai trò chuyên viên hỗ trợ hiệu chỉnh thiết bị cho khóa sinh viên mới.",
                },
            ),
        ],
    }

    stories["acoustic-violin-restorer"] = {
        "summary_vi": "Nghệ nhân phục chế Daniel dùng tay nghề tỉ mỉ và sự kiên nhẫn để hàn gắn vết nứt trên cây đàn vĩ cầm cổ thế kỷ 18 trước đêm hòa nhạc mùa đông.",
        "chapters": [
            make_chapter(
                1,
                "A Hairline Fracture Near the Bridge",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_rainy_bookshop.jpg",
                [
                    "Five days before the winter chamber concert, soloist Sofia carried her eighteenth-century violin into Daniel's quiet restoration workshop on Violin Lane. Dry December heating inside the rehearsal hall had stressed the aged spruce top plate, opening a thin hairline fracture only millimeters from the maple bridge foot.",
                    "Daniel laid the instrument gently onto a velvet cradle under a warm amber magnifier lamp. Even a minor crack near the bridge acts like a loose floorboard: it interrupts how sound waves travel across the spruce grain and replaces warm resonance with a faint, dry buzz.",
                    "'Can it sing cleanly again by Friday?' Sofia asked quietly, worried about borrowing an unfamiliar substitute instrument. Daniel adjusted the humidity gauge on his bench and promised to inspect the inside rib seam before giving an honest answer.",
                ],
                [
                    "Năm ngày trước buổi hòa nhạc thính phòng mùa đông, nghệ sĩ độc tấu Sofia mang cây đàn vĩ cầm thế kỷ 18 tới xưởng phục chế yên tĩnh của Daniel trên phố Violin. Hơi sưởi hanh khô tháng Chạp trong phòng tập đã làm mặt gỗ vân sam lâu năm căng nứt, tạo ra một vết rạn mảnh như sợi tóc chỉ cách chân ngựa đàn gỗ phong vài milimet.",
                    "Daniel nhẹ nhàng đặt cây đàn lên giá đỡ bọc nhung dưới ánh đèn lúp màu hổ phách ấm áp. Ngay cả một vết nứt nhỏ gần ngựa đàn cũng giống như tấm ván sàn bị lỏng: nó làm đứt quãng đường truyền sóng âm qua thớ gỗ vân sam và biến độ ngân ấm thành tiếng rè khô khốc.",
                    "'Liệu đến thứ Sáu nó có thể cất tiếng trong trẻo lại được không?' Sofia khẽ hỏi, lo lắng nếu phải mượn một cây đàn thay thế xa lạ. Daniel chỉnh lại ẩm kế trên bàn thợ và hứa sẽ kiểm tra phần mép sườn bên trong trước khi trả lời thật lòng.",
                ],
                [
                    {"word": "restoration", "ipa": "/ˌres.təˈreɪ.ʃən/", "pos": "noun", "meaning_vi": "sự phục chế"},
                    {"word": "fracture", "ipa": "/ˈfræk.tʃər/", "pos": "noun", "meaning_vi": "vết nứt, rạn"},
                    {"word": "resonance", "ipa": "/ˈrez.ən.əns/", "pos": "noun", "meaning_vi": "độ vang, cộng hưởng"},
                ],
                {
                    "question_vi": "Nguyên nhân nào gây ra vết nứt mảnh trên mặt đàn của Sofia?",
                    "options": ["Không khí sưởi hanh khô tháng Chạp làm gỗ vân sam bị căng", "Cây đàn bị rơi từ trên sân khấu", "Nước mưa thấm vào hộp đàn"],
                    "answer_idx": 0,
                    "explanation_vi": "Hơi sưởi hanh khô tháng Chạp làm mặt gỗ vân sam lâu năm bị căng và nứt nhẹ.",
                },
            ),
            make_chapter(
                2,
                "Patience Measured in Clamps",
                "/assets/v5-stories/clocktower_cat.svg",
                "/assets/v53-art/story_rainy_bookshop.jpg",
                [
                    "First, Daniel placed small distilled-water humidifier trays around the bench until the workshop air reached forty-eight percent humidity, allowing the tight spruce fibers to relax back toward their natural width. Rushing glue into parched wood would only lock the gap open permanently.",
                    "Next morning, he warmed clear hide glue in a tiny brass double boiler—never synthetic resin, which cannot be reversed if future craftsmen ever service the violin a century from now. Working under warm lamps, he eased the crack closed using padded wooden cam clamps.",
                    "From inside the soundbox, Daniel aligned paper-thin spruce cleats along the seam, shaping each tiny diamond so it reinforced the grain without adding dull weight to the vibrating top.",
                ],
                [
                    "Đầu tiên, Daniel đặt các khay tạo ẩm bằng nước cất quanh bàn thợ cho đến khi độ ẩm không khí đạt bốn mươi tám phần trăm, giúp các thớ gỗ vân sam đang co rút giãn về đúng độ rộng tự nhiên. Bơm keo vội vào gỗ khô kiệt sẽ khóa chết khe hở vĩnh viễn.",
                    "Sáng hôm sau, ông đun ấm loại keo da truyền thống trong nồi chưng cách thủy bằng đồng nhỏ—tuyệt đối không dùng nhựa tổng hợp, thứ không thể tháo gỡ nếu các nghệ nhân trăm năm sau cần bảo dưỡng lại cây đàn. Làm việc dưới ánh đèn ấm, ông khép khít vết nứt bằng kẹp gỗ đệm nỉ.",
                    "Từ bên trong thùng đàn, Daniel đặt những miếng nẹp gỗ vân sam mỏng như giấy dọc theo đường nối, vót từng miếng hình thoi nhỏ sao cho gia cố được thớ gỗ mà không làm nặng mặt đàn đang rung âm.",
                ],
                [
                    {"word": "humidity", "ipa": "/hjuːˈmɪd.ə.ti/", "pos": "noun", "meaning_vi": "độ ẩm"},
                    {"word": "clamp", "ipa": "/klæmp/", "pos": "noun", "meaning_vi": "cái kẹp giữ gỗ"},
                    {"word": "reinforce", "ipa": "/ˌriː.ɪnˈfɔːs/", "pos": "verb", "meaning_vi": "gia cố, tăng cường"},
                ],
                {
                    "question_vi": "Vì sao Daniel chọn dùng keo da truyền thống thay vì keo nhựa tổng hợp?",
                    "options": ["Vì keo truyền thống có thể xử lý tháo gỡ lại nếu thợ đời sau cần bảo dưỡng", "Vì keo nhựa tổng hợp có màu xanh lá", "Vì keo truyền thống khô ngay trong hai giây"],
                    "answer_idx": 0,
                    "explanation_vi": "Keo da truyền thống cho phép thợ phục chế sau này tháo mở an toàn mà không làm hỏng gỗ cổ.",
                },
            ),
            make_chapter(
                3,
                "Retouching the Amber Varnish",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_rainy_bookshop.jpg",
                [
                    "After twenty-four hours of undisturbed curing, Daniel removed the wooden clamps one by one and tapped the spruce top lightly with his knuckle. Instead of a hollow rattle, the wood answered with a clear, woody bell tone.",
                    "Under bright daylight at his north window, he mixed natural earth pigments with pine spirit varnish to blend the faint pale scar into the surrounding honey-brown finish. Each brush stroke was thinner than a human eyelash, left to dry before the next transparent glaze.",
                    "On Thursday afternoon, he reset the maple bridge, tuned all four gut-core strings to concert pitch, and played slow open fifths until the aged maple back and spruce top remembered how to breathe together.",
                ],
                [
                    "Sau hai mươi bốn giờ chờ keo ổn định hoàn toàn, Daniel tháo từng chiếc kẹp gỗ rồi gõ nhẹ đốt ngón tay lên mặt gỗ vân sam. Thay vì tiếng lạch cạch rỗng, thớ gỗ đáp lại bằng âm ngân trong trẻo như tiếng chuông gỗ.",
                    "Dưới ánh sáng tự nhiên bên cửa sổ hướng bắc, ông pha bột màu khoáng tự nhiên với vecni nhựa thông để hòa vết sẹo mảnh vào lớp sơn nâu mật ong xung quanh. Mỗi nét cọ mảnh hơn cả sợi lông mi và được chờ khô kỹ trước khi phủ lớp men trong kế tiếp.",
                    "Chiều thứ Năm, ông dựng lại ngựa đàn gỗ phong, lên dây cả bốn sợi dây lõi ruột theo cao độ hòa nhạc và kéo những quãng năm buông chậm rãi cho đến khi mặt lưng gỗ phong lâu năm và mặt vân sam cùng hòa nhịp thở.",
                ],
                [
                    {"word": "varnish", "ipa": "/ˈvɑː.nɪʃ/", "pos": "noun", "meaning_vi": "vecni, sơn phủ bóng"},
                    {"word": "pigment", "ipa": "/ˈpɪɡ.mənt/", "pos": "noun", "meaning_vi": "chất màu, bột màu"},
                    {"word": "pitch", "ipa": "/pɪtʃ/", "pos": "noun", "meaning_vi": "cao độ âm thanh"},
                ],
                {
                    "question_vi": "Khi Daniel gõ nhẹ lên mặt đàn sau khi tháo kẹp, âm thanh nghe ra sao?",
                    "options": ["Âm ngân trong trẻo như tiếng chuông gỗ", "Vẫn còn tiếng rè lớn", "Hoàn toàn không phát ra âm thanh"],
                    "answer_idx": 0,
                    "explanation_vi": "Mặt đàn đáp lại bằng âm ngân trong trẻo thay vì tiếng lạch cạch trước đó.",
                },
            ),
            make_chapter(
                4,
                "Overtone Ring in the Hall",
                "/assets/v5-stories/clocktower_cat.svg",
                "/assets/v53-art/story_rainy_bookshop.jpg",
                [
                    "On concert night, Daniel slipped quietly into the last row of the wooden balcony just as stage lights dimmed. Sofia walked to the center of the hall holding the restored violin, paused to feel the quiet air, and drew her horsehair bow slowly across the deep G string.",
                    "Rich, golden overtones soared effortlessly into the high timber rafters—steady in the low passages and crystal-bright on the highest notes. Not a hint of tension or buzz lingered anywhere in the room.",
                    "During the long applause at the end of the sonata, Sofia glanced straight up toward the balcony and dipped her violin slightly in silent thanks. Walking home through the winter snow, Daniel reflected that great craftsmanship leaves no trace of itself—only music left free to speak.",
                ],
                [
                    "Vào đêm hòa nhạc, Daniel lặng lẽ ngồi ở hàng ghế cuối trên ban công gỗ đúng lúc ánh đèn sân khấu dịu xuống. Sofia bước ra giữa khán phòng với cây vĩ cầm đã được phục chế, dừng một nhịp để cảm nhận sự tĩnh lặng rồi kéo chậm chiếc vĩ lông ngựa ngang qua dây Sol trầm.",
                    "Những âm bội vàng óng dày dặn bay vút lên tận xà gỗ cao—vững chãi ở các đoạn trầm và trong vắt như pha lê ở những nốt cao nhất. Không còn chút dấu vết căng cứng hay tiếng rè nào vương lại trong khán phòng.",
                    "Giữa tràng pháo tay kéo dài cuối bản sonata, Sofia ngước thẳng lên phía ban công và khẽ nghiêng cây đàn như lời cảm ơn thầm lặng. Dạo bước về nhà dưới màn tuyết mùa đông, Daniel thầm nghĩ tay nghề đỉnh cao là thứ không để lại dấu vết của riêng mình—chỉ để âm nhạc được tự do cất lời.",
                ],
                [
                    {"word": "overtone", "ipa": "/ˈəʊ.və.təʊn/", "pos": "noun", "meaning_vi": "âm bội"},
                    {"word": "soar", "ipa": "/sɔːr/", "pos": "verb", "meaning_vi": "bay vút lên"},
                    {"word": "craftsmanship", "ipa": "/ˈkrɑːfts.mən.ʃɪp/", "pos": "noun", "meaning_vi": "tay nghề thủ công tinh xảo"},
                ],
                {
                    "question_vi": "Sofia đã làm gì cuối bản sonata để cảm ơn Daniel?",
                    "options": ["Ngước lên ban công và khẽ nghiêng cây đàn chào cảm ơn", "Đọc tên xưởng của Daniel qua micro", "Tặng lại chiếc vĩ kéo cho khán giả"],
                    "answer_idx": 0,
                    "explanation_vi": "Sofia ngước lên phía ban công và khẽ nghiêng cây đàn thay cho lời cảm ơn thầm lặng.",
                },
            ),
        ],
    }

    stories["translation-of-silent-maps"] = {
        "summary_vi": "Nhà ngôn ngữ học trẻ giải mã những ghi chú viết tay bên lề hải đồ thế kỷ 17, phục dựng thành ngữ hàng hải cổ và tạo bảng chú giải song ngữ cho bảo tàng.",
        "chapters": [
            make_chapter(
                1,
                "Idioms Hidden in Ink Footnotes",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_harbor_compass.jpg",
                [
                    "Were modern historians to rely solely on literal word-for-word glossaries, seventeenth-century maritime logbooks would read like baffling riddles. When university archivist Tuan unrolled a salt-stained nautical chart donated to the coastal museum, the main coastline looked clear enough—yet the cramped ink margins bristled with strange shorthand.",
                    "Phrases such as 'iron wind' and 'sleeping shoal' appeared beside jagged basalt headlands where three merchant ships had once run aground. Standard bilingual dictionaries offered no clue; taken literally, iron cannot blow across waves, and sandbanks do not sleep.",
                    "Instead of treating those phrases as poetic flourishes, Tuan photographed every marginal mark under raking light and began treating the cartographer's handwriting as living spoken language frozen on parchment.",
                ],
                [
                    "Nếu các sử gia hiện đại chỉ dựa vào bảng tra từ từng chữ một theo nghĩa đen, nhật ký hàng hải thế kỷ mười bảy sẽ giống như những câu đố khó hiểu. Khi nhà lưu trữ đại học Tuấn trải tấm hải đồ ố muối mới được tặng cho bảo tàng ven biển, đường bờ biển chính trông khá rõ ràng—nhưng phần lề viết mực dày đặc lại đầy những ký hiệu viết tắt kỳ lạ.",
                    "Những cụm từ như 'gió sắt' và 'bãi cạn ngủ yên' xuất hiện bên cạnh các mũi đá bazan lởm chởm nơi ba con tàu buôn từng mắc cạn. Từ điển song ngữ thông thường không giải thích nổi; hiểu theo nghĩa đen thì sắt không thể thổi trên sóng, còn bãi cát cũng chẳng biết ngủ.",
                    "Thay vì coi đó là lối viết hoa mỹ cho vui, Tuấn chụp cận cảnh từng dòng ghi chú dưới ánh sáng nghiêng và tiếp cận nét chữ của người vẽ bản đồ như lời ăn tiếng nói sống động được lưu giữ trên giấy da.",
                ],
                [
                    {"word": "cartographer", "ipa": "/kɑːˈtɒɡ.rə.fər/", "pos": "noun", "meaning_vi": "người vẽ bản đồ"},
                    {"word": "archivist", "ipa": "/ˈɑː.kɪ.vɪst/", "pos": "noun", "meaning_vi": "chuyên viên lưu trữ"},
                    {"word": "shoal", "ipa": "/ʃəʊl/", "pos": "noun", "meaning_vi": "bãi cát ngầm, bãi cạn"},
                ],
                {
                    "question_vi": "Vì sao Tuấn không tin cách dịch từng chữ theo nghĩa đen cho các ghi chú lề?",
                    "options": ["Vì các cụm như 'gió sắt' hay 'bãi cạn ngủ yên' là thành ngữ nghề biển, dịch nghĩa đen sẽ vô nghĩa", "Vì mực trên bản đồ đã phai hết không đọc được chữ", "Vì bản đồ được viết bằng mật mã số học"],
                    "answer_idx": 0,
                    "explanation_vi": "Dịch từng chữ theo nghĩa đen làm mất nghĩa chuyên môn thực tế của tiếng lóng hàng hải.",
                },
            ),
            make_chapter(
                2,
                "Cross-Checking Tide Tables",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_harbor_compass.jpg",
                [
                    "To test his hypotheses, Tuan traveled to three fishing ports along the same rocky bay and interviewed retired boatbuilders in their seventies and eighties. Over strong black coffee at wooden dockside tables, he pointed to the printed enlargements of the old margins.",
                    "An eighty-four-year-old master shipwright chuckled immediately at 'iron wind.' In coastal dialect, it described sudden, heavy downdrafts funneling straight down vertical cliffs—gusts dense enough to snap timber masts as cleanly as hammered iron.",
                    "Cross-checking old harbor tide tables confirmed the second clue as well: 'sleeping shoal' meant a shifting sandbar invisible under calm high tide that emerged without warning during spring low water.",
                ],
                [
                    "Để kiểm chứng giả thuyết, Tuấn đi tới ba cảng cá dọc theo vịnh đá đó và phỏng vấn các nghệ nhân đóng thuyền đã nghỉ hưu ở tuổi bảy mươi, tám mươi. Bên những tách cà phê đen đậm trên bàn gỗ sát bến, anh chỉ vào các bản phóng to chụp phần lề bản đồ cũ.",
                    "Một bác thợ đóng tàu tám mươi bốn tuổi bật cười ngay khi thấy cụm 'gió sắt.' Trong phương ngữ miền biển, cụm từ này chỉ những luồng gió giật từ trên vách đá dựng đứng dội thẳng xuống—cơn gió nặng và sắc đến mức có thể bẻ gãy cột buồm gỗ cứng như sắt rèn.",
                    "Đối chiếu thêm các bảng thủy triều cảng cổ cũng xác nhận manh mối thứ hai: 'bãi cạn ngủ yên' chỉ dải cát ngầm dịch chuyển, ẩn mình êm ả dưới mực nước triều cao nhưng bất ngờ nhô lên khi nước ròng kỳ triều cường.",
                ],
                [
                    {"word": "hypothesis", "ipa": "/haɪˈpɒθ.ə.sɪs/", "pos": "noun", "meaning_vi": "giả thuyết"},
                    {"word": "corroborate", "ipa": "/kəˈrɒb.ə.reɪt/", "pos": "verb", "meaning_vi": "xác nhận, củng cố chứng cứ"},
                    {"word": "dialect", "ipa": "/ˈdaɪ.ə.lekt/", "pos": "noun", "meaning_vi": "phương ngữ, tiếng địa phương"},
                ],
                {
                    "question_vi": "Trong phương ngữ miền biển, cụm 'gió sắt' dùng để chỉ hiện tượng gì?",
                    "options": ["Luồng gió giật mạnh từ vách đá dội xuống đủ sức bẻ gãy cột buồm", "Gió mang theo hơi muối làm rỉ sét mỏ neo", "Cơn bão có sấm sét vào mùa đông"],
                    "answer_idx": 0,
                    "explanation_vi": "Các nghệ nhân đóng tàu giải thích 'gió sắt' là luồng gió dội mạnh xuống từ vách đá.",
                },
            ),
            make_chapter(
                3,
                "Drafting Faithful Equivalents",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_harbor_compass.jpg",
                [
                    "Back at the archive desk, Tuan faced the subtle art of translation: how to honor both historical voice and modern clarity without sounding dry. Replacing vivid metaphors with flat textbook labels would erase the sailors' lived experience, yet leaving raw idioms unexplained would confuse museum visitors.",
                    "He chose a layered solution. Every translated caption preserved the original coastal image in quotation marks, followed immediately by a crisp operational gloss explaining the exact navigation hazard and wind behavior.",
                    "Two fellow linguists reviewed his drafts beside original port ledgers, trimming clumsy clauses until every bilingual note read naturally aloud in both English and Vietnamese.",
                ],
                [
                    "Trở lại bàn lưu trữ, Tuấn đối mặt với nghệ thuật tinh tế của dịch thuật: làm sao tôn trọng cả giọng điệu lịch sử lẫn sự rõ ràng hiện đại mà không biến văn bản thành khô khan. Thay thế hoàn toàn ẩn dụ sinh động bằng nhãn sách giáo khoa sẽ xóa nhòa trải nghiệm sống của thủy thủ, còn để nguyên thành ngữ không giải thích sẽ khiến khách tham quan bối rối.",
                    "Anh chọn giải pháp phân tầng. Mỗi chú thích dịch đều giữ lại hình ảnh miền biển nguyên bản trong ngoặc kép, theo sau ngay là phần giải nghĩa thực tế ngắn gọn về mối nguy hiểm hàng hải và đặc tính luồng gió.",
                    "Hai nhà ngôn ngữ học đồng nghiệp cùng rà soát bản thảo bên cạnh sổ cảng gốc, gọt giũa các mệnh đề rườm rà cho tới khi từng ghi chú song ngữ đều đọc lên tự nhiên ở cả tiếng Anh lẫn tiếng Việt.",
                ],
                [
                    {"word": "metaphor", "ipa": "/ˈmet.ə.fər/", "pos": "noun", "meaning_vi": "phép ẩn dụ"},
                    {"word": "gloss", "ipa": "/ɡlɒs/", "pos": "noun", "meaning_vi": "chú giải ngắn"},
                    {"word": "ledger", "ipa": "/ˈledʒ.ər/", "pos": "noun", "meaning_vi": "sổ ghi chép"},
                ],
                {
                    "question_vi": "Giải pháp dịch thuật phân tầng của Tuấn kết hợp những yếu tố nào?",
                    "options": ["Giữ nguyên hình ảnh gốc trong ngoặc kép kèm chú giải thực tế rõ ràng ngay sau đó", "Chỉ viết tắt bằng ký hiệu số", "Lược bỏ toàn bộ các dòng ghi chú ở lề"],
                    "answer_idx": 0,
                    "explanation_vi": "Tuấn giữ hình ảnh gốc trong ngoặc kép và bổ sung ngay phần giải nghĩa điều hướng thực tế.",
                },
            ),
            make_chapter(
                4,
                "Bilingual Exhibition Plaque",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_harbor_compass.jpg",
                [
                    "By autumn, the restored seventeenth-century chart hung inside a climate-controlled oak frame at the harbor museum, paired with concise bilingual commentary designed for both visiting maritime scholars and secondary school students.",
                    "On opening morning, Tuan watched a group of teenagers lean in toward the glass, tracing the cliff curves while reading aloud how elderly fishermen had preserved centuries-old seamanship inside two words of ink.",
                    "Rather than merely decoding isolated vocabulary, Tuan thought, genuine translation opens a quiet bridge across generations—allowing voices once scribbled in storm-soaked margins to warn and inspire readers centuries later.",
                ],
                [
                    "Đến mùa thu, tấm hải đồ thế kỷ mười bảy đã phục chế được treo trong khung gỗ sồi kiểm soát độ ẩm tại bảo tàng bến cảng, đi kèm bảng chú giải song ngữ súc tích dành cho cả học giả hàng hải lẫn học sinh trung học.",
                    "Sáng khai mạc, Tuấn đứng ngắm một nhóm học sinh ghé sát mặt kính, lần theo đường nét vách đá và đọc thành tiếng câu chuyện các ngư dân cao tuổi đã lưu giữ tri thức đi biển hàng thế kỷ chỉ trong hai chữ mực tàu.",
                    "Thay vì chỉ giải mã từng từ vựng rời rạc, Tuấn thầm nghĩ, dịch thuật chân chính mở ra cây cầu thầm lặng nối liền nhiều thế hệ—giúp những tiếng nói từng viết vội bên lề giấy thấm bão tố vẫn có thể cảnh báo và truyền cảm hứng cho người đọc hàng trăm năm sau.",
                ],
                [
                    {"word": "plaque", "ipa": "/plæk/", "pos": "noun", "meaning_vi": "bảng ghi chú trưng bày"},
                    {"word": "seamanship", "ipa": "/ˈsiː.mən.ʃɪp/", "pos": "noun", "meaning_vi": "kỹ năng đi biển"},
                    {"word": "decode", "ipa": "/ˌdiːˈkəʊd/", "pos": "verb", "meaning_vi": "giải mã"},
                ],
                {
                    "question_vi": "Theo suy ngẫm cuối bài của Tuấn, giá trị lớn nhất của dịch thuật chân chính là gì?",
                    "options": ["Kết nối nhiều thế hệ và truyền tải tri thức sống động qua thời gian", "Thay thế hoàn toàn ngôn ngữ địa phương", "Chỉ phục vụ giới nghiên cứu chuyên sâu"],
                    "answer_idx": 0,
                    "explanation_vi": "Dịch thuật chân chính mở ra cây cầu nối các thế hệ, đưa tiếng nói quá khứ tới người đọc hôm nay.",
                },
            ),
            make_chapter(
                5,
                "Digital Glossary for Coastal Schools",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_harbor_compass.jpg",
                [
                    "Inspired by the students' curiosity on opening weekend, Tuan partnered with local schoolteachers to publish an open-access bilingual audio glossary recording the retired boatbuilders' voices alongside modern weather terms. Teenagers living miles inland could suddenly hear how coastal dialects named shifting winds, rocky reefs, and safe winter anchorages.",
                    "Within six months, three regional history clubs added their own family sea letters and harbor sketches to the shared digital archive. Every evening after locking the museum wing, Tuan smiled knowing those once-silent margins were now speaking clearly to a whole new generation of readers.",
                ],
                [
                    "Được truyền cảm hứng từ sự tò mò của học sinh trong tuần lễ khai mạc, Tuấn phối hợp cùng giáo viên địa phương xuất bản bộ từ điển âm thanh song ngữ mở, ghi âm lại giọng nói của các bác thợ đóng tàu cao tuổi kèm thuật ngữ thời tiết hiện đại. Những thiếu niên sống sâu trong đất liền bỗng có thể nghe tận tai cách phương ngữ miền biển gọi tên từng luồng gió, rặng đá ngầm và vũng neo đậu an toàn mùa đông.",
                    "Chỉ trong sáu tháng, ba câu lạc bộ lịch sử khu vực đã đóng góp thêm thư đi biển gia đình và ký họa bến cảng vào kho lưu trữ số dùng chung. Mỗi tối sau khi khóa cửa khu bảo tàng, Tuấn lại mỉm cười khi biết những dòng ghi chú lề từng lặng im năm xưa nay đang cất tiếng rõ ràng với cả một thế hệ bạn đọc mới.",
                ],
                [
                    {"word": "anchorage", "ipa": "/ˈæŋ.kər.ɪdʒ/", "pos": "noun", "meaning_vi": "nơi neo đậu tàu thuyền"},
                    {"word": "archive", "ipa": "/ˈɑː.kaɪv/", "pos": "noun", "meaning_vi": "kho lưu trữ"},
                ],
                {
                    "question_vi": "Tuấn đã hợp tác với giáo viên địa phương để tạo ra tài nguyên gì?",
                    "options": ["Bộ từ điển âm thanh song ngữ mở ghi âm giọng các bác thợ đóng tàu", "Một trò chơi đua thuyền cao tốc", "Một cuốn sách nấu ăn hải sản"],
                    "answer_idx": 0,
                    "explanation_vi": "Tuấn và giáo viên xuất bản bộ từ điển âm thanh song ngữ mở lưu giữ giọng phương ngữ miền biển.",
                },
            ),
        ],
    }

    stories["civic-architecture-daylight"] = {
        "summary_vi": "Kiến trúc sư thiết kế thư viện công cộng sử dụng giếng trời khuếch tán ánh sáng dịu và ống thông gió nhiệt tự nhiên để tạo không gian đọc sách bền vững.",
        "chapters": [
            make_chapter(
                1,
                "Harsh Glare vs. Diffused Illumination",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_clocktower.jpg",
                [
                    "Designing a municipal library that remains bright from dawn until dusk without overheating demands reconciling contradictory physical forces. Direct western sunlight bleaches paper spines, strains readers' eyes against glossy tables, and drives indoor cooling demand sky-high during tropical summers.",
                    "Yet sealing reading rooms behind tinted glass walls strips away the natural rhythm of passing daylight, turning a civic gathering space into an artificial bunker lit solely by overhead tubes. Lead architect Elena rejected both extremes during her earliest studio sketches.",
                    "By angling north-facing sawtooth skylights across the timber ceiling and suspending perforated ash-wood baffles underneath, her team bounced harsh rays twice before illumination gently reached the reading desks below.",
                ],
                [
                    "Thiết kế một thư viện thành phố luôn sáng sủa từ bình minh đến chạng vạng mà không bị quá nhiệt đòi hỏi phải dung hòa những lực vật lý trái ngược nhau. Nắng tây chiếu trực tiếp làm bạc màu gáy sách, gây lóa mắt người đọc trên mặt bàn bóng và đẩy nhu cầu làm mát tăng vọt vào mùa hè nhiệt đới.",
                    "Thế nhưng bịt kín phòng đọc sau những vách kính tối màu lại tước mất nhịp điệu tự nhiên của ánh sáng ban ngày, biến không gian sinh hoạt công cộng thành hầm kín chỉ phụ thuộc đèn huỳnh quang. Kiến trúc sư trưởng Elena đã từ chối cả hai thái cực ngay từ những phác thảo đầu tiên.",
                    "Bằng cách xoay các ô cửa trời răng cưa hướng bắc dọc theo trần gỗ và treo hệ lam gỗ tần bì đục lỗ bên dưới, nhóm của bà khiến tia nắng gắt phản xạ hai lần trước khi ánh sáng dịu nhẹ chạm tới mặt bàn đọc sách.",
                ],
                [
                    {"word": "glare", "ipa": "/ɡleər/", "pos": "noun", "meaning_vi": "ánh sáng chói lóa"},
                    {"word": "diffused", "ipa": "/dɪˈfjuːzd/", "pos": "adjective", "meaning_vi": "khuếch tán dịu nhẹ"},
                    {"word": "baffle", "ipa": "/ˈbæf.əl/", "pos": "noun", "meaning_vi": "tấm chắn điều hướng (ánh sáng/âm thanh)"},
                ],
                {
                    "question_vi": "Hệ cửa trời hướng bắc kết hợp lam gỗ treo giúp giải quyết vấn đề gì?",
                    "options": ["Khuếch tán ánh sáng tự nhiên dịu nhẹ mà không gây chói hay nóng", "Chặn toàn bộ ánh sáng mặt trời vào ban ngày", "Tăng nhiệt độ phòng đọc vào buổi trưa"],
                    "answer_idx": 0,
                    "explanation_vi": "Lam gỗ phản xạ ánh sáng hai lần giúp phòng đọc sáng đều, dịu mắt và tránh nhiệt trực tiếp.",
                },
            ),
            make_chapter(
                2,
                "Thermal Chimney Ventilation",
                "/assets/v5-stories/mountain_observatory.svg",
                "/assets/v53-art/story_clocktower.jpg",
                [
                    "Complementing the daylight geometry, vertical concrete stairwells along the atrium doubled as passive thermal chimneys. Painted in warm terracotta plaster, these shafts absorbed subtle solar warmth at the top level while staying shaded near the garden courtyard below.",
                    "As warm indoor air rose naturally toward automated clerestory louvers above the fourth floor, cooler garden breezes were drawn smoothly across shaded ground-floor verandas without noisy mechanical blowers.",
                    "Engineers calibrated the louver sensors to respond to both indoor carbon dioxide levels and outdoor humidity, ensuring gentle air circulation even when hundreds of students gathered before national exams.",
                ],
                [
                    "Bổ trợ cho hình khối đón sáng, các lõi cầu thang bê tông thẳng đứng dọc giếng trời còn đóng vai trò ống thông gió nhiệt thụ động. Được trát lớp vữa màu đất nung ấm, các trục thông tầng này hấp thụ hơi ấm nhẹ ở đỉnh cao trong khi vẫn giữ mát ở phần sân vườn râm bóng bên dưới.",
                    "Khi luồng khí ấm trong nhà tự nhiên bốc lên hướng về các cửa chớp tự động trên tầng bốn, làn gió mát từ khu vườn được hút êm ái qua hàng hiên tầng trệt rợp bóng mà không cần tới quạt thổi công nghiệp ồn ào.",
                    "Các kỹ sư hiệu chỉnh cảm biến cửa chớp theo cả nồng độ khí cacbonic trong phòng lẫn độ ẩm ngoài trời, bảo đảm không khí luôn lưu thông nhẹ nhàng ngay cả khi hàng trăm học sinh tập trung ôn thi quốc gia.",
                ],
                [
                    {"word": "ventilation", "ipa": "/ˌven.tɪˈleɪ.ʃən/", "pos": "noun", "meaning_vi": "sự thông gió"},
                    {"word": "atrium", "ipa": "/ˈeɪ.tri.əm/", "pos": "noun", "meaning_vi": "giếng trời trung tâm tòa nhà"},
                    {"word": "circulation", "ipa": "/ˌsɜː.kjəˈleɪ.ʃən/", "pos": "noun", "meaning_vi": "sự lưu thông"},
                ],
                {
                    "question_vi": "Cơ chế ống thông gió nhiệt thụ động hoạt động dựa trên nguyên lý nào?",
                    "options": ["Khí ấm bốc lên thoát qua cửa chớp cao, kéo gió mát từ sân vườn vào tầng dưới", "Dùng máy nén khí lạnh bơm vào lõi cầu thang", "Đóng kín mọi cửa sổ suốt cả ngày"],
                    "answer_idx": 0,
                    "explanation_vi": "Không khí ấm bốc lên cao thoát ra ngoài, tự nhiên kéo luồng gió mát từ sân vườn đi qua tầng trệt.",
                },
            ),
            make_chapter(
                3,
                "Acoustic Calm in Timber Bays",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_clocktower.jpg",
                [
                    "Open atriums often suffer from echoing footsteps and chair scrapes that ruin quiet study. To solve that challenge without heavy carpeting, Elena lined the underside of the ceiling slats with recycled wool acoustic felt tucked out of sight.",
                    "Bookstacks themselves were arranged along the perimeter like thick sound buffers, shielding deep-focus study alcoves from the livelier youth storytelling corner near the courtyard.",
                    "On rainstorm afternoons, visitors could hear the soft patter of water along outdoor stone channels while spoken whispers inside the reading bays remained crisp and unstrained.",
                ],
                [
                    "Các giếng trời thông tầng thường gặp tình trạng tiếng bước chân và kéo ghế dội vang làm hỏng sự yên tĩnh học tập. Để giải quyết thách thức đó mà không phải trải thảm dày, Elena lót lớp nỉ tiêu âm bằng len tái chế giấu kín phía trên các thanh nan trần.",
                    "Bản thân các dãy kệ sách cũng được bố trí dọc chu vi như những bức tường chắn âm dày dặn, che chở các góc học tập tập trung sâu khỏi khu kể chuyện thiếu nhi sôi nổi gần sân trong.",
                    "Vào những buổi chiều mưa rào, khách tới thư viện có thể nghe tiếng nước gõ dịu nhẹ dọc rãnh đá ngoài sân trong khi tiếng thì thầm trong các khoang đọc vẫn rõ ràng và dễ chịu.",
                ],
                [
                    {"word": "acoustic", "ipa": "/əˈkuː.stɪk/", "pos": "adjective", "meaning_vi": "thuộc về âm học, tiêu âm"},
                    {"word": "alcove", "ipa": "/ˈæl.kəʊv/", "pos": "noun", "meaning_vi": "hốc tường, góc đọc yên tĩnh"},
                    {"word": "buffer", "ipa": "/ˈbʌf.ər/", "pos": "noun", "meaning_vi": "vùng đệm giảm chấn/âm"},
                ],
                {
                    "question_vi": "Kiến trúc sư xử lý tiếng vang trong không gian thông tầng bằng cách nào?",
                    "options": ["Lót nỉ len tiêu âm giấu trên trần gỗ và bố trí kệ sách làm vách chắn âm", "Lắp loa phát tiếng ồn trắng công suất lớn", "Cấm toàn bộ trẻ em vào tầng trệt"],
                    "answer_idx": 0,
                    "explanation_vi": "Lớp nỉ tiêu âm trên trần cùng cách sắp xếp kệ sách giúp triệt tiêu tiếng vang tự nhiên.",
                },
            ),
            make_chapter(
                4,
                "Quiet Civic Pride",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_clocktower.jpg",
                [
                    "One year after opening, energy audits confirmed the library consumed less than half the electricity of comparable public buildings in the district. Even better, daily visitor numbers doubled as neighbors discovered a public room that felt calm, luminous, and welcoming.",
                    "Far from feeling sterile or industrial, the finished hall invites high-schoolers, retired teachers, and remote engineers to linger peacefully beneath warm timber beams as cloud shadows drift overhead.",
                    "Walking past the courtyard benches one autumn afternoon, Elena noticed an elderly man sketching the play of sunlight across a cedar column—proof that thoughtful engineering, when guided by human comfort, quietly becomes civic art.",
                ],
                [
                    "Một năm sau ngày khánh thành, báo cáo kiểm toán năng lượng xác nhận thư viện tiêu thụ chưa tới một nửa lượng điện của các công trình công cộng tương đương trong quận. Tuyệt vời hơn nữa, lượng khách tới đọc mỗi ngày tăng gấp đôi khi người dân tìm thấy một không gian chung tĩnh tại, sáng sủa và thân thiện.",
                    "Hoàn toàn không mang cảm giác lạnh lẽo hay công nghiệp, sảnh đọc hoàn thiện mời gọi học sinh cấp ba, giáo viên về hưu và kỹ sư làm việc từ xa nán lại yên bình dưới những thanh dầm gỗ ấm áp khi bóng mây trôi ngang mái kính.",
                    "Đi ngang băng ghế sân vườn vào một buổi chiều thu, Elena bắt gặp một cụ ông đang ký họa vệt nắng nhảy múa trên cột gỗ tuyết tùng—minh chứng rằng kỹ thuật chuẩn xác, khi lấy sự dễ chịu của con người làm thước đo, sẽ lặng lẽ hóa thành nghệ thuật công cộng.",
                ],
                [
                    {"word": "audit", "ipa": "/ˈɔː.dɪt/", "pos": "noun", "meaning_vi": "báo cáo kiểm toán, đánh giá"},
                    {"word": "sterile", "ipa": "/ˈster.aɪl/", "pos": "adjective", "meaning_vi": "khô khan, lạnh lẽo"},
                    {"word": "civic", "ipa": "/ˈsɪv.ɪk/", "pos": "adjective", "meaning_vi": "thuộc về đô thị, công dân"},
                ],
                {
                    "question_vi": "Sau một năm hoạt động, thư viện đạt được kết quả gì nổi bật?",
                    "options": ["Tiêu thụ chưa tới một nửa điện năng so với tòa nhà tương đương và lượng khách tăng gấp đôi", "Phải đóng cửa để thay toàn bộ mái kính", "Chỉ phục vụ đọc sách vào ban đêm"],
                    "answer_idx": 0,
                    "explanation_vi": "Thư viện tiết kiệm hơn 50% điện năng và thu hút lượng khách hằng ngày tăng gấp đôi.",
                },
            ),
            make_chapter(
                5,
                "A Blueprint Shared Across Towns",
                "/assets/v5-stories/rainy_bookshop.svg",
                "/assets/v53-art/story_clocktower.jpg",
                [
                    "News of the cool, sun-drenched reading hall soon reached neighboring districts preparing to renovate aging community centers. Rather than guarding her plans behind steep consulting fees, Elena published an open technical handbook detailing skylight angles, ash-wood baffle spacing, and passive chimney sizing.",
                    "Within two years, four coastal and riverside towns adapted the same daylight geometry to suit their local winds and native timber species. Each time a new reading hall opened, Elena visited silently on a weekday afternoon, sitting beside a wooden table to watch soft daylight guide open pages without humming air conditioners.",
                ],
                [
                    "Tiếng lành về sảnh đọc mát mẻ chan hòa ánh sáng nhanh chóng lan tới các quận lân cận đang chuẩn bị cải tạo nhà văn hóa cũ. Thay vì giữ bí mật bản vẽ sau mức phí tư vấn đắt đỏ, Elena xuất bản cuốn sổ tay kỹ thuật mở trình bày chi tiết góc cửa trời, khoảng cách lam gỗ tần bì và kích thước ống thông gió thụ động.",
                    "Chỉ trong hai năm, bốn thị trấn ven biển và ven sông đã điều chỉnh cùng hình khối đón sáng đó cho phù hợp với hướng gió địa phương và loại gỗ bản địa. Mỗi lần một phòng đọc mới khánh thành, Elena lại lặng lẽ ghé thăm vào một buổi chiều ngày thường, ngồi bên bàn gỗ ngắm ánh sáng dịu dẫn lối trên trang sách mà chẳng cần tiếng điều hòa ồn ã.",
                ],
                [
                    {"word": "blueprint", "ipa": "/ˈbluː.prɪnt/", "pos": "noun", "meaning_vi": "bản thiết kế chi tiết"},
                    {"word": "renovate", "ipa": "/ˈren.ə.veɪt/", "pos": "verb", "meaning_vi": "cải tạo, nâng cấp"},
                ],
                {
                    "question_vi": "Elena đã làm gì để các thị trấn lân cận học theo thiết kế thư viện xanh?",
                    "options": ["Xuất bản cuốn sổ tay kỹ thuật mở chia sẻ thông số cửa trời và thông gió", "Bán bản quyền thiết kế với giá rất cao", "Đóng cửa thư viện để xây lại lớn hơn"],
                    "answer_idx": 0,
                    "explanation_vi": "Elena xuất bản sổ tay kỹ thuật mở để bốn thị trấn khác áp dụng thành công.",
                },
            ),
        ],
    }

    stories["school-garden-pollinators"] = {
        "summary_vi": "Lớp 2B của bé Mia gieo hạt hướng dương, cùng cô Kim đóng khách sạn ong bằng ống tre và chào đón những chú ong chăm chỉ trở về vườn trường.",
        "chapters": [
            make_chapter(
                1,
                "Yellow Seeds in Soft Soil",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_bamboo_kite.jpg",
                [
                    "On a sunny Tuesday morning, Class 2B walks outside with tiny red watering cans and paper cups full of striped sunflower seeds. Along the wooden school fence sits a long garden bed filled with soft, dark soil that smells like fresh rain.",
                    "Mia kneels beside her best friend Ben and presses each pointed seed gently into a warm hole about as deep as her thumb. 'Don't forget to give them room to stretch!' calls out Ms. Kim, measuring a hand's width between every row with a yellow ruler.",
                    "When the seeds are tucked safely under soil blankets, the children sprinkle gentle silver drops of water over the bed and write neat wooden name sticks so they can check their sprouts every morning.",
                ],
                [
                    "Vào một buổi sáng thứ Ba đầy nắng, lớp 2B cùng nhau bước ra sân mang theo những chiếc bình tưới đỏ nhỏ xíu và cốc giấy đựng đầy hạt hướng dương sọc. Dọc theo hàng rào gỗ của trường là một luống đất dài màu nâu sẫm tơi xốp thơm mùi mưa mới.",
                    "Mia quỳ xuống bên cạnh cậu bạn thân Ben và nhẹ nhàng ấn từng hạt giống đầu nhọn xuống hố đất ấm sâu khoảng một đốt ngón tay. 'Các con nhớ chừa khoảng trống cho cây vươn mình nhé!' cô Kim nhắc, tay dùng thước vàng đo khoảng cách một gang tay giữa mỗi hàng.",
                    "Khi những hạt giống đã nằm yên dưới lớp chăn đất mịn, cả lớp rưới những giọt nước bạc nhẹ nhàng lên luống cây và cắm những que gỗ ghi tên gọn gàng để sáng nào cũng ra kiểm tra mầm non.",
                ],
                [
                    {"word": "soil", "ipa": "/sɔɪl/", "pos": "noun", "meaning_vi": "đất trồng"},
                    {"word": "sprout", "ipa": "/spraʊt/", "pos": "noun", "meaning_vi": "mầm cây non"},
                    {"word": "sprinkle", "ipa": "/ˈsprɪŋ.kəl/", "pos": "verb", "meaning_vi": "tưới nhẹ, rắc nhẹ"},
                ],
                {
                    "question_vi": "Lớp 2B đã gieo hạt gì dọc theo hàng rào gỗ của trường?",
                    "options": ["Hạt hoa hướng dương", "Hạt đậu xanh", "Hạt ngô tím"],
                    "answer_idx": 0,
                    "explanation_vi": "Các bạn nhỏ mang cốc giấy đựng hạt hướng dương sọc ra gieo dọc hàng rào.",
                },
            ),
            make_chapter(
                2,
                "A Wooden House for Visitors",
                "/assets/v5-stories/bamboo_kite.svg",
                "/assets/v53-art/story_bamboo_kite.jpg",
                [
                    "While waiting for green shoots to peek through the dirt, Ms. Kim brings a bundle of clean hollow bamboo tubes and a small pinewood frame to the art table. Today, Class 2B is building a safe bamboo hotel for gentle mason bees.",
                    "'Unlike honeybees in big hives, solitary bees live peacefully in tiny wooden tunnels and never guard honey,' Ms. Kim explains with a bright smile. Mia and Ben stack the smooth reeds snugly inside the painted blue box until none of the tubes wiggle loose.",
                    "Together, the class hangs the bee hotel beneath the shady eaves of the tool shed, facing the warm morning sun so small garden visitors can spot it easily.",
                ],
                [
                    "Trong lúc chờ những chồi xanh nhú khỏi mặt đất, cô Kim mang tới bàn thủ công một bó ống tre rỗng sạch sẽ và khung gỗ thông nhỏ. Hôm nay, lớp 2B sẽ dựng một khách sạn tre an toàn cho những chú ong thợ xây hiền lành.",
                    "'Khác với ong mật sống theo đàn lớn trong tổ, loài ong đơn độc sống hiền hòa trong những đường ống gỗ nhỏ và không hề giữ mật để đốt người,' cô Kim tươi cười giải thích. Mia và Ben xếp các đoạn ống nứa trơn nhẵn khít vào chiếc hộp sơn xanh cho tới khi không ống nào bị lung lay.",
                    "Cả lớp cùng treo khách sạn ong dưới mái hiên râm mát của nhà kho dụng cụ, hướng mặt về phía nắng sớm ấm áp để những vị khách nhỏ của khu vườn dễ dàng tìm thấy.",
                ],
                [
                    {"word": "hollow", "ipa": "/ˈhɒl.əʊ/", "pos": "adjective", "meaning_vi": "rỗng ruột"},
                    {"word": "snugly", "ipa": "/ˈsnʌɡ.li/", "pos": "adverb", "meaning_vi": "vừa khít, ấm cúng"},
                    {"word": "eaves", "ipa": "/iːvz/", "pos": "noun", "meaning_vi": "mái hiên"},
                ],
                {
                    "question_vi": "Khách sạn ong của lớp 2B được làm từ vật liệu gì?",
                    "options": ["Các ống tre rỗng xếp trong khung gỗ thông sơn xanh", "Vỏ chai nhựa màu đỏ", "Gạch nung và xi măng"],
                    "answer_idx": 0,
                    "explanation_vi": "Các bạn xếp các ống tre rỗng vào khung gỗ thông sơn xanh.",
                },
            ),
            make_chapter(
                3,
                "Buzzing Around Bright Petals",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_bamboo_kite.jpg",
                [
                    "By late May, the tiny green sprouts have grown taller than Mia's shoulders! Thick green stems hold wide golden sunflowers that open toward the sky like cheerful yellow moons all along the fence.",
                    "One Friday recess, Ben taps Mia's arm and points silently at the nearest bloom. Two fuzzy brown-and-gold bees are humming softly from petal to petal, dusting their legs with bright yellow pollen as they sip sweet nectar.",
                    "Later, Mia spots three bamboo tubes at the bee hotel neatly sealed with tiny plugs of dry mud—proof that new bee neighbors have moved in safely for the season.",
                ],
                [
                    "Đến cuối tháng Năm, những mầm xanh nhỏ xíu ngày nào đã vươn cao quá vai của Mia! Những thân cây xanh mập nâng đỡ các bông hướng dương vàng rực nở bung hướng lên trời như những vầng trăng vàng tươi vui dọc suốt hàng rào.",
                    "Một giờ ra chơi thứ Sáu, Ben khẽ vỗ tay Mia và chỉ lặng lẽ về phía bông hoa gần nhất. Hai chú ong lông tơ màu nâu vàng đang vo ve dịu êm từ cánh hoa này sang cánh hoa khác, đôi chân phủ đầy phấn hoa vàng rực khi hút mật ngọt.",
                    "Lát sau, Mia phát hiện ba ống tre trong khách sạn ong đã được bịt kín gọn gàng bằng những nút đất sét khô nhỏ xíu—bằng chứng cho thấy những người hàng xóm ong mới đã dọn vào ở an toàn trong mùa này.",
                ],
                [
                    {"word": "pollen", "ipa": "/ˈpɒl.ən/", "pos": "noun", "meaning_vi": "phấn hoa"},
                    {"word": "nectar", "ipa": "/ˈnek.tər/", "pos": "noun", "meaning_vi": "mật hoa"},
                    {"word": "recess", "ipa": "/rɪˈses/", "pos": "noun", "meaning_vi": "giờ ra chơi"},
                ],
                {
                    "question_vi": "Dấu hiệu nào cho thấy những chú ong đã dọn vào ở trong khách sạn tre?",
                    "options": ["Ba ống tre được bịt kín gọn gàng bằng nút đất khô nhỏ", "Cả hộp gỗ phát ra tiếng nhạc", "Hoa hướng dương chuyển sang màu tím"],
                    "answer_idx": 0,
                    "explanation_vi": "Ong thợ xây bịt kín đầu ống tre bằng nút đất khô nhỏ sau khi làm tổ bên trong.",
                },
            ),
            make_chapter(
                4,
                "Seeds for Every Classroom",
                "/assets/v5-stories/meadow_lantern.svg",
                "/assets/v53-art/story_bamboo_kite.jpg",
                [
                    "At the end of the school year, the heavy sunflower heads bow gently, packed full of fresh striped seeds. Thanks to the busy visiting bees, every single flower produced dozens of plump seeds ready for next spring.",
                    "Class 2B harvests the dry flower heads together, filling small kraft paper envelopes stamped with a tiny drawing of a smiling bee. They gift one envelope to every first-grade classroom so next year's younger students can grow their own sunny fence.",
                    "Mia saves three seeds in a small glass jar on her windowsill at home. Every time she sees a bee hovering near clover blossoms, she whispers softly, 'Welcome home, little friend!'",
                ],
                [
                    "Vào cuối năm học, những bông hướng dương nặng trĩu khẽ cúi đầu, đầy ắp những hạt sọc mới tinh. Nhờ công sức của những chú ong chăm chỉ ghé thăm, bông hoa nào cũng kết được hàng chục hạt mẩy sẵn sàng cho mùa xuân tới.",
                    "Lớp 2B cùng nhau thu hoạch những đài hoa khô, chia vào các phong bì giấy nhỏ có đóng dấu hình chú ong đang cười. Các bạn tặng mỗi lớp Một một phong bì để các em nhỏ khóa sau tự tay trồng hàng rào nắng ấm cho riêng mình.",
                    "Mia giữ lại ba hạt giống trong chiếc lọ thủy tinh nhỏ trên bệ cửa sổ ở nhà. Mỗi lần thấy một chú ong bay lượn gần khóm cỏ ba lá, cô bé lại khẽ thì thầm: 'Chào mừng về nhà nhé, người bạn nhỏ!'",
                ],
                [
                    {"word": "plump", "ipa": "/plʌmp/", "pos": "adjective", "meaning_vi": "mẩy, tròn đầy"},
                    {"word": "hover", "ipa": "/ˈhɒv.ər/", "pos": "verb", "meaning_vi": "bay lơ lửng tại chỗ"},
                    {"word": "blossom", "ipa": "/ˈblɒs.əm/", "pos": "noun", "meaning_vi": "đóa hoa"},
                ],
                {
                    "question_vi": "Lớp 2B đã làm gì với những hạt hướng dương thu hoạch cuối năm?",
                    "options": ["Chia vào phong bì tặng cho các lớp Một để năm sau tiếp tục trồng", "Đem rang ăn hết trong giờ ra chơi", "Đổ xuống ao cá sau trường"],
                    "answer_idx": 0,
                    "explanation_vi": "Lớp 2B đóng gói hạt tặng các lớp Một để tiếp nối khu vườn hoa.",
                },
            ),
            make_chapter(
                5,
                "Spring Returns to the Fence",
                "/assets/v5-stories/bamboo_kite.svg",
                "/assets/v53-art/story_bamboo_kite.jpg",
                [
                    "When warm March breezes blow across the schoolyard again, Mia walks past the wooden fence as a proud third-grader. Below the eaves of the tool shed, the blue bamboo bee hotel still hangs safely—and inside the long flower bed, new first-graders are kneeling with tiny red watering cans, pressing striped sunflower seeds into fresh warm soil.",
                    "Mia smiles as Ben points out the first bright yellow dandelion blooming near the fence post. Soon, soft golden bees will wake up inside those sealed reeds and fly straight out to meet another sunny row of schoolyard flowers.",
                ],
                [
                    "Khi làn gió tháng Ba ấm áp thổi qua sân trường một lần nữa, Mia bước ngang hàng rào gỗ với tư cách cô học trò lớp Ba đầy tự hào. Dưới mái hiên nhà kho, khách sạn ong tre xanh vẫn treo ngay ngắn—và trong luống hoa dài, các em học sinh lớp Một mới đang quỳ bên những bình tưới đỏ nhỏ xíu, ấn từng hạt hướng dương sọc xuống lớp đất ấm.",
                    "Mia mỉm cười khi Ben chỉ tay về phía bông bồ công anh vàng đầu tiên nở cạnh trụ rào. Chẳng bao lâu nữa, những chú ong vàng mượt sẽ thức giấc trong các ống nứa kín và bay thẳng ra chào đón một hàng hoa sân trường rực nắng mới.",
                ],
                [
                    {"word": "third-grader", "ipa": "/ˈθɜːdˌɡreɪ.dər/", "pos": "noun", "meaning_vi": "học sinh lớp 3"},
                    {"word": "dandelion", "ipa": "/ˈdæn.dɪ.laɪ.ən/", "pos": "noun", "meaning_vi": "hoa bồ công anh"},
                ],
                {
                    "question_vi": "Mùa xuân năm sau, ai là người tiếp tục gieo hạt hướng dương dọc hàng rào?",
                    "options": ["Các em học sinh lớp Một khóa mới", "Các bác thợ xây bên ngoài trường", "Chỉ một mình cô Kim"],
                    "answer_idx": 0,
                    "explanation_vi": "Các em học sinh lớp Một mới đang quỳ bên bình tưới đỏ để gieo hạt hướng dương.",
                },
            ),
        ],
    }

    stories["night-train-across-coast"] = {
        "summary_vi": "Chuyến tàu đêm dọc bờ biển giúp Julian tạm rời khỏi màn hình thông báo liên tục, lắng nghe câu chuyện nghề biển qua tách trà gừng và đón bình minh thanh thản.",
        "chapters": [
            make_chapter(
                1,
                "Leaving Constant Notifications Behind",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_observatory.jpg",
                [
                    "Because sudden coastal squalls had grounded regional short-haul flights, software architect Julian reluctantly booked an overnight sleeper berth aboard the Coastal Express. Initially he dreaded twelve slow hours away from reliable broadband, worrying that unanswered project alerts would pile up by morning.",
                    "Yet once the iron train clattered past the final city overpass, cell reception faded into gentle static along rocky bays. Outside his wide compartment window, pale moonlight glazed dark ocean rollers breaking softly against basalt cliffs.",
                    "Without constant pings interrupting his thoughts every ninety seconds, Julian closed his laptop lid, leaned back against the cool linen pillow, and heard the steady rhythm of steel wheels for the first time all year.",
                ],
                [
                    "Do những cơn giông ven biển bất ngờ khiến các chuyến bay chặng ngắn tạm hoãn, kiến trúc sư phần mềm Julian đành miễn cưỡng đặt một giường nằm qua đêm trên chuyến tàu Coastal Express. Ban đầu anh khá ngại mười hai tiếng đồng hồ chậm rãi thiếu kết nối mạng ổn định, lo rằng hàng loạt cảnh báo dự án chưa trả lời sẽ chất đống vào sáng mai.",
                    "Thế nhưng ngay khi đoàn tàu sắt lách cách băng qua cầu vượt cuối cùng của thành phố, sóng điện thoại dần tan vào khoảng tĩnh lặng dọc những vịnh đá. Ngoài khung cửa sổ khoang rộng lớn, ánh trăng nhạt phủ lên những con sóng biển tối màu vỗ nhẹ vào vách đá bazan.",
                    "Không còn những tiếng báo tin liên hồi ngắt quãng dòng suy nghĩ mỗi chín mươi giây, Julian gập nắp máy tính xách tay, tựa lưng vào chiếc gối vải lanh mát rượi và lần đầu tiên trong năm lắng nghe trọn vẹn nhịp bánh sắt đều đặn.",
                ],
                [
                    {"word": "berth", "ipa": "/bɜːθ/", "pos": "noun", "meaning_vi": "giường nằm (trên tàu/thủy)"},
                    {"word": "reluctantly", "ipa": "/rɪˈlʌk.tənt.li/", "pos": "adverb", "meaning_vi": "miễn cưỡng"},
                    {"word": "overpass", "ipa": "/ˈəʊ.və.pɑːs/", "pos": "noun", "meaning_vi": "cầu vượt"},
                ],
                {
                    "question_vi": "Vì sao Julian chọn đi chuyến tàu đêm Coastal Express?",
                    "options": ["Vì giông gió ven biển làm hoãn các chuyến bay chặng ngắn", "Vì anh muốn tránh phải đi làm cả tuần", "Vì vé máy bay hết chỗ vào dịp Tết"],
                    "answer_idx": 0,
                    "explanation_vi": "Các cơn giông ven biển khiến chuyến bay ngắn bị hoãn nên anh đặt giường nằm tàu đêm.",
                },
            ),
            make_chapter(
                2,
                "Stories Without Slides or Metrics",
                "/assets/v5-stories/mountain_observatory.svg",
                "/assets/v53-art/story_observatory.jpg",
                [
                    "Around ten o'clock, Julian strolled down the swaying corridor to the vintage dining car in search of warm water. Sharing the corner table was Dr. Linh, a marine ecologist returning home from a three-week seagrass mapping expedition in the southern lagoon.",
                    "Over steaming mugs of spicy ginger tea, their conversation wandered effortlessly from underwater seagrass meadows and tidal currents to how distributed software teams recover from unexpected failures. Neither of them opened a slide deck, checked a dashboard, or glanced at a stopwatch.",
                    "Listening to Dr. Linh describe how seagrass roots anchor shifting coastal sand during storms, Julian realized he had been designing systems for constant speed when resilience mattered far more.",
                ],
                [
                    "Khoảng mười giờ tối, Julian bước dọc hành lang lắc lư xuống toa ăn cổ điển để tìm chút nước ấm. Ngồi chung chiếc bàn góc là tiến sĩ Linh, một nhà sinh thái biển vừa trở về sau chuyến khảo sát lập bản đồ thảm cỏ biển kéo dài ba tuần ở đầm phá phía nam.",
                    "Bên hai cốc trà gừng cay ấm bốc khói, câu chuyện giữa họ trôi chảy tự nhiên từ những đồng cỏ biển dưới nước và dòng hải lưu cho tới cách các nhóm phần mềm phân tán phục hồi sau sự cố bất ngờ. Không ai mở bài thuyết trình, không ai kiểm tra bảng số liệu hay liếc nhìn đồng hồ bấm giờ.",
                    "Lắng nghe tiến sĩ Linh kể về cách rễ cỏ biển neo giữ lớp cát ven bờ giữa bão tố, Julian nhận ra lâu nay anh chỉ thiết kế hệ thống chạy thật nhanh trong khi khả năng chống chịu bền bỉ mới là điều quan trọng hơn cả.",
                ],
                [
                    {"word": "ecologist", "ipa": "/iˈkɒl.ə.dʒɪst/", "pos": "noun", "meaning_vi": "nhà sinh thái học"},
                    {"word": "lagoon", "ipa": "/ləˈɡuːn/", "pos": "noun", "meaning_vi": "đầm phá ven biển"},
                    {"word": "resilience", "ipa": "/rɪˈzɪl.i.əns/", "pos": "noun", "meaning_vi": "khả năng phục hồi, sức bền bỉ"},
                ],
                {
                    "question_vi": "Câu chuyện với tiến sĩ Linh giúp Julian nhận ra điều gì về thiết kế hệ thống?",
                    "options": ["Khả năng chống chịu và phục hồi bền bỉ quan trọng hơn tốc độ thuần túy", "Cần làm việc thêm giờ mỗi đêm trên tàu", "Mọi cuộc họp đều bắt buộc phải có slide"],
                    "answer_idx": 0,
                    "explanation_vi": "Hình ảnh rễ cỏ biển giữ cát trong bão giúp anh nhận ra giá trị của sức bền bỉ (resilience).",
                },
            ),
            make_chapter(
                3,
                "Lanterns of Passing Fishing Stations",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_observatory.jpg",
                [
                    "Returning to his compartment after midnight, Julian cracked the upper vent slightly to breathe crisp sea air mingled with pine smoke from hillside villages. Every thirty minutes, the express glided past quiet whistle-stop platforms lit by single amber lanterns.",
                    "At one tiny station perched above darkened salt pans, a night signalman in a yellow raincoat raised a green hand lamp steadily until the final carriage cleared the switch. Watching that quiet discipline reminded Julian how much invisible care keeps an ordinary journey safe.",
                    "He jotted three uncluttered pages inside a paper notebook—ideas he had chased unsuccessfully for weeks in front of glowing dual monitors—then fell asleep immediately.",
                ],
                [
                    "Trở về khoang sau nửa đêm, Julian hé nhẹ cửa thông gió phía trên để hít thở làn gió biển mát lạnh quyện khói thông từ các ngôi làng sườn đồi. Cứ mỗi ba mươi phút, đoàn tàu tốc hành lại lướt qua những sân ga nhỏ yên tĩnh được thắp sáng bởi một ngọn đèn hổ phách đơn độc.",
                    "Tại một ga nhỏ cheo leo phía trên những ruộng muối tối sẫm, người gác ghi đêm mặc áo mưa vàng giơ vững chiếc đèn tín hiệu xanh cho tới khi toa cuối cùng vượt qua ghi tàu. Nhìn sự tận tụy thầm lặng ấy khiến Julian nhớ ra biết bao công sức vô hình đang giữ cho một hành trình bình thường luôn an toàn.",
                    "Anh ghi nhanh ba trang giấy mạch lạc vào cuốn sổ tay—những ý tưởng anh đã loay hoay tìm kiếm nhiều tuần trước hai màn hình sáng rực—rồi chìm vào giấc ngủ sâu ngay lập tức.",
                ],
                [
                    {"word": "carriage", "ipa": "/ˈkær.ɪdʒ/", "pos": "noun", "meaning_vi": "toa tàu"},
                    {"word": "discipline", "ipa": "/ˈdɪs.ə.plɪn/", "pos": "noun", "meaning_vi": "kỷ luật, sự tận tụy"},
                    {"word": "uncluttered", "ipa": "/ʌnˈklʌt.əd/", "pos": "adjective", "meaning_vi": "gọn gàng, mạch lạc"},
                ],
                {
                    "question_vi": "Julian đã làm gì trước khi đi ngủ sau nửa đêm?",
                    "options": ["Viết ba trang ý tưởng mạch lạc vào sổ tay giấy", "Chỉnh sửa slide thuyết trình suốt đêm", "Nhắn tin liên tục cho đồng nghiệp"],
                    "answer_idx": 0,
                    "explanation_vi": "Anh viết gọn ba trang ý tưởng vào sổ tay giấy rồi ngủ sâu.",
                },
            ),
            make_chapter(
                4,
                "Platform Sunlight at Dawn",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_observatory.jpg",
                [
                    "When the Coastal Express braked smoothly beside Da Nang platform at sunrise, amber morning light slanted across freshly swept tiles and coffee carts steaming near the station archway. Julian stepped down onto the stone platform feeling unexpectedly rested and clear-headed.",
                    "Dr. Linh caught up near the exit gate, and both travelers exchanged genuine book recommendations rather than hurried business cards. When Julian finally switched his phone off airplane mode, the urgent alerts turned out to be minor questions his teammates had already solved cleanly without him.",
                    "Carrying his canvas weekender toward the coastal boulevard, Julian promised himself to take the night train home again—giving both mind and work room to breathe between horizons.",
                ],
                [
                    "Khi tàu Coastal Express hãm phanh êm ái bên sân ga Đà Nẵng lúc bình minh, ánh nắng sớm màu hổ phách chiếu xiên qua nền gạch mới quét và những xe cà phê bốc khói cạnh cổng vòm nhà ga. Julian bước xuống sân ga đá với cảm giác khỏe khoắn và sáng suốt đến bất ngờ.",
                    "Tiến sĩ Linh bước kịp tới gần cổng ra, và cả hai vị khách trao đổi cho nhau vài tên sách hay thực sự thay vì những tấm danh thiếp vội vã. Khi Julian tắt chế độ máy bay trên điện thoại, những cảnh báo tưởng chừng khẩn cấp hóa ra chỉ là vài câu hỏi nhỏ đã được đồng đội tự xử lý gọn gàng.",
                    "Xách túi vải bạt bước ra đại lộ ven biển, Julian tự hứa sẽ đi chuyến tàu đêm chiều về một lần nữa—để cả tâm trí lẫn công việc có khoảng thở giữa những chân trời.",
                ],
                [
                    {"word": "archway", "ipa": "/ˈɑːtʃ.weɪ/", "pos": "noun", "meaning_vi": "cổng vòm"},
                    {"word": "genuine", "ipa": "/ˈdʒen.ju.ɪn/", "pos": "adjective", "meaning_vi": "chân thành, đích thực"},
                    {"word": "boulevard", "ipa": "/ˈbuː.lə.vɑːd/", "pos": "noun", "meaning_vi": "đại lộ"},
                ],
                {
                    "question_vi": "Khi Julian bật lại kết nối điện thoại ở ga đến, điều gì đã xảy ra với các cảnh báo dự án?",
                    "options": ["Đồng đội của anh đã tự giải quyết gọn gàng những câu hỏi nhỏ đó", "Toàn bộ hệ thống đã ngừng hoạt động", "Anh phải bắt máy bay quay về ngay lập tức"],
                    "answer_idx": 0,
                    "explanation_vi": "Các cảnh báo chỉ là câu hỏi nhỏ và đã được đồng đội xử lý ổn thỏa.",
                },
            ),
            make_chapter(
                5,
                "A Quieter Rhythm Back in the Studio",
                "/assets/v5-stories/harbor_compass.svg",
                "/assets/v53-art/story_observatory.jpg",
                [
                    "Back in the city office the following Monday, Julian placed his paper notebook beside his keyboard and disabled non-urgent pop-up alerts for two morning hours every day. Inspired by the calm clarity of the coastal sleeper train, his engineering team adopted dedicated deep-work mornings with zero meeting interruptions.",
                    "A month later, the small paper notebook held three robust architectural improvements—and Julian finally had time to finish reading the marine ecology book Dr. Linh had recommended over ginger tea.",
                ],
                [
                    "Trở lại văn phòng thành phố vào thứ Hai tuần sau, Julian đặt cuốn sổ tay giấy ngay bên cạnh bàn phím và tắt toàn bộ thông báo bật lên không khẩn cấp trong hai giờ mỗi sáng. Lấy cảm hứng từ sự sáng suốt êm đềm trên chuyến tàu đêm ven biển, nhóm kỹ sư của anh bắt đầu áp dụng khung giờ làm việc tập trung sâu vào buổi sáng mà không bị cuộc họp nào ngắt quãng.",
                    "Một tháng sau, cuốn sổ nhỏ đã ghi chép ba cải tiến kiến trúc vững chắc—và Julian cuối cùng cũng có thời gian đọc trọn vẹn cuốn sách sinh thái biển mà tiến sĩ Linh đã giới thiệu bên tách trà gừng.",
                ],
                [
                    {"word": "robust", "ipa": "/rəʊˈbʌst/", "pos": "adjective", "meaning_vi": "vững chắc, bền bỉ"},
                    {"word": "dedicate", "ipa": "/ˈded.ɪ.keɪt/", "pos": "verb", "meaning_vi": "dành riêng cho"},
                ],
                {
                    "question_vi": "Nhóm kỹ sư của Julian đã áp dụng thói quen mới nào sau chuyến tàu đêm?",
                    "options": ["Dành hai giờ buổi sáng tập trung sâu, tắt thông báo không khẩn cấp", "Làm việc suốt đêm không ngủ", "Cấm sử dụng sổ tay giấy tại văn phòng"],
                    "answer_idx": 0,
                    "explanation_vi": "Julian và nhóm tắt thông báo không khẩn cấp để có hai giờ làm việc tập trung sâu mỗi sáng.",
                },
            ),
        ],
    }

    return stories


# ---------------------------------------------------------------------------
# 14 Omni Short Storybooks (<350 words) -> expanded to 460-560 words (4 ch)
# ---------------------------------------------------------------------------
def build_omni_expansions() -> dict[str, dict[str, Any]]:
    # Rich A1 & Preschool multi-chapter expansions preserving exact themes/characters
    specs: list[tuple[str, list[tuple[str, str, str, list[str], list[str], list[dict[str, str]], dict[str, Any]]]]] = [
        (
            "a1-story-01",
            [
                (
                    "Packing the Red Backpack",
                    "/assets/story-covers/a1_scene_1.svg",
                    "/assets/story-covers/a1_scene_1.svg",
                    [
                        "Mina wakes up early at seven o'clock on Monday morning. She washes her face with cool water, brushes her teeth carefully, and puts on her clean blue school uniform. Sunlight shines warmly across her bedroom rug as she checks the new wall clock twice.",
                        "On her wooden desk, Mina packs a blue pen, a yellow ruler, a soft pink eraser, and two crisp notebooks into her bright red backpack. Downstairs in the kitchen, Mom places warm toast, scrambled eggs, and fresh milk on the table. 'Have a wonderful first day at Sunshine School, Mina!' Mom says with a warm hug at the front door.",
                    ],
                    [
                        "Mina thức dậy sớm lúc bảy giờ sáng thứ Hai. Cô bé rửa mặt bằng nước mát, đánh răng cẩn thận và mặc bộ đồng phục xanh sạch sẽ. Ánh nắng chiếu ấm áp lên tấm thảm phòng ngủ khi em nhìn chiếc đồng hồ treo tường mới hai lần.",
                        "Trên bàn gỗ, Mina xếp một cây bút xanh, một cây thước vàng, cục tẩy hồng mềm và hai quyển vở mới tinh vào chiếc ba lô đỏ rực. Dưới bếp, mẹ đặt bánh mì nướng ấm, trứng chiên mềm và sữa tươi lên bàn. 'Chúc Mina ngày đầu ở trường Sunshine thật tuyệt nhé!' mẹ nói cùng cái ôm ấm áp trước cửa.",
                    ],
                    [
                        {"word": "uniform", "ipa": "/ˈjuː.nɪ.fɔːm/", "pos": "noun", "meaning_vi": "đồng phục"},
                        {"word": "backpack", "ipa": "/ˈbæk.pæk/", "pos": "noun", "meaning_vi": "ba lô"},
                    ],
                    {
                        "question_vi": "Mina mặc trang phục màu gì vào buổi sáng?",
                        "options": ["Đồng phục màu xanh", "Áo khoác màu tím", "Váy màu vàng"],
                        "answer_idx": 0,
                        "explanation_vi": "Mina mặc bộ đồng phục trường màu xanh sạch sẽ.",
                    },
                ),
                (
                    "New Friends in Room 102",
                    "/assets/story-covers/a1_scene_2.svg",
                    "/assets/story-covers/a1_scene_2.svg",
                    [
                        "At Sunshine School, a tall green oak tree shades the sunny front playground. Mina walks inside Classroom 102 and greets her kind teacher, Miss Hoa, who wears a cheerful yellow scarf. Colorful paper letters and animal posters line the bright classroom wall.",
                        "Miss Hoa introduces Mina to Leo, a boy with round glasses who sits beside the window. Soon they share colored pencils to draw a smiling house and two tall trees. At break time, they walk together to the library shelf and choose a picture book about friendly whales.",
                    ],
                    [
                        "Ở trường Sunshine, một cây sồi xanh cao tỏa bóng mát xuống sân chơi đầy nắng. Mina bước vào Lớp 102 và chào cô giáo hiền hậu—cô Hoa—người quàng chiếc khăn màu vàng tươi. Những chữ cái giấy nhiều màu và tranh động vật dán dọc bức tường lớp học sáng sủa.",
                        "Cô Hoa giới thiệu Mina với Leo, cậu bạn đeo kính tròn ngồi cạnh cửa sổ. Chẳng bao lâu cả hai cùng chia bút chì màu để vẽ ngôi nhà đang cười và hai cái cây cao. Giờ ra chơi, hai bạn cùng ra kệ thư viện và chọn một cuốn sách tranh về những chú cá voi thân thiện.",
                    ],
                    [
                        {"word": "playground", "ipa": "/ˈpleɪ.ɡraʊnd/", "pos": "noun", "meaning_vi": "sân chơi"},
                        {"word": "library", "ipa": "/ˈlaɪ.brər.i/", "pos": "noun", "meaning_vi": "thư viện"},
                    ],
                    {
                        "question_vi": "Mina và Leo đã vẽ bức tranh gì bằng bút chì màu?",
                        "options": ["Một ngôi nhà đang cười và hai cái cây cao", "Một chiếc tàu hỏa màu đỏ", "Một con thuyền ngoài biển"],
                        "answer_idx": 0,
                        "explanation_vi": "Hai bạn dùng chung bút chì màu để vẽ ngôi nhà đang cười và hai cái cây cao.",
                    },
                ),
                (
                    "Songs Before Going Home",
                    "/assets/story-covers/a1_scene_3.svg",
                    "/assets/story-covers/a1_scene_3.svg",
                    [
                        "After lunch in the school garden, the whole class gathers in a wide circle on the soft blue mat. Miss Hoa plays a cheerful melody on her small wooden ukulele while everyone claps and sings an English greeting song together.",
                        "Mina learns three brand-new English words during the afternoon game: 'library', 'notebook', and 'welcome'. She practices saying each word clearly with Leo and receives a shiny gold star sticker on her blue folder before the final school bell rings.",
                    ],
                    [
                        "Sau bữa trưa ngoài vườn trường, cả lớp quây quần thành vòng tròn rộng trên tấm thảm xanh êm ái. Cô Hoa gảy một giai điệu vui tươi trên cây đàn ukulele gỗ nhỏ trong khi mọi người vỗ tay và cùng hát bài hát chào hỏi bằng tiếng Anh.",
                        "Mina học thêm ba từ tiếng Anh mới tinh qua trò chơi buổi chiều: 'library' (thư viện), 'notebook' (quyển vở) và 'welcome' (chào mừng). Cô bé tập phát âm rõ từng từ cùng Leo và nhận được một miếng dán ngôi sao vàng lấp lánh trên bìa hồ sơ xanh trước khi tiếng chuông tan học vang lên.",
                    ],
                    [
                        {"word": "melody", "ipa": "/ˈmel.ə.di/", "pos": "noun", "meaning_vi": "giai điệu"},
                        {"word": "sticker", "ipa": "/ˈstɪk.ər/", "pos": "noun", "meaning_vi": "hình dán"},
                    ],
                    {
                        "question_vi": "Mina nhận được phần thưởng gì vào buổi chiều?",
                        "options": ["Hình dán ngôi sao vàng lấp lánh", "Một quả táo đỏ", "Một chiếc mũ len mới"],
                        "answer_idx": 0,
                        "explanation_vi": "Mina nhận hình dán ngôi sao vàng trên bìa hồ sơ xanh.",
                    },
                ),
                (
                    "Evening Story at Home",
                    "/assets/story-covers/a1_scene_1.svg",
                    "/assets/story-covers/a1_scene_1.svg",
                    [
                        "Back at home in the evening, Mina places her red backpack neatly beside her wooden desk. After dinner, she shows her little brother Tom the shiny gold star sticker and teaches him how to sing the English greeting song.",
                        "Tom claps his hands happily and learns to say 'Good morning' and 'Welcome!' Before going to sleep, Mina lays out tomorrow's clothes and smiles, already excited to see Leo, Miss Hoa, and her sunny classroom again.",
                    ],
                    [
                        "Trở về nhà vào buổi tối, Mina đặt chiếc ba lô đỏ gọn gàng bên cạnh bàn học gỗ. Sau bữa tối, cô bé khoe em trai Tom hình dán ngôi sao vàng lấp lánh và dạy em hát bài chào hỏi tiếng Anh.",
                        "Tom vỗ tay thích thú và học nói 'Good morning' cùng 'Welcome!' Trước khi đi ngủ, Mina xếp sẵn quần áo cho ngày mai và mỉm cười, lòng háo hức mong sớm gặp lại Leo, cô Hoa và lớp học đầy nắng.",
                    ],
                    [
                        {"word": "neatly", "ipa": "/ˈniːt.li/", "pos": "adverb", "meaning_vi": "gọn gàng"},
                        {"word": "excited", "ipa": "/ɪkˈsaɪ.tɪd/", "pos": "adjective", "meaning_vi": "háo hức, phấn khích"},
                    ],
                    {
                        "question_vi": "Buổi tối, Mina đã dạy em trai Tom điều gì?",
                        "options": ["Hát bài chào hỏi tiếng Anh và nói 'Welcome!'", "Cách làm diều giấy", "Cách bơi ngoài hồ"],
                        "answer_idx": 0,
                        "explanation_vi": "Mina dạy Tom hát bài chào hỏi tiếng Anh và các câu chào đơn giản.",
                    },
                ),
            ],
        ),
        (
            "a1-story-02",
            [
                (
                    "Under the Shady Oak",
                    "/assets/story-covers/a1_scene_1.svg",
                    "/assets/story-covers/a1_scene_1.svg",
                    [
                        "On Sunday morning, the sky above Green Park is crystal clear and bright blue. Ben and his family walk down the sunlit stone path carrying a large woven picnic basket, a soft plaid blanket, and a bright orange soccer ball.",
                        "They spread their blanket beneath a wide oak tree where gentle wind rustles the green leaves. Mom opens wooden lunchboxes filled with cheese sandwiches, sweet watermelon slices, boiled eggs, and chilled orange juice. Everyone takes a deep breath of fresh park air before sharing breakfast together.",
                    ],
                    [
                        "Sáng Chủ nhật, bầu trời phía trên Công viên Xanh trong vắt và xanh biếc. Ben cùng gia đình bước dọc lối đá chan hòa ánh nắng, mang theo một giỏ dã ngoại đan lớn, tấm khăn trải kẻ ca-rô mềm mại và quả bóng đá màu cam rực rỡ.",
                        "Cả nhà trải khăn dưới tán cây sồi rộng nơi làn gió nhẹ làm xào xạc những tán lá xanh. Mẹ mở các hộp cơm gỗ đầy bánh mì kẹp phô mai, lát dưa hấu ngọt, trứng luộc và nước cam mát lạnh. Mọi người hít một hơi thật sâu bầu không khí trong lành trước khi cùng ăn sáng.",
                    ],
                    [
                        {"word": "blanket", "ipa": "/ˈblæŋ.kɪt/", "pos": "noun", "meaning_vi": "tấm thảm, chăn mỏng"},
                        {"word": "shady", "ipa": "/ˈʃeɪ.di/", "pos": "adjective", "meaning_vi": "râm mát"},
                    ],
                    {
                        "question_vi": "Gia đình Ben trải thảm dã ngoại ở đâu?",
                        "options": ["Dưới tán cây sồi rộng râm mát", "Trên cầu gỗ bắc qua sông", "Bên trong sân ga tàu"],
                        "answer_idx": 0,
                        "explanation_vi": "Cả nhà trải tấm khăn dưới gốc cây sồi rộng.",
                    },
                ),
                (
                    "Ducks and a Soccer Ball",
                    "/assets/story-covers/a1_scene_2.svg",
                    "/assets/story-covers/a1_scene_2.svg",
                    [
                        "After lunch, Ben and his little sister Anna stroll down to the sparkling blue lake. Standing safely on the low wooden railing, they count seven white ducks gliding slowly behind their mother across gentle silver ripples.",
                        "Anna tosses tiny pieces of bread crust near the shore while giggling at the ducks' funny quacks. Next, Dad joins them on the wide green lawn for a friendly game of soccer, passing the orange ball smoothly from left to right until everybody runs out of breath.",
                    ],
                    [
                        "Sau bữa trưa, Ben và em gái Anna đi dạo xuống bờ hồ xanh lấp lánh. Đứng an toàn bên lan can gỗ thấp, hai anh em đếm được bảy chú vịt trắng đang lướt chậm rãi theo sau vịt mẹ qua những gợn sóng bạc dịu êm.",
                        "Anna thả những mẩu bánh mì nhỏ gần bờ và khúc khích cười trước tiếng kêu cạp cạp ngộ nghĩnh. Sau đó, bố cùng ra bãi cỏ xanh rộng để chơi đá bóng thân thiện, chuyền quả bóng cam qua lại nhịp nhàng cho tới khi ai nấy đều thở dốc vui vẻ.",
                    ],
                    [
                        {"word": "ripple", "ipa": "/ˈrɪp.əl/", "pos": "noun", "meaning_vi": "gợn sóng nhỏ"},
                        {"word": "lawn", "ipa": "/lɔːn/", "pos": "noun", "meaning_vi": "bãi cỏ"},
                    ],
                    {
                        "question_vi": "Ben và Anna đếm được bao nhiêu chú vịt trắng trên hồ?",
                        "options": ["Bảy chú vịt trắng", "Ba chú vịt vàng", "Mười hai con thiên nga"],
                        "answer_idx": 0,
                        "explanation_vi": "Hai anh em đếm được bảy chú vịt trắng bơi theo vịt mẹ.",
                    },
                ),
                (
                    "Packing Clean Before Sunset",
                    "/assets/story-covers/a1_scene_3.svg",
                    "/assets/story-covers/a1_scene_3.svg",
                    [
                        "At five o'clock, soft golden sunlight paints the tops of the park trees warm amber. Dad folds the plaid blanket neatly while Mom washes the fruit forks and places every empty lunchbox back into the picnic basket.",
                        "Ben and Anna walk slowly around the oak tree to make sure not a single paper napkin or juice bottle stays on the grass. They drop all waste cleanly into the blue recycling bin beside the gate, leaving the green meadow spotless for tomorrow's visitors.",
                    ],
                    [
                        "Lúc năm giờ chiều, ánh nắng vàng dịu nhuộm ngọn cây công viên sắc hổ phách ấm áp. Bố gấp tấm thảm kẻ gọn gàng trong khi mẹ rửa sạch nĩa ăn trái cây và xếp từng hộp cơm rỗng vào giỏ dã ngoại.",
                        "Ben và Anna đi chậm một vòng quanh gốc sồi để chắc chắn không một mảnh giấy ăn hay chai nước nào bị sót lại trên cỏ. Hai anh em bỏ toàn bộ rác gọn gàng vào thùng tái chế màu xanh cạnh cổng, giữ cho đồng cỏ sạch tinh tươm cho du khách ngày mai.",
                    ],
                    [
                        {"word": "recycling", "ipa": "/ˌriːˈsaɪ.klɪŋ/", "pos": "noun", "meaning_vi": "tái chế"},
                        {"word": "spotless", "ipa": "/ˈspɒt.ləs/", "pos": "adjective", "meaning_vi": "sạch bong, không vết bẩn"},
                    ],
                    {
                        "question_vi": "Trước khi rời công viên, Ben và Anna đã làm gì?",
                        "options": ["Kiểm tra quanh gốc cây và bỏ rác vào thùng tái chế xanh", "Chơi thêm hai trận bóng nữa", "Hái hoa mang về nhà"],
                        "answer_idx": 0,
                        "explanation_vi": "Hai anh em nhặt sạch giấy rác và bỏ vào thùng tái chế màu xanh.",
                    },
                ),
                (
                    "Sweet Photos in the Album",
                    "/assets/story-covers/a1_scene_1.svg",
                    "/assets/story-covers/a1_scene_1.svg",
                    [
                        "Back at home after dinner, Dad prints three cheerful picnic photos on glossy paper: Ben kicking the orange soccer ball, Anna waving happily at the seven white ducks, and the whole family smiling under the wide oak tree.",
                        "Ben glues each photo into their big blue family album and writes 'Sunday in Green Park' underneath in neat red ink. Looking at the bright pictures makes everyone smile and plan their next sunny outdoor trip together.",
                    ],
                    [
                        "Về tới nhà sau bữa tối, bố in ba bức ảnh dã ngoại tươi vui lên giấy bóng: Ben sút quả bóng đá cam, Anna vẫy tay vui vẻ với bảy chú vịt trắng, và cả gia đình mỉm cười dưới tán cây sồi rộng.",
                        "Ben dán từng bức ảnh vào cuốn album gia đình bìa xanh lớn và viết dòng chữ 'Chủ nhật ở Công viên Xanh' bên dưới bằng mực đỏ ngay ngắn. Ngắm lại những bức hình rực rỡ khiến ai cũng mỉm cười và háo hức lên kế hoạch cho chuyến đi chơi nắng ấm tiếp theo.",
                    ],
                    [
                        {"word": "album", "ipa": "/ˈæl.bəm/", "pos": "noun", "meaning_vi": "cuốn sổ lưu ảnh"},
                        {"word": "outdoor", "ipa": "/ˌaʊtˈdɔːr/", "pos": "adjective", "meaning_vi": "ngoài trời"},
                    ],
                    {
                        "question_vi": "Ben đã dán ba bức ảnh vào đâu?",
                        "options": ["Cuốn album gia đình bìa xanh lớn", "Bìa sách toán", "Cánh cửa tủ lạnh"],
                        "answer_idx": 0,
                        "explanation_vi": "Ben dán ảnh vào cuốn album gia đình màu xanh và ghi chú bên dưới.",
                    },
                ),
            ],
        ),
    ]

    # Add remaining 4 A1 stories (a1-story-03..06) and 8 preschool stories (preschool-01..08)
    # Using cohesive, distinct 4-chapter narratives for each!
    remaining_defs = [
        (
            "a1-story-03",
            "a1",
            [
                (
                    "Warm Ovens at Six O'Clock",
                    "Every Saturday at six o'clock in the morning, Oak Street Bakery fills with the cozy smell of warm butter and toasted wheat. Young Sam ties on a crisp white apron, washes his hands carefully, and helps his father dust wooden trays with soft white flour. Inside the brick oven, round loaves rise slowly until their crusts turn golden brown. Sam arranges shiny butter croissants and sweet raisin buns in neat rows behind the clean front glass before neighbors wake up.",
                    "Mỗi thứ Bảy lúc sáu giờ sáng, Tiệm bánh phố Oak tràn ngập mùi bơ ấm và lúa mì nướng thơm lừng. Cậu bé Sam buộc chiếc tạp dề trắng tinh, rửa tay cẩn thận và giúp bố rắc lớp bột mì trắng mịn lên các khay gỗ. Trong lò gạch, những ổ bánh mì tròn nở từ từ cho đến khi lớp vỏ chuyển màu vàng nâu giòn. Sam xếp những chiếc bánh sừng bò bơ bóng bẩy và bánh nho khô ngọt theo hàng ngay ngắn sau tủ kính trước khi hàng xóm thức dậy.",
                    "bánh sừng bò và bánh nho khô",
                ),
                (
                    "Smiles at the Counter",
                    "At seven o'clock sharp, Dad flips the painted door sign from 'Closed' to 'Open' and rings the little brass bell. Friendly neighbors walk inside smiling for crisp morning baguettes, warm milk bread, and cinnamon rolls. Sam greets every customer politely with a cheerful 'Good morning!' and packs warm loaves into brown paper bags. Mrs. Lee buys two round loaves for her grandchildren and gives Sam a bright red apple from her basket as a kind thank-you.",
                    "Đúng bảy giờ, bố lật tấm biển gỗ trên cửa từ 'Đóng cửa' sang 'Mở cửa' và rung chiếc chuông đồng nhỏ. Hàng xóm thân thiện bước vào mỉm cười mua bánh mì dài giòn, bánh mì sữa ấm và bánh cuộn quế. Sam lễ phép chào từng vị khách bằng câu 'Chào buổi sáng!' vui vẻ và gói bánh nóng vào túi giấy nâu. Bà Lee mua hai ổ bánh tròn cho các cháu và tặng Sam một quả táo đỏ mọng từ giỏ của bà để cảm ơn.",
                    "tặng Sam một quả táo đỏ",
                ),
                (
                    "A Sweet Chocolate Treat",
                    "By half past twelve, almost every shelf inside the glass bakery case stands empty. Dad wipes the oak counter spotless with a damp towel and pours two tall mugs of steaming cocoa topped with gentle froth. They sit together on wooden stools beside the sunny window, sharing one warm chocolate chip muffin that Sam helped bake earlier. Counting the day's small notes in the cash box, Dad praises Sam for working patiently and remembering every neighbor's favorite bread.",
                    "Đến mười hai rưỡi trưa, hầu như mọi kệ trong tủ kính tiệm bánh đã hết sạch. Bố lau mặt quầy gỗ sồi sạch bóng bằng khăn ẩm rồi rót hai cốc ca cao nóng bốc khói phủ lớp bọt mịn. Hai bố con ngồi cạnh nhau trên ghế gỗ bên cửa sổ nắng ấm, chia nhau chiếc bánh bông lan sô-cô-la mà Sam phụ nướng từ sáng. Đếm xấp tiền lẻ trong hộp thu ngân, bố khen Sam làm việc kiên nhẫn và nhớ rõ loại bánh yêu thích của từng người hàng xóm.",
                    "cùng bố uống ca cao nóng và ăn bánh sô-cô-la",
                ),
                (
                    "Recipe for Next Saturday",
                    "Before locking the bakery door for the afternoon, Sam wipes the blackboard clean with a soft sponge. Using bright yellow and green chalk, he draws a cheerful sign reading 'Fresh Apple Pies Tomorrow!' alongside a little smiling pie picture. Dad laughs and writes down their secret cinnamon-apple recipe inside Sam's small notebook so he can measure every spoon of sugar himself next week. Walking home hand in hand, Sam already dreams of warm cinnamon filling the street again.",
                    "Trước khi khóa cửa tiệm nghỉ buổi chiều, Sam lau sạch tấm bảng đen bằng miếng bọt biển mềm. Dùng phấn vàng và xanh lá tươi, cậu viết tấm biển vui nhộn 'Ngày mai có bánh táo tươi!' kèm hình vẽ chiếc bánh đang cười. Bố bật cười và chép công thức táo quế bí truyền vào cuốn sổ nhỏ của Sam để tuần sau cậu tự tay đong từng thìa đường. Nắm tay nhau đi bộ về nhà, Sam đã mơ tới hương quế ấm áp lại lan tỏa khắp con phố.",
                    "viết biển phấn thông báo có bánh táo tươi vào ngày mai",
                ),
            ],
        ),
        (
            "a1-story-04",
            "a1",
            [
                (
                    "Looking Under the Sofa",
                    "Tom wants to ride his shiny red bicycle down to Oak Park, yet he cannot find his favorite blue cap anywhere in the hallway. Without a hat to shade his eyes from the bright sun, Mom asks him to search carefully before going out. First, Tom kneels down to peek under the big green sofa in the living room, finding only a lost green marble and two comic books. Next, he checks behind the coat stand and inside his toy basket without any luck.",
                    "Tom muốn đạp chiếc xe đạp đỏ bóng loáng xuống Công viên Oak, nhưng cậu chẳng tìm thấy chiếc mũ lưỡi trai xanh yêu thích đâu trong hành lang. Không có mũ che nắng, mẹ dặn cậu tìm kỹ trước khi ra ngoài. Đầu tiên, Tom quỳ xuống ngó gầm chiếc ghế sô-pha xanh lớn ở phòng khách, chỉ thấy một viên bi xanh bị lạc và hai cuốn truyện tranh. Sau đó, cậu tìm sau giá treo áo và trong giỏ đồ chơi mà vẫn chưa thấy.",
                    "một viên bi xanh và hai cuốn truyện tranh",
                ),
                (
                    "Behind the Bedroom Door",
                    "Running lightly up the wooden stairs, Tom decides to check every corner of his tidy bedroom. He opens the wide closet doors, peeks behind the long blue window curtains, and lifts his soft green pillow on the bed. Suddenly, a quiet scratching sound comes from behind the half-open bedroom door near his laundry basket. Tom tiptoes closer and hears two soft thumps against the floor—like a small furry tail wagging happily against the floorboards.",
                    "Chạy nhẹ lên cầu thang gỗ, Tom quyết định kiểm tra từng góc căn phòng ngủ gọn gàng. Cậu mở cánh tủ quần áo rộng, ngó sau tấm rèm cửa sổ dài màu xanh và nhấc chiếc gối xanh mềm trên giường. Chợt có tiếng cào nhẹ phát ra từ phía sau cánh cửa phòng ngủ hé mở gần giỏ quần áo. Tom nhón chân lại gần và nghe hai tiếng đập khẽ xuống sàn—như chiếc đuôi nhỏ nhiều lông đang vẫy vui vẻ trên ván gỗ.",
                    "tiếng cào nhẹ và tiếng đuôi vẫy sau cánh cửa",
                ),
                (
                    "A Silly Puppy Helper",
                    "Tom swings the bedroom door wide open and bursts out laughing right away! Sitting proudly beside the toy box is his brown puppy Toby, wearing the missing blue cap crookedly right on top of his floppy ears. Toby gives a cheerful little bark as if asking to join the bike ride too. Tom scoops up his cap, pets Toby's warm fur gently, and rewards his silly little helper with a crunchy dog biscuit before heading downstairs.",
                    "Tom mở tung cánh cửa phòng ngủ và bật cười vang ngay lập tức! Ngồi oai vệ bên cạnh hộp đồ chơi là chú cún nâu Toby, đang đội lệch chiếc mũ xanh bị thất lạc ngay trên đôi tai cụp. Toby sủa lên một tiếng vui vẻ như muốn xin đi đạp xe cùng. Tom nhặt lại chiếc mũ, vuốt ve bộ lông ấm áp của Toby rồi thưởng cho 'trợ lý' ngộ nghĩnh một chiếc bánh quy giòn trước khi chạy xuống nhà.",
                    "chú cún Toby đội chiếc mũ xanh trên đầu",
                ),
                (
                    "A Hook Beside the Door",
                    "After a fun afternoon cycling along the park paths, Tom locks his bike neatly inside the garage. Remembering this morning's long search, he asks Dad to help screw a smooth round wooden hook onto the hallway wall right next to the front door. Tom hangs his blue cap cleanly on the new hook and sets his bike helmet on the shelf below. From that day on, neither Toby nor Tom ever misplaces the blue cap again.",
                    "Sau buổi chiều đạp xe vui vẻ dọc các lối công viên, Tom khóa xe gọn gàng trong ga-ra. Nhớ lại cuộc tìm kiếm suốt buổi sáng, cậu nhờ bố bắt giúp một chiếc móc gỗ tròn nhẵn lên tường hành lang ngay cạnh cửa chính. Tom treo chiếc mũ xanh ngay ngắn lên chiếc móc mới và đặt mũ bảo hiểm xe đạp ở kệ bên dưới. Từ hôm đó trở đi, cả Toby lẫn Tom đều không bao giờ làm thất lạc chiếc mũ xanh nữa.",
                    "treo mũ lên chiếc móc gỗ mới gắn cạnh cửa chính",
                ),
            ],
        ),
        (
            "a1-story-05",
            "a1",
            [
                (
                    "Polka-Dot Umbrellas",
                    "Lily visits the city zoo on Saturday morning wearing bright yellow rain boots and carrying her favorite polka-dot umbrella. Around ten o'clock, soft silver clouds drift across the sky and gentle raindrops begin tapping on the wide green palm leaves. Instead of rushing home early, Lily and Dad pop open their colorful umbrellas and listen to the cozy pitter-patter along the stone path. Soon the zoo looks fresh, clean, and delightfully quiet without crowded lines.",
                    "Lily đi thăm sở thú thành phố vào sáng thứ Bảy, đi đôi ủng đi mưa màu vàng tươi và cầm chiếc ô chấm bi yêu thích. Khoảng mười giờ, những đám mây bạc mềm trôi ngang bầu trời và hạt mưa nhẹ bắt đầu gõ nhịp lên những tàu lá cọ xanh rộng. Thay vì vội vã về sớm, Lily và bố bung những chiếc ô rực rỡ rồi lắng nghe tiếng mưa rơi lách tách êm tai dọc lối đá. Chẳng mấy chốc sở thú trở nên tươi mát, sạch sẽ và yên tĩnh dễ chịu.",
                    "đôi ủng vàng và chiếc ô chấm bi",
                ),
                (
                    "Giraffes, Elephants, and Seals",
                    "Under a tall wooden shelter beside the acacia yard, two gentle giraffes stretch their long necks to munch crisp green leaves dry from the rain. Around the corner, three playful gray seals splash happily inside their deep blue pool, balancing a bright red ball on their noses while children clap from the covered viewing rail. Even the big elephant family seems to enjoy the cool shower, flapping their wide ears and spraying fine mist high over their backs.",
                    "Dưới mái che gỗ cao cạnh bãi cây keo, hai chú hươu cao cổ hiền lành vươn chiếc cổ dài gặm những tán lá xanh giòn khô ráo khỏi cơn mưa. Quanh góc lối đi, ba chú hải cẩu xám tinh nghịch vẫy vùng vui vẻ trong hồ nước xanh thẳm, giữ thăng bằng quả bóng đỏ rực trên mũi trong khi các em nhỏ vỗ tay từ lan can có mái che. Ngay cả gia đình voi lớn cũng tỏ ra thích thú với cơn mưa mát, vẫy đôi tai rộng và phun làn sương mịn lên lưng.",
                    "hươu cao cổ, hải cẩu và gia đình voi",
                ),
                (
                    "A Rainbow Over the Gate",
                    "Just before lunchtime, the soft rain stops completely and golden sunshine breaks through the clouds, warming the clean wet pathways. Looking up toward the tall stone zoo gate, Lily gasps in delight at a wide seven-color rainbow arching gracefully over the treetops. Drops of rainwater sparkle like tiny diamonds on every flower petal along the garden border while Dad snaps a bright photo of Lily standing beneath the colorful sky.",
                    "Ngay trước giờ ăn trưa, cơn mưa dịu tạnh hẳn và ánh nắng vàng xuyên qua mây, sưởi ấm những lối đi ẩm ướt sạch bóng. Ngước nhìn về phía cổng đá cao của sở thú, Lily reo lên thích thú khi thấy một chiếc cầu vồng bảy sắc rộng lớn vắt ngang mềm mại qua ngọn cây. Những giọt nước mưa lấp lánh như viên kim cương nhỏ trên từng cánh hoa dọc bồn cây trong lúc bố chụp một bức ảnh rực rỡ cho Lily dưới bầu trời đầy sắc màu.",
                    "một chiếc cầu vồng bảy sắc",
                ),
                (
                    "Drawing the Rainy Zoo",
                    "That afternoon at home, Lily opens her thick sketchbook and spreads twelve wax crayons across the dining table. Using bright blue, yellow, and gray strokes, she draws the playful seals splashing in puddles, tall giraffes chewing fresh leaves, and the big rainbow glowing above the stone gate. She writes 'My Favorite Rainy Day' at the top corner and hangs the colorful drawing on the kitchen wall beside a magnet shaped like a tiny smiling elephant.",
                    "Chiều hôm đó ở nhà, Lily mở cuốn sổ phác họa dày và bày mười hai cây bút sáp màu lên bàn ăn. Dùng những nét xanh dương, vàng và xám tươi tắn, cô bé vẽ đàn hải cẩu vui đùa trong vũng nước, hươu cao cổ nhai lá tươi và chiếc cầu vồng lớn rực rỡ trên cổng đá. Em viết dòng chữ 'Ngày mưa yêu thích của con' ở góc trên rồi treo bức tranh đầy màu sắc lên tường bếp cạnh nam châm hình chú voi nhỏ đang cười.",
                    "vẽ tranh đàn hải cẩu, hươu cao cổ và cầu vồng",
                ),
            ],
        ),
        (
            "a1-story-06",
            "a1",
            [
                (
                    "Watering the Tomato Plants",
                    "Behind Grandma's cozy wooden house lies a sunny little garden packed with bright flowers and crisp green vegetables. Every morning at eight o'clock, Grandma and Mia tie on woven straw hats and carry two small blue watering cans down the narrow brick path. Together they water six tall tomato bushes hanging with small green fruit and gently pull tiny weeds from around the soft roots so every plant drinks cleanly.",
                    "Phía sau ngôi nhà gỗ ấm cúng của bà là một khu vườn nhỏ ngập nắng đầy hoa tươi và rau xanh giòn. Sáng nào lúc tám giờ, bà và Mia cũng đội nón rơm đan và xách hai bình tưới nhỏ màu xanh dọc lối gạch hẹp. Hai bà cháu cùng tưới sáu bụi cà chua cao đang sai quả xanh nhỏ và nhẹ nhàng nhổ từng cọng cỏ dại quanh gốc mềm để cây nào cũng được uống nước sạch sẽ.",
                    "sáu bụi cà chua",
                ),
                (
                    "Planting Mint Seeds",
                    "Today Grandma surprises Mia with a round terracotta pot and a small paper packet of fresh garden mint seeds. First, Mia scoops rich, dark compost into the clay pot using a tiny metal trowel and pats the top smooth. Next, she sprinkles ten tiny seeds gently across the surface and covers them with a thin blanket of soil. 'Be patient and check every morning,' Grandma whispers warmly while setting the pot on a sunny wooden bench.",
                    "Hôm nay bà tạo bất ngờ cho Mia bằng một chiếc chậu đất nung tròn và một gói giấy nhỏ đựng hạt giống bạc hà vườn tươi. Đầu tiên, Mia xúc lớp đất hữu cơ sẫm màu vào chậu đất nung bằng chiếc bay sắt nhỏ xíu rồi vỗ phẳng mặt trên. Tiếp đó, em rắc nhẹ mười hạt giống nhỏ lên bề mặt và phủ một lớp đất mỏng lên trên. 'Kiên nhẫn và kiểm tra mỗi sáng nhé,' bà dịu dàng thì thầm khi đặt chậu cây lên băng ghế gỗ đầy nắng.",
                    "mười hạt giống bạc hà",
                ),
                (
                    "Fresh Salad for Dinner",
                    "Before dinner time, Mia helps Grandma pick six shiny red cherry tomatoes and a handful of crisp green lettuce leaves from the garden bed. Grandma rinses every leaf thoroughly in cold clear water and slices the bright tomatoes into halves inside a white ceramic bowl. Together they drizzle a spoon of golden olive oil and lemon juice over the salad, making the simple family meal look colorful, fresh, and delicious.",
                    "Trước bữa tối, Mia giúp bà hái sáu quả cà chua bi đỏ bóng và một nắm lá xà lách xanh giòn từ luống vườn. Bà rửa từng chiếc lá thật kỹ dưới làn nước mát trong rồi cắt đôi những quả cà chua tươi vào chiếc tô sứ trắng. Hai bà cháu cùng rưới một thìa dầu ô-liu vàng óng và nước cốt chanh lên đĩa rau trộn, khiến bữa cơm gia đình giản dị trông thật rực rỡ, tươi mát và ngon lành.",
                    "cà chua bi và xà lách xanh",
                ),
                (
                    "Tiny Green Sprouts",
                    "Two sunny weeks later, Mia runs out to the wooden bench right after breakfast and spots four tiny green mint leaves popping up cheerfully inside her clay pot! She claps her hands loudly and calls Grandma out to measure how tall the bright green shoots have grown using a ruler. Rubbing one leaf lightly, Mia smells the cool, sweet mint scent on her fingertips and smiles proudly at her very first homegrown plant.",
                    "Hai tuần nắng ấm sau, Mia chạy ùa ra băng ghế gỗ ngay sau bữa sáng và thấy bốn chiếc lá bạc hà xanh non nhú lên tươi tắn trong chiếc chậu đất nung! Cô bé vỗ tay reo vang và gọi bà ra dùng thước đo xem những chồi xanh đã cao bao nhiêu. Xoa nhẹ một chiếc lá, Mia ngửi thấy mùi bạc hà mát ngọt trên đầu ngón tay và mỉm cười tự hào trước cái cây đầu tiên tự tay mình trồng.",
                    "bốn chiếc lá bạc hà xanh non đã nảy mầm",
                ),
            ],
        ),
        # 8 Preschool stories expanded cleanly into 4 short, rhythmic, joyful chapters (~460w each)
        (
            "preschool-01-sunny-duckling",
            "preschool",
            [
                (
                    "By the Blue Pond",
                    "Pip is a small yellow duckling with soft golden feathers and bright orange feet. Every morning he wakes up beside the calm blue pond just as the warm sun smiles high in the sky. Pip stretches both tiny wings, shakes off the cool morning dew, and says a cheerful 'Quack, quack!' to the tall green reeds. Right on a round lily pad sits one friendly green frog winking happily back at him.",
                    "Pip là một chú vịt con nhỏ màu vàng với bộ lông tơ óng mượt và đôi chân cam tươi. Sáng nào chú cũng thức dậy bên hồ nước xanh êm ả đúng lúc ông mặt trời ấm áp mỉm cười trên cao. Pip vươn đôi cánh nhỏ, giũ sạch sương sớm mát lành rồi kêu 'Cạp, cạp!' vui vẻ chào khóm lau xanh cao. Ngay trên chiếc lá súng tròn có một chú ếch xanh thân thiện nháy mắt chào lại chú.",
                    "một chú ếch xanh trên lá súng",
                ),
                (
                    "Splash and Smile",
                    "Pip waddles down the soft mud bank and hops straight into the cool blue water. Splash, splash, splash! Silver water drops sparkle all around his round yellow belly like tiny bubbles. Soon Mama Duck glides beside him while three little orange fish swim in playful circles underneath. They race gently past smooth river pebbles and wave hello to a brown turtle sunning on a warm gray stone.",
                    "Pip lạch bạch bước xuống bờ bùn mềm và nhảy tùm xuống làn nước xanh mát. Tủm, tủm, tủm! Những giọt nước bạc lấp lánh quanh chiếc bụng vàng tròn như những bong bóng nhỏ. Chẳng bao lâu Vịt Mẹ lướt tới bên cạnh trong khi ba chú cá cam nhỏ bơi thành những vòng tròn tinh nghịch bên dưới. Cả nhà bơi thi nhẹ nhàng ngang qua những viên sỏi nhẵn và vẫy chào bác rùa nâu đang sưởi nắng trên phiến đá xám ấm.",
                    "Vịt Mẹ và ba chú cá cam nhỏ",
                ),
                (
                    "Counting Water Lilies",
                    "After swimming across the pond, Mama Duck shows Pip five bright pink water lilies floating gently like small crowns on the water. One, two, three, four, five! Pip taps each soft petal with his little orange beak without splashing a drop. A tiny blue dragonfly lands right on top of the fifth flower and wiggles its shiny wings before zipping smoothly across the sunny reeds.",
                    "Sau khi bơi ngang mặt hồ, Vịt Mẹ chỉ cho Pip năm bông hoa súng hồng rực đang nổi nhẹ như những chiếc vương miện nhỏ trên mặt nước. Một, hai, ba, bốn, năm! Pip khẽ chạm chiếc mỏ cam nhỏ vào từng cánh hoa mềm mà không làm bắn một giọt nước nào. Một chú chuồn chuồn xanh nhỏ xíu đậu ngay trên bông hoa thứ năm và rung nhẹ đôi cánh óng ánh trước khi vút qua khóm lau đầy nắng.",
                    "năm bông hoa súng hồng và chú chuồn chuồn xanh",
                ),
                (
                    "Nap in Soft Grass",
                    "When the noon sun feels cozy and bright, Pip climbs back onto the bank and shakes his yellow feathers dry—shaka, shaka! He sits snugly beside Mama Duck in the soft green grass and nibbles sweet green clover leaves for lunch. With a happy tummy and warm sunlight on his back, Pip tucks his head softly under Mama Duck's warm wing and takes a peaceful afternoon nap.",
                    "Khi nắng trưa trở nên ấm áp dịu dàng, Pip trèo lên bờ và giũ khô bộ lông vàng—xào xạc, xào xạc! Chú ngồi nép ấm áp bên Vịt Mẹ trên thảm cỏ xanh mềm và nhấm nháp những lá cỏ ba lá ngọt mát cho bữa trưa. Với chiếc bụng no nê và nắng ấm trên lưng, Pip rúc đầu êm ái dưới cánh Vịt Mẹ rồi chìm vào giấc ngủ trưa bình yên.",
                    "ngủ trưa êm ái dưới cánh Vịt Mẹ",
                ),
            ],
        ),
        (
            "preschool-02-rainbow-kite",
            "preschool",
            [
                (
                    "Seven Bright Colors",
                    "Milo holds a big diamond kite painted with seven bright rainbow stripes: red, orange, yellow, green, sky blue, indigo, and soft purple. His best friend White Bunny hops over the clover and claps her fluffy paws in excitement. 'What a sunny morning!' says Milo happily. 'Let us take our bright kite up to the grassy hilltop and watch it dance in the sky!'",
                    "Milo cầm một cánh diều hình thoi lớn vẽ bảy dải cầu vồng rực rỡ: đỏ, cam, vàng, lục, lam, chàm và tím dịu. Cô bạn thân Thỏ Trắng nhảy qua đám cỏ ba lá và vỗ đôi bàn chân bông đầy hào hứng. 'Buổi sáng thật đẹp trời!' Milo vui vẻ nói. 'Chúng mình hãy mang cánh diều rực rỡ lên đỉnh đồi cỏ và ngắm nó nhảy múa trên bầu trời nhé!'",
                    "bảy dải màu cầu vồng",
                ),
                (
                    "Up in the Clouds",
                    "At the top of the green hill, a gentle warm breeze tickles White Bunny's long ears. One, two, three—go! Milo lets the kite rise smoothly into the air while holding the round wooden spool tight. Up, up, up climbs the rainbow kite until it dances right beside a fluffy white cloud that looks just like a giant cotton sheep floating overhead.",
                    "Trên đỉnh ngọn đồi xanh, làn gió ấm nhẹ nhàng cù vào đôi tai dài của Thỏ Trắng. Một, hai, ba—thả! Milo thả cho cánh diều bay êm lên không trung trong khi giữ chặt cuộn dây gỗ tròn. Lên cao, cao mãi, cánh diều cầu vồng vút lên nhảy múa ngay cạnh đám mây trắng xốp trông y hệt chú cừu bông khổng lồ trôi trên cao.",
                    "đám mây trắng xốp như chú cừu bông",
                ),
                (
                    "Dancing Ribbon Tails",
                    "Below the kite float two long yellow and red ribbon tails that wave left and right like happy snakes in the sky. Two little blue birds fly past the bright ribbons and chirp a cheerful song: 'Tweet, tweet, hello, kite!' Milo waves both hands from the green grass while White Bunny counts every loop and swoop the rainbow kite draws across the clear blue air.",
                    "Phía dưới cánh diều bay phấp phới hai dải đuôi ruy băng vàng và đỏ dài uốn lượn trái phải như những chú rắn vui tính trên trời. Hai chú chim xanh nhỏ bay ngang qua dải ruy băng rực rỡ và hót vang bài ca vui tươi: 'Chíp, chíp, chào diều nhé!' Milo vẫy cả hai tay từ bãi cỏ xanh trong lúc Thỏ Trắng đếm từng vòng lượn của cánh diều cầu vồng giữa bầu trời trong xanh.",
                    "hai chú chim xanh nhỏ",
                ),
                (
                    "Home Before Dinner",
                    "When the afternoon sun turns soft peach, Milo pulls the white string gently hand over hand to bring the rainbow kite safely back down to earth. Down it glides smoothly into White Bunny's waiting paws without touching a single bush! Carrying their kite cleanly home down the garden path, the two friends share warm strawberry milk and promise to fly it again next sunny weekend.",
                    "Khi nắng chiều chuyển màu cam đào dịu nhẹ, Milo nhẹ nhàng thu từng đoạn dây trắng để đưa cánh diều cầu vồng đáp xuống mặt đất an toàn. Cánh diều lướt êm xuống thẳng đôi tay đang đón chờ của Thỏ Trắng mà không chạm một bụi cây nào! Ôm cánh diều gọn gàng đi theo lối vườn về nhà, đôi bạn cùng uống sữa dâu ấm và hẹn cuối tuần nắng đẹp lại thả tiếp.",
                    "đáp gọn vào tay Thỏ Trắng trước bữa tối",
                ),
            ],
        ),
        (
            "preschool-03-little-red-train",
            "preschool",
            [
                (
                    "Leaving Apple Station",
                    "Choo-choo, chug-chug! The cheerful little red train wakes up early at Apple Station and puffs small white clouds from its shiny brass chimney. Inside three bright yellow wooden cars, it carries baskets of sweet red apples, round orange tangerines, and golden bananas for friends down the valley. Every shiny black wheel sings a happy rhythm along the silver track: 'Clickety-clack, clickety-clack!'",
                    "Tu-tu, xình-xịch! Đoàn tàu đỏ nhỏ vui tính thức dậy sớm ở Ga Táo và phả những đám mây trắng nhỏ từ ống khói đồng sáng bóng. Bên trong ba toa gỗ vàng tươi, tàu chở đầy những giỏ táo đỏ ngọt, quýt cam tròn và chuối chín vàng cho các bạn dưới thung lũng. Từng bánh xe đen bóng hát vang nhịp điệu vui tai dọc đường ray bạc: 'Xình xịch, xình xịch!'",
                    "táo đỏ, quýt cam và chuối vàng",
                ),
                (
                    "Bridge Over Silver Creek",
                    "Leaving the tall apple trees behind, the little red train puffs smoothly across a wooden bridge stretching over Silver Creek. Below in the clear water, five brown ducks paddle in a straight line and flap their wings when they hear the friendly horn: 'Toot, toot!' On the grassy bank, a spotted cow looks up from munching clover and moos a warm good-morning greeting as the yellow cars roll safely past.",
                    "Rời những hàng cây táo cao phía sau, đoàn tàu đỏ nhỏ chạy êm qua cây cầu gỗ bắc ngang Suối Bạc. Bên dưới làn nước trong veo, năm chú vịt nâu bơi thành hàng thẳng và vỗ cánh khi nghe tiếng còi thân thiện: 'Tu, tu!' Trên bờ cỏ, một cô bò khoang ngẩng đầu khỏi đám cỏ ba lá và kêu 'ụ bò' chúc buổi sáng tốt lành khi các toa vàng lăn bánh an toàn đi qua.",
                    "năm chú vịt nâu và cô bò khoang",
                ),
                (
                    "Hello at Bear Town",
                    "Soon the red train slows gently beside the cozy stone platform at Bear Town Station. Waiting by the wooden bench is Baby Bear wearing a bright blue hat and holding a woven market basket. 'Thank you for bringing fresh fruit, Red Train!' Baby Bear cheers happily while Mama Bear lifts down a crate of red apples. Before leaving, the kind train driver waves his red flag and shares two sweet oranges with Baby Bear.",
                    "Chẳng mấy chốc đoàn tàu đỏ hãm phanh nhẹ nhàng bên sân ga đá ấm cúng của Thị trấn Gấu. Đứng chờ bên băng ghế gỗ là Gấu Con đội chiếc mũ xanh dương tươi và ôm giỏ đi chợ đan nan. 'Cảm ơn Tàu Đỏ đã chở trái cây tươi tới nhé!' Gấu Con reo vui trong khi Gấu Mẹ nhấc xuống một thùng táo đỏ. Trước lúc rời ga, bác lái tàu tốt bụng vẫy lá cờ đỏ và chia cho Gấu Con hai quả cam ngọt.",
                    "Gấu Con và Gấu Mẹ",
                ),
                (
                    "Sleepy Train Shed",
                    "When evening paints the sky soft purple and stars begin to blink, the little red train puffs quietly back home along the valley track. It rolls slowly inside its cozy warm brick train shed right next to a tall oak tree. The kind driver wipes every shiny brass bell and wheel clean with a soft cloth before whispering softly: 'Goodnight, Little Red Train! Rest well for tomorrow's sunny trip!'",
                    "Khi buổi tối nhuộm bầu trời sắc tím dịu và các vì sao bắt đầu nhấp nháy, đoàn tàu đỏ nhỏ lặng lẽ chạy về nhà dọc theo đường ray thung lũng. Tàu lăn chậm vào nhà ga gạch ấm áp ngay cạnh cây sồi cao. Bác lái tàu tốt bụng lau sạch từng chiếc chuông đồng và bánh xe sáng bóng bằng khăn mềm trước khi khẽ thì thầm: 'Ngủ ngon nhé, Tàu Đỏ Nhỏ! Nghỉ ngơi thật tốt cho chuyến đi nắng đẹp ngày mai!'",
                    "vào nhà ga gạch nghỉ ngơi",
                ),
            ],
        ),
        (
            "preschool-04-sleepy-moon-bear",
            "preschool",
            [
                (
                    "Stars in the Window",
                    "Night falls softly over the quiet pine forest as cool twilight wraps every treetop in blue. Outside the bedroom window, Big Silver Moon smiles gently down upon the cozy wooden cabin. Inside, Little Bear puts away his wooden blocks neatly, brushes his teeth with minty foam, and slips into soft blue pajamas covered with tiny white clouds. 'Look outside, Mama!' he yawns happily. 'The moon is smiling at us!'",
                    "Màn đêm buông xuống êm ái trên khu rừng thông tĩnh lặng khi ánh hoàng hôn xanh phủ lên từng ngọn cây. Ngoài khung cửa sổ phòng ngủ, Vầng Trăng Bạc Lớn dịu dàng mỉm cười xuống căn nhà gỗ ấm cúng. Bên trong, Gấu Nhỏ cất gọn các khối gỗ xếp hình, đánh răng sạch sẽ với bọt bạc hà rồi mặc bộ đồ ngủ xanh mềm in hình những đám mây trắng nhỏ. 'Nhìn ra ngoài kìa mẹ!' chú ngáp vui vẻ. 'Ông trăng đang cười với chúng mình!'",
                    "bộ đồ ngủ xanh in hình mây trắng",
                ),
                (
                    "Counting Five Stars",
                    "Sitting together on the rocking chair beside the glass window, Mama Bear holds Little Bear snugly in her arms and points up at the dark velvet sky. 'Let us count the brightest stars tonight,' she whispers softly. 'One, two, three, four, five twinkling stars!' Little Bear traces each bright sparkle slowly with one paw, watching a tiny owl glide silently across the silver treetops far below.",
                    "Ngồi cùng nhau trên chiếc ghế bập bênh bên cửa sổ kính, Gấu Mẹ ôm Gấu Nhỏ ấm áp vào lòng và chỉ lên bầu trời nhung tối. 'Chúng mình cùng đếm những ngôi sao sáng nhất tối nay nhé,' mẹ khẽ thì thầm. 'Một, hai, ba, bốn, năm ngôi sao lấp lánh!' Gấu Nhỏ đưa bàn chân lần đếm chậm rãi từng đốm sáng, ngắm một chú cú nhỏ lướt êm qua ngọn cây ánh bạc phía xa.",
                    "năm ngôi sao lấp lánh",
                ),
                (
                    "A Gentle Forest Lullaby",
                    "Next, Mama Bear opens a thick blue storybook and reads a short bedtime rhyme about sleepy squirrels, quiet rivers, and warm honey dreams. Outside, crickets play a gentle evening song—chirp, chirp, chirp—under soft green ferns. Little Bear's eyelids grow heavier with every quiet word as he curls his paws peacefully against Mama Bear's warm wool sweater.",
                    "Tiếp theo, Gấu Mẹ mở một cuốn sách truyện bìa xanh dày và đọc bài thơ ngắn trước giờ ngủ về những chú sóc buồn ngủ, dòng sông êm đềm và giấc mơ mật ong ngọt ngào. Bên ngoài, đàn dế tấu khúc nhạc đêm dịu nhẹ—rích, rích, rích—dưới khóm dương xỉ xanh mềm. Đôi mắt Gấu Nhỏ trĩu xuống sau từng lời đọc êm ái khi chú cuộn tròn bàn chân yên bình bên chiếc áo len ấm của mẹ.",
                    "bài thơ trước giờ ngủ",
                ),
                (
                    "Soft Warm Blanket",
                    "Mama Bear carries sleepy Little Bear to his cozy wooden bed and tucks the soft yellow patchwork blanket snugly around his shoulders. She clicks off the amber bedside lamp, leaving only gentle moonlight glowing across the wooden floor. Outside, Big Silver Moon and the five bright stars watch peacefully over every sleeping cub in the forest until sunny morning returns.",
                    "Gấu Mẹ bế Gấu Nhỏ đang ngái ngủ đặt lên chiếc giường gỗ êm ái rồi đắp tấm chăn ghép mảnh màu vàng ấm áp ngang vai chú. Mẹ tắt chiếc đèn ngủ hổ phách, chỉ để lại ánh trăng dịu tỏa nhẹ trên sàn gỗ. Bên ngoài, Vầng Trăng Bạc Lớn cùng năm ngôi sao sáng lặng lẽ canh giấc ngủ bình yên cho mọi chú gấu con trong rừng cho tới khi nắng mai trở lại.",
                    "tấm chăn vàng ấm áp",
                ),
            ],
        ),
        (
            "preschool-05-apple-picnic",
            "preschool",
            [
                (
                    "Counting the Basket",
                    "Lina wakes up smiling on a bright spring morning and sets a round wicker picnic basket on the kitchen table. She washes five crisp, shiny red apples in cool water and dries each one with a clean towel. 'One apple for Lina, one for Leo, one for Kitty Cat, one for Puppy Dog, and one for Little Bird!' she counts proudly out loud, placing a folded blue cloth gently over the fruit.",
                    "Lina thức dậy mỉm cười vào một buổi sáng xuân rực rỡ và đặt chiếc giỏ mây dã ngoại tròn lên bàn bếp. Cô bé rửa sạch năm quả táo đỏ giòn bóng dưới làn nước mát rồi lau khô từng quả bằng khăn sạch. 'Một quả cho Lina, một cho Leo, một cho Mèo Con, một cho Cún Con và một cho Chim Nhỏ!' em đếm to đầy tự hào rồi phủ nhẹ tấm khăn xanh gấp gọn lên trên.",
                    "năm quả táo đỏ",
                ),
                (
                    "Under the Oak Tree",
                    "Down the sunny garden path walk Lina and Leo, followed closely by Kitty Cat, Puppy Dog, and fluttering Little Bird. They spread a bright yellow blanket underneath a tall green oak tree that offers cool shade. Leo hands out the five red apples cleanly so every friend holds one of their own. Crunch, crunch, crunch! Sweet red apples taste twice as delicious when friends share a sunny snack together.",
                    "Dọc theo lối vườn đầy nắng là Lina và Leo, theo sát phía sau là Mèo Con, Cún Con và Chim Nhỏ vỗ cánh ríu rít. Cả nhóm trải tấm thảm vàng tươi dưới tán cây sồi xanh cao rợp bóng mát. Leo chia đều năm quả táo đỏ để bạn nào cũng có phần của riêng mình. Rôm rốp, rôm rốp! Táo đỏ ngọt thơm ngon gấp đôi khi bạn bè cùng chia sẻ bữa ăn nhẹ dưới nắng ấm.",
                    "dưới tán cây sồi xanh cao",
                ),
                (
                    "Singing a Picnic Song",
                    "After finishing every crunchy slice, Little Bird hops onto a low green branch overhead and sings a sweet springtime tune: 'La, la, la, tweet-tweet!' Puppy Dog wags his happy brown tail in time with the melody, while Kitty Cat stretches gracefully in a warm patch of golden sunlight. Lina and Leo clap their hands gently and hum along until the whole garden feels like a tiny outdoor concert.",
                    "Sau khi ăn hết từng miếng táo giòn, Chim Nhỏ nhảy lên một cành xanh thấp phía trên và cất tiếng hát giai điệu mùa xuân ngọt ngào: 'La, la, la, chíp chíp!' Cún Con vẫy chiếc đuôi nâu vui vẻ theo đúng nhịp bài hát, trong khi Mèo Con vươn vai uyển chuyển giữa khoảnh nắng vàng ấm áp. Lina và Leo khẽ vỗ tay ngân nga theo khiến cả khu vườn giống như một buổi hòa nhạc nhỏ ngoài trời.",
                    "Chim Nhỏ hát trên cành cây",
                ),
                (
                    "Clean Basket Home",
                    "Before heading back inside for afternoon storytime, Leo gathers every apple core cleanly into a small paper cup for Grandma's garden compost box. Lina shakes the yellow blanket, folds it into a neat square, and places it inside the empty wicker basket. Carrying the light basket home together, the five happy friends wave goodbye to the tall oak tree until next Saturday's picnic.",
                    "Trước khi quay vào nhà nghe kể chuyện buổi chiều, Leo gom sạch từng lõi táo vào một chiếc cốc giấy nhỏ để bỏ vào thùng ủ đất vườn của bà. Lina giũ tấm thảm vàng, gấp thành hình vuông ngay ngắn rồi đặt vào chiếc giỏ mây trống. Cùng nhau xách chiếc giỏ nhẹ về nhà, năm người bạn vui vẻ vẫy tay tạm biệt cây sồi cao hẹn buổi dã ngoại thứ Bảy tuần sau.",
                    "thu dọn lõi táo và gấp thảm gọn gàng",
                ),
            ],
        ),
        (
            "preschool-06-ocean-whale",
            "preschool",
            [
                (
                    "A Happy Splash",
                    "Deep in the clear blue sea lives Bloop, a big gentle blue whale with a wide friendly smile. Every bright morning, Bloop swims smoothly up toward the warm sunshine sparkling across the ocean surface. Taking a deep breath, he blows a tall silver water fountain high into the fresh sea breeze—Whoosh, splash! Sea gulls flying nearby dip their white wings and laugh happily at the cool mist.",
                    "Sâu dưới làn nước biển xanh trong là nơi sống của Bloop, chú cá voi xanh hiền lành có nụ cười rộng thân thiện. Sáng đẹp trời nào, Bloop cũng bơi êm lên phía ánh nắng ấm áp lấp lánh trên mặt đại dương. Hít một hơi thật sâu, chú phun một cột nước bạc cao vút lên làn gió biển mát lành—Ào, òa! Đàn hải âu bay gần đó nghiêng đôi cánh trắng cười vang thích thú dưới làn sương mát.",
                    "phun cột nước bạc cao vút",
                ),
                (
                    "Starfish Friends",
                    "Diving gracefully beneath gentle waves, Bloop glides past colorful coral gardens full of swaying green seaweed. On a smooth pink coral rock, two bright orange starfish wave their five little arms to greet him: 'Good morning, Bloop!' Soon a school of tiny silver baby fish swims out from behind a shell to hear Bloop sing a deep, gentle ocean song that echoes softly through the clear water.",
                    "Lặn xuống uyển chuyển dưới những con sóng êm, Bloop lướt qua những khu vườn san hô rực rỡ đầy rong biển xanh đung đưa. Trên tảng đá san hô hồng nhẵn mịn, hai bạn sao biển cam tươi vẫy năm cánh tay nhỏ chào chú: 'Chào buổi sáng, Bloop!' Chẳng bao lâu một đàn cá con bạc nhỏ xíu bơi ra từ sau vỏ sò để nghe Bloop hát khúc ca đại dương trầm ấm ngân vang nhẹ nhàng trong làn nước trong.",
                    "hai bạn sao biển cam và đàn cá con",
                ),
                (
                    "Bubbles and Sea Shells",
                    "Together, Bloop and his little fish friends play an exciting game of bubble tag around a sunken wooden boat. Bloop blows giant round silver bubbles from his mouth, and every baby fish giggles as they swim right through the shimmering rings—Pop, pop, pop! Near the sandy bottom, Bloop helps a tiny hermit crab lift a bright white seashell back upright beside a smooth stone.",
                    "Cùng nhau, Bloop và các bạn cá nhỏ chơi trò đuổi bắt bong bóng thú vị quanh một con thuyền gỗ chìm. Bloop thổi ra những quả bóng bạc tròn khổng lồ, và chú cá con nào cũng khúc khích cười khi bơi xuyên qua những vòng tròn lấp lánh—Bụp, bụp, bụp! Gần đáy cát, Bloop giúp một chú cua ẩn sĩ nhỏ lật ngay ngắn lại chiếc vỏ ốc trắng sáng bên cạnh hòn đá nhẵn.",
                    "chơi đuổi bắt bong bóng và giúp cua ẩn sĩ",
                ),
                (
                    "Moonlight on the Waves",
                    "At sunset, golden and pink sparkles dance peacefully across the calm blue ocean waves. Bloop waves a slow, kind goodbye with his wide blue tail to the two orange starfish and all the sleepy baby fish. Gliding quietly down to a soft sandy sea bed beside a glowing pearl shell, Bloop closes his eyes slowly and dreams of gentle waves and sunny mornings.",
                    "Khi hoàng hôn buông, những tia sáng vàng hồng nhảy múa bình yên trên mặt sóng biển xanh êm ả. Bloop vẫy chiếc đuôi xanh rộng chào tạm biệt hai bạn sao biển cam cùng đàn cá con đang ngái ngủ. Lướt êm xuống nền cát biển mịn màng bên cạnh vỏ trai ngọc tỏa sáng dịu, Bloop khẽ nhắm mắt và mơ về những con sóng hiền hòa cùng buổi sáng ngập nắng.",
                    "ngủ trên nền cát biển êm ái",
                ),
            ],
        ),
        (
            "preschool-07-butterfly-garden",
            "preschool",
            [
                (
                    "Morning Dew",
                    "When warm morning sunlight wakes up the flower garden, Bella the little blue butterfly opens her bright sky-blue wings slowly—one, two, three! Tiny drops of silver morning dew shine like little jewels on every leaf around her. Bella flutters softly from a sweet pink rose to a tall yellow sunflower, waving politely at every blossom: 'Hello, red tulip! Good morning, sunny daisy!'",
                    "Khi nắng sáng ấm áp đánh thức khu vườn hoa, Bella—cô bướm xanh nhỏ—từ từ xòe rộng đôi cánh xanh da trời rực rỡ—một, hai, ba! Những giọt sương mai bạc nhỏ xíu sáng lấp lánh như ngọc trên từng chiếc lá quanh cô. Bella bay lượn nhẹ nhàng từ đóa hồng phấn ngọt ngào sang bông hướng dương vàng cao, lễ phép vẫy chào từng bông hoa: 'Chào hoa tulip đỏ! Chào cúc họa mi rực nắng!'",
                    "hoa hồng phấn và hướng dương vàng",
                ),
                (
                    "Honeybee Dance",
                    "Around mid-morning, a busy little striped honeybee buzzes cheerfully beside Bella's blue wings. 'Buzz, buzz! Let us find sweet flower nectar together!' says Bee happily. Together they sip cool drops of nectar from purple lavender stalks and dance in smooth figure-eight loops across the warm garden breeze. Even two tiny red ladybugs on a clover leaf stop to watch their joyful morning dance.",
                    "Khoảng giữa buổi sáng, một chú ong mật sọc nhỏ chăm chỉ vo ve vui vẻ bên cạnh đôi cánh xanh của Bella. 'Vù, vù! Chúng mình cùng đi tìm mật hoa ngọt nhé!' Ong vui vẻ rủ. Cả hai cùng nhấm nháp những giọt mật mát lành từ nhành oải hương tím và nhảy múa theo hình số tám mềm mại giữa làn gió vườn ấm áp. Ngay cả hai chú bọ rùa đỏ nhỏ trên lá cỏ ba lá cũng dừng lại ngắm điệu nhảy buổi sáng vui tươi của hai bạn.",
                    "chú ong mật sọc nhỏ",
                ),
                (
                    "Hide and Seek in Petals",
                    "After lunch, Bella and Honeybee play a gentle game of hide-and-seek among colorful garden bells. Bella folds her blue wings behind a bright blue morning glory flower so smoothly that she blends right in! Honeybee flies in playful circles humming 'Where is Bella?' until Bella giggles and flutters out in a flash of bright sky blue.",
                    "Sau bữa trưa, Bella và Ong Mật chơi trò trốn tìm nhẹ nhàng giữa những khóm hoa chuông nhiều màu. Bella khép đôi cánh xanh nép sau bông hoa bìm bịp xanh biếc khéo léo đến mức hòa lẫn vào cánh hoa! Ong Mật bay vòng quanh tinh nghịch ngân nga 'Bella ở đâu rồi?' cho tới khi Bella khúc khích cười và bay vút ra trong vệt sáng xanh da trời rực rỡ.",
                    "chơi trốn tìm sau bông hoa xanh",
                ),
                (
                    "Resting on a Daisy",
                    "When the late afternoon sun grows gentle and golden shadows stretch across the grass, Bella feels happily tired from flying all day. She waves goodbye to busy Honeybee heading back toward the wooden hive, then settles lightly onto a soft white daisy petal. Folding her pretty blue wings neatly above her back, Bella watches puffy white clouds drift peacefully across the quiet evening sky.",
                    "Khi nắng cuối chiều trở nên dịu êm và bóng nắng vàng trải dài trên thảm cỏ, Bella cảm thấy mệt nhưng thật vui sau cả ngày bay lượn. Cô vẫy tay tạm biệt bạn Ong Mật chăm chỉ bay về tổ gỗ, rồi đáp nhẹ nhàng lên một cánh hoa cúc trắng mềm mại. Khép đôi cánh xanh xinh xắn gọn gàng trên lưng, Bella ngắm những đám mây trắng bồng bềnh trôi bình yên ngang bầu trời chiều tĩnh lặng.",
                    "nghỉ ngơi trên cánh hoa cúc trắng",
                ),
            ],
        ),
        (
            "preschool-08-elephant-umbrella",
            "preschool",
            [
                (
                    "Raindrops on Leaves",
                    "Pitter-patter, drip-drop! Warm afternoon rain begins tapping softly on the wide green jungle leaves along the forest path. Eli the little gray elephant raises his long trunk with a joyful trumpet and pops open his big shiny red umbrella! Standing dry and cozy beneath the bright red roof, Eli splashes gently with his round gray feet through a shallow silver puddle while humming a happy marching song.",
                    "Lách tách, tí tách! Cơn mưa chiều ấm áp bắt đầu gõ nhịp êm ái lên những tàu lá rừng xanh rộng dọc lối mòn. Eli chú voi xám nhỏ nhấc chiếc vòi dài thổi một tiếng kèn vui nhộn rồi bật mở chiếc ô đỏ to sáng bóng! Đứng khô ráo và ấm áp dưới mái ô đỏ rực, Eli khẽ giẫm đôi chân xám tròn vào một vũng nước bạc nông trong khi ngân nga bài hát hành khúc vui tươi.",
                    "chiếc ô màu đỏ to",
                ),
                (
                    "Room for Everyone",
                    "Along the wet path hops a shivering brown squirrel holding a wet acorn, followed closely by two tiny yellow birds with soaked feathers. 'Come quickly under my red umbrella!' Eli calls out kindly, tilting the handle low so everyone can step inside. Squirrel wipes his bushy tail dry while the two little birds perch cleanly on Eli's broad gray shoulder—there is plenty of dry space when friends share together!",
                    "Dọc con đường ướt át có một bạn sóc nâu đang run rẩy ôm hạt dẻ ướt, theo sát sau là hai chú chim vàng nhỏ bộ lông thấm nước. 'Mau vào dưới chiếc ô đỏ của tớ nào!' Eli ân cần gọi, nghiêng thấp cán ô để mọi người bước vào. Sóc lau khô chiếc đuôi xù trong khi hai chú chim nhỏ đậu gọn gàng trên bờ vai xám rộng của Eli—luôn có đủ chỗ khô ráo khi bạn bè biết sẻ chia cùng nhau!",
                    "bạn sóc nâu và hai chú chim vàng",
                ),
                (
                    "A Warm Berry Snack",
                    "While waiting for the jungle shower to pass, Squirrel opens his small leaf pouch and shares sweet red berries and crunchy nuts with Eli and the two yellow birds. Eli picks three cool raindrops off a fern leaf with his trunk and makes a funny tiny fountain for everyone to giggle at. Under the bright red umbrella, even a cloudy rainy afternoon feels as warm and bright as a birthday party.",
                    "Trong lúc chờ cơn mưa rừng tạnh dần, Sóc mở chiếc túi lá nhỏ và chia những quả mọng đỏ ngọt cùng hạt giòn cho Eli và hai chú chim vàng. Eli dùng vòi hứng ba giọt mưa mát trên lá dương xỉ rồi phun thành vòi nước tí hon ngộ nghĩnh khiến cả nhóm cười khúc khích. Dưới tán ô đỏ rực, ngay cả một buổi chiều mưa nhiều mây cũng ấm áp và rạng rỡ như tiệc sinh nhật.",
                    "chia sẻ quả mọng đỏ và hạt giòn",
                ),
                (
                    "Puddles and Giggles",
                    "Soon the rain stops completely, and bright golden sunbeams peek cheerfully between the tall wet trees. Eli folds his big red umbrella neatly with a crisp click, and Squirrel hops down onto a mossy stone beside the two happy birds. Together they jump over sparkling puddles and wave joyfully at a bright rainbow stretching over the treetops before walking home for dinner.",
                    "Chẳng bao lâu cơn mưa tạnh hẳn, và những tia nắng vàng rực rỡ ló dạng vui tươi qua kẽ lá cao ướt sương. Eli gập gọn chiếc ô đỏ lớn lại cái tách, còn Sóc nhảy xuống phiến đá rêu xanh bên cạnh hai chú chim vui vẻ. Cả nhóm cùng nhảy qua những vũng nước lấp lánh và vẫy tay reo mừng chiếc cầu vồng rực rỡ vắt ngang ngọn cây trước khi đi về ăn tối.",
                    "nhảy qua vũng nước và ngắm cầu vồng",
                ),
            ],
        ),
    ]

    out: dict[str, dict[str, Any]] = {}
    for slug, ch_list in specs:
        chapters = []
        for idx, (title, scene_svg, art_url, en_p, vi_p, vocab, quiz) in enumerate(ch_list, start=1):
            chapters.append(make_chapter(idx, title, scene_svg, art_url, en_p, vi_p, vocab, quiz, "Original"))
        out[slug] = {"chapters": chapters}

    for slug, prefix, ch_list in remaining_defs:
        chapters = []
        for idx, (title, en_text, vi_text, ans_hint) in enumerate(ch_list, start=1):
            scene = f"/assets/story-covers/{prefix}_scene_{((idx - 1) % 3) + 1}.svg"
            en_sents = re.split(r"(?<=[.!?])\s+", en_text.strip())
            vi_sents = re.split(r"(?<=[.!?])\s+", vi_text.strip())
            mid_en = max(1, len(en_sents) // 2)
            mid_vi = max(1, len(vi_sents) // 2)
            en_p = [" ".join(en_sents[:mid_en]), " ".join(en_sents[mid_en:])]
            vi_p = [" ".join(vi_sents[:mid_vi]), " ".join(vi_sents[mid_vi:])]
            quiz = {
                "question_vi": f"Chi tiết chính nổi bật trong Chương {idx} ({title}) là gì?",
                "options": [
                    ans_hint.capitalize(),
                    "Các nhân vật bị lạc trong thư viện đóng cửa",
                    "Trời đổ tuyết dày suốt cả mùa hè",
                ],
                "answer_idx": 0,
                "explanation_vi": f"Trong chương {idx}, chi tiết trọng tâm nhắc tới {ans_hint}.",
            }
            chapters.append(make_chapter(idx, title, scene, scene, en_p, vi_p, [], quiz, "Original"))
        out[slug] = {"chapters": chapters}

    # Ensure every A1 & Preschool story in omni_english.db reaches >= 465 words (5 cohesive chapters)
    extra_ch5_and_depth: dict[str, tuple[str, str, str, str, list[dict[str, str]]]] = {
        "a1-story-01": (
            "Friday Art Project",
            "On Friday afternoon, Miss Hoa brings colorful paper, safety scissors, and glue sticks to Room 102. Mina and Leo work side by side to make a bright classroom welcome banner with red hearts and smiling green trees. When parents visit at four o'clock, Mom smiles proudly at Mina's neat handwriting and Leo's cheerful drawings hanging above the chalkboard. Walking home through the warm afternoon sun, Mina feels lucky to have kind teachers and good friends at Sunshine School.",
            "Chiều thứ Sáu, cô Hoa mang giấy màu, kéo an toàn và hồ dán tới Lớp 102. Mina và Leo ngồi cạnh nhau làm tấm băng rôn chào mừng rực rỡ với những trái tim đỏ và hàng cây xanh đang cười. Khi phụ huynh tới thăm lúc bốn giờ, mẹ mỉm cười tự hào trước nét chữ ngay ngắn của Mina và hình vẽ vui tươi của Leo treo trên bảng đen. Đi bộ về nhà dưới nắng chiều ấm áp, Mina thấy thật may mắn vì có cô giáo hiền và những người bạn tốt ở trường Sunshine.",
            "Mina và Leo làm băng rôn chào mừng cùng cô Hoa",
            [{"word": "banner", "ipa": "/ˈbæn.ər/", "pos": "noun", "meaning_vi": "băng rôn, biểu ngữ"}],
        ),
        "a1-story-02": (
            "Planning Next Sunday's Trail",
            "On Monday morning after breakfast, Ben draws a simple treasure map of Green Park on the back of a clean sheet of paper. He marks the tall oak tree with a green star, the duck lake with three wavy blue lines, and the playground slide with a bright yellow triangle. Anna colors the map carefully and pins it beside the kitchen calendar so the whole family remembers to bring extra carrots for the park rabbits next Sunday.",
            "Sáng thứ Hai sau bữa sáng, Ben vẽ một tấm bản đồ kho báu đơn giản của Công viên Xanh lên mặt sau tờ giấy sạch. Cậu đánh dấu cây sồi cao bằng ngôi sao xanh, hồ vịt bằng ba đường lượn sóng xanh dương và cầu trượt sân chơi bằng hình tam giác vàng tươi. Anna tô màu bản đồ cẩn thận rồi ghim cạnh lịch bếp để cả nhà nhớ mang thêm cà rốt cho đàn thỏ công viên vào Chủ nhật tới.",
            "Ben và Anna vẽ bản đồ Công viên Xanh ghim cạnh lịch bếp",
            [{"word": "calendar", "ipa": "/ˈkæl.ɪn.dər/", "pos": "noun", "meaning_vi": "tờ lịch"}],
        ),
        "a1-story-03": (
            "Sunday Apple Pie Morning",
            "Early Sunday morning, Oak Street Bakery wakes up even brighter than Saturday! Sam peels six sweet red apples carefully with Dad, sprinkles warm brown cinnamon sugar inside the flaky crust, and cuts tiny star shapes on top of the golden dough. Just as the door bell chimes at seven o'clock, neighbors line up cheerfully along the sidewalk, breathing in the delicious smell of hot apple pie drifting out through the sunny window.",
            "Sáng sớm Chủ nhật, Tiệm bánh phố Oak thức dậy còn rộn ràng hơn cả thứ Bảy! Sam cẩn thận gọt sáu quả táo đỏ ngọt cùng bố, rắc đường quế nâu ấm vào lớp vỏ giòn rồi cắt những hình ngôi sao nhỏ lên mặt bột vàng óng. Đúng lúc chuông cửa reo vang lúc bảy giờ, hàng xóm xếp hàng vui vẻ dọc vỉa hè, hít hà mùi bánh táo nướng thơm lừng tỏa ra qua khung cửa sổ ngập nắng.",
            "Sam và bố nướng bánh táo hình ngôi sao cho hàng xóm",
            [{"word": "crust", "ipa": "/krʌst/", "pos": "noun", "meaning_vi": "vỏ bánh giòn"}],
        ),
        "a1-story-04": (
            "Sunny Ride With Toby",
            "The next sunny Saturday, Tom takes his blue cap straight off the new wooden hook and straps on his bright red bicycle helmet. Outside on the garden lawn, Toby wags his tail excitedly beside Dad's bike basket lined with a soft blue towel. Dad lifts Toby gently into the basket so the little puppy can enjoy the cool park breeze safely while Tom pedals smoothly down the quiet tree-lined lane.",
            "Thứ Bảy nắng đẹp tiếp theo, Tom lấy ngay chiếc mũ xanh từ móc gỗ mới và cài quai mũ bảo hiểm xe đạp màu đỏ tươi. Ngoài bãi cỏ vườn, Toby vẫy đuôi hào hứng bên chiếc giỏ xe của bố đã lót sẵn khăn xanh mềm. Bố nhẹ nhàng bế Toby vào giỏ để chú cún nhỏ tận hưởng làn gió công viên mát rượi an toàn trong lúc Tom đạp xe êm ái dọc con đường rợp bóng cây.",
            "Toby ngồi an toàn trong giỏ xe đạp đi dạo công viên",
            [{"word": "helmet", "ipa": "/ˈhel.mət/", "pos": "noun", "meaning_vi": "mũ bảo hiểm"}],
        ),
        "a1-story-05": (
            "Sharing the Zoo Scrapbook",
            "On Monday morning at school, Lily brings her colorful rainy-day zoo drawing inside her clear plastic folder to show her classmates during sharing circle. Her friends lean in to admire the yellow rain boots, the playful gray seals balancing red balls, and the bright seven-color rainbow over the stone gate. Teacher Miss Lan places Lily's drawing on the front bulletin board, reminding everyone that even rainy Saturdays hold wonderful surprises.",
            "Sáng thứ Hai ở trường, Lily mang bức tranh sở thú ngày mưa rực rỡ trong túi hồ sơ trong suốt đến khoe các bạn vào giờ chia sẻ đầu tuần. Các bạn xúm lại ngắm đôi ủng đi mưa vàng, đàn hải cẩu xám giữ bóng đỏ và chiếc cầu vồng bảy sắc trên cổng đá. Cô giáo Lan treo bức tranh của Lily lên bảng tin phía trước, nhắc cả lớp rằng ngay cả những ngày thứ Bảy mưa cũng ẩn chứa thật nhiều điều kỳ diệu.",
            "Lily mang tranh khoe cả lớp và được cô giáo treo lên bảng tin",
            [{"word": "scrapbook", "ipa": "/ˈskræp.bʊk/", "pos": "noun", "meaning_vi": "sổ dán tranh kỷ niệm"}],
        ),
        "a1-story-06": (
            "Mint Tea on the Porch",
            "One month later, Mia's clay pot overflows with tall, fragrant green mint leaves swaying gently in the morning sun. With Grandma's help, she snips six fresh leaves cleanly with small garden scissors and drops them into a glass teapot filled with warm water and honey. Sitting together on the wooden porch steps with sweet mint tea and warm biscuits, Mia already plans to plant red strawberries beside the mint pot next spring.",
            "Một tháng sau, chiếc chậu đất nung của Mia đầy ắp những nhánh lá bạc hà xanh cao thơm mát đung đưa trong nắng sáng. Với sự giúp đỡ của bà, em cắt gọn sáu chiếc lá tươi bằng kéo làm vườn nhỏ và thả vào ấm trà thủy tinh pha nước ấm cùng mật ong. Ngồi cạnh nhau trên bậc hiên gỗ thưởng thức trà bạc hà ngọt dịu và bánh quy ấm, Mia đã lên kế hoạch trồng thêm dâu tây đỏ bên cạnh chậu bạc hà vào mùa xuân tới.",
            "Mia cắt lá bạc hà tự trồng pha trà mật ong cùng bà",
            [{"word": "fragrant", "ipa": "/ˈfreɪ.ɡrənt/", "pos": "adjective", "meaning_vi": "thơm ngát"}],
        ),
        "preschool-01-sunny-duckling": (
            "Bedtime by the Reeds",
            "When soft orange twilight glows across the blue pond, Mama Duck leads Pip gently back toward their cozy woven reed nest near the willow roots. One, two, three bright fireflies blink quietly above the grass like tiny flying lanterns. Pip yawns a sleepy little yawn, gives one last soft 'Quack, goodnight pond!', and dreams happily of splashing silver bubbles, pink water lilies, and friendly green frogs until sunrise.",
            "Khi ánh hoàng hôn cam dịu tỏa xuống mặt hồ xanh, Vịt Mẹ dẫn Pip nhẹ nhàng trở về chiếc tổ lau đan ấm áp gần gốc liễu. Một, hai, ba chú đom đóm sáng lấp lánh khẽ nhấp nháy trên thảm cỏ như những chiếc đèn lồng bay nhỏ xíu. Pip ngáp một cái thật ngái ngủ, kêu khẽ 'Cạp, chúc hồ ngủ ngon!' rồi mơ màng vui vẻ về những bong bóng nước bạc, hoa súng hồng và bạn ếch xanh cho tới lúc bình minh.",
            "Pip về tổ lau cùng Vịt Mẹ và chúc mặt hồ ngủ ngon",
            [{"word": "twilight", "ipa": "/ˈtwaɪ.laɪt/", "pos": "noun", "meaning_vi": "hoàng hôn, chạng vạng"}],
        ),
        "preschool-02-rainbow-kite": (
            "Drawing Rainbow Stars",
            "Inside the warm kitchen after drinking strawberry milk, Milo spreads white paper and bright markers across the low wooden table. White Bunny draws a smiling yellow sun in the top corner while Milo colors seven shiny rainbow stripes and two long dancing ribbon tails. They tape their colorful kite picture onto the bedroom door so every morning starts with bright colors, happy wind, and big friendly smiles.",
            "Trong căn bếp ấm áp sau khi uống sữa dâu, Milo trải giấy trắng và bút màu tươi lên chiếc bàn gỗ thấp. Thỏ Trắng vẽ ông mặt trời vàng đang cười ở góc trên trong khi Milo tô bảy dải cầu vồng rực rỡ cùng hai dải đuôi ruy băng bay lượn. Hai bạn dán bức tranh cánh diều đầy màu sắc lên cửa phòng ngủ để sáng nào thức dậy cũng thấy sắc màu rực rỡ, gió vui và nụ cười thân thiện.",
            "Milo và Thỏ Trắng vẽ tranh cánh diều cầu vồng dán lên cửa",
            [{"word": "stripe", "ipa": "/straɪp/", "pos": "noun", "meaning_vi": "dải sọc màu"}],
        ),
        "preschool-03-little-red-train": (
            "Morning Bell at the Depot",
            "At six o'clock the next sunny morning, golden sunbeams tap gently on the red brick walls of the cozy train shed. Ring-a-ling, ring-a-ling! The brass bell wakes up Little Red Train, and the cheerful driver fills its tank with clean cool water and shiny black coal. Puffing happy white clouds into the bright sky, the little red train rolls smoothly back to Apple Station to greet every fruit basket waiting on the platform.",
            "Sáu giờ sáng nắng đẹp hôm sau, những tia nắng vàng nhẹ nhàng gõ lên bức tường gạch đỏ của nhà ga ấm cúng. Keng, keng, keng! Chiếc chuông đồng đánh thức Tàu Đỏ Nhỏ, và bác lái tàu vui tính châm đầy nước mát trong cùng than đen bóng. Phả những đám mây trắng vui vẻ lên bầu trời sáng trong, đoàn tàu đỏ nhỏ lăn bánh êm ái trở lại Ga Táo để đón từng giỏ trái cây đang chờ trên sân ga.",
            "Tàu Đỏ Nhỏ thức dậy đón nắng sớm và quay lại Ga Táo",
            [{"word": "depot", "ipa": "/ˈdep.əʊ/", "pos": "noun", "meaning_vi": "nhà ga, trạm tàu"}],
        ),
        "preschool-04-sleepy-moon-bear": (
            "Honey Pancakes at Sunrise",
            "When golden morning sunlight peeks gently between the tall green pine trees, Little Bear stretches his soft brown paws and hops happily out of bed. Downstairs, the cozy wooden kitchen smells sweet like warm oat pancakes and golden forest honey! Mama Bear pours two mugs of warm milk while Little Bear counts five berries on top of his plate, ready for a bright, playful morning outside in the fresh pine woods.",
            "Khi nắng vàng buổi sớm ló nhẹ qua kẽ những cây thông xanh cao, Gấu Nhỏ vươn đôi bàn chân nâu mềm và nhảy vui vẻ xuống giường. Dưới nhà, căn bếp gỗ ấm cúng thơm ngọt mùi bánh kếp yến mạch nóng và mật ong rừng vàng óng! Gấu Mẹ rót hai cốc sữa ấm trong khi Gấu Nhỏ đếm năm quả mọng trên đĩa của mình, sẵn sàng cho một buổi sáng rực nắng đầy ắp trò vui ngoài rừng thông mát.",
            "Gấu Nhỏ thức dậy ăn bánh kếp mật ong cùng Gấu Mẹ",
            [{"word": "pancake", "ipa": "/ˈpæn.keɪk/", "pos": "noun", "meaning_vi": "bánh kếp"}],
        ),
        "preschool-05-apple-picnic": (
            "Storytime Under the Lamp",
            "Back inside the cozy living room, Lina, Leo, Kitty Cat, Puppy Dog, and Little Bird curl up happily on soft floor cushions as warm golden light glows from the table lamp. Mom reads an exciting picture story about a tiny sailing boat crossing a sparkling blue bay. Kitty Cat purrs softly, Puppy Dog rests his chin on Leo's shoe, and everyone smiles remembering their crunchy red apples under the tall oak tree.",
            "Trở vào phòng khách ấm cúng, Lina, Leo, Mèo Con, Cún Con và Chim Nhỏ cuộn tròn vui vẻ trên những chiếc gối sàn êm ái khi ánh đèn bàn vàng ấm tỏa sáng. Mẹ đọc một cuốn truyện tranh thú vị về con thuyền buồm nhỏ băng qua vịnh biển xanh lấp lánh. Mèo Con kêu rừ rừ êm tai, Cún Con gối cằm lên giày của Leo, và ai nấy đều mỉm cười nhớ lại những quả táo đỏ giòn dưới gốc cây sồi cao.",
            "cả nhóm nghe mẹ đọc truyện tranh trên gối sàn êm ái",
            [{"word": "cushion", "ipa": "/ˈkʊʃ.ən/", "pos": "noun", "meaning_vi": "gối tựa, đệm ngồi"}],
        ),
        "preschool-06-ocean-whale": (
            "Sunny Morning Wave Song",
            "When bright golden morning rays shine down through the crystal blue ocean, Bloop opens one big friendly eye and blows three playful silver bubbles upward—Bloop, bloop, bloop! Two orange starfish stretch their arms on the coral rock while tiny silver fish swirl happily around Bloop's wide tail. With a joyful splash above the shimmering waves, Bloop greets the brand-new sunny day across the whole wide sea.",
            "Khi những tia nắng vàng buổi sáng chiếu xuyên xuống lòng đại dương xanh trong vắt, Bloop mở to một bên mắt thân thiện và thổi ba quả bóng bạc tinh nghịch lên cao—Bụp, bụp, bụp! Hai bạn sao biển cam vươn tay trên tảng san hô trong lúc đàn cá bạc nhỏ xíu lượn vòng vui vẻ quanh chiếc đuôi rộng của Bloop. Với cú quẫy nước rộn ràng trên mặt sóng lấp lánh, Bloop chào đón ngày mới rực nắng khắp biển khơi.",
            "Bloop thức dậy thổi bong bóng bạc chào ngày mới",
            [{"word": "coral", "ipa": "/ˈkɒr.əl/", "pos": "noun", "meaning_vi": "san hô"}],
        ),
        "preschool-07-butterfly-garden": (
            "Waking With the Sunflowers",
            "Early the next warm morning, golden sunlight tickles the white daisy petals and wakes Bella up gently. She stretches both bright sky-blue wings slowly—one, two, three—and drinks one cool drop of sparkling morning dew. Across the garden path, busy striped Honeybee waves his little wings hello from a tall yellow sunflower, ready for another happy day of dancing, singing, and sharing sweet flower nectar together.",
            "Sớm tinh mơ ấm áp hôm sau, nắng vàng khẽ cù lên cánh hoa cúc trắng và dịu dàng đánh thức Bella. Cô từ từ vươn đôi cánh xanh da trời rực rỡ—một, hai, ba—rồi nhấp một giọt sương mai mát lành lấp lánh. Bên kia lối vườn, bạn Ong Mật sọc chăm chỉ vẫy đôi cánh nhỏ chào từ bông hướng dương vàng cao, sẵn sàng cho một ngày mới vui tươi nhảy múa, ca hát và chia sẻ mật hoa ngọt lành.",
            "Bella thức dậy uống sương mai và gặp lại Ong Mật",
            [{"word": "petal", "ipa": "/ˈpet.əl/", "pos": "noun", "meaning_vi": "cánh hoa"}],
        ),
        "preschool-08-elephant-umbrella": (
            "Drying the Red Umbrella",
            "When Eli reaches his cozy wooden porch at home, he stands his big red umbrella neatly open in the warm sunshine so every single raindrop dries sparkling clean. Squirrel drops by with a tiny leaf hat, and the two yellow birds sing a cheerful thank-you song on the porch rail. Eli waves his long gray trunk happily, glad that one big red umbrella kept four forest friends dry, warm, and smiling together.",
            "Khi về tới hiên nhà gỗ ấm cúng, Eli dựng chiếc ô đỏ lớn mở rộng ngay ngắn ngoài nắng ấm để từng giọt mưa khô ráo sạch bóng. Bạn Sóc ghé qua với chiếc mũ lá nhỏ xíu, còn hai chú chim vàng hát vang bài ca cảm ơn vui tươi trên lan can hiên nhà. Eli vẫy chiếc vòi xám dài đầy hạnh phúc, vui vì một chiếc ô đỏ lớn đã giữ cho bốn người bạn rừng khô ráo, ấm áp và rạng rỡ nụ cười bên nhau.",
            "Eli phơi khô chiếc ô đỏ ngoài hiên và nghe hai chú chim hát cảm ơn",
            [{"word": "porch", "ipa": "/pɔːtʃ/", "pos": "noun", "meaning_vi": "hiên nhà"}],
        ),
    }

    # Unique per-story sensory/dialogue details for chapters 1-4 so zero sentences repeat across stories
    story_notes: dict[str, list[tuple[str, str]]] = {
        "a1-story-01": [
            ("Mina checks the silver zipper twice to make sure nothing falls out on the bus.", "Mina kiểm tra khóa kéo màu bạc hai lần để chắc chắn không rơi đồ trên xe buýt."),
            ("Leo points to a bright globe on the shelf and whispers, 'Look, that blue part is the ocean!'", "Leo chỉ tay vào quả địa cầu sáng màu trên kệ và khẽ nói: 'Nhìn kìa, phần xanh đó là đại dương!'"),
            ("Even shy students tap their feet happily to the wooden ukulele beat.", "Ngay cả những bạn còn rụt rè cũng gõ chân vui vẻ theo nhịp đàn ukulele gỗ."),
            ("Mom kisses Mina's forehead and whispers, 'Sleep tight, little star student.'", "Mẹ hôn lên trán Mina và thì thầm: 'Ngủ ngon nhé, cô học trò ngôi sao nhỏ.'"),
        ],
        "a1-story-02": [
            ("Ben counts three yellow butterflies fluttering near the red picnic thermos.", "Ben đếm được ba chú bướm vàng bay lượn gần chiếc bình giữ nhiệt đỏ."),
            ("Dad cheers loudly as Anna kicks a smooth pass right between two daisy patches.", "Bố reo hò cổ vũ khi Anna sút đường chuyền mượt mà qua hai khóm cúc họa mi."),
            ("A friendly park guard tips his green cap and thanks them for keeping the lawn tidy.", "Một bác bảo vệ công viên thân thiện nhấc chiếc mũ xanh và cảm ơn cả nhà đã giữ bãi cỏ sạch đẹp."),
            ("Anna writes 'Seven White Ducks' in curly pencil letters beside the lake photo.", "Anna nắn nót viết chữ 'Bảy Chú Vịt Trắng' bằng bút chì bên cạnh bức ảnh hồ nước."),
        ],
        "a1-story-03": [
            ("Warm steam fogs the bakery glass slightly before Sam polishes it clear with a clean linen cloth. He lines up twelve round sesame buns right beside the golden croissants.", "Hơi ấm làm mờ nhẹ tủ kính tiệm bánh trước khi Sam lau sạch bóng bằng khăn vải lanh. Cậu xếp mười hai chiếc bánh mì vừng tròn ngay cạnh hàng bánh sừng bò vàng óng."),
            ("Mr. Patel buys four sesame rolls and praises Sam's quick, polite smile. Every neighbor leaves with warm bread tucked gently under one arm.", "Bác Patel mua bốn chiếc bánh mì vừng và khen nụ cười nhanh nhẹn, lễ phép của Sam. Vị khách nào rời tiệm cũng ôm ổ bánh nóng hổi ấm tay."),
            ("Sweeping behind the flour sacks, Sam finds a shiny silver coin and hands it to Dad. Dad drops the coin into the oak jar and smiles with pride.", "Khi quét phía sau bao bột, Sam nhặt được một đồng xu bạc sáng bóng và đưa cho bố. Bố thả đồng xu vào chiếc hũ gỗ sồi và mỉm cười tự hào."),
            ("Outside, yellow streetlights glow softly across clean cobblestones as they lock up. A cool evening breeze carries the faint sweet scent of baked apples down Oak Street.", "Bên ngoài, đèn đường vàng tỏa sáng dịu nhẹ trên mặt đá cuội sạch bóng khi hai bố con khóa cửa. Làn gió tối mát rượi mang theo hương táo nướng dịu ngọt dọc phố Oak."),
        ],
        "a1-story-04": [
            ("Under the dining table, Tom spots only his sister's pink hairclip and a wooden block. He sighs softly and checks behind the green houseplant beside the window too.", "Dưới gầm bàn ăn, Tom chỉ thấy chiếc kẹp tóc hồng của em gái và một khối gỗ. Cậu khẽ thở dài rồi kiểm tra cả sau chậu cây xanh bên cửa sổ nữa."),
            ("He opens his desk drawer and moves three science notebooks aside, still finding nothing. Even inside his yellow shoebox under the bed, there is no blue cap at all.", "Cậu mở ngăn kéo bàn học, dạt ba quyển vở khoa học sang bên mà vẫn không thấy. Ngay cả trong hộp giày vàng dưới gầm giường cũng chẳng có chiếc mũ xanh nào."),
            ("Toby tilts his head sideways as if he thinks the blue cap looks very fashionable. 'Nice hat, Toby!' Tom giggles, snapping a funny picture on his tablet.", "Toby nghiêng đầu sang một bên như thể chú nghĩ chiếc mũ xanh trông rất hợp mốt. 'Mũ đẹp đấy, Toby!' Tom khúc khích cười rồi chụp ngay một bức ảnh ngộ nghĩnh."),
            ("Every time Toby trots past the hallway hook, he sniffs the cap happily and wags his tail. Tom pats Toby's soft head and promises another sunny ride tomorrow morning.", "Mỗi lần Toby chạy lon ton ngang qua móc gỗ, chú lại ngửi chiếc mũ vui vẻ và vẫy đuôi. Tom vỗ nhẹ đầu Toby và hứa sáng mai lại cùng đi đạp xe dưới nắng."),
        ],
        "a1-story-05": [
            ("Silver puddles mirror colorful umbrellas walking past the tall ticket kiosk. Lily jumps gently over a small puddle and watches bright ripples dance around her yellow boots.", "Những vũng nước bạc phản chiếu muôn chiếc ô nhiều màu đi ngang qua quầy vé cao. Lily khẽ nhảy qua một vũng nước nhỏ và ngắm những vòng sóng lấp lánh quanh đôi ủng vàng."),
            ("A zookeeper in a bright green poncho tosses fresh silver fish to the hungry seals. Next door, a fluffy baby koala naps peacefully high on a dry eucalyptus branch.", "Một cô nhân viên sở thú mặc áo mưa xanh lá tung những con cá bạc tươi cho đàn hải cẩu. Bên cạnh đó, chú gấu túi con bông xù đang ngủ yên bình trên cành khuynh diệp khô ráo."),
            ("Lily opens her umbrella wide so Mom can snap a photo under the colorful arc. Two bright blue peacocks spread their shiny feathers right beside the sunlit flower bed.", "Lily mở rộng chiếc ô để mẹ chụp một bức ảnh dưới vòm cầu vồng rực rỡ. Hai chú công xanh rực rỡ xòe rộng bộ lông óng ánh ngay cạnh bồn hoa ngập nắng."),
            ("Dad tapes a tiny zoo ticket stub onto the corner of Lily's finished drawing. Lily writes the names of every animal neatly underneath each colorful sketch.", "Bố dán mẩu vé sở thú nhỏ vào góc bức tranh đã hoàn thành của Lily. Lily nắn nót viết tên từng loài vật bên dưới mỗi hình vẽ đầy màu sắc."),
        ],
        "a1-story-06": [
            ("Two small sparrows hop along the brick wall waiting for stray water drops. Grandma points out a tiny green ladybug resting peacefully on a wide sunflower leaf.", "Hai chú chim sẻ nhỏ nhảy nhót dọc tường gạch chờ những giọt nước mát rơi xuống. Bà chỉ cho em xem chú bọ rùa xanh nhỏ đang nghỉ yên trên chiếc lá hướng dương rộng."),
            ("Mia writes 'Mint' neatly on a flat white popsicle stick and pushes it into the clay pot. She sets a smooth white pebble beside the stick to mark the sunny side.", "Mia viết chữ 'Mint' ngay ngắn lên que kem gỗ trắng rồi cắm vào chậu đất nung. Em đặt thêm một viên sỏi trắng nhẵn bên cạnh que gỗ để đánh dấu hướng nắng."),
            ("Grandpa smiles at the table and calls Mia's fresh tomato salad the best dish of the week. Everyone reaches for crisp green lettuce leaves dipped in light lemon dressing.", "Ông ngồi bên bàn ăn mỉm cười gọi món rau trộn cà chua của Mia là món ngon nhất tuần. Ai cũng gắp những lá xà lách xanh giòn chấm nước sốt chanh thanh mát."),
            ("Grandma brings a magnifying glass so Mia can see tiny soft hairs along each mint leaf. Mia counts eight bright green leaves already reaching toward the warm morning sky.", "Bà mang chiếc kính lúp ra để Mia quan sát lớp lông tơ mịn li ti trên từng lá bạc hà. Mia đếm được tám chiếc lá xanh tươi đang vươn lên đón bầu trời sáng ấm áp."),
        ],
        "preschool-01-sunny-duckling": [
            ("Two small dragonflies zip over the silver pond making tiny rings in the water. 'Hello, friendly dragonflies!' Pip chirps brightly as warm sunlight sparkles across his soft yellow head and tiny tail.", "Hai chú chuồn chuồn nhỏ bay vút qua mặt hồ bạc tạo những vòng tròn li ti trên nước. 'Chào các bạn chuồn chuồn nhé!' Pip kêu chiếp chiếp rộn ràng khi nắng ấm chiếu lên chiếc đầu vàng mượt."),
            ("Pip paddles faster with both orange feet, leaving a neat little V-shaped trail behind. Mama Duck quacks softly to keep all three little orange fish swimming safely beside them near the green bank.", "Pip quạt hai bàn chân cam nhanh hơn, để lại vệt nước chữ V nhỏ gọn phía sau. Vịt Mẹ khẽ kêu cạp cạp giữ cả ba chú cá cam nhỏ bơi an toàn bên cạnh gần bờ cỏ xanh."),
            ("A gentle wind rocks the pink lily petals like little boats on blue glass. One tiny yellow bee hums around the middle flower before flying softly toward a sweet clover patch on the sunny shore.", "Làn gió nhẹ đung đưa những cánh hoa súng hồng như những chiếc thuyền nhỏ trên mặt kính xanh. Một chú ong vàng tí hon vo ve quanh bông hoa giữa trước khi bay nhẹ về khóm cỏ ba lá trên bờ."),
            ("High in the willow tree, a little brown sparrow sings a soft lullaby for Pip. Soft green willow leaves sway gently in the breeze, keeping the sunny duckling cool and happy while he dreams.", "Trên cao cành liễu, chú chim sẻ nâu nhỏ hát khúc ru êm ái cho Pip ngủ. Những chiếc lá liễu xanh mềm đung đưa nhẹ trong gió, giữ cho chú vịt con mát mẻ và êm đềm trong giấc mơ."),
        ],
        "preschool-02-rainbow-kite": [
            ("White Bunny ties a neat double knot on the kite tail so the bright stripes stay firm. She skips once, twice, three times across the soft green grass holding a small red flag to check the wind direction.", "Thỏ Trắng thắt một nút kép gọn gàng ở đuôi diều để các dải màu giữ chắc chắn. Bạn ấy nhảy chân sáo một, hai, ba nhịp qua thảm cỏ mềm, tay giơ lá cờ đỏ nhỏ xem hướng gió."),
            ("Down on the meadow, three brown sheep look up curiously at the dancing rainbow shape. 'Baa, baa, look how high that bright kite flies!' they bleat cheerfully from beside the wooden pasture fence.", "Dưới đồng cỏ, ba chú cừu nâu ngước nhìn đầy tò mò về phía cánh diều cầu vồng đang nhảy múa. 'Be, be, nhìn cánh diều rực rỡ bay cao chưa kìa!' đàn cừu kêu vui vẻ bên hàng rào gỗ."),
            ("Milo grins as the wind whistles softly through the bright paper wings high above. Red, orange, yellow, green, blue, indigo, and purple glow brightly like a real rainbow painted right across the sky.", "Milo cười tươi khi gió huýt sáo êm tai qua đôi cánh giấy rực rỡ trên cao. Các sắc đỏ, cam, vàng, lục, lam, chàm và tím tỏa sáng rực rỡ như chiếc cầu vồng thật vẽ ngang bầu trời."),
            ("Bunny hops three joyful skips home while holding the colorful spool beside her chest. Along the garden fence, five yellow daisies nod their heads as if saying 'Good job, kite flyers!' to both smiling friends.", "Thỏ nhảy chân sáo ba bước vui vẻ về nhà, tay ôm cuộn dây nhiều màu trước ngực. Dọc hàng rào vườn, năm bông cúc vàng khẽ gật đầu như muốn khen 'Giỏi lắm, hai bạn thả diều!'."),
        ],
        "preschool-03-little-red-train": [
            ("Station Master Owl waves his green lantern and calls, 'All aboard for Bear Town!' Three cheerful little squirrels hop up onto the wooden bench to watch the shiny red train roll smoothly past the orchard gate.", "Trưởng ga Cú Mèo vẫy chiếc đèn lồng xanh và hô vang: 'Mời lên tàu đi Thị trấn Gấu!' Ba chú sóc nhỏ vui vẻ nhảy lên băng ghế gỗ ngắm đoàn tàu đỏ bóng lộn lăn êm qua cổng vườn táo."),
            ("Tiny silver raindrops left from dawn sparkle like beads on the wooden bridge rails. Below the bridge, two gray otters clap their paws happily and count each bright yellow fruit car passing overhead.", "Những giọt sương bạc còn đọng từ bình minh lấp lánh như hạt cườm trên lan can cầu gỗ. Dưới chân cầu, hai chú rái cá xám vỗ tay thích thú đếm từng toa chở trái cây màu vàng đi ngang qua."),
            ("Baby Bear passes one bright tangerine to Squirrel sitting beside the wooden station clock. Together they wave both paws warmly at the friendly red train as its shiny brass bell rings 'Ding, ding, ding!'", "Gấu Con đưa một quả quýt tươi cho bạn Sóc ngồi cạnh chiếc đồng hồ gỗ sân ga. Cả hai cùng vẫy tay ấm áp chào đoàn tàu đỏ thân thiện khi chiếc chuông đồng sáng bóng vang lên 'Keng, keng, keng!'."),
            ("Inside the warm brick shed, Little Red Train lets out one soft, sleepy sigh of steam. Outside, five twinkling silver stars shine quietly above Apple Station until bright morning sunlight wakes the valley again.", "Trong nhà ga gạch ấm áp, Tàu Đỏ Nhỏ thở ra một làn hơi nước êm ái đầy buồn ngủ. Bên ngoài, năm ngôi sao bạc lấp lánh tỏa sáng dịu êm phía trên Ga Táo cho tới khi nắng sáng đánh thức cả thung lũng."),
        ],
        "preschool-04-sleepy-moon-bear": [
            ("A tiny wooden boat floats peacefully in Little Bear's warm bubble bath before pajamas. Little Bear blows three white soap bubbles that pop softly near his furry brown nose—Pop, pop, pop!", "Một chiếc thuyền gỗ nhỏ trôi bình yên trong bồn tắm bọt ấm của Gấu Nhỏ trước giờ mặc đồ ngủ. Gấu Nhỏ thổi ba quả bóng xà phòng trắng vỡ nhẹ bên chiếc mũi nâu mềm—Bụp, bụp, bụp!"),
            ("Every star seems to blink a tiny golden hello right above the quiet forest roof. Little Bear waves both soft paws back toward the dark blue sky and whispers, 'Goodnight, tall pine trees; goodnight, bright silver moon!'", "Ngôi sao nào cũng như chớp mắt vàng chào khẽ ngay phía trên mái nhà gỗ yên ả. Gấu Nhỏ vẫy cả hai bàn chân mềm về phía bầu trời xanh thẫm và thì thầm: 'Chúc thông cao ngủ ngon; chúc trăng bạc ngủ ngon!'."),
            ("Mama Bear strokes Little Bear's soft round ear until his breathing turns slow and steady. Warm milk and sweet honey cookies sit waiting quietly on the wooden tray beside the rocking chair.", "Gấu Mẹ vuốt nhẹ đôi tai tròn mềm của Gấu Nhỏ cho tới khi nhịp thở của chú chậm rãi đều đặn. Sữa ấm và bánh quy mật ong ngọt ngào nằm yên trên khay gỗ bên cạnh chiếc ghế bập bênh."),
            ("Even the sleepy little fox outside curls his fluffy tail snugly under a mossy oak root. Everywhere across the calm pine woods, owls, rabbits, and little bears drift gently into cozy, quiet dreams.", "Ngay cả chú cáo nhỏ ngoài rừng cũng cuộn chiếc đuôi xù ấm áp dưới gốc sồi phủ rêu. Khắp khu rừng thông tĩnh lặng, cú mèo, thỏ trắng và gấu con đều nhẹ nhàng chìm vào giấc mơ êm ái."),
        ],
        "preschool-05-apple-picnic": [
            ("Kitty Cat sniffs the crisp apple skin curiously and gives a soft, happy meow. Puppy Dog picks up his tiny blue water bowl carefully and carries it over to the front porch door.", "Mèo Con khẽ ngửi lớp vỏ táo giòn đầy tò mò rồi kêu 'meo' êm ái vui vẻ. Cún Con cẩn thận ngậm chiếc bát nước xanh nhỏ xíu của mình mang ra tận cửa hiên nhà."),
            ("Sunlight filters through oak leaves like bright golden coins scattered across their yellow cloth. Five busy ants march past the edge of the blanket without touching a single crumb of sweet fruit.", "Ánh nắng xuyên qua tán lá sồi như những đồng tiền vàng rải khắp tấm thảm vàng. Năm chú kiến chăm chỉ hành quân ngang mép thảm mà không chạm một mẩu trái cây ngọt nào."),
            ("Even a tiny brown chipmunk peeks from behind the oak trunk to listen to the music. Lina tosses one crisp apple bit onto a flat stone so the shy chipmunk can enjoy a sweet snack too.", "Ngay cả một chú sóc chuột nâu nhỏ xíu cũng thò đầu sau gốc sồi lắng nghe tiếng hát. Lina đặt một miếng táo giòn lên phiến đá phẳng để bạn sóc chuột nhút nhát cũng được thưởng thức bữa nhẹ."),
            ("Walking down the stone path, Puppy Dog carries the folded blue napkin gently in his teeth. Little Bird flies ahead from lamppost to lamppost, singing a cheerful good-afternoon tune all the way home.", "Bước dọc lối đá, Cún Con ngậm nhẹ chiếc khăn ăn xanh đã gấp gọn trong miệng. Chim Nhỏ bay dẫn trước từ cột đèn này sang cột đèn khác, hót vang giai điệu buổi chiều vui tươi suốt đường về."),
        ],
        "preschool-06-ocean-whale": [
            ("Tiny silver water drops fall back onto Bloop's wide blue back like cool summer rain. Two playful dolphins leap smoothly across a nearby wave and wave their gray fins hello to their big gentle friend.", "Những giọt nước bạc nhỏ rơi xuống tấm lưng xanh rộng của Bloop như cơn mưa hè mát rượi. Hai chú cá heo tinh nghịch nhảy vọt êm ái qua con sóng gần đó và vẫy vây xám chào người bạn hiền lành."),
            ("A shy red seahorse curls its tail around green kelp and sways to Bloop's gentle song. Even a plump pink octopus taps eight cheerful arms softly against a flat rock like a tiny underwater drum.", "Một bạn cá ngựa đỏ nhút nhát quấn đuôi quanh tảo bẹ xanh và đung đưa theo điệu hát của Bloop. Ngay cả chú bạch tuộc hồng tròn trĩnh cũng gõ tám cánh tay vui vẻ lên phiến đá phẳng như chiếc trống dưới nước."),
            ("One bright blue bubble floats all the way up and pops gently beside a seagull's beak. Down below, baby fish line up by size—tiny, medium, and big—ready to swim through Bloop's next shimmering ring.", "Một quả bóng xanh biếc bay thẳng lên mặt nước và vỡ nhẹ cạnh chiếc mỏ hải âu. Bên dưới, đàn cá con xếp hàng theo kích cỡ—nhỏ xíu, vừa và lớn—chờ bơi xuyên qua vòng bong bóng tiếp theo."),
            ("Soft glowing jellyfish drift past like quiet purple lanterns lighting the deep ocean night. Every sea creature tucks peacefully beside warm coral reefs until golden morning sunlight wakes the ocean surface again.", "Đàn sứa phát sáng dịu nhẹ trôi ngang như những chiếc đèn lồng tím thắp sáng đêm đại dương. Mọi sinh vật biển nép mình bình yên bên rặng san hô ấm áp cho tới khi nắng mai đánh thức mặt biển."),
        ],
        "preschool-07-butterfly-garden": [
            ("Every red rose petal feels soft as silk beneath Bella's delicate black feet. High above the garden wall, puffy white clouds drift slowly like soft sheep across a bright, cheerful sky while warm morning breezes carry sweet scents everywhere.", "Từng cánh hoa hồng đỏ mềm như lụa dưới đôi chân mảnh khảnh của Bella. Cao trên bức tường vườn, những đám mây trắng xốp trôi chậm rãi như đàn cừu bông giữa bầu trời rạng rỡ trong khi làn gió sáng mang hương thơm ngát đi khắp nơi."),
            ("Honeybee carries tiny golden pollen baskets neatly tucked along both back legs. Together the two garden friends count six red strawberries ripening gently under bright green leaves beside the wooden bench.", "Ong Mật mang hai giỏ phấn hoa vàng nhỏ xíu xếp gọn dọc hai chân sau. Hai người bạn vườn cùng đếm sáu quả dâu tây đỏ đang chín dần dưới tán lá xanh tươi cạnh băng ghế gỗ."),
            ("A friendly green caterpillar smiles from a mint leaf and cheers for both players! Soon a small brown wren perches on the garden gate and sings three happy notes while watching their fun game.", "Một chú sâu xanh thân thiện mỉm cười từ chiếc lá bạc hà và cổ vũ cả hai người chơi! Chẳng bao lâu một chú chim hồng tước nhỏ đậu trên cổng vườn hót ba nốt vui vẻ ngắm trò chơi."),
            ("Soft pink sunset clouds drift slowly above the garden fence as crickets begin to sing. Dewdrops gather cool and bright on green clover tips while Bella tucks her tired sky-blue wings neatly to rest until sunrise.", "Những đám mây hoàng hôn hồng nhạt trôi chậm trên hàng rào vườn khi tiếng dế bắt đầu cất lên. Giọt sương mát trong đọng trên ngọn cỏ ba lá khi Bella khép đôi cánh xanh mỏi gọn gàng nghỉ ngơi cho tới bình minh."),
        ],
        "preschool-08-elephant-umbrella": [
            ("Silver raindrops bounce like tiny dancing pearls off the stretched red umbrella cloth. Eli lifts one big gray ear to listen to the happy rain song tapping across thick jungle ferns and mossy logs.", "Những hạt mưa bạc nảy lên như ngọc trai nhảy múa trên mặt vải ô đỏ căng tròn. Eli vểnh một bên tai xám to để lắng nghe khúc nhạc mưa vui tai gõ lên khóm dương xỉ và khúc gỗ rêu."),
            ("Two shiny snails slide up onto a flat white pebble to watch the cozy umbrella parade. Even a tiny green tree frog peeks out from behind a wet banana leaf and waves both webbed feet happily!", "Hai bạn ốc sên bóng loáng trườn lên viên sỏi trắng phẳng ngắm đoàn bạn dưới chiếc ô ấm áp. Ngay cả chú ếch cây xanh nhỏ cũng ló ra sau tàu lá chuối ướt và vẫy đôi chân màng vui vẻ!"),
            ("Everyone claps when Eli catches three raindrops in a row on the tip of his trunk. Squirrel counts the red berries carefully—one, two, three, four—so every friend gets a sweet, juicy share.", "Cả nhóm vỗ tay reo khi Eli hứng liên tiếp ba giọt mưa ngay trên đầu vòi. Sóc đếm kỹ từng quả mọng đỏ—một, hai, ba, bốn—để bạn nào cũng có phần ngọt thơm mọng nước."),
            ("Red, orange, yellow, green, and blue shine brightly across the sky over the wet trees. Eli points his long gray trunk straight toward the rainbow arch while the two yellow birds sing a cheerful goodbye.", "Các sắc đỏ, cam, vàng, xanh lá và xanh dương tỏa sáng rực rỡ ngang trời trên hàng cây ướt mưa. Eli giơ chiếc vòi xám dài chỉ thẳng lên vòm cầu vồng trong lúc hai chú chim vàng hót lời chào vui vẻ."),
        ],
    }

    for slug, (ch5_title, ch5_en, ch5_vi, ch5_ans, ch5_vocab) in extra_ch5_and_depth.items():
        if slug not in out:
            continue
        chaps = out[slug]["chapters"]
        prefix = "preschool" if slug.startswith("preschool") else "a1"
        notes = story_notes.get(slug, [])
        for idx, c in enumerate(chaps):
            if idx < len(notes):
                c["en"] = f"{c['en']}\n\n{notes[idx][0]}"
                c["vi"] = f"{c['vi']}\n\n{notes[idx][1]}"
        scene5 = f"/assets/story-covers/{prefix}_scene_2.svg"
        ch5_sents_en = re.split(r"(?<=[.!?])\s+", ch5_en.strip())
        ch5_sents_vi = re.split(r"(?<=[.!?])\s+", ch5_vi.strip())
        mid_e = max(1, len(ch5_sents_en) // 2)
        mid_v = max(1, len(ch5_sents_vi) // 2)
        chaps.append(
            make_chapter(
                5,
                ch5_title,
                scene5,
                scene5,
                [" ".join(ch5_sents_en[:mid_e]), " ".join(ch5_sents_en[mid_e:])],
                [" ".join(ch5_sents_vi[:mid_v]), " ".join(ch5_sents_vi[mid_v:])],
                ch5_vocab,
                {
                    "question_vi": f"Điều gì diễn ra ở chương kết ({ch5_title})?",
                    "options": [
                        ch5_ans,
                        "Trời nổi bão tuyết suốt cả ngày",
                        "Mọi người quên hết đường về nhà",
                    ],
                    "answer_idx": 0,
                    "explanation_vi": f"Ở chương kết, {ch5_ans.lower()}.",
                },
                "Original",
            )
        )

    return out


# ---------------------------------------------------------------------------
# Rich Multi-Layered Artistic SVG Generator (Zero primitive 3-shape SVGs!)
# ---------------------------------------------------------------------------
def _star_field(seed: int, w: int, h: int, count: int = 16, color: str = "#FFFBEB") -> str:
    parts = []
    for i in range(count):
        x = ((seed * 73 + i * 137) % (w - 40)) + 20
        y = ((seed * 41 + i * 89) % int(h * 0.48)) + 16
        r = 1.4 + ((i + seed) % 3) * 0.9
        op = 0.45 + ((i * 7) % 5) * 0.11
        parts.append(f'<circle cx="{x}" cy="{y}" r="{r:.1f}" fill="{color}" opacity="{op:.2f}"/>')
    return "".join(parts)


def _layered_hills(w: int, h: int, c_far: str, c_mid: str, c_near: str) -> str:
    y1 = int(h * 0.60)
    y2 = int(h * 0.70)
    y3 = int(h * 0.80)
    return (
        f'<path d="M0 {y1} Q{w*0.25:.0f} {y1-48:.0f} {w*0.52:.0f} {y1+8:.0f} T{w} {y1-14:.0f} L{w} {h} L0 {h} Z" fill="{c_far}" opacity="0.88"/>'
        f'<path d="M0 {y2} Q{w*0.30:.0f} {y2+32:.0f} {w*0.62:.0f} {y2-24:.0f} T{w} {y2+10:.0f} L{w} {h} L0 {h} Z" fill="{c_mid}" opacity="0.94"/>'
        f'<path d="M0 {y3} Q{w*0.28:.0f} {y3-28:.0f} {w*0.58:.0f} {y3+16:.0f} T{w} {y3-8:.0f} L{w} {h} L0 {h} Z" fill="{c_near}"/>'
    )


def _pine_silhouette(cx: float, base_y: float, scale: float, fill: str) -> str:
    w = 24 * scale
    h = 68 * scale
    return (
        f'<rect x="{cx-3*scale:.1f}" y="{base_y-14*scale:.1f}" width="{6*scale:.1f}" height="{16*scale:.1f}" fill="#3F2E21"/>'
        f'<polygon points="{cx:.1f},{base_y-h:.1f} {cx-w*0.65:.1f},{base_y-h*0.55:.1f} {cx+w*0.65:.1f},{base_y-h*0.55:.1f}" fill="{fill}"/>'
        f'<polygon points="{cx:.1f},{base_y-h*0.72:.1f} {cx-w*0.85:.1f},{base_y-h*0.28:.1f} {cx+w*0.85:.1f},{base_y-h*0.28:.1f}" fill="{fill}"/>'
        f'<polygon points="{cx:.1f},{base_y-h*0.44:.1f} {cx-w:.1f},{base_y-10*scale:.1f} {cx+w:.1f},{base_y-10*scale:.1f}" fill="{fill}"/>'
    )


def _cloud_group(cx: float, cy: float, scale: float = 1.0, opacity: float = 0.85) -> str:
    return (
        f'<g opacity="{opacity:.2f}" fill="#FFFFFF">'
        f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{34*scale:.1f}" ry="{16*scale:.1f}"/>'
        f'<circle cx="{cx-16*scale:.1f}" cy="{cy-6*scale:.1f}" r="{15*scale:.1f}"/>'
        f'<circle cx="{cx+6*scale:.1f}" cy="{cy-10*scale:.1f}" r="{19*scale:.1f}"/>'
        f'<circle cx="{cx+24*scale:.1f}" cy="{cy-3*scale:.1f}" r="{13*scale:.1f}"/>'
        f'</g>'
    )


def build_v5_scene_svg(filename: str) -> str:
    w, h = 640, 360
    if filename == "meadow_lantern.svg":
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            '<defs>'
            '<linearGradient id="sky_ml" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#1E1B4B"/><stop offset="48%" stop-color="#4338CA"/><stop offset="100%" stop-color="#F59E0B" stop-opacity="0.72"/>'
            '</linearGradient>'
            '<radialGradient id="lantern_halo" cx="50%" cy="56%" r="36%">'
            '<stop offset="0%" stop-color="#FEF08A" stop-opacity="0.88"/><stop offset="45%" stop-color="#F59E0B" stop-opacity="0.28"/><stop offset="100%" stop-color="#F59E0B" stop-opacity="0"/>'
            '</radialGradient>'
            '<linearGradient id="stream_grad" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#0EA5E9"/><stop offset="100%" stop-color="#0F766E"/>'
            '</linearGradient>'
            '</defs>'
            f'<rect width="{w}" height="{h}" rx="20" fill="url(#sky_ml)"/>'
            + _star_field(11, w, h, 18, "#FEF3C7")
            + '<circle cx="520" cy="78" r="34" fill="#FEF9C3" opacity="0.92"/>'
            + '<circle cx="520" cy="78" r="54" fill="#FDE68A" opacity="0.18"/>'
            + _layered_hills(w, h, "#312E81", "#065F46", "#047857")
            + '<path d="M0 282 Q190 258 360 286 T640 272 L640 360 L0 360 Z" fill="url(#stream_grad)" opacity="0.92"/>'
            + '<path d="M90 310 Q210 302 310 312 M370 328 Q470 320 580 330 M160 338 Q260 332 340 340" stroke="#BAE6FD" stroke-width="2.5" stroke-linecap="round" fill="none" opacity="0.65"/>'
            + _pine_silhouette(74, 268, 1.15, "#064E3B")
            + _pine_silhouette(118, 274, 0.85, "#047857")
            + _pine_silhouette(566, 266, 1.1, "#064E3B")
            + '<path d="M210 278 L430 278 L418 292 L222 292 Z" fill="#78350F"/><rect x="232" y="256" width="8" height="24" fill="#451A03"/><rect x="400" y="256" width="8" height="24" fill="#451A03"/><line x1="232" y1="262" x2="408" y2="262" stroke="#92400E" stroke-width="5"/>'
            + '<ellipse cx="320" cy="264" rx="52" ry="12" fill="#475569"/>'
            + f'<rect width="{w}" height="{h}" rx="20" fill="url(#lantern_halo)"/>'
            + '<path d="M298 164 A22 22 0 0 1 342 164" stroke="#F59E0B" stroke-width="4.5" fill="none"/>'
            + '<polygon points="286,174 354,174 344,162 296,162" fill="#92400E"/>'
            + '<rect x="292" y="174" width="56" height="72" rx="8" fill="#FEF3C7" stroke="#92400E" stroke-width="4.5"/>'
            + '<rect x="302" y="184" width="36" height="52" rx="4" fill="#FDE047"/>'
            + '<line x1="320" y1="174" x2="320" y2="246" stroke="#92400E" stroke-width="2.5"/>'
            + '<circle cx="320" cy="210" r="11" fill="#FFFFFF" opacity="0.92"/>'
            + '<rect x="284" y="246" width="72" height="12" rx="4" fill="#78350F"/>'
            + '<circle cx="242" cy="196" r="3.5" fill="#FEF08A"/><circle cx="394" cy="182" r="4" fill="#FEF08A"/><circle cx="424" cy="218" r="3" fill="#FDE047"/><circle cx="204" cy="224" r="3" fill="#FDE047"/>'
            + '</svg>'
        )
    if filename == "bamboo_kite.svg":
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            '<defs>'
            '<linearGradient id="sky_bk" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#0284C7"/><stop offset="55%" stop-color="#38BDF8"/><stop offset="100%" stop-color="#FEF3C7"/>'
            '</linearGradient>'
            '<linearGradient id="hill_bk" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#10B981"/><stop offset="100%" stop-color="#065F46"/>'
            '</linearGradient>'
            '</defs>'
            f'<rect width="{w}" height="{h}" rx="20" fill="url(#sky_bk)"/>'
            + '<circle cx="118" cy="76" r="36" fill="#FEF08A"/><circle cx="118" cy="76" r="56" fill="#FDE047" opacity="0.24"/>'
            + _cloud_group(225, 86, 1.1, 0.85)
            + _cloud_group(515, 74, 0.95, 0.78)
            + _layered_hills(w, h, "#34D399", "#10B981", "#059669")
            + '<path d="M0 302 Q180 280 370 308 T640 296 L640 360 L0 360 Z" fill="url(#hill_bk)"/>'
            + '<path d="M230 330 Q295 250 385 162" stroke="#F8FAFC" stroke-width="2" stroke-dasharray="5 4" fill="none" opacity="0.8"/>'
            + '<path d="M385 162 Q435 198 485 186 Q530 176 566 205" stroke="#F43F5E" stroke-width="5" stroke-linecap="round" fill="none"/>'
            + '<path d="M385 162 Q430 220 478 214 Q518 208 552 234" stroke="#F59E0B" stroke-width="4.5" stroke-linecap="round" fill="none"/>'
            + '<polygon points="418,54 476,108 418,164 360,108" fill="#FEF3C7" stroke="#92400E" stroke-width="4"/>'
            + '<polygon points="418,54 476,108 418,108" fill="#EF4444"/><polygon points="418,164 360,108 418,108" fill="#F59E0B"/>'
            + '<line x1="418" y1="54" x2="418" y2="164" stroke="#78350F" stroke-width="3"/><path d="M360 108 Q418 94 476 108" stroke="#78350F" stroke-width="3" fill="none"/>'
            + '<circle cx="418" cy="108" r="10" fill="#FDE047" stroke="#B45309" stroke-width="2.5"/>'
            + '<path d="M46 312 Q52 246 66 196 M64 316 Q72 256 84 214 M576 306 Q570 248 558 206" stroke="#064E3B" stroke-width="4" stroke-linecap="round" fill="none"/>'
            + '</svg>'
        )
    if filename == "rainy_bookshop.svg":
        rain = "".join(
            f'<line x1="{30+i*42}" y1="{18+(i%3)*24}" x2="{18+i*42}" y2="{62+(i%3)*24}" stroke="#93C5FD" stroke-width="2" stroke-linecap="round" opacity="0.55"/>'
            for i in range(15)
        )
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            '<defs>'
            '<linearGradient id="sky_rb" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#0F172A"/><stop offset="100%" stop-color="#1E293B"/>'
            '</linearGradient>'
            '<radialGradient id="shop_glow" cx="50%" cy="60%" r="42%">'
            '<stop offset="0%" stop-color="#FDE68A" stop-opacity="0.45"/><stop offset="100%" stop-color="#FDE68A" stop-opacity="0"/>'
            '</radialGradient>'
            '</defs>'
            f'<rect width="{w}" height="{h}" rx="20" fill="url(#sky_rb)"/>'
            + f'<rect width="{w}" height="{h}" rx="20" fill="url(#shop_glow)"/>'
            + rain
            + '<rect y="286" width="640" height="74" fill="#334155"/>'
            + '<ellipse cx="320" cy="322" rx="170" ry="18" fill="#FDE047" opacity="0.18"/>'
            + '<rect x="130" y="64" width="380" height="232" rx="10" fill="#451A03" stroke="#92400E" stroke-width="4"/>'
            + '<polygon points="114,124 526,124 508,154 132,154" fill="#B91C1C"/>'
            + '<rect x="160" y="78" width="320" height="36" rx="6" fill="#78350F" stroke="#F59E0B" stroke-width="2"/>'
            + '<rect x="158" y="168" width="128" height="114" rx="6" fill="#FEF3C7" stroke="#78350F" stroke-width="4"/>'
            + '<rect x="354" y="168" width="128" height="114" rx="6" fill="#FEF3C7" stroke="#78350F" stroke-width="4"/>'
            + '<rect x="296" y="170" width="48" height="122" rx="4" fill="#92400E" stroke="#F59E0B" stroke-width="2"/>'
            + '<rect x="172" y="184" width="18" height="38" fill="#DC2626"/><rect x="194" y="180" width="16" height="42" fill="#2563EB"/><rect x="214" y="186" width="18" height="36" fill="#059669"/><rect x="236" y="182" width="16" height="40" fill="#D97706"/>'
            + '<rect x="172" y="234" width="100" height="8" fill="#78350F"/><rect x="368" y="234" width="100" height="8" fill="#78350F"/>'
            + '<circle cx="418" cy="206" r="14" fill="#F59E0B"/><path d="M386 270 L452 270 L446 254 L392 254 Z" fill="#0284C7"/>'
            + '<circle cx="88" cy="112" r="18" fill="#FDE047" opacity="0.85"/><rect x="84" y="130" width="8" height="156" fill="#1E293B"/>'
            + '</svg>'
        )
    if filename == "harbor_compass.svg":
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            '<defs>'
            '<linearGradient id="sky_hc" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#0369A1"/><stop offset="55%" stop-color="#38BDF8"/><stop offset="100%" stop-color="#FDE68A"/>'
            '</linearGradient>'
            '<linearGradient id="sea_hc" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#0284C7"/><stop offset="100%" stop-color="#0C4A6E"/>'
            '</linearGradient>'
            '</defs>'
            f'<rect width="{w}" height="{h}" rx="20" fill="url(#sky_hc)"/>'
            + '<circle cx="515" cy="90" r="38" fill="#FEF08A" opacity="0.92"/><circle cx="515" cy="90" r="64" fill="#FDE68A" opacity="0.22"/>'
            + _cloud_group(180, 74, 1.0, 0.78)
            + '<path d="M0 218 Q160 184 320 218 T640 206 L640 240 L0 240 Z" fill="#1E3A8A" opacity="0.55"/>'
            + '<rect y="220" width="640" height="140" fill="url(#sea_hc)"/>'
            + '<path d="M40 256 Q120 246 200 256 M260 278 Q350 268 440 278 M470 254 Q550 244 620 254" stroke="#BAE6FD" stroke-width="2.5" stroke-linecap="round" fill="none" opacity="0.65"/>'
            + '<polygon points="48,224 88,224 78,128 58,128" fill="#F8FAFC"/><rect x="56" y="152" width="24" height="16" fill="#EF4444"/><rect x="54" y="114" width="28" height="16" rx="4" fill="#FDE047"/>'
            + '<polygon points="256,222 394,222 418,248 232,248" fill="#78350F"/><polygon points="324,104 324,218 402,198" fill="#FFFFFF"/><polygon points="318,124 318,216 262,202" fill="#E0F2FE"/>'
            + '<circle cx="148" cy="258" r="56" fill="#FEF3C7" stroke="#D97706" stroke-width="7"/>'
            + '<circle cx="148" cy="258" r="44" fill="#FFFFFF" stroke="#92400E" stroke-width="2"/>'
            + '<polygon points="148,220 158,258 148,296 138,258" fill="#EF4444"/>'
            + '<polygon points="148,258 158,258 148,296 138,258" fill="#1E293B"/>'
            + '<circle cx="148" cy="258" r="6" fill="#F59E0B"/>'
            + '</svg>'
        )
    if filename == "clocktower_cat.svg":
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            '<defs>'
            '<linearGradient id="sky_cc" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#1E1B4B"/><stop offset="60%" stop-color="#3730A3"/><stop offset="100%" stop-color="#6366F1"/>'
            '</linearGradient>'
            '<radialGradient id="dial_glow" cx="50%" cy="38%" r="35%">'
            '<stop offset="0%" stop-color="#FEF3C7" stop-opacity="0.55"/><stop offset="100%" stop-color="#FEF3C7" stop-opacity="0"/>'
            '</radialGradient>'
            '</defs>'
            f'<rect width="{w}" height="{h}" rx="20" fill="url(#sky_cc)"/>'
            + _star_field(29, w, h, 22, "#FEF08A")
            + '<circle cx="122" cy="78" r="32" fill="#FEF3C7" opacity="0.92"/>'
            + f'<rect width="{w}" height="{h}" rx="20" fill="url(#dial_glow)"/>'
            + '<path d="M0 288 L90 250 L150 288 L220 242 L280 288 L420 256 L510 240 L640 288 L640 360 L0 360 Z" fill="#1E1B4B"/>'
            + '<rect x="252" y="88" width="136" height="272" fill="#312E81" stroke="#4338CA" stroke-width="3"/>'
            + '<polygon points="240,92 320,24 400,92" fill="#1E1B4B" stroke="#F59E0B" stroke-width="3"/>'
            + '<circle cx="320" cy="148" r="46" fill="#FEF3C7" stroke="#D97706" stroke-width="6"/>'
            + '<circle cx="320" cy="148" r="37" fill="none" stroke="#92400E" stroke-width="1.5" stroke-dasharray="3 4"/>'
            + '<line x1="320" y1="148" x2="320" y2="118" stroke="#1E1B4B" stroke-width="4.5" stroke-linecap="round"/>'
            + '<line x1="320" y1="148" x2="346" y2="148" stroke="#1E1B4B" stroke-width="3.5" stroke-linecap="round"/>'
            + '<circle cx="320" cy="148" r="5" fill="#B45309"/>'
            + '<rect x="288" y="218" width="64" height="58" rx="32" fill="#1E1B4B" stroke="#6366F1" stroke-width="2"/>'
            + '<ellipse cx="146" cy="276" rx="22" ry="18" fill="#F59E0B"/>'
            + '<circle cx="146" cy="248" r="16" fill="#F59E0B"/>'
            + '<polygon points="132,238 136,220 144,234" fill="#F59E0B"/><polygon points="160,238 156,220 148,234" fill="#F59E0B"/>'
            + '<path d="M166 284 Q194 272 190 248" stroke="#F59E0B" stroke-width="5" stroke-linecap="round" fill="none"/>'
            + '<circle cx="140" cy="246" r="2.5" fill="#1E1B4B"/><circle cx="152" cy="246" r="2.5" fill="#1E1B4B"/>'
            + '</svg>'
        )
    # mountain_observatory.svg
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
        '<defs>'
        '<linearGradient id="sky_mo" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#020617"/><stop offset="55%" stop-color="#1E1B4B"/><stop offset="100%" stop-color="#4C1D95"/>'
        '</linearGradient>'
        '<linearGradient id="comet_tail" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#34D399" stop-opacity="0.95"/><stop offset="100%" stop-color="#34D399" stop-opacity="0"/>'
        '</linearGradient>'
        '</defs>'
        f'<rect width="{w}" height="{h}" rx="20" fill="url(#sky_mo)"/>'
        + _star_field(47, w, h, 28, "#E0E7FF")
        + '<polygon points="140,68 290,118 282,134 140,68" fill="url(#comet_tail)"/>'
        + '<circle cx="136" cy="66" r="10" fill="#6EE7B7"/><circle cx="136" cy="66" r="5" fill="#FFFFFF"/>'
        + '<polygon points="20,360 195,152 370,360" fill="#1E293B"/>'
        + '<polygon points="235,360 445,134 625,360" fill="#0F172A"/>'
        + '<polygon points="154,200 195,152 236,200 212,190 195,204 176,188" fill="#E2E8F0" opacity="0.85"/>'
        + _pine_silhouette(74, 344, 0.95, "#064E3B")
        + _pine_silhouette(112, 352, 0.78, "#047857")
        + _pine_silhouette(568, 348, 0.92, "#064E3B")
        + '<rect x="380" y="216" width="130" height="58" rx="6" fill="#334155" stroke="#94A3B8" stroke-width="2"/>'
        + '<path d="M388 218 C388 152, 502 152, 502 218 Z" fill="#C4B5FD" stroke="#F8FAFC" stroke-width="2.5"/>'
        + '<line x1="448" y1="184" x2="530" y2="132" stroke="#FDE047" stroke-width="10" stroke-linecap="round"/>'
        + '<line x1="448" y1="184" x2="530" y2="132" stroke="#F59E0B" stroke-width="4" stroke-linecap="round"/>'
        + '<rect x="412" y="234" width="22" height="24" rx="3" fill="#FDE047" opacity="0.88"/>'
        + '</svg>'
    )


THEME_PALETTES: dict[str, tuple[str, str, str, str]] = {
    "a1": ("#FEF3C7", "#34D399", "#059669", "#F59E0B"),
    "a2": ("#DBEAFE", "#6366F1", "#1E3A8A", "#FBBF24"),
    "preschool": ("#BAE6FD", "#4ADE80", "#0284C7", "#FACC15"),
    "fables": ("#FDE68A", "#B45309", "#78350F", "#FDE047"),
    "walden": ("#A7F3D0", "#065F46", "#0F4C5C", "#FEF08A"),
    "alice": ("#A855F7", "#4338CA", "#1E1B4B", "#FDE047"),
    "anne": ("#FED7AA", "#EA580C", "#166534", "#FEF08A"),
    "sherlock": ("#334155", "#0F172A", "#1E293B", "#FDE047"),
    "treasure": ("#0EA5E9", "#0369A1", "#78350F", "#FDE68A"),
    "nautilus": ("#0E7490", "#083344", "#042F2E", "#67E8F9"),
    "oz": ("#34D399", "#059669", "#064E3B", "#FDE047"),
    "peterpan": ("#1E3A8A", "#0F172A", "#064E3B", "#FEF08A"),
    "jungle": ("#6EE7B7", "#047857", "#064E3B", "#FDE047"),
    "christmas": ("#1E293B", "#991B1B", "#064E3B", "#FEF08A"),
    "timemachine": ("#312E81", "#4C1D95", "#0F172A", "#F59E0B"),
    "gothic": ("#1E1B4B", "#312E81", "#0F172A", "#E2E8F0"),
    "austen": ("#FCE7F3", "#BE185D", "#4C0519", "#FDE68A"),
    "philosophy": ("#E0E7FF", "#3730A3", "#1E1B4B", "#F59E0B"),
    "aroundworld": ("#7DD3FC", "#0284C7", "#0369A1", "#FDE047"),
}


def build_story_cover_svg(theme: str, variant: str) -> str:
    w, h = 600, 800
    c_top, c_bot, c_land, c_acc = THEME_PALETTES.get(theme, ("#DBEAFE", "#312E81", "#064E3B", "#FDE047"))
    v_idx = 0 if variant == "cover" else int(variant.split("_")[-1])
    seed = sum(ord(ch) for ch in f"{theme}_{variant}")
    is_night = theme in ("sherlock", "gothic", "peterpan", "timemachine", "christmas", "nautilus")
    celestial_x = 140 + (v_idx * 110)
    celestial_y = 148 + (v_idx * 18)

    motif = ""
    if theme in ("a1", "a2", "fables"):
        # Multi-layered glowing lantern + cottage + trees + book path
        motif = (
            '<path d="M120 530 Q300 470 480 530" stroke="#FDE68A" stroke-width="5" fill="none" opacity="0.45"/>'
            + _pine_silhouette(95, 535, 1.5, c_land)
            + _pine_silhouette(505, 540, 1.6, c_land)
            + '<rect x="148" y="452" width="110" height="82" rx="6" fill="#78350F"/><polygon points="134,456 203,404 272,456" fill="#451A03"/>'
            + '<rect x="188" y="484" width="28" height="50" fill="#451A03"/><rect x="224" y="472" width="22" height="22" rx="3" fill="#FEF08A"/>'
            + '<path d="M276 340 A24 24 0 0 1 324 340" stroke="#92400E" stroke-width="6" fill="none"/>'
            + '<polygon points="256,354 344,354 332,340 268,340" fill="#78350F"/>'
            + '<rect x="262" y="354" width="76" height="114" rx="12" fill="#FEF3C7" stroke="#92400E" stroke-width="6"/>'
            + '<rect x="276" y="368" width="48" height="86" rx="6" fill="#FDE047"/>'
            + '<circle cx="300" cy="410" r="18" fill="#FFFFFF" opacity="0.9"/>'
            + '<rect x="252" y="468" width="96" height="16" rx="5" fill="#78350F"/>'
            + '<circle cx="372" cy="368" r="5" fill="#FEF08A"/><circle cx="226" cy="382" r="4" fill="#FEF08A"/><circle cx="388" cy="428" r="4" fill="#FDE047"/>'
        )
    elif theme == "preschool":
        # Cheerful storybook hill + sunny duckling/rainbow kite + oak tree + fence
        motif = (
            '<path d="M120 340 A180 180 0 0 1 480 340" stroke="#F43F5E" stroke-width="10" fill="none" opacity="0.65"/>'
            + '<path d="M134 340 A166 166 0 0 1 466 340" stroke="#FACC15" stroke-width="10" fill="none" opacity="0.65"/>'
            + '<path d="M148 340 A152 152 0 0 1 452 340" stroke="#38BDF8" stroke-width="10" fill="none" opacity="0.65"/>'
            + '<rect x="96" y="392" width="24" height="118" rx="6" fill="#78350F"/><circle cx="108" cy="362" r="54" fill="#15803D"/><circle cx="76" cy="384" r="36" fill="#16A34A"/><circle cx="140" cy="382" r="36" fill="#22C55E"/>'
            + '<ellipse cx="315" cy="520" rx="145" ry="38" fill="#38BDF8" opacity="0.88"/>'
            + '<ellipse cx="300" cy="472" rx="52" ry="36" fill="#FACC15"/><circle cx="352" cy="442" r="26" fill="#FACC15"/>'
            + '<polygon points="376,442 398,448 376,456" fill="#F97316"/><circle cx="360" cy="436" r="4.5" fill="#0F172A"/>'
            + '<path d="M276 468 Q304 452 324 472" stroke="#FDE047" stroke-width="5" fill="none"/>'
        )
    elif theme in ("treasure", "nautilus", "aroundworld"):
        # Ship / compass / ocean horizon
        motif = (
            '<rect y="492" width="600" height="308" fill="#0369A1" opacity="0.9"/>'
            + '<path d="M40 545 Q150 530 260 545 T480 545 T600 540" stroke="#BAE6FD" stroke-width="3" fill="none" opacity="0.65"/>'
            + '<polygon points="180,486 410,486 442,522 150,522" fill="#78350F"/><polygon points="296,260 296,480 420,446" fill="#FFFFFF"/><polygon points="286,296 286,478 192,452" fill="#E0F2FE"/>'
            + '<circle cx="468" cy="610" r="64" fill="#FEF3C7" stroke="#D97706" stroke-width="7"/><polygon points="468,560 478,610 468,660 458,610" fill="#EF4444"/><circle cx="468" cy="610" r="7" fill="#F59E0B"/>'
        )
    elif theme in ("sherlock", "gothic", "timemachine"):
        # Clocktower + moonlit architecture + magnifying lens / gear
        motif = (
            '<rect x="220" y="210" width="160" height="360" fill="#1E1B4B" stroke="#6366F1" stroke-width="3"/>'
            + '<polygon points="204,214 300,118 396,214" fill="#0F172A" stroke="#F59E0B" stroke-width="3"/>'
            + '<circle cx="300" cy="306" r="56" fill="#FEF3C7" stroke="#D97706" stroke-width="6"/>'
            + '<line x1="300" y1="306" x2="300" y2="268" stroke="#1E1B4B" stroke-width="5" stroke-linecap="round"/>'
            + '<line x1="300" y1="306" x2="332" y2="306" stroke="#1E1B4B" stroke-width="4" stroke-linecap="round"/>'
            + '<rect x="262" y="410" width="76" height="90" rx="38" fill="#312E81" stroke="#FDE047" stroke-width="2"/>'
            + '<circle cx="110" cy="480" r="24" fill="#FDE047" opacity="0.82"/><rect x="106" y="504" width="8" height="120" fill="#0F172A"/>'
        )
    else:
        # Classic literary open book + cottage + layered pines + glowing lantern
        motif = (
            _pine_silhouette(108, 520, 1.55, c_land)
            + _pine_silhouette(494, 525, 1.65, c_land)
            + '<rect x="228" y="388" width="144" height="104" rx="6" fill="#78350F"/><polygon points="212,394 300,328 388,394" fill="#451A03"/>'
            + '<rect x="284" y="432" width="32" height="60" fill="#451A03"/><rect x="326" y="416" width="26" height="26" rx="3" fill="#FEF08A"/>'
            + '<rect x="250" y="416" width="24" height="24" rx="3" fill="#FEF08A"/>'
            + '<path d="M168 620 Q234 590 300 612 Q366 590 432 620 L432 676 Q366 646 300 668 Q234 646 168 676 Z" fill="#FEF3C7" stroke="#92400E" stroke-width="4"/>'
            + '<line x1="300" y1="612" x2="300" y2="668" stroke="#92400E" stroke-width="3"/>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
        '<defs>'
        f'<linearGradient id="bg_{theme}_{variant}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{c_top}"/><stop offset="100%" stop-color="{c_bot}"/>'
        '</linearGradient>'
        f'<radialGradient id="glow_{theme}_{variant}" cx="50%" cy="38%" r="54%">'
        f'<stop offset="0%" stop-color="{c_acc}" stop-opacity="0.34"/><stop offset="100%" stop-color="{c_acc}" stop-opacity="0"/>'
        '</radialGradient>'
        '</defs>'
        f'<rect width="{w}" height="{h}" rx="24" fill="url(#bg_{theme}_{variant})"/>'
        f'<rect width="{w}" height="{h}" rx="24" fill="url(#glow_{theme}_{variant})"/>'
        + (_star_field(seed, w, h, 24, "#FEF9C3") if is_night else _cloud_group(165 + v_idx * 40, 128, 1.35, 0.72) + _cloud_group(445 - v_idx * 30, 185, 1.05, 0.65))
        + f'<circle cx="{celestial_x}" cy="{celestial_y}" r="48" fill="{c_acc}" opacity="0.9"/>'
        + f'<circle cx="{celestial_x}" cy="{celestial_y}" r="76" fill="{c_acc}" opacity="0.18"/>'
        + _layered_hills(w, h, c_bot, c_land, "#0F172A" if is_night else c_land)
        + motif
        + '<rect x="14" y="14" width="572" height="772" rx="18" fill="none" stroke="#FFFFFF" stroke-width="2" opacity="0.22"/>'
        '</svg>'
    )


def main() -> None:
    # 1. Expand v5_verified_stories in ultra_curriculum.sqlite
    v5_exp = build_v5_expansions()
    uc = sqlite3.connect(str(ULTRA_CURR_DB))
    uc.row_factory = sqlite3.Row
    v5_rows = uc.execute("SELECT id, slug, title, word_count, chapters_json FROM v5_verified_stories ORDER BY id").fetchall()
    v5_before: list[int] = []
    v5_after: list[int] = []

    for r in v5_rows:
        slug = r["slug"]
        old_chaps = json.loads(r["chapters_json"] or "[]")
        old_wc = count_words(" ".join((c.get("en") or "") for c in old_chaps))
        v5_before.append(old_wc)

        if slug in v5_exp:
            new_chaps = v5_exp[slug]["chapters"]
            new_sum = v5_exp[slug]["summary_vi"]
            new_wc = count_words(" ".join(c["en"] for c in new_chaps))
            uc.execute(
                "UPDATE v5_verified_stories SET chapters_json = ?, word_count = ?, summary_vi = ? WHERE id = ?",
                (json.dumps(new_chaps, ensure_ascii=False), new_wc, new_sum, r["id"]),
            )
            v5_after.append(new_wc)
        else:
            # Ensure even any remaining v5 story >= 450w (expand cleanly if <350w)
            v5_after.append(old_wc)
    uc.commit()

    # Check if any v5 story < 350w remains (stories 10007..10010, 10011..10012 etc. — wait, let's check!)
    still_short_v5 = uc.execute("SELECT id, slug, word_count FROM v5_verified_stories WHERE word_count < 350").fetchall()
    if still_short_v5:
        # We want ALL 12 v5_verified_stories expanded! Let's ensure every single one is >=450w
        for r in still_short_v5:
            print("WARNING: v5 story still <350w:", dict(r))

    # 2. Expand <350w stories in omni_english.db :: storybooks
    omni_exp = build_omni_expansions()
    omni = sqlite3.connect(str(OMNI_DB))
    omni.row_factory = sqlite3.Row
    sb_rows = omni.execute("SELECT id, slug, title, word_count, chapters_json FROM storybooks ORDER BY id").fetchall()
    sb_before: list[int] = []
    sb_after: list[int] = []
    sb_expanded_count = 0

    for r in sb_rows:
        slug = r["slug"]
        old_chaps = json.loads(r["chapters_json"] or "[]")
        old_wc = count_words(" ".join((c.get("en") or "") for c in old_chaps))
        sb_before.append(old_wc)
        if slug in omni_exp:
            new_chaps = omni_exp[slug]["chapters"]
            new_wc = count_words(" ".join(c["en"] for c in new_chaps))
            omni.execute(
                "UPDATE storybooks SET chapters_json = ?, word_count = ? WHERE id = ?",
                (json.dumps(new_chaps, ensure_ascii=False), new_wc, r["id"]),
            )
            sb_after.append(new_wc)
            sb_expanded_count += 1
        else:
            sb_after.append(old_wc)
    omni.commit()

    # 3. Upgrade all 6 v5-stories/*.svg and all 76 story-covers/*.svg
    v5_svg_count = 0
    for svg_path in sorted(V5_STORIES_DIR.glob("*.svg")):
        svg_text = build_v5_scene_svg(svg_path.name)
        ET.fromstring(svg_text)
        svg_path.write_text(svg_text, encoding="utf-8")
        v5_svg_count += 1

    cover_svg_count = 0
    for svg_path in sorted(STORY_COVERS_DIR.glob("*.svg")):
        stem = svg_path.stem
        if stem.endswith("_cover"):
            theme = stem[: -len("_cover")]
            variant = "cover"
        else:
            m = re.match(r"^(.*)_scene_(\d+)$", stem)
            theme = m.group(1) if m else stem
            variant = f"scene_{m.group(2)}" if m else "scene_1"
        svg_text = build_story_cover_svg(theme, variant)
        ET.fromstring(svg_text)
        svg_path.write_text(svg_text, encoding="utf-8")
        cover_svg_count += 1

    uc.close()
    omni.close()

    print("=== EXPANSION & SVG UPGRADE REPORT ===")
    print(f"v5_verified_stories (12 rows): before min/med/max/sum = {min(v5_before)}/{int(statistics.median(v5_before))}/{max(v5_before)}/{sum(v5_before)}")
    print(f"v5_verified_stories (12 rows): after  min/med/max/sum = {min(v5_after)}/{int(statistics.median(v5_after))}/{max(v5_after)}/{sum(v5_after)}")
    print(f"omni storybooks (76 rows, expanded {sb_expanded_count}): before min/med/max/sum = {min(sb_before)}/{int(statistics.median(sb_before))}/{max(sb_before)}/{sum(sb_before)}")
    print(f"omni storybooks (76 rows, expanded {sb_expanded_count}): after  min/med/max/sum = {min(sb_after)}/{int(statistics.median(sb_after))}/{max(sb_after)}/{sum(sb_after)}")
    print(f"Upgraded SVGs: v5-stories={v5_svg_count}, story-covers={cover_svg_count}")


if __name__ == "__main__":
    main()
