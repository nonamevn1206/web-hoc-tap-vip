"""Rich multi-genre English corpora, verified CC0 photo metadata, and SAPI speech scripts for Master V4.2."""
from __future__ import annotations

import hashlib

REAL_CC0_PHOTOS = [
    {
        "id": "coffee",
        "url": "/assets/v05/photos/coffee.png",
        "credit": "Rachel Michetti / Pikolo Espresso Bar",
        "license": "CC0-1.0",
        "scene_desc": "A ceramic cup of freshly poured espresso coffee with latte art sitting on a dark counter.",
        "toeic_p1_correct": "A cup of coffee with foam art has been placed on a dark surface.",
        "toeic_p1_distractors": [
            "Several customers are standing in line beside an outdoor kiosk.",
            "Empty cardboard boxes are stacked next to a delivery van.",
            "Two waiters are wiping down glass tables near a sunlit window.",
        ],
        "keywords": ["coffee", "cup", "counter"],
    },
    {
        "id": "chelsea_cat",
        "url": "/assets/v05/photos/chelsea.png",
        "credit": "Stefan van der Walt",
        "license": "CC0-1.0",
        "scene_desc": "Close-up portrait of a striped cat with bright green eyes looking toward the camera.",
        "toeic_p1_correct": "A striped cat is looking attentively toward the camera.",
        "toeic_p1_distractors": [
            "A dog is running across a sandy beach carrying a stick.",
            "Shoppers are browsing bookshelves inside a quiet library.",
            "Bicycles are parked neatly along an iron railing.",
        ],
        "keywords": ["cat", "eyes", "look"],
    },
    {
        "id": "brick_wall",
        "url": "/assets/v05/photos/brick.png",
        "credit": "CC0Textures (Bricks25)",
        "license": "CC0-1.0",
        "scene_desc": "Detailed texture of weathered red-brown masonry bricks laid in overlapping rows.",
        "toeic_p1_correct": "Rows of textured masonry bricks have been laid in an overlapping pattern.",
        "toeic_p1_distractors": [
            "A glass skyscraper reflects heavy clouds above a highway.",
            "Construction workers are assembling wooden scaffolding near an entrance.",
            "Trees overhang a wooden footbridge across a narrow stream.",
        ],
        "keywords": ["brick", "wall", "pattern"],
    },
    {
        "id": "grass_lawn",
        "url": "/assets/v05/photos/grass.png",
        "credit": "linolafett / Grass-01",
        "license": "CC0-1.0",
        "scene_desc": "Natural green grass blades and clover scattered across a landscaped lawn.",
        "toeic_p1_correct": "Green blades of grass cover a natural outdoor lawn.",
        "toeic_p1_distractors": [
            "Freshly harvested vegetables are arranged in wooden market crates.",
            "Pedestrians are crossing a wide intersection under traffic signals.",
            "Passengers are boarding a commuter train on platform four.",
        ],
        "keywords": ["grass", "green", "ground"],
    },
    {
        "id": "astronaut",
        "url": "/assets/master-practice/astronaut.png",
        "credit": "NASA / scikit-image",
        "license": "Public Domain (NASA)",
        "scene_desc": "Portrait of a NASA space shuttle astronaut in a bright orange flight suit holding a white helmet.",
        "toeic_p1_correct": "An astronaut wearing a bright orange flight suit is holding a helmet.",
        "toeic_p1_distractors": [
            "Mechanics are inspecting aircraft landing gear inside a hangar.",
            "A presenter is pointing at a whiteboard during a quarterly meeting.",
            "Tourists are photographing historic monuments along a promenade.",
        ],
        "keywords": ["astronaut", "suit", "helmet"],
    },
]

