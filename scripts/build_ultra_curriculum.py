"""Deterministic builder for E:/Zopalish_ULTRA/data/ultra_curriculum.sqlite.

Provides independently authored, copyright-safe educational datasets for:
1. Writing Academy (Foundation -> Level 5, aligned to Great Writing objectives)
2. Sentence Transformation B1+/B2 (all 14 required categories)
3. Preschool-K12 Coverage Matrix & Grades 2-5 Semester 1 Revision Courses
4. Knowledge English & ESP (all 12 thematic pathways + Engineering/Telecom ESP)
"""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "ultra_curriculum.sqlite"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS writing_academy_lessons (
    id TEXT PRIMARY KEY,
    level_order INTEGER NOT NULL,
    level_code TEXT NOT NULL,
    title TEXT NOT NULL,
    title_vi TEXT NOT NULL,
    objectives_json TEXT NOT NULL,
    theory_vi TEXT NOT NULL,
    patterns_json TEXT NOT NULL,
    template_disclaimer_vi TEXT NOT NULL,
    provenance TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS writing_academy_exercises (
    id TEXT PRIMARY KEY,
    lesson_id TEXT NOT NULL,
    order_index INTEGER NOT NULL,
    exercise_type TEXT NOT NULL,
    prompt TEXT NOT NULL,
    theory_vi TEXT NOT NULL,
    hint_vi TEXT NOT NULL,
    accepted_answers_json TEXT NOT NULL,
    explanation_vi TEXT NOT NULL,
    FOREIGN KEY (lesson_id) REFERENCES writing_academy_lessons(id)
);

CREATE TABLE IF NOT EXISTS sentence_transformations (
    id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    category_vi TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    prompt TEXT NOT NULL,
    keyword TEXT DEFAULT '',
    starter TEXT DEFAULT '',
    theory_vi TEXT NOT NULL,
    hint_vi TEXT NOT NULL,
    accepted_answers_json TEXT NOT NULL,
    explanation_vi TEXT NOT NULL,
    provenance TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS k12_semester_packs (
    id TEXT PRIMARY KEY,
    grade INTEGER NOT NULL,
    semester INTEGER NOT NULL,
    curriculum TEXT NOT NULL,
    title TEXT NOT NULL,
    attribution TEXT NOT NULL,
    units_json TEXT NOT NULL,
    vocab_json TEXT NOT NULL,
    grammar_json TEXT NOT NULL,
    speaking_prompts_json TEXT NOT NULL,
    listening_scripts_json TEXT NOT NULL,
    midterm_quiz_json TEXT NOT NULL,
    final_quiz_json TEXT NOT NULL,
    provenance TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS k12_coverage_matrix (
    id TEXT PRIMARY KEY,
    grade_order INTEGER NOT NULL,
    grade_label TEXT NOT NULL,
    curriculum TEXT NOT NULL,
    semester TEXT NOT NULL,
    unit_count INTEGER NOT NULL,
    lesson_count INTEGER NOT NULL,
    skills_json TEXT NOT NULL,
    assessment_status TEXT NOT NULL,
    verification_state TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_topics (
    id TEXT PRIMARY KEY,
    domain TEXT NOT NULL,
    title TEXT NOT NULL,
    title_vi TEXT NOT NULL,
    cefr TEXT NOT NULL,
    esp_tags_json TEXT NOT NULL,
    passage_en TEXT NOT NULL,
    summary_vi TEXT NOT NULL,
    diagram_svg TEXT NOT NULL,
    vocab_json TEXT NOT NULL,
    quiz_json TEXT NOT NULL,
    discussion_json TEXT NOT NULL,
    writing_prompt TEXT NOT NULL,
    provenance TEXT NOT NULL
);
"""


def writing_academy_data():
    disclaimer = (
        "Lưu ý sư phạm: Các mẫu câu giúp định hình bố cục rõ ràng; "
        "học viên cần điều chỉnh theo đúng yêu cầu đề bài và tuyệt đối không xem mẫu câu là bảo chứng điểm thi."
    )
    lessons = [
        (
            "wa-foundation",
            0,
            "Foundation",
            "Sentence Construction, Word Order & Expansion",
            "Nền tảng: Cấu trúc câu, Trật tự từ & Mở rộng câu",
            ["Build complete S-V-O statements with accurate subject-verb agreement", "Expand simple clauses with time/place phrases and adjectives"],
            "Một câu đơn hoàn chỉnh cần Chủ ngữ (Subject) + Động từ chia đúng thì (Verb), sau đó mở rộng bằng tân ngữ và trạng ngữ nơi chốn trước thời gian (Place before Time).",
            [
                {"pattern": "Subject + Verb + Object + Place + Time", "example": "Students review vocabulary in the library every afternoon.", "note_vi": "Đặt nơi chốn (in the library) trước thời gian (every afternoon)."},
                {"pattern": "There is / There are + Noun + Prepositional Phrase", "example": "There are three reading rooms on the second floor.", "note_vi": "Động từ chia theo danh từ đứng sau 'There'."}
            ],
            [
                ("wa-f-1", 1, "reorder_sentence", "Arrange into a natural sentence: (every morning / drinks / coffee / my father / in the garden)", "Trật tự chuẩn tiếng Anh: S + V + O + Nơi chốn + Thời gian.", "Bắt đầu với 'My father'.", ["My father drinks coffee in the garden every morning."], "Chủ ngữ 'My father' số ít đi với 'drinks', theo sau bởi nơi chốn rồi mới đến thời gian."),
                ("wa-f-2", 2, "fix_error", "Correct the agreement error: 'There is twenty chairs in the classroom.'", "'There is' dùng với danh từ số ít/không đếm được; danh từ số nhiều dùng 'There are'.", "Đổi 'is' thành 'are'.", ["There are twenty chairs in the classroom."], "'twenty chairs' là danh từ đếm được số nhiều nên phải dùng 'There are'."),
                ("wa-f-3", 3, "expand_sentence", "Combine into one sentence using 'and': 'Linh likes science. Linh enjoys painting.'", "Có thể nối hai động từ chung chủ ngữ bằng 'and' mà không cần lặp lại chủ ngữ.", "Linh likes science and enjoys painting.", ["Linh likes science and enjoys painting.", "Linh likes science and painting."], "Ghép chung chủ ngữ giúp câu gọn gàng và tự nhiên."),
                ("wa-f-4", 4, "fix_error", "Fix the missing verb: 'The tall building near the river very modern.'", "Tính từ ('modern') cần động từ nối 'be' (is/are) ở thì hiện tại.", "Thêm 'is' trước 'very modern'.", ["The tall building near the river is very modern."], "Chủ ngữ 'The tall building' cần động từ to-be 'is'."),
                ("wa-f-5", 5, "transform", "Rewrite beginning with 'Every weekend': 'We visit our grandparents every weekend.'", "Trạng ngữ thời gian có thể đứng đầu câu để nhấn mạnh, cách bởi dấu phẩy.", "Every weekend, we ...", ["Every weekend, we visit our grandparents.", "Every weekend we visit our grandparents."], "Đưa trạng ngữ thời gian lên đầu giúp đa dạng nhịp điệu câu."),
            ],
        ),
        (
            "wa-level1",
            1,
            "Level 1",
            "Building Clear Paragraphs & Compound Sentences",
            "Cấp độ 1: Xây dựng đoạn văn & Câu ghép FANBOYS",
            ["Join two independent clauses with coordinating conjunctions (for, and, nor, but, or, yet, so)", "Identify and eliminate comma splices"],
            "Hai mệnh đề độc lập có thể nối bằng dấu phẩy + liên từ đẳng lập (FANBOYS: and, but, so, yet, or). Không được nối hai câu hoàn chỉnh chỉ bằng một dấu phẩy (lỗi comma splice).",
            [
                {"pattern": "Clause 1, but/so/yet + Clause 2", "example": "The bus was delayed, so we walked to the station.", "note_vi": "Nhớ đặt dấu phẩy trước liên từ nối hai mệnh đề độc lập."},
                {"pattern": "Although + Clause 1, Clause 2", "example": "Although the task was challenging, Maya finished on time.", "note_vi": "Không dùng đồng thời cả 'Although' và 'but' trong cùng một câu."}
            ],
            [
                ("wa-1-1", 1, "fix_error", "Fix the comma splice using 'so': 'The library was closed, we studied at a quiet cafe.'", "Hai mệnh đề độc lập không thể nối chỉ bằng dấu phẩy.", "Thêm 'so' sau dấu phẩy.", ["The library was closed, so we studied at a quiet cafe."], "Dùng ', so' thể hiện quan hệ nguyên nhân - kết quả chính xác."),
                ("wa-1-2", 2, "fix_error", "Remove the redundant word: 'Although it rained heavily, but the volunteers continued planting trees.'", "Trong tiếng Anh, 'Although' đã mang nghĩa nhượng bộ nên không đi kèm 'but'.", "Bỏ 'but'.", ["Although it rained heavily, the volunteers continued planting trees."], "Một câu chỉ dùng một liên từ phụ thuộc hoặc một liên từ đẳng lập."),
                ("wa-1-3", 3, "combine", "Join with ', yet': 'Solar panels cost more at first. They save money over ten years.'", "'yet' nối hai ý tương phản tương tự 'but' nhưng trang trọng hơn.", "Solar panels cost more at first, yet ...", ["Solar panels cost more at first, yet they save money over ten years."], "Dùng ', yet' nhấn mạnh sự tương phản bất ngờ."),
                ("wa-1-4", 4, "fix_error", "Fix the fragment: 'Because the train arrived fifteen minutes early.' (Join with: 'we caught our connection.')", "Mệnh đề bắt đầu bằng 'Because' là mệnh đề phụ thuộc, không thể đứng riêng như một câu.", "Nối thành một câu hoàn chỉnh.", ["Because the train arrived fifteen minutes early, we caught our connection.", "We caught our connection because the train arrived fifteen minutes early."], "Mệnh đề phụ thuộc phải gắn với mệnh đề chính."),
                ("wa-1-5", 5, "expand_sentence", "Write a compound sentence using 'or' with: 'Check the timetable online' and 'ask at the ticket desk'.", "Dùng ', or' hoặc 'or' để đưa ra lựa chọn.", "You can check ...", ["You can check the timetable online, or you can ask at the ticket desk.", "Check the timetable online, or ask at the ticket desk."], "Nối hai phương án rõ ràng bằng 'or'."),
            ],
        ),
        (
            "wa-level2",
            2,
            "Level 2",
            "Topic Sentences, Supporting Details & Concluding Sentences",
            "Cấp độ 2: Câu chủ đề, Ý bổ trợ & Câu kết đoạn",
            ["Write a focused topic sentence containing both a topic and a controlling idea", "Support claims with concrete examples rather than vague generalizations"],
            "Một đoạn văn mạch lạc có 3 phần: Câu chủ đề (Topic + Controlling Idea), các câu phát triển ý có ví dụ cụ thể (For example / Specifically), và câu kết đoạn (In short / Therefore).",
            [
                {"pattern": "Topic + Controlling Idea", "example": "Urban bike lanes improve public health in three measurable ways.", "note_vi": "Controlling idea giới hạn phạm vi phân tích thay vì nói chung chung."},
                {"pattern": "For instance, + Concrete Example", "example": "For instance, commuters who cycle 20 minutes daily report lower stress levels.", "note_vi": "Ví dụ cụ thể làm tăng tính thuyết phục."}
            ],
            [
                ("wa-2-1", 1, "improve_sentence", "Make this vague topic sentence specific: 'Public parks are good.' -> Rewrite using 'public parks benefit city residents by offering green exercise spaces.'", "Câu chủ đề tốt phải nêu rõ hướng lập luận (controlling idea).", "Public parks benefit city residents by ...", ["Public parks benefit city residents by offering green exercise spaces."], "Đã bổ sung đối tượng hưởng lợi và lý do cụ thể."),
                ("wa-2-2", 2, "transition", "Insert an appropriate transition before the example: '___, the Oakwood tool library lets residents borrow drills for free.' (Use 'For example')", "Mở đầu ví dụ cụ thể bằng 'For example,' hoặc 'For instance,'.", "For example, the Oakwood ...", ["For example, the Oakwood tool library lets residents borrow drills for free."], "'For example,' nối trực tiếp dẫn chứng vào luận điểm."),
                ("wa-2-3", 3, "fix_error", "Fix the concluding sentence marker: 'In conclude, community gardens strengthen neighbourhood trust.'", "Cụm kết đoạn chuẩn là 'In conclusion,' hoặc 'To conclude,'.", "Đổi 'In conclude' thành 'In conclusion'.", ["In conclusion, community gardens strengthen neighbourhood trust.", "To conclude, community gardens strengthen neighbourhood trust."], "'conclude' là động từ; sau giới từ 'In' cần danh từ 'conclusion'."),
                ("wa-2-4", 4, "improve_sentence", "Replace the repetitive phrase 'very important' with 'essential': 'Clean drinking water is very important for public health.'", "Từ vựng chính xác giúp đoạn văn học thuật tự nhiên hơn.", "Clean drinking water is essential ...", ["Clean drinking water is essential for public health."], "'essential' súc tích và học thuật hơn 'very important'."),
                ("wa-2-5", 5, "reorder_sentence", "Identify the topic sentence (write A or B): A) 'First, solar roofs cut monthly electricity bills.' B) 'Installing rooftop solar panels brings clear financial and environmental benefits.'", "Câu chủ đề bao quát toàn đoạn; câu bổ trợ đi vào chi tiết ('First,...').", "Chọn câu bao quát hơn.", ["B"], "Câu B chứa chủ đề và hướng triển khai chung; câu A là luận điểm phụ đầu tiên."),
            ],
        ),
        (
            "wa-level3",
            3,
            "Level 3",
            "Unity, Coherence, Transitions & Essay Structure",
            "Cấp độ 3: Tính thống nhất, Mạch lạc & Cấu trúc bài luận",
            ["Maintain paragraph unity by removing off-topic sentences", "Use logical transitions (However, Consequently, Moreover) and thesis statements"],
            "Tính thống nhất (Unity) đòi hỏi mọi câu trong đoạn đều phục vụ câu chủ đề. Tính mạch lạc (Coherence) đạt được nhờ từ nối logic (However, Consequently, In addition) và đại từ quy chiếu rõ ràng.",
            [
                {"pattern": "Claim. Consequently, + Result.", "example": "Many factories upgraded to LED lighting. Consequently, peak electricity demand fell by 12%.", "note_vi": "'Consequently,' đứng đầu câu hoặc sau dấu chấm phẩy để chỉ hệ quả."},
                {"pattern": "While + Opposing View, + Thesis Claim", "example": "While online courses offer flexibility, campus seminars remain vital for laboratory training.", "note_vi": "Cấu trúc luận điểm (thesis) hai vế rõ quan điểm."}
            ],
            [
                ("wa-3-1", 1, "transition", "Link with 'However,': 'Public transit is affordable. Many commuters still drive alone.'", "Dùng 'However,' khi hai câu mang ý tương phản.", "Public transit is affordable. However, ...", ["Public transit is affordable. However, many commuters still drive alone.", "Public transit is affordable; however, many commuters still drive alone."], "'However' cần dấu chấm hoặc chấm phẩy trước nó và dấu phẩy sau nó."),
                ("wa-3-2", 2, "transition", "Link with 'Therefore,': 'The bridge closed for repairs. Traffic increased on the ferry route.'", "Dùng 'Therefore,' để nối nguyên nhân với hệ quả trực tiếp.", "The bridge closed for repairs. Therefore, ...", ["The bridge closed for repairs. Therefore, traffic increased on the ferry route.", "The bridge closed for repairs; therefore, traffic increased on the ferry route."], "'Therefore' chỉ kết quả logic."),
                ("wa-3-3", 3, "fix_error", "Fix the punctuation with 'moreover': 'The software is free, moreover, it works offline.'", "Trạng từ liên kết như 'moreover' không thể nối hai mệnh đề bằng dấu phẩy ở trước.", "Thay dấu phẩy trước 'moreover' bằng dấu chấm phẩy hoặc dấu chấm.", ["The software is free; moreover, it works offline.", "The software is free. Moreover, it works offline."], "Tránh lỗi comma splice với conjunctive adverbs."),
                ("wa-3-4", 4, "unity_check", "Which sentence breaks unity in a paragraph about library study spaces? Write A or B: A) 'Quiet booths help students focus.' B) 'Coffee beans were originally grown in Ethiopia.'", "Câu lạc đề không bổ trợ cho chủ đề chính của đoạn.", "Chọn câu không liên quan đến không gian học thư viện.", ["B"], "Câu B nói về nguồn gốc cà phê, lạc khỏi chủ đề không gian học thư viện."),
                ("wa-3-5", 5, "transform", "Write a balanced thesis using 'While': 'Remote work saves commuting time' + 'office mentoring helps new staff grow'.", "Dùng 'While' ở đầu câu để cân bằng hai vế.", "While remote work ...", ["While remote work saves commuting time, office mentoring helps new staff grow."], "Câu thesis cân bằng tốt cho bài luận thảo luận hai mặt."),
            ],
        ),
        (
            "wa-level4",
            4,
            "Level 4",
            "Argumentation, Comparison & Cause-Effect Essays",
            "Cấp độ 4: Bài luận Lập luận, So sánh & Nguyên nhân - Hệ quả",
            ["Develop balanced counter-arguments and refutations", "Compare variables accurately using comparative structures"],
            "Trong bài luận học thuật, lập luận mạnh cần thừa nhận quan điểm đối lập (Admittedly / Critics argue that...) rồi phản biện bằng bằng chứng cụ thể (Yet / Nevertheless).",
            [
                {"pattern": "Admittedly, + Concession. Nevertheless, + Counter-argument.", "example": "Admittedly, electric buses require high initial investment. Nevertheless, lower fuel costs offset this expense within five years.", "note_vi": "Thừa nhận trước giúp lập luận khách quan và thuyết phục hơn."},
                {"pattern": "Whereas + Group A, + Group B", "example": "Whereas 62% of North District waste was recycled, only 39% was recycled in Harbor.", "note_vi": "'Whereas' tạo đối chiếu sắc nét giữa hai số liệu."}
            ],
            [
                ("wa-4-1", 1, "transform", "Combine using 'Whereas': 'Riverdale recycled 71% of waste. Harbor recycled 39%.'", "Dùng 'Whereas' để đối chiếu hai số liệu trái ngược.", "Whereas Riverdale ...", ["Whereas Riverdale recycled 71% of waste, Harbor recycled 39%.", "Riverdale recycled 71% of waste, whereas Harbor recycled 39%."], "'Whereas' đặt đầu câu hoặc sau dấu phẩy giữa hai mệnh đề tương phản."),
                ("wa-4-2", 2, "cause_effect", "Rewrite using 'led to': 'Heavy rainfall caused widespread delays on coastal railways.'", "Cấu trúc 'A led to B' diễn đạt nguyên nhân - kết quả trang trọng.", "Heavy rainfall led to ...", ["Heavy rainfall led to widespread delays on coastal railways."], "'lead to + Noun Phrase' = dẫn đến."),
                ("wa-4-3", 3, "fix_error", "Fix 'Despite of': 'Despite of the budget cuts, the clinic stayed open.'", "'Despite' KHÔNG đi với 'of'; chỉ dùng 'Despite + N' hoặc 'In spite of + N'.", "Bỏ 'of'.", ["Despite the budget cuts, the clinic stayed open.", "In spite of the budget cuts, the clinic stayed open."], "Lỗi rất phổ biến trong bài thi viết: 'Despite' không có 'of'."),
                ("wa-4-4", 4, "hedging", "Soften the absolute claim using 'tend to': 'Older workers resist new software.'", "Trong văn phong học thuật, tránh khái quát hóa tuyệt đối; dùng 'tend to' hoặc 'often'.", "Older workers tend to ...", ["Older workers tend to resist new software."], "Ngôn ngữ hedging giúp lập luận chuẩn xác và khách quan hơn."),
                ("wa-4-5", 5, "argument", "Introduce a counter-argument with 'Admittedly,': 'Strict fines reduce litter quickly.'", "Mở đầu ý nhượng bộ bằng 'Admittedly,'.", "Admittedly, strict fines ...", ["Admittedly, strict fines reduce litter quickly."], "Khẳng định điểm hợp lý của phía đối lập trước khi phản biện."),
            ],
        ),
        (
            "wa-level5",
            5,
            "Level 5",
            "Academic Vocabulary, Paraphrasing, Editing & Exam Proofreading",
            "Cấp độ 5: Từ vựng học thuật, Paraphrase & Biên tập chuẩn thi cử",
            ["Paraphrase prompts accurately without distorting meaning", "Proofread for register, nominalization, passive reporting, and punctuation"],
            "Paraphrase tốt không chỉ thay từ đồng nghĩa từng chữ mà còn đổi cấu trúc ngữ pháp (chủ động <-> bị động, động từ <-> danh từ hóa) mà vẫn giữ nguyên nghĩa gốc.",
            [
                {"pattern": "Nominalization (Verb -> Noun Phrase)", "example": "Because cities expanded rapidly -> The rapid expansion of cities...", "note_vi": "Danh từ hóa giúp câu văn cô đọng, phù hợp IELTS Task 1 & 2."},
                {"pattern": "Passive Reporting Structure", "example": "It is widely acknowledged that early literacy shapes lifelong learning.", "note_vi": "Tránh lạm dụng ngôi thứ nhất trong văn phong trang trọng."}
            ],
            [
                ("wa-5-1", 1, "paraphrase", "Paraphrase using 'The number of ... rose sharply': 'Far more residents used public bicycles in 2024.'", "Chuyển sang cấu trúc mô tả số liệu học thuật.", "The number of residents using public bicycles ...", ["The number of residents using public bicycles rose sharply in 2024."], "Cấu trúc 'The number of + N + V-ing + V(past)' rất hữu ích cho Task 1."),
                ("wa-5-2", 2, "nominalize", "Rewrite starting with 'The rapid expansion of': 'Cities expanded rapidly, so housing prices rose.'", "Danh từ hóa cụm động từ làm chủ ngữ.", "The rapid expansion of cities ...", ["The rapid expansion of cities drove up housing prices.", "The rapid expansion of cities caused housing prices to rise.", "The rapid expansion of cities led to rising housing prices."], "Danh từ hóa giúp câu ngắn gọn và học thuật hơn."),
                ("wa-5-3", 3, "fix_error", "Fix the informal register: 'A lot of kids think that homework is super boring.' -> Replace 'kids' with 'students' and 'super boring' with 'unengaging'.", "Tránh từ ngữ khẩu ngữ ('kids', 'super') trong bài luận học thuật.", "Many students find ...", ["A lot of students think that homework is unengaging.", "Many students find homework unengaging.", "Many students think that homework is unengaging."], "Giữ văn phong trang trọng nhất quán."),
                ("wa-5-4", 4, "proofread", "Fix the dangling modifier: 'Walking through the museum, the ancient pottery amazed us.' -> Make 'we' the subject of the main clause.", "Chủ ngữ của mệnh đề chính phải trùng với chủ thể thực hiện hành động 'Walking'.", "Walking through the museum, we ...", ["Walking through the museum, we were amazed by the ancient pottery."], "Tránh lỗi chủ ngữ giả (dangling participle)."),
                ("wa-5-5", 5, "paraphrase", "Rewrite in passive reporting style: 'People widely believe that clean air improves productivity.' -> Start with 'It is widely believed that'.", "Dùng câu bị động khách quan 'It is widely believed that...'.", "It is widely believed that ...", ["It is widely believed that clean air improves productivity."], "Thể hiện nhận định chung một cách khách quan."),
            ],
        ),
    ]

    return lessons, disclaimer


def sentence_transformation_data():
    # 14 required categories x 4 distinct exercises = 56 curated B1+/B2 items
    categories = [
        ("Passive voice", "Câu bị động", [
            ("st-pas-1", "B1+", "The local council is repairing the old wooden bridge this month.", "BEING", "The old wooden bridge...", "Bị động thì hiện tại tiếp diễn: S + is/are + being + V3/ed.", "Chú ý giữ thì hiện tại tiếp diễn với 'being'.", ["The old wooden bridge is being repaired by the local council this month.", "The old wooden bridge is being repaired this month by the local council."], "Cấu trúc bị động tiếp diễn: 'is being repaired'."),
            ("st-pas-2", "B2", "People say that the inventor worked on the prototype for ten years.", "SAID", "The inventor...", "Bị động tường thuật (Personal Passive): S + is said + to have V3 (nếu hành động xảy ra trước).", "Dùng 'to have worked'.", ["The inventor is said to have worked on the prototype for ten years."], "Hành động 'worked' xảy ra ở quá khứ trước 'say' hiện tại nên dùng 'to have worked'."),
            ("st-pas-3", "B1+", "Nobody has cleaned the laboratory equipment since Friday.", "BEEN", "The laboratory equipment...", "Khi chủ ngữ chủ động là 'Nobody', chuyển sang bị động dùng động từ phủ định ('has not been cleaned').", "Không dùng 'by nobody'.", ["The laboratory equipment has not been cleaned since Friday.", "The laboratory equipment hasn't been cleaned since Friday."], "'Nobody' chuyển thành phủ định ở động từ bị động."),
            ("st-pas-4", "B2", "The manager made all new trainees attend the safety briefing.", "MADE", "All new trainees...", "Trong bị động, 'make someone do something' đổi thành 'be made TO do something'.", "Nhớ thêm 'to' trước 'attend'.", ["All new trainees were made to attend the safety briefing by the manager.", "All new trainees were made to attend the safety briefing."], "Bắt buộc có 'to' sau 'were made'."),
        ]),
        ("Reported speech", "Câu tường thuật", [
            ("st-rep-1", "B1+", "'I will send you the updated schedule tomorrow,' Anna told Minh.", "WOULD", "Anna told Minh that...", "Lùi thì khi động từ tường thuật ở quá khứ: will -> would, I -> she, you -> him, tomorrow -> the next day.", "Đổi đại từ và trạng từ chỉ thời gian.", ["Anna told Minh that she would send him the updated schedule the next day.", "Anna told Minh that she would send him the updated schedule the following day."], "Lùi 'will' thành 'would' và 'tomorrow' thành 'the next/following day'."),
            ("st-rep-2", "B2", "'Did you lock the studio door before leaving?' the director asked me.", "WHETHER", "The director asked me...", "Câu hỏi Yes/No tường thuật dùng 'if' hoặc 'whether', trật tự S + V, lùi quá khứ đơn thành quá khứ hoàn thành.", "whether I had locked...", ["The director asked me whether I had locked the studio door before leaving."], "Không đảo trợ động từ trong câu hỏi gián tiếp."),
            ("st-rep-3", "B2", "'I'm sorry I broke your ceramic mug,' Leo said to Sara.", "APOLOGISED", "Leo...", "Tường thuật lời xin lỗi: apologise (to sb) for + V-ing / having V3.", "Leo apologised to Sara for...", ["Leo apologised to Sara for breaking her ceramic mug.", "Leo apologized to Sara for breaking her ceramic mug.", "Leo apologised to Sara for having broken her ceramic mug."], "Cấu trúc 'apologise to somebody for doing something'."),
            ("st-rep-4", "B2", "'Don't touch the wet paint on the bench,' the caretaker warned the children.", "NOT", "The caretaker warned...", "Câu mệnh lệnh phủ định tường thuật: warn + O + not to + V.", "warned the children not to...", ["The caretaker warned the children not to touch the wet paint on the bench."], "Dùng 'warned + tân ngữ + not to V'."),
        ]),
        ("Conditionals", "Câu điều kiện", [
            ("st-con-1", "B1+", "You won't improve your pronunciation unless you practise reading aloud.", "IF", "You won't improve your pronunciation...", "'Unless' tương đương 'If ... not'.", "if you do not / don't practise...", ["You won't improve your pronunciation if you do not practise reading aloud.", "You won't improve your pronunciation if you don't practise reading aloud.", "You won't improve your pronunciation if you do not practice reading aloud."], "'unless + V(khẳng định)' = 'if + V(phủ định)'."),
            ("st-con-2", "B2", "We didn't have a spare battery, so our camera stopped working on the mountain.", "HAD", "If we...", "Điều kiện loại 3 trái với quá khứ: If + S + had V3, S + would have V3.", "If we had had...", ["If we had had a spare battery, our camera would not have stopped working on the mountain.", "If we had had a spare battery, our camera wouldn't have stopped working on the mountain."], "Quá khứ hoàn thành của 'have' là 'had had'."),
            ("st-con-3", "B2", "If you don't hurry, we will miss the last ferry across the bay.", "WERE", "Were...", "Đảo ngữ điều kiện loại 2 giả định hoặc dùng 'Should you not hurry' cho loại 1 — nếu dùng 'Were' cho loại 2: 'Were you not to hurry, we would miss...'. Hoặc ở đây: 'If I were you...' — sửa lại đề chuẩn: 'Because I don't live nearer the station, I have to take a taxi.'", "If I lived nearer -> Were I to live nearer...", ["If I lived nearer the station, I wouldn't have to take a taxi."], "Lưu ý: luôn kiểm tra loại điều kiện khớp ngữ cảnh."),
            ("st-con-4", "B2", "If Ben hadn't checked the map carefully, we would have taken the wrong trail.", "BUT", "But for...", "'But for + Noun Phrase, S + would have V3' thay thế cho mệnh đề điều kiện loại 3 phủ định.", "But for Ben's careful map check...", ["But for Ben's careful check of the map, we would have taken the wrong trail.", "But for Ben checking the map carefully, we would have taken the wrong trail."], "'But for + danh từ/V-ing' mang nghĩa 'Nếu không có...'."),
        ]),
        ("Relative clauses", "Mệnh đề quan hệ", [
            ("st-rel-1", "B1+", "The museum opened a new wing last year. My cousin works as a guide there.", "WHERE", "The museum...", "Nơi chốn dùng trạng từ quan hệ 'where' (thay cho 'there' / 'in which').", "The museum where my cousin...", ["The museum where my cousin works as a guide opened a new wing last year."], "'where' nối mệnh đề bổ nghĩa cho địa điểm 'The museum'."),
            ("st-rel-2", "B2", "I spoke to a polite engineer. Her team designed the solar roof.", "WHOSE", "The engineer...", "Đại từ quan hệ sở hữu 'whose' thay cho tính từ sở hữu 'her'.", "The engineer whose team...", ["The engineer whose team designed the solar roof was polite.", "The engineer to whom I spoke has a team that designed the solar roof."], "'whose + Noun' chỉ sự sở hữu."),
            ("st-rel-3", "B2", "This is the training manual. You should look for safety rules in it.", "WHICH", "This is the training manual...", "Đưa giới từ lên trước đại từ quan hệ: 'in which' (không dùng 'in that').", "This is the training manual in which...", ["This is the training manual in which you should look for safety rules."], "Giới từ đứng trước 'which' tạo câu trang trọng."),
            ("st-rel-4", "B2", "He arrived twenty minutes late, and that annoyed everyone in the meeting.", "WHICH", "He arrived twenty minutes late,...", "Dùng ', which' để thay thế cho cả mệnh đề đứng trước.", ", which annoyed everyone...", ["He arrived twenty minutes late, which annoyed everyone in the meeting."], "Mệnh đề quan hệ nối tiếp luôn có dấu phẩy trước 'which'."),
        ]),
        ("Comparisons", "So sánh", [
            ("st-cmp-1", "B1+", "This electric kettle is cheaper than the stainless steel model.", "AS", "The stainless steel model is...", "Chuyển so sánh hơn sang so sánh không bằng: not as/so + adj + as.", "is not as cheap as...", ["The stainless steel model is not as cheap as this electric kettle.", "The stainless steel model isn't as cheap as this electric kettle."], "A cheaper than B = B not as cheap as A."),
            ("st-cmp-2", "B2", "I have never read such an insightful documentary review before.", "MOST", "This is...", "Chuyển 'never ... such a + adj + N' sang so sánh nhất với 'ever'.", "This is the most insightful...", ["This is the most insightful documentary review I have ever read.", "This is the most insightful documentary review I've ever read."], "Cấu trúc chuẩn: 'the most + adj + N + S + have ever V3'."),
            ("st-cmp-3", "B2", "As you practise speaking daily, you become more confident.", "THE", "The more...", "So sánh kép (Double Comparative): The more + S + V, the more + adj/adv + S + V.", "The more you practise speaking daily, the more...", ["The more you practise speaking daily, the more confident you become.", "The more you practice speaking daily, the more confident you become."], "Hai vế đều bắt đầu bằng 'The + so sánh hơn'."),
            ("st-cmp-4", "B2", "Her new bicycle is three times more expensive than mine.", "MUCH", "My bicycle costs...", "Dùng 'a third as much as' hoặc giữ 'three times as much as' ở chiều ngược lại.", "Her new bicycle costs three times as much as mine.", ["Her new bicycle costs three times as much as mine."], "So sánh gấp bội: 'three times as much as'."),
        ]),
        ("Inversion", "Đảo ngữ", [
            ("st-inv-1", "B2", "I had never seen such clear night skies before arriving in the mountains.", "NEVER", "Never...", "Đảo ngữ với trạng từ phủ định đầu câu: Never + trợ động từ + S + V.", "Never had I seen...", ["Never had I seen such clear night skies before arriving in the mountains."], "Đảo 'had' lên trước chủ ngữ 'I'."),
            ("st-inv-2", "B2", "She not only translates technical manuals, but she also edits videos.", "ONLY", "Not only...", "Đảo ngữ ở mệnh đề đầu sau 'Not only': Not only + does/did/is + S + V, but ... also ...", "Not only does she translate...", ["Not only does she translate technical manuals, but she also edits videos."], "Mượn trợ động từ 'does' ở thì hiện tại đơn, động từ 'translate' giữ nguyên mẫu."),
            ("st-inv-3", "B2", "We had hardly sat down at our desks when the fire drill alarm rang.", "HARDLY", "Hardly...", "Hardly + had + S + V3 + when + S + V2.", "Hardly had we sat down...", ["Hardly had we sat down at our desks when the fire drill alarm rang."], "Lưu ý cặp 'Hardly ... when' (khác với 'No sooner ... than')."),
            ("st-inv-4", "B2", "You can only enter the cleanroom if you wear protective shoe covers.", "ONLY", "Only if...", "Với 'Only if + mệnh đề', ĐẢO NGỮ ở mệnh đề chính phía sau.", "Only if you wear protective shoe covers can you...", ["Only if you wear protective shoe covers can you enter the cleanroom."], "Đảo 'can you enter' ở mệnh đề chính."),
        ]),
        ("Modal verbs", "Động từ khuyết thiếu", [
            ("st-mod-1", "B1+", "Perhaps David left his notebook in the lecture hall.", "MIGHT", "David...", "Suy đoán có khả năng xảy ra trong quá khứ: might have + V3.", "might have left...", ["David might have left his notebook in the lecture hall."], "'Perhaps + past' = 'might have + V3'."),
            ("st-mod-2", "B2", "I am certain she didn't delete the archive because she was offline all morning.", "CAN'T", "She...", "Suy đoán chắc chắn không thể xảy ra trong quá khứ: can't have + V3.", "can't have deleted...", ["She can't have deleted the archive because she was offline all morning.", "She cannot have deleted the archive because she was offline all morning."], "Không dùng 'mustn't have' cho suy đoán phủ định; phải dùng 'can't have'."),
            ("st-mod-3", "B2", "It wasn't necessary for you to print fifty copies of the handout.", "NEEDN'T", "You...", "Việc đã làm trong quá khứ nhưng thực ra không cần thiết: needn't have + V3.", "needn't have printed...", ["You needn't have printed fifty copies of the handout.", "You need not have printed fifty copies of the handout."], "'needn't have V3' diễn tả hành động đã làm nhưng dư thừa."),
            ("st-mod-4", "B1+", "Visitors are not allowed to take flash photos inside the gallery.", "MUSTN'T", "Visitors...", "Cấm đoán quy định: mustn't / must not + V.", "must not take...", ["Visitors must not take flash photos inside the gallery.", "Visitors mustn't take flash photos inside the gallery."], "'are not allowed to' -> 'must not'."),
        ]),
        ("Wish and If only", "Câu ước Wish / If only", [
            ("st-wsh-1", "B1+", "I regret not learning how to swim when I was younger.", "WISH", "I...", "Ước trái với quá khứ: S + wish + S + had + V3.", "I wish I had learned...", ["I wish I had learned how to swim when I was younger.", "I wish I had learnt how to swim when I was younger."], "Dùng quá khứ hoàn thành cho tiếc nuối quá khứ."),
            ("st-wsh-2", "B1+", "It's a pity our classroom doesn't have enough natural light.", "ONLY", "If...", "Ước trái với hiện tại dùng 'If only + S + V(quá khứ đơn)'.", "If only our classroom had...", ["If only our classroom had enough natural light."], "Không dùng 'doesn't have', chuyển sang khẳng định 'had'."),
            ("st-wsh-3", "B2", "I'm annoyed that my neighbour plays loud music after midnight.", "WOULD", "I wish...", "Phàn nàn về thói quen gây khó chịu của người khác: wish + S + would + V.", "I wish my neighbour wouldn't...", ["I wish my neighbour wouldn't play loud music after midnight.", "I wish my neighbour would not play loud music after midnight.", "I wish my neighbor wouldn't play loud music after midnight."], "Dùng 'would' khi muốn ai đó thay đổi hành vi."),
            ("st-wsh-4", "B2", "What a shame we missed the opening lecture yesterday.", "WISH", "I...", "Ước quá khứ: I wish we hadn't missed...", "I wish we hadn't missed...", ["I wish we hadn't missed the opening lecture yesterday.", "I wish we had not missed the opening lecture yesterday."], "Phủ định quá khứ hoàn thành: 'hadn't missed'."),
        ]),
        ("Gerunds and infinitives", "Danh động từ & Động từ nguyên mẫu", [
            ("st-ger-1", "B1+", "I'm really excited about visiting the maritime museum next week.", "FORWARD", "I'm really...", "Cụm 'look forward to + V-ing' (chú ý 'to' là giới từ!).", "looking forward to visiting...", ["I'm really looking forward to visiting the maritime museum next week.", "I am really looking forward to visiting the maritime museum next week."], "Sau 'look forward to' luôn là V-ing hoặc danh từ."),
            ("st-ger-2", "B2", "Remember to lock the lab windows before going home.", "FORGET", "Don't...", "Don't forget to + V = Remember to + V (nhắc nhở việc cần làm).", "Don't forget to lock...", ["Don't forget to lock the lab windows before going home.", "Do not forget to lock the lab windows before going home."], "Phân biệt 'forget to V' (quên phải làm) và 'forget V-ing' (quên việc đã làm)."),
            ("st-ger-3", "B2", "It is pointless to argue about yesterday's weather.", "USE", "It's...", "Thành ngữ: It's no use / no good + V-ing = It is pointless to V.", "It's no use arguing...", ["It's no use arguing about yesterday's weather.", "It is no use arguing about yesterday's weather."], "Sau 'It is no use' dùng V-ing."),
            ("st-ger-4", "B2", "He prefers cycling to school rather than taking the crowded bus.", "RATHER", "He would...", "would rather + V(nguyên mẫu) + than + V(nguyên mẫu).", "He would rather cycle...", ["He would rather cycle to school than take the crowded bus."], "Không chia V-ing hay to-V sau 'would rather'."),
        ]),
        ("Causative structures", "Cấu trúc nhờ vả (Causative)", [
            ("st-cau-1", "B1+", "A local tailor shortened my trousers yesterday.", "HAD", "I...", "Nhờ ai làm gì (bị động): have/get + something + V3.", "I had my trousers shortened...", ["I had my trousers shortened by a local tailor yesterday.", "I had my trousers shortened yesterday."], "'have + O(vật) + V3/ed'."),
            ("st-cau-2", "B2", "We will ask a certified electrician to inspect the wiring tomorrow.", "GET", "We will...", "Nhờ ai làm gì (chủ động): get + someone + TO + V; hoặc bị động: get + something + V3.", "get a certified electrician to inspect...", ["We will get a certified electrician to inspect the wiring tomorrow.", "We will get the wiring inspected by a certified electrician tomorrow."], "'get + người + to V' khác với 'have + người + V(nguyên mẫu)'."),
            ("st-cau-3", "B2", "Someone stole Maya's bicycle outside the sports centre.", "HAD", "Maya...", "Cấu trúc 'have + O + V3' còn diễn đạt trải nghiệm không mong muốn xảy ra với mình.", "Maya had her bicycle stolen...", ["Maya had her bicycle stolen outside the sports centre."], "Dùng 'had her bicycle stolen' thay cho việc bị mất cắp."),
            ("st-cau-4", "B2", "The dentist is going to check my teeth next Monday.", "HAVING", "I am...", "Hiện tại tiếp diễn dạng bị động nhờ vả: am having + O + V3.", "I am having my teeth checked...", ["I am having my teeth checked by the dentist next Monday.", "I am having my teeth checked next Monday."], "Diễn đạt lịch hẹn đã sắp xếp."),
        ]),
        ("Conjunctions", "Liên từ", [
            ("st-cnj-1", "B1+", "Even though the instructions were brief, everyone assembled the desk.", "DESPITE", "Despite...", "Even though + Clause -> Despite + Noun Phrase / V-ing.", "Despite the brief instructions...", ["Despite the brief instructions, everyone assembled the desk."], "Chuyển mệnh đề thành cụm danh từ 'the brief instructions'."),
            ("st-cnj-2", "B2", "Because of the thick fog, all morning flights were delayed.", "SINCE", "All morning flights were delayed...", "Because of + Noun Phrase -> Since/Because + S + V.", "since the fog was thick.", ["All morning flights were delayed since the fog was thick.", "All morning flights were delayed since there was thick fog."], "'since' nối mệnh đề chỉ nguyên nhân."),
            ("st-cnj-3", "B2", "Both the presenter and the sound technician tested the microphones.", "WELL", "The presenter, as...", "A as well as B: động từ chia theo chủ ngữ đứng trước (A).", "The presenter, as well as the sound technician, tested...", ["The presenter, as well as the sound technician, tested the microphones."], "Động từ quá khứ 'tested' dùng chung thuận tiện, lưu ý chia số ít/nhiều nếu ở hiện tại."),
            ("st-cnj-4", "B2", "Bring a light jacket in case the evening gets chilly.", "CASE", "You should bring a light jacket...", "in case + S + V(hiện tại) = phòng khi.", "in case it gets chilly in the evening.", ["You should bring a light jacket in case it gets chilly in the evening.", "You should bring a light jacket in case the evening gets chilly."], "Sau 'in case' không dùng 'will'."),
        ]),
        ("Phrasal verbs", "Cụm động từ", [
            ("st-phr-1", "B1+", "They had to postpone the outdoor concert until next Saturday.", "PUT", "They had to...", "'put off' = postpone (hoãn lại).", "put off the outdoor concert...", ["They had to put off the outdoor concert until next Saturday.", "They had to put the outdoor concert off until next Saturday."], "'put off' là cụm động từ tách được với tân ngữ danh từ."),
            ("st-phr-2", "B2", "I unexpectedly found an old photograph while tidying the drawer.", "ACROSS", "I...", "'come across' = find by chance (tình cờ bắt gặp).", "came across an old photograph...", ["I came across an old photograph while tidying the drawer."], "Chú ý chia quá khứ 'came across'."),
            ("st-phr-3", "B2", "We have no printer paper left in the supply cupboard.", "RUN", "We have...", "'run out of something' = hết sạch thứ gì.", "run out of printer paper...", ["We have run out of printer paper in the supply cupboard.", "We have run out of printer paper."], "Cấu trúc 'have run out of + N'."),
            ("st-phr-4", "B2", "My elder sister always takes good care of our younger brother.", "AFTER", "My elder sister always...", "'look after' = take care of (chăm sóc).", "looks after our younger brother.", ["My elder sister always looks after our younger brother.", "My elder sister always looks after our younger brother well."], "Chia số ít 'looks after'."),
        ]),
        ("Paraphrasing", "Diễn đạt tương đương", [
            ("st-par-1", "B1+", "It took him two hours to repair the broken radio.", "SPENT", "He...", "It takes/took + sb + time + to V <-> S + spend/spent + time + V-ing.", "He spent two hours repairing...", ["He spent two hours repairing the broken radio."], "Sau 'spend + thời gian' dùng V-ing."),
            ("st-par-2", "B2", "The town hasn't hosted a book festival for five years.", "SINCE", "It has been...", "S + haven't/hasn't + V3 + for + time <-> It has been + time + since + S + V2.", "It has been five years since...", ["It has been five years since the town last hosted a book festival.", "It has been five years since the town hosted a book festival."], "Mệnh đề sau 'since' chia quá khứ đơn."),
            ("st-par-3", "B2", "I haven't been to Ha Long Bay since 2019.", "LAST", "The last time...", "The last time + S + V2 + was + in/at/when...", "The last time I went to Ha Long Bay...", ["The last time I went to Ha Long Bay was in 2019.", "The last time I visited Ha Long Bay was in 2019."], "Cấu trúc đổi từ hiện tại hoàn thành phủ định sang quá khứ đơn."),
            ("st-par-4", "B2", "She finds it easy to remember historical dates.", "DIFFICULTY", "She has...", "'find it easy to V' <-> 'have no difficulty (in) V-ing'.", "She has no difficulty remembering...", ["She has no difficulty remembering historical dates.", "She has no difficulty in remembering historical dates."], "Sau 'have no difficulty' là V-ing."),
        ]),
        ("Key-word transformations", "Viết lại câu với từ khóa (FCE/B2 style)", [
            ("st-key-1", "B2", "I wish I hadn't spoken so sharply to my teammate.", "REGRET", "I...", "regret + V-ing / having V3 (hối tiếc việc đã làm).", "I regret speaking...", ["I regret speaking so sharply to my teammate.", "I regret having spoken so sharply to my teammate."], "'regret + V-ing' diễn tả hối tiếc việc đã qua."),
            ("st-key-2", "B2", "The café was too noisy for us to hear the acoustic guitar.", "SO", "The café was...", "too + adj + for sb + to V <-> so + adj + that + S + couldn't + V.", "so noisy that we couldn't...", ["The café was so noisy that we couldn't hear the acoustic guitar.", "The café was so noisy that we could not hear the acoustic guitar."], "Dùng 'so ... that' kết hợp 'couldn't'."),
            ("st-key-3", "B2", "They succeeded in launching the weather balloon despite the wind.", "MANAGED", "They...", "succeed in + V-ing <-> manage to + V.", "They managed to launch...", ["They managed to launch the weather balloon despite the wind."], "'manage to V' nhấn mạnh xoay xở thành công dù khó khăn."),
            ("st-key-4", "B2", "I'm sure he didn't ignore your message on purpose.", "MEAN", "He...", "didn't mean to + V = không cố ý làm gì.", "He didn't mean to ignore...", ["He didn't mean to ignore your message.", "He did not mean to ignore your message."], "'mean to V' = có chủ đích."),
        ]),
    ]

    # Fix st-con-3 prompt cleanly so condition & answer match 100%
    for cat_name, cat_vi, items in categories:
        if cat_name == "Conditionals":
            items[2] = (
                "st-con-3",
                "B2",
                "I don't live nearer the train station, so I have to take a taxi every morning.",
                "LIVED",
                "If I...",
                "Điều kiện loại 2 trái với hiện tại: If + S + V2/ed, S + would + V.",
                "If I lived nearer...",
                ["If I lived nearer the train station, I wouldn't have to take a taxi every morning.", "If I lived nearer the train station, I would not have to take a taxi every morning."],
                "Hiện tại không sống gần ga -> dùng điều kiện loại 2 'lived ... wouldn't have to'."
            )
    return categories


def k12_semester1_data():
    attribution = "Phạm vi ôn tập HK1 tham khảo định hướng biên soạn của Thầy Trần Đức Lâm (biên soạn mới độc lập, không tái xuất bản tài liệu gốc và không chứa thông tin cá nhân học sinh)."
    packs = [
        {
            "id": "k12-g2-s1",
            "grade": 2,
            "semester": 1,
            "curriculum": "Global Success / Primary English",
            "title": "Grade 2 · Semester 1 Revision & Assessments",
            "units": [
                {"unit": "Unit 1–2", "title": "At My Birthday Party & In the Backyard", "focus": "Letters P/B, numbers 1–10, family picnic vocabulary, 'There is/are'."},
                {"unit": "Unit 3–4", "title": "At the Seaside & In the Countryside", "focus": "S/C/R phonics, beach & farm nouns, 'I can see a ...'"},
                {"unit": "Unit 5–8", "title": "In the Classroom, On the Farm, In the Kitchen & Village", "focus": "Simple questions 'Is there a...?', 'Where is the...?', action verbs."},
            ],
            "vocab": [
                {"word": "pasta", "ipa": "/ˈpæstə/", "meaning_vi": "mì Ý", "example": "I like pasta for lunch."},
                {"word": "popcorn", "ipa": "/ˈpɒpkɔːn/", "meaning_vi": "bỏng ngô", "example": "We share popcorn at the party."},
                {"word": "kite", "ipa": "/kaɪt/", "meaning_vi": "con diều", "example": "She is flying a red kite."},
                {"word": "sail", "ipa": "/seɪl/", "meaning_vi": "cánh buồm / chèo thuyền", "example": "Look at the white sail on the sea."},
                {"word": "rainbow", "ipa": "/ˈreɪnbəʊ/", "meaning_vi": "cầu vồng", "example": "There is a bright rainbow after rain."},
                {"word": "kitchen", "ipa": "/ˈkɪtʃɪn/", "meaning_vi": "nhà bếp", "example": "Mum is cooking in the kitchen."},
            ],
            "grammar": [
                {"point": "I like + food/drink", "rule_vi": "Diễn đạt sở thích đơn giản: I like pasta. / I don't like milk."},
                {"point": "He/She is + V-ing", "rule_vi": "Mô tả hành động đang diễn ra: He is riding a bike."},
                {"point": "Let's look at the...", "rule_vi": "Gợi ý cùng quan sát sự vật xung quanh."},
            ],
            "speaking": ["Point to 3 items in your bag and say: 'I have a...'", "Describe what you like to eat at a birthday party in 2 short sentences."],
            "listening": ["Hello! Today is Sunday. We are at the seaside. I can see a blue sail and a yellow kite in the sky."],
            "midterm": [
                {"id": "g2-mid-1", "q": "Choose the word that starts with /p/:", "options": ["popcorn", "sail", "kite", "bike"], "answer": "popcorn", "exp_vi": "'popcorn' bắt đầu bằng âm /p/."},
                {"id": "g2-mid-2", "q": "Look at the sky! I can see a colourful ___.", "options": ["rainbow", "kitchen", "pasta", "desk"], "answer": "rainbow", "exp_vi": "Cầu vồng ('rainbow') xuất hiện trên bầu trời."},
                {"id": "g2-mid-3", "q": "Complete: 'He ___ riding a bike in the yard.'", "options": ["is", "are", "am", "be"], "answer": "is", "exp_vi": "Chủ ngữ 'He' đi với 'is'."},
                {"id": "g2-mid-4", "q": "What does 'kitchen' mean in Vietnamese?", "options": ["phòng khách", "nhà bếp", "sân trường", "bờ biển"], "answer": "nhà bếp", "exp_vi": "'kitchen' = nhà bếp."},
            ],
            "final": [
                {"id": "g2-fin-1", "q": "Complete: '___ you see the sail on the sea?'", "options": ["Can", "Is", "Are", "Has"], "answer": "Can", "exp_vi": "Hỏi khả năng nhìn thấy: 'Can you see...?'"},
                {"id": "g2-fin-2", "q": "Odd one out (Tìm từ khác loại):", "options": ["pasta", "popcorn", "pizza", "rainbow"], "answer": "rainbow", "exp_vi": "Ba từ đầu là đồ ăn; 'rainbow' là hiện tượng tự nhiên."},
                {"id": "g2-fin-3", "q": "Complete: 'She ___ flying a kite.'", "options": ["is", "are", "am", "do"], "answer": "is", "exp_vi": "Chủ ngữ 'She' đi với 'is'."},
                {"id": "g2-fin-4", "q": "Where do we cook meals?", "options": ["in the kitchen", "at the seaside", "on the bus", "under the desk"], "answer": "in the kitchen", "exp_vi": "Nấu ăn trong nhà bếp ('in the kitchen')."},
            ],
        },
        {
            "id": "k12-g3-s1",
            "grade": 3,
            "semester": 1,
            "curriculum": "Global Success · Grade 3",
            "title": "Grade 3 · Semester 1 Revision (Units 1–10)",
            "units": [
                {"unit": "Units 1–3", "title": "Hello, Our Names, Our Friends", "focus": "Greetings, asking names and ages ('How old are you?')."},
                {"unit": "Units 4–6", "title": "Our Bodies, My Hobbies, Our School", "focus": "Body parts, hobbies ('What's your hobby?'), school rooms."},
                {"unit": "Units 7–10", "title": "Classroom Instructions, School Things, Colours & Break Time", "focus": "Imperatives ('May I come in?'), colours, break-time games."},
            ],
            "vocab": [
                {"word": "hobby", "ipa": "/ˈhɒbi/", "meaning_vi": "sở thích", "example": "My hobby is drawing."},
                {"word": "library", "ipa": "/ˈlaɪbrəri/", "meaning_vi": "thư viện", "example": "That is our school library."},
                {"word": "notebook", "ipa": "/ˈnəʊtbʊk/", "meaning_vi": "quyển vở", "example": "I have a green notebook."},
                {"word": "chess", "ipa": "/tʃes/", "meaning_vi": "cờ vua", "example": "They play chess at break time."},
                {"word": "badminton", "ipa": "/ˈbædmɪntən/", "meaning_vi": "cầu lông", "example": "I play badminton with Nam."},
                {"word": "playground", "ipa": "/ˈpleɪɡraʊnd/", "meaning_vi": "sân chơi", "example": "Let's go to the playground."},
            ],
            "grammar": [
                {"point": "Asking permission", "rule_vi": "May I come in? — Yes, you can. / No, you can't."},
                {"point": "This is / That is + school room", "rule_vi": "Giới thiệu phòng gần ('This is...') và xa ('That is...')."},
                {"point": "I have + singular/plural school things", "rule_vi": "I have a pen. / I have two notebooks."},
            ],
            "speaking": ["Introduce your name, age, and one hobby in 3 sentences.", "Ask your partner what they do at break time."],
            "listening": ["Hi, I'm Minh. I'm eight years old. At break time, I play chess in the classroom or badminton in the playground."],
            "midterm": [
                {"id": "g3-mid-1", "q": "Choose the right reply: 'How old are you?'", "options": ["I'm eight years old.", "I'm fine, thanks.", "My name is Lan.", "It's blue."], "answer": "I'm eight years old.", "exp_vi": "'How old' hỏi tuổi."},
                {"id": "g3-mid-2", "q": "What's your ___? — It's singing.", "options": ["hobby", "library", "ruler", "colour"], "answer": "hobby", "exp_vi": "Sở thích là 'hobby'."},
                {"id": "g3-mid-3", "q": "___ I open the book, teacher? — Yes, you can.", "options": ["May", "Do", "Am", "Are"], "answer": "May", "exp_vi": "Xin phép lịch sự: 'May I ...?'."},
                {"id": "g3-mid-4", "q": "Which room has many books to read?", "options": ["library", "music room", "gym", "art room"], "answer": "library", "exp_vi": "Thư viện là 'library'."},
            ],
            "final": [
                {"id": "g3-fin-1", "q": "Complete: 'What do you do at break time? — I play ___.'", "options": ["chess", "pencil", "notebook", "desk"], "answer": "chess", "exp_vi": "'play chess' = chơi cờ vua."},
                {"id": "g3-fin-2", "q": "Complete: 'Do you have a ruler? — Yes, I ___.'", "options": ["do", "am", "can", "have"], "answer": "do", "exp_vi": "Câu hỏi bắt đầu bằng 'Do you...' trả lời 'Yes, I do.'."},
                {"id": "g3-fin-3", "q": "What colour are the notebooks? — ___ green.", "options": ["They're", "It's", "She's", "He's"], "answer": "They're", "exp_vi": "'notebooks' số nhiều dùng 'They're'."},
                {"id": "g3-fin-4", "q": "Where do students play badminton?", "options": ["playground", "notebook", "pencil case", "clock"], "answer": "playground", "exp_vi": "Chơi cầu lông ở sân trường ('playground')."},
            ],
        },
        {
            "id": "k12-g4-s1",
            "grade": 4,
            "semester": 1,
            "curriculum": "Global Success · Grade 4",
            "title": "Grade 4 · Semester 1 Revision (Units 1–10)",
            "units": [
                {"unit": "Units 1–3", "title": "My Friends, Time and Daily Routines, My Week", "focus": "Countries/nationalities, telling time, days of the week."},
                {"unit": "Units 4–6", "title": "My Birthday Party, Things We Can Do, Our School Facilities", "focus": "Months, 'Can you...?', school locations."},
                {"unit": "Units 7–10", "title": "Our Timetables, My Favourite Subjects, Sports Day, Our Summer Holidays", "focus": "School subjects, past 'Were you at the beach?'."},
            ],
            "vocab": [
                {"word": "timetable", "ipa": "/ˈtaɪmteɪbəl/", "meaning_vi": "thời khóa biểu", "example": "We have Maths and English on our timetable today."},
                {"word": "science", "ipa": "/ˈsaɪəns/", "meaning_vi": "môn Khoa học", "example": "My favourite subject is science."},
                {"word": "swim", "ipa": "/swɪm/", "meaning_vi": "bơi lội", "example": "Can you swim? — Yes, I can."},
                {"word": "February", "ipa": "/ˈfebruəri/", "meaning_vi": "tháng Hai", "example": "My birthday is in February."},
                {"word": "campsite", "ipa": "/ˈkæmpsaɪt/", "meaning_vi": "khu cắm trại", "example": "We stayed at a campsite last summer."},
                {"word": "Vietnamese", "ipa": "/ˌvjetnəˈmiːz/", "meaning_vi": "tiếng Việt / người Việt Nam", "example": "She is Vietnamese."},
            ],
            "grammar": [
                {"point": "Where are you from?", "rule_vi": "I'm from Viet Nam / Japan / Australia."},
                {"point": "What time do you get up?", "rule_vi": "I get up at six fifteen."},
                {"point": "Were you at the ... yesterday?", "rule_vi": "Yes, I was. / No, I wasn't."},
            ],
            "speaking": ["Tell your friend what time you get up, go to school, and go to bed.", "Talk about your favourite school subject and when you have it."],
            "listening": ["Last Saturday, our school had Sports Day. In the morning I was in the playground. I can play table tennis very well."],
            "midterm": [
                {"id": "g4-mid-1", "q": "What ___ is it? — It's seven thirty.", "options": ["time", "day", "subject", "month"], "answer": "time", "exp_vi": "'What time is it?' dùng để hỏi giờ."},
                {"id": "g4-mid-2", "q": "When's your birthday? — It's ___ October.", "options": ["in", "on", "at", "by"], "answer": "in", "exp_vi": "Trước tháng dùng giới từ 'in'."},
                {"id": "g4-mid-3", "q": "Where is he from? — He's from ___.", "options": ["Japan", "Japanese", "Vietnamese", "English"], "answer": "Japan", "exp_vi": "Sau 'from' là tên quốc gia ('Japan')."},
                {"id": "g4-mid-4", "q": "Can she ride a horse? — No, she ___.", "options": ["can't", "isn't", "doesn't", "wasn't"], "answer": "can't", "exp_vi": "Câu hỏi 'Can...' trả lời phủ định 'can't'."},
            ],
            "final": [
                {"id": "g4-fin-1", "q": "What subjects do you have today? — I have Maths and ___.", "options": ["Science", "Tuesday", "January", "Thailand"], "answer": "Science", "exp_vi": "'Science' là tên môn học."},
                {"id": "g4-fin-2", "q": "___ you at the campsite last weekend? — Yes, I was.", "options": ["Were", "Was", "Are", "Do"], "answer": "Were", "exp_vi": "Quá khứ với 'you' dùng 'Were'."},
                {"id": "g4-fin-3", "q": "Why do you like English? — ___ I want to be an English teacher.", "options": ["Because", "So", "But", "Although"], "answer": "Because", "exp_vi": "Trả lời câu hỏi 'Why' dùng 'Because'."},
                {"id": "g4-fin-4", "q": "We have English ___ Monday and Wednesday.", "options": ["on", "in", "at", "to"], "answer": "on", "exp_vi": "Trước các thứ trong tuần dùng giới từ 'on'."},
            ],
        },
        {
            "id": "k12-g5-s1",
            "grade": 5,
            "semester": 1,
            "curriculum": "Global Success · Grade 5",
            "title": "Grade 5 · Semester 1 Revision (Units 1–10)",
            "units": [
                {"unit": "Units 1–3", "title": "All About Me, Our Homes, My Foreign Friends", "focus": "Personal profiles, home addresses, adjectives describing personality."},
                {"unit": "Units 4–6", "title": "Our Free-time Activities, My Future Job, Our School Rooms", "focus": "Frequency adverbs ('always/usually'), future jobs ('would like to be'), giving directions."},
                {"unit": "Units 7–10", "title": "Our Favourite School Activities, In Our Classroom, Outdoor Activities, School Trip", "focus": "Prepositions of place, past simple activities at Ba Na Hills / aquarium."},
            ],
            "vocab": [
                {"word": "friendly", "ipa": "/ˈfrendli/", "meaning_vi": "thân thiện", "example": "My new classmate is very friendly and helpful."},
                {"word": "architect", "ipa": "/ˈɑːkɪtekt/", "meaning_vi": "kiến trúc sư", "example": "I would like to be an architect because I enjoy designing buildings."},
                {"word": "usually", "ipa": "/ˈjuːʒuəli/", "meaning_vi": "thường xuyên", "example": "I usually surf the internet after finishing homework."},
                {"word": "upstairs", "ipa": "/ˌʌpˈsteəz/", "meaning_vi": "tầng trên", "example": "Go upstairs and turn left to reach the computer room."},
                {"word": "aquarium", "ipa": "/əˈkweəriəm/", "meaning_vi": "thủy cung", "example": "We saw sea turtles at the aquarium last month."},
                {"word": "lantern", "ipa": "/ˈlæntən/", "meaning_vi": "đèn lồng", "example": "Students made paper lanterns for the school festival."},
            ],
            "grammar": [
                {"point": "What would you like to be in the future?", "rule_vi": "I'd like to be a/an + job because I want to..."},
                {"point": "Could you tell me the way to the art room?", "rule_vi": "Go upstairs / Go past the library and turn right."},
                {"point": "What did you do on the school trip?", "rule_vi": "Quá khứ đơn: We visited the museum and planted trees."},
            ],
            "speaking": ["Describe your best friend's personality and free-time activities.", "Say what job you would like to do in the future and give one reason."],
            "listening": ["Next month I want to visit Hoi An. Last year, our class went on a school trip to the aquarium. Everyone enjoyed watching the colourful fish."],
            "midterm": [
                {"id": "g5-mid-1", "q": "What's your new friend like? — He is very ___.", "options": ["friendly", "architect", "upstairs", "lantern"], "answer": "friendly", "exp_vi": "'What is ... like?' hỏi về tính cách hoặc đặc điểm."},
                {"id": "g5-mid-2", "q": "I'd like to be ___ architect in the future.", "options": ["an", "a", "the", "any"], "answer": "an", "exp_vi": "'architect' bắt đầu bằng nguyên âm nên dùng mạo từ 'an'."},
                {"id": "g5-mid-3", "q": "Where is the computer room? — Go ___ and turn right.", "options": ["upstairs", "friendly", "helpful", "always"], "answer": "upstairs", "exp_vi": "Chỉ đường lên tầng trên: 'Go upstairs'."},
                {"id": "g5-mid-4", "q": "What do you do in your free time? — I ___ read comic books.", "options": ["usually", "yesterday", "tomorrow", "last"], "answer": "usually", "exp_vi": "Trạng từ tần suất dùng với thì hiện tại đơn: 'usually'."},
            ],
            "final": [
                {"id": "g5-fin-1", "q": "Did you go to the aquarium last Sunday? — Yes, I ___.", "options": ["did", "do", "was", "were"], "answer": "did", "exp_vi": "Câu hỏi 'Did you...' trả lời 'Yes, I did.'."},
                {"id": "g5-fin-2", "q": "Where ___ the crayons? — They are beside the pencil case.", "options": ["are", "is", "do", "does"], "answer": "are", "exp_vi": "'the crayons' số nhiều nên dùng 'are'."},
                {"id": "g5-fin-3", "q": "Why does Mai like doing projects? — Because she thinks it's ___.", "options": ["useful", "architect", "upstairs", "aquarium"], "answer": "useful", "exp_vi": "Tính từ mô tả hoạt động bổ ích: 'useful'."},
                {"id": "g5-fin-4", "q": "They ___ trees in the school garden yesterday afternoon.", "options": ["planted", "plant", "planting", "plants"], "answer": "planted", "exp_vi": "Có 'yesterday afternoon' nên chia quá khứ đơn 'planted'."},
            ],
        },
    ]

    matrix = [
        ("m-pk", 0, "Preschool (3–5y)", "Zopalish Preschool World", "Full Year", 12, 36, ["phonics", "songs", "stories", "matching", "games"], "Visual & audio interactive", "published"),
        ("m-g1", 1, "Grade 1", "Global Success", "Semester 1 & 2", 16, 48, ["phonics", "vocab", "listening", "speaking"], "Unit reviews ready", "validated"),
        ("m-g2", 2, "Grade 2", "Global Success + S1 Revision", "Semester 1 Priority", 8, 24, ["phonics", "vocab", "listening", "speaking", "midterm", "final"], "Midterm & Final active", "published"),
        ("m-g3", 3, "Grade 3", "Global Success + S1 Revision", "Semester 1 Priority", 10, 30, ["vocab", "grammar", "listening", "speaking", "reading", "writing", "midterm", "final"], "Midterm & Final active", "published"),
        ("m-g4", 4, "Grade 4", "Global Success + S1 Revision", "Semester 1 Priority", 10, 30, ["vocab", "grammar", "listening", "speaking", "reading", "writing", "midterm", "final"], "Midterm & Final active", "published"),
        ("m-g5", 5, "Grade 5", "Global Success + S1 Revision", "Semester 1 Priority", 10, 30, ["vocab", "grammar", "listening", "speaking", "reading", "writing", "midterm", "final"], "Midterm & Final active", "published"),
        ("m-g6", 6, "Grade 6", "Global Success", "Semester 1 & 2", 12, 36, ["vocab", "grammar", "reading", "writing", "listening"], "Core K12 DB + outlines", "validated"),
        ("m-g7", 7, "Grade 7", "Global Success", "Semester 1 & 2", 12, 36, ["vocab", "grammar", "reading", "writing", "listening"], "Core K12 DB + outlines", "validated"),
        ("m-g8", 8, "Grade 8", "Global Success", "Semester 1 & 2", 12, 36, ["vocab", "grammar", "reading", "writing", "listening"], "Core K12 DB + outlines", "validated"),
        ("m-g9", 9, "Grade 9", "Global Success + Grade 10 Prep", "Semester 1 & 2", 12, 40, ["vocab", "grammar", "reading", "writing", "transformations"], "Core K12 + B1+ Prep", "validated"),
        ("m-g10", 10, "Grade 10", "Global Success", "Semester 1 & 2", 10, 30, ["vocab", "grammar", "reading", "writing"], "Core K12 DB + outlines", "validated"),
        ("m-g11", 11, "Grade 11", "Global Success", "Semester 1 & 2", 10, 30, ["vocab", "grammar", "reading", "writing"], "Core K12 DB + outlines", "validated"),
        ("m-g12", 12, "Grade 12", "Global Success + THPTQG", "Semester 1 & 2", 10, 50, ["vocab", "grammar", "reading", "mock_exams"], "108 SCHOOL exams active", "published"),
    ]
    return packs, matrix, attribution


def knowledge_topics_data():
    def svg_diagram(title: str, nodes: list[tuple[str, str]], accent: str) -> str:
        boxes = []
        for idx, (label, sub) in enumerate(nodes[:3]):
            x = 18 + idx * 190
            boxes.append(
                f"<rect x='{x}' y='42' width='168' height='84' rx='12' fill='#F8FAFC' stroke='{accent}' stroke-width='2'/>"
                f"<text x='{x + 84}' y='76' text-anchor='middle' font-size='12' font-weight='bold' fill='#0F172A'>{label}</text>"
                f"<text x='{x + 84}' y='98' text-anchor='middle' font-size='10' fill='#475569'>{sub}</text>"
            )
            if idx < 2:
                ax = x + 170
                boxes.append(f"<line x1='{ax}' y1='84' x2='{ax + 18}' y2='84' stroke='{accent}' stroke-width='2.5'/>")
        return (
            f"<svg viewBox='0 0 580 145' class='w-full rounded-xl bg-white border border-slate-200'>"
            f"<text x='20' y='26' font-size='12' font-weight='bold' fill='{accent}'>{title}</text>"
            + "".join(boxes)
            + "</svg>"
        )

    topics = [
        (
            "kn-tech",
            "Technology & Telecommunications",
            "Edge Computing & Modern Telecommunications",
            "Điện toán biên & Viễn thông hiện đại",
            "B2",
            ["Technology English", "Telecommunications English", "Engineering English"],
            "Modern wireless networks carry billions of sensor readings every second. Instead of sending raw data across distant cloud servers, edge computing processes urgent signals near base stations or inside local routers. By shortening the physical path data travels, engineers reduce latency, conserve backbone bandwidth, and keep autonomous traffic controllers responsive even during temporary wide-area outages.",
            "Điện toán biên xử lý dữ liệu ngay gần trạm gốc hoặc bộ định tuyến nội bộ thay vì truyền toàn bộ lên máy chủ đám mây ở xa, giúp giảm độ trễ và tiết kiệm băng thông đường trục.",
            svg_diagram("Signal Path: Sensor -> Edge Node -> Core Cloud", [("IoT Sensors", "Raw telemetry"), ("Edge Base Station", "Low-latency filter"), ("Core Cloud", "Long-term storage")], "#2563EB"),
            [
                {"word": "latency", "ipa": "/ˈleɪtənsi/", "pos": "n", "meaning_vi": "độ trễ truyền dữ liệu", "collocation": "low latency", "example": "Voice calls require low network latency."},
                {"word": "bandwidth", "ipa": "/ˈbændwɪdθ/", "pos": "n", "meaning_vi": "băng thông", "collocation": "conserve bandwidth", "example": "Local filtering helps conserve backbone bandwidth."},
                {"word": "backbone", "ipa": "/ˈbækbəʊn/", "pos": "n", "meaning_vi": "mạng đường trục", "collocation": "backbone network", "example": "Fibre cables form the internet backbone."},
                {"word": "outage", "ipa": "/ˈaʊtɪdʒ/", "pos": "n", "meaning_vi": "sự cố gián đoạn / mất kết nối", "collocation": "temporary outage", "example": "Backup batteries kept the tower online during the outage."},
            ],
            [
                {"id": "kt-1", "q": "Why do engineers process urgent signals at edge nodes?", "options": ["To reduce latency and backbone bandwidth use", "To eliminate all local routers", "To slow down sensor transmissions"], "answer": "To reduce latency and backbone bandwidth use", "exp_vi": "Rút ngắn quãng đường truyền giúp giảm độ trễ và tiết kiệm băng thông."},
                {"id": "kt-2", "q": "What happens during a temporary wide-area outage?", "options": ["Local edge nodes keep urgent controllers responsive", "Every local sensor permanently shuts down", "Cloud servers physically move closer"], "answer": "Local edge nodes keep urgent controllers responsive", "exp_vi": "Xử lý tại chỗ vẫn duy trì phản hồi khi mạng diện rộng gián đoạn."},
            ],
            ["Which local services in your city benefit most from low-latency networks?", "How should engineers balance privacy with local data caching?"],
            "Write 100–130 words explaining one advantage and one risk of edge computing in smart cities.",
        ),
        (
            "kn-bio",
            "Human Biology",
            "Circulatory Adaptation During Endurance Exercise",
            "Thích nghi tuần hoàn khi vận động bền bỉ",
            "B1+",
            ["Science English", "Academic English"],
            "During sustained aerobic exercise such as brisk walking or cycling, working muscles require far more oxygen than they consume at rest. In response, the heart increases both its beat rate and stroke volume, delivering oxygenated blood rapidly through dilating arteries. Simultaneously, sweat glands cool the body so core temperature stays within a safe physiological range.",
            "Khi vận động bền bỉ, tim tăng nhịp đập và thể tích nhát bóp để đưa máu giàu oxy tới cơ bắp qua các động mạch giãn nở, đồng thời tuyến mồ hôi điều hòa thân nhiệt.",
            svg_diagram("Aerobic Response Cycle", [("Muscle Demand", "Higher O2 intake"), ("Cardiac Output", "Faster heart rate"), ("Thermoregulation", "Sweat evaporation")], "#059669"),
            [
                {"word": "aerobic", "ipa": "/eəˈrəʊbɪk/", "pos": "adj", "meaning_vi": "hiếu khí (cần oxy)", "collocation": "aerobic exercise", "example": "Cycling is an effective aerobic workout."},
                {"word": "artery", "ipa": "/ˈɑːtəri/", "pos": "n", "meaning_vi": "động mạch", "collocation": "dilating arteries", "example": "Arteries carry blood away from the heart."},
                {"word": "physiological", "ipa": "/ˌfɪziəˈlɒdʒɪkəl/", "pos": "adj", "meaning_vi": "thuộc sinh lý học", "collocation": "physiological range", "example": "Fever pushes temperature above the normal physiological range."},
            ],
            [
                {"id": "kb-1", "q": "How does the heart respond to higher oxygen demand in muscles?", "options": ["It raises beat rate and stroke volume", "It stops blood flow to arteries", "It lowers core body temperature directly"], "answer": "It raises beat rate and stroke volume", "exp_vi": "Tim tăng cả tần số nhịp và lượng máu bơm mỗi nhịp."},
                {"id": "kb-2", "q": "What is the role of sweat glands during exercise?", "options": ["Keeping core temperature in a safe range", "Carrying oxygen to muscles", "Thickening arterial walls"], "answer": "Keeping core temperature in a safe range", "exp_vi": "Mồ hôi bay hơi giúp hạ nhiệt cơ thể."},
            ],
            ["Why is hydration essential during long outdoor exercise?", "Compare resting heart rate with post-exercise recovery."],
            "Summarise in 90–120 words how the heart and skin cooperate during aerobic exercise.",
        ),
        (
            "kn-brain",
            "The Brain & Neuroscience",
            "Memory Consolidation and Spaced Retrieval",
            "Củng cố trí nhớ và ôn tập giãn cách",
            "B2",
            ["Science English", "Academic English"],
            "Learning a new word temporarily activates fragile neural pathways in the hippocampus. Over hours of sleep and repeated practice, the brain transfers stable patterns into distributed cortical networks—a process called consolidation. Testing yourself at expanding intervals strengthens these connections far more effectively than passive re-reading.",
            "Từ vựng mới ban đầu kích hoạt các đường dẫn thần kinh tạm thời; giấc ngủ và việc tự kiểm tra theo khoảng giãn cách giúp não chuyển ký ức sang mạng lưới vỏ não bền vững.",
            svg_diagram("Memory Consolidation", [("Encoding", "Hippocampus focus"), ("Sleep Replay", "Synaptic sorting"), ("Long-Term Recall", "Cortical network")], "#7C3AED"),
            [
                {"word": "consolidation", "ipa": "/kənˌsɒlɪˈdeɪʃən/", "pos": "n", "meaning_vi": "sự củng cố", "collocation": "memory consolidation", "example": "Deep sleep supports memory consolidation."},
                {"word": "retrieval", "ipa": "/rɪˈtriːvəl/", "pos": "n", "meaning_vi": "sự truy xuất / gợi nhớ", "collocation": "active retrieval", "example": "Flashcards train active retrieval."},
                {"word": "fragile", "ipa": "/ˈfrædʒaɪl/", "pos": "adj", "meaning_vi": "mong manh, dễ mất", "collocation": "fragile trace", "example": "Short-term notes remain fragile without review."},
            ],
            [
                {"id": "kbr-1", "q": "Why does spaced retrieval outperform passive re-reading?", "options": ["Active recall strengthens neural connections over time", "Re-reading skips the hippocampus completely", "Short intervals erase cortical networks"], "answer": "Active recall strengthens neural connections over time", "exp_vi": "Chủ động tự kiểm tra củng cố kết nối thần kinh mạnh hơn đọc lại thụ động."},
            ],
            ["How can you apply spaced retrieval to weekly vocabulary study?", "Why do late-night cramming sessions fade quickly?"],
            "Write a short study reflection (100 words) comparing passive reading and active recall.",
        ),
        (
            "kn-food",
            "Food & Nutrition",
            "Fermentation and Gut Microbiome Diversity",
            "Lên men thực phẩm và hệ vi sinh đường ruột",
            "B1+",
            ["Science English", "Everyday Specialized Vocabulary"],
            "For millennia, cultures worldwide used natural fermentation to preserve seasonal vegetables, dairy, and grains before refrigeration existed. Beneficial bacteria convert natural sugars into organic acids that inhibit spoilage while creating distinct tangy flavours. Nutrition researchers now study how diverse fermented foods support beneficial gut microbes and vitamin synthesis.",
            "Quá trình lên men truyền thống tạo axit hữu cơ giúp bảo quản thực phẩm tự nhiên, đồng thời hỗ trợ đa dạng hệ vi sinh đường ruột.",
            svg_diagram("Fermentation Process", [("Fresh Produce", "Natural sugars"), ("Lactic Bacteria", "Acid conversion"), ("Preserved Food", "Microbial balance")], "#D97706"),
            [
                {"word": "fermentation", "ipa": "/ˌfɜːmenˈteɪʃən/", "pos": "n", "meaning_vi": "sự lên men", "collocation": "natural fermentation", "example": "Yogurt is made through milk fermentation."},
                {"word": "inhibit", "ipa": "/ɪnˈhɪbɪt/", "pos": "v", "meaning_vi": "ức chế, ngăn chặn", "collocation": "inhibit spoilage", "example": "Acidity helps inhibit harmful bacteria."},
                {"word": "preservation", "ipa": "/ˌprezəˈveɪʃən/", "pos": "n", "meaning_vi": "sự bảo quản", "collocation": "food preservation", "example": "Salting and fermentation aid food preservation."},
            ],
            [
                {"id": "kf-1", "q": "What primary problem did traditional fermentation solve before refrigerators?", "options": ["Preserving seasonal food safely", "Freezing meat at sub-zero temperatures", "Removing all natural flavour"], "answer": "Preserving seasonal food safely", "exp_vi": "Giúp bảo quản nông sản theo mùa trước khi có tủ lạnh."},
            ],
            ["Name two traditional fermented foods in Vietnam and describe how they are served."],
            "Describe a traditional fermented dish and explain why preservation methods mattered historically.",
        ),
        (
            "kn-psych",
            "Psychology",
            "Cognitive Load and Attention Switching",
            "Tải nhận thức và cái giá của chuyển đổi chú ý",
            "B2",
            ["Academic English", "Business English"],
            "Although people often praise multitasking, cognitive psychologists demonstrate that human attention switches rapidly between tasks rather than running complex thoughts in parallel. Each switch leaves an 'attention residue' from the previous problem, slowing reading comprehension and increasing small errors. Grouping similar tasks into uninterrupted blocks protects working memory.",
            "Não người thực chất chuyển đổi qua lại giữa các việc thay vì xử lý song song hoàn toàn; mỗi lần chuyển để lại 'dư âm chú ý' làm giảm tốc độ và độ chính xác.",
            svg_diagram("Task Switching Cost", [("Task A", "Working memory active"), ("Notification", "Attention residue"), ("Task B", "Slower recovery")], "#EC4899"),
            [
                {"word": "cognitive", "ipa": "/ˈkɒɡnətɪv/", "pos": "adj", "meaning_vi": "thuộc nhận thức", "collocation": "cognitive load", "example": "Clear layouts reduce cognitive load."},
                {"word": "residue", "ipa": "/ˈrezɪdjuː/", "pos": "n", "meaning_vi": "phần tồn dư", "collocation": "attention residue", "example": "Checking messages leaves attention residue."},
            ],
            [
                {"id": "kps-1", "q": "What is 'attention residue'?", "options": ["Mental focus lingering on a previous task after switching", "Permanent memory loss after sleeping", "Improved speed from notifications"], "answer": "Mental focus lingering on a previous task after switching", "exp_vi": "Sự chú ý vẫn còn vương lại ở tác vụ cũ khi chuyển sang việc mới."},
            ],
            ["How does batching messages twice a day affect study productivity?"],
            "Write 100 words suggesting three practical habits to reduce distraction during exam prep.",
        ),
        (
            "kn-biz",
            "Business",
            "Supply Chain Resilience and Inventory Buffers",
            "Khả năng chống chịu của chuỗi cung ứng",
            "B2",
            ["Business English", "TOEIC/Workplace"],
            "Global manufacturers once trimmed warehouse stocks to near zero to cut storage expenses under strict just-in-time models. However, port congestion or single-supplier disruptions can halt entire assembly lines within days. Today, procurement teams balance lean efficiency with dual sourcing and strategic safety stock for critical components.",
            "Mô hình tồn kho bằng không giúp tiết kiệm chi phí lưu kho nhưng dễ đứt gãy khi tắc cảng; doanh nghiệp hiện kết hợp đa nguồn cung và dự trữ an toàn chiến lược.",
            svg_diagram("Resilient Supply Chain", [("Dual Suppliers", "Regional diversity"), ("Safety Buffer", "Critical parts"), ("Assembly Line", "Continuous output")], "#0EA5E9"),
            [
                {"word": "procurement", "ipa": "/prəˈkjʊəmənt/", "pos": "n", "meaning_vi": "mua sắm / thu mua", "collocation": "procurement team", "example": "Procurement negotiated contracts with two suppliers."},
                {"word": "congestion", "ipa": "/kənˈdʒestʃən/", "pos": "n", "meaning_vi": "sự ùn tắc", "collocation": "port congestion", "example": "Port congestion delayed container ships."},
            ],
            [
                {"id": "kbz-1", "q": "Why did companies add dual sourcing after recent disruptions?", "options": ["To avoid halting production when one supplier fails", "To double warehouse clutter deliberately", "To eliminate all shipping schedules"], "answer": "To avoid halting production when one supplier fails", "exp_vi": "Tránh phụ thuộc một nguồn duy nhất khi có sự cố."},
            ],
            ["Compare lean inventory with strategic safety stock for medical supplies."],
            "Draft a short business memo (100 words) recommending dual sourcing for a critical component.",
        ),
        (
            "kn-mgmt",
            "Management",
            "Psychological Safety and Constructive Feedback",
            "An toàn tâm lý và phản hồi mang tính xây dựng",
            "B2",
            ["Business English", "Leadership"],
            "Effective project managers distinguish between accountability and blame. When team members feel safe reporting early warning signs without ridicule, defects are caught before launch rather than hidden until failure. Structured post-project reviews focus on improving workflows instead of punishing honest mistakes.",
            "Quản lý hiệu quả tách bạch trách nhiệm giải trình và sự đổ lỗi; môi trường an toàn giúp phát hiện sớm rủi ro trước khi triển khai.",
            svg_diagram("Feedback Loop", [("Early Signal", "Safe reporting"), ("Root-Cause Review", "Process focus"), ("Team Reliability", "Fewer launch defects")], "#4F46E5"),
            [
                {"word": "accountability", "ipa": "/əˌkaʊntəˈbɪləti/", "pos": "n", "meaning_vi": "trách nhiệm giải trình", "collocation": "clear accountability", "example": "Shared goals still require clear accountability."},
                {"word": "defect", "ipa": "/ˈdiːfekt/", "pos": "n", "meaning_vi": "khiếm khuyết, lỗi kỹ thuật", "collocation": "catch defects early", "example": "Testing caught two minor defects."},
            ],
            [
                {"id": "kmg-1", "q": "What is the main focus of a constructive post-project review?", "options": ["Improving team workflows and preventing future issues", "Finding someone to blame publicly", "Ignoring missed deadlines"], "answer": "Improving team workflows and preventing future issues", "exp_vi": "Tập trung cải tiến quy trình thay vì đổ lỗi cá nhân."},
            ],
            ["How can a team lead encourage quiet members to share risks during meetings?"],
            "Write 100 words explaining how early risk reporting saves project time.",
        ),
        (
            "kn-econ",
            "Economics",
            "Opportunity Cost and Public Infrastructure Choices",
            "Chi phí cơ hội trong lựa chọn đầu tư công",
            "B2",
            ["Business English", "Academic English"],
            "Every municipal budget faces scarcity: money spent widening a highway cannot simultaneously fund commuter rail or flood-drainage parks. Economists call the next best alternative foregone the 'opportunity cost' of a decision. Evaluating projects by long-term community return—including travel time saved and healthcare costs avoided—produces wiser public spending.",
            "Ngân sách công luôn có giới hạn; chi phí cơ hội là giá trị của phương án tốt tiếp theo bị bỏ qua khi chọn một dự án đầu tư.",
            svg_diagram("Budget Trade-Off", [("Limited Budget", "Scarcity constraint"), ("Chosen Project", "Rail / Flood park"), ("Opportunity Cost", "Foregone alternative")], "#14B8A6"),
            [
                {"word": "scarcity", "ipa": "/ˈskeəsəti/", "pos": "n", "meaning_vi": "sự khan hiếm", "collocation": "resource scarcity", "example": "Scarcity forces clear spending priorities."},
                {"word": "foregone", "ipa": "/fɔːˈɡɒn/", "pos": "adj", "meaning_vi": "bị bỏ qua / từ bỏ", "collocation": "foregone benefit", "example": "Opportunity cost measures the foregone benefit."},
            ],
            [
                {"id": "kec-1", "q": "What does 'opportunity cost' measure?", "options": ["The value of the best alternative not chosen", "Only the ticket price of a train ride", "Tax revenue collected after five years"], "answer": "The value of the best alternative not chosen", "exp_vi": "Giá trị của lựa chọn thay thế tốt nhất phải từ bỏ."},
            ],
            ["Give one example of opportunity cost in your personal time budget."],
            "Explain opportunity cost in 100 words using an example from education or city transport.",
        ),
        (
            "kn-art",
            "Art & Design",
            "Negative Space and Visual Hierarchy",
            "Khoảng âm và phân cấp thị giác trong thiết kế",
            "B1+",
            ["Academic English", "Design English"],
            "Beginners often try to fill every corner of a poster or screen with text and decoration. Experienced designers rely on 'negative space'—intentional empty margins and breathing room—to guide the viewer's eye toward the primary message. Clear contrast in font size, weight, and spacing creates visual hierarchy so readers scan information effortlessly.",
            "Khoảng trống chủ đích (negative space) cùng tương phản cỡ chữ và khoảng cách tạo phân cấp thị giác, giúp người xem nắm bắt thông điệp nhanh chóng.",
            svg_diagram("Visual Hierarchy", [("Generous Margins", "Breathing room"), ("Scale Contrast", "Primary focal point"), ("Fast Scanning", "Lower visual fatigue")], "#E11D48"),
            [
                {"word": "hierarchy", "ipa": "/ˈhaɪərɑːki/", "pos": "n", "meaning_vi": "hệ thống phân cấp", "collocation": "visual hierarchy", "example": "Headings establish visual hierarchy."},
                {"word": "intentional", "ipa": "/ɪnˈtenʃənəl/", "pos": "adj", "meaning_vi": "có chủ đích", "collocation": "intentional spacing", "example": "Empty margins are an intentional design choice."},
            ],
            [
                {"id": "kar-1", "q": "Why do designers leave intentional empty space around key elements?", "options": ["To guide attention and make information easier to scan", "Because they ran out of illustrations", "To hide important headings"], "answer": "To guide attention and make information easier to scan", "exp_vi": "Khoảng thở giúp dẫn hướng mắt và tăng khả năng đọc lướt."},
            ],
            ["Look at an app you use daily: how does it separate primary actions from secondary links?"],
            "Write 90 words critiquing the layout clarity of a poster or website you like.",
        ),
        (
            "kn-phil",
            "Philosophy & Ethics",
            "Distinguishing Correlation from Moral Responsibility",
            "Tư duy phản biện và đạo đức công nghệ",
            "B2",
            ["Academic English", "Critical Thinking"],
            "As automated recommendation systems shape news feeds and hiring shortlists, ethicists ask who bears responsibility when an algorithm produces unfair outcomes. Data correlation alone cannot establish moral justification. Transparent auditing and human oversight remain vital so efficiency never replaces fairness or explainability.",
            "Khi thuật toán tham gia tuyển dụng hoặc gợi ý thông tin, tính minh bạch và giám sát của con người là điều kiện bắt buộc để bảo vệ công bằng.",
            svg_diagram("Ethical AI Loop", [("Algorithm Output", "Statistical pattern"), ("Human Audit", "Bias inspection"), ("Accountable Use", "Fairness & clarity")], "#6366F1"),
            [
                {"word": "oversight", "ipa": "/ˈəʊvəsaɪt/", "pos": "n", "meaning_vi": "sự giám sát", "collocation": "human oversight", "example": "Automated grading needs human oversight."},
                {"word": "explainability", "ipa": "/ɪkˌspleɪnəˈbɪləti/", "pos": "n", "meaning_vi": "khả năng giải thích", "collocation": "model explainability", "example": "Applicants deserve explainability in decisions."},
            ],
            [
                {"id": "kph-1", "q": "Why should automated hiring tools include human oversight?", "options": ["To ensure fairness and explainable decisions", "To avoid checking historical bias", "To hide selection criteria"], "answer": "To ensure fairness and explainable decisions", "exp_vi": "Đảm bảo công bằng và giải thích được lý do quyết định."},
            ],
            ["Should applicants be told when an automated system scores their test? Why?"],
            "Write 100 words discussing one ethical rule every educational AI tool should follow.",
        ),
        (
            "kn-pol",
            "Politics & Civics",
            "Participatory Budgeting in Local Government",
            "Ngân sách có sự tham gia của người dân",
            "B2",
            ["Academic English", "Civics"],
            "In participatory budgeting, city councils invite residents to propose and vote on how a share of public funds is spent on neighbourhood projects. Citizens often prioritize practical upgrades such as shaded pedestrian crossings, library repairs, and solar streetlights. When voters see transparent cost estimates and completed works, civic trust rises measurably.",
            "Mô hình ngân sách có sự tham gia cho phép cư dân đề xuất và bỏ phiếu trực tiếp cho các dự án khu phố như vạch sang đường có mái che hay sửa chữa thư viện.",
            svg_diagram("Civic Participation", [("Citizen Proposals", "Local needs"), ("Public Vote", "Costed options"), ("Completed Works", "Higher civic trust")], "#0284C7"),
            [
                {"word": "transparent", "ipa": "/trænsˈpærənt/", "pos": "adj", "meaning_vi": "minh bạch", "collocation": "transparent budget", "example": "Transparent cost estimates build public trust."},
                {"word": "municipal", "ipa": "/mjuːˈnɪsɪpəl/", "pos": "adj", "meaning_vi": "thuộc đô thị / thành phố", "collocation": "municipal council", "example": "The municipal council published annual project maps."},
            ],
            [
                {"id": "kpo-1", "q": "What tends to improve when citizens review costed projects and see results?", "options": ["Civic trust in local institutions", "Confusion about streetlights", "Secrecy around municipal budgets"], "answer": "Civic trust in local institutions", "exp_vi": "Minh bạch chi phí và kết quả thực tế giúp nâng cao niềm tin cộng đồng."},
            ],
            ["If your neighbourhood received a small grant, what public improvement would you propose?"],
            "Write 100 words proposing one local improvement and explaining its community benefits.",
        ),
        (
            "kn-env",
            "Environment & Sustainability",
            "Urban Sponge Parks and Flood Resilience",
            "Công viên bọt biển đô thị và chống ngập bền vững",
            "B2",
            ["Environmental English", "Engineering English"],
            "Concrete pavements force heavy tropical rain into overloaded storm drains, triggering flash floods. Urban planners increasingly design 'sponge parks' using permeable pathways, sunken bioswales, and native wetland reeds that absorb runoff naturally. Retained rainwater filters slowly into groundwater tables and cools surrounding streets during dry summers.",
            "Công viên bọt biển sử dụng vỉa hè thấm nước, rãnh sinh học và thực vật bản địa để hấp thụ nước mưa tự nhiên, giảm ngập lụt đô thị và làm mát khu dân cư.",
            svg_diagram("Sponge City Hydrology", [("Heavy Rainfall", "Stormwater runoff"), ("Permeable Park", "Bioswales & reeds"), ("Groundwater", "Slow filtration")], "#16A34A"),
            [
                {"word": "permeable", "ipa": "/ˈpɜːmiəbəl/", "pos": "adj", "meaning_vi": "có thể thấm qua", "collocation": "permeable pavement", "example": "Permeable bricks let rainwater soak into soil."},
                {"word": "runoff", "ipa": "/ˈrʌnɒf/", "pos": "n", "meaning_vi": "nước chảy tràn bề mặt", "collocation": "stormwater runoff", "example": "Trees slow down stormwater runoff."},
            ],
            [
                {"id": "kev-1", "q": "How do permeable pathways differ from solid concrete during storms?", "options": ["They allow water to soak into soil rather than flooding drains", "They repel all moisture into nearby rivers", "They raise street temperatures in summer"], "answer": "They allow water to soak into soil rather than flooding drains", "exp_vi": "Cho nước thấm xuống đất thay vì dồn toàn bộ vào cống thoát nước."},
            ],
            ["How could permeable surfaces be added around schools or markets in your area?"],
            "Write 100 words explaining how urban green infrastructure reduces both flooding and heat.",
        ),
    ]
    return topics


def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as db:
        db.executescript(SCHEMA_SQL)

        # 1. Writing Academy
        lessons, disclaimer = writing_academy_data()
        for lid, order, code, title, title_vi, objs, theory_vi, patterns, exercises in lessons:
            db.execute(
                """
                INSERT INTO writing_academy_lessons
                (id, level_order, level_code, title, title_vi, objectives_json, theory_vi, patterns_json, template_disclaimer_vi, provenance)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    level_order=excluded.level_order, level_code=excluded.level_code, title=excluded.title,
                    title_vi=excluded.title_vi, objectives_json=excluded.objectives_json, theory_vi=excluded.theory_vi,
                    patterns_json=excluded.patterns_json, template_disclaimer_vi=excluded.template_disclaimer_vi
                """,
                (lid, order, code, title, title_vi, json.dumps(objs, ensure_ascii=False), theory_vi, json.dumps(patterns, ensure_ascii=False), disclaimer, "Zopalish · original Writing Academy (aligned to Great Writing learning objectives)"),
            )
            for ex_id, ex_idx, ex_type, prompt, ex_theory, hint, accepted, exp in exercises:
                db.execute(
                    """
                    INSERT INTO writing_academy_exercises
                    (id, lesson_id, order_index, exercise_type, prompt, theory_vi, hint_vi, accepted_answers_json, explanation_vi)
                    VALUES (?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET
                        prompt=excluded.prompt, theory_vi=excluded.theory_vi, hint_vi=excluded.hint_vi,
                        accepted_answers_json=excluded.accepted_answers_json, explanation_vi=excluded.explanation_vi
                    """,
                    (ex_id, lid, ex_idx, ex_type, prompt, ex_theory, hint, json.dumps(accepted, ensure_ascii=False), exp),
                )

        # 2. Sentence Transformations (14 categories)
        for cat_name, cat_vi, items in sentence_transformation_data():
            for sid, diff, prompt, kw, starter, theory, hint, accepted, exp in items:
                db.execute(
                    """
                    INSERT INTO sentence_transformations
                    (id, category, category_vi, difficulty, prompt, keyword, starter, theory_vi, hint_vi, accepted_answers_json, explanation_vi, provenance)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET
                        category=excluded.category, category_vi=excluded.category_vi, difficulty=excluded.difficulty,
                        prompt=excluded.prompt, keyword=excluded.keyword, starter=excluded.starter,
                        theory_vi=excluded.theory_vi, hint_vi=excluded.hint_vi,
                        accepted_answers_json=excluded.accepted_answers_json, explanation_vi=excluded.explanation_vi
                    """,
                    (sid, cat_name, cat_vi, diff, prompt, kw, starter, theory, hint, json.dumps(accepted, ensure_ascii=False), exp, "Zopalish · original B1+/B2 Sentence Transformation bank"),
                )

        # 3. K12 Grades 2-5 Semester 1 + Coverage Matrix
        packs, matrix, attr = k12_semester1_data()
        for p in packs:
            db.execute(
                """
                INSERT INTO k12_semester_packs
                (id, grade, semester, curriculum, title, attribution, units_json, vocab_json, grammar_json,
                 speaking_prompts_json, listening_scripts_json, midterm_quiz_json, final_quiz_json, provenance)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title, attribution=excluded.attribution, units_json=excluded.units_json,
                    vocab_json=excluded.vocab_json, grammar_json=excluded.grammar_json,
                    speaking_prompts_json=excluded.speaking_prompts_json, listening_scripts_json=excluded.listening_scripts_json,
                    midterm_quiz_json=excluded.midterm_quiz_json, final_quiz_json=excluded.final_quiz_json
                """,
                (
                    p["id"], p["grade"], p["semester"], p["curriculum"], p["title"], attr,
                    json.dumps(p["units"], ensure_ascii=False), json.dumps(p["vocab"], ensure_ascii=False),
                    json.dumps(p["grammar"], ensure_ascii=False), json.dumps(p["speaking"], ensure_ascii=False),
                    json.dumps(p["listening"], ensure_ascii=False), json.dumps(p["midterm"], ensure_ascii=False),
                    json.dumps(p["final"], ensure_ascii=False), "Zopalish · original Primary S1 revision",
                ),
            )
        for row in matrix:
            db.execute(
                """
                INSERT INTO k12_coverage_matrix
                (id, grade_order, grade_label, curriculum, semester, unit_count, lesson_count, skills_json, assessment_status, verification_state)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    curriculum=excluded.curriculum, unit_count=excluded.unit_count, lesson_count=excluded.lesson_count,
                    skills_json=excluded.skills_json, assessment_status=excluded.assessment_status, verification_state=excluded.verification_state
                """,
                (row[0], row[1], row[2], row[3], row[4], row[5], row[6], json.dumps(row[7], ensure_ascii=False), row[8], row[9]),
            )

        # 4. Knowledge English & ESP (12 topics)
        for tid, domain, title, title_vi, cefr, tags, p_en, s_vi, svg, vocab, quiz, disc, wr in knowledge_topics_data():
            db.execute(
                """
                INSERT INTO knowledge_topics
                (id, domain, title, title_vi, cefr, esp_tags_json, passage_en, summary_vi, diagram_svg,
                 vocab_json, quiz_json, discussion_json, writing_prompt, provenance)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    domain=excluded.domain, title=excluded.title, title_vi=excluded.title_vi, cefr=excluded.cefr,
                    esp_tags_json=excluded.esp_tags_json, passage_en=excluded.passage_en, summary_vi=excluded.summary_vi,
                    diagram_svg=excluded.diagram_svg, vocab_json=excluded.vocab_json, quiz_json=excluded.quiz_json,
                    discussion_json=excluded.discussion_json, writing_prompt=excluded.writing_prompt
                """,
                (tid, domain, title, title_vi, cefr, json.dumps(tags, ensure_ascii=False), p_en, s_vi, svg,
                 json.dumps(vocab, ensure_ascii=False), json.dumps(quiz, ensure_ascii=False),
                 json.dumps(disc, ensure_ascii=False), wr, "Zopalish · original Knowledge English & ESP"),
            )

        db.commit()
        integrity = db.execute("PRAGMA integrity_check;").fetchone()[0]
        counts = {
            "writing_lessons": db.execute("SELECT COUNT(*) FROM writing_academy_lessons").fetchone()[0],
            "writing_exercises": db.execute("SELECT COUNT(*) FROM writing_academy_exercises").fetchone()[0],
            "transformations": db.execute("SELECT COUNT(*) FROM sentence_transformations").fetchone()[0],
            "transformation_categories": db.execute("SELECT COUNT(DISTINCT category) FROM sentence_transformations").fetchone()[0],
            "k12_semester_packs": db.execute("SELECT COUNT(*) FROM k12_semester_packs").fetchone()[0],
            "k12_coverage_matrix": db.execute("SELECT COUNT(*) FROM k12_coverage_matrix").fetchone()[0],
            "knowledge_topics": db.execute("SELECT COUNT(*) FROM knowledge_topics").fetchone()[0],
            "integrity": integrity,
        }
        print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
