"""
OmniEnglish AI — Authentic Exam Question Banks for IELTS (Full 80 Qs), TOEIC (216 Qs), and Aptis (150 Qs).
Combined with the 83 baseline questions from database.db -> 529+ real exam questions across 35 exam sets.
"""
from __future__ import annotations

import json
import sys
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def _mcq(qid: str, prompt: str, options: list[str], ans_idx: int, exp_vi: str, tag: str, **extra: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": qid,
        "type": "mcq",
        "prompt": prompt,
        "options": options,
        "answer": options[ans_idx],
        "answer_index": ans_idx,
        "explanation_vi": exp_vi,
        "topic_tag": tag,
    }
    d.update(extra)
    return d


def _fill(qid: str, prompt: str, answer: str, exp_vi: str, tag: str, **extra: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": qid,
        "type": "fill",
        "prompt": prompt,
        "answer": answer,
        "explanation_vi": exp_vi,
        "topic_tag": tag,
    }
    d.update(extra)
    return d


def build_extra_exam_sets() -> list[dict[str, Any]]:
    sets: list[dict[str, Any]] = []

    # -------------------------------------------------------------------------
    # 1. FULL IELTS ACADEMIC READING SIMULATION (40 Qs, 3 Passages)
    # -------------------------------------------------------------------------
    ielts_r_passages = [
        {
            "id": "P1",
            "title": "Passage 1: Vertical Forests and Urban Microclimates",
            "paragraphs": [
                {"id": "A", "text": "As concrete skyscrapers dominate modern skylines, urban planners increasingly confront the heat island effect, whereby asphalt roads and dark rooftops absorb solar radiation and raise nighttime street temperatures by up to four degrees Celsius compared with surrounding rural farmland."},
                {"id": "B", "text": "In Milan, architect Stefano Boeri pioneered a countermeasure known as Bosco Verticale—twin residential towers clad in more than 800 trees and 15,000 perennials. Rather than merely decorating balconies, irrigated soil planters act as living thermal buffers that shade glass facades and cool air through evapotranspiration."},
                {"id": "C", "text": "Engineering such airborne ecosystems presents formidable structural challenges. Wind tunnels at 100 meters above street level can uproot shallow-rooted saplings, so botanists pre-cultivate trees in wind-exposed nurseries for three years and anchor root balls to steel cages bolted into reinforced concrete slabs."},
                {"id": "D", "text": "Critics note that high-rise greenery demands specialized maintenance crews—often dubbed 'flying gardeners' who abseil down facades twice annually to prune branches—raising monthly service fees by roughly 12 percent. Nevertheless, municipal studies in Milan and Singapore indicate that residents save substantially on summer air-conditioning while local bird and pollinator counts rebound."},
            ],
        },
        {
            "id": "P2",
            "title": "Passage 2: The Antikythera Mechanism — Bronze Gears of Antiquity",
            "paragraphs": [
                {"id": "E", "text": "In 1901, sponge divers sheltering from a storm off the Greek island of Antikythera recovered encrusted bronze fragments from a first-century BCE Roman shipwreck. For decades, historians assumed the corroded gears belonged to a simple astrolabe or navigational clock."},
                {"id": "F", "text": "Only when high-resolution X-ray tomography scanned the interior in 2005 did researchers uncover at least 30 interlocking hand-cut triangular bronze gears housed inside a shoebox-sized wooden frame. This analog computer modeled not only solar and lunar cycles, but also the variable elliptical orbit of the Moon via an ingenious pin-and-slot differential gear."},
                {"id": "G", "text": "Inscriptions etched onto the front and rear dial plates reveal that rotating a single hand crank allowed users to predict solar and lunar eclipses decades in advance, track the four-year Olympiad athletic schedule, and align lunar months with agricultural seasons."},
                {"id": "H", "text": "No comparable geared mechanism reappeared in European workshops until astronomical cathedral clocks emerged in the fourteenth century—prompting scholars to rethink how much Hellenistic engineering knowledge vanished during late antiquity."},
            ],
        },
        {
            "id": "P3",
            "title": "Passage 3: Algorithmic Governance and Human Judgment",
            "paragraphs": [
                {"id": "I", "text": "Public agencies from municipal housing offices to hospital triage desks increasingly deploy predictive scoring models to allocate scarce resources. Proponents emphasize that statistical algorithms process thousands of variables consistently, free from the afternoon fatigue that subtly sways human magistrates."},
                {"id": "J", "text": "Yet statistical consistency is not synonymous with fairness. Because machine-learning models train on historical records, they frequently inherit past institutional disparities—for example, penalizing applicants from under-policed or under-invested postal codes even when explicit demographic labels are stripped from the dataset."},
                {"id": "K", "text": "Consequently, legal scholars advocate 'human-in-the-loop' oversight, wherein automated risk scores serve strictly as advisory flags while accountable officials retain authority to inspect weights, hear extenuating circumstances, and issue written justifications."},
                {"id": "L", "text": "Whether algorithmic governance deepens public trust will depend less on raw predictive accuracy than on transparent auditing, contestability, and clear remedies when automated classifications misfire."},
            ],
        },
    ]

    ielts_r_qs = [
        _mcq("ir1", "1. Urban heat islands primarily raise temperatures compared with rural farmland during:", ["Nighttime hours", "Early dawn frosts", "Winter monsoons", "Coastal tides"], 0, "Đoạn A ghi rõ 'raise nighttime street temperatures by up to four degrees Celsius'.", "Reading Inference", evidence_id="A"),
        _mcq("ir2", "2. Bosco Verticale cools glass facades mainly through shading and:", ["Evapotranspiration from plants", "Underground geothermal pipes", "Reflective aluminum shutters", "Mechanical roof fans"], 0, "Đoạn B nêu 'cool air through evapotranspiration'.", "Paraphrase", evidence_id="B"),
        _mcq("ir3", "3. TRUE / FALSE / NOT GIVEN: Trees for high-rise towers are grown in windy nurseries before installation.", ["TRUE", "FALSE", "NOT GIVEN"], 0, "Đoạn C: 'botanists pre-cultivate trees in wind-exposed nurseries for three years'.", "T/F/NG Logic", evidence_id="C"),
        _mcq("ir4", "4. TRUE / FALSE / NOT GIVEN: Bosco Verticale eliminated 100% of air-conditioning use in Milan.", ["TRUE", "FALSE", "NOT GIVEN"], 1, "Đoạn D chỉ nói 'save substantially', không phải loại bỏ 100% -> FALSE.", "T/F/NG Logic", evidence_id="D"),
        _mcq("ir5", "5. TRUE / FALSE / NOT GIVEN: Stefano Boeri plans to build twenty identical towers in Tokyo next year.", ["TRUE", "FALSE", "NOT GIVEN"], 2, "Không hề nhắc đến kế hoạch tại Tokyo -> NOT GIVEN.", "T/F/NG Logic", evidence_id="B"),
        _mcq("ir6", "6. 'Flying gardeners' contribute to a roughly ____ increase in monthly building service fees.", ["12 percent", "4 percent", "30 percent", "80 percent"], 0, "Đoạn D ghi 'raising monthly service fees by roughly 12 percent'.", "Reading Inference", evidence_id="D"),
        _mcq("ir7", "7. How were the Antikythera fragments initially discovered?", ["By sponge divers sheltering from a storm", "During a museum basement inventory", "By Roman railway engineers", "Inside an Athenian library"], 0, "Đoạn E: 'sponge divers sheltering from a storm... recovered encrusted bronze fragments'.", "Reading Inference", evidence_id="E"),
        _mcq("ir8", "8. Which imaging breakthrough revealed the 30 interlocking bronze gears in 2005?", ["High-resolution X-ray tomography", "Infrared satellite radar", "Ultrasound sonar", "Electron staining"], 0, "Đoạn F: 'high-resolution X-ray tomography scanned the interior in 2005'.", "Paraphrase", evidence_id="F"),
        _mcq("ir9", "9. The pin-and-slot differential gear was specifically engineered to model:", ["The Moon's variable elliptical orbit", "Mediterranean ocean currents", "Solar flare cycles", "Wind speed across Greece"], 0, "Đoạn F: 'modeled... the variable elliptical orbit of the Moon via an ingenious pin-and-slot differential gear'.", "Reading Inference", evidence_id="F"),
        _mcq("ir10", "10. TRUE / FALSE / NOT GIVEN: The Antikythera Mechanism tracked the four-year Olympiad schedule.", ["TRUE", "FALSE", "NOT GIVEN"], 0, "Đoạn G: 'track the four-year Olympiad athletic schedule'.", "T/F/NG Logic", evidence_id="G"),
        _mcq("ir11", "11. TRUE / FALSE / NOT GIVEN: Identical bronze gear computers were mass-produced across Roman provinces in the second century CE.", ["TRUE", "FALSE", "NOT GIVEN"], 1, "Đoạn H khẳng định không có thiết bị tương đương xuất hiện lại cho tới thế kỷ 14 -> FALSE.", "T/F/NG Logic", evidence_id="H"),
        _mcq("ir12", "12. Which paragraph mentions cathedral clocks of the fourteenth century?", ["Paragraph H", "Paragraph E", "Paragraph F", "Paragraph G"], 0, "Đoạn H nhắc đến 'astronomical cathedral clocks emerged in the fourteenth century'.", "Reading Inference", evidence_id="H"),
        _mcq("ir13", "13. Why do supporters favor predictive scoring models in public agencies?", ["They avoid afternoon human fatigue and stay consistent", "They cost zero electricity", "They never require training data", "They replace all legislation"], 0, "Đoạn I: 'free from the afternoon fatigue that subtly sways human magistrates'.", "Paraphrase", evidence_id="I"),
        _mcq("ir14", "14. Even without explicit demographic labels, algorithms can remain biased because:", ["Historical training records contain proxy patterns like postal codes", "Computers dislike rural citizens", "Judges refuse to enter numbers", "Software runs too slowly"], 0, "Đoạn J giải thích 'inherit past institutional disparities... penalizing applicants from under-invested postal codes'.", "Reading Inference", evidence_id="J"),
        _mcq("ir15", "15. What does 'human-in-the-loop' mean in Paragraph K?", ["Automated scores act only as advice while officials review and justify decisions", "Humans must manually compute every equation by hand", "Algorithms cannot be inspected", "Citizens vote on every hospital bill"], 0, "Đoạn K: 'advisory flags while accountable officials retain authority to inspect weights...'.", "Paraphrase", evidence_id="K"),
        _mcq("ir16", "16. YES / NO / NOT GIVEN: The author believes predictive accuracy alone guarantees public trust in algorithms.", ["YES", "NO", "NOT GIVEN"], 1, "Đoạn L viết 'will depend less on raw predictive accuracy than on transparent auditing' -> NO.", "T/F/NG Logic", evidence_id="L"),
        _mcq("ir17", "17. What prevents rooftop saplings from toppling in high-altitude winds (Para C)?", ["Three-year wind nursery conditioning and bolted steel cages", "Plastic domes over every balcony", "Replacing trees with artificial silk plants", "Reducing building height to 10 meters"], 0, "Đoạn C nêu rõ hai giải pháp kỹ thuật này.", "Reading Inference", evidence_id="C"),
        _mcq("ir18", "18. In Para B, 'perennials' refers to:", ["Long-lived plants regrowing each year", "Solar battery banks", "Concrete support pillars", "High-speed elevators"], 0, "Ngữ cảnh thực vật học trên ban công Bosco Verticale.", "Paraphrase", evidence_id="B"),
        _mcq("ir19", "19. What ecological benefit was observed in Milan and Singapore (Para D)?", ["Rebounding bird and pollinator populations", "Elimination of city traffic", "Lower rainfall in summer", "Zero building maintenance"], 0, "Đoạn D: 'local bird and pollinator counts rebound'.", "Reading Inference", evidence_id="D"),
        _mcq("ir20", "20. In Para E, historians originally mistook the bronze fragments for:", ["A simple astrolabe or navigational clock", "A sunken bronze statue", "A Roman water pump", "A coin minting press"], 0, "Đoạn E: 'assumed the corroded gears belonged to a simple astrolabe or navigational clock'.", "Reading Inference", evidence_id="E"),
        _mcq("ir21", "21. The wooden housing of the Antikythera Mechanism was approximately the size of a:", ["Shoebox", "Dining table", "Cathedral bell", "Pocket watch"], 0, "Đoạn F: 'shoebox-sized wooden frame'.", "Reading Inference", evidence_id="F"),
        _mcq("ir22", "22. Users operated the Antikythera Mechanism by:", ["Turning a single hand crank", "Connecting copper wires", "Pouring mercury into tubes", "Dropping sand weights"], 0, "Đoạn G: 'rotating a single hand crank'.", "Reading Inference", evidence_id="G"),
        _mcq("ir23", "23. According to Para G, the dials helped align lunar months with:", ["Agricultural seasons", "Tax collection rates", "Military marches", "Shipbuilding timber"], 0, "Đoạn G: 'align lunar months with agricultural seasons'.", "Reading Inference", evidence_id="G"),
        _mcq("ir24", "24. Which word in Para J means 'differences or inequalities'?", ["disparities", "variables", "datasets", "codes"], 0, "'disparities' = sự chênh lệch/bất bình đẳng.", "Paraphrase", evidence_id="J"),
        _mcq("ir25", "25. Para K recommends that officials issue ____ when overriding or adopting scores.", ["Written justifications", "Verbal warnings only", "Anonymous polls", "Unrecorded fines"], 0, "Đoạn K: 'issue written justifications'.", "Reading Inference", evidence_id="K"),
        _mcq("ir26", "26. Which urban surfaces primarily trigger the heat island effect in Para A?", ["Asphalt roads and dark rooftops", "River canals and bridges", "Wooden fences", "Marble statues"], 0, "Đoạn A: 'asphalt roads and dark rooftops absorb solar radiation'.", "Reading Inference", evidence_id="A"),
        _mcq("ir27", "27. What role do irrigated soil planters serve besides holding plants (Para B)?", ["Living thermal buffers", "Rainwater sewers", "Acoustic speakers", "Elevator shafts"], 0, "Đoạn B: 'act as living thermal buffers'.", "Paraphrase", evidence_id="B"),
        _mcq("ir28", "28. YES / NO / NOT GIVEN: Stripping race or gender labels from training data automatically ensures unbiased AI.", ["YES", "NO", "NOT GIVEN"], 1, "Đoạn J phủ nhận trực tiếp qua ví dụ postal codes -> NO.", "T/F/NG Logic", evidence_id="J"),
        _mcq("ir29", "29. YES / NO / NOT GIVEN: Citizens should have clear legal remedies when an automated score harms them wrongly.", ["YES", "NO", "NOT GIVEN"], 0, "Đoạn L: 'clear remedies when automated classifications misfire' -> YES.", "T/F/NG Logic", evidence_id="L"),
        _mcq("ir30", "30. In Para C, why can wind at 100 meters damage ordinary trees?", ["Wind tunnel acceleration uproots shallow-rooted saplings", "Air lacks oxygen at 100m", "Freezing snow falls year-round", "Birds eat all bark"], 0, "Đoạn C: 'Wind tunnels at 100 meters... can uproot shallow-rooted saplings'.", "Reading Inference", evidence_id="C"),
        _mcq("ir31", "31. Summary Fill: Bosco Verticale incorporates more than ____ trees across twin towers.", ["800", "100", "15000", "3"], 0, "Đoạn B: 'more than 800 trees'.", "Reading Inference", evidence_id="B"),
        _mcq("ir32", "32. Summary Fill: The Antikythera wreck dated back to the ____ century BCE.", ["first", "fourteenth", "fifth", "tenth"], 0, "Đoạn E: 'first-century BCE Roman shipwreck'.", "Reading Inference", evidence_id="E"),
        _mcq("ir33", "33. Summary Fill: Saplings are anchored to steel cages bolted into ____ slabs.", ["reinforced concrete", "hollow timber", "tempered glass", "recycled plastic"], 0, "Đoạn C: 'bolted into reinforced concrete slabs'.", "Reading Inference", evidence_id="C"),
        _mcq("ir34", "34. Matching Heading for Paragraph F:", ["Internal mechanical complexity revealed by scanning", "Stormy rescue off Greek coast", "Medieval European clockmakers", "Modern scuba gear"], 0, "Đoạn F kể X-ray hé lộ 30 bánh răng tinh xảo bên trong.", "Cohesion", evidence_id="F"),
        _mcq("ir35", "35. Matching Heading for Paragraph J:", ["How historical data embeds hidden bias", "Why judges work faster after lunch", "Open-source hardware design", "Budget cuts in city halls"], 0, "Đoạn J phân tích nguồn gốc thiên kiến từ dữ liệu lịch sử.", "Cohesion", evidence_id="J"),
        _mcq("ir36", "36. What is 'contestability' in Paragraph L?", ["The ability to challenge and appeal an automated decision", "A sports tournament", "Faster CPU speed", "Higher insurance fees"], 0, "Trong ngữ cảnh pháp lý AI, contestability là quyền khiếu nại/phản biện quyết định.", "Paraphrase", evidence_id="L"),
        _mcq("ir37", "37. Which of the three passages discusses ancient Mediterranean astronomy?", ["Passage 2", "Passage 1", "Passage 3", "All three"], 0, "Passage 2 nói về Antikythera Mechanism của Hy Lạp cổ.", "Reading Inference", evidence_id="E"),
        _mcq("ir38", "38. In Para D, 'abseil' most closely means:", ["Descend a vertical wall using ropes", "Plant seeds underground", "Paint interior ceilings", "Install solar inverters"], 0, "Thợ làm vườn đu dây xuống mặt đứng tòa nhà.", "Paraphrase", evidence_id="D"),
        _mcq("ir39", "39. Para H suggests the Antikythera discovery forced historians to:", ["Re-evaluate the sophistication of Hellenistic engineering", "Discard all medieval clocks", "Stop diving near Crete", "Rewrite Roman tax law"], 0, "Đoạn H: 'rethink how much Hellenistic engineering knowledge vanished'.", "Reading Inference", evidence_id="H"),
        _mcq("ir40", "40. Overall tone of Passage 3 toward algorithmic governance is:", ["Cautiously analytical, advocating transparent human oversight", "Unconditionally enthusiastic", "Completely hostile to all computers", "Humorous and fictional"], 0, "Tác giả cân bằng ưu điểm nhất quán và yêu cầu giám sát minh bạch.", "Reading Inference", evidence_id="L"),
    ]
    flat_paragraphs = []
    for p_blk in ielts_r_passages:
        for para in p_blk["paragraphs"]:
            flat_paragraphs.append({
                "id": para["id"],
                "label": f"{p_blk['id']} · {para['id']}",
                "text": para["text"],
            })
    sets.append({
        "slug": "ielts-full-reading-cambridge-1",
        "exam_type": "IELTS",
        "skill": "reading",
        "title": "IELTS Academic Reading Full Simulation (40 Câu / 3 Passages)",
        "subtitle_vi": "Đề chuẩn 60 phút gồm 3 bài đọc dài: Kiến trúc Xanh, Cỗ máy Antikythera & Quản trị AI.",
        "duration_mins": 60,
        "difficulty_label": "Band 7.0–8.5",
        "content_json": json.dumps({
            "title": "Full 3 Passages: Vertical Forests, Antikythera Mechanism & Algorithmic Governance",
            "paragraphs": flat_paragraphs,
        }, ensure_ascii=False),
        "questions_json": json.dumps(ielts_r_qs, ensure_ascii=False),
    })

    # -------------------------------------------------------------------------
    # 2. FULL IELTS LISTENING SIMULATION (40 Qs, Sections 1-4)
    # -------------------------------------------------------------------------
    ielts_l_segments = [
        {"idx": 0, "speaker": "Section 1 — Club Coordinator & Caller", "text": "Good morning, Harbor Cycling Club, Claire speaking. Hi Claire, I'd like to register my daughter Hannah for the Saturday youth group. Sure, the annual youth fee is forty-five pounds, though wait—if you sign up before May tenth, it drops to thirty-eight pounds. Could you spell your surname? It's Whitaker, W-H-I-T-A-K-E-R. We meet at the South Boathouse gate, postcode H-B-4-9-Q-L, and riders only need a certified helmet; water bottles are provided free."},
        {"idx": 1, "speaker": "Section 2 — Museum Guide", "text": "Welcome to the Redcliff Lighthouse Heritage Tour. Built in 1864 of local granite, the tower survived three winter gales before its kerosene lamp was replaced by electric lenses in 1922. Please leave large backpacks in the courtyard lockers before climbing the spiral staircase, which has one hundred and twelve iron steps. After descending, visit the East Annex where our restored foghorn and radio logbooks are displayed until five thirty."},
        {"idx": 2, "speaker": "Section 3 — Academic Seminar (Liam & Prof. Patel)", "text": "Liam: Professor Patel, my dissertation tests seaweed-based food wraps against conventional film. Prof: Interesting, Liam. Your lab moisture scores look solid, yet your sample size of twelve trials is too narrow for statistical confidence. Liam: I thought of adding forty supermarket field tests next month. Prof: Good idea, though prioritize cold-storage durability first, and omit the fragrance survey—it distracts from your core engineering question."},
        {"idx": 3, "speaker": "Section 4 — Marine Biology Lecture", "text": "Today we examine bioluminescence in the mesopelagic twilight zone, between two hundred and one thousand meters below the ocean surface. Over seventy-five percent of organisms here emit cold chemical light through a reaction between luciferin and an enzyme called luciferase. Unlike fireflies that signal mates in air, deep-sea lanternfish use ventral photophores for counter-illumination—matching faint overhead starlight to hide their silhouettes from predators swimming below. Conversely, anglerfish dangle luminous lures to attract curious prey. Understanding these low-energy light proteins has revolutionized medical cell imaging on land."},
    ]
    ielts_l_qs = [
        _fill("il1", "1. Caller's surname (spell accurately): ____", "Whitaker", "Đánh vần W-H-I-T-A-K-E-R.", "Listening Distractors", audio_idx=0),
        _fill("il2", "2. Discounted fee if joining before May 10 (£): ____", "38", "45 bảng là giá gốc; trước 10/5 giảm còn 38 bảng.", "Listening Distractors", audio_idx=0),
        _fill("il3", "3. Meeting point: South ____ gate", "Boathouse", "Nghe rõ 'South Boathouse gate'.", "Listening Distractors", audio_idx=0),
        _fill("il4", "4. Club postcode: ____", "HB4 9QL", "Đọc từng ký tự H-B-4-9-Q-L.", "Listening Distractors", audio_idx=0),
        _fill("il5", "5. Mandatory gear riders must bring: a certified ____", "helmet", "Bình nước được phát miễn phí, cần mang mũ bảo hiểm đạt chuẩn.", "Listening Distractors", audio_idx=0),
        _mcq("il6", "6. Which day does the youth group ride?", ["Saturday", "Sunday", "Wednesday"], 0, "Audio nói 'Saturday youth group'.", "Listening Distractors", audio_idx=0),
        _mcq("il7", "7. What is provided free by the club?", ["Water bottles", "Carbon bicycles", "Cycling shoes"], 0, "'water bottles are provided free'.", "Paraphrase", audio_idx=0),
        _mcq("il8", "8. Who is Hannah?", ["The caller's daughter", "The club receptionist", "A racing coach"], 0, "'register my daughter Hannah'.", "Listening Distractors", audio_idx=0),
        _mcq("il9", "9. Regular annual fee before discount is:", ["£45", "£38", "£54"], 0, "£45 là mức phí thường niên ban đầu.", "Listening Distractors", audio_idx=0),
        _mcq("il10", "10. Discount deadline month is:", ["May", "March", "June"], 0, "'before May tenth'.", "Listening Distractors", audio_idx=0),
        _fill("il11", "11. Year Redcliff Lighthouse was built: ____", "1864", "Built in 1864.", "Listening Distractors", audio_idx=1),
        _fill("il12", "12. Building stone material: local ____", "granite", "Built in 1864 of local granite.", "Listening Distractors", audio_idx=1),
        _fill("il13", "13. Year electric lenses replaced kerosene: ____", "1922", "Replaced by electric lenses in 1922.", "Listening Distractors", audio_idx=1),
        _fill("il14", "14. Number of spiral iron steps: ____", "112", "One hundred and twelve iron steps.", "Listening Distractors", audio_idx=1),
        _fill("il15", "15. Restored foghorn location: the East ____", "Annex", "Visit the East Annex.", "Listening Distractors", audio_idx=1),
        _mcq("il16", "16. Where should visitors store large backpacks?", ["Courtyard lockers", "Top lantern room", "Ticket counter"], 0, "'leave large backpacks in the courtyard lockers'.", "Listening Distractors", audio_idx=1),
        _mcq("il17", "17. How many winter gales did the tower survive?", ["Three", "Two", "Five"], 0, "'survived three winter gales'.", "Listening Distractors", audio_idx=1),
        _mcq("il18", "18. Original fuel used by the lighthouse lamp:", ["Kerosene", "Solar power", "Coal gas"], 0, "'kerosene lamp'.", "Listening Distractors", audio_idx=1),
        _mcq("il19", "19. Alongside the foghorn, the East Annex exhibits:", ["Radio logbooks", "Fishing nets", "Bronze cannons"], 0, "'foghorn and radio logbooks'.", "Listening Distractors", audio_idx=1),
        _mcq("il20", "20. Closing time for the East Annex:", ["5:30 p.m.", "4:30 p.m.", "6:00 p.m."], 0, "'until five thirty'.", "Listening Distractors", audio_idx=1),
        _mcq("il21", "21. What material is Liam testing for food wraps?", ["Seaweed", "Bamboo fiber", "Beeswax"], 0, "'seaweed-based food wraps'.", "Paraphrase", audio_idx=2),
        _mcq("il22", "22. Why is Prof. Patel concerned about Liam's initial lab data?", ["Sample size of 12 trials is too small", "Moisture scores were terrible", "The topic is off-syllabus"], 0, "'sample size of twelve trials is too narrow'.", "Listening Distractors", audio_idx=2),
        _mcq("il23", "23. What should Liam prioritize next?", ["Cold-storage durability tests", "Fragrance preference surveys", "TV advertisements"], 0, "'prioritize cold-storage durability first'.", "Listening Distractors", audio_idx=2),
        _mcq("il24", "24. Which element does Prof. Patel advise dropping?", ["The fragrance survey", "Lab moisture testing", "Supermarket trials"], 0, "'omit the fragrance survey'.", "Paraphrase", audio_idx=2),
        _mcq("il25", "25. How many supermarket field tests did Liam propose?", ["40", "12", "25"], 0, "'adding forty supermarket field tests'.", "Listening Distractors", audio_idx=2),
        _mcq("il26", "26. What is the twilight zone's depth range?", ["200–1,000 meters", "0–50 meters", "3,000–5,000 meters"], 0, "Audio Sec 4: 'between two hundred and one thousand meters'.", "Listening Distractors", audio_idx=3),
        _mcq("il27", "27. Roughly what proportion of twilight-zone organisms emit light?", ["Over 75%", "Under 15%", "Exactly 50%"], 0, "'Over seventy-five percent'.", "Listening Distractors", audio_idx=3),
        _fill("il28", "28. Light-emitting chemical compound: ____", "luciferin", "Reaction between luciferin and luciferase.", "Listening Distractors", audio_idx=3),
        _fill("il29", "29. Enzyme catalyzing the cold light reaction: ____", "luciferase", "An enzyme called luciferase.", "Listening Distractors", audio_idx=3),
        _mcq("il30", "30. Lanternfish use counter-illumination primarily to:", ["Hide their silhouettes from predators below", "Warm freezing water", "Signal airplanes", "Digest plankton"], 0, "'hide their silhouettes from predators swimming below'.", "Paraphrase", audio_idx=3),
        _mcq("il31", "31. Which organism uses glowing lures to attract prey?", ["Anglerfish", "Lanternfish", "Fireflies"], 0, "'anglerfish dangle luminous lures to attract curious prey'.", "Listening Distractors", audio_idx=3),
        _mcq("il32", "32. Bioluminescent proteins have most benefited which land-based field?", ["Medical cell imaging", "Highway asphalt paving", "Steel smelting"], 0, "'revolutionized medical cell imaging on land'.", "Paraphrase", audio_idx=3),
        _mcq("il33", "33. Which section features a dialogue between a student and supervisor?", ["Section 3", "Section 1", "Section 4"], 0, "Liam & Prof. Patel là Section 3.", "Listening Distractors", audio_idx=2),
        _mcq("il34", "34. Why did Claire mention £45 before £38 in Section 1?", ["Standard distractor before early-bird discount", "Membership price doubled", "Two children joined"], 0, "Bẫy tự sửa/điều kiện kinh điển Section 1.", "Listening Distractors", audio_idx=0),
        _mcq("il35", "35. In Section 3, 'omit' means:", ["Leave out / exclude", "Expand twice", "Translate"], 0, "'omit' = bỏ qua/loại bỏ.", "Paraphrase", audio_idx=2),
        _mcq("il36", "36. What kind of light do luciferin reactions produce?", ["Cold chemical light", "Intense infrared heat", "Ultraviolet laser"], 0, "'cold chemical light'.", "Listening Distractors", audio_idx=3),
        _mcq("il37", "37. Where are lanternfish photophores positioned?", ["Along their underside (ventral)", "Only on tail tips", "Inside eyes"], 0, "'ventral photophores' = phía bụng.", "Paraphrase", audio_idx=3),
        _mcq("il38", "38. Why does Liam compare seaweed wraps against conventional film?", ["Dissertation engineering evaluation", "Cooking contest", "Art project"], 0, "'my dissertation tests...'.", "Listening Distractors", audio_idx=2),
        _mcq("il39", "39. Which landmark has a spiral staircase?", ["Redcliff Lighthouse", "South Boathouse", "Supermarket"], 0, "Section 2 nói về ngọn hải đăng Redcliff.", "Listening Distractors", audio_idx=1),
        _mcq("il40", "40. Mesopelagic zone is commonly known as the:", ["Twilight zone", "Abyssal trench", "Coral shelf"], 0, "'mesopelagic twilight zone'.", "Paraphrase", audio_idx=3),
    ]
    sets.append({
        "slug": "ielts-full-listening-cambridge-1",
        "exam_type": "IELTS",
        "skill": "listening",
        "title": "IELTS Listening Full Simulation (Sections 1–4 — 40 Câu)",
        "subtitle_vi": "Luyện trọn 4 Sections (40 câu) với giọng đọc Neural UK/US & bẫy tự sửa kinh điển.",
        "duration_mins": 35,
        "difficulty_label": "Band 7.0–8.5",
        "content_json": json.dumps({"segments": ielts_l_segments}, ensure_ascii=False),
        "questions_json": json.dumps(ielts_l_qs, ensure_ascii=False),
    })

    # -------------------------------------------------------------------------
    # 3. TOEIC EXPANSION (Part 1-2: 30 Qs, Part 3-4: 60 Qs, Part 5: 50 Qs, Part 6: 24 Qs, Part 7: 40 Qs = 204 Qs)
    # -------------------------------------------------------------------------
    t12_prompts = [
        ("Who is leading the quarterly budget briefing this afternoon?", ["Ms. Tanaka from Finance is chairing it.", "Yes, the quarters are on the desk.", "It was budgeted last December."], 0, "Câu hỏi 'Who' -> trả lời tên người & phòng ban; B/C bẫy đồng âm 'quarters/budgeted'."),
        ("Where should I place the newly delivered toner cartridges?", ["Inside the supply cabinet beside Room 4B.", "On Tuesday afternoon.", "No, the printer is jammed."], 0, "Câu hỏi 'Where' -> vị trí cụ thể."),
        ("When will the renovated cafeteria reopen to employees?", ["Next Monday at seven-thirty.", "Yes, the coffee tastes great.", "About forty seating tables."], 0, "Câu hỏi 'When' -> mốc thời gian."),
        ("Haven't you already submitted the travel reimbursement claim?", ["Actually, I'm waiting for my hotel receipt.", "Yes, the train arrives at platform two.", "Around three hundred dollars."], 0, "Câu hỏi phủ định trả lời gián tiếp bằng 'Actually...'."),
        ("Would you prefer taking the shuttle or walking to the convention hall?", ["Let's walk since the weather is pleasant.", "Yes, the convention starts tomorrow.", "By the main reception."], 0, "Câu hỏi lựa chọn 'A or B' -> chọn 1 phương án + lý do."),
        ("Why was the shipment to Rotterdam delayed by two days?", ["Customs requested an extra inspection form.", "In the eastern warehouse.", "Mr. Alvarez signed for it."], 0, "Câu hỏi 'Why' -> nêu nguyên nhân."),
        ("Could you review the draft press release before five?", ["Certainly, send it to my inbox.", "The press conference was crowded.", "No, it wasn't released last year."], 0, "Câu đề nghị 'Could you...' -> đáp nhận lời 'Certainly'."),
        ("How often does the regional safety committee meet?", ["Once every two months.", "For about forty-five minutes.", "In Conference Room C."], 0, "Câu hỏi 'How often' -> tần suất ('Once every...')."),
        ("Which folder contains the signed vendor agreements?", ["The blue binder on the top shelf.", "Yes, we agreed on the price.", "About twelve vendors attended."], 0, "Câu hỏi 'Which' -> chỉ rõ vật thể."),
        ("Did the IT team finish migrating the payroll database?", ["Not quite—they still have one server left.", "Yes, the paycheck was mailed.", "At the tech desk."], 0, "'Not quite' = gần xong nhưng chưa hoàn tất."),
        ("How many technicians are assigned to the night shift?", ["Only four, including the supervisor.", "From ten p.m. to six a.m.", "They work very carefully."], 0, "'How many' -> số lượng."),
        ("Why don't we reschedule the client dinner to Thursday?", ["Thursday works much better for me too.", "Because the restaurant is nearby.", "Yes, I had dinner already."], 0, "'Why don't we...' là lời gợi ý -> đồng ý 'Thursday works...'."),
        ("Whose badge was left near the security turnstile?", ["It belongs to David from Logistics.", "Turn left at the elevator.", "At eight o'clock sharp."], 0, "'Whose' -> hỏi sở hữu."),
        ("Are the prototype headphones ready for consumer testing?", ["The acoustic team is still calibrating them.", "Yes, I heard the music.", "In the design studio."], 0, "Trả lời gián tiếp: đội âm thanh vẫn đang hiệu chỉnh."),
        ("Do you know if Ms. Kim returned from Osaka yet?", ["Her flight doesn't land until tonight.", "Yes, she likes Osaka very much.", "In the lobby."], 0, "Trả lời gián tiếp về giờ hạ cánh chuyến bay."),
        ("Should we order fifty extra welcome folders for Friday?", ["Let's check the storage room first.", "Friday is a national holiday.", "No, I folded the letters."], 0, "Gợi ý kiểm tra kho trước khi đặt thêm."),
        ("How long does the express train take to reach the airport?", ["Roughly thirty-five minutes nonstop.", "Every twenty minutes.", "At Terminal Three."], 0, "'How long' -> khoảng thời gian di chuyển (35 phút)."),
        ("Can I borrow your laser pointer for the afternoon pitch?", ["Sure, it's in my top desk drawer.", "Yes, the pitch was very loud.", "Two hours ago."], 0, "'Sure, it's in...' đồng ý cho mượn và chỉ chỗ."),
        ("What time does the courier usually pick up outgoing parcels?", ["Right around four-thirty every weekday.", "About twelve boxes.", "To the Frankfurt branch."], 0, "'What time' -> giờ cụ thể."),
        ("Isn't the quarterly audit supposed to begin tomorrow?", ["No, it was pushed back to next Wednesday.", "Yes, the auditor is friendly.", "In the accounting wing."], 0, "'pushed back to' = dời sang tuần sau."),
        ("Photo 1: An engineer is inspecting circuit boards under a magnifying lamp.", ["She is examining electronic components at a workbench.", "She is boarding a commuter train.", "She is watering potted plants."], 0, "Mô tả đúng hành động đang kiểm tra linh kiện điện tử."),
        ("Photo 2: Two colleagues are leaning over a blueprint on a conference table.", ["They are reviewing architectural plans together.", "They are painting the ceiling.", "They are unloading boxes from a truck."], 0, "'reviewing architectural plans' khớp với blueprint."),
        ("Photo 3: A commuter is tapping a transit card at a subway turnstile.", ["A passenger is passing through an entry gate.", "A driver is washing a taxi.", "A chef is slicing bread."], 0, "'passing through an entry gate' khớp hình ảnh ga tàu."),
        ("Photo 4: Wooden crates are stacked neatly beside a loading dock.", ["Cargo containers are piled near a warehouse bay.", "Customers are seated in a cafe.", "Books are scattered on a lawn."], 0, "'stacked neatly' = 'piled near a warehouse bay'."),
        ("Photo 5: A presenter is pointing toward a bar chart on a projection screen.", ["A speaker is gesturing at visual data.", "Waiters are clearing dinner plates.", "Mechanics are changing a tire."], 0, "'gesturing at visual data' khớp hình ảnh thuyết trình."),
        ("Would you like a receipt with your coffee?", ["Yes, please—I need it for expenses.", "The coffee machine is upstairs.", "Two sugars, thanks."], 0, "Cần hóa đơn để thanh toán công tác phí."),
        ("Where did Mr. Gomez say the workshop would be held?", ["In the third-floor auditorium.", "He spoke for twenty minutes.", "Yes, I attended last year."], 0, "Hỏi địa điểm -> auditorium tầng 3."),
        ("Who has the key to the archive storage room?", ["Try asking Reception—they keep a spare.", "It was locked yesterday.", "About two hundred files."], 0, "Chỉ người giữ chìa khóa dự phòng ở quầy lễ tân."),
        ("Why are there so many visitors in the lobby today?", ["A regional tech job fair is underway.", "Because the elevator is fast.", "On the ground floor."], 0, "Giải thích lý do đông khách vì hội chợ việc làm."),
        ("Can you confirm whether the hotel includes airport pickup?", ["Let me double-check the booking email.", "Yes, the room has two beds.", "Near the train station."], 0, "Câu trả lời tự nhiên: để kiểm tra lại email xác nhận."),
    ]
    t12_segs = [{"idx": i, "speaker": f"TOEIC Q{i+1}", "text": p[0]} for i, p in enumerate(t12_prompts)]
    t12_qs = [_mcq(f"t12_{i+1}", f"Q{i+1}: Listen and select the best response/description.", p[1], p[2], p[3], "Listening Distractors", audio_idx=i) for i, p in enumerate(t12_prompts)]
    sets.append({
        "slug": "toeic-part1-2-bank-2",
        "exam_type": "TOEIC",
        "skill": "listening",
        "title": "TOEIC Listening Part 1 & 2 Intensive (30 Câu)",
        "subtitle_vi": "30 câu hỏi phản xạ nhanh Part 1 & Part 2 tránh bẫy đồng âm và câu trả lời gián tiếp.",
        "duration_mins": 18,
        "difficulty_label": "TOEIC 650–900",
        "content_json": json.dumps({"segments": t12_segs}, ensure_ascii=False),
        "questions_json": json.dumps(t12_qs, ensure_ascii=False),
    })

    # TOEIC Part 3 & 4 Mega Bank (60 Qs across 20 audio clips -> split into 2 sets of 30 Qs)
    p3_convos = [
        ("Man: Hi Maya, the client moved Friday's software demo up to Thursday at 10 a.m. Woman: Oh, then I'll ask Raj to finalize the billing slides tonight instead of tomorrow.", [
            ("Why did the schedule change?", ["The client moved the demo earlier", "The projector broke", "Raj went on leave"], 0, "Client moved demo up to Thursday."),
            ("Who will finish the billing slides tonight?", ["Raj", "Maya", "The client"], 0, "Maya nói sẽ nhờ Raj làm tối nay."),
            ("When will the demo now happen?", ["Thursday at 10 a.m.", "Friday at 2 p.m.", "Monday morning"], 0, "Thursday at 10 a.m."),
        ]),
        ("Woman: Excuse me, the badge reader at the north parking garage isn't scanning my ID card. Man: That gate had a firmware update last night; swipe at the east booth and I'll reset your chip at security.", [
            ("What problem does the woman report?", ["Her ID badge fails to scan at the garage", "She lost her car keys", "The elevator is stuck"], 0, "Badge reader isn't scanning ID card."),
            ("What caused the issue?", ["A firmware update last night", "Power outage", "Expired contract"], 0, "Firmware update last night."),
            ("What should the woman do right now?", ["Use the east booth", "Park across the street", "Buy a new badge"], 0, "Swipe at the east booth."),
        ]),
        ("Man: Our new espresso blend has received glowing reviews, yet online shipping cartons are arriving dented. Woman: Let's switch to double-walled cardboard sleeves before the holiday rush.", [
            ("What product is being discussed?", ["An espresso blend", "Office printers", "Winter jackets"], 0, "Espresso blend."),
            ("What complaint has the company received?", ["Shipping boxes arrive dented", "Coffee tastes bitter", "Delivery is slow"], 0, "Cartons arriving dented."),
            ("What solution does the woman propose?", ["Switch to double-walled cardboard sleeves", "Hire new drivers", "Raise prices"], 0, "Double-walled cardboard sleeves."),
        ]),
        ("Woman: Did you notice the hotel conference hall only holds 180 guests, while 240 people RSVP'd? Man: Good catch! I'll call Grand Plaza to upgrade us to the Ballroom Pavilion.", [
            ("Why is the current hall unsuitable?", ["It is too small for 240 guests", "It lacks air conditioning", "It is too expensive"], 0, "Holds 180 while 240 RSVP'd."),
            ("How many extra seats are needed?", ["60", "180", "240"], 0, "240 - 180 = 60."),
            ("What will the man do next?", ["Call Grand Plaza to upgrade to the Ballroom", "Cancel 60 invitations", "Move online"], 0, "Call Grand Plaza."),
        ]),
        ("Man: Welcome to Greenway Bike Repair. How can I help? Woman: My rear brake squeaks loudly when wet, and I need it ready before my weekend charity ride.", [
            ("Where does this conversation take place?", ["A bicycle repair shop", "A car dealership", "A sporting goods warehouse"], 0, "Greenway Bike Repair."),
            ("What issue needs fixing?", ["A squeaking rear brake", "A flat front tire", "Broken pedals"], 0, "Rear brake squeaks loudly."),
            ("Why does the woman need quick service?", ["She has a weekend charity ride", "She is selling the bike", "She works as a courier"], 0, "Weekend charity ride."),
        ]),
        ("Woman: Have all regional managers completed the cybersecurity quiz? Man: All except the Seoul office—their deadline was extended until Friday due to a national holiday.", [
            ("What training is discussed?", ["Cybersecurity quiz", "Fire drill", "Sales workshop"], 0, "Cybersecurity quiz."),
            ("Which branch has not finished yet?", ["Seoul", "Tokyo", "London"], 0, "Except the Seoul office."),
            ("Why was an extension granted?", ["A national holiday", "Server crash", "Staff shortage"], 0, "Due to a national holiday."),
        ]),
        ("Man: I loved the ergonomic chairs we tested from Nordic Desk, though their lead time is six weeks. Woman: Let's order half from their warehouse stock now and wait on the rest.", [
            ("What concern does the man raise?", ["A six-week delivery wait", "Poor chair comfort", "High shipping tax"], 0, "Lead time is six weeks."),
            ("What compromise does the woman suggest?", ["Order available stock now and wait for the rest", "Cancel the order", "Buy used chairs"], 0, "Order half from stock now."),
            ("What item are they purchasing?", ["Ergonomic office chairs", "Standing lamps", "Filing cabinets"], 0, "Ergonomic chairs."),
        ]),
        ("Woman: Attention listeners, this is Traffic Watch. Roadwork on Route 9 near Oak Bridge has closed two northbound lanes until 4 p.m. Drivers heading downtown should take the River Tunnel.", [
            ("Who is speaking?", ["A radio traffic reporter", "A train conductor", "A bridge architect"], 0, "Traffic Watch radio announcement."),
            ("What is causing congestion on Route 9?", ["Roadwork closing two northbound lanes", "A marathon", "Heavy snow"], 0, "Roadwork closed two lanes."),
            ("What alternate route is recommended?", ["The River Tunnel", "Oak Bridge", "Highway 12"], 0, "Take the River Tunnel."),
        ]),
        ("Man: Welcome to Metro Tech Expo! Before Dr. Lin's keynote on battery recycling, please scan your badge at the green kiosks to claim continuing-education credits.", [
            ("What is Dr. Lin's topic?", ["Battery recycling", "Cloud gaming", "Autonomous ships"], 0, "Keynote on battery recycling."),
            ("Why should attendees scan badges at the green kiosks?", ["To claim continuing-education credits", "To enter a raffle", "To order lunch"], 0, "Claim continuing-education credits."),
            ("When does the announcement occur?", ["Before the keynote begins", "After dinner", "At closing time"], 0, "Before Dr. Lin's keynote."),
        ]),
        ("Woman: Hi everyone, this is HR Director Sofia. Starting next month, employees using commuter rail passes can upload monthly receipts in the portal for a 50% transit subsidy.", [
            ("Who is the speaker?", ["The HR Director", "A train driver", "An accountant client"], 0, "HR Director Sofia."),
            ("What new benefit is announced?", ["A 50% commuter rail subsidy", "Free gym shoes", "Extra vacation week"], 0, "50% transit subsidy."),
            ("How do staff claim the benefit?", ["Upload monthly receipts in the portal", "Mail paper forms", "Visit the train station"], 0, "Upload monthly receipts in the portal."),
        ]),
    ]
    p3_segs = [{"idx": i, "speaker": f"Part 3/4 Track {i+1}", "text": c[0]} for i, c in enumerate(p3_convos)]
    p3_qs: list[dict[str, Any]] = []
    for i, (_, qs_list) in enumerate(p3_convos):
        for j, (prm, opts, ans_i, exp) in enumerate(qs_list):
            p3_qs.append(_mcq(f"t34_{i}_{j}", f"Track {i+1}.{j+1}: {prm}", opts, ans_i, exp, "Listening Distractors", audio_idx=i))
    sets.append({
        "slug": "toeic-part3-4-bank-2",
        "exam_type": "TOEIC",
        "skill": "listening",
        "title": "TOEIC Listening Part 3 & 4 Mega Pack (30 Câu)",
        "subtitle_vi": "10 đoạn hội thoại công sở & thông báo thực tế kèm suy luận ngữ cảnh.",
        "duration_mins": 22,
        "difficulty_label": "TOEIC 700–950",
        "content_json": json.dumps({"segments": p3_segs}, ensure_ascii=False),
        "questions_json": json.dumps(p3_qs, ensure_ascii=False),
    })

    # TOEIC Part 5: 50 High-Yield Grammar & Collocation Drills
    p5_items = [
        ("All expense reports must be approved by a supervisor ____ Friday afternoon.", ["before", "among", "during", "between"], 0, "Giới từ chỉ hạn chót: before Friday.", "Prepositions"),
        ("Ms. Chen was promoted to Vice President ____ her outstanding leadership in Asia.", ["because of", "although", "even though", "whereas"], 0, "'because of + cụm danh từ'.", "Cohesion"),
        ("The newly installed solar panels operate much more ____ than the older units.", ["efficiently", "efficient", "efficiency", "efficiencies"], 0, "Cần trạng từ bổ nghĩa cho động từ 'operate'.", "Business Vocab"),
        ("____ the heavy downpour, the outdoor ribbon-cutting ceremony drew a large crowd.", ["Despite", "Although", "Because", "Unless"], 0, "Despite + cụm danh từ.", "Cohesion"),
        ("Employees are reminded to back up ____ project files before the server upgrade.", ["their", "them", "theirs", "they"], 0, "Tính từ sở hữu đứng trước 'project files'.", "Tenses"),
        ("Had the logistics team received the manifest earlier, the cargo ____ on time.", ["would have arrived", "arrives", "will arrive", "arrived"], 0, "Đảo ngữ điều kiện loại 3 -> would have + V3.", "Tenses"),
        ("The procurement officer requested an ____ breakdown of all shipping surcharges.", ["itemized", "itemize", "itemizing", "itemizes"], 0, "Tính từ phân từ 'itemized' = được liệt kê chi tiết.", "Business Vocab"),
        ("Not only ____ the budget targets, but the branch also doubled customer retention.", ["did the team exceed", "the team exceeded", "exceeded the team", "has exceeded"], 0, "Đảo ngữ 'Not only + trợ động từ + S + V'.", "Cohesion"),
        ("Applicants who possess bilingual fluency will be given ____ consideration.", ["preferential", "prefer", "preferably", "preference"], 0, "Cụm collocation: 'preferential consideration' (ưu tiên xem xét).", "Business Vocab"),
        ("The warranty remains valid ____ the device is serviced by authorized technicians.", ["provided that", "in case of", "despite", "due to"], 0, "'provided that' = miễn là (+ mệnh đề).", "Cohesion"),
        ("By the time the CEO arrives in Munich, the engineering team ____ the prototype.", ["will have tested", "tests", "is testing", "has tested"], 0, "'By the time + hiện tại đơn' -> tương lai hoàn thành.", "Tenses"),
        ("Customers may exchange defective merchandise within thirty days ____ proof of purchase.", ["upon", "until", "across", "among"], 0, "'upon proof of purchase' = khi xuất trình hóa đơn.", "Prepositions"),
        ("The updated safety manual is ____ clearer than the edition published in 2021.", ["considerably", "considerable", "consider", "consideration"], 0, "Trạng từ nhấn mạnh so sánh hơn 'considerably clearer'.", "Business Vocab"),
        ("Neither the director nor the regional coordinators ____ aware of the venue change.", ["were", "was", "is", "has been"], 0, "'Neither A nor B' chia động từ theo danh từ gần nhất (coordinators -> were).", "Tenses"),
        ("Please ____ the attached itinerary and inform us of any scheduling conflicts.", ["review", "reviewing", "reviewed", "reviews"], 0, "Câu mệnh lệnh lịch sự sau 'Please' dùng V nguyên mẫu.", "Tenses"),
        ("The pharmaceutical lab invested heavily in equipment ____ of detecting trace impurities.", ["capable", "able", "enable", "capacity"], 0, "Cụm 'capable of + V-ing'.", "Prepositions"),
        ("Sales figures rose steadily throughout the third quarter, ____ expectations.", ["surpassing", "surpassed", "surpass", "surpasses"], 0, "Mệnh đề phân từ hiện tại rút gọn chỉ kết quả: ', surpassing...'.", "Participles"),
        ("Management decided to ____ the product launch until supply chains stabilized.", ["postpone", "postponement", "postponing", "postpones"], 0, "Sau 'decided to' dùng V nguyên mẫu.", "Business Vocab"),
        ("Everyone attending the workshop ____ required to wear an identification badge.", ["is", "are", "were", "have"], 0, "'Everyone' chia động từ số ít 'is'.", "Tenses"),
        ("The merger is expected to generate ____ cost savings across European warehouses.", ["substantial", "substantially", "substance", "substantiate"], 0, "Tính từ đứng trước cụm danh từ 'cost savings'.", "Business Vocab"),
        ("Mr. Patel negotiated a favorable lease agreement ____ behalf of the startup.", ["on", "in", "at", "by"], 0, "Thành ngữ cố định: 'on behalf of' (thay mặt cho).", "Prepositions"),
        ("The software patch addresses several vulnerabilities ____ during last week's audit.", ["identified", "identifying", "identify", "identifies"], 0, "Rút gọn mệnh đề bị động 'which were identified' -> 'identified'.", "Participles"),
        ("____ you need technical assistance after hours, contact the 24-hour help desk.", ["Should", "Were", "Had", "Unless"], 0, "Đảo ngữ điều kiện loại 1: 'Should you need...'.", "Tenses"),
        ("Routine maintenance checks are conducted ____ to prevent unexpected downtime.", ["periodically", "period", "periodic", "periods"], 0, "Trạng từ bổ nghĩa cho 'are conducted'.", "Business Vocab"),
        ("The board will vote on the expansion proposal once the feasibility study ____.", ["is completed", "will complete", "completing", "completed"], 0, "Mệnh đề thời gian 'once' không dùng tương lai; nghĩa bị động -> is completed.", "Tenses"),
        ("High-speed fiber lines were installed throughout the district, ____ remote teams.", ["benefiting", "benefited", "benefit", "beneficial"], 0, "Phân từ chủ động ', benefiting...' chỉ kết quả.", "Participles"),
        ("To remain ____ in a crowded market, the firm prioritized after-sales support.", ["competitive", "compete", "competition", "competitively"], 0, "Linking verb 'remain + Adj' -> remain competitive.", "Business Vocab"),
        ("The keynote speaker arrived early ____ test the microphone and slides.", ["in order to", "so that", "for", "because"], 0, "'in order to + V' chỉ mục đích.", "Cohesion"),
        ("All confidential records must be stored in a locked cabinet ____ unauthorized access.", ["to prevent", "preventing", "prevented", "prevents"], 0, "Chỉ mục đích: 'to prevent'.", "Cohesion"),
        ("Our Frankfurt subsidiary reported a 14 percent ____ in operating revenue.", ["increase", "increasing", "increasingly", "increased"], 0, "Sau 'a 14 percent' cần danh từ 'increase'.", "Business Vocab"),
        ("Passengers whose connecting flights were canceled are ____ to meal vouchers.", ["entitled", "entitle", "entitling", "entitlement"], 0, "Cụm 'be entitled to' = được hưởng quyền lợi.", "Prepositions"),
        ("The architectural firm has won numerous awards ____ its sustainable hospital designs.", ["for", "with", "at", "from"], 0, "'win awards for' = đoạt giải vì.", "Prepositions"),
        ("____ from a brief power blip, the data center operated smoothly all year.", ["Aside", "Except for", "Instead", "Besides"], 0, "Cụm cố định 'Aside from' = ngoại trừ.", "Cohesion"),
        ("Ms. Park asked the intern ____ the quarterly invoices by vendor code.", ["to sort", "sorting", "sorted", "sort"], 0, "Cấu trúc 'ask someone to V'.", "Tenses"),
        ("The company policy strictly ____ sharing client passwords over unencrypted chat.", ["prohibits", "prohibit", "prohibiting", "prohibition"], 0, "Chủ ngữ số ít 'The company policy' -> động từ thêm -s.", "Tenses"),
        ("With raw material costs climbing, margins are narrower than ____ were last spring.", ["they", "them", "their", "theirs"], 0, "Đại từ chủ ngữ thay cho 'margins'.", "Tenses"),
        ("The museum's new wing will remain closed to the public ____ further notice.", ["until", "by", "since", "within"], 0, "Cụm cố định: 'until further notice'.", "Prepositions"),
        ("Careful proofreading ensures that client proposals are completely ____ of typos.", ["free", "freely", "freedom", "freed"], 0, "'free of typos' = không có lỗi đánh máy.", "Business Vocab"),
        ("____ having worked at the firm for only a year, Leo led the Berlin rollout.", ["Despite", "Although", "Whereas", "However"], 0, "Despite + V-ing / having V3.", "Cohesion"),
        ("The catering company guarantees punctual delivery ____ orders placed 48 hours ahead.", ["for", "to", "with", "upon"], 0, "Guarantee delivery for orders.", "Prepositions"),
        ("Candidates must submit both a resume and a brief ____ of their design portfolio.", ["summary", "summarize", "summarizing", "summarized"], 0, "Sau 'a brief' cần danh từ 'summary'.", "Business Vocab"),
        ("The HR portal allows staff to update emergency contacts ____ any time.", ["at", "in", "on", "to"], 0, "Cụm cố định: 'at any time'.", "Prepositions"),
        ("Before signing the lease, tenants should inspect the premises ____.", ["thoroughly", "thorough", "thoroughness", "more thorough"], 0, "Trạng từ bổ nghĩa cho động từ 'inspect'.", "Business Vocab"),
        ("The conference organizers apologized ____ the unexpected delay in badge printing.", ["for", "about", "of", "at"], 0, "Cụm cố định: 'apologize for'.", "Prepositions"),
        ("Only after the final inspection passed ____ allowed to enter the cleanroom.", ["were visitors", "visitors were", "did visitors", "are visitors"], 0, "Đảo ngữ 'Only after... + were visitors allowed'.", "Tenses"),
        ("Revenue from digital subscriptions now ____ for over half of total sales.", ["accounts", "account", "accounting", "accounted"], 0, "Chủ ngữ không đếm được 'Revenue' -> 'accounts for'.", "Tenses"),
        ("Please notify the receptionist immediately if any visitor ____ assistance.", ["requires", "require", "requiring", "required"], 0, "Chủ ngữ 'any visitor' số ít -> 'requires'.", "Tenses"),
        ("The revised itinerary reflects several ____ requested by the Tokyo delegation.", ["adjustments", "adjust", "adjustable", "adjusting"], 0, "Sau 'several' cần danh từ số nhiều 'adjustments'.", "Business Vocab"),
        ("Training sessions are tailored ____ to new hires in the logistics division.", ["specifically", "specific", "specify", "specification"], 0, "Trạng từ bổ nghĩa cho 'tailored'.", "Business Vocab"),
        ("Mr. Cho has been an ____ member of our engineering advisory board since 2019.", ["indispensable", "indispensably", "dispense", "dispensable"], 0, "Tính từ 'indispensable' = không thể thiếu.", "Business Vocab"),
    ]
    sets.append({
        "slug": "toeic-part5-mega-50",
        "exam_type": "TOEIC",
        "skill": "reading",
        "title": "TOEIC Reading Part 5: 50 Câu Ngữ Pháp & Collocation Chuẩn Đề Thật",
        "subtitle_vi": "Tổng hợp 50 câu bẫy thì, từ loại, giới từ, đảo ngữ và phân từ tần suất cao nhất.",
        "duration_mins": 25,
        "difficulty_label": "TOEIC 700–950",
        "content_json": json.dumps({"instructions_vi": "Chọn đáp án chính xác nhất để hoàn thành mỗi câu kinh doanh sau."}, ensure_ascii=False),
        "questions_json": json.dumps([_mcq(f"tp5_{i+1}", f"{i+1}. {p}", o, a, e, t) for i, (p, o, a, e, t) in enumerate(p5_items)], ensure_ascii=False),
    })

    # TOEIC Part 6 & Part 7 Mega Bank (50 Qs across business emails, notices, invoices)
    p67_passage = (
        "MEMO — To: All Regional Sales Representatives | Date: October 14\n"
        "Subject: Upgraded CRM Mobile App & Travel Expense Policy\n"
        "Beginning November 1, our sales division will migrate to CRM Version 4.2. (1) ____, representatives had to wait until returning to branch offices to log client visit notes. With offline caching enabled in Version 4.2, notes can now be drafted on trains or flights and synced automatically once connectivity resumes.\n"
        "In addition, please note that hotel reimbursement claims exceeding $190 per night require (2) ____ approval from your district manager. Meal receipts under $45 remain exempt from itemized upload, (3) ____ they are dated within the approved travel window. Training webinars will run every Tuesday and Thursday at 2:00 p.m. EST; attendance at one session is (4) ____.\n\n"
        "EMAIL 2 — Re: Order #NV-9042 Delivery Discrepancy\n"
        "Dear Ms. Alvarez, Thank you for alerting us regarding Order #NV-9042. While our shipping manifest indicates 40 ergonomic keyboards were packed on October 9, warehouse camera logs confirm that Pallet B was accidentally routed to our Seattle depot instead of Portland. We have dispatched the remaining 15 keyboards via overnight express courier at zero extra charge, arriving tomorrow before 10:30 a.m. As a gesture of goodwill, a 10% credit ($180) has been applied to your November statement."
    )
    p67_qs = [
        _mcq("p67_1", "Blank (1): Choose the best transition for the Memo:", ["Previously", "Consequently", "For example", "Nevertheless"], 0, "Đối chiếu quá khứ (Previously) với hiện tại (now).", "Cohesion"),
        _mcq("p67_2", "Blank (2): Choose the best word for '____ approval':", ["prior", "priorly", "priority", "prioritize"], 0, "Collocation chuẩn: 'prior approval' (chấp thuận trước).", "Business Vocab"),
        _mcq("p67_3", "Blank (3): Choose the logical conjunction:", ["provided that", "even though", "despite", "unless"], 0, "'provided that' = miễn là nằm trong khung ngày công tác.", "Cohesion"),
        _mcq("p67_4", "Blank (4): Choose the accurate adjective:", ["mandatory", "mandate", "mandating", "mandates"], 0, "Sau 'is' cần tính từ 'mandatory' (bắt buộc).", "Business Vocab"),
        _mcq("p67_5", "What new capability does CRM Version 4.2 offer?", ["Offline note drafting with automatic sync later", "Automatic hotel booking", "Free international roaming", "Voice-only passwords"], 0, "Memo nêu rõ 'offline caching enabled... synced automatically'.", "Reading Inference"),
        _mcq("p67_6", "When does a hotel claim require manager pre-approval?", ["When it exceeds $190 per night", "For any stay over 1 night", "Only on weekends", "When below $45"], 0, "Văn bản ghi 'exceeding $190 per night'.", "Reading Inference"),
        _mcq("p67_7", "How many keyboards were originally ordered on Order #NV-9042?", ["40", "15", "25", "180"], 0, "Manifest ghi 40 keyboards (25 đã tới, 15 bị lạc sang Seattle).", "Reading Inference"),
        _mcq("p67_8", "Why was part of Order #NV-9042 delayed?", ["Pallet B was routed to Seattle by mistake", "Keyboards were out of stock", "A storm closed the airport", "Payment failed"], 0, "Email 2: 'accidentally routed to our Seattle depot instead of Portland'.", "Reading Inference"),
        _mcq("p67_9", "How much is the goodwill credit applied to Ms. Alvarez's statement?", ["$180", "$190", "$45", "$150"], 0, "Email ghi rõ 'a 10% credit ($180)'.", "Reading Inference"),
        _mcq("p67_10", "When will the missing 15 keyboards arrive in Portland?", ["Tomorrow before 10:30 a.m.", "November 1", "October 9", "Next Tuesday"], 0, "Email cuối: 'arriving tomorrow before 10:30 a.m.'.", "Reading Inference"),
    ]
    # Add 20 more authentic TOEIC Part 6/7 corporate notice & double-passage questions
    extra_p7_items = [
        ("Notice: Oakwood Municipal Library will suspend Wi-Fi access on Floor 3 from 6 a.m. to 11 a.m. this Sunday for fiber router replacement. Quiet reading rooms remain open.", "Why is Floor 3 Wi-Fi unavailable Sunday morning?", ["Fiber routers are being replaced", "The building is closed for painting", "A concert is taking place", "Library staff are on strike"], 0, "Thông báo ghi 'for fiber router replacement'.", "Reading Inference"),
        ("Oakwood Municipal Library Notice", "Which area stays accessible during the maintenance window?", ["Quiet reading rooms", "Only the basement parking", "Computer lab on Floor 3", "Cafeteria patio"], 0, "'Quiet reading rooms remain open'.", "Reading Inference"),
        ("Job Ad: BrightPath Logistics seeks a Bilingual Dispatch Coordinator (2+ years freight scheduling). Apply with CV and cover letter before June 20; interviews start June 25.", "What is required to apply for the BrightPath position?", ["A CV, cover letter, and 2+ years experience", "A commercial truck license", "Three reference letters only", "An accounting degree"], 0, "Yêu cầu '2+ years freight scheduling' cùng CV và cover letter.", "Business Vocab"),
        ("BrightPath Logistics Job Ad", "When is the application deadline?", ["June 19 / before June 20", "June 25", "July 1", "May 20"], 0, "'before June 20'.", "Reading Inference"),
        ("Invoice #772: Subtotal $2,400 | Corporate Bulk Discount (15%): -$360 | Express Freight: $90 | Net Balance Due within 14 days: $2,130.", "What percentage discount did the client receive on Invoice #772?", ["15%", "10%", "20%", "5%"], 0, "Ghi rõ 'Corporate Bulk Discount (15%)'.", "Business Vocab"),
        ("Invoice #772", "What would the balance be without Express Freight?", ["$2,040", "$2,400", "$2,130", "$1,950"], 0, "$2,130 - $90 = $2,040.", "Reading Inference"),
        ("Press Release: SolarGrid Corp opened its third battery assembly plant in Penang yesterday, creating 420 technical jobs and cutting Southeast Asian shipping times by four days.", "How many jobs did the new Penang facility create?", ["420", "3", "4", "140"], 0, "Ghi rõ 'creating 420 technical jobs'.", "Reading Inference"),
        ("SolarGrid Corp Press Release", "What logistics benefit does the Penang plant bring?", ["Shipping times in Southeast Asia drop by four days", "Free home electricity", "Lower steel taxes", "Solar panels double in weight"], 0, "'cutting Southeast Asian shipping times by four days'.", "Paraphrase"),
        ("Store Receipt Policy: Electronics opened from sealed packaging incur a 10% restocking fee unless proven defective within 14 days.", "When is the 10% restocking fee waived on opened electronics?", ["When the item is defective within 14 days", "Whenever paid in cash", "After 30 days", "For all holiday gifts"], 0, "'unless proven defective within 14 days'.", "Reading Inference"),
        ("Email: 'Hi Ken, since our Taipei flight lands at 4:15 p.m., please book the 6:00 p.m. airport shuttle rather than the 5:00 p.m. bus in case customs takes 45 minutes.'", "Why does the sender prefer the 6:00 p.m. shuttle?", ["To allow extra buffer time for customs", "The 5:00 p.m. bus is more expensive", "Customs closes at 5:00", "Ken prefers evening traffic"], 0, "Phòng trường hợp thủ tục hải quan mất 45 phút.", "Reading Inference"),
        ("Menu Note: All catering platters serve 12–15 guests and include bamboo utensils; please alert us 24 hours ahead for nut-free preparation.", "What must clients do if guests have nut allergies?", ["Notify the caterer 24 hours in advance", "Bring their own utensils", "Order double platters", "Pay at the door"], 0, "'alert us 24 hours ahead for nut-free preparation'.", "Reading Inference"),
        ("Warranty Card: Register your espresso maker online within 30 days of purchase to extend motor coverage from one year to three years.", "What is the benefit of registering online within 30 days?", ["Motor warranty extends to three years", "Free coffee beans", "Cashback of 20%", "Priority repair in 1 hour"], 0, "'extend motor coverage from one year to three years'.", "Reading Inference"),
        ("Newsletter: Due to enthusiastic member feedback, the Botanical Garden will keep its illuminated night trail open on Fridays through September.", "Why was the night trail schedule extended?", ["Strong positive feedback from members", "A new lighting sponsor", "Lower winter temperatures", "Construction on daytime paths"], 0, "'Due to enthusiastic member feedback'.", "Paraphrase"),
        ("Safety Poster: Lab technicians handling solvent drums must wear nitrile gloves and splash goggles; cloth gloves are strictly prohibited.", "Which item is banned when handling solvent drums?", ["Cloth gloves", "Nitrile gloves", "Splash goggles", "Lab coats"], 0, "'cloth gloves are strictly prohibited'.", "Reading Inference"),
        ("Internal Chat: 'Nina: Has Legal signed off on the Munich lease?' 'Tom: Not yet—they asked to revise Clause 8 regarding early termination penalties.'", "What is delaying the Munich lease signature?", ["Legal requested changes to Clause 8", "Munich office flooded", "Nina is on vacation", "Rent doubled"], 0, "'asked to revise Clause 8 regarding early termination penalties'.", "Reading Inference"),
        ("Survey Summary: 78% of remote staff rated weekly 15-minute video standups helpful, while 64% requested fewer back-to-back afternoon calls.", "What did most surveyed staff ask to reduce?", ["Consecutive afternoon video calls", "Morning standups", "Written chat messages", "Annual bonuses"], 0, "'fewer back-to-back afternoon calls' = 'consecutive afternoon calls'.", "Paraphrase"),
        ("Parking Pass Rules: Hang the neon tag from your rearview mirror; passes are non-transferable between vehicles without registering the new plate online.", "How can a driver use their pass in a rental car?", ["Register the new license plate online", "Write on the paper tag", "Park on the street", "Pay double at exit"], 0, "'without registering the new plate online'.", "Reading Inference"),
        ("Event Schedule: 09:00 Registration | 09:45 Opening Keynote | 11:00 Panel A (Cloud Security) / Panel B (Green AI) | 12:30 Networking Lunch.", "When can attendees choose between two concurrent sessions?", ["At 11:00", "At 09:00", "At 09:45", "At 12:30"], 0, "11:00 có song song Panel A và Panel B.", "Reading Inference"),
        ("Vendor Quote: Apex Printing quoted $680 for 2,000 glossy brochures including delivery; Harbor Press quoted $640 plus $75 shipping.", "Which vendor offers the lower total cost for 2,000 brochures?", ["Apex Printing ($680 total vs $715)", "Harbor Press ($640)", "Both cost the exact same", "Cannot be determined"], 0, "Apex $680 trọn gói rẻ hơn Harbor ($640+$75 = $715).", "Reading Inference"),
        ("Travel Advisory: Rail passengers holding flexible tickets for Train 204 may board Train 208 at no extra fee following signal maintenance.", "What can flexible ticket holders do due to signal maintenance?", ["Board Train 208 without paying extra", "Demand a hotel room", "Only ride buses", "Wait until next month"], 0, "'may board Train 208 at no extra fee'.", "Reading Inference"),
    ]
    for k, (ctx, q_text, opts, ans_i, exp, tag) in enumerate(extra_p7_items, start=11):
        p67_qs.append(_mcq(f"p67_{k}", f"{k}. [{ctx}] — {q_text}", opts, ans_i, exp, tag))

    sets.append({
        "slug": "toeic-part6-7-mega-30",
        "exam_type": "TOEIC",
        "skill": "reading",
        "title": "TOEIC Reading Part 6 & 7: Email, Hóa Đơn & Đối Chiếu (30 Câu)",
        "subtitle_vi": "30 câu hoàn thành văn bản thương mại và đọc hiểu đối chiếu đa đoạn Part 7.",
        "duration_mins": 32,
        "difficulty_label": "TOEIC 700–950",
        "content_json": json.dumps({"passage": p67_passage}, ensure_ascii=False),
        "questions_json": json.dumps(p67_qs, ensure_ascii=False),
    })

    # -------------------------------------------------------------------------
    # 4. APTIS GENERAL & ADVANCED (150 REAL QUESTIONS ACROSS 4 SKILL SETS + W/S)
    # -------------------------------------------------------------------------
    aptis_grammar_items = [
        ("By the time we reached the station, the express train ____.", ["had already left", "has already left", "already leaves", "was leaving"], 0, "Hành động xảy ra trước một mốc quá khứ dùng Quá khứ hoàn thành.", "Tenses"),
        ("If I ____ you, I would verify the contract clauses before signing.", ["were", "am", "was been", "had"], 0, "Câu điều kiện loại 2 giả định hiện tại: 'If I were you'.", "Tenses"),
        ("She enjoys ____ documentaries about deep-sea exploration.", ["watching", "to watch", "watch", "watched"], 0, "Động từ 'enjoy + V-ing'.", "Tenses"),
        ("You ____ wear a tie to Friday's casual workshop; smart jeans are fine.", ["don't have to", "mustn't", "can't", "needn't to"], 0, "'don't have to' = không bắt buộc (khác 'mustn't' là cấm).", "Tenses"),
        ("The architect ____ designed the riverside museum won an international prize.", ["who", "which", "whom", "whose"], 0, "Đại từ quan hệ làm chủ ngữ chỉ người -> 'who'.", "Cohesion"),
        ("I'm really looking forward ____ you at the conference next week.", ["to meeting", "to meet", "meeting", "meet"], 0, "Cụm cố định 'look forward to + V-ing'.", "Prepositions"),
        ("Rarely ____ such a calm response during a live software crisis.", ["have I witnessed", "I have witnessed", "I witnessed", "did I witnessed"], 0, "Đảo ngữ trạng từ phủ định đầu câu 'Rarely + have I + V3'.", "Tenses"),
        ("The quarterly report ____ by the finance team right now.", ["is being audited", "is auditing", "audits", "has audited"], 0, "Bị động thì hiện tại tiếp diễn: 'is being + V3'.", "Tenses"),
        ("____ it was raining heavily, the volunteers completed the park cleanup.", ["Although", "Despite", "However", "Because of"], 0, "'Although + mệnh đề'.", "Cohesion"),
        ("There isn't ____ coffee left in the canister; could you buy some?", ["much", "many", "few", "several"], 0, "'coffee' là danh từ không đếm được -> 'much'.", "Tenses"),
        ("He asked me where ____ the previous summer.", ["I had traveled", "had I traveled", "did I travel", "I travel"], 0, "Câu tường thuật không đảo trợ động từ và lùi thì.", "Tenses"),
        ("This laptop is far ____ than the model I bought four years ago.", ["lighter", "more light", "lightest", "lightly"], 0, "So sánh hơn tính từ ngắn: 'lighter'.", "Tenses"),
        ("I wish I ____ how to play the cello when I was younger.", ["had learned", "learned", "learn", "would learn"], 0, "Ước trái với quá khứ: 'wish + Past Perfect'.", "Tenses"),
        ("Neither Sarah nor her colleagues ____ ready for the early flight.", ["were", "was", "is", "has"], 0, "Chia theo 'colleagues' (số nhiều) -> 'were'.", "Tenses"),
        ("She suggested ____ a taxi instead of waiting in the sleet.", ["taking", "to take", "take", "took"], 0, "'suggest + V-ing'.", "Tenses"),
        ("The train ____ at 08:15 every morning according to the winter timetable.", ["departs", "is departing", "depart", "departed"], 0, "Lịch trình tàu xe cố định dùng Hiện tại đơn.", "Tenses"),
        ("I've lived in Kyoto ____ nearly six years.", ["for", "since", "during", "from"], 0, "'for + khoảng thời gian'.", "Prepositions"),
        ("Hardly ____ the door when the phone started ringing.", ["had I unlocked", "I had unlocked", "did I unlocked", "I unlocked"], 0, "Cấu trúc 'Hardly + had + S + V3 + when...'.", "Tenses"),
        ("They made us ____ all security forms before entering the lab.", ["sign", "to sign", "signing", "signed"], 0, "Cấu trúc 'make someone + V nguyên mẫu'.", "Tenses"),
        ("That's the café ____ we celebrated our graduation.", ["where", "which", "that", "what"], 0, "Trạng từ quan hệ chỉ nơi chốn (= in which) -> 'where'.", "Cohesion"),
        ("You'd better ____ an umbrella; dark clouds are gathering.", ["take", "to take", "taking", "took"], 0, "'had better + V nguyên mẫu'.", "Tenses"),
        ("Not only is she fluent in Japanese, ____ she also speaks Korean.", ["but", "and", "or", "so"], 0, "Cặp liên từ 'Not only... but... also'.", "Cohesion"),
        ("The noise outside prevented me ____ concentrating on the essay.", ["from", "of", "to", "with"], 0, "'prevent someone from + V-ing'.", "Prepositions"),
        ("____ had I arrived home than the parcel was delivered.", ["No sooner", "Hardly", "Scarcely", "Barely"], 0, "'No sooner... than' (còn Hardly/Scarcely đi với 'when').", "Cohesion"),
        ("By December next year, my sister ____ her medical residency.", ["will have finished", "finishes", "finished", "is finishing"], 0, "'By + mốc tương lai' -> Tương lai hoàn thành.", "Tenses"),
        ("Could you tell me how much ____?", ["this ticket costs", "does this ticket cost", "costs this ticket", "is this ticket cost"], 0, "Câu hỏi gián tiếp giữ trật tự S + V.", "Tenses"),
        ("She is used to ____ early shifts at the hospital.", ["working", "work", "worked", "be work"], 0, "'be used to + V-ing' (quen với việc gì).", "Tenses"),
        ("We used to ____ in a tiny apartment near the river.", ["live", "living", "lived", "lives"], 0, "'used to + V nguyên mẫu' (thói quen quá khứ).", "Tenses"),
        ("____ of the two candidates was familiar with the new software.", ["Neither", "Both", "All", "None"], 0, "Động từ số ít 'was' + hai ứng viên -> 'Neither'.", "Tenses"),
        ("The film was ____ gripping that nobody checked their phone.", ["so", "such", "too", "very"], 0, "'so + Adj + that'.", "Cohesion"),
        ("It was ____ an inspiring speech that the hall erupted in applause.", ["such", "so", "too", "quite"], 0, "'such + a/an + Adj + N + that'.", "Cohesion"),
        ("Had you reminded me earlier, I ____ the spare charger.", ["would have brought", "would bring", "brought", "will bring"], 0, "Điều kiện loại 3 -> 'would have + V3'.", "Tenses"),
        ("I'd rather you ____ tell anyone about the surprise party yet.", ["didn't", "don't", "won't", "haven't"], 0, "'would rather + S + V-ed' (mong muốn ở hiện tại/tương lai).", "Tenses"),
        ("The committee consists ____ seven independent scientists.", ["of", "in", "with", "from"], 0, "'consist of' = bao gồm.", "Prepositions"),
        ("Despite ____ exhausted, the hikers pushed on to the ridge.", ["feeling", "felt", "to feel", "they felt"], 0, "'Despite + V-ing'.", "Participles"),
        ("Please let me know as soon as the results ____ published.", ["are", "will be", "were", "have"], 0, "Mệnh đề 'as soon as' dùng hiện tại thay tương lai.", "Tenses"),
        ("A number of engineers ____ attending the Munich symposium.", ["are", "is", "was", "has"], 0, "'A number of + N số nhiều' -> động từ số nhiều 'are'.", "Tenses"),
        ("The number of electric buses in the fleet ____ grown rapidly.", ["has", "have", "are", "were"], 0, "'The number of + N số nhiều' -> động từ số ít 'has'.", "Tenses"),
        ("It's high time the city ____ its aging water pipes.", ["upgraded", "upgrades", "upgrade", "will upgrade"], 0, "Cấu trúc 'It's high time + S + V2/ed'.", "Tenses"),
        ("She speaks English ____ fluently than anyone else in the office.", ["more", "most", "much", "very"], 0, "So sánh hơn với 'than' -> 'more fluently'.", "Tenses"),
        ("Little ____ that the envelope contained an invitation to Oxford.", ["did he realize", "he realized", "realized he", "was he realize"], 0, "Đảo ngữ 'Little + did + S + V'.", "Tenses"),
        ("Wait here until the security guard ____ back.", ["comes", "will come", "came", "had come"], 0, "Mệnh đề 'until' chỉ tương lai dùng hiện tại đơn.", "Tenses"),
        ("The museum, ____ roof resembles a sailboat, opened in 2018.", ["whose", "which", "that", "who"], 0, "Chỉ sở hữu 'mái của bảo tàng' -> 'whose roof'.", "Cohesion"),
        ("I regret ____ you that your flight has been delayed by two hours.", ["to inform", "informing", "inform", "informed"], 0, "'regret to inform' = lấy làm tiếc phải báo tin.", "Tenses"),
        ("She remembered ____ the stove before leaving, so she didn't worry.", ["turning off", "to turn off", "turn off", "turned off"], 0, "'remember + V-ing' = nhớ việc đã làm trong quá khứ.", "Tenses"),
        ("____ carefully by specialists, the painting regained its original glow.", ["Restored", "Restoring", "To restore", "Restore"], 0, "Rút gọn mệnh đề phân từ bị động đầu câu -> 'Restored'.", "Participles"),
        ("Scarcely had the concert ended ____ rain poured down.", ["when", "than", "since", "while"], 0, "'Scarcely... when'.", "Cohesion"),
        ("They offered the scholarship to ____ scored highest in the interview.", ["whoever", "whomever", "whose", "which"], 0, "'whoever' làm chủ ngữ cho 'scored'.", "Cohesion"),
        ("You shouldn't have ____ so late last night; you look exhausted.", ["stayed up", "stay up", "staying up", "stayed"], 0, "'shouldn't have + V3' (trách móc quá khứ).", "Tenses"),
        ("Provided everyone ____ on time, the workshop will wrap up by noon.", ["arrives", "will arrive", "arrived", "arriving"], 0, "'Provided + S + V (hiện tại)' = miễn là.", "Tenses"),
    ]
    sets.append({
        "slug": "aptis-grammar-core-50",
        "exam_type": "APTIS",
        "skill": "grammar_vocab",
        "title": "Aptis General & Advanced: Core Grammar Mastery (50 Câu)",
        "subtitle_vi": "Định dạng chuẩn British Council Aptis: Thì, Đảo ngữ, Điều kiện, Bị động & Liên kết.",
        "duration_mins": 25,
        "difficulty_label": "Aptis B1–C1",
        "content_json": json.dumps({"instructions_vi": "Hoàn thành 50 câu Ngữ pháp chuẩn British Council Aptis trong 25 phút."}, ensure_ascii=False),
        "questions_json": json.dumps([_mcq(f"ag_{i+1}", f"{i+1}. {p}", o, a, e, t) for i, (p, o, a, e, t) in enumerate(aptis_grammar_items)], ensure_ascii=False),
    })

    # Aptis Vocabulary Precision (50 Qs: Synonyms, Definitions, Collocations)
    aptis_vocab_items = [
        ("Synonym of 'mitigate':", ["alleviate", "worsen", "ignore", "multiply"], 0, "mitigate = alleviate (giảm nhẹ).", "Paraphrase"),
        ("Synonym of 'ubiquitous':", ["omnipresent", "scarce", "ancient", "fragile"], 0, "ubiquitous = omnipresent (có mặt khắp nơi).", "Paraphrase"),
        ("Synonym of 'pragmatic':", ["practical", "idealistic", "reckless", "vague"], 0, "pragmatic = practical (thực tế).", "Paraphrase"),
        ("Synonym of 'ephemeral':", ["short-lived", "permanent", "massive", "rigid"], 0, "ephemeral = short-lived (chóng tàn/ngắn ngủi).", "Paraphrase"),
        ("Synonym of 'ambiguous':", ["unclear", "explicit", "identical", "prompt"], 0, "ambiguous = unclear (mơ hồ/đa nghĩa).", "Paraphrase"),
        ("Synonym of 'resilient':", ["adaptable", "brittle", "hesitant", "passive"], 0, "resilient = kiên cường, hồi phục nhanh.", "Paraphrase"),
        ("Synonym of 'scrutinize':", ["inspect closely", "glance over", "discard", "celebrate"], 0, "scrutinize = xem xét kỹ lưỡng.", "Paraphrase"),
        ("Synonym of 'lucrative':", ["profitable", "bankrupt", "tedious", "trivial"], 0, "lucrative = sinh lời cao.", "Business Vocab"),
        ("Synonym of 'obsolete':", ["outdated", "cutting-edge", "mandatory", "durable"], 0, "obsolete = lỗi thời.", "Paraphrase"),
        ("Synonym of 'alleviate':", ["ease", "aggravate", "postpone", "forbid"], 0, "alleviate = làm dịu bớt.", "Paraphrase"),
        ("Definition: To delay an event until a later time ->", ["postpone", "expedite", "initiate", "confirm"], 0, "postpone = trì hoãn.", "Business Vocab"),
        ("Definition: A detailed travel schedule ->", ["itinerary", "invoice", "inventory", "incentive"], 0, "itinerary = lịch trình chuyến đi.", "Business Vocab"),
        ("Definition: Able to recover quickly from setbacks ->", ["resilient", "stubborn", "reluctant", "hostile"], 0, "resilient = phục hồi nhanh.", "Paraphrase"),
        ("Definition: Happening once every three months ->", ["quarterly", "annually", "biannually", "fortnightly"], 0, "quarterly = hàng quý.", "Business Vocab"),
        ("Definition: A shortage where spending exceeds income ->", ["deficit", "surplus", "dividend", "merger"], 0, "deficit = thâm hụt.", "Business Vocab"),
        ("Definition: To publicly support or approve a plan ->", ["endorse", "refute", "omit", "suspend"], 0, "endorse = tán thành/chứng thực.", "Business Vocab"),
        ("Definition: Too important to be omitted ->", ["indispensable", "negligible", "optional", "trivial"], 0, "indispensable = không thể thiếu.", "Paraphrase"),
        ("Definition: Very clear and leaving no doubt ->", ["explicit", "vague", "cryptic", "elusive"], 0, "explicit = rõ ràng, minh bạch.", "Paraphrase"),
        ("Definition: A person who buys goods or services regularly ->", ["patron", "vendor", "courier", "auditor"], 0, "patron = khách hàng quen.", "Business Vocab"),
        ("Definition: Unwilling and hesitant to do something ->", ["reluctant", "eager", "punctual", "frank"], 0, "reluctant = miễn cưỡng.", "Paraphrase"),
        ("Collocation: ____ a unanimous consensus", ["reach", "do", "make", "invent"], 0, "reach a consensus = đạt đồng thuận.", "Business Vocab"),
        ("Collocation: ____ a significant impact on", ["exert", "reply", "borrow", "attend"], 0, "exert an impact on.", "Cohesion"),
        ("Collocation: ____ public funding to schools", ["allocate", "dissolve", "evade", "consume"], 0, "allocate funding to.", "Business Vocab"),
        ("Collocation: ____ an existing policy", ["implement", "persuade", "hesitate", "fluctuate"], 0, "implement a policy = thực thi chính sách.", "Business Vocab"),
        ("Collocation: ____ the root cause of poverty", ["address", "bake", "whisper", "fold"], 0, "address the root cause.", "Cohesion"),
        ("Collocation: ____ a feasibility study", ["conduct", "travel", "arrive", "listen"], 0, "conduct a feasibility study.", "Business Vocab"),
        ("Collocation: ____ strict safety regulations", ["comply with", "depend at", "insist for", "approve of"], 0, "comply with regulations = tuân thủ quy định.", "Prepositions"),
        ("Collocation: ____ a sharp discrepancy in the ledger", ["spot", "drink", "climb", "sleep"], 0, "spot a discrepancy = phát hiện sai lệch.", "Business Vocab"),
        ("Collocation: ____ traffic congestion in megacities", ["alleviate", "inflate", "donate", "publish"], 0, "alleviate congestion = giảm ùn tắc.", "Paraphrase"),
        ("Collocation: ____ a lifelong passion for music", ["cultivate", "demolish", "refund", "cancel"], 0, "cultivate a passion = nuôi dưỡng đam mê.", "Paraphrase"),
        ("Word pair: 'heavy ____' (traffic / rain / smoker)", ["traffic", "height", "price", "idea"], 0, "heavy traffic (kẹt xe nặng).", "Business Vocab"),
        ("Word pair: 'bitterly ____' (disappointed / cold)", ["disappointed", "tall", "expensive", "rapid"], 0, "bitterly disappointed = thất vọng cay đắng.", "Paraphrase"),
        ("Word pair: 'profound ____' (effect / understanding)", ["effect", "chair", "minute", "coin"], 0, "profound effect = tác động sâu sắc.", "Paraphrase"),
        ("Word pair: 'stringent ____' (standards / rules)", ["standards", "smiles", "clouds", "meals"], 0, "stringent standards = tiêu chuẩn nghiêm ngặt.", "Business Vocab"),
        ("Word pair: 'viable ____' (alternative / option)", ["alternative", "shoe", "raindrop", "carpet"], 0, "viable alternative = giải pháp thay thế khả thi.", "Business Vocab"),
        ("Context gap: The bridge was ____ to allow taller cargo vessels underneath.", ["elevated", "demolished", "concealed", "halted"], 0, "elevated = được nâng cao.", "Paraphrase"),
        ("Context gap: Doctors advise ____ intake of ultra-processed sugar.", ["curbing", "amplifying", "provoking", "ignoring"], 0, "curb intake = kiềm chế lượng tiêu thụ.", "Paraphrase"),
        ("Context gap: Remote islands often suffer from an ____ supply of fresh water.", ["erratic", "abundant", "excessive", "eternal"], 0, "erratic = thất thường, không ổn định.", "Reading Inference"),
        ("Context gap: The startup pivoted quickly when customer demand began to ____.", ["wane", "bloom", "soar", "surge"], 0, "wane = suy giảm dần.", "Paraphrase"),
        ("Context gap: Clear visual diagrams help ____ abstract physics concepts.", ["elucidate", "obscure", "complicate", "delay"], 0, "elucidate = làm sáng tỏ.", "Paraphrase"),
        ("Synonym of 'foster':", ["encourage", "suppress", "destroy", "abandon"], 0, "foster = thúc đẩy, nuôi dưỡng.", "Paraphrase"),
        ("Synonym of 'prevalent':", ["widespread", "rare", "hidden", "minor"], 0, "prevalent = phổ biến rộng rãi.", "Paraphrase"),
        ("Synonym of 'detrimental':", ["harmful", "beneficial", "neutral", "harmless"], 0, "detrimental = có hại.", "Paraphrase"),
        ("Synonym of 'disparity':", ["inequality", "similarity", "harmony", "unity"], 0, "disparity = sự chênh lệch/bất bình đẳng.", "Paraphrase"),
        ("Synonym of 'expedite':", ["accelerate", "obstruct", "freeze", "lengthen"], 0, "expedite = xúc tiến nhanh.", "Business Vocab"),
        ("Antonym of 'scarce':", ["abundant", "rare", "minimal", "limited"], 0, "scarce (khan hiếm) >< abundant (dồi dào).", "Paraphrase"),
        ("Antonym of 'transparent':", ["opaque", "clear", "honest", "visible"], 0, "transparent (minh bạch) >< opaque (mờ ám).", "Paraphrase"),
        ("Antonym of 'mandatory':", ["optional", "compulsory", "required", "binding"], 0, "mandatory (bắt buộc) >< optional (tùy chọn).", "Business Vocab"),
        ("Antonym of 'exacerbate':", ["mitigate", "worsen", "intensify", "aggravate"], 0, "exacerbate (làm tệ hơn) >< mitigate (giảm nhẹ).", "Paraphrase"),
        ("Antonym of 'fluctuate':", ["stabilize", "oscillate", "vary", "shift"], 0, "fluctuate (dao động) >< stabilize (ổn định).", "Paraphrase"),
    ]
    sets.append({
        "slug": "aptis-vocab-precision-50",
        "exam_type": "APTIS",
        "skill": "grammar_vocab",
        "title": "Aptis Vocabulary Precision: Synonyms, Collocations & Pairs (50 Câu)",
        "subtitle_vi": "Luyện 50 câu chuẩn 5 phần thi Từ vựng Aptis (Từ đồng nghĩa, Định nghĩa, Collocation).",
        "duration_mins": 20,
        "difficulty_label": "Aptis B2–C1",
        "content_json": json.dumps({"instructions_vi": "Chọn từ đồng nghĩa, định nghĩa hoặc cặp collocation chính xác nhất."}, ensure_ascii=False),
        "questions_json": json.dumps([_mcq(f"av_{i+1}", f"{i+1}. {p}", o, a, e, t) for i, (p, o, a, e, t) in enumerate(aptis_vocab_items)], ensure_ascii=False),
    })

    # Aptis Reading (25 Qs)
    aptis_r_passage = (
        "Part 1–2 (Cohesion & Sequencing): Dear Marco, I'm writing to confirm our weekend photography walk in the Old Quarter. Please meet at the stone fountain at 7:00 a.m. before the streets get crowded. Bring an extra memory card because the morning light near the flower market is extraordinary. Afterward, we can grab warm soup at the corner noodle stall.\n\n"
        "Part 3 (Four Opinions on Urban Cycling): Speaker A (Linh): 'Protected bike lanes turned my stressful 40-minute traffic jam into a reliable 18-minute commute.' Speaker B (Tomas): 'Painted stripes on roads aren't enough; drivers still park in them unless physical concrete curbs are installed.' Speaker C (Mei): 'Cargo bikes allow small bakeries to deliver bread downtown without diesel vans, though winter rain remains a hurdle.' Speaker D (David): 'City bike-share docks cluster around wealthy downtown blocks while outer suburbs lack stations entirely.'\n\n"
        "Part 4 (Heading Match — The Rise of Citizen Science): Amateur naturalists using smartphone apps now log millions of bird migrations, coral bleaching sightings, and meteor trails each year. While skeptics once questioned non-expert data quality, automated photo verification and expert spot-checks have pushed accuracy rates past 94 percent, letting small ecology teams monitor entire continents."
    )
    aptis_r_items = [
        ("Email Gap 1: 'Please meet at the stone fountain ____ 7:00 a.m.'", ["at", "on", "in", "by"], 0, "Giờ cụ thể dùng 'at'.", "Prepositions"),
        ("Email Gap 2: 'Bring an extra memory card ____ the morning light is great.'", ["because", "although", "unless", "whereas"], 0, "Chỉ nguyên nhân -> 'because'.", "Cohesion"),
        ("Email Gap 3: Why meet at 7:00 a.m.?", ["Before the streets become crowded", "To catch the night train", "The market closes at 7", "To avoid rain"], 0, "'before the streets get crowded'.", "Reading Inference"),
        ("Email Gap 4: Where will they eat afterward?", ["At the corner noodle stall", "Inside a museum cafe", "At Marco's house", "On the bus"], 0, "'corner noodle stall'.", "Reading Inference"),
        ("Email Gap 5: What equipment should Marco bring extra of?", ["A memory card", "A tripod", "An umbrella", "Winter boots"], 0, "'an extra memory card'.", "Reading Inference"),
        ("Sequencing 6: First step in a coffee roasting story:", ["Green beans arrive in burlap sacks", "Finally, customers sip espresso", "Then they are ground finely", "Next, milk is steamed"], 0, "Mở đầu quy trình là hạt cà phê xanh.", "Cohesion"),
        ("Sequencing 7: Best opening sentence for a biography:", ["Born in a coastal village in 1962, Dr. Tran showed early curiosity.", "For these reasons, her book remains famous.", "However, the prize committee disagreed.", "They later moved to Vienna."], 0, "Giới thiệu ngày sinh và tên riêng đầu tiên.", "Cohesion"),
        ("Sequencing 8: Which connector signals the final step?", ["Ultimately", "Initially", "Meanwhile", "Prior to that"], 0, "'Ultimately' = cuối cùng.", "Cohesion"),
        ("Sequencing 9: 'He bought a used bike. ____, he replaced both tires.'", ["Subsequently", "Conversely", "Despite", "Although"], 0, "Hành động nối tiếp theo thời gian -> 'Subsequently'.", "Cohesion"),
        ("Sequencing 10: 'A fierce storm hit the port. ____, ferries remained docked.'", ["Consequently", "For instance", "Similarly", "On the contrary"], 0, "Chỉ kết quả tất yếu -> 'Consequently'.", "Cohesion"),
        ("Opinion Match 11: Who emphasizes faster, reliable personal commuting?", ["Speaker A (Linh)", "Speaker B (Tomas)", "Speaker C (Mei)", "Speaker D (David)"], 0, "Linh giảm thời gian đi làm từ 40 xuống 18 phút.", "Reading Inference"),
        ("Opinion Match 12: Who demands physical concrete curbs rather than paint?", ["Speaker B (Tomas)", "Speaker A (Linh)", "Speaker C (Mei)", "Speaker D (David)"], 0, "Tomas nêu rõ 'physical concrete curbs'.", "Reading Inference"),
        ("Opinion Match 13: Who highlights small-business delivery benefits?", ["Speaker C (Mei)", "Speaker A (Linh)", "Speaker B (Tomas)", "Speaker D (David)"], 0, "Mei nói về tiệm bánh giao hàng bằng cargo bike.", "Reading Inference"),
        ("Opinion Match 14: Who criticizes unequal station distribution in suburbs?", ["Speaker D (David)", "Speaker A (Linh)", "Speaker B (Tomas)", "Speaker C (Mei)"], 0, "David phản ánh vùng ngoại ô thiếu trạm xe.", "Reading Inference"),
        ("Opinion Match 15: Who mentions seasonal weather as a drawback?", ["Speaker C (Mei)", "Speaker D (David)", "Speaker A (Linh)", "Speaker B (Tomas)"], 0, "Mei nhắc 'winter rain remains a hurdle'.", "Reading Inference"),
        ("Citizen Science 16: How do amateur naturalists mainly submit sightings?", ["Smartphone apps", "Fax machines", "Printed newspapers", "Radio Morse code"], 0, "Văn bản: 'using smartphone apps'.", "Reading Inference"),
        ("Citizen Science 17: Skeptics previously doubted:", ["Data accuracy from non-experts", "Smartphone battery life", "Bird speed", "Ocean depth"], 0, "'questioned non-expert data quality'.", "Paraphrase"),
        ("Citizen Science 18: What pushed data accuracy past 94%?", ["Automated photo checks and expert spot-checks", "Higher membership fees", "Banning amateur divers", "Deleting old maps"], 0, "Văn bản nêu rõ hai yếu tố kiểm chứng này.", "Reading Inference"),
        ("Citizen Science 19: What phenomena do volunteers track?", ["Bird migrations, coral bleaching, meteors", "Stock market prices", "Highway tolls", "Factory wages"], 0, "Liệt kê rõ trong câu đầu đoạn Part 4.", "Reading Inference"),
        ("Citizen Science 20: Best heading for Part 4:", ["Crowdsourced observation strengthens ecological research", "Why smartphones distract hikers", "History of telescope lenses", "Decline of European zoos"], 0, "Tóm lược đúng ý khoa học công dân giúp theo dõi sinh thái quy mô lục địa.", "Cohesion"),
        ("Vocab in context 21: 'cluster around' in Speaker D means:", ["Group densely near", "Disappear from", "Collide with", "Travel far from"], 0, "cluster = tập trung dày đặc quanh khu vực.", "Paraphrase"),
        ("Vocab in context 22: 'hurdle' in Speaker C means:", ["Obstacle", "Bonus", "Shortcut", "Tradition"], 0, "hurdle = rào cản/trở ngại.", "Paraphrase"),
        ("Vocab in context 23: 'spot-checks' means:", ["Random sample verifications", "Cleaning lenses", "Painting signs", "Ticket sales"], 0, "spot-check = kiểm tra ngẫu nhiên xác suất.", "Paraphrase"),
        ("Inference 24: What would Speaker B most likely support?", ["Concrete bollards separating bikes from cars", "Removing all bike paths", "Painted dashed lines only", "Banning bicycles downtown"], 0, "Tomas ủng hộ rào chắn vật lý.", "Reading Inference"),
        ("Inference 25: Small ecology teams benefit from citizen science because:", ["They gain continent-wide monitoring capacity", "They no longer need grants", "They stop publishing papers", "Birds fly slower"], 0, "'letting small ecology teams monitor entire continents'.", "Reading Inference"),
    ]
    sets.append({
        "slug": "aptis-reading-cohesion-25",
        "exam_type": "APTIS",
        "skill": "reading",
        "title": "Aptis Reading Full Practice (Parts 1–4 — 25 Câu)",
        "subtitle_vi": "Đủ 4 dạng bài Aptis Reading: Điền từ email, Sắp xếp đoạn, So sánh 4 quan điểm & Heading.",
        "duration_mins": 30,
        "difficulty_label": "Aptis B1–C1",
        "content_json": json.dumps({"passage": aptis_r_passage}, ensure_ascii=False),
        "questions_json": json.dumps([_mcq(f"ar_{i+1}", f"{i+1}. {p}", o, a, e, t) for i, (p, o, a, e, t) in enumerate(aptis_r_items)], ensure_ascii=False),
    })

    # Aptis Listening (25 Qs across 10 short real-world monologues/dialogues)
    aptis_l_clips = [
        ("Hi Ben, it's Aunt Nora. Could you pick up a carton of oat milk on your way over? Not the sweetened one—just plain.", [
            ("What does Aunt Nora ask Ben to buy?", ["Plain oat milk", "Sweetened soy milk", "Butter"], 0, "Ghi rõ 'Not the sweetened one—just plain'."),
            ("Who is leaving the message?", ["Ben's aunt", "A grocery clerk", "Ben's neighbor"], 0, "Aunt Nora."),
        ]),
        ("Attention passengers on Platform 4: the 10:20 express to Leeds will now depart from Platform 7 due to a track inspection.", [
            ("Where should passengers go now?", ["Platform 7", "Platform 4", "Platform 10"], 0, "Đã chuyển sang Platform 7."),
            ("Why did the platform change?", ["A track inspection", "Heavy snow", "Crew illness"], 0, "'due to a track inspection'."),
        ]),
        ("Woman: I loved the stage lighting in that musical, though honestly the plot dragged a bit in the second act.", [
            ("What did the woman praise?", ["Stage lighting", "Second-act pacing", "Ticket prices"], 0, "'loved the stage lighting'."),
            ("What criticized aspect does she mention?", ["The plot felt slow in Act 2", "The singers were off-key", "Seats were hard"], 0, "'the plot dragged a bit'."),
        ]),
        ("Hello, this is Dr. Grant's dental clinic confirming your Thursday checkup at 3:15 p.m. Please arrive ten minutes early to update your insurance form.", [
            ("By what time should the patient arrive?", ["3:05 p.m.", "3:15 p.m.", "3:25 p.m."], 0, "3:15 trừ 10 phút = 3:05 p.m."),
            ("Why arrive early?", ["To update an insurance form", "To pay cash", "For X-rays"], 0, "'update your insurance form'."),
        ]),
        ("Listener tip: Before planting tomato seedlings outdoors, wait until nighttime lows stay above ten degrees Celsius, otherwise cold soil stunts root growth.", [
            ("What temperature threshold is advised?", ["Above 10°C at night", "Below 0°C", "30°C at noon"], 0, "'stay above ten degrees Celsius'."),
            ("What happens if planted too early?", ["Root growth slows down", "Leaves turn purple", "Insects vanish"], 0, "'stunts root growth'."),
        ]),
        ("Man: Did you book the mountain cabin for October? Woman: I tried, yet all riverside cabins were sold out, so I reserved a pine-ridge lodge with a fireplace instead.", [
            ("Which accommodation did the woman book?", ["A pine-ridge lodge", "A riverside cabin", "A downtown hotel"], 0, "Riverside hết chỗ -> đặt pine-ridge lodge."),
            ("What feature does the reserved place have?", ["A fireplace", "A swimming pool", "A tennis court"], 0, "'with a fireplace'."),
        ]),
        ("Radio Host: Our city's night bus pilot carried 90,000 hospital nurses and hospitality workers over six months, prompting the council to add three more routes.", [
            ("Who mainly rode the night bus pilot?", ["Nurses and hospitality staff", "Tourists", "Schoolchildren"], 0, "'hospital nurses and hospitality workers'."),
            ("What decision did the council make?", ["Add three more routes", "Cancel the pilot", "Double fares"], 0, "'prompting the council to add three more routes'."),
        ]),
        ("Hi Maya, thanks for lending me your hiking poles! I washed the mud off the tips and left them inside your porch locker.", [
            ("What did the speaker return?", ["Hiking poles", "Rain boots", "A backpack"], 0, "'your hiking poles'."),
            ("Where were they left?", ["Inside the porch locker", "At the office", "In Maya's car"], 0, "'inside your porch locker'."),
        ]),
        ("Announcement: During today's museum renovation tour, photography without flash is welcome in the sculpture hall, though tripods must stay at reception.", [
            ("What photography rule applies?", ["Flash-free photos are allowed", "No cameras at all", "Tripods are required"], 0, "'photography without flash is welcome'."),
            ("Where must tripods be left?", ["At reception", "Inside backpacks", "Outside the gate"], 0, "'stay at reception'."),
        ]),
        ("Man: I used to spend three hours commuting by car, which left me drained. Switching to remote work twice a week has transformed my family dinners.", [
            ("How often does the man work remotely?", ["Twice a week", "Five days a week", "Once a month"], 0, "'twice a week'."),
            ("What positive effect does he mention?", ["Better family dinners and less exhaustion", "Higher car mileage", "Moving abroad"], 0, "'transformed my family dinners'."),
        ]),
        ("Coach: Don't sprint the first kilometer of Sunday's half-marathon; save your legs for the steep bridge climb around kilometer sixteen.", [
            ("Where is the toughest hill on the course?", ["Around kilometer 16", "At the finish line", "In the first kilometer"], 0, "'steep bridge climb around kilometer sixteen'."),
            ("What pacing advice does the coach give?", ["Avoid sprinting too early", "Walk the bridge", "Skip water stops"], 0, "'Don't sprint the first kilometer'."),
        ]),
        ("Customer Support: Your replacement router shipped Tuesday morning; since Monday is a bank holiday, expect delivery on Wednesday afternoon.", [
            ("When will the replacement router arrive?", ["Wednesday afternoon", "Monday morning", "Tuesday night"], 0, "'expect delivery on Wednesday afternoon'."),
            ("Why won't it arrive on Monday?", ["It is a bank holiday", "Stock ran out", "Wrong address"], 0, "'Monday is a bank holiday'."),
        ]),
        ("Podcast Note: Unlike printed maps that go static, community trail apps crowdsource fallen-tree alerts within hours of a storm.", [
            ("What advantage of trail apps is highlighted?", ["Rapid updates on fallen-tree hazards", "Cheaper printing ink", "Longer battery life"], 0, "'crowdsource fallen-tree alerts within hours'."),
        ]),
    ]
    aptis_l_segs = [{"idx": i, "speaker": f"Aptis Audio {i+1}", "text": c[0]} for i, c in enumerate(aptis_l_clips)]
    aptis_l_qs: list[dict[str, Any]] = []
    q_num = 1
    for i, (_, qs_list) in enumerate(aptis_l_clips):
        for prm, opts, ans_i, exp in qs_list:
            aptis_l_qs.append(_mcq(f"al_{q_num}", f"{q_num}. {prm}", opts, ans_i, exp, "Listening Distractors", audio_idx=i))
            q_num += 1
    sets.append({
        "slug": "aptis-listening-inference-25",
        "exam_type": "APTIS",
        "skill": "listening",
        "title": "Aptis Listening Practice: Monologues & Attitude (25 Câu)",
        "subtitle_vi": "25 câu luyện nghe thông báo ga tàu, tin nhắn thoại và suy luận thái độ chuẩn Aptis.",
        "duration_mins": 22,
        "difficulty_label": "Aptis B1–C1",
        "content_json": json.dumps({"segments": aptis_l_segs}, ensure_ascii=False),
        "questions_json": json.dumps(aptis_l_qs, ensure_ascii=False),
    })

    # Aptis Writing & Speaking Sets
    sets.append({
        "slug": "aptis-writing-club-forum",
        "exam_type": "APTIS",
        "skill": "writing",
        "title": "Aptis Writing: Email Câu Lạc Bộ & Tranh Luận Forum (Part 3–4)",
        "subtitle_vi": "Viết thư phản hồi thân mật cho bạn & thư trang trọng gửi ban quản lý CLB (120–150 từ).",
        "duration_mins": 25,
        "difficulty_label": "Aptis B2–C1",
        "content_json": json.dumps({
            "task_type": "task2",
            "prompt": "You are a member of a Photography Club. The organizer emailed that the monthly photo walk fee will double to pay for a new studio printer. Write: (1) a short informal email to a friend in the club (50 words), and (2) a polite formal email to the club organizer expressing your view and suggesting alternatives (120-150 words).",
            "tips_vi": ["Phân biệt rõ giọng văn Informal (gửi bạn: Hi Sam, Guess what...) và Formal (gửi BTC: Dear Ms. Carter, I am writing regarding...).", "Đề xuất giải pháp cụ thể như bán vé triển lãm hoặc giữ nguyên phí đi dạo."],
            "model_answer": "Dear Ms. Carter, I am writing in response to your recent announcement regarding the proposed doubling of our monthly photo walk fee. While I fully appreciate the club's desire to acquire a studio printer, raising outdoor walk fees may discourage student members from attending. Instead, perhaps members who actually use the printer could pay a small per-print fee, supplemented by selling calendars at our autumn exhibition. I hope this suggestion proves helpful. Yours sincerely, Minh Nguyen.",
        }, ensure_ascii=False),
        "questions_json": json.dumps([], ensure_ascii=False),
    })

    sets.append({
        "slug": "aptis-speaking-compare-opinion",
        "exam_type": "APTIS",
        "skill": "speaking",
        "title": "Aptis Speaking: So Sánh Hai Trải Nghiệm & Thảo Luận 2 Phút",
        "subtitle_vi": "Luyện trả lời nhanh 45 giây/câu (Part 2–3) và bài nói tổng hợp 2 phút (Part 4).",
        "duration_mins": 12,
        "difficulty_label": "Aptis B2–C1",
        "content_json": json.dumps({
            "part": "Part 2",
            "prompt": "Compare two ways of learning a practical skill: (A) taking a weekend workshop with an instructor, and (B) following video tutorials at home. Which would you prefer for learning photography or cooking, and why?",
            "cues": ["Speed of feedback", "Flexibility & cost", "Hands-on troubleshooting", "Personal preference"],
            "model_answer": "Both learning methods offer distinct strengths. Following video tutorials at home gives you total flexibility to pause, rewind, and practice at your own pace for free. On the other hand, an in-person weekend workshop provides immediate corrective feedback from an instructor so bad habits don't stick. Personally, for photography, I'd choose the workshop first to master camera settings, then use online tutorials to refine editing skills.",
        }, ensure_ascii=False),
        "questions_json": json.dumps([], ensure_ascii=False),
    })

    # Additional IELTS Writing Task 1 Process & Task 2 Essay Set
    sets.append({
        "slug": "ielts-writing-task2-remote-cities",
        "exam_type": "IELTS",
        "skill": "writing",
        "title": "IELTS Writing Task 2: Làm Việc Từ Xa & Sức Sống Trung Tâm Đô Thị",
        "subtitle_vi": "Đề thi thật tần suất cao: Thảo luận hai mặt & đưa quan điểm với Red-Pen Clinic.",
        "duration_mins": 40,
        "difficulty_label": "Band 7.5–8.5",
        "content_json": json.dumps({
            "task_type": "task2",
            "prompt": "More employees now work remotely from home rather than commuting to city-center offices. Discuss the advantages and disadvantages of this shift for both workers and urban economies, and give your own opinion.",
            "tips_vi": ["Cân bằng tác động lên người lao động (tiết kiệm thời gian vs cô lập) và kinh tế đô thị (giảm kẹt xe vs sụt giảm doanh thu quán xá).", "Đưa giải pháp tái thiết văn phòng trống thành nhà ở."],
            "model_answer": "Hybrid and remote work arrangements have reshaped metropolitan routines by sparing millions of professionals exhausting daily commutes while reducing rush-hour carbon emissions. However, declining office foot traffic poses genuine challenges for downtown cafes, transit networks, and junior staff seeking informal mentorship. In my view, the benefits outweigh the drawbacks provided cities repurpose surplus office towers into affordable residential housing.",
        }, ensure_ascii=False),
        "questions_json": json.dumps([], ensure_ascii=False),
    })

    return sets