# Diverse spoken English listening clips -> synthesized to matching SHA-256 WAVs by SAPI David/Zira
SPOKEN_SCRIPTS: list[dict[str, str]] = [
    {"key": "cam_k1", "voice": "Zira", "text": "Hello Mark, our library photography club starts on Thursday at four fifteen in Room twelve. Please bring your student card."},
    {"key": "cam_k2", "voice": "David", "text": "Excuse me, does the express bus to Riverside Park stop near the train station? Yes, every twenty minutes from bay three."},
    {"key": "cam_k3", "voice": "Zira", "text": "We wanted to visit the science museum on Saturday, but the main hall is closed for painting, so let us go to the aquarium instead."},
    {"key": "cam_k4", "voice": "David", "text": "Adult tickets cost nine pounds, while students pay six pounds fifty if they book before Friday afternoon."},
    {"key": "cam_k5", "voice": "Zira", "text": "Remember to pack a light waterproof jacket for Sunday's botanical walk, because light rain is forecast around midday."},
    {"key": "cam_s1", "voice": "David", "text": "Hi Emma, coach Lin moved basketball practice from Tuesday to Wednesday evening because the gym floor is being varnished."},
    {"key": "cam_s2", "voice": "Zira", "text": "For our school poster project, please collect recycled cardboard and coloured markers from the art cupboard before break time."},
    {"key": "cam_s3", "voice": "David", "text": "The train to Brighton leaves at ten forty, and arrives just before twelve noon at platform six."},
    {"key": "ielts_l1", "voice": "Zira", "text": "Good morning, Maplewood Community Sports Centre. To activate a quarterly swimming pass, members fill out a health declaration and bring proof of local residence. Off-peak entry runs from six a.m. to four p.m."},
    {"key": "ielts_l2", "voice": "David", "text": "Welcome to the Waterfront Heritage Tour. Originally built in eighteen ninety-two as a grain warehouse, this stone building now houses three exhibition wings and a tidal energy demonstration lab on the second floor."},
    {"key": "ielts_l3", "voice": "Zira", "text": "Professor Patel, we compared water samples from twelve estuary sites. Nitrate levels dropped sharply after reed beds were planted upstream, although winter storm runoff still spikes turbidity for forty-eight hours."},
    {"key": "ielts_l4", "voice": "David", "text": "Today's lecture examines urban heat islands and passive cooling geometry. Narrow shaded alleys paired with high-albedo roof coatings can reduce peak afternoon street temperatures by up to three point four degrees Celsius."},
    {"key": "ielts_l5", "voice": "Zira", "text": "In our acoustic design seminar, notice how perforated timber panels absorb mid-frequency speech reflections in open-plan offices without dulling natural clarity."},
    {"key": "ielts_l6", "voice": "David", "text": "Before launching the solar microgrid pilot, village technicians mapped household peak load curves and oversized battery inverters by twenty percent to safeguard cold-chain medicine storage."},
    {"key": "toeic_l1", "voice": "Zira", "text": "Where should I leave the signed supplier invoices? Please hand them directly to Ms. Gomez at the accounting desk on the third floor."},
    {"key": "toeic_l2", "voice": "David", "text": "Did the printing vendor confirm Friday delivery for the trade show brochures? Yes, a courier will drop off five cartons before nine a.m."},
    {"key": "toeic_l3", "voice": "Zira", "text": "Attention passengers on flight four zero two to Singapore: boarding is temporarily delayed twenty-five minutes while maintenance engineers replace a cabin sensor."},
    {"key": "toeic_l4", "voice": "David", "text": "Good afternoon, staff. Because the main lobby elevators are undergoing safety calibration tomorrow morning, please use the east stairwell or service lift B until eleven o'clock."},
    {"key": "toeic_l5", "voice": "Zira", "text": "Hello, this is Hannah from Crestview Dental Clinic confirming your annual check-up with Dr. Takahashi this Wednesday at two thirty p.m."},
    {"key": "toeic_l6", "voice": "David", "text": "As quarterly warehouse automation nears completion, regional supervisors should complete the barcode scanner training module by the end of the week."},
    {"key": "aptis_l1", "voice": "Zira", "text": "Please note that tonight's evening lecture on sustainable architecture has moved from Hall B to the Glass Conservatory due to unexpected sound maintenance."},
    {"key": "aptis_l2", "voice": "David", "text": "I usually cycle to work along the river path, except when strong coastal winds make the suspension bridge unsafe, in which case I catch the commuter tram."},
    {"key": "aptis_l3", "voice": "Zira", "text": "If you wish to borrow reference maps overnight, ask the archivist to stamp a temporary overnight permit before six p.m."},
    {"key": "aptis_l4", "voice": "David", "text": "Two colleagues debate hybrid work: while Sarah values quiet focus days at home for data modelling, Ken prefers in-person studio sessions for rapid prototype sketches."},
    {"key": "yle_1", "voice": "Zira", "text": "Look at the park picture! There is a small brown puppy sitting under the big green tree next to three red apples."},
    {"key": "yle_2", "voice": "David", "text": "Hi Grandpa! Yesterday we visited the zoo. My favourite animals were the tall giraffes eating fresh leaves near the water pool."},
    {"key": "b1_1", "voice": "Zira", "text": "Radio host: Welcome back! Earlier our guest described cycling across northern Scotland, carrying only lightweight camping gear and repairing two flat tyres in heavy fog."},
    {"key": "b1_2", "voice": "David", "text": "Announcement: Anyone interested in joining the weekend drama workshop should sign the noticeboard sheet outside the music room before midday Friday."},
]


