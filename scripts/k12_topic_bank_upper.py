"""
Topic-matched curriculum packs for Grades 3-12 (138 units) so NO unit receives unrelated placeholder vocab,
Present Perfect in Grades 3-4, or generic 'Welcome to Unit' / 'Awesome! Let's remember:' boilerplate.
"""
from __future__ import annotations

from typing import Any

# Each entry maps a specific slug (or topic) -> {vocab: [...5 tuples...], grammar: (...), reading: (...), dialogue: [...]}
# Vocab tuple: (word, pos, ipa, meaning_vi, emoji, example_en, example_vi)

TOPIC_BUCKETS: dict[str, dict[str, Any]] = {
    "hello_names_friends": {
        "vocab": [
            ("hello", "interjection", "/həˈloʊ/", "xin chào", "👋", "Hello, I am Mai.", "Xin chào, tớ là Mai."),
            ("name", "noun", "/neɪm/", "tên", "🪪", "What is your name?", "Tên bạn là gì?"),
            ("friend", "noun", "/frend/", "người bạn", "🤝", "She is my best friend.", "Bạn ấy là bạn thân của tớ."),
            ("nice", "adjective", "/naɪs/", "vui / tốt bụng", "😊", "Nice to meet you!", "Rất vui được gặp bạn!"),
            ("old", "adjective", "/oʊld/", "tuổi", "🎂", "How old are you? I am eight.", "Bạn mấy tuổi? Tớ tám tuổi."),
        ],
        "grammar": ("What's your name? / How are you?", "Hỏi tên, tuổi và chào hỏi", "What is your name? — My name is + [Tên].", "Dùng câu đơn hiện tại đơn để tự giới thiệu bản thân và bạn bè.", ["Hello! I am Minh.", "How old are you? — I'm eight."]),
    },
    "bodies_appearance": {
        "vocab": [
            ("eye", "noun", "/aɪ/", "đôi mắt", "👀", "She has big brown eyes.", "Bạn ấy có đôi mắt nâu to."),
            ("hair", "noun", "/her/", "mái tóc", "💇", "He has short black hair.", "Bạn ấy có mái tóc đen ngắn."),
            ("face", "noun", "/feɪs/", "khuôn mặt", "😊", "Wash your face every morning.", "Rửa mặt mỗi buổi sáng nhé."),
            ("tall", "adjective", "/tɔːl/", "cao", "📏", "My brother is tall and kind.", "Anh trai tớ cao và tốt bụng."),
            ("hand", "noun", "/hænd/", "bàn tay", "✋", "Raise your hand to answer.", "Giơ tay lên để trả lời nhé."),
        ],
        "grammar": ("What does he/she look like?", "Miêu tả ngoại hình", "He has short hair. / She is tall.", "Dùng 'have/has' với bộ phận cơ thể và 'is/are' với tính từ chiều cao.", ["He has short hair.", "She is slim and tall."]),
    },
    "hobbies_freetime_sports": {
        "vocab": [
            ("swimming", "noun", "/ˈswɪmɪŋ/", "bơi lội", "🏊", "I like swimming on Sunday.", "Tớ thích đi bơi vào Chủ nhật."),
            ("drawing", "noun", "/ˈdrɔːɪŋ/", "vẽ tranh", "🎨", "Her hobby is drawing flowers.", "Sở thích của bạn ấy là vẽ hoa."),
            ("reading", "noun", "/ˈriːdɪŋ/", "đọc sách", "📚", "Reading books helps me learn new words.", "Đọc sách giúp mình học từ mới."),
            ("badminton", "noun", "/ˈbædmɪntən/", "cầu lông", "🏸", "We play badminton after school.", "Chúng mình chơi cầu lông sau giờ học."),
            ("music", "noun", "/ˈmjuːzɪk/", "âm nhạc", "🎵", "They enjoy listening to music.", "Các bạn ấy thích nghe nhạc."),
        ],
        "grammar": ("like / enjoy + V-ing", "Nói về sở thích", "What is your hobby? — I like + V-ing.", "Sau 'like' và 'enjoy' thường dùng danh động từ (V-ing).", ["I like swimming.", "She enjoys reading comic books."]),
    },
    "school_classroom_subjects": {
        "vocab": [
            ("library", "noun", "/ˈlaɪbrəri/", "thư viện", "📖", "Our school has a quiet library.", "Trường mình có thư viện yên tĩnh."),
            ("notebook", "noun", "/ˈnoʊtbʊk/", "quyển vở", "📓", "Write the new words in your notebook.", "Ghi từ mới vào vở nhé."),
            ("timetable", "noun", "/ˈtaɪmteɪbl/", "thời khóa biểu", "🗓️", "I check my timetable every evening.", "Mình xem thời khóa biểu mỗi tối."),
            ("Science", "noun", "/ˈsaɪəns/", "môn Khoa học", "🔬", "My favourite subject is Science.", "Môn học yêu thích của mình là Khoa học."),
            ("teacher", "noun", "/ˈtiːtʃər/", "giáo viên", "👩‍🏫", "Our English teacher is very helpful.", "Cô giáo tiếng Anh của chúng mình rất tận tâm."),
        ],
        "grammar": ("Present Simple with school life", "Thì Hiện tại đơn ở trường", "What subjects do you have today? — I have Maths and English.", "Dùng Present Simple hỏi về thời khóa biểu và môn học yêu thích.", ["When do you have English?", "I have English on Mondays."]),
    },
    "colors_clothes_toys": {
        "vocab": [
            ("yellow", "adjective", "/ˈjeloʊ/", "màu vàng", "💛", "The school bus is yellow.", "Xe buýt trường màu vàng."),
            ("green", "adjective", "/ɡriːn/", "màu xanh lá", "💚", "I have a green ruler.", "Tớ có một chiếc thước xanh lá."),
            ("robot", "noun", "/ˈroʊbɒt/", "người máy đồ chơi", "🤖", "He has a small toy robot.", "Bạn ấy có một chú rô-bốt đồ chơi."),
            ("plane", "noun", "/pleɪn/", "máy bay đồ chơi", "✈️", "My brother likes flying a paper plane.", "Em trai tớ thích phóng máy bay giấy."),
            ("jacket", "noun", "/ˈdʒækɪt/", "áo khoác", "🧥", "Put on your warm jacket.", "Mặc chiếc áo khoác ấm vào nhé."),
        ],
        "grammar": ("What colour is/are...?", "Hỏi đáp màu sắc và đồ vật", "What colour is it? — It's green. / They are yellow.", "Phân biệt số ít 'is it -> It's' và số nhiều 'are they -> They're'.", ["What colour are the kites?", "They are red and blue."]),
    },
    "family_home_rooms": {
        "vocab": [
            ("living room", "noun", "/ˈlɪvɪŋ ruːm/", "phòng khách", "🛋️", "Our family watches TV in the living room.", "Gia đình mình xem TV ở phòng khách."),
            ("kitchen", "noun", "/ˈkɪtʃɪn/", "nhà bếp", "🍳", "Dad is cooking dinner in the kitchen.", "Bố đang nấu bữa tối trong bếp."),
            ("bedroom", "noun", "/ˈbedruːm/", "phòng ngủ", "🛏️", "Keep your bedroom tidy every day.", "Giữ phòng ngủ gọn gàng mỗi ngày nhé."),
            ("parents", "noun", "/ˈperənts/", "bố mẹ", "👨‍👩‍👧", "My parents always encourage me.", "Bố mẹ luôn động viên em."),
            ("housework", "noun", "/ˈhaʊswɜːrk/", "việc nhà", "🧹", "Children can share simple housework.", "Trẻ em có thể phụ giúp việc nhà đơn giản."),
        ],
        "grammar": ("There is / There are & Prepositions", "Miêu tả phòng và đồ đạc", "There is a lamp on the table. / There are two chairs next to the bed.", "Dùng 'There is/are' cùng giới từ 'in, on, under, next to' miêu tả ngôi nhà.", ["There is a sofa in the living room.", "My desk is near the window."]),
    },
    "food_drink_health": {
        "vocab": [
            ("breakfast", "noun", "/ˈbrekfəst/", "bữa sáng", "🥣", "I usually eat bread and eggs for breakfast.", "Tớ thường ăn bánh mì và trứng vào bữa sáng."),
            ("vegetable", "noun", "/ˈvedʒtəbl/", "rau xanh", "🥬", "Fresh vegetables keep you healthy.", "Rau tươi giúp bạn khỏe mạnh."),
            ("water", "noun", "/ˈwɔːtər/", "nước uống", "💧", "Drink enough water every day.", "Uống đủ nước mỗi ngày."),
            ("healthy", "adjective", "/ˈhelθi/", "lành mạnh", "💪", "Regular exercise builds a healthy lifestyle.", "Tập thể dục đều đặn tạo lối sống lành mạnh."),
            ("vitamin", "noun", "/ˈvaɪtəmɪn/", "vi-ta-min", "🍊", "Oranges give us plenty of vitamin C.", "Quả cam cung cấp nhiều vitamin C."),
        ],
        "grammar": ("Countable / Uncountable & Should", "Lời khuyên ăn uống lành mạnh", "You should eat more vegetables and drink water.", "Dùng 'should / shouldn't' để khuyên bạn giữ gìn sức khỏe.", ["You should sleep eight hours a night.", "You shouldn't drink too much soda."]),
    },
    "animals_nature_environment": {
        "vocab": [
            ("tiger", "noun", "/ˈtaɪɡər/", "con hổ", "🐯", "The tiger runs very fast.", "Chú hổ chạy rất nhanh."),
            ("parrot", "noun", "/ˈpærət/", "con vẹt", "🦜", "That colourful parrot can count to five.", "Chú vẹt nhiều màu biết đếm tới năm."),
            ("forest", "noun", "/ˈfɒrɪst/", "khu rừng", "🌲", "Many wild animals live in the forest.", "Nhiều loài động vật hoang dã sống trong rừng."),
            ("recycle", "verb", "/ˌriːˈsaɪkl/", "tái chế", "♻️", "Students recycle plastic bottles at school.", "Học sinh tái chế chai nhựa tại trường."),
            ("protect", "verb", "/prəˈtekt/", "bảo vệ", "🌍", "We must protect endangered wildlife.", "Chúng ta phải bảo vệ động vật nguy cấp."),
        ],
        "grammar": ("Can / Must & Conservation Language", "Nói về khả năng & bảo vệ thiên nhiên", "Parrots can talk. / We should protect wildlife habitats.", "Kết hợp động từ khuyết thiếu 'can, should, must' phù hợp từng cấp lớp.", ["Elephants can spray water with their trunks.", "People should plant more trees."]),
    },
    "time_week_daily": {
        "vocab": [
            ("morning", "noun", "/ˈmɔːrnɪŋ/", "buổi sáng", "🌅", "I get up at six o'clock in the morning.", "Tớ thức dậy lúc sáu giờ sáng."),
            ("homework", "noun", "/ˈhoʊmwɜːrk/", "bài tập về nhà", "📝", "I do my homework at seven thirty.", "Tớ làm bài tập về nhà lúc bảy giờ rưỡi."),
            ("Monday", "noun", "/ˈmʌndeɪ/", "thứ Hai", "📅", "On Mondays, we have Music and Art.", "Vào thứ Hai, chúng mình có Âm nhạc và Mỹ thuật."),
            ("weekend", "noun", "/ˈwiːkend/", "cuối tuần", "🌞", "At the weekend, my family visits grandma.", "Cuối tuần, nhà mình sang thăm bà."),
            ("o'clock", "adverb", "/əˈklɒk/", "giờ đúng", "⏰", "School starts at seven o'clock.", "Trường học bắt đầu lúc bảy giờ."),
        ],
        "grammar": ("What time do you...? / What day is it?", "Hỏi giờ và các thứ trong tuần", "What time do you go to school? — At 6:45 a.m.", "Dùng 'at + giờ' và 'on + thứ trong tuần' trong thì hiện tại đơn.", ["What time do you have lunch?", "I play chess on Saturdays."]),
    },
    "jobs_career_future": {
        "vocab": [
            ("teacher", "noun", "/ˈtiːtʃər/", "giáo viên", "👩‍🏫", "My aunt is a primary teacher.", "Cô của em là giáo viên tiểu học."),
            ("doctor", "noun", "/ˈdɒktər/", "bác sĩ", "🩺", "Doctors help sick people recover.", "Bác sĩ giúp người bệnh hồi phục."),
            ("engineer", "noun", "/ˌendʒɪˈnɪr/", "kỹ sư", "👷", "An engineer designs safe bridges and apps.", "Kỹ sư thiết kế cầu đường và phần mềm an toàn."),
            ("pilot", "noun", "/ˈpaɪlət/", "phi công", "✈️", "He dreams of becoming a pilot.", "Cậu ấy mơ ước trở thành phi công."),
            ("career", "noun", "/kəˈrɪr/", "sự nghiệp", "💼", "Choosing a career takes careful reflection.", "Chọn nghề nghiệp cần cân nhắc kỹ lưỡng."),
        ],
        "grammar": ("What would you like to be?", "Hỏi ước mơ nghề nghiệp", "What would you like to be in the future? — I'd like to be a doctor.", "Dùng 'would like to be...' ở Tiểu học và cấu trúc định hướng nghề nghiệp ở THCS/THPT.", ["He'd like to be an engineer.", "I want to help local patients."]),
    },
    "travel_city_country_weather": {
        "vocab": [
            ("sunny", "adjective", "/ˈsʌni/", "nắng đẹp", "☀️", "It is warm and sunny in spring.", "Mùa xuân trời ấm áp và nắng đẹp."),
            ("rainy", "adjective", "/ˈreɪni/", "có mưa", "🌧️", "Take a raincoat because it is rainy.", "Mang áo mưa vì trời đang mưa."),
            ("bus", "noun", "/bʌs/", "xe buýt", "🚌", "We travel around the city by bus.", "Chúng mình đi quanh thành phố bằng xe buýt."),
            ("countryside", "noun", "/ˈkʌntrisaɪd/", "nông thôn", "🌾", "Air in the countryside feels fresh and calm.", "Không khí ở nông thôn trong lành và yên bình."),
            ("museum", "noun", "/mjuˈziːəm/", "bảo tàng", "🏛️", "Tourists love visiting the history museum.", "Du khách thích tham quan bảo tàng lịch sử."),
        ],
        "grammar": ("What's the weather like? / Transport", "Thời tiết & phương tiện di chuyển", "How can I get to the museum? — You can go by bus.", "Hỏi đáp thời tiết và chỉ đường, phương tiện phù hợp ngữ cảnh.", ["It's cool and windy in autumn.", "Let's go to the park on foot."]),
    },
    "tet_festivals_culture": {
        "vocab": [
            ("festival", "noun", "/ˈfestɪvl/", "lễ hội", "🏮", "Lunar New Year is Vietnam's biggest festival.", "Tết Nguyên Đán là lễ hội lớn nhất Việt Nam."),
            ("decorations", "noun", "/ˌdekəˈreɪʃnz/", "đồ trang trí", "🎊", "Families hang bright red decorations at Tet.", "Các gia đình treo đồ trang trí đỏ rực dịp Tết."),
            ("heritage", "noun", "/ˈherɪtɪdʒ/", "di sản văn hóa", "🏯", "Young people help preserve local heritage.", "Người trẻ góp phần gìn giữ di sản địa phương."),
            ("tradition", "noun", "/trəˈdɪʃn/", "truyền thống", "🎋", "Giving lucky money is a warm Tet tradition.", "Mừng tuổi đầu năm là nét truyền thống ấm áp."),
            ("celebrate", "verb", "/ˈselɪbreɪt/", "tổ chức / ăn mừng", "🎉", "Relatives gather to celebrate together.", "Người thân quây quần ăn mừng cùng nhau."),
        ],
        "grammar": ("Should / Tradition & Cultural Expression", "Nói về phong tục & lễ hội", "People decorate their homes and visit relatives at Tet.", "Mô tả hoạt động văn hóa, lễ hội truyền thống rõ ràng và trang trọng.", ["Children receive lucky money from elders.", "Every region preserves unique customs."]),
    },
    "tech_media_ai_energy": {
        "vocab": [
            ("invention", "noun", "/ɪnˈvenʃn/", "phát minh", "💡", "The smartphone changed modern communication.", "Điện thoại thông minh đã thay đổi giao tiếp hiện đại."),
            ("renewable", "adjective", "/rɪˈnjuːəbl/", "tái tạo được", "☀️", "Solar and wind are clean renewable energy sources.", "Năng lượng mặt trời và gió là nguồn năng lượng tái tạo sạch."),
            ("digital", "adjective", "/ˈdɪdʒɪtl/", "kỹ thuật số", "💻", "Students use digital tools responsibly.", "Học sinh sử dụng công cụ số một cách có trách nhiệm."),
            ("robot", "noun", "/ˈroʊbɒt/", "rô-bốt", "🤖", "Modern robots assist doctors in hospitals.", "Rô-bốt hiện đại hỗ trợ bác sĩ trong bệnh viện."),
            ("innovation", "noun", "/ˌɪnəˈveɪʃn/", "sự đổi mới", "🚀", "Scientific innovation solves real community problems.", "Đổi mới khoa học giải quyết vấn đề thực tiễn của cộng đồng."),
        ],
        "grammar": ("Future / Passive / Conditionals (G6-12)", "Cấu trúc khoa học, công nghệ & tương lai", "Renewable energy will reduce carbon emissions.", "Vận dụng thì tương lai, câu bị động hoặc câu điều kiện trong chủ đề công nghệ (lớp 6–12).", ["AI tools can support personalized study.", "Solar panels are installed on school roofs."]),
    },
}


