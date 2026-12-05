# -*- coding: utf-8 -*-
"""
AetherOmni v21 Mega Content Builder
Populates topic-authentic Preschool (20 themes) & K-12 (Grades 1-12, extra-deep Grade 12)
study docs, readings, listenings, speakings, grammar lessons, multi-format questions,
and 3 real-data playable game tables (game_sentences, game_collocations, game_spelling_traps).
Zero user tables stored in omni_english.db; runs VACUUM and verifies final DB size < 92 MB.
"""

import json
import os
import random
import re
import sqlite3
import sys

DB_PATH = r"E:\OmniEnglish_AI\data\omni_english.db"
RNG = random.Random(20261202)


def jdumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def clean_vi_meaning(raw: str, max_len: int = 75) -> str:
    if not raw:
        return ""
    s = raw.strip()
    if "Từ bẫy" in s:
        return ""
    # Remove parenthetical tags at start if overly noisy, keep concise 1-2 senses
    parts = [p.strip() for p in re.split(r"[;|]", s) if p.strip()]
    out = "; ".join(parts[:2]) if parts else s
    if len(out) > max_len:
        cut = out[:max_len].rsplit(",", 1)[0].rsplit(" ", 1)[0].strip(" ;,")
        out = cut if len(cut) >= 12 else out[:max_len].strip()
    return out


class VocabLookup:
    """Fast in-memory dictionary built from existing vocab table (excluding ielts_trap placeholders)."""

    def __init__(self, conn: sqlite3.Connection):
        self.by_word = {}
        self.ipa_by_word = {}
        self.pos_priority = {
            "noun": 1, "verb": 2, "adjective": 3, "adverb": 4,
            "common": 5, "preposition": 6, "pronoun": 7, "conjunction": 8,
            "determiner": 9, "number": 10, "phrasal_verb": 11, "idiom": 12,
        }
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT word, ipa_uk, pos, meaning_vi, cefr FROM vocab"
        ).fetchall()
        for word, ipa_uk, pos, meaning_vi, cefr in rows:
            lw = (word or "").strip().lower()
            if not lw:
                continue
            if ipa_uk and lw not in self.ipa_by_word:
                self.ipa_by_word[lw] = ipa_uk.strip()
            if pos == "ielts_trap" or not meaning_vi or "Từ bẫy" in meaning_vi:
                continue
            prio = self.pos_priority.get(pos, 20)
            cleaned = clean_vi_meaning(meaning_vi)
            if not cleaned:
                continue
            prev = self.by_word.get(lw)
            if prev is None or prio < prev[0]:
                self.by_word[lw] = (prio, ipa_uk or "", pos or "noun", cleaned, cefr or "A2")

    def get(self, word: str, fallback_ipa: str = "", fallback_pos: str = "noun", fallback_vi: str = ""):
        lw = word.strip().lower()
        rec = self.by_word.get(lw)
        if rec:
            _, ipa, pos, vi, cefr = rec
            return {
                "ipa": ipa or self.ipa_by_word.get(lw, fallback_ipa) or fallback_ipa,
                "pos": pos if pos != "common" else fallback_pos,
                "meaning_vi": vi or fallback_vi,
                "cefr": cefr,
            }
        return {
            "ipa": self.ipa_by_word.get(lw, fallback_ipa) or fallback_ipa,
            "pos": fallback_pos,
            "meaning_vi": fallback_vi,
            "cefr": "A2",
        }


# Curated fallback IPA & meanings for multi-word / specialized preschool & K12 words
CURATED_WORD_META = {
    "wake up": ("/weɪk ʌp/", "verb", "thức dậy"),
    "get up": ("/ɡet ʌp/", "verb", "ra khỏi giường"),
    "fire truck": ("/ˈfaɪə trʌk/", "noun", "xe cứu hỏa"),
    "police car": ("/pəˈliːs kɑːr/", "noun", "xe cảnh sát"),
    "traffic light": ("/ˈtræfɪk laɪt/", "noun", "đèn giao thông"),
    "ice cream": ("/ˈaɪs kriːm/", "noun", "kem"),
    "sweet potato": ("/ˌswiːt pəˈteɪtəʊ/", "noun", "khoai lang"),
    "t-shirt": ("/ˈtiː ʃɜːt/", "noun", "áo phông"),
    "yo-yo": ("/ˈjəʊ jəʊ/", "noun", "con quay yo-yo"),
    "rainforest": ("/ˈreɪnfɒrɪst/", "noun", "rừng nhiệt đới"),
    "biodiversity": ("/ˌbaɪəʊdaɪˈvɜːsəti/", "noun", "đa dạng sinh học"),
    "humorous": ("/ˈhjuːmərəs/", "adjective", "hài hước"),
    "wellness": ("/ˈwelnəs/", "noun", "sức khỏe toàn diện"),
    "therapy": ("/ˈθerəpi/", "noun", "liệu pháp trị liệu"),
    "recycling": ("/ˌriːˈsaɪklɪŋ/", "noun", "sự tái chế"),
    "landfill": ("/ˈlændfɪl/", "noun", "bãi chôn lấp rác"),
    "endangered": ("/ɪnˈdeɪndʒəd/", "adjective", "có nguy cơ tuyệt chủng"),
    "sculpture": ("/ˈskʌlptʃər/", "noun", "tác phẩm điêu khắc"),
    "drought": ("/draʊt/", "noun", "hạn hán"),
    "yogurt": ("/ˈjɒɡət/", "noun", "sữa chua"),
    "wetland": ("/ˈwetlənd/", "noun", "vùng đất ngập nước"),
    "watermelon": ("/ˈwɔːtəmelən/", "noun", "dưa hấu"),
    "coconut": ("/ˈkəʊkənʌt/", "noun", "quả dừa"),
    "papaya": ("/pəˈpaɪə/", "noun", "quả đu đủ"),
    "avocado": ("/ˌævəˈkɑːdəʊ/", "noun", "quả bơ"),
    "eggplant": ("/ˈeɡplɑːnt/", "noun", "quả cà tím"),
    "spinach": ("/ˈspɪnɪtʃ/", "noun", "rau chân vịt"),
    "chili": ("/ˈtʃɪli/", "noun", "quả ớt"),
    "zucchini": ("/zuːˈkiːni/", "noun", "bí ngòi"),
    "see-saw": ("/ˈsiː sɔː/", "noun", "cầu bập bênh"),
    "seesaw": ("/ˈsiː sɔː/", "noun", "cầu bập bênh"),
    "dining room": ("/ˈdaɪnɪŋ ruːm/", "noun", "phòng ăn"),
    "living room": ("/ˈlɪvɪŋ ruːm/", "noun", "phòng khách"),
    "street market": ("/striːt ˈmɑːkɪt/", "noun", "chợ đường phố"),
    "fish and chips": ("/fɪʃ ənd tʃɪps/", "noun", "cá và khoai tây chiên"),
    "teddy bear": ("/ˈtedi beər/", "noun", "gấu bông"),
    "pencil case": ("/ˈpensl keɪs/", "noun", "hộp bút"),
    "school bag": ("/skuːl bæɡ/", "noun", "cặp sách"),
    "skipping rope": ("/ˈskɪpɪŋ rəʊp/", "noun", "dây nhảy"),
    "board game": ("/ˈbɔːd ɡeɪm/", "noun", "trò chơi bàn cờ"),
    "comic book": ("/ˈkɒmɪk bʊk/", "noun", "truyện tranh"),
    "bus stop": ("/ˈbʌs stɒp/", "noun", "trạm xe buýt"),
    "hot air balloon": ("/hɒt eə bəˈluːn/", "noun", "khinh khí cầu"),
    "solar panel": ("/ˈsəʊlə ˈpænl/", "noun", "tấm pin mặt trời"),
    "carbon footprint": ("/ˌkɑːbən ˈfʊtprɪnt/", "noun", "dấu chân carbon"),
    "single-use": ("/ˌsɪŋɡl ˈjuːs/", "adjective", "dùng một lần"),
    "eco-friendly": ("/ˌiːkəʊ ˈfrendli/", "adjective", "thân thiện môi trường"),
    "greenhouse gas": ("/ˈɡriːnhaʊs ɡæs/", "noun", "khí nhà kính"),
    "climate change": ("/ˈklaɪmət tʃeɪndʒ/", "noun", "biến đổi khí hậu"),
    "global warming": ("/ˌɡləʊbl ˈwɔːmɪŋ/", "noun", "sự nóng lên toàn cầu"),
    "generation gap": ("/ˌdʒenəˈreɪʃn ɡæp/", "noun", "khoảng cách thế hệ"),
    "nuclear family": ("/ˌnjuːkliə ˈfæməli/", "noun", "gia đình hạt nhân"),
    "extended family": ("/ɪkˌstendɪd ˈfæməli/", "noun", "đại gia đình"),
    "soft skills": ("/sɒft skɪlz/", "noun", "kỹ năng mềm"),
    "critical thinking": ("/ˌkrɪtɪkl ˈθɪŋkɪŋ/", "noun", "tư duy phản biện"),
    "lifelong learning": ("/ˌlaɪflɒŋ ˈlɜːnɪŋ/", "noun", "học tập suốt đời"),
    "self-directed": ("/ˌself dəˈrektɪd/", "adjective", "tự định hướng"),
    "mass media": ("/mæs ˈmiːdiə/", "noun", "truyền thông đại chúng"),
    "social media": ("/ˌsəʊʃl ˈmiːdiə/", "noun", "mạng xã hội"),
    "fake news": ("/feɪk njuːz/", "noun", "tin giả"),
    "fact-check": ("/ˈfækt tʃek/", "verb", "kiểm chứng thông tin"),
    "artificial intelligence": ("/ˌɑːtɪˈfɪʃl ɪnˈtelɪdʒəns/", "noun", "trí tuệ nhân tạo"),
    "virtual reality": ("/ˌvɜːtʃuəl riˈæləti/", "noun", "thực tế ảo"),
    "facial recognition": ("/ˈfeɪʃl ˌrekəɡˈnɪʃn/", "noun", "nhận diện khuôn mặt"),
    "poaching": ("/ˈpəʊtʃɪŋ/", "noun", "nạn săn bắt trộm"),
    "habitat loss": ("/ˈhæbɪtæt lɒs/", "noun", "mất môi trường sống"),
    "cultural identity": ("/ˈkʌltʃərəl aɪˈdentəti/", "noun", "bản sắc văn hóa"),
    "melting pot": ("/ˈmeltɪŋ pɒt/", "noun", "nơi giao thoa đa văn hóa"),
    "culture shock": ("/ˈkʌltʃə ʃɒk/", "noun", "sốc văn hóa"),
    "urban sprawl": ("/ˌɜːbən ˈsprɔːl/", "noun", "đô thị hóa tràn lan"),
    "public transport": ("/ˌpʌblɪk ˈtrænspɔːt/", "noun", "giao thông công cộng"),
    "job satisfaction": ("/dʒɒb ˌsætɪsˈfækʃn/", "noun", "sự hài lòng trong công việc"),
    "work-life balance": ("/ˌwɜːk laɪf ˈbæləns/", "noun", "cân bằng công việc - cuộc sống"),
    "vocational training": ("/vəʊˈkeɪʃənl ˈtreɪnɪŋ/", "noun", "đào tạo nghề"),
    "career path": ("/kəˈrɪə pɑːθ/", "noun", "con đường sự nghiệp"),
    "upskill": ("/ˈʌpskɪl/", "verb", "nâng cao kỹ năng"),
    "reskill": ("/ˌriːˈskɪl/", "verb", "đào tạo lại kỹ năng"),
    "breadwinner": ("/ˈbredwɪnər/", "noun", "trụ cột gia đình"),
    "homemaker": ("/ˈhəʊmmeɪkər/", "noun", "người nội trợ"),
    "washing-up": ("/ˌwɒʃɪŋ ˈʌp/", "noun", "việc rửa bát đĩa"),
    "heavy lifting": ("/ˌhevi ˈlɪftɪŋ/", "noun", "việc khuân vác nặng"),
    "origami": ("/ˌɒrɪˈɡɑːmi/", "noun", "nghệ thuật gấp giấy"),
    "diy": ("/ˌdiː aɪ ˈwaɪ/", "noun", "tự tay làm đồ"),
    "stilt house": ("/stɪlt haʊs/", "noun", "nhà sàn"),
    "terraced field": ("/ˌterəst ˈfiːld/", "noun", "ruộng bậc thang"),
    "ethnic group": ("/ˈeθnɪk ɡruːp/", "noun", "nhóm dân tộc"),
    "carbon dioxide": ("/ˌkɑːbən daɪˈɒksaɪd/", "noun", "khí CO2"),
    "deforestation": ("/ˌdiːˌfɒrɪˈsteɪʃn/", "noun", "nạn phá rừng"),
    "cyberbullying": ("/ˈsaɪbəbʊliɪŋ/", "noun", "bắt nạt qua mạng"),
    "peer pressure": ("/ˈpɪə preʃər/", "noun", "áp lực đồng trang lứa"),
    "food chain": ("/ˈfuːd tʃeɪn/", "noun", "chuỗi thức ăn"),
    "ecosystem": ("/ˈiːkəʊsɪstəm/", "noun", "hệ sinh thái"),
    "heritage": ("/ˈherɪtɪdʒ/", "noun", "di sản"),
    "landmark": ("/ˈlændmɑːk/", "noun", "địa danh nổi tiếng"),
    "ecotourism": ("/ˈiːkəʊtʊərɪzəm/", "noun", "du lịch sinh thái"),
    "perseverance": ("/ˌpɜːsəˈvɪərəns/", "noun", "sự kiên trì bền bỉ"),
    "resilience": ("/rɪˈzɪliəns/", "noun", "nghị lực vượt khó"),
    "visionary": ("/ˈvɪʒənəri/", "adjective", "có tầm nhìn xa"),
    "philanthropist": ("/fɪˈlænθrəpɪst/", "noun", "nhà từ thiện"),
    "biodegradable": ("/ˌbaɪəʊdɪˈɡreɪdəbl/", "adjective", "phân hủy sinh học"),
    "compost": ("/ˈkɒmpɒst/", "noun", "phân hữu cơ ủ từ rác"),
    "misinformation": ("/ˌmɪsɪnfəˈmeɪʃn/", "noun", "thông tin sai lệch"),
    "credibility": ("/ˌkredəˈbɪləti/", "noun", "độ tin cậy"),
    "censorship": ("/ˈsensəʃɪp/", "noun", "sự kiểm duyệt"),
    "mentorship": ("/ˈmentɔːʃɪp/", "noun", "sự cố vấn dẫn dắt"),
    "adaptability": ("/əˌdæptəˈbɪləti/", "noun", "khả năng thích nghi"),
}


# ==============================================================================
# MISSION 1A: PRESCHOOL (20 THEMES, grade_num = 0)
# ==============================================================================

PRESCHOOL_THEMES = {
    "preschool-alphabet": {
        "overview_vi": "Bé làm quen 26 chữ cái A–Z qua phát âm Phonics tự nhiên và các đồ vật, con vật gần gũi.",
        "phonics_focus": "Âm đầu cơ bản: /æ/ (Apple), /b/ (Ball), /k/ (Cat), /d/ (Dog), /s/ (Sun), /z/ (Zebra).",
        "chant_song_en": "A is for Apple, juicy and sweet,\nB is for Ball, bouncing at my feet,\nC is for Cat, sleeping on the mat,\nD is for Dog, wearing a blue hat!",
        "chant_song_vi": "A là Quả táo ngọt lành, B là Quả bóng lăn nhanh dưới chân, C là Chú mèo nằm ngoan, D là Chú cún đội nón xanh xinh!",
        "mini_story_en": "Little Ant finds a big red Apple. Bear bounces a blue Ball. Cat and Dog play together under the bright Sun. What a happy ABC day!",
        "mini_story_vi": "Kiến nhỏ tìm thấy quả táo đỏ to. Gấu nảy quả bóng xanh. Mèo và Cún chơi đùa dưới ánh nắng rực rỡ. Một ngày ABC thật vui!",
        "parent_tips_vi": "Ba mẹ cho bé nghe và chạm vào từng chữ cái, sau đó đố bé tìm đồ vật thật trong nhà bắt đầu bằng chữ cái đó.",
        "key_patterns": [
            {"en": "A is for Apple.", "vi": "Chữ A đại diện cho Quả táo."},
            {"en": "It is a cat.", "vi": "Đó là một con mèo."},
            {"en": "Look at the sun!", "vi": "Hãy nhìn mặt trời kìa!"},
            {"en": "I see a zebra.", "vi": "Bé nhìn thấy một con ngựa vằn."},
        ],
        "reading_title": "ABC Picnic in the Park",
        "reading_text": "Today is a sunny ABC day! Mia brings an Apple and sweet Juice. Leo brings a big Ball and a colorful Kite. They see a cute Cat, a friendly Dog, and a tiny Rabbit near a Nest. Everyone sings the alphabet song together!",
        "reading_vi": "Hôm nay là một ngày ABC đầy nắng! Mia mang theo táo và nước ép. Leo mang bóng và diều. Các bạn thấy mèo, chó và thỏ nhỏ gần tổ chim.",
        "listening_prompts": ["Apple", "Ball", "Cat", "Dog", "Elephant", "Kite", "Rabbit", "Sun", "Umbrella", "Zebra"],
        "speaking_phrases": ["A is for apple.", "I have a red ball.", "It is a cute cat.", "Look at the bright sun.", "I like orange juice."],
        "unscramble_sents": [
            ("A is for apple", "A là quả táo"),
            ("I have a ball", "Bé có một quả bóng"),
            ("It is a cat", "Đó là một con mèo"),
            ("Look at the sun", "Nhìn mặt trời kìa"),
            ("I see a dog", "Bé thấy một chú chó"),
            ("Open the yellow umbrella", "Mở chiếc ô màu vàng ra"),
        ],
        "intruders": ["circle", "square", "teacher", "Monday", "happy", "shirt", "carrot", "bus"],
        "example_tpl": "Look at the {w} in the ABC book!",
    },
    "preschool-phonics-cvc": {
        "overview_vi": "Bé luyện ghép vần 3 chữ cái (Phụ âm - Nguyên âm ngắn - Phụ âm: CVC) như cat, bed, pig, dog, cup.",
        "phonics_focus": "5 nguyên âm ngắn: Short A (/æ/ cat), Short E (/e/ bed), Short I (/ɪ/ pig), Short O (/ɒ/ dog), Short U (/ʌ/ cup).",
        "chant_song_en": "C-A-T spells cat, sitting on a mat!\nB-E-D spells bed, painted bright red!\nP-I-G spells pig, dancing a fun jig!\nD-O-G spells dog, hopping on a log!",
        "chant_song_vi": "C-A-T ghép thành mèo ngồi trên thảm, B-E-D là giường sơn đỏ tươi, P-I-G là chú heo nhảy múa, D-O-G là chú cún nhảy trên khúc gỗ!",
        "mini_story_en": "A fat cat sits on a mat. A red hen naps on a bed. A pink pig digs for a fig. A funny dog runs around a wooden log!",
        "mini_story_vi": "Mèo mũm mĩm ngồi trên thảm. Gà mái đỏ ngủ trên giường. Heo hồng đào tìm quả sung. Chú cún chạy quanh khúc gỗ!",
        "parent_tips_vi": "Khuyến khích bé đọc tách 3 âm /k/ - /æ/ - /t/ rồi trượt nhanh thành 'cat'.",
        "key_patterns": [
            {"en": "A cat is on a mat.", "vi": "Một con mèo ở trên tấm thảm."},
            {"en": "The pig has a fig.", "vi": "Chú heo có một quả sung."},
            {"en": "A bug is in a cup.", "vi": "Một chú bọ ở trong cái cốc."},
            {"en": "A fox is on a box.", "vi": "Một con cáo ở trên cái hộp."},
        ],
        "reading_title": "The Fat Cat and the Fox",
        "reading_text": "Sam has a fat cat. The cat sits on a red mat. Near the bed, a little bug hides in a cup. Outside, a clever fox jumps on a wooden box, and a happy dog plays by a log. Reading CVC words is so much fun!",
        "reading_vi": "Sam có một chú mèo mập ngồi trên thảm đỏ. Gần giường có chú bọ trốn trong cốc. Ngoài sân, cáo nhảy lên hộp gỗ và cún chơi bên khúc gỗ.",
        "listening_prompts": ["bat", "cat", "hat", "bed", "hen", "pig", "fig", "dog", "fox", "cup"],
        "speaking_phrases": ["A cat on a mat.", "A dog on a log.", "A fox on a box.", "A bug in a cup.", "A red hen on a bed."],
        "unscramble_sents": [
            ("A cat on a mat", "Con mèo trên tấm thảm"),
            ("A fox on a box", "Con cáo trên cái hộp"),
            ("A bug in a cup", "Con bọ trong cái cốc"),
            ("The hen is red", "Con gà mái màu đỏ"),
            ("The dog can run", "Chú chó có thể chạy"),
            ("Put the pin in bin", "Bỏ cái ghim vào thùng"),
        ],
        "intruders": ["elephant", "circle", "triangle", "watermelon", "umbrella", "helicopter", "hospital", "January"],
        "example_tpl": "Sound out the CVC word: {w}.",
    },
    "preschool-numbers": {
        "overview_vi": "Bé nhận diện, đếm và phát âm chuẩn các số đếm tiếng Anh từ 1 đến 100 cùng phép đếm đồ vật.",
        "phonics_focus": "Phân biệt âm đuôi -teen (/tiːn/ trọng âm cuối) và -ty (/ti/ trọng âm đầu), âm /θ/ trong three, thirteen, thirty.",
        "chant_song_en": "One, two, three, climb up the tree!\nFour, five, six, pick up the sticks!\nSeven, eight, nine, stand in a line!\nTen, twenty, thirty, count with me!",
        "chant_song_vi": "Một, hai, ba, trèo lên cây cao! Bốn, năm, sáu, nhặt cành cây! Bảy, tám, chín, xếp hàng ngay ngắn! Mười, hai mươi, ba mươi, cùng đếm nào!",
        "mini_story_en": "Bunny counts five carrots in her basket. Birdie counts ten yellow flowers. Together they count twenty shiny stars in the evening sky!",
        "mini_story_vi": "Thỏ con đếm năm củ cà rốt trong giỏ. Chim nhỏ đếm mười bông hoa vàng. Cả hai cùng đếm hai mươi ngôi sao lấp lánh trên bầu trời!",
        "parent_tips_vi": "Hãy đếm bậc thang, quả cam, hoặc ngón tay cùng bé mỗi ngày bằng tiếng Anh để tạo phản xạ tự nhiên.",
        "key_patterns": [
            {"en": "I have five apples.", "vi": "Bé có năm quả táo."},
            {"en": "How many stars?", "vi": "Có bao nhiêu ngôi sao?"},
            {"en": "There are ten birds.", "vi": "Có mười chú chim."},
            {"en": "Count from one to twenty.", "vi": "Đếm từ một đến hai mươi."},
        ],
        "reading_title": "Counting at the Toy Fair",
        "reading_text": "Lily visits the toy fair with her mom. She sees two blue trains, four cute dolls, and six red balloons. Her brother counts ten tiny cars and twelve green blocks. At the exit, Grandma buys twenty stickers for both of them!",
        "reading_vi": "Lily đi hội chợ đồ chơi với mẹ. Bé thấy hai tàu hỏa xanh, bốn búp bê và sáu bóng bay đỏ. Em trai đếm mười ô tô nhỏ và mười hai khối xanh.",
        "listening_prompts": ["one", "three", "five", "eight", "ten", "twelve", "fifteen", "twenty", "fifty", "hundred"],
        "speaking_phrases": ["I am five years old.", "I see three cats.", "Count from one to ten.", "There are seven stars.", "One hundred is big!"],
        "unscramble_sents": [
            ("I have five apples", "Bé có năm quả táo"),
            ("There are ten stars", "Có mười ngôi sao"),
            ("Count one two three", "Đếm một hai ba"),
            ("I see four birds", "Bé thấy bốn chú chim"),
            ("She has two cats", "Cô ấy có hai con mèo"),
            ("We count to twenty", "Chúng mình đếm đến hai mươi"),
        ],
        "intruders": ["apple", "tiger", "purple", "square", "jacket", "bicycle", "happy", "doctor"],
        "example_tpl": "Let us count to {w} together!",
    },
    "preschool-colors": {
        "overview_vi": "Bé khám phá thế giới màu sắc rực rỡ quanh mình và biết cách ghép tính từ màu sắc trước danh từ.",
        "phonics_focus": "Âm /r/ (red), /bl/ (blue, black), /gr/ (green, gray), /p/ (pink, purple) và âm /aɪ/ (white, bright, light).",
        "chant_song_en": "Red is a strawberry, sweet and bright,\nBlue is the sky in the morning light,\nYellow is the sun shining up so high,\nGreen is the grass where butterflies fly!",
        "chant_song_vi": "Đỏ là quả dâu ngọt tươi, Xanh dương là bầu trời sáng sớm, Vàng là ông mặt trời rực rỡ, Xanh lá là thảm cỏ nơi bướm bay!",
        "mini_story_en": "After the rain, a giant rainbow appears in the sky. It has red, orange, yellow, green, blue, and purple! Little Bear paints a colorful picture with his favorite crayons.",
        "mini_story_vi": "Sau cơn mưa, cầu vồng khổng lồ xuất hiện với đỏ, cam, vàng, lục, lam, tím! Gấu con vẽ một bức tranh đầy màu sắc bằng bút sáp.",
        "parent_tips_vi": "Khi mặc áo hay tô màu, ba mẹ hỏi 'What color is it?' để bé tự tin trả lời 'It is blue!'.",
        "key_patterns": [
            {"en": "What color is it?", "vi": "Nó có màu gì vậy?"},
            {"en": "It is bright yellow.", "vi": "Nó có màu vàng tươi."},
            {"en": "My favorite color is pink.", "vi": "Màu yêu thích của bé là màu hồng."},
            {"en": "Look at the rainbow!", "vi": "Nhìn cầu vồng kìa!"},
        ],
        "reading_title": "Benny's Rainbow Box",
        "reading_text": "Benny opens his magic crayon box. He draws a bright yellow sun in a blue sky. Then he colors a green tree, a brown bear, and a pink flower. When all colors shine together, they make a giant rainbow across the paper!",
        "reading_vi": "Benny mở hộp bút sáp thần kỳ. Bé vẽ mặt trời vàng tươi trên trời xanh, tô cây xanh lá, gấu nâu và hoa hồng tạo nên cầu vồng rực rỡ.",
        "listening_prompts": ["red", "blue", "yellow", "green", "orange", "purple", "pink", "brown", "black", "rainbow"],
        "speaking_phrases": ["It is red.", "I like blue and green.", "The sun is yellow.", "My bag is pink.", "Look at the colorful rainbow!"],
        "unscramble_sents": [
            ("The sun is yellow", "Mặt trời màu vàng"),
            ("I like blue sky", "Bé thích bầu trời xanh"),
            ("It is a rainbow", "Đó là một cầu vồng"),
            ("My hat is red", "Mũ của bé màu đỏ"),
            ("Green grass is soft", "Cỏ xanh thật êm"),
            ("I see pink flowers", "Bé thấy hoa màu hồng"),
        ],
        "intruders": ["elephant", "fifteen", "triangle", "carrot", "ambulance", "grandpa", "pencil", "breakfast"],
        "example_tpl": "Look! This balloon is {w}.",
    },
    "preschool-shapes": {
        "overview_vi": "Bé nhận biết các hình khối 2D và 3D quen thuộc trong cuộc sống và đồ chơi hàng ngày.",
        "phonics_focus": "Âm /s/ và /k/ trong circle, square; tổ hợp âm /tr/ (triangle), /st/ (star), /sp/ (sphere, spiral).",
        "chant_song_en": "Circle goes round like a sunny wheel,\nSquare has four sides, neat and real,\nTriangle has three corners sharp and tall,\nStar shines bright above us all!",
        "chant_song_vi": "Hình tròn quay đều như bánh xe nắng, Hình vuông bốn cạnh ngay ngắn, Tam giác ba góc nhọn cao, Ngôi sao lấp lánh trên bầu trời!",
        "mini_story_en": "Robot Rex builds a house with wooden blocks. He uses a red square for the wall, a green triangle for the roof, and a round circle for the sunny window!",
        "mini_story_vi": "Robot Rex xây ngôi nhà bằng khối gỗ: hình vuông đỏ làm tường, tam giác xanh làm mái và hình tròn làm cửa sổ nắng!",
        "parent_tips_vi": "Cùng bé chỉ hình tròn ở đồng hồ, hình chữ nhật ở cánh cửa, hình tam giác ở miếng bánh pizza!",
        "key_patterns": [
            {"en": "It is a circle.", "vi": "Đó là hình tròn."},
            {"en": "A square has four sides.", "vi": "Hình vuông có bốn cạnh."},
            {"en": "The pizza is a triangle.", "vi": "Miếng pizza hình tam giác."},
            {"en": "I see a golden star.", "vi": "Bé thấy một ngôi sao vàng."},
        ],
        "reading_title": "Shape Hunt at Home",
        "reading_text": "Today Mia plays Shape Hunt! The clock on the wall is a round circle. Her picture book is a rectangle. The sandwich on her plate is a triangle, and the dice is a cube. Shapes are hiding everywhere in our house!",
        "reading_vi": "Hôm nay Mia chơi trò săn hình khối! Đồng hồ trên tường là hình tròn, sách là hình chữ nhật, bánh sandwich là hình tam giác và xúc xắc là hình lập phương.",
        "listening_prompts": ["circle", "square", "triangle", "rectangle", "star", "heart", "oval", "diamond", "cube", "cone"],
        "speaking_phrases": ["It is a circle.", "This block is a cube.", "I draw a big heart.", "A star shines at night.", "Look at this triangle!"],
        "unscramble_sents": [
            ("It is a circle", "Đó là hình tròn"),
            ("I draw a star", "Bé vẽ một ngôi sao"),
            ("A square has four sides", "Hình vuông có bốn cạnh"),
            ("The clock is round", "Đồng hồ có dạng tròn"),
            ("Look at the heart", "Nhìn hình trái tim kìa"),
            ("This box is a cube", "Chiếc hộp này là khối lập phương"),
        ],
        "intruders": ["monkey", "banana", "purple", "rainy", "toothbrush", "subway", "happy", "nineteen"],
        "example_tpl": "I can draw a neat {w} on paper.",
    },
    "preschool-farm-animals": {
        "overview_vi": "Bé ghé thăm nông trại vui vẻ để học tên các vật nuôi, tiếng kêu và sản phẩm quen thuộc như sữa, trứng.",
        "phonics_focus": "Âm đôi /ʃ/ (sheep), /tʃ/ (chicken, chick), /k/ (cow, duck) và âm /ɑː/ (barn, farmer).",
        "chant_song_en": "Cow says moo in the sunny field,\nPig says oink by the wooden shield,\nDuck says quack in the cool blue pond,\nHorse runs fast and leaps beyond!",
        "chant_song_vi": "Bò kêu ùm bò trên đồng nắng, Heo kêu ụt ịt bên hàng rào gỗ, Vịt kêu cạp cạp dưới ao xanh mát, Ngựa phi thật nhanh qua cánh đồng!",
        "mini_story_en": "Early in the morning, the rooster crows! Farmer Joe drives his red tractor past the barn. The hens lay fresh eggs, the cows give creamy milk, and little chicks chirp happily.",
        "mini_story_vi": "Sáng sớm gà trống gáy vang! Bác nông dân lái máy kéo đỏ qua chuồng trại. Gà đẻ trứng tươi, bò cho sữa béo và gà con kêu chiếp chiếp.",
        "parent_tips_vi": "Ba mẹ giả tiếng kêu 'Moo! Quack! Oink!' rồi đố bé đoán tên con vật bằng tiếng Anh.",
        "key_patterns": [
            {"en": "The cow gives milk.", "vi": "Con bò cho sữa."},
            {"en": "The duck swims in the pond.", "vi": "Con vịt bơi dưới ao."},
            {"en": "A sheep has soft wool.", "vi": "Con cừu có bộ lông mềm."},
            {"en": "The farmer drives a tractor.", "vi": "Bác nông dân lái máy kéo."},
        ],
        "reading_title": "Morning on Uncle Tom's Farm",
        "reading_text": "Welcome to Uncle Tom's farm! Near the big red barn, a white sheep eats green grass and a brown horse trots along the fence. Three yellow ducks swim in the pond while a busy bee buzzes near the flowers. Every animal has a happy job!",
        "reading_vi": "Chào mừng đến nông trại chú Tom! Gần chuồng đỏ, cừu trắng ăn cỏ, ngựa nâu chạy dọc hàng rào. Ba chú vịt bơi dưới ao còn ong bay quanh hoa.",
        "listening_prompts": ["cow", "pig", "sheep", "horse", "chicken", "duck", "goat", "farmer", "barn", "tractor"],
        "speaking_phrases": ["The cow says moo.", "I see a pink pig.", "Ducks swim in the pond.", "The horse runs fast.", "I like baby chicks."],
        "unscramble_sents": [
            ("The cow gives milk", "Con bò cho sữa"),
            ("Ducks swim in pond", "Vịt bơi trong ao"),
            ("The sheep is white", "Con cừu màu trắng"),
            ("A pig is pink", "Con heo màu hồng"),
            ("The horse runs fast", "Con ngựa chạy nhanh"),
            ("Hens lay fresh eggs", "Gà mái đẻ trứng tươi"),
        ],
        "intruders": ["shark", "dolphin", "airplane", "eraser", "triangle", "broccoli", "jacket", "thunder"],
        "example_tpl": "On the farm, we can see a {w}.",
    },
    "preschool-wild-animals": {
        "overview_vi": "Bé thám hiểm rừng xanh và thảo nguyên để làm quen các loài thú hoang dã kỳ thú.",
        "phonics_focus": "Âm /l/ (lion), /t/ (tiger), /z/ (zebra), /dʒ/ (giraffe, jungle) và /θ/-/ð/ nhẹ.",
        "chant_song_en": "Lion roars loud in the golden grass,\nGiraffe stands tall as the clouds drift past,\nMonkey swings high from tree to tree,\nElephant waves its trunk at me!",
        "chant_song_vi": "Sư tử gầm vang trên đồng cỏ vàng, Hươu cao cổ vươn cao chạm mây, Khỉ đu cành cây từ ngọn này sang ngọn kia, Voi vẫy chiếc vòi chào bé!",
        "mini_story_en": "In the green jungle, Panda munches bamboo leaves. Zebra shows off black and white stripes. Clever Fox and tall Giraffe watch Baby Elephant splash cool water!",
        "mini_story_vi": "Trong rừng xanh, Gấu trúc nhai lá tre. Ngựa vằn khoe sọc đen trắng. Cáo thông minh và Hươu cao cổ ngắm Voi con té nước mát!",
        "parent_tips_vi": "Dùng động tác cơ thể (vươn cổ dài như giraffe, vẫy vòi như elephant) khi đọc từ cùng bé.",
        "key_patterns": [
            {"en": "The giraffe has a long neck.", "vi": "Hươu cao cổ có chiếc cổ dài."},
            {"en": "The lion is very strong.", "vi": "Sư tử rất khỏe mạnh."},
            {"en": "A zebra has black stripes.", "vi": "Ngựa vằn có sọc đen."},
            {"en": "Monkeys love bananas.", "vi": "Khỉ rất thích ăn chuối."},
        ],
        "reading_title": "Safari Adventure Day",
        "reading_text": "Leo goes on a safari adventure! First, he spots a giant elephant with big ears. Next, a striped tiger walks quietly through the jungle. Up in the trees, a playful monkey eats fruit, while a green crocodile rests near the river bank.",
        "reading_vi": "Leo đi thám hiểm rừng hoang! Đầu tiên bé thấy voi to tai lớn, tiếp theo là hổ vằn bước khẽ trong rừng. Trên cây có khỉ ăn quả, dưới sông có cá sấu.",
        "listening_prompts": ["lion", "tiger", "elephant", "giraffe", "zebra", "monkey", "panda", "kangaroo", "crocodile", "owl"],
        "speaking_phrases": ["The lion is strong.", "I see a tall giraffe.", "Panda loves bamboo.", "A kangaroo can jump.", "Look at the cute koala!"],
        "unscramble_sents": [
            ("The lion is strong", "Sư tử rất khỏe"),
            ("Giraffes have long necks", "Hươu cao cổ có cổ dài"),
            ("A zebra has stripes", "Ngựa vằn có sọc"),
            ("Monkeys climb tall trees", "Khỉ trèo cây cao"),
            ("Panda eats green bamboo", "Gấu trúc ăn tre xanh"),
            ("Kangaroos can jump high", "Chuột túi nhảy rất cao"),
        ],
        "intruders": ["tractor", "dolphin", "cucumber", "sweater", "notebook", "ambulance", "donut", "pillow"],
        "example_tpl": "A wild {w} lives in nature.",
    },
    "preschool-sea-creatures": {
        "overview_vi": "Bé lặn xuống đại dương xanh khám phá cá heo, bạch tuộc, sao biển, rặng san hô và bãi biển.",
        "phonics_focus": "Âm /ʃ/ (shark, shell, shrimp, fish), /w/ (whale, wave), /kr/ (crab) và /iː/ (sea, seal, beach).",
        "chant_song_en": "Splash in the ocean, deep and blue,\nDolphin jumps high to wave at you!\nOctopus dances with eight long arms,\nStarfish glitters with ocean charms!",
        "chant_song_vi": "Tung tăng dưới đại dương xanh thẳm, Cá heo nhảy cao vẫy chào bé! Bạch tuộc múa với tám xúc tu dài, Sao biển lấp lánh dưới đáy đại dương!",
        "mini_story_en": "A friendly dolphin swims beside a yellow submarine. A tiny crab walks sideways on the warm sand. Deep under the waves, a shiny pearl rests inside a pink shell!",
        "mini_story_vi": "Cá heo thân thiện bơi cạnh tàu ngầm vàng. Cua nhỏ bò ngang trên cát ấm. Sâu dưới sóng biển, ngọc trai lấp lánh trong vỏ sò hồng!",
        "parent_tips_vi": "Kết hợp trò chơi đếm 8 xúc tu của bạch tuộc (octopus) hoặc làm động tác bơi như cá mập (shark).",
        "key_patterns": [
            {"en": "The dolphin jumps high.", "vi": "Cá heo nhảy lên cao."},
            {"en": "An octopus has eight arms.", "vi": "Bạch tuộc có tám xúc tu."},
            {"en": "A whale is huge.", "vi": "Cá voi thật khổng lồ."},
            {"en": "I find a pretty shell.", "vi": "Bé nhặt được vỏ sò xinh."},
        ],
        "reading_title": "Under the Blue Ocean",
        "reading_text": "Look through the glass of our yellow submarine! A huge blue whale glides smoothly past colorful coral reefs. A sea turtle swims beside a glowing jellyfish, while a funny crab hides behind a shiny shell on the sandy ocean floor.",
        "reading_vi": "Nhìn qua ô kính tàu ngầm vàng nào! Cá voi xanh khổng lồ lướt qua rặng san hô rực rỡ. Rùa biển bơi cạnh sứa phát sáng, còn cua trốn sau vỏ sò.",
        "listening_prompts": ["fish", "whale", "dolphin", "shark", "octopus", "crab", "turtle", "starfish", "coral", "shell"],
        "speaking_phrases": ["I see a blue whale.", "Dolphins are smart.", "An octopus has eight legs.", "I find a shell on the beach.", "The starfish is orange."],
        "unscramble_sents": [
            ("Whales swim in ocean", "Cá voi bơi dưới đại dương"),
            ("Dolphins can jump high", "Cá heo có thể nhảy cao"),
            ("Crabs walk on sand", "Cua bò trên cát"),
            ("I see a starfish", "Bé thấy một sao biển"),
            ("Turtles swim very well", "Rùa bơi rất giỏi"),
            ("Coral looks very colorful", "San hô trông thật rực rỡ"),
        ],
        "intruders": ["giraffe", "rooster", "strawberry", "umbrella", "scissors", "train", "sweater", "kitchen"],
        "example_tpl": "Under the sea lives a {w}.",
    },
    "preschool-fruits": {
        "overview_vi": "Bé học tên các loại trái cây ngọt ngào, đầy vitamin và nói được sở thích ăn hoa quả.",
        "phonics_focus": "Âm /p/ (peach, pear, papaya, pineapple), /m/ (mango, melon), /str/ (strawberry) và /tʃ/ (cherry).",
        "chant_song_en": "Apple is red and banana is yellow,\nMango is sweet for a happy little fellow!\nWatermelon green with juicy pink inside,\nFresh fruit salad makes me smile wide!",
        "chant_song_vi": "Táo màu đỏ và chuối màu vàng, Xoài ngọt lịm cho bạn nhỏ vui tươi! Dưa hấu vỏ xanh ruột hồng mọng nước, Salad trái cây tươi làm bé cười tít mắt!",
        "mini_story_en": "Mom slices red watermelon, sweet mango, and green kiwi into a big bowl. Mia adds purple grapes and bright strawberries. Yummy! Fruit salad is healthy and delicious!",
        "mini_story_vi": "Mẹ thái dưa hấu đỏ, xoài ngọt và kiwi xanh vào tô lớn. Mia thêm nho tím và dâu tây tươi. Ngon tuyệt! Salad trái cây vừa ngon vừa bổ!",
        "parent_tips_vi": "Mỗi lần ăn hoa quả, ba mẹ đưa bé cầm quả thật và nói 'I like mango!' hoặc 'Sweet banana!'.",
        "key_patterns": [
            {"en": "I like sweet strawberries.", "vi": "Bé thích dâu tây ngọt."},
            {"en": "An apple a day!", "vi": "Mỗi ngày một quả táo!"},
            {"en": "Watermelon is juicy.", "vi": "Dưa hấu thật mọng nước."},
            {"en": "May I have a banana?", "vi": "Cho con xin một quả chuối nhé?"},
        ],
        "reading_title": "The Sunny Fruit Basket",
        "reading_text": "Grandma brings a big fruit basket from the garden. Inside there are yellow bananas, sweet mangoes, purple grapes, and a giant green watermelon. Little Tom peels a juicy orange and shares fresh peaches with his sister!",
        "reading_vi": "Bà mang một giỏ trái cây lớn từ vườn về. Bên trong có chuối vàng, xoài ngọt, nho tím và dưa hấu xanh to. Bé Tom bóc cam và chia đào cho em.",
        "listening_prompts": ["apple", "banana", "orange", "grape", "strawberry", "watermelon", "mango", "pineapple", "coconut", "lemon"],
        "speaking_phrases": ["I like apples.", "Bananas are yellow.", "Mango is very sweet.", "Watermelon is big and green.", "Orange juice is yummy."],
        "unscramble_sents": [
            ("I like sweet mangoes", "Bé thích xoài ngọt"),
            ("Bananas are bright yellow", "Chuối có màu vàng tươi"),
            ("Apples are crisp red", "Táo giòn và đỏ"),
            ("Grapes grow in bunches", "Nho mọc thành chùm"),
            ("Watermelon is very juicy", "Dưa hấu rất mọng nước"),
            ("Peaches taste so sweet", "Quả đào vị thật ngọt"),
        ],
        "intruders": ["crocodile", "submarine", "carrot", "tractor", "triangle", "socks", "eraser", "rainy"],
        "example_tpl": "I love eating fresh {w} for snack.",
    },
    "preschool-vegetables": {
        "overview_vi": "Bé nhận biết các loại rau củ tươi xanh trong bữa ăn và khu vườn, giúp bé hào hứng ăn rau mỗi ngày.",
        "phonics_focus": "Âm /k/ (carrot, corn, cucumber, cabbage), /p/ (potato, pea, pepper, pumpkin), /t/ (tomato).",
        "chant_song_en": "Crunch, crunch, carrot orange and bright,\nTomato red is a wonderful sight!\nGreen broccoli looks like a tiny tree,\nFresh vegetables are good for you and me!",
        "chant_song_vi": "Rộp rộp cà rốt cam tươi sáng, Cà chua đỏ mọng thật thích mắt! Súp lơ xanh trông như cái cây tí hon, Rau củ tươi tốt cho cả bạn và tôi!",
        "mini_story_en": "In Grandpa's garden, orange carrots hide under the soil, yellow corn grows tall, and big round pumpkins rest on green leaves. Rabbit helps carry fresh vegetables to the kitchen!",
        "mini_story_vi": "Trong vườn ông, cà rốt cam trốn dưới đất, ngô vàng mọc cao và bí ngô tròn nằm trên lá xanh. Thỏ giúp mang rau tươi vào bếp!",
        "parent_tips_vi": "Cho bé phụ giúp rửa rau hoặc phân loại màu sắc cà rốt, cà chua, súp lơ bằng tiếng Anh.",
        "key_patterns": [
            {"en": "Rabbits love carrots.", "vi": "Thỏ rất thích cà rốt."},
            {"en": "Broccoli is green.", "vi": "Súp lơ xanh có màu xanh lá."},
            {"en": "Let's make vegetable soup.", "vi": "Cùng nấu súp rau củ nhé."},
            {"en": "Tomatoes are juicy red.", "vi": "Cà chua đỏ mọng nước."},
        ],
        "reading_title": "A Trip to the Veggie Garden",
        "reading_text": "Today our class visits a sunny vegetable garden! We pull crisp orange carrots from the soil and pick sweet yellow corn. We also see green cucumbers, purple eggplants, and round pumpkins. Eating fresh veggies makes us grow strong!",
        "reading_vi": "Hôm nay lớp chúng mình thăm vườn rau nắng! Cả lớp nhổ cà rốt giòn từ đất, hái ngô vàng, ngắm dưa chuột xanh, cà tím và bí ngô tròn.",
        "listening_prompts": ["carrot", "tomato", "potato", "onion", "broccoli", "corn", "cucumber", "mushroom", "cabbage", "pumpkin"],
        "speaking_phrases": ["I eat carrots.", "Broccoli looks like a tree.", "Tomatoes are red.", "Corn is sweet and yellow.", "Pumpkin soup is warm."],
        "unscramble_sents": [
            ("Rabbits love orange carrots", "Thỏ thích cà rốt cam"),
            ("Broccoli is fresh green", "Súp lơ xanh tươi"),
            ("Tomatoes are bright red", "Cà chua đỏ tươi"),
            ("Corn is sweet yellow", "Ngô ngọt màu vàng"),
            ("Pumpkins are very round", "Bí ngô rất tròn"),
            ("We grow healthy veggies", "Chúng mình trồng rau lành mạnh"),
        ],
        "intruders": ["watermelon", "dolphin", "helicopter", "necklace", "square", "piano", "sleepy", "twenty"],
        "example_tpl": "Fresh {w} helps me grow strong.",
    },
    "preschool-drinks-snacks": {
        "overview_vi": "Bé học tên đồ uống và các món ăn quen thuộc trong bữa sáng, bữa phụ và cách xin phép lịch sự.",
        "phonics_focus": "Âm /tʃ/ (cheese, chocolate), /br/ (bread), /sn/ (snack), /k/ (cake, cookie) và /ɪ/ (milk).",
        "chant_song_en": "Milk in my cup, bread on my plate,\nPancakes and honey, breakfast is great!\nCookie for snack time, water to drink,\nClean up my table quicker than a wink!",
        "chant_song_vi": "Sữa trong cốc, bánh mì trên đĩa, Bánh kếp với mật ong, bữa sáng thật tuyệt! Bánh quy giờ ăn nhẹ, uống nước lọc mát, Dọn bàn sạch sẽ trong nháy mắt!",
        "mini_story_en": "It is picnic time on the green grass! Mom pours cool water and apple juice. Dad shares warm cheese sandwiches, and the kids enjoy crunchy popcorn and sweet yogurt.",
        "mini_story_vi": "Đến giờ dã ngoại trên bãi cỏ xanh! Mẹ rót nước mát và nước ép táo. Bố chia bánh mì kẹp phô mai, các bé thưởng thức bỏng ngô giòn và sữa chua ngọt.",
        "parent_tips_vi": "Dạy bé câu lịch sự 'Water, please!' và 'Thank you!' mỗi khi nhận đồ ăn thức uống.",
        "key_patterns": [
            {"en": "Milk, please!", "vi": "Cho con xin sữa ạ!"},
            {"en": "I drink water every day.", "vi": "Bé uống nước mỗi ngày."},
            {"en": "This cookie is crunchy.", "vi": "Chiếc bánh quy này thật giòn."},
            {"en": "I eat rice and egg.", "vi": "Bé ăn cơm và trứng."},
        ],
        "reading_title": "Sunday Picnic Snacks",
        "reading_text": "On Sunday morning, Mia packs a picnic basket. She puts in warm bread, yellow cheese, boiled eggs, and sweet honey. For drinks, she brings fresh milk and cool orange juice. After eating, everyone shares two chocolate cookies!",
        "reading_vi": "Sáng Chủ nhật, Mia chuẩn bị giỏ dã ngoại gồm bánh mì ấm, phô mai vàng, trứng luộc và mật ong. Đồ uống có sữa tươi và nước cam, tráng miệng bánh quy sô-cô-la.",
        "listening_prompts": ["water", "milk", "juice", "yogurt", "bread", "cheese", "rice", "pizza", "cookie", "ice cream"],
        "speaking_phrases": ["I drink milk.", "Water, please.", "I like warm bread.", "Ice cream is cold and sweet.", "Thank you for the snack!"],
        "unscramble_sents": [
            ("I drink fresh milk", "Bé uống sữa tươi"),
            ("Water please thank you", "Làm ơn cho nước cảm ơn"),
            ("Bread and butter please", "Cho bánh mì và bơ"),
            ("I like sweet yogurt", "Bé thích sữa chua ngọt"),
            ("Cookies are very crunchy", "Bánh quy rất giòn"),
            ("Soup is warm yummy", "Súp ấm thật ngon"),
        ],
        "intruders": ["elephant", "submarine", "rectangle", "raincoat", "scissors", "bus", "angry", "thirty"],
        "example_tpl": "May I have some {w}, please?",
    },
    "preschool-family": {
        "overview_vi": "Bé gọi tên các thành viên trong gia đình và thể hiện tình yêu thương, ôm hôn lễ phép.",
        "phonics_focus": "Âm /ð/ hữu thanh trong mother, father, brother; âm /f/ (family, father, friend).",
        "chant_song_en": "Mommy and Daddy love me so,\nGrandma and Grandpa watch me grow,\nSister and Brother play with me,\nWe are a happy family!",
        "chant_song_vi": "Mẹ và Bố yêu thương bé biết bao, Bà và Ông ngắm bé lớn khôn mỗi ngày, Chị và Anh cùng chơi với bé, Chúng ta là một gia đình hạnh phúc!",
        "mini_story_en": "Every Sunday, our whole family gathers at home. Grandpa reads funny stories, Grandma bakes sweet cookies, Mom and Dad clap, and Baby laughs happily!",
        "mini_story_vi": "Mỗi Chủ nhật, cả gia đình quây quần ở nhà. Ông kể chuyện vui, Bà nướng bánh quy, Bố Mẹ vỗ tay, còn Em bé cười vang!",
        "parent_tips_vi": "Cùng bé xem album ảnh gia đình và chỉ từng người: 'This is my mom! This is my grandpa!'.",
        "key_patterns": [
            {"en": "I love my family.", "vi": "Bé yêu gia đình của bé."},
            {"en": "This is my mother.", "vi": "Đây là mẹ của bé."},
            {"en": "My grandpa is kind.", "vi": "Ông của bé rất hiền."},
            {"en": "Give Mom a big hug!", "vi": "Ôm mẹ một cái thật chặt nào!"},
        ],
        "reading_title": "A Big Hug for Grandma",
        "reading_text": "Today is Grandma's birthday! Dad and Mom make a nice dinner. My sister draws a heart card, and my brother wraps a pretty gift. When Grandma opens the door, Baby smiles and we all give her a big warm hug!",
        "reading_vi": "Hôm nay là sinh nhật Bà! Bố Mẹ nấu bữa tối ngon. Chị vẽ thiệp trái tim, anh gói quà xinh. Khi Bà mở cửa, cả nhà cùng ôm Bà thật ấm áp!",
        "listening_prompts": ["family", "mother", "father", "baby", "sister", "brother", "grandma", "grandpa", "hug", "love"],
        "speaking_phrases": ["I love my mom and dad.", "This is my baby sister.", "Grandpa tells nice stories.", "We are a happy family.", "Here is a hug for you!"],
        "unscramble_sents": [
            ("I love my family", "Bé yêu gia đình mình"),
            ("This is my mother", "Đây là mẹ của bé"),
            ("Grandma bakes sweet cake", "Bà nướng bánh ngọt"),
            ("My brother is kind", "Anh trai bé rất tốt"),
            ("Baby has cute smile", "Em bé có nụ cười xinh"),
            ("Give dad a hug", "Ôm bố một cái nào"),
        ],
        "intruders": ["helicopter", "broccoli", "hexagon", "octopus", "skateboard", "eraser", "cloudy", "forty"],
        "example_tpl": "I love sharing smiles with my {w}.",
    },
    "preschool-body": {
        "overview_vi": "Bé nhận biết các bộ phận cơ thể từ đầu đến chân qua bài hát vận động vui nhộn.",
        "phonics_focus": "Âm /h/ (head, hair, hand, heart), /θ/ (tooth, mouth) và số ít/số nhiều (foot/feet, tooth/teeth).",
        "chant_song_en": "Head, shoulders, knees, and toes!\nTwo bright eyes and one small nose!\nClap your hands and stomp your feet,\nDance together to the happy beat!",
        "chant_song_vi": "Đầu, vai, đầu gối và ngón chân! Hai mắt sáng và một chiếc mũi xinh! Vỗ đôi tay và dậm đôi chân, Cùng nhảy múa theo nhịp điệu vui!",
        "mini_story_en": "Teddy Bear touches his fuzzy head, wiggles his round ears, and blinks his eyes. Then he claps both hands and jumps on his two little feet!",
        "mini_story_vi": "Gấu bông chạm vào cái đầu xù, vẫy đôi tai tròn, chớp mắt. Sau đó gấu vỗ tay và nhảy lên bằng hai bàn chân nhỏ!",
        "parent_tips_vi": "Chơi trò 'Simon says: Touch your nose / Touch your knees!' để bé vừa vận động vừa nhớ từ ngay lập tức.",
        "key_patterns": [
            {"en": "Touch your nose!", "vi": "Chạm vào mũi của con nào!"},
            {"en": "Clap your hands!", "vi": "Vỗ tay nào!"},
            {"en": "I have two eyes.", "vi": "Bé có hai mắt."},
            {"en": "Brush your teeth.", "vi": "Đánh răng sạch nhé."},
        ],
        "reading_title": "Dance from Head to Toe",
        "reading_text": "Let's wake up our bodies! First, nod your head and wiggle your shoulders. Next, wave your arms and count ten tiny fingers. Now bend your knees, wiggle your toes, and smile wide showing clean white teeth!",
        "reading_vi": "Cùng đánh thức cơ thể nào! Gật đầu và lắc vai, vẫy tay đếm mười ngón tay, gập gối, ngọ nguậy ngón chân và cười tươi khoe hàm răng trắng!",
        "listening_prompts": ["head", "hair", "face", "eye", "ear", "nose", "mouth", "hand", "leg", "foot"],
        "speaking_phrases": ["Touch your head.", "I have two ears.", "Clap your hands.", "I smell with my nose.", "Wave your arms high!"],
        "unscramble_sents": [
            ("Touch your little nose", "Chạm vào chiếc mũi nhỏ"),
            ("I have two eyes", "Bé có hai mắt"),
            ("Clap your two hands", "Vỗ hai bàn tay nào"),
            ("Open your mouth wide", "Há miệng thật to nào"),
            ("Shake your left leg", "Lắc chân trái của bé"),
            ("Brush your white teeth", "Đánh hàm răng trắng nào"),
        ],
        "intruders": ["watermelon", "tractor", "triangle", "raincoat", "pencil", "grandpa", "hungry", "submarine"],
        "example_tpl": "Point to your {w} and smile!",
    },
    "preschool-clothes": {
        "overview_vi": "Bé gọi tên trang phục, phụ kiện hằng ngày và biết chọn đồ phù hợp theo thời tiết.",
        "phonics_focus": "Âm /ʃ/ (shirt, shoe, shorts), /sk/ (skirt, scarf), /gl/ (glove, glasses) và /sw/ (sweater, swimsuit).",
        "chant_song_en": "Put on my shirt and zip my coat,\nWear my boots to sail a boat!\nPut on my hat when the sun is bright,\nWear soft pajamas when it is night!",
        "chant_song_vi": "Mặc áo sơ mi và kéo khóa áo khoác, Đi ủng để chèo thuyền! Đội mũ khi nắng chói chang, Mặc đồ ngủ êm khi đêm về!",
        "mini_story_en": "It is chilly outside! Leo puts on his warm blue sweater, wraps a red scarf around his neck, wears wool gloves, and zips up his jacket before going out to play.",
        "mini_story_vi": "Ngoài trời se lạnh! Leo mặc áo len xanh ấm, quàng khăn đỏ, đeo găng tay len và kéo khóa áo khoác trước khi ra sân chơi.",
        "parent_tips_vi": "Mỗi sáng thay đồ, ba mẹ nói 'Put on your t-shirt! Put on your shoes!' để bé nghe hiểu trực tiếp.",
        "key_patterns": [
            {"en": "Put on your hat.", "vi": "Đội mũ của con vào nào."},
            {"en": "I wear blue shorts.", "vi": "Bé mặc quần soóc xanh dương."},
            {"en": "My shoes are clean.", "vi": "Đôi giày của bé thật sạch."},
            {"en": "Take off your coat.", "vi": "Cởi áo khoác ra nhé."},
        ],
        "reading_title": "Getting Dressed for the Park",
        "reading_text": "Time to get ready for the park! Anna chooses a pretty pink dress and white socks. She puts on comfortable sneakers and packs a yellow raincoat inside her backpack just in case it rains. Don't forget your sun hat, Anna!",
        "reading_vi": "Đến giờ chuẩn bị ra công viên! Anna chọn váy hồng và tất trắng, đi giày êm và cất áo mưa vàng trong ba lô phòng khi trời mưa.",
        "listening_prompts": ["shirt", "dress", "skirt", "pants", "jacket", "hat", "shoe", "sock", "glove", "scarf"],
        "speaking_phrases": ["Put on your shoes.", "I like my blue t-shirt.", "She wears a yellow dress.", "Where is my cap?", "My backpack is ready!"],
        "unscramble_sents": [
            ("Put on your hat", "Đội mũ của con vào"),
            ("I wear a shirt", "Bé mặc một chiếc áo"),
            ("Her dress is pink", "Váy của bạn màu hồng"),
            ("My socks are white", "Đôi tất của bé màu trắng"),
            ("Zip up your jacket", "Kéo khóa áo khoác lên"),
            ("Take off your boots", "Cởi đôi ủng ra nhé"),
        ],
        "intruders": ["crocodile", "cucumber", "octopus", "helicopter", "pencil", "hexagon", "sad", "fifteen"],
        "example_tpl": "Today I am wearing my favorite {w}.",
    },
    "preschool-toys": {
        "overview_vi": "Bé khám phá hộp đồ chơi kỳ diệu và học cách chia sẻ đồ chơi với bạn bè.",
        "phonics_focus": "Âm đôi /ɔɪ/ (toy), /tr/ (train), /pl/ (plane), /bl/ (block), /dr/ (drum).",
        "chant_song_en": "Zoom goes the plane, choo-choo goes the train,\nBounce goes the ball down the sunny lane!\nBeat on the drum, fly a colorful kite,\nShare all our toys—that feels just right!",
        "chant_song_vi": "Vù vù máy bay bay, xình xịch tàu hỏa chạy, Bóng nảy tưng tưng trên con đường nắng! Đánh trống vang, thả diều rực rỡ, Cùng chia sẻ đồ chơi thật vui biết bao!",
        "mini_story_en": "Ben opens his wooden toy box. Out comes a silver robot, a soft teddy bear, and bright building blocks. Ben and Maya build a tall castle together and fly paper planes!",
        "mini_story_vi": "Ben mở hộp đồ chơi gỗ: có rô-bốt bạc, gấu bông mềm và những khối xếp hình rực rỡ. Ben và Maya cùng xây lâu đài cao và phóng máy bay giấy!",
        "parent_tips_vi": "Cùng bé dọn đồ chơi vào hộp theo khẩu lệnh 'Put the blocks in the box!' để rèn thói quen ngăn nắp.",
        "key_patterns": [
            {"en": "Let's play with blocks!", "vi": "Cùng chơi xếp hình nhé!"},
            {"en": "It is my teddy bear.", "vi": "Đây là gấu bông của bé."},
            {"en": "Can I play with the robot?", "vi": "Tớ chơi cùng rô-bốt được không?"},
            {"en": "Share your toys nicely.", "vi": "Chia sẻ đồ chơi ngoan nhé."},
        ],
        "reading_title": "Playtime in the Toy Corner",
        "reading_text": "Our toy corner is full of treasures! Sam rolls a fast red car while Lily hugs her fluffy doll. Together, they solve a colorful animal puzzle and blow up three bright balloons. When playtime ends, they put every toy neatly back.",
        "reading_vi": "Góc đồ chơi đầy ắp kho báu! Sam đẩy xe ô tô đỏ, Lily ôm búp bê, cả hai ghép tranh động vật và thổi bóng bay, rồi cất gọn đồ chơi sau khi chơi xong.",
        "listening_prompts": ["toy", "doll", "ball", "kite", "robot", "teddy", "block", "puzzle", "drum", "balloon"],
        "speaking_phrases": ["I have a cool robot.", "Let's fly a kite!", "This teddy is soft.", "We build with blocks.", "Let's share our toys!"],
        "unscramble_sents": [
            ("I have a robot", "Bé có một chú rô-bốt"),
            ("Let us fly kite", "Cùng thả diều nào"),
            ("My ball bounces high", "Quả bóng của bé nảy cao"),
            ("She hugs her doll", "Bạn ấy ôm búp bê"),
            ("We build tall blocks", "Chúng mình xếp khối cao"),
            ("Play a fun game", "Chơi một trò chơi vui"),
        ],
        "intruders": ["broccoli", "grandpa", "whale", "thunder", "jacket", "eraser", "toothbrush", "angry"],
        "example_tpl": "Let's share this fun {w} at playtime.",
    },
    "preschool-classroom": {
        "overview_vi": "Bé làm quen đồ dùng học tập, lớp học, thầy cô và những hiệu lệnh thân thiện ở trường mầm non.",
        "phonics_focus": "Âm /sk/ (school), /tʃ/ (teacher, chair), /b/ (book, board, bag, bell), /r/ (read, ruler).",
        "chant_song_en": "Open your book and pick up your pen,\nListen to Teacher, count up to ten!\nDraw with a pencil, glue paper neat,\nSit in your chair and tap both feet!",
        "chant_song_vi": "Mở sách ra và cầm bút lên, Lắng nghe cô giáo, cùng đếm đến mười! Vẽ bằng bút chì, dán giấy thật khéo, Ngồi ngay ngắn trên ghế và gõ nhịp chân!",
        "mini_story_en": "Ding-dong! The morning school bell rings. Mia puts her notebook and pencil case on the desk. Teacher smiles, points to the world globe, and invites everyone to sing together!",
        "mini_story_vi": "Reng reng! Chuông trường buổi sáng vang lên. Mia đặt vở và hộp bút lên bàn. Cô giáo mỉm cười, chỉ vào quả địa cầu và mời cả lớp cùng hát!",
        "parent_tips_vi": "Cho bé tự chuẩn bị cặp sách buổi tối và gọi tên từng món đồ: 'book, pencil, eraser, ruler'.",
        "key_patterns": [
            {"en": "Open your book, please.", "vi": "Con mở sách ra nhé."},
            {"en": "This is my pencil.", "vi": "Đây là bút chì của bé."},
            {"en": "Listen to the teacher.", "vi": "Lắng nghe cô giáo giảng nhé."},
            {"en": "Raise your hand!", "vi": "Giơ tay lên nào!"},
        ],
        "reading_title": "Happy Morning at School",
        "reading_text": "Our classroom is bright and cheerful! On every desk there is a blue notebook, a sharp pencil, and a clean eraser. Teacher writes the date on the whiteboard and hangs a colorful map beside the clock. We love to read, draw, and sing!",
        "reading_vi": "Lớp học của bé thật sáng sủa! Trên bàn có vở xanh, bút chì và tẩy sạch. Cô viết ngày lên bảng và treo bản đồ cạnh đồng hồ. Cả lớp thích đọc, vẽ và hát!",
        "listening_prompts": ["school", "classroom", "teacher", "desk", "chair", "book", "pencil", "eraser", "ruler", "scissors"],
        "speaking_phrases": ["This is my school bag.", "Open your book.", "I draw with a pencil.", "May I borrow a ruler?", "I love my teacher!"],
        "unscramble_sents": [
            ("Open your blue book", "Mở quyển sách xanh ra"),
            ("This is my desk", "Đây là bàn của bé"),
            ("I draw with pencil", "Bé vẽ bằng bút chì"),
            ("Listen to our teacher", "Lắng nghe cô giáo nào"),
            ("The school bell rings", "Chuông trường vang lên"),
            ("Use glue and paper", "Dùng hồ dán và giấy"),
        ],
        "intruders": ["crocodile", "watermelon", "pajamas", "snowy", "submarine", "donut", "pillow", "cousin"],
        "example_tpl": "I keep my {w} neat in class.",
    },
    "preschool-weather": {
        "overview_vi": "Bé nhận biết nắng, mưa, gió, tuyết và bốn mùa Xuân - Hạ - Thu - Đông qua câu hỏi thời tiết.",
        "phonics_focus": "Âm /sn/ (snow, snowy), /kl/ (cloud, cloudy), /st/ (storm, star), /θ/ (thunder), /w/ (wind, winter).",
        "chant_song_en": "Sunny in summer, bright yellow sky,\nWindy in autumn as leaves float by!\nSnowy in winter, frosty and white,\nSpring brings warm flowers, fresh and bright!",
        "chant_song_vi": "Mùa hè đầy nắng bầu trời vàng tươi, Mùa thu lộng gió lá bay nhẹ nhàng! Mùa đông tuyết rơi trắng xóa lạnh giá, Mùa xuân mang hoa ấm áp tươi xinh!",
        "mini_story_en": "Look out the window! Yesterday it was rainy and stormy with loud thunder. Today the clouds have floated away, the warm sun is shining, and a bright rainbow stretches across the sky!",
        "mini_story_vi": "Nhìn ra cửa sổ kìa! Hôm qua trời mưa bão có sấm vang. Hôm nay mây tan, mặt trời ấm áp tỏa nắng và cầu vồng rực rỡ vắt ngang bầu trời!",
        "parent_tips_vi": "Mỗi sáng mở rèm cửa sổ và hỏi bé 'How is the weather today?' để bé trả lời 'It is sunny!'.",
        "key_patterns": [
            {"en": "How is the weather today?", "vi": "Hôm nay thời tiết thế nào?"},
            {"en": "It is sunny and warm.", "vi": "Trời nắng và ấm áp."},
            {"en": "Take an umbrella when it rains.", "vi": "Mang theo ô khi trời mưa nhé."},
            {"en": "I love cool autumn.", "vi": "Bé thích mùa thu mát mẻ."},
        ],
        "reading_title": "Four Seasons in Our Town",
        "reading_text": "Our town enjoys four lovely seasons! In spring, warm rain helps pink flowers bloom. Summer brings sunny days for swimming. In autumn, cool wind blows golden leaves down, and in winter, snowy flakes turn the hills pure white!",
        "reading_vi": "Thị trấn có bốn mùa thật đẹp! Mùa xuân mưa ấm làm hoa nở, mùa hè nắng rực rỡ, mùa thu gió mát thổi lá vàng, còn mùa đông tuyết trắng phủ đồi.",
        "listening_prompts": ["sunny", "rainy", "cloudy", "windy", "snowy", "rainbow", "spring", "summer", "autumn", "winter"],
        "speaking_phrases": ["It is sunny today.", "It is windy outside.", "I need my umbrella.", "Winter is very cold.", "Spring has pretty flowers!"],
        "unscramble_sents": [
            ("It is sunny today", "Hôm nay trời có nắng"),
            ("Winter is very cold", "Mùa đông rất lạnh"),
            ("Clouds float in sky", "Mây trôi trên bầu trời"),
            ("Spring brings warm sun", "Mùa xuân mang nắng ấm"),
            ("Open your big umbrella", "Mở chiếc ô to ra"),
            ("Stars shine at night", "Ngôi sao sáng ban đêm"),
        ],
        "intruders": ["elephant", "tomato", "scissors", "helicopter", "pajamas", "hexagon", "guitar", "grandma"],
        "example_tpl": "Look outside! Today it feels {w}.",
    },
    "preschool-feelings": {
        "overview_vi": "Bé biết diễn đạt cảm xúc của bản thân (vui, buồn, hồi hộp, tự hào, dũng cảm) và quan tâm bạn bè.",
        "phonics_focus": "Âm /h/ (happy, healthy), /br/ (brave), /pr/ (proud), /k/ (calm, kind, curious) và /aɪ/ (shy, tired).",
        "chant_song_en": "If you are happy, clap your hands!\nIf you are excited, jump and dance!\nIf you feel worried, take a deep breath,\nBeing kind and gentle is the very best!",
        "chant_song_vi": "Nếu con thấy vui hãy vỗ tay! Nếu con hào hứng hãy nhảy múa! Nếu thấy lo lắng hãy hít thở sâu, Dịu dàng và tốt bụng là điều tuyệt nhất!",
        "mini_story_en": "At first, little Bunny felt shy on her first school day. Then friendly Bear smiled and shared his crayons. Soon Bunny felt brave, happy, and proud of her colorful drawing!",
        "mini_story_vi": "Ban đầu Thỏ con hơi rụt rè trong ngày đầu đi học. Rồi Gấu thân thiện mỉm cười chia bút sáp. Chẳng mấy chốc Thỏ thấy tự tin, vui vẻ và tự hào về bức vẽ của mình!",
        "parent_tips_vi": "Giúp bé gọi tên cảm xúc 'Are you hungry or sleepy?' để bé học cách diễn đạt bình tĩnh thay vì khóc.",
        "key_patterns": [
            {"en": "How do you feel?", "vi": "Con cảm thấy thế nào?"},
            {"en": "I am very happy!", "vi": "Con rất vui!"},
            {"en": "Are you thirsty?", "vi": "Con có khát nước không?"},
            {"en": "Be kind and brave.", "vi": "Hãy tốt bụng và dũng cảm nhé."},
        ],
        "reading_title": "Bear's Kind Smile",
        "reading_text": "Mia looks tired after running around the playground. She feels thirsty, too. Her friendly classmate Leo brings her a cup of cool water. Mia feels surprised and glad! A small kind act makes everybody feel safe and happy.",
        "reading_vi": "Mia trông hơi mệt và khát sau khi chạy chơi. Bạn Leo thân thiện mang cho Mia cốc nước mát. Mia bất ngờ và vui mừng! Một hành động tốt giúp mọi người hạnh phúc.",
        "listening_prompts": ["happy", "sad", "angry", "scared", "surprised", "excited", "tired", "hungry", "thirsty", "brave"],
        "speaking_phrases": ["I feel happy today!", "I am hungry now.", "Don't be scared, I am here.", "You are so brave!", "Thank you for being kind."],
        "unscramble_sents": [
            ("I feel happy today", "Hôm nay bé thấy vui"),
            ("She is very brave", "Bạn ấy rất dũng cảm"),
            ("Are you thirsty now", "Bây giờ con khát không"),
            ("Stay calm and smile", "Giữ bình tĩnh và cười"),
            ("He feels very proud", "Cậu ấy rất tự hào"),
            ("Be kind to friends", "Hãy tốt với bạn bè"),
        ],
        "intruders": ["tractor", "watermelon", "rectangle", "raincoat", "toothbrush", "dolphin", "cucumber", "classroom"],
        "example_tpl": "Today my friend feels very {w}.",
    },
    "preschool-vehicles": {
        "overview_vi": "Bé khám phá các phương tiện đường bộ, đường thủy, đường không và an toàn đèn giao thông.",
        "phonics_focus": "Âm /tr/ (train, truck, tram, tractor), /pl/ (plane), /ʃ/ (ship), /r/ (rocket, road).",
        "chant_song_en": "Beep-beep goes the yellow bus,\nZoom goes the rocket above all of us!\nRed light means stop, green light means go,\nStay safe on the road—now you know!",
        "chant_song_vi": "Bíp bíp xe buýt vàng chạy qua, Vù vù tên lửa bay vút lên cao! Đèn đỏ dừng lại, đèn xanh đi thôi, An toàn trên đường bé nhớ thật lâu!",
        "mini_story_en": "On a busy city morning, a red fire truck hurries past the bridge. A blue ferry glides across the river while a noisy helicopter flies high above the tall buildings!",
        "mini_story_vi": "Buổi sáng nhộn nhịp, xe cứu hỏa đỏ lao qua cây cầu. Phà xanh lướt trên sông trong khi trực thăng bay cao phía trên các tòa nhà!",
        "parent_tips_vi": "Khi đi đường cùng bé, chỉ vào xe buýt, xe cứu thương, đèn giao thông và đố bé đọc tên tiếng Anh.",
        "key_patterns": [
            {"en": "I go to school by bus.", "vi": "Bé đi học bằng xe buýt."},
            {"en": "Look at the traffic light!", "vi": "Nhìn đèn giao thông kìa!"},
            {"en": "A plane flies in the sky.", "vi": "Máy bay bay trên bầu trời."},
            {"en": "Ships sail on the sea.", "vi": "Tàu thủy đi trên biển."},
        ],
        "reading_title": "Wheels, Wings, and Sails",
        "reading_text": "Look at all the ways we travel! On the road, big buses, yellow taxis, and fast motorcycles roll on round wheels. On the water, canoes and giant ships glide across waves. Up in the sky, planes and space rockets zoom through the clouds!",
        "reading_vi": "Hãy xem mọi cách chúng ta di chuyển! Trên đường bộ có xe buýt, taxi, xe máy. Trên mặt nước có ca nô, tàu lớn. Trên bầu trời có máy bay và tên lửa.",
        "listening_prompts": ["car", "bus", "train", "bike", "plane", "ship", "helicopter", "rocket", "ambulance", "fire truck"],
        "speaking_phrases": ["I ride my bike.", "The train is long.", "Look at the white plane!", "Red light, stop!", "The fire truck is fast."],
        "unscramble_sents": [
            ("Planes fly in sky", "Máy bay bay trên trời"),
            ("I ride my bike", "Bé đạp xe đạp"),
            ("The train is long", "Đoàn tàu thật dài"),
            ("Boats sail on water", "Thuyền đi trên nước"),
            ("Stop at red light", "Dừng lại ở đèn đỏ"),
            ("Buses carry many people", "Xe buýt chở nhiều người"),
        ],
        "intruders": ["strawberry", "crocodile", "pajamas", "broccoli", "hexagon", "grandma", "sleepy", "eraser"],
        "example_tpl": "Look! There goes a shiny {w}.",
    },
    "preschool-daily-routines": {
        "overview_vi": "Bé học các động từ sinh hoạt hằng ngày từ lúc thức dậy, đánh răng, đi học đến giờ đi ngủ.",
        "phonics_focus": "Âm /w/ (wake, wash, walk), /br/ (brush), /sl/ (sleep), /dr/ (drink, dream), /pl/ (play).",
        "chant_song_en": "Wake up early, wash my face,\nBrush my teeth at a happy pace!\nRead my books, play with my friends,\nSleep and dream when the bright day ends!",
        "chant_song_vi": "Thức dậy sớm, rửa mặt thật sạch, Đánh răng đều thật vui vẻ! Đọc sách hay, chơi cùng bạn thân, Ngủ ngon và mơ đẹp khi ngày khép lại!",
        "mini_story_en": "Every morning, Leo wakes up at seven, washes his face, and eats a healthy breakfast. After school, he helps clean his room, takes a warm bath, and dreams sweet dreams!",
        "mini_story_vi": "Mỗi sáng, Leo thức dậy lúc 7 giờ, rửa mặt và ăn sáng đầy đủ. Sau giờ học, bé phụ dọn phòng, tắm nước ấm và ngủ thật ngon!",
        "parent_tips_vi": "Biến thói quen mỗi ngày thành câu tiếng Anh quen thuộc: 'Time to brush your teeth!' / 'Time to sleep!'.",
        "key_patterns": [
            {"en": "I wake up early.", "vi": "Bé thức dậy sớm."},
            {"en": "I wash my hands.", "vi": "Bé rửa tay sạch sẽ."},
            {"en": "Let's read a book!", "vi": "Cùng đọc sách nào!"},
            {"en": "Good night, sweet dreams!", "vi": "Chúc ngủ ngon, mơ đẹp nhé!"},
        ],
        "reading_title": "Leo's Happy Daily Routine",
        "reading_text": "Leo has a great daily routine! In the morning, he wakes up, brushes his teeth, and combs his hair. At school, he studies, draws, and plays outside. In the evening, he helps Mom cook dinner, takes a warm bath, and sleeps tight!",
        "reading_vi": "Leo có thời gian biểu thật ngoan! Buổi sáng bé dậy, đánh răng, chải tóc. Ở trường bé học, vẽ và vui chơi. Buổi tối phụ mẹ nấu ăn, tắm ấm và ngủ ngon!",
        "listening_prompts": ["wake up", "wash", "brush", "eat", "drink", "walk", "run", "read", "play", "sleep"],
        "speaking_phrases": ["I wake up at seven.", "I brush my teeth.", "I walk to school.", "I help my mom cook.", "Good night and sweet dreams!"],
        "unscramble_sents": [
            ("I wake up early", "Bé thức dậy sớm"),
            ("Wash your hands clean", "Rửa tay thật sạch"),
            ("I read fun books", "Bé đọc sách vui"),
            ("We play together happily", "Chúng mình chơi cùng nhau"),
            ("Help mom cook dinner", "Giúp mẹ nấu bữa tối"),
            ("Sleep and dream well", "Ngủ ngon và mơ đẹp"),
        ],
        "intruders": ["helicopter", "watermelon", "triangle", "octopus", "crocodile", "sweater", "raincoat", "pencil"],
        "example_tpl": "Every day I {w} with a happy smile.",
    },
}


def build_preschool_word_example(word: str, slug: str, tpl: str) -> str:
    lw = word.lower()
    specific = {
        "apple": "I eat a sweet red apple.",
        "ball": "He kicks the bouncy ball.",
        "cat": "The cute cat naps on the mat.",
        "dog": "My friendly dog wags its tail.",
        "elephant": "The big elephant has a long trunk.",
        "fish": "A little fish swims in the pond.",
        "goat": "The white goat eats fresh grass.",
        "hat": "Put on your sunny yellow hat.",
        "igloo": "The snow igloo looks cozy inside.",
        "juice": "I drink cold orange juice.",
        "kite": "Our colorful kite flies high.",
        "lion": "The strong lion roars loudly.",
        "monkey": "A funny monkey climbs the tree.",
        "nest": "Two little birds sit in a nest.",
        "orange": "This sweet orange is full of juice.",
        "panda": "The cute panda loves green bamboo.",
        "queen": "The kind queen wears a gold crown.",
        "rabbit": "A soft rabbit hops in the garden.",
        "sun": "The warm sun shines in the sky.",
        "tiger": "A striped tiger runs very fast.",
        "umbrella": "Open your umbrella in the rain.",
        "van": "The blue van drives down the road.",
        "whale": "A huge whale swims in the ocean.",
        "xylophone": "Play a sweet song on the xylophone.",
        "yo-yo": "She spins her red yo-yo up and down.",
        "zebra": "A zebra has black and white stripes.",
        "wake up": "I wake up early every morning.",
        "get up": "I get up when the sun shines.",
        "brush": "I brush my teeth after meals.",
        "sleep": "I sleep well in my cozy bed.",
    }
    if lw in specific:
        return specific[lw]
    return tpl.format(w=lw if slug != "preschool-alphabet" else word)


def make_missing_letter_prompt(word: str, meaning_vi: str):
    """Create clean missing_letter question for single alphabetic words >= 3 chars."""
    clean = word.strip()
    if not clean.isalpha() or len(clean) < 3:
        return None
    idx = 1 if len(clean) <= 4 else (len(clean) // 2)
    ans = clean[idx].lower()
    chars = list(clean)
    chars[idx] = "_"
    masked = " ".join(chars)
    prompt = f"Điền chữ cái còn thiếu: {masked} ({meaning_vi})"
    return prompt, ans


def process_preschool(conn: sqlite3.Connection, vlookup: VocabLookup):
    cur = conn.cursor()
    units = cur.execute(
        "SELECT id, slug, title, title_vi, sections_json FROM k12_units WHERE grade_num=0 ORDER BY unit_num"
    ).fetchall()
    q_rows = []
    vocab_updates = 0
    for uid, slug, title, title_vi, sec_raw in units:
        d = PRESCHOOL_THEMES[slug]
        try:
            sec = json.loads(sec_raw) if sec_raw else {}
        except Exception:
            sec = {}
        sec["study_doc"] = {
            "overview_vi": d["overview_vi"],
            "phonics_focus": d["phonics_focus"],
            "chant_song_en": d["chant_song_en"],
            "chant_song_vi": d["chant_song_vi"],
            "mini_story_en": d["mini_story_en"],
            "mini_story_vi": d["mini_story_vi"],
            "parent_tips_vi": d["parent_tips_vi"],
            "key_patterns": d["key_patterns"],
        }
        reading_obj = {
            "title": d["reading_title"],
            "text": d["reading_text"],
            "vi_summary": d["reading_vi"],
            "comprehension_qa": [
                {"q": f"What is this story mainly about?", "a": d["reading_title"]},
                {"q": d["key_patterns"][0]["en"], "a": d["key_patterns"][0]["vi"]},
            ],
        }
        listening_obj = {
            "title": f"Listen & Point: {title}",
            "prompts": d["listening_prompts"],
            "script": d["mini_story_en"].split(". "),
        }
        speaking_obj = {
            "title": f"Say Aloud: {title}",
            "phrases": d["speaking_phrases"],
            "prompt_vi": f"Bé nghe và đọc to 3–5 mẫu câu về chủ đề '{title_vi}'.",
        }
        cur.execute(
            "UPDATE k12_units SET sections_json=?, reading_json=?, listening_json=?, speaking_json=? WHERE id=?",
            (jdumps(sec), jdumps(reading_obj), jdumps(listening_obj), jdumps(speaking_obj), uid),
        )

        # Clean & upgrade k12_vocab_items for this preschool theme
        items = cur.execute(
            "SELECT id, word, ipa, pos, meaning_vi, example_en, emoji FROM k12_vocab_items WHERE unit_id=? ORDER BY id",
            (uid,),
        ).fetchall()
        cleaned_items = []
        for vid, word, ipa, pos, meaning_vi, example_en, emoji in items:
            lw = word.strip().lower()
            meta = CURATED_WORD_META.get(lw)
            vrec = vlookup.get(lw)
            new_ipa = meta[0] if meta else (vrec["ipa"] if vrec["ipa"] else ipa)
            if new_ipa and (" " in new_ipa or new_ipa.strip("/") == lw):
                new_ipa = vrec["ipa"] or new_ipa
            new_pos = meta[1] if meta else (vrec["pos"] if pos == "ielts_trap" or not pos else pos)
            if new_pos == "ielts_trap":
                new_pos = "noun"
            new_vi = meta[2] if meta and ("Từ bẫy" in meaning_vi or not meaning_vi) else meaning_vi
            new_ex = build_preschool_word_example(word, slug, d["example_tpl"])
            cur.execute(
                "UPDATE k12_vocab_items SET ipa=?, pos=?, meaning_vi=?, example_en=?, svg_html='', audio_key=? WHERE id=?",
                (new_ipa, new_pos, new_vi, new_ex, word, vid),
            )
            vocab_updates += 1
            cleaned_items.append((word, new_ipa, new_pos, new_vi, new_ex, emoji))

        # Delete old questions for this unit & build 47 fresh 6-type Preschool questions
        cur.execute("DELETE FROM k12_questions WHERE unit_id=?", (uid,))
        words_all = [x[0] for x in cleaned_items]
        short_vi = title_vi.split(":")[-1].strip()

        # 1. picture_sound (10)
        for idx in range(10):
            w, ipa, _, mvi, _, emo = cleaned_items[idx % len(cleaned_items)]
            dist = [x for x in words_all if x != w]
            opts = RNG.sample(dist, min(3, len(dist))) + [w]
            RNG.shuffle(opts)
            q_rows.append((
                uid, "picture_sound", "listening",
                f"Bé nghe phát âm và chọn đúng hình nghĩa '{mvi}' ({emo}):",
                w, jdumps(opts), w,
                f"{emo} {w} ({ipa}) nghĩa là '{mvi}'."
            ))

        # 2. meaning_match (10)
        for idx in range(10, 20):
            w, ipa, _, mvi, _, emo = cleaned_items[idx % len(cleaned_items)]
            dist = [x for x in words_all if x != w]
            opts = RNG.sample(dist, min(3, len(dist))) + [w]
            RNG.shuffle(opts)
            q_rows.append((
                uid, "meaning_match", "vocabulary",
                f"Từ tiếng Anh nào có nghĩa là '{mvi}' {emo}?",
                w, jdumps(opts), w,
                f"{emo} {w} ({ipa}) = {mvi}."
            ))

        # 3. missing_letter (8)
        ml_added = 0
        for w, ipa, _, mvi, _, emo in cleaned_items:
            if ml_added >= 8:
                break
            ml = make_missing_letter_prompt(w, mvi)
            if not ml:
                continue
            prompt_ml, ans_ml = ml
            q_rows.append((
                uid, "missing_letter", "spelling",
                prompt_ml, w, "[]", ans_ml,
                f"Từ đầy đủ là '{w}' ({mvi} {emo})."
            ))
            ml_added += 1

        # 4. odd_one_out (7)
        for idx in range(7):
            three = RNG.sample(words_all, 3)
            intr = d["intruders"][idx % len(d["intruders"])]
            opts = three + [intr]
            RNG.shuffle(opts)
            q_rows.append((
                uid, "odd_one_out", "vocabulary",
                f"Tìm từ KHÁC NHÓM (không thuộc chủ đề '{short_vi}'):",
                "", jdumps(opts), intr,
                f"'{intr}' không thuộc chủ đề '{short_vi}', còn {', '.join(three)} đều thuộc chủ đề này."
            ))

        # 5. unscramble (6)
        for sent_en, sent_vi in d["unscramble_sents"][:6]:
            tokens = sent_en.split()
            shuffled = tokens[:]
            RNG.shuffle(shuffled)
            if shuffled == tokens and len(shuffled) > 1:
                shuffled = shuffled[1:] + shuffled[:1]
            q_rows.append((
                uid, "unscramble", "grammar",
                "Sắp xếp các từ sau thành câu hoàn chỉnh:",
                sent_en, jdumps(shuffled), sent_en,
                f"Câu đúng: {sent_en}. ({sent_vi})."
            ))

        # 6. fill (6)
        fill_added = 0
        for w, ipa, _, mvi, ex_en, emo in reversed(cleaned_items):
            if fill_added >= 6:
                break
            if " " in w or len(w) < 3:
                continue
            pat = re.compile(rf"\b{re.escape(w)}\b", re.IGNORECASE)
            if pat.search(ex_en):
                blanked = pat.sub("_____", ex_en, count=1)
            else:
                blanked = f"I see a _____ ({mvi})."
            q_rows.append((
                uid, "fill", "vocabulary",
                f"Điền từ còn thiếu vào chỗ trống: '{blanked}' (Gợi ý: {mvi} {emo})",
                w, "[]", w.lower(),
                f"Đáp án là '{w}' ({mvi}): {ex_en}"
            ))
            fill_added += 1

    cur.executemany(
        "INSERT INTO k12_questions(unit_id, q_type, skill, prompt, audio_word, options_json, answer, explanation_vi) VALUES (?,?,?,?,?,?,?,?)",
        q_rows,
    )
    return len(units), vocab_updates, len(q_rows)


# ==============================================================================
# MISSION 1B: GRADE 12 (10 UNITS) — DEEP HANDCRAFTED THPTQG DOSSIERS
# ==============================================================================

GRADE12_DOSSIERS = {
    "grade12-unit1": {
        "topic_overview_vi": "Unit 1 tập trung vào tiểu sử các nhân vật truyền cảm hứng (nhà khoa học, bác sĩ, anh hùng, nhà hoạt động xã hội) và cách dùng thì Quá khứ đơn kết hợp Quá khứ tiếp diễn để kể lại bước ngoặt cuộc đời.",
        "vocab": [
            ("admire", "/ədˈmaɪər/", "verb", "ngưỡng mộ, khâm phục", "Students deeply admire doctors who volunteer in remote regions.", "🌟"),
            ("achievement", "/əˈtʃiːvmənt/", "noun", "thành tựu, chiến công", "Winning the Nobel Prize was the crowning achievement of her career.", "🏆"),
            ("ambition", "/æmˈbɪʃn/", "noun", "hoài bão, tham vọng", "His lifelong ambition was to provide clean water for rural villages.", "🎯"),
            ("biography", "/baɪˈɒɡrəfi/", "noun", "tiểu sử", "I read an inspiring biography about Marie Curie last weekend.", "📖"),
            ("childhood", "/ˈtʃaɪldhʊd/", "noun", "thời thơ ấu", "Despite a difficult childhood, he never gave up on his education.", "🧒"),
            ("courage", "/ˈkʌrɪdʒ/", "noun", "lòng can đảm, sự dũng cảm", "She showed remarkable courage when speaking out for equal rights.", "🦁"),
            ("dedicate", "/ˈdedɪkeɪt/", "verb", "cống hiến, hiến dâng", "Dang Thuy Tram dedicated her youth to treating wounded soldiers.", "❤️"),
            ("determination", "/dɪˌtɜːmɪˈneɪʃn/", "noun", "sự quyết tâm", "Through sheer determination, she overcame visual impairment to graduate.", "🔥"),
            ("devote", "/dɪˈvəʊt/", "verb", "dành hết (thời gian, tâm huyết)", "He devoted forty years to researching affordable vaccines.", "⏳"),
            ("diagnose", "/ˌdaɪəɡˈnəʊz/", "verb", "chẩn đoán (bệnh)", "Doctors diagnosed him with a rare illness at the age of twelve.", "🩺"),
            ("distinguished", "/dɪˈstɪŋɡwɪʃt/", "adjective", "xuất chúng, lỗi lạc", "Vo Nguyen Giap was a distinguished military strategist.", "🎖️"),
            ("drop out", "/drɒp aʊt/", "verb", "bỏ học giữa chừng", "Steve Jobs famously dropped out of college yet attended calligraphy classes.", "🚪"),
            ("generosity", "/ˌdʒenəˈrɒsəti/", "noun", "lòng hào phóng, nhân hậu", "The philanthropist is remembered for his boundless generosity.", "🤝"),
            ("heroic", "/həˈrəʊɪk/", "adjective", "anh hùng, quả cảm", "Firefighters made heroic efforts to rescue the trapped family.", "🦸"),
            ("inspire", "/ɪnˈspaɪər/", "verb", "truyền cảm hứng", "Her resilience continues to inspire millions of young learners.", "✨"),
            ("legacy", "/ˈleɡəsi/", "noun", "di sản để lại", "Great teachers leave a lasting legacy in their students' hearts.", "🏛️"),
            ("military", "/ˈmɪlɪtəri/", "adjective", "thuộc quân đội", "After military service, he returned to rebuild his hometown.", "🪖"),
            ("orphanage", "/ˈɔːfənɪdʒ/", "noun", "trại trẻ mồ côi", "Raised in an orphanage, she later funded scholarships for orphans.", "🏠"),
            ("overcome", "/ˌəʊvəˈkʌm/", "verb", "vượt qua (khó khăn)", "Athletes must overcome fear and fatigue to reach the podium.", "⛰️"),
            ("perseverance", "/ˌpɜːsəˈvɪərəns/", "noun", "sự kiên trì bền bỉ", "Success rarely comes overnight; it demands years of perseverance.", "💪"),
            ("pioneer", "/ˌpaɪəˈnɪər/", "noun", "người tiên phong", "Marie Curie was a pioneer in radioactivity research.", "🚀"),
            ("resilience", "/rɪˈzɪliəns/", "noun", "nghị lực phục hồi, kiên cường", "Resilience helps people bounce back stronger after failure.", "🌱"),
            ("resistance", "/rɪˈzɪstəns/", "noun", "cuộc kháng chiến, sự chống cự", "Brave citizens joined the national resistance against invaders.", "🛡️"),
            ("respectable", "/rɪˈspektəbl/", "adjective", "đáng kính trọng", "Through honest work, he earned a respectable reputation.", "🙏"),
            ("sacrifice", "/ˈsækrɪfaɪs/", "noun", "sự hy sinh", "We honor the immense sacrifice of past generations for peace.", "🕊️"),
            ("visionary", "/ˈvɪʒənəri/", "adjective", "có tầm nhìn xa trông rộng", "A visionary leader anticipates challenges long before others do.", "🔭"),
        ],
        "key_collocations": [
            {"en": "devote one's life to", "ipa": "/dɪˈvəʊt wʌnz laɪf tuː/", "vi": "cống hiến cả đời cho", "example": "She devoted her life to helping underprivileged children."},
            {"en": "overcome adversity", "ipa": "/ˌəʊvəˈkʌm ədˈvɜːsəti/", "vi": "vượt qua nghịch cảnh", "example": "His memoir shows how to overcome adversity with optimism."},
            {"en": "follow in someone's footsteps", "ipa": "/ˈfɒləʊ ɪn ˈsʌmwʌnz ˈfʊtsteps/", "vi": "noi gương, tiếp bước ai đó", "example": "Linh chose medicine to follow in her mother's footsteps."},
            {"en": "leave a lasting legacy", "ipa": "/liːv ə ˈlɑːstɪŋ ˈleɡəsi/", "vi": "để lại di sản bền vững", "example": "Great inventors leave a lasting legacy for humanity."},
            {"en": "drop out of college", "ipa": "/drɒp aʊt əv ˈkɒlɪdʒ/", "vi": "bỏ học đại học", "example": "Although he dropped out of college, he never stopped learning."},
            {"en": "make a significant contribution", "ipa": "/meɪk ə sɪɡˈnɪfɪkənt ˌkɒntrɪˈbjuːʃn/", "vi": "đóng góp to lớn", "example": "Vietnamese scientists made a significant contribution to agriculture."},
            {"en": "be diagnosed with", "ipa": "/bi ˌdaɪəɡˈnəʊzd wɪð/", "vi": "bị chẩn đoán mắc bệnh", "example": "Stephen Hawking was diagnosed with motor neurone disease at 21."},
            {"en": "pass away peacefully", "ipa": "/pɑːs əˈweɪ ˈpiːsfəli/", "vi": "qua đời thanh thản", "example": "The beloved professor passed away peacefully at ninety-two."},
            {"en": "look up to someone", "ipa": "/lʊk ʌp tuː ˈsʌmwʌn/", "vi": "kính trọng, ngưỡng mộ ai", "example": "Young volunteers look up to Dr. Dang Thuy Tram as a role model."},
        ],
        "word_family": [
            {"root": "admire (v)", "forms": "admiration (n), admirable (adj), admiringly (adv)", "vi": "ngưỡng mộ / sự ngưỡng mộ / đáng khâm phục"},
            {"root": "inspire (v)", "forms": "inspiration (n), inspiring (adj), inspired (adj)", "vi": "truyền cảm hứng / nguồn cảm hứng"},
            {"root": "dedicate (v)", "forms": "dedication (n), dedicated (adj)", "vi": "cống hiến / sự tận tâm"},
            {"root": "determine (v)", "forms": "determination (n), determined (adj)", "vi": "quyết tâm / sự kiên quyết"},
            {"root": "achieve (v)", "forms": "achievement (n), achievable (adj)", "vi": "đạt được / thành tựu"},
            {"root": "hero (n)", "forms": "heroine (n), heroism (n), heroic (adj)", "vi": "anh hùng / nữ anh hùng / tinh thần anh dũng"},
        ],
        "communication_dialogue": [
            {"speaker": "Mai", "en": "Which historical figure do you admire most for our presentation?", "vi": "Cậu ngưỡng mộ nhân vật lịch sử nào nhất cho bài thuyết trình?"},
            {"speaker": "Nam", "en": "Definitely Vo Nguyen Giap. His strategic brilliance and humility are unmatched.", "vi": "Chắc chắn là Đại tướng Võ Nguyên Giáp. Tài thao lược và sự khiêm nhường của Người thật phi thường."},
            {"speaker": "Mai", "en": "True! Did you know he originally taught history before leading the army?", "vi": "Đúng vậy! Cậu có biết trước khi cầm quân, Người từng là thầy giáo dạy sử không?"},
            {"speaker": "Nam", "en": "Yes, and I also admire Dr. Dang Thuy Tram for her diary written during the war.", "vi": "Có chứ, và tớ cũng rất khâm phục bác sĩ Đặng Thùy Trâm qua cuốn nhật ký thời chiến."},
            {"speaker": "Mai", "en": "Both stories show incredible resilience and sacrifice for our country.", "vi": "Cả hai câu chuyện đều thể hiện nghị lực phi thường và sự hy sinh vì đất nước."},
            {"speaker": "Nam", "en": "Let's highlight how their legacy still inspires Vietnamese youth today.", "vi": "Hãy nhấn mạnh cách di sản của họ vẫn truyền cảm hứng cho thế hệ trẻ ngày nay."},
        ],
        "writing_guide": {
            "task_prompt_en": "Write a biography (150-180 words) of a person you admire, describing their early life, challenges, major achievements, and lasting impact.",
            "outline_vi": "1. Mở bài: Giới thiệu tên, lĩnh vực nổi bật và lý do bạn ngưỡng mộ.\n2. Thân bài 1: Tuổi thơ, bước ngoặt hoặc nghịch cảnh họ gặp phải (Past Simple + Past Continuous).\n3. Thân bài 2: Thành tựu nổi bật và sự cống hiến.\n4. Kết bài: Di sản để lại và bài học cho thế hệ trẻ.",
            "band_phrases": ["Born into a humble family...", "Despite facing daunting obstacles...", "A turning point came when...", "What sets him/her apart is...", "His/Her enduring legacy continues to..."],
            "model_paragraph_en": "Among modern figures I deeply admire, Steve Jobs stands out as a visionary pioneer in technology. Born in 1955 and adopted by working-class parents, he showed curiosity about electronics from an early age. Although he dropped out of college after one semester, he was still attending calligraphy classes when he discovered his passion for design. Together with Steve Wozniak, he co-founded Apple in a modest garage, transforming personal computing forever. Even after being forced out of his own company in 1985, Jobs demonstrated remarkable resilience and later returned to launch revolutionary products like the iPhone. Until his passing in 2011, he remained dedicated to excellence. His inspiring life proves that creativity and perseverance can turn bold dreams into reality.",
        },
        "exam_tips_vi": "Đề THPTQG rất hay bẫy chia thì Quá khứ đơn vs Quá khứ tiếp diễn với 'when/while' (hành động đang xảy ra chia QKTD, hành động xen vào chia QKĐ), bẫy cụm từ 'devote/dedicate + O + to + V-ing/N' (chữ 'to' là giới từ nên đi với V-ing!), và bẫy mạo từ 'the' trước tên người nổi tiếng hay phát minh.",
        "reading_title": "Ordinary Courage, Extraordinary Legacy: The Story of Dr. Dang Thuy Tram",
        "reading_text": "Among the life stories that deeply move Vietnamese readers, few shine as brightly as that of Dr. Dang Thuy Tram. Born in 1942 in Hue into an educated family of doctors, she graduated from Hanoi Medical University with a promising future ahead. Yet in 1966, driven by patriotism and compassion, she volunteered to work at a field hospital in Duc Pho, Quang Ngai.\n\nLife on the battlefield was harsh beyond imagination. While medical supplies were running dangerously low and enemy planes were patrolling overhead, Dr. Tram treated dozens of wounded soldiers every day. Despite exhaustion and constant danger, she poured her hopes, fears, and love for her family into two small notebooks. On June 22, 1970, while she was guarding injured patients inside the clinic, she was fatally shot at only twenty-seven years old.\n\nFor thirty-five years, an American intelligence officer named Fred Whitehurst kept her diaries safe instead of burning them as ordered. In 2005, he returned the notebooks to her mother in Hanoi. Published shortly afterward, Dang Thuy Tram's Diary sold hundreds of thousands of copies worldwide. Her gentle yet unbreakable spirit reminds young people today that true heroism lies in selfless dedication.",
        "reading_vi": "Bài đọc kể về cuộc đời bác sĩ liệt sĩ Đặng Thùy Trâm: xuất thân gia đình trí thức, xung phong vào chiến trường Đức Phổ năm 1966, vượt thiếu thốn cứu thương binh và hy sinh năm 1970 ở tuổi 27. Cuốn nhật ký được cựu binh Mỹ Fred Whitehurst lưu giữ 35 năm và trao trả năm 2005 đã truyền cảm hứng sâu sắc về lòng yêu nước và sự cống hiến.",
        "reading_qa": [
            {"q": "Why did Dr. Dang Thuy Tram volunteer to go to Quang Ngai in 1966?", "a": "Driven by patriotism and compassion to treat wounded soldiers."},
            {"q": "What did Fred Whitehurst do instead of destroying her diaries?", "a": "He kept them safe for 35 years and returned them to her mother in 2005."},
            {"q": "What is the main message of her life story?", "a": "True heroism lies in selfless dedication and resilience."},
        ],
        "listening_monologue": "Welcome to Today's Biography Podcast. In 1903, Marie Curie became the first woman to win a Nobel Prize, and later the only person to win in two different sciences. While she was conducting experiments on radium in a freezing shed, she never sought wealth—she refused to patent her discovery so scientists everywhere could use it freely.",
        "speaking_prompt": "Talk about an inspiring person you admire (a historical hero, scientist, or community leader).",
        "speaking_cues": ["Who the person is and their background", "What challenges or turning points they faced", "Their greatest achievement or contribution", "Why their life story inspires you"],
        "speaking_sample": "One figure I truly admire is Professor Ton That Tung, a pioneering Vietnamese surgeon. Early in his career, hospitals lacked modern equipment, yet he remained determined to save patients suffering from liver diseases. While working tirelessly in Hanoi, he invented a revolutionary liver resection technique that cut surgery time down to minutes instead of hours. His innovation earned global respect and saved countless lives. What inspires me most is his humility and lifelong dedication to teaching young doctors. Whenever I face difficult exams, his perseverance motivates me to keep striving.",
        "grammar_lessons": [
            {
                "title_vi": "Thì Quá khứ đơn vs Quá khứ tiếp diễn (Kể lại bước ngoặt tiểu sử)",
                "formula": "Past Simple: S + V2/ed | Past Continuous: S + was/were + V-ing | When + QKĐ, QKTD / While + QKTD",
                "rules_vi": "Dùng Quá khứ tiếp diễn cho hành động đang diễn ra tại thời điểm quá khứ hoặc làm nền; Quá khứ đơn cho hành động ngắn xen vào hoặc chuỗi sự kiện liên tiếp trong tiểu sử.",
                "traps_vi": "Bẫy THPTQG: Hai hành động xảy ra song song cùng lúc đều chia was/were + V-ing với 'while'; nhưng hành động bất ngờ xen vào phải chia QKĐ.",
                "examples": [
                    "While Dr. Tram was treating patients in the forest, enemy troops approached.",
                    "Marie Curie met Pierre Curie when she was studying physics in Paris.",
                    "He graduated in 1995, moved to Da Nang, and opened a free clinic.",
                ],
            },
            {
                "title_vi": "Cấu trúc Used to / Would & Get used to",
                "formula": "S + used to + V0 (thói quen/trạng thái quá khứ) | S + be/get used to + V-ing/N (quen với)",
                "rules_vi": "Used to diễn tả thói quen hoặc trạng thái từng có trong quá khứ nay không còn; be/get used to diễn tả sự quen thuộc ở bất kỳ thì nào.",
                "traps_vi": "Tuyệt đối không dùng 'would' cho động từ chỉ trạng thái (live, have, be, admire); và nhớ sau 'be used to' là V-ing, không phải V0!",
                "examples": [
                    "In his childhood, the inventor used to read encyclopedias by candlelight.",
                    "She quickly got used to working long shifts at the rural hospital.",
                    "Did they use to live near the old orphanage?",
                ],
            },
            {
                "title_vi": "Động từ & Giới từ đặc biệt trong chủ đề Cống hiến (Devote, Dedicate, Inspire)",
                "formula": "devote/dedicate + N/oneself + TO + V-ing/N | admire sb FOR sth | be diagnosed WITH + disease",
                "rules_vi": "Cụm 'to' trong 'devote ... to' và 'dedicate ... to' là GIỚI TỪ, do đó theo sau bắt buộc là danh từ hoặc V-ing.",
                "traps_vi": "Học sinh hay nhầm chia V0 sau 'to' trong 'He devoted his life to help...', sửa đúng phải là 'to helping'.",
                "examples": [
                    "Nelson Mandela devoted his life to fighting against racial injustice.",
                    "We admire volunteer teachers for bringing literacy to remote highlands.",
                    "Stephen Hawking was diagnosed with a rare illness at age twenty-one.",
                ],
            },
        ],
        "custom_questions": [
            ("word_form", "vocabulary", "Her extraordinary ______ (PERSEVERE) helped her become the first female pilot in the region.", "", "[]", "perseverance", "Sau tính từ 'extraordinary' cần danh từ: persevere -> perseverance (sự kiên trì)."),
            ("word_form", "vocabulary", "He is widely respected for his lifelong ______ (DEDICATE) to pediatric medicine.", "", "[]", "dedication", "Sau tính từ sở hữu và tính từ 'lifelong' cần danh từ: dedicate -> dedication."),
            ("word_form", "vocabulary", "Reading biographies of ______ (INSPIRE) scientists motivates students to pursue research.", "", "[]", "inspiring", "Bổ nghĩa cho danh từ 'scientists' mang nghĩa 'truyền cảm hứng' dùng tính từ chủ động 'inspiring'."),
            ("word_form", "vocabulary", "Despite extreme poverty, she showed remarkable ______ (RESILIENT) and earned a full scholarship.", "", "[]", "resilience", "Sau tính từ 'remarkable' cần danh từ: resilient -> resilience (nghị lực vượt khó)."),
            ("word_form", "vocabulary", "Vo Nguyen Giap was one of the most ______ (DISTINGUISH) generals of the twentieth century.", "", "[]", "distinguished", "Trước danh từ 'generals' cần tính từ 'distinguished' (lỗi lạc, xuất chúng)."),
            ("word_form", "vocabulary", "The philanthropist's ______ (GENEROUS) funded clean water systems for thirty villages.", "", "[]", "generosity", "Sau sở hữu cách 'philanthropist's' cần danh từ: generous -> generosity."),
            ("error_spot", "grammar", "(A) While Marie Curie (B) conducted experiments in Paris, her husband (C) was helping her (D) record measurements.", "", '["A","B","C","D"]', "B", "Sửa 'conducted' -> 'was conducting' vì hai hành động diễn ra song song trong quá khứ (While + QKTD, QKTD)."),
            ("error_spot", "grammar", "He (A) devoted his entire (B) career (C) to develop affordable medicine (D) for rural patients.", "", '["A","B","C","D"]', "C", "Sửa 'to develop' -> 'to developing' vì cấu trúc devote sth to + V-ing."),
            ("error_spot", "grammar", "Although she (A) used to living in a small village, she (B) adapted quickly (C) when she (D) moved to London.", "", '["A","B","C","D"]', "A", "Sửa 'used to living' -> 'used to live' (thói quen/trạng thái trong quá khứ: used to + V0)."),
            ("error_spot", "grammar", "The young surgeon (A) was diagnosing (B) with a serious illness, (C) yet she never abandoned (D) her patients.", "", '["A","B","C","D"]', "A", "Sửa 'was diagnosing' -> 'was diagnosed' (câu bị động: be diagnosed with + bệnh)."),
            ("error_spot", "grammar", "When the power (A) was going out, the scientist (B) was still writing (C) her final report (D) in the lab.", "", '["A","B","C","D"]', "A", "Sửa 'was going out' -> 'went out' (hành động ngắn xen vào hành động đang diễn ra chia QKĐ)."),
            ("error_spot", "grammar", "Every student in our class (A) looks up (B) for Dr. Ton That Tung (C) because of his (D) selfless sacrifice.", "", '["A","B","C","D"]', "B", "Sửa 'for' -> 'to' vì cụm động từ đúng là 'look up to someone' (ngưỡng mộ ai)."),
            ("rewrite", "grammar", "He spent all his adult life helping underprivileged orphans in mountainous areas.", "", '["He devoted all his adult life to helping underprivileged orphans in mountainous areas.","He devoted all his adult life to help underprivileged orphans in mountainous areas.","He was used to devote all his adult life to helping underprivileged orphans.","All his adult life was devoted to help underprivileged orphans in mountainous areas."]', "He devoted all his adult life to helping underprivileged orphans in mountainous areas.", "Cấu trúc đồng nghĩa: spend time V-ing = devote one's life to V-ing."),
            ("rewrite", "grammar", "During her stay in Paris, she met the scientist who later became her husband.", "", '["While she was staying in Paris, she met the scientist who later became her husband.","While she stayed in Paris, she was meeting the scientist who later became her husband.","When she was meeting the scientist, she stayed in Paris.","Before staying in Paris, she had met the scientist who became her husband."]', "While she was staying in Paris, she met the scientist who later became her husband.", "During + cụm danh từ = While + QKTD (hành động nền), hành động xen vào chia QKĐ (met)."),
            ("rewrite", "grammar", "In the past, my grandfather worked as a village teacher, but now he is retired.", "", '["My grandfather used to work as a village teacher before he retired.","My grandfather was used to working as a village teacher.","My grandfather would be a village teacher before retiring.","My grandfather got used to work as a village teacher."]', "My grandfather used to work as a village teacher before he retired.", "Trạng thái/nghề nghiệp từng làm trong quá khứ nay không còn dùng 'used to + V0'."),
            ("rewrite", "grammar", "Many young doctors are inspired by Dr. Dang Thuy Tram's heroic diary.", "", '["Dr. Dang Thuy Tram\'s heroic diary gives inspiration to many young doctors.","Dr. Dang Thuy Tram\'s heroic diary was inspiring from many young doctors.","Many young doctors inspire Dr. Dang Thuy Tram with her heroic diary.","Dr. Dang Thuy Tram\'s heroic diary prevents young doctors from quitting."]', "Dr. Dang Thuy Tram's heroic diary gives inspiration to many young doctors.", "be inspired by X = X gives inspiration to / inspires sb."),
            ("rewrite", "grammar", "Despite having lost his sight, the musician continued composing brilliant songs.", "", '["Although he lost his sight, the musician continued composing brilliant songs.","Because he lost his sight, the musician continued composing brilliant songs.","Despite he lost his sight, the musician continued composing brilliant songs.","In spite of he had lost his sight, the musician kept composing."]', "Although he lost his sight, the musician continued composing brilliant songs.", "Despite + V-ing/N = Although + S + V. Không dùng 'Despite + S + V'."),
            ("rewrite", "grammar", "She walked into the hall. At that exact moment, the audience applauded warmly.", "", '["When she walked into the hall, the audience was applauding warmly.","While she walked into the hall, the audience applauded.","As soon as she was walking into the hall, the audience had applauded.","Before she walked into the hall, the audience was applauding."]', "When she walked into the hall, the audience was applauding warmly.", "Hành động đang diễn ra (was applauding) khi hành động ngắn xảy đến (walked)."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần gạch chân phát âm KHÁC: (ed) ở cuối động từ:", "", '["admir(ed)","inspir(ed)","devot(ed)","achiev(ed)"]', "devot(ed)", "devoted phát âm /ɪd/ (tận cùng t), còn admired, inspired, achieved phát âm /d/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["c(ou)rage","y(ou)ng","t(ou)ch","r(ou)te"]', "r(ou)te", "route phát âm /uː/, trong khi courage, young, touch đều phát âm /ʌ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["h(e)ro","g(e)nerous","d(e)dicate","r(e)sidential"]', "h(e)ro", "hero phát âm /ɪə/, còn generous, dedicate, residential phát âm /e/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["admire","devote","inspire","hero"]', "hero", "hero nhấn âm 1 (/ˈhɪərəʊ/), còn admire, devote, inspire nhấn âm 2."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["biography","achievement","generous","resilience"]', "generous", "generous nhấn âm 1 (/ˈdʒenərəs/), còn biography, achievement, resilience nhấn âm 2."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["ambition","sacrifice","orphanage","childhood"]', "ambition", "ambition nhấn âm 2 (/æmˈbɪʃn/), còn sacrifice (/ˈsækrɪfaɪs/), orphanage (/ˈɔːfənɪdʒ/) và childhood (/ˈtʃaɪldhʊd/) đều nhấn âm 1."),
            ("reading_cloze", "reading", "Đoạn văn: 'Born into a poor family, Dr. Nguyen still (1) _____ his life to treating rural villagers.' Chọn đáp án đúng cho (1):", "", '["devoted","prevented","avoided","ignored"]', "devoted", "Cụm cố định: devote one's life to V-ing (cống hiến cả đời cho)."),
            ("reading_cloze", "reading", "Đoạn văn: 'While he (2) _____ at the small clinic, a severe storm struck the village.' Chọn đáp án đúng cho (2):", "", '["was working","worked","has worked","works"]', "was working", "Hành động đang diễn ra trong quá khứ khi có hành động khác xen vào chia was/were + V-ing."),
            ("reading_cloze", "reading", "Đoạn văn: 'His remarkable (3) _____ in the face of danger earned everyone's deep respect.' Chọn đáp án đúng cho (3):", "", '["courage","courageous","courageously","encourage"]', "courage", "Sau tính từ 'remarkable' cần danh từ 'courage' (lòng can đảm)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Many young graduates later chose to follow in his (4) _____ and serve remote areas.' Chọn đáp án đúng cho (4):", "", '["footsteps","footprints","directions","journeys"]', "footsteps", "Thành ngữ chuẩn: follow in someone's footsteps (tiếp bước ai đó)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Even decades later, his inspiring (5) _____ continues to motivate medical students.' Chọn đáp án đúng cho (5):", "", '["legacy","barrier","symptom","habit"]', "legacy", "legacy (di sản để lại) phù hợp ngữ cảnh truyền cảm hứng."),
        ],
    },
}

GRADE12_DOSSIERS.update({
    "grade12-unit2": {
        "topic_overview_vi": "Unit 2 khám phá Thế giới đa văn hóa (bản sắc văn hóa, sốc văn hóa, giao thoa ẩm thực - lễ hội, toàn cầu hóa) cùng chuyên đề Mạo từ (a/an/the/zero article) và Cụm động từ.",
        "vocab": [
            ("multicultural", "/ˌmʌltiˈkʌltʃərəl/", "adjective", "đa văn hóa", "Toronto is celebrated as a vibrant multicultural metropolis.", "🌍"),
            ("identity", "/aɪˈdentəti/", "noun", "bản sắc, danh tính", "Traditional costumes help preserve a community's cultural identity.", "🪪"),
            ("diversity", "/daɪˈvɜːsəti/", "noun", "sự đa dạng", "Cultural diversity enriches art, music, and daily life in cities.", "🌈"),
            ("assimilate", "/əˈsɪməleɪt/", "verb", "hòa nhập, đồng hóa", "Newcomers often balance learning local customs while keeping roots.", "🤝"),
            ("integrate", "/ˈɪntɪɡreɪt/", "verb", "hội nhập, hòa hợp", "Language classes help immigrants integrate smoothly into society.", "🧩"),
            ("custom", "/ˈkʌstəm/", "noun", "phong tục, tập quán", "Removing shoes before entering a home is a respectful Asian custom.", "🏮"),
            ("tradition", "/trəˈdɪʃn/", "noun", "truyền thống", "Making chung cakes at Tet is a cherished Vietnamese tradition.", "🎋"),
            ("heritage", "/ˈherɪtɪdʒ/", "noun", "di sản", "Hoi An Ancient Town is recognized as a world cultural heritage site.", "🏯"),
            ("cuisine", "/kwɪˈziːn/", "noun", "ẩm thực", "Vietnamese cuisine wins global praise for fresh herbs and balance.", "🍜"),
            ("specialty", "/ˈspeʃəlti/", "noun", "đặc sản", "Bun cha and pho are Hanoi's most famous culinary specialties.", "🍲"),
            ("festival", "/ˈfestɪvl/", "noun", "lễ hội", "The Mid-Autumn Festival brings families together under lantern light.", "🎇"),
            ("ceremony", "/ˈserəməni/", "noun", "nghi lễ", "The opening ceremony featured folk dances from fifty ethnic groups.", "🎊"),
            ("globalisation", "/ˌɡləʊbəlaɪˈzeɪʃn/", "noun", "toàn cầu hóa", "Globalisation allows music and films to cross borders in seconds.", "🌐"),
            ("melting pot", "/ˈmeltɪŋ pɒt/", "noun", "nơi giao thoa đa văn hóa", "London acts as a melting pot where over three hundred languages meet.", "🫖"),
            ("culture shock", "/ˈkʌltʃə ʃɒk/", "noun", "sốc văn hóa", "Students studying abroad may experience culture shock during month one.", "😲"),
            ("cross-cultural", "/ˌkrɒs ˈkʌltʃərəl/", "adjective", "giao thoa văn hóa", "Cross-cultural communication requires empathy and active listening.", "🗣️"),
            ("stereotype", "/ˈsteriətaɪp/", "noun", "định kiến, khuôn mẫu", "Travel breaks down unfair stereotypes about unfamiliar countries.", "🧠"),
            ("tolerance", "/ˈtɒlərəns/", "noun", "lòng khoan dung, tôn trọng", "Schools promote tolerance and mutual respect among diverse peers.", "🕊️"),
            ("etiquette", "/ˈetɪket/", "noun", "phép lịch sự, nghi thức", "Dining etiquette varies widely from chopsticks in Asia to forks in Europe.", "🍽️"),
            ("hospitality", "/ˌhɒspɪˈtæləti/", "noun", "lòng hiếu khách", "Foreign visitors warmly remember Vietnamese hospitality.", "🏡"),
            ("ancestor", "/ˈænsestər/", "noun", "tổ tiên", "Families light incense to honor their ancestors during Tet.", "🕯️"),
            ("authentic", "/ɔːˈθentɪk/", "adjective", "nguyên bản, đích thực", "Tourists seek authentic street food rather than tourist traps.", "✨"),
            ("trend", "/trend/", "noun", "xu hướng", "Fusion cooking is a growing trend in modern restaurants.", "📈"),
            ("origin", "/ˈɒrɪdʒɪn/", "noun", "nguồn gốc", "Historians traced the origin of the folk song back centuries.", "📜"),
            ("fascinating", "/ˈfæsɪneɪtɪŋ/", "adjective", "hấp dẫn, lôi cuốn", "Learning about indigenous festivals is truly fascinating.", "🤩"),
            ("appreciate", "/əˈpriːʃieɪt/", "verb", "trân trọng, đánh giá cao", "Living overseas taught her to appreciate her native culture even more.", "💛"),
        ],
        "key_collocations": [
            {"en": "preserve cultural identity", "ipa": "/prɪˈzɜːv ˈkʌltʃərəl aɪˈdentəti/", "vi": "gìn giữ bản sắc văn hóa", "example": "Young artists preserve cultural identity through modern folk music."},
            {"en": "experience culture shock", "ipa": "/ɪkˈspɪəriəns ˈkʌltʃə ʃɒk/", "vi": "trải qua sốc văn hóa", "example": "Many exchange students experience culture shock in their first weeks."},
            {"en": "bridge the cultural divide", "ipa": "/brɪdʒ ðə ˈkʌltʃərəl dɪˈvaɪd/", "vi": "thu hẹp khoảng cách văn hóa", "example": "International food fairs help bridge the cultural divide."},
            {"en": "gain popularity worldwide", "ipa": "/ɡeɪn ˌpɒpjuˈlærəti ˌwɜːldˈwaɪd/", "vi": "trở nên phổ biến toàn cầu", "example": "Vietnamese banh mi has gained popularity worldwide."},
            {"en": "break down stereotypes", "ipa": "/breɪk daʊn ˈsteriətaɪps/", "vi": "phá bỏ định kiến", "example": "Open dialogue helps break down stereotypes between nations."},
            {"en": "keep customs alive", "ipa": "/kiːp ˈkʌstəmz əˈlaɪv/", "vi": "giữ cho phong tục sống mãi", "example": "Community clubs organize workshops to keep traditional customs alive."},
            {"en": "show mutual respect", "ipa": "/ʃəʊ ˈmjuːtʃuəl rɪˈspekt/", "vi": "thể hiện sự tôn trọng lẫn nhau", "example": "Diverse workplaces thrive when colleagues show mutual respect."},
            {"en": "blend into a new society", "ipa": "/blend ˈɪntuː ə njuː səˈsaɪəti/", "vi": "hòa nhập vào xã hội mới", "example": "Learning local idioms helps newcomers blend into a new society."},
        ],
        "word_family": [
            {"root": "culture (n)", "forms": "cultural (adj), culturally (adv), multicultural (adj)", "vi": "văn hóa / thuộc văn hóa / đa văn hóa"},
            {"root": "diverse (adj)", "forms": "diversity (n), diversify (v)", "vi": "đa dạng / sự đa dạng / đa dạng hóa"},
            {"root": "identify (v)", "forms": "identity (n), identical (adj)", "vi": "nhận diện / bản sắc / giống hệt"},
            {"root": "global (adj)", "forms": "globalise (v), globalisation (n), globally (adv)", "vi": "toàn cầu / toàn cầu hóa"},
            {"root": "tradition (n)", "forms": "traditional (adj), traditionally (adv)", "vi": "truyền thống / theo truyền thống"},
            {"root": "origin (n)", "forms": "originate (v), original (adj), originally (adv)", "vi": "nguồn gốc / bắt nguồn / ban đầu"},
        ],
        "communication_dialogue": [
            {"speaker": "Linh", "en": "Did you enjoy the International Cultural Day at our school yesterday?", "vi": "Cậu có thích Ngày hội Văn hóa Quốc tế ở trường hôm qua không?"},
            {"speaker": "Tom", "en": "It was amazing! I tasted pho, sushi, and tacos all in one afternoon.", "vi": "Tuyệt vời luôn! Tớ được thử cả phở, sushi và tacos trong một buổi chiều."},
            {"speaker": "Linh", "en": "That's the beauty of a multicultural event—food brings everyone closer.", "vi": "Đó là vẻ đẹp của sự kiện đa văn hóa—ẩm thực gắn kết mọi người lại gần nhau."},
            {"speaker": "Tom", "en": "At first, I felt a bit of culture shock when I moved to Hanoi, especially with traffic!", "vi": "Ban đầu tớ hơi sốc văn hóa khi mới chuyển tới Hà Nội, nhất là giao thông!"},
            {"speaker": "Linh", "en": "Haha, totally understandable! How did you adapt so fast?", "vi": "Haha, dễ hiểu mà! Sao cậu thích nghi nhanh thế?"},
            {"speaker": "Tom", "en": "Local hospitality helped a lot. Neighbors invited me to dinner and taught me Vietnamese etiquette.", "vi": "Lòng hiếu khách của người dân giúp tớ rất nhiều. Hàng xóm mời ăn tối và chỉ tớ phép lịch sự Việt Nam."},
        ],
        "writing_guide": {
            "task_prompt_en": "Write an opinion essay (150-180 words) on whether globalisation threatens or enriches local cultural identity.",
            "outline_vi": "1. Mở bài: Nêu bối cảnh toàn cầu hóa và quan điểm cá nhân (cơ hội nhiều hơn nếu biết chọn lọc).\n2. Thân bài 1: Lợi ích giao lưu văn hóa (ẩm thực, âm nhạc, hiểu biết đa chiều).\n3. Thân bài 2: Thách thức đồng hóa ở giới trẻ và cách gìn giữ di sản.\n4. Kết bài: Khẳng định hòa nhập nhưng không hòa tan.",
            "band_phrases": ["In an increasingly interconnected world...", "Far from erasing heritage...", "Globalisation acts as a double-edged sword...", "Preserving indigenous customs requires...", "Integrating without losing one's roots..."],
            "model_paragraph_en": "In an increasingly interconnected world, some fear that globalisation may dilute local traditions. However, I believe it enriches cultural diversity when communities actively protect their heritage. On one hand, cross-cultural exchange exposes young people to international art, cuisine, and fresh perspectives, breaking down outdated stereotypes and fostering tolerance. For instance, Vietnamese pho and ao dai now enjoy global admiration. On the other hand, blindly imitating foreign lifestyles can weaken native languages and customs. Therefore, schools and families play a vital role in keeping traditional festivals alive while welcoming positive global trends. Ultimately, cultural exchange works best when nations integrate confidently without losing their unique identity.",
        },
        "exam_tips_vi": "Chuyên đề Mạo từ (a/an/the/Ø) rất hay xuất hiện trong đề THPTQG: KHÔNG dùng 'the' trước bữa ăn (breakfast/lunch), môn thể thao, ngôn ngữ, hay tên quốc gia số ít (Viet Nam); NHƯNG DÙNG 'the' trước quốc gia số nhiều/có từ Republic/Kingdom (the USA, the UK), nhạc cụ (play the guitar), dãy núi/sông/đại dương.",
        "reading_title": "Unity in Diversity: Thriving in a Multicultural World",
        "reading_text": "Walk down a bustling avenue in Singapore, London, or Ho Chi Minh City today and you will hear multiple languages within a single block. Thanks to globalisation, international study, and modern travel, societies have become more multicultural than ever before. Instead of living in isolated bubbles, people from diverse backgrounds now share classrooms, workplaces, and neighborhoods.\n\nThis cultural diversity brings remarkable rewards. Exposure to unfamiliar traditions encourages tolerance and challenges narrow stereotypes. When students collaborate in cross-cultural teams, they approach problems from wider angles and communicate with greater empathy. Culinary traditions also flourish: local chefs creatively blend traditional herbs with global techniques, introducing authentic national dishes to enthusiastic diners worldwide.\n\nNevertheless, rapid cultural exchange presents real challenges. Newcomers frequently experience culture shock when adapting to different social etiquette or humor. At the same time, younger generations sometimes worry that global pop trends may overshadow indigenous languages and folk festivals. The solution lies not in rejecting outside influence, but in balancing openness with pride. By teaching heritage alongside global skills, multicultural societies celebrate both shared humanity and distinct identity.",
        "reading_vi": "Bài đọc phân tích bức tranh thế giới đa văn hóa: sự giao thoa ngôn ngữ, giáo dục và ẩm thực giúp nâng cao lòng khoan dung, tư duy đa chiều và xóa bỏ định kiến; đồng thời chỉ ra thách thức về sốc văn hóa và nguy cơ mai một bản sắc bản địa, đề xuất cân bằng giữa cởi mở hội nhập và tự hào di sản.",
        "reading_qa": [
            {"q": "How does working in cross-cultural teams benefit students?", "a": "It helps them solve problems from wider angles and build empathy."},
            {"q": "What challenges can rapid cultural exchange cause?", "a": "Culture shock for newcomers and concern over losing indigenous customs."},
            {"q": "What solution does the author propose?", "a": "Balancing openness to global trends with pride in local heritage."},
        ],
        "listening_monologue": "Welcome to Cultural Crossroads. Today we explore etiquette around the dinner table. In Japan and Viet Nam, sticking chopsticks upright in a bowl of rice is considered impolite because it resembles incense for ancestors. Meanwhile, in many Middle Eastern homes, accepting a cup of tea or coffee from your host is an important sign of respect and hospitality.",
        "speaking_prompt": "Describe a traditional cultural festival or dish from your country and explain why it matters in a multicultural world.",
        "speaking_cues": ["Name the festival or traditional dish", "Describe key customs or ingredients", "Explain how foreigners react to it", "Why preserving it matters today"],
        "speaking_sample": "One tradition I love sharing with international friends is Tet, the Vietnamese Lunar New Year. Days before Tet, families clean their houses, decorate with peach blossoms, and wrap square banh chung from sticky rice, mung beans, and pork. It is a heartfelt occasion to honor ancestors and wish relatives good health. Whenever foreign visitors join my family's Tet feast, they are amazed by our warm hospitality and the symbolism behind each dish. In a fast-globalising world, keeping festivals like Tet alive ensures young people stay rooted in their identity while welcoming friends from every culture.",
        "grammar_lessons": [
            {
                "title_vi": "Mạo từ xác định (the), không xác định (a/an) & Mạo từ rỗng (Ø)",
                "formula": "a/an + N đếm được số ít (lần đầu) | the + N xác định / duy nhất / nhạc cụ | Ø + N số nhiều/không đếm được nói chung, ngôn ngữ, bữa ăn",
                "rules_vi": "Dùng 'the' trước tên sông, biển, dãy núi, nhạc cụ (play the piano), so sánh nhất, quốc gia số nhiều (the Philippines, the Netherlands). Không dùng mạo từ trước tên môn học, bữa ăn, ngôn ngữ (speak English).",
                "traps_vi": "Bẫy: 'an hour' (âm câm h), 'a university' (phát âm /j/), 'go to school' (mục đích học -> Ø) vs 'go to the school' (đến thăm tòa nhà trường).",
                "examples": [
                    "The United Kingdom is famous for its multicultural cities.",
                    "She plays the dan bau beautifully at international festivals.",
                    "We usually have pho for breakfast before learning English.",
                ],
            },
            {
                "title_vi": "Cụm động từ (Phrasal Verbs) chủ đề Giao thoa văn hóa",
                "formula": "get over (vượt qua) | blend in with (hòa nhập) | pass down (truyền lại) | look down on (coi thường) | catch on (trở nên phổ biến)",
                "rules_vi": "Nghĩa của phrasal verb thường khác nghĩa gốc của động từ đơn. Cần phân biệt cụm tách được (bring back something / bring it back) và cụm không tách (look after).",
                "traps_vi": "Nếu tân ngữ là đại từ (it/them), BẮT BUỘC đặt giữa động từ và tiểu từ: 'pass it down', không nói 'pass down it'.",
                "examples": [
                    "Artisans pass down traditional pottery techniques from generation to generation.",
                    "It took months for him to get over culture shock and blend in.",
                    "Korean street food quickly caught on among Vietnamese teenagers.",
                ],
            },
            {
                "title_vi": "Câu chẻ (Cleft Sentences) nhấn mạnh yếu tố văn hóa",
                "formula": "It is / was + [Thành phần nhấn mạnh] + that / who + V...",
                "rules_vi": "Dùng câu chẻ để làm nổi bật chủ ngữ, tân ngữ hoặc trạng ngữ thời gian/nơi chốn trong câu mô tả văn hóa.",
                "traps_vi": "Chú ý thì của 'is/was' phải khớp với động từ mệnh đề sau; không dùng 'which' khi nhấn mạnh trạng ngữ chỉ nơi chốn/thời gian, luôn dùng 'that'.",
                "examples": [
                    "It is Vietnamese hospitality that leaves the strongest impression on tourists.",
                    "It was in Hoi An that we discovered authentic Cao Lau noodles.",
                    "It is through language that communities preserve their shared heritage.",
                ],
            },
        ],
        "custom_questions": [
            ("word_form", "vocabulary", "Cultural ______ (DIVERSE) makes urban communities more creative and resilient.", "", "[]", "diversity", "Sau tính từ 'Cultural' cần danh từ: diverse -> diversity (sự đa dạng)."),
            ("word_form", "vocabulary", "Local residents welcomed the exchange students with extraordinary ______ (HOSPITABLE).", "", "[]", "hospitality", "Sau tính từ 'extraordinary' cần danh từ: hospitable -> hospitality (lòng hiếu khách)."),
            ("word_form", "vocabulary", "Many travelers visit Hue to taste ______ (AUTHENTICITY) royal dishes.", "", "[]", "authentic", "Trước danh từ 'royal dishes' cần tính từ: authenticity -> authentic (nguyên bản)."),
            ("word_form", "vocabulary", "Rapid ______ (GLOBAL) has connected youth across continents through music and cinema.", "", "[]", "globalisation", "Làm chủ ngữ trước động từ 'has connected' cần danh từ: globalisation (hoặc globalization)."),
            ("word_form", "vocabulary", "Artisans work hard to ensure folk crafts remain ______ (CULTURE) meaningful to youth.", "", "[]", "culturally", "Trước tính từ 'meaningful' cần trạng từ: culture -> culturally."),
            ("word_form", "vocabulary", "Studying abroad teaches young people greater ______ (TOLERATE) toward different lifestyles.", "", "[]", "tolerance", "Sau tính từ 'greater' cần danh từ: tolerate -> tolerance (lòng khoan dung)."),
            ("error_spot", "grammar", "After moving to (A) the Tokyo, she experienced (B) a brief period of (C) culture shock before (D) adapting smoothly.", "", '["A","B","C","D"]', "A", "Sửa 'the Tokyo' -> 'Tokyo' (không dùng mạo từ 'the' trước tên thành phố)."),
            ("error_spot", "grammar", "He can play (A) piano wonderfully, (B) which helps him make friends (C) at every (D) multicultural camp.", "", '["A","B","C","D"]', "A", "Sửa 'piano' -> 'the piano' (dùng 'the' trước tên nhạc cụ sau động từ 'play')."),
            ("error_spot", "grammar", "Traditional recipes (A) are passed (B) out from grandmothers (C) to granddaughters to preserve (D) family identity.", "", '["A","B","C","D"]', "B", "Sửa 'passed out' (ngất xỉu) -> 'passed down' (truyền lại qua các thế hệ)."),
            ("error_spot", "grammar", "It was (A) warm hospitality (B) which convinced the travelers (C) to extend their stay (D) in Ninh Binh.", "", '["A","B","C","D"]', "B", "Sửa 'which' -> 'that' trong cấu trúc câu chẻ: It was + N + that + V."),
            ("error_spot", "grammar", "Learning (A) a foreign language is (B) an useful way to (C) break down cultural (D) stereotypes.", "", '["A","B","C","D"]', "B", "Sửa 'an useful' -> 'a useful' vì 'useful' bắt đầu bằng âm /j/ (phụ âm)."),
            ("error_spot", "grammar", "Tourists often have (A) the breakfast early so they can (B) visit (C) the floating market (D) before sunrise.", "", '["A","B","C","D"]', "A", "Sửa 'the breakfast' -> 'breakfast' (không dùng 'the' trước bữa ăn nói chung)."),
            ("rewrite", "grammar", "Vietnamese cuisine leaves a deep impression on international visitors.", "", '["It is Vietnamese cuisine that leaves a deep impression on international visitors.","It was Vietnamese cuisine which leaves a deep impression on international visitors.","What Vietnamese cuisine leaves is a deep impression on international visitors.","That is Vietnamese cuisine leaving a deep impression on international visitors."]', "It is Vietnamese cuisine that leaves a deep impression on international visitors.", "Câu chẻ nhấn mạnh chủ ngữ hiện tại: It is + S + that + V..."),
            ("rewrite", "grammar", "Although globalisation brings modern trends, traditional festivals remain vital.", "", '["In spite of modern trends brought by globalisation, traditional festivals remain vital.","Because of modern trends brought by globalisation, traditional festivals remain vital.","Despite globalisation brings modern trends, traditional festivals remain vital.","Unless globalisation brings modern trends, traditional festivals remain vital."]', "In spite of modern trends brought by globalisation, traditional festivals remain vital.", "Although + mệnh đề = In spite of / Despite + cụm danh từ."),
            ("rewrite", "grammar", "Lan spent an hour preparing ingredients for the traditional family meal.", "", '["It took Lan an hour to prepare ingredients for the traditional family meal.","It took Lan a hour to prepare ingredients for the traditional family meal.","Lan was taking an hour preparing ingredients for the traditional family meal.","Preparing ingredients spent Lan an hour for the traditional family meal."]', "It took Lan an hour to prepare ingredients for the traditional family meal.", "spend + time + V-ing = It takes/took + sb + time + to V (lưu ý 'an hour' vì h câm)."),
            ("rewrite", "grammar", "No other city in the region is as culturally diverse as Singapore.", "", '["Singapore is the most culturally diverse city in the region.","Singapore is more culturally diverse than a city in the region.","Singapore is less culturally diverse than any other city in the region.","Every city in the region is as culturally diverse as Singapore."]', "Singapore is the most culturally diverse city in the region.", "So sánh bằng phủ định (No other... as adj as) = So sánh nhất (the most...)."),
            ("rewrite", "grammar", "Local clubs hold folk workshops so that customs will not fade away.", "", '["Local clubs hold folk workshops in order to keep customs alive.","Local clubs hold folk workshops so as not to keep customs alive.","Local clubs hold folk workshops because customs faded away.","Local clubs hold folk workshops despite keeping customs alive."]', "Local clubs hold folk workshops in order to keep customs alive.", "so that + S + will not fade away = in order to keep customs alive."),
            ("rewrite", "grammar", "You should learn basic dining etiquette before visiting another country.", "", '["It is advisable for you to learn basic dining etiquette before visiting another country.","You are forbidden to learn basic dining etiquette before visiting another country.","You needn\'t learn basic dining etiquette before visiting another country.","You had better not learn basic dining etiquette before visiting another country."]', "It is advisable for you to learn basic dining etiquette before visiting another country.", "should + V0 = It is advisable for sb to V0."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["c(u)stom","c(u)lture","m(u)lticultural","c(u)isine"]', "c(u)isine", "cuisine phát âm /kwɪˈziːn/ (âm /ɪ/ hoặc /wɪ/), còn custom, culture, multicultural phát âm /ʌ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["(h)eritage","(h)ospitality","(h)onor","(h)istory"]', "(h)onor", "honor có âm 'h' câm (/ˈɒnər/), còn heritage, hospitality, history đều phát âm /h/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["f(e)stival","c(e)remony","st(e)reotype","appreciat(e)"]', "appreciat(e)", "chữ 'e' cuối trong appreciate câm, còn 'e' trong festival, ceremony, stereotype phát âm /e/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["diversity","identity","etiquette","society"]', "etiquette", "etiquette nhấn âm 1 (/ˈetɪket/), còn diversity, identity, society nhấn âm 2."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["festival","heritage","tradition","ancestor"]', "tradition", "tradition nhấn âm 2 (/trəˈdɪʃn/), còn festival, heritage, ancestor nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["cuisine","custom","trend","culture"]', "cuisine", "cuisine nhấn âm 2 (/kwɪˈziːn/), còn custom, trend, culture nhấn âm 1."),
            ("reading_cloze", "reading", "Đoạn văn: 'Living in a (1) _____ city allows residents to enjoy diverse music and food.' Chọn đáp án cho (1):", "", '["multicultural","isolated","monotonous","deserted"]', "multicultural", "multicultural (đa văn hóa) hợp nghĩa với 'diverse music and food'."),
            ("reading_cloze", "reading", "Đoạn văn: 'However, international students sometimes experience (2) _____ during their first month abroad.' Chọn đáp án cho (2):", "", '["culture shock","traffic jam","homework","daydream"]', "culture shock", "Cụm danh từ cố định: experience culture shock (trải qua sốc văn hóa)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Joining local clubs helps newcomers (3) _____ smoothly into the community.' Chọn đáp án cho (3):", "", '["integrate","isolate","separate","hesitate"]', "integrate", "integrate into (hòa nhập vào) cộng đồng."),
            ("reading_cloze", "reading", "Đoạn văn: 'At the same time, festivals help citizens (4) _____ their priceless cultural identity.' Chọn đáp án cho (4):", "", '["preserve","destroy","ignore","abandon"]', "preserve", "Collocation: preserve cultural identity (gìn giữ bản sắc văn hóa)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Ultimately, mutual respect helps break down (5) _____ between nations.' Chọn đáp án cho (5):", "", '["stereotypes","traditions","cuisines","ceremonies"]', "stereotypes", "Collocation: break down stereotypes (phá bỏ định kiến)."),
        ],
    },
    "grade12-unit3": {
        "topic_overview_vi": "Unit 3 xoay quanh Lối sống xanh (Green Living): giảm rác thải nhựa dùng một lần, ủ phân hữu cơ, tiết kiệm năng lượng và bảo vệ môi trường bền vững — kết hợp Động từ đi với giới từ & Mệnh đề quan hệ chỉ cả mệnh đề (, which).",
        "vocab": [
            ("sustainable", "/səˈsteɪnəbl/", "adjective", "bền vững", "Cities are investing in sustainable public transport to cut emissions.", "♻️"),
            ("eco-friendly", "/ˌiːkəʊ ˈfrendli/", "adjective", "thân thiện với môi trường", "Bamboo toothbrushes offer an eco-friendly alternative to plastic.", "🌿"),
            ("carbon footprint", "/ˌkɑːbən ˈfʊtprɪnt/", "noun", "dấu chân carbon (lượng khí thải)", "Cycling to school significantly shrinks your personal carbon footprint.", "👣"),
            ("biodegradable", "/ˌbaɪəʊdɪˈɡreɪdəbl/", "adjective", "có thể phân hủy sinh học", "Supermarkets now pack vegetables in biodegradable banana leaves.", "🍃"),
            ("single-use", "/ˌsɪŋɡl ˈjuːs/", "adjective", "dùng một lần", "Banning single-use plastic straws helps keep oceans cleaner.", "🥤"),
            ("compost", "/ˈkɒmpɒst/", "noun", "phân hữu cơ (từ rác thải thực vật)", "Vegetable peels can be turned into rich compost for garden soil.", "🌱"),
            ("decompose", "/ˌdiːkəmˈpəʊz/", "verb", "phân hủy", "Plastic bottles take hundreds of years to decompose in landfills.", "⏳"),
            ("landfill", "/ˈlændfɪl/", "noun", "bãi chôn lấp rác", "Sorting waste at home prevents reusable materials from reaching landfills.", "🗑️"),
            ("recycling", "/ˌriːˈsaɪklɪŋ/", "noun", "sự tái chế", "Clear color-coded bins make paper and glass recycling much easier.", "🔄"),
            ("reusable", "/ˌriːˈjuːzəbl/", "adjective", "có thể tái sử dụng", "Carrying a reusable water bottle saves hundreds of plastic bottles yearly.", "🍶"),
            ("packaging", "/ˈpækɪdʒɪŋ/", "noun", "bao bì đóng gói", "Minimal packaging reduces unnecessary household trash.", "📦"),
            ("emission", "/ɪˈmɪʃn/", "noun", "khí thải, sự phát thải", "Electric buses help lower carbon emissions in congested city centers.", "💨"),
            ("renewable", "/rɪˈnjuːəbl/", "adjective", "có thể tái tạo (năng lượng)", "Solar and wind power are clean, renewable sources of electricity.", "☀️"),
            ("conserve", "/kənˈsɜːv/", "verb", "bảo tồn, tiết kiệm", "Turning off unused lights helps conserve energy and lower bills.", "💡"),
            ("contaminate", "/kənˈtæmɪneɪt/", "verb", "làm ô nhiễm, nhiễm bẩn", "Toxic factory waste can contaminate nearby rivers and groundwater.", "☣️"),
            ("dump", "/dʌmp/", "verb", "vứt bỏ, xả (rác)", "It is illegal to dump industrial chemicals into coastal waters.", "🚛"),
            ("sort", "/sɔːt/", "verb", "phân loại", "Students sort plastic, paper, and organic waste into separate bins.", "🗂️"),
            ("leftover", "/ˈleftəʊvər/", "noun", "thức ăn thừa", "Planning meals carefully avoids wasting leftovers at home.", "🍲"),
            ("greenhouse gas", "/ˈɡriːnhaʊs ɡæs/", "noun", "khí nhà kính", "Methane from food waste is a potent greenhouse gas.", "🌡️"),
            ("appliance", "/əˈplaɪəns/", "noun", "thiết bị gia dụng", "Unplugging idle appliances saves standby electricity.", "🔌"),
            ("clean-up", "/ˈkliːn ʌp/", "noun", "chiến dịch dọn vệ sinh", "Over two hundred volunteers joined Saturday's beach clean-up.", "🧹"),
            ("awareness", "/əˈweənəs/", "noun", "nhận thức", "Eco-clubs raise student awareness about ocean plastic pollution.", "📣"),
            ("consume", "/kənˈsjuːm/", "verb", "tiêu thụ", "Modern households consume far more electricity than fifty years ago.", "⚡"),
            ("zero-waste", "/ˌzɪərəʊ ˈweɪst/", "adjective", "không rác thải", "She adopted a zero-waste lifestyle using cloth bags and glass jars.", "🌎"),
            ("harmful", "/ˈhɑːmfl/", "adjective", "có hại", "Microplastics are harmful to marine fish and seabirds.", "⚠️"),
            ("switch off", "/swɪtʃ ɒf/", "verb", "tắt (điện, thiết bị)", "Remember to switch off classroom fans before leaving.", "🔘"),
        ],
        "key_collocations": [
            {"en": "reduce one's carbon footprint", "ipa": "/rɪˈdjuːs wʌnz ˈkɑːbən ˈfʊtprɪnt/", "vi": "giảm dấu chân carbon", "example": "Taking trains instead of short flights reduces your carbon footprint."},
            {"en": "cut down on single-use plastic", "ipa": "/kʌt daʊn ɒn ˈsɪŋɡl juːs ˈplæstɪk/", "vi": "cắt giảm nhựa dùng một lần", "example": "Cafes offer discounts to customers who cut down on single-use cups."},
            {"en": "go green", "ipa": "/ɡəʊ ɡriːn/", "vi": "sống xanh, bảo vệ môi trường", "example": "Our school decided to go green by banning foam lunchboxes."},
            {"en": "dispose of waste properly", "ipa": "/dɪˈspəʊz əv weɪst ˈprɒpəli/", "vi": "xử lý rác đúng cách", "example": "Hospitals must dispose of medical waste safely."},
            {"en": "sort household waste", "ipa": "/sɔːt ˈhaʊshəʊld weɪst/", "vi": "phân loại rác sinh hoạt", "example": "Sorting household waste makes community recycling twice as effective."},
            {"en": "raise environmental awareness", "ipa": "/reɪz ɪnˌvaɪrənˈmentl əˈweənəs/", "vi": "nâng cao nhận thức môi trường", "example": "Art posters help raise environmental awareness among teenagers."},
            {"en": "rely on renewable energy", "ipa": "/rɪˈlaɪ ɒn rɪˈnjuːəbl ˈenədʒi/", "vi": "dựa vào năng lượng tái tạo", "example": "Coastal provinces increasingly rely on wind and solar power."},
            {"en": "end up in landfills", "ipa": "/end ʌp ɪn ˈlændfɪlz/", "vi": "kết thúc ở bãi rác", "example": "Millions of tons of fast fashion end up in landfills each year."},
        ],
        "word_family": [
            {"root": "sustain (v)", "forms": "sustainable (adj), sustainability (n), sustainably (adv)", "vi": "duy trì / bền vững / tính bền vững"},
            {"root": "recycle (v)", "forms": "recycling (n), recyclable (adj), recycled (adj)", "vi": "tái chế / có thể tái chế"},
            {"root": "decompose (v)", "forms": "decomposition (n), biodegradable (adj)", "vi": "phân hủy / phân hủy sinh học"},
            {"root": "consume (v)", "forms": "consumer (n), consumption (n)", "vi": "tiêu thụ / người tiêu dùng / sự tiêu thụ"},
            {"root": "pollute (v)", "forms": "pollution (n), pollutant (n), polluted (adj)", "vi": "gây ô nhiễm / chất gây ô nhiễm"},
            {"root": "conserve (v)", "forms": "conservation (n), conservationist (n)", "vi": "bảo tồn / nhà bảo tồn"},
        ],
        "communication_dialogue": [
            {"speaker": "An", "en": "Why are you carrying a cloth tote bag and a metal bottle to school today?", "vi": "Sao hôm nay cậu mang túi vải và bình nước kim loại đi học vậy?"},
            {"speaker": "Minh", "en": "I'm trying a zero-waste challenge this month to cut down on single-use plastic.", "vi": "Tớ đang thử thách sống không rác thải tháng này để giảm nhựa dùng một lần."},
            {"speaker": "An", "en": "That's awesome! Our class also set up recycling bins for paper and cans, which really helps.", "vi": "Tuyệt quá! Lớp tớ cũng đặt thùng phân loại giấy và lon, điều đó giúp ích rất nhiều."},
            {"speaker": "Minh", "en": "True! Did you know organic food scraps can be turned into compost for the school garden?", "vi": "Chuẩn luôn! Cậu biết vỏ rau củ có thể ủ thành phân hữu cơ cho vườn trường không?"},
            {"speaker": "An", "en": "Let's propose a Green Living weekend clean-up to the Youth Union!", "vi": "Hãy đề xuất chiến dịch dọn rác cuối tuần Sống Xanh với Đoàn trường nhé!"},
            {"speaker": "Minh", "en": "Count me in! Small daily habits really add up over time.", "vi": "Cho tớ tham gia với! Thói quen nhỏ hằng ngày cộng lại sẽ tạo thay đổi lớn."},
        ],
        "writing_guide": {
            "task_prompt_en": "Write a problem-solution paragraph (150-180 words) on reducing plastic waste in high schools.",
            "outline_vi": "1. Mở đoạn: Thực trạng rác thải nhựa dùng một lần tại trường học.\n2. Giải pháp 1: Lắp máy lọc nước miễn phí & khuyến khích bình cá nhân.\n3. Giải pháp 2: Thùng phân loại rác + đổi rác tái chế lấy cây xanh.\n4. Kết đoạn: Lời kêu gọi hành động bền vững.",
            "band_phrases": ["One pressing environmental concern is...", "A practical measure would be to...", "Not only does this shrink landfill waste...", "By replacing disposable items with...", "Collective green habits pave the way for..."],
            "model_paragraph_en": "Plastic waste in high schools has become a pressing concern because students purchase hundreds of bottled drinks and foam food containers daily, which soon end up in overflowing landfills. To tackle this issue effectively, schools should take two practical steps. First, installing clean water refill stations encourages students to bring reusable bottles, cutting down on single-use plastic immediately. Second, student eco-clubs can place clearly labeled recycling bins in every corridor and host monthly swap fairs, which turns waste sorting into an engaging habit. Furthermore, canteens should switch to biodegradable paper packaging or banana leaves. Although changing convenience habits takes patience, collective effort from teachers and learners can transform every campus into a sustainable green space.",
        },
        "exam_tips_vi": "Cực kỳ chú ý hai điểm ngữ pháp vàng trong Unit 3: (1) Mệnh đề quan hệ nối tiếp có dấu phẩy ', which + V số ít' thay thế cho CẢ MỆNH ĐỀ phía trước (không bao giờ dùng ', that' sau dấu phẩy!); (2) Động từ + giới từ cố định: 'rely ON', 'dispose OF', 'care ABOUT', 'apologise FOR', 'participate IN', 'prevent sb FROM V-ing'.",
        "reading_title": "From Throwaway Culture to Green Living: How Small Choices Reshape Our Planet",
        "reading_text": "Every minute around the globe, roughly one million plastic bottles are purchased, and nearly half of all plastic produced is designed to be used just once before being thrown away. Because synthetic plastics do not easily decompose, discarded bags and wrappers clog city drains, contaminate rivers, and break into microplastics inside marine food chains.\n\nIn response, a global Green Living movement is transforming how communities consume resources. Zero-waste supermarkets allow shoppers to refill glass jars with grains and spices, eliminating wasteful packaging altogether. Meanwhile, urban households are discovering home composting: instead of sending kitchen scraps to landfills where they emit harmful methane gas, families convert fruit peels and coffee grounds into nutrient-rich soil for balcony plants.\n\nSchools and young citizens are leading this transformation. Across Viet Nam, students organize weekend river clean-ups, swap old textbooks, and urge cafes to replace plastic straws with bamboo or rice alternatives. Every time an individual switches off an idle air conditioner, carries a reusable tote, or chooses public transit over a motorbike, their carbon footprint shrinks. Green living does not demand perfection—it simply asks millions of people to make mindful, sustainable choices every single day.",
        "reading_vi": "Bài đọc nêu thực trạng văn hóa dùng một lần khiến nhựa tồn đọng hàng thế kỷ và gây vi nhựa đại dương; đồng thời giới thiệu các mô hình Sống Xanh như siêu thị không bao bì, ủ phân compost tại gia giảm khí metan và sáng kiến của học sinh Việt Nam thu gom rác, đổi sách cũ, dùng ống hút tre/gạo.",
        "reading_qa": [
            {"q": "Why are discarded synthetic plastics dangerous to waterways and marine life?", "a": "They clog drains, contaminate rivers, and break into microplastics in food chains."},
            {"q": "How does home composting help reduce greenhouse gas?", "a": "It prevents kitchen scraps from rotting in landfills and emitting methane."},
            {"q": "What is the key message about Green Living in the final paragraph?", "a": "It does not require perfection, just consistent sustainable daily choices."},
        ],
        "listening_monologue": "Hello everyone! Welcome to our school's Green Week briefing. Last semester, our canteen threw away over four thousand plastic cups every month, which shocked the student council. Starting Monday, any student who brings a reusable tumbler will get a ten percent discount, and all organic leftovers from lunch will go straight into our campus compost bin.",
        "speaking_prompt": "Discuss practical green habits teenagers can adopt at home and school to lower their carbon footprint.",
        "speaking_cues": ["Three daily green actions (waste, energy, transport)", "Why single-use plastic is harmful", "How to inspire classmates to join", "Long-term benefits for the community"],
        "speaking_sample": "Teenagers can adopt several easy yet impactful green habits every day. First, bringing a reusable water bottle and cloth bag cuts down on single-use plastic that would otherwise end up in landfills. Second, switching off lights and unplugging chargers when leaving a room saves electricity and lowers emissions. Finally, cycling or taking public buses to school reduces traffic pollution while keeping us fit. To inspire classmates, I joined our school's eco-club where we organize fun clean-up challenges and plant trees on campus, which makes green living feel rewarding rather than strict.",
        "grammar_lessons": [
            {
                "title_vi": "Mệnh đề quan hệ chỉ cả mệnh đề phía trước (, which + V số ít)",
                "formula": "Mệnh đề 1, which + V(số ít)...",
                "rules_vi": "Khi muốn bình luận hoặc nêu kết quả của TOÀN BỘ sự việc ở mệnh đề trước, ta đặt dấu phẩy rồi dùng 'which' (tuyệt đối không dùng 'that' hay 'what') và chia động từ ở ngôi thứ 3 số ít.",
                "traps_vi": "Bẫy kinh điển THPTQG: Chọn nhầm 'that' sau dấu phẩy hoặc chia động từ số nhiều theo danh từ gần nhất thay vì số ít cho cả mệnh đề.",
                "examples": [
                    "Many students bring reusable bottles to class, which drastically cuts plastic waste.",
                    "Factories dumped untreated waste into the river, which caused severe fish deaths.",
                    "Our town installed solar streetlights, which makes evening walks safer and greener.",
                ],
            },
            {
                "title_vi": "Động từ đi với Giới từ cố định (Verbs with Prepositions)",
                "formula": "rely ON | dispose OF | care ABOUT | object TO + V-ing | cope WITH | suffer FROM | participate IN",
                "rules_vi": "Nhiều động từ tiếng Anh bắt buộc đi kèm một giới từ cố định để tạo đúng nghĩa trong ngữ cảnh môi trường.",
                "traps_vi": "Lưu ý: 'discuss' KHÔNG đi với 'about' (discuss the problem); 'explain' KHÔNG đi với người trực tiếp (explain sth TO sb).",
                "examples": [
                    "Communities must dispose of electronic batteries properly instead of burning them.",
                    "Future cities will rely heavily on clean solar and wind energy.",
                    "Hundreds of students participated in Sunday's mangrove clean-up.",
                ],
            },
            {
                "title_vi": "Liên từ chỉ Nguyên nhân - Kết quả & Tương phản (Because/Although vs Because of/Despite)",
                "formula": "Because / Although / Even though + S + V | Because of / Due to / Despite / In spite of + N/V-ing",
                "rules_vi": "Phân biệt rõ mệnh đề (có chủ-vị) và cụm danh từ/V-ing để làm bài viết lại câu và sửa lỗi sai đạt điểm tối đa.",
                "traps_vi": "Không bao giờ dùng đồng thời 'Although... but...' hoặc 'Because... so...' trong cùng một câu!",
                "examples": [
                    "Despite the heavy rain, volunteers cleaned every meter of the shoreline.",
                    "Because organic waste decomposes naturally, it creates rich garden compost.",
                    "Due to rising air pollution, commuters are switching to electric buses.",
                ],
            },
        ],
        "custom_questions": [
            ("word_form", "vocabulary", "Switching to solar panels is a ______ (SUSTAIN) way to power rural schools.", "", "[]", "sustainable", "Trước danh từ 'way' cần tính từ: sustain -> sustainable (bền vững)."),
            ("word_form", "vocabulary", "Paper bags are ______ (BIODEGRADE), meaning soil bacteria break them down naturally.", "", "[]", "biodegradable", "Sau 'are' cần tính từ chỉ đặc tính tự phân hủy sinh học: biodegradable."),
            ("word_form", "vocabulary", "Strict fines are needed to stop factories from ______ (CONTAMINATE) local rivers.", "", "[]", "contaminating", "Sau giới từ 'from' dùng V-ing: contaminate -> contaminating."),
            ("word_form", "vocabulary", "Excessive energy ______ (CONSUME) increases both utility bills and greenhouse gases.", "", "[]", "consumption", "Sau danh từ bổ nghĩa 'energy' cần danh từ: consume -> consumption (sự tiêu thụ)."),
            ("word_form", "vocabulary", "Bringing ______ (REUSE) shopping bags helps eliminate plastic waste at markets.", "", "[]", "reusable", "Trước cụm danh từ 'shopping bags' cần tính từ: reuse -> reusable (tái sử dụng được)."),
            ("word_form", "vocabulary", "Youth campaigns play a vital role in raising public ______ (AWARE) of climate action.", "", "[]", "awareness", "Sau tính từ 'public' cần danh từ: aware -> awareness (nhận thức)."),
            ("error_spot", "grammar", "Our class planted fifty trees around the yard, (A) that made the campus (B) much cooler (C) and greener (D) in summer.", "", '["A","B","C","D"]', "A", "Sửa 'that' -> 'which' vì đại từ quan hệ đứng sau dấu phẩy để thay thế cho cả mệnh đề trước."),
            ("error_spot", "grammar", "Residents are learning how to (A) dispose (B) for chemical waste safely (C) without harming (D) nearby streams.", "", '["A","B","C","D"]', "B", "Sửa 'for' -> 'of' vì cụm đúng là 'dispose of' (xử lý, thải bỏ)."),
            ("error_spot", "grammar", "The town opened three recycling centers, which (A) have encouraged (B) more households (C) to sort (D) daily garbage.", "", '["A","B","C","D"]', "A", "Sửa 'have' -> 'has' vì 'which' thay thế cho cả mệnh đề phía trước nên động từ chia số ít."),
            ("error_spot", "grammar", "(A) Although the convenience of plastic bags, (B) many shoppers now bring (C) their own (D) cloth totes.", "", '["A","B","C","D"]', "A", "Sửa 'Although' -> 'Despite / In spite of' vì phía sau là cụm danh từ 'the convenience of plastic bags'."),
            ("error_spot", "grammar", "Students should (A) care (B) on reducing food leftovers (C) in order to shrink (D) methane emissions.", "", '["A","B","C","D"]', "B", "Sửa 'on' -> 'about' vì động từ 'care about' nghĩa là quan tâm đến."),
            ("error_spot", "grammar", "Because electric bikes (A) produce zero exhaust, (B) so they help improve (C) urban air (D) quality.", "", '["A","B","C","D"]', "B", "Bỏ 'so' vì đã có liên từ 'Because' ở đầu câu (không dùng cặp Because... so...)."),
            ("rewrite", "grammar", "Many students cycle to school. This helps shrink the city's carbon footprint.", "", '["Many students cycle to school, which helps shrink the city\'s carbon footprint.","Many students cycle to school, that helps shrink the city\'s carbon footprint.","Many students cycle to school, which help shrink the city\'s carbon footprint.","Many students cycle to school, what helps shrink the city\'s carbon footprint."]', "Many students cycle to school, which helps shrink the city's carbon footprint.", "Gộp câu bằng mệnh đề quan hệ ', which + V(số ít)'."),
            ("rewrite", "grammar", "We must reduce single-use plastic immediately to protect sea turtles.", "", '["Immediate action must be taken to cut down on single-use plastic for sea turtle protection.","Sea turtles must reduce single-use plastic immediately for our protection.","Cutting down on sea turtles will reduce single-use plastic immediately.","Single-use plastic is protected immediately by reducing sea turtles."]', "Immediate action must be taken to cut down on single-use plastic for sea turtle protection.", "reduce = cut down on; câu bị động tương đương đúng ngữ nghĩa."),
            ("rewrite", "grammar", "Because the packaging was biodegradable, it decomposed within weeks.", "", '["Due to its biodegradable packaging, it decomposed within weeks.","Despite its biodegradable packaging, it decomposed within weeks.","Because of the packaging was biodegradable, it decomposed within weeks.","Although it was biodegradable packaging, it decomposed within weeks."]', "Due to its biodegradable packaging, it decomposed within weeks.", "Because + S + V = Due to / Because of + cụm danh từ."),
            ("rewrite", "grammar", "Don't leave air conditioners running when the classroom is empty.", "", '["Remember to switch off air conditioners when leaving an empty classroom.","Remember switching off air conditioners before entering a busy classroom.","You ought to keep air conditioners running in an empty classroom.","Air conditioners must be turned on whenever the classroom is empty."]', "Remember to switch off air conditioners when leaving an empty classroom.", "Remember to V0: nhớ phải làm gì (tắt máy lạnh khi rời phòng)."),
            ("rewrite", "grammar", "If families compost kitchen scraps, landfills will emit less methane.", "", '["Composting kitchen scraps helps families reduce methane emissions from landfills.","Unless families compost kitchen scraps, landfills will emit less methane.","Landfills emit more methane whenever families compost kitchen scraps.","Families compost kitchen scraps so that landfills emit more methane."]', "Composting kitchen scraps helps families reduce methane emissions from landfills.", "Chuyển câu điều kiện loại 1 thành mệnh đề danh động từ đồng nghĩa."),
            ("rewrite", "grammar", "Few residents knew about the beach clean-up, yet fifty volunteers showed up.", "", '["Although few residents knew about the beach clean-up, fifty volunteers showed up.","Because few residents knew about the beach clean-up, fifty volunteers showed up.","Despite few residents knew about the beach clean-up, fifty volunteers showed up.","Few residents knew about the beach clean-up, so fifty volunteers stayed home."]', "Although few residents knew about the beach clean-up, fifty volunteers showed up.", "'yet' tương phản = Although + S + V."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["c(o)mpost","carb(o)n","p(o)llution","c(o)nserve"]', "c(o)mpost", "compost âm /ɒ/ (trọng âm 1), còn carbon, pollution, conserve có nguyên âm không nhấn đọc /ə/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["r(e)cycle","r(e)use","r(e)newable","l(e)ftover"]', "l(e)ftover", "leftover phát âm /e/, còn recycle, reuse, renewable phát âm /ɪ/ hoặc /iː/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["(ch)emical","(ch)allenge","(ch)arity","(ch)oose"]', "(ch)emical", "chemical phát âm /k/, còn challenge, charity, choose phát âm /tʃ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["sustainable","environment","biodegradable","awareness"]', "biodegradable", "biodegradable nhấn âm 3 (/ˌbaɪəʊdɪˈɡreɪdəbl/), còn sustainable, environment, awareness nhấn âm 2."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["landfill","compost","leftover","emission"]', "emission", "emission nhấn âm 2 (/ɪˈmɪʃn/), còn landfill, compost, leftover nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["conserve","consume","reduce","plastic"]', "plastic", "plastic nhấn âm 1 (/ˈplæstɪk/), còn conserve, consume, reduce đều nhấn âm 2."),
            ("reading_cloze", "reading", "Đoạn văn: 'Every small habit counts when we try to (1) _____ green at home and school.' Chọn đáp án cho (1):", "", '["go","make","take","do"]', "go", "Cụm từ cố định: go green (sống xanh, thân thiện môi trường)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Carrying a reusable bottle helps students cut (2) _____ on single-use plastic.' Chọn đáp án cho (2):", "", '["down","up","off","out"]', "down", "Cụm động từ: cut down on (cắt giảm)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Our class placed recycling bins in every hall, (3) _____ reduced litter by half.' Chọn đáp án cho (3):", "", '["which","that","what","who"]', "which", "Mệnh đề quan hệ thay thế cho cả mệnh đề trước dùng ', which'."),
            ("reading_cloze", "reading", "Đoạn văn: 'Fruit peels and coffee grounds can be turned into rich (4) _____ for plants.' Chọn đáp án cho (4):", "", '["compost","plastic","exhaust","landfill"]', "compost", "compost (phân hữu cơ) phù hợp với vỏ trái cây và bã cà phê."),
            ("reading_cloze", "reading", "Đoạn văn: 'We should also (5) _____ off idle lights to conserve electricity.' Chọn đáp án cho (5):", "", '["switch","put","bring","keep"]', "switch", "switch off (tắt thiết bị điện)."),
        ],
    },
})

GRADE12_DOSSIERS.update({
    "grade12-unit4": {
        "topic_overview_vi": "Unit 4 phân tích quá trình Đô thị hóa (Urbanisation): sự mở rộng siêu đô thị, di cư nông thôn - thành thị, áp lực nhà ở - giao thông và giải pháp thành phố thông minh — gắn với Hiện tại hoàn thành vs Quá khứ đơn và So sánh kép (The more..., the more...).",
        "vocab": [
            ("urbanisation", "/ˌɜːbənaɪˈzeɪʃn/", "noun", "quá trình đô thị hóa", "Rapid urbanisation has transformed quiet fishing villages into bustling ports.", "🏙️"),
            ("metropolis", "/məˈtrɒpəlɪs/", "noun", "siêu đô thị, thủ phủ lớn", "Ho Chi Minh City has grown into a dynamic Southeast Asian metropolis.", "🌆"),
            ("infrastructure", "/ˈɪnfrəstrʌktʃər/", "noun", "cơ sở hạ tầng", "Expanding metro lines upgrades urban transport infrastructure.", "🚇"),
            ("skyscraper", "/ˈskaɪskreɪpər/", "noun", "tòa nhà chọc trời", "Glass skyscrapers now dominate the downtown skyline.", "🏢"),
            ("suburb", "/ˈsʌbɜːb/", "noun", "vùng ngoại ô", "Many young families move to quiet suburbs for affordable housing.", "🏡"),
            ("urban sprawl", "/ˌɜːbən ˈsprɔːl/", "noun", "sự đô thị hóa tràn lan", "Unplanned urban sprawl consumes valuable farmland around cities.", "🗺️"),
            ("congested", "/kənˈdʒestɪd/", "adjective", "tắc nghẽn, đông đúc", "Main avenues become severely congested during morning rush hour.", "🚦"),
            ("overcrowded", "/ˌəʊvəˈkraʊdɪd/", "adjective", "quá tải, chật chội", "Hospitals and schools in inner districts are increasingly overcrowded.", "👥"),
            ("slum", "/slʌm/", "noun", "khu nhà ổ chuột", "City planners aim to replace unsafe slums with social housing.", "🏚️"),
            ("migrate", "/maɪˈɡreɪt/", "verb", "di cư", "Thousands of rural workers migrate to industrial zones every year.", "🧳"),
            ("resident", "/ˈrezɪdənt/", "noun", "cư dân", "Long-time residents noticed dramatic changes over the past decade.", "🧑"),
            ("commuter", "/kəˈmjuːtər/", "noun", "người đi làm hằng ngày", "Elevated trains save daily commuters nearly an hour each morning.", "🚆"),
            ("amenity", "/əˈmiːnəti/", "noun", "tiện ích công cộng", "Public parks, clinics, and libraries are essential urban amenities.", "🏞️"),
            ("affordable", "/əˈfɔːdəbl/", "adjective", "giá cả phải chăng", "The council promised more affordable apartments for low-income earners.", "💰"),
            ("housing", "/ˈhaʊzɪŋ/", "noun", "nhà ở", "Rising population creates intense demand for modern housing.", "🏠"),
            ("unemployment", "/ˌʌnɪmˈplɔɪmənt/", "noun", "nạn thất nghiệp", "Job creation programs help curb urban youth unemployment.", "📉"),
            ("sanitation", "/ˌsænɪˈteɪʃn/", "noun", "hệ thống vệ sinh môi trường", "Clean water and proper sanitation prevent citywide diseases.", "🚰"),
            ("bustling", "/ˈbʌslɪŋ/", "adjective", "nhộn nhịp, hối hả", "Night markets turn quiet streets into bustling commercial hubs.", "🏮"),
            ("cosmopolitan", "/ˌkɒzməˈpɒlɪtən/", "adjective", "mang tính quốc tế, đa dạng", "A cosmopolitan city welcomes businesses and talent from everywhere.", "🌐"),
            ("reliable", "/rɪˈlaɪəbl/", "adjective", "đáng tin cậy", "Reliable public transit encourages drivers to leave cars at home.", "🚌"),
            ("expand", "/ɪkˈspænd/", "verb", "mở rộng", "The municipal government plans to expand green belts around town.", "📐"),
            ("modernise", "/ˈmɒdənaɪz/", "verb", "hiện đại hóa", "Local authorities are investing heavily to modernise old bridges.", "🏗️"),
            ("density", "/ˈdensəti/", "noun", "mật độ (dân số)", "High population density places heavy pressure on electricity grids.", "📊"),
            ("living standard", "/ˈlɪvɪŋ ˈstændəd/", "noun", "mức sống", "Improved healthcare has raised living standards across the city.", "⭐"),
            ("pedestrian", "/pəˈdestriən/", "noun", "người đi bộ", "Walking streets give pedestrians safe, car-free spaces on weekends.", "🚶"),
            ("shortage", "/ˈʃɔːtɪdʒ/", "noun", "sự thiếu hụt", "Dry summers sometimes cause a temporary water shortage in suburbs.", "💧"),
        ],
        "key_collocations": [
            {"en": "undergo rapid urbanisation", "ipa": "/ˌʌndəˈɡəʊ ˈræpɪd ˌɜːbənaɪˈzeɪʃn/", "vi": "trải qua quá trình đô thị hóa nhanh", "example": "Binh Duong has undergone rapid urbanisation over the past twenty years."},
            {"en": "ease traffic congestion", "ipa": "/iːz ˈtræfɪk kənˈdʒestʃən/", "vi": "giảm ùn tắc giao thông", "example": "Opening the metro line helped ease traffic congestion significantly."},
            {"en": "seek better job opportunities", "ipa": "/siːk ˈbetə dʒɒb ˌɒpəˈtjuːnətiz/", "vi": "tìm kiếm cơ hội việc làm tốt hơn", "example": "Many graduates move to major cities to seek better job opportunities."},
            {"en": "affordable social housing", "ipa": "/əˈfɔːdəbl ˈsəʊʃl ˈhaʊzɪŋ/", "vi": "nhà ở xã hội giá hợp lý", "example": "Building affordable social housing supports factory workers."},
            {"en": "put pressure on infrastructure", "ipa": "/pʊt ˈpreʃər ɒn ˈɪnfrəstrʌktʃər/", "vi": "gây áp lực lên cơ sở hạ tầng", "example": "Sudden population growth puts pressure on water and road infrastructure."},
            {"en": "improve living standards", "ipa": "/ɪmˈpruːv ˈlɪvɪŋ ˈstændədz/", "vi": "nâng cao mức sống", "example": "Clean parks and schools greatly improve residents' living standards."},
            {"en": "be densely populated", "ipa": "/bi ˈdensli ˈpɒpjuleɪtɪd/", "vi": "có mật độ dân số cao", "example": "Inner-city districts are densely populated compared with rural communes."},
            {"en": "bridge the rural-urban gap", "ipa": "/brɪdʒ ðə ˈrʊərəl ˈɜːbən ɡæp/", "vi": "thu hẹp khoảng cách nông thôn - thành thị", "example": "High-speed internet helps bridge the rural-urban opportunity gap."},
        ],
        "word_family": [
            {"root": "urban (adj)", "forms": "urbanise (v), urbanisation (n), suburban (adj)", "vi": "đô thị / đô thị hóa / vùng ngoại ô"},
            {"root": "congest (v)", "forms": "congested (adj), congestion (n)", "vi": "tắc nghẽn / sự ùn tắc"},
            {"root": "populate (v)", "forms": "population (n), populous (adj), densely populated (adj)", "vi": "cư trú / dân số / đông dân"},
            {"root": "afford (v)", "forms": "affordable (adj), affordability (n)", "vi": "đủ khả năng chi trả / giá phải chăng"},
            {"root": "resident (n)", "forms": "reside (v), residence (n), residential (adj)", "vi": "cư dân / cư trú / khu dân cư"},
            {"root": "modern (adj)", "forms": "modernise (v), modernisation (n)", "vi": "hiện đại / hiện đại hóa"},
        ],
        "communication_dialogue": [
            {"speaker": "Hoa", "en": "Have you noticed how much our district has changed since the new metro opened?", "vi": "Cậu có để ý quận mình thay đổi nhiều thế nào từ khi tuyến metro mới mở không?"},
            {"speaker": "Khang", "en": "Totally! Five years ago there were only rice fields here; now there are parks and apartments.", "vi": "Quá trời luôn! Năm năm trước chỗ này toàn ruộng lúa; giờ có công viên và chung cư rồi."},
            {"speaker": "Hoa", "en": "True, living standards have improved, yet the bigger the city gets, the worse rush-hour traffic feels.", "vi": "Đúng vậy, mức sống tăng lên nhưng thành phố càng lớn thì kẹt xe giờ cao điểm càng nặng."},
            {"speaker": "Khang", "en": "That's why reliable public transport and affordable suburban housing are so urgent.", "vi": "Vì thế giao thông công cộng tin cậy và nhà ở ngoại ô giá hợp lý mới cấp thiết đến vậy."},
            {"speaker": "Hoa", "en": "I agree. Urban planners also need to expand green spaces instead of only building skyscrapers.", "vi": "Tớ đồng ý. Nhà quy hoạch cũng cần mở rộng mảng xanh thay vì chỉ xây nhà chọc trời."},
            {"speaker": "Khang", "en": "Definitely—sustainable urbanisation should put residents' well-being first.", "vi": "Chắc chắn rồi—đô thị hóa bền vững phải đặt sức khỏe cư dân lên hàng đầu."},
        ],
        "writing_guide": {
            "task_prompt_en": "Write a descriptive report or essay (150-180 words) discussing the positive impacts and challenges of rapid urbanisation in Viet Nam.",
            "outline_vi": "1. Mở bài: Xu hướng đô thị hóa nhanh tại các thành phố lớn ở Việt Nam.\n2. Thân bài 1 (Lợi ích): Hạ tầng hiện đại, nhiều việc làm, y tế và giáo dục tốt hơn.\n3. Thân bài 2 (Thách thức): Quá tải giao thông, giá nhà cao, ô nhiễm không khí.\n4. Kết bài: Quy hoạch giao thông xanh và phát triển đô thị vệ tinh.",
            "band_phrases": ["Over the past two decades, Viet Nam has witnessed...", "On the positive side, urban growth fuels...", "Conversely, the faster cities expand, the heavier...", "To prevent infrastructure from becoming overwhelmed...", "Balanced regional planning is key to..."],
            "model_paragraph_en": "Over the past two decades, major Vietnamese cities have undergone rapid urbanisation, bringing both remarkable progress and pressing challenges. On the positive side, expanding urban centers have modernised transport networks, attracted global investment, and created millions of skilled jobs, significantly raising living standards. Modern hospitals and universities now serve residents more effectively than ever before. However, the faster cities grow, the heavier the strain on housing and the environment becomes. Unchecked urban sprawl often leads to congested roads, rising living costs, and a shortage of green parks. To achieve sustainable growth, authorities must invest in reliable metro systems, build affordable social housing in satellite suburbs, and preserve urban green belts so cities remain livable for future generations.",
        },
        "exam_tips_vi": "Unit 4 cực hay thi 2 cấu trúc: (1) Hiện tại hoàn thành với 'since / for / over the past ten years / It is the first time + S + have V3' đối chiếu với Quá khứ đơn ('ago / in 2010 / last year'); (2) So sánh kép Càng... càng...: 'The + so sánh hơn + S + V, the + so sánh hơn + S + V' (chú ý đảo tính từ/trạng từ lên đầu mệnh đề!).",
        "reading_title": "Managing the Megacity Boom: Opportunities and Pressures of Urbanisation",
        "reading_text": "For the first time in human history, more than half of the world's population lives in urban areas, and experts project that nearly seven out of ten people will reside in cities by 2050. Across Asia and Africa, towns that once relied on small-scale farming have expanded within a single generation into bustling metropolises connected by highways, fiber-optic cables, and international airports.\n\nWhy do millions continue migrating toward cities? Economic opportunity remains the primary magnet. Concentrated industries, universities, and service hubs generate higher wages and diverse career paths. Moreover, urban residents generally enjoy quicker access to specialized hospitals, reliable sanitation, and cultural amenities such as museums and public libraries.\n\nYet rapid expansion comes with steep trade-offs. When population growth outpaces infrastructure investment, cities suffer from severe traffic congestion, overcrowded schools, and skyrocketing housing prices that push low-income workers into informal settlements. Air quality deteriorates as vehicle emissions multiply, while concrete surfaces trap heat. Forward-thinking cities like Singapore and Curitiba demonstrate a healthier path: by prioritizing electric metro networks, vertical gardens, and well-planned satellite suburbs, governments can harness the energy of urbanisation without sacrificing quality of life.",
        "reading_vi": "Bài đọc nêu cột mốc hơn một nửa dân số thế giới sống tại đô thị và dự báo gần 70% vào năm 2050; giải thích sức hút của đô thị (việc làm, đại học, y tế, tiện ích) và mặt trái khi tăng dân số nhanh hơn hạ tầng (kẹt xe, giá nhà leo thang, hiệu ứng đảo nhiệt), đồng thời dẫn chứng Singapore/Curitiba quy hoạch metro điện và vườn đứng.",
        "reading_qa": [
            {"q": "What percentage of the global population is expected to live in cities by 2050?", "a": "Nearly seventy percent (seven out of ten people)."},
            {"q": "What happens when population growth outpaces infrastructure investment?", "a": "Cities face severe traffic congestion, overcrowded schools, and high housing costs."},
            {"q": "How do forward-thinking cities like Singapore manage urban growth?", "a": "By prioritizing electric metro networks, vertical gardens, and planned satellite suburbs."},
        ],
        "listening_monologue": "City Radio Traffic & Planning Update: Since the elevated metro opened last November, daily car trips along Nguyen Trai Boulevard have dropped by eighteen percent. City planners say the more convenient public buses and trains become, the fewer residents will depend on private motorbikes during peak hours.",
        "speaking_prompt": "Describe how your hometown or a big city you know has changed due to urbanisation.",
        "speaking_cues": ["What the area looked like in the past", "What new infrastructure or amenities appeared", "Positive and negative effects on residents", "What improvement you hope to see next"],
        "speaking_sample": "Over the last decade, my hometown has transformed dramatically from a quiet agricultural town into a busy suburban district. Ten years ago, there were mostly narrow country roads and rice fields. Today, we have wide avenues, shopping centers, a modern hospital, and high-rise apartments. These changes have created local jobs and improved living standards for families. However, the more crowded the streets get, the noisier and hotter the neighborhood feels. In the future, I hope the local council builds more shaded parks and dedicated cycling lanes to keep growth green and balanced.",
        "grammar_lessons": [
            {
                "title_vi": "Thì Hiện tại hoàn thành (Present Perfect) vs Quá khứ đơn (Past Simple)",
                "formula": "HTHT: S + have/has + V3/ed (since, for, yet, already, so far, over the past decade) | QKĐ: S + V2/ed (ago, in 2015, last year)",
                "rules_vi": "Dùng HTHT cho quá trình đô thị hóa bắt đầu từ quá khứ kéo dài đến hiện tại hoặc chưa rõ thời điểm; dùng QKĐ khi có mốc thời gian quá khứ xác định.",
                "traps_vi": "Bẫy: 'since + mốc QKĐ (S + V2/ed), S + have/has + V3' — vế sau 'since' chia Quá khứ đơn, vế chính chia Hiện tại hoàn thành!",
                "examples": [
                    "The city's population has doubled over the past fifteen years.",
                    "Traffic has become smoother since the city opened the new ring road.",
                    "Authorities built three new bridges across the river in 2021.",
                ],
            },
            {
                "title_vi": "So sánh kép 'Càng... càng...' & 'Ngày càng...'",
                "formula": "The + comparative + S + V, the + comparative + S + V | S + V + comparative + and + comparative",
                "rules_vi": "Diễn tả hai đại lượng biến thiên cùng chiều hoặc sự tăng tiến liên tục của hiện tượng đô thị hóa.",
                "traps_vi": "Khi dùng tính từ dài với 'The more...', nhớ đưa cả cụm 'The more + adj + N' hoặc 'The more + adj' lên đầu mỗi vế (ví dụ: The more crowded a city becomes, the higher housing prices rise).",
                "examples": [
                    "The faster cities expand, the more urgent affordable housing becomes.",
                    "The more reliable buses are, the fewer people drive private cars.",
                    "Downtown apartments are getting more and more expensive every year.",
                ],
            },
            {
                "title_vi": "Cấu trúc 'It is the first time...' & Chuyển đổi HTHT - QKĐ",
                "formula": "This/It is the first time + S + have/has (ever) + V3 | S + haven't + V3 + for/since... = S + last + V2 + ... ago",
                "rules_vi": "Mẫu câu xuất hiện dày đặc trong phần viết lại câu THPTQG.",
                "traps_vi": "Khi chuyển 'last V2' sang phủ định HTHT phải đổi 'ago' thành 'for' và 'when' thành 'since', bỏ 'last/first'.",
                "examples": [
                    "This is the first time our town has hosted an international urban forum.",
                    "We haven't seen such clean air in the city center for five years.",
                    "Urban planners started modernising the railway network ten years ago.",
                ],
            },
        ],
        "custom_questions": [
            ("word_form", "vocabulary", "Uncontrolled ______ (URBAN) has strained water supplies in several coastal towns.", "", "[]", "urbanisation", "Sau tính từ 'Uncontrolled' cần danh từ: urbanisation (hoặc urbanization)."),
            ("word_form", "vocabulary", "Morning traffic reaches peak ______ (CONGEST) between seven and eight o'clock.", "", "[]", "congestion", "Sau danh từ 'peak' cần danh từ: congest -> congestion (sự ùn tắc)."),
            ("word_form", "vocabulary", "New social apartments offer ______ (AFFORD) rent for young factory workers.", "", "[]", "affordable", "Trước danh từ 'rent' cần tính từ: afford -> affordable (giá hợp lý)."),
            ("word_form", "vocabulary", "Local ______ (RESIDE) welcomed the construction of a shaded community park.", "", "[]", "residents", "Sau tính từ 'Local' trước động từ số nhiều 'welcomed' cần danh từ số nhiều: residents."),
            ("word_form", "vocabulary", "High-speed rail has helped ______ (MODERN) transport links between northern cities.", "", "[]", "modernise", "Sau 'helped' cần động từ nguyên mẫu: modern -> modernise (hoặc modernize)."),
            ("word_form", "vocabulary", "Because of rapid ______ (EXPAND), farmland on the city's edge has shrunk.", "", "[]", "expansion", "Sau tính từ 'rapid' cần danh từ: expand -> expansion (sự mở rộng)."),
            ("error_spot", "grammar", "Our neighborhood (A) changed dramatically (B) since the municipal council (C) built the elevated metro (D) three years ago.", "", '["A","B","C","D"]', "A", "Sửa 'changed' -> 'has changed' vì có mệnh đề 'since + QKĐ' diễn tả thay đổi kéo dài đến hiện tại."),
            ("error_spot", "grammar", "(A) The more crowded (B) the downtown area gets, (C) the hardest it is (D) to find parking.", "", '["A","B","C","D"]', "C", "Sửa 'the hardest' -> 'the harder' trong cấu trúc so sánh kép (The + so sánh hơn..., the + so sánh hơn...)."),
            ("error_spot", "grammar", "This is the first time our province (A) built (B) an underground railway (C) to ease (D) rush-hour congestion.", "", '["A","B","C","D"]', "A", "Sửa 'built' -> 'has built' vì sau 'This is the first time' dùng thì Hiện tại hoàn thành."),
            ("error_spot", "grammar", "Living costs in megacities are becoming (A) more expensive (B) and (C) most expensive (D) every decade.", "", '["A","B","C","D"]', "C", "Sửa 'most expensive' -> 'more expensive' (cấu trúc ngày càng...: more and more + adj)."),
            ("error_spot", "grammar", "How long (A) have the new subway station (B) been open (C) for daily (D) commuters?", "", '["A","B","C","D"]', "A", "Sửa 'have' -> 'has' vì chủ ngữ 'the new subway station' là danh từ số ít."),
            ("error_spot", "grammar", "Five years ago, there (A) has been (B) a quiet market here, (C) whereas now a tall skyscraper (D) stands.", "", '["A","B","C","D"]', "A", "Sửa 'has been' -> 'was' vì có mốc thời gian quá khứ xác định 'Five years ago'."),
            ("rewrite", "grammar", "Rural workers started migrating to this industrial hub ten years ago.", "", '["Rural workers have migrated to this industrial hub for ten years.","Rural workers have migrated to this industrial hub since ten years.","Rural workers migrated to this industrial hub for ten years ago.","Rural workers haven\'t migrated to this industrial hub for ten years."]', "Rural workers have migrated to this industrial hub for ten years.", "started V-ing + time + ago = have/has + V3 + for + time."),
            ("rewrite", "grammar", "As the city expands faster, the pressure on clean water supplies grows heavier.", "", '["The faster the city expands, the heavier the pressure on clean water supplies grows.","The fastest the city expands, the heaviest the pressure on clean water supplies grows.","The more fast the city expands, the more heavy the pressure grows.","Faster the city expands, heavier the pressure on clean water supplies grows."]', "The faster the city expands, the heavier the pressure on clean water supplies grows.", "So sánh kép: The + comparative + S + V, the + comparative + S + V."),
            ("rewrite", "grammar", "I have never seen such a well-designed pedestrian street before.", "", '["This is the first time I have ever seen such a well-designed pedestrian street.","This is the first time I saw such a well-designed pedestrian street.","I used to see such a well-designed pedestrian street many times.","Such a well-designed pedestrian street was never seen since now."]', "This is the first time I have ever seen such a well-designed pedestrian street.", "have never + V3 + before = This is the first time + S + have/has ever + V3."),
            ("rewrite", "grammar", "The last time commuters experienced severe delays on this line was in 2022.", "", '["Commuters haven\'t experienced severe delays on this line since 2022.","Commuters haven\'t experienced severe delays on this line for 2022.","Commuters experienced severe delays on this line since 2022.","Commuters didn\'t experience severe delays on this line since 2022."]', "Commuters haven't experienced severe delays on this line since 2022.", "The last time S + V2 + was in + năm = S + haven't/hasn't + V3 + since + năm."),
            ("rewrite", "grammar", "Public transport is reliable, so more residents leave their motorbikes at home.", "", '["The more reliable public transport is, the more residents leave their motorbikes at home.","The reliable public transport is, the more residents leave motorbikes at home.","Because public transport is reliable, fewer residents take trains.","Although public transport is reliable, more residents drive motorbikes."]', "The more reliable public transport is, the more residents leave their motorbikes at home.", "Diễn đạt quan hệ tỉ lệ thuận bằng so sánh kép chính xác."),
            ("rewrite", "grammar", "They have widened the coastal highway since March.", "", '["The coastal highway has been widened since March.","The coastal highway was widened since March.","They widened the coastal highway for March.","The coastal highway has widened by them since March."]', "The coastal highway has been widened since March.", "Chuyển câu chủ động HTHT sang bị động HTHT: has/have been + V3."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["s(u)burb","sl(u)m","b(u)stling","comm(u)ter"]', "comm(u)ter", "commuter phát âm /juː/, còn suburb, slum, bustling phát âm /ʌ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["(c)ongested","(c)ommuter","(c)osmopolitan","(c)ity"]', "(c)ity", "city phát âm /s/, còn congested, commuter, cosmopolitan phát âm /k/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["hous(ing)","build(ing)","expand(ing)","m(i)grate"]', "m(i)grate", "migrate phát âm /aɪ/, còn đuôi -ing trong housing, building, expanding phát âm /ɪ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["suburb","shortage","housing","expand"]', "expand", "expand nhấn âm 2 (/ɪkˈspænd/), còn suburb, shortage, housing nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["infrastructure","urbanisation","modernisation","sanitation"]', "infrastructure", "infrastructure nhấn âm 1 (/ˈɪnfrəstrʌktʃər/), còn urbanisation (/ˌɜːbənaɪˈzeɪʃn/), modernisation, sanitation nhấn âm chính ở tiết thứ 3/4 (-ation: nhấn âm ngay trước -tion)."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["commuter","resident","pedestrian","amenity"]', "resident", "resident nhấn âm 1 (/ˈrezɪdənt/), còn commuter, pedestrian, amenity đều nhấn âm 2."),
            ("reading_cloze", "reading", "Đoạn văn: 'Over the past decade, Viet Nam has (1) _____ rapid urbanisation in major coastal hubs.' Chọn đáp án cho (1):", "", '["undergone","avoided","refused","delayed"]', "undergone", "Collocation chuẩn: undergo rapid urbanisation (trải qua quá trình đô thị hóa nhanh)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Expanding electric metro networks helps (2) _____ traffic congestion during peak hours.' Chọn đáp án cho (2):", "", '["ease","worsen","increase","create"]', "ease", "Collocation: ease traffic congestion (giảm ùn tắc giao thông)."),
            ("reading_cloze", "reading", "Đoạn văn: 'The faster cities grow, (3) _____ urgent the need for affordable housing becomes.' Chọn đáp án cho (3):", "", '["the more","the most","more","so"]', "the more", "Cấu trúc so sánh kép: The + comparative..., the + comparative..."),
            ("reading_cloze", "reading", "Đoạn văn: 'Without careful planning, urban (4) _____ can swallow fertile farmland around suburbs.' Chọn đáp án cho (4):", "", '["sprawl","metro","park","amenity"]', "sprawl", "Cụm danh từ cố định: urban sprawl (sự đô thị hóa tràn lan)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Clean parks and libraries are essential (5) _____ that raise residents' quality of life.' Chọn đáp án cho (5):", "", '["amenities","slums","shortages","traffic"]', "amenities", "amenities (các tiện ích công cộng) phù hợp với công viên và thư viện."),
        ],
    },
    "grade12-unit5": {
        "topic_overview_vi": "Unit 5 khám phá Thế giới việc làm (The World of Work): kỹ năng tuyển dụng, phỏng vấn, làm việc từ xa, cân bằng cuộc sống và tính chất nghề nghiệp — gắn với Câu đơn / Câu ghép / Câu phức và Mệnh đề phân từ.",
        "vocab": [
            ("applicant", "/ˈæplɪkənt/", "noun", "ứng viên xin việc", "Over eighty qualified applicants applied for the software role.", "🙋"),
            ("application", "/ˌæplɪˈkeɪʃn/", "noun", "đơn xin việc, hồ sơ ứng tuyển", "Submit your application letter and CV before Friday noon.", "📄"),
            ("vacancy", "/ˈveɪkənsi/", "noun", "vị trí tuyển dụng còn trống", "The hospital posted three vacancies for pediatric nurses.", "📌"),
            ("recruit", "/rɪˈkruːt/", "verb", "tuyển dụng", "Tech firms recruit graduates who show strong problem-solving skills.", "🤝"),
            ("qualification", "/ˌkwɒlɪfɪˈkeɪʃn/", "noun", "bằng cấp, trình độ chuyên môn", "Teaching requires both academic qualifications and patience.", "🎓"),
            ("apprentice", "/əˈprentɪs/", "noun", "người học việc, thực tập nghề", "He worked as an electrical apprentice for two years before certifying.", "🔧"),
            ("internship", "/ˈɪntɜːnʃɪp/", "noun", "kỳ thực tập", "A summer internship gives students valuable hands-on experience.", "💼"),
            ("salary", "/ˈsæləri/", "noun", "tiền lương (theo tháng/năm)", "Apart from a competitive salary, workers value health benefits.", "💵"),
            ("wage", "/weɪdʒ/", "noun", "tiền công (theo giờ/tuần)", "Part-time waiters earn an hourly wage plus customer tips.", "🪙"),
            ("bonus", "/ˈbəʊnəs/", "noun", "tiền thưởng", "Sales teams received a year-end bonus for exceeding targets.", "🎁"),
            ("promotion", "/prəˈməʊʃn/", "noun", "sự thăng chức", "Consistent dedication earned her a swift promotion to team leader.", "📈"),
            ("resign", "/rɪˈzaɪn/", "verb", "từ chức, xin nghỉ việc", "He decided to resign so he could launch his own green startup.", "✉️"),
            ("demanding", "/dɪˈmɑːndɪŋ/", "adjective", "đòi hỏi cao, vất vả", "Air traffic control is a demanding job requiring intense focus.", "🧠"),
            ("rewarding", "/rɪˈwɔːdɪŋ/", "adjective", "xứng đáng, mang lại niềm vui", "Helping children read makes teaching deeply rewarding.", "🌟"),
            ("repetitive", "/rɪˈpetətɪv/", "adjective", "lặp đi lặp lại, đơn điệu", "Automated machines now handle repetitive factory assembly tasks.", "🔁"),
            ("flexible", "/ˈfleksəbl/", "adjective", "linh hoạt", "Flexible working hours help parents balance family and career.", "⏰"),
            ("remote", "/rɪˈməʊt/", "adjective", "từ xa", "Many designers prefer remote work so they avoid daily commuting.", "💻"),
            ("colleague", "/ˈkɒliːɡ/", "noun", "đồng nghiệp", "Supportive colleagues make stressful deadlines easier to meet.", "👥"),
            ("employer", "/ɪmˈplɔɪər/", "noun", "nhà tuyển dụng, ông chủ", "Good employers invest regularly in staff training workshops.", "🏢"),
            ("employee", "/ɪmˈplɔɪiː/", "noun", "nhân viên", "Every employee receives paid annual leave and safety training.", "🧑‍💼"),
            ("supervise", "/ˈsuːpəvaɪz/", "verb", "giám sát, hướng dẫn", "Senior engineers supervise new interns during lab testing.", "👀"),
            ("deadline", "/ˈdedlaɪn/", "noun", "hạn chót", "Good time management prevents rushing right before a deadline.", "⏱️"),
            ("multitask", "/ˌmʌltiˈtɑːsk/", "verb", "làm đa nhiệm nhiều việc", "Event coordinators must multitask calmly under tight schedules.", "⚡"),
            ("reliable", "/rɪˈlaɪəbl/", "adjective", "đáng tin cậy", "Punctuality shows managers that you are a reliable team member.", "✅"),
            ("job satisfaction", "/dʒɒb ˌsætɪsˈfækʃn/", "noun", "sự hài lòng trong công việc", "Meaningful impact often boosts job satisfaction more than pay alone.", "😊"),
            ("work-life balance", "/ˌwɜːk laɪf ˈbæləns/", "noun", "cân bằng công việc và cuộc sống", "Protecting weekends preserves healthy work-life balance.", "⚖️"),
        ],
        "key_collocations": [
            {"en": "apply for a vacancy", "ipa": "/əˈplaɪ fɔːr ə ˈveɪkənsi/", "vi": "nộp đơn vào vị trí trống", "example": "She applied for a marketing vacancy immediately after graduation."},
            {"en": "meet a tight deadline", "ipa": "/miːt ə taɪt ˈdedlaɪn/", "vi": "hoàn thành đúng hạn chót gấp", "example": "Clear teamwork enabled us to meet the tight project deadline."},
            {"en": "work nine-to-five", "ipa": "/wɜːk naɪn tuː faɪv/", "vi": "làm việc giờ hành chính (9h-17h)", "example": "Unlike office staff who work nine-to-five, journalists work irregular hours."},
            {"en": "gain hands-on experience", "ipa": "/ɡeɪn ˈhændz ɒn ɪkˈspɪəriəns/", "vi": "tích lũy kinh nghiệm thực tiễn", "example": "Volunteering lets students gain hands-on experience before applying."},
            {"en": "climb the career ladder", "ipa": "/klaɪm ðə kəˈrɪə ˈlædər/", "vi": "thăng tiến trên nấc thang sự nghiệp", "example": "Lifelong learning helps ambitious employees climb the career ladder."},
            {"en": "strike a work-life balance", "ipa": "/straɪk ə ˌwɜːk laɪf ˈbæləns/", "vi": "giữ cân bằng công việc - cuộc sống", "example": "Remote tools help parents strike a healthier work-life balance."},
            {"en": "be on the night shift", "ipa": "/bi ɒn ðə naɪt ʃɪft/", "vi": "trực ca đêm", "example": "Nurses on the night shift must stay alert until dawn."},
            {"en": "make ends meet", "ipa": "/meɪk endz miːt/", "vi": "trang trải đủ sống", "example": "Some students take weekend tutoring jobs to help make ends meet."},
        ],
        "word_family": [
            {"root": "employ (v)", "forms": "employer (n), employee (n), employment (n), unemployed (adj)", "vi": "tuyển dụng / chủ / nhân viên / việc làm"},
            {"root": "apply (v)", "forms": "applicant (n), application (n), applicable (adj)", "vi": "ứng tuyển / ứng viên / đơn xin việc"},
            {"root": "qualify (v)", "forms": "qualification (n), qualified (adj)", "vi": "đủ điều kiện / bằng cấp / có trình độ"},
            {"root": "promote (v)", "forms": "promotion (n), promotional (adj)", "vi": "thăng chức / sự thăng chức"},
            {"root": "satisfy (v)", "forms": "satisfaction (n), satisfactory (adj), satisfied (adj)", "vi": "hài lòng / sự hài lòng"},
            {"root": "rely (v)", "forms": "reliable (adj), reliability (n), reliably (adv)", "vi": "tin cậy / đáng tin cậy"},
        ],
        "communication_dialogue": [
            {"speaker": "Tuan", "en": "Have you decided whether to apply for that summer internship at the software firm?", "vi": "Cậu đã quyết định nộp đơn thực tập hè ở công ty phần mềm chưa?"},
            {"speaker": "Chi", "en": "Yes! Although the schedule looks demanding, I want to gain hands-on experience.", "vi": "Rồi! Dù lịch trình có vẻ vất vả, tớ muốn tích lũy kinh nghiệm thực tế."},
            {"speaker": "Tuan", "en": "Smart choice. Did they ask for any specific qualifications in the job post?", "vi": "Lựa chọn thông minh đấy. Tin tuyển dụng có yêu cầu bằng cấp gì cụ thể không?"},
            {"speaker": "Chi", "en": "Mostly strong teamwork, English communication, and the ability to meet deadlines.", "vi": "Chủ yếu là làm việc nhóm tốt, giao tiếp tiếng Anh và khả năng đúng hạn."},
            {"speaker": "Tuan", "en": "Plus, having supportive colleagues makes any workplace much more rewarding.", "vi": "Thêm nữa, có đồng nghiệp hỗ trợ sẽ khiến nơi làm việc ý nghĩa hơn nhiều."},
            {"speaker": "Chi", "en": "True! Let's review each other's CVs after class so we stand out among applicants.", "vi": "Chuẩn luôn! Tan học mình xem CV cho nhau để nổi bật giữa các ứng viên nhé."},
        ],
        "writing_guide": {
            "task_prompt_en": "Write an application letter (150-180 words) for a part-time library assistant or summer camp volunteer position.",
            "outline_vi": "1. Mở thư: Nêu vị trí ứng tuyển và biết tin qua đâu.\n2. Thân bài 1: Trình độ học vấn, ngoại ngữ, kỹ năng nổi bật.\n3. Thân bài 2: Kinh nghiệm liên quan, tính cách (đúng giờ, nhiệt tình) và lý do phù hợp.\n4. Kết thư: Mong muốn được phỏng vấn và chào trân trọng (Yours faithfully / Yours sincerely).",
            "band_phrases": ["I am writing to express my keen interest in...", "Having worked previously as...", "I am confident that my skills in...", "I am available for an interview at your convenience...", "Thank you for considering my application..."],
            "model_paragraph_en": "Dear Sir or Madam,\nI am writing to apply for the part-time Library Assistant vacancy advertised on your website. As a twelfth-grade student with a strong passion for reading and digital organization, I believe I would be a reliable addition to your team. Last summer, I volunteered at my school library, where I sorted returned books, helped younger students locate resources, and managed database entries accurately. Consequently, I developed strong attention to detail and teamwork skills. Furthermore, I am punctual, polite, and able to multitask calmly during busy hours. Although my classes finish at four o'clock, I have a flexible evening and weekend schedule. I have enclosed my CV for your review and would welcome the opportunity to discuss my application in an interview. Yours faithfully, Nguyen Minh Anh.",
        },
        "exam_tips_vi": "Unit 5 kiểm tra rất kỹ: (1) Liên từ ghép câu & câu phức: 'so / yet / but / therefore / however / although / whereas / in order that'; (2) Phân biệt từ dễ nhầm: 'employer' (ông chủ) vs 'employee' (nhân viên), 'salary' (lương cố định) vs 'wage' (công theo giờ); (3) Thư xin việc: biết tên người nhận dùng 'Yours sincerely', không biết tên ('Dear Sir/Madam') dùng 'Yours faithfully'.",
        "reading_title": "The Changing World of Work: Skills That Outlast Automation",
        "reading_text": "Ten years ago, a typical career meant commuting to an office from nine to five and staying with one employer for decades. Today, the world of work looks vastly different. Advances in cloud computing and video conferencing have normalized remote and hybrid roles, allowing software engineers, translators, and customer advisers to collaborate across time zones from home.\n\nAt the same time, automation is reshaping job descriptions. Repetitive tasks—such as sorting invoices or assembling identical parts—are increasingly handled by smart machines. As a result, modern employers look beyond basic academic qualifications when evaluating applicants. While technical literacy remains vital, recruiters consistently prioritize adaptable soft skills: critical thinking, clear communication, emotional intelligence, and the willingness to reskill.\n\nMoreover, younger professionals define job satisfaction differently from previous generations. Competitive salaries and bonuses still matter, yet flexible schedules, supportive colleagues, and healthy work-life balance often determine whether talented staff stay or resign. For high school students preparing to enter this dynamic labor market, internships and part-time volunteering offer smart ways to test interests early and build resilience before graduation.",
        "reading_vi": "Bài đọc phác họa bức tranh thay đổi của thế giới việc làm: chuyển dịch sang làm việc từ xa/kết hợp, máy móc thay thế công việc lặp đi lặp lại khiến nhà tuyển dụng ưu tiên kỹ năng mềm (tư duy phản biện, giao tiếp, trí tuệ cảm xúc, sẵn sàng học lại kỹ năng), và người trẻ coi trọng cân bằng cuộc sống - công việc bên cạnh thu nhập.",
        "reading_qa": [
            {"q": "What types of work are increasingly handled by automated machines?", "a": "Repetitive tasks such as sorting invoices or assembling identical parts."},
            {"q": "Besides technical literacy, what do modern employers prioritize?", "a": "Soft skills like critical thinking, communication, emotional intelligence, and willingness to reskill."},
            {"q": "How can high school students prepare early for the changing job market?", "a": "Through internships and part-time volunteering to gain experience and test interests."},
        ],
        "listening_monologue": "Career Prep Minute: Before walking into a job interview, remember three rules. First, research the company's recent projects so your answers feel tailored. Second, prepare two specific stories showing how you met a tight deadline or solved a team conflict. Finally, always ask one thoughtful question at the end—employers admire genuine curiosity.",
        "speaking_prompt": "Describe a job you find rewarding and explain what skills or personal qualities it requires.",
        "speaking_cues": ["What the job is and daily duties", "What qualifications or soft skills are needed", "Whether it is demanding or flexible", "Why you find it meaningful"],
        "speaking_sample": "One career I find deeply rewarding is becoming an environmental engineer. In this role, professionals design clean water systems, reduce factory emissions, and advise cities on waste recycling. Naturally, it is a demanding job that requires strong science qualifications, analytical thinking, and teamwork with local communities. Although tight project deadlines can feel stressful, knowing that your work directly protects public health creates tremendous job satisfaction. To prepare for this path, I plan to study chemistry seriously and join university internships to gain practical field experience.",
        "grammar_lessons": [
            {
                "title_vi": "Câu đơn, Câu ghép & Câu phức (Simple, Compound & Complex Sentences)",
                "formula": "Compound: Clause 1, for/and/nor/but/or/yet/so + Clause 2 (hoặc ; however/therefore/moreover, ) | Complex: Subordinator (although, because, while, unless, if) + Clause",
                "rules_vi": "Dùng FANBOYS để nối hai mệnh đề độc lập thành câu ghép; dùng liên từ phụ thuộc để tạo câu phức chỉ nguyên nhân, tương phản, điều kiện, thời gian.",
                "traps_vi": "Tuyệt đối KHÔNG dùng dấu phẩy đơn độc giữa hai mệnh đề với 'however' hay 'therefore' (lỗi comma splice) — phải dùng chấm phẩy '; however,' hoặc tách thành câu mới!",
                "examples": [
                    "The internship is unpaid, yet it offers priceless hands-on training.",
                    "She missed the bus; therefore, she arrived ten minutes before the interview by taxi.",
                    "Although the night shift is exhausting, nurses take pride in saving lives.",
                ],
            },
            {
                "title_vi": "Rút gọn Mệnh đề Trạng ngữ bằng Phân từ (Participle Clauses)",
                "formula": "V-ing (Chủ động) / V3-ed (Bị động) / Having + V3 (Xảy ra trước), S + V...",
                "rules_vi": "Khi hai vế có CÙNG CHỦ NGỮ, có thể rút gọn mệnh đề phụ bằng hiện tại phân từ (V-ing), quá khứ phân từ (V3) hoặc phân từ hoàn thành (Having + V3).",
                "traps_vi": "Bẫy Dangling Participle: Chủ ngữ đứng ngay sau dấu phẩy BẮT BUỘC phải là chủ thể thực hiện hành động ở cụm phân từ đầu câu!",
                "examples": [
                    "Having completed two summer internships, Nam felt confident during the interview.",
                    "Supervised by senior engineers, the apprentices learned safety rules rapidly.",
                    "Working remotely from Da Nang, Linh collaborates smoothly with Tokyo clients.",
                ],
            },
            {
                "title_vi": "Phân biệt Từ vựng Nghề nghiệp dễ nhầm trong THPTQG",
                "formula": "employer vs employee | interviewer vs interviewee | salary vs wage | job vs work vs career",
                "rules_vi": "Đuôi '-er/-or' thường chỉ người thực hiện/chủ động (employer: người thuê), đuôi '-ee' chỉ người tiếp nhận (employee: nhân viên, interviewee: người được phỏng vấn).",
                "traps_vi": "'work' là danh từ KHÔNG đếm được (không nói 'a work' khi nghĩa là công việc), còn 'job' và 'career' đếm được.",
                "examples": [
                    "The interviewer greeted every nervous interviewee with a warm smile.",
                    "Part-time baristas receive an hourly wage, whereas managers earn a monthly salary.",
                    "Finding rewarding work takes patience after graduation.",
                ],
            },
        ],
        "custom_questions": [
            ("word_form", "vocabulary", "More than two hundred ______ (APPLY) sent CVs for the graduate training program.", "", "[]", "applicants", "Sau lượng từ 'two hundred' cần danh từ số nhiều chỉ người: apply -> applicants (ứng viên)."),
            ("word_form", "vocabulary", "Good time management helps workers meet tight deadlines ______ (RELY).", "", "[]", "reliably", "Bổ nghĩa cho động từ 'meet' cần trạng từ: rely -> reliably (một cách đáng tin cậy)."),
            ("word_form", "vocabulary", "After three years of dedication, Minh received a well-deserved ______ (PROMOTE).", "", "[]", "promotion", "Sau tính từ 'well-deserved' cần danh từ: promote -> promotion (sự thăng chức)."),
            ("word_form", "vocabulary", "Working with supportive colleagues increases overall job ______ (SATISFY).", "", "[]", "satisfaction", "Sau danh từ ghép 'job' cần danh từ: satisfy -> satisfaction (sự hài lòng)."),
            ("word_form", "vocabulary", "Automation often replaces ______ (REPEAT) tasks on factory assembly lines.", "", "[]", "repetitive", "Trước danh từ 'tasks' cần tính từ: repeat -> repetitive (lặp đi lặp lại)."),
            ("word_form", "vocabulary", "The company offers ______ (FLEXIBILITY) schedules so parents can care for young kids.", "", "[]", "flexible", "Trước danh từ 'schedules' cần tính từ: flexibility -> flexible (linh hoạt)."),
            ("error_spot", "grammar", "The workload is quite demanding, (A) however, the (B) friendly team makes every shift (C) enjoyable and (D) rewarding.", "", '["A","B","C","D"]', "A", "Sửa ', however,' -> '; however,' hoặc ', yet' (tránh lỗi nối hai mệnh đề bằng dấu phẩy trước trạng từ liên kết however)."),
            ("error_spot", "grammar", "(A) Written a clear CV and cover letter, the graduate (B) submitted her application (C) two days (D) before the deadline.", "", '["A","B","C","D"]', "A", "Sửa 'Written' -> 'Having written' (hoặc Writing) vì chủ ngữ 'the graduate' thực hiện hành động chủ động viết CV."),
            ("error_spot", "grammar", "Many (A) employers complain that they need (B) more flexible hours (C) to maintain a healthy (D) work-life balance.", "", '["A","B","C","D"]', "A", "Sửa 'employers' (ông chủ) -> 'employees' (nhân viên) phù hợp ngữ cảnh xin giờ làm linh hoạt."),
            ("error_spot", "grammar", "She decided (A) resigning from her well-paid office job (B) in order to pursue (C) a master's degree (D) abroad.", "", '["A","B","C","D"]', "A", "Sửa 'resigning' -> 'to resign' vì cấu trúc decide + to V0."),
            ("error_spot", "grammar", "(A) Because the candidate lacked formal qualifications, (B) but her internship portfolio (C) impressed the (D) hiring panel.", "", '["A","B","C","D"]', "B", "Bỏ 'but' vì câu đã có liên từ 'Because' (không dùng cặp nhượng bộ/nguyên nhân sai với 'but'; đúng phải là 'Although..., her portfolio...')."),
            ("error_spot", "grammar", "Every (A) new intern (B) are supervised closely (C) by a senior engineer during (D) the first month.", "", '["A","B","C","D"]', "B", "Sửa 'are' -> 'is' vì chủ ngữ bắt đầu bằng 'Every + danh từ số ít' chia động từ số ít."),
            ("rewrite", "grammar", "After Tuan finished his apprenticeship, he was offered a full-time contract.", "", '["Having finished his apprenticeship, Tuan was offered a full-time contract.","Finished his apprenticeship, Tuan was offered a full-time contract.","Finishing his apprenticeship, a full-time contract was offered to Tuan.","Having been finished his apprenticeship, Tuan offered a contract."]', "Having finished his apprenticeship, Tuan was offered a full-time contract.", "Rút gọn hành động chủ động xảy ra trước: Having + V3, S + V..."),
            ("rewrite", "grammar", "The shift is exhausting, yet medical staff still greet patients warmly.", "", '["Although the shift is exhausting, medical staff still greet patients warmly.","Because the shift is exhausting, medical staff greet patients warmly.","Despite the shift is exhausting, medical staff greet patients warmly.","Exhausting as the shift is, so medical staff greet patients warmly."]', "Although the shift is exhausting, medical staff still greet patients warmly.", "Mệnh đề nối bằng 'yet' tương đương câu phức với 'Although'."),
            ("rewrite", "grammar", "You should polish your CV carefully or recruiters may overlook your application.", "", '["Unless you polish your CV carefully, recruiters may overlook your application.","If you polish your CV carefully, recruiters may overlook your application.","Provided that you polish your CV carefully, recruiters will overlook it.","Although you polish your CV carefully, recruiters may overlook it."]', "Unless you polish your CV carefully, recruiters may overlook your application.", "Mệnh đề mệnh lệnh + or + S + will/may = Unless (If... not) + S + V..."),
            ("rewrite", "grammar", "Remote jobs save commuting time, so many designers prefer working from home.", "", '["Many designers prefer working from home because remote jobs save commuting time.","Working from home saves commuting time, however many designers dislike it.","Although remote jobs save commuting time, designers prefer working from home.","Remote jobs save commuting time in order that designers commute daily."]', "Many designers prefer working from home because remote jobs save commuting time.", "Chuyển câu ghép dùng 'so' thành câu phức nguyên nhân với 'because'."),
            ("rewrite", "grammar", "She worked in London for three years so that she could gain international experience.", "", '["She worked in London for three years in order to gain international experience.","She worked in London for three years so as to gaining international experience.","She worked in London for three years despite gaining international experience.","Gaining international experience, London worked for her three years."]', "She worked in London for three years in order to gain international experience.", "so that + S + could V = in order to / so as to + V0."),
            ("rewrite", "grammar", "Since the project was supervised by a mentor, the interns finished ahead of schedule.", "", '["Supervised by a mentor, the interns finished the project ahead of schedule.","Supervising by a mentor, the interns finished the project ahead of schedule.","Having supervised by a mentor, the interns finished ahead of schedule.","To supervise by a mentor, the interns finished ahead of schedule."]', "Supervised by a mentor, the interns finished the project ahead of schedule.", "Rút gọn mệnh đề bị động cùng chủ ngữ: V3-ed..., S + V..."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["s(a)lary","v(a)cancy","(a)pplicant","m(a)nage"]', "v(a)cancy", "vacancy phát âm /eɪ/, còn salary, applicant, manage phát âm /æ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["r(e)sign","r(e)warding","r(e)cruit","d(e)adline"]', "d(e)adline", "deadline phát âm /e/, còn resign, rewarding, recruit phát âm /ɪ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["w(a)ge","st(a)ff","p(a)th","h(a)rd"]', "w(a)ge", "wage phát âm /eɪ/, còn staff, path, hard (British English) phát âm /ɑː/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["vacancy","salary","colleague","resign"]', "resign", "resign nhấn âm 2 (/rɪˈzaɪn/), còn vacancy, salary, colleague nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["recruit","promote","supervise","apply"]', "supervise", "supervise nhấn âm 1 (/ˈsuːpəvaɪz/), còn recruit, promote, apply nhấn âm 2."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["employee","applicant","internship","deadline"]', "employee", "employee nhấn âm 3 (hoặc 2-3 /ˌemplɔɪˈiː/), khác với applicant, internship, deadline đều nhấn âm 1."),
            ("reading_cloze", "reading", "Đoạn văn: 'Before applying for any (1) _____, candidates should carefully read the required qualifications.' Chọn đáp án cho (1):", "", '["vacancy","salary","holiday","commute"]', "vacancy", "apply for a vacancy (ứng tuyển vào vị trí trống)."),
            ("reading_cloze", "reading", "Đoạn văn: 'A summer internship lets university students (2) _____ hands-on experience in real teams.' Chọn đáp án cho (2):", "", '["gain","lose","resign","avoid"]', "gain", "Collocation: gain hands-on experience (tích lũy kinh nghiệm thực tiễn)."),
            ("reading_cloze", "reading", "Đoạn văn: '(3) _____ the schedule can be demanding, young engineers find the work deeply rewarding.' Chọn đáp án cho (3):", "", '["Although","Despite","Because","Therefore"]', "Although", "Theo sau là mệnh đề (S + V) mang nghĩa nhượng bộ -> Although."),
            ("reading_cloze", "reading", "Đoạn văn: 'Always organize your tasks carefully so you can (4) _____ tight deadlines without panic.' Chọn đáp án cho (4):", "", '["meet","break","skip","drop"]', "meet", "Collocation: meet deadlines (hoàn thành đúng hạn)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Finally, supportive (5) _____ make any workplace far more welcoming.' Chọn đáp án cho (5):", "", '["colleagues","vacancies","bonuses","resumes"]', "colleagues", "supportive colleagues (đồng nghiệp hỗ trợ nhiệt tình)."),
        ],
    },
})

GRADE12_DOSSIERS.update({
    "grade12-unit6": {
        "topic_overview_vi": "Unit 6 đi sâu vào Trí tuệ nhân tạo (Artificial Intelligence): trợ lý ảo, học máy, nhận diện khuôn mặt, đạo đức AI trong giáo dục & y tế — kết hợp Câu sai khiến Chủ động/Bị động (have/get sth done) & Câu điều kiện.",
        "vocab": [
            ("artificial intelligence", "/ˌɑːtɪˈfɪʃl ɪnˈtelɪdʒəns/", "noun", "trí tuệ nhân tạo", "Artificial intelligence helps doctors spot early signs on medical scans.", "🤖"),
            ("algorithm", "/ˈælɡərɪðəm/", "noun", "thuật toán", "Search engines use smart algorithms to rank accurate study materials.", "🧮"),
            ("automation", "/ˌɔːtəˈmeɪʃn/", "noun", "sự tự động hóa", "Warehouse automation speeds up sorting and shipping parcels.", "⚙️"),
            ("chatbot", "/ˈtʃætbɒt/", "noun", "trợ lý hội thoại tự động", "A bilingual chatbot answers university admission questions 24/7.", "💬"),
            ("virtual reality", "/ˌvɜːtʃuəl riˈæləti/", "noun", "thực tế ảo", "Virtual reality headsets let biology students explore a beating heart.", "🥽"),
            ("facial recognition", "/ˈfeɪʃl ˌrekəɡˈnɪʃn/", "noun", "nhận diện khuôn mặt", "Facial recognition unlocks smartphones securely in half a second.", "👤"),
            ("voice assistant", "/vɔɪs əˈsɪstənt/", "noun", "trợ lý giọng nói", "Drivers use a voice assistant to check traffic hands-free.", "🎙️"),
            ("autonomous", "/ɔːˈtɒnəməs/", "adjective", "tự hành, tự động", "Autonomous delivery robots navigate sidewalks using laser sensors.", "🚗"),
            ("interact", "/ˌɪntərˈækt/", "verb", "tương tác", "Learners interact with AI tutors to practice English pronunciation.", "🔄"),
            ("capable", "/ˈkeɪpəbl/", "adjective", "có năng lực, có khả năng", "Modern neural networks are capable of translating speech instantly.", "💡"),
            ("personalised", "/ˈpɜːsənəlaɪzd/", "adjective", "cá nhân hóa", "Adaptive apps create personalised study plans for each student.", "🎯"),
            ("simulate", "/ˈsɪmjuleɪt/", "verb", "mô phỏng", "Flight simulators let trainee pilots practice emergency landings safely.", "✈️"),
            ("analyse", "/ˈænəlaɪz/", "verb", "phân tích", "Scientists use AI models to analyse satellite climate data.", "📊"),
            ("accurate", "/ˈækjərət/", "adjective", "chính xác", "Training on clean datasets makes diagnostic predictions more accurate.", "🎯"),
            ("privacy", "/ˈprɪvəsi/", "noun", "quyền riêng tư", "Strict laws protect user privacy when collecting biometric data.", "🔒"),
            ("bias", "/ˈbaɪəs/", "noun", "thiên kiến, sự thiên vị", "Engineers must audit datasets to remove unfair algorithmic bias.", "⚖️"),
            ("misuse", "/ˌmɪsˈjuːs/", "noun", "sự lạm dụng, dùng sai mục đích", "Schools teach ethics to prevent the misuse of generative AI tools.", "⚠️"),
            ("gadget", "/ˈɡædʒɪt/", "noun", "thiết bị tiện ích", "Wearable health gadgets track heart rate and sleep quality.", "⌚"),
            ("sensor", "/ˈsensər/", "noun", "cảm biến", "Smart irrigation sensors water crops only when soil turns dry.", "📡"),
            ("upgrade", "/ˌʌpˈɡreɪd/", "verb", "nâng cấp", "The lab upgraded its servers to run local open-source AI models.", "⬆️"),
            ("data", "/ˈdeɪtə/", "noun", "dữ liệu", "AI systems rely on massive amounts of verified training data.", "💾"),
            ("human-like", "/ˈhjuːmən laɪk/", "adjective", "giống con người", "New speech models generate remarkably human-like intonation.", "🗣️"),
            ("platform", "/ˈplætfɔːm/", "noun", "nền tảng", "Our school built an online learning platform with instant feedback.", "🖥️"),
            ("handheld", "/ˈhændheld/", "adjective", "cầm tay", "Handheld translators help travelers read street signs abroad.", "📱"),
            ("malfunction", "/ˌmælˈfʌŋkʃn/", "verb", "gặp trục trặc kỹ thuật", "Backup brakes stop the robot immediately if sensors malfunction.", "🛠️"),
            ("ethical", "/ˈeθɪkl/", "adjective", "thuộc về đạo đức", "Developers debated ethical guidelines for self-driving vehicles.", "🧭"),
        ],
        "key_collocations": [
            {"en": "be capable of + V-ing", "ipa": "/bi ˈkeɪpəbl əv/", "vi": "có khả năng làm gì", "example": "Modern AI tools are capable of summarizing long research papers."},
            {"en": "have something done (by AI)", "ipa": "/hæv ˈsʌmθɪŋ dʌn/", "vi": "nhờ/cho làm việc gì (thể sai khiến bị động)", "example": "The company had its customer emails sorted automatically."},
            {"en": "interact with virtual tutors", "ipa": "/ˌɪntərˈækt wɪð ˈvɜːtʃuəl ˈtjuːtəz/", "vi": "tương tác với gia sư ảo", "example": "Students interact with virtual tutors to drill pronunciation."},
            {"en": "raise privacy concerns", "ipa": "/reɪz ˈprɪvəsi kənˈsɜːnz/", "vi": "làm dấy lên lo ngại về quyền riêng tư", "example": "Public facial recognition cameras raise serious privacy concerns."},
            {"en": "personalise learning paths", "ipa": "/ˈpɜːsənəlaɪz ˈlɜːnɪŋ pɑːθs/", "vi": "cá nhân hóa lộ trình học", "example": "Smart platforms personalise learning paths based on quiz mistakes."},
            {"en": "pose ethical challenges", "ipa": "/pəʊz ˈeθɪkl ˈtʃælɪndʒɪz/", "vi": "đặt ra thách thức đạo đức", "example": "Deepfake videos pose urgent ethical challenges for society."},
            {"en": "simulate real-world scenarios", "ipa": "/ˈsɪmjuleɪt ˈrɪəl wɜːld sɪˈnɑːriəʊz/", "vi": "mô phỏng tình huống thực tế", "example": "Medical students use VR to simulate real-world surgical scenarios."},
            {"en": "replace repetitive labor", "ipa": "/rɪˈpleɪs rɪˈpetətɪv ˈleɪbər/", "vi": "thay thế lao động lặp đi lặp lại", "example": "Robotic arms replace repetitive labor while humans oversee quality."},
        ],
        "word_family": [
            {"root": "automate (v)", "forms": "automation (n), automatic (adj), automatically (adv)", "vi": "tự động hóa / sự tự động hóa"},
            {"root": "capable (adj)", "forms": "capability (n), incapable (adj)", "vi": "có khả năng / năng lực"},
            {"root": "accurate (adj)", "forms": "accuracy (n), accurately (adv), inaccurate (adj)", "vi": "chính xác / độ chính xác"},
            {"root": "interact (v)", "forms": "interaction (n), interactive (adj)", "vi": "tương tác / mang tính tương tác"},
            {"root": "simulate (v)", "forms": "simulation (n), simulator (n)", "vi": "mô phỏng / trình mô phỏng"},
            {"root": "ethic (n)", "forms": "ethics (n), ethical (adj), ethically (adv)", "vi": "đạo đức / có đạo đức"},
        ],
        "communication_dialogue": [
            {"speaker": "Quang", "en": "Have you tried using the AI speaking coach in our English app yet?", "vi": "Cậu đã thử dùng gia sư luyện nói AI trong ứng dụng tiếng Anh chưa?"},
            {"speaker": "Vy", "en": "Yes! I had my pronunciation checked yesterday and it spotted three silent letters I missed.", "vi": "Rồi! Hôm qua tớ cho app chấm phát âm và nó chỉ ra ba âm câm tớ đọc thiếu."},
            {"speaker": "Quang", "en": "Cool! It really helps personalise practice without feeling embarrassed.", "vi": "Hay thật! Nó giúp cá nhân hóa luyện tập mà không bị ngại."},
            {"speaker": "Vy", "en": "True, though our teacher reminded us never to copy AI essays blindly.", "vi": "Đúng vậy, dù thầy cũng nhắc bọn mình không bao giờ chép bài AI một cách mù quáng."},
            {"speaker": "Quang", "en": "Definitely. AI should assist our critical thinking, not replace it—and we must protect data privacy too.", "vi": "Chắc chắn rồi. AI nên hỗ trợ tư duy phản biện chứ không thay thế, và ta cũng phải bảo vệ quyền riêng tư dữ liệu."},
            {"speaker": "Vy", "en": "Agreed! Used ethically, smart technology is an incredible study partner.", "vi": "Chuẩn luôn! Dùng có đạo đức thì công nghệ thông minh là bạn học tuyệt vời."},
        ],
        "writing_guide": {
            "task_prompt_en": "Write an essay (150-180 words) discussing the advantages and risks of using Artificial Intelligence in high school education.",
            "outline_vi": "1. Mở bài: Sự phổ biến của AI trong lớp học hiện đại.\n2. Thân bài 1 (Lợi ích): Học cá nhân hóa, phản hồi tức thì, mô phỏng VR sinh động.\n3. Thân bài 2 (Rủi ro): Ỷ lại làm giảm tư duy độc lập, rủi ro rò rỉ dữ liệu & thiên kiến.\n4. Kết bài: Hướng dẫn học sinh dùng AI có trách nhiệm.",
            "band_phrases": ["Artificial intelligence is transforming education at unprecedented speed...", "On the one hand, adaptive tools empower learners to...", "Nevertheless, over-reliance on automated answers risks...", "Privacy safeguards and academic honesty must...", "When guided by teachers, AI serves as..."],
            "model_paragraph_en": "Artificial intelligence is rapidly reshaping how high school students learn and revise. On the bright side, intelligent tutoring platforms can analyse individual mistakes instantly and provide personalised exercises, enabling learners to practice speaking or grammar anytime. Furthermore, virtual reality simulations make abstract science concepts tangible and exciting. Nevertheless, uncritical use of AI carries notable risks. Students who let chatbots write entire assignments fail to develop independent critical thinking and writing fluency. Additionally, unchecked platforms may raise data privacy concerns or occasionally generate inaccurate facts. Therefore, schools should establish clear ethical guidelines rather than banning technology outright. When learners use AI to brainstorm ideas and check feedback while writing authentically themselves, technology becomes a powerful catalyst for human intelligence.",
        },
        "exam_tips_vi": "Cấu trúc trọng tâm Unit 6 là Thể sai khiến (Causatives): Chủ động 'have + sb + V0' = 'get + sb + TO V0'; Bị động 'have/get + sth + V3/ed'. Đừng nhầm lẫn giữa 'have sb DO sth' (không to) và 'get sb TO DO sth' (có to)!",
        "reading_title": "Artificial Intelligence in Everyday Life: Promise, Ethics, and Human Control",
        "reading_text": "Less than a decade ago, talking to a computer felt like science fiction. Today, artificial intelligence quietly powers countless everyday services. When you unlock your phone with facial recognition, receive movie recommendations, or translate a foreign menu with a handheld camera, sophisticated algorithms are working behind the scenes.\n\nIn healthcare and agriculture, AI's positive impact is especially striking. Hospital imaging systems trained on millions of X-rays can detect early-stage lung anomalies faster than human eyes alone, allowing doctors to treat patients sooner. On farms, drone sensors analyse leaf color to spot crop diseases early, reducing chemical pesticide use while protecting harvests.\n\nYet experts caution that smarter machines require wiser human rules. Because algorithms learn from historical data, flawed datasets can introduce hidden bias into hiring or loan decisions. Privacy advocates also warn against collecting biometric data without clear consent, while educators stress that students must verify AI outputs rather than trusting every generated sentence blindly. Ultimately, the future of AI depends less on raw computing power than on ethical design that keeps human well-being firmly in charge.",
        "reading_vi": "Bài đọc điểm qua ứng dụng AI hằng ngày (nhận diện khuôn mặt, dịch thuật, X-quang y tế, cảm biến nông nghiệp giảm thuốc trừ sâu) và nhấn mạnh các vấn đề đạo đức cần kiểm soát: thiên kiến thuật toán từ dữ liệu, quyền riêng tư sinh trắc học và trách nhiệm kiểm chứng thông tin của con người.",
        "reading_qa": [
            {"q": "How do AI systems assist doctors and farmers according to paragraph 2?", "a": "They detect early anomalies on X-rays and spot crop diseases to cut pesticide use."},
            {"q": "What causes hidden bias inside some AI hiring or loan algorithms?", "a": "Learning from flawed historical training data."},
            {"q": "What determines the safe future of AI according to the conclusion?", "a": "Ethical design that keeps human well-being firmly in control."},
        ],
        "listening_monologue": "Tech Today Podcast: Imagine getting your essays checked for grammar patterns in two seconds, or having a virtual science lab simulated right on your tablet. That's how modern AI supports learners—yet engineers remind us that we must never let automated tools make final moral decisions for humans.",
        "speaking_prompt": "Talk about one AI application you use (or know about) and discuss both its benefits and precautions.",
        "speaking_cues": ["Name the AI application", "How it helps people in study or daily life", "One potential risk (privacy, accuracy, over-reliance)", "How to use it responsibly"],
        "speaking_sample": "An AI application I regularly use is an interactive English voice assistant on my phone. Whenever I practice speaking, I can have my pronunciation analysed immediately and get tips on tricky vowel sounds. It also simulates everyday conversations like ordering food or attending a job interview, which builds real confidence. However, relying only on chatbots could reduce natural human interaction, and AI tools occasionally misunderstand regional accents or make factual errors. Therefore, I treat AI as a helpful daily practice tool while still debating ideas face-to-face with classmates and teachers.",
        "grammar_lessons": [
            {
                "title_vi": "Thể sai khiến Chủ động & Bị động (Active & Passive Causatives)",
                "formula": "Chủ động: have + sb + V0 | get + sb + to V0 || Bị động: have / get + sth + V3/ed (+ by sb)",
                "rules_vi": "Dùng thể sai khiến khi chủ ngữ nhờ/thuê/cài đặt cho ai đó hoặc hệ thống AI thực hiện một việc thay mình.",
                "traps_vi": "Bẫy số 1: 'have + người + V0' (không to), nhưng 'get + người + TO V0' (có to)! Bẫy số 2: Khi tân ngữ là VẬT ('my laptop', 'the data'), chia V3/ed ở cả have và get.",
                "examples": [
                    "The school had IT engineers install a smart chatbot on the portal.",
                    "We got the technicians to upgrade our robotics lab servers yesterday.",
                    "Students can have their spoken answers evaluated instantly by the AI app.",
                ],
            },
            {
                "title_vi": "Tính từ & Động từ với Giới từ (Capable of, Rely on, Interact with)",
                "formula": "be capable OF + V-ing | be able TO + V0 | interact WITH | protect sb FROM | rely ON",
                "rules_vi": "Lưu ý cặp đồng nghĩa dễ nhầm: 'capable OF V-ing' nhưng 'able TO V0'.",
                "traps_vi": "Thí sinh hay viết sai 'capable to analyse' -> đúng phải là 'capable of analysing'.",
                "examples": [
                    "This lightweight model is capable of running offline on 4GB laptops.",
                    "Learners interact with virtual avatars to simulate job interviews.",
                    "Strong encryption protects personal biometric data from misuse.",
                ],
            },
            {
                "title_vi": "Câu điều kiện Loại 2, 3 & Điều kiện hỗn hợp (Conditionals in Tech Context)",
                "formula": "Type 2: If + QKĐ (were), S + would/could + V0 | Type 3: If + had V3, S + would have V3",
                "rules_vi": "Dùng Type 2 giả định kịch bản AI không có thật ở hiện tại; Type 3 giả định sự cố công nghệ đã không xảy ra trong quá khứ.",
                "traps_vi": "Chú ý câu điều kiện hỗn hợp: 'If engineers had audited the dataset earlier (QK), the algorithm wouldn't show bias now (HT)'.",
                "examples": [
                    "If robots handled all dangerous mining, fewer workers would suffer injuries.",
                    "If the developer had backed up the server, no training data would have been lost.",
                    "If we hadn't invented voice assistants, visually impaired users would face more barriers today.",
                ],
            },
        ],
        "custom_questions": [
            ("word_form", "vocabulary", "Robotic ______ (AUTOMATE) has dramatically boosted assembly speed in modern factories.", "", "[]", "automation", "Sau tính từ 'Robotic' cần danh từ: automate -> automation (sự tự động hóa)."),
            ("word_form", "vocabulary", "This smart tutor creates ______ (PERSON) revision quizzes based on each learner's errors.", "", "[]", "personalised", "Trước danh từ 'revision quizzes' cần tính từ: personalised (hoặc personalized)."),
            ("word_form", "vocabulary", "Doctors check whether the AI scan provides an ______ (ACCURACY) diagnosis.", "", "[]", "accurate", "Sau mạo từ 'an' trước danh từ 'diagnosis' cần tính từ: accurate (chính xác)."),
            ("word_form", "vocabulary", "Users demand strict rules to safeguard digital ______ (PRIVATE) on social platforms.", "", "[]", "privacy", "Sau tính từ 'digital' cần danh từ: private -> privacy (quyền riêng tư)."),
            ("word_form", "vocabulary", "Flight ______ (SIMULATE) train new pilots safely before they enter real cockpits.", "", "[]", "simulators", "Chủ ngữ số nhiều trước động từ 'train' chỉ thiết bị mô phỏng: simulators."),
            ("word_form", "vocabulary", "Developers should design AI systems ______ (ETHIC) so everyone benefits fairly.", "", "[]", "ethically", "Bổ nghĩa cho động từ 'design' cần trạng từ: ethic -> ethically."),
            ("error_spot", "grammar", "Our school (A) had an experienced developer (B) to build (C) an interactive study chatbot (D) last month.", "", '["A","B","C","D"]', "B", "Sửa 'to build' -> 'build' vì thể sai khiến chủ động: have + someone + V0 (không có to)."),
            ("error_spot", "grammar", "She (A) got her voice recordings (B) analysing (C) by the pronunciation coach (D) before the oral test.", "", '["A","B","C","D"]', "B", "Sửa 'analysing' -> 'analysed' vì thể sai khiến bị động: get + something + V3/ed."),
            ("error_spot", "grammar", "Modern translation apps are (A) capable (B) to convert spoken Vietnamese (C) into fluent English (D) within seconds.", "", '["A","B","C","D"]', "B", "Sửa 'to convert' -> 'of converting' vì cấu trúc chuẩn là 'be capable of + V-ing'."),
            ("error_spot", "grammar", "If the team (A) audited the training data earlier, the facial recognition tool (B) wouldn't have (C) made that mistake (D) yesterday.", "", '["A","B","C","D"]', "A", "Sửa 'audited' -> 'had audited' vì giả định trái quá khứ (Yesterday -> Câu điều kiện loại 3)."),
            ("error_spot", "grammar", "The robotics club (A) got a mentor (B) explain how laser sensors (C) prevent autonomous cars (D) from crashing.", "", '["A","B","C","D"]', "B", "Sửa 'explain' -> 'to explain' vì cấu trúc chủ động với 'get': get + someone + to V0."),
            ("error_spot", "grammar", "Because of (A) a sudden sensor malfunction, the lab (B) had to upgrade (C) all its hardware (D) by themselves.", "", '["A","B","C","D"]', "D", "Sửa 'by themselves' -> 'by itself' vì chủ ngữ 'the lab' là danh từ số ít."),
            ("rewrite", "grammar", "A technician upgraded our school's server hardware yesterday morning.", "", '["We had a technician upgrade our school\'s server hardware yesterday morning.","We had a technician to upgrade our school\'s server hardware yesterday morning.","We got a technician upgrade our school\'s server hardware yesterday morning.","We had our school\'s server hardware upgrade yesterday morning."]', "We had a technician upgrade our school's server hardware yesterday morning.", "Thể sai khiến chủ động: have + sb + V0."),
            ("rewrite", "grammar", "They asked an AI specialist to check the algorithm for unfair bias.", "", '["They got an AI specialist to check the algorithm for unfair bias.","They had an AI specialist to check the algorithm for unfair bias.","They got the algorithm checking by an AI specialist for unfair bias.","They made an AI specialist checking the algorithm for unfair bias."]', "They got an AI specialist to check the algorithm for unfair bias.", "get + someone + to V0 = nhờ ai làm gì."),
            ("rewrite", "grammar", "Someone translates all the hospital's patient guides into five languages using software.", "", '["The hospital has all its patient guides translated into five languages using software.","The hospital has all its patient guides translate into five languages.","The hospital gets all its patient guides to translate into five languages.","All its patient guides have translated the hospital into five languages."]', "The hospital has all its patient guides translated into five languages using software.", "Thể sai khiến bị động: have + sth + V3/ed."),
            ("rewrite", "grammar", "This new medical model can detect tiny lung anomalies within seconds.", "", '["This new medical model is capable of detecting tiny lung anomalies within seconds.","This new medical model is capable to detect tiny lung anomalies within seconds.","This new medical model has capable of detecting tiny lung anomalies.","Detecting tiny lung anomalies is capable with this new medical model."]', "This new medical model is capable of detecting tiny lung anomalies within seconds.", "can + V0 = be capable of + V-ing."),
            ("rewrite", "grammar", "The developer didn't test the sensors, so the delivery robot hit a bench.", "", '["If the developer had tested the sensors, the delivery robot wouldn\'t have hit a bench.","If the developer tested the sensors, the delivery robot wouldn\'t hit a bench.","Had the developer tested the sensors, the delivery robot would hit a bench.","Unless the developer had tested the sensors, the robot wouldn\'t have hit a bench."]', "If the developer had tested the sensors, the delivery robot wouldn't have hit a bench.", "Điều kiện loại 3 trái quá khứ: If + S + had V3, S + would have V3."),
            ("rewrite", "grammar", "Don't share personal passwords with unverified chatbots, or hackers may steal your data.", "", '["If you share personal passwords with unverified chatbots, hackers may steal your data.","If you didn\'t share personal passwords, hackers might steal your data.","Unless you share personal passwords, hackers may steal your data.","Were you to share passwords, hackers wouldn\'t steal your data."]', "If you share personal passwords with unverified chatbots, hackers may steal your data.", "Mệnh đề mệnh lệnh phủ định 'Don't..., or...' = 'If you..., ...'."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["pl(a)tform","g(a)dget","d(a)ta","ch(a)tbot"]', "d(a)ta", "data phát âm /ˈdeɪtə/, còn platform, gadget, chatbot phát âm /æ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["s(e)nsor","(e)thical","d(e)tect","h(e)ld"]', "d(e)tect", "detect có âm đầu không nhấn phát âm /ɪ/, còn sensor, ethical, held phát âm /e/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["pr(i)vacy","b(i)as","v(i)rus","v(i)rtual"]', "v(i)rtual", "virtual phát âm /ɜː/, còn privacy, bias, virus đều phát âm /aɪ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["algorithm","accuracy","privacy","automation"]', "automation", "automation nhấn âm 3 (/ˌɔːtəˈmeɪʃn/), còn algorithm, accuracy, privacy nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["gadget","sensor","platform","machine"]', "machine", "machine nhấn âm 2 (/məˈʃiːn/), còn gadget, sensor, platform nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["simulate","analyse","robot","upgrade"]', "upgrade", "động từ upgrade nhấn âm 2 (/ʌpˈɡreɪd/), còn simulate, analyse, robot nhấn âm 1."),
            ("reading_cloze", "reading", "Đoạn văn: 'Intelligent apps are capable (1) _____ adapting practice tasks to each student's level.' Chọn đáp án cho (1):", "", '["of","to","for","with"]', "of", "Cấu trúc cố định: be capable of + V-ing."),
            ("reading_cloze", "reading", "Đoạn văn: 'Last week, our school had an engineer (2) _____ a bilingual helper bot on our website.' Chọn đáp án cho (2):", "", '["install","to install","installed","installing"]', "install", "Thể sai khiến chủ động: have + sb + V0."),
            ("reading_cloze", "reading", "Đoạn văn: 'Laser (3) _____ allow autonomous delivery carts to avoid pedestrians safely.' Chọn đáp án cho (3):", "", '["sensors","privacies","biases","essays"]', "sensors", "sensors (cảm biến) giúp xe tự hành phát hiện vật cản."),
            ("reading_cloze", "reading", "Đoạn văn: 'However, engineers must check datasets carefully to remove hidden (4) _____.' Chọn đáp án cho (4):", "", '["bias","gadgets","platforms","chatbots"]', "bias", "algorithmic bias (thiên kiến thuật toán)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Used responsibly, AI tools (5) _____ human creativity rather than replacing it.' Chọn đáp án cho (5):", "", '["enhance","delete","forbid","damage"]', "enhance", "enhance (nâng cao, bổ trợ) phù hợp ngữ cảnh tích cực."),
        ],
    },
    "grade12-unit7": {
        "topic_overview_vi": "Unit 7 khám phá Thế giới truyền thông đại chúng (The World of Mass Media): báo in, phát thanh, truyền hình, mạng xã hội, tin giả và kiểm chứng nguồn tin — kết hợp Mệnh đề trạng ngữ chỉ Cách thức (as if / like) & Kết quả (so...that / such...that).",
        "vocab": [
            ("mass media", "/mæs ˈmiːdiə/", "noun", "truyền thông đại chúng", "Mass media shapes how citizens stay informed about global events.", "📺"),
            ("broadcast", "/ˈbrɔːdkɑːst/", "verb", "phát sóng, truyền hình", "National television will broadcast the science finals live tonight.", "📡"),
            ("journalism", "/ˈdʒɜːnəlɪzəm/", "noun", "nghề báo, báo chí", "Investigative journalism uncovers truths hidden from the public.", "📰"),
            ("credible", "/ˈkredəbl/", "adjective", "đáng tin cậy", "Always verify statistics from credible academic or official sources.", "✔️"),
            ("credibility", "/ˌkredəˈbɪləti/", "noun", "độ tin cậy, uy tín", "Publishing unverified rumors quickly destroys a newspaper's credibility.", "🏛️"),
            ("misinformation", "/ˌmɪsɪnfəˈmeɪʃn/", "noun", "thông tin sai lệch", "Media literacy helps teenagers spot misinformation on short-video feeds.", "🚫"),
            ("fake news", "/feɪk njuːz/", "noun", "tin giả", "Sensational headlines often disguise fake news designed to attract clicks.", "⚠️"),
            ("fact-check", "/ˈfækt tʃek/", "verb", "kiểm chứng thông tin", "Responsible readers fact-check viral claims before hitting share.", "🔍"),
            ("viral", "/ˈvaɪrəl/", "adjective", "lan truyền nhanh chóng", "Her inspiring clean-water video went viral overnight.", "🚀"),
            ("social media", "/ˌsəʊʃl ˈmiːdiə/", "noun", "mạng xã hội", "Social media lets small local businesses reach nationwide audiences.", "📱"),
            ("billboard", "/ˈbɪlbɔːd/", "noun", "biển quảng cáo ngoài trời", "Digital billboards light up busy downtown intersections.", "🪧"),
            ("commercial", "/kəˈmɜːʃl/", "noun", "mẩu quảng cáo (TV/radio)", "A clever thirty-second commercial convinced viewers to recycle cans.", "🎬"),
            ("podcast", "/ˈpɒdkɑːst/", "noun", "chương trình âm thanh số", "Commuters listen to English news podcasts on the morning train.", "🎧"),
            ("bulletin", "/ˈbʊlətɪn/", "noun", "bản tin ngắn", "The evening weather bulletin warned coastal boats about strong winds.", "📢"),
            ("headline", "/ˈhedlaɪn/", "noun", "tiêu đề bài báo", "Clickbait headlines exaggerate minor facts to grab attention.", "🗞️"),
            ("viewer", "/ˈvjuːər/", "noun", "khán giả truyền hình", "Millions of viewers tuned in for the championship match.", "👀"),
            ("subscriber", "/səbˈskraɪbər/", "noun", "người đăng ký theo dõi", "The educational science channel gained half a million subscribers.", "🔔"),
            ("circulation", "/ˌsɜːkjəˈleɪʃn/", "noun", "số lượng phát hành (báo in)", "Print newspaper circulation fell as readers shifted to news apps.", "📄"),
            ("censorship", "/ˈsensəʃɪp/", "noun", "sự kiểm duyệt", "Platforms enforce moderation to limit hate speech while debating censorship.", "🛡️"),
            ("objective", "/əbˈdʒektɪv/", "adjective", "khách quan", "Good reporters remain objective and interview both sides of an issue.", "⚖️"),
            ("biased", "/ˈbaɪəst/", "adjective", "thiên vị, phiến diện", "A biased article presents only one perspective while hiding key facts.", "↕️"),
            ("interactive", "/ˌɪntərˈæktɪv/", "adjective", "có tính tương tác", "Digital news features interactive maps and live Q&A polls.", "👆"),
            ("target audience", "/ˈtɑːɡɪt ˈɔːdiəns/", "noun", "khán giả mục tiêu", "Teenagers are the primary target audience for study-skills reels.", "🎯"),
            ("publicity", "/pʌbˈlɪsəti/", "noun", "sự quảng bá công chúng", "The charity run gained huge publicity after local singers joined.", "📣"),
            ("update", "/ˌʌpˈdeɪt/", "verb", "cập nhật", "Live blogs update flood warnings every ten minutes.", "🔄"),
            ("accessible", "/əkˈsesəbl/", "adjective", "dễ tiếp cận", "Online news makes global reporting accessible even in remote villages.", "🌐"),
        ],
        "key_collocations": [
            {"en": "go viral on social media", "ipa": "/ɡəʊ ˈvaɪrəl ɒn ˈsəʊʃl ˈmiːdiə/", "vi": "lan truyền chóng mặt trên mạng xã hội", "example": "The student's eco-invention clip went viral on social media within hours."},
            {"en": "verify / fact-check a source", "ipa": "/ˈverɪfaɪ ə sɔːs/", "vi": "xác minh nguồn tin", "example": "Always fact-check a source before forwarding breaking news."},
            {"en": "spread misinformation", "ipa": "/spred ˌmɪsɪnfəˈmeɪʃn/", "vi": "phát tán thông tin sai lệch", "example": "Sharing unverified rumors unintentionally spreads misinformation."},
            {"en": "attract public attention", "ipa": "/əˈtrækt ˈpʌblɪk əˈtenʃn/", "vi": "thu hút sự chú ý của công chúng", "example": "Bold visual infographics quickly attract public attention."},
            {"en": "reach a wider audience", "ipa": "/riːtʃ ə ˈwaɪdər ˈɔːdiəns/", "vi": "tiếp cận lượng khán giả rộng lớn hơn", "example": "Adding subtitles helped the documentary reach a wider audience."},
            {"en": "digital vs print media", "ipa": "/ˈdɪdʒɪtl ˈmiːdiə/", "vi": "truyền thông số vs báo in", "example": "Digital media offers instant updates, whereas print media encourages deeper reading."},
            {"en": "catchy clickbait headline", "ipa": "/ˈkætʃi ˈklɪkbeɪt ˈhedlaɪn/", "vi": "tiêu đề giật gân câu view", "example": "Savvy readers look past catchy clickbait headlines to read actual evidence."},
            {"en": "in charge of broadcasting", "ipa": "/ɪn tʃɑːdʒ əv ˈbrɔːdkɑːstɪŋ/", "vi": "phụ trách phát sóng", "example": "The school radio club is in charge of broadcasting weekly bulletins."},
        ],
        "word_family": [
            {"root": "inform (v)", "forms": "information (n), misinformation (n), informative (adj)", "vi": "thông báo / thông tin / thông tin sai lệch"},
            {"root": "credit (n)", "forms": "credible (adj), credibility (n), incredible (adj)", "vi": "uy tín / đáng tin / độ tin cậy"},
            {"root": "public (adj)", "forms": "publicise (v), publicity (n), publication (n)", "vi": "công chúng / công khai / sự quảng bá"},
            {"root": "interact (v)", "forms": "interaction (n), interactive (adj), interactively (adv)", "vi": "tương tác / mang tính tương tác"},
            {"root": "access (n/v)", "forms": "accessible (adj), accessibility (n), inaccessible (adj)", "vi": "tiếp cận / dễ tiếp cận"},
            {"root": "journal (n)", "forms": "journalist (n), journalism (n), journalistic (adj)", "vi": "tạp chí / nhà báo / nghề báo"},
        ],
        "communication_dialogue": [
            {"speaker": "Khanh", "en": "Did you see that crazy post claiming schools are canceling summer break?!", "vi": "Cậu thấy bài đăng điên rồ bảo trường học sắp hủy nghỉ hè chưa?!"},
            {"speaker": "Duc", "en": "Hold on—that sounds like fake news. Did you fact-check the source?", "vi": "Khoan đã—nghe như tin giả ấy. Cậu kiểm chứng nguồn chưa?"},
            {"speaker": "Khanh", "en": "Actually, no... it had fifty thousand shares so it looked as if it were real!", "vi": "Thật ra chưa... nó có tận năm mươi nghìn lượt chia sẻ nên trông như thật luôn!"},
            {"speaker": "Duc", "en": "That's a classic trap. Viral posts spread misinformation so quickly that people panic before checking.", "vi": "Bẫy kinh điển đấy. Bài viral lan truyền tin sai nhanh đến mức mọi người hoảng trước khi kiểm tra."},
            {"speaker": "Khanh", "en": "Let's check the official Ministry bulletin. Yep—nothing like that was announced!", "vi": "Để tớ xem bản tin chính thức của Bộ. Đúng rồi—chẳng có thông báo nào như thế cả!"},
            {"speaker": "Duc", "en": "Good lesson: always look for credible journalism instead of clickbait headlines.", "vi": "Bài học nhớ đời: luôn tìm báo chí uy tín thay vì tiêu đề giật gân câu tương tác."},
        ],
        "writing_guide": {
            "task_prompt_en": "Write a compare-and-contrast paragraph or essay (150-180 words) on digital media versus traditional print media.",
            "outline_vi": "1. Mở bài: Sự chuyển dịch mạnh mẽ từ báo in/truyền hình sang truyền thông số.\n2. Điểm giống nhau: Đều cung cấp tin tức, giải trí và định hướng dư luận.\n3. Điểm khác nhau: Tốc độ & tính tương tác (số) vs Độ sâu, độ tin cậy biên tập (báo in).\n4. Kết bài: Kết hợp đọc chọn lọc cả hai kênh.",
            "band_phrases": ["While both platforms aim to inform the public...", "Digital media stands out for its immediacy and interactivity...", "By contrast, traditional print newspapers...", "Such rapid information flow requires readers to...", "Combining instant digital updates with credible reporting..."],
            "model_paragraph_en": "In the twenty-first century, mass media has shifted dramatically from ink on paper to glowing smartphone screens. While both traditional print media and digital platforms strive to inform and educate the public, they differ sharply in speed and interaction. Print newspapers and radio bulletins undergo strict editorial fact-checking, offering reliable depth, yet their circulation continues to shrink because printing takes hours. Conversely, social media and online portals broadcast breaking news within seconds and invite viewers to comment, share, and watch interactive graphics. However, digital news spreads so rapidly that misinformation and clickbait headlines often mislead careless readers. Therefore, modern citizens should value the immediacy of digital platforms while upholding the high credibility standards of classic journalism.",
        },
        "exam_tips_vi": "Chuyên đề ngữ pháp Unit 7: (1) Mệnh đề chỉ Kết quả: 'so + adj/adv + that' vs 'such + (a/an) + adj + N + that' (bẫy: 'so many/much/few/little + N + that' dùng SO chứ không dùng SUCH!); (2) Mệnh đề chỉ Cách thức: 'as if / as though + QKĐ (hoặc were)' khi giả định không có thật ở hiện tại!",
        "reading_title": "Navigating the Mass Media Maze: Speed, Virality, and Media Literacy",
        "reading_text": "Two decades ago, most families gathered around the living room television at seven o'clock to watch the evening news bulletin or read a printed morning paper over breakfast. Today, mass media fits inside a pocket. Smartphones deliver instant alerts, podcasts, livestreams, and short-form video reels from every corner of the planet around the clock.\n\nThis digital revolution offers undeniable democratic benefits. Independent journalists, teachers, and local activists can reach a wide audience without owning an expensive printing press or television tower. Interactive maps and data visualizations make complex topics—from climate change to public budgets—far more accessible to ordinary citizens.\n\nYet speed brings serious side effects. Social media algorithms often promote emotional or shocking headlines because outrage drives clicks and keeps viewers scrolling. As a result, fabricated rumors sometimes go viral faster than careful corrections, eroding trust in credible journalism. Moreover, constant scrolling can trap users in echo chambers where they only hear biased viewpoints matching their own. Developing strong media literacy is therefore essential: before sharing any dramatic post, smart readers pause to check the author, verify official data, and ask whether a story informs or merely manipulates.",
        "reading_vi": "Bài đọc so sánh truyền thông đại chúng truyền thống (bản tin 7 giờ tối, báo giấy) với kỷ nguyên smartphone (podcast, livestream, bản đồ tương tác), nêu lợi ích dân chủ hóa thông tin và mặt trái của thuật toán ưu tiên cảm xúc gây sốc (tin giả lan nhanh hơn tin đính chính, hiệu ứng buồng vang), nhấn mạnh kỹ năng đọc hiểu truyền thông (media literacy).",
        "reading_qa": [
            {"q": "How has digital mass media empowered independent creators and teachers?", "a": "They can reach wide audiences without expensive printing presses or TV towers."},
            {"q": "Why do social media algorithms often amplify shocking headlines?", "a": "Because outrage drives clicks and keeps viewers scrolling longer."},
            {"q": "What steps define strong media literacy according to the conclusion?", "a": "Pausing to check the author, verify official data, and question the story's motive."},
        ],
        "listening_monologue": "Media Literacy Workshop: When you see a shocking video going viral, check three clues before sharing. First, who published it—is it a credible newsroom or an anonymous account? Second, look at the upload date, because old footage is often recycled out of context. Third, cross-check at least two independent sources.",
        "speaking_prompt": "Compare traditional mass media (TV, newspapers) with social media and share how you avoid fake news.",
        "speaking_cues": ["Which media channels you use most daily", "Strengths of social media vs traditional news", "Why fake news spreads so easily", "Your personal habit for fact-checking"],
        "speaking_sample": "Personally, I get most daily updates from digital news apps and educational podcasts, though my family still watches the evening TV bulletin together. Social media is so fast and interactive that breaking events go viral within minutes, whereas print and TV journalism usually maintain stricter fact-checking standards. Unfortunately, flashy clickbait headlines make misinformation spread effortlessly when people share without reading past the title. To stay safe, I always follow credible official outlets, cross-check surprising claims on two separate platforms, and avoid forwarding emotional posts without verified data.",
        "grammar_lessons": [
            {
                "title_vi": "Mệnh đề Trạng ngữ chỉ Kết quả (so... that / such... that)",
                "formula": "so + adj/adv + that + S + V | so + many/much/few/little + N + that | such + (a/an) + adj + N + that",
                "rules_vi": "Diễn tả mức độ cao đến nỗi dẫn đến một kết quả cụ thể. Nếu có 'many / much / few / little' đứng trước danh từ, BẮT BUỘC dùng 'so', không dùng 'such'!",
                "traps_vi": "Bẫy đảo ngữ THPTQG: 'So + adj + be + S + that...' hoặc 'Such + be + N + that...' (Ví dụ: So viral was the clip that millions watched it).",
                "examples": [
                    "The headline was so misleading that thousands of readers fell for the hoax.",
                    "It was such a credible documentary that schools used it in history classes.",
                    "Social platforms spread so much misinformation that fact-checking became essential.",
                ],
            },
            {
                "title_vi": "Mệnh đề Trạng ngữ chỉ Cách thức (as if / as though / like)",
                "formula": "S + V + as if / as though + S + V(QKĐ / were) [giả định trái thực tế] | V(HTĐ) [có khả năng thật]",
                "rules_vi": "Dùng 'as if / as though' (như thể là) để mô tả cách ai đó nói, hành xử hoặc truyền thông đưa tin.",
                "traps_vi": "Khi điều được ví là KHÔNG CÓ THẬT ở hiện tại, động từ sau 'as if/as though' lùi về Quá khứ đơn (động từ 'to be' ưu tiên dùng 'were' cho mọi ngôi).",
                "examples": [
                    "The fake blog wrote as if it were an official government newsroom.",
                    "He talks about the viral video as though he had filmed it himself.",
                    "News anchors speak clearly as if they were conversing directly with each viewer.",
                ],
            },
            {
                "title_vi": "Cấu trúc So sánh & Nhượng bộ trong Bối cảnh Truyền thông",
                "formula": "whereas / while (trong khi đó - đối lập) | not only... but also... | neither... nor...",
                "rules_vi": "Dùng để so sánh báo in và mạng xã hội mạch lạc trong bài đọc hiểu và viết câu.",
                "traps_vi": "Chú ý hòa hợp chủ ngữ - động từ với 'Not only A but also B' và 'Neither A nor B': động từ chia theo B (chủ ngữ gần hơn)!",
                "examples": [
                    "Print circulation has declined, whereas digital podcast audiences keep growing.",
                    "Not only students but also elderly citizens now rely on smartphones for weather bulletins.",
                    "Neither clickbait headlines nor unverified rumors belong in responsible journalism.",
                ],
            },
        ],
        "custom_questions": [
            ("word_form", "vocabulary", "Checking multiple sources protects a newsroom's long-term ______ (CREDIBLE).", "", "[]", "credibility", "Sau tính từ 'long-term' cần danh từ: credible -> credibility (độ tin cậy)."),
            ("word_form", "vocabulary", "Viral ______ (INFORM) during storms can cause unnecessary panic among residents.", "", "[]", "misinformation", "Dựa vào ngữ cảnh 'gây hoang mang không cần thiết' cần danh từ mang nghĩa tiêu cực: misinformation."),
            ("word_form", "vocabulary", "Good reporters present facts ______ (OBJECTIVE) without taking unfair sides.", "", "[]", "objectively", "Bổ nghĩa cho động từ 'present' cần trạng từ: objective -> objectively (một cách khách quan)."),
            ("word_form", "vocabulary", "Modern digital platforms offer highly ______ (INTERACT) charts and reader polls.", "", "[]", "interactive", "Trước danh từ 'charts' cần tính từ: interact -> interactive (có tính tương tác)."),
            ("word_form", "vocabulary", "Rural libraries ensure trusted newspapers remain ______ (ACCESS) to elderly readers.", "", "[]", "accessible", "Sau liên động từ 'remain' cần tính từ: access -> accessible (dễ tiếp cận)."),
            ("word_form", "vocabulary", "He hopes to pursue investigative ______ (JOURNAL) after graduating from university.", "", "[]", "journalism", "Sau tính từ 'investigative' cần danh từ chỉ nghề nghiệp/lĩnh vực: journalism (nghề báo)."),
            ("error_spot", "grammar", "The rumor went (A) such viral on social media (B) that millions of users (C) shared it (D) without fact-checking.", "", '["A","B","C","D"]', "A", "Sửa 'such viral' -> 'so viral' vì phía sau chỉ có tính từ 'viral' không có danh từ (so + adj + that)."),
            ("error_spot", "grammar", "That anonymous website writes (A) as if it (B) is an official agency, (C) even though it spreads (D) clickbait hoaxes.", "", '["A","B","C","D"]', "B", "Sửa 'is' -> 'were' vì tình huống giả định trái thực tế sau 'as if' (nó không phải cơ quan chính thức)."),
            ("error_spot", "grammar", "Online portals publish (A) such many daily alerts (B) that readers sometimes feel (C) overwhelmed by (D) constant updates.", "", '["A","B","C","D"]', "A", "Sửa 'such many' -> 'so many' vì trước danh từ có lượng từ 'many' luôn dùng 'so', không dùng 'such'."),
            ("error_spot", "grammar", "Not only the editors (A) but also the chief photographer (B) are attending (C) tonight's media ethics (D) workshop.", "", '["A","B","C","D"]', "B", "Sửa 'are' -> 'is' vì với cấu trúc 'Not only A but also B', động từ chia theo B ('the chief photographer' số ít)."),
            ("error_spot", "grammar", "Print newspapers have seen (A) falling circulation, (B) despite digital podcasts (C) continue attracting (D) young subscribers.", "", '["A","B","C","D"]', "B", "Sửa 'despite' -> 'whereas / while' vì phía sau là một mệnh đề hoàn chỉnh (S + V) diễn tả sự đối lập."),
            ("error_spot", "grammar", "It was (A) so an informative broadcast (B) that viewers tuned in (C) for all four (D) weekly episodes.", "", '["A","B","C","D"]', "A", "Sửa 'so an informative broadcast' -> 'such an informative broadcast' (such + a/an + adj + N + that)."),
            ("rewrite", "grammar", "The video was so inspiring that schools shared it across the whole country.", "", '["It was such an inspiring video that schools shared it across the whole country.","It was so an inspiring video that schools shared it across the whole country.","It was such inspiring video that schools shared it across the whole country.","The video was too inspiring for schools to share across the country."]', "It was such an inspiring video that schools shared it across the whole country.", "so + adj + that = such + a/an + adj + N + that."),
            ("rewrite", "grammar", "The influencer spoke confidently. One might think he were a trained doctor.", "", '["The influencer spoke as if he were a trained doctor.","The influencer spoke as if he is a trained doctor.","The influencer spoke so confidently as though he will be a doctor.","Even though he is a trained doctor, the influencer spoke confidently."]', "The influencer spoke as if he were a trained doctor.", "Giả định không có thật ở hiện tại dùng 'as if + S + were/V2'."),
            ("rewrite", "grammar", "There were so many biased posts online that readers struggled to find facts.", "", '["So many biased posts appeared online that readers struggled to find facts.","Such many biased posts were online that readers struggled to find facts.","Too many biased posts were online for readers to find facts easily.","Readers struggled to find facts because few biased posts appeared online."]', "So many biased posts appeared online that readers struggled to find facts.", "Giữ đúng cấu trúc 'so many + N(số nhiều) + that'."),
            ("rewrite", "grammar", "The documentary was so powerful that it changed public attitudes toward ocean waste.", "", '["So powerful was the documentary that it changed public attitudes toward ocean waste.","Such powerful was the documentary that it changed public attitudes.","So was the documentary powerful that it changed public attitudes.","So powerful the documentary was that it changed public attitudes."]', "So powerful was the documentary that it changed public attitudes toward ocean waste.", "Đảo ngữ kết quả: So + adj + be + S + that..."),
            ("rewrite", "grammar", "Print media offers deep analysis, whereas social media delivers instant updates.", "", '["While print media offers deep analysis, social media delivers instant updates.","Because print media offers deep analysis, social media delivers instant updates.","Print media offers deep analysis despite social media delivers instant updates.","Print media delivers instant updates just like social media does."]', "While print media offers deep analysis, social media delivers instant updates.", "'whereas' đồng nghĩa với 'while' khi đối chiếu hai vế tương phản."),
            ("rewrite", "grammar", "Readers shouldn't share breaking rumors before verifying credible official reports.", "", '["Breaking rumors shouldn\'t be shared before credible official reports are verified.","Credible official reports shouldn\'t be verified before sharing breaking rumors.","Readers are advised to share breaking rumors without verifying reports.","Official reports can\'t be verified unless breaking rumors are shared."]', "Breaking rumors shouldn't be shared before credible official reports are verified.", "Chuyển câu chủ động sang bị động đồng nghĩa chuẩn ngữ pháp."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["m(e)dia","(e)ditor","h(e)adline","c(e)nsor"]', "m(e)dia", "media phát âm /iː/, còn editor, headline, censor phát âm /e/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["br(oa)dcast","g(oa)l","r(oa)d","upl(oa)d"]', "br(oa)dcast", "broadcast phát âm /ɔː/, còn goal, road, upload phát âm /əʊ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["v(i)ral","b(i)ased","(i)nteractive","cr(i)me"]', "(i)nteractive", "interactive phát âm /ɪ/, còn viral, biased, crime phát âm /aɪ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["broadcast","podcast","bulletin","commercial"]', "commercial", "commercial nhấn âm 2 (/kəˈmɜːʃl/), còn broadcast, podcast, bulletin nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["credible","objective","biased","viral"]', "objective", "objective nhấn âm 2 (/əbˈdʒektɪv/), còn credible, biased, viral nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["journalism","audience","headline","subscriber"]', "subscriber", "subscriber nhấn âm 2 (/səbˈskraɪbər/), còn journalism, audience, headline nhấn âm 1."),
            ("reading_cloze", "reading", "Đoạn văn: 'Digital platforms let news go (1) _____ across continents within minutes.' Chọn đáp án cho (1):", "", '["viral","silent","printed","biased"]', "viral", "Collocation: go viral (lan truyền nhanh chóng)."),
            ("reading_cloze", "reading", "Đoạn văn: 'However, smart readers always (2) _____ dramatic claims before sharing them.' Chọn đáp án cho (2):", "", '["fact-check","exaggerate","broadcast","subscribe"]', "fact-check", "fact-check (kiểm chứng thông tin) trước khi chia sẻ."),
            ("reading_cloze", "reading", "Đoạn văn: 'The headline was (3) _____ shocking that thousands of users clicked immediately.' Chọn đáp án cho (3):", "", '["so","such","too","very"]', "so", "Cấu trúc kết quả: so + adj + that..."),
            ("reading_cloze", "reading", "Đoạn văn: 'Responsible reporters strive to remain (4) _____ and present evidence from both sides.' Chọn đáp án cho (4):", "", '["objective","biased","fake","viral"]', "objective", "objective (khách quan) hợp nghĩa với 'trình bày bằng chứng hai phía'."),
            ("reading_cloze", "reading", "Đoạn văn: 'While print (5) _____ has dropped, online audio podcasts keep attracting commuters.' Chọn đáp án cho (5):", "", '["circulation","censorship","billboard","commercial"]', "circulation", "print circulation (lượng phát hành báo in)."),
        ],
    },
})

GRADE12_DOSSIERS.update({
    "grade12-unit8": {
        "topic_overview_vi": "Unit 8 tập trung vào Bảo tồn động vật hoang dã (Wildlife Conservation): nạn săn bắt trộm, mất sinh cảnh, sách Đỏ, khu bảo tồn biển & rừng quốc gia — kết hợp Mệnh đề điều kiện (unless / provided that / as long as) & So sánh, cùng Đảo ngữ nhấn mạnh.",
        "vocab": [
            ("wildlife", "/ˈwaɪldlaɪf/", "noun", "động vật hoang dã", "Cuc Phuong National Park protects rare Vietnamese wildlife.", "🦌"),
            ("conservation", "/ˌkɒnsəˈveɪʃn/", "noun", "sự bảo tồn", "Marine conservation preserves coral reefs and sea turtle nesting beaches.", "🛡️"),
            ("endangered", "/ɪnˈdeɪndʒəd/", "adjective", "có nguy cơ tuyệt chủng", "The saola is one of the world's most endangered forest mammals.", "🚨"),
            ("extinct", "/ɪkˈstɪŋkt/", "adjective", "tuyệt chủng", "Without swift action, several rhino species could become extinct.", "🦴"),
            ("extinction", "/ɪkˈstɪŋkʃn/", "noun", "sự tuyệt chủng", "Illegal trade pushes rare tortoises toward the brink of extinction.", "⏳"),
            ("poaching", "/ˈpəʊtʃɪŋ/", "noun", "nạn săn bắt trộm", "Forest rangers patrol nightly to prevent elephant and pangolin poaching.", "🚫"),
            ("poacher", "/ˈpəʊtʃər/", "noun", "kẻ săn trộm", "Strict penalties deter poachers from setting wire traps in reserves.", "⚠️"),
            ("habitat loss", "/ˈhæbɪtæt lɒs/", "noun", "mất môi trường sống", "Deforestation and mining are the leading causes of habitat loss.", "🌲"),
            ("biodiversity", "/ˌbaɪəʊdaɪˈvɜːsəti/", "noun", "đa dạng sinh học", "Wetlands support astonishing biodiversity of migratory birds and fish.", "🌿"),
            ("ecosystem", "/ˈiːkəʊsɪstəm/", "noun", "hệ sinh thái", "Removing apex predators disrupts the balance of the entire ecosystem.", "🌐"),
            ("sanctuary", "/ˈsæŋktʃuəri/", "noun", "khu bảo tồn, nơi trú ẩn an toàn", "Con Dao islands serve as a vital sea turtle sanctuary.", "🏝️"),
            ("reserve", "/rɪˈzɜːv/", "noun", "khu bảo tồn thiên nhiên", "Visitors must stay on marked trails inside the nature reserve.", "🏞️"),
            ("captivity", "/kæpˈtɪvəti/", "noun", "tình trạng nuôi nhốt", "Rescue centers rehabilitate injured bears rescued from captivity.", "🔓"),
            ("reintroduce", "/ˌriːɪntrəˈdjuːs/", "verb", "thả trở lại tự nhiên", "Biologists carefully reintroduce healed gibbons into protected forests.", "🐒"),
            ("breed", "/briːd/", "verb", "sinh sản, nhân giống", "Protected lagoons give dugongs safe waters to breed peacefully.", "🐣"),
            ("survive", "/səˈvaɪv/", "verb", "sống sót, tồn tại", "Migratory cranes need intact wetlands to survive the winter journey.", "💪"),
            ("vulnerable", "/ˈvʌlnərəbl/", "adjective", "dễ bị tổn thương", "Coral reefs are highly vulnerable to rising ocean temperatures.", "🪸"),
            ("threaten", "/ˈθretn/", "verb", "đe dọa", "Plastic fishing nets threaten dolphins and endangered sea turtles.", "❗"),
            ("enclosure", "/ɪnˈkləʊʒər/", "noun", "khu vực rào bảo vệ", "Spacious forest enclosures help rescued tigers regain hunting instincts.", "🚧"),
            ("mammal", "/ˈmæml/", "noun", "động vật có vú", "Whales and bats are both warm-blooded mammals.", "🐋"),
            ("primate", "/ˈpraɪmeɪt/", "noun", "loài linh trưởng", "Cat Ba Island is home to the critically endangered golden-headed langur primate.", "🐵"),
            ("spawning ground", "/ˈspɔːnɪŋ ɡraʊnd/", "noun", "bãi đẻ trứng", "Mangrove roots act as crucial spawning grounds for coastal fish.", "🐟"),
            ("monitor", "/ˈmɒnɪtər/", "verb", "theo dõi, giám sát", "Camera traps help researchers monitor elusive leopards silently.", "📷"),
            ("degrade", "/dɪˈɡreɪd/", "verb", "làm suy thoái", "Chemical runoff can degrade freshwater marshes within months.", "📉"),
            ("forest clearance", "/ˈfɒrɪst ˈklɪərəns/", "noun", "nạn chặt phá rừng", "Tighter satellite monitoring curbs illegal forest clearance.", "🪓"),
            ("criteria", "/kraɪˈtɪəriə/", "noun", "các tiêu chí", "Scientists use clear population criteria to classify threatened species.", "📋"),
        ],
        "key_collocations": [
            {"en": "on the brink of extinction", "ipa": "/ɒn ðə brɪŋk əv ɪkˈstɪŋkʃn/", "vi": "trên bờ vực tuyệt chủng", "example": "Illegal ivory hunting pushed northern white rhinos onto the brink of extinction."},
            {"en": "combat illegal poaching", "ipa": "/ˈkɒmbæt ɪˈliːɡl ˈpəʊtʃɪŋ/", "vi": "đấu tranh chống nạn săn trộm trái phép", "example": "Drones and ranger teams work together to combat illegal poaching."},
            {"en": "restore natural habitats", "ipa": "/rɪˈstɔː ˈnætʃrəl ˈhæbɪtæts/", "vi": "phục hồi môi trường sống tự nhiên", "example": "Replanting coastal mangroves helps restore natural habitats for shorebirds."},
            {"en": "raise funds for conservation", "ipa": "/reɪz fʌndz fɔː ˌkɒnsəˈveɪʃn/", "vi": "gây quỹ cho công tác bảo tồn", "example": "Student art sales raised funds for sea turtle conservation in Con Dao."},
            {"en": "in captivity vs in the wild", "ipa": "/ɪn kæpˈtɪvəti/", "vi": "trong môi trường nuôi nhốt vs ngoài tự nhiên", "example": "Orphaned bear cubs trained in rescue parks can thrive again in the wild."},
            {"en": "impose harsh penalties", "ipa": "/ɪmˈpəʊz hɑːʃ ˈpenəltiz/", "vi": "áp đặt hình phạt nghiêm khắc", "example": "Courts must impose harsh penalties on wildlife traffickers."},
            {"en": "maintain ecological balance", "ipa": "/meɪnˈteɪn ˌiːkəˈlɒdʒɪkl ˈbæləns/", "vi": "duy trì cân bằng sinh thái", "example": "Every pollinator and predator helps maintain ecological balance."},
            {"en": "at risk of disappearing", "ipa": "/æt rɪsk əv ˌdɪsəˈpɪərɪŋ/", "vi": "có nguy cơ biến mất", "example": "Hundreds of amphibian species remain at risk of disappearing."},
        ],
        "word_family": [
            {"root": "extinct (adj)", "forms": "extinction (n)", "vi": "tuyệt chủng / sự tuyệt chủng"},
            {"root": "danger (n)", "forms": "endanger (v), endangered (adj), dangerous (adj)", "vi": "nguy hiểm / đe dọa / có nguy cơ tuyệt chủng"},
            {"root": "conserve (v)", "forms": "conservation (n), conservationist (n)", "vi": "bảo tồn / nhà bảo tồn"},
            {"root": "survive (v)", "forms": "survival (n), survivor (n)", "vi": "sống sót / sự sinh tồn"},
            {"root": "threat (n)", "forms": "threaten (v), threatening (adj), threatened (adj)", "vi": "mối đe dọa / đe dọa / bị đe dọa"},
            {"root": "poach (v)", "forms": "poacher (n), poaching (n)", "vi": "săn trộm / kẻ săn trộm / nạn săn trộm"},
        ],
        "communication_dialogue": [
            {"speaker": "Nga", "en": "Did you read the report about the Cat Ba langur population recovering slightly?", "vi": "Cậu đọc báo cáo về quần thể voọc Cát Bà đang phục hồi nhẹ chưa?"},
            {"speaker": "Hung", "en": "Yes! Strict forest patrols and local community education made a huge difference.", "vi": "Rồi! Tuần tra rừng nghiêm ngặt và giáo dục cộng đồng địa phương tạo khác biệt lớn."},
            {"speaker": "Nga", "en": "It shows species can survive provided that we stop poaching and protect their forests.", "vi": "Điều đó cho thấy các loài vẫn sống sót được miễn là ta ngừng săn trộm và bảo vệ rừng."},
            {"speaker": "Hung", "en": "Exactly. Habitat loss is just as dangerous as hunting—without corridors, primates can't breed.", "vi": "Chuẩn luôn. Mất sinh cảnh nguy hiểm chẳng kém săn bắt—không có hành lang rừng thì linh trưởng khó sinh sản."},
            {"speaker": "Nga", "en": "What can high school students do to help wildlife conservation?", "vi": "Học sinh cấp ba tụi mình làm gì để hỗ trợ bảo tồn động vật hoang dã nhỉ?"},
            {"speaker": "Hung", "en": "Never buy wildlife souvenirs, reduce plastic, and join campaigns to raise funds for rescue sanctuaries.", "vi": "Tuyệt đối không mua đồ lưu niệm từ động vật hoang dã, giảm nhựa và gây quỹ cho trung tâm cứu hộ."},
        ],
        "writing_guide": {
            "task_prompt_en": "Write a problem-solution essay (150-180 words) about protecting endangered species in Viet Nam.",
            "outline_vi": "1. Mở bài: Thực trạng nhiều loài quý hiếm (voọc, sao la, rùa biển) đứng trên bờ vực tuyệt chủng.\n2. Thân bài 1 (Nguyên nhân): Phá rừng gây mất sinh cảnh, nạn săn bắt buôn bán trái phép.\n3. Thân bài 2 (Giải pháp): Xử phạt nghiêm, mở rộng khu bảo tồn & nâng cao ý thức không tiêu thụ sản phẩm hoang dã.\n4. Kết bài: Khẳng định bảo vệ động vật là bảo vệ cân bằng sinh thái của chính con người.",
            "band_phrases": ["Countless wildlife species are hovering on the brink of extinction...", "The twin drivers of this crisis are habitat loss and...", "Unless governments impose harsh penalties...", "Equally important is restoring forest corridors so...", "Saving endangered creatures preserves the ecological balance..."],
            "model_paragraph_en": "Across the globe, iconic wildlife species are rapidly vanishing due to relentless habitat loss and illegal poaching. Forest clearance for farming and roads fragments animal territories, while black-market demand pushes rare pangolins, primates, and sea turtles onto the brink of extinction. Fortunately, decisive conservation measures can reverse this trend. First, authorities must impose strict prison sentences on wildlife traffickers and equip rangers with drones and camera traps to monitor remote reserves. Second, protecting coastal wetlands and replanting native forest corridors allow endangered animals to breed safely in the wild. Finally, schools and media campaigns must discourage consumers from purchasing exotic pets or traditional medicines made from wild parts. Provided that governments, scientists, and citizens act together, threatened species can still recover and thrive.",
        },
        "exam_tips_vi": "Unit 8 kiểm tra kỹ: (1) Liên từ điều kiện thay 'If': 'Unless' (= If... not, KHÔNG đi với phủ định!), 'Provided (that) / As long as / On condition that' (miễn là); (2) Mệnh đề so sánh: 'as + adj + as', 'more/less... than'; (3) Đảo ngữ điều kiện và phủ định: 'Only if / Never / Seldom / Not until' + trợ động từ + S + V.",
        "reading_title": "Guarding the Wild: How Sanctuaries and Local Communities Save Endangered Species",
        "reading_text": "Deep inside the misty limestone forests of Cuc Phuong and Cat Ba, dedicated rangers and wildlife biologists work quietly to pull rare species back from the brink of extinction. Viet Nam is recognized as one of the world's richest biodiversity hotspots, home to unique primates, forest antelopes, and nesting sea turtles. Yet decades of rapid forest clearance, wetland degradation, and illegal poaching have left hundreds of native animals critically vulnerable.\n\nTraditional protection laws alone often fail unless local communities become active partners. In Con Dao National Park, former fishermen now serve as paid sea turtle guardians, relocating fragile eggs to safe hatcheries and tagging females after nesting. Similarly, rescue sanctuaries in Ninh Binh care for injured pangolins and gibbons confiscated from smugglers, treating their wounds before carefully reintroducing healthy individuals into guarded reserves.\n\nModern technology has also transformed conservation. Silent camera traps capture rare nighttime glimpses of elusive mammals without disturbing them, while acoustic sensors alert rangers within minutes if chainsaws sound inside protected zones. Experts emphasize that species survival depends on three pillars: intact habitats, zero tolerance for illegal wildlife trade, and educated young citizens who refuse to buy endangered animal products.",
        "reading_vi": "Bài đọc giới thiệu nỗ lực bảo tồn tại Cúc Phương, Cát Bà và Côn Đảo: đào tạo ngư dân cũ thành người bảo vệ rùa biển, trung tâm cứu hộ phục hồi tê tê - vượn để tái thả tự nhiên, cùng bẫy ảnh và cảm biến âm thanh phát hiện cưa máy trái phép. Ba trụ cột sinh tồn gồm sinh cảnh nguyên vẹn, không khoan nhượng buôn bán trái phép và thế hệ trẻ nói không với sản phẩm hoang dã.",
        "reading_qa": [
            {"q": "How do local fishermen contribute to sea turtle conservation in Con Dao?", "a": "They guard beaches, move fragile eggs to safe hatcheries, and tag nesting females."},
            {"q": "What role do acoustic sensors play inside protected forests?", "a": "They alert rangers within minutes if illegal chainsaws are heard."},
            {"q": "What are the three pillars needed for endangered species to survive?", "a": "Intact habitats, zero tolerance for wildlife trade, and educated consumers refusing wild products."},
        ],
        "listening_monologue": "Nature Watch Report: Good news from Phu Quoc marine reserve! Thanks to strict bans on bottom trawling and community beach clean-ups, seagrass meadows have regrown across three hundred hectares. Marine biologists say rare dugongs will return to breed as long as coastal waters stay quiet and pollution-free.",
        "speaking_prompt": "Discuss why protecting endangered wildlife matters and suggest what young people can do to help.",
        "speaking_cues": ["Name an endangered species in Viet Nam or the world", "Main threats it faces (poaching, habitat loss)", "Why biodiversity loss affects humans too", "Concrete actions students can take"],
        "speaking_sample": "One endangered species I deeply care about is the sea turtle, which nests on islands like Con Dao. Sea turtles face severe threats from plastic bags—which look like jellyfish—coastal light pollution, and illegal egg collection. Protecting wildlife is essential because every species maintains ecological balance; for example, sea turtles keep seagrass beds healthy for young fish. Although high school students aren't forest rangers, we can still make a real difference by refusing plastic bags, never buying tortoiseshell souvenirs, and volunteering or fundraising for reputable wildlife rescue centers.",
        "grammar_lessons": [
            {
                "title_vi": "Mệnh đề Trạng ngữ chỉ Điều kiện (Unless, Provided that, As long as, In case)",
                "formula": "Unless = If... not | Provided (that) / As long as = miễn là | In case = phòng khi (KHÔNG dùng will sau các liên từ này!)",
                "rules_vi": "Mệnh đề chứa liên từ điều kiện chia thì Hiện tại đơn khi nói về tương lai (tuyệt đối không chia 'will' ngay sau unless/provided that/as long as).",
                "traps_vi": "Bẫy kinh điển: Dùng phủ định sau 'Unless' (Unless we don't protect... -> SAI; đúng là 'Unless we protect...').",
                "examples": [
                    "Rare primates will become extinct unless governments halt illegal forest clearance.",
                    "Rescued bears can survive in the wild provided that rangers protect the reserve.",
                    "Volunteers carry first-aid kits in case an injured bird needs immediate care.",
                ],
            },
            {
                "title_vi": "Động từ Khuyết thiếu Suy đoán & Khuyên bảo (Must / Might / Should have V3)",
                "formula": "must have V3 (chắc hẳn đã) | can't have V3 (chắc chắn không thể đã) | should have V3 (lẽ ra nên làm nhưng không làm)",
                "rules_vi": "Dùng để suy đoán logic về nguyên nhân suy giảm loài trong quá khứ hoặc phê bình hành động thiếu trách nhiệm với tự nhiên.",
                "traps_vi": "Phân biệt 'needn't have V3' (đã làm việc không cần thiết) với 'didn't need to V0' (không cần nên đã không làm).",
                "examples": [
                    "Poachers must have entered the valley at night when fog hid the trail.",
                    "Authorities should have banned plastic nets near coral reefs years ago.",
                    "Such sensitive orchids can't have survived in degraded, polluted soil.",
                ],
            },
            {
                "title_vi": "Đảo ngữ Nhấn mạnh trong Văn viết Bảo tồn (Inversion)",
                "formula": "Only if / Only by V-ing + Trợ ĐT + S + V | Never / Seldom / Little + Trợ ĐT + S + V | Not until... + Trợ ĐT + S + V",
                "rules_vi": "Đưa trạng từ phủ định hoặc cụm 'Only...' lên đầu câu để nhấn mạnh điều kiện bảo tồn bắt buộc.",
                "traps_vi": "Với 'Only if + mệnh đề 1 + Trợ ĐT + S + V(mệnh đề 2)' và 'Not until + mệnh đề 1 + Trợ ĐT + S + V(mệnh đề 2)', đảo ngữ ở MỆNH ĐỀ CHÍNH (mệnh đề thứ 2)!",
                "examples": [
                    "Only by stopping illegal trade can we save pangolins from extinction.",
                    "Never have marine ecosystems faced greater warming pressure than today.",
                    "Not until rangers installed camera traps did illegal logging decline.",
                ],
            },
        ],
        "custom_questions": [
            ("word_form", "vocabulary", "Protecting coastal wetlands preserves rich marine ______ (BIODIVERSE).", "", "[]", "biodiversity", "Sau tính từ 'marine' cần danh từ: biodiversity (đa dạng sinh học)."),
            ("word_form", "vocabulary", "Illegal ivory trade pushed several elephant populations to ______ (EXTINCT).", "", "[]", "extinction", "Sau giới từ 'to' cần danh từ: extinct -> extinction (sự tuyệt chủng)."),
            ("word_form", "vocabulary", "Coral reefs are extremely ______ (VULNERABILITY) to sudden ocean warming.", "", "[]", "vulnerable", "Sau trạng từ 'extremely' cần tính từ: vulnerable (dễ bị tổn thương)."),
            ("word_form", "vocabulary", "Strong community support guarantees the long-term ______ (SURVIVE) of sea turtles.", "", "[]", "survival", "Sau tính từ 'long-term' cần danh từ: survive -> survival (sự sinh tồn)."),
            ("word_form", "vocabulary", "Dedicated ______ (CONSERVE) tag migratory birds to map their winter routes.", "", "[]", "conservationists", "Chủ ngữ số nhiều chỉ người trước động từ 'tag': conservationists (nhà bảo tồn)."),
            ("word_form", "vocabulary", "Sanctuary staff carefully ______ (INTRODUCE) healthy gibbons back into guarded forests.", "", "[]", "reintroduce", "Cần động từ nghĩa 'tái thả vào tự nhiên': reintroduce."),
            ("error_spot", "grammar", "Endangered primates will soon vanish (A) unless authorities (B) don't enforce strict laws (C) against illegal (D) forest clearance.", "", '["A","B","C","D"]', "B", "Sửa 'don't enforce' -> 'enforce' vì 'unless' đã mang nghĩa phủ định (if... not)."),
            ("error_spot", "grammar", "Sea turtles can breed safely (A) provided that coastal resorts (B) will turn off bright lights (C) during nesting (D) season.", "", '["A","B","C","D"]', "B", "Sửa 'will turn off' -> 'turn off' (mệnh đề điều kiện sau 'provided that' chia Hiện tại đơn, không dùng 'will')."),
            ("error_spot", "grammar", "Only by (A) educating local consumers (B) we can permanently stop (C) the demand for (D) wild animal souvenirs.", "", '["A","B","C","D"]', "B", "Sửa 'we can' -> 'can we' vì có 'Only by + V-ing' đứng đầu câu phải đảo ngữ."),
            ("error_spot", "grammar", "Not until drones patrolled the reserve (A) every night (B) illegal poaching finally (C) dropped to near (D) zero.", "", '["A","B","C","D"]', "B", "Sửa 'illegal poaching finally dropped' -> 'did illegal poaching finally drop' (đảo ngữ ở mệnh đề chính sau 'Not until...')."),
            ("error_spot", "grammar", "The rescued bear was kept in (A) captive for five months (B) until its broken leg (C) healed completely (D) under vet care.", "", '["A","B","C","D"]', "A", "Sửa 'captive' -> 'captivity' (cụm danh từ cố định: in captivity — trong tình trạng nuôi nhốt)."),
            ("error_spot", "grammar", "Chemical runoff from nearby farms (A) are degrading fragile wetlands (B) and threatening (C) thousands of migratory (D) birds.", "", '["A","B","C","D"]', "A", "Sửa 'are degrading' -> 'is degrading' vì chủ ngữ chính 'Chemical runoff' là danh từ không đếm được số ít."),
            ("rewrite", "grammar", "If governments don't impose harsher penalties, wildlife trafficking will continue.", "", '["Unless governments impose harsher penalties, wildlife trafficking will continue.","Unless governments don\'t impose harsher penalties, wildlife trafficking will continue.","Provided that governments impose harsher penalties, wildlife trafficking will continue.","As long as governments don\'t impose penalties, trafficking will stop."]', "Unless governments impose harsher penalties, wildlife trafficking will continue.", "If... not = Unless + mệnh đề khẳng định."),
            ("rewrite", "grammar", "We can only restore coral reefs if coastal towns reduce plastic waste.", "", '["Only if coastal towns reduce plastic waste can we restore coral reefs.","Only if coastal towns reduce plastic waste we can restore coral reefs.","Only if do coastal towns reduce plastic waste we can restore coral reefs.","Unless coastal towns reduce plastic waste, we can restore coral reefs."]', "Only if coastal towns reduce plastic waste can we restore coral reefs.", "Đảo ngữ 'Only if + mệnh đề phụ + Trợ ĐT + S + V' (đảo ở mệnh đề chính)."),
            ("rewrite", "grammar", "Rescued pangolins will recover well as long as rangers guard their sanctuary.", "", '["Provided that rangers guard their sanctuary, rescued pangolins will recover well.","Unless rangers guard their sanctuary, rescued pangolins will recover well.","In case rangers guard their sanctuary, pangolins won\'t recover.","Although rangers guard their sanctuary, pangolins will recover."]', "Provided that rangers guard their sanctuary, rescued pangolins will recover well.", "'as long as' đồng nghĩa với 'provided that' (miễn là)."),
            ("rewrite", "grammar", "Illegal logging did not slow down until satellite alerts warned park rangers.", "", '["Not until satellite alerts warned park rangers did illegal logging slow down.","Not until did satellite alerts warn park rangers illegal logging slowed down.","Until satellite alerts warned rangers, illegal logging did slow down.","Only after illegal logging slowed down did satellite alerts warn rangers."]', "Not until satellite alerts warned park rangers did illegal logging slow down.", "Not until + mệnh đề QKĐ + did + S + V0."),
            ("rewrite", "grammar", "The rangers definitely tracked the poachers through the muddy riverbank.", "", '["The rangers must have tracked the poachers through the muddy riverbank.","The rangers should have tracked the poachers through the muddy riverbank.","The rangers can\'t have tracked the poachers through the muddy riverbank.","The rangers needn\'t have tracked the poachers through the riverbank."]', "The rangers must have tracked the poachers through the muddy riverbank.", "definitely + QKĐ = must have + V3 (suy đoán chắc chắn trong quá khứ)."),
            ("rewrite", "grammar", "Protecting forests is much cheaper than rebuilding vanished ecosystems later.", "", '["Rebuilding vanished ecosystems later is far more expensive than protecting forests.","Protecting forests is as expensive as rebuilding vanished ecosystems later.","Rebuilding vanished ecosystems later costs less than protecting forests.","The cheaper forests are, the more ecosystems vanish."]', "Rebuilding vanished ecosystems later is far more expensive than protecting forests.", "So sánh hơn đảo vế: cheaper than = far more expensive than."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["p(oa)cher","c(oa)st","br(oa)d","g(oa)t"]', "br(oa)d", "broad phát âm /ɔː/, còn poacher, coast, goat phát âm /əʊ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["(e)xtinct","(e)ndangered","r(e)serve","w(e)tland"]', "w(e)tland", "wetland phát âm /e/, còn extinct, endangered, reserve có âm đầu không nhấn phát âm /ɪ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["m(a)mmal","h(a)bitat","tr(a)p","end(a)ngered"]', "end(a)ngered", "endangered phát âm /eɪ/, còn mammal, habitat, trap phát âm /æ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["mammal","poacher","wildlife","extinct"]', "extinct", "extinct nhấn âm 2 (/ɪkˈstɪŋkt/), còn mammal, poacher, wildlife nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["sanctuary","habitat","primate","enclosure"]', "enclosure", "enclosure nhấn âm 2 (/ɪnˈkləʊʒər/), còn sanctuary, habitat, primate nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["monitor","threaten","survive","rescue"]', "survive", "survive nhấn âm 2 (/səˈvaɪv/), còn monitor, threaten, rescue nhấn âm 1."),
            ("reading_cloze", "reading", "Đoạn văn: 'Because of illegal hunting, several rare turtle species are now on the (1) _____ of extinction.' Chọn đáp án cho (1):", "", '["brink","center","bottom","roof"]', "brink", "Thành ngữ chuẩn: on the brink of extinction (trên bờ vực tuyệt chủng)."),
            ("reading_cloze", "reading", "Đoạn văn: 'These animals will not survive (2) _____ protected forest corridors connect their habitats.' Chọn đáp án cho (2):", "", '["unless","because","despite","if"]', "unless", "will not survive unless... (sẽ không sống sót trừ phi...)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Rescue centers treat injured monkeys before (3) _____ them into guarded national parks.' Chọn đáp án cho (3):", "", '["reintroducing","poaching","degrading","trapping"]', "reintroducing", "reintroduce into (tái thả trở lại tự nhiên)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Motion-triggered camera traps help biologists silently (4) _____ elusive leopards.' Chọn đáp án cho (4):", "", '["monitor","destroy","hunt","ignore"]', "monitor", "monitor (theo dõi, giám sát) loài báo hiếm."),
            ("reading_cloze", "reading", "Đoạn văn: 'Every species plays an irreplaceable role in maintaining (5) _____ balance.' Chọn đáp án cho (5):", "", '["ecological","artificial","urban","commercial"]', "ecological", "Collocation: ecological balance (cân bằng sinh thái)."),
        ],
    },
    "grade12-unit9": {
        "topic_overview_vi": "Unit 9 định hướng Con đường sự nghiệp (Career Paths): chọn đại học vs học nghề, kỹ năng chuyển đổi, thị trường lao động xanh & số — kết hợp Cụm động từ 3 thành phần (look forward to, keep up with, put up with) và Mệnh đề quan hệ có giới từ.",
        "vocab": [
            ("career path", "/kəˈrɪə pɑːθ/", "noun", "con đường sự nghiệp", "Students explore diverse career paths before choosing university majors.", "🧭"),
            ("vocational", "/vəʊˈkeɪʃənl/", "adjective", "thuộc về đào tạo nghề", "Vocational colleges train skilled technicians for renewable energy firms.", "🛠️"),
            ("orientation", "/ˌɔːriənˈteɪʃn/", "noun", "sự định hướng", "Career orientation workshops introduce teens to emerging professions.", "🗺️"),
            ("mentorship", "/ˈmentɔːʃɪp/", "noun", "sự cố vấn, dìu dắt", "Early mentorship from industry veterans speeds up career growth.", "🤝"),
            ("portfolio", "/pɔːtˈfəʊliəʊ/", "noun", "hồ sơ năng lực (tác phẩm/dự án)", "Graphic designers showcase their finest projects inside an online portfolio.", "📁"),
            ("adaptability", "/əˌdæptəˈbɪləti/", "noun", "khả năng thích nghi", "Rapid tech shifts make adaptability one of the top workplace traits.", "🦎"),
            ("soft skills", "/sɒft skɪlz/", "noun", "kỹ năng mềm", "Communication and empathy are soft skills every manager values.", "💬"),
            ("passion", "/ˈpæʃn/", "noun", "niềm đam mê", "Combining personal passion with market demand builds lasting success.", "🔥"),
            ("prospect", "/ˈprɒspekt/", "noun", "triển vọng (nghề nghiệp)", "Data analysts enjoy bright career prospects across finance and healthcare.", "🔭"),
            ("pursue", "/pəˈsjuː/", "verb", "theo đuổi", "After interning at a clinic, she decided to pursue nursing.", "🏃"),
            ("specialise", "/ˈspeʃəlaɪz/", "verb", "chuyên sâu về", "Many IT graduates choose to specialise in cybersecurity.", "🎯"),
            ("networking", "/ˈnetwɜːkɪŋ/", "noun", "xây dựng mạng lưới quan hệ nghề nghiệp", "Attending tech meetups opens doors through genuine networking.", "🕸️"),
            ("credential", "/krəˈdenʃl/", "noun", "chứng chỉ, bằng chứng nhận năng lực", "Verified digital credentials demonstrate practical coding mastery.", "📜"),
            ("entrepreneur", "/ˌɒntrəprəˈnɜːr/", "noun", "doanh nhân khởi nghiệp", "Young entrepreneurs launch eco-friendly brands using social commerce.", "🚀"),
            ("freelancer", "/ˈfriːlɑːnsər/", "noun", "người làm việc tự do", "As a freelance illustrator, he sets his own schedule and rates.", "🎨"),
            ("counselor", "/ˈkaʊnsələr/", "noun", "chuyên viên tư vấn", "The school career counselor helped Mei compare engineering programs.", "🧑‍🏫"),
            ("character", "/ˈkærəktər/", "noun", "phẩm chất, tính cách", "Honesty and resilience reveal strong character during tough projects.", "💎"),
            ("automated", "/ˈɔːtəmeɪtɪd/", "adjective", "được tự động hóa", "Workers learn to supervise automated systems instead of fearing them.", "🤖"),
            ("obsolete", "/ˌɒbsəˈliːt/", "adjective", "lỗi thời, không còn dùng nữa", "Continuous learning prevents professional skills from becoming obsolete.", "🕰️"),
            ("in-demand", "/ˌɪn dɪˈmɑːnd/", "adjective", "đang được săn đón, có nhu cầu cao", "Green energy technicians are in-demand professionals worldwide.", "📈"),
            ("proactive", "/prəʊˈæktɪv/", "adjective", "chủ động", "Proactive interns ask thoughtful questions and seek feedback early.", "⚡"),
            ("decision-making", "/dɪˈsɪʒn meɪkɪŋ/", "noun", "kỹ năng ra quyết định", "Student clubs train leadership and fair decision-making.", "⚖️"),
            ("transition", "/trænˈzɪʃn/", "noun", "sự chuyển đổi", "Internships smooth the transition from classroom to workplace.", "🔄"),
            ("fulfilling", "/fʊlˈfɪlɪŋ/", "adjective", "mang lại cảm giác trọn vẹn, ý nghĩa", "Mentoring younger kids makes community teaching deeply fulfilling.", "🌈"),
            ("shortlist", "/ˈʃɔːtlɪst/", "verb", "đưa vào danh sách rút gọn", "Recruiters shortlisted five applicants after reviewing their portfolios.", "📝"),
            ("keep up with", "/kiːp ʌp wɪð/", "verb", "theo kịp, bắt kịp", "Doctors attend seminars to keep up with medical breakthroughs.", "🏃‍♀️"),
        ],
        "key_collocations": [
            {"en": "pursue a fulfilling career", "ipa": "/pəˈsjuː ə fʊlˈfɪlɪŋ kəˈrɪər/", "vi": "theo đuổi sự nghiệp ý nghĩa", "example": "She left banking to pursue a fulfilling career in marine biology."},
            {"en": "keep up with industry trends", "ipa": "/kiːp ʌp wɪð ˈɪndəstri trendz/", "vi": "theo kịp xu hướng ngành", "example": "Software engineers read tech journals to keep up with industry trends."},
            {"en": "look forward to an opportunity", "ipa": "/lʊk ˈfɔːwəd tuː æn ˌɒpəˈtjuːnəti/", "vi": "mong đợi một cơ hội", "example": "Graduates look forward to gaining mentorship during their first job."},
            {"en": "take one's strengths into account", "ipa": "/teɪk wʌnz streŋθs ˈɪntuː əˈkaʊnt/", "vi": "cân nhắc điểm mạnh của bản thân", "example": "Take both personal strengths and job prospects into account when choosing a major."},
            {"en": "stand out from the crowd", "ipa": "/stænd aʊt frəm ðə kraʊd/", "vi": "nổi bật giữa đám đông ứng viên", "example": "A practical project portfolio helps graduates stand out from the crowd."},
            {"en": "smooth the transition to adulthood", "ipa": "/smuːð ðə trænˈzɪʃn/", "vi": "giúp bước chuyển tiếp suôn sẻ", "example": "Part-time volunteering smooths the transition from school to work."},
            {"en": "be suited to a profession", "ipa": "/bi ˈsuːtɪd tuː ə prəˈfeʃn/", "vi": "phù hợp với một nghề", "example": "Patient listeners are naturally suited to counseling professions."},
            {"en": "live up to expectations", "ipa": "/lɪv ʌp tuː ˌekspekˈteɪʃnz/", "vi": "đáp ứng kỳ vọng", "example": "He worked diligently to live up to his mentor's expectations."},
        ],
        "word_family": [
            {"root": "adapt (v)", "forms": "adaptable (adj), adaptability (n), adaptation (n)", "vi": "thích nghi / có thể thích nghi / khả năng thích nghi"},
            {"root": "special (adj)", "forms": "specialise (v), specialist (n), specialisation (n)", "vi": "chuyên biệt / chuyên sâu / chuyên gia"},
            {"root": "counsel (v)", "forms": "counselor (n), counseling (n)", "vi": "tư vấn / chuyên viên tư vấn"},
            {"root": "profession (n)", "forms": "professional (adj/n), professionally (adv)", "vi": "nghề nghiệp / chuyên nghiệp"},
            {"root": "decide (v)", "forms": "decision (n), decisive (adj), decision-making (n)", "vi": "quyết định / sự quyết định / quyết đoán"},
            {"root": "fulfil (v)", "forms": "fulfilling (adj), fulfilment (n)", "vi": "hoàn thành / mang lại ý nghĩa"},
        ],
        "communication_dialogue": [
            {"speaker": "Vy", "en": "Grade 12 is flying by! Have you mapped out your career path after the graduation exam?", "vi": "Lớp 12 trôi nhanh quá! Cậu đã vạch ra con đường sự nghiệp sau kỳ thi tốt nghiệp chưa?"},
            {"speaker": "Dat", "en": "I used to feel unsure, yet talking to our school counselor helped me narrow it down to renewable energy engineering.", "vi": "Trước tớ cũng mông lung, nhưng nói chuyện với cô tư vấn giúp tớ chốt ngành kỹ thuật năng lượng tái tạo."},
            {"speaker": "Vy", "en": "Awesome field! Green jobs are definitely in demand right now.", "vi": "Ngành tuyệt vời đó! Việc làm xanh đang rất khát nhân lực lúc này."},
            {"speaker": "Dat", "en": "True, and I'm also joining a vocational robotics workshop to build a real project portfolio.", "vi": "Đúng rồi, tớ còn tham gia lớp nghề rô-bốt để xây dựng hồ sơ dự án thực tế nữa."},
            {"speaker": "Vy", "en": "Smart move. Regardless of the major, adaptability and communication skills help us keep up with fast changes.", "vi": "Bước đi khôn ngoan đấy. Dù ngành nào thì khả năng thích nghi và giao tiếp giúp mình bắt kịp thay đổi nhanh."},
            {"speaker": "Dat", "en": "Totally! I really look forward to interviewing a solar engineer next week for our career club.", "vi": "Chuẩn luôn! Tớ rất mong chờ buổi phỏng vấn kỹ sư điện mặt trời tuần tới cho câu lạc bộ nghề nghiệp."},
        ],
        "writing_guide": {
            "task_prompt_en": "Write an essay (150-180 words) discussing key factors high school students should consider when choosing a career path.",
            "outline_vi": "1. Mở bài: Tầm quan trọng của việc chọn đúng hướng đi sau lớp 12.\n2. Thân bài 1: Yếu tố bên trong — đam mê, sở trường và giá trị cá nhân.\n3. Thân bài 2: Yếu tố thị trường — triển vọng dài hạn, tính tự động hóa & cơ hội học tập liên tục.\n4. Kết bài: Kết hợp trái tim (đam mê) và lý trí (nhu cầu xã hội).",
            "band_phrases": ["Choosing a career path is one of the defining decisions...", "First and foremost, students must assess their...", "Equally crucial is evaluating long-term job prospects...", "Rather than blindly chasing trendy salaries...", "A fulfilling career lies at the intersection of..."],
            "model_paragraph_en": "Selecting a career path after high school is a pivotal decision that shapes both personal fulfillment and financial stability. First and foremost, students should honestly evaluate their natural strengths, interests, and character rather than copying peers blindly. Someone who enjoys solving puzzles and helping others will likely thrive in healthcare or education, whereas visual thinkers may excel in design. Equally important is researching long-term industry prospects in an automated economy. Because certain routine roles risk becoming obsolete, wise graduates choose fields where human creativity, empathy, and adaptability remain irreplaceable—such as green technology, nursing, or digital engineering. Finally, seeking mentorship from professionals and completing short internships allow teenagers to test real working environments early. Ultimately, the wisest career choice balances genuine passion with practical market demand.",
        },
        "exam_tips_vi": "Unit 9 hay bẫy hai điểm: (1) Cụm động từ 3 từ (Three-word phrasal verbs): 'look forward TO + V-ing', 'keep UP WITH', 'put UP WITH' (chịu đựng), 'run OUT OF' (hết), 'cut DOWN ON', 'get ON WITH' (hòa thuận), 'come UP WITH' (nảy ra ý tưởng), 'look UP TO' (kính trọng); (2) Mệnh đề quan hệ có giới từ: 'the mentor WITH WHOM I worked' (KHÔNG dùng 'with who' hay 'with that'!).",
        "reading_title": "Charting Your Career Path: Beyond Traditional Degrees in a Rapidly Shifting Economy",
        "reading_text": "For generations, career advice sounded simple: earn good grades, enter a famous university, and climb one company ladder until retirement. Today, however, technology and global markets reshape professions every few years, turning rigid one-step plans obsolete. Modern graduates are far more likely to navigate dynamic career paths combining university study, vocational training, and continuous skill upgrades.\n\nCareer counselors advise teenagers to think in terms of transferable capabilities rather than single job titles. Strong communication, digital literacy, teamwork, and critical decision-making travel easily across industries. A student trained in biology and data analysis, for instance, can transition smoothly between environmental research, public health, and agricultural startups.\n\nPractical exposure matters just as much as exam scores. Shadowing a mechanic, interviewing a nurse, or building a small coding portfolio reveals what daily work genuinely feels like—often preventing costly mismatches later. Vocational colleges are also gaining fresh respect as industries desperately seek skilled solar installers, CNC technicians, and medical equipment specialists. Above all, young people who stay proactive, seek honest mentorship, and embrace adaptability will discover fulfilling opportunities even in careers that did not exist a decade ago.",
        "reading_vi": "Bài đọc phân tích sự thay đổi từ mô hình nghề nghiệp truyền thống sang con đường sự nghiệp linh hoạt kết hợp đại học, đào tạo nghề và nâng cấp kỹ năng liên tục. Chuyên gia hướng nghiệp khuyên học sinh trau dồi năng lực chuyển đổi (giao tiếp, phân tích, tư duy), trải nghiệm thực tế sớm (làm portfolio, kiến tập) và giữ thái độ chủ động thích nghi.",
        "reading_qa": [
            {"q": "Why are rigid, one-company career plans becoming obsolete today?", "a": "Because technology and global markets reshape professions every few years."},
            {"q": "What does practical exposure such as shadowing or building a portfolio prevent?", "a": "It reveals real daily work and prevents costly career mismatches later."},
            {"q": "Which traits help young people succeed in brand-new future careers?", "a": "Proactivity, seeking honest mentorship, and strong adaptability."},
        ],
        "listening_monologue": "High School Career Fair Welcome: Don't worry if you haven't picked one final job title yet! Employers we spoke to today all emphasized the same message: keep up with digital tools, build a small portfolio of projects you are proud of, and never look down on hands-on vocational skills that keep real communities running.",
        "speaking_prompt": "Talk about a career path you are considering after high school and how you are preparing for it.",
        "speaking_cues": ["What profession or field interests you", "What strengths or passions match this path", "What qualifications or soft skills you need", "Concrete steps you are taking right now"],
        "speaking_sample": "A career path I am seriously considering is becoming a data analyst in healthcare or green energy. Since I enjoy mathematics and visual storytelling, turning raw statistics into clear solutions feels genuinely exciting. Naturally, this field demands strong adaptability and coding credentials alongside soft skills like explaining complex findings clearly to non-technical teammates. To prepare, I am taking free online spreadsheet and Python courses, seeking mentorship from university seniors, and keeping up with industry articles. I look forward to building a solid project portfolio before applying to university.",
        "grammar_lessons": [
            {
                "title_vi": "Cụm động từ Ba thành phần (Three-Word Phrasal Verbs)",
                "formula": "look forward TO + V-ing | keep up WITH | come up WITH | put up WITH | cut down ON | get along/on WITH | run out OF | look up TO | look down ON",
                "rules_vi": "Các cụm động từ 3 thành phần KHÔNG thể tách rời tân ngữ; tân ngữ luôn đứng sau giới từ cuối cùng.",
                "traps_vi": "Bẫy số 1: 'look forward to V-ing' (không phải V0)! Bẫy số 2: phân biệt 'look up to' (kính trọng) với 'look down on' (coi thường).",
                "examples": [
                    "Senior students look forward to attending the national career orientation fair.",
                    "Lifelong learners read weekly journals to keep up with rapid tech shifts.",
                    "Our student team came up with a brilliant portfolio app for vocational schools.",
                ],
            },
            {
                "title_vi": "Mệnh đề Quan hệ với Giới từ (Preposition + Whom / Which)",
                "formula": "N(người) + giới từ + WHOM + S + V | N(vật) + giới từ + WHICH + S + V",
                "rules_vi": "Trong văn phong trang trọng, giới từ có thể đứng ngay trước 'whom' hoặc 'which'.",
                "traps_vi": "TUYỆT ĐỐI KHÔNG đặt giới từ trước 'who' hoặc 'that' (sai: 'the mentor with who...', 'the college in that...').",
                "examples": [
                    "The senior engineer with whom I interned taught me practical troubleshooting.",
                    "Cybersecurity is a fast-growing field in which adaptable graduates thrive.",
                    "The vocational program for which he applied offers guaranteed apprenticeships.",
                ],
            },
            {
                "title_vi": "Danh động từ vs Động từ nguyên mẫu có To (Gerunds vs Infinitives)",
                "formula": "V + V-ing (consider, avoid, suggest, enjoy, mind, practice) | V + to V0 (decide, plan, hope, afford, manage, refuse)",
                "rules_vi": "Phân biệt các động từ đổi nghĩa: 'remember/forget/regret + to V0' (chưa làm) vs '+ V-ing' (đã làm trong quá khứ); 'try to V0' (cố gắng) vs 'try V-ing' (thử nghiệm).",
                "traps_vi": "'stop + V-ing' (dừng hẳn việc đang làm) khác hẳn 'stop + to V0' (dừng lại để làm việc khác).",
                "examples": [
                    "She considered pursuing graphic design before choosing architecture.",
                    "Remember to attach your project portfolio before sending the application.",
                    "Try shadowing a pharmacist for a day to see if the routine suits you.",
                ],
            },
        ],
        "custom_questions": [
            ("word_form", "vocabulary", "In a fast-changing economy, ______ (ADAPT) is often valued more than memorized facts.", "", "[]", "adaptability", "Làm chủ ngữ trước 'is' cần danh từ: adapt -> adaptability (khả năng thích nghi)."),
            ("word_form", "vocabulary", "Many high schoolers attend career ______ (ORIENT) seminars before filling out university forms.", "", "[]", "orientation", "Cụm danh từ chuẩn: career orientation (định hướng nghề nghiệp)."),
            ("word_form", "vocabulary", "Graduates who ______ (SPECIAL) in green engineering enjoy strong hiring demand.", "", "[]", "specialise", "Sau đại từ quan hệ 'who' với chủ ngữ số nhiều cần động từ: specialise (hoặc specialize)."),
            ("word_form", "vocabulary", "Helping rural clinics gain clean energy makes his job deeply ______ (FULFIL).", "", "[]", "fulfilling", "Sau trạng từ 'deeply' miêu tả tính chất công việc dùng tính từ chủ động: fulfilling (đầy ý nghĩa)."),
            ("word_form", "vocabulary", "Regular ______ (MENTOR) from experienced engineers boosts interns' confidence.", "", "[]", "mentorship", "Sau tính từ 'Regular' cần danh từ: mentor -> mentorship (sự cố vấn)."),
            ("word_form", "vocabulary", "Without continuous training, narrow technical skills can quickly become ______ (OBSOLESCENCE).", "", "[]", "obsolete", "Sau liên động từ 'become' cần tính từ: obsolete (lỗi thời)."),
            ("error_spot", "grammar", "All the final-year interns are (A) looking forward to (B) receive official job offers (C) from the software company (D) next Monday.", "", '["A","B","C","D"]', "B", "Sửa 'receive' -> 'receiving' vì cụm 'look forward to' luôn đi với V-ing."),
            ("error_spot", "grammar", "The experienced career counselor (A) with who I spoke (B) yesterday recommended building (C) a clear project (D) portfolio.", "", '["A","B","C","D"]', "A", "Sửa 'with who' -> 'with whom' vì sau giới từ bắt buộc dùng 'whom' cho người."),
            ("error_spot", "grammar", "Technology evolves so fast (A) that professionals must (B) keep up (C) for new digital tools (D) every year.", "", '["A","B","C","D"]', "C", "Sửa 'for' -> 'with' vì cụm động từ đúng là 'keep up with' (theo kịp)."),
            ("error_spot", "grammar", "That is the (A) vocational institute (B) in that my cousin trained (C) to become an aircraft (D) technician.", "", '["A","B","C","D"]', "B", "Sửa 'in that' -> 'in which' (hoặc 'where') vì không đặt giới từ trước 'that'."),
            ("error_spot", "grammar", "You should consider (A) to shadow a local architect (B) before spending five years (C) studying design at (D) university.", "", '["A","B","C","D"]', "A", "Sửa 'to shadow' -> 'shadowing' vì động từ 'consider' đi với V-ing."),
            ("error_spot", "grammar", "Good leaders never look (A) down (B) to entry-level apprentices; instead, they offer (C) patient guidance and (D) respect.", "", '["A","B","C","D"]', "B", "Sửa 'to' -> 'on' vì cụm đúng là 'look down on someone' (coi thường ai)."),
            ("rewrite", "grammar", "The mentor guided my first engineering project. I still keep in touch with him.", "", '["The mentor with whom I still keep in touch guided my first engineering project.","The mentor with who I still keep in touch guided my first engineering project.","The mentor whom I still keep in touch guided my first engineering project.","The mentor with that I keep in touch guided my first project."]', "The mentor with whom I still keep in touch guided my first engineering project.", "Đưa giới từ 'with' lên trước đại từ quan hệ 'whom'."),
            ("rewrite", "grammar", "Graduates must upgrade their skills regularly to stay up to date with AI tools.", "", '["Graduates must upgrade their skills regularly to keep up with AI tools.","Graduates must upgrade their skills regularly to put up with AI tools.","Graduates must upgrade their skills regularly to run out of AI tools.","Graduates must upgrade their skills regularly to look down on AI tools."]', "Graduates must upgrade their skills regularly to keep up with AI tools.", "stay up to date with = keep up with (theo kịp)."),
            ("rewrite", "grammar", "Students are excited about attending next week's vocational college fair.", "", '["Students are looking forward to attending next week\'s vocational college fair.","Students are looking forward to attend next week\'s vocational college fair.","Students are putting up with attending next week\'s vocational fair.","Students are cutting down on attending next week\'s vocational fair."]', "Students are looking forward to attending next week's vocational college fair.", "be excited about V-ing = look forward to V-ing."),
            ("rewrite", "grammar", "The team thought of a practical app that helps teens compare university majors.", "", '["The team came up with a practical app that helps teens compare university majors.","The team got on with a practical app that helps teens compare university majors.","The team ran out of a practical app that helps teens compare majors.","The team looked up to a practical app that helps teens compare majors."]', "The team came up with a practical app that helps teens compare university majors.", "think of (an idea/solution) = come up with."),
            ("rewrite", "grammar", "Why don't you ask a software developer about daily coding work?", "", '["I suggest asking a software developer about daily coding work.","I suggest you to ask a software developer about daily coding work.","I suggest not asking a software developer about daily coding work.","You had better avoid asking a software developer about daily coding work."]', "I suggest asking a software developer about daily coding work.", "Why don't you V0 = suggest + V-ing (không dùng suggest sb to V)."),
            ("rewrite", "grammar", "I regret not building a practical project portfolio during high school.", "", '["If only I had built a practical project portfolio during high school.","If only I built a practical project portfolio during high school.","I regret to build a practical project portfolio during high school.","I wish I didn\'t build a practical project portfolio during high school."]', "If only I had built a practical project portfolio during high school.", "regret + not + V-ing (tiếc đã không làm trong quá khứ) = If only + S + had + V3."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["c(a)reer","p(a)ssion","ch(a)racter","ad(a)pt"]', "c(a)reer", "career âm đầu không nhấn đọc /ə/, còn passion, character, adapt (âm 2) đều đọc /æ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["p(o)rtfolio","sh(o)rtlist","f(o)rmal","pr(o)spect"]', "pr(o)spect", "prospect phát âm /ɒ/, còn portfolio, shortlist, formal phát âm /ɔː/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["(ch)aracter","(ch)allenge","(ch)oice","(ch)eck"]', "(ch)aracter", "character phát âm /k/, còn challenge, choice, check phát âm /tʃ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["passion","prospect","counsel","pursue"]', "pursue", "pursue nhấn âm 2 (/pəˈsjuː/), còn passion, prospect, counsel nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["portfolio","mentorship","counselor","character"]', "portfolio", "portfolio nhấn âm 2 (/pɔːtˈfəʊliəʊ/), còn mentorship, counselor, character nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["vocational","proactive","obsolete","credential"]', "obsolete", "obsolete nhấn âm 3 hoặc 1 (/ˌɒbsəˈliːt/ hoặc /ˈɒbsəliːt/), không nhấn âm 2 như vocational, proactive, credential!"),
            ("reading_cloze", "reading", "Đoạn văn: 'Choosing the right (1) _____ path requires understanding both your strengths and job demand.' Chọn đáp án cho (1):", "", '["career","traffic","weather","leisure"]', "career", "Collocation: career path (con đường sự nghiệp)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Graduates take workshops to keep (2) _____ with rapidly evolving digital tools.' Chọn đáp án cho (2):", "", '["up","down","off","away"]', "up", "keep up with (theo kịp)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Skilled (3) _____ training prepares young technicians directly for solar and robotics jobs.' Chọn đáp án cho (3):", "", '["vocational","obsolete","passive","biased"]', "vocational", "vocational training (đào tạo nghề)."),
            ("reading_cloze", "reading", "Đoạn văn: 'The senior designer with (4) _____ I worked shared priceless portfolio feedback.' Chọn đáp án cho (4):", "", '["whom","who","that","whose"]', "whom", "Sau giới từ 'with' chỉ người bắt buộc dùng 'whom'."),
            ("reading_cloze", "reading", "Đoạn văn: 'Strong (5) _____ helps workers stay calm when new technologies transform their industry.' Chọn đáp án cho (5):", "", '["adaptability","pollution","poverty","exhaustion"]', "adaptability", "adaptability (khả năng thích nghi) là từ khóa chủ đề nghề nghiệp."),
        ],
    },
    "grade12-unit10": {
        "topic_overview_vi": "Unit 10 khép lại chương trình lớp 12 với chủ đề Học tập suốt đời (Lifelong Learning): tự học chủ động, nâng cấp/tái đào tạo kỹ năng, duy trì sự tò mò trí tuệ ở mọi lứa tuổi — gắn với Câu tường thuật (Orders, Requests, Advice, Offers) và Đảo ngữ Điều kiện.",
        "vocab": [
            ("lifelong learning", "/ˌlaɪflɒŋ ˈlɜːnɪŋ/", "noun", "việc học tập suốt đời", "Lifelong learning keeps the mind sharp long after formal schooling ends.", "📚"),
            ("self-directed", "/ˌself dəˈrektɪd/", "adjective", "tự định hướng, tự học chủ động", "Successful remote learners practice self-directed study habits daily.", "🧭"),
            ("curiosity", "/ˌkjʊəriˈɒsəti/", "noun", "sự tò mò, ham học hỏi", "Intellectual curiosity pushes scientists to ask deeper questions.", "🔍"),
            ("upskill", "/ˈʌpskɪl/", "verb", "nâng cao kỹ năng hiện có", "Teachers regularly upskill to integrate interactive labs into lessons.", "⬆️"),
            ("reskill", "/ˌriːˈskɪl/", "verb", "học kỹ năng mới để chuyển đổi", "Mid-career workers reskill in data literacy to stay competitive.", "🔄"),
            ("cognitive", "/ˈkɒɡnətɪv/", "adjective", "thuộc về nhận thức, trí tuệ", "Learning a second language boosts cognitive flexibility at any age.", "🧠"),
            ("discipline", "/ˈdɪsəplɪn/", "noun", "tính kỷ luật", "Daily online study requires steady self-discipline without teachers watching.", "⏱️"),
            ("acquire", "/əˈkwaɪər/", "verb", "tiếp thu, lĩnh hội (kiến thức/kỹ năng)", "She acquired fluent Japanese through evening reading clubs.", "🎓"),
            ("broaden", "/ˈbrɔːdn/", "verb", "mở rộng (tầm hiểu biết)", "Reading history and philosophy helps broaden our worldview.", "🌍"),
            ("horizon", "/həˈraɪzn/", "noun", "chân trời (kiến thức, nhận thức)", "International podcasts broaden learners' cultural horizons.", "🌅"),
            ("well-rounded", "/ˌwel ˈraʊndɪd/", "adjective", "toàn diện", "Combining science with arts creates well-rounded citizens.", "⭕"),
            ("night school", "/naɪt skuːl/", "noun", "lớp học buổi tối (cho người đi làm)", "My uncle attended night school to master accounting software.", "🌙"),
            ("distance learning", "/ˈdɪstəns ˈlɜːnɪŋ/", "noun", "học tập từ xa", "Distance learning enables rural residents to earn accredited degrees.", "💻"),
            ("seminar", "/ˈsemɪnɑːr/", "noun", "hội thảo chuyên đề", "Weekend seminars allow professionals to exchange fresh research.", "🎤"),
            ("workshop", "/ˈwɜːkʃɒp/", "noun", "buổi thực hành chuyên môn", "Hands-on coding workshops help beginners build confidence fast.", "🛠️"),
            ("obstacle", "/ˈɒbstəkl/", "noun", "trở ngại, rào cản", "Lack of quiet study time can be an obstacle for working parents.", "🧱"),
            ("hardship", "/ˈhɑːdʃɪp/", "noun", "sự gian khổ, khó khăn", "Even through financial hardship, he never stopped borrowing library books.", "💪"),
            ("govern", "/ˈɡʌvn/", "verb", "chi phối, điều khiển", "Habits of reflection govern how deeply we retain new ideas.", "⚖️"),
            ("relevant", "/ˈreləvənt/", "adjective", "phù hợp, hữu ích với hiện tại", "Continuous reading keeps professional knowledge relevant and fresh.", "✅"),
            ("refresh", "/rɪˈfreʃ/", "verb", "ôn lại, làm mới (kiến thức)", "Spaced repetition cards refresh memory right before forgetting occurs.", "♻️"),
            ("boost", "/buːst/", "verb", "thúc đẩy, tăng cường", "Solving crossword puzzles and reading daily boost long-term memory.", "🚀"),
            ("retain", "/rɪˈteɪn/", "verb", "ghi nhớ, lưu giữ", "Teaching a concept to a friend helps you retain ninety percent of it.", "🧩"),
            ("imprison", "/ɪmˈprɪzn/", "verb", "giam giữ (nghĩa đen/bóng trong bài đọc)", "Ignorance can imprison minds, whereas reading sets curiosity free.", "🔓"),
            ("martial arts", "/ˌmɑːʃl ˈɑːts/", "noun", "võ thuật", "Learning martial arts at sixty improved her balance and focus.", "🥋"),
            ("adult education", "/ˈædʌlt ˌedʒuˈkeɪʃn/", "noun", "giáo dục người lớn", "Community centers offer free adult education in digital banking.", "🏫"),
            ("never too late", "/ˈnevə tuː leɪt/", "phrase", "không bao giờ là quá muộn", "My grandmother proved it is never too late to learn photography.", "🌟"),
        ],
        "key_collocations": [
            {"en": "broaden one's horizons", "ipa": "/ˈbrɔːdn wʌnz həˈraɪznz/", "vi": "mở rộng tầm hiểu biết", "example": "Reading diverse books and traveling broaden our horizons immensely."},
            {"en": "acquire new skills", "ipa": "/əˈkwaɪə njuː skɪlz/", "vi": "lĩnh hội kỹ năng mới", "example": "Online courses let employees acquire new skills at their own pace."},
            {"en": "keep one's mind sharp", "ipa": "/kiːp wʌnz maɪnd ʃɑːp/", "vi": "giữ đầu óc minh mẫn nhạy bén", "example": "Practicing piano and reading keeps older adults' minds sharp."},
            {"en": "brush up on a language", "ipa": "/brʌʃ ʌp ɒn ə ˈlæŋɡwɪdʒ/", "vi": "ôn luyện, trau dồi lại ngoại ngữ", "example": "She joined a speaking club to brush up on her English before traveling."},
            {"en": "stay relevant in the job market", "ipa": "/steɪ ˈreləvənt/", "vi": "duy trì giá trị cạnh tranh trong công việc", "example": "Engineers reskill continuously to stay relevant in a fast market."},
            {"en": "overcome learning obstacles", "ipa": "/ˌəʊvəˈkʌm ˈlɜːnɪŋ ˈɒbstəklz/", "vi": "vượt qua rào cản học tập", "example": "Clear daily goals help busy adults overcome learning obstacles."},
            {"en": "take advantage of open courses", "ipa": "/teɪk ədˈvɑːntɪdʒ əv/", "vi": "tận dụng các khóa học mở", "example": "Millions take advantage of free university lectures online."},
            {"en": "become a well-rounded person", "ipa": "/bɪˈkʌm ə ˌwel ˈraʊndɪd ˈpɜːsn/", "vi": "trở thành con người phát triển toàn diện", "example": "Lifelong curiosity helps learners become well-rounded citizens."},
        ],
        "word_family": [
            {"root": "curious (adj)", "forms": "curiosity (n), curiously (adv)", "vi": "tò mò / sự tò mò"},
            {"root": "broad (adj)", "forms": "broaden (v), broadly (adv), breadth (n)", "vi": "rộng / mở rộng / bề rộng"},
            {"root": "acquire (v)", "forms": "acquisition (n), acquired (adj)", "vi": "tiếp thu / sự tiếp thu"},
            {"root": "relevant (adj)", "forms": "relevance (n), irrelevant (adj)", "vi": "liên quan / sự phù hợp / không liên quan"},
            {"root": "discipline (n)", "forms": "disciplined (adj), self-discipline (n)", "vi": "kỷ luật / có tính kỷ luật / tự kỷ luật"},
            {"root": "retaining (v)", "forms": "retain (v), retention (n)", "vi": "ghi nhớ / khả năng lưu giữ trí nhớ"},
        ],
        "communication_dialogue": [
            {"speaker": "Phuc", "en": "Guess what? My 68-year-old grandpa just enrolled in an evening smartphone & photography workshop!", "vi": "Đoán xem! Ông nội 68 tuổi của tớ vừa đăng ký lớp học chụp ảnh và dùng smartphone buổi tối đấy!"},
            {"speaker": "Han", "en": "No way—that's inspiring! What motivated him to start?", "vi": "Thật á—truyền cảm hứng quá! Điều gì thúc đẩy ông bắt đầu vậy?"},
            {"speaker": "Phuc", "en": "He told me that learning new things keeps his mind sharp and helps him stay connected with grandkids.", "vi": "Ông bảo tớ học điều mới giúp đầu óc minh mẫn và kết nối gần hơn với con cháu."},
            {"speaker": "Han", "en": "My teacher also advised us to treat high school graduation as a starting line, not the finish line.", "vi": "Cô giáo tớ cũng khuyên tụi mình coi tốt nghiệp cấp ba là vạch xuất phát chứ không phải đích đến."},
            {"speaker": "Phuc", "en": "Absolutely! Whether we upskill for work or read out of pure curiosity, lifelong learning keeps life exciting.", "vi": "Quá chuẩn! Dù học nâng cao kỹ năng làm việc hay đọc vì tò mò, học suốt đời luôn khiến cuộc sống thú vị."},
            {"speaker": "Han", "en": "Let's promise never to lose our curiosity even decades from now!", "vi": "Hứa nhé—dù mấy chục năm nữa cũng không bao giờ đánh mất sự ham học hỏi!"},
        ],
        "writing_guide": {
            "task_prompt_en": "Write an essay (150-180 words) explaining why lifelong learning is essential in the modern era and how students can cultivate it.",
            "outline_vi": "1. Mở bài: Học tập không dừng lại ở bằng tốt nghiệp — chìa khóa thời đại số.\n2. Thân bài 1 (Lý do): Thị trường việc làm biến động (upskill/reskill), rèn trí não khỏe mạnh, mở rộng tầm nhìn.\n3. Thân bài 2 (Cách rèn): Tự học chủ động qua khóa học mở, đọc sách đa lĩnh vực, giữ tinh thần tò mò.\n4. Kết bài: Khẳng định học tập suốt đời tạo nên cuộc sống ý nghĩa và tự chủ.",
            "band_phrases": ["Education does not end when the graduation bell rings...", "In an era of rapid technological turnover...", "Beyond career advancement, continuous study boosts...", "Cultivating self-directed habits such as...", "Ultimately, lifelong learners remain curious, adaptable, and..."],
            "model_paragraph_en": "Education no longer ends when students leave high school or university; in the twenty-first century, lifelong learning has become essential for both career security and personal growth. First, rapid technological innovation means existing knowledge quickly turns outdated, requiring workers to upskill and reskill regularly to stay relevant. Second, continuous learning actively exercises cognitive health, keeping the mind sharp while broadening cultural horizons at every age. Cultivating this habit starts with simple daily routines. High schoolers can practice self-directed learning by reading beyond textbooks, listening to educational podcasts, and taking advantage of free online seminars. Equally vital is viewing mistakes as valuable feedback rather than failure. When curiosity governs our daily choices, learning transforms from an exam chore into a joyful lifelong adventure.",
        },
        "exam_tips_vi": "Unit 10 tổng hợp 2 chuyên đề kinh điển cực hay ra trong đề thi THPTQG: (1) Câu tường thuật đặc biệt với động từ tường thuật: 'advise/encourage/remind/warn/invite + sb + (not) to V0', 'offer + to V0', 'suggest + V-ing', 'apologise FOR V-ing', 'thank sb FOR V-ing'; (2) Đảo ngữ Câu điều kiện Loại 1, 2, 3: 'Should + S + V0', 'Were + S + (to V0)', 'Had + S + V3'!",
        "reading_title": "Never Too Late to Grow: The Science and Spirit of Lifelong Learning",
        "reading_text": "When sixty-five-year-old retired carpenter Nguyen Van Hung signed up for an English evening class in Hue, neighbors wondered why he bothered memorizing new vocabulary. Three years later, Hung confidently guides foreign visitors through historic craft villages, proving that intellectual curiosity knows no retirement age.\n\nNeuroscience strongly supports Hung's choice. Far from slowing down permanently after youth, the human brain retains remarkable plasticity throughout life. Whenever adults learn a musical instrument, tackle digital spreadsheets, or acquire new language patterns, neurons forge fresh connections that strengthen memory and slow cognitive decline.\n\nIn the modern economy, lifelong learning is equally practical. Because automated tools continuously reshape workplaces, workers can no longer rely for forty years on skills learned at age twenty. Forward-looking companies encourage staff to attend weekend workshops, join distance learning seminars, and reskill across departments. Yet overcoming time obstacles requires self-discipline: setting twenty quiet minutes each morning to read, reflect, and refresh old notes works far better than occasional cramming. Ultimately, lifelong learning is less about collecting certificates than keeping our minds open, relevant, and alive with wonder.",
        "reading_vi": "Bài đọc mở đầu bằng câu chuyện bác thợ mộc nghỉ hưu học tiếng Anh năm 65 tuổi để dẫn tour du lịch di sản, chứng minh qua khoa học thần kinh về tính dẻo não bộ (brain plasticity) giúp người lớn tuổi duy trì trí nhớ nhờ học kỹ năng mới. Đồng thời nhấn mạnh nhu cầu tái đào tạo kỹ năng trong kinh tế số và bí quyết kỷ luật 20 phút tự học mỗi ngày.",
        "reading_qa": [
            {"q": "What did neuroscience prove about the adult brain?", "a": "The brain retains plasticity and forms new neural connections when adults learn new skills."},
            {"q": "Why can workers no longer rely solely on skills learned at age twenty?", "a": "Because automated tools continuously reshape workplaces and require reskilling."},
            {"q": "What study habit works better than occasional cramming?", "a": "Practicing steady self-discipline with twenty quiet minutes of daily reading and reflection."},
        ],
        "listening_monologue": "Lifelong Learning Festival Keynote: Our principal reminded us yesterday not to lock our curiosity inside textbooks. She encouraged graduates to keep reading broadly, take advantage of public libraries, and attend community workshops—because had past generations stopped learning after school, society would never have progressed.",
        "speaking_prompt": "Explain why lifelong learning is important and describe a new skill you would like to learn outside school.",
        "speaking_cues": ["What lifelong learning means to you", "Why it matters in modern work and health", "One new skill you want to acquire (coding, cooking, a third language)", "How you plan to stay disciplined"],
        "speaking_sample": "To me, lifelong learning means staying curious and actively acquiring fresh knowledge long after finishing school. Today, technology evolves so rapidly that professionals must upskill regularly to stay relevant, while continuous learning also keeps our cognitive health sharp as we age. Outside school, I would love to learn video editing and basic photography so I can document local cultural stories. Since busy schedules can be an obstacle, I plan to dedicate twenty minutes every evening to self-directed online tutorials and practice on weekends. It is never too late—or too early—to grow!",
        "grammar_lessons": [
            {
                "title_vi": "Câu Tường thuật: Mệnh lệnh, Yêu cầu, Lời khuyên & Đề nghị (Reported Commands, Requests, Advice)",
                "formula": "told/asked/advised/reminded/encouraged/warned + sb + (not) TO V0 | offered TO V0 | suggested V-ing | apologised for V-ing",
                "rules_vi": "Thay vì tường thuật bằng 'said that', sử dụng động từ tường thuật chuyên biệt giúp câu súc tích và chuẩn học thuật.",
                "traps_vi": "Bẫy cực phổ biến: 'warn sb NOT to V0' hoặc 'warn sb AGAINST V-ing'; 'remind sb TO V0' (nhắc ai nhớ phải làm) khác 'remind sb OF/ABOUT sth' (gợi nhớ).",
                "examples": [
                    "The mentor advised graduates to brush up on digital literacy every year.",
                    "Our teacher reminded us not to stop reading after the final exam.",
                    "She offered to share her distance-learning notes with the whole study group.",
                ],
            },
            {
                "title_vi": "Đảo ngữ Câu Điều kiện Loại 1, 2, 3 (Conditional Inversion)",
                "formula": "Loại 1: Should + S + V0, ... | Loại 2: Were + S + (to V0 / N), ... | Loại 3: Had + S + V3, ...",
                "rules_vi": "Bỏ 'If', đảo 'Should / Were / Had' lên trước chủ ngữ để câu văn trang trọng và đạt điểm cao phần Viết lại câu.",
                "traps_vi": "Nếu có phủ định trong đảo ngữ, đặt 'NOT' ngay sau chủ ngữ (tuyệt đối KHÔNG viết 'Hadn't he...', phải viết 'Had he NOT...')!",
                "examples": [
                    "Should you dedicate twenty minutes daily, your vocabulary will grow steadily.",
                    "Were I to start a second career, I would reskill in environmental science.",
                    "Had my uncle not attended night school, he would not have earned that promotion.",
                ],
            },
            {
                "title_vi": "Liên từ & Trạng từ Liên kết Tổng hợp Ôn thi THPTQG",
                "formula": "Moreover / Furthermore (bổ sung) | Consequently / Therefore (kết quả) | Nevertheless / Conversely (tương phản)",
                "rules_vi": "Giúp mạch bài đọc hiểu điền từ và viết luận học thuật đạt điểm Coherence & Cohesion cao.",
                "traps_vi": "Luôn kiểm tra dấu câu: Trạng từ liên kết (However, Therefore, Nevertheless) đứng đầu câu mới theo sau bởi dấu phẩy, hoặc sau dấu chấm phẩy '; nevertheless,'.",
                "examples": [
                    "Distance learning removes travel barriers; nevertheless, it requires firm self-discipline.",
                    "Regular reading broadens horizons; consequently, learners become more empathetic.",
                    "Moreover, adult education workshops help retirees build vibrant social circles.",
                ],
            },
        ],
        "custom_questions": [
            ("word_form", "vocabulary", "Children's natural ______ (CURIOUS) often fades unless schools encourage open questioning.", "", "[]", "curiosity", "Sau tính từ 'natural' cần danh từ: curious -> curiosity (sự tò mò)."),
            ("word_form", "vocabulary", "Reading diverse biographies helps ______ (BROAD) teenagers' understanding of the world.", "", "[]", "broaden", "Sau 'helps' dùng động từ nguyên mẫu: broad -> broaden (mở rộng)."),
            ("word_form", "vocabulary", "Daily aerobic exercise and puzzles support long-term ______ (COGNITION) health.", "", "[]", "cognitive", "Trước danh từ 'health' cần tính từ: cognition -> cognitive (thuộc về nhận thức)."),
            ("word_form", "vocabulary", "Language ______ (ACQUIRE) becomes faster when learners listen to real podcasts every day.", "", "[]", "acquisition", "Sau danh từ 'Language' tạo cụm danh từ: acquire -> acquisition (sự tiếp thu)."),
            ("word_form", "vocabulary", "Practicing ______ (DISCIPLINE) study routines beats cramming the night before tests.", "", "[]", "disciplined", "Trước cụm danh từ 'study routines' cần tính từ: disciplined (có kỷ luật)."),
            ("word_form", "vocabulary", "Workers must update skills so their knowledge remains ______ (RELEVANCE) to modern tools.", "", "[]", "relevant", "Sau liên động từ 'remains' cần tính từ: relevance -> relevant (phù hợp, hữu ích)."),
            ("error_spot", "grammar", "Our academic advisor encouraged us (A) joining free coding workshops (B) during summer break (C) to strengthen our (D) resumes.", "", '["A","B","C","D"]', "A", "Sửa 'joining' -> 'to join' vì cấu trúc chuẩn là 'encourage someone to V0'."),
            ("error_spot", "grammar", "(A) Hadn't he attended evening classes (B) after work, he wouldn't (C) have passed the professional certification (D) last autumn.", "", '["A","B","C","D"]', "A", "Sửa 'Hadn't he' -> 'Had he not' (trong đảo ngữ câu điều kiện, 'not' đứng sau chủ ngữ, không viết tắt vào trợ động từ)."),
            ("error_spot", "grammar", "The librarian reminded the students (A) don't forget (B) returning borrowed encyclopedias (C) before Friday (D) afternoon.", "", '["A","B","C","D"]', "A", "Sửa 'don't forget' -> 'not to forget' trong câu tường thuật mệnh lệnh phủ định."),
            ("error_spot", "grammar", "(A) Should you need extra mentorship, (B) please feel free (C) contacting our university (D) alumni network.", "", '["A","B","C","D"]', "C", "Sửa 'contacting' -> 'to contact' vì cấu trúc chuẩn là 'feel free to V0'."),
            ("error_spot", "grammar", "My grandfather suggested (A) to read one chapter (B) of history every morning (C) to keep his mind (D) active and sharp.", "", '["A","B","C","D"]', "A", "Sửa 'to read' -> 'reading' vì 'suggest + V-ing' (không dùng suggest + to V0)."),
            ("error_spot", "grammar", "(A) Were I am younger, I would (B) take up a third foreign language (C) and study astronomy (D) at night school.", "", '["A","B","C","D"]', "A", "Sửa 'Were I am' -> 'Were I' (đảo ngữ câu điều kiện loại 2: Were + S + adj/N, không có 'am')."),
            ("rewrite", "grammar", "'Don't rely solely on outdated textbooks,' our professor told us.", "", '["Our professor warned us not to rely solely on outdated textbooks.","Our professor warned us didn\'t rely solely on outdated textbooks.","Our professor suggested us not to rely solely on outdated textbooks.","Our professor offered not to rely solely on outdated textbooks."]', "Our professor warned us not to rely solely on outdated textbooks.", "Tường thuật lời khuyên/cảnh báo phủ định: warn/tell + sb + not to V0."),
            ("rewrite", "grammar", "If he hadn't reskilled in data analysis, he wouldn't hold a senior role today.", "", '["Had he not reskilled in data analysis, he wouldn\'t hold a senior role today.","Hadn\'t he reskilled in data analysis, he wouldn\'t hold a senior role today.","Were he not reskilled in data analysis, he wouldn\'t have held a senior role.","Should he not reskill in data analysis, he wouldn\'t hold a senior role today."]', "Had he not reskilled in data analysis, he wouldn't hold a senior role today.", "Đảo ngữ điều kiện hỗn hợp loại 3 -> 2: Had + S + not + V3, S + would + V0."),
            ("rewrite", "grammar", "'Shall I help you organize your distance-learning timetable?' Mai asked Nam.", "", '["Mai offered to help Nam organize his distance-learning timetable.","Mai ordered Nam to help her organize his distance-learning timetable.","Mai reminded Nam helping her organize his distance-learning timetable.","Mai accused Nam of organizing her distance-learning timetable."]', "Mai offered to help Nam organize his distance-learning timetable.", "'Shall I + V0...?' là lời đề nghị giúp đỡ -> offer + to V0."),
            ("rewrite", "grammar", "If you happen to see a free community workshop on Sunday, sign up immediately.", "", '["Should you happen to see a free community workshop on Sunday, sign up immediately.","Were you happen to see a free community workshop on Sunday, sign up immediately.","Had you happened to see a free workshop on Sunday, sign up immediately.","If you should saw a free community workshop on Sunday, sign up immediately."]', "Should you happen to see a free community workshop on Sunday, sign up immediately.", "Đảo ngữ điều kiện loại 1: Should + S + V0, ..."),
            ("rewrite", "grammar", "'Why don't we start a weekend English reading circle?' said Lan.", "", '["Lan suggested starting a weekend English reading circle.","Lan asked starting a weekend English reading circle.","Lan insisted starting a weekend English reading circle.","Lan encouraged to start a weekend English reading circle."]', "Lan suggested starting a weekend English reading circle.", "Why don't we V0 = suggest + V-ing."),
            ("rewrite", "grammar", "If I were more disciplined, I could finish this online course in two months.", "", '["Were I more disciplined, I could finish this online course in two months.","Was I more disciplined, I could finish this online course in two months.","Should I be more disciplined, I could have finished this course.","Had I been more disciplined, I could finish this course yesterday."]', "Were I more disciplined, I could finish this online course in two months.", "Đảo ngữ điều kiện loại 2: Were + S + adj/N, S + would/could + V0."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["r(e)tain","r(e)fresh","r(e)levant","r(e)skill"]', "r(e)levant", "relevant phát âm /e/, còn retain, refresh, reskill có âm tiền tố re- phát âm /ɪ/ hoặc /iː/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["(o)bstacle","c(o)gnitive","pr(o)gress","h(o)rizon"]', "h(o)rizon", "horizon âm đầu không nhấn đọc /ə/, còn obstacle, cognitive, progress (danh từ) đọc /ɒ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có phần trong ngoặc phát âm KHÁC:", "", '["br(oa)den","g(oa)l","fl(oa)t","c(oa)ch"]', "br(oa)den", "broaden phát âm /ɔː/, còn goal, float, coach phát âm /əʊ/."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["workshop","seminar","obstacle","acquire"]', "acquire", "acquire nhấn âm 2 (/əˈkwaɪər/), còn workshop, seminar, obstacle nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["relevant","cognitive","discipline","retain"]', "retain", "retain nhấn âm 2 (/rɪˈteɪn/), còn relevant, cognitive, discipline nhấn âm 1."),
            ("pronunciation_stress", "pronunciation", "Chọn từ có TRỌNG ÂM CHÍNH khác với ba từ còn lại:", "", '["curiosity","university","opportunity","vocabulary"]', "vocabulary", "vocabulary nhấn âm 2 (/vəˈkæbjələri/), còn curiosity, university, opportunity đều nhấn âm 3."),
            ("reading_cloze", "reading", "Đoạn văn: 'Lifelong learning helps citizens (1) _____ fresh skills long after leaving school.' Chọn đáp án cho (1):", "", '["acquire","forget","imprison","abandon"]', "acquire", "Collocation: acquire skills (tiếp thu, lĩnh hội kỹ năng)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Reading widely is one of the best ways to broaden your cultural (2) _____.' Chọn đáp án cho (2):", "", '["horizons","obstacles","hardships","exams"]', "horizons", "Thành ngữ chuẩn: broaden one's horizons (mở rộng tầm hiểu biết)."),
            ("reading_cloze", "reading", "Đoạn văn: 'Our mentor advised us (3) _____ twenty quiet minutes every morning for self-study.' Chọn đáp án cho (3):", "", '["to set aside","setting aside","set aside","not setting aside"]', "to set aside", "Câu tường thuật khuyên bảo: advise sb + to V0."),
            ("reading_cloze", "reading", "Đoạn văn: '(4) _____ you practice consistently, complex grammar patterns soon feel effortless.' Chọn đáp án cho (4):", "", '["Should","Had","Were","Unless"]', "Should", "Đảo ngữ điều kiện loại 1 (tương lai / hiện tại quy luật): Should + S + V0."),
            ("reading_cloze", "reading", "Đoạn văn: 'Ultimately, staying curious keeps our minds sharp and (5) _____ in a fast-changing world.' Chọn đáp án cho (5):", "", '["relevant","obsolete","passive","isolated"]', "relevant", "stay relevant (duy trì sự hữu ích, bắt kịp thời đại)."),
        ],
    },
})


# ==============================================================================
# GRADE 12 PROCESSOR (Builds vocab, study_doc, reading, listening, speaking, grammar, 60 Qs/unit)
# ==============================================================================

def process_grade12(conn: sqlite3.Connection):
    cur = conn.cursor()
    units = cur.execute(
        "SELECT id, slug, title, title_vi, sections_json FROM k12_units WHERE grade_num=12 ORDER BY unit_num"
    ).fetchall()
    vocab_count = 0
    gram_count = 0
    q_rows = []

    for uid, slug, title, title_vi, sec_raw in units:
        d = GRADE12_DOSSIERS[slug]
        try:
            sec = json.loads(sec_raw) if sec_raw else {}
        except Exception:
            sec = {}
        sec["study_doc"] = {
            "topic_overview_vi": d["topic_overview_vi"],
            "key_collocations": d["key_collocations"],
            "word_family": d["word_family"],
            "communication_dialogue": d["communication_dialogue"],
            "writing_guide": d["writing_guide"],
            "exam_tips_vi": d["exam_tips_vi"],
        }
        reading_obj = {
            "title": d["reading_title"],
            "text": d["reading_text"],
            "vi_summary": d["reading_vi"],
            "comprehension_qa": d["reading_qa"],
        }
        listening_obj = {
            "title": f"Listening Focus: {title}",
            "dialogue": [{"speaker": x["speaker"], "text": x["en"], "vi": x["vi"]} for x in d["communication_dialogue"]],
            "monologue_en": d["listening_monologue"],
            "comprehension_qa": [
                {"q": "What is the main topic of the audio?", "a": title_vi},
                {"q": d["communication_dialogue"][0]["en"], "a": d["communication_dialogue"][1]["en"]},
            ],
        }
        speaking_obj = {
            "prompt": d["speaking_prompt"],
            "cue_points": d["speaking_cues"],
            "sample_answer": d["speaking_sample"],
            "useful_phrases": [c["en"] for c in d["key_collocations"][:5]],
        }
        cur.execute(
            "UPDATE k12_units SET sections_json=?, reading_json=?, listening_json=?, speaking_json=? WHERE id=?",
            (jdumps(sec), jdumps(reading_obj), jdumps(listening_obj), jdumps(speaking_obj), uid),
        )

        # Replace k12_vocab_items for Grade 12 with curated topic-exact items
        cur.execute("DELETE FROM k12_vocab_items WHERE unit_id=?", (uid,))
        v_rows = []
        for word, ipa, pos, mvi, ex_en, emo in d["vocab"]:
            v_rows.append((uid, word, ipa, pos, mvi, ex_en, emo, "", word))
        cur.executemany(
            "INSERT INTO k12_vocab_items(unit_id, word, ipa, pos, meaning_vi, example_en, emoji, svg_html, audio_key) VALUES (?,?,?,?,?,?,?,?,?)",
            v_rows,
        )
        vocab_count += len(v_rows)

        # Replace k12_grammar_lessons (3 per unit)
        cur.execute("DELETE FROM k12_grammar_lessons WHERE unit_id=?", (uid,))
        g_rows = []
        for g in d["grammar_lessons"]:
            g_rows.append((uid, g["title_vi"], g["formula"], g["rules_vi"], g["traps_vi"], jdumps(g["examples"])))
        cur.executemany(
            "INSERT INTO k12_grammar_lessons(unit_id, title_vi, formula, rules_vi, traps_vi, examples_json) VALUES (?,?,?,?,?,?)",
            g_rows,
        )
        gram_count += len(g_rows)

        # Rebuild k12_questions for Grade 12 (~60 varied questions across all 10 types)
        cur.execute("DELETE FROM k12_questions WHERE unit_id=?", (uid,))
        # 1) Add 29 handcrafted questions (6 word_form, 6 error_spot, 6 rewrite, 6 pronunciation_stress, 5 reading_cloze)
        for qt, sk, pr, aw, opt, ans, exp in d["custom_questions"]:
            q_rows.append((uid, qt, sk, pr, aw, opt, ans, exp))

        vocab_pool = d["vocab"]
        words_all = [x[0] for x in vocab_pool]

        # 2) 12 mcq (6 context-gap + 6 meaning/collocation)
        for i in range(6):
            w, ipa, pos, mvi, ex_en, _ = vocab_pool[i * 2]
            pat = re.compile(rf"\b{re.escape(w)}\b", re.IGNORECASE)
            blanked = pat.sub("______", ex_en, count=1) if pat.search(ex_en) else f"This topic emphasizes ______ ({mvi})."
            dist = [x[0] for x in vocab_pool if x[0] != w and x[2] == pos]
            if len(dist) < 3:
                dist = [x[0] for x in vocab_pool if x[0] != w]
            opts = RNG.sample(dist, 3) + [w]
            RNG.shuffle(opts)
            q_rows.append((
                uid, "mcq", "vocabulary",
                f"Chọn từ phù hợp nhất hoàn thành câu: \"{blanked}\"",
                "", jdumps(opts), w,
                f"Đáp án: '{w}' ({ipa} - {mvi}). Câu gốc: {ex_en}"
            ))
        for i in range(6):
            col = d["key_collocations"][i % len(d["key_collocations"])]
            other_vi = [c["vi"] for c in d["key_collocations"] if c["en"] != col["en"]]
            opts = RNG.sample(other_vi, 3) + [col["vi"]]
            RNG.shuffle(opts)
            q_rows.append((
                uid, "mcq", "vocabulary",
                f"Cụm collocation '{col['en']}' trong ngữ cảnh THPTQG có nghĩa gần nhất là gì?",
                col["en"], jdumps(opts), col["vi"],
                f"'{col['en']}' ({col['ipa']}) = {col['vi']}. Ví dụ: {col['example']}"
            ))

        # 3) 6 fill (typing exact word/collocation token)
        for i in range(6):
            w, ipa, pos, mvi, ex_en, _ = vocab_pool[13 + i * 2]
            if " " in w:
                w_single = w.split()[0]
                hint_w = w
            else:
                w_single = w
                hint_w = w
            pat = re.compile(rf"\b{re.escape(hint_w)}\b", re.IGNORECASE)
            if pat.search(ex_en) and " " not in hint_w:
                blanked = pat.sub("______", ex_en, count=1)
                ans_f = hint_w.lower()
            else:
                blanked = f"Key term ({mvi}, {ipa}): ______."
                ans_f = hint_w.lower()
            q_rows.append((
                uid, "fill", "vocabulary",
                f"Điền từ thích hợp vào chỗ trống: \"{blanked}\" (Gợi ý: {mvi}, bắt đầu bằng '{ans_f[:2]}...')",
                hint_w, "[]", ans_f,
                f"Đáp án: {ans_f} ({ipa}) = {mvi}."
            ))

        # 4) 4 unscramble (complex / Band 7.5 sentences from grammar lessons & collocations)
        sent_sources = []
        for g in d["grammar_lessons"]:
            sent_sources.extend(g["examples"])
        for s_raw in sent_sources[:4]:
            s_clean = s_raw.rstrip(".!?")
            tokens = s_clean.split()
            if len(tokens) > 12:
                # pick shorter collocation example instead if too long
                for c in d["key_collocations"]:
                    ce = c["example"].rstrip(".!?")
                    if 6 <= len(ce.split()) <= 12:
                        s_clean = ce
                        tokens = s_clean.split()
                        break
            shuf = tokens[:]
            RNG.shuffle(shuf)
            if shuf == tokens:
                shuf = shuf[1:] + shuf[:1]
            q_rows.append((
                uid, "unscramble", "grammar",
                f"Sắp xếp các từ sau thành câu học thuật chuẩn chủ đề {title_vi.split(':')[-1].strip()}:",
                s_clean, jdumps(shuf), s_clean,
                f"Câu chuẩn: {s_clean}."
            ))

        # 5) 5 listen_pick (audio_word = collocation or key term/sentence)
        for i in range(5):
            w, ipa, pos, mvi, ex_en, _ = vocab_pool[i + 1]
            dist = [x[0] for x in vocab_pool if x[0] != w]
            opts = RNG.sample(dist, 3) + [w]
            RNG.shuffle(opts)
            q_rows.append((
                uid, "listen_pick", "listening",
                f"Nghe phát âm từ/cụm từ và chọn đúng chính tả (nghĩa: {mvi}):",
                w, jdumps(opts), w,
                f"Đáp án nghe được: '{w}' ({ipa}) = {mvi}."
            ))

        # 6) 4 match_pairs
        short_t = title_vi.split(":")[-1].strip()
        for blk in range(4):
            chunk = vocab_pool[blk * 4 : blk * 4 + 4]
            pairs = [{"en": x[0], "vi": x[3]} for x in chunk]
            q_rows.append((
                uid, "match_pairs", "vocabulary",
                f"Nối 4 từ vựng trọng tâm với nghĩa tiếng Việt ({short_t} - Phần {blk+1}):",
                "", jdumps(pairs), "matched",
                " | ".join([f"{p['en']} = {p['vi']}" for p in pairs])
            ))

    cur.executemany(
        "INSERT INTO k12_questions(unit_id, q_type, skill, prompt, audio_word, options_json, answer, explanation_vi) VALUES (?,?,?,?,?,?,?,?)",
        q_rows,
    )
    return len(units), vocab_count, gram_count, len(q_rows)


# ==============================================================================
# MISSION 1C: GRADES 1-5 (92 UNITS) — TOPIC-AUTHENTIC SPECS & PRIMARY CURRICULUM
# ==============================================================================

# Format per slug: (vocab_words, vi_focus, story_sentences_en, patterns_en_vi)
G1_5_UNITS = {
    # --- GRADE 1 (16 units) ---
    "grade1-unit1": (
        ["bill", "book", "ball", "bike", "bag", "boy", "girl", "slide", "swing", "seesaw", "play", "run", "jump", "friend", "sun", "tree"],
        "Từ vựng sân chơi trường học và âm /b/ (Bill, ball, book, bike).",
        ["Bill and Ba play in the sunny school playground.", "They bounce a big blue ball and ride a red bike.", "Friends laugh together on the bright yellow slide and swing."],
        [("I have a ball.", "Em có một quả bóng."), ("Let's play on the slide!", "Cùng chơi cầu trượt nhé!"), ("Hi, I am Bill.", "Chào bạn, mình là Bill."), ("Look at my bike!", "Nhìn xe đạp của mình kìa!")]
    ),
    "grade1-unit2": (
        ["cake", "car", "cat", "cup", "table", "chair", "spoon", "bowl", "plate", "milk", "rice", "soup", "eat", "drink", "family", "dinner"],
        "Đồ vật, món ăn trong phòng ăn gia đình và âm /k/ (cake, car, cat, cup).",
        ["In our bright dining room, there is a big wooden table and four chairs.", "Mom puts sweet cake, warm soup, and cold milk in cups.", "Even our cute cat watches us eat dinner happily."],
        [("I have a cup of milk.", "Em có một cốc sữa."), ("The cake is on the table.", "Chiếc bánh ở trên bàn."), ("Pass me a spoon, please.", "Làm ơn đưa em cái thìa."), ("Sit on the chair.", "Ngồi vào ghế nhé.")]
    ),
    "grade1-unit3": (
        ["apple", "bag", "can", "hat", "mango", "banana", "orange", "fish", "egg", "bread", "market", "basket", "buy", "sell", "fresh", "sweet"],
        "Hoa quả, đồ dùng ở khu chợ phố và âm /æ/ (apple, bag, can, hat).",
        ["Ann visits the busy street market with her mom.", "She carries a woven bag and wears a cool sun hat.", "They buy fresh apples, sweet mangoes, and yellow bananas from friendly stalls."],
        [("There is an apple in my bag.", "Có một quả táo trong túi em."), ("I see fresh bananas.", "Em thấy những quả chuối tươi."), ("How much is this hat?", "Chiếc mũ này bao nhiêu tiền?"), ("This mango is sweet.", "Quả xoài này thật ngọt.")]
    ),
    "grade1-unit4": (
        ["bed", "desk", "door", "duck", "dog", "pillow", "blanket", "lamp", "clock", "window", "teddy", "toy", "sleep", "clean", "cozy", "room"],
        "Đồ vật trong phòng ngủ và âm /d/ (desk, dog, door, duck).",
        ["My cozy bedroom has a blue bed, a neat desk, and a wooden door.", "A toy duck sits beside my pillow, and a cute dog sleeps near the rug.", "Before bedtime, I turn on my small lamp to read."],
        [("This is my bed.", "Đây là giường của em."), ("The lamp is on the desk.", "Cái đèn ở trên bàn học."), ("Open the door, please.", "Làm ơn mở cửa ra."), ("Good night, cozy room!", "Chúc phòng ngủ ấm áp ngủ ngon!")]
    ),
    "grade1-unit5": (
        ["chicken", "chips", "fish", "milk", "bread", "juice", "water", "rice", "cheese", "lemon", "shop", "plate", "fork", "yummy", "hot", "snack"],
        "Đồ ăn nhanh ở tiệm cá chiên và âm /ɪ/ (chicken, chips, fish, milk).",
        ["Phil stops at the warm fish and chip shop after school.", "He orders crispy fish, golden chips, and roasted chicken.", "A glass of cold milk makes his afternoon snack super yummy!"],
        [("I like fish and chips.", "Em thích cá và khoai tây chiên."), ("She likes milk.", "Bạn ấy thích sữa."), ("The chicken is hot.", "Món gà thật nóng hổi."), ("One plate of chips, please.", "Cho em một đĩa khoai chiên ạ.")]
    ),
    "grade1-unit6": (
        ["bell", "pen", "pencil", "red", "desk", "chair", "board", "ruler", "eraser", "book", "notebook", "teacher", "student", "listen", "draw", "read"],
        "Đồ dùng trong lớp học và âm /e/ (bell, pen, pencil, red).",
        ["The morning school bell rings inside our cheerful classroom.", "Ben puts his red pen, sharp pencil, and clean ruler on the desk.", "Everyone listens to the teacher and opens a bright storybook."],
        [("It is a red pen.", "Đó là một cây bút mực đỏ."), ("I have a pencil.", "Em có một cây bút chì."), ("Open your book.", "Mở sách của em ra."), ("Listen to the bell!", "Nghe tiếng chuông kìa!")]
    ),
    "grade1-unit7": (
        ["garden", "gate", "girl", "goat", "grass", "flower", "tree", "leaf", "bird", "bee", "butterfly", "sun", "water", "plant", "green", "pretty"],
        "Thiên nhiên trong khu vườn và âm /g/ (garden, gate, girl, goat).",
        ["Behind the green wooden gate lies Grandma's lovely garden.", "A cheerful girl waters yellow flowers while a white goat nibbles soft grass.", "Bees and colorful butterflies dance gently around the tall trees."],
        [("There is a goat in the garden.", "Có một chú dê trong vườn."), ("Look at the pretty flowers!", "Nhìn những bông hoa xinh kìa!"), ("Open the garden gate.", "Mở cổng vườn ra nào."), ("The grass is green.", "Bãi cỏ màu xanh lá.")]
    ),
    "grade1-unit8": (
        ["hair", "hand", "hat", "head", "horse", "park", "bench", "kite", "bike", "ball", "walk", "smile", "happy", "sunny", "windy", "cloud"],
        "Vui chơi trong công viên và âm /h/ (hair, hand, hat, head, horse).",
        ["On a breezy Sunday, Hoa walks in the sunny park with her dad.", "The wind blows her hair under her blue hat as they fly a bright kite.", "She waves her hand at a toy horse near the park bench."],
        [("Touch your head and hair.", "Chạm vào đầu và tóc nào."), ("Wash your hands.", "Rửa sạch tay nhé."), ("Fly a kite in the park.", "Thả diều trong công viên."), ("He wears a cool hat.", "Bạn ấy đội một chiếc mũ đẹp.")]
    ),
    "grade1-unit9": (
        ["locks", "clocks", "mops", "pots", "shop", "box", "doll", "top", "fox", "sock", "buy", "count", "shelf", "pink", "small", "round"],
        "Đồ vật bày bán trong cửa hàng và âm /ɒ/ (locks, clocks, mops, pots).",
        ["Inside the neighborhood shop, neat shelves hold shiny locks and round clocks.", "Mom picks two cooking pots and a soft mop for our house.", "Little Tom counts colorful toy tops inside a wooden box."],
        [("How many clocks are there?", "Có bao nhiêu cái đồng hồ?"), ("There are three pots.", "Có ba cái nồi."), ("Look at the small shop.", "Nhìn cửa hàng nhỏ kìa."), ("Put the mop in the box.", "Đặt cây lau nhà vào hộp.")]
    ),
    "grade1-unit10": (
        ["mango", "monkey", "mother", "mouse", "lion", "tiger", "elephant", "giraffe", "zebra", "bear", "hippo", "panda", "zoo", "banana", "tail", "climb"],
        "Thế giới động vật ở sở thú và âm /m/ (mango, monkey, mother, mouse).",
        ["Mary and her mother spend Saturday morning at the city zoo.", "A playful monkey swings high and peels a sweet yellow mango.", "Nearby, a tiny gray mouse watches tall giraffes munch green leaves."],
        [("That is a funny monkey.", "Đó là một chú khỉ tinh nghịch."), ("The monkey likes mangoes.", "Chú khỉ thích quả xoài."), ("I see a big elephant.", "Em thấy một chú voi to."), ("Look at the zoo!", "Nhìn sở thú kìa!")]
    ),
    "grade1-unit11": (
        ["bus", "run", "sun", "truck", "under", "stop", "wait", "driver", "ticket", "seat", "road", "street", "school", "backpack", "early", "safe"],
        "Ở trạm xe buýt và âm /ʌ/ (bus, run, sun, truck).",
        ["Under the warm morning sun, pupils wait neatly at the bus stop.", "A big blue truck rolls past before the yellow school bus arrives.", "Do not run across the street—wait safely until the bus stops!"],
        [("Look! It's a yellow bus.", "Nhìn kìa! Đó là xe buýt vàng."), ("Wait at the bus stop.", "Chờ ở trạm xe buýt nhé."), ("The sun is shining.", "Mặt trời đang tỏa nắng."), ("He is running to the bus.", "Cậu ấy đang chạy tới xe buýt.")]
    ),
    "grade1-unit12": (
        ["lake", "leaf", "lemons", "lucy", "boat", "duck", "swan", "frog", "water", "bridge", "fish", "stone", "cool", "blue", "swim", "calm"],
        "Khung cảnh bên hồ nước mát và âm /l/ (lake, leaf, lemons, Lucy).",
        ["Lucy sits quietly beside the calm blue lake on a wooden bench.", "A green leaf floats gently on the water next to three white ducks.", "She sips fresh lemon juice and watches silver fish swim under the bridge."],
        [("Look at the blue lake!", "Nhìn mặt hồ xanh kìa!"), ("A leaf is on the water.", "Một chiếc lá trên mặt nước."), ("Lucy likes fresh lemons.", "Lucy thích chanh tươi."), ("Ducks swim in the lake.", "Những chú vịt bơi dưới hồ.")]
    ),
    "grade1-unit13": (
        ["nam", "noodles", "nuts", "bananas", "milk", "water", "rice", "soup", "tray", "bowl", "canteen", "lunch", "hungry", "thirsty", "share", "delicious"],
        "Giờ ăn trưa ở căng tin trường và âm /n/ (Nam, noodles, nuts, bananas).",
        ["At noon, Nam walks into the clean school canteen for lunch.", "He chooses hot chicken noodles, crunchy nuts, and a sweet banana.", "Sharing yummy food with classmates makes break time cheerful!"],
        [("He is having noodles.", "Bạn ấy đang ăn mì."), ("She is eating bananas.", "Bạn ấy đang ăn chuối."), ("I like nuts and milk.", "Em thích hạt dinh dưỡng và sữa."), ("The canteen is clean.", "Căng tin thật sạch sẽ.")]
    ),
    "grade1-unit14": (
        ["teddy", "tiger", "top", "turtle", "train", "robot", "doll", "kite", "puzzle", "yo-yo", "balloon", "gift", "shelf", "soft", "fast", "fun"],
        "Các món đồ chơi tại tiệm đồ chơi và âm /t/ (teddy, tiger, top, turtle).",
        ["Tony steps into a magical toy shop filled with bright shelves.", "He sees a soft brown teddy bear, a spinning top, and a toy turtle.", "Next to the train track stands an orange tiger waving hello!"],
        [("I can see a teddy bear.", "Em nhìn thấy một chú gấu bông."), ("Look at the toy turtle!", "Nhìn chú rùa đồ chơi kìa!"), ("Spin the colorful top.", "Quay con quay nhiều màu nào."), ("My favorite toy is a train.", "Đồ chơi yêu thích của em là tàu hỏa.")]
    ),
    "grade1-unit15": (
        ["face", "father", "foot", "football", "fan", "ball", "goal", "kick", "pass", "score", "team", "player", "whistle", "grass", "fast", "cheer"],
        "Không khí sôi động ở trận bóng đá và âm /f/ (face, father, foot, football).",
        ["On Saturday afternoon, Phong and his father watch a thrilling football match.", "A young player kicks the ball cleanly with his right foot and scores!", "Fans cheer loudly with big smiles on their faces."],
        [("Point to your foot.", "Chỉ vào bàn chân của em nào."), ("I play football with Dad.", "Em chơi bóng đá cùng bố."), ("Kick the ball gently.", "Đá bóng nhẹ thôi nhé."), ("Look at his happy face!", "Nhìn khuôn mặt vui của bạn ấy kìa!")]
    ),
    "grade1-unit16": (
        ["washing", "water", "window", "wendy", "house", "room", "sofa", "kitchen", "mother", "father", "sister", "brother", "clean", "sweep", "help", "home"],
        "Sinh hoạt ấm áp ở nhà em và âm /w/ (washing, water, window, Wendy).",
        ["Weekend mornings at home are busy and cheerful for Wendy.", "She opens the wide window to let fresh air in while Dad waters plants.", "Everyone helps with washing dishes and tidying up the cozy living room."],
        [("Wendy is washing the cups.", "Wendy đang rửa cốc."), ("Water the green plants.", "Tưới những chậu cây xanh nhé."), ("Look out the window!", "Nhìn ra ngoài cửa sổ kìa!"), ("I love helping at home.", "Em thích giúp đỡ việc nhà.")]
    ),
    # --- GRADE 2 (16 units) ---
    "grade2-unit1": (
        ["pasta", "pizza", "popcorn", "party", "cake", "candle", "balloon", "gift", "card", "music", "dance", "friend", "happy", "juice", "sweet", "sing"],
        "Tiệc sinh nhật vui nhộn với âm /p/ (pasta, pizza, popcorn).",
        ["Today is Minh's seventh birthday party at home!", "Colorful balloons float above a table covered with warm pizza, pasta, and crunchy popcorn.", "Friends sing Happy Birthday while Minh blows out seven bright candles."],
        [("The popcorn is yummy!", "Bỏng ngô thật ngon!"), ("I like pizza and pasta.", "Em thích pizza và mì Ý."), ("Happy birthday to you!", "Chúc mừng sinh nhật bạn!"), ("Blow out the candles!", "Thổi nến đi nào!")]
    ),
    "grade2-unit2": (
        ["kite", "bike", "kitten", "backyard", "fly", "ride", "play", "grass", "fence", "swing", "tree", "flower", "sunny", "laugh", "chase", "puppy"],
        "Vui chơi ở sân sau nhà với âm /aɪ/ (kite, bike, kitten).",
        ["In our sunny backyard, Kate rides her new pink bike along the path.", "Her brother flies a diamond kite high above the garden fence.", "Meanwhile, a tiny white kitten chases fluttering leaves across the soft grass."],
        [("He is riding a bike.", "Cậu ấy đang đạp xe."), ("She is flying a kite.", "Cô ấy đang thả diều."), ("The kitten is playing.", "Chú mèo con đang chơi đùa."), ("Our backyard is sunny.", "Sân sau nhà em tràn ngập nắng.")]
    ),
    "grade2-unit3": (
        ["sail", "sand", "sea", "shell", "beach", "wave", "crab", "sunscreen", "hat", "towel", "swim", "splash", "castle", "blue", "warm", "boat"],
        "Kỳ nghỉ ở bờ biển xanh với âm /s/ (sail, sand, sea, shell).",
        ["Our family spends Sunday at the bright blue seaside.", "Kids build a tall sandcastle and collect pretty pink shells along the shore.", "Out on the sparkling sea, white boats sail smoothly across gentle waves."],
        [("Let's look at the sea!", "Cùng ngắm biển xanh nào!"), ("She is building a sandcastle.", "Bạn ấy đang xây lâu đài cát."), ("I found a white shell.", "Em nhặt được một vỏ sò trắng."), ("Boats sail on the sea.", "Thuyền căng buồm trên biển.")]
    ),
    "grade2-unit4": (
        ["rainbow", "river", "road", "rice", "field", "hill", "buffalo", "village", "bridge", "bicycle", "quiet", "fresh", "green", "sky", "bird", "peaceful"],
        "Miền quê yên bình với âm /r/ (rainbow, river, road).",
        ["Life in the peaceful countryside feels calm and fresh.", "A clean river winds past green rice fields and a quiet country road.", "After a brief afternoon shower, a colorful rainbow shines above the hills!"],
        [("Look at the rainbow!", "Nhìn cầu vồng kìa!"), ("There is a river near here.", "Có một dòng sông gần đây."), ("The road is long and clean.", "Con đường thật dài và sạch."), ("I love the countryside.", "Em yêu miền quê yên bình.")]
    ),
    "grade2-unit5": (
        ["shirts", "shoes", "shorts", "skirt", "dress", "jacket", "socks", "cap", "coat", "shop", "try on", "size", "color", "cotton", "nice", "new"],
        "Mua sắm ở tiệm quần áo với âm /ʃ/ (shirts, shoes, shorts).",
        ["Mom takes Mai to a bright clothes shop downtown.", "Mai tries on blue shorts, crisp white shirts, and comfortable running shoes.", "Choosing neat clothes for the new school term is so exciting!"],
        [("Look at those white shoes!", "Nhìn đôi giày trắng kia kìa!"), ("I like blue shorts.", "Em thích quần soóc xanh."), ("How much is this shirt?", "Chiếc áo sơ mi này giá bao nhiêu?"), ("Try on this yellow cap.", "Thử chiếc mũ lưỡi trai vàng này xem.")]
    ),
    "grade2-unit6": (
        ["box", "fox", "ox", "farm", "cow", "sheep", "duck", "chicken", "barn", "tractor", "hay", "milk", "egg", "fence", "mud", "feed"],
        "Cuộc sống trên nông trại và âm /ks/ (box, fox, ox).",
        ["Early morning on the farm is full of gentle animal sounds.", "A strong ox pulls a wooden cart past a big red barn and wooden box.", "Behind the tall fence, a clever orange fox peeks out quietly before darting back to the woods."],
        [("Can you see an ox?", "Em có thấy một con bò đực không?"), ("There is a fox near the box.", "Có một con cáo gần cái hộp."), ("Feed the chickens on the farm.", "Cho gà ăn trên nông trại."), ("The barn is bright red.", "Chuồng trại có màu đỏ tươi.")]
    ),
    "grade2-unit7": (
        ["jelly", "jam", "juice", "kitchen", "spoon", "fork", "knife", "pan", "pot", "fridge", "oven", "toast", "fruit", "sweet", "cook", "clean"],
        "Khám phá nhà bếp ấm cúng với âm /dʒ/ (jelly, jam, juice).",
        ["Grandma's warm kitchen always smells like toasted bread and fresh fruit.", "On the counter sit sweet strawberry jam, wobbly fruit jelly, and cool orange juice.", "Jerry helps wash spoons and set clean plates before breakfast."],
        [("Pass me the jam, please.", "Làm ơn đưa em lọ mứt."), ("I'd like some apple juice.", "Em muốn một ít nước ép táo."), ("The jelly tastes sweet.", "Món thạch có vị ngọt."), ("Mom is cooking in the kitchen.", "Mẹ đang nấu ăn trong bếp.")]
    ),
    "grade2-unit8": (
        ["van", "village", "volleyball", "vest", "bamboo", "pond", "banyan", "well", "garden", "path", "neighbor", "play", "drive", "quiet", "friendly", "team"],
        "Ngôi làng thân thiện với âm /v/ (van, village, volleyball).",
        ["In our friendly village, neighbors greet each other every morning.", "A blue delivery van drives slowly down the shaded bamboo lane.", "Every afternoon, children play an exciting volleyball match near the village pond."],
        [("Can you draw a van?", "Em vẽ được một chiếc xe tải nhỏ không?"), ("We play volleyball after school.", "Chúng em chơi bóng chuyền sau giờ học."), ("Our village is peaceful.", "Ngôi làng của em thật yên bình."), ("Look at the blue van.", "Nhìn chiếc xe van xanh kìa.")]
    ),
    "grade2-unit9": (
        ["yoghurt", "yo-yo", "yam", "yellow", "grocery", "basket", "milk", "butter", "cheese", "biscuit", "honey", "shelf", "cashier", "buy", "fresh", "cart"],
        "Mua đồ tại cửa hàng tạp hóa với âm /j/ (yoghurt, yo-yo, yam).",
        ["At the corner grocery store, shelves sparkle with fresh food.", "Dad puts creamy yoghurt, sweet yellow yams, and crunchy biscuits into our basket.", "At the toy shelf, little Nam spots a bright yellow yo-yo!"],
        [("Can you see the yoghurt?", "Em thấy hộp sữa chua không?"), ("Buy some yellow yams, please.", "Mua vài củ khoai mỡ vàng nhé."), ("This yo-yo is yellow.", "Con quay yo-yo này màu vàng."), ("Put milk in the basket.", "Bỏ sữa vào giỏ hàng.")]
    ),
    "grade2-unit10": (
        ["zebra", "zebu", "zoo", "lion", "monkey", "giraffe", "elephant", "hippo", "parrot", "panda", "cage", "grass", "leaf", "banana", "watch", "camera"],
        "Tham quan sở thú với âm /z/ (zebra, zebu, zoo).",
        ["Our class takes a cheerful Saturday trip to the zoo.", "We watch a striped zebra trot beside a gentle zebu near the tall trees.", "Everyone snaps photos while pandas chew bamboo and parrots chatter brightly."],
        [("That's a striped zebra.", "Kia là một chú ngựa vằn có sọc."), ("The monkeys are climbing.", "Những chú khỉ đang leo trèo."), ("I like the zoo very much.", "Em thích sở thú lắm."), ("Do you see the giraffe?", "Bạn có thấy hươu cao cổ không?")]
    ),
    "grade2-unit11": (
        ["sliding", "driving", "riding", "swing", "seesaw", "playground", "running", "jumping", "laughing", "skipping", "rope", "slide", "bench", "park", "fast", "fun"],
        "Hoạt động ngoài sân chơi và thì Hiện tại tiếp diễn (-ing).",
        ["Break time in the playground is full of happy energy!", "Tom is sliding down the tall blue slide while Mai is riding her scooter.", "Near the gate, two friends are pushing toy cars and driving around cones."],
        [("She is sliding down.", "Bạn ấy đang trượt xuống."), ("He is riding a bike.", "Cậu ấy đang đạp xe."), ("They are playing together.", "Các bạn ấy đang chơi cùng nhau."), ("I am driving a toy car.", "Em đang lái ô tô đồ chơi.")]
    ),
    "grade2-unit12": (
        ["cake", "grapes", "table", "cafe", "tea", "coffee", "juice", "menu", "waiter", "chair", "glass", "ice", "sweet", "lemon", "straw", "cup"],
        "Ở quán giải khát và âm /eɪ/ (cake, grapes, table).",
        ["On a warm afternoon, our family rests at a sunny garden cafe.", "A polite waiter places a small menu, cold juice, and sweet purple grapes on our table.", "Mom enjoys a slice of sponge cake while Dad sips iced tea."],
        [("They are having cake and grapes.", "Họ đang ăn bánh và nho."), ("The cafe table is clean.", "Chiếc bàn ở quán thật sạch."), ("I'd like cold grape juice.", "Em muốn nước ép nho mát."), ("Sit by the cafe window.", "Ngồi cạnh cửa sổ quán nhé.")]
    ),
    "grade2-unit13": (
        ["eleven", "twelve", "thirteen", "fourteen", "fifteen", "number", "count", "plus", "minus", "equal", "ruler", "board", "notebook", "maths", "answer", "smart"],
        "Đếm số 11–15 và phép cộng trong giờ học Toán.",
        ["In our morning maths class, Miss Hoa writes bright numbers on the board.", "We count eleven crayons, twelve erasers, and thirteen sharp pencils.", "Ten plus five equals fifteen—everyone raises hands to share the smart answer!"],
        [("What number is it?", "Đây là số mấy vậy?"), ("It is number fifteen.", "Đó là số mười lăm."), ("Eleven plus three is fourteen.", "Mười một cộng ba bằng mười bốn."), ("Count the twelve stars.", "Đếm mười hai ngôi sao nào.")]
    ),
    "grade2-unit14": (
        ["sister", "brother", "grandmother", "grandfather", "mother", "father", "home", "living room", "bookcase", "sofa", "lamp", "clock", "read", "water", "cook", "love"],
        "Sinh hoạt gia đình tại nhà và âm /ə/ (sister, brother, mother, grandmother).",
        ["Sunday evening at home is warm and relaxing for everyone.", "Grandfather reads the news on the sofa while Grandmother pours warm tea.", "My sister waters balcony flowers and my brother draws beside me."],
        [("Who's that? It's my sister.", "Ai kia? Đó là chị gái em."), ("My brother is reading.", "Anh trai em đang đọc sách."), ("Grandmother is very kind.", "Bà của em rất hiền."), ("We stay together at home.", "Chúng em quây quần ở nhà.")]
    ),
    "grade2-unit15": (
        ["jeans", "shoes", "trousers", "shirt", "t-shirt", "skirt", "jacket", "sweater", "scarf", "gloves", "hat", "pocket", "mirror", "fit", "wear", "store"],
        "Chọn trang phục tại cửa hàng và hỏi 'What's he/she wearing?'.",
        ["Before our autumn picnic, Dad helps me pick new clothes at the store.", "I choose comfortable blue jeans, a warm striped sweater, and white sneakers.", "My little sister looks adorable in a pink jacket and yellow scarf."],
        [("What are you wearing?", "Bạn đang mặc gì thế?"), ("I am wearing blue jeans.", "Mình đang mặc quần bò xanh."), ("She's wearing new shoes.", "Bạn ấy đang đi giày mới."), ("These trousers fit well.", "Chiếc quần dài này rất vừa vặn.")]
    ),
    "grade2-unit16": (
        ["tent", "teapot", "blanket", "campsite", "campfire", "flashlight", "backpack", "forest", "hill", "star", "moon", "guitar", "sing", "roast", "marshmallows", "night"],
        "Buổi cắm trại vui dưới trời sao và âm /t/ cuối (tent, teapot, blanket).",
        ["Setting up camp in the pine forest is an unforgettable weekend adventure!", "Dad pitches our bright orange tent while Mom boils hot water in a silver teapot.", "Wrapped in warm blankets, we sing guitar songs under sparkling stars."],
        [("The tent is near the trees.", "Chiếc lều ở gần hàng cây."), ("Is there a teapot on the table?", "Có ấm trà trên bàn không?"), ("Bring a warm blanket.", "Mang theo một chiếc chăn ấm."), ("We love our campsite!", "Chúng em yêu khu cắm trại này!")]
    ),
    # --- GRADE 3 (20 units) ---
    "grade3-unit1": (
        ["hello", "hi", "goodbye", "bye", "morning", "afternoon", "evening", "name", "friend", "nice", "meet", "fine", "thank", "please", "welcome", "classmate"],
        "Chào hỏi lễ phép theo buổi (Good morning/afternoon) và hỏi thăm sức khỏe.",
        ["On the first morning of Grade 3, Lucy greets Miss Hien politely at the classroom gate.", "'Hello, how are you?' asks Nam with a bright smile. 'I am fine, thank you!' replies Lucy.", "Saying hello and goodbye warmly helps new classmates become fast friends."],
        [("Hello! How are you?", "Xin chào! Bạn khỏe không?"), ("Fine, thank you. And you?", "Mình khỏe, cảm ơn. Còn bạn?"), ("Good morning, Miss Hien.", "Em chào cô Hiền buổi sáng ạ."), ("Goodbye! See you tomorrow.", "Tạm biệt! Hẹn gặp lại ngày mai.")]
    ),
    "grade3-unit2": (
        ["name", "age", "year", "old", "spell", "letter", "number", "seven", "eight", "nine", "ten", "who", "what", "boy", "girl", "student"],
        "Hỏi và giới thiệu tên, đánh vần tên và hỏi tuổi (How old are you?).",
        ["During English club, new students introduce their names and ages.", "'What's your name?' asks Mary. 'My name's Minh, M-I-N-H. I'm eight years old.'", "Learning how to spell friends' names makes everyone feel welcome."],
        [("What's your name?", "Tên bạn là gì?"), ("My name is Linh.", "Tên mình là Linh."), ("How old are you?", "Bạn bao nhiêu tuổi?"), ("I'm eight years old.", "Mình tám tuổi.")]
    ),
    "grade3-unit3": (
        ["friend", "classmate", "teacher", "he", "she", "they", "this", "that", "friendly", "kind", "funny", "smart", "tall", "short", "together", "smile"],
        "Giới thiệu bạn bè quanh em bằng 'This is... / That is... / Is that...?'.",
        ["Look at our class photo from Monday morning!", "This is Ben—he is tall, smart, and always shares his colored pencils.", "That is Mai over by the bookshelf—she is very kind and funny."],
        [("This is my friend, Ben.", "Đây là bạn của mình, Ben."), ("That is Miss Hoa.", "Kia là cô Hoa."), ("Is that Mary? Yes, it is.", "Kia có phải Mary không? Đúng rồi."), ("Friends help each other.", "Bạn bè luôn giúp đỡ lẫn nhau.")]
    ),
    "grade3-unit4": (
        ["head", "hair", "face", "eye", "ear", "nose", "mouth", "tooth", "hand", "arm", "leg", "foot", "touch", "open", "wash", "brush"],
        "Nhận biết bộ phận cơ thể và thực hiện khẩu lệnh (Touch your nose / Open your mouth).",
        ["In PE class, Coach Nam leads a lively warm-up game called Touch Your Body.", "Students touch their ears, blink two bright eyes, and clap both hands loudly.", "Before lunch, everyone remembers to wash hands and brush teeth cleanly."],
        [("What's this? It's a nose.", "Đây là gì? Là cái mũi."), ("Touch your hair!", "Chạm vào tóc của bạn nào!"), ("Open your eyes.", "Mở mắt ra nào."), ("I have two hands.", "Mình có hai bàn tay.")]
    ),
    "grade3-unit5": (
        ["hobby", "sing", "dance", "draw", "paint", "swim", "run", "walk", "cook", "read", "skip", "skate", "music", "picture", "book", "like"],
        "Nói về sở thích cá nhân với cấu trúc 'What's your hobby? - I like V-ing'.",
        ["After school on Friday, our class talks about favorite hobbies.", "Lucy loves singing cheerful songs and painting colorful flower pictures.", "Minh likes swimming at the town pool and running races in the park."],
        [("What's your hobby?", "Sở thích của bạn là gì?"), ("I like singing and drawing.", "Mình thích hát và vẽ."), ("He likes swimming.", "Cậu ấy thích bơi lội."), ("Do you like cooking?", "Bạn có thích nấu ăn không?")]
    ),
    "grade3-unit6": (
        ["school", "classroom", "library", "playground", "gym", "computer", "music", "art", "yard", "garden", "gate", "big", "small", "clean", "new", "beautiful"],
        "Giới thiệu ngôi trường và các phòng chức năng (Is this our library?).",
        ["Welcome to Sunflower Primary School—our campus is big, green, and clean!", "Inside the main building, we have a quiet library full of picture books and a bright computer room.", "Outside, students exercise in the wide gym and play games in the shady playground."],
        [("Is this our school?", "Đây có phải trường mình không?"), ("Yes, it is. It's big!", "Đúng rồi. Trường rất to!"), ("Let's go to the library.", "Cùng tới thư viện nào."), ("Our classroom is clean.", "Lớp học của chúng mình thật sạch.")]
    ),
    "grade3-unit7": (
        ["stand up", "sit down", "come in", "go out", "open", "close", "speak", "listen", "write", "read", "quiet", "please", "may", "sorry", "thank", "hand"],
        "Hiệu lệnh lớp học và câu xin phép lịch sự 'May I come in / go out?'.",
        ["Good classroom manners help every lesson run smoothly.", "When Teacher enters, students stand up politely and say good morning before sitting down.", "If you arrive late or need water, raise your hand and ask: 'May I come in, please?'"],
        [("Open your books, please!", "Các em mở sách ra nhé!"), ("May I come in?", "Em xin phép vào lớp ạ?"), ("Yes, you can.", "Được, mời em vào."), ("Be quiet and listen.", "Giữ trật tự và lắng nghe nhé.")]
    ),
    "grade3-unit8": (
        ["pen", "pencil", "ruler", "eraser", "rubber", "notebook", "book", "bag", "pencil case", "crayon", "glue", "scissors", "sharpener", "desk", "have", "borrow"],
        "Đồ dùng học tập và mẫu câu 'I have... / Do you have...?'.",
        ["Every evening, Mai packs her blue school bag neatly for tomorrow.", "Inside her green pencil case, she keeps two sharp pencils, a clean eraser, and a long ruler.", "Having tidy school things ready saves time in the morning!"],
        [("I have a blue ruler.", "Mình có một cây thước xanh."), ("Do you have an eraser?", "Bạn có cục tẩy không?"), ("Yes, I do.", "Có, mình có."), ("Put the book in your bag.", "Cất sách vào cặp nhé.")]
    ),
    "grade3-unit9": (
        ["red", "blue", "yellow", "green", "orange", "purple", "pink", "brown", "black", "white", "grey", "colour", "bright", "crayon", "rainbow", "favourite"],
        "Hỏi đáp màu sắc số ít và số nhiều (What colour is it? / What colour are they?).",
        ["Art class on Tuesday is everyone's favorite hour of the week.", "We mix blue and yellow paint to make bright green, and red with white to make soft pink!", "Look at Ben's crayons—they are red, orange, purple, and brown."],
        [("What colour is it?", "Nó màu gì vậy?"), ("It's bright orange.", "Nó có màu cam tươi."), ("What colour are they?", "Chúng có màu gì?"), ("They're green and yellow.", "Chúng màu xanh lá và vàng.")]
    ),
    "grade3-unit10": (
        ["chess", "football", "badminton", "basketball", "volleyball", "table tennis", "chat", "skip", "hide-and-seek", "break time", "play", "friend", "yard", "fun", "bell", "team"],
        "Hoạt động giờ ra chơi và cấu trúc 'What do you do at break time?'.",
        ["When the recess bell rings at ten, students rush happily into the school yard.", "Some boys play football or basketball, while girls skip rope and play badminton.", "Under the big banyan tree, Minh and Nam play a quiet game of chess."],
        [("What do you do at break time?", "Bạn làm gì vào giờ ra chơi?"), ("I play chess with Nam.", "Mình chơi cờ vua với Nam."), ("They play badminton.", "Các bạn ấy chơi cầu lông."), ("Break time is so fun!", "Giờ ra chơi thật vui!")]
    ),
    "grade3-unit11": (
        ["family", "mother", "father", "brother", "sister", "baby", "grandma", "grandpa", "aunt", "uncle", "cousin", "parent", "photo", "who", "love", "home"],
        "Thành viên gia đình và câu hỏi tuổi người thân (How old is your brother?).",
        ["Here is a warm photo of my family taken during Tet!", "My father is thirty-eight years old, and my mother is thirty-six.", "I have an older sister who is twelve and a playful little brother who is four."],
        [("Who's that?", "Kia là ai vậy?"), ("It's my older sister.", "Đó là chị gái mình."), ("How old is your brother?", "Em trai bạn mấy tuổi?"), ("He's four years old.", "Em ấy bốn tuổi.")]
    ),
    "grade3-unit12": (
        ["doctor", "nurse", "teacher", "driver", "worker", "farmer", "singer", "cook", "pilot", "policeman", "firefighter", "artist", "hospital", "school", "farm", "job"],
        "Nghề nghiệp quanh ta và mẫu câu 'What's his/her job? - He's/She's a...'.",
        ["Every adult in our neighborhood has an important job that helps others.", "Mrs. Lan is a gentle nurse at the town hospital, and Mr. Hung is a careful bus driver.", "In the countryside, my uncle works as a hardworking farmer growing sweet rice."],
        [("What's her job?", "Nghề của cô ấy là gì?"), ("She's a doctor.", "Cô ấy là bác sĩ."), ("Is he a teacher?", "Chú ấy có phải giáo viên không?"), ("No, he's a driver.", "Không, chú ấy là tài xế.")]
    ),
    "grade3-unit13": (
        ["house", "living room", "bedroom", "kitchen", "bathroom", "dining room", "garden", "yard", "door", "window", "roof", "gate", "here", "there", "near", "nice"],
        "Các phòng trong ngôi nhà và hỏi vị trí 'Where's the...? - It's here/there'.",
        ["Come visit our cozy two-story house at the end of Maple Street!", "Downstairs there is a sunny living room, a tidy kitchen, and a dining room.", "Upstairs you can find two quiet bedrooms and a bright bathroom overlooking the garden."],
        [("Where's the kitchen?", "Nhà bếp ở đâu vậy?"), ("It's here, on the first floor.", "Nó ở đây, ở tầng một."), ("There's a lovely garden.", "Có một khu vườn xinh xắn."), ("Come into the living room!", "Mời vào phòng khách nhé!")]
    ),
    "grade3-unit14": (
        ["bed", "desk", "chair", "lamp", "window", "door", "poster", "shelf", "clock", "pillow", "blanket", "mirror", "big", "small", "old", "new"],
        "Đồ vật trong phòng ngủ và miêu tả kích thước - tính chất (big/small, old/new).",
        ["Let me show you around my favorite place—my bedroom!", "There is a big wooden bed near the window and a new white desk for studying.", "On the wall hangs a colorful animal poster, and two small lamps sit on my shelf."],
        [("There's a bed in my room.", "Có một chiếc giường trong phòng mình."), ("There are two chairs.", "Có hai cái ghế."), ("The desk is new.", "Cái bàn học còn mới."), ("My room is small but cozy.", "Phòng mình nhỏ nhưng ấm cúng.")]
    ),
    "grade3-unit15": (
        ["bread", "meat", "chicken", "fish", "egg", "rice", "beans", "milk", "water", "juice", "tea", "soup", "table", "hungry", "thirsty", "please"],
        "Món ăn, đồ uống bên bàn ăn và lời mời lịch sự 'Would you like some...?'.",
        ["Dinner is ready on the family dining table!", "Mom cooks steamed fish, golden eggs, fresh beans, and hot vegetable soup.", "'Would you like some orange juice?' asks Dad. 'Yes, please!' smiles little Lan."],
        [("Would you like some milk?", "Bạn uống chút sữa nhé?"), ("Yes, please!", "Vâng, cho mình xin ạ!"), ("No, thanks.", "Không, cảm ơn bạn."), ("What would you like to eat?", "Bạn muốn ăn gì nào?")]
    ),
    "grade3-unit16": (
        ["pet", "cat", "dog", "bird", "goldfish", "rabbit", "parrot", "turtle", "hamster", "tail", "fur", "wing", "cage", "bowl", "cute", "feed"],
        "Thú cưng đáng yêu và hỏi đáp 'Do you have any pets? / How many...?'.",
        ["Many students in Grade 3 take care of sweet pets at home.", "Lucy has two fluffy white rabbits and three bright orange goldfish in a round glass bowl.", "Minh has a clever green parrot that says 'Hello!' every morning."],
        [("Do you have any pets?", "Bạn có nuôi thú cưng nào không?"), ("Yes, I have two dogs.", "Có, mình nuôi hai chú chó."), ("How many cats do you have?", "Bạn có mấy con mèo?"), ("My parrot is very cute.", "Chú vẹt của mình thật dễ thương.")]
    ),
    "grade3-unit17": (
        ["toy", "car", "bus", "plane", "train", "ship", "doll", "kite", "robot", "teddy bear", "truck", "ball", "puzzle", "blocks", "shelf", "play"],
        "Đồ chơi của chúng mình và câu 'He/She has... / They have...'.",
        ["On rainy Saturdays, cousins gather in the playroom to share toys.", "Nam has three fast racing cars and a silver robot, while Mai has two pretty dolls and a puzzle.", "Building bridges for toy trains keeps everyone smiling for hours!"],
        [("He has two red cars.", "Cậu ấy có hai ô tô đỏ."), ("She has three dolls.", "Bạn ấy có ba con búp bê."), ("They have many toys.", "Các bạn ấy có nhiều đồ chơi."), ("Let's share the puzzle!", "Cùng chơi ghép hình nhé!")]
    ),
    "grade3-unit18": (
        ["read", "write", "draw", "sing", "dance", "listen", "watch", "cook", "clean", "play", "sleep", "homework", "music", "television", "song", "now"],
        "Diễn tả hành động đang diễn ra lúc nói (What are you doing? - I'm V-ing).",
        ["Look at what our family is doing right now on Saturday morning!", "Mom is cooking vegetable soup in the kitchen, and Dad is reading a newspaper.", "I am listening to English songs while my little brother is drawing a dinosaur."],
        [("What are you doing?", "Bạn đang làm gì thế?"), ("I'm reading a comic book.", "Mình đang đọc truyện tranh."), ("She's watching TV.", "Cô ấy đang xem ti vi."), ("He's listening to music.", "Cậu ấy đang nghe nhạc.")]
    ),
    "grade3-unit19": (
        ["park", "cycle", "skate", "skip", "fly a kite", "play badminton", "run", "walk", "picnic", "sun", "breeze", "tree", "grass", "weekend", "healthy", "fun"],
        "Hoạt động ngoài trời và 'What's he/she doing?'.",
        ["Sunday afternoon weather is sunny and breezy—perfect for outdoor activities!", "In the park, Ben is cycling along the paved path and Lucy is skating smoothly.", "Across the green lawn, two brothers are flying a rainbow kite high into the sky."],
        [("What's she doing?", "Bạn ấy đang làm gì vậy?"), ("She's cycling in the park.", "Bạn ấy đang đạp xe ở công viên."), ("He's flying a kite.", "Cậu ấy đang thả diều."), ("Let's play outdoors!", "Cùng ra ngoài trời chơi nào!")]
    ),
    "grade3-unit20": (
        ["elephant", "tiger", "monkey", "peacock", "parrot", "bear", "giraffe", "zebra", "lion", "penguin", "swing", "dance", "climb", "count", "roar", "zoo"],
        "Ngày vui ở sở thú và mô tả con vật đang làm gì (What is the peacock doing?).",
        ["Today Grade 3 visits Green Park Zoo for our nature day!", "Look over there: the colorful peacock is dancing proudly while a grey elephant sprays water.", "Up on the branches, three brown monkeys are swinging from rope to rope!"],
        [("What can you see?", "Bạn nhìn thấy gì?"), ("I can see a peacock.", "Mình thấy một con công."), ("What is the elephant doing?", "Con voi đang làm gì thế?"), ("The monkey is swinging.", "Chú khỉ đang đu cành.")]
    ),
}