def speech_filename(key: str, voice: str, text: str) -> str:
    h = hashlib.sha256(f"{key}|{voice}|{text}".encode("utf-8")).hexdigest()[:24]
    return f"{key}_{h}.wav"


PASSAGE_CORPUS = [
    {
        "topic": "Biophilic Urban Timber Towers",
        "cefr": "C1",
        "paragraphs": [
            "Cross-laminated timber (CLT) allows architects to erect multi-storey residential blocks using pre-fabricated wood panels that store atmospheric carbon rather than releasing high kiln emissions like Portland cement.",
            "Recent fire-resistance tests confirm that thick charred outer layers insulate the structural core for over ninety minutes, though moisture sealing during humid coastal construction remains a critical engineering hurdle.",
            "Urban planners in Helsinki and Vancouver found that timber interiors paired with courtyard vegetation lowered tenant stress markers and accelerated on-site assembly schedules by nearly five weeks compared with poured concrete.",
        ],
        "questions": [
            ("Why do advocates favour CLT over conventional cement for mid-rise housing?", "It lowers embodied manufacturing emissions while speeding up on-site assembly.", ["It eliminates the need for moisture membranes entirely.", "It costs nothing to transport across oceans.", "It burns faster to clear old industrial zones."], "Đoạn 1 và 3 nêu CLT giảm phát thải sản xuất và rút ngắn tiến độ lắp dựng ~5 tuần."),
            ("According to Paragraph 2, what remains a key technical challenge for coastal timber sites?", "Protecting wood panels from humidity during construction.", ["Finding enough steel rivets for foundations.", "Preventing indoor tenants from growing plants.", "Reducing natural sunlight inside courtyards."], "Đoạn 2 nói rõ 'moisture sealing during humid coastal construction' là rào cản kỹ thuật."),
            ("What health-related outcome was observed among residents living in vegetated timber buildings?", "Measurable reductions in physiological stress indicators.", ["Higher electricity consumption during winter nights.", "Increased complaints about street noise.", "Slower delivery times for kitchen appliances."], "Đoạn 3 nêu 'lowered tenant stress markers'."),
        ],
    },
    {
        "topic": "Tidal Estuaries & Reed-Bed Biofiltration",
        "cefr": "B2",
        "paragraphs": [
            "Industrial ports once drained coastal salt marshes to expand shipping berths, inadvertently removing natural sponge zones that trapped agricultural nitrates before reaching open fisheries.",
            "Over a six-year restoration trial along the Severn basin, hydrologists reconnected blocked tidal creeks and planted native Phragmites reed beds along four kilometres of embankment.",
            "Post-restoration sampling recorded a forty-two percent fall in dissolved phosphorus during dry months, although extreme winter storms still overwhelmed retention ponds briefly for one or two days.",
        ],
        "questions": [
            ("What unintended consequence followed the historical draining of coastal salt marshes?", "Excess farm nutrients flowed directly into marine fisheries.", ["Cargo vessels could no longer dock safely.", "Freshwater fish migrated onto paved roads.", "Annual port tariffs doubled within two quarters."], "Đoạn 1 giải thích mất đầm lầy khiến nitrat nông nghiệp chảy thẳng ra ngư trường."),
            ("How did engineers restore natural filtration in the six-year Severn basin trial?", "By reopening tidal channels and replanting native reeds.", ["By building taller concrete sea barriers.", "By adding chlorine tablets to estuary water.", "By diverting river traffic through inland tunnels."], "Đoạn 2 chỉ rõ nối lại rạch thủy triều và trồng lau sậy bản địa."),
            ("When did restored retention ponds still struggle to contain nutrient runoff?", "Briefly during intense winter storm surges.", ["Throughout dry summer afternoons.", "Only when fishing boats anchored overnight.", "Whenever reed beds grew taller than two metres."], "Đoạn 3 nêu rõ 'extreme winter storms still overwhelmed retention ponds briefly'."),
        ],
    },
    {
        "topic": "Cold-Chain Solar Microgrids for Rural Clinics",
        "cefr": "B2",
        "paragraphs": [
            "Vaccines lose potency rapidly if refrigeration cabinets drift above eight degrees Celsius, making reliable off-grid electricity indispensable for remote mountain health posts.",
            "Earlier diesel generators frequently stalled when monsoon landslides blocked fuel tankers, prompting biomedical engineers to pilot modular lithium-iron-phosphate solar microgrids.",
            "By oversized-sizing battery banks by twenty-five percent and adding phase-change ice liners inside fridges, clinics maintained steady internal cooling across four consecutive overcast days.",
        ],
        "questions": [
            ("Why did diesel generators often fail remote highland clinics during monsoon months?", "Landslides prevented fuel deliveries from reaching clinics.", ["Solar panels cracked under mild daylight.", "Patients unplugged refrigerators accidentally.", "Vaccines required boiling water before use."], "Đoạn 2 nêu rõ sạt lở mùa mưa chặn xe chở dầu diesel."),
            ("Which design feature kept vaccines cold during four cloudy days without sunshine?", "Oversized battery storage combined with phase-change ice liners.", ["Backup steam turbines powered by river rapids.", "Manual hand-cranked cooling fans.", "Relocating clinics down to coastal harbours."], "Đoạn 3 mô tả tăng dung lượng pin 25% + lớp lót đá chuyển pha."),
            ("What temperature threshold threatens vaccine stability according to the passage?", "Drifting above eight degrees Celsius.", ["Falling below twenty degrees Celsius.", "Staying near four degrees Celsius.", "Exceeding ninety percent outdoor humidity."], "Đoạn 1 nêu rõ 'drift above eight degrees Celsius'."),
        ],
    },
    {
        "topic": "Acoustic Comfort in Open-Plan Libraries",
        "cefr": "B1",
        "paragraphs": [
            "Modern university libraries balance silent individual carrels with collaborative group tables, yet hard glass walls and concrete ceilings often amplify clattering keyboards and whispers.",
            "Acoustic consultants tested perforated timber baffles and wool felt desk dividers across three busy reading floors at Northfield University.",
            "While background speech intelligibility fell noticeably—helping students concentrate—librarians also learned that soft ambient sound masking worked far better than strict silence signs.",
        ],
        "questions": [
            ("What architectural surfaces caused sound reflections inside modern libraries?", "Hard glass partitions and uncovered concrete ceilings.", ["Thick wool carpets and padded armchairs.", "Heavy wooden doors along basement archives.", "Paper posters pinned above study desks."], "Đoạn 1 nêu kính cứng và trần bê tông làm dội âm bàn phím và tiếng thì thầm."),
            ("Which measure helped students concentrate even better than warning signs?", "Gentle ambient sound masking paired with acoustic baffles.", ["Removing all collaborative tables completely.", "Replacing laptops with mechanical typewriters.", "Closing the library before three p.m."], "Đoạn 3 khẳng định 'soft ambient sound masking worked far better than strict silence signs'."),
            ("How did desk dividers made of wool felt contribute to the reading floor?", "They damped nearby speech so conversations were less distracting.", ["They generated solar power for desk lamps.", "They locked bookshelves automatically after hours.", "They cooled the room by five degrees."], "Đoạn 2–3 giải thích vách nỉ + tấm gỗ đục lỗ giảm độ rõ tiếng ồn xung quanh."),
        ],
    },
    {
        "topic": "Regional Freight Rail & Last-Mile Cargo Bikes",
        "cefr": "B2",
        "paragraphs": [
            "Urban vans spend up to a third of their shift idling in downtown bottlenecks while searching for legal kerbside unloading bays.",
            "To cut congestion, metropolitan logistics firms now consolidate parcels onto overnight electric freight trains stopping at suburban micro-hubs near ring roads.",
            "From there, electrically assisted cargo tricycles deliver eighty percent of downtown packages faster per kilometre than box trucks, while lowering particulate emissions along pedestrian shopping streets.",
        ],
        "questions": [
            ("Where do delivery vans lose nearly one-third of their working hours?", "Stuck in traffic and hunting for kerbside unloading bays.", ["Inspecting train tracks outside city limits.", "Repainting warehouse roofs every spring.", "Waiting at rural ferry docks overnight."], "Đoạn 1 nói rõ xe tải nhỏ mất 1/3 ca làm kẹt xe và tìm chỗ đỗ bốc dỡ."),
            ("What handles the final leg of deliveries along busy pedestrian streets?", "Electrically assisted cargo tricycles from suburban micro-hubs.", ["Heavy diesel trucks operating at noon.", "High-speed drones carrying steel beams.", "Private taxis hired by retail shoppers."], "Đoạn 3 nêu xe ba bánh chở hàng trợ lực điện đảm nhận chặng cuối."),
            ("Which environmental benefit did pedestrian districts experience?", "Lower local particulate emissions on shopping streets.", ["Higher rainfall during summer weekends.", "Wider concrete parking garages underground.", "Louder horn noise at morning rush hour."], "Đoạn 3 chỉ ra giảm bụi mịn trên các tuyến phố đi bộ."),
        ],
    },
    {
        "topic": "Memory Consolidation & Spaced Retrieval Practice",
        "cefr": "C1",
        "paragraphs": [
            "Cramming vocabulary lists the night before an exam creates an illusion of fluency because short-term familiarity masks fragile long-term recall.",
            "Cognitive psychologists demonstrate that spacing retrieval sessions across expanding intervals—one day, three days, then ten days—forces the brain to reconstruct neural pathways actively.",
            "Importantly, brief retrieval failures followed by immediate corrective feedback strengthen retention significantly more than passively re-reading highlighted textbook margins.",
        ],
        "questions": [
            ("Why can last-minute cramming mislead learners about their true mastery?", "Short-term recognition creates false confidence that fades quickly.", ["Highlighted pens erase ink after twenty-four hours.", "Dictionaries automatically delete recent searches.", "Sleep prevents any recall of written symbols."], "Đoạn 1 giải thích cảm giác quen mắt ngắn hạn che giấu trí nhớ dài hạn mong manh."),
            ("How does spaced retrieval improve durable memory pathways?", "Expanding intervals require active effortful reconstruction.", ["Reading identical lines fifty times consecutively slows decay.", "Skipping feedback entirely preserves mental energy.", "Listening only to music boosts spelling accuracy."], "Đoạn 2 nêu giãn cách tăng dần buộc não tái dựng đường dẫn thần kinh chủ động."),
            ("What turns a minor retrieval mistake into a learning advantage?", "Receiving prompt corrective feedback right after attempting recall.", ["Closing the notebook for six months.", "Copying definitions without testing oneself.", "Switching immediately to an unrelated language."], "Đoạn 3 khẳng định 'brief retrieval failures followed by immediate corrective feedback'."),
        ],
    },
]