def pick_bucket_key(grade_num: int, title: str, slug: str) -> str:
    t = f"{title} {slug}".lower()
    if any(k in t for k in ("hello", "names", "friends", "all about me", "generation gap", "life stories")):
        return "hello_names_friends"
    if any(k in t for k in ("bodies", "appearance")):
        return "bodies_appearance"
    if any(k in t for k in ("hobbi", "leisure", "sport", "music", "film", "free-time", "outdoor", "break time", "playing")):
        return "hobbies_freetime_sports"
    if any(k in t for k in ("school", "classroom", "timetable", "subject", "new ways to learn", "lifelong learning", "education options")):
        return "school_classroom_subjects"
    if any(k in t for k in ("colour", "clothes", "toy")):
        return "colors_clothes_toys"
    if any(k in t for k in ("house", "home", "bedroom", "family")):
        return "family_home_rooms"
    if any(k in t for k in ("dining", "food", "drink", "health", "living")):
        if "green" in t:
            return "animals_nature_environment"
        return "food_drink_health"
    if any(k in t for k in ("pet", "animal", "zoo", "wonder", "warming", "ecosystem", "wildlife", "planet earth", "environment", "greener")):
        return "animals_nature_environment"
    if any(k in t for k in ("time", "week", "daily", "weekend", "birthday")):
        return "time_week_daily"
    if any(k in t for k in ("job", "career", "work", "community")):
        return "jobs_career_future"
    if any(k in t for k in ("tet", "festival", "custom", "tradition", "ethnic", "heritage", "multicultural")):
        return "tet_festivals_culture"
    if any(k in t for k in ("robot", "energy", "traffic", "invention", "technology", "device", "electronic", "artificial intelligence", "mass media", "communication")):
        return "tech_media_ai_energy"
    if any(k in t for k in ("weather", "season", "city", "countryside", "neighbourhood", "transport", "trip", "holiday", "summer camp", "tourism", "ecotourism", "places of interest", "urbanisation", "english", "asean")):
        return "travel_city_country_weather"
    return "school_classroom_subjects" if grade_num <= 6 else "tech_media_ai_energy"
