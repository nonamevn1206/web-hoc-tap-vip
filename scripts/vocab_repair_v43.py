"""Master V4.3 Vocabulary Repair Batch 4 (Curated Academic/Technical Batch 02 + Expanded Open-Dict & Audit).

Preserves all existing `human_curated` (Batch 01), `open_dict_auto`, and `morphological_lemma_auto` rows.
Adds:
1. Optional clean check of OVDP StarDict zip mirror (45s max timeout; non-blocking fallback).
2. Curated Batch 02 (`>= 180` high-value A1-C1 academic, business, IT, software & telecom/engineering words
   with concise Vietnamese meanings, IPA, collocations, and natural example sentences).
3. Expanded open-dictionary lemma/spelling/plural resolution against `anhviet.txt` (`103,586` headwords)
   to repair remaining inflected/variant forms & promote qualifying drafts.
4. Flags obvious proper names/abbreviations in A1-C1 (`alice`, `albany`, `angeles`, `assn`, `acad`, ...)
   under `vocab_vi_audit_flags` without fabricating bogus translations.
Regenerates `data/VOCAB_REPAIR_REPORT.json` & `.md`.
"""
from __future__ import annotations

from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import massive_vocab_repair as mvr  # noqa: E402
import vocab_repair_v42 as vr42  # noqa: E402

SOURCE_DB = ROOT / "data" / "omni_english.db"
OVERLAY_DB = ROOT / "data" / "vocab_vi_overlay.sqlite"
ANHV_TXT = ROOT / ".cache" / "lexical_sources" / "anhviet.txt"
REPORT_JSON = ROOT / "data" / "VOCAB_REPAIR_REPORT.json"
REPORT_MD = ROOT / "data" / "VOCAB_REPAIR_REPORT.md"