GRAMMAR_ITEMS = [
    ("Not until the revised safety audit was published ___ aware of the coolant leak.", ["did plant supervisors become", "plant supervisors became", "were plant supervisors become", "had become supervisors"], 0, "Đảo ngữ với 'Not until + mệnh đề': đảo trợ động từ ở mệnh đề chính (did + S + V nguyên mẫu)."),
    ("Hardly ___ the overnight cargo train departed when heavy fog blanketed the marshalling yard.", ["had", "did", "was", "would"], 0, "Hardly + had + S + V3 + when diễn tả hai sự việc nối tiếp sát nhau trong quá khứ."),
    ("The municipal board insisted that every licensed contractor ___ waterproof seals before Friday.", ["install", "installs", "installed", "to install"], 0, "Thức giả định sau động từ 'insist that' luôn dùng động từ nguyên mẫu không 'to'."),
    ("Had the harbor pilot checked wind gusts earlier, the tugboat ___ delayed outside the breakwater.", ["would not have been", "will not be", "is not being", "was never"], 0, "Đảo ngữ câu điều kiện loại 3 diễn tả giả định trái quá khứ."),
    ("Were the hospital to double outpatient clinics, waiting times ___ substantially within two quarters.", ["would drop", "will drop", "dropped", "have dropped"], 0, "Đảo ngữ câu điều kiện loại 2: Were + S + to V, S + would + V."),
    ("Neither the lead curator nor the two conservators ___ informed about the gallery lighting upgrade.", ["were", "was", "has been", "is"], 0, "Cấu trúc Neither A nor B chia động từ theo danh từ gần nhất (conservators -> số nhiều)."),
    ("Despite ___ sharp supply shortages, the solar cooperative met every rural deadline.", ["encountering", "encountered", "they encountered", "to encounter"], 0, "Sau giới từ Despite dùng cụm danh từ hoặc V-ing, không dùng mệnh đề S + V."),
    ("By the time regional inspectors arrive next Monday, technicians ___ all twelve turbines.", ["will have calibrated", "calibrated", "have calibrated", "calibrating"], 0, "Cấu trúc 'By the time + hiện tại đơn' dùng thì tương lai hoàn thành ở mệnh đề chính."),
    ("The manuscript ___ beneath wooden floorboards in 1924 now belongs to the civic archive.", ["discovered", "discovering", "was discovering", "to discover"], 0, "Rút gọn mệnh đề quan hệ mang nghĩa bị động dùng quá khứ phân từ (discovered)."),
    ("Scarcely had the booking portal reopened ___ all weekend workshop slots sold out.", ["when", "than", "unless", "although"], 0, "Cặp liên từ cố định: Scarcely / Hardly ... when; No sooner ... than."),
    ("So steep ___ the hillside gradient that heavy cranes could not turn around safely.", ["was", "were", "had", "did"], 0, "Đảo ngữ nhấn mạnh với 'So + tính từ + be + chủ ngữ + that...'."),
    ("Having ___ the thermal sensor readings twice, the engineer signed off on the prototype.", ["verified", "verifying", "verify", "been verify"], 0, "Phân từ hoàn thành chủ động 'Having + V3' chỉ hành động xảy ra trước."),
    ("Consumers today are far more likely to compare repairability ratings ___ initial sticker price alone.", ["than to weigh", "as weighing", "from weighed", "despite weigh"], 0, "Cấu trúc so sánh song hành 'more likely to V1 ... than to V2'."),
    ("Little ___ the commuter know that express trains were stopping early at Northgate.", ["did", "was", "has", "does"], 0, "Trạng từ phủ định 'Little' đầu câu đòi hỏi đảo trợ động từ trước chủ ngữ."),
    ("The clinic would rather patients ___ electronic intake forms at least twelve hours ahead.", ["submitted", "submit", "submitting", "will submit"], 0, "Cấu trúc 'would rather + S2 + V2/ed' cho mong muốn ở hiện tại/tương lai."),
    ("Not only ___ operational costs fall, but indoor air quality also improved noticeably.", ["did", "were", "have", "are"], 0, "Not only đầu câu đảo trợ động từ 'did' trước cụm danh từ chủ ngữ + V nguyên mẫu ('fall')."),
    ("Unless the supplier ___ tracking codes before noon, we must switch to backup couriers.", ["provides", "provided", "will provide", "providing"], 0, "Mệnh đề Unless (điều kiện loại 1) chia hiện tại đơn khẳng định."),
    ("Rarely have marine surveys recorded ___ a rapid recovery along urban estuaries.", ["such", "so", "very", "too"], 0, "Cấu trúc cố định: such + a/an + adj + N (đếm được số ít)."),
    ("Each of the four regional warehouses ___ equipped with backup temperature loggers.", ["is", "are", "were", "have"], 0, "Chủ ngữ 'Each of + N số nhiều' luôn đi với động từ chia số ít ('is')."),
    ("Had it not been for prompt radar alerts, cargo vessels ___ safely past the shoals.", ["could not have steered", "cannot steer", "will not steer", "steered"], 0, "Cấu trúc 'Had it not been for + N, S + could/would + have + V3'."),
]

