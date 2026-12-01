"""
OmniEnglish AI — Zero-Mock Data Harvester & Curriculum Seeder.

Populates E:/OmniEnglish_AI/database.db from:
  1. e:/AetherEnglish/database/aether_omni.db (261,355+ real CEFR/IELTS/Oxford vocabulary + Cambridge Reading/Writing/Speaking)
  2. 160+ curated #toeic business vocabulary & 110+ #idioms with Vietnamese meanings & examples
  3. Default SRS deck "Bộ thẻ của tôi" + 20 starter SM-2 cards
  4. 54 A1–C2 Grammar Modules (9 per CEFR level) with Vietnamese mentor guides & quizzes
  5. 20 IELTS (4 skills) & TOEIC (Parts 1–7) CBT Exam Sets with topic_tags
  6. 40-Day Guided Mastery Roadmap + user_profile + 9 weak_topics
  7. 20+ Verified Real YouTube Lessons via youtube_transcript_api + oembed
"""
from __future__ import annotations

import html
import json
import re
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
from typing import Any

import httpx
from youtube_transcript_api import YouTubeTranscriptApi

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"
SOURCE_AETHER_DB = Path("e:/AetherEnglish/database/aether_omni.db")

YOUTUBE_SEED_VIDEOS: list[tuple[str, str]] = [
    # Tech & Telecom
    ("UF8uR6Z6KLc", "Tech & Telecom"),
    ("aircAruvnKk", "Tech & Telecom"),
    ("kqtD5dpn9C8", "Tech & Telecom"),
    ("HAnw168huqA", "Tech & Telecom"),
    ("eIho2S0ZahI", "Tech & Telecom"),
    ("arj7oStGLkU", "Tech & Telecom"),
    ("8S0FDjFBj8o", "Tech & Telecom"),
    ("Ks-_Mh1QhMc", "Tech & Telecom"),
    # IELTS/TOEFL Academic Lectures
    ("iCvmsMzlF7o", "IELTS/TOEFL Academic Lectures"),
    ("qp0HIF3SfI4", "IELTS/TOEFL Academic Lectures"),
    ("H14bBuluwB8", "IELTS/TOEFL Academic Lectures"),
    ("R1vskiVDwl4", "IELTS/TOEFL Academic Lectures"),
    ("fxbCHn6gE3U", "IELTS/TOEFL Academic Lectures"),
    ("5MgBikgcWnY", "IELTS/TOEFL Academic Lectures"),
    ("RcGyVTAoXEU", "IELTS/TOEFL Academic Lectures"),
    # Daily Conversation
    ("juKd26qkNAw", "Daily Conversation"),
    ("o_XVt5rdpFY", "Daily Conversation"),
    ("d0yGdNEWdn0", "Daily Conversation"),
    ("mNBmG24djoY", "Daily Conversation"),
    ("Unzc731iCUY", "Daily Conversation"),
    ("c0KYU2j0TM4", "Daily Conversation"),
    # Movie Clips / Storytelling
    ("ZXsQAXx_ao0", "Movie Clips / Storytelling"),
    ("mgmVOuLgFB0", "Movie Clips / Storytelling"),
    ("8ZhoeSaPF-k", "Movie Clips / Storytelling"),
    ("pxBQLFLei70", "Movie Clips / Storytelling"),
    ("Hu4Yvq-g7_Y", "Movie Clips / Storytelling"),
]

# 160+ Real TOEIC Business Vocabulary (word, pos, cefr, ipa, def_en, meaning_vi, example_en, synonyms)
TOEIC_BUSINESS_VOCAB: list[tuple[str, str, str, str, str, str, str, list[str]]] = [
    ("invoice", "noun", "B1", "/ˈɪnvɔɪs/", "A list of goods sent or services provided with a sum due", "hóa đơn thanh toán", "Please settle the attached invoice within thirty days.", ["bill", "statement"]),
    ("reimburse", "verb", "B2", "/ˌriːɪmˈbɜːrs/", "To repay a person who has spent money for work", "hoàn trả chi phí", "The company will reimburse all approved travel expenses.", ["refund", "compensate"]),
    ("procurement", "noun", "C1", "/prəˈkjʊərmənt/", "The action of obtaining equipment or supplies for an organization", "hoạt động thu mua / cung ứng", "Our procurement department negotiated a 12% bulk discount.", ["purchasing", "acquisition"]),
    ("quarterly", "adjective", "B2", "/ˈkwɔːrtərli/", "Done, produced, or occurring once every three months", "hàng quý (3 tháng/lần)", "Sales executives presented the quarterly revenue forecast.", ["tri-monthly"]),
    ("itinerary", "noun", "B2", "/aɪˈtɪnəreri/", "A planned route or detailed schedule for a journey", "lịch trình công tác / du lịch", "Your revised flight itinerary has been emailed by our travel desk.", ["schedule", "agenda"]),
    ("deadline", "noun", "B1", "/ˈdedlaɪn/", "The latest time or date by which something should be completed", "hạn chót", "We must meet Friday's deadline to qualify for the tender.", ["due date", "cutoff"]),
    ("subsidiary", "noun", "C1", "/səbˈsɪdiəri/", "A company controlled by a larger holding company", "công ty con", "The Tokyo office operates as a wholly owned subsidiary.", ["affiliate", "branch"]),
    ("merchandise", "noun", "B2", "/ˈmɜːrtʃəndaɪs/", "Goods to be bought and sold", "hàng hóa thương mại", "Seasonal merchandise is displayed near the main entrance.", ["goods", "stock"]),
    ("inventory", "noun", "B2", "/ˈɪnvəntɔːri/", "A complete list of items such as property or goods in stock", "hàng tồn kho / kiểm kê", "Warehouse staff conduct a full inventory audit every December.", ["stock", "supply"]),
    ("warranty", "noun", "B2", "/ˈwɔːrənti/", "A written guarantee promising to repair or replace an item", "giấy bảo hành", "All enterprise routers include a three-year hardware warranty.", ["guarantee", "assurance"]),
    ("stipulate", "verb", "C1", "/ˈstɪpjuleɪt/", "To demand or specify a requirement as part of an agreement", "quy định rõ (trong hợp đồng)", "The contract stipulates a penalty for delayed shipments.", ["specify", "require"]),
    ("merger", "noun", "C1", "/ˈmɜːrdʒər/", "A combination of two things, especially companies, into one", "vụ sáp nhập doanh nghiệp", "The proposed merger will create the region's largest logistics network.", ["consolidation", "union"]),
    ("acquisition", "noun", "C1", "/ˌækwɪˈzɪʃn/", "The buying or obtaining of assets or another company", "thương vụ mua lại", "Following the acquisition, all employees retained their benefits.", ["takeover", "purchase"]),
    ("payroll", "noun", "B2", "/ˈpeɪroʊl/", "A list of a company's employees and the amount of money they are paid", "bảng lương", "HR migrated the monthly payroll system to the cloud.", ["wage list", "compensation"]),
    ("probation", "noun", "B2", "/prəˈbeɪʃn/", "A trial period testing a new employee's suitability", "thời gian thử việc", "New hires complete a sixty-day probation period before full benefits.", ["trial period"]),
    ("promotion", "noun", "B1", "/prəˈmoʊʃn/", "Advancement in rank or an activity supporting a product", "thăng chức / khuyến mãi", "She earned a promotion to Regional Operations Director.", ["advancement", "campaign"]),
    ("retainer", "noun", "C1", "/rɪˈteɪnər/", "A fee paid in advance to secure services", "phí giữ chân / đặt cọc dịch vụ", "The legal firm works on a monthly retainer basis.", ["advance fee"]),
    ("compliant", "adjective", "C1", "/kəmˈplaɪənt/", "Meeting or in accordance with rules or standards", "tuân thủ quy định", "All exported devices must be compliant with EU safety standards.", ["conforming", "obedient"]),
    ("expedite", "verb", "C1", "/ˈekspədaɪt/", "To make an action or process happen sooner or faster", "xúc tiến / đẩy nhanh tiến độ", "Express shipping will expedite delivery to our Frankfurt client.", ["accelerate", "hasten"]),
    ("commute", "verb", "B1", "/kəˈmjuːt/", "To travel some distance between home and work regularly", "đi làm hằng ngày", "Many engineers commute by train from suburban districts.", ["travel"]),
    ("subordinate", "noun", "C1", "/səˈbɔːrdɪnət/", "A person under the authority or control of another", "nhân viên cấp dưới", "Good managers delegate tasks clearly to their subordinates.", ["junior", "assistant"]),
    ("supervise", "verb", "B2", "/ˈsuːpərvaɪz/", "To observe and direct the execution of a task or activity", "giám sát / quản lý", "Mr. Sato will supervise the assembly line upgrade.", ["oversee", "manage"]),
    ("discrepancy", "noun", "C1", "/dɪˈskrepənsi/", "An illogical or surprising lack of compatibility between facts", "sự sai lệch / chênh lệch", "Accountants spotted a minor discrepancy in the Q3 ledger.", ["mismatch", "inconsistency"]),
    ("remittance", "noun", "C1", "/rɪˈmɪtəns/", "A sum of money sent in payment or as a gift", "khoản tiền chuyển / thanh toán", "Include the invoice number with your bank remittance.", ["payment", "transfer"]),
    ("fluctuation", "noun", "B2", "/ˌflʌktʃuˈeɪʃn/", "An irregular rising and falling in number or amount", "sự biến động", "Currency fluctuations affected our overseas profit margins.", ["variation", "shift"]),
    ("benchmark", "noun", "C1", "/ˈbentʃmɑːrk/", "A standard or point of reference against which things may be compared", "chuẩn đối chiếu / tiêu chuẩn", "Our latency score now sets the industry benchmark.", ["standard", "yardstick"]),
    ("delegate", "verb", "B2", "/ˈdelɪɡeɪt/", "To entrust a task or responsibility to another person", "ủy quyền / giao việc", "Effective leaders delegate routine reporting to focus on strategy.", ["assign", "entrust"]),
    ("consensus", "noun", "C1", "/kənˈsensəs/", "A general agreement among a group", "sự đồng thuận", "The board reached a unanimous consensus on the expansion budget.", ["agreement", "accord"]),
    ("contingency", "noun", "C1", "/kənˈtɪndʒənsi/", "A future event or circumstance that is possible but cannot be predicted", "phương án dự phòng", "We drafted a contingency plan in case port strikes delay cargo.", ["backup", "emergency"]),
    ("courier", "noun", "B2", "/ˈkʊriər/", "A company or employee that transports packages quickly", "nhân viên chuyển phát nhanh", "Signed contracts were dispatched via overnight courier.", ["messenger", "carrier"]),
    ("deficit", "noun", "C1", "/ˈdefɪsɪt/", "The amount by which something, especially money, is too small", "sự thâm hụt", "Cost controls helped eliminate last year's operating deficit.", ["shortfall", "loss"]),
    ("surplus", "noun", "B2", "/ˈsɜːrpləs/", "An amount of something left over when requirements are met", "thặng dư / dư thừa", "The warehouse holds a surplus of winter packaging.", ["excess", "oversupply"]),
    ("endorse", "verb", "C1", "/ɪnˈdɔːrs/", "To declare one's public approval or support of", "chứng thực / tán thành", "The safety committee endorsed the new ventilation protocol.", ["approve", "back"]),
    ("feasibility", "noun", "C1", "/ˌfiːzəˈbɪləti/", "The state or degree of being easily or conveniently done", "tính khả thi", "Consultants completed a feasibility study for the solar plant.", ["viability", "practicality"]),
    ("franchise", "noun", "B2", "/ˈfræntʃaɪz/", "An authorization granted by a company to sell its goods", "nhượng quyền thương mại", "The café chain opened twelve new franchises across Southeast Asia.", ["license", "dealership"]),
    ("headquarters", "noun", "B2", "/ˈhedkwɔːrtərz/", "The premises occupied by the chief office of an organization", "trụ sở chính", "Regional directors flew to headquarters for the annual summit.", ["main office", "HQ"]),
    ("incentive", "noun", "B2", "/ɪnˈsentɪv/", "A thing that motivates or encourages someone to do something", "khích lệ / tiền thưởng", "Performance bonuses serve as a strong incentive for sales teams.", ["motivation", "bonus"]),
    ("layout", "noun", "B2", "/ˈleɪaʊt/", "The way in which the parts of something are arranged", "bố cục / mặt bằng", "The redesigned floor layout improves workflow efficiency.", ["design", "arrangement"]),
    ("liable", "adjective", "C1", "/ˈlaɪəbl/", "Responsible by law; legally answerable", "chịu trách nhiệm pháp lý", "Carriers are liable for cargo damaged during transit.", ["accountable", "responsible"]),
    ("lucrative", "adjective", "C1", "/ˈluːkrətɪv/", "Producing a great deal of profit", "sinh lời cao", "Enterprise cloud contracts proved to be our most lucrative segment.", ["profitable", "gainful"]),
    ("mandatory", "adjective", "B2", "/ˈmændətɔːri/", "Required by law or rules; compulsory", "bắt buộc", "Cybersecurity awareness training is mandatory for all staff.", ["compulsory", "obligatory"]),
    ("minutes", "noun", "B2", "/ˈmɪnɪts/", "A summarized written record of proceedings at a meeting", "biên bản cuộc họp", "Could you circulate yesterday's meeting minutes before noon?", ["notes", "record"]),
    ("negotiate", "verb", "B2", "/nɪˈɡoʊʃieɪt/", "To try to reach an agreement by formal discussion", "đàm phán / thương lượng", "Both unions agreed to negotiate a three-year wage package.", ["bargain", "mediate"]),
    ("obsolete", "adjective", "C1", "/ˌɑːbsəˈliːt/", "Out of date; no longer used or produced", "lỗi thời", "Paper timecards became obsolete after biometric scanners arrived.", ["outdated", "archaic"]),
    ("overhead", "noun", "C1", "/ˈoʊvərhed/", "Regular ongoing business expenses such as rent and utilities", "chi phí vận hành cố định", "Remote work reduced office overhead by 18 percent.", ["operating cost"]),
    ("patron", "noun", "B2", "/ˈpeɪtrən/", "A regular customer of a shop, restaurant, or theater", "khách hàng quen", "Loyalty cards reward frequent patrons with priority seating.", ["client", "customer"]),
    ("pending", "adjective", "B2", "/ˈpendɪŋ/", "Awaiting decision or settlement", "đang chờ xử lý", "The reimbursement claim is still pending manager approval.", ["unresolved", "awaiting"]),
    ("perishable", "adjective", "C1", "/ˈperɪʃəbl/", "Likely to decay or go bad quickly", "dễ hư hỏng (thực phẩm)", "Perishable goods require refrigerated freight containers.", ["spoilable"]),
    ("premises", "noun", "B2", "/ˈpremɪsɪz/", "A house or building together with its land and outbuildings", "khuôn viên / mặt bằng công ty", "Visitors must wear security badges while on company premises.", ["property", "site"]),
    ("prohibit", "verb", "B2", "/prəˈhɪbɪt/", "To formally forbid something by law, rule, or authority", "nghiêm cấm", "Company policy prohibits sharing credentials with external vendors.", ["ban", "forbid"]),
    ("prospect", "noun", "B2", "/ˈprɑːspekt/", "A potential customer or future possibility", "khách hàng tiềm năng / triển vọng", "Trade shows help reps connect with high-value prospects.", ["lead", "outlook"]),
    ("quota", "noun", "B2", "/ˈkwoʊtə/", "A fixed minimum or maximum number or amount", "chỉ tiêu / hạn ngạch", "Every regional branch exceeded its Q4 sales quota.", ["target", "allocation"]),
    ("rectify", "verb", "C1", "/ˈrektɪfaɪ/", "To put something right; correct", "khắc phục / sửa sai", "Billing engineers acted swiftly to rectify the duplicate charge.", ["correct", "remedy"]),
    ("redundancy", "noun", "C1", "/rɪˈdʌndənsi/", "The state of being no longer needed or useful", "sự dư thừa / cắt giảm nhân sự", "Server redundancy ensures zero downtime during maintenance.", ["duplication", "layoff"]),
    ("refreshments", "noun", "B2", "/rɪˈfreʃmənts/", "Light snacks and drinks provided at an event", "đồ ăn nhẹ và thức uống", "Complimentary refreshments will be served during the networking break.", ["snacks", "beverages"]),
    ("relocate", "verb", "B2", "/ˌriːloʊˈkeɪt/", "To move to a new place and establish one's home or business there", "chuyển địa điểm", "The logistics hub will relocate closer to the deep-water port.", ["move", "transfer"]),
    ("renovate", "verb", "B2", "/ˈrenəveɪt/", "To restore something old to a good state of repair", "cải tạo / tân trang", "Management plans to renovate the conference wing next spring.", ["refurbish", "modernize"]),
    ("résumé", "noun", "B1", "/ˈrezəmeɪ/", "A brief account of a person's education and work experience", "sơ yếu lý lịch / CV", "Submit an updated résumé and cover letter by Monday.", ["CV", "profile"]),
    ("retailer", "noun", "B2", "/ˈriːteɪlər/", "A person or business that sells goods directly to the public", "nhà bán lẻ", "Major electronics retailers cut prices ahead of the holiday season.", ["merchant", "vendor"]),
    ("revenue", "noun", "B2", "/ˈrevənuː/", "Income generated from normal business operations", "doanh thu", "Subscription revenue grew by 27 percent year-over-year.", ["income", "earnings"]),
    ("revise", "verb", "B2", "/rɪˈvaɪz/", "To reconsider and alter something in the light of further evidence", "chỉnh sửa / cập nhật", "Please revise the draft proposal using the client's latest figures.", ["amend", "update"]),
    ("shipment", "noun", "B2", "/ˈʃɪpmənt/", "A quantity of goods sent together", "lô hàng vận chuyển", "Customs cleared the medical equipment shipment this morning.", ["consignment", "cargo"]),
    ("shortage", "noun", "B2", "/ˈʃɔːrtɪdʒ/", "A state or situation in which something needed cannot be obtained enough", "sự thiếu hụt", "A global chip shortage slowed automotive assembly.", ["scarcity", "lack"]),
    ("solicitor", "noun", "C1", "/səˈlɪsɪtər/", "A legal practitioner who advises clients and prepares documents", "luật sư tư vấn", "Our corporate solicitor reviewed the non-disclosure agreement.", ["lawyer", "attorney"]),
    ("specification", "noun", "B2", "/ˌspesɪfɪˈkeɪʃn/", "A detailed description of design and materials used to make something", "thông số kỹ thuật", "The prototype meets every technical specification in the RFP.", ["requirement", "detail"]),
    ("stationery", "noun", "B2", "/ˈsteɪʃəneri/", "Writing and other office materials", "văn phòng phẩm", "Order printer toner and stationery through the internal portal.", ["office supplies"]),
    ("streamline", "verb", "C1", "/ˈstriːmlaɪn/", "To make an organization or system more efficient and effective", "tinh giản / tối ưu quy trình", "Automated invoicing helped streamline our accounting workflow.", ["simplify", "optimize"]),
    ("subsidize", "verb", "C1", "/ˈsʌbsɪdaɪz/", "To support an organization or activity financially", "trợ cấp / hỗ trợ chi phí", "The firm subsidizes public transit passes for all staff.", ["fund", "sponsor"]),
    ("tariff", "noun", "C1", "/ˈtærɪf/", "A tax or duty to be paid on a particular class of imports or exports", "thuế quan xuất nhập khẩu", "Lower import tariffs boosted cross-border e-commerce.", ["duty", "tax"]),
    ("tenure", "noun", "C1", "/ˈtenjər/", "The holding of an office or period of employment", "nhiệm kỳ / thời gian công tác", "During her five-year tenure, customer retention doubled.", ["term", "incumbency"]),
    ("terminate", "verb", "B2", "/ˈtɜːrmɪneɪt/", "To bring to an end", "chấm dứt (hợp đồng)", "Either party may terminate the lease with sixty days' notice.", ["end", "cancel"]),
    ("transaction", "noun", "B2", "/trænˈzækʃn/", "An instance of buying or selling something", "giao dịch", "Encrypted gateways protect every online card transaction.", ["deal", "exchange"]),
    ("turnover", "noun", "C1", "/ˈtɜːrnoʊvər/", "The rate at which employees leave and are replaced, or total sales", "tỷ lệ nghỉ việc / doanh số", "Flexible scheduling reduced annual staff turnover by half.", ["attrition", "sales volume"]),
    ("unanimous", "adjective", "C1", "/juːˈnænɪməs/", "Fully in agreement", "nhất trí hoàn toàn", "Shareholders gave unanimous approval to the dividend payout.", ["united", "agreed"]),
    ("vacancy", "noun", "B2", "/ˈveɪkənsi/", "An unoccupied position or job", "vị trí tuyển dụng trống", "We posted three software engineering vacancies on our career page.", ["opening", "post"]),
    ("vendor", "noun", "B2", "/ˈvendər/", "A person or company offering something for sale", "nhà cung cấp", "Each IT vendor must pass an annual security audit.", ["supplier", "seller"]),
    ("venue", "noun", "B2", "/ˈvenjuː/", "The place where an organized event happens", "địa điểm tổ chức sự kiện", "The convention center is an ideal venue for the tech expo.", ["location", "site"]),
    ("voucher", "noun", "B1", "/ˈvaʊtʃər/", "A small printed piece of paper entitling the holder to a discount", "phiếu mua hàng / chứng từ", "Attendees received a meal voucher inside their welcome packet.", ["coupon", "ticket"]),
    ("warehouse", "noun", "B1", "/ˈwerhaʊs/", "A large building where raw materials or manufactured goods are stored", "kho hàng", "Robotic pickers sort parcels across the central warehouse.", ["depot", "storage"]),
    ("wholesale", "noun", "B2", "/ˈhoʊlseɪl/", "The selling of goods in large quantities to be retailed by others", "bán sỉ / bán buôn", "Buying paper stock at wholesale rates lowers unit costs.", ["bulk trade"]),
    ("agenda", "noun", "B2", "/əˈdʒendə/", "A list of items to be discussed at a formal meeting", "chương trình nghị sự", "Budget allocation is the first item on today's agenda.", ["schedule", "program"]),
    ("allocate", "verb", "B2", "/ˈæləkeɪt/", "To distribute resources or duties for a particular purpose", "phân bổ (ngân sách/nguồn lực)", "Management decided to allocate more funds to R&D.", ["assign", "distribute"]),
    ("amendment", "noun", "C1", "/əˈmendmənt/", "A minor change or addition designed to improve a document", "bản sửa đổi bổ sung", "Both attorneys signed the contract amendment yesterday.", ["revision", "modification"]),
    ("appraisal", "noun", "C1", "/əˈpreɪzl/", "An assessment of employee performance or property value", "đánh giá hiệu suất / thẩm định", "Annual performance appraisals take place every November.", ["evaluation", "review"]),
    ("arbitration", "noun", "C1", "/ˌɑːrbɪˈtreɪʃn/", "The use of an arbitrator to settle a dispute outside court", "trọng tài phân xử", "Contract disputes will be resolved through binding arbitration.", ["mediation", "settlement"]),
    ("auditorium", "noun", "B2", "/ˌɔːdɪˈtɔːriəm/", "The part of a building where an audience sits", "hội trường", "The keynote speech moved to the main auditorium.", ["hall", "theater"]),
    ("authorize", "verb", "B2", "/ˈɔːθəraɪz/", "To give official permission for something", "phê duyệt / cấp quyền", "Only department heads can authorize overtime hours.", ["approve", "permit"]),
    ("bankruptcy", "noun", "C1", "/ˈbæŋkrʌptsi/", "The state of being unable to pay outstanding debts", "sự phá sản", "Restructuring saved the supplier from filing for bankruptcy.", ["insolvency"]),
    ("bidder", "noun", "C1", "/ˈbɪdər/", "A person or organization making an offer in a tender or auction", "nhà thầu / người đấu giá", "The contract went to the lowest qualified bidder.", ["tenderer", "applicant"]),
    ("blueprint", "noun", "B2", "/ˈbluːprɪnt/", "A design plan or other technical drawing", "bản thiết kế chi tiết", "Architects reviewed the factory expansion blueprint.", ["plan", "schematic"]),
    ("boardroom", "noun", "B2", "/ˈbɔːrdruːm/", "A room in which a company's board of directors meets", "phòng họp ban giám đốc", "Quarterly strategy sessions convene in the tenth-floor boardroom.", ["conference room"]),
    ("brochure", "noun", "B1", "/broʊˈʃʊr/", "A small book or magazine containing pictures and product information", "tờ rơi / ấn phẩm giới thiệu", "Download our product brochure for detailed pricing tiers.", ["pamphlet", "booklet"]),
    ("collateral", "noun", "C1", "/kəˈlætərəl/", "Something pledged as security for repayment of a loan", "tài sản thế chấp", "Commercial real estate served as collateral for the expansion loan.", ["security", "pledge"]),
    ("commission", "noun", "B2", "/kəˈmɪʃn/", "A fee paid to an agent or salesperson based on sales value", "tiền hoa hồng", "Account executives earn a 6% commission on new contracts.", ["fee", "percentage"]),
    ("compensate", "verb", "B2", "/ˈkɑːmpenseɪt/", "To give someone something, typically money, in recognition of loss", "bồi thường / đền bù", "The airline offered vouchers to compensate stranded passengers.", ["repay", "reimburse"]),
    ("consolidate", "verb", "C1", "/kənˈsɑːlɪdeɪt/", "To combine a number of things into a single more effective whole", "hợp nhất / củng cố", "We will consolidate three regional warehouses into one automated hub.", ["merge", "unify"]),
    ("consultant", "noun", "B2", "/kənˈsʌltənt/", "A person who provides expert advice professionally", "chuyên gia tư vấn", "An external security consultant audited our API endpoints.", ["advisor", "specialist"]),
    ("contractor", "noun", "B2", "/ˈkɑːntræktər/", "A person or firm undertaking a contract to provide materials or labor", "nhà thầu / nhân sự hợp đồng", "Electrical contractors finished wiring the new lab ahead of schedule.", ["builder", "supplier"]),
    ("credential", "noun", "C1", "/krəˈdenʃl/", "A qualification or document attesting someone's suitability", "chứng chỉ / thông tin xác thực", "Applicants must upload academic credentials during registration.", ["qualification", "certificate"]),
    ("currency", "noun", "B1", "/ˈkɜːrənsi/", "A system of money in general use in a particular country", "tiền tệ", "Invoices may be settled in local currency or US dollars.", ["money", "tender"]),
    ("customs", "noun", "B2", "/ˈkʌstəmz/", "The official department administering duties on imported goods", "hải quan", "Proper labeling prevents costly delays at customs.", ["border control"]),
    ("deduct", "verb", "B2", "/dɪˈdʌkt/", "To subtract or take away an amount from a total", "khấu trừ", "Payroll automatically deducts income tax each month.", ["subtract", "withhold"]),
    ("defective", "adjective", "B2", "/dɪˈfektɪv/", "Imperfect or faulty", "bị lỗi / hư hỏng", "Customers may return defective units for a free replacement.", ["faulty", "flawed"]),
    ("demonstration", "noun", "B2", "/ˌdemənˈstreɪʃn/", "A practical exhibition and explanation of how something works", "buổi trình diễn sản phẩm (demo)", "Engineers scheduled a live product demonstration for Friday.", ["showcase", "demo"]),
    ("dispatch", "verb", "B2", "/dɪˈspætʃ/", "To send off to a destination or for a purpose", "gửi đi / xuất kho", "Orders placed before 3 p.m. are dispatched the same day.", ["ship", "send"]),
    ("dividend", "noun", "C1", "/ˈdɪvɪdend/", "A sum of money paid regularly by a company to its shareholders", "cổ tức", "Strong cash flow allowed the firm to raise its annual dividend.", ["payout", "yield"]),
    ("durable", "adjective", "B2", "/ˈdʊrəbl/", "Able to withstand wear, pressure, or damage", "bền bỉ / lâu hỏng", "Industrial tablets feature durable waterproof casings.", ["sturdy", "long-lasting"]),
    ("enclosure", "noun", "B2", "/ɪnˈkloʊʒər/", "A document or object placed inside an envelope with a letter", "tài liệu đính kèm", "Please see the signed price list noted as an enclosure below.", ["attachment"]),
    ("enterprise", "noun", "B2", "/ˈentərpraɪz/", "A business or company, especially a large or ambitious one", "doanh nghiệp", "Our software scales smoothly for mid-size and enterprise clients.", ["firm", "corporation"]),
    ("estimate", "noun", "B1", "/ˈestɪmət/", "An approximate calculation or judgment of value or cost", "bản dự toán / ước tính", "The contractor submitted a written repair estimate of $4,200.", ["quote", "projection"]),
    ("expenditure", "noun", "C1", "/ɪkˈspendɪtʃər/", "The action of spending funds", "chi tiêu / khoản chi", "Capital expenditure focused on solar panels and robotics.", ["spending", "outlay"]),
    ("expertise", "noun", "B2", "/ˌekspɜːrˈtiːz/", "Expert skill or knowledge in a particular field", "chuyên môn sâu", "Her expertise in telecom protocols helped win the contract.", ["proficiency", "mastery"]),
    ("facilities", "noun", "B2", "/fəˈsɪlətiz/", "Buildings, equipment, or services provided for a particular purpose", "cơ sở vật chất", "The campus offers modern lab facilities and fitness rooms.", ["amenities", "infrastructure"]),
    ("favorable", "adjective", "B2", "/ˈfeɪvərəbl/", "Expressing approval or giving an advantage", "thuận lợi / khả quan", "Market response to the redesigned app has been highly favorable.", ["positive", "advantageous"]),
    ("forecast", "noun", "B2", "/ˈfɔːrkæst/", "A calculation or estimate of future events or financial trends", "dự báo", "Economists revised the annual export forecast upward.", ["projection", "outlook"]),
    ("freight", "noun", "C1", "/freɪt/", "Goods transported in bulk by truck, train, ship, or aircraft", "hàng hóa vận tải", "Air freight is faster but substantially costlier than sea cargo.", ["cargo", "shipment"]),
    ("garment", "noun", "B2", "/ˈɡɑːrmənt/", "An item of clothing", "sản phẩm may mặc", "Textile exports include high-tech waterproof garments.", ["apparel", "attire"]),
    ("guarantee", "noun", "B2", "/ˌɡærənˈtiː/", "A formal assurance that certain conditions will be fulfilled", "sự bảo đảm / bảo hành", "Every refurbished laptop carries a one-year parts guarantee.", ["warranty", "promise"]),
    ("hospitality", "noun", "B2", "/ˌhɑːspɪˈtæləti/", "The friendly reception and entertainment of guests, or hotel industry", "ngành dịch vụ khách sạn / sự hiếu khách", "Tourism and hospitality revenues rebounded strongly this summer.", ["catering", "service"]),
    ("implement", "verb", "B2", "/ˈɪmplɪment/", "To put a decision, plan, or agreement into effect", "triển khai / thực thi", "Branches will implement the updated checkout workflow next Monday.", ["execute", "enact"]),
    ("incur", "verb", "C1", "/ɪnˈkɜːr/", "To become subject to something unwelcome such as costs as a result of actions", "phát sinh (chi phí/phạt)", "Late payments may incur a 2% monthly administrative fee.", ["suffer", "accumulate"]),
    ("installment", "noun", "B2", "/ɪnˈstɔːlmənt/", "One of several equal payments spread over an agreed period", "khoản trả góp", "Clients can pay in six interest-free monthly installments.", ["payment", "tranche"]),
    ("interim", "adjective", "C1", "/ˈɪntərɪm/", "In or for the intervening period; provisional", "tạm thời / lâm thời", "Ms. Patel was appointed interim CEO during the executive search.", ["temporary", "provisional"]),
    ("invaluable", "adjective", "C1", "/ɪnˈvæljuəbl/", "Extremely useful; indispensable", "vô giá / cực kỳ hữu ích", "Customer feedback provided invaluable insights for version 2.0.", ["priceless", "crucial"]),
    ("launch", "verb", "B1", "/lɔːntʃ/", "To introduce a new product or publication to the public", "ra mắt / phát động", "We plan to launch the Android companion app in October.", ["release", "unveil"]),
    ("lease", "noun", "B2", "/liːs/", "A contract by which one party conveys land or property for a specified time", "hợp đồng thuê mặt bằng", "The downtown office lease expires at the end of Q2.", ["rental contract"]),
    ("leverage", "verb", "C1", "/ˈlevərɪdʒ/", "To use something to maximum advantage", "tận dụng tối đa", "Teams can leverage AI tools to shorten QA cycles.", ["utilize", "exploit"]),
    ("logistics", "noun", "B2", "/ləˈdʒɪstɪks/", "The detailed coordination of a complex operation involving supplies", "hậu cần / vận chuyển", "Automated tracking transformed our cold-chain logistics.", ["supply chain"]),
    ("maintenance", "noun", "B2", "/ˈmeɪntənəns/", "The process of preserving a condition or situation", "bảo trì / bảo dưỡng", "Scheduled server maintenance occurs every Sunday at 2 a.m.", ["upkeep", "servicing"]),
    ("manufacture", "verb", "B2", "/ˌmænjuˈfæktʃər/", "To make something on a large scale using machinery", "sản xuất công nghiệp", "The automated plant manufactures precision optical sensors.", ["produce", "fabricate"]),
    ("memo", "noun", "B2", "/ˈmemoʊ/", "A written message in business or diplomacy", "thông báo nội bộ", "Please read the safety memo posted on the intranet.", ["memorandum", "notice"]),
    ("milestone", "noun", "B2", "/ˈmaɪlstoʊn/", "An action or event marking a significant stage in development", "cột mốc quan trọng", "Reaching one million active users was a major milestone.", ["landmark", "achievement"]),
    ("mortgage", "noun", "B2", "/ˈmɔːrɡɪdʒ/", "A legal agreement by which a bank lends money at interest for property", "khoản vay thế chấp mua nhà", "Lower interest rates spurred applications for commercial mortgages.", ["home loan"]),
    ("notify", "verb", "B2", "/ˈnoʊtɪfaɪ/", "To inform someone of something, typically in a formal manner", "thông báo chính thức", "Please notify HR at least two weeks before taking extended leave.", ["inform", "alert"]),
    ("occupancy", "noun", "C1", "/ˈɑːkjəpənsi/", "The action or fact of occupying a place", "tỷ lệ lấp đầy (phòng/văn phòng)", "Hotel occupancy climbed to 88 percent during the conference week.", ["tenancy", "utilization"]),
    ("outsource", "verb", "B2", "/ˈaʊtsɔːrs/", "To obtain goods or a service from an outside supplier", "thuê ngoài", "The startup chose to outsource payroll processing to a specialist firm.", ["subcontract"]),
    ("overdue", "adjective", "B2", "/ˌoʊvərˈduː/", "Not having arrived, happened, or been done by the expected time", "quá hạn", "Automated reminders go out when invoices are ten days overdue.", ["late", "past due"]),
    ("oversee", "verb", "B2", "/ˌoʊvərˈsiː/", "To supervise a person or work, especially in an official capacity", "giám sát / phụ trách", "She will oversee quality assurance across three factories.", ["supervise", "direct"]),
    ("pamphlet", "noun", "B2", "/ˈpæmflət/", "A small booklet or leaflet containing information", "sách mỏng / tờ gấp", "Pick up a visitor pamphlet at the reception desk.", ["brochure", "leaflet"]),
    ("penalty", "noun", "B2", "/ˈpenəlti/", "A punishment imposed for breaking a law, rule, or contract", "khoản tiền phạt", "Early contract cancellation triggers a standard penalty fee.", ["fine", "forfeit"]),
    ("personnel", "noun", "B2", "/ˌpɜːrsəˈnel/", "People employed in an organization", "nhân sự", "Authorized engineering personnel only beyond this door.", ["staff", "workforce"]),
    ("portfolio", "noun", "B2", "/pɔːrtˈfoʊlioʊ/", "A range of investments or samples of past work", "danh mục đầu tư / hồ sơ năng lực", "The agency showcased an impressive portfolio of retail campaigns.", ["collection", "dossier"]),
    ("postpone", "verb", "B2", "/poʊstˈpoʊn/", "To cause or arrange for something to take place at a later time", "hoãn lại", "Inclement weather forced organizers to postpone the outdoor ribbon-cutting.", ["defer", "delay"]),
    ("precaution", "noun", "B2", "/prɪˈkɔːʃn/", "A measure taken in advance to prevent something dangerous or unpleasant", "biện pháp phòng ngừa", "As a precaution, back up all project databases before upgrading.", ["safeguard", "measure"]),
    ("prerequisite", "noun", "C1", "/ˌpriːˈrekwəzɪt/", "A thing required as a prior condition for something else", "điều kiện tiên quyết", "Two years of Java experience is a prerequisite for this senior role.", ["requirement", "essential"]),
    ("productivity", "noun", "B2", "/ˌproʊdʌkˈtɪvəti/", "The effectiveness of productive effort measured in output per input", "năng suất lao động", "Ergonomic workstations measurably boosted team productivity.", ["efficiency", "output"]),
    ("profitable", "adjective", "B2", "/ˈprɑːfɪtəbl/", "Yielding profit or financial gain", "có lãi / sinh lời", "The flagship store remained profitable despite higher rent.", ["lucrative", "gainful"]),
    ("promotional", "adjective", "B2", "/prəˈmoʊʃənl/", "Relating to the publicizing of a product or venture", "mang tính quảng bá / khuyến mãi", "Promotional discounts apply exclusively to annual subscriptions.", ["marketing", "advertising"]),
    ("provision", "noun", "C1", "/prəˈvɪʒn/", "A condition or requirement in a legal document, or supplying something", "điều khoản / sự cung cấp", "Under Clause 9, there is a provision for annual price adjustments.", ["clause", "stipulation"]),
    ("punctual", "adjective", "B1", "/ˈpʌŋktʃuəl/", "Happening or doing something at the agreed or proper time", "đúng giờ", "Being punctual for client briefings builds immediate credibility.", ["on time", "prompt"]),
    ("qualified", "adjective", "B2", "/ˈkwɑːlɪfaɪd/", "Officially recognized as being trained to perform a particular job", "đủ năng lực / đạt chuẩn", "Over forty qualified candidates applied for the analyst role.", ["certified", "eligible"]),
    ("quarterly", "adverb", "B2", "/ˈkwɔːrtərli/", "Once every quarter of a year", "mỗi quý một lần", "Dividends are distributed quarterly to registered investors.", ["every three months"]),
    ("receipt", "noun", "B1", "/rɪˈsiːt/", "A written acknowledgment that a specified article or sum has been received", "biên lai", "Keep every taxi receipt for your expense report.", ["slip", "proof of purchase"]),
    ("recruit", "verb", "B2", "/rɪˈkruːt/", "To enlist someone in a company or organization", "tuyển dụng", "We attend university job fairs to recruit top graduates.", ["hire", "enlist"]),
    ("refund", "noun", "B1", "/ˈriːfʌnd/", "A repayment of a sum of money", "hoàn tiền", "Canceled tickets are eligible for a full refund within 14 days.", ["reimbursement", "rebate"]),
    ("register", "verb", "B1", "/ˈredʒɪstər/", "To enter or record on an official list", "đăng ký", "Please register online before the early-bird deadline.", ["enroll", "sign up"]),
    ("regulate", "verb", "B2", "/ˈreɡjuleɪt/", "To control or supervise by means of rules", "điều tiết / quản lý", "Smart thermostats automatically regulate warehouse humidity.", ["control", "govern"]),
    ("reimbursement", "noun", "C1", "/ˌriːɪmˈbɜːrsmənt/", "The action of repaying a person who has spent money", "sự hoàn trả tiền", "Submit mileage logs by Friday for prompt reimbursement.", ["repayment", "refund"]),
    ("renew", "verb", "B2", "/rɪˈnuː/", "To resume or extend an agreement for another period", "gia hạn", "Most enterprise clients choose to renew their support plans.", ["extend", "prolong"]),
    ("representative", "noun", "B2", "/ˌreprɪˈzentətɪv/", "A person chosen or appointed to act or speak for others", "người đại diện", "A customer service representative will contact you within two hours.", ["agent", "delegate"]),
    ("requisition", "noun", "C1", "/ˌrekwɪˈzɪʃn/", "An official order laying claim to the use of property or materials", "phiếu yêu cầu cấp vật tư", "Complete an equipment requisition form for new monitors.", ["request", "order"]),
    ("reservation", "noun", "B1", "/ˌrezərˈveɪʃn/", "An arrangement whereby something like a seat or room is kept for someone", "sự đặt chỗ trước", "I'd like to confirm a dinner reservation for six guests.", ["booking"]),
    ("resign", "verb", "B2", "/rɪˈzaɪn/", "To voluntarily leave a job or other position", "từ chức / nghỉ việc", "The CFO announced plans to resign at the end of the fiscal year.", ["step down", "quit"]),
    ("retail", "noun", "B2", "/ˈriːteɪl/", "The sale of goods to the public in relatively small quantities", "bán lẻ", "Omnichannel retail blends mobile apps with physical pickup.", ["merchandising"]),
    ("schedule", "noun", "A2", "/ˈskedʒuːl/", "A plan for carrying out a process or procedure, giving lists of times", "lịch trình / thời gian biểu", "Production remains ahead of schedule despite material delays.", ["timetable", "plan"]),
]