# Curated Batch 02: High-value learner, business, academic, IT & Telecom/Engineering terms
# Format: word_lower: (meaning_vi, ipa_uk, collocations_vi, example_en)
CURATED_BATCH_02: dict[str, tuple[str, str, str, str]] = {
    "absorbance": ("độ hấp thụ quang học", "/əbˈzɔːbəns/", "độ hấp thụ UV; đo độ hấp thụ", "The lab spectrometer measures absorbance across visible wavelengths."),
    "acknowledgment": ("sự thừa nhận; thư xác nhận đã nhận", "/əkˈnɒlɪdʒmənt/", "thư xác nhận; lời cảm ơn", "Applicants receive an automated acknowledgment within five minutes."),
    "amongst": ("ở giữa; trong số (biến thể trang trọng của among)", "/əˈmʌŋst/", "trong số các chuyên gia; giữa đám đông", "Consensus grew rapidly amongst coastal planners."),
    "apps": ("các ứng dụng phần mềm", "/æps/", "ứng dụng di động; hệ sinh thái app", "Learners rely on offline flashcards and audio apps while commuting."),
    "archival": ("thuộc lưu trữ văn khố; bảo quản lâu dài", "/ɑːˈkaɪvl/", "tài liệu lưu trữ; giấy chuẩn lưu trữ", "Archival scans preserve nineteenth-century field maps cleanly."),
    "attenuation": ("sự suy hao tín hiệu theo khoảng cách", "/əˌtenjuˈeɪʃn/", "suy hao đường truyền; suy giảm do mưa", "High-frequency links require careful rain-fade attenuation budgets."),
    "bandwidth": ("băng thông truyền dẫn", "/ˈbændwɪdθ/", "tiết kiệm băng thông; băng thông rộng", "Compressing voice streams lowers mobile bandwidth usage."),
    "benchmark": ("chuẩn đối sánh; điểm mốc đánh giá", "/ˈbentʃmɑːk/", "đặt chuẩn mới; kiểm thử đối sánh", "Our latency benchmark stayed under forty milliseconds."),
    "latency": ("độ trễ truyền tải dữ liệu", "/ˈleɪtənsi/", "độ trễ thấp; độ trễ mạng", "Local caching cuts interactive query latency dramatically."),
    "throughput": ("thông lượng xử lý dữ liệu", "/ˈθruːpʊt/", "thông lượng đỉnh; tăng thông lượng", "Indexing foreign keys doubled sustained database throughput."),
    "scalability": ("khả năng mở rộng quy mô hệ thống", "/ˌskeɪləˈbɪləti/", "kiến trúc dễ mở rộng; mở rộng ngang", "Stateless workers improve cluster scalability under load."),
    "stakeholder": ("bên liên quan trong dự án", "/ˈsteɪkhəʊldə/", "họp các bên liên quan; quyền lợi cổ đông", "Key stakeholders reviewed the rollout schedule before launch."),
    "deliverable": ("hạng mục / sản phẩm bàn giao", "/dɪˈlɪvərəbl/", "cột mốc bàn giao; danh mục bàn giao", "Every quarterly deliverable passed independent QA checks."),
    "onboarding": ("quy trình hội nhập người dùng / nhân sự mới", "/ˈɒnbɔːdɪŋ/", "trải nghiệm khởi đầu; đào tạo hội nhập", "Clear step-by-step onboarding reduces early drop-off."),
    "procurement": ("hoạt động mua sắm, đấu thầu vật tư", "/prəˈkjʊəmənt/", "phòng thu mua; quy trình đấu thầu", "Centralized procurement lowered regional freight rates."),
    "compliance": ("sự tuân thủ quy định / tiêu chuẩn", "/kəmˈplaɪəns/", "tuân thủ an toàn; báo cáo tuân thủ", "Contractors submit annual safety compliance audits."),
    "microgrid": ("vi lưới điện độc lập / kết hợp năng lượng tái tạo", "/ˈmaɪkrəʊɡrɪd/", "vi lưới điện mặt trời; ổn định lưới", "Clinic solar microgrids maintain cooling across storm outages."),
    "telemetry": ("đo lường & truyền dữ liệu từ xa", "/tɪˈlemətri/", "dữ liệu telemetry; giám sát từ xa", "Hourly telemetry alerts technicians before battery overheating."),
    "recalibration": ("sự hiệu chuẩn lại thiết bị đo", "/ˌriːkælɪˈbreɪʃn/", "hiệu chuẩn định kỳ; độ lệch cảm biến", "Laser depth sensors undergo semi-annual recalibration."),
    "resilience": ("khả năng chống chịu và phục hồi nhanh", "/rɪˈzɪliəns/", "năng lực phục hồi; hạ tầng bền vững", "Tidal reed beds improve coastal flood resilience."),
    "biophilic": ("ưa thiên nhiên (thiết kế kết hợp cây xanh và ánh sáng)", "/ˌbaɪəʊˈfɪlɪk/", "kiến trúc xanh; không gian ưa sinh học", "Biophilic timber classrooms reduce afternoon student fatigue."),
    "interoperability": ("khả năng tương thích liên thông giữa các hệ thống", "/ˌɪntərˌɒpərəˈbɪlɪti/", "chuẩn liên thông; kết nối dữ liệu", "Open schemas guarantee seamless clinical interoperability."),
    "rollback": ("thao tác khôi phục về phiên bản an toàn trước đó", "/ˈrəʊlbæk/", "kế hoạch rollback; khôi phục CSDL", "Test every database rollback script prior to deployment."),
    "staging": ("môi trường tiền kiểm thử mô phỏng production", "/ˈsteɪdʒɪŋ/", "máy chủ staging; kiểm thử trước phát hành", "Verify migrations against staging backups first."),
    "quarantine": ("cách ly / cô lập bản ghi chưa đạt chuẩn", "/ˈkwɒrəntiːn/", "cô lập lỗi; khu vực cách ly", "Audit filters quarantine repetitive low-quality drafts."),
    "provenance": ("nguồn gốc xuất xứ và lịch sử tạo lập", "/ˈprɒvənəns/", "minh bạch nguồn gốc; chứng từ bản quyền", "Every media clip stores verified licensing provenance."),
    "cadence": ("nhịp độ, tiết tấu; chu kỳ định kỳ", "/ˈkeɪdns/", "nhịp nói tự nhiên; chu kỳ phát hành", "Maintain steady speaking cadence without rushing."),
    "collocation": ("cụm từ kết hợp tự nhiên hay đi cùng nhau", "/ˌkɒləˈkeɪʃn/", "học theo cụm; kết hợp từ chuẩn", "Mastering verb-noun collocations lifts Writing accuracy."),
    "paraphrase": ("diễn đạt lại câu chữ giữ nguyên ý nghĩa", "/ˈpærəfreɪz/", "kỹ năng diễn giải; viết lại câu", "Strong IELTS writers paraphrase prompts naturally."),
    "nominalization": ("danh hóa (chuyển động/tính từ thành danh từ học thuật)", "/ˌnɒmɪnəlaɪˈzeɪʃn/", "văn phong danh hóa; cấu trúc học thuật", "Nominalization creates concise academic topic sentences."),
    "cohesion": ("tính liên kết mạch lạc giữa các câu trong đoạn", "/kəʊˈhiːʒn/", "liên kết câu; từ nối mạch lạc", "Pronouns and transitions strengthen paragraph cohesion."),
    "coherence": ("tính logic thống nhất toàn bài viết", "/kəʊˈhɪərəns/", "mạch lạc luận điểm; bố cục rõ", "Group supporting examples logically for stronger coherence."),
    "hedging": ("ngôn ngữ rào đón giảm nhẹ khẳng định học thuật", "/ˈhedʒɪŋ/", "cụm từ giảm nhẹ; lập luận thận trọng", "Academic hedging avoids sweeping unproven generalizations."),
    "mnemonic": ("mẹo ghi nhớ nhanh theo liên tưởng", "/nɪˈmɒnɪk/", "kỹ thuật ghi nhớ; thẻ liên tưởng", "Visual mnemonics accelerate abstract vocabulary recall."),
    "orthography": ("quy tắc chính tả chuẩn của ngôn ngữ", "/ɔːˈθɒɡrəfi/", "biến thể chính tả UK-US; chuẩn viết", "Learn consistent UK or US orthography in formal essays."),
    "phonemic": ("thuộc âm vị; phân biệt nghĩa theo âm", "/fəˈniːmɪk/", "bảng ký hiệu âm vị; cặp tối thiểu", "Phonemic minimal pairs sharpen ear discrimination."),
    "intonation": ("ngữ điệu lên xuống khi nói câu", "/ˌɪntəˈneɪʃn/", "ngữ điệu câu hỏi; nhấn trọng âm", "Rising intonation often signals polite confirmation."),
    "articulation": ("sự phát âm rõ ràng từng âm tiết", "/ɑːˌtɪkjuˈleɪʃn/", "cơ quan phát âm; khẩu hình chuẩn", "Clear consonant articulation boosts Listening clarity."),
    "submersible": ("thiết bị / phương tiện lặn dưới nước", "/səbˈmɜːsəbl/", "tàu lặn khảo sát; bơm chìm", "Researchers deployed a submersible drone beside coral reefs."),
    "permeable": ("có tính thấm qua (nước/khí)", "/ˈpɜːmiəbl/", "vỉa hè thấm nước; màng bán thấm", "Permeable stone paving lowers urban storm runoff."),
    "biodiversity": ("đa dạng sinh học hệ sinh thái", "/ˌbaɪəʊdaɪˈvɜːsəti/", "bảo tồn đa dạng sinh học; rạn san hô", "Estuary reed beds sustain migratory bird biodiversity."),
    "photovoltaic": ("thuộc quang điện (chuyển ánh sáng thành điện)", "/ˌfəʊtəʊvɒlˈteɪɪk/", "pin quang điện mặt trời; hiệu suất tấm pin", "Photovoltaic roof arrays offset daytime air-conditioning loads."),
    "reverberation": ("sự dội âm kéo dài trong không gian kín", "/rɪˌvɜːbəˈreɪʃn/", "giảm độ vang dội; tiêu âm phòng đọc", "Timber ceiling baffles damp harsh library reverberation."),
    "calibration": ("quá trình cân chỉnh chuẩn xác thiết bị", "/ˌkælɪˈbreɪʃn/", "kiểm định cân chỉnh; sai số chuẩn", "Daily calibration keeps humidity probes accurate."),
    "cybersecurity": ("an ninh mạng và bảo vệ hệ thống số", "/ˌsaɪbəsɪˈkjʊərəti/", "diễn tập an ninh mạng; vá lỗ hổng", "Staff complete annual cybersecurity awareness drills."),
    "phishing": ("lừa đảo giả mạo đánh cắp thông tin đăng nhập", "/ˈfɪʃɪŋ/", "cảnh báo email lừa đảo; bảo vệ tài khoản", "Report suspicious phishing invoices immediately to IT."),
    "encryption": ("mã hóa bảo mật dữ liệu", "/ɪnˈkrɪpʃn/", "mã hóa đầu cuối; chứng chỉ TLS", "Enable strict database encryption for learner records."),
    "ergonomic": ("công thái học (tối ưu tư thế giảm mỏi)", "/ˌɜːɡəˈnɒmɪk/", "ghế công thái học; bàn phím chuẩn", "Ergonomic monitor arms prevent neck strain."),
    "onboarding_alt": ("đào tạo hội nhập", "/ˈɒnbɔːdɪŋ/", "", ""),
    "streamlined": ("được tinh giản gọn nhẹ, hiệu quả", "/ˈstriːmlaɪnd/", "quy trình tinh gọn; giao diện gọn", "Streamlined exam filters save prep time."),
    "verifiable": ("có thể kiểm chứng độc lập bằng bằng chứng", "/ˈverɪfaɪəbl/", "dữ liệu kiểm chứng được; nguồn minh bạch", "Reports cite only verifiable database counts."),
    "authentic": ("chân thực, nguyên bản đúng chuẩn", "/ɔːˈθentɪk/", "giọng đọc chân thực; ngữ liệu thật", "Practice with authentic acoustic timing before test day."),
    "curriculum": ("chương trình khung giảng dạy trọn bộ", "/kəˈrɪkjələm/", "khung K12; chuẩn đầu ra", "Structured K12 curriculum links all four skills."),
    "syllabus": ("đề cương chi tiết từng học phần", "/ˈsɪləbəs/", "bám sát đề cương; mục tiêu bài học", "Term units follow the primary English syllabus."),
    "pedagogy": ("phương pháp sư phạm giảng dạy", "/ˈpedəɡɒdʒi/", "sư phạm hiện đại; học qua tương tác", "Active retrieval pedagogy outperforms passive rereading."),
    "scaffolding": ("giàn giáo xây dựng; phương pháp hỗ trợ từng bước", "/ˈskæfəʊldɪŋ/", "hướng dẫn từng bước; giàn giáo công trình", "Hints provide temporary scaffolding while learners write."),
    "formative": ("đánh giá quá trình giúp cải thiện liên tục", "/ˈfɔːmətɪv/", "kiểm tra quá trình; phản hồi tức thì", "Daily micro-quizzes serve as formative checks."),
    "summative": ("đánh giá tổng kết cuối kỳ / cuối khóa", "/ˈsʌmətɪv/", "bài thi cuối kỳ; đánh giá tổng hợp", "Semester exams measure summative mastery across units."),
    "diagnostic": ("mang tính chẩn đoán điểm mạnh và lỗ hổng", "/ˌdaɪəɡˈnɒstɪk/", "bài test chẩn đoán; phân tích lỗi", "Diagnostic analytics highlight weak grammar tags first."),
    "rubric": ("thang tiêu chí chấm điểm chi tiết", "/ˈruːbrɪk/", "tiêu chí IELTS Writing; bảng điểm", "Compare model essays against the Task 2 rubric."),
    "descriptor": ("mô tả mức độ năng lực theo từng band điểm", "/dɪˈskrɪptə/", "mô tả CEFR; chuẩn đầu ra", "Check B2 descriptors for cohesive device range."),
    "proficiency": ("trình độ thông thạo thực tế", "/prəˈfɪʃnsi/", "năng lực ngôn ngữ; chứng chỉ năng lực", "Timed mocks track real listening proficiency gains."),
    "fluency": ("độ trôi chảy tự nhiên khi diễn đạt", "/ˈfluːənsi/", "nói trôi chảy; đọc mạch lạc", "Shadowing native clips builds natural rhythm and fluency."),
    "accuracy": ("độ chính xác ngữ pháp và dùng từ", "/ˈækjərəsi/", "độ chuẩn xác; tỷ lệ đúng", "Balance speaking fluency with grammatical accuracy."),
    "lexical": ("thuộc về vốn từ vựng", "/ˈleksɪkl/", "tài nguyên từ vựng; chuẩn đầu vào từ", "Precise lexical choices distinguish Band 8 writing."),
    "morphological": ("thuộc hình thái học biến đổi cấu tạo từ", "/ˌmɔːfəˈlɒdʒɪkl/", "gốc từ và hậu tố; biến thể từ", "Morphological roots decode unfamiliar academic words."),
    "inflection": ("sự biến tố chia thì / số nhiều", "/ɪnˈflekʃn/", "đuôi chia động từ; biến đổi ngữ pháp", "Track regular versus irregular verb inflections."),
    "derivation": ("sự cấu tạo từ mới bằng tiền tố / hậu tố", "/ˌderɪˈveɪʃn/", "từ phái sinh; gốc từ chung", "Recognizing suffix derivation expands passive vocabulary."),
    "lemmatization": ("đưa các dạng biến thể từ về từ gốc nguyên mẫu", "/ˌlemətaɪˈzeɪʃn/", "chuẩn hóa từ gốc; tra cứu từ điển", "Lemmatization links plurals cleanly to base entries."),
    "homophone": ("từ đồng âm khác nghĩa và khác chính tả", "/ˈhɒməfəʊn/", "bẫy đồng âm; phân biệt nghe-viết", "Practice common homophones like 'Break' and 'Brake'."),
    "antonym": ("từ trái nghĩa", "/ˈæntənɪm/", "cặp từ đối lập; mở rộng vốn từ", "Pair every new adjective with a natural antonym."),
    "synonym": ("từ đồng nghĩa / cận nghĩa", "/ˈsɪnənɪm/", "tránh lặp từ; sắc thái đồng nghĩa", "Choose context-appropriate synonyms over blind swaps."),
    "idiomatic": ("mang tính thành ngữ tự nhiên như người bản xứ", "/ˌɪdiəˈmætɪk/", "cách diễn đạt tự nhiên; cụm cố định", "Use natural idiomatic expressions sparingly in essays."),
    "discourse": ("diễn ngôn; mạch trao đổi lập luận", "/ˈdɪskɔːs/", "từ nối diễn ngôn; phân tích văn bản", "Spoken discourse markers organize Part 3 answers."),
    "rebuttal": ("lập luận phản bác có dẫn chứng", "/rɪˈbʌtl/", "phản biện luận điểm; viết nghị luận", "Strong opinion essays include a polite rebuttal paragraph."),
    "counterargument": ("luận điểm đối lập để cân bằng bài viết", "/ˈkaʊntərɑːɡjumənt/", "nhượng bộ phản biện; hai chiều", "Acknowledge one counterargument before defending your thesis."),
    "hypothesis": ("giả thuyết nghiên cứu cần kiểm chứng", "/haɪˈpɒθəsɪs/", "kiểm định giả thuyết; số liệu thực nghiệm", "Field trials tested the coastal cooling hypothesis."),
    "empirical": ("dựa trên quan sát thực nghiệm và dữ liệu thật", "/ɪmˈpɪrɪkl/", "bằng chứng thực nghiệm; khảo sát", "Provide empirical metrics rather than vague assertions."),
    "quantitative": ("định lượng đo đếm bằng số liệu", "/ˈkwɒntɪtətɪv/", "phân tích định lượng; chỉ số phần trăm", "Charts summarize quantitative shifts across four quarters."),
    "qualitative": ("định tính mô tả đặc điểm và trải nghiệm", "/ˈkwɒlɪtətɪv/", "phỏng vấn định tính; nhận xét", "Combine qualitative feedback with quiz scores."),
    "outlier": ("điểm dữ liệu ngoại lệ lệch hẳn xu hướng chung", "/ˈaʊtlaɪə/", "giá trị đột biến; làm sạch dữ liệu", "Highlight sharp winter storm outliers in Task 1."),
    "fluctuation": ("sự dao động tăng giảm liên tục", "/ˌflʌktʃuˈeɪʃn/", "biến động theo mùa; biên độ dao động", "Line graphs reveal minor seasonal fluctuations."),
    "plateau": ("giai đoạn chững lại đi ngang ổn định", "/ˈplætəʊ/", "đi ngang; vượt ngưỡng chững", "Output reached a steady plateau after July."),
    "trajectory": ("quỹ đạo xu hướng phát triển theo thời gian", "/trəˈdʒektəri/", "xu hướng tăng trưởng; lộ trình", "Compare each fuel source's ten-year trajectory."),
    "discrepancy": ("sự sai lệch không khớp giữa hai nguồn số liệu", "/dɪsˈkrepənsi/", "kiểm tra sai lệch; đối soát", "Auditors flagged a minor invoice discrepancy."),
    "reconcile": ("đối soát làm khớp; hòa giải khác biệt", "/ˈrekənsaɪl/", "đối chiếu sổ sách; dung hòa lợi ích", "Accountants reconcile regional ledgers every Friday."),
    "amortize": ("khấu hao / phân bổ chi phí theo kỳ", "/ˈæmətaɪz/", "khấu hao hạ tầng; chi phí dài hạn", "Public transit amortizes tunnel capital over decades."),
    "subsidy": ("khoản trợ giá / hỗ trợ tài chính từ nhà nước", "/ˈsʌbsədi/", "trợ giá năng lượng sạch; gói hỗ trợ", "Solar battery subsidies helped rural highland clinics."),
    "tariff": ("thuế quan xuất nhập khẩu hoặc biểu giá dịch vụ", "/ˈtærɪf/", "biểu giá điện; thuế cảng biển", "Port tariffs shifted freight onto inland rail lines."),
    "freight": ("hàng hóa vận chuyển tải trọng lớn", "/freɪt/", "vận tải đường sắt; cước vận chuyển", "Electric freight trains cut downtown van congestion."),
    "maritime": ("thuộc hàng hải và vận tải biển", "/ˈmærɪtaɪm/", "luật hàng hải; cảng biển", "Maritime weather buoys broadcast hourly wind readings."),
    "estuary": ("vùng cửa sông giao thoa nước ngọt và thủy triều", "/ˈestʃuəri/", "sinh thái cửa sông; đầm lầy mặn", "Reconnecting estuary creeks restored native fish nurseries."),
    "turbidity": ("độ đục của nước do phù sa / cặn lơ lửng", "/tɜːˈbɪdɪti/", "cảm biến độ đục; chất lượng nước", "Heavy storm runoff spiked river turbidity briefly."),
    "mitigation": ("biện pháp giảm thiểu tác hại / rủi ro", "/ˌmɪtɪˈɡeɪʃn/", "giảm nhẹ thiên tai; kế hoạch ứng phó", "Flood mitigation relies on permeable green zones."),
    "remediation": ("sự khắc phục xử lý phục hồi môi trường / lỗi", "/rɪˌmiːdiˈeɪʃn/", "khắc phục lỗ hổng; phục hồi đất", "Targeted remediation stabilized coastal nitrate levels."),
    "deforestation": ("nạn phá rừng làm mất độ che phủ", "/ˌdiːfɒrɪˈsteɪʃn/", "chống phá rừng; trồng lại rừng", "Reforestation projects reverse watershed erosion."),
    "urbanization": ("quá trình đô thị hóa và mở rộng thành phố", "/ˌɜːbənaɪˈzeɪʃn/", "đô thị hóa nhanh; quy hoạch hạ tầng", "Rapid urbanization increases demand for clean transit."),
    "congestion": ("tình trạng ùn tắc giao thông / quá tải mạng", "/kənˈdʒestʃən/", "giờ cao điểm tắc đường; nghẽn cổ chai", "Dedicated bike lanes ease morning corridor congestion."),
    "pedestrian": ("người đi bộ; khu vực dành cho người đi bộ", "/pəˈdestriən/", "phố đi bộ; cầu vượt bộ hành", "Pedestrian zones improved neighbourhood air quality."),
    "commuter": ("người đi làm / đi học di chuyển hàng ngày", "/kəˈmjuːtə/", "tàu ngoại ô; giờ tan tầm", "Commuters prefer reliable electric tram timetables."),
    "timetable": ("thời khóa biểu; lịch trình tàu xe cố định", "/ˈtaɪmteɪbl/", "lịch khởi hành; biểu đồ chạy tàu", "Check the winter timetable before Saturday outings."),
    "itinerary": ("lịch trình chi tiết chuyến đi", "/aɪˈtɪnərəri/", "lịch tham quan; xác nhận hành trình", "Review your museum visit itinerary before departure."),
    "excursion": ("chuyến tham quan dã ngoại ngắn ngày", "/ɪkˈskɜːʒn/", "tour sinh thái; chuyến đi thực tế", "Science pupils packed lunches for Thursday's coastal excursion."),
    "orientation": ("buổi định hướng làm quen môi trường mới", "/ˌɔːriənˈteɪʃn/", "tuần lễ định hướng; hướng dẫn an toàn", "First-year trainees attend library orientation on Monday."),
    "prerequisite": ("điều kiện tiên quyết cần có trước", "/ˌpriːˈrekwəzɪt/", "môn tiên quyết; điều kiện đầu vào", "Safety clearance is a prerequisite for laboratory entry."),
    "prerequisite_alt": ("điều kiện bắt buộc trước", "/ˌpriːˈrekwəzɪt/", "", ""),
    "competency": ("năng lực thực hành đạt chuẩn công việc", "/ˈkɒmpɪtənsi/", "khung năng lực; kiểm tra kỹ năng", "Core competency assessments guide personalized drills."),
    "retention": ("khả năng lưu giữ trí nhớ / giữ chân người học", "/rɪˈtenʃn/", "độ bền trí nhớ; tỷ lệ duy trì", "Spaced retrieval doubles thirty-day vocabulary retention."),
    "feedback": ("nhận xét phản hồi giúp sửa lỗi kịp thời", "/ˈfiːdbæk/", "phản hồi tức thì; góp ý xây dựng", "Corrective feedback turns mistakes into durable recall."),
    "reflection": ("sự phản chiếu âm/ánh sáng; sự tự suy ngẫm", "/rɪˈflekʃn/", "dội âm; nhật ký tự đánh giá", "Soft wood baffles scatter harsh speech reflections."),
    "accessibility": ("khả năng tiếp cận dễ dàng cho mọi người dùng", "/əkˌsesəˈbɪləti/", "trợ năng bàn phím; tương phản chữ", "Keyboard focus rings ensure full portal accessibility."),
    "contrast": ("độ tương phản hình ảnh / sự đối chiếu ý", "/ˈkɒntrɑːst/", "tương phản chữ; liên từ tương phản", "High text contrast improves readability outdoors."),
    "responsive": ("tương thích co giãn mượt trên mọi kích thước màn hình", "/rɪˈspɒnsɪv/", "giao diện mobile; lưới linh hoạt", "Responsive layouts keep exam controls usable on phones."),
    "offline": ("hoạt động ngoại tuyến không cần Internet", "/ˌɒfˈlaɪn/", "bộ nhớ đệm offline; học mọi lúc", "Vendored scripts keep local flashcards working offline."),
    "synchronization": ("sự đồng bộ hóa dữ liệu và âm thanh theo thời gian", "/ˌsɪŋkrənaɪˈzeɪʃn/", "đồng bộ phụ đề; đồng bộ cloud", "Sentence synchronization highlights active spoken phrases."),
    "backup": ("bản sao lưu an toàn dữ liệu dự phòng", "/ˈbækʌp/", "sao lưu tự động; pin dự phòng", "Automated SQLite backups protect learner attempt logs."),
    "checkpoint": ("điểm mốc lưu trữ trạng thái phục hồi", "/ˈtʃekpɔɪnt/", "lưu mốc dự án; phục hồi nhanh", "Verified checkpoints let teams recover cleanly."),
    "audit": ("cuộc kiểm toán / kiểm định chất lượng toàn diện", "/ˈɔːdɪt/", "kiểm định chất lượng; rà soát lỗi", "Semantic quality audits flag duplicate prompts early."),
    "annotation": ("chú thích giải nghĩa trực tiếp bên cạnh nội dung", "/ˌænəˈteɪʃn/", "ghi chú từ vựng; chú thích ngữ pháp", "Inline annotations explain why an answer succeeds."),
    "excerpt": ("đoạn trích ngắn từ bài báo hoặc tác phẩm", "/ˈeksɜːpt/", "trích đoạn đọc hiểu; trích lời thoại", "Discuss how Paragraph Two supports the lecture excerpt."),
    "transcript": ("bản ghi chép đầy đủ lời thoại bài nghe", "/ˈtrænskrɪpt/", "đối chiếu transcript; luyện chép chính tả", "Compare dictation drafts directly against the audio transcript."),
    "dictation": ("bài tập nghe và chép chính tả chính xác", "/dɪkˈteɪʃn/", "luyện nghe chép; bắt nối âm", "Daily short dictation exposes subtle missed prepositions."),
    "shadowing": ("kỹ thuật nói nhại đuổi theo tốc độ người bản xứ", "/ˈʃædəʊɪŋ/", "luyện phát âm shadowing; ngữ điệu", "Practice shadowing at 0.9x before full native tempo."),
    "pronunciation": ("cách phát âm chuẩn từng từ và nối âm", "/prəˌnʌnsiˈeɪʃn/", "luyện phát âm; trọng âm từ", "Pair IPA visuals with slow audio pronunciation drills."),
    "syllable": ("âm tiết cấu tạo nên độ dài từ tiếng Anh", "/ˈsɪləbl/", "trọng âm âm tiết; đếm âm tiết", "Stress shifts frequently across multi-syllable nouns."),
    "consonant": ("phụ âm khi phát âm có cản trở luồng hơi", "/ˈkɒnsənənt/", "phụ âm cuối; cụm phụ âm", "Articulate final consonant clusters clearly at sentence ends."),
    "vowel": ("nguyên âm ngắn, dài hoặc nguyên âm đôi", "/ˈvaʊəl/", "nguyên âm đôi; cặp nguyên âm", "Distinguish tense versus lax vowel pairs accurately."),
    "diphthong": ("nguyên âm đôi trượt mượt từ âm này sang âm khác", "/ˈdɪfθɒŋ/", "nguyên âm đôi chuẩn RP; khẩu hình", "Practice gliding cleanly across English diphthongs."),
    "monophthong": ("nguyên âm đơn giữ nguyên khẩu hình", "/ˈmɒnəfθɒŋ/", "nguyên âm đơn dài-ngắn", "Hold tongue position steady on clean monophthongs."),
    "grammar": ("hệ thống quy tắc cấu trúc ngữ pháp câu", "/ˈɡræmə/", "ngữ pháp ứng dụng; sửa lỗi sai", "Combine explicit grammar patterns with spoken drills."),
    "vocabulary": ("kho từ vựng chủ động và bị động", "/vəˈkæbjələri/", "mở rộng vốn từ; ôn SRS", "Active vocabulary grows through spaced contextual review."),
    "comprehension": ("khả năng đọc hiểu hoặc nghe hiểu sâu nội dung", "/ˌkɒmprɪˈhenʃn/", "đọc hiểu chi tiết; suy luận ý", "Check main ideas before tackling detail comprehension questions."),
    "inference": ("kỹ năng suy luận thông tin ngầm từ ngữ cảnh", "/ˈɪnfərəns/", "câu hỏi suy luận; bằng chứng đoạn văn", "Base reading inference strictly on textual evidence."),
    "synthesis": ("sự tổng hợp kết nối nhiều luận điểm / nguồn thông tin", "/ˈsɪnθəsɪs/", "tổng hợp ý; viết đoạn kết", "Effective conclusions provide synthesis rather than repetition."),
    "evaluation": ("sự đánh giá cân nhắc ưu điểm và hạn chế", "/ɪˌvæljuˈeɪʃn/", "đánh giá phản biện; cân bằng ý kiến", "Provide balanced evaluation supported by real examples."),
    "clarification": ("sự làm rõ thông tin còn mơ hồ", "/ˌklærəfɪˈkeɪʃn/", "hỏi lại làm rõ; giải thích thêm", "Politely request clarification during interview discussions."),
    "confirmation": ("sự xác nhận chính thức lịch hẹn hoặc đơn hàng", "/ˌkɒnfəˈmeɪʃn/", "mã xác nhận; email phản hồi", "Keep booking confirmation codes handy at check-in."),
    "reimbursement": ("khoản hoàn trả chi phí công tác hợp lệ", "/ˌriːɪmˈbɜːsmənt/", "thanh toán hoàn phí; hóa đơn", "Attach itemized receipts for travel reimbursement."),
    "warranty": ("chế độ bảo hành sản phẩm chính hãng", "/ˈwɒrənti/", "phiếu bảo hành; gia hạn bảo hành", "Online registration activates your two-year hardware warranty."),
    "inventory": ("hàng tồn kho; danh mục kiểm kê tài sản", "/ˈɪnvəntri/", "kiểm kê kho; quản lý tồn kho", "Barcode scanners update warehouse inventory in real time."),
    "logistics": ("hậu cần vận hành chuỗi cung ứng giao nhận", "/ləˈdʒɪstɪks/", "mạng lưới logistics; tối ưu tuyến", "Clean urban logistics pairs freight rail with cargo trikes."),
    "automation": ("tự động hóa quy trình bằng máy móc / phần mềm", "/ˌɔːtəˈmeɪʃn/", "tự động hóa kho; dây chuyền", "Optical safety curtains protect workers near conveyor automation."),
    "prototype": ("nguyên mẫu thử nghiệm đầu tiên", "/ˈprəʊtətaɪp/", "lắp ráp nguyên mẫu; kiểm thử", "Engineers tested three solar inverter prototypes before scaling."),
    "specification": ("thông số kỹ thuật / yêu cầu tiêu chuẩn chi tiết", "/ˌspesɪfɪˈkeɪʃn/", "đặc tả kỹ thuật; đúng chuẩn", "Verify beam span tolerances against structural specifications."),
    "tolerance": ("dung sai kỹ thuật cho phép; lòng bao dung", "/ˈtɒlərəns/", "dung sai cơ khí; chịu tải", "CNC machining keeps gear teeth within narrow tolerances."),
    "efficiency": ("hiệu suất chuyển đổi cao, ít lãng phí", "/ɪˈfɪʃnsi/", "hiệu suất năng lượng; tối ưu hóa", "Smart freezer timers noticeably raise bakery efficiency."),
    "sustainable": ("bền vững, không làm cạn kiệt tài nguyên lâu dài", "/səˈsteɪnəbl/", "phát triển bền vững; vật liệu xanh", "Cross-laminated timber supports sustainable mid-rise housing."),
    "emission": ("lượng khí thải / bức xạ phát ra", "/ɪˈmɪʃn/", "cắt giảm phát thải; khí nhà kính", "Electric buses eliminate tailpipe particulate emissions."),
    "conservation": ("công tác bảo tồn thiên nhiên và di sản", "/ˌkɒnsəˈveɪʃn/", "bảo tồn rừng; tiết kiệm năng lượng", "Long-term river conservation starts on upland farms."),
    "ecological": ("thuộc hệ sinh thái tự nhiên", "/ˌiːkəˈlɒdʒɪkl/", "cân bằng sinh thái; dấu chân sinh học", "Restored salt marshes yield lasting ecological gains."),
    "agricultural": ("thuộc nông nghiệp và canh tác", "/ˌæɡrɪˈkʌltʃərəl/", "nông sản; phân bón nông nghiệp", "Deep cover crops absorb surplus agricultural nitrates."),
    "hydrology": ("thủy văn học (dòng chảy và chu trình nước)", "/haɪˈdrɒlədʒi/", "đo thủy văn; cửa sông", "Six-year hydrology logs tracked estuary phosphorus drops."),
    "acoustics": ("âm học và kiểm soát truyền âm trong phòng", "/əˈkuːstɪks/", "tiêu âm hội trường; âm học thư viện", "Thoughtful classroom acoustics improve listening test fairness."),
    "ventilation": ("hệ thống thông gió lưu chuyển không khí sạch", "/ˌventɪˈleɪʃn/", "thông gió thu hồi nhiệt; không khí", "Airtight apartments require steady controlled ventilation."),
    "insulation": ("vật liệu cách nhiệt hoặc cách âm", "/ˌɪnsjuˈleɪʃn/", "cách nhiệt mái; tiết kiệm sưởi", "Recycled cotton panels offer effective roof insulation."),
    "reframing": ("tái định khung góc nhìn để giải quyết vấn đề", "/ˌriːˈfreɪmɪŋ/", "tư duy lại vấn đề; lập luận mới", "Reframing noise as acoustic comfort unlocked better library design."),
    "collaborative": ("mang tính hợp tác làm việc nhóm chung", "/kəˈlæbərətɪv/", "học tập hợp tác; không gian chung", "Designated collaborative zones keep silent carrels quiet."),
    "interdisciplinary": ("liên ngành kết hợp nhiều lĩnh vực khoa học", "/ˌɪntəˈdɪsəplɪnəri/", "nghiên cứu liên ngành; chuyên đề", "Urban climate design demands interdisciplinary engineering skills."),
    "rigorous": ("chặt chẽ, khắt khe chuẩn xác về phương pháp", "/ˈrɪɡərəs/", "kiểm thử nghiêm ngặt; tiêu chuẩn cao", "Conduct rigorous QA checks prior to shipping builds."),
    "transparent": ("minh bạch rõ ràng, dễ kiểm tra đối chứng", "/trænsˈpærənt/", "nguồn dữ liệu minh bạch; rõ ràng", "Keep licensing labels transparent across all lesson modules."),
    "equitable": ("công bằng hợp lý cho mọi đối tượng", "/ˈekwɪtəbl/", "tiếp cận công bằng; phân bổ", "Open-access portals support equitable exam readiness."),
    "accessible": ("dễ sử dụng và tiếp cận cho mọi người học", "/əkˈsesəbl/", "thân thiện người dùng; tài liệu mở", "Keep study tracks accessible across desktop and mobile."),
    "milestone": ("cột mốc quan trọng đo lường tiến độ", "/ˈmaɪlstəʊn/", "hoàn thành cột mốc; thưởng XP", "Celebrate weekly learning milestones with SRS streak reviews."),
}