VOCAB_ITEMS = [
    ("mitigate", "lessen the severity of", ["intensify", "postpone", "conceal"], "mitigate = giảm nhẹ tác động (đồng nghĩa lessen/reduce)."),
    ("feasible", "practically achievable", ["hazardous", "irreversible", "redundant"], "feasible = khả thi về mặt thực tế."),
    ("scrutinize", "inspect thoroughly", ["overlook", "discard", "exaggerate"], "scrutinize = xem xét, rà soát kỹ lưỡng."),
    ("alleviate", "ease pain or difficulty", ["aggravate", "impose", "delay"], "alleviate = xoa dịu, làm giảm bớt."),
    ("unprecedented", "never previously recorded", ["routine", "trivial", "outdated"], "unprecedented = chưa từng có tiền lệ."),
    ("resilient", "quick to recover from shock", ["brittle", "indifferent", "sluggish"], "resilient = bền bỉ, phục hồi nhanh."),
    ("ambiguous", "open to multiple interpretations", ["explicit", "verified", "brief"], "ambiguous = mơ hồ, đa nghĩa."),
    ("streamline", "make a workflow more efficient", ["obstruct", "complicate", "fragment"], "streamline = tinh giản quy trình."),
    ("mandatory", "required by binding regulation", ["voluntary", "tentative", "optional"], "mandatory = bắt buộc theo quy định."),
    ("concise", "clear and sparing of words", ["verbose", "chaotic", "hesitant"], "concise = ngắn gọn, súc tích."),
    ("allocate", "distribute resources for a specific aim", ["withhold", "squander", "demolish"], "allocate = phân bổ nguồn lực."),
    ("corroborate", "confirm with independent evidence", ["contradict", "fabricate", "dismiss"], "corroborate = củng cố, xác chứng chéo."),
    ("prohibit", "officially forbid an action", ["endorse", "encourage", "permit"], "prohibit = nghiêm cấm."),
    ("deteriorate", "grow progressively worse", ["flourish", "stabilize", "revive"], "deteriorate = xuống cấp, xấu đi."),
    ("incentive", "motivating reward or benefit", ["penalty", "obstacle", "burden"], "incentive = động lực, ưu đãi khích lệ."),
    ("viable", "capable of working successfully", ["futile", "obsolete", "reckless"], "viable = có khả năng thành công/khả dụng."),
    ("pragmatic", "dealing practically rather than ideally", ["dogmatic", "fanciful", "erratic"], "pragmatic = thực tế, thực dụng."),
    ("coherent", "logical and well connected", ["disjointed", "vague", "abrupt"], "coherent = mạch lạc, chặt chẽ."),
]