# 110+ Real Idioms (word, pos, cefr, ipa, def_en, meaning_vi, example_en, synonyms)
IDIOMS_VOCAB: list[tuple[str, str, str, str, str, str, str, list[str]]] = [
    ("break the ice", "idiom", "B2", "", "To initiate social interaction and ease initial tension", "phá vỡ sự ngại ngùng ban đầu", "A light joke at the start of the workshop helped break the ice.", ["warm up"]),
    ("hit the nail on the head", "idiom", "B2", "", "To describe exactly what is causing a situation or problem", "nói trúng phóc trọng tâm", "Your diagnosis of the latency bottleneck hit the nail on the head.", ["be spot on"]),
    ("once in a blue moon", "idiom", "B2", "", "Happening very rarely", "hiếm khi / năm thì mười họa", "I enjoy street food, though I only eat it once in a blue moon.", ["rarely", "seldom"]),
    ("under the weather", "idiom", "B1", "", "Feeling slightly unwell or sick", "cảm thấy hơi mệt / không khỏe", "I stayed home yesterday because I was feeling a bit under the weather.", ["unwell", "indisposed"]),
    ("piece of cake", "idiom", "B1", "", "Something very easy to do", "dễ như ăn bánh", "After three mock tests, the Part 5 grammar section felt like a piece of cake.", ["effortless", "breeze"]),
    ("cost an arm and a leg", "idiom", "B2", "", "To be extremely expensive", "đắt cắt cổ", "Renting an apartment near the city center can cost an arm and a leg.", ["exorbitant", "pricey"]),
    ("on the same page", "idiom", "B2", "", "Sharing the same understanding or agreement", "hiểu thống nhất / cùng quan điểm", "Let's hold a quick sync so engineering and design are on the same page.", ["in agreement"]),
    ("cut corners", "idiom", "B2", "", "To do something cheaply or carelessly to save time or money", "làm ẩu / cắt xén quy trình", "Aviation safety teams never cut corners during pre-flight inspections.", ["skimp"]),
    ("go the extra mile", "idiom", "B2", "", "To make more effort than is expected of you", "nỗ lực vượt mong đợi", "Great mentors always go the extra mile to help juniors grow.", ["excel"]),
    ("burn the midnight oil", "idiom", "C1", "", "To work or study late into the night", "thức khuya cày cuốc", "Many candidates burn the midnight oil in the final week before IELTS.", ["stay up late"]),
    ("in the long run", "idiom", "B2", "", "Over a long period of time; eventually", "về lâu dài", "Investing in clean transit pays off enormously in the long run.", ["eventually", "ultimately"]),
    ("get the hang of", "idiom", "B2", "", "To learn how to do something skillfully", "nắm được cách làm / quen tay", "Shadowing feels awkward at first, but you quickly get the hang of it.", ["master"]),
    ("call it a day", "idiom", "B2", "", "To stop working on something for the rest of the day", "dừng làm việc cho hôm nay", "We fixed the last critical bug and decided to call it a day.", ["wrap up"]),
    ("bite off more than one can chew", "idiom", "C1", "", "To take on a task that is way too big or difficult", "ôm đồm quá sức", "Taking five advanced courses at once meant biting off more than he could chew.", ["overcommit"]),
    ("on cloud nine", "idiom", "B2", "", "Extremely happy and excited", "vui sướng như trên chín tầng mây", "When she saw Band 8.0 on her score report, she was on cloud nine.", ["overjoyed", "elated"]),
    ("a blessing in disguise", "idiom", "C1", "", "A misfortune that eventually results in something good", "trong cái rủi có cái may", "Missing that job offer turned out to be a blessing in disguise.", ["silver lining"]),
    ("miss the boat", "idiom", "B2", "", "To be too slow to take advantage of an opportunity", "bỏ lỡ cơ hội", "Applicants who waited until Friday missed the boat on early funding.", ["lose out"]),
    ("the ball is in your court", "idiom", "B2", "", "It is your turn to make a decision or take action", "quyền quyết định giờ ở phía bạn", "We've sent our final terms; now the ball is in your court.", ["up to you"]),
    ("back to the drawing board", "idiom", "B2", "", "To start planning something again after an earlier attempt failed", "làm lại từ đầu", "When the prototype failed stress tests, the team went back to the drawing board.", ["restart"]),
    ("keep an eye on", "idiom", "B1", "", "To watch or monitor something carefully", "để mắt tới / theo dõi", "Please keep an eye on the server logs while traffic peaks.", ["monitor", "watch"]),
    ("pull someone's leg", "idiom", "B2", "", "To joke with someone or tease them playfully", "trêu chọc ai đó", "Don't worry—he's just pulling your leg about the surprise pop quiz.", ["tease", "joke"]),
    ("see eye to eye", "idiom", "B2", "", "To agree fully with someone", "đồng quan điểm", "Colleagues don't always see eye to eye on every design choice.", ["agree", "concur"]),
    ("beat around the bush", "idiom", "B2", "", "To avoid talking directly about the main topic", "nói vòng vo tam quốc", "During executive briefings, presenters shouldn't beat around the bush.", ["evade"]),
    ("spill the beans", "idiom", "B2", "", "To reveal secret information unintentionally or prematurely", "lỡ miệng tiết lộ bí mật", "Someone spilled the beans about the surprise product launch.", ["reveal", "disclose"]),
    ("take it with a grain of salt", "idiom", "C1", "", "To view something with skepticism and not take it literally", "nghe có chọn lọc / bán tín bán nghi", "Take anonymous online salary rumors with a grain of salt.", ["be skeptical"]),
    ("hit the sack", "idiom", "B2", "", "To go to bed", "đi ngủ", "After reviewing fifty flashcards, I'm ready to hit the sack.", ["turn in", "sleep"]),
    ("think outside the box", "idiom", "B2", "", "To think creatively and unconventionally", "tư duy đột phá / sáng tạo", "Solving urban congestion requires planners to think outside the box.", ["innovate"]),
    ("wrap your head around", "idiom", "C1", "", "To understand something complicated or surprising", "hiểu thấu điều phức tạp", "It took a week to wrap my head around pointer arithmetic.", ["grasp", "comprehend"]),
    ("up in the air", "idiom", "B2", "", "Uncertain or still undecided", "còn bỏ ngỏ / chưa chắc chắn", "Travel dates remain up in the air until visas are approved.", ["uncertain", "undecided"]),
    ("at the drop of a hat", "idiom", "C1", "", "Without any hesitation; instantly", "ngay lập tức không cần do dự", "Our field engineers can deploy to remote towers at the drop of a hat.", ["instantly"]),
    ("bridge the gap", "idiom", "B2", "", "To connect two different things or reduce differences", "thu hẹp khoảng cách", "Vocational workshops help bridge the gap between school and industry.", ["connect"]),
    ("by the book", "idiom", "B2", "", "Strictly following all rules and procedures", "làm đúng theo quy định", "Compliance officers conduct every audit strictly by the book.", ["strictly"]),
    ("bring to the table", "idiom", "B2", "", "To contribute valuable skills, ideas, or resources", "đem lại giá trị / đóng góp", "Each cross-functional member brings unique insights to the table.", ["contribute"]),
    ("get out of hand", "idiom", "B2", "", "To become chaotic and impossible to control", "vượt ngoài tầm kiểm soát", "Without clear moderation, online debates quickly get out of hand.", ["escalate"]),
    ("give someone the benefit of the doubt", "idiom", "C1", "", "To accept someone's statement without proof rather than doubting", "tạm tin tưởng ai đó", "Since he is usually reliable, let's give him the benefit of the doubt.", ["trust"]),
    ("hang in there", "idiom", "B1", "", "To remain persistent and not give up in a tough situation", "cố gắng kiên trì lên nhé", "Learning pronunciation takes patience—hang in there!", ["persevere"]),
    ("in hot water", "idiom", "B2", "", "In serious trouble", "gặp rắc rối lớn", "The contractor landed in hot water after missing three safety deadlines.", ["in trouble"]),
    ("jump on the bandwagon", "idiom", "C1", "", "To join a popular trend or activity", "chạy theo phong trào / xu hướng", "Hundreds of brands jumped on the AI bandwagon overnight.", ["follow the trend"]),
    ("let the cat out of the bag", "idiom", "B2", "", "To accidentally reveal a secret", "làm lộ bí mật", "The teaser email accidentally let the cat out of the bag.", ["expose"]),
    ("make ends meet", "idiom", "B2", "", "To earn just enough money to pay for basic living expenses", "xoay xở đủ sống", "Rising housing costs make it harder for young families to make ends meet.", ["survive"]),
    ("off the top of my head", "idiom", "B2", "", "From memory without checking or careful thought", "nghĩ ngay tức thì / theo trí nhớ", "Off the top of my head, I'd say around forty percent commute by bus.", ["impromptu"]),
    ("on the tip of my tongue", "idiom", "B2", "", "Almost remembered but not quite able to say", "nhớ mang máng ngay đầu lưỡi", "The actor's name is right on the tip of my tongue!", ["nearly recalled"]),
    ("play it by ear", "idiom", "B2", "", "To decide how to deal with a situation as it develops", "tùy cơ ứng biến", "We have a rough outline for Friday, so let's play the rest by ear.", ["improvise"]),
    ("rain on someone's parade", "idiom", "C1", "", "To spoil someone's happy moment or plans", "làm cụt hứng ai đó", "I hate to rain on your parade, but the deadline moved up two days.", ["spoil"]),
    ("read between the lines", "idiom", "C1", "", "To understand the hidden or implied meaning", "đọc hiểu ẩn ý", "In IELTS Part 7 inference, you often have to read between the lines.", ["infer"]),
    ("rule of thumb", "idiom", "B2", "", "A practical principle based on experience rather than exact science", "nguyên tắc kinh nghiệm", "As a rule of thumb, spend no more than 20 minutes on Writing Task 1.", ["guideline"]),
    ("silver lining", "idiom", "B2", "", "A hopeful or positive aspect inside a bad situation", "tia hy vọng trong khó khăn", "The silver lining of working remotely was saving two hours of commuting.", ["bright side"]),
    ("speak of the devil", "idiom", "B2", "", "Said when the person you were just talking about appears", "nhắc Tào Tháo là Tào Tháo đến", "Speak of the devil—here comes Minh with the coffee!", ["coincidence"]),
    ("steal the show", "idiom", "B2", "", "To attract the most attention and praise at an event", "chiếm trọn spotlight", "The student robotics team completely stole the show at the science fair.", ["stand out"]),
    ("take with a pinch of salt", "idiom", "C1", "", "To treat an exaggerated claim carefully", "tiếp nhận có nghi vấn", "Social media fitness claims should be taken with a pinch of salt.", ["question"]),
    ("test the waters", "idiom", "B2", "", "To try something on a small scale before committing fully", "thăm dò thị trường / thử nghiệm", "We launched a beta in one city first to test the waters.", ["trial", "probe"]),
    ("the last straw", "idiom", "B2", "", "The final minor annoyance that makes a situation unbearable", "giọt nước tràn ly", "Another unannounced fee increase was the last straw for loyal users.", ["breaking point"]),
    ("through thick and thin", "idiom", "B2", "", "Under all circumstances, no matter how difficult", "vượt qua mọi thăng trầm", "True friends support each other through thick and thin.", ["loyally"]),
    ("time flies", "idiom", "A2", "", "Time passes very quickly", "thời gian trôi nhanh", "Time flies when you're absorbed in an engaging podcast.", ["passes quickly"]),
    ("touch base", "idiom", "B2", "", "To briefly make or renew contact with someone", "liên hệ trao đổi nhanh", "Let's touch base on Thursday morning before the client pitch.", ["check in"]),
    ("turn over a new leaf", "idiom", "B2", "", "To start behaving in a better or more disciplined way", "bắt đầu trang mới tích cực", "He turned over a new leaf and practiced English for 30 minutes daily.", ["reform"]),
    ("walk on eggshells", "idiom", "C1", "", "To be extremely careful about what you say or do around someone", "đi nhẹ nói khẽ / cẩn trọng tột độ", "Before the merger terms settled, staff felt like walking on eggshells.", ["be cautious"]),
    ("weather the storm", "idiom", "C1", "", "To survive a difficult period safely", "vượt qua giai đoạn sóng gió", "Strong cash reserves helped small firms weather the economic storm.", ["endure"]),
    ("word of mouth", "idiom", "B2", "", "Spoken communication from person to person rather than ads", "truyền miệng", "Most of our new students join through word of mouth.", ["recommendation"]),
    ("worth its weight in gold", "idiom", "C1", "", "Extremely valuable or helpful", "đáng giá ngàn vàng", "A detailed error log is worth its weight in gold before exam day.", ["invaluable"]),
    ("a stone's throw away", "idiom", "B2", "", "A very short distance away", "rất gần / chỉ cách vài bước", "The subway station is just a stone's throw away from campus.", ["nearby"]),
    ("actions speak louder than words", "idiom", "B2", "", "What you do matters more than what you promise", "hành động nói lên tất cả", "Consistent daily habits prove that actions speak louder than words.", ["deeds matter"]),
    ("add fuel to the fire", "idiom", "B2", "", "To make an already bad situation worse", "đổ thêm dầu vào lửa", "Sending angry replies only adds fuel to the fire.", ["worsen"]),
    ("all ears", "idiom", "B1", "", "Listening attentively and eagerly", "chăm chú lắng nghe", "Go ahead and share your proposal—I'm all ears.", ["attentive"]),
    ("around the clock", "idiom", "B2", "", "Day and night without stopping", "suốt ngày đêm 24/7", "Network engineers worked around the clock to restore fiber links.", ["24/7", "nonstop"]),
    ("at the eleventh hour", "idiom", "C1", "", "At the very last possible moment", "vào phút chót", "The supplier delivered the missing parts at the eleventh hour.", ["last minute"]),
    ("back on one's feet", "idiom", "B2", "", "Healthy or financially stable again after a setback", "hồi phục / đứng vững trở lại", "Community grants helped local shops get back on their feet.", ["recover"]),
    ("bear in mind", "idiom", "B2", "", "To remember or consider something important", "ghi nhớ / lưu ý rằng", "Bear in mind that IELTS Task 1 does not require personal opinions.", ["remember", "note"]),
    ("behind the scenes", "idiom", "B2", "", "Out of public view; in secret or backstage", "ở hậu trường / đằng sau", "Smooth live streams depend on huge effort behind the scenes.", ["backstage"]),
    ("better late than never", "idiom", "B1", "", "It is better to do something late than not at all", "muộn còn hơn không", "He started learning coding at thirty—better late than never!", ["worth doing"]),
    ("bide one's time", "idiom", "C1", "", "To wait patiently for a good opportunity", "chờ thời cơ chín muồi", "She bided her time until the senior research post opened.", ["wait patiently"]),
    ("burn bridges", "idiom", "C1", "", "To destroy a relationship so you cannot return later", "cắt đứt đường lui / phá hủy quan hệ", "Leave every job professionally so you never burn bridges.", ["alienate"]),
    ("by and large", "idiom", "C1", "", "On the whole; generally speaking", "nhìn chung / đại thể", "By and large, urban commuters prefer reliable rail over driving.", ["generally"]),
    ("call the shots", "idiom", "B2", "", "To make the important decisions in a group", "nắm quyền quyết định", "As product owner, she calls the shots on feature priorities.", ["lead", "decide"]),
    ("catch someone's eye", "idiom", "B2", "", "To attract someone's visual attention", "thu hút ánh nhìn", "A minimalist poster caught my eye outside the library.", ["attract"]),
    ("change of pace", "idiom", "B2", "", "Something different from a normal routine", "sự đổi gió / thay đổi nhịp độ", "Listening to movie clips offers a fun change of pace from textbooks.", ["variety"]),
    ("clear the air", "idiom", "B2", "", "To resolve misunderstandings or tension openly", "giải tỏa hiểu lầm", "An honest one-on-one chat helped clear the air between teammates.", ["reconcile"]),
    ("come rain or shine", "idiom", "B2", "", "No matter what happens or what the weather is", "dù mưa hay nắng / bất kể thế nào", "Our running club meets every Saturday morning, come rain or shine.", ["no matter what"]),
    ("cross that bridge when we come to it", "idiom", "C1", "", "Wait to deal with a problem until it actually happens", "tới đâu tính tới đó", "Scaling to ten million users is a good problem—we'll cross that bridge when we come to it.", ["wait and see"]),
    ("down to earth", "idiom", "B2", "", "Practical, humble, and realistic", "thực tế / gần gũi giản dị", "Despite winning major awards, the professor remains remarkably down to earth.", ["practical", "humble"]),
    ("draw the line", "idiom", "B2", "", "To set a firm limit on what one will accept", "vạch ra giới hạn", "I enjoy helping colleagues, yet I draw the line at weekend cold calls.", ["set a limit"]),
    ("easier said than done", "idiom", "B2", "", "Easy to talk about but difficult to actually achieve", "nói dễ hơn làm", "Eliminating filler words while speaking fast is easier said than done.", ["challenging"]),
    ("every cloud has a silver lining", "idiom", "B2", "", "Every difficult situation has a positive side", "sau cơn mưa trời lại sáng", "Don't be discouraged by the mock score—every cloud has a silver lining.", ["hopeful"]),
    ("face the music", "idiom", "C1", "", "To accept unpleasant consequences for one's actions", "đối mặt hậu quả", "Rather than hiding the error, he stepped up to face the music.", ["take responsibility"]),
    ("far cry from", "idiom", "C1", "", "Very different from something", "khác xa so với", "Today's sleek electric trains are a far cry from noisy steam engines.", ["unlike"]),
    ("feel at home", "idiom", "B1", "", "To feel comfortable and relaxed", "cảm thấy thoải mái như ở nhà", "Warm lighting and clean layout make learners feel right at home.", ["comfortable"]),
    ("food for thought", "idiom", "B2", "", "Something worth thinking seriously about", "điều đáng suy ngẫm", "Her lecture on digital attention gave everyone serious food for thought.", ["insight"]),
    ("from scratch", "idiom", "B2", "", "From the very beginning without using pre-made parts", "từ con số 0 / từ đầu", "We built the entire SQLite FTS5 search engine from scratch.", ["from zero"]),
    ("get cold feet", "idiom", "B2", "", "To suddenly become too nervous to do something planned", "chùn bước vì lo lắng", "He almost got cold feet right before stepping onto the TEDx stage.", ["hesitate"]),
    ("get the ball rolling", "idiom", "B2", "", "To start an activity or process", "khởi động / bắt đầu guồng quay", "Let's review the agenda first to get the ball rolling.", ["initiate"]),
    ("give it a shot", "idiom", "B1", "", "To try doing something", "thử sức một phen", "Even if the C1 passage looks tough, give it a shot!", ["try"]),
    ("go hand in hand", "idiom", "B2", "", "To be closely connected and happen together", "song hành cùng nhau", "High vocabulary retention and spaced repetition go hand in hand.", ["correlate"]),
    ("have a change of heart", "idiom", "B2", "", "To change one's opinion or decision", "đổi ý", "After seeing the live demo, the client had a change of heart.", ["reconsider"]),
    ("hit the ground running", "idiom", "C1", "", "To start a new project or job immediately and energetically", "bắt tay vào làm hiệu quả ngay", "Strong fundamentals help graduates hit the ground running.", ["start fast"]),
    ("in a nutshell", "idiom", "B2", "", "Summarized in very few words", "tóm lại ngắn gọn", "In a nutshell, FSRS schedules reviews right before you forget.", ["briefly"]),
    ("in full swing", "idiom", "C1", "", "Operating at maximum activity or intensity", "đang diễn ra sôi nổi hết công suất", "By 9 a.m., conference workshops were already in full swing.", ["active"]),
    ("keep one's fingers crossed", "idiom", "B2", "", "To hope strongly that something succeeds", "chúc may mắn / cầu mong suôn sẻ", "I'm keeping my fingers crossed for your IELTS results tomorrow!", ["hope"]),
    ("kill two birds with one stone", "idiom", "B2", "", "To achieve two goals with a single action", "một mũi tên trúng hai đích", "Shadowing podcasts improves both listening speed and pronunciation—killing two birds with one stone.", ["multitask"]),
    ("learn the ropes", "idiom", "B2", "", "To learn the basic procedures of a new job or activity", "làm quen quy trình cơ bản", "New interns spend their first week learning the ropes.", ["get oriented"]),
    ("make up one's mind", "idiom", "B1", "", "To make a firm decision", "quyết định dứt khoát", "Take your time before you make up your mind about the major.", ["decide"]),
    ("no pain no gain", "idiom", "B1", "", "Hard work is necessary to achieve real results", "có công mài sắt có ngày nên kim", "Daily speaking drills feel tiring, yet no pain, no gain.", ["effort pays"]),
    ("on the fence", "idiom", "B2", "", "Undecided between two choices", "lưỡng lự chưa quyết", "Many voters are still on the fence regarding the transit tax.", ["undecided"]),
    ("out of the blue", "idiom", "B2", "", "Completely unexpectedly", "bất ngờ từ trên trời rơi xuống", "An old mentor messaged me out of the blue with a job referral.", ["unexpectedly"]),
    ("pay off", "idiom", "B2", "", "To yield good results after effort or investment", "được đền đáp xứng đáng", "Consistent 20-minute daily reviews always pay off on exam day.", ["succeed"]),
    ("put one's foot down", "idiom", "C1", "", "To use authority to stop something happening", "kiên quyết phản đối / đặt giới hạn", "Parents finally put their foot down regarding late-night screen time.", ["insist"]),
    ("ring a bell", "idiom", "B2", "", "To sound vaguely familiar", "nghe quen quen", "That technical term rings a bell, though I can't define it yet.", ["sound familiar"]),
    ("second to none", "idiom", "C1", "", "Better than all others; the very best", "không thua kém bất kỳ ai / số một", "Their customer support speed is second to none.", ["unmatched"]),
    ("stand out from the crowd", "idiom", "B2", "", "To be noticeably better or more distinctive than others", "nổi bật giữa đám đông", "Natural collocations help your essay stand out from the crowd.", ["excel"]),
    ("take something for granted", "idiom", "B2", "", "To fail to appreciate something because you are used to it", "coi điều gì là hiển nhiên", "We often take clean running water for granted until outages hit.", ["undervalue"]),
    ("the tip of the iceberg", "idiom", "B2", "", "A small visible part of a much larger hidden issue", "phần nổi của tảng băng chìm", "Reported phishing emails are merely the tip of the iceberg.", ["small fraction"]),
    ("up to date", "idiom", "B1", "", "Modern and containing the latest information", "cập nhật mới nhất", "Keep your resume up to date before graduation season.", ["current"]),
]