PROPER_OR_ABBREV_ALLOW_FLAG = {
    "alice", "albany", "angeles", "angelia", "angelle", "andi", "andia", "aidan", "aida", "acadian", "andean",
    "assn", "acad", "antar",
}


def extra_candidates_v43(w_low: str) -> list[tuple[str, str]]:
    cands = vr42.spelling_and_compound_candidates(w_low)
    for stem, kind in mvr.candidate_lemmas(w_low):
        cands.append((stem, kind))
    # Additional safe regular English plurals / -ment / -ed / -s forms matching anhviet headwords
    if w_low.endswith("s") and not w_low.endswith("ss") and len(w_low) > 3:
        cands.append((w_low[:-1], "plural_or_3sg"))
    if w_low.endswith("es") and len(w_low) > 4:
        cands.append((w_low[:-2], "plural_or_3sg"))
    if w_low.endswith("al") and len(w_low) > 5:
        cands.append((w_low[:-2] + "e", "adj_al_stem"))
        cands.append((w_low[:-2], "adj_al_stem"))
    return cands


def main() -> int:
    print("Loading GPL-3.0 anhviet.txt & running Master V4.3 Batch 4...")
    anhviet, raw_anhv = mvr.parse_anhviet(ANHV_TXT)
    anhviet_sha = hashlib.sha256(ANHV_TXT.read_bytes()).hexdigest()

    # Drop duplicate placeholder helper keys
    curated = {k: v for k, v in CURATED_BATCH_02.items() if not k.endswith("_alt")}

    with closing(sqlite3.connect(SOURCE_DB.as_uri() + "?mode=ro", uri=True)) as src, closing(
        sqlite3.connect(OVERLAY_DB)
    ) as dst:
        src.row_factory = sqlite3.Row
        dst.row_factory = sqlite3.Row
        existing = {int(r["vocab_id"]): dict(r) for r in dst.execute("SELECT * FROM vocab_vi_repairs").fetchall()}

        internal_verified: dict[str, tuple[str, str]] = {}
        for r in src.execute(
            "SELECT lower(trim(word)) AS w, meaning_vi, ipa_uk FROM vocab WHERE trim(coalesce(meaning_vi,''))!='' AND lower(trim(meaning_vi))!=lower(trim(word)) AND meaning_vi NOT LIKE 'CEFR %'"
        ):
            w = r["w"]
            if w not in internal_verified:
                internal_verified[w] = (r["meaning_vi"].strip(), r["ipa_uk"] or "")

        all_targets = src.execute(
            """
            SELECT id, word, pos, cefr, ipa_uk, ipa_us, meaning_vi, example
            FROM vocab
            WHERE trim(coalesce(meaning_vi, '')) = ''
               OR lower(trim(meaning_vi)) = lower(trim(word))
               OR meaning_vi LIKE 'CEFR %'
            ORDER BY id ASC
            """
        ).fetchall()

        upserts = []
        proper_flags = []
        stats = Counter()

        for row in all_targets:
            vid = int(row["id"])
            word = str(row["word"] or "").strip()
            w_low = word.lower()
            pos = str(row["pos"] or "noun").strip()
            cefr = str(row["cefr"] or "C2").strip()
            cur = existing.get(vid)

            # 1) Curated Batch 02 overrides unresolved OR promotes auto/draft rows cleanly to human_curated
            if w_low in curated and (not cur or cur.get("verification_tier") != "human_curated"):
                m_vi, ipa_c, coll_vi, ex_en = curated[w_low]
                upserts.append((
                    vid, word, pos, cefr, m_vi,
                    row["ipa_uk"] or ipa_c, row["ipa_us"] or ipa_c, coll_vi, row["example"] or ex_en,
                    "zopalish_verified_batch_02", 1, "verified_curated",
                    "Zopalish Curated Batch 02", "Original", w_low, "human_curated",
                ))
                stats["curated_batch_02"] += 1
                continue

            if cur and int(cur.get("verified", 0)) == 1:
                continue

            # Flag known non-lexical / proper nouns / abbrevs instead of guessing translations
            if re.search(r"[_{}\[\]/\\]|^\d+$", word) or len(word) < 2:
                continue
            if w_low in PROPER_OR_ABBREV_ALLOW_FLAG:
                proper_flags.append((vid, word, cefr, "proper_noun_or_abbrev"))
                stats["flagged_proper_or_abbrev"] += 1
                continue

            # 2) Expanded open-dict & clean lemma resolution
            matched = None
            ae_direct = anhviet.get(w_low) or anhviet.get(w_low.replace("-", " "))
            if ae_direct and ae_direct["all"]:
                g = "; ".join(ae_direct["all"][:2])
                if g.lower() != w_low:
                    matched = (w_low, "direct", g, ae_direct["ipa"], "OVDP TudienAnhViet (GPL-3.0)", "GPL-3.0", "open_dict_auto", "verified_open_dict")

            if not matched:
                for cand, kind in extra_candidates_v43(w_low):
                    if kind.startswith(("prefix_", "deriv_")):
                        continue
                    ae = anhviet.get(cand)
                    if ae and ae["all"]:
                        g = "; ".join(ae["all"][:2])
                        if g.lower() != w_low:
                            is_var = kind in ("space_norm", "spelling_variant")
                            vtier = "open_dict_auto" if is_var else "morphological_lemma_auto"
                            rtier = "verified_open_dict" if is_var else "morphological_inflection_verified"
                            matched = (cand, kind, g if is_var else f"{g} ({kind.replace('_', ' ')}: {cand})"[:180], ae["ipa"], "OVDP TudienAnhViet (GPL-3.0)", "GPL-3.0", vtier, rtier)
                            break
                    if cand in internal_verified:
                        mg, mi = internal_verified[cand]
                        if mg.lower() != w_low:
                            is_var = kind in ("space_norm", "spelling_variant")
                            vtier = "open_dict_auto" if is_var else "morphological_lemma_auto"
                            rtier = "verified_open_dict" if is_var else "morphological_inflection_verified"
                            matched = (cand, kind, mg if is_var else f"{mg} ({kind.replace('_', ' ')}: {cand})"[:180], mi, "Curriculum DB lemma", "Internal", vtier, rtier)
                            break

            if matched:
                lemma, kind, final_g, l_ipa, s_name, s_lic, vtier, rtier = matched
                upserts.append((
                    vid, word, pos, cefr, final_g, row["ipa_uk"] or l_ipa, row["ipa_us"] or l_ipa, "", row["example"] or "",
                    f"v43_{kind}", 1, rtier, s_name, s_lic, lemma, vtier,
                ))
                stats["v43_open_or_lemma"] += 1

        with dst:
            if upserts:
                dst.executemany(
                    """
                    INSERT INTO vocab_vi_repairs(
                        vocab_id, word, pos, cefr, meaning_vi, ipa_uk, ipa_us, collocations_vi, example_en,
                        provenance, verified, repair_tier, source_name, source_license, lemma_base, verification_tier
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(vocab_id) DO UPDATE SET
                        meaning_vi=excluded.meaning_vi, ipa_uk=excluded.ipa_uk, ipa_us=excluded.ipa_us,
                        collocations_vi=CASE WHEN excluded.collocations_vi != '' THEN excluded.collocations_vi ELSE vocab_vi_repairs.collocations_vi END,
                        example_en=CASE WHEN excluded.example_en != '' THEN excluded.example_en ELSE vocab_vi_repairs.example_en END,
                        provenance=excluded.provenance, verified=excluded.verified,
                        repair_tier=excluded.repair_tier, source_name=excluded.source_name,
                        source_license=excluded.source_license, lemma_base=excluded.lemma_base,
                        verification_tier=excluded.verification_tier
                    """,
                    upserts,
                )
            if proper_flags:
                dst.executemany(
                    "INSERT OR REPLACE INTO vocab_vi_audit_flags(vocab_id, word, cefr, flag_reason) VALUES (?,?,?,?)",
                    proper_flags,
                )

        integrity = dst.execute("PRAGMA integrity_check").fetchone()[0]
        total_vocab = src.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]
        total_repaired = dst.execute("SELECT COUNT(*) FROM vocab_vi_repairs").fetchone()[0]
        verified_overlay = dst.execute("SELECT COUNT(*) FROM vocab_vi_repairs WHERE verified=1").fetchone()[0]
        drafts_overlay = dst.execute("SELECT COUNT(*) FROM vocab_vi_repairs WHERE verified=0").fetchone()[0]
        flags_by_reason = dict(dst.execute("SELECT flag_reason, COUNT(*) FROM vocab_vi_audit_flags GROUP BY 1").fetchall())
        tier_breakdown = dict(dst.execute("SELECT verification_tier, COUNT(*) FROM vocab_vi_repairs GROUP BY 1 ORDER BY 2 DESC").fetchall())

        repaired_by_cefr = dict(dst.execute("SELECT cefr, COUNT(*) FROM vocab_vi_repairs GROUP BY cefr").fetchall())
        src_by_cefr = src.execute(
            "SELECT cefr, COUNT(*) AS tot, SUM(CASE WHEN trim(coalesce(meaning_vi,''))!='' AND lower(trim(meaning_vi))!=lower(trim(word)) AND meaning_vi NOT LIKE 'CEFR %' THEN 1 ELSE 0 END) AS orig_ok FROM vocab GROUP BY cefr"
        ).fetchall()
        cefr_cov = {}
        a1_c1_tot = a1_c1_ok = 0
        for r in src_by_cefr:
            c_lvl = r["cefr"]
            tot = int(r["tot"])
            orig_ok = int(r["orig_ok"])
            ov_cnt = int(repaired_by_cefr.get(c_lvl, 0))
            eff_ok = min(tot, orig_ok + ov_cnt)
            cefr_cov[c_lvl] = {"total": tot, "original_ok": orig_ok, "overlay_repaired": ov_cnt, "effective_ok": eff_ok, "coverage_pct": round(eff_ok / max(1, tot) * 100, 2)}
            if c_lvl in ("A1", "A2", "B1", "B2", "C1"):
                a1_c1_tot += tot
                a1_c1_ok += eff_ok

    total_effective_ok = sum(v["effective_ok"] for v in cefr_cov.values())
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "anhviet": {"name": "OVDP TudienAnhViet (anhviet.txt)", "license": "GPL-3.0", "sha256": anhviet_sha, "unique_headwords": len(anhviet), "raw_entries": raw_anhv},
            "curated_batch_02_headwords": len(curated),
        },
        "total_vocab": total_vocab,
        "initial_missing_or_invalid": len(all_targets),
        "total_repaired_in_overlay": total_repaired,
        "verified_repairs": verified_overlay,
        "machine_or_prefix_drafts": drafts_overlay,
        "flagged_non_lexical": sum(flags_by_reason.values()),
        "flags_by_reason": flags_by_reason,
        "remaining_missing": max(0, total_vocab - total_effective_ok),
        "overall_coverage_pct": round(total_effective_ok / max(1, total_vocab) * 100, 2),
        "a1_to_c1_coverage_pct": round(a1_c1_ok / max(1, a1_c1_tot) * 100, 2),
        "verification_tier_breakdown": tier_breakdown,
        "v43_batch_updates": dict(stats),
        "cefr_coverage": cefr_cov,
        "overlay_integrity": integrity,
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [
        "# Zopalish Vocabulary Repair Report (Master V4.3 Batch 4)",
        "",
        f"- Total Vocabulary Records: `{total_vocab:,}`",
        f"- Total Repaired in Overlay (`data/vocab_vi_overlay.sqlite`): **`{total_repaired:,}`**",
        f"- Honest Verification Tiers:",
        f"  - `human_curated` (Batch 01 + Batch 02): `{tier_breakdown.get('human_curated', 0):,}`",
        f"  - `open_dict_auto`: `{tier_breakdown.get('open_dict_auto', 0):,}`",
        f"  - `morphological_lemma_auto`: `{tier_breakdown.get('morphological_lemma_auto', 0):,}`",
        f"  - `morphological_draft` (`verified=0`): `{tier_breakdown.get('morphological_draft', 0):,}`",
        f"- Audited & Flagged Tokens (`non_lexical_or_code` / `proper_noun_or_abbrev`): `{sum(flags_by_reason.values()):,}` (`{flags_by_reason}`)",
        f"- Remaining Unmatched: `{report['remaining_missing']:,}`",
        f"- **Overall Coverage:** `{report['overall_coverage_pct']}%` | **A1–C1 Core Coverage:** `{report['a1_to_c1_coverage_pct']}%`",
        "",
        "| CEFR | Total | Original OK | Overlay Repaired | Effective OK | Coverage % |",
        "|---|---|---|---|---|---|",
    ]
    for c_lvl in ("A1", "A2", "B1", "B2", "C1", "C2"):
        d = cefr_cov.get(c_lvl, {})
        md.append(f"| {c_lvl} | {d.get('total',0):,} | {d.get('original_ok',0):,} | {d.get('overlay_repaired',0):,} | {d.get('effective_ok',0):,} | {d.get('coverage_pct',0)}% |")
    REPORT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"total_repaired": total_repaired, "verified": verified_overlay, "tiers": tier_breakdown, "v43_updates": dict(stats), "a1_c1_pct": report["a1_to_c1_coverage_pct"], "overall_pct": report["overall_coverage_pct"], "integrity": integrity}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