PART5_VARIETY = [
    ("Because quarterly freight costs rose unexpectedly, the operations director ___ a route consolidation plan.", ["will submit", "proposed", "submitting", "to propose"], 1, "Cần động từ chia thì quá khứ đơn ('proposed') khớp với mệnh đề 'rose'."),
    ("Ms. Sato asked every branch coordinator to upload signed timesheets ___ Friday afternoon.", ["before", "among", "during", "within"], 0, "Giới từ chỉ mốc hạn chót là 'before' (trước chiều thứ Sáu)."),
    ("Although the upgraded cloud billing portal was launched recently, customer adoption has been ___ strong.", ["remarkably", "remark", "remarkable", "remarked"], 0, "Cần trạng từ ('remarkably') để bổ nghĩa cho tính từ 'strong'."),
    ("Any travel expense claims exceeding fifty dollars must be ___ by a department supervisor.", ["approved", "approving", "approval", "approves"], 0, "Cấu trúc bị động sau 'must be' dùng V3 ('approved')."),
    ("Our procurement office negotiates annual discounts directly ___ certified packaging suppliers.", ["with", "toward", "across", "beside"], 0, "Động từ 'negotiate ... with' mang nghĩa đàm phán trực tiếp với ai."),
    ("Had the laboratory refrigerated the biological reagents properly, the test batch ___ spoiled.", ["will not have", "would not have", "does not have", "did not"], 1, "Đảo ngữ điều kiện loại 3 dùng 'would not have (+ V3)'."),
    ("Visitors to the semiconductor cleanroom are required to wear protective gowns ___ entering.", ["prior to", "in spite of", "owing to", "regardless of"], 0, "'prior to + V-ing' nghĩa là trước khi bước vào."),
    ("The regional sales presentation was ___ delayed because the conference projector needed replacement.", ["briefly", "brief", "briefness", "briefed"], 0, "Cần trạng từ ('briefly') đứng trước phân từ 'delayed'."),
    ("All warranty registrations submitted online receive an automatic confirmation number ___ ten minutes.", ["within", "since", "between", "around"], 0, "'within + khoảng thời gian' chỉ trong vòng 10 phút."),
    ("The newly hired logistics analyst demonstrated exceptional ___ when resolving cross-border customs delays.", ["resourcefulness", "resourceful", "resourcefully", "resources"], 0, "Sau tính từ 'exceptional' cần danh từ ('resourcefulness' - sự tháo vát)."),
    ("Please ensure that every emergency exit corridor remains completely ___ of shipping pallets.", ["clear", "clearly", "cleared", "clearing"], 0, "Cấu trúc 'remain + tính từ' ('clear of' = thông thoáng, không bị cản trở)."),
    ("Neither the maintenance supervisor nor the night-shift engineers ___ notified about the power test.", ["were", "was", "has been", "is"], 0, "Neither A nor B chia động từ theo danh từ gần nhất số nhiều ('engineers' -> 'were')."),
    ("Construction crews expect the pedestrian footbridge ___ before next spring's marathon.", ["to reopen", "reopening", "reopened", "reopen"], 0, "Cấu trúc 'expect + tân ngữ + to V'."),
    ("The pharmaceutical distributor expanded cold storage capacity in anticipation of ___ winter vaccine demand.", ["rising", "risen", "arose", "raise"], 0, "Dùng hiện tại phân từ làm tính từ chủ động ('rising demand' = nhu cầu đang tăng)."),
    ("Employees wishing to reserve a hybrid workspace should use the intranet portal rather than ___ reception.", ["calling", "called", "call", "to be called"], 0, "Sau cụm giới từ 'rather than' cần V-ing ('calling') tương ứng ngữ cảnh."),
    ("Mr. Okafor's engineering team reduced turbine vibration ___ installing composite damper rings.", ["by", "as", "for", "from"], 0, "'by + V-ing' chỉ phương thức/cách thức thực hiện."),
    ("Despite minor shipping disruptions in March, quarterly manufacturing output reached a record ___.", ["high", "highly", "heighten", "higher"], 0, "Cụm danh từ cố định 'a record high' = mức cao kỷ lục."),
    ("Subscribers may cancel annual training plans without penalty ___ thirty days of initial enrollment.", ["within", "until", "during", "since"], 0, "'within thirty days of ...' = trong vòng 30 ngày kể từ lúc đăng ký."),
    ("Several civic planners expressed concern ___ the proposed ring-road widening near heritage canals.", ["regarding", "regarded", "regards", "regardless"], 0, "Giới từ 'regarding' nghĩa là liên quan đến/về vấn đề."),
    ("Not only did the solar battery trial cut generator fuel use, ___ it also lowered night noise.", ["but", "yet", "nor", "so"], 0, "Cặp liên từ tương quan: 'Not only ..., but ... also ...'."),
]