def _xray_sentence(text: str) -> str:
    return re.sub(r"([bcdfghjklmnpqrstvwxyz])\s+([aeiou])", r"\1‿\2", text, flags=re.IGNORECASE)


def _estimate_cefr(text: str) -> str:
    words = re.findall(r"[A-Za-z]+", text or "")
    if not words:
        return "A2"
    avg_len = sum(len(w) for w in words) / len(words)
    long_words = sum(1 for w in words if len(w) >= 8)
    wc = len(words)
    score = avg_len * 1.1 + (long_words / wc) * 8.0 + min(3.0, wc / 10.0)
    if score < 5.6:
        return "A1"
    if score < 6.8:
        return "A2"
    if score < 8.0:
        return "B1"
    if score < 9.3:
        return "B2"
    if score < 10.8:
        return "C1"
    return "C2"


def seed_vocabulary(conn: sqlite3.Connection) -> None:
    existing_cnt = conn.execute("SELECT COUNT(*) FROM vocabulary").fetchone()[0]
    if existing_cnt < 250000 and SOURCE_AETHER_DB.exists():
        print(f"[Vocab] Attaching {SOURCE_AETHER_DB} to bulk-import 261k+ words...")
        conn.execute(f"ATTACH DATABASE '{SOURCE_AETHER_DB.as_posix()}' AS src;")
        conn.execute(
            """
            INSERT OR IGNORE INTO vocabulary
            (word, pos, cefr, source, tags, ipa_uk, ipa_us, audio_url, definition_en, meaning_vi, example_en, synonyms_json, enriched)
            SELECT
                word,
                pos,
                UPPER(cefr),
                source,
                TRIM(
                    '#' || LOWER(cefr)
                    || CASE WHEN source LIKE '%ielts%' OR source IN ('octanove_c1c2', 'upgrade_band8') OR topic_pack != '' THEN ' #ielts' ELSE '' END
                    || CASE WHEN source LIKE '%oxford%' THEN ' #oxford' ELSE '' END
                    || CASE WHEN source = 'phrasal_verbs' THEN ' #phrasal' ELSE '' END
                    || CASE WHEN is_spelling_trap = 1 THEN ' #spelling-trap' ELSE '' END
                ),
                ipa_uk,
                ipa_us,
                audio_url,
                definition_en,
                meaning_vi,
                example_en,
                synonyms_json,
                enriched
            FROM src.vocabulary;
            """
        )
        conn.commit()
        conn.execute("DETACH DATABASE src;")

    # Upsert 160+ TOEIC business vocabulary
    for w, pos, cefr, ipa, def_en, m_vi, ex_en, syns in TOEIC_BUSINESS_VOCAB:
        tags = f"#{cefr.lower()} #toeic #business"
        conn.execute(
            """
            INSERT INTO vocabulary
            (word, pos, cefr, source, tags, ipa_uk, ipa_us, audio_url, definition_en, meaning_vi, example_en, synonyms_json, enriched)
            VALUES (?, ?, ?, 'toeic_core', ?, ?, ?, '', ?, ?, ?, ?, 1)
            ON CONFLICT(word, pos) DO UPDATE SET
                tags = CASE WHEN vocabulary.tags LIKE '%#toeic%' THEN vocabulary.tags ELSE TRIM(vocabulary.tags || ' #toeic') END,
                ipa_us = CASE WHEN vocabulary.ipa_us = '' THEN excluded.ipa_us ELSE vocabulary.ipa_us END,
                ipa_uk = CASE WHEN vocabulary.ipa_uk = '' THEN excluded.ipa_uk ELSE vocabulary.ipa_uk END,
                definition_en = CASE WHEN vocabulary.definition_en = '' OR vocabulary.definition_en LIKE 'CEFR %' THEN excluded.definition_en ELSE vocabulary.definition_en END,
                meaning_vi = CASE WHEN vocabulary.meaning_vi = '' THEN excluded.meaning_vi ELSE vocabulary.meaning_vi END,
                example_en = CASE WHEN vocabulary.example_en = '' THEN excluded.example_en ELSE vocabulary.example_en END,
                synonyms_json = CASE WHEN vocabulary.synonyms_json = '[]' THEN excluded.synonyms_json ELSE vocabulary.synonyms_json END,
                enriched = 1
            """,
            (w, pos, cefr, tags, ipa, ipa, def_en, m_vi, ex_en, json.dumps(syns, ensure_ascii=False)),
        )

    # Upsert 110+ Idioms
    for w, pos, cefr, ipa, def_en, m_vi, ex_en, syns in IDIOMS_VOCAB:
        tags = f"#{cefr.lower()} #idioms #ielts"
        conn.execute(
            """
            INSERT INTO vocabulary
            (word, pos, cefr, source, tags, ipa_uk, ipa_us, audio_url, definition_en, meaning_vi, example_en, synonyms_json, enriched)
            VALUES (?, ?, ?, 'idioms_core', ?, ?, ?, '', ?, ?, ?, ?, 1)
            ON CONFLICT(word, pos) DO UPDATE SET
                tags = CASE WHEN vocabulary.tags LIKE '%#idioms%' THEN vocabulary.tags ELSE TRIM(vocabulary.tags || ' #idioms') END,
                definition_en = excluded.definition_en,
                meaning_vi = excluded.meaning_vi,
                example_en = excluded.example_en,
                synonyms_json = excluded.synonyms_json,
                enriched = 1
            """,
            (w, pos, cefr, tags, ipa, ipa, def_en, m_vi, ex_en, json.dumps(syns, ensure_ascii=False)),
        )

    print("[Vocab] Rebuilding FTS5 index...")
    conn.execute("INSERT INTO vocab_fts(vocab_fts) VALUES('rebuild');")
    conn.commit()


def seed_default_deck_and_cards(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        INSERT INTO user_decks(name, description)
        VALUES ('Bộ thẻ của tôi', 'Bộ thẻ SRS mặc định tổng hợp từ vựng IELTS, TOEIC & Thành ngữ cốt lõi.')
        ON CONFLICT(name) DO NOTHING
        """
    )
    deck_id = conn.execute("SELECT id FROM user_decks WHERE name = 'Bộ thẻ của tôi'").fetchone()[0]

    existing_cards = conn.execute("SELECT COUNT(*) FROM user_cards").fetchone()[0]
    if existing_cards < 20:
        rows = conn.execute(
            """
            SELECT id FROM vocabulary
            WHERE meaning_vi != '' AND (tags LIKE '%#ielts%' OR tags LIKE '%#toeic%')
            ORDER BY CASE WHEN tags LIKE '%#toeic%' THEN 0 ELSE 1 END, id ASC
            LIMIT 20
            """
        ).fetchall()
        today_str = date.today().isoformat()
        for r in rows:
            conn.execute(
                """
                INSERT OR IGNORE INTO user_cards(deck_id, vocab_id, ease_factor, interval, repetitions, next_review_date, status)
                VALUES (?, ?, 2.5, 0, 0, ?, 'learning')
                """,
                (deck_id, r[0], today_str),
            )
    conn.commit()


def seed_roadmap_and_profile(conn: sqlite3.Connection) -> None:
    today_str = date.today().isoformat()
    conn.execute(
        """
        INSERT OR IGNORE INTO user_profile(id, streak_days, xp, level, last_study_date, total_minutes)
        VALUES (1, 1, 0, 1, ?, 0)
        """,
        (today_str,),
    )

    phases = [
        ("Giai đoạn 1: Khởi động & Xây nền tảng (Ngày 1–10)", [
            ("listening", "Giải phẫu 44 âm IPA & Trọng âm từ", "Nghe 2 video Daily Conversation + làm bài Ngữ pháp A1: Thì hiện tại & Mạo từ."),
            ("vocab", "Kích hoạt 20 thẻ SRS đầu tiên", "Ôn 20 thẻ IELTS/TOEIC cốt lõi bằng SM-2 và chơi 1 vòng Đấu trường từ vựng."),
            ("grammar", "Làm chủ Hệ thống Thì & Hòa hợp Chủ-Vị", "Hoàn thành các module A2: Past Simple, Present Perfect và kiểm tra bẫy S-V."),
            ("youtube", "YouTube Dictation: Nghe chép chính tả câu ngắn", "Hoàn thành 15 câu Dictation ở tốc độ 0.85x và bật X-Ray nối âm."),
            ("speaking", "AI Shadowing: Nhịp điệu & Ngữ điệu tự nhiên", "Luyện Shadowing 10 câu trên YouTube Studio và giữ màu xanh Emerald > 75%."),
            ("reading", "Kỹ năng Skimming & Scanning định vị từ khóa", "Đọc bài IELTS Passage 1 và luyện bấm 'Click bất kỳ từ nào' để lưu vào SRS."),
            ("toeic", "TOEIC Part 5: Bẫy Từ loại & Giới từ công sở", "Hoàn thành bài TOEIC Part 5 với mục tiêu đạt 10/12 câu chính xác."),
            ("grammar", "Mệnh đề quan hệ & Câu điều kiện B1", "Học xong bộ B1 Relative Clauses + First/Second Conditional."),
            ("vocab", "Mở rộng 50 từ vựng #toeic & #idioms", "Tìm kiếm qua Ctrl+K và lưu thêm 15 từ vựng thương mại vào Bộ thẻ của tôi."),
            ("listening", "Tổng kết Giai đoạn 1: Kiểm tra Nghe bẫy số & tự sửa", "Làm 1 bài IELTS Listening Section 1 và rà soát bảng Điểm yếu tổng hợp."),
        ]),
        ("Giai đoạn 2: Bứt tốc Listening & Reading (Ngày 11–20)", [
            ("listening", "Connected Speech X-Ray: Nối âm & Nuốt âm /t,d/", "Luyện Dictation video TEDx Tech & Telecom và ghi nhớ quy tắc nối âm."),
            ("reading", "Phá bẫy True / False / Not Given (T/F/NG)", "Thực hành bài IELTS Reading 2 với bút highlight vàng/xanh/hồng."),
            ("toeic", "TOEIC Part 1 & 2: Bẫy đồng âm & Câu hỏi gián tiếp", "Hoàn thành đề TOEIC Part 1–2 và luyện nghe phản xạ không nhìn transcript."),
            ("grammar", "Thể Bị động & Câu gián tiếp nâng cao (B1–B2)", "Hoàn thành 4 module B2 và đạt 100% bài kiểm tra nhanh."),
            ("youtube", "Academic Lecture Listening: Nghe bài giảng đại học", "Chinh phục 1 video IELTS/TOEFL Academic Lectures ở tốc độ chuẩn 1.0x."),
            ("reading", "Paraphrase Matrix & Reading Inference", "Làm bài IELTS Reading 3 và đối chiếu bảng Paraphrase đồng nghĩa."),
            ("toeic", "TOEIC Part 3 & 4: Nghe hội thoại & Thông báo công ty", "Đọc trước câu hỏi trong 8 giây trước khi bấm Play Audio."),
            ("vocab", "Vocab Arena: Đua Combo x4 với bộ từ #ielts", "Đạt chuỗi combo x4 trong Đấu trường từ vựng và ôn hết thẻ đến hạn."),
            ("grammar", "Mệnh đề phân từ & Cấu trúc nhượng bộ (B2)", "Làm chủ V-ing/V-ed clauses để áp dụng cho Reading Part 7 & Writing."),
            ("listening", "Tổng kết Giai đoạn 2: Khoan sâu Điểm yếu tổng hợp", "Bấm vào thẻ điểm yếu lớn nhất ở trang Phân tích để làm bài Drill."),
        ]),
        ("Giai đoạn 3: Chinh phục Writing & Speaking (Ngày 21–30)", [
            ("writing", "IELTS Task 1: Phân tích biểu đồ Line & Bar", "Viết bài Task 1 đầu tiên với biểu đồ SVG và nhận chấm Red-Pen từ AI."),
            ("speaking", "IELTS Part 1: Trả lời tự nhiên + Buy-Time Fillers", "Ghi âm Speaking Part 1, giữ tốc độ 125–155 WPM và giảm từ đệm 'um/uh'."),
            ("grammar", "Cấu trúc C1: Đảo ngữ & Câu chẻ nhấn mạnh", "Hoàn thành 4 module C1 để nâng điểm Grammatical Range lên Band 7.5+."),
            ("writing", "IELTS Task 2: Opinion Essay không văn mẫu AI", "Luyện viết đoạn thân bài với AI Examiner và loại bỏ các cụm sáo rỗng."),
            ("speaking", "IELTS Part 2: Chiến thuật Chameleon 4 góc từ khóa", "Luyện chuẩn bị trong 60 giây và nói liên tục 2 phút không vấp."),
            ("youtube", "Movie Clips Shadowing: Ngữ điệu cảm xúc bản xứ", "Shadowing 1 clip Movie/Storytelling và so sánh độ khớp phát âm."),
            ("writing", "IELTS Task 1: Pie Chart & Tỷ trọng so sánh", "Viết bài so sánh số liệu và nâng cấp câu qua bảng Upgrade Band 8.0."),
            ("speaking", "IELTS Part 3: Lập luận trừu tượng & Phản biện", "Ghi âm Part 3 và nâng cấp từ vựng bằng AI Speaking Coach."),
            ("grammar", "Cấu trúc C2: Đảo ngữ điều kiện & Ngôn ngữ học thuật", "Chinh phục loạt bài C2 để viết và nói sắc sảo như chuyên gia."),
            ("writing", "Tổng kết Giai đoạn 3: Viết bài Task 2 Full Timed 40 phút", "Đạt tối thiểu 260 từ và Band ước lượng >= 7.0."),
        ]),
        ("Giai đoạn 4: Thực chiến Đề thi & Về đích (Ngày 31–40)", [
            ("toeic", "TOEIC Part 6: Điền đoạn văn & Liên kết mạch văn", "Làm bài TOEIC Part 6 tập trung vào Cohesion và thì động từ."),
            ("toeic", "TOEIC Part 7 Single Passage: Đọc nhanh Email & Thông báo", "Hoàn thành bài đọc đơn dưới áp lực đồng hồ đếm ngược."),
            ("toeic", "TOEIC Part 7 Double Passage: Đối chiếu chéo 2 văn bản", "Luyện tìm thông tin đối chiếu giữa email phản hồi và hóa đơn."),
            ("reading", "IELTS Reading Full Sprint: Tối ưu thời gian 20 phút/bài", "Làm lại một bài Reading khó và kiểm tra 100% bằng chứng trích đoạn."),
            ("listening", "IELTS Listening Academic Lecture: Bẫy Distractors", "Hoàn thành Listening Set 3 tập trung vào từ nối chuyển hướng."),
            ("vocab", "Tổng ôn toàn bộ thẻ đến hạn & Củng cố #c1 #c2", "Đưa số lượng thẻ đến hạn về 0 và đạt 50+ thẻ Mastered."),
            ("speaking", "Mock Speaking Full 3 Parts liên hoàn", "Luyện nói liền mạch Part 1–2–3 và kiểm tra tiến độ trên biểu đồ."),
            ("writing", "Mock Writing Task 1 + Task 2 tốc độ cao", "Rà soát lại toàn bộ lỗi Red-Pen thường gặp trong bài viết."),
            ("analytics", "Quét sạch Weak Topics ở trang Phân tích", "Thực hiện Drill cho mọi thẻ điểm yếu còn tồn đọng."),
            ("general", "Ngày 40: Thi thử Tổng hợp & Đánh dấu Tốt nghiệp!", "Hoàn tất lộ trình 40 ngày OmniEnglish AI — Sẵn sàng chinh phục mục tiêu!"),
        ]),
    ]

    day_num = 1
    for phase_name, items in phases:
        for skill, title_vi, desc_vi in items:
            conn.execute(
                """
                INSERT INTO roadmap_days(day_number, phase_vi, title_vi, focus_skill, description_vi)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(day_number) DO UPDATE SET
                    phase_vi = excluded.phase_vi,
                    title_vi = excluded.title_vi,
                    focus_skill = excluded.focus_skill,
                    description_vi = excluded.description_vi
                """,
                (day_num, phase_name, title_vi, skill, desc_vi),
            )
            day_num += 1
    conn.commit()


def _vtt_time_to_sec(ts: str) -> float:
    parts = ts.strip().split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return 0.0


def _parse_vtt_items(vtt_text: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    blocks = re.split(r"\r?\n\r?\n+", vtt_text.strip())
    last_lines: list[str] = []
    for blk in blocks:
        lines = [l.strip() for l in blk.splitlines() if l.strip()]
        ts_idx = next((i for i, l in enumerate(lines) if "-->" in l), -1)
        if ts_idx < 0:
            continue
        m = re.search(r"(\d{1,2}:[\d:\.]+)\s*-->\s*(\d{1,2}:[\d:\.]+)", lines[ts_idx])
        if not m:
            continue
        start = _vtt_time_to_sec(m.group(1))
        end = _vtt_time_to_sec(m.group(2))
        dur = end - start
        if dur <= 0.08:
            continue
        raw_lines: list[str] = []
        for l in lines[ts_idx + 1:]:
            clean = re.sub(r"<[^>]+>", "", l)
            clean = html.unescape(clean)
            clean = re.sub(r"\[[^\]]*\]", "", clean)
            clean = re.sub(r"\s+", " ", clean).strip()
            if clean:
                raw_lines.append(clean)
        if not raw_lines:
            continue
        if last_lines and raw_lines[0] == last_lines[-1] and len(raw_lines) > 1:
            new_part = " ".join(raw_lines[1:]).strip()
        elif last_lines and raw_lines == last_lines:
            continue
        else:
            new_part = " ".join(raw_lines).strip()
        last_lines = raw_lines
        if new_part:
            items.append({"start": start, "duration": dur, "text": new_part})
    return items


def _fetch_via_invidious(vid: str) -> list[dict[str, Any]]:
    bases = ["https://yt.chocolatemoo53.com", "https://inv.nadeko.net"]
    for base in bases:
        try:
            r = httpx.get(f"{base}/api/v1/captions/{vid}", timeout=8.0)
            if r.status_code != 200 or "captions" not in r.text:
                continue
            caps = r.json().get("captions", [])
            en = (
                next((c for c in caps if c.get("languageCode") == "en" and "auto" not in (c.get("label") or "").lower()), None)
                or next((c for c in caps if (c.get("languageCode") or "").startswith("en")), None)
            )
            if not en:
                continue
            vtt_r = httpx.get(base + en["url"], timeout=10.0)
            if vtt_r.status_code == 200 and "WEBVTT" in vtt_r.text[:40]:
                items = _parse_vtt_items(vtt_r.text)
                if len(items) >= 10:
                    return items
        except Exception:
            continue
    return []


def _fetch_one_youtube(vid: str, category: str) -> dict[str, Any] | None:
    api = YouTubeTranscriptApi()
    raw_items: list[Any] = []
    try:
        tr = api.fetch(vid, languages=["en", "en-US", "en-GB", "en-AU"])
        raw_items = list(tr)
    except Exception:
        try:
            tlist = api.list(vid)
            chosen = tlist.find_transcript(["en", "en-US", "en-GB", "en-AU"])
            raw_items = list(chosen.fetch())
        except Exception:
            raw_items = _fetch_via_invidious(vid)

    if len(raw_items) < 10:
        return None

    cleaned: list[dict[str, Any]] = []
    buf_text: list[str] = []
    buf_start: float | None = None
    buf_end: float = 0.0

    for item in raw_items:
        raw_txt = item.get("text", "") if isinstance(item, dict) else getattr(item, "text", "")
        txt = html.unescape(str(raw_txt)).replace("\n", " ")
        txt = re.sub(r"\[[^\]]*\]", "", txt)
        txt = re.sub(r"\s+", " ", txt).strip()
        if not txt:
            continue
        start = float(item.get("start", 0.0) if isinstance(item, dict) else getattr(item, "start", 0.0))
        dur = float(item.get("duration", 2.5) if isinstance(item, dict) else getattr(item, "duration", 2.5))

        if buf_start is None:
            buf_start = start
        buf_text.append(txt)
        buf_end = max(buf_end, start + max(0.8, dur))

        joined = " ".join(buf_text).strip()
        span = buf_end - buf_start
        if (joined.endswith((".", "!", "?")) and len(joined) >= 24) or span >= 7.5 or len(joined) >= 115:
            cleaned.append(
                {
                    "idx": len(cleaned),
                    "start": round(buf_start, 2),
                    "duration": round(max(1.5, min(14.0, span)), 2),
                    "text": joined,
                    "cefr": _estimate_cefr(joined),
                    "xray": _xray_sentence(joined),
                }
            )
            buf_text = []
            buf_start = None
            buf_end = 0.0

    if buf_text and buf_start is not None:
        joined = " ".join(buf_text).strip()
        cleaned.append(
            {
                "idx": len(cleaned),
                "start": round(buf_start, 2),
                "duration": round(max(1.5, min(14.0, buf_end - buf_start)), 2),
                "text": joined,
                "cefr": _estimate_cefr(joined),
                "xray": _xray_sentence(joined),
            }
        )

    if len(cleaned) < 8:
        return None

    title = f"English Video Lesson ({vid})"
    channel = "YouTube"
    thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    try:
        r = httpx.get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json", timeout=5.0)
        if r.status_code == 200:
            meta = r.json()
            title = meta.get("title") or title
            channel = meta.get("author_name") or channel
            thumb = meta.get("thumbnail_url") or thumb
    except Exception:
        pass

    last_s = cleaned[-1]
    total_dur = int(round(last_s["start"] + last_s["duration"]))
    overall_cefr = _estimate_cefr(" ".join(s["text"] for s in cleaned[:20]))
    return {
        "video_id": vid,
        "title": title,
        "channel_name": channel,
        "thumbnail_url": thumb,
        "category": category,
        "cefr": overall_cefr,
        "duration_sec": total_dur,
        "sentences": cleaned,
    }


def seed_youtube_lessons(conn: sqlite3.Connection) -> None:
    existing = {r[0] for r in conn.execute("SELECT video_id FROM youtube_lessons").fetchall()}
    to_fetch = [(vid, cat) for vid, cat in YOUTUBE_SEED_VIDEOS if vid not in existing]
    if not to_fetch:
        print(f"[YouTube] Already seeded {len(existing)} lessons.")
        return

    print(f"[YouTube] Fetching real transcripts + oEmbed for {len(to_fetch)} videos...")
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = {pool.submit(_fetch_one_youtube, vid, cat): vid for vid, cat in to_fetch}
        for fut in as_completed(futs):
            res = fut.result()
            if res is not None:
                results.append(res)

    for item in results:
        conn.execute(
            """
            INSERT INTO youtube_lessons
            (video_id, title, channel_name, thumbnail_url, category, cefr, duration_sec, sentences_json, sentence_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(video_id) DO UPDATE SET
                title = excluded.title,
                channel_name = excluded.channel_name,
                thumbnail_url = excluded.thumbnail_url,
                category = excluded.category,
                cefr = excluded.cefr,
                duration_sec = excluded.duration_sec,
                sentences_json = excluded.sentences_json,
                sentence_count = excluded.sentence_count
            """,
            (
                item["video_id"],
                item["title"],
                item["channel_name"],
                item["thumbnail_url"],
                item["category"],
                item["cefr"],
                item["duration_sec"],
                json.dumps(item["sentences"], ensure_ascii=False),
                len(item["sentences"]),
            ),
        )
    conn.commit()
    print(f"[YouTube] Saved {len(results)} new real YouTube lessons.")



def _q(prompt: str, options: list[str], ans_idx: int, exp_vi: str, tag: str = "Tenses") -> dict[str, Any]:
    return {
        "prompt": prompt,
        "options": options,
        "answer_index": ans_idx,
        "answer": options[ans_idx],
        "explanation_vi": exp_vi,
        "topic_tag": tag,
    }


def seed_grammar_modules(conn: sqlite3.Connection) -> None:
    # 54 modules: 9 per CEFR level (A1..C2)
    # Format: (slug, cefr, title_vi, title_en, summary_vi, formula, explanation_vi, traps_vi, examples, exercises)
    modules: list[tuple[str, str, str, str, str, str, str, str, list[dict[str, str]], list[dict[str, Any]]]] = [
        # --- A1 (9) ---
        ("a1-to-be", "A1", "Động từ To Be (am / is / are)", "Verb To Be (Present)", "Giới thiệu tên, nghề nghiệp, tính chất và vị trí ở hiện tại.",
         "I + am | He/She/It + is | You/We/They + are",
         "Hãy coi 'to be' như dấu '=' nối chủ ngữ với danh từ, tính từ hoặc địa điểm. Câu phủ định chỉ cần thêm 'not' ngay sau am/is/are, câu hỏi đảo am/is/are ra đầu câu.",
         "Lỗi hay gặp: quên 'is/are' trước tính từ (sai: 'She happy' -> đúng: 'She is happy').",
         [{"en": "I am an engineer based in Hanoi.", "vi": "Tôi là một kỹ sư làm việc tại Hà Nội."},
          {"en": "Are they ready for the morning briefing?", "vi": "Họ đã sẵn sàng cho buổi họp sáng chưa?"},
          {"en": "The new library is not open on Sundays.", "vi": "Thư viện mới không mở cửa vào Chủ nhật."}],
         [_q("My colleagues ___ very supportive during onboarding.", ["am", "is", "are", "be"], 2, "Chủ ngữ số nhiều 'colleagues' đi với 'are'."),
          _q("___ this seat taken?", ["Are", "Is", "Am", "Do"], 1, "'this seat' là danh từ số ít nên đảo 'Is' ra trước."),
          _q("I ___ tired after the commute today.", ["am", "is", "are", "do"], 0, "Chủ ngữ 'I' luôn đi với 'am'.")]),

        ("a1-present-simple", "A1", "Thì Hiện tại đơn (Động từ thường)", "Present Simple (Action Verbs)", "Diễn tả thói quen hàng ngày, lịch trình cố định và sự thật hiển nhiên.",
         "I/You/We/They + V | He/She/It + V-s/es | Do/Does + S + V?",
         "Thì Hiện tại đơn giống như nhịp đồng hồ lặp đi lặp lại mỗi ngày. Với ngôi thứ 3 số ít (He/She/It), động từ thêm -s/-es; khi đã mượn trợ động từ does/doesn't thì động từ chính trả về nguyên mẫu.",
         "Bẫy kinh điển: vừa dùng 'doesn't' vừa giữ '-s' ở động từ (sai: 'She doesn't works').",
         [{"en": "The train departs at 7:15 every morning.", "vi": "Chuyến tàu khởi hành lúc 7:15 mỗi sáng."},
          {"en": "She speaks three languages fluently.", "vi": "Cô ấy nói trôi chảy ba ngôn ngữ."},
          {"en": "We do not work on national holidays.", "vi": "Chúng tôi không làm việc vào ngày lễ quốc gia."}],
         [_q("Our manager ___ the weekly report every Friday.", ["review", "reviews", "reviewing", "is review"], 1, "'Our manager' là ngôi 3 số ít -> động từ thêm -s: 'reviews'."),
          _q("Does the shuttle bus ___ near the main gate?", ["stops", "stopping", "stop", "stopped"], 2, "Sau trợ động từ 'Does', động từ trở về nguyên mẫu 'stop'."),
          _q("Water ___ at 100 degrees Celsius.", ["boil", "boils", "boiling", "is boil"], 1, "Sự thật khoa học dùng Hiện tại đơn; 'Water' không đếm được -> 'boils'.")]),

        ("a1-articles", "A1", "Mạo từ A / An / The", "Articles: A, An, The", "Phân biệt danh từ nói chung (a/an) và danh từ đã xác định (the).",
         "a + phụ âm (âm) | an + nguyên âm (âm u,e,o,a,i) | the + đã xác định",
         "Dùng 'a/an' theo ÂM ĐỌC chứ không nhìn mặt chữ: 'an hour' (âm câm h), 'a university' (âm /j/). Dùng 'the' khi cả người nói lẫn người nghe đều biết rõ đang chỉ vật nào hoặc vật duy nhất.",
         "Nhầm lẫn: 'an university' (SAI vì đọc là /juː/) và quên mạo từ trước danh từ đếm được số ít.",
         [{"en": "She waited for an hour outside the terminal.", "vi": "Cô ấy đã đợi một tiếng đồng hồ bên ngoài nhà ga."},
          {"en": "He studies at a university in Melbourne.", "vi": "Anh ấy học tại một trường đại học ở Melbourne."},
          {"en": "Please close the door before you leave.", "vi": "Vui lòng đóng cánh cửa đó trước khi bạn rời đi."}],
         [_q("Minh bought ___ umbrella because it started raining.", ["a", "an", "the", "zero"], 1, "'umbrella' bắt đầu bằng âm nguyên âm /ʌ/ nên dùng 'an'."),
          _q("That was ___ honest mistake by the intern.", ["a", "an", "the", "one"], 1, "'honest' có âm 'h' câm, đọc là /ˈɒnɪst/ -> dùng 'an'."),
          _q("Could you pass me ___ salt on the counter?", ["a", "an", "the", "some of"], 2, "Cả hai người đều nhìn thấy lọ muối cụ thể trên quầy -> dùng 'the'.")]),

        ("a1-nouns-countable", "A1", "Danh từ đếm được & Không đếm được", "Countable & Uncountable Nouns", "Nắm chắc quy tắc số nhiều và các danh từ bẫy không đếm được.",
         "Countable: a book -> two books | Uncountable: information, advice, equipment (KHÔNG -s)",
         "Danh từ đếm được có thể đếm 1, 2, 3 và thêm -s/-es. Danh từ không đếm được như 'information, advice, luggage, furniture, equipment' luôn chia động từ số ít và KHÔNG bao giờ thêm 's'.",
         "Bẫy hay sai nhất trong IELTS/TOEIC: viết 'informations', 'advices', 'equipments'.",
         [{"en": "The consultant gave us useful advice.", "vi": "Chuyên gia tư vấn đã cho chúng tôi lời khuyên hữu ích."},
          {"en": "All laboratory equipment is checked monthly.", "vi": "Toàn bộ thiết bị phòng thí nghiệm được kiểm tra hàng tháng."},
          {"en": "Three boxes arrived at the reception desk.", "vi": "Ba chiếc hộp đã tới bàn lễ tân."}],
         [_q("The HR team provided helpful ___ for new arrivals.", ["informations", "information", "an information", "many information"], 1, "'information' là danh từ không đếm được, không thêm -s hoặc a/an."),
          _q("How many ___ are attending the seminar?", ["person", "peoples", "people", "a people"], 2, "'people' là dạng số nhiều bất quy tắc của 'person'."),
          _q("Our new office furniture ___ very ergonomic.", ["are", "were", "is", "be"], 2, "'furniture' không đếm được nên chia động từ số ít 'is'.")]),

        ("a1-pronouns", "A1", "Đại từ nhân xưng & Tính từ sở hữu", "Pronouns & Possessives", "Phân biệt vai trò chủ ngữ, tân ngữ và sở hữu (I / me / my / mine).",
         "Subject (I/he/they) + V + Object (me/him/them) | Possessive Adj (my/their) + Noun",
         "Trước động từ dùng đại từ chủ ngữ; sau động từ hoặc giới từ (for, to, with) dùng đại từ tân ngữ. Tính từ sở hữu (my, your, our, their) luôn bắt buộc có danh từ theo sau.",
         "Lỗi kinh điển: nhầm 'it's' (it is) với 'its' (của nó), hoặc 'their' với 'there'.",
         [{"en": "Please send the slides to me before noon.", "vi": "Hãy gửi bản trình chiếu cho tôi trước buổi trưa."},
          {"en": "The company updated its privacy policy.", "vi": "Công ty đã cập nhật chính sách bảo mật của mình."},
          {"en": "This workstation is mine, and that one is hers.", "vi": "Bàn làm việc này là của tôi, còn bàn kia là của cô ấy."}],
         [_q("The director thanked ___ for finishing the audit early.", ["we", "our", "us", "ours"], 2, "Sau động từ 'thanked' cần đại từ tân ngữ 'us'."),
          _q("The laptop lost ___ battery charge during the flight.", ["it's", "its", "it", "their"], 1, "Sở hữu cách của vật số ít 'laptop' là 'its' (không có dấu nháy)."),
          _q("Are these headphones yours or ___?", ["my", "me", "mine", "I"], 2, "Đứng một mình thay thế cụm danh từ cần đại từ sở hữu 'mine'.")]),

        ("a1-there-is-are", "A1", "Cấu trúc There is / There are", "There is / There are", "Giới thiệu sự tồn tại của người hoặc vật tại một địa điểm.",
         "There is + N số ít / không đếm được | There are + N số nhiều",
         "Động từ 'is/are' trong cấu trúc 'There + be' phải hòa hợp với DANH TỪ ĐỨNG SAU nó, không phải với chữ 'There'. Trong câu phủ định hoặc nghi vấn với danh từ đếm được số nhiều, dùng 'any'.",
         "Lỗi thường gặp: dùng 'There have' thay cho 'There are' (dịch word-by-word từ tiếng Việt 'Có...').",
         [{"en": "There is a quiet café across from the station.", "vi": "Có một quán cà phê yên tĩnh ở phía đối diện nhà ga."},
          {"en": "There are twelve meeting rooms on this floor.", "vi": "Có mười hai phòng họp ở tầng này."},
          {"en": "Is there any coffee left in the kitchen?", "vi": "Còn chút cà phê nào trong bếp không?"}],
         [_q("___ several empty desks near the window.", ["There is", "There are", "There have", "It has"], 1, "'several empty desks' là số nhiều -> dùng 'There are'."),
          _q("There ___ enough time to review every slide.", ["aren't", "isn't", "don't", "haven't"], 1, "'time' không đếm được -> dùng 'isn't'."),
          _q("Are there ___ direct flights to Da Nang tonight?", ["some", "a", "any", "much"], 2, "Trong câu hỏi với danh từ số nhiều dùng 'any'.")]),

        ("a1-prep-time-place", "A1", "Giới từ Thời gian & Địa điểm (IN / ON / AT)", "Prepositions: in, on, at", "Làm chủ tam giác ngược IN (rộng) -> ON (vừa) -> AT (điểm chính xác).",
         "AT: giờ, điểm cụ thể | ON: ngày, thứ, bề mặt | IN: tháng, năm, mùa, không gian kín",
         "Tưởng tượng kim tự tháp ngược: IN chứa không gian lớn (tháng, năm, thành phố, phòng kín); ON nằm trên bề mặt hoặc ngày cụ thể (Monday, June 5th); AT chĩa vào một điểm chính xác (at 8:30, at the entrance).",
         "Bẫy quen thuộc: dùng 'in' cho ngày có thứ/ngày tháng (sai: 'in Monday' -> đúng: 'on Monday', 'on May 12').",
         [{"en": "The workshop starts at 9 a.m. on Tuesday.", "vi": "Buổi hội thảo bắt đầu lúc 9 giờ sáng thứ Ba."},
          {"en": "We launched the mobile portal in October.", "vi": "Chúng tôi đã ra mắt cổng di động vào tháng Mười."},
          {"en": "Leave the signed parcel on the front desk.", "vi": "Hãy để bưu kiện đã ký trên bàn lễ tân."}],
         [_q("Our annual summit will take place ___ November 14th.", ["in", "on", "at", "by"], 1, "Có ngày cụ thể (November 14th) -> luôn dùng 'on'.", "Prepositions"),
          _q("Let's meet ___ the main entrance five minutes early.", ["in", "on", "at", "to"], 2, "Điểm hẹn cụ thể (cổng chính) dùng 'at'.", "Prepositions"),
          _q("She usually checks emails ___ the morning.", ["on", "at", "in", "for"], 2, "Buổi trong ngày dùng 'in the morning/afternoon/evening' (trừ 'at night').", "Prepositions")]),

        ("a1-can-imperatives", "A1", "Động từ khuyết thiếu Can & Câu mệnh lệnh", "Can/Can't & Imperatives", "Diễn tả khả năng, xin phép và hướng dẫn thao tác ngắn gọn.",
         "S + can/can't + V(nguyên mẫu) | Câu mệnh lệnh: V(nguyên mẫu)... / Don't + V...",
         "'Can' không bao giờ chia -s theo chủ ngữ và sau 'can' luôn là động từ nguyên mẫu không 'to'. Câu mệnh lệnh bỏ chủ ngữ để đưa chỉ dẫn rõ ràng như trong hướng dẫn kỹ thuật.",
         "Sai lầm phổ biến: 'He cans swim' hoặc 'You can to enter here'.",
         [{"en": "Press the green button to start recording.", "vi": "Nhấn nút màu xanh để bắt đầu ghi âm."},
          {"en": "Can you hear the speaker clearly?", "vi": "Bạn có nghe rõ giọng người nói không?"},
          {"en": "Do not share your password with anyone.", "vi": "Không chia sẻ mật khẩu của bạn cho bất kỳ ai."}],
         [_q("She ___ read technical manuals in English very quickly.", ["cans", "can", "can to", "is can"], 1, "'can' giữ nguyên cho mọi ngôi và theo sau là V nguyên mẫu."),
          _q("___ forget to save your progress before closing the tab.", ["Not", "No", "Don't", "Doesn't"], 2, "Câu mệnh lệnh phủ định dùng 'Don't + V nguyên mẫu'."),
          _q("Can we ___ the presentation room for 2 p.m.?", ["book", "books", "booking", "to book"], 0, "Sau 'Can + S' là động từ nguyên mẫu 'book'.")]),

        ("a1-present-continuous", "A1", "Thì Hiện tại tiếp diễn", "Present Continuous", "Diễn tả hành động đang xảy ra ngay lúc nói hoặc kế hoạch đã chốt gần.",
         "S + am/is/are + V-ing",
         "Dùng Hiện tại tiếp diễn như một chiếc camera đang quay trực tiếp khoảnh khắc hiện tại (now, at the moment) hoặc xu hướng đang thay đổi. Lưu ý các động từ trạng thái (know, believe, want, prefer) không chia V-ing.",
         "Bẫy: chia V-ing với stative verbs như 'I am knowing the answer' -> phải dùng 'I know'.",
         [{"en": "The technician is installing the fiber router right now.", "vi": "Kỹ thuật viên đang lắp đặt bộ định tuyến cáp quang ngay lúc này."},
          {"en": "More commuters are switching to electric buses.", "vi": "Ngày càng nhiều người đi làm chuyển sang xe buýt điện."},
          {"en": "We are flying to Singapore tomorrow morning.", "vi": "Chúng tôi sẽ bay sang Singapore vào sáng mai (đã đặt vé)."}],
         [_q("Please keep quiet; the candidate ___ the speaking test.", ["takes", "is taking", "take", "took"], 1, "Hành động đang diễn ra ngay lúc nói -> 'is taking'."),
          _q("I ___ what you mean about that grammar trap.", ["am understanding", "understanding", "understand", "understands"], 2, "'understand' là động từ nhận thức (stative verb), không chia tiếp diễn."),
          _q("Right now, engineers ___ the server logs.", ["inspect", "are inspecting", "inspects", "is inspecting"], 1, "Chủ ngữ số nhiều 'engineers' + 'Right now' -> 'are inspecting'.")]),

        # --- A2 (9) ---
        ("a2-past-simple", "A2", "Thì Quá khứ đơn (Quy tắc & Bất quy tắc)", "Past Simple", "Kể lại sự kiện đã kết thúc hoàn toàn trong quá khứ có mốc thời gian.",
         "S + V2/V-ed | S + did not + V | Did + S + V?",
         "Quá khứ đơn đóng dấu hoàn tất cho một sự kiện đã khép lại (yesterday, last week, in 2020). Khi mượn 'did' hoặc 'didn't', động từ chính lập tức trở về nguyên mẫu.",
         "Lỗi kinh điển: viết 'Did you went?' hoặc 'I didn't saw him'.",
         [{"en": "We launched the updated website last Monday.", "vi": "Chúng tôi đã ra mắt trang web cập nhật vào thứ Hai tuần trước."},
          {"en": "Did the supplier confirm the shipping schedule?", "vi": "Nhà cung cấp đã xác nhận lịch giao hàng chưa?"},
          {"en": "She did not attend the afternoon workshop.", "vi": "Cô ấy đã không tham dự buổi hội thảo buổi chiều."}],
         [_q("The team ___ the prototype two days ago.", ["finish", "finished", "finishing", "has finished"], 1, "Có mốc thời gian quá khứ xác định 'two days ago' -> dùng Quá khứ đơn 'finished'."),
          _q("Where did you ___ your IELTS mock exam?", ["took", "taken", "take", "taking"], 2, "Sau 'did + S' động từ phải ở dạng nguyên mẫu 'take'."),
          _q("Last year, sales ___ by fifteen percent.", ["grow", "grew", "grown", "growing"], 1, "Động từ bất quy tắc của 'grow' ở Quá khứ đơn là 'grew'.")]),

        ("a2-going-to-vs-will", "A2", "Tương lai: Be going to vs Will", "Be going to vs Will", "Phân biệt dự định có sẵn / dấu hiệu rõ ràng với quyết định tức thì.",
         "S + am/is/are + going to + V (kế hoạch) | S + will + V (tức thì / dự đoán)",
         "Dùng 'be going to' khi bạn đã lên kế hoạch từ trước hoặc nhìn thấy mây đen báo trời sắp mưa. Dùng 'will' khi vừa nghe tin và quyết định ngay lập tức, hứa hẹn, hoặc dự báo chung.",
         "Không dùng 'will' trong mệnh đề thời gian/điều kiện bắt đầu bằng when, if, before, after.",
         [{"en": "Look at the dark clouds—it is going to rain soon.", "vi": "Nhìn đám mây đen kìa—trời sắp mưa rồi."},
          {"en": "Oh, the printer is out of paper. I will refill it.", "vi": "Ồ, máy in hết giấy rồi. Để tôi nạp thêm ngay."},
          {"en": "We are going to open a branch in Da Nang next year.", "vi": "Chúng tôi dự định mở một chi nhánh tại Đà Nẵng vào năm tới."}],
         [_q("The phone is ringing. — 'Hold on, I ___ get it.'", ["am going to", "will", "going to", "am"], 1, "Quyết định tức thời ngay tại thời điểm nói -> dùng 'will'."),
          _q("She has already bought the ticket; she ___ fly to Tokyo on Sunday.", ["will", "is going to", "shall", "flies to"], 1, "Kế hoạch đã chuẩn bị sẵn (đã mua vé) -> dùng 'is going to'."),
          _q("Call me as soon as the courier ___.", ["will arrive", "arrives", "arriving", "is arrive"], 1, "Sau liên từ thời gian 'as soon as', không dùng 'will' mà dùng Hiện tại đơn 'arrives'.")]),

        ("a2-comparatives-superlatives", "A2", "So sánh hơn & So sánh nhất", "Comparatives & Superlatives", "So sánh tính từ/trạng từ ngắn, dài và các dạng bất quy tắc.",
         "Ngắn: adj-er + than / the adj-est | Dài: more/less + adj + than / the most + adj",
         "Tính từ 1 âm tiết (hoặc 2 âm tiết tận cùng -y) thêm -er/-est (fast -> faster, easy -> easier). Tính từ dài dùng more/the most. Bất quy tắc: good -> better -> best; bad -> worse -> worst; far -> farther/further.",
         "Lỗi hay gặp: ghép đôi 'more faster' hoặc thiếu 'the' trong so sánh nhất.",
         [{"en": "Fiber internet is significantly faster than older copper lines.", "vi": "Internet cáp quang nhanh hơn đáng kể so với đường dây đồng cũ."},
          {"en": "This is the most comprehensive grammar guide on the platform.", "vi": "Đây là tài liệu ngữ pháp toàn diện nhất trên nền tảng."},
          {"en": "Public buses are less expensive than private taxis.", "vi": "Xe buýt công cộng ít tốn kém hơn taxi riêng."}],
         [_q("The new server handles traffic ___ than the previous model.", ["more efficient", "efficiently", "more efficiently", "most efficiently"], 2, "Bổ nghĩa cho động từ 'handles' cần trạng từ so sánh hơn 'more efficiently'."),
          _q("Which route is ___ to the airport during rush hour?", ["the faster", "fastest", "the fastest", "more fast"], 2, "So sánh nhất luôn có 'the' -> 'the fastest'."),
          _q("Her second presentation was much ___ than the first one.", ["good", "better", "best", "more good"], 1, "So sánh hơn của 'good' là 'better'.")]),

        ("a2-past-continuous", "A2", "Thì Quá khứ tiếp diễn", "Past Continuous", "Diễn tả hành động đang diễn ra tại một thời điểm quá khứ hoặc bị cắt ngang.",
         "S + was/were + V-ing (when + Quá khứ đơn)",
         "Hãy hình dung một hành động dài đang trôi (Past Continuous: was/were + V-ing) thì bị một hành động ngắn bất ngờ cắt ngang (Past Simple: V2/V-ed).",
         "Bẫy: dùng Quá khứ tiếp diễn cho cả hành động cắt ngang (sai: 'when the phone was ringing').",
         [{"en": "I was reviewing flashcards when the power went out.", "vi": "Tôi đang ôn flashcard thì mất điện."},
          {"en": "At 8 p.m. yesterday, the engineers were testing the API.", "vi": "Vào 8 giờ tối qua, các kỹ sư đang kiểm thử API."},
          {"en": "While she was speaking, the audience took careful notes.", "vi": "Trong lúc cô ấy đang nói, khán giả ghi chép rất chăm chú."}],
         [_q("They ___ the contract when the client requested a change.", ["signed", "were signing", "sign", "are signing"], 1, "Hành động đang diễn ra bị cắt ngang -> dùng Quá khứ tiếp diễn 'were signing'."),
          _q("What were you ___ at 10 a.m. this morning?", ["do", "did", "doing", "done"], 2, "Cấu trúc hỏi Quá khứ tiếp diễn: Were + you + V-ing."),
          _q("While I ___ dinner, my friend called from London.", ["cooked", "was cooking", "am cooking", "cook"], 1, "Sau 'While' diễn tả hành động nền đang kéo dài -> 'was cooking'.")]),

        ("a2-present-perfect-basic", "A2", "Thì Hiện tại hoàn thành (Kinh nghiệm & Kết quả)", "Present Perfect (Intro)", "Nối quá khứ với hiện tại: trải nghiệm đã từng làm hoặc việc vừa mới xong.",
         "S + have/has + V3/V-ed (already, yet, ever, never, since, for)",
         "Dùng Hiện tại hoàn thành khi bạn quan tâm đến KINH NGHIỆM hoặc KẾT QUẢ HIỆN TẠI, không nhấn mạnh thời điểm cụ thể trong quá khứ. 'For + khoảng thời gian' (for 3 years), 'Since + mốc thời gian' (since 2021).",
         "Sai lầm phổ biến: đặt mốc quá khứ cụ thể như 'yesterday' hay 'in 2022' vào thì Hiện tại hoàn thành.",
         [{"en": "Have you ever taken an official TOEIC exam?", "vi": "Bạn đã từng thi bài TOEIC chính thức bao giờ chưa?"},
          {"en": "She has worked at this telecom lab since 2022.", "vi": "Cô ấy đã làm việc tại phòng lab viễn thông này từ năm 2022."},
          {"en": "We have not received the signed invoice yet.", "vi": "Chúng tôi vẫn chưa nhận được hóa đơn đã ký."}],
         [_q("Our team has collaborated with overseas partners ___ five years.", ["since", "for", "during", "from"], 1, "Khoảng thời gian 'five years' đi với giới từ 'for'."),
          _q("Have you ___ your daily vocabulary review yet?", ["finish", "finishing", "finished", "finishes"], 2, "Cấu trúc Have + S + V3/ed -> 'finished'."),
          _q("He ___ never visited Ho Chi Minh City.", ["have", "is", "has", "did"], 2, "Chủ ngữ ngôi 3 số ít 'He' đi với trợ động từ 'has'.")]),

        ("a2-modals-obligation", "A2", "Động từ khuyết thiếu: Must / Have to / Should", "Modals of Obligation & Advice", "Phân biệt bắt buộc chủ quan, quy định khách quan và lời khuyên.",
         "must / have to + V (bắt buộc) | mustn't + V (cấm) | don't have to + V (không cần)",
         "Đừng nhầm 'mustn't' (CẤM tuyệt đối) với 'don't have to' (KHÔNG CẦN làm, làm cũng được không làm cũng sao). 'Should / Shouldn't' dùng để đưa ra lời khuyên nhẹ nhàng.",
         "Bẫy TOEIC hay ra: dịch nhầm 'don't have to' thành 'không được phép'.",
         [{"en": "All visitors must wear a security badge inside the building.", "vi": "Mọi khách tham quan phải đeo thẻ an ninh bên trong tòa nhà."},
          {"en": "You do not have to print the ticket; a QR code is enough.", "vi": "Bạn không cần in vé; mã QR là đủ rồi."},
          {"en": "Candidates should check their microphone before starting.", "vi": "Thí sinh nên kiểm tra micro trước khi bắt đầu."}],
         [_q("Employees ___ share confidential client files on personal drives.", ["don't have to", "mustn't", "needn't", "should"], 1, "Mang nghĩa nghiêm cấm theo chính sách bảo mật -> dùng 'mustn't'."),
          _q("Tomorrow is a public holiday, so we ___ go to the office.", ["mustn't", "don't have to", "can't to", "shouldn't to"], 1, "Không bắt buộc phải làm -> dùng 'don't have to'."),
          _q("You ___ spend at least 15 minutes daily reviewing SRS cards.", ["should", "mustn't", "have", "ought"], 0, "Lời khuyên nên làm -> 'should + V nguyên mẫu'.")]),

        ("a2-quantifiers", "A2", "Lượng từ: Much / Many / A few / A little", "Quantifiers", "Chọn đúng từ chỉ số lượng cho danh từ đếm được và không đếm được.",
         "Đếm được số nhiều: many, (a) few | Không đếm được: much, (a) little | Cả hai: a lot of, some, any",
         "Mẹo nhớ nhanh: 'a few' / 'a little' (có chữ 'a' -> TÍCH CỰC, đủ dùng một ít). Bỏ chữ 'a' còn 'few' / 'little' -> TIÊU CỰC, quá ít gần như không đủ!",
         "Lỗi hay gặp: dùng 'much' cho danh từ đếm được số nhiều như 'much students'.",
         [{"en": "We have a few minutes left before the webinar starts.", "vi": "Chúng ta vẫn còn vài phút nữa trước khi hội thảo trực tuyến bắt đầu."},
          {"en": "There was very little traffic on the highway this morning.", "vi": "Sáng nay hầu như rất ít xe cộ trên đường cao tốc."},
          {"en": "How much data does this simulation require?", "vi": "Mô phỏng này cần bao nhiêu dữ liệu?"}],
         [_q("Fortunately, we still have ___ budget left for extra servers.", ["a few", "many", "a little", "few"], 2, "'budget' không đếm được và mang nghĩa tích cực đủ dùng -> 'a little'."),
          _q("There were too ___ applicants for only two internships.", ["much", "many", "little", "a little"], 1, "'applicants' đếm được số nhiều -> dùng 'many'."),
          _q("Very ___ people read the fine print at the bottom of contracts.", ["little", "few", "much", "a little"], 1, "'people' đếm được số nhiều + nghĩa tiêu cực ít người -> 'few'.")]),

        ("a2-adverbs-frequency", "A2", "Trạng từ tần suất & Trạng từ cách thức", "Adverbs of Frequency & Manner", "Đặt đúng vị trí trạng từ trong câu và phân biệt adj vs adv.",
         "S + (always/usually/often/rarely/never) + V thường | S + be + (always...) | V + adv(-ly)",
         "Trạng từ tần suất đứng TRƯỚC động từ thường nhưng đứng SAU động từ 'to be'. Tính từ bổ nghĩa cho danh từ; trạng từ cách thức (-ly) bổ nghĩa cho động từ hành động. Ngoại lệ: fast, hard, late (vừa là adj vừa là adv), good -> well.",
         "Bẫy kinh điển: 'hardly' không phải là 'chăm chỉ', mà là 'hầu như không'!",
         [{"en": "She always arrives fifteen minutes before client calls.", "vi": "Cô ấy luôn đến sớm mười lăm phút trước các cuộc gọi với khách hàng."},
          {"en": "Our support team responds quickly to urgent tickets.", "vi": "Đội hỗ trợ của chúng tôi phản hồi rất nhanh các yêu cầu khẩn."},
          {"en": "He worked hard to lift his IELTS band from 6.0 to 7.5.", "vi": "Anh ấy đã nỗ lực chăm chỉ để nâng band IELTS từ 6.0 lên 7.5."}],
         [_q("The system ___ crashes during routine updates.", ["never is", "is never", "never be", "doesn't never"], 1, "Trạng từ tần suất 'never' đứng SAU động từ to be 'is'."),
          _q("Please speak ___ so the speech recognition captures every word.", ["clear", "clearly", "clearness", "clarity"], 1, "Bổ nghĩa cho động từ 'speak' cần trạng từ 'clearly'."),
          _q("They practiced ___ every evening before the pitch.", ["hard", "hardly", "harder than", "hardness"], 0, "'chăm chỉ' đi với work/practice là 'hard' (không phải 'hardly').")]),

        ("a2-first-conditional", "A2", "Câu điều kiện loại 1 (Khả năng có thật)", "First Conditional", "Dự đoán kết quả có thể xảy ra ở hiện tại hoặc tương lai.",
         "If + S + V(Hiện tại đơn), S + will / can / may + V(nguyên mẫu)",
         "Vế 'If' đóng vai trò điều kiện (KHÔNG bao giờ chứa 'will'), vế chính nêu kết quả tương lai. Dùng để đàm phán, cảnh báo hoặc đặt kế hoạch thực tế.",
         "Sai lầm số 1 của người học: viết 'If it will rain tomorrow, we will stay inside'.",
         [{"en": "If you review ten cards daily, you will retain 300 words a month.", "vi": "Nếu bạn ôn 10 thẻ mỗi ngày, bạn sẽ nhớ 300 từ mỗi tháng."},
          {"en": "If the shipment arrives late, notify the warehouse manager.", "vi": "Nếu lô hàng đến muộn, hãy báo cho quản lý kho."},
          {"en": "Unless we optimize the query, latency will exceed 200 ms.", "vi": "Trừ phi chúng ta tối ưu truy vấn, độ trễ sẽ vượt 200 ms."}],
         [_q("If the client ___ the quote today, we can start tomorrow.", ["accept", "will accept", "accepts", "accepted"], 2, "Mệnh đề 'If' loại 1 chia Hiện tại đơn -> 'accepts'."),
          _q("You ___ miss the opening keynote unless you leave now.", ["will", "would", "did", "are"], 0, "Vế chính điều kiện loại 1 dùng 'will'."),
          _q("If traffic ___ heavy, take the metro instead.", ["is", "will be", "were", "being"], 0, "Mệnh đề 'If' loại 1 dùng Hiện tại đơn 'is'.")]),

        # --- B1 (9) ---
        ("b1-pres-perf-vs-past", "B1", "Hiện tại hoàn thành vs Quá khứ đơn", "Present Perfect vs Past Simple", "Chọn chính xác giữa sự kiện đã đóng dấu quá khứ và quá trình kéo dài đến nay.",
         "Past Simple: mốc cụ thể (2019, ago, last) | Present Perfect: chưa rõ thời điểm / kéo dài tới hiện tại",
         "Hãy tưởng tượng Quá khứ đơn là một bức ảnh chụp cũ có ghi ngày tháng rõ ràng, còn Hiện tại hoàn thành là sợi dây nối từ quá khứ kéo thẳng tới thời điểm hiện tại.",
         "Bẫy: thấy 'for 5 years' nhưng người đó ĐÃ nghỉ việc rồi -> phải chia Quá khứ đơn ('worked for 5 years from 2015 to 2020').",
         [{"en": "I graduated in 2021 and have worked in fintech ever since.", "vi": "Tôi tốt nghiệp năm 2021 và đã làm trong ngành fintech từ đó đến nay."},
          {"en": "She lived in Hanoi for four years before moving to Da Nang.", "vi": "Cô ấy đã sống ở Hà Nội 4 năm trước khi chuyển vào Đà Nẵng."},
          {"en": "Our subscriber base has grown by 40% this quarter.", "vi": "Lượng người đăng ký của chúng tôi đã tăng 40% trong quý này."}],
         [_q("Samsung ___ its first research center in Hanoi several years ago.", ["has opened", "opened", "opens", "had opened"], 1, "Có 'several years ago' là mốc quá khứ đã đóng -> Quá khứ đơn 'opened'."),
          _q("So far this month, we ___ three international contracts.", ["signed", "have signed", "sign", "were signing"], 1, "Cụm 'So far this month' (tính đến nay) nối tới hiện tại -> 'have signed'."),
          _q("How long ___ you known your project mentor?", ["did", "are", "have", "were"], 2, "Hỏi khoảng thời gian kéo dài đến hiện tại -> 'How long have you known...'")]),

        ("b1-past-perfect", "B1", "Thì Quá khứ hoàn thành (Trước một mốc quá khứ)", "Past Perfect", "Xác lập thứ tự trước - sau giữa hai sự kiện đều đã xảy ra trong quá khứ.",
         "S + had + V3/V-ed (xảy ra TRƯỚC) ... before/when + S + V2/ed (xảy ra SAU)",
         "Quá khứ hoàn thành chính là 'quá khứ của quá khứ'. Khi kể chuyện ở quá khứ và muốn quay ngược camera về sự kiện diễn ra trước đó nữa, hãy dùng 'had + V3'.",
         "Không cần dùng Past Perfect nếu hai hành động nối tiếp nhau tự nhiên theo đúng thứ tự với 'and' hoặc 'then'.",
         [{"en": "By the time we arrived at the venue, the keynote had already begun.", "vi": "Lúc chúng tôi tới địa điểm, bài phát biểu chính đã bắt đầu mất rồi."},
          {"en": "She realized she had left her passport at home.", "vi": "Cô ấy nhận ra mình đã bỏ quên hộ chiếu ở nhà."},
          {"en": "After the team had backed up the database, they deployed the patch.", "vi": "Sau khi đội ngũ đã sao lưu CSDL, họ mới triển khai bản vá."}],
         [_q("When the auditor checked the files, the accountant ___ the error.", ["already fixed", "had already fixed", "has already fixed", "was fixing"], 1, "Sửa lỗi xảy ra TRƯỚC lúc kiểm toán viên kiểm tra trong quá khứ -> 'had already fixed'."),
          _q("By 2020, the city ___ over fifty kilometers of metro track.", ["built", "has built", "had built", "builds"], 2, "'By + mốc quá khứ (2020)' là dấu hiệu chuẩn của Quá khứ hoàn thành 'had built'."),
          _q("He felt nervous because he ___ never presented in English before.", ["has", "was", "had", "did"], 2, "Trải nghiệm tính đến một thời điểm trong quá khứ -> 'had never presented'.")]),

        ("b1-passive-voice", "B1", "Câu Bị động (Hiện tại & Quá khứ)", "Passive Voice (Present & Past)", "Nhấn mạnh đối tượng chịu tác động — vũ khí số 1 cho IELTS Task 1 Process & TOEIC.",
         "S + am/is/are (hoặc was/were) + V3/V-ed (+ by Agent)",
         "Trong văn phong học thuật và báo cáo doanh nghiệp, người thực hiện thường không quan trọng bằng bản thân hành động/sản phẩm. Đưa tân ngữ lên làm chủ ngữ và chia 'be + V3/V-ed'.",
         "Lỗi kinh điển: chia bị động cho nội động từ không có tân ngữ như 'happen, occur, appear, arrive' (sai: 'was happened').",
         [{"en": "Raw cocoa beans are dried under the sun for seven days.", "vi": "Hạt ca cao thô được phơi khô dưới ánh nắng trong bảy ngày."},
          {"en": "The downtown station was renovated in 2023.", "vi": "Nhà ga trung tâm đã được cải tạo vào năm 2023."},
          {"en": "An unexpected delay occurred at customs.", "vi": "Một sự chậm trễ ngoài ý muốn đã xảy ra tại hải quan (không chia bị động occur)."}],
         [_q("All quarterly invoices ___ verified by the finance team.", ["are", "have", "do", "were been"], 0, "Bị động Hiện tại đơn với chủ ngữ số nhiều 'invoices' -> 'are verified'."),
          _q("The safety incident ___ yesterday afternoon.", ["was happened", "happened", "is happened", "happening"], 1, "'happen' là nội động từ, tuyệt đối không chia thể bị động."),
          _q("Thousands of solar panels ___ installed on the factory roof last month.", ["was", "are", "were", "have"], 2, "Chủ ngữ số nhiều + mốc quá khứ 'last month' -> 'were installed'.")]),

        ("b1-defining-relative", "B1", "Mệnh đề quan hệ xác định (Who / Which / That)", "Defining Relative Clauses", "Ghép 2 câu đơn thành 1 câu phức mượt mà không cần dấu phẩy.",
         "N(người) + who/that + V... | N(vật) + which/that + V... | N + whose + N...",
         "Mệnh đề quan hệ xác định giúp làm rõ chính xác đối tượng nào đang được nói tới. Nếu đại từ quan hệ đóng vai trò tân ngữ (theo sau là S + V), bạn có thể lược bỏ who/which/that để câu gọn hơn.",
         "Lỗi hay gặp: lặp lại đại từ tân ngữ ở cuối mệnh đề (sai: 'the tool that I use it').",
         [{"en": "The engineer who designed this algorithm won an award.", "vi": "Kỹ sư thiết kế thuật toán này đã giành một giải thưởng."},
          {"en": "Please review the guidelines that HR emailed yesterday.", "vi": "Vui lòng xem lại bản hướng dẫn mà phòng Nhân sự đã gửi hôm qua."},
          {"en": "We partnered with a vendor whose warehouses cover three regions.", "vi": "Chúng tôi hợp tác với nhà cung cấp có kho bãi phủ ba khu vực."}],
         [_q("The candidate ___ portfolio impressed the panel was hired immediately.", ["who", "whom", "whose", "which"], 2, "Chỉ sự sở hữu 'portfolio của ứng viên' -> dùng 'whose'."),
          _q("Here is the report ___ summarizes Q3 logistics costs.", ["who", "which", "what", "where"], 1, "Thay thế cho danh từ chỉ vật 'report' làm chủ ngữ -> 'which'."),
          _q("The hotel ___ we stayed during the conference was spotless.", ["which", "that", "where", "who"], 2, "Chỉ nơi chốn tương đương 'in which' -> dùng 'where'.")]),

        ("b1-gerund-infinitive", "B1", "Danh động từ (V-ing) vs Động từ nguyên mẫu (to-V)", "Gerunds vs Infinitives", "Phân biệt động từ theo sau bởi V-ing, to-V, hoặc cả hai nhưng đổi nghĩa.",
         "V-ing: enjoy, avoid, suggest, finish, consider | to-V: decide, plan, afford, expect, promise",
         "Hãy nhớ cặp đối lập kinh điển: 'stop doing' (dừng hẳn việc đang làm) vs 'stop to do' (dừng lại để làm việc khác); 'remember doing' (nhớ chuyện đã làm) vs 'remember to do' (nhớ phải làm việc sắp tới).",
         "Bẫy TOEIC hay ra: sau giới từ (look forward to, be committed to, be used to) chữ 'to' là GIỚI TỪ nên theo sau phải là V-ing!",
         [{"en": "We look forward to welcoming you at the annual summit.", "vi": "Chúng tôi rất mong được đón tiếp bạn tại hội nghị thường niên."},
          {"en": "She suggested automating the weekly invoice check.", "vi": "Cô ấy đề xuất tự động hóa bước kiểm tra hóa đơn hàng tuần."},
          {"en": "Don't forget to attach the revised schedule before sending.", "vi": "Đừng quên đính kèm lịch trình đã sửa trước khi gửi."}],
         [_q("Our team is committed to ___ customer response times.", ["reduce", "reducing", "reduced", "reduces"], 1, "Trong 'be committed to', 'to' là giới từ nên đi với V-ing: 'reducing'."),
          _q("Management decided ___ the outdated billing software.", ["replace", "replacing", "to replace", "replaced"], 2, "Động từ 'decide' luôn đi với 'to + V': 'to replace'."),
          _q("To cut costs, the firm avoided ___ external consultants.", ["hiring", "to hire", "hire", "hired"], 0, "Động từ 'avoid' luôn theo sau bởi V-ing: 'hiring'.")]),

        ("b1-second-conditional", "B1", "Câu điều kiện loại 2 (Giả định trái hiện tại)", "Second Conditional", "Nêu giả định không có thật ở hiện tại hoặc đề xuất giả thuyết lịch sự.",
         "If + S + V2/ed (to be -> were), S + would/could/might + V(nguyên mẫu)",
         "Câu điều kiện loại 2 là 'cỗ máy tưởng tượng' ở hiện tại: dùng dạng quá khứ để tạo khoảng cách với thực tế (không phải để nói chuyện quá khứ!). Trong văn phong trang trọng, dùng 'were' cho mọi ngôi (If I were you).",
         "Lỗi hay gặp: đặt 'would' ngay trong mệnh đề 'If' (sai: 'If I would have more time...').",
         [{"en": "If every district had dedicated bike lanes, fewer people would drive.", "vi": "Nếu mỗi quận đều có làn xe đạp riêng, ít người sẽ lái ô tô hơn."},
          {"en": "If I were the project lead, I would prioritize automated testing.", "vi": "Nếu tôi là trưởng dự án, tôi sẽ ưu tiên kiểm thử tự động."},
          {"en": "Could we expand faster if we localized the app first?", "vi": "Liệu chúng ta có mở rộng nhanh hơn nếu bản địa hóa ứng dụng trước không?"}],
         [_q("If the office ___ closer to the metro, I wouldn't need a car.", ["is", "was being", "were", "would be"], 2, "Giả định trái với thực tế hiện tại -> dùng 'were'."),
          _q("What would you change if you ___ the city's transit budget?", ["manage", "managed", "will manage", "had managed"], 1, "Mệnh đề 'If' loại 2 chia động từ dạng V2/ed: 'managed'."),
          _q("If we eliminated paper forms, we ___ save thousands of hours annually.", ["will", "would", "can", "are"], 1, "Mệnh đề chính điều kiện loại 2 dùng 'would + V'.")]),

        ("b1-reported-speech", "B1", "Câu tường thuật (Statements & Questions)", "Reported Speech", "Thuật lại lời nói của người khác với quy tắc lùi thì và đổi đại từ.",
         "S + said/told + (that) + S + V(lùi 1 thì) | S + asked + if/wh- + S + V(khẳng định)",
         "Khi động từ tường thuật ở quá khứ (said, told, asked), hãy lùi động từ bên trong xuống 1 bậc (Present -> Past, Past -> Past Perfect, will -> would). Trong câu hỏi tường thuật, KHÔNG đảo trợ động từ nữa mà viết theo trật tự S + V.",
         "Bẫy: giữ nguyên trật tự đảo ngữ trong câu hỏi gián tiếp (sai: 'He asked where was the station' -> đúng: 'where the station was').",
         [{"en": "The director said that the merger would close in June.", "vi": "Giám đốc nói rằng thương vụ sáp nhập sẽ chốt vào tháng Sáu."},
          {"en": "She asked me whether I had finished the listening drill.", "vi": "Cô ấy hỏi tôi liệu tôi đã hoàn thành bài luyện nghe chưa."},
          {"en": "Customers told us that the new interface felt much smoother.", "vi": "Khách hàng nói với chúng tôi rằng giao diện mới mượt mà hơn hẳn."}],
         [_q("The recruiter asked when I ___ start the internship.", ["can", "could", "will", "did I"], 1, "Lùi thì 'can' -> 'could' và giữ trật tự S + V."),
          _q("Mr. Kim ___ us that the shipment had already cleared customs.", ["said", "told", "spoke", "talked"], 1, "Có tân ngữ trực tiếp 'us' ngay sau động từ -> dùng 'told' (không dùng 'said us')."),
          _q("They asked where ___ stored.", ["were the backups", "the backups were", "are the backups", "the backups are"], 1, "Câu hỏi tường thuật giữ trật tự khẳng định S + V và lùi thì -> 'the backups were'.")]),

        ("b1-used-to", "B1", "Phân biệt Used to / Be used to / Get used to", "Used to vs Be used to", "Tách bạch thói quen đã bỏ trong quá khứ với việc quen thuộc hiện tại.",
         "used to + V (đã từng, nay bỏ) | be/get used to + V-ing/Noun (quen với việc gì)",
         "Dùng 'used to + V' để hoài niệm điều từng làm trước kia nhưng giờ không còn nữa. Còn 'be/get used to' có chữ 'to' là GIỚI TỪ, nên phải đi với V-ing hoặc danh từ (chỉ mức độ quen thuộc).",
         "Lỗi kinh điển: viết 'I am used to wake up early' -> phải là 'waking up'.",
         [{"en": "The factory used to rely on manual inspection before 2020.", "vi": "Nhà máy từng dựa vào kiểm tra thủ công trước năm 2020."},
          {"en": "After a month in London, she is used to commuting by tube.", "vi": "Sau một tháng ở London, cô ấy đã quen với việc đi làm bằng tàu điện ngầm."},
          {"en": "You will quickly get used to shadowing at 1.0x speed.", "vi": "Bạn sẽ nhanh chóng quen với việc shadowing ở tốc độ 1.0x."}],
         [_q("He ___ live in a small coastal town before moving to Tokyo.", ["is used to", "used to", "uses to", "was used to"], 1, "Thói quen/trạng thái trong quá khứ nay đã thay đổi -> 'used to + V'."),
          _q("Remote engineers are used to ___ across different time zones.", ["work", "worked", "working", "works"], 2, "Sau 'be used to' là V-ing -> 'working'."),
          _q("Did you ___ work night shifts at the hospital?", ["used to", "use to", "using to", "was used to"], 1, "Sau trợ động từ 'Did', bỏ -d -> 'use to'.")]),

        ("b1-modal-deduction", "B1", "Động từ khuyết thiếu suy đoán hiện tại", "Modals of Present Deduction", "Thể hiện mức độ chắc chắn từ 95% (must), 50% (may/might/could) đến 0% (can't).",
         "must + V (chắc chắn đúng) | might/could + V (có lẽ) | can't + V (chắc chắn không phải)",
         "Khác với nghĩa bắt buộc, khi suy đoán logic: đối lập với 'must' (chắc chắn là...) KHÔNG PHẢI là 'mustn't', mà phải là 'can't' (chắc chắn không thể nào là...).",
         "Bẫy thường gặp: dùng 'mustn't be' để suy đoán phủ định -> sai hoàn toàn về ngữ nghĩa!",
         [{"en": "The lights are still on; the team must be working late.", "vi": "Đèn vẫn bật; chắc hẳn cả đội đang làm việc muộn."},
          {"en": "That invoice can't be right—the total is double our quote.", "vi": "Hóa đơn đó không thể đúng được—tổng tiền gấp đôi báo giá của mình rồi."},
          {"en": "The delay might stem from severe weather at the port.", "vi": "Sự chậm trễ có thể bắt nguồn từ thời tiết xấu tại cảng."}],
         [_q("She just returned from a 12-hour flight, so she ___ be exhausted.", ["can't", "must", "mustn't", "shouldn't"], 1, "Suy đoán hợp lý mức độ chắc chắn cao -> 'must be'."),
          _q("That message ___ be from our bank; the sender domain is misspelled.", ["must", "can't", "should", "may"], 1, "Suy đoán chắc chắn sai/không thể nào là -> 'can't'."),
          _q("The Wi-Fi signal is weak here, which ___ explain the video lag.", ["might", "mustn't", "can't to", "would to"], 0, "Khả năng phỏng đoán ~50% -> 'might'.")]),

        # --- B2 (9) ---
        ("b2-third-mixed-cond", "B2", "Điều kiện loại 3 & Điều kiện hỗn hợp", "Third & Mixed Conditionals", "Phân tích giả định trái quá khứ và hệ quả kéo dài tới hiện tại.",
         "Loại 3: If + S + had V3, S + would have V3 | Hỗn hợp: If + S + had V3, S + would V (now)",
         "Loại 3 chỉ dùng để tiếc nuối hoặc phân tích chuyện đã xong trong quá khứ. Điều kiện hỗn hợp bắc cầu từ quá khứ (had V3) sang hiện tại (would V + now).",
         "Lỗi kinh điển: viết 'If I would have known' trong vế 'If'.",
         [{"en": "If the engineers had tested the patch earlier, the outage would not have occurred.", "vi": "Nếu kỹ sư kiểm thử bản vá sớm hơn, sự cố mất kết nối đã không xảy ra."},
          {"en": "If he had accepted that scholarship in 2022, he would be living in Berlin now.", "vi": "Nếu anh ấy nhận học bổng đó năm 2022, thì giờ anh ấy đang sống ở Berlin rồi."},
          {"en": "We could have met the deadline had the supplier shipped on time.", "vi": "Chúng ta đã có thể kịp hạn nếu nhà cung cấp giao đúng giờ."}],
         [_q("If we ___ a backup generator, we wouldn't have lost four hours of work yesterday.", ["installed", "had installed", "have installed", "would install"], 1, "Điều kiện loại 3 trái quá khứ -> 'had installed'."),
          _q("If she had taken the direct train earlier, she ___ here with us right now.", ["would have been", "would be", "will be", "was"], 1, "Có 'right now' ở vế kết quả -> Điều kiện hỗn hợp 'would be'."),
          _q("They ___ the contract if they hadn't spotted the hidden fee.", ["would sign", "would have signed", "signed", "will have signed"], 1, "Kết quả trái quá khứ hoàn toàn -> 'would have signed'.")]),

        ("b2-non-defining-rel", "B2", "Mệnh đề quan hệ không xác định (..., which...)", "Non-defining Relative Clauses", "Bổ sung thông tin phụ hoặc bình luận cả mệnh đề đứng trước — điểm cộng lớn IELTS Writing.",
         "..., who/which + V, ... (CÓ dấu phẩy, KHÔNG dùng 'that') | Clause, which + V(số ít)",
         "Mệnh đề đặt sau dấu phẩy không nhằm định danh mà để bổ sung nhận xét sắc bén. Đặc biệt mẫu 'Mệnh đề, which + V(số ít)' giúp biến câu đơn thành câu phức Band 8.0 chỉ trong 1 giây!",
         "Cấm kỵ tuyệt đối: KHÔNG bao giờ dùng 'that' sau dấu phẩy trong mệnh đề quan hệ không xác định.",
         [{"en": "Urban rents rose by 18%, which forced many graduates to commute from suburbs.", "vi": "Giá thuê nhà đô thị tăng 18%, điều này buộc nhiều sinh viên mới ra trường phải đi làm từ ngoại ô."},
          {"en": "Dr. Nguyen, who leads the AI lab, will deliver the opening remarks.", "vi": "Tiến sĩ Nguyễn, người dẫn dắt phòng lab AI, sẽ phát biểu khai mạc."},
          {"en": "The transit app, which launched in May, already serves half a million riders.", "vi": "Ứng dụng giao thông công cộng, ra mắt vào tháng 5, đã phục vụ nửa triệu lượt khách."}],
         [_q("Public libraries offer free digital courses, ___ narrows the technology gap.", ["that", "what", "which", "who"], 2, "Thay cho cả mệnh đề phía trước sau dấu phẩy -> luôn dùng 'which'."),
          _q("Our Vienna office, ___ opened in 2018, coordinates European logistics.", ["that", "which", "where", "what"], 1, "Sau dấu phẩy làm chủ ngữ cho 'opened' -> không dùng 'that', phải dùng 'which'."),
          _q("Professor Lee, ___ research focuses on battery recycling, visited our campus.", ["who", "whose", "which", "that"], 1, "Sở hữu 'research của Giáo sư Lee' -> 'whose'.")]),

        ("b2-passive-reporting", "B2", "Bị động với Modals & Bị động tường thuật học thuật", "Modals & Reporting Passive", "Nâng tầm văn phong khách quan cho IELTS Task 2 & Báo cáo kỹ thuật.",
         "S + modal + be + V3 | It is widely believed that... | S + is/are thought to + V / to have V3",
         "Thay vì viết 'Many people think that...', hãy chuyển sang bị động tường thuật: 'It is widely contended that...' hoặc 'Remote work is projected to expand...'. Nếu hành động được đồn đoán xảy ra trong quá khứ, dùng 'to have V3'.",
         "Lỗi hay gặp: quên 'be' sau modal trong bị động (sai: 'must completed' -> đúng: 'must be completed').",
         [{"en": "All sensitive credentials must be encrypted before transmission.", "vi": "Mọi thông tin xác thực nhạy cảm phải được mã hóa trước khi truyền tải."},
          {"en": "Urban air quality is expected to improve once electric fleets scale up.", "vi": "Chất lượng không khí đô thị được kỳ vọng sẽ cải thiện khi đội xe điện mở rộng."},
          {"en": "The ancient harbor is believed to have been built in the third century.", "vi": "Bến cảng cổ được cho là đã được xây dựng vào thế kỷ thứ ba."}],
         [_q("Safety inspections ___ conducted prior to reopening the plant.", ["should", "should be", "should have", "are been"], 1, "Bị động với modal 'should' -> 'should be + V3'."),
          _q("Early navigation clocks are thought ___ thousands of sailors' lives.", ["to save", "to have saved", "saving", "saved"], 1, "Sự việc đã xảy ra trong quá khứ -> dùng 'to have V3' ('to have saved')."),
          _q("It is generally ___ that early exposure accelerates pronunciation mastery.", ["acknowledging", "acknowledge", "acknowledged", "acknowledges"], 2, "Cấu trúc bị động khách quan: It is + adv + V3 -> 'acknowledged'.")]),

        ("b2-future-cont-perf", "B2", "Tương lai tiếp diễn & Tương lai hoàn thành", "Future Continuous & Future Perfect", "Mô tả số liệu tương lai trong IELTS Task 1 & cam kết tiến độ dự án.",
         "Future Cont: will be + V-ing | Future Perf: By + mốc tương lai, S + will have + V3",
         "Dùng Future Perfect (will have + V3) với 'by 2030 / by next Friday' để chốt mốc hoàn thành trong tương lai. Dùng Future Continuous để diễn tả trạng thái đang diễn ra tại thời điểm tương lai.",
         "Lỗi hay gặp: nhầm 'By 2030' (dùng will have V3) với 'In 2030' (thường dùng will + V).",
         [{"en": "By 2035, renewable sources will have replaced half of coal capacity.", "vi": "Tính đến năm 2035, năng lượng tái tạo sẽ đã thay thế một nửa công suất than đá."},
          {"en": "This time next week, our team will be presenting in Singapore.", "vi": "Vào giờ này tuần sau, đội của chúng tôi sẽ đang thuyết trình tại Singapore."},
          {"en": "Before the quarter ends, we will have onboarded twenty enterprise clients.", "vi": "Trước khi quý kết thúc, chúng tôi sẽ đã tiếp nhận xong 20 khách hàng doanh nghiệp."}],
         [_q("By the end of December, the contractor ___ all five bridges.", ["will complete", "will have completed", "is completing", "completes"], 1, "'By + mốc thời gian tương lai' -> Tương lai hoàn thành 'will have completed'."),
          _q("At 9 a.m. tomorrow, the panel ___ the final round of applicants.", ["will interview", "will be interviewing", "will have interviewed", "interviews"], 1, "Hành động đang diễn ra tại một giờ cụ thể ở tương lai -> 'will be interviewing'."),
          _q("She ___ at this company for ten years by next June.", ["will work", "will have worked", "works", "worked"], 1, "Tính đến mốc 'by next June' -> 'will have worked'.")]),

        ("b2-past-modals", "B2", "Modals hoàn thành: Should have / Must have / Could have", "Past Modals (Modal + have V3)", "Diễn đạt sự hối tiếc, khả năng đã bỏ lỡ và suy đoán quá khứ.",
         "should have V3 (lẽ ra nên làm) | must have V3 (chắc hẳn đã) | couldn't have V3 (không thể nào đã)",
         "Đây là cấu trúc vàng trong Listening & Reading Inference: 'should have + V3' mang nghĩa đáng tiếc (thực tế đã KHÔNG làm); 'needn't have + V3' nghĩa là đã lỡ làm rồi dù thực ra không cần thiết.",
         "Nhầm lẫn: 'didn't need to V' (không cần nên đã không làm) vs 'needn't have V3' (đã làm rồi mới biết thừa).",
         [{"en": "We should have double-checked the time zone before sending the invite.", "vi": "Lẽ ra chúng ta nên kiểm tra kỹ múi giờ trước khi gửi thư mời."},
          {"en": "The roads are flooded; it must have rained heavily overnight.", "vi": "Đường ngập hết rồi; chắc hẳn đêm qua trời đã mưa rất to."},
          {"en": "She couldn't have missed the announcement—she was sitting in the front row.", "vi": "Cô ấy không thể nào bỏ lỡ thông báo đó được—cô ấy ngồi ngay hàng đầu mà."}],
         [_q("You ___ brought an umbrella; the weather forecast promised clear skies all week.", ["shouldn't", "needn't have", "must have", "couldn't"], 1, "Đã lỡ mang theo dù thực tế không cần -> 'needn't have + V3'."),
          _q("The candidate looks thrilled; she ___ passed the speaking test!", ["must have", "should have", "can't have", "would"], 0, "Suy đoán chắc chắn về việc vừa xảy ra -> 'must have'."),
          _q("They ___ reserved the venue earlier; now every hall is booked.", ["must have", "should have", "might not have", "couldn't have"], 1, "Tiếc nuối vì đáng lẽ nên làm trong quá khứ -> 'should have'.")]),

        ("b2-causative", "B2", "Thể nhờ vả / Sai khiến (Have / Get something done)", "Causative Have & Get", "Diễn đạt việc thuê/nhờ người khác làm dịch vụ cho mình.",
         "have/get + Object (vật) + V3/V-ed | have + Person + V(nguyên mẫu) | get + Person + to-V",
         "Phân biệt cực nhanh: nếu tân ngữ là VẬT (car, report, website), cả 'have' và 'get' đều dùng V3 ('have the website redesigned'). Nếu tân ngữ là NGƯỜI, 'have' đi với V nguyên mẫu còn 'get' đi với 'to-V'.",
         "Bẫy TOEIC Part 5: thấy 'have' hoặc 'get' là lập tức nhìn xem danh từ đứng ngay sau là NGƯỜI hay VẬT.",
         [{"en": "We had the conference brochures translated into four languages.", "vi": "Chúng tôi đã thuê dịch tài liệu hội nghị sang bốn thứ tiếng."},
          {"en": "The manager got an external auditor to verify the ledger.", "vi": "Quản lý đã nhờ một kiểm toán viên bên ngoài xác minh sổ cái."},
          {"en": "You should get your microphone checked before tomorrow's interview.", "vi": "Bạn nên mang micro đi kiểm tra trước buổi phỏng vấn ngày mai."}],
         [_q("The company had its headquarters ___ with smart solar glass.", ["fit", "fitted", "fitting", "to fit"], 1, "Tân ngữ chỉ vật 'its headquarters' -> cấu trúc bị động sai khiến dùng V3 'fitted'."),
          _q("I'll have my assistant ___ you the updated schedule shortly.", ["send", "to send", "sent", "sending"], 0, "'have + người + V nguyên mẫu' -> 'send'."),
          _q("How did you get the vendor ___ the rush shipping fee?", ["waive", "to waive", "waived", "waiving"], 1, "'get + người + to-V' -> 'to waive'.")]),

        ("b2-contrast-concession", "B2", "Mệnh đề Nhượng bộ & Tương phản", "Contrast & Concession Clauses", "Ghi điểm Coherence & Cohesion bằng cách nối hai ý trái chiều đúng ngữ pháp.",
         "Although/Even though/Whereas + S + V | Despite/In spite of + Noun/V-ing/the fact that...",
         "Chia làm hai phe rõ rệt: phe Mệnh đề (Although, Though, Even though, While, Whereas) bắt buộc theo sau bởi S + V; phe Cụm từ (Despite, In spite of) chỉ đi với Danh từ hoặc V-ing.",
         "Lỗi nghiêm trọng nhất: viết 'Despite of...' hoặc đặt mệnh đề S+V ngay sau 'Despite' mà thiếu 'the fact that'.",
         [{"en": "Although public transit requires heavy upfront investment, it slashes long-term congestion.", "vi": "Mặc dù giao thông công cộng đòi hỏi vốn đầu tư ban đầu lớn, nó giúp giảm mạnh ùn tắc về lâu dài."},
          {"en": "Despite facing supply bottlenecks, the plant hit its annual target.", "vi": "Bất chấp gặp nút thắt nguồn cung, nhà máy vẫn đạt chỉ tiêu năm."},
          {"en": "Solar capacity surged by 32%, whereas coal output declined steadily.", "vi": "Công suất điện mặt trời vọt lên 32%, trong khi sản lượng than giảm đều."}],
         [_q("___ the rain, over two thousand runners completed the marathon.", ["Although", "Despite", "Even though", "Whereas"], 1, "Theo sau là cụm danh từ 'the rain' -> dùng giới từ 'Despite'."),
          _q("___ electric vehicles emit zero tailpipe carbon, battery sourcing remains challenging.", ["In spite of", "Despite", "While", "Because of"], 2, "Theo sau là một mệnh đề đầy đủ S+V mang nghĩa đối lập -> 'While'."),
          _q("Despite ___ twice, the team refused to abandon the experiment.", ["fail", "failing", "they failed", "to fail"], 1, "Sau 'Despite' dùng V-ing -> 'failing'.")]),

        ("b2-nominalization", "B2", "Danh từ hóa học thuật (Academic Nominalization)", "Nominalization & Word Forms", "Biến câu nói đời thường thành câu văn IELTS Academic Band 8.0 súc tích.",
         "Verb/Adj -> Noun Phrase (e.g., 'People use cars more' -> 'The growing reliance on private vehicles')",
         "Thay vì kể lể bằng chuỗi động từ rời rạc, văn học thuật nén hành động thành cụm danh từ làm chủ ngữ. Điều này giúp bạn dễ dàng ghép với các động từ nguyên nhân - kết quả mạnh như 'leads to, exacerbates, accelerates'.",
         "Đừng lạm dụng danh từ hóa quá mức khiến câu bị nặng nề; chỉ nén ở chủ ngữ hoặc tân ngữ chính.",
         [{"en": "The rapid expansion of remote work has reshaped commercial real estate.", "vi": "Sự mở rộng nhanh chóng của làm việc từ xa đã định hình lại bất động sản thương mại."},
          {"en": "Strict enforcement of safety rules led to a dramatic reduction in injuries.", "vi": "Việc thực thi nghiêm ngặt quy tắc an toàn đã dẫn tới sự sụt giảm mạnh số ca chấn thương."},
          {"en": "Lack of affordable housing contributes to longer daily commutes.", "vi": "Sự thiếu hụt nhà ở vừa túi tiền góp phần làm quãng đường đi làm dài hơn."}],
         [_q("The ___ of clean water infrastructure remains a priority for rural clinics.", ["modernize", "modernization", "modernizing", "modern"], 1, "Sau mạo từ 'The' trước 'of' cần danh từ 'modernization'."),
          _q("Careful ___ of market data prevented a costly product launch.", ["analyze", "analytical", "analysis", "analyzing"], 2, "Sau tính từ 'Careful' cần danh từ 'analysis'."),
          _q("Consumer ___ for biodegradable packaging has climbed sharply.", ["demand", "demanding", "demanded", "to demand"], 0, "Cụm danh từ 'Consumer demand for...' (nhu cầu người tiêu dùng).")],),

        ("b2-complex-linking", "B2", "Liên từ cặp & Quy tắc dấu câu chống Comma Splice", "Correlative Conjunctions & Punctuation", "Sửa dứt điểm lỗi nối 2 câu bằng dấu phẩy và làm chủ cấu trúc song song.",
         "S + V; however, S + V. | Not only... but also... | Both... and... | Neither... nor...",
         "Các trạng từ liên kết (however, therefore, moreover, consequently) KHÔNG phải liên từ đẳng lập! Không bao giờ đặt ', however,' giữa 2 mệnh đề độc lập; hãy dùng dấu chấm hoặc chấm phẩy '; however,'. Với 'Not only... but also...' hay 'Neither... nor...', hai vế phải cùng từ loại (cấu trúc song song).",
         "Lỗi Comma Splice bị trừ nặng điểm GRA trong IELTS Writing.",
         [{"en": "Demand surged in Q4; however, shipping costs stayed manageable.", "vi": "Nhu cầu tăng vọt trong Q4; tuy nhiên, chi phí vận chuyển vẫn trong tầm kiểm soát."},
          {"en": "The platform offers both interactive dictation and live AI pronunciation feedback.", "vi": "Nền tảng cung cấp cả nghe chép chính tả tương tác lẫn phản hồi phát âm AI trực tiếp."},
          {"en": "Neither the regional manager nor the engineers were notified of the delay.", "vi": "Cả quản lý khu vực lẫn các kỹ sư đều không được thông báo về sự chậm trễ."}],
         [_q("The new policy cuts emissions___ it lowers household utility bills.", [", moreover,", "; moreover,", ", therefore", "moreover"], 1, "Nối hai mệnh đề độc lập bằng 'moreover' phải dùng dấu chấm phẩy '; moreover,'."),
          _q("Neither the prototype nor the final blueprints ___ approved yet.", ["was", "has been", "have been", "is"], 2, "Với 'Neither A nor B', động từ chia theo B gần nhất ('the final blueprints' số nhiều) -> 'have been'."),
          _q("The training boosts not only speaking fluency ___ listening accuracy.", ["and also", "but also", "or also", "as well"], 1, "Cặp liên từ cố định: 'not only ... but also ...'.")]),

        # --- C1 (9) ---
        ("c1-participle-clauses", "C1", "Mệnh đề Phân từ rút gọn (V-ing / V-ed / Having V3)", "Participle Clauses", "Rút gọn 2 mệnh đề cùng chủ ngữ thành câu Band 8.0 gọn sắc.",
         "V-ing (Chủ động) | V3/ed (Bị động) | Having + V3 (Xảy ra trước) + , S + V...",
         "Khi hai mệnh đề có CÙNG CHỦ NGỮ, hãy lược bỏ chủ ngữ đầu và biến động từ thành V-ing (nếu chủ động) hoặc V3/ed (nếu bị động). Quy tắc sống còn: chủ ngữ đứng ngay sau dấu phẩy BẮT BUỘC phải là chủ thể thực hiện/chịu tác động của cụm phân từ!",
         "Lỗi Dangling Participle kinh điển: 'Walking into the lab, the server crashed' (Server không thể biết đi bộ!).",
         [{"en": "Having analyzed thousands of essays, the examiners identified three recurring errors.", "vi": "Sau khi phân tích hàng ngàn bài luận, các giám khảo đã chỉ ra ba lỗi lặp lại."},
          {"en": "Located adjacent to the central station, the hub attracts tech talent.", "vi": "Nằm sát cạnh nhà ga trung tâm, trung tâm này thu hút nhiều nhân tài công nghệ."},
          {"en": "Faced with rising energy prices, manufacturers invested in heat recovery.", "vi": "Đối mặt với giá năng lượng tăng, các nhà sản xuất đã đầu tư vào thu hồi nhiệt."}],
         [_q("___ from sustainable timber, the pavilion consumed far less concrete.", ["Constructing", "Constructed", "Having construct", "To constructing"], 1, "'the pavilion' (công trình) được xây dựng -> mang nghĩa bị động dùng V3 'Constructed'.", "Participles"),
          _q("___ all the required modules, Minh felt confident before the mock test.", ["Completing", "Completed", "Having completed", "To complete"], 2, "Nhấn mạnh hành động hoàn thành xong trước rồi mới cảm thấy tự tin -> 'Having completed'.", "Participles"),
          _q("Looking through the telescope, ___.", ["the craters appeared sharp", "she spotted three crisp craters", "the moon seemed closer", "clarity improved instantly"], 1, "Chủ thể hành động 'Looking' phải là người ('she'), tránh lỗi treo chủ ngữ!", "Participles")]),

        ("c1-negative-inversion", "C1", "Đảo ngữ phủ định nhấn mạnh (Not only / Seldom / Hardly)", "Negative Inversion", "Tạo lực nhấn mạnh học thuật đẳng cấp C1 ở câu chủ đề Writing & Speaking.",
         "Not only / Never / Seldom / Rarely / Little + Aux (do/did/have/can/is) + S + V",
         "Khi đưa phó từ mang nghĩa phủ định hoặc hạn chế (Not only, Seldom, Rarely, Never, Hardly... when, No sooner... than, Only after...) lên đầu câu để nhấn mạnh, mệnh đề chính lập tức đảo trợ động từ lên trước chủ ngữ giống câu hỏi.",
         "Bẫy: quên đảo ngữ ở vế CHÍNH khi dùng 'Only after / Only when / Not until' (chỉ đảo ở vế sau, KHÔNG đảo ngay sau Only when).",
         [{"en": "Not only does public transit reduce emissions, but it also saves commuters money.", "vi": "Giao thông công cộng không chỉ giảm khí thải mà còn tiết kiệm tiền cho người đi làm."},
          {"en": "Seldom have policymakers reached consensus so swiftly.", "vi": "Hiếm khi các nhà hoạch định chính sách đạt được đồng thuận nhanh như vậy."},
          {"en": "Only after thorough testing did the engineers release the firmware.", "vi": "Chỉ sau khi kiểm thử kỹ lưỡng, các kỹ sư mới phát hành phần mềm hệ thống."}],
         [_q("Rarely ___ such remarkable consistency across all four skills.", ["we have seen", "have we seen", "we saw", "did we saw"], 1, "'Rarely' đứng đầu câu kích hoạt đảo ngữ -> 'have we seen'."),
          _q("Not until the final quarter ___ profits exceed projections.", ["did", "do", "were", "had been"], 0, "'Not until + mốc thời gian' đứng đầu câu đảo ngữ ở vế chính -> 'did profits exceed'."),
          _q("No sooner had the keynote ended ___ questions flooded the chat.", ["when", "than", "then", "that"], 1, "Cặp cố định: 'No sooner ... than ...' (còn 'Hardly/Scarcely ... when ...').")]),

        ("c1-cleft-sentences", "C1", "Câu chẻ nhấn mạnh (It is... that / What... is)", "Cleft Sentences", "Chiếu đèn spotlight vào đúng từ khóa trọng tâm trong lập luận.",
         "It is/was + [Trọng tâm] + that/who + ... | What + S + V + is/was + ...",
         "Trong IELTS Speaking Part 3 và Writing Task 2, câu chẻ giúp bạn bẻ thẳng trọng tâm sang nguyên nhân cốt lõi hoặc giải pháp thực sự thay vì liệt kê đều đều.",
         "Đừng viết 'What I like it is...' — trong câu chẻ What, không lặp lại tân ngữ 'it'.",
         [{"en": "It is consistent daily exposure, rather than cramming, that builds fluency.", "vi": "Chính việc tiếp xúc đều đặn hàng ngày, chứ không phải học nhồi, mới tạo nên sự trôi chảy."},
          {"en": "What urban planners need most is reliable data on commuter flows.", "vi": "Điều các nhà quy hoạch đô thị cần nhất chính là dữ liệu tin cậy về luồng di chuyển."},
          {"en": "It was only through open-source collaboration that the bug was resolved.", "vi": "Chính nhờ sự hợp tác mã nguồn mở mà lỗi đó mới được khắc phục."}],
         [_q("What sets top speakers apart ___ their natural use of collocations.", ["are", "is", "were", "being"], 1, "Mệnh đề danh ngữ 'What sets...' làm chủ ngữ số ít -> 'is'."),
          _q("It was the strict safety audit ___ prevented a costly recall.", ["what", "who", "that", "where"], 2, "Cấu trúc câu chẻ: It was + danh từ vật + 'that'."),
          _q("What worries local residents ___ the lack of green parks.", ["is", "are", "were", "be"], 0, "Mệnh đề 'What worries...' luôn chia động từ số ít 'is'.")]),

        ("c1-subjunctive-wish", "C1", "Thức Giả định (Subjunctive) & Wish / If only", "Subjunctive & Wish Clauses", "Dùng động từ nguyên mẫu sau recommend/essential và diễn đạt nuối tiếc.",
         "It is essential/vital that + S + (should) + V(nguyên mẫu) | Wish + S + had V3 (quá khứ)",
         "Trong đề xuất giải pháp IELTS Task 2: sau các động từ/tính từ yêu cầu cao (recommend, suggest, insist, vital, imperative) + that, động từ sau chủ ngữ giữ ở dạng NGUYÊN MẪU KHÔNG CHIA ('that the city invest', 'that safety be prioritized').",
         "Lỗi hay gặp: chia '-s' hoặc 'is' trong mệnh đề Subjunctive (sai: 'vital that the government invests').",
         [{"en": "It is imperative that local authorities invest in flood defenses.", "vi": "Việc chính quyền địa phương đầu tư vào hệ thống chống ngập là cấp thiết."},
          {"en": "The committee recommended that the deadline be extended by two weeks.", "vi": "Ủy ban kiến nghị rằng hạn chót cần được gia hạn thêm hai tuần."},
          {"en": "If only we had adopted spaced repetition in our first year of study.", "vi": "Giá như chúng ta đã áp dụng lặp lại ngắt quãng ngay từ năm nhất."}],
         [_q("The safety board insisted that every driver ___ a refresher course.", ["takes", "take", "took", "taking"], 1, "Thức giả định sau 'insist that' dùng động từ nguyên mẫu 'take'."),
          _q("It is vital that all personal data ___ encrypted at rest.", ["is", "are", "be", "was"], 2, "Thức giả định bị động sau 'It is vital that' -> 'be encrypted'."),
          _q("I wish I ___ more attention to connected speech years ago.", ["paid", "had paid", "would pay", "pay"], 1, "Ước nuối tiếc về quá khứ ('years ago') -> dùng 'had paid'.")]),

        ("c1-ellipsis-substitution", "C1", "Tỉnh lược & Thay thế tránh lặp từ (So / Do so / Ones)", "Ellipsis & Substitution", "Giữ câu văn mượt và tránh lặp lại nguyên cụm động từ dài dòng.",
         "...and so + Aux + S | ...do so (thay cả cụm V) | one/ones (thay N) | that/those of",
         "Giám khảo cực thích khi bạn thay cụm 'the percentage of university graduates' bằng 'that of university graduates' hoặc thay 'reduce carbon emissions' bằng 'do so'. Đó là dấu hiệu của Coherence C1!",
         "Nhầm lẫn số ít/số nhiều giữa 'that of' (danh từ số ít/không đếm được) và 'those of' (danh từ số nhiều).",
         [{"en": "Tokyo's rail punctuality far exceeds that of most Western capitals.", "vi": "Độ đúng giờ của đường sắt Tokyo vượt xa hầu hết các thủ đô phương Tây."},
          {"en": "Firms were urged to cut packaging waste, and many chose to do so.", "vi": "Các doanh nghiệp được kêu gọi giảm rác bao bì, và nhiều đơn vị đã chọn làm vậy."},
          {"en": "The salaries of senior engineers outpaced those of entry-level analysts.", "vi": "Mức lương của kỹ sư cao cấp vượt xa mức lương của chuyên viên phân tích mới."}],
         [_q("The cost of solar storage fell below ___ of coal generation in 2024.", ["that", "those", "one", "them"], 0, "Thay thế cho danh từ số ít 'The cost' -> dùng 'that'."),
          _q("Anyone wishing to submit an appeal may ___ within ten business days.", ["do it", "do so", "make so", "be so"], 1, "Thay thế trang trọng cho cụm động từ 'submit an appeal' -> 'do so'."),
          _q("Sales figures in Asia mirrored ___ in Europe during Q2.", ["that", "those", "which", "this"], 1, "Thay thế cho danh từ số nhiều 'Sales figures' -> 'those'.")]),

        ("c1-fronting", "C1", "Đảo vị ngữ & Đưa thành phần lên đầu câu (Fronting)", "Fronting & Thematic Focus", "Tạo nhịp văn uyển chuyển bằng cách đưa cụm giới từ hoặc tính từ lên đầu.",
         "Prep Phrase + V + S (đảo chủ-động hoàn toàn, không dùng do/did) | Adj + as + S + V",
         "Khác với đảo ngữ phủ định, khi đưa cụm nơi chốn lên đầu ('Adjacent to the library stood an old clock tower'), toàn bộ động từ chính nhảy lên trước chủ ngữ (không dùng do/did).",
         "Lưu ý: không đảo khi chủ ngữ là đại từ nhân xưng (sai: 'Here comes he' -> đúng: 'Here he comes').",
         [{"en": "At the heart of the debate lies the tension between privacy and security.", "vi": "Ở trung tâm của cuộc tranh luận nằm ở sự giằng co giữa quyền riêng tư và an ninh."},
          {"en": "Equally alarming was the sharp decline in rural literacy rates.", "vi": "Đáng báo động không kém là sự sụt giảm mạnh tỷ lệ biết chữ ở nông thôn."},
          {"en": "Inside the welcome packet were three vouchers and a campus map.", "vi": "Bên trong túi chào mừng là ba phiếu ưu đãi và một bản đồ khuôn viên."}],
         [_q("Beneath the sleek interface ___ a blazing-fast SQLite FTS5 engine.", ["lie", "lies", "is lying to", "lying"], 1, "Đảo cụm giới từ 'Beneath...'; chủ ngữ số ít 'engine' đứng sau -> 'lies'."),
          _q("Crucial to long-term retention ___ spaced intervals.", ["is", "are", "was", "has"], 1, "Đưa cụm tính từ lên đầu; chủ ngữ số nhiều 'spaced intervals' -> 'are'."),
          _q("Along the riverfront ___ dozens of restored heritage warehouses.", ["stands", "stand", "standing", "is stood"], 1, "Chủ ngữ số nhiều 'dozens of warehouses' -> 'stand'.")]),

        ("c1-prepositional-collocations", "C1", "Cụm động từ & Tính từ đi với Giới từ chuẩn C1", "Advanced Prepositional Collocations", "Chinh phục các cặp giới từ hay bị mất điểm oan trong TOEIC & IELTS.",
         "stem from | attribute A to B | result in vs result from | comply with | susceptible to",
         "Phân biệt cặp sinh tử: 'result IN + Kết quả' (dẫn đến) vs 'result FROM + Nguyên nhân' (bắt nguồn từ). Tương tự: 'consist OF' = 'comprise' (không có of!) = 'be composed OF'.",
         "Bẫy kinh điển: viết 'comprise of' (SAI vì 'comprise' đã chứa nghĩa 'bao gồm').",
         [{"en": "High turnover often stems from unclear career progression.", "vi": "Tỷ lệ nghỉ việc cao thường bắt nguồn từ lộ trình thăng tiến thiếu rõ ràng."},
          {"en": "The training curriculum comprises five integrated bootcamps.", "vi": "Chương trình đào tạo bao gồm năm trại huấn luyện tích hợp."},
          {"en": "Older networks are particularly susceptible to voltage spikes.", "vi": "Các mạng lưới cũ đặc biệt dễ bị tổn thương trước xung điện áp."}],
         [_q("The sudden drop in output resulted ___ a regional power outage.", ["in", "from", "to", "with"], 1, "Theo sau là NGUYÊN NHÂN ('power outage') -> dùng 'resulted from'.", "Prepositions"),
          _q("Analysts attributed the rapid recovery ___ decisive monetary policy.", ["for", "with", "to", "by"], 2, "Cấu trúc cố định: 'attribute A to B' (quy A là do B).", "Prepositions"),
          _q("The committee's report ___ twelve detailed policy recommendations.", ["comprises of", "comprises", "consists", "composed of"], 1, "'comprises' đứng một mình không kèm 'of' (còn consist phải có of).", "Prepositions")]),

        ("c1-complex-noun-phrases", "C1", "Cụm danh từ phức hợp (Pre & Post-Modification)", "Complex Noun Phrases", "Đọc hiểu siêu tốc các tiêu đề báo học thuật và câu dài TOEIC Part 7.",
         "[Adv + Adj + N phụ] + Head Noun + [Prep Phrase / V-ing / V3 / to-V / Relative]",
         "Độc giả thường bị ngợp trước câu học thuật dài vì không tìm ra DANH TỪ CHÍNH (Head Noun). Bí quyết: tìm giới từ đầu tiên (of, in, for, on, with) — danh từ nằm ngay trước giới từ đó thường là hạt nhân của cả cụm!",
         "Khi viết, tránh xếp quá 4 danh từ liền nhau không có giới từ nối khiến người đọc rối.",
         [{"en": "A rapidly expanding network of community-run solar microgrids is transforming rural power.", "vi": "Một mạng lưới đang mở rộng nhanh của các lưới điện mặt trời cộng đồng đang chuyển đổi điện nông thôn."},
          {"en": "Participants enrolled in the forty-day program reported higher confidence.", "vi": "Những học viên ghi danh vào chương trình 40 ngày báo cáo sự tự tin cao hơn."},
          {"en": "The newly introduced legislation governing data brokers takes effect Monday.", "vi": "Đạo luật mới ban hành điều chỉnh các bên môi giới dữ liệu có hiệu lực từ thứ Hai."}],
         [_q("The policy ___ last autumn has already halved plastic bag consumption.", ["implementing", "implemented", "implements", "to implementing"], 1, "Rút gọn bị động sau danh từ 'The policy' -> 'implemented'."),
          _q("A well-designed study ___ sleep deprivation takes years to complete.", ["examine", "examining", "examined", "examines"], 1, "Rút gọn chủ động bổ nghĩa cho 'study' -> 'examining'."),
          _q("Rising costs of raw materials ___ squeezing small manufacturers.", ["is", "are", "was", "has"], 1, "Danh từ chính là 'Rising costs' (số nhiều) đứng trước 'of' -> 'are'.")]),

        ("c1-academic-hedging", "C1", "Ngôn ngữ rào đón học thuật (Hedging & Modality)", "Academic Hedging", "Tránh khẳng định tuyệt đối 100% để đạt tư duy phản biện chuẩn Band 8.0.",
         "appear to | tend to | is likely to | may well | arguably | to a large extent",
         "Trong khoa học và IELTS Task 2, câu khẳng định cực đoan như 'Technology always destroys face-to-face skills' dễ bị coi là thiếu khách quan. Hãy rào đón tinh tế bằng 'tends to', 'may inadvertently', 'appears to'.",
         "Không xếp chồng 2–3 từ rào đón vào cùng 1 cụm khiến câu yếu ớt (sai: 'might possibly perhaps be').",
         [{"en": "Excessive screen exposure tends to fragment sustained attention.", "vi": "Việc tiếp xúc màn hình quá mức có xu hướng làm phân mảnh sự chú ý bền vững."},
          {"en": "Subsidizing public transit is likely to yield greater equity than road widening.", "vi": "Trợ giá giao thông công cộng nhiều khả năng mang lại công bằng cao hơn mở rộng đường."},
          {"en": "This shift may well accelerate over the coming decade.", "vi": "Sự dịch chuyển này rất có thể sẽ tăng tốc trong thập kỷ tới."}],
         [_q("Early bilingualism ___ to enhance executive control in young learners.", ["appears", "is appear", "appearing", "appear"], 0, "Cấu trúc Hedging với chủ ngữ không đếm được -> 'appears to'."),
          _q("Automated tools can ___ alleviate repetitive administrative workloads.", ["substantially", "always never", "completely", "impossible"], 0, "Trạng từ định lượng chính xác vừa phải 'substantially' hợp văn phong học thuật."),
          _q("Stricter zoning laws are ___ to curb unchecked urban sprawl.", ["likely", "probably", "possibly", "perhaps"], 0, "Chỉ có tính từ 'likely' mới đi được theo cấu trúc 'are likely to + V'.")]),

        # --- C2 (9) ---
        ("c2-conditional-inversion", "C2", "Đảo ngữ Câu điều kiện (Were / Had / Should)", "Conditional Inversion", "Loại bỏ chữ 'If' để tạo câu điều kiện sang trọng bậc nhất C2.",
         "Should + S + V (Loại 1) | Were + S + to V / N (Loại 2) | Had + S + V3 (Loại 3)",
         "Trong văn bản pháp lý, thư trang trọng TOEIC và bài luận IELTS Band 8.5+, bỏ 'If' và đảo Should / Were / Had lên đầu câu giúp câu sắc gọn và đầy uy lực.",
         "Khi viết phủ định trong đảo ngữ điều kiện, KHÔNG viết tắt 'Hadn't I' hay 'Weren't it' -> phải tách: 'Were it not for...', 'Had he not acted...'.",
         [{"en": "Were governments to subsidize rail fares further, commuter traffic would plunge.", "vi": "Nếu chính phủ trợ giá vé tàu thêm nữa, lưu lượng xe cá nhân sẽ lao dốc."},
          {"en": "Had it not been for automated backups, the clinic would have lost patient records.", "vi": "Nếu không nhờ sao lưu tự động, phòng khám đã mất hồ sơ bệnh nhân."},
          {"en": "Should you require further clarification, please contact our compliance desk.", "vi": "Nếu quý vị cần làm rõ thêm, vui lòng liên hệ bộ phận tuân thủ của chúng tôi."}],
         [_q("___ the rescue team arrived ten minutes later, the bridge would have collapsed.", ["If", "Had", "Were", "Should"], 1, "Đảo ngữ điều kiện loại 3 bỏ 'If' -> 'Had + S + V3'."),
          _q("___ it not for strict emission caps, coastal air quality would deteriorate rapidly.", ["Was", "Were", "Had", "Should"], 1, "Cấu trúc cố định giả định hiện tại: 'Were it not for + N'."),
          _q("___ you need to reschedule the briefing, notify reception by Tuesday.", ["Were", "Had", "Should", "Would"], 2, "Đảo ngữ điều kiện loại 1 trang trọng -> 'Should you need...'")]),

        ("c2-no-matter-whatever", "C2", "Mệnh đề Nhượng bộ phổ quát (No matter / Whatever)", "Universal Concessive Clauses", "Khẳng định nguyên tắc bất biến dù điều kiện thay đổi thế nào.",
         "No matter + Wh- + S + V | Wh-ever (However/Whatever/Whoever) + Adj/S + V",
         "Chú ý 'However + Adj/Adv + S + V' (Dù ... đến đâu đi nữa) khác hoàn toàn với 'However, ...' mang nghĩa 'Tuy nhiên'. Tương tự: 'Whatever challenges may arise...'.",
         "Lỗi hay gặp: viết 'No matter how much hard he tries' (thừa 'much' trước tính/trạng từ 'hard').",
         [{"en": "However sophisticated AI tools become, human critical judgment remains irreplaceable.", "vi": "Dù công cụ AI có tinh vi đến đâu, tư duy phản biện của con người vẫn không thể thay thế."},
          {"en": "No matter how tight the schedule is, never skip regression testing.", "vi": "Dù lịch trình có gấp gáp thế nào, đừng bao giờ bỏ qua kiểm thử hồi quy."},
          {"en": "Whichever pathway learners choose, daily consistency determines mastery.", "vi": "Dù người học chọn lộ trình nào, sự kiên trì hàng ngày mới quyết định độ thành thạo."}],
         [_q("___ convincing the statistics appear, correlation never proves causation.", ["Whatever", "However", "Although", "No matter what"], 1, "Đứng trước tính từ 'convincing' mang nghĩa 'dù ... đến đâu' -> dùng 'However'."),
          _q("___ happens during negotiations, maintain a calm and factual tone.", ["However", "Whatever", "No matter how", "Whichever"], 1, "Làm chủ ngữ cho động từ 'happens' -> dùng 'Whatever'."),
          _q("No matter ___ complex the passage looks, break it down paragraph by paragraph.", ["what", "which", "how", "who"], 2, "Trước tính từ 'complex' dùng 'No matter how'.")]),

        ("c2-as-though-concession", "C2", "Đảo vị ngữ nhượng bộ với As / Though", "Inverted Concession (Adj + as/though + S + V)", "Mẫu câu C2 cô đọng thay thế cho Although với sức nặng tu từ cao.",
         "Adj / Adv / Bare Verb + as/though + S + V, ...",
         "Đưa trực tiếp tính từ, trạng từ hoặc thậm chí động từ nguyên mẫu lên ngay đầu câu trước 'as' hoặc 'though' để tạo nhịp đối lập cực đẹp.",
         "Không đặt 'although' ở vị trí giữa sau tính từ (sai: 'Hard although he worked' -> chỉ dùng 'as' hoặc 'though').",
         [{"en": "Ambitious though the proposal was, investors backed it unanimously.", "vi": "Dù bản đề xuất rất tham vọng, các nhà đầu tư vẫn nhất trí ủng hộ."},
          {"en": "Try as they might, rival firms could not replicate the battery density.", "vi": "Dù có cố gắng thế nào, các hãng đối thủ vẫn không thể sao chép mật độ pin đó."},
          {"en": "Impressive as the headline growth looks, underlying debt remains elevated.", "vi": "Dù tốc độ tăng trưởng bề nổi trông ấn tượng, nợ ngầm vẫn ở mức cao."}],
         [_q("Exhausting ___ the sprint was, the team delivered every feature on schedule.", ["although", "as", "despite", "while"], 1, "Cấu trúc đảo tính từ nhượng bộ: Adj + 'as/though' + S + V."),
          _q("___ as the engineers tried, the legacy module resisted optimization.", ["Try", "Tried", "Trying", "To try"], 0, "Cấu trúc cố định với động từ: 'Try as S + V' (nguyên mẫu)."),
          _q("___ though the rent appeared, proximity to clients justified the lease.", ["High", "Height", "Highly", "Higher"], 0, "Sau 'appeared' là tính từ bổ ngữ -> đưa tính từ gốc 'High' lên đầu.")]),

        ("c2-absolute-constructions", "C2", "Cấu trúc Tuyệt đối (Absolute Participial Constructions)", "Absolute Constructions", "Gắn hai chủ ngữ KHÁC NHAU trong cùng 1 câu rút gọn đẳng cấp C2.",
         "Noun + V-ing / V3 / Adj / Prep Phrase, Main Clause (S2 + V)",
         "Ở B2/C1, phân từ rút gọn bắt buộc hai vế phải chung chủ ngữ. Ở C2, khi muốn rút gọn một vế có CHỦ NGỮ RIÊNG, bạn giữ lại danh từ chủ ngữ riêng đó ngay trước V-ing/V3 (hoặc thêm 'With + Noun + V-ing/V3').",
         "Đừng nhầm với lỗi Dangling Participle: miễn là bạn giữ nguyên danh từ chủ ngữ riêng trước V-ing/V3 thì câu hoàn toàn chuẩn mực.",
         [{"en": "All permits having been secured, construction began ahead of schedule.", "vi": "Khi mọi giấy phép đã được phê duyệt xong, công trình khởi công trước tiến độ."},
          {"en": "With global temperatures climbing steadily, grid resilience has become urgent.", "vi": "Với nhiệt độ toàn cầu tăng đều, khả năng chống chịu của lưới điện trở nên cấp bách."},
          {"en": "The briefing over, department heads returned to their regional hubs.", "vi": "Buổi họp ngắn kết thúc, trưởng các bộ phận quay trở về trung tâm khu vực."}],
         [_q("Weather ___, the outdoor acoustic concert will proceed at 7 p.m.", ["permits", "permitting", "permitted", "to permit"], 1, "Thành ngữ cấu trúc tuyệt đối chủ động: 'Weather permitting'."),
          _q("With housing costs ___ faster than wages, first-time buyers face steep hurdles.", ["rise", "rising", "risen", "to rise"], 1, "'With + N + V-ing' mang nghĩa chủ động đang diễn ra -> 'rising'."),
          _q("The final inspection ___, the vessel received clearance to sail.", ["completing", "completed", "complete to", "has completed"], 1, "'The final inspection' được hoàn tất (bị động) -> dùng V3 'completed'.")]),

        ("c2-double-comparatives", "C2", "So sánh kép & Cấu trúc tương quan (The more..., the more...)", "Double & Correlative Comparatives", "Diễn tả mối quan hệ tỷ lệ thuận/nghịch đầy tính thuyết phục.",
         "The + comparative (+ S + V), the + comparative (+ S + V)",
         "Cặp 'The + so sánh hơn..., the + so sánh hơn...' diễn tả nhân-quả tức thì cực kỳ gọn. Lưu ý động từ đôi khi có thể lược bỏ nếu nghĩa đã hiển nhiên ('The sooner, the better').",
         "Lỗi hay gặp: quên chữ 'the' ở một trong hai vế, hoặc không đưa danh từ đi kèm lên ngay sau 'the more'.",
         [{"en": "The earlier children encounter diverse vocabulary, the stronger their reading fluency becomes.", "vi": "Trẻ tiếp xúc từ vựng đa dạng càng sớm, độ trôi chảy khi đọc càng vững chắc."},
          {"en": "The more transparent an AI grading system is, the greater trust learners place in it.", "vi": "Hệ thống chấm AI càng minh bạch, người học càng đặt nhiều niềm tin vào nó."},
          {"en": "The less friction users face at checkout, the higher conversion rates climb.", "vi": "Người dùng càng gặp ít ma sát khi thanh toán, tỷ lệ chuyển đổi càng tăng cao."}],
         [_q("The more carefully you proofread your essay, ___ careless slips will remain.", ["the fewer", "fewer", "the less", "the little"], 0, "'careless slips' đếm được số nhiều -> dùng 'the fewer'."),
          _q("The closer the deadline grew, ___ the engineering team worked.", ["harder", "the harder", "the hardest", "more hard"], 1, "Cấu trúc so sánh kép bắt buộc có 'the' -> 'the harder'."),
          _q("The higher the resolution, ___ bandwidth the stream consumes.", ["the more", "more", "the most", "the much"], 0, "'bandwidth' không đếm được -> 'the more bandwidth'.")]),

        ("c2-register-shifting", "C2", "Chuyển đổi Văn phong (Colloquial -> Band 8.5 Academic)", "Register Shifting & Precision", "Biết cách nâng cấp từ vựng theo đúng ngữ cảnh: Speaking tự nhiên vs Writing hàn lâm.",
         "Speaking: idiomatic & crisp | Academic Writing: precise Latinate verbs & collocations",
         "Không phải cứ từ dài là hay! IELTS Speaking chuộng phrasal verbs và idioms tự nhiên ('wind down', 'hit it off'), trong khi Academic Writing chuộng động từ học thuật chính xác ('mitigate', 'exacerbate', 'allocate').",
         "Tránh mang từ lóng vào Task 2 hoặc mang văn phong cứng nhắc ('aforementioned', 'heretofore') vào Speaking.",
         [{"en": "Informal: 'Get rid of old rules' -> Academic: 'Eliminate outdated regulations.'", "vi": "Thân mật -> Học thuật: Loại bỏ các quy định lỗi thời."},
          {"en": "Informal: 'A lot of people think' -> Academic: 'A substantial body of opinion holds that.'", "vi": "Nâng cấp mở đoạn lập luận không bị rập khuôn."},
          {"en": "Speaking natural: 'To unwind after work, I usually go for a brisk walk.'", "vi": "Speaking tự nhiên: dùng 'unwind' và 'brisk walk' rất bản xứ."}],
         [_q("Which replacement best elevates 'make air pollution worse' in IELTS Task 2?", ["make bad air", "exacerbate air pollution", "do pollution bad", "delve into air"], 1, "'exacerbate' là collocation chuẩn xác thay thế 'make ... worse'."),
          _q("Which phrase fits IELTS Speaking Part 1 most naturally?", ["Heretofore I reside in Hanoi.", "I'm based in Hanoi, which is super lively.", "In today's fast-paced world, Hanoi is good.", "Thus, Hanoi is my habitation."], 1, "'I'm based in...' vừa tự nhiên vừa giàu từ vựng bản xứ."),
          _q("Replace 'find out why it happened' with the most precise academic verb:", ["investigate the root cause", "look at things", "check stuff out", "see into the matter"], 0, "'investigate the root cause' chính xác và học thuật nhất.")]),

        ("c2-appositives-markers", "C2", "Ngữ đồng vị & Từ nối tinh tế (Appositives & Discourse Markers)", "Appositives & Nuanced Discourse Markers", "Nén định nghĩa và ví dụ vào giữa câu bằng ngữ đồng vị sắc nét.",
         "Subject, [Noun Phrase định nghĩa], + Verb | Notwithstanding / By contrast / To put it simply",
         "Ngữ đồng vị (Appositive) đặt một cụm danh từ giữa hai dấu phẩy hoặc gạch nối dài (em-dash) để giải thích thuật ngữ ngay lập tức mà không cần viết thêm câu phụ rườm rà.",
         "Nhớ đóng đủ cả 2 dấu phẩy (hoặc 2 dấu gạch nối) khi chèn ngữ đồng vị vào giữa câu.",
         [{"en": "FSRS, a modern spaced-repetition algorithm, schedules reviews right before memory decay.", "vi": "FSRS, một thuật toán lặp lại ngắt quãng hiện đại, lên lịch ôn ngay trước khi trí nhớ suy giảm."},
          {"en": "Notwithstanding initial skepticism, the pilot program cut dropout rates by 30%.", "vi": "Bất chấp sự hoài nghi ban đầu, chương trình thí điểm đã giảm 30% tỷ lệ bỏ cuộc."},
          {"en": "High-speed rail—once deemed prohibitively expensive—now links four industrial provinces.", "vi": "Đường sắt cao tốc—từng bị cho là quá đắt đỏ—nay kết nối bốn tỉnh công nghiệp."}],
         [_q("Biophilic design, ___ integrating greenery into architecture, lowers workplace stress.", ["an approach", "is an approach", "which approach", "approaching"], 0, "Cụm danh từ đồng vị đặt giữa 2 dấu phẩy không chứa động từ chia thì -> 'an approach'."),
          _q("___ minor supply hiccups, quarterly deliveries exceeded expectations.", ["Although", "Notwithstanding", "Whereas", "However"], 1, "'Notwithstanding + Noun phrase' mang nghĩa trang trọng bằng 'Despite'."),
          _q("Dr. Tran, ___ of the telecom institute, chaired the morning panel.", ["the director", "is the director", "directed", "who director"], 0, "Ngữ đồng vị chỉ chức danh: 'Dr. Tran, the director of...'")]),

        ("c2-nuanced-aspect", "C2", "Thì tinh tế & Tương lai trong quá khứ (Was to have V3)", "Nuanced Aspect & Future-in-the-Past", "Diễn đạt kế hoạch từng được định sẵn trong quá khứ nhưng bất thành hoặc sắp xảy ra.",
         "was/were to + V (đã định sẵn) | was/were to have V3 (đã định làm nhưng thực tế KHÔNG thành) | on the verge of + V-ing",
         "Mẫu 'was to have V3' cực kỳ đắt giá khi đọc hiểu báo chí hoặc lịch sử trong IELTS Reading: nó báo ngay cho bạn biết kế hoạch đó ĐÃ BỊ HỦY hoặc KHÔNG THÀNH HIỆN THỰC.",
         "Phân biệt 'was to V' (sau này thực sự xảy ra như định mệnh) với 'was to have V3' (lẽ ra diễn ra nhưng bị hủy).",
         [{"en": "The summit was to have opened in May, yet travel restrictions delayed it.", "vi": "Hội nghị lẽ ra đã khai mạc vào tháng Năm, nhưng hạn chế đi lại đã làm trì hoãn."},
          {"en": "Little did she know that this prototype was to transform the entire industry.", "vi": "Cô ấy đâu ngờ rằng nguyên mẫu này sau này sẽ làm thay đổi cả ngành công nghiệp."},
          {"en": "The startup was on the verge of signing when a rival bid arrived.", "vi": "Công ty khởi nghiệp đang chuẩn bị đặt bút ký thì một lời chào mua từ đối thủ xuất hiện."}],
         [_q("The metro line ___ in 2021, though pandemic disruptions pushed it back.", ["was to have opened", "opened", "will open", "has been opening"], 0, "Kế hoạch quá khứ bị trì hoãn không thành đúng hạn -> 'was to have opened'."),
          _q("Researchers are on the ___ of commercializing solid-state batteries.", ["edge to", "verge", "point to", "brink to"], 1, "Cụm cố định: 'on the verge/brink of + V-ing'."),
          _q("When he joined in 2010, nobody knew he ___ become CEO a decade later.", ["is to", "was to", "will", "had to be"], 1, "Tương lai nhìn từ mốc quá khứ đã thành sự thật -> 'was to'.")]),

        ("c2-parallelism-economy", "C2", "Cấu trúc Song song & Cô đọng Tu từ (Parallelism)", "Stylistic Parallelism & Economy", "Đánh bóng câu văn mượt mà bằng nhịp điệu ngữ pháp đối xứng chuẩn chuyên gia.",
         "A, B, and C phải đồng dạng ngữ pháp (all Nouns / all V-ing / all to-V / all Clauses)",
         "Bộ não người đọc xử lý thông tin nhanh gấp đôi khi các ý liệt kê chia cùng một dạng ngữ pháp. Ngoài ra, loại bỏ từ thừa ('in order to' -> 'to'; 'due to the fact that' -> 'because') giúp văn phong sắc bén tuyệt đối.",
         "Lỗi hay gặp: trộn lẫn danh từ với mệnh đề hoặc V-ing với to-V trong cùng chuỗi liệt kê.",
         [{"en": "Effective preparation demands clear goals, disciplined practice, and honest feedback.", "vi": "Sự chuẩn bị hiệu quả đòi hỏi mục tiêu rõ ràng, luyện tập kỷ luật và phản hồi trung thực."},
          {"en": "The software streamlines invoicing, tracks shipments, and flags anomalies automatically.", "vi": "Phần mềm tinh giản hóa đơn, theo dõi vận chuyển và tự động gắn cờ bất thường."},
          {"en": "Rather than complaining about errors, analyze their root causes.", "vi": "Thay vì phàn nàn về lỗi sai, hãy phân tích nguyên nhân gốc rễ của chúng."}],
         [_q("The workshop taught participants how to brainstorm, draft outlines, and ___.", ["polishing essays", "polish essays", "to polishing essays", "essay polish"], 1, "Song song với 'brainstorm' và 'draft' sau 'how to' -> dùng nguyên mẫu 'polish essays'."),
          _q("Success depends on setting priorities, managing time, and ___ consistent.", ["stay", "staying", "to stay", "stayed"], 1, "Song song với 'setting' và 'managing' sau giới từ 'on' -> 'staying'."),
          _q("Which version demonstrates the cleanest rhetorical economy?", ["In light of the fact that costs rose, we paused.", "Because costs rose, we paused.", "Due to the reason of rising costs, we paused.", "Owing to the fact costs were rising, we paused."], 1, "'Because costs rose, we paused.' súc tích, chính xác và không rườm rà.")]),
    ]

    for idx, (slug, cefr, title_vi, title_en, summary_vi, formula, exp_vi, traps_vi, examples, exercises) in enumerate(modules, start=1):
        conn.execute(
            """
            INSERT INTO grammar_modules
            (slug, cefr, order_num, title_vi, title_en, summary_vi, formula, explanation_vi, traps_vi, examples_json, exercises_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                cefr = excluded.cefr,
                order_num = excluded.order_num,
                title_vi = excluded.title_vi,
                title_en = excluded.title_en,
                summary_vi = excluded.summary_vi,
                formula = excluded.formula,
                explanation_vi = excluded.explanation_vi,
                traps_vi = excluded.traps_vi,
                examples_json = excluded.examples_json,
                exercises_json = excluded.exercises_json
            """,
            (
                slug,
                cefr,
                idx,
                title_vi,
                title_en,
                summary_vi,
                formula,
                exp_vi,
                traps_vi,
                json.dumps(examples, ensure_ascii=False),
                json.dumps(exercises, ensure_ascii=False),
            ),
        )
    conn.commit()
    print(f"[Grammar] Seeded {len(modules)} A1-C2 modules.")



def _infer_reading_tag(q: dict[str, Any]) -> str:
    qtype = str(q.get("type", "")).lower()
    prompt = str(q.get("prompt", "")).lower()
    if qtype == "tfng":
        return "T/F/NG Logic"
    if qtype == "summary":
        return "Paraphrase"
    if "infer" in prompt or "suggest" in prompt or "attitude" in prompt or "purpose" in prompt:
        return "Reading Inference"
    return "Paraphrase"


def seed_exam_sets_and_weak_topics(conn: sqlite3.Connection) -> None:
    weak_defs = [
        ("Tenses", "Thì động từ & Hòa hợp thì"),
        ("Prepositions", "Giới từ & Cụm giới từ"),
        ("Reading Inference", "Suy luận ngữ cảnh Đọc hiểu"),
        ("T/F/NG Logic", "Bẫy True / False / Not Given"),
        ("Paraphrase", "Nhận diện Paraphrase đồng nghĩa"),
        ("Listening Distractors", "Bẫy tự sửa & Nhiễu thông tin Nghe"),
        ("Business Vocab", "Từ vựng Thương mại & Công sở TOEIC"),
        ("Cohesion", "Liên kết mạch văn & Từ nối"),
        ("Participles", "Mệnh đề phân từ & Rút gọn"),
    ]
    for tag, label_vi in weak_defs:
        conn.execute(
            """
            INSERT INTO weak_topics(tag, label_vi, miss_count, total_attempts)
            VALUES (?, ?, 0, 0)
            ON CONFLICT(tag) DO UPDATE SET label_vi = excluded.label_vi
            """,
            (tag, label_vi),
        )

    exam_rows: list[tuple[str, str, str, str, str, int, str, dict[str, Any], list[dict[str, Any]]]] = []

    # 1. IELTS Reading (4 sets from aether_omni.db)
    if SOURCE_AETHER_DB.exists():
        sconn = sqlite3.connect(str(SOURCE_AETHER_DB))
        sconn.row_factory = sqlite3.Row
        rps = sconn.execute("SELECT * FROM reading_passages ORDER BY id ASC LIMIT 4").fetchall()
        for r in rps:
            raw_paras = json.loads(r["paragraphs_json"] or "[]")
            paras = []
            evid_to_pid: dict[str, str] = {}
            for p_idx, p in enumerate(raw_paras):
                pid = p.get("id") or f"p{p_idx + 1}"
                raw_html = p.get("html") or p.get("text") or ""
                for m_ev in re.finditer(r'data-evidence=["\']([^"\']+)["\']', raw_html):
                    evid_to_pid[m_ev.group(1)] = pid
                clean_txt = html.unescape(re.sub(r"<[^>]+>", "", raw_html)).strip()
                paras.append({"id": pid, "label": p.get("label", f"P{p_idx + 1}"), "text": clean_txt})
            qs = json.loads(r["questions_json"] or "[]")
            paraphrases = json.loads(r["paraphrases_json"] or "[]")
            for q in qs:
                q["topic_tag"] = _infer_reading_tag(q)
                if q.get("evidence_id") in evid_to_pid:
                    q["evidence_id"] = evid_to_pid[q["evidence_id"]]
            exam_rows.append((
                f"ielts-reading-{r['id']}",
                "IELTS",
                "Reading",
                f"IELTS Reading {r['id']}: {r['title']}",
                f"Chủ đề: {r['topic']} • T/F/NG, Summary & Locate Evidence",
                20,
                f"Band {r['difficulty_band']}",
                {"title": r["title"], "topic": r["topic"], "paragraphs": paras, "paraphrases": paraphrases},
                qs,
            ))

        # IELTS Writing (2 Task 1 + 2 Task 2 from writing_forecast)
        wfs = sconn.execute(
            """
            SELECT * FROM writing_forecast
            WHERE id IN (1, 2, 13, 14)
            ORDER BY id ASC
            """
        ).fetchall()
        if len(wfs) < 4:
            wfs = sconn.execute("SELECT * FROM writing_forecast ORDER BY id ASC LIMIT 4").fetchall()
        for idx, wf in enumerate(wfs, start=1):
            chart_spec = json.loads(wf["chart_spec_json"] or "{}")
            if isinstance(chart_spec, dict) and isinstance(chart_spec.get("series"), list):
                for ser in chart_spec["series"]:
                    if "data" not in ser and "values" in ser:
                        ser["data"] = ser["values"]
            outline_raw = json.loads(wf["outline_vi_json"] or "[]")
            outline_str = "\n".join(f"• {x}" for x in outline_raw) if isinstance(outline_raw, list) else str(outline_raw)
            vocab = json.loads(wf["vocab_json"] or "[]")
            t_label = "Task 1" if wf["task_type"] == "task1" else "Task 2"
            exam_rows.append((
                f"ielts-writing-{wf['id']}",
                "IELTS",
                "Writing",
                f"IELTS Writing {t_label}: {wf['chart_or_essay_type']} ({wf['topic_tag']})",
                wf["prompt_vi"],
                20 if wf["task_type"] == "task1" else 40,
                "Band 7.5+ Target",
                {
                    "task_type": wf["task_type"],
                    "prompt": wf["prompt_en"],
                    "prompt_en": wf["prompt_en"],
                    "prompt_vi": wf["prompt_vi"],
                    "chart_spec": chart_spec,
                    "outline_vi": outline_str,
                    "model_essay": wf["model_essay_en"],
                    "vocab": vocab,
                    "topic_tag": "Cohesion" if wf["task_type"] == "task2" else "Paraphrase",
                },
                [],
            ))

        # IELTS Speaking (Part 1, Part 2, Part 3 from speaking_forecast)
        sfs = []
        for p in ("Part 1", "Part 2", "Part 3"):
            row = sconn.execute("SELECT * FROM speaking_forecast WHERE part = ? ORDER BY id ASC LIMIT 1", (p,)).fetchone()
            if row:
                sfs.append(row)
        for sf in sfs:
            prompts = json.loads(sf["prompt_json"] or "[]")
            prompt_str = "\n".join(f"• {q}" for q in prompts) if isinstance(prompts, list) else str(prompts)
            vocab = json.loads(sf["vocab_json"] or "[]")
            slug_p = sf["part"].lower().replace(" ", "")
            exam_rows.append((
                f"ielts-speaking-{slug_p}-{sf['id']}",
                "IELTS",
                "Speaking",
                f"IELTS Speaking {sf['part']}: {sf['topic_en']}",
                f"{sf['topic_vi']} • Chiến thuật: {sf['chameleon_group']}",
                12,
                "Band 7.5–8.0",
                {
                    "part": sf["part"],
                    "category": sf["category"],
                    "topic_en": sf["topic_en"],
                    "prompt": f"{sf['topic_en']}\n\n{prompt_str}\n\nChiến thuật ({sf['chameleon_group']}): {sf['chameleon_guide_vi']}",
                    "prompts": prompts,
                    "chameleon_guide_vi": sf["chameleon_guide_vi"],
                    "model_answer": sf["model_answer_en"],
                    "vocab": vocab,
                },
                [],
            ))
        sconn.close()

    # 2. IELTS Listening (3 Full-Section Authentic Sets)
    ielts_listening_sets = [
        (
            "ielts-listening-s1-housing",
            "IELTS",
            "Listening",
            "IELTS Listening Section 1: Campus Accommodation Inquiry",
            "Nghe bẫy tự sửa thông tin, số điện thoại, ngày dọn vào & lệ phí",
            15,
            "Band 6.5–7.5",
            {
                "accent": "UK",
                "context_vi": "Cuộc gọi giữa sinh viên quốc tế (Linh) và nhân viên văn phòng nhà ở (Mr. Davies). Chú ý các bẫy tự sửa (self-correction).",
                "segments": [
                    {"speaker": "Mr. Davies", "rate": 0.96, "text": "Good morning, University Housing Office, David speaking. How can I help?", "xray": "Goo(d) morning, University Housing‿Office..."},
                    {"speaker": "Linh", "rate": 1.0, "text": "Hi! I'm starting my master's degree in September and I'd like to book a single studio near the engineering campus.", "xray": "I'd li(ke) to book‿a single studio..."},
                    {"speaker": "Mr. Davies", "rate": 0.96, "text": "Certainly. Let me pull up Maple Hall. Wait—actually Maple Hall is being renovated this autumn, so our nearest available block is Cedar Residence on Oakwood Lane.", "xray": "Wai(t)—actually Maple Hall is being renovated..."},
                    {"speaker": "Linh", "rate": 1.0, "text": "Cedar Residence sounds great. How much is the weekly rent?", "xray": "Cedar Residence soun(d)s great."},
                    {"speaker": "Mr. Davies", "rate": 0.95, "text": "Standard rooms were 165 pounds last term, though for this September a self-contained studio is 185 pounds per week, including heating and fiber Wi-Fi.", "xray": "185 poun(d)s per week, including‿heating..."},
                    {"speaker": "Linh", "rate": 1.0, "text": "And when does the contract start? Is it September 12th?", "xray": "when does the contrac(t) start?"},
                    {"speaker": "Mr. Davies", "rate": 0.95, "text": "Orientation begins on the 12th, but keys are released earlier on September 9th. Also, remember to pay a refundable deposit of 350 pounds before August 20th.", "xray": "keys‿are released‿earlier on September 9th."},
                    {"speaker": "Linh", "rate": 1.0, "text": "Got it. Could I spell my surname so you can reserve it? It's Nguyen—N-G-U-Y-E-N—and my reference code is H-K-4-9-2.", "xray": "reference code‿is HK492."},
                ],
            },
            [
                {"id": "q1", "type": "fill", "prompt": "Name of available residence block: ________ Residence", "options": [], "answer": "Cedar", "topic_tag": "Listening Distractors", "explanation_vi": "Bẫy tự sửa: Maple Hall đang sửa chữa -> chốt là Cedar Residence."},
                {"id": "q2", "type": "fill", "prompt": "Street name: Oakwood ________", "options": [], "answer": "Lane", "topic_tag": "Prepositions", "explanation_vi": "Địa chỉ đọc rõ 'on Oakwood Lane'."},
                {"id": "q3", "type": "mcq", "prompt": "What is the weekly rent for the studio this September?", "options": ["£165", "£180", "£185", "£350"], "answer": "£185", "topic_tag": "Listening Distractors", "explanation_vi": "£165 là giá kỳ trước; giá hiện tại cho studio là £185/tuần."},
                {"id": "q4", "type": "mcq", "prompt": "Which utilities are included in the weekly rent?", "options": ["Electricity only", "Heating and fiber Wi-Fi", "Laundry and parking", "Meal vouchers"], "answer": "Heating and fiber Wi-Fi", "topic_tag": "Paraphrase", "explanation_vi": "Mr. Davies nói 'including heating and fiber Wi-Fi'."},
                {"id": "q5", "type": "fill", "prompt": "Key collection date: September ________ (write number + th)", "options": [], "answer": "9th", "topic_tag": "Listening Distractors", "explanation_vi": "12th là ngày Orientation; ngày nhận chìa khóa sớm hơn là September 9th."},
                {"id": "q6", "type": "fill", "prompt": "Refundable security deposit (£): ________", "options": [], "answer": "350", "topic_tag": "Listening Distractors", "explanation_vi": "'refundable deposit of 350 pounds'."},
            ],
        ),
        (
            "ielts-listening-s2-museum",
            "IELTS",
            "Listening",
            "IELTS Listening Section 2: Maritime Science Museum Orientation",
            "Nghe định hướng không gian, thay đổi lịch trình & từ đồng nghĩa chỉ vị trí",
            15,
            "Band 7.0+",
            {
                "accent": "AU",
                "context_vi": "Hướng dẫn viên giới thiệu sơ đồ và hoạt động mới tại Bảo tàng Hàng hải Quốc gia.",
                "segments": [
                    {"speaker": "Guide", "rate": 0.97, "text": "Welcome everyone to the Maritime Science Museum. Before you explore, let me update two items on your printed map.", "xray": "Welcome‿everyone to the Maritime Science Museum."},
                    {"speaker": "Guide", "rate": 0.97, "text": "First, the historic submarine dock outside is closed for hull repainting until Friday, so today's harbor tour leaves from the East Pier instead.", "xray": "leaves from the Eas(t) Pier instead."},
                    {"speaker": "Guide", "rate": 0.96, "text": "Inside the main atrium, directly opposite the ticket desk, you will find our brand-new Chronometer Gallery showcasing 18th-century marine clocks.", "xray": "directly‿opposite the ticket desk..."},
                    {"speaker": "Guide", "rate": 0.96, "text": "If you need coffee, skip the ground-floor kiosk—it only sells bottled water today. Take the spiral staircase to the rooftop café overlooking the bay.", "xray": "overlooking the bay."},
                    {"speaker": "Guide", "rate": 0.96, "text": "Finally, our 3D ocean simulation begins at 2:15 p.m., though visitors should queue by 2:00 p.m. to secure headset gear.", "xray": "begins‿at 2:15 p.m."},
                ],
            },
            [
                {"id": "q1", "type": "mcq", "prompt": "Why is the historic submarine dock closed?", "options": ["Staff shortage", "Hull repainting", "Storm damage", "Private filming"], "answer": "Hull repainting", "topic_tag": "Paraphrase", "explanation_vi": "Đoạn băng nêu rõ 'closed for hull repainting until Friday'."},
                {"id": "q2", "type": "fill", "prompt": "Where does today's harbor tour depart from? The ________ Pier", "options": [], "answer": "East", "topic_tag": "Listening Distractors", "explanation_vi": "Chuyển hướng từ bến tàu ngầm sang 'East Pier'."},
                {"id": "q3", "type": "mcq", "prompt": "Where is the new Chronometer Gallery located?", "options": ["Behind the rooftop café", "Opposite the ticket desk", "Next to the East Pier", "Under the spiral staircase"], "answer": "Opposite the ticket desk", "topic_tag": "Prepositions", "explanation_vi": "Hướng dẫn viên chỉ vị trí: 'directly opposite the ticket desk'."},
                {"id": "q4", "type": "mcq", "prompt": "What is currently available at the ground-floor kiosk?", "options": ["Fresh espresso", "Sandwiches", "Bottled water only", "Souvenir maps"], "answer": "Bottled water only", "topic_tag": "Listening Distractors", "explanation_vi": "Bẫy chọn café: quầy tầng trệt chỉ bán nước đóng chai ('only sells bottled water')."},
                {"id": "q5", "type": "fill", "prompt": "Time visitors should queue for the 3D ocean simulation: ________ p.m.", "options": [], "answer": "2:00", "topic_tag": "Listening Distractors", "explanation_vi": "2:15 là giờ chiếu, nhưng phải xếp hàng trước lúc 2:00 p.m."},
            ],
        ),
        (
            "ielts-listening-s4-urban-heat",
            "IELTS",
            "Listening",
            "IELTS Listening Section 4: Urban Heat Islands & Cool Pavements",
            "Bài giảng học thuật C1 — Nghe điền từ học thuật & nhận diện Paraphrase",
            15,
            "Band 7.5–8.5",
            {
                "accent": "US",
                "context_vi": "Trích đoạn bài giảng Khoa học Môi trường về hiện tượng Đảo nhiệt Đô thị và giải pháp vật liệu phản xạ nhiệt.",
                "segments": [
                    {"speaker": "Lecturer", "rate": 0.95, "text": "In today's seminar on urban climatology, we are examining why densely built city centers remain up to four degrees Celsius warmer at night than surrounding farmland.", "xray": "up to four degrees Celsius warmer‿at night..."},
                    {"speaker": "Lecturer", "rate": 0.95, "text": "Conventional dark asphalt absorbs nearly ninety percent of incoming solar radiation and releases that stored heat slowly after sunset.", "xray": "absorbs nearly ninety percent..."},
                    {"speaker": "Lecturer", "rate": 0.95, "text": "To counteract this, municipalities in Phoenix and Tokyo tested reflective titanium coatings on residential streets, cutting peak surface temperatures by over ten degrees.", "xray": "cutting peak surface temperatures..."},
                    {"speaker": "Lecturer", "rate": 0.95, "text": "However, reflective roads alone create glare for pedestrians unless paired with shaded tree canopies along sidewalks.", "xray": "unless paired with shaded tree canopies..."},
                    {"speaker": "Lecturer", "rate": 0.95, "text": "Therefore, integrated cooling combines permeable pavements, reflective rooftops, and continuous green corridors.", "xray": "combines permeable pavements..."},
                ],
            },
            [
                {"id": "q1", "type": "fill", "prompt": "City centers can stay up to ________ degrees Celsius warmer at night.", "options": [], "answer": "four", "topic_tag": "Listening Distractors", "explanation_vi": "Đoạn mở đầu: 'up to four degrees Celsius warmer at night' (chấp nhận 4 hoặc four)."},
                {"id": "q2", "type": "fill", "prompt": "Dark asphalt absorbs nearly 90% of solar ________.", "options": [], "answer": "radiation", "topic_tag": "Paraphrase", "explanation_vi": "Từ học thuật trong bài: 'incoming solar radiation'."},
                {"id": "q3", "type": "mcq", "prompt": "What drawback can reflective street coatings cause on their own?", "options": ["Rapid cracking in winter", "Uncomfortable glare for pedestrians", "Higher drainage flooding", "Increased road noise"], "answer": "Uncomfortable glare for pedestrians", "topic_tag": "Cohesion", "explanation_vi": "Chú ý từ chuyển hướng 'However': 'create glare for pedestrians'."},
                {"id": "q4", "type": "fill", "prompt": "Integrated cooling pairs reflective roofs with ________ pavements.", "options": [], "answer": "permeable", "topic_tag": "Paraphrase", "explanation_vi": "Câu kết nêu cụm collocation 'permeable pavements' (vỉa hè thấm nước)."},
                {"id": "q5", "type": "mcq", "prompt": "What is the lecturer's main conclusion?", "options": ["Coatings should replace all city trees", "Only farmland can stay cool", "Multiple cooling strategies work best together", "Asphalt absorbs no heat after sunset"], "answer": "Multiple cooling strategies work best together", "topic_tag": "Reading Inference", "explanation_vi": "Từ nối 'Therefore' tổng kết: cần kết hợp cả 3 giải pháp cùng lúc."},
            ],
        ),
    ]
    exam_rows.extend(ielts_listening_sets)

    # 3. TOEIC CBT Exam Sets (6 sets covering Parts 1-7)
    toeic_sets = [
        (
            "toeic-part1-2-listening",
            "TOEIC",
            "Listening",
            "TOEIC Listening Part 1 & 2: Scene & Question-Response",
            "Mô tả ảnh văn phòng/kho bãi (SVG) & Phản xạ hỏi-đáp nhanh tránh bẫy đồng âm",
            12,
            "Target 750+",
            {
                "accent": "US",
                "context_vi": "Nghe 4 câu mô tả bối cảnh công sở (Part 1) và 4 câu hỏi-đáp nhanh (Part 2). Cảnh giác với bẫy lặp từ và đồng âm.",
                "segments": [
                    {"speaker": "Narrator Q1", "rate": 0.96, "text": "Question 1. Look at the office lobby. A: Some magazines are stacked on a coffee table. B: A receptionist is locking the front entrance. C: Workers are painting the ceiling. D: All the chairs have been removed.", "xray": "stacked‿on a coffee table."},
                    {"speaker": "Narrator Q2", "rate": 0.96, "text": "Question 2. Warehouse scene. A: A technician is inspecting boxes on a wooden pallet. B: Trucks are parked along a snowy highway. C: A forklift is being washed outdoors. D: Shelves are completely empty.", "xray": "inspecting boxes‿on a pallet."},
                    {"speaker": "Narrator Q3", "rate": 0.96, "text": "Question 3. Where will the quarterly budget review be held? A: Every three months. B: In Conference Room B on the fourth floor. C: About forty thousand dollars.", "xray": "Conference Room B on the fourth floor."},
                    {"speaker": "Narrator Q4", "rate": 0.96, "text": "Question 4. Who is leading the client onboarding session tomorrow? A: Either Ms. Park or Mr. Chen. B: Yes, I boarded the plane early. C: Usually at nine o'clock.", "xray": "Either Ms. Park‿or Mr. Chen."},
                    {"speaker": "Narrator Q5", "rate": 0.96, "text": "Question 5. Didn't you submit the travel reimbursement form yet? A: No, I still need one taxi receipt. B: The train arrives on platform two. C: It was a very comfortable flight.", "xray": "still need‿one taxi receipt."},
                    {"speaker": "Narrator Q6", "rate": 0.96, "text": "Question 6. Would you prefer to meet on Wednesday morning or Thursday afternoon? A: Actually, neither day works for our supplier. B: I met him at the trade fair. C: On the top shelf.", "xray": "neither day works for‿our supplier."},
                ],
            },
            [
                {"id": "q1", "type": "mcq", "prompt": "Part 1 — Q1 (Office Lobby): Choose the accurate description.", "options": ["A", "B", "C", "D"], "answer": "A", "topic_tag": "Prepositions", "explanation_vi": "Đáp án A: 'magazines are stacked on a coffee table' mô tả đúng trạng thái tĩnh."},
                {"id": "q2", "type": "mcq", "prompt": "Part 1 — Q2 (Warehouse): Choose the accurate description.", "options": ["A", "B", "C", "D"], "answer": "A", "topic_tag": "Business Vocab", "explanation_vi": "Đáp án A: kỹ thuật viên đang kiểm tra thùng hàng trên pallet gỗ."},
                {"id": "q3", "type": "mcq", "prompt": "Part 2 — Q3: 'Where will the quarterly budget review be held?'", "options": ["A", "B", "C"], "answer": "B", "topic_tag": "Listening Distractors", "explanation_vi": "Câu hỏi 'Where' -> chọn địa điểm (Conference Room B). Đáp án A là bẫy 'quarterly'."},
                {"id": "q4", "type": "mcq", "prompt": "Part 2 — Q4: 'Who is leading the client onboarding session tomorrow?'", "options": ["A", "B", "C"], "answer": "A", "topic_tag": "Listening Distractors", "explanation_vi": "Câu hỏi 'Who' -> chọn người (Ms. Park or Mr. Chen). Đáp án B là bẫy đồng âm 'onboarding / boarded'."},
                {"id": "q5", "type": "mcq", "prompt": "Part 2 — Q5: 'Didn't you submit the travel reimbursement form yet?'", "options": ["A", "B", "C"], "answer": "A", "topic_tag": "Tenses", "explanation_vi": "Câu hỏi phủ định vẫn trả lời tự nhiên theo sự thật: 'No, I still need one taxi receipt.'"},
                {"id": "q6", "type": "mcq", "prompt": "Part 2 — Q6: 'Wednesday morning or Thursday afternoon?'", "options": ["A", "B", "C"], "answer": "A", "topic_tag": "Listening Distractors", "explanation_vi": "Câu hỏi lựa chọn A or B thường có đáp án khéo kiểu 'Neither day works'."},
            ],
        ),
        (
            "toeic-part3-4-listening",
            "TOEIC",
            "Listening",
            "TOEIC Listening Part 3 & 4: Conversations & Corporate Talks",
            "Hội thoại đặt hàng doanh nghiệp & Thông báo nội bộ tại công ty",
            15,
            "Target 800+",
            {
                "accent": "US",
                "context_vi": "Gồm 1 đoạn hội thoại Part 3 (Phòng thu mua & Nhà cung cấp) và 1 bài thông báo Part 4 (Hướng dẫn triển khai phần mềm mới).",
                "segments": [
                    {"speaker": "Woman (Part 3)", "rate": 0.96, "text": "Hi Carlos, we received the shipment of ergonomic chairs this morning, but ten boxes were missing the assembly screws.", "xray": "missing the assembly screws."},
                    {"speaker": "Man (Part 3)", "rate": 0.96, "text": "I'm really sorry about that, Ms. Lin. Let me check order number 408. Oh, our warehouse split the hardware into a separate parcel.", "xray": "split the hardware into a separate parcel."},
                    {"speaker": "Woman (Part 3)", "rate": 0.96, "text": "We have thirty new hires starting Monday morning, so we need those chairs ready by Friday afternoon.", "xray": "need those chairs ready by Friday afternoon."},
                    {"speaker": "Man (Part 3)", "rate": 0.96, "text": "Understood. I will dispatch the screw kits by overnight courier at no extra charge so they arrive tomorrow morning.", "xray": "dispatch the screw kits by overnight courier."},
                    {"speaker": "Announcer (Part 4)", "rate": 0.95, "text": "Attention all regional sales staff. Starting next Monday, we are migrating our expense reporting to the OmniPay mobile portal.", "xray": "migrating our expense reporting..."},
                    {"speaker": "Announcer (Part 4)", "rate": 0.95, "text": "Please upload clear photos of hotel and taxi receipts within five business days of returning from a trip.", "xray": "within five business days..."},
                    {"speaker": "Announcer (Part 4)", "rate": 0.95, "text": "An optional live Q&A session will be held in the cafeteria at 3 p.m. Wednesday for anyone needing login assistance.", "xray": "optional live Q&A session..."},
                ],
            },
            [
                {"id": "q1", "type": "mcq", "prompt": "Part 3: What problem does Ms. Lin report?", "options": ["The chairs are the wrong color", "Assembly screws are missing", "The invoice was overcharged", "Delivery arrived a week late"], "answer": "Assembly screws are missing", "topic_tag": "Business Vocab", "explanation_vi": "Cô Lin nói: 'ten boxes were missing the assembly screws'."},
                {"id": "q2", "type": "mcq", "prompt": "Part 3: Why is the issue urgent?", "options": ["An investor audit is tomorrow", "Thirty new employees start Monday", "The warehouse is closing", "A trade show opens tonight"], "answer": "Thirty new employees start Monday", "topic_tag": "Paraphrase", "explanation_vi": "'thirty new hires' được paraphrase thành 'thirty new employees'."},
                {"id": "q3", "type": "mcq", "prompt": "Part 3: What does Carlos offer to do?", "options": ["Issue a 20% refund", "Send replacement chairs", "Ship the kits by overnight courier for free", "Assemble the chairs himself"], "answer": "Ship the kits by overnight courier for free", "topic_tag": "Business Vocab", "explanation_vi": "'at no extra charge' = 'for free'; 'overnight courier'."},
                {"id": "q4", "type": "mcq", "prompt": "Part 4: What is the purpose of the announcement?", "options": ["To announce a holiday schedule", "To introduce a new expense reporting app", "To recruit sales interns", "To close the cafeteria"], "answer": "To introduce a new expense reporting app", "topic_tag": "Reading Inference", "explanation_vi": "Chuyển hệ thống báo cáo chi phí sang 'OmniPay mobile portal'."},
                {"id": "q5", "type": "mcq", "prompt": "Part 4: Within how many business days must receipts be uploaded?", "options": ["Two", "Three", "Five", "Ten"], "answer": "Five", "topic_tag": "Listening Distractors", "explanation_vi": "'within five business days of returning from a trip'."},
                {"id": "q6", "type": "mcq", "prompt": "Part 4: What is stated about the Wednesday 3 p.m. session?", "options": ["It is mandatory for managers", "It is optional for login help", "It takes place online only", "It requires advance registration"], "answer": "It is optional for login help", "topic_tag": "Paraphrase", "explanation_vi": "'An optional live Q&A session... for anyone needing login assistance'."},
            ],
        ),
        (
            "toeic-part5-grammar-vocab",
            "TOEIC",
            "Reading",
            "TOEIC Reading Part 5: Incomplete Sentences (12 High-Yield Drills)",
            "Chinh phục bẫy Thì, Phân từ rút gọn, Giới từ & Từ vựng Thương mại ETS",
            10,
            "Target 850+",
            {
                "paragraphs": [
                    {"id": "p1", "label": "Part 5", "text": "Chọn đáp án chính xác nhất (A, B, C, hoặc D) để hoàn thành 12 câu chuẩn format ETS TOEIC Part 5."}
                ],
                "paraphrases": [],
            },
            [
                {"id": "q1", "type": "mcq", "prompt": "All reimbursement requests must be submitted ___ the last Friday of each month.", "options": ["until", "by", "during", "since"], "answer": "by", "topic_tag": "Prepositions", "explanation_vi": "Trước hạn chót (deadline) luôn dùng giới từ 'by' (muộn nhất là vào...)."},
                {"id": "q2", "type": "mcq", "prompt": "___ the revised marketing strategy, quarterly subscription revenue climbed 22 percent.", "options": ["Because", "Owing to", "Although", "Despite of"], "answer": "Owing to", "topic_tag": "Cohesion", "explanation_vi": "Theo sau là cụm danh từ 'the revised marketing strategy' -> dùng giới từ nguyên nhân 'Owing to'."},
                {"id": "q3", "type": "mcq", "prompt": "The hardware warranty remains valid ___ customers retain their original receipt.", "options": ["provided that", "even though", "in case of", "whereas"], "answer": "provided that", "topic_tag": "Cohesion", "explanation_vi": "'provided that' = 'với điều kiện là' (tương đương 'if')."},
                {"id": "q4", "type": "mcq", "prompt": "___ by an independent security firm, the payment gateway passed every audit test.", "options": ["Inspecting", "Inspected", "To inspect", "Inspects"], "answer": "Inspected", "topic_tag": "Participles", "explanation_vi": "Mệnh đề phân từ rút gọn bị động: cổng thanh toán ĐƯỢC kiểm tra -> 'Inspected'."},
                {"id": "q5", "type": "mcq", "prompt": "By the time the keynote speaker arrives, technicians ___ the projector calibration.", "options": ["complete", "completed", "will have completed", "have completing"], "answer": "will have completed", "topic_tag": "Tenses", "explanation_vi": "'By the time + Hiện tại đơn' -> mệnh đề chính chia Tương lai hoàn thành 'will have completed'."},
                {"id": "q6", "type": "mcq", "prompt": "Ms. Sato was praised for her ___ handling of the client's customs discrepancy.", "options": ["prompt", "promptly", "promptness", "prompting"], "answer": "prompt", "topic_tag": "Business Vocab", "explanation_vi": "Trước danh động từ/danh từ 'handling' cần tính từ 'prompt' (nhanh chóng, kịp thời)."},
                {"id": "q7", "type": "mcq", "prompt": "Passengers ___ to board Flight 204 should have their digital passes ready.", "options": ["expect", "expecting", "expected", "expectation"], "answer": "expecting", "topic_tag": "Participles", "explanation_vi": "Rút gọn chủ động sau danh từ 'Passengers' (who expect) -> 'expecting'."},
                {"id": "q8", "type": "mcq", "prompt": "Our procurement team negotiated a more ___ bulk rate with the paper supplier.", "options": ["favor", "favorable", "favorably", "favoring"], "answer": "favorable", "topic_tag": "Business Vocab", "explanation_vi": "Sau 'more' bổ nghĩa cho danh từ 'bulk rate' cần tính từ 'favorable'."},
                {"id": "q9", "type": "mcq", "prompt": "The regional director has ___ the new safety guidelines across all three plants.", "options": ["implement", "implemented", "implementing", "implementation"], "answer": "implemented", "topic_tag": "Tenses", "explanation_vi": "Sau 'has' chia thì Hiện tại hoàn thành -> V3 'implemented'."},
                {"id": "q10", "type": "mcq", "prompt": "Expenses incurred during overseas travel are fully ___ within ten business days.", "options": ["reimburse", "reimbursable", "reimbursement", "reimbursing"], "answer": "reimbursable", "topic_tag": "Business Vocab", "explanation_vi": "Sau 'are fully' cần tính từ 'reimbursable' (có thể được hoàn trả)."},
                {"id": "q11", "type": "mcq", "prompt": "Please refrain ___ bringing open beverages inside the server room.", "options": ["to", "against", "from", "with"], "answer": "from", "topic_tag": "Prepositions", "explanation_vi": "Cấu trúc cố định: 'refrain from + V-ing' (kiềm chế/tránh làm gì)."},
                {"id": "q12", "type": "mcq", "prompt": "Since its acquisition last spring, the subsidiary ___ steadily profitable.", "options": ["remains", "has remained", "remained", "is remaining"], "answer": "has remained", "topic_tag": "Tenses", "explanation_vi": "Có 'Since + mốc quá khứ' -> chia Hiện tại hoàn thành 'has remained'."},
            ],
        ),
        (
            "toeic-part6-text-completion",
            "TOEIC",
            "Reading",
            "TOEIC Reading Part 6: Business Email & Memo Completion",
            "Hoàn thành 2 văn bản nội bộ doanh nghiệp: Chọn từ loại, thì & câu chèn mạch văn",
            12,
            "Target 820+",
            {
                "paragraphs": [
                    {"id": "p1", "label": "Memo 1", "text": "To: All Engineering Staff | Subject: Scheduled Cloud Maintenance. Please be advised that our staging servers will undergo mandatory security patching this Saturday from 1:00 a.m. to 5:00 a.m. During this four-hour window, internal code repositories [1] temporarily unavailable. [2]. To prevent any loss of work, engineers are urged to commit and push all local branches before 10:00 p.m. Friday. In addition, automated nightly backups will run two hours earlier than usual to ensure full data [3]. Should any urgent deployment arise during the weekend, please notify the on-call lead [4] the emergency Slack channel."},
                    {"id": "p2", "label": "Email 2", "text": "From: Clara Vance, Vendor Relations | To: Apex Packaging Ltd. Thank you for sending the revised quote for recycled shipping cartons. Having reviewed the unit specifications, our procurement committee is pleased to [5] your bid for the upcoming fiscal year. [6], we would like to request one minor adjustment to the delivery schedule. Because our main warehouse closes for annual inventory audit on June 28, shipments originally slated for that date [7] redirected to our North Depot. [8]."},
                ],
                "paraphrases": [],
            },
            [
                {"id": "q1", "type": "mcq", "evidence_id": "p1", "prompt": "Blank [1]: internal code repositories ___ temporarily unavailable.", "options": ["are", "will be", "have been", "were"], "answer": "will be", "topic_tag": "Tenses", "explanation_vi": "Thông báo lịch bảo trì vào thứ Bảy tới -> dùng tương lai 'will be'."},
                {"id": "q2", "type": "mcq", "evidence_id": "p1", "prompt": "Blank [2]: Choose the best sentence to insert into the memo.", "options": ["Client-facing production apps, however, will operate normally.", "Lunch vouchers will be distributed in the lobby.", "The office cafeteria is renovating its kitchen.", "Previous applicants may reapply next spring."], "answer": "Client-facing production apps, however, will operate normally.", "topic_tag": "Cohesion", "explanation_vi": "Mạch văn: staging servers tạm dừng, TUY NHIÊN ứng dụng production cho khách hàng vẫn chạy bình thường."},
                {"id": "q3", "type": "mcq", "evidence_id": "p1", "prompt": "Blank [3]: to ensure full data ___.", "options": ["protect", "protective", "protection", "protectively"], "answer": "protection", "topic_tag": "Business Vocab", "explanation_vi": "Cụm danh từ 'full data protection' (bảo vệ dữ liệu toàn diện)."},
                {"id": "q4", "type": "mcq", "evidence_id": "p1", "prompt": "Blank [4]: notify the on-call lead ___ the emergency Slack channel.", "options": ["via", "among", "between", "onto"], "answer": "via", "topic_tag": "Prepositions", "explanation_vi": "Chỉ phương tiện/kênh liên lạc dùng 'via' (thông qua)."},
                {"id": "q5", "type": "mcq", "evidence_id": "p2", "prompt": "Blank [5]: our procurement committee is pleased to ___ your bid.", "options": ["endorse", "accept", "resign", "postpone"], "answer": "accept", "topic_tag": "Business Vocab", "explanation_vi": "Chấp thuận gói thầu của nhà cung cấp -> 'accept your bid'."},
                {"id": "q6", "type": "mcq", "evidence_id": "p2", "prompt": "Blank [6]: ___, we would like to request one minor adjustment...", "options": ["However", "Therefore", "For example", "Furthermore"], "answer": "However", "topic_tag": "Cohesion", "explanation_vi": "Vế trước đồng ý nhận thầu, vế sau xin chỉnh lịch giao -> đối lập nhẹ dùng 'However'."},
                {"id": "q7", "type": "mcq", "evidence_id": "p2", "prompt": "Blank [7]: shipments originally slated for that date ___ redirected...", "options": ["must", "must be", "must have", "are been"], "answer": "must be", "topic_tag": "Tenses", "explanation_vi": "Lô hàng (vật) phải ĐƯỢC chuyển hướng -> bị động 'must be redirected'."},
                {"id": "q8", "type": "mcq", "evidence_id": "p2", "prompt": "Blank [8]: Choose the best closing sentence for Email 2.", "options": ["Please confirm whether your drivers can accommodate this change.", "Thank you for attending the retirement banquet.", "Our retail store opens at 8 a.m. daily.", "Refunds take thirty days to clear."], "answer": "Please confirm whether your drivers can accommodate this change.", "topic_tag": "Cohesion", "explanation_vi": "Kết thư yêu cầu nhà cung cấp xác nhận việc đổi điểm giao hàng sang North Depot."},
            ],
        ),
        (
            "toeic-part7-single",
            "TOEIC",
            "Reading",
            "TOEIC Reading Part 7: Single Passages (Notice & Press Release)",
            "Đọc nhanh văn bản thương mại, định vị bằng chứng & suy luận ngữ cảnh",
            15,
            "Target 850+",
            {
                "paragraphs": [
                    {"id": "p1", "label": "Notice", "text": "Harborview Tech Hub — Parking & Transit Update. Effective November 1, the North Surface Lot will close permanently to make room for a new solar-powered bicycle pavilion and electric shuttle terminal. Employees holding monthly North Lot permits will automatically be reassigned to the West Multi-Level Garage at no increase in their $45 monthly fee. To encourage greener commuting, Harborview will also reimburse 100% of Metro Rail passes for staff who relinquish their parking permits before October 25."},
                    {"id": "p2", "label": "Article", "text": "GreenCrate Expands Cold-Chain Fleet. Da Nang logistics startup GreenCrate announced on Tuesday that it has acquired twelve refrigerated electric vans to serve regional organic farms. Previously, small agricultural growers relied on diesel trucks that frequently suffered temperature fluctuations during coastal highway delays. GreenCrate's sensor-equipped vans monitor cargo humidity in real time and alert drivers instantly if cabin temperatures drift above four degrees Celsius."},
                ],
                "paraphrases": [
                    {"passage_phrase": "at no increase in their $45 monthly fee", "question_phrase": "without paying a higher monthly charge"},
                    {"passage_phrase": "relinquish their parking permits", "question_phrase": "give up their parking passes"},
                ],
            },
            [
                {"id": "q1", "type": "mcq", "evidence_id": "p1", "prompt": "Why is the North Surface Lot closing?", "options": ["Due to structural cracks", "To build a bike pavilion and shuttle terminal", "To expand the West Garage", "To host an annual tech expo"], "answer": "To build a bike pavilion and shuttle terminal", "topic_tag": "Reading Inference", "explanation_vi": "Thông báo nêu rõ đóng bãi để xây nhà xe đạp năng lượng mặt trời và trạm xe buýt điện."},
                {"id": "q2", "type": "mcq", "evidence_id": "p1", "prompt": "What is true for current North Lot permit holders?", "options": ["They must pay $60 per month", "They will move to the West Garage at the same rate", "They must reapply in November", "They lose parking access completely"], "answer": "They will move to the West Garage at the same rate", "topic_tag": "Paraphrase", "explanation_vi": "'at no increase in their $45 monthly fee' = cùng mức giá cũ."},
                {"id": "q3", "type": "mcq", "evidence_id": "p1", "prompt": "Who qualifies for full Metro Rail pass reimbursement?", "options": ["All new interns", "Staff who give up their parking permits by Oct 25", "Electric van drivers", "Weekend visitors"], "answer": "Staff who give up their parking permits by Oct 25", "topic_tag": "Paraphrase", "explanation_vi": "'relinquish' đồng nghĩa với 'give up' (từ bỏ thẻ đỗ xe trước 25/10)."},
                {"id": "q4", "type": "mcq", "evidence_id": "p2", "prompt": "What did GreenCrate recently purchase?", "options": ["A coastal warehouse", "Twelve refrigerated electric vans", "Organic farmland", "Diesel highway trucks"], "answer": "Twelve refrigerated electric vans", "topic_tag": "Business Vocab", "explanation_vi": "Bài báo ghi: 'acquired twelve refrigerated electric vans'."},
                {"id": "q5", "type": "mcq", "evidence_id": "p2", "prompt": "What problem did older diesel trucks have?", "options": ["Excessive fuel taxes", "Unstable cargo temperatures during delays", "Lack of GPS navigation", "Insufficient driver licensing"], "answer": "Unstable cargo temperatures during delays", "topic_tag": "Paraphrase", "explanation_vi": "'temperature fluctuations' = nhiệt độ không ổn định."},
                {"id": "q6", "type": "mcq", "evidence_id": "p2", "prompt": "How do GreenCrate vans protect perishable produce?", "options": ["By freezing items below zero", "By tracking humidity and alerting temperature drifts", "By shipping via air freight", "By eliminating packaging"], "answer": "By tracking humidity and alerting temperature drifts", "topic_tag": "Reading Inference", "explanation_vi": "Cảm biến theo dõi độ ẩm thời gian thực và cảnh báo ngay khi nhiệt độ vượt 4°C."},
            ],
        ),
        (
            "toeic-part7-double",
            "TOEIC",
            "Reading",
            "TOEIC Reading Part 7: Double Passage (Email + Invoice Cross-Check)",
            "Đối chiếu chéo thông tin giữa Email khiếu nại và Hóa đơn đơn hàng",
            15,
            "Target 900+",
            {
                "paragraphs": [
                    {"id": "p1", "label": "Doc 1: Invoice #INV-882", "text": "Supplier: Meridian Office Supply | Client: BrightPath Academy | Date: March 10. Items: 20x Acoustic Desk Dividers @ $85 = $1,700; 10x Ergonomic Monitor Arms @ $110 = $1,100; Express Courier Fee = $95; Total Billed: $2,895. Note: Orders above $2,500 qualify for complimentary standard shipping; express courier is optional."},
                    {"id": "p2", "label": "Doc 2: Email Reply", "text": "From: Hannah Cho, BrightPath Academy | To: Meridian Billing Desk | Subject: Discrepancy on #INV-882. Thank you for delivering our dividers and monitor arms this morning. However, when I placed the online order on March 8, I selected standard five-day ground shipping, not express courier. Additionally, two of the monitor arms arrived without desk-clamp bolts. Could you please issue a revised invoice removing the $95 courier charge and dispatch the missing bolts to Room 204?"},
                ],
                "paraphrases": [],
            },
            [
                {"id": "q1", "type": "mcq", "evidence_id": "p2", "prompt": "Who is Hannah Cho?", "options": ["A courier driver", "A billing clerk at Meridian", "A representative of BrightPath Academy", "An acoustic engineer"], "answer": "A representative of BrightPath Academy", "topic_tag": "Reading Inference", "explanation_vi": "Hannah Cho gửi email từ phía khách hàng BrightPath Academy."},
                {"id": "q2", "type": "mcq", "evidence_id": "p1", "prompt": "Why does Hannah believe the $95 fee should be removed?", "options": ["The items arrived two weeks late", "She chose standard shipping and her order exceeded $2,500", "The dividers were damaged", "She has an annual membership"], "answer": "She chose standard shipping and her order exceeded $2,500", "topic_tag": "Reading Inference", "explanation_vi": "Tổng đơn hàng ($2,800 hàng hóa) vượt $2,500 nên miễn phí giao chuẩn, và cô ấy không chọn giao nhanh."},
                {"id": "q3", "type": "mcq", "evidence_id": "p2", "prompt": "What should the corrected invoice total be?", "options": ["$2,700", "$2,800", "$2,895", "$2,990"], "answer": "$2,800", "topic_tag": "Business Vocab", "explanation_vi": "$2,895 trừ đi $95 phí express courier = $2,800."},
                {"id": "q4", "type": "mcq", "evidence_id": "p2", "prompt": "What hardware issue is reported in the email?", "options": ["Missing desk-clamp bolts for two monitor arms", "Wrong quantity of desk dividers", "Broken glass screens", "Missing power cables"], "answer": "Missing desk-clamp bolts for two monitor arms", "topic_tag": "Business Vocab", "explanation_vi": "Email nêu rõ: 'two of the monitor arms arrived without desk-clamp bolts'."},
                {"id": "q5", "type": "mcq", "evidence_id": "p2", "prompt": "Which word in the email is closest in meaning to 'mismatch / error'?", "options": ["Revised", "Discrepancy", "Complimentary", "Optional"], "answer": "Discrepancy", "topic_tag": "Paraphrase", "explanation_vi": "'Discrepancy' nghĩa là sự sai lệch / chênh lệch trong hóa đơn."},
            ],
        ),
    ]
    exam_rows.extend(toeic_sets)

    for slug, ex_type, skill, title, sub_vi, dur_m, diff_lbl, content_obj, qs_obj in exam_rows:
        conn.execute(
            """
            INSERT INTO exam_sets
            (slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                exam_type = excluded.exam_type,
                skill = excluded.skill,
                title = excluded.title,
                subtitle_vi = excluded.subtitle_vi,
                duration_mins = excluded.duration_mins,
                difficulty_label = excluded.difficulty_label,
                content_json = excluded.content_json,
                questions_json = excluded.questions_json
            """,
            (
                slug,
                ex_type,
                skill,
                title,
                sub_vi,
                dur_m,
                diff_lbl,
                json.dumps(content_obj, ensure_ascii=False),
                json.dumps(qs_obj, ensure_ascii=False),
            ),
        )
    conn.commit()
    print(f"[Exams] Seeded {len(exam_rows)} IELTS & TOEIC exam sets + {len(weak_defs)} weak topics.")


def main() -> None:
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0)
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(schema_sql)

    seed_vocabulary(conn)
    seed_default_deck_and_cards(conn)
    seed_grammar_modules(conn)
    seed_exam_sets_and_weak_topics(conn)
    seed_roadmap_and_profile(conn)
    seed_youtube_lessons(conn)

    print("\n=== DATABASE TABLE COUNTS (E:/OmniEnglish_AI/database.db) ===")
    tables = [
        "vocabulary",
        "vocab_fts",
        "user_decks",
        "user_cards",
        "grammar_modules",
        "youtube_lessons",
        "exam_sets",
        "exam_attempts",
        "weak_topics",
        "user_profile",
        "study_log",
        "roadmap_days",
        "app_settings",
    ]
    for t in tables:
        cnt = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"  {t:20s}: {cnt}")
    conn.close()


if __name__ == "__main__":
    main()
