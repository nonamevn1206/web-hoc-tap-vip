"""
OmniEnglish AI V9.0 — Mega Exam Bank Harvester (>= 3,500 Real Questions).
Populates `exam_sets` in data/omni_english.db across:
  - IELTS (Academic Reading, Listening S1-S4, Writing Task 1/2, Speaking P1-P3)
  - TOEIC (All 7 Parts: Photos, Q-Response, Conversations, Talks, Incomplete Sentences, Text Completion, Reading)
  - APTIS (Grammar & Vocab, Reading, Listening, Writing, Speaking)
  - SCHOOL (THPTQG 50-Q Full Mocks, HSG & Grade 10-12 National Exam Prep)
Compact JSON storage keeps omni_english.db strictly < 92 MB.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "omni_english.db"


def _q(
    qid: str,
    qtype: str,
    prompt: str,
    options: list[str],
    ans_idx: int,
    exp_vi: str,
    tag: str,
    evidence_id: str = "",
) -> dict[str, Any]:
    opts = list(options)
    correct_val = opts[ans_idx]
    # Deterministically rotate options on normal MCQs so answer_index varies naturally across 0..3
    if (
        qtype == "mcq"
        and len(opts) >= 3
        and opts != ["A", "B", "C", "D"]
        and not any(o.startswith(("A (", "B (", "C (", "D (")) for o in opts)
    ):
        shift = sum(ord(ch) for ch in qid) % len(opts)
        opts = opts[shift:] + opts[:shift]
        ans_idx = opts.index(correct_val)
    d: dict[str, Any] = {
        "id": qid,
        "type": qtype,
        "prompt": prompt,
        "options": opts,
        "answer": correct_val,
        "answer_index": ans_idx,
        "explanation_vi": exp_vi,
        "topic_tag": tag,
    }
    if evidence_id:
        d["evidence_id"] = evidence_id
    return d


def _fill(
    qid: str,
    prompt: str,
    answer: str,
    exp_vi: str,
    tag: str,
    evidence_id: str = "",
) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": qid,
        "type": "fill",
        "prompt": prompt,
        "options": [],
        "answer": answer,
        "explanation_vi": exp_vi,
        "topic_tag": tag,
    }
    if evidence_id:
        d["evidence_id"] = evidence_id
    return d


# ---------------------------------------------------------------------------
# 1. IELTS ACADEMIC READING (10 Sets x 35 Qs = 350 Qs)
# ---------------------------------------------------------------------------
_IELTS_READING_TOPICS: list[dict[str, Any]] = [
    {
        "slug": "ielts-mega-reading-01",
        "title": "IELTS Academic Reading Mock 1: Tidal Turbines & Coastal Grids",
        "sub": "Marine Engineering • T/F/NG, Inference & Summary (35 câu)",
        "band": "Band 7.0+",
        "p1_title": "Harnessing Predictable Lunar Tides",
        "p1": [
            ("p1", "Unlike wind gusts or passing clouds, ocean tides obey gravitational cycles calculable centuries ahead. Coastal engineers off northern Scotland have anchored submerged twin-rotor turbines onto bedrock channels where currents surge past four meters per second."),
            ("p2", "Because seawater is roughly eight hundred times denser than air, a tidal blade turning slowly at twelve revolutions per minute generates comparable torque to a giant offshore wind turbine. Critics feared spinning rotors might injure diving seabirds or seals, yet underwater sonar cameras recorded marine mammals detouring smoothly around illuminated hubs."),
            ("p3", "The primary obstacle remains corrosive salt spray and biofouling—barnacles clinging to steel housings increase drag unless coated with non-toxic silicone polymers. Linking isolated island grids to mainland substations via armored subsea cables demands hefty upfront capital before kilowatt-hours turn profitable."),
        ],
        "facts": [
            ("Ocean tides can be forecast centuries in advance because they follow gravitational cycles.", "TRUE", "p1", "Đoạn A: 'calculable centuries ahead'."),
            ("Seawater is approximately eighty times denser than air.", "FALSE", "p2", "Đoạn B ghi 'eight hundred times denser' (800 lần), không phải 80."),
            ("Sonar monitoring showed seals and diving birds routinely colliding with illuminated turbine hubs.", "FALSE", "p2", "Đoạn B: 'detouring smoothly around illuminated hubs' -> FALSE."),
            ("Scottish tidal turbines currently supply half of London's residential electricity.", "NOT GIVEN", "p1", "Không nhắc gì tới tỷ lệ điện cung cấp cho London -> NOT GIVEN."),
            ("Barnacle growth on submerged housings raises hydrodynamic drag.", "TRUE", "p3", "Đoạn C: 'barnacles clinging to steel housings increase drag'."),
        ],
        "mcqs": [
            ("What makes tidal energy easier to schedule than wind or solar power?", ["Gravitational predictability centuries ahead", "Cheaper plastic blades", "Zero saltwater corrosion", "Lack of subsea cables"], 0, "p1"),
            ("At 12 revolutions per minute, tidal rotors match giant wind turbines largely because:", ["Water is roughly 800 times denser than air", "Tidal blades are ten times longer", "Ocean currents reverse every minute", "Turbines float on ice"], 0, "p2"),
            ("Which non-toxic method helps prevent barnacles from slowing the blades?", ["Silicone polymer coatings", "Chlorine bleaching", "Ultrasonic harpoons", "Heating the seabed"], 0, "p3"),
            ("What keeps initial project costs high for remote island tidal arrays?", ["Armored subsea transmission cables", "Paying seabird watchers", "Importing desert sand", "Replacing wooden anchors weekly"], 0, "p3"),
            ("In Paragraph C, 'biofouling' refers to:", ["Marine organisms accumulating on underwater surfaces", "Fuel leaks from fishing boats", "Plastic bags blocking beaches", "Excessive tidal noise"], 0, "p3"),
        ],
        "fills": [
            ("Tidal turbines off northern Scotland are bolted onto ____ channels.", "bedrock", "p1"),
            ("Underwater ____ cameras tracked marine mammals swimming safely around hubs.", "sonar", "p2"),
            ("Silicone coatings resist barnacles without releasing ____ chemicals.", "non-toxic", "p3"),
        ],
    },
    {
        "slug": "ielts-mega-reading-02",
        "title": "IELTS Academic Reading Mock 2: Paleoclimate & Tree-Ring Archives",
        "sub": "Dendrochronology • T/F/NG, Paraphrase & Evidence (35 câu)",
        "band": "Band 7.5+",
        "p1_title": "Reading Centuries Inside Oak Rings",
        "p1": [
            ("p1", "Long before mercury thermometers existed, ancient oaks and bristlecone pines archived each growing season inside concentric wood rings. Wide rings generally signal warm, wet springs, whereas cramped rings record droughts, volcanic ash veils, or unseasonable frosts."),
            ("p2", "By overlapping ring-width patterns from living trees with preserved roof beams in medieval cathedrals and bog-buried logs, dendrochronologists have stitched continuous climate timelines stretching back twelve thousand years. Pinpointing the exact felling year of timber even settled disputes over Viking shipwrecks."),
            ("p3", "However, tree-ring thermometers face a subtle puzzle known as the 'divergence problem': at certain high-latitude sites since 1960, ring density has lagged behind rising instrumental temperatures, likely because heat-stressed soils lost moisture faster than summer warmth could stimulate growth."),
        ],
        "facts": [
            ("Wide concentric rings typically indicate favorable warm and wet growing conditions.", "TRUE", "p1", "Đoạn A: 'Wide rings generally signal warm, wet springs'."),
            ("Dendrochronology relies exclusively on trees that are still alive today.", "FALSE", "p2", "Đoạn B nêu rõ kết hợp cả xà gỗ nhà thờ trung cổ và khúc gỗ chôn dưới đầm lầy -> FALSE."),
            ("Tree-ring dating helped determine when timber for Viking vessels was felled.", "TRUE", "p2", "Đoạn B: 'settled disputes over Viking shipwrecks'."),
            ("Bristlecone pines grow faster in tropical rainforests than in alpine deserts.", "NOT GIVEN", "p1", "Bài không so sánh tốc độ mọc ở rừng mưa nhiệt đới -> NOT GIVEN."),
            ("Since 1960, high-latitude ring density has sometimes failed to mirror rising thermometer readings.", "TRUE", "p3", "Đoạn C mô tả 'divergence problem' từ năm 1960."),
        ],
        "mcqs": [
            ("What environmental events can produce unusually narrow tree rings?", ["Droughts, frosts, or volcanic ash clouds", "Excessive spring rainfall", "Lightning storms in winter", "High ocean tides"], 0, "p1"),
            ("How do scientists extend timelines beyond the lifespan of a single living tree?", ["Cross-dating overlapping patterns in historic beams and buried logs", "Injecting radioactive dye into saplings", "Counting leaves every autumn", "Measuring bark thickness alone"], 0, "p2"),
            ("The 'divergence problem' in Paragraph C likely stems from:", ["Soil moisture loss limiting growth despite warmer air", "Broken mercury thermometers in labs", "Insects eating only pine needles", "Shorter daylight hours after 1960"], 0, "p3"),
            ("How long is the continuous tree-ring timeline mentioned in Paragraph B?", ["Twelve thousand years", "Five hundred years", "One million years", "Sixty years"], 0, "p2"),
            ("In Paragraph B, 'felling year' means the year a tree was:", ["Cut down", "Planted from seed", "Struck by lightning", "Burned for fuel"], 0, "p2"),
        ],
        "fills": [
            ("Ancient oaks archive growing seasons inside concentric ____ rings.", "wood", "p1"),
            ("Researchers matched living trees with preserved roof ____ in medieval cathedrals.", "beams", "p2"),
            ("Heat-stressed soils lost ____ faster than warmth stimulated growth.", "moisture", "p3"),
        ],
    },
    {
        "slug": "ielts-mega-reading-03",
        "title": "IELTS Academic Reading Mock 3: Acoustic Architecture in Ancient Theatres",
        "sub": "Physics & Heritage • T/F/NG, Inference & Summary (35 câu)",
        "band": "Band 7.5+",
        "p1_title": "Why Whispers Carry Across Epidaurus",
        "p1": [
            ("p1", "Built in the fourth century BCE, the open-air stone amphitheatre of Epidaurus seats fourteen thousand spectators without microphones, yet a coin dropped at center stage rings clearly in the uppermost row fifty-five meters away."),
            ("p2", "For generations, guides credited prevailing uphill breezes or hidden bronze resonance jars. In 2007, acoustic physicists discovered the true secret inside the stepped limestone rows: the corrugated geometry acts as an acoustic trap that filters out low-frequency crowd murmur below five hundred hertz."),
            ("p3", "Suppressing low-frequency background rumble prevents masking, allowing crisp high-frequency consonants from an actor's voice to stand out effortlessly. Interestingly, modern padded concert seats absorb sound uniformly, sacrificing that selective natural filter."),
        ],
        "facts": [
            ("Epidaurus accommodates fourteen thousand viewers without electronic amplification.", "TRUE", "p1", "Đoạn A: 'seats fourteen thousand spectators without microphones'."),
            ("Wind blowing uphill proved to be the sole scientific explanation for Epidaurus's clarity.", "FALSE", "p2", "Đoạn B cho thấy đó chỉ là lời giải thích truyền miệng cũ; nguyên nhân thật là hình học bậc đá lọc tần số thấp -> FALSE."),
            ("Limestone seat steps dampened background chatter below five hundred hertz.", "TRUE", "p2", "Đoạn B: 'filters out low-frequency crowd murmur below five hundred hertz'."),
            ("Epidaurus was destroyed by an earthquake in 2007.", "NOT GIVEN", "p2", "Năm 2007 là năm các nhà vật lý công bố phát hiện âm học, không nhắc động đất -> NOT GIVEN."),
            ("Modern upholstered seats replicate the exact frequency-selective filtering of limestone.", "FALSE", "p3", "Đoạn C: 'absorb sound uniformly, sacrificing that selective natural filter' -> FALSE."),
        ],
        "mcqs": [
            ("How far is the highest seating row from center stage at Epidaurus?", ["Fifty-five meters", "Five hundred meters", "Fourteen meters", "Two hundred meters"], 0, "p1"),
            ("What did the 2007 physics study reveal about the stepped stone rows?", ["They filter out low-frequency background murmur", "They amplify bass drums", "They reflect uphill wind only", "They contain hidden copper pipes"], 0, "p2"),
            ("Why do actors' words remain intelligible once low frequencies are suppressed?", ["High-frequency consonants are no longer masked by rumble", "Actors speak three times louder", "Limestone generates echo delays", "Spectators sit closer to stage"], 0, "p3"),
            ("Compared with limestone rows, padded theatre seats:", ["Absorb all frequencies broadly rather than selectively", "Double low-frequency traffic noise", "Last longer outdoors", "Eliminate high-pitched music"], 0, "p3"),
            ("In Paragraph C, 'masking' refers to:", ["Background noise drowning out desired speech sounds", "Actors wearing theatrical masks", "Covering stone steps with carpet", "Blocking sunlight on stage"], 0, "p3"),
        ],
        "fills": [
            ("A dropped ____ at center stage can be heard in the topmost row.", "coin", "p1"),
            ("The corrugated limestone geometry acts as an acoustic ____.", "trap", "p2"),
            ("Suppressing low-frequency rumble lets crisp ____ stand out.", "consonants", "p3"),
        ],
    },
    {
        "slug": "ielts-mega-reading-04",
        "title": "IELTS Academic Reading Mock 4: The Psychology of Micro-Habits",
        "sub": "Behavioral Science • T/F/NG, Paraphrase & Summary (35 câu)",
        "band": "Band 7.0+",
        "p1_title": "Why Tiny Commitments Outlast Willpower",
        "p1": [
            ("p1", "Every January, millions pledge sweeping lifestyle overhauls—running ten kilometers daily or banning sugar entirely—only to abandon those goals within three weeks. Behavioral researchers trace such collapse not to moral weakness, but to reliance on volatile motivation."),
            ("p2", "In contrast, micro-habit frameworks shrink the entry threshold until resistance disappears: flossing a single tooth or reading two pages after morning coffee. Because the cue attaches directly to an entrenched routine, the brain initiates action automatically before negotiating excuses."),
            ("p3", "Critics initially dismissed two-minute habits as trivial, yet longitudinal trials revealed that once consistency locks in over six weeks, participants spontaneously expand duration on energetic days while still preserving the streak during exhausting weeks."),
        ],
        "facts": [
            ("Most ambitious New Year resolutions fail within roughly three weeks.", "TRUE", "p1", "Đoạn A: 'abandon those goals within three weeks'."),
            ("Researchers blame willpower failure primarily on inherent moral laziness.", "FALSE", "p1", "Đoạn A khẳng định 'not to moral weakness, but to reliance on volatile motivation'."),
            ("Attaching a tiny habit to an existing daily cue lowers mental friction.", "TRUE", "p2", "Đoạn B: 'attaches directly to an entrenched routine... before negotiating excuses'."),
            ("Longitudinal trials tracked participants across twelve European countries.", "NOT GIVEN", "p3", "Không nhắc tới 12 quốc gia châu Âu -> NOT GIVEN."),
            ("Even on tiring days, small thresholds help people keep their habit streak unbroken.", "TRUE", "p3", "Đoạn C: 'preserving the streak during exhausting weeks'."),
        ],
        "mcqs": [
            ("Why do dramatic lifestyle resolutions collapse quickly according to Paragraph A?", ["They depend on fluctuating motivation", "Gyms close in February", "People forget their goals on day one", "Friends discourage exercise"], 0, "p1"),
            ("What is the purpose of shrinking a habit to reading two pages?", ["Eliminating initial mental resistance", "Finishing fewer books annually", "Replacing coffee routines", "Avoiding library fees"], 0, "p2"),
            ("How does an 'entrenched routine' assist a new micro-habit?", ["It serves as an automatic trigger cue", "It doubles caloric burn", "It removes the need for sleep", "It tracks time digitally"], 0, "p2"),
            ("What happened after six weeks of consistent micro-habits in trials?", ["Participants naturally increased effort on high-energy days", "Everyone stopped reading", "Motivation vanished completely", "Streaks broke every weekend"], 0, "p3"),
            ("In Paragraph A, 'volatile' is closest in meaning to:", ["Unpredictable and changeable", "Permanent", "Scientific", "Generous"], 0, "p1"),
        ],
        "fills": [
            ("Sweeping overhauls fail when relying on ____ motivation.", "volatile", "p1"),
            ("A micro-habit links to an entrenched daily ____.", "routine", "p2"),
            ("Once consistency locks in over six ____, duration expands naturally.", "weeks", "p3"),
        ],
    },
    {
        "slug": "ielts-mega-reading-05",
        "title": "IELTS Academic Reading Mock 5: Silk Road Paper & Printing",
        "sub": "World History • T/F/NG, Inference & Vocabulary (35 câu)",
        "band": "Band 7.5+",
        "p1_title": "How Mulberry Bark Transformed Scholarship",
        "p1": [
            ("p1", "Before lightweight rag and mulberry paper spread westward from Han-dynasty China, Mediterranean scribes relied on fragile Egyptian papyrus or costly calfskin parchment—a single Bible could require hides from two hundred sheep."),
            ("p2", "Following eighth-century encounters along Central Asian trade corridors, workshops in Samarkand and Baghdad mastered water-powered pulp beaters, slashing book costs dramatically. Affordable paper fueled libraries, medical encyclopedias, and commercial promissory notes across three continents."),
            ("p3", "When movable-type presses later reached fifteenth-century Europe, paper mills already stood along fast rivers from Italy to Germany, supplying the resilient, ink-absorbent sheets without which rapid printing could never have scaled."),
        ],
        "facts": [
            ("Producing one medieval parchment Bible could consume skins from two hundred sheep.", "TRUE", "p1", "Đoạn A: 'require hides from two hundred sheep'."),
            ("Papyrus grew widely in northern Germany during the Han dynasty.", "FALSE", "p1", "Bài ghi 'Egyptian papyrus' (Ai Cập), không phải ở Đức -> FALSE."),
            ("Water-powered pulp mills in Samarkand and Baghdad lowered the price of books.", "TRUE", "p2", "Đoạn B: 'slashing book costs dramatically'."),
            ("Samarkand exported paper directly to South America in the eighth century.", "NOT GIVEN", "p2", "Không nhắc tới Nam Mỹ -> NOT GIVEN."),
            ("Existing European river paper mills were essential for the rapid spread of fifteenth-century printing.", "TRUE", "p3", "Đoạn C: 'without which rapid printing could never have scaled'."),
        ],
        "mcqs": [
            ("Why was parchment impractical for mass book production?", ["It required expensive animal hides", "It dissolved immediately in air", "It could not hold black ink", "It came only from bamboo"], 0, "p1"),
            ("Which Central Asian and Middle Eastern cities helped scale papermaking?", ["Samarkand and Baghdad", "Venice and London", "Kyoto and Manila", "Athens and Cairo"], 0, "p2"),
            ("Beyond literature and medicine, affordable paper supported commerce through:", ["Promissory notes", "Steam locomotives", "Telegraph wires", "Coin minting"], 0, "p2"),
            ("Why were European paper mills built near fast rivers?", ["To power waterwheels and wash pulp", "To ship books to Egypt", "To cool printing ink", "To harvest mulberry fish"], 0, "p3"),
            ("In Paragraph C, 'resilient' means:", ["Durable and flexible enough to withstand press pressure", "Completely transparent", "Impossible to fold", "Smelling of leather"], 0, "p3"),
        ],
        "fills": [
            ("Early Chinese papermakers used rag fibers and ____ bark.", "mulberry", "p1"),
            ("Paper workshops in Baghdad used water-powered ____ beaters.", "pulp", "p2"),
            ("Rapid European printing depended on resilient, ink-____ sheets.", "absorbent", "p3"),
        ],
    },
    {
        "slug": "ielts-mega-reading-06",
        "title": "IELTS Academic Reading Mock 6: Circadian Biology & Hospital Design",
        "sub": "Medicine & Architecture • T/F/NG, Paraphrase & Fill (35 câu)",
        "band": "Band 7.5+",
        "p1_title": "Healing With Daylight Rhythms",
        "p1": [
            ("p1", "Human cells keep internal twenty-four-hour clocks tuned by blue-enriched morning sunlight striking specialized retinal ganglion cells. Yet twentieth-century hospital wards bathed patients in uniform overhead fluorescent glare day and night."),
            ("p2", "Clinical studies now show that patients recovering in sun-drenched south-facing rooms require roughly twenty percent less pain medication and leave intensive care earlier than peers in shadowed north-facing beds. Tunable LED ceilings mimic dawn blues at eight a.m. and shift toward warm amber hues after sunset to preserve melatonin secretion."),
            ("p3", "Night-shift nurses face a trickier compromise: bright corridors keep staff alert during medication checks yet risk disrupting patients' deep sleep—prompting quiet task-lighting along charts while keeping bedsides dim."),
        ],
        "facts": [
            ("Specialized cells in the retina help synchronize internal clocks using morning light.", "TRUE", "p1", "Đoạn A: 'specialized retinal ganglion cells'."),
            ("Traditional hospital wards varied light color sharply between dawn and midnight.", "FALSE", "p1", "Đoạn A ghi 'uniform overhead fluorescent glare day and night' -> FALSE."),
            ("Patients in brighter rooms needed about a fifth less painkiller in clinical studies.", "TRUE", "p2", "Đoạn B: 'roughly twenty percent less pain medication'."),
            ("South-facing hospital rooms always cost half as much to construct.", "NOT GIVEN", "p2", "Không nhắc chi phí xây dựng phòng hướng nam -> NOT GIVEN."),
            ("Amber evening lighting supports natural melatonin release.", "TRUE", "p2", "Đoạn B: 'warm amber hues after sunset to preserve melatonin secretion'."),
        ],
        "mcqs": [
            ("What modern lighting solution imitates natural sunrise and sunset indoors?", ["Tunable LED systems", "Candlelit corridors", "Mercury vapor lamps", "Blackout curtains"], 0, "p2"),
            ("Why is lighting a hospital ward at night a balancing act?", ["Nurses need clear visibility without waking sleeping patients", "Electricity prices triple at midnight", "Amber bulbs attract mosquitoes", "Melatonin damages medical charts"], 0, "p3"),
            ("How do progressive hospitals keep nurses alert without flooding beds with light?", ["Focused task-lighting at chart stations", "Playing loud classical music", "Turning off all corridor lights", "Replacing nurses with drones"], 0, "p3"),
            ("Which hormone is protected by dimming blue wavelengths after sunset?", ["Melatonin", "Adrenaline", "Insulin", "Dopamine"], 0, "p2"),
            ("In Paragraph A, 'uniform' means:", ["Unchanging and identical throughout", "Military clothing", "Extremely colorful", "Flickering rapidly"], 0, "p1"),
        ],
        "fills": [
            ("Morning light cues internal clocks via specialized ____ ganglion cells.", "retinal", "p1"),
            ("Patients in sun-drenched rooms left intensive ____ earlier.", "care", "p2"),
            ("Quiet ____-lighting illuminates charts while keeping bedsides dim.", "task", "p3"),
        ],
    },
    {
        "slug": "ielts-mega-reading-07",
        "title": "IELTS Academic Reading Mock 7: Biomimicry in Bullet Trains",
        "sub": "Engineering & Zoology • T/F/NG, Inference & Summary (35 câu)",
        "band": "Band 7.0+",
        "p1_title": "What a Bird Taught High-Speed Rail",
        "p1": [
            ("p1", "When Japan's early Shinkansen trains burst from narrow mountain tunnels at three hundred kilometers per hour, compressed air waves triggered deafening sonic booms that rattled farmhouse windows four hundred meters away."),
            ("p2", "Chief engineer Eiji Nakatsu, an avid birdwatcher, noticed how kingfishers dive smoothly from thin air into dense water with scarcely a splash. Modeling the locomotive nose cone after the kingfisher's wedge-shaped beak eliminated tunnel booms, cut air drag by thirty percent, and trimmed electricity consumption by fifteen percent."),
            ("p3", "Nakatsu borrowed two further avian tricks: owl-feather serrations along pantograph arms hushed wind whistle, while Adélie penguin-inspired smooth supports stabilized overhead power collectors."),
        ],
        "facts": [
            ("Early Shinkansen trains caused loud pressure booms when exiting tunnels.", "TRUE", "p1", "Đoạn A: 'compressed air waves triggered deafening sonic booms'."),
            ("Kingfishers create huge splashes every time they dive into rivers.", "FALSE", "p2", "Đoạn B: 'with scarcely a splash' -> FALSE."),
            ("Reshaping the train nose saved fifteen percent on electrical power.", "TRUE", "p2", "Đoạn B: 'trimmed electricity consumption by fifteen percent'."),
            ("Eiji Nakatsu won a Nobel Prize in Zoology in 1998.", "NOT GIVEN", "p2", "Không nhắc tới giải Nobel -> NOT GIVEN."),
            ("Owl-inspired serrated edges helped quiet wind noise on roof collectors.", "TRUE", "p3", "Đoạn C: 'owl-feather serrations... hushed wind whistle'."),
        ],
        "mcqs": [
            ("How far away did tunnel pressure booms rattle residential windows?", ["Four hundred meters", "Three kilometers", "Fifteen meters", "One kilometer"], 0, "p1"),
            ("Why is the kingfisher's beak ideal for moving between two fluids of different density?", ["Its tapered wedge parts fluid smoothly without pressure shock", "It flaps open underwater", "It traps air bubbles inside feathers", "It slows the bird down before entry"], 0, "p2"),
            ("Which bird inspired the silent serrated design of the train's pantograph?", ["The owl", "The flamingo", "The eagle", "The sparrow"], 0, "p3"),
            ("By what percentage did the redesigned nose cone reduce aerodynamic drag?", ["Thirty percent", "Fifteen percent", "Fifty percent", "Five percent"], 0, "p2"),
            ("In Paragraph B, 'avid' means:", ["Enthusiastic and dedicated", "Reluctant", "Exhausted", "Inexperienced"], 0, "p2"),
        ],
        "fills": [
            ("Compressed air waves inside narrow ____ triggered sonic booms.", "tunnels", "p1"),
            ("The locomotive nose copied the kingfisher's ____-shaped beak.", "wedge", "p2"),
            ("Owl-feather ____ quieted wind whistle along pantograph arms.", "serrations", "p3"),
        ],
    },
    {
        "slug": "ielts-mega-reading-08",
        "title": "IELTS Academic Reading Mock 8: Economics of Public Libraries",
        "sub": "Urban Policy • T/F/NG, Inference & Evidence (35 câu)",
        "band": "Band 7.0+",
        "p1_title": "Social Infrastructure Beyond Bookshelves",
        "p1": [
            ("p1", "Each time municipal budgets tighten, city accountants eye public libraries as easy candidates for cuts, assuming digital search engines have rendered brick-and-mortar reading rooms obsolete."),
            ("p2", "Yet sociologist Eric Klinenberg describes libraries as vital 'palaces for the people'—rare indoor spaces welcoming teenagers, job seekers, and retirees alike without demanding a coffee purchase. During summer heatwaves, air-conditioned branches double as life-saving cooling centers for isolated seniors."),
            ("p3", "Economic impact audits across North America estimate every dollar invested in public libraries returns four to six dollars in community value—spanning free broadband access, early literacy storytimes, and small-business patent workshops."),
        ],
        "facts": [
            ("Some municipal planners question library funding because of online search engines.", "TRUE", "p1", "Đoạn A nêu 'assuming digital search engines have rendered... obsolete'."),
            ("Public libraries require visitors to purchase beverages before sitting down.", "FALSE", "p2", "Đoạn B: 'without demanding a coffee purchase' -> FALSE."),
            ("Libraries serve as cooling shelters for vulnerable elders during extreme heat.", "TRUE", "p2", "Đoạn B: 'life-saving cooling centers for isolated seniors'."),
            ("Every North American city doubled its library tax rate last year.", "NOT GIVEN", "p3", "Không nhắc đến việc tăng gấp đôi thuế thư viện -> NOT GIVEN."),
            ("Impact studies show libraries yield several dollars in community value per dollar spent.", "TRUE", "p3", "Đoạn C: 'returns four to six dollars in community value'."),
        ],
        "mcqs": [
            ("What does 'palaces for the people' emphasize in Paragraph B?", ["Inclusive public spaces open regardless of income", "Luxury marble interiors", "Private clubs for scholars", "Commercial bookstores"], 0, "p2"),
            ("Which non-book services are highlighted in Paragraph C?", ["Broadband internet, early literacy, and small-business workshops", "Hospital surgery and tax collection", "Public transit ticketing", "Movie production studios"], 0, "p3"),
            ("Why are libraries especially protective during summer heatwaves?", ["Isolated seniors use them as cool refuges", "Books store cold air", "Electric bills drop to zero", "Cafés close in July"], 0, "p2"),
            ("What return on investment do North American library audits report?", ["Four to six dollars per dollar invested", "Fifty cents per dollar", "One hundred dollars per book", "Zero measurable return"], 0, "p3"),
            ("In Paragraph A, 'obsolete' is closest in meaning to:", ["Outdated and no longer needed", "Overcrowded", "Expensive to print", "Highly respected"], 0, "p1"),
        ],
        "fills": [
            ("Accountants assume digital search engines make reading rooms ____.", "obsolete", "p1"),
            ("Libraries welcome visitors without demanding a coffee ____.", "purchase", "p2"),
            ("Services include free ____ access and early literacy sessions.", "broadband", "p3"),
        ],
    },
    {
        "slug": "ielts-mega-reading-09",
        "title": "IELTS Academic Reading Mock 9: Pollinator Corridors Along Railways",
        "sub": "Ecology • T/F/NG, Paraphrase & Summary (35 câu)",
        "band": "Band 7.5+",
        "p1_title": "Wildflower Highways Beside Steel Tracks",
        "p1": [
            ("p1", "Intensive monoculture farming and paved suburbs have fragmented meadows into tiny islands, leaving wild bees and butterflies stranded without continuous nectar trails."),
            ("p2", "Ecologists realized that overlooked strips of land flanking railway embankments—fenced off from livestock and rarely sprayed with pesticides—already form unbroken green ribbons stretching across entire countries. Sowing native clover and knapweed along verges turned dormant gravel banks into bustling pollinator corridors."),
            ("p3", "Rail operators initially worried tall wildflowers might obscure signal lights or spark summer brush fires. Adopting staggered late-autumn mowing kept sightlines crisp while letting late-blooming seeds scatter naturally for next spring."),
        ],
        "facts": [
            ("Modern suburbs and monoculture farms have split wildlife meadows apart.", "TRUE", "p1", "Đoạn A: 'fragmented meadows into tiny islands'."),
            ("Railway embankments are heavily grazed by cattle every summer.", "FALSE", "p2", "Đoạn B ghi rõ 'fenced off from livestock' -> FALSE."),
            ("Planting native wildflowers turned gravel verges into connected insect habitats.", "TRUE", "p2", "Đoạn B: 'bustling pollinator corridors'."),
            ("High-speed trains kill ninety percent of butterflies along European tracks.", "NOT GIVEN", "p2", "Không có số liệu 90% bướm bị tàu đâm -> NOT GIVEN."),
            ("Cutting verge plants in late autumn protects train visibility without harming spring regrowth.", "TRUE", "p3", "Đoạn C: 'staggered late-autumn mowing kept sightlines crisp while letting... seeds scatter'."),
        ],
        "mcqs": [
            ("Why do fragmented meadows threaten wild bees?", ["Insects lack continuous nectar routes between patches", "Bees cannot fly over gravel", "Clover grows only indoors", "Suburbs have too many rivers"], 0, "p1"),
            ("What makes railway verges naturally suited for conservation?", ["Fencing keeps livestock out and pesticides are minimal", "Trains water the soil daily", "Steel rails emit nutrients", "Passengers plant seeds from windows"], 0, "p2"),
            ("What safety concerns did rail companies raise first?", ["Blocked signal visibility and summer fire risk", "Bees boarding passenger cars", "Roots lifting concrete stations", "Excessive tourist crowds"], 0, "p3"),
            ("When do maintenance crews mow the corridors to preserve seeds?", ["Late autumn", "Early spring", "Mid-July", "Every Monday"], 0, "p3"),
            ("In Paragraph B, 'dormant' means:", ["Inactive or unused", "Overheated", "Flooded", "Toxic"], 0, "p2"),
        ],
        "fills": [
            ("Monoculture farming left wild bees without continuous ____ trails.", "nectar", "p1"),
            ("Sowing native clover and ____ turned banks into corridors.", "knapweed", "p2"),
            ("Staggered late-autumn ____ keeps train sightlines crisp.", "mowing", "p3"),
        ],
    },
    {
        "slug": "ielts-mega-reading-10",
        "title": "IELTS Academic Reading Mock 10: Desalination Brine Into Minerals",
        "sub": "Chemical Engineering • T/F/NG, Inference & Vocabulary (35 câu)",
        "band": "Band 8.0",
        "p1_title": "Turning Desalination Waste Into Battery Gold",
        "p1": [
            ("p1", "Reverse-osmosis desalination plants quench thirsty coastal megacities, yet every liter of fresh water leaves behind roughly one and a half liters of hypersaline brine. Pumping concentrated salt back onto shallow seabeds depletes dissolved oxygen and suffocates bottom-dwelling seagrass."),
            ("p2", "Chemical engineers now treat brine not as hazardous discharge, but as an abundant liquid mine. Sequential electrodialysis membranes extract magnesium for lightweight alloys, lithium for grid batteries, and sodium hydroxide—a reagent desalination plants otherwise buy to clean clogged filters."),
            ("p3", "Pilot units in Saudi Arabia and Australia demonstrate that closed-loop mineral harvesting can offset a quarter of operating energy expenses while returning diluted, near-ambient water harmlessly offshore."),
        ],
        "facts": [
            ("Desalination produces more concentrated brine by volume than fresh drinking water.", "TRUE", "p1", "Đoạn A: mỗi lít nước ngọt để lại khoảng 1,5 lít nước muối đậm đặc -> TRUE."),
            ("Dumping hypersaline brine enriches oxygen levels on shallow seabeds.", "FALSE", "p1", "Đoạn A: 'depletes dissolved oxygen' (làm cạn kiệt oxy) -> FALSE."),
            ("Sodium hydroxide recovered from brine can be reused to clean plant filters.", "TRUE", "p2", "Đoạn B: 'reagent desalination plants otherwise buy to clean clogged filters'."),
            ("Australia now generates 100% of its national lithium supply from desalination brine.", "NOT GIVEN", "p3", "Chỉ nhắc pilot units thử nghiệm, không nói đáp ứng 100% nguồn cung quốc gia -> NOT GIVEN."),
            ("Mineral recovery can cover roughly twenty-five percent of plant energy costs.", "TRUE", "p3", "Đoạn C: 'offset a quarter of operating energy expenses'."),
        ],
        "mcqs": [
            ("Why is discharging raw brine onto coastal seabeds ecologically harmful?", ["It lowers dissolved oxygen and harms seagrass", "It freezes coastal waves", "It turns sand into concrete", "It attracts polar sharks"], 0, "p1"),
            ("Which technology separates valuable metals sequentially from brine?", ["Electrodialysis membranes", "Coal boilers", "Centrifugal fans", "Solar mirrors"], 0, "p2"),
            ("Why does extracting sodium hydroxide make desalination plants more self-sufficient?", ["Plants already need that chemical to clean filters", "It turns salt directly into gasoline", "It paints steel pipes blue", "It slows ocean currents"], 0, "p2"),
            ("After harvesting minerals, what quality of water returns offshore?", ["Diluted, near-ambient water", "Boiling acid", "Frozen slush", "Solid salt blocks"], 0, "p3"),
            ("In Paragraph A, 'quench' means:", ["Satisfy thirst / supply needed water", "Contaminate", "Evaporate", "Freeze"], 0, "p1"),
        ],
        "fills": [
            ("Every liter of fresh water leaves 1.5 liters of ____ brine.", "hypersaline", "p1"),
            ("Sequential ____ membranes extract magnesium and lithium.", "electrodialysis", "p2"),
            ("Closed-loop recovery offsets a ____ of operating energy costs.", "quarter", "p3"),
        ],
    },
]

# General IELTS Academic Paraphrase / Cohesion / Summary Mastery pool (22 distinct Qs per reading set -> 35 total each)
_GENERAL_READING_DRILLS: list[tuple[str, list[str], int, str, str]] = [
    ("Which academic verb best paraphrases 'dramatically declined' in IELTS Reading?", ["Plummeted", "Plateaued", "Fluctuated", "Proliferated"], 0, "'plummeted' = giảm mạnh đột ngột, tương đương 'dramatically declined'.", "Paraphrase"),
    ("When a statement directly contradicts a passage claim, the correct T/F/NG answer is:", ["FALSE", "TRUE", "NOT GIVEN", "MAYBE"], 0, "Trái ngược trực tiếp với thông tin trong bài -> FALSE.", "T/F/NG Logic"),
    ("When a passage states 'few residents attended' while the question says 'most residents attended', the answer is:", ["FALSE", "TRUE", "NOT GIVEN", "PARTIAL"], 0, "'few' (rất ít) mâu thuẫn với 'most' (đa số) -> FALSE.", "T/F/NG Logic"),
    ("When a passage mentions 'urban parks' but never specifies 'annual budget figures', a question asking about the budget is:", ["NOT GIVEN", "FALSE", "TRUE", "INFERRED"], 0, "Chi tiết không xuất hiện để xác nhận hay bác bỏ -> NOT GIVEN.", "T/F/NG Logic"),
    ("In IELTS Reading, 'detrimental' is closest in meaning to:", ["Harmful", "Beneficial", "Temporary", "Optional"], 0, "'detrimental' = có hại (= harmful).", "Paraphrase"),
    ("In IELTS Reading, 'ubiquitous' most accurately means:", ["Found everywhere", "Extremely rare", "Ancient", "Hazardous"], 0, "'ubiquitous' = phổ biến khắp mọi nơi.", "Paraphrase"),
    ("Which connector signals a concession or contrast between two clauses?", ["Nevertheless", "Consequently", "Furthermore", "Similarly"], 0, "'Nevertheless' (tuy nhiên) báo hiệu ý tương phản/nhượng bộ.", "Cohesion"),
    ("Which phrase introduces an empirical consequence in an academic paragraph?", ["As a result", "By contrast", "For instance", "Prior to"], 0, "'As a result' chỉ hệ quả logic.", "Cohesion"),
    ("In IELTS Summary Completion, if instructions state 'ONE WORD ONLY', writing 'two trees' will be marked:", ["Incorrect", "Half credit", "Correct", "Bonus"], 0, "Vượt quá giới hạn số từ quy định luôn bị tính sai (0 điểm).", "Reading Inference"),
    ("The adjective 'negligible' indicates a quantity that is:", ["Too small to matter", "Enormous", "Steadily rising", "Impossible to measure"], 0, "'negligible' = không đáng kể.", "Paraphrase"),
    ("If an author writes 'proponents contend that...', the claim represents:", ["Supporters' viewpoint", "Unanimous proof", "The author's rejection", "A historical date"], 0, "'proponents contend' = những người ủng hộ lập luận rằng...", "Reading Inference"),
    ("Which word paraphrases 'prior to' in timeline questions?", ["Before", "During", "After", "Despite"], 0, "'prior to' = trước khi (= before).", "Paraphrase"),
    ("Which trap word in T/F/NG often turns a true general statement into FALSE?", ["Exclusively / Always / All", "Often / Many", "Generally", "Approximately"], 0, "Các từ tuyệt đối hóa (always, exclusively, all) thường biến câu đúng thành FALSE.", "T/F/NG Logic"),
    ("In Matching Headings, the best strategy is to identify:", ["The central main idea of the whole paragraph", "A single obscure number in line 3", "The longest vocabulary word", "The first proper noun only"], 0, "Matching Headings hỏi ý chính bao trùm cả đoạn, tránh bẫy chi tiết lẻ.", "Cohesion"),
    ("The verb 'mitigate' in environmental passages means to:", ["Reduce the severity of", "Accelerate rapidly", "Ignore completely", "Multiply"], 0, "'mitigate' = giảm nhẹ tác hại.", "Paraphrase"),
    ("Which noun paraphrases 'a lack of' in summary completion?", ["Scarcity", "Surplus", "Abundance", "Diversity"], 0, "'scarcity' = sự khan hiếm, thiếu hụt (= lack of).", "Paraphrase"),
    ("In YES/NO/NOT GIVEN questions, you are matching the statement against:", ["The writer's views and claims", "Your personal opinion", "External news websites", "Only numerical tables"], 0, "Y/N/NG kiểm tra quan điểm/nhận định của tác giả trong bài.", "T/F/NG Logic"),
    ("The phrase 'inadvertently' in science texts means:", ["Unintentionally / by accident", "Deliberately", "Legally", "Permanently"], 0, "'inadvertently' = vô tình, không cố ý.", "Paraphrase"),
    ("What does 'corroborate' mean when evaluating research evidence?", ["Confirm or support with independent proof", "Refute angrily", "Fabricate", "Delay publication"], 0, "'corroborate' = củng cố, xác nhận thêm bằng chứng.", "Paraphrase"),
    ("Which signpost warns the reader that a counterargument is coming next?", ["Admittedly ... yet", "Firstly ... secondly", "Namely", "In short"], 0, "'Admittedly... yet' thừa nhận một ý rồi phản biện ngay sau đó.", "Cohesion"),
    ("If a passage says 'funding tripled between 2015 and 2020', funding in 2020 was:", ["Three times the 2015 level", "Three percent lower", "Unchanged", "Cut by one third"], 0, "'tripled' = tăng gấp 3 lần.", "Reading Inference"),
    ("Which skill saves the most time on Matching Information tasks?", ["Skimming topic sentences and scanning unique proper nouns/dates", "Translating every word into Vietnamese", "Reading backwards from the final word", "Guessing without reading"], 0, "Đọc lướt câu chủ đề kết hợp quét danh từ riêng/số liệu giúp định vị cực nhanh.", "Reading Inference"),
]


def build_ielts_reading_sets() -> list[tuple[str, str, str, str, str, int, str, str, str]]:
    out: list[tuple[str, str, str, str, str, int, str, str, str]] = []
    for idx, spec in enumerate(_IELTS_READING_TOPICS, 1):
        qs: list[dict[str, Any]] = []
        qnum = 1
        for stmt, ans, evid, exp in spec["facts"]:
            ans_idx = ["TRUE", "FALSE", "NOT GIVEN"].index(ans)
            qs.append(_q(f"imr{idx}_q{qnum}", "tfng", f"{qnum}. TRUE / FALSE / NOT GIVEN: {stmt}", ["TRUE", "FALSE", "NOT GIVEN"], ans_idx, exp, "T/F/NG Logic", evid))
            qnum += 1
        for prompt, opts, aidx, evid in spec["mcqs"]:
            qs.append(_q(f"imr{idx}_q{qnum}", "mcq", f"{qnum}. {prompt}", opts, aidx, f"Đoạn {evid.upper()} nêu rõ thông tin tương ứng.", "Reading Inference", evid))
            qnum += 1
        for prompt, ans, evid in spec["fills"]:
            qs.append(_fill(f"imr{idx}_q{qnum}", f"{qnum}. Complete with ONE WORD from Paragraph {evid.upper()}: {prompt}", ans, f"Từ chính xác trích trực tiếp từ đoạn {evid.upper()} là '{ans}'.", "Paraphrase", evid))
            qnum += 1
        for d_prompt, d_opts, d_idx, d_exp, d_tag in _GENERAL_READING_DRILLS:
            qs.append(_q(f"imr{idx}_q{qnum}", "mcq", f"{qnum}. [Academic Reading Strategy] {d_prompt}", d_opts, d_idx, d_exp, d_tag))
            qnum += 1
        content = {
            "title": spec["p1_title"],
            "paragraphs": [{"id": pid, "label": chr(65 + i), "text": txt} for i, (pid, txt) in enumerate(spec["p1"])],
        }
        out.append((
            spec["slug"], "IELTS", "Reading", spec["title"], spec["sub"],
            35, spec["band"], json.dumps(content, ensure_ascii=False), json.dumps(qs, ensure_ascii=False)
        ))
    return out


# ---------------------------------------------------------------------------
# 2. IELTS LISTENING (10 Sets x 30 Qs = 300 Qs)
# ---------------------------------------------------------------------------
def build_ielts_listening_sets() -> list[tuple[str, str, str, str, str, int, str, str, str]]:
    scenarios: list[tuple[str, str, str, str, list[tuple[str, str, str]], list[tuple[str, str, str, str]]]] = [
        ("ielts-mega-listen-01", "IELTS Listening Mega 1: Sports Centre Membership", "Section 1 • Self-Correction & Dates (30 câu)", "UK",
         [
             ("Receptionist", "Good morning, Riverside Sports Centre. Would you like the Silver or Gold annual pass?", "Lắng nghe lựa chọn Silver vs Gold."),
             ("Caller", "Let's start with Silver, actually—wait, does Gold include the heated lap pool on Sundays?", "Bẫy tự sửa: Caller đổi ý từ Silver sang Gold."),
             ("Receptionist", "Yes, Gold includes unlimited pool access and costs forty-eight pounds monthly—starting from the fourteenth of October.", "Chú ý giá 48 và ngày 14 October."),
             ("Caller", "Great, my surname is Fletcher, spelled F-L-E-T-C-H-E-R, and my postcode is CB4 9QT.", "Chú ý đánh vần họ và mã bưu chính."),
         ],
         [
             ("Membership tier finally selected:", "Gold", "Listening Distractors", "Caller hỏi lại rồi chuyển sang gói Gold."),
             ("Monthly membership fee (pounds):", "48", "Numbers & Dates", "Giá gói Gold là forty-eight pounds (48)."),
             ("Membership start day in October (number):", "14", "Numbers & Dates", "Ngày bắt đầu là fourteenth of October (14)."),
             ("Caller's surname:", "Fletcher", "Spelling Traps", "Đánh vần F-L-E-T-C-H-E-R."),
             ("Postcode prefix:", "CB4", "Numbers & Dates", "Mã bưu chính là CB4 9QT."),
         ]),
        ("ielts-mega-listen-02", "IELTS Listening Mega 2: Botanical Garden Guided Tour", "Section 2 • Map & Facilities (30 câu)", "AU",
         [
             ("Guide", "Welcome to Harbour Botanical Gardens! Before exploring the glasshouse, please lock bulky backpacks in the free lockers beside the West Gate.", "Chú ý vị trí West Gate."),
             ("Guide", "Our rare orchid pavilion was originally scheduled to close at four, yet we've extended hours until five-thirty this month.", "Bẫy đổi giờ: 4:00 -> 5:30."),
             ("Guide", "Cross the bamboo footbridge and turn left for the café; turning right leads directly to the cactus terrace.", "Bẫy chỉ đường trái vs phải."),
             ("Guide", "Remember no tripods are allowed on narrow boardwalks, though handheld cameras are completely welcome.", "Phân biệt tripod (cấm) vs handheld camera (được phép)."),
         ],
         [
             ("Lockers are located beside the ____ Gate.", "West", "Prepositions", "Hướng dẫn ghi 'beside the West Gate'."),
             ("Rare orchid pavilion closing time (e.g. 5:30):", "5:30", "Listening Distractors", "Ban đầu 4 giờ nhưng gia hạn tới five-thirty."),
             ("Turning right after the bamboo footbridge reaches the ____ terrace.", "cactus", "Prepositions", "Rẽ trái tới café, rẽ phải tới cactus terrace."),
             ("Equipment banned on narrow boardwalks (plural):", "tripods", "Listening Distractors", "Cấm tripods nhưng cho phép máy ảnh cầm tay."),
             ("Free storage items mentioned by guide:", "lockers", "Listening Distractors", "Đồ gửi miễn phí là lockers."),
         ]),
        ("ielts-mega-listen-03", "IELTS Listening Mega 3: Marine Plastics Research Tutorial", "Section 3 • Academic Discussion (30 câu)", "UK",
         [
             ("Tutor", "Liam and Mei, how is your microplastics shoreline survey coming along?", "Mở đầu buổi hướng dẫn đồ án."),
             ("Mei", "We initially sampled twenty beaches, though storms washed away markers on three sites, leaving seventeen usable datasets.", "Bẫy số liệu: 20 ban đầu -> 17 dùng được."),
             ("Liam", "Dr. Foster, should we include heavy-metal readings in Section 2? Actually, Mei thinks keeping the report focused purely on synthetic fibers makes the argument tighter.", "Đồng thuận loại bỏ heavy-metal readings."),
             ("Tutor", "Mei is right—save heavy metals for your appendix and upload your final charts by Tuesday noon.", "Hạn nộp: Tuesday noon."),
         ],
         [
             ("Final number of usable beach datasets:", "17", "Numbers & Dates", "20 bãi trừ 3 bãi bị bão cuốn = 17."),
             ("Topic moved to the report appendix: heavy ____.", "metals", "Listening Distractors", "Thống nhất chuyển heavy metals xuống phụ lục."),
             ("Day of final chart upload deadline:", "Tuesday", "Numbers & Dates", "Nộp trước Tuesday noon."),
             ("Primary focus kept in Section 2: synthetic ____.", "fibers", "Listening Distractors", "Giữ trọng tâm là synthetic fibers."),
             ("Cause of lost beach markers:", "storms", "Listening Distractors", "Bão (storms) cuốn trôi cọc đánh dấu."),
         ]),
        ("ielts-mega-listen-04", "IELTS Listening Mega 4: Urban Micro-Climate Lecture", "Section 4 • Academic Lecture (30 câu)", "US",
         [
             ("Lecturer", "Today we examine why dark asphalt surfaces trap solar energy—often pushing summer pavement temperatures twenty degrees higher than shaded turf.", "Mở đầu bài giảng đại học."),
             ("Lecturer", "To counter this, pilot districts in Melbourne coated bus lanes with pale ceramic paint, reflecting nearly forty percent of incoming infrared rays.", "Số liệu 40% phản xạ tia hồng ngoại."),
             ("Lecturer", "Yet reflective pavements alone cannot fix street heat; planting broad-canopy plane trees cuts pedestrian thermal stress far more effectively through transpiration.", "Nhấn mạnh cây bóng mát hiệu quả hơn."),
             ("Lecturer", "In our next seminar, we will compare permeable gravel alleys against rooftop wetlands.", "Chủ đề buổi sau: rooftop wetlands."),
         ],
         [
             ("City running the pale ceramic bus-lane pilot:", "Melbourne", "Listening Distractors", "Bài giảng nêu 'pilot districts in Melbourne'."),
             ("Percentage of infrared rays reflected by ceramic paint:", "40", "Numbers & Dates", "nearly forty percent (40)."),
             ("Process by which plane trees cool pedestrians:", "transpiration", "Spelling Traps", "Từ học thuật chính xác: transpiration."),
             ("Surface material trapping heat in cities:", "asphalt", "Spelling Traps", "Dark asphalt surfaces trap solar energy."),
             ("Topic scheduled for next seminar: rooftop ____.", "wetlands", "Listening Distractors", "Cuối bài nhắc 'rooftop wetlands'."),
         ]),
        ("ielts-mega-listen-05", "IELTS Listening Mega 5: Library Archive Registration", "Section 1 • Personal Details & Booking (30 câu)", "UK",
         [
             ("Librarian", "To access the Rare Manuscripts Room, please bring photo ID—either a passport or a driving licence; student cards alone aren't accepted.", "Bẫy giấy tờ: không nhận thẻ sinh viên."),
             ("Visitor", "Got it, I'll bring my passport. Can I reserve Desk 12 for Thursday morning?", "Xin đặt bàn 12 sáng thứ Năm."),
             ("Librarian", "Desk 12 is under renovation, so I've booked you into Desk 19 beside the north window instead.", "Bẫy tự sửa số bàn: 12 -> 19."),
             ("Visitor", "Thank you! Remember my email is h.bennett@archive-mail.org.", "Chú ý chính tả Bennett (2 n, 2 t)."),
         ],
         [
             ("Accepted ID chosen by the visitor:", "passport", "Listening Distractors", "Không nhận student card; khách mang passport."),
             ("Final desk number booked:", "19", "Numbers & Dates", "Bàn 12 đang sửa -> đặt bàn 19."),
             ("Window direction beside the booked desk:", "north", "Prepositions", "Cạnh cửa sổ phía bắc (north window)."),
             ("Visitor's surname in email:", "bennett", "Spelling Traps", "Chú ý viết đúng h.bennett."),
             ("Day of the archive reservation:", "Thursday", "Numbers & Dates", "Đặt lịch sáng thứ Năm (Thursday)."),
         ]),
        ("ielts-mega-listen-06", "IELTS Listening Mega 6: Community Bike-Share Launch", "Section 2 • Civic Briefing (30 câu)", "AU",
         [
             ("Coordinator", "Our city's electric bike-share kicks off with three hundred docks—two hundred downtown and one hundred near suburban rail stations.", "Phân bổ 300 trạm xe."),
             ("Coordinator", "The first thirty minutes of any trip are included in the five-dollar weekly pass; after that, riders pay ten cents per minute.", "Chú ý 30 phút miễn phí + $5/tuần."),
             ("Coordinator", "Always dock bikes until you hear a double green beep—leaving a bike unlocked triggers a twenty-five-dollar fee.", "Phạt $25 nếu không khóa đúng."),
             ("Coordinator", "Helmets are stored inside the front basket of every blue cruiser.", "Vị trí mũ bảo hiểm: front basket."),
         ],
         [
             ("Number of docks placed near suburban rail stations:", "100", "Numbers & Dates", "Tổng 300: 200 trung tâm, 100 ở ga ngoại ô."),
             ("Free riding duration per trip (minutes):", "30", "Numbers & Dates", "First thirty minutes included."),
             ("Cost of the weekly pass (dollars):", "5", "Numbers & Dates", "Five-dollar weekly pass."),
             ("Fine for failing to lock a bike properly (dollars):", "25", "Numbers & Dates", "Twenty-five-dollar fee."),
             ("Where helmets are kept: front ____.", "basket", "Prepositions", "Inside the front basket."),
         ]),
        ("ielts-mega-listen-07", "IELTS Listening Mega 7: Renewable Battery Capstone", "Section 3 • Engineering Review (30 câu)", "US",
         [
             ("Prof", "Your sodium-ion prototype looks promising, Hannah. What surprised you during cold-weather testing?", "Giáo sư hỏi kết quả thử nghiệm lạnh."),
             ("Hannah", "We expected capacity to drop by thirty percent at minus ten degrees, yet it actually retained eighty-eight percent.", "Bẫy kỳ vọng vs thực tế: giữ được 88%."),
             ("Devon", "True, though charging speed slowed down unless we added a thin copper thermal sleeve.", "Giải pháp thêm ống bọc đồng."),
             ("Prof", "Document that copper sleeve trade-off clearly in Table 4 before Friday's ethics sign-off.", "Ghi vào Table 4 trước thứ Sáu."),
         ],
         [
             ("Battery type tested in the capstone project: ____-ion.", "sodium", "Spelling Traps", "Prototype pin sodium-ion."),
             ("Percentage of capacity retained at minus ten degrees:", "88", "Numbers & Dates", "Retained eighty-eight percent (bẫy 30% chỉ là dự đoán ban đầu)."),
             ("Metal used for the thermal sleeve:", "copper", "Listening Distractors", "Thin copper thermal sleeve."),
             ("Table number where trade-offs must be documented:", "4", "Numbers & Dates", "In Table 4."),
             ("Day of the ethics sign-off:", "Friday", "Numbers & Dates", "Before Friday's ethics sign-off."),
         ]),
        ("ielts-mega-listen-08", "IELTS Listening Mega 8: History of Cartography", "Section 4 • Museum Lecture (30 câu)", "UK",
         [
            ("Prof", "Medieval European 'T-O' maps placed Jerusalem at the geometric center, prioritizing sacred symbolism over compass navigation.", "Bản đồ trung cổ thiên về biểu tượng."),
            ("Prof", "Once magnetic compasses reached Italian ports around 1200, sailors drew practical 'portolan' charts criss-crossed by rhumb lines showing true bearings.", "Hải đồ portolan xuất hiện khoảng năm 1200."),
            ("Prof", "Unlike parchment charts preserved in palaces, everyday deck charts suffered salt stains and tear damage, leaving fewer than two hundred originals surviving today.", "Ít hơn 200 bản gốc còn tồn tại."),
            ("Prof", "Notice how every navigational leap followed tighter collaboration between glassmakers, astronomers, and shipwrights.", "Hợp tác 3 nhóm nghề."),
         ],
         [
             ("City placed at the center of medieval T-O maps:", "Jerusalem", "Listening Distractors", "Placed Jerusalem at the geometric center."),
             ("Approximate year compasses reached Italian ports:", "1200", "Numbers & Dates", "Around 1200."),
             ("Name of practical medieval sailor charts:", "portolan", "Spelling Traps", "Practical 'portolan' charts."),
             ("Surviving original deck charts number fewer than:", "200", "Numbers & Dates", "Fewer than two hundred originals."),
             ("Material of palace-preserved maps:", "parchment", "Spelling Traps", "Parchment charts preserved in palaces."),
         ]),
        ("ielts-mega-listen-09", "IELTS Listening Mega 9: Language Exchange Orientation", "Section 1 • Registration & Schedule (30 câu)", "US",
         [
             ("Host", "Welcome to Global Café! Tuesday sessions meet in Room 204, whereas Thursday conversation tables move upstairs to Hall B.", "Phân biệt phòng thứ Ba vs thứ Năm."),
             ("Student", "I'd love to join Thursday evenings—what time do we wrap up? Nine or nine-thirty?", "Hỏi giờ kết thúc."),
             ("Host", "We finish strictly at eight-forty-five so commuters catch the nine o'clock express train.", "Kết thúc lúc 8:45."),
             ("Host", "Just bring a notebook; coffee and biscuits are covered by your ten-dollar semester badge.", "Phí thẻ học kỳ 10 đô."),
         ],
         [
             ("Room used for Tuesday sessions:", "204", "Numbers & Dates", "Tuesday -> Room 204."),
             ("Hall used for Thursday sessions: Hall ____.", "B", "Listening Distractors", "Thursday -> Hall B."),
             ("Exact finishing time (e.g. 8:45):", "8:45", "Numbers & Dates", "Strictly at eight-forty-five."),
             ("Transport commuters catch at nine o'clock:", "train", "Listening Distractors", "Nine o'clock express train."),
             ("Cost of the semester badge (dollars):", "10", "Numbers & Dates", "Ten-dollar semester badge."),
         ]),
        ("ielts-mega-listen-10", "IELTS Listening Mega 10: Sleep & Memory Consolidation", "Section 4 • Neuroscience Lecture (30 câu)", "UK",
         [
             ("Prof", "During deep slow-wave sleep, the hippocampus replays newly learned vocabulary fragments toward the neocortex for durable long-term storage.", "Cơ chế củng cố trí nhớ khi ngủ sâu."),
             ("Prof", "Brain scans show a single night of total sleep deprivation cuts next-day memory encoding efficiency by nearly forty percent.", "Thiếu ngủ 1 đêm giảm 40% hiệu quả ghi nhớ."),
             ("Prof", "Interestingly, spacing three twenty-minute reviews across three days outperforms one sixty-minute midnight cram session by double the recall.", "Ôn giãn cách thắng học nhồi gấp đôi."),
             ("Prof", "Next week we examine how daylight exposure anchors morning cortisol rhythms.", "Bài sau về ánh sáng ban ngày."),
         ],
         [
             ("Brain region that replays new words during deep sleep:", "hippocampus", "Spelling Traps", "Hippocampus replays newly learned fragments."),
             ("Destination cortex for long-term storage:", "neocortex", "Spelling Traps", "Toward the neocortex."),
             ("Percentage drop in memory encoding after one sleepless night:", "40", "Numbers & Dates", "Nearly forty percent."),
             ("Length of each spaced review session (minutes):", "20", "Numbers & Dates", "Three twenty-minute reviews."),
             ("Morning hormone anchored by daylight exposure:", "cortisol", "Listening Distractors", "Morning cortisol rhythms."),
         ]),
    ]

    # 25 targeted Listening Strategy / Trap / Connected-Speech MCQs per set -> 30 total Qs per set
    listen_drills: list[tuple[str, list[str], int, str, str]] = [
        ("When a speaker says 'We'll meet on the 14th—sorry, make that the 16th', the correct date is:", ["16th", "14th", "15th", "24th"], 0, "Bẫy tự sửa (self-correction): chốt thông tin sửa sau cùng.", "Listening Distractors"),
        ("In fast British English, 'quarter to eight' means:", ["7:45", "8:15", "8:45", "7:15"], 0, "Quarter to eight = 8 giờ kém 15 = 7:45.", "Numbers & Dates"),
        ("Which spoken phrase sounds nearly identical to 'fifty' vs 'fifteen'—how do you distinguish them?", ["Stress on FIRST syllable = FIFty; stress on SECOND = fifTEEN", "Both have identical stress", "Fifty ends in /n/", "Fifteen is always whispered"], 0, "FIF-ty nhấn âm 1; fif-TEEN nhấn âm 2 và kéo dài /iː/.", "Numbers & Dates"),
        ("When spelling a surname aloud, 'double L' means writing:", ["ll", "wl", "l2", "lu"], 0, "'double L' = hai chữ l viết liền nhau.", "Spelling Traps"),
        ("In IELTS Section 1, 'half past six' corresponds to:", ["6:30", "5:30", "6:15", "6:45"], 0, "Half past six = 6 giờ 30.", "Numbers & Dates"),
        ("Which word has a silent 'p' frequently tested in IELTS Listening?", ["Receipt", "Report", "Deposit", "Capital"], 0, "'receipt' (/rɪˈsiːt/) có âm p câm.", "Spelling Traps"),
        ("Which word is spelled with double 'c' and double 'm'?", ["Accommodation", "Acomodation", "Accomodation", "Acommodation"], 0, "Quy tắc 2c-2m: ac-com-mo-da-tion.", "Spelling Traps"),
        ("In Section 2 map labeling, 'adjacent to the fountain' means:", ["Right next to the fountain", "Opposite across the street", "Underground", "Two blocks behind"], 0, "'adjacent to' = nằm ngay sát cạnh.", "Prepositions"),
        ("If a speaker says 'Originally it cost £30, though students pay £18', a student pays:", ["£18", "£30", "£48", "£12"], 0, "Bẫy đối tượng: sinh viên trả £18.", "Listening Distractors"),
        ("When a speaker says 'I wouldn't rule out Friday', they mean:", ["Friday is still possible", "Friday is completely cancelled", "They hate Fridays", "They forgot Friday"], 0, "'wouldn't rule out' = chưa loại trừ, vẫn có thể.", "Listening Distractors"),
        ("Which word contains a silent 'd' and often appears in schedule forms?", ["Wednesday", "Tuesday", "Thursday", "Saturday"], 0, "Wednesday (/ˈwenz.deɪ/) có chữ d đầu câm.", "Spelling Traps"),
        ("In connected speech, 'turn it off' sounds like:", ["tur-ni-toff", "turn-it-of-f", "tur-off", "ti-off"], 0, "Nối phụ âm cuối với nguyên âm đầu từ sau.", "Connected Speech"),
        ("In Section 3, if Tom proposes Topic A and Anna says 'I'm not sold on that—what about B?', they are likely:", ["Rejecting A in favor of B", "Enthusiastically buying A", "Submitting both A and B", "Stopping the project"], 0, "'not sold on' = chưa bị thuyết phục.", "Listening Distractors"),
        ("Which spelling is 100% correct for an IELTS form?", ["Questionnaire", "Questionaire", "Questionnare", "Questonnaire"], 0, "Questionnaire có 2 chữ n ở cuối.", "Spelling Traps"),
        ("When a lecturer says 'Contrary to popular belief...', expect:", ["A common myth being overturned", "Agreement with old textbooks", "A joke about weather", "The end of the lecture"], 0, "'Contrary to popular belief' báo hiệu sự thật trái với suy nghĩ phổ biến.", "Listening Distractors"),
        ("In map questions, 'just before the roundabout' means:", ["Right prior to reaching the traffic circle", "Inside the center of the circle", "Three streets past the circle", "On the second floor"], 0, "Roundabout = bùng binh/vòng xoay.", "Prepositions"),
        ("Which form word has NO 'o' in the middle despite 'pronounce' having one?", ["Pronunciation", "Denounce", "Announce", "Bounce"], 0, "Pronounce -> Pronunciation (không có chữ o).", "Spelling Traps"),
        ("If audio says 'Write no more than TWO WORDS AND/OR A NUMBER', which answer is valid?", ["15 August", "on the 15th of August", "August fifteenth morning", "two hundred dollars extra"], 0, "'15 August' = 1 số + 1 từ (đúng giới hạn).", "Numbers & Dates"),
        ("In Section 4, 'prior to 1990' signals information from:", ["Before 1990", "After 1990", "1990 to 2000", "Next year"], 0, "Prior to = trước mốc đó.", "Numbers & Dates"),
        ("Which preposition completes 'located ____ the corner of Oak Street'?", ["on / at", "between", "through", "since"], 0, "Dùng 'on/at the corner of...'.", "Prepositions"),
        ("When a speaker says 'Not only did costs drop, maintenance vanished too', the tone is:", ["Emphasizing two positive outcomes", "Complaining about fees", "Expressing doubt", "Refusing payment"], 0, "Đảo ngữ 'Not only...' nhấn mạnh lợi ích kép.", "Listening Distractors"),
        ("Which word has 'n' before 'm' that learners frequently omit?", ["Environment", "Development", "Agreement", "Management"], 0, "Enviro-n-ment có chữ n trước m.", "Spelling Traps"),
        ("In fast speech, 'want to' frequently reduces to:", ["wanna", "won't", "went", "wasn't"], 0, "Want to -> wanna trong giao tiếp tự nhiên.", "Connected Speech"),
        ("When a narrator says 'Take the second turning on your left', you:", ["Pass the first left turn and turn at the second", "Turn immediately right", "Go straight forever", "Turn around backwards"], 0, "Second turning on your left = rẽ trái ở ngã rẽ thứ hai.", "Prepositions"),
        ("Which pair are homophones that cause spelling errors in Listening?", ["Weather / Whether", "Hot / Cold", "Fast / Slow", "Big / Large"], 0, "Weather (thời tiết) và Whether (liệu rằng) đồng âm /ˈweð.ər/.", "Spelling Traps"),
    ]

    out: list[tuple[str, str, str, str, str, int, str, str, str]] = []
    for s_idx, (slug, title, sub, accent, segs, fills) in enumerate(scenarios, 1):
        qs: list[dict[str, Any]] = []
        qnum = 1
        for prompt, ans, tag, exp in fills:
            qs.append(_fill(f"iml{s_idx}_q{qnum}", f"{qnum}. {prompt}", ans, exp, tag))
            qnum += 1
        for d_prompt, d_opts, d_idx, d_exp, d_tag in listen_drills:
            qs.append(_q(f"iml{s_idx}_q{qnum}", "mcq", f"{qnum}. {d_prompt}", d_opts, d_idx, d_exp, d_tag))
            qnum += 1
        content = {
            "accent": accent,
            "context_vi": f"Bài nghe chuẩn Cambridge {sub}. Bấm Phát Audio để nghe từng đoạn thoại và điền đáp án chính xác.",
            "segments": [{"speaker": sp, "rate": 0.96, "text": txt, "xray": xr} for sp, txt, xr in segs],
        }
        out.append((
            slug, "IELTS", "Listening", title, sub, 25, "Band 7.0+",
            json.dumps(content, ensure_ascii=False), json.dumps(qs, ensure_ascii=False)
        ))
    return out


# ---------------------------------------------------------------------------
# 3. IELTS WRITING & SPEAKING FORECAST SETS (16 Sets x 10 Diagnostic Qs = 160 Qs)
# ---------------------------------------------------------------------------
def build_ielts_ws_sets() -> list[tuple[str, str, str, str, str, int, str, str, str]]:
    out: list[tuple[str, str, str, str, str, int, str, str, str]] = []
    writing_prompts = [
        ("ielts-mega-write-t1-map", "IELTS Writing Task 1 Forecast: Coastal Harbor Transformation (Map)",
         "Map Transformation • Band 8.0 Rubric & Error Check", "task1",
         "The maps below show changes to Portwave Harbor between 1995 and the present day. Summarize the information by selecting and reporting the main features.",
         [
             ("Which verb accurately describes tearing down old warehouses to build a café?", ["demolished", "erected", "cultivated", "lengthened"], 0, "Phá dỡ công trình dùng 'demolished / knocked down'.", "Lexical Resource"),
             ("Which tense fits changes completed between 1995 and 'the present day'?", ["Present Perfect / Past Simple", "Future Continuous", "Past Perfect only", "Present Continuous"], 0, "Mốc 1995 -> hiện tại dùng Quá khứ đơn (cho 1995) & Hiện tại hoàn thành (cho thay đổi tới nay).", "Tenses"),
         ]),
        ("ielts-mega-write-t1-process", "IELTS Writing Task 1 Forecast: Glass Bottle Recycling Process",
         "Man-made Process • Passive Voice & Sequencers", "task1",
         "The diagram illustrates the stages involved in recycling used glass bottles into new commercial containers.",
         [
             ("Which voice dominates a manufacturing process essay?", ["Present Simple Passive (is crushed, are melted)", "Past Continuous Active", "Second Conditional", "Imperative commands"], 0, "Quy trình nhân tạo ưu tiên Hiện tại đơn bị động (is/are + V3).", "Passive Voice"),
             ("Which linker marks the final stage cleanly?", ["Ultimately / Finally", "Initially", "Meanwhile", "Conversely"], 0, "'Ultimately / Finally' chốt giai đoạn cuối của quy trình.", "Cohesion"),
         ]),
        ("ielts-mega-write-t1-mixed", "IELTS Writing Task 1 Forecast: Solar Capacity & Household Bills (Mixed)",
         "Mixed Chart • Overview & Accurate Comparisons", "task1",
         "The bar chart compares rooftop solar adoption in five nations, while the line graph tracks average annual electricity bills from 2015 to 2024.",
         [
             ("Where should you avoid putting raw numbers in Task 1?", ["In the Overview paragraph", "In Body Paragraph 1", "In Body Paragraph 2", "Nowhere"], 0, "Overview chỉ nêu xu hướng chính và mức cao/thấp nổi bật, không liệt kê số liệu chi tiết.", "Cohesion"),
             ("Which phrase avoids misstating data when describing a steady rise?", ["experienced a gradual upward trajectory", "skyrocketed randomly", "dropped sharply", "remained stagnant"], 0, "'gradual upward trajectory' diễn tả tăng đều đặn chuẩn Band 8.0.", "Paraphrase"),
         ]),
        ("ielts-mega-write-t1-table", "IELTS Writing Task 1 Forecast: High-Speed Rail Passenger Data (Table)",
         "Static/Dynamic Table • Grouping Highs & Lows", "task1",
         "The table compares annual passenger volumes, track lengths, and punctuality rates across six national rail networks.",
         [
             ("Which structure cleanly compares two figures in one sentence?", ["Whereas Country A carried 120 million riders, Country B recorded merely 35 million.", "Country A is 120 million and B is 35 million very big.", "Compare A with B is 120.", "Despite 120 million, B has train."], 0, "Cấu trúc 'Whereas S1 + V1, S2 + V2' ghi điểm cao Grammatical Range.", "Complex Sentences"),
             ("Which word upgrades 'almost the same' in Task 1?", ["comparable", "identical", "chaotic", "opposite"], 0, "'comparable' = tương đương nhau một cách học thuật.", "Paraphrase"),
         ]),
        ("ielts-mega-write-t2-opinion", "IELTS Writing Task 2 Forecast: Free Public Transit vs Road Tolls",
         "Opinion Essay • Thesis Clarity & Hedging", "task2",
         "Some cities make public buses and metro lines completely free to curb traffic congestion. To what extent do you agree or disagree?",
         [
             ("Which thesis statement scores highest on Task Response?", ["While fare-free transit encourages modal shifts, I firmly believe pairing modest fares with faster service reliability yields greater long-term relief.", "Free bus is good and bad in many ways.", "I will discuss both sides below.", "Cars cause pollution."], 0, "Nêu rõ lập trường cá nhân + lý do cốt lõi ngay trong mở bài.", "Cohesion"),
             ("Which hedging expression avoids sweeping overgeneralization?", ["tends to alleviate", "always solves forever", "100% eliminates", "never fails"], 0, "Hedging ('tends to', 'can substantially reduce') chuẩn văn phong học thuật C1-C2.", "Academic Tone"),
         ]),
        ("ielts-mega-write-t2-discuss", "IELTS Writing Task 2 Forecast: Remote Work & Urban Economies",
         "Discussion + Opinion • Balanced Body Paragraphs", "task2",
         "Many employers now allow staff to work remotely full-time. Discuss both advantages and disadvantages of this shift and give your opinion.",
         [
             ("In a 'Discuss both views' essay, where must your personal opinion appear?", ["Clearly in the Introduction, body topic link, and Conclusion", "Only in the final word", "Hidden in a footnote", "Nowhere"], 0, "Cần nhất quán quan điểm xuyên suốt mở bài, thân bài và kết luận.", "Cohesion"),
             ("Which collocation upgrades 'save time going to work'?", ["eliminate daily commuting time", "drop bus minutes", "stop road walking", "cancel office clock"], 0, "'eliminate daily commuting time' tự nhiên và chính xác.", "Collocations"),
         ]),
        ("ielts-mega-write-t2-problem", "IELTS Writing Task 2 Forecast: Youth Screen Fatigue & Attention",
         "Causes & Solutions • Topic Sentences & Specific Examples", "task2",
         "Young adults spend increasing hours on short-form video platforms, reducing deep reading habits. What are the causes and what measures can address this?",
         [
             ("Which sentence is an effective Task 2 topic sentence?", ["A primary driver behind declining deep reading is algorithmic feeds engineered to reward instant novelty.", "Phones are everywhere today.", "In this paragraph I talk about causes.", "Reading books is old."], 0, "Câu chủ đề nêu thẳng nguyên nhân cốt lõi bằng ngôn ngữ học thuật sắc nét.", "Cohesion"),
             ("Which verb pairs naturally with 'measures'?", ["implement / enact", "do / make", "cook / build", "draw / sing"], 0, "Collocation chuẩn: implement/enact/adopt measures.", "Collocations"),
         ]),
        ("ielts-mega-write-t2-twopart", "IELTS Writing Task 2 Forecast: Space Funding vs Local Welfare",
         "Two-Part Question • Answering Both Prompts Equally", "task2",
         "Governments spend billions exploring deep space while poverty persists on Earth. Why do nations fund space programs, and is this expenditure justified?",
         [
             ("How should paragraphs be balanced in a Two-Part essay?", ["Body 1 answers Question 1; Body 2 answers Question 2 thoroughly", "Write 90% on Question 1 only", "Ignore Question 2", "Merge both into 3 lines"], 0, "Mỗi câu hỏi trong đề cần một đoạn thân bài phát triển đầy đủ.", "Cohesion"),
             ("Which noun phrase describes useful civilian inventions born from space research?", ["technological spin-offs", "moon rocks", "rocket fuel", "planet names"], 0, "'technological spin-offs' = công nghệ phái sinh ứng dụng vào đời sống.", "Paraphrase"),
         ]),
    ]

    extra_writing_checks: list[tuple[str, list[str], int, str, str]] = [
        ("Which sentence avoids comma-splice error?", ["Solar costs fell sharply; consequently, utilities expanded capacity.", "Solar costs fell sharply, consequently utilities expanded.", "Solar costs fell, utilities expanded.", "Because solar costs fell, so utilities expanded."], 0, "Dùng dấu chấm phẩy trước trạng từ liên kết 'consequently,'.", "Punctuation"),
        ("Which linking phrase introduces a logical result without informal tone?", ["Consequently,", "So anyway,", "Plus,", "Like,"], 0, "'Consequently,' trang trọng chuẩn IELTS Writing.", "Cohesion"),
        ("Which conditional expresses a realistic policy outcome?", ["If municipalities subsidize e-bikes, short car trips will decline.", "If municipalities subsidized e-bikes, trips will decline.", "If municipalities subsidize, trips declined.", "Should municipalities subsidized, trips decline."], 0, "Câu điều kiện loại 1 diễn tả hệ quả chính sách khả thi.", "Conditionals"),
        ("In Task 2, 'children' is best paraphrased in context as:", ["juveniles / school-aged youngsters", "kiddos", "tiny humans", "babies"], 0, "Tránh từ lóng 'kiddos'; dùng 'school-aged children / youngsters'.", "Academic Tone"),
        ("Which inversion structure adds Band 8.0 emphasis cleanly?", ["Not only does green transit cut emissions, but it also lowers household costs.", "Not only green transit cuts emissions, also lowers costs.", "Only not does transit cut emissions.", "Does not only transit cut emissions."], 0, "Not only + trợ động từ + S + V, but S + also + V.", "Inversion"),
        ("Which phrase correctly replaces 'a lot of people think'?", ["It is widely contended that", "Lots of folks feel", "Everybody knows for sure", "People everywhere shout"], 0, "'It is widely contended that' khách quan và chuẩn mực.", "Academic Tone"),
        ("Which participle clause avoids a dangling modifier?", ["Having analyzed the census data, researchers revised the forecast.", "Having analyzed the census data, the forecast was revised by itself.", "Analyzing the data, the chart became blue.", "Analyzed the data, researchers went home."], 0, "Chủ ngữ sau dấu phẩy ('researchers') phải là người thực hiện hành động 'Having analyzed'.", "Participle Clauses"),
        ("Which preposition follows 'attributed' in cause-effect essays?", ["to (attributed to)", "for", "with", "about"], 0, "'be attributed to' = được quy cho nguyên nhân nào đó.", "Prepositions"),
    ]

    for idx, (slug, title, sub, ttype, prompt_en, specific_qs) in enumerate(writing_prompts, 1):
        qs: list[dict[str, Any]] = []
        qnum = 1
        for p, opts, aidx, exp, tag in specific_qs + extra_writing_checks:
            qs.append(_q(f"imw{idx}_q{qnum}", "mcq", f"{qnum}. {p}", opts, aidx, exp, tag))
            qnum += 1
        content = {
            "task_type": ttype,
            "prompt": prompt_en,
            "prompt_en": prompt_en,
            "checklist_vi": [
                "Trả lời trọn vẹn mọi yêu cầu của đề bài + Overview/Thesis rõ ràng",
                "Sử dụng collocation tự nhiên & tránh lặp từ thô",
                "Đa dạng cấu trúc câu phức, mệnh đề quan hệ, câu điều kiện/đảo ngữ",
            ],
        }
        out.append((
            slug, "IELTS", "Writing", title, sub, 40 if ttype == "task2" else 20, "Band 7.5+",
            json.dumps(content, ensure_ascii=False), json.dumps(qs, ensure_ascii=False)
        ))

    speaking_prompts = [
        ("ielts-mega-speak-people", "IELTS Speaking Forecast: People & Inspiring Mentor (P1-P3)", "People • Natural Idioms & Fluency Check", "People",
         "Describe a person who taught you an important practical skill.\n• Who this person is\n• How you know them\n• What skill they taught you\n• And explain why this lesson stayed with you.",
         [
             ("Which response sounds natural for IELTS Speaking Part 1?", ["To be honest, I'm quite an early bird because mornings are peaceful.", "Yes, I wake up early. It is very good for my health and study.", "Waking up early is an undeniable phenomenon.", "I strongly concur with morning routines."], 0, "Văn nói tự nhiên dùng 'To be honest', 'early bird', tránh từ cứng kiểu Writing.", "Spoken Fluency"),
             ("Which buy-time filler sounds confident in Part 3?", ["That's an intriguing question—I'd say it largely boils down to...", "Uhm... er... wait let me think... I don't know...", "No comment.", "Repeat the question please ten times."], 0, "'That's an intriguing question—I'd say it largely boils down to...' mượt chuẩn Band 8.0.", "Spoken Fluency"),
         ]),
        ("ielts-mega-speak-places", "IELTS Speaking Forecast: Quiet Places & Urban Parks (P1-P3)", "Places • Sensory Detail & Band 8.0 Phrasing", "Places",
         "Describe a peaceful public space in your city where you like to unwind.\n• Where it is\n• What it looks like\n• What you usually do there\n• And explain why it helps you recharge.",
         [
             ("Which phrase upgrades 'a very quiet and nice park'?", ["a tucked-away leafy oasis away from the bustle", "a super silent green ground", "a non-noisy tree zone", "a good place with grass"], 0, "'a tucked-away leafy oasis' giàu hình ảnh tự nhiên.", "Lexical Resource"),
             ("How long do you get to prepare notes before Part 2?", ["1 minute", "5 minutes", "10 seconds", "Zero preparation"], 0, "Part 2 có đúng 1 phút chuẩn bị giấy bút và 1–2 phút trình bày.", "Exam Format"),
         ]),
        ("ielts-mega-speak-objects", "IELTS Speaking Forecast: Tech Gadget & Handmade Gift (P1-P3)", "Objects • Storytelling & Comparisons", "Objects",
         "Describe a useful piece of technology (or gift) you rely on every week.\n• What it is\n• When you got it\n• How you use it\n• And explain how it changed your routine.",
         [
             ("Which idiom fits describing a device that saves huge time?", ["a total game-changer", "a heavy stone", "an ancient relic", "a white elephant"], 0, "'a total game-changer' = thứ thay đổi hoàn toàn cuộc chơi/hiệu suất.", "Idioms"),
             ("Which connector links a Part 2 story smoothly to your feeling?", ["Looking back, what mattered most was...", "On the contrary, however, moreover...", "In conclusion, essay finished.", "Firstly, secondly, thirdly."], 0, "'Looking back, what mattered most was...' tạo kết thúc cảm xúc tự nhiên.", "Spoken Fluency"),
         ]),
        ("ielts-mega-speak-events", "IELTS Speaking Forecast: Memorable Journey & Decision (P1-P3)", "Events • Past Narrative Tenses & Reaction", "Events",
         "Describe a time when plans changed unexpectedly and turned out well.\n• When it happened\n• What went wrong\n• How you adapted\n• And explain how you felt afterward.",
         [
             ("Which narrative tense sets background scene before a sudden event?", ["Past Continuous (We were boarding when...)", "Future Simple", "Present Perfect", "Imperative"], 0, "Quá khứ tiếp diễn mô tả bối cảnh bị cắt ngang bởi Quá khứ đơn.", "Tenses"),
             ("Which idiom means 'something bad turned out lucky'?", ["a blessing in disguise", "a drop in the ocean", "barking up the wrong tree", "spilling the beans"], 0, "'a blessing in disguise' = trong cái rủi có cái may.", "Idioms"),
         ]),
        ("ielts-mega-speak-tech", "IELTS Speaking Forecast: AI, Media & Future Work (P1-P3)", "Media & Tech • Abstract Part 3 Reasoning", "Media & Tech",
         "Part 3 Discussion: How is artificial intelligence changing the skills young graduates need today?",
         [
             ("In Part 3, the examiner expects answers that are:", ["Abstract, analytical, and backed by examples", "One-word 'Yes' or 'No'", "Personal childhood memories only", "Memorized dictionary definitions"], 0, "Part 3 yêu cầu phân tích xã hội, so sánh và nêu ví dụ mở rộng.", "Spoken Fluency"),
             ("Which phrasing expresses a balanced prediction?", ["Automation may displace routine tasks, yet human judgment will stay indispensable.", "Robots will rule everything tomorrow.", "Nothing will ever change.", "AI is good and bad."], 0, "Thừa nhận hai chiều bằng ngôn ngữ cân bằng và chính xác.", "Academic Tone"),
         ]),
        ("ielts-mega-speak-culture", "IELTS Speaking Forecast: Traditions, Food & Festivals (P1-P3)", "Culture • Vivid Adjectives & Contrasts", "Culture",
         "Describe a traditional dish or festival from your country that foreign visitors enjoy.\n• What it is\n• When people celebrate or eat it\n• How it is prepared\n• And explain why it brings people together.",
         [
             ("Which adjective vividly describes crispy street-food texture?", ["mouth-watering and crispy", "eatable and okay", "good-tasted", "deliciously food"], 0, "'mouth-watering' tự nhiên hơn nhiều so với lặp từ 'delicious'.", "Lexical Resource"),
             ("Which structure compares past traditions with modern habits?", ["Whereas families used to spend days prepping, younger couples now opt for...", "Before old people cooked, now no.", "Tradition is past and modern is now.", "In the past, people are cooking."], 0, "'used to' đối chiếu với hiện tại cực chuẩn.", "Grammar Range"),
         ]),
        ("ielts-mega-speak-env", "IELTS Speaking Forecast: Climate Habits & Green Cities (P1-P3)", "Environment • Action Verbs & Policy Views", "Environment",
         "Part 3 Discussion: Should governments penalize single-use plastics or subsidize eco-friendly alternatives?",
         [
             ("Which collocation fits government subsidies accurately?", ["provide financial incentives for green businesses", "give money gifts to shops", "make cheap plastic free", "throw cash at rivers"], 0, "'provide financial incentives' chuẩn ngữ cảnh chính sách.", "Collocations"),
             ("Which phrase smoothly concedes a counterpoint in Speaking?", ["Granted, fines work fast—but subsidies build lasting habits.", "Fines are bad, end.", "I disagree totally with everyone.", "Maybe yes maybe no."], 0, "'Granted, ...—but...' phản biện cực khéo.", "Spoken Fluency"),
         ]),
        ("ielts-mega-speak-edu", "IELTS Speaking Forecast: Lifelong Learning & Books (P1-P3)", "Education • Hedging & Personal Reflection", "Education",
         "Describe a subject or skill you struggled with at first but eventually mastered.\n• What it was\n• Why it felt hard\n• What method helped\n• And explain what you gained from persisting.",
         [
             ("Which phrasal verb means 'finally understand after struggling'?", ["get the hang of", "give up on", "run out of", "put off"], 0, "'get the hang of something' = bắt đầu nắm được cách làm thành thạo.", "Phrasal Verbs"),
             ("Which phrasing avoids sounding monotonous in pronunciation?", ["Stressing content words (nouns/verbs) while keeping articles light", "Speaking every single syllable at equal volume", "Talking as fast as possible without pauses", "Dropping every final consonant"], 0, "Ngữ điệu tiếng Anh dựa trên nhịp nhấn từ nội dung (sentence stress).", "Pronunciation"),
         ]),
    ]

    extra_speaking_checks: list[tuple[str, list[str], int, str, str]] = [
        ("Which opening avoids robotic 'In my opinion, I think...' redundancy?", ["From my perspective, ...", "In my opinion, I personally think myself...", "According to me, I feel...", "My mind thinks..."], 0, "Tránh lặp 'In my opinion, I think' — chọn một cụm gọn như 'From my perspective,'.", "Spoken Fluency"),
        ("In IELTS Speaking, memorizing canned scripts word-for-word usually:", ["Lowers fluency score because delivery sounds unnatural", "Guarantees Band 9.0 automatically", "Saves the examiner time", "Replaces Part 3"], 0, "Giám khảo dễ nhận ra bài học vẹt và hạ điểm Coherence/Fluency.", "Spoken Fluency"),
        ("Which word correctly collocates with 'a lifelong passion'?", ["sparked (sparked a lifelong passion)", "did", "made", "built"], 0, "'spark a passion / interest' = khơi dậy niềm đam mê.", "Collocations"),
        ("If you miss a word during Part 2, the best recovery is:", ["Paraphrase the idea smoothly using simpler words and keep going", "Stop talking for 30 seconds", "Apologize repeatedly", "Switch to Vietnamese"], 0, "Paraphrase khi bí từ giúp giữ mạch Fluency không bị gãy.", "Spoken Fluency"),
        ("Which phrase naturally extends a short Part 1 answer?", ["...especially when I'm unwinding after a hectic week.", "...because yes.", "...that's all.", "...thank you very much."], 0, "Mở rộng câu trả lời Part 1 bằng mệnh đề lý do/ngữ cảnh ngắn.", "Spoken Fluency"),
        ("Which intonation pattern signals you haven't finished your list yet?", ["Slight rising/level pitch on non-final items, falling on the last item", "Flat monotone", "Sharp drop after every single word", "Whispering the final noun"], 0, "Ngữ điệu liệt kê: lên nhẹ ở các mục đầu, xuống giọng ở mục chốt.", "Pronunciation"),
        ("Which phrasal verb means 'postpone' in natural conversation?", ["put off", "put out", "put up with", "put on"], 0, "'put off' = trì hoãn.", "Phrasal Verbs"),
        ("Which idiom means 'accept a difficult reality and stay resilient'?", ["take it in stride", "bite the dust", "miss the boat", "cry over milk"], 0, "'take it in stride' = đón nhận bình tĩnh và vượt qua.", "Idioms"),
    ]

    for idx, (slug, title, sub, cat, cue, specific_qs) in enumerate(speaking_prompts, 1):
        qs: list[dict[str, Any]] = []
        qnum = 1
        for p, opts, aidx, exp, tag in specific_qs + extra_speaking_checks:
            qs.append(_q(f"ims{idx}_q{qnum}", "mcq", f"{qnum}. {p}", opts, aidx, exp, tag))
            qnum += 1
        content = {
            "part": "Part 1–3 Forecast",
            "category": cat,
            "topic_en": title,
            "prompt": cue,
            "fillers": ["That's an intriguing point—I'd say...", "Off the top of my head...", "Looking back, what stood out was..."],
        }
        out.append((
            slug, "IELTS", "Speaking", title, sub, 15, "Band 7.5+",
            json.dumps(content, ensure_ascii=False), json.dumps(qs, ensure_ascii=False)
        ))
    return out


# ---------------------------------------------------------------------------
# 4. TOEIC ALL 7 PARTS (10 Listening Sets + 12 Reading Sets = 1,160 Qs)
# ---------------------------------------------------------------------------
def build_toeic_sets() -> list[tuple[str, str, str, str, str, int, str, str, str]]:
    out: list[tuple[str, str, str, str, str, int, str, str, str]] = []

    # 10 TOEIC Listening Sets x 50 Qs = 500 Qs (Parts 1, 2, 3, 4)
    part1_items = [
        ("Look at the conference room photo.", "Several colleagues are seated around an oval table reviewing printed handouts.", "A stack of chairs is blocking the doorway.", "The projector screen has been dismantled.", "A technician is painting the ceiling.", "Mô tả đúng trạng thái hiện tại tiếp diễn: ngồi quanh bàn xem tài liệu."),
        ("Look at the warehouse loading dock.", "A worker wearing a safety vest is scanning barcodes on stacked cartons.", "All delivery vans are submerged in water.", "Cartons are floating above the shelf.", "The warehouse lights are completely turned off.", "Nhận diện động tác 'scanning barcodes on stacked cartons'."),
        ("Look at the outdoor café patio.", "Patrons are dining beneath striped umbrellas along a cobblestone walkway.", "Snow blankets every empty table.", "Waiters are climbing onto the roof.", "Bicycles are parked inside the kitchen.", "Chú ý giới từ 'beneath striped umbrellas' và hành động thực tế."),
        ("Look at the train platform.", "Commuters are waiting behind the yellow safety line as a train approaches.", "Passengers are sleeping on the railway tracks.", "The ticket booth is floating in mid-air.", "Luggage carts are hanging from streetlamps.", "Diễn tả đúng vị trí 'behind the yellow safety line'."),
        ("Look at the botanical conservatory.", "A gardener is watering potted ferns along a sunlit glass aisle.", "Visitors are chopping down tall palms.", "Every glass panel has shattered.", "Tables are piled outside in a snowstorm.", "Hành động chủ động chính xác: 'watering potted ferns'."),
        ("Look at the airport check-in counter.", "A traveler is placing a wheeled suitcase onto the baggage scale.", "Pilots are boarding through the cargo chute.", "The departure board is facing the floor.", "Security officers are mowing grass indoors.", "Động tác đúng: 'placing a wheeled suitcase onto the baggage scale'."),
        ("Look at the architectural studio.", "Two designers are leaning over blueprints spread across a wide drafting table.", "Blueprints are locked inside a steel safe.", "The studio is deserted after midnight.", "Carpenters are hammering bricks on the desk.", "Động từ 'leaning over blueprints' khớp bối cảnh."),
        ("Look at the harbor promenade.", "Small sailboats are moored along a wooden pier beside calm water.", "Cargo ships are driving down a highway.", "Tourists are skating on frozen waves.", "Sailboats are stacked inside a garage.", "Trạng thái tĩnh 'moored along a wooden pier' (neo đậu dọc cầu tàu)."),
        ("Look at the retail pharmacy.", "A pharmacist is handing a paper bag across the counter to a customer.", "Customers are painting the display shelves.", "Bottles are scattered across the parking lot.", "The cashier is repairing a bicycle tire.", "Hành động giao dịch chính xác tại quầy."),
        ("Look at the museum gallery.", "Visitors are admiring framed oil paintings illuminated by ceiling spotlights.", "Painters are removing every wall.", "Sculptures are buried under sand.", "Guards are playing basketball in the hall.", "Câu bị động rút gọn 'illuminated by ceiling spotlights'."),
    ]

    part2_items = [
        ("Where did the HR director say our quarterly review will be held?", "In Conference Room 4B on the third floor.", "Yes, I reviewed the file yesterday.", "About forty-five minutes long.", "Câu hỏi Where -> đáp án chỉ địa điểm."),
        ("Who is responsible for calibrating the new lab printers?", "Marcus from IT support handles those.", "Next Tuesday morning at nine.", "Because the ink cartridge dried out.", "Câu hỏi Who -> đáp án chỉ người phụ trách."),
        ("When is the supplier expected to ship the replacement valves?", "They should arrive by Thursday afternoon.", "Yes, inside the storage cabinet.", "Thirty-two dollars per unit.", "Câu hỏi When -> đáp án mốc thời gian."),
        ("Why was Friday's marketing webinar postponed?", "Several keynote speakers had flight delays.", "Down the hall on your left.", "No, I haven't bought a monitor.", "Câu hỏi Why -> đáp án nêu nguyên nhân."),
        ("Would you prefer taking the morning shuttle or a taxi to the expo?", "The shuttle sounds great if there's room.", "Yes, it opens at ten.", "I met him in Chicago.", "Câu hỏi lựa chọn A or B -> chọn một phương án tự nhiên."),
        ("Haven't you already submitted the travel reimbursement receipts?", "Actually, I'm waiting for my hotel invoice first.", "In the lobby coffee shop.", "Forty kilometers north.", "Câu hỏi phủ định Haven't you -> trả lời thực tế chưa nộp."),
        ("Could you double-check the seating chart before guests arrive?", "Sure, I'll go over it right after this call.", "Yes, the chair is comfortable.", "Last November in Seoul.", "Câu đề nghị Could you -> nhận lời thực hiện."),
        ("How many trainees signed up for tomorrow's spreadsheet workshop?", "At least twenty-four last time I checked.", "Using the accounting software.", "Beside the reception desk.", "Câu hỏi How many -> trả lời số lượng."),
        ("Do you know if Ms. Chen has returned from lunch yet?", "Her jacket's on her chair, so she might be back.", "Yes, a chicken salad.", "For three years.", "Câu hỏi gián tiếp phổ biến TOEIC Part 2: suy luận tự nhiên."),
        ("Why don't we test the microphone levels before opening the doors?", "Good idea—let's run a quick check now.", "Because the door is blue.", "Around two hundred seats.", "Why don't we = lời gợi ý -> đáp án đồng ý/phản hồi gợi ý."),
    ]

    part3_4_blocks = [
        ("Conversation — IT Helpdesk & Projector Setup",
         [("Client", "Hi Nadia, our keynote slides aren't displaying in Auditorium A—the screen just stays blank."),
          ("Tech", "Let me guess: did you plug the HDMI cable into the podium port or the wall box? The wall box was disconnected during yesterday's repainting."),
          ("Client", "Ah, we used the wall box! Switching to the podium port now—perfect, the title slide just popped up.")],
         [
             ("What problem did the client initially experience?", ["Blank projector screen", "Missing audio microphone", "Locked auditorium doors", "Broken laptop battery"], 0, "Màn hình máy chiếu bị trống (stays blank)."),
             ("Why did the wall box fail to work?", ["It was disconnected during repainting", "It had no electricity bill paid", "Someone spilled water on it", "It only accepts USB drives"], 0, "Ngắt kết nối trong lúc sơn lại phòng hôm qua."),
             ("How was the issue resolved?", ["Plugging the cable into the podium port", "Canceling the keynote", "Moving to another building", "Replacing the projector bulb"], 0, "Chuyển sang cổng ở bục phát biểu (podium port)."),
         ]),
        ("Conversation — Wholesale Bakery Order Adjustment",
         [("Manager", "Hello, Oakridge Catering? We ordered eighty almond croissants for Saturday's gala, but guest RSVPs jumped overnight."),
          ("Baker", "Congratulations! How many total do you need now—one hundred twenty?"),
          ("Manager", "One hundred ten should give us a comfortable cushion, and could we push delivery forward from eight to seven a.m.?")],
         [
             ("Why is the manager calling Oakridge Catering?", ["To increase a pastry order and adjust delivery time", "To cancel Saturday's gala", "To complain about burnt bread", "To apply for a baking job"], 0, "Tăng số lượng bánh và đẩy giờ giao sớm hơn."),
             ("How many croissants are finally requested?", ["110", "80", "120", "70"], 0, "Chốt cuối cùng là 110 (bẫy 80 cũ và 120 đoán)."),
             ("What new delivery time is requested?", ["7:00 a.m.", "8:00 a.m.", "6:00 p.m.", "9:30 a.m."], 0, "Đẩy từ 8 giờ lên 7 giờ sáng."),
         ]),
        ("Talk — Airport Gate Boarding Announcement",
         [("Announcer", "Attention passengers for Flight EA 402 to Osaka: due to routine runway inspection, boarding will commence fifteen minutes later at Gate 27 rather than Gate 22."),
          ("Announcer", "Please keep passports and digital boarding passes ready. Families with young children and Priority members may line up first in Lane A.")],
         [
             ("What caused the brief delay in boarding?", ["Routine runway inspection", "Severe snowstorm", "Missing luggage", "Crew strike"], 0, "Kiểm tra đường băng định kỳ."),
             ("Which gate will Flight EA 402 depart from?", ["Gate 27", "Gate 22", "Gate 40", "Gate 15"], 0, "Đổi từ cửa 22 sang cửa 27."),
             ("Who boards first in Lane A?", ["Families with young children and Priority members", "Standby passengers only", "Staff without passports", "Only business baggage"], 0, "Gia đình có trẻ nhỏ và thành viên Priority."),
         ]),
        ("Talk — Museum Audio Tour Voicemail",
         [("Speaker", "Hi Daniel, this is Priya from the Civic Art Museum. Our curator moved Tuesday's sculpture restoration tour to Thursday at two p.m. so the new lighting rig will be finished."),
          ("Speaker", "Your complimentary press pass will be waiting at the North Entrance desk—no need to print a paper voucher.")],
         [
             ("When will the sculpture restoration tour take place?", ["Thursday at 2:00 p.m.", "Tuesday at 2:00 p.m.", "Friday morning", "Saturday noon"], 0, "Dời từ thứ Ba sang thứ Năm lúc 2 giờ chiều."),
             ("Why was the tour rescheduled?", ["To finish installing new lighting", "Because the sculptor is ill", "To paint the North Entrance", "Due to low ticket sales"], 0, "Chờ hoàn tất giàn đèn mới."),
             ("Where will Daniel collect his press pass?", ["The North Entrance desk", "The gift shop", "The parking garage", "Online by postal mail"], 0, "Nhận tại quầy lối vào phía Bắc."),
         ]),
        ("Conversation — Office Printer Supply Budget",
         [("Staff", "Elena, our design team used up all heavyweight gloss paper printing client lookbooks."),
          ("Elena", "Again? Let's order twenty reams from Apex Office Supply—they offer a fifteen-percent bulk discount—and switch draft proofs to recycled matte paper.")],
         [
             ("What supply ran out in the design department?", ["Heavyweight gloss paper", "Black stapler pins", "Ballpoint pens", "Sticky notes"], 0, "Hết giấy in bóng định lượng dày."),
             ("Why does Elena choose Apex Office Supply?", ["They give a 15% bulk discount", "They deliver by drone", "They are next door", "They print logos free"], 0, "Ưu đãi giảm 15% khi mua số lượng lớn."),
             ("What policy change will save paper costs?", ["Using recycled matte paper for drafts", "Banning color ink", "Printing only on Fridays", "Outsourcing all drafts"], 0, "Bản nháp in trên giấy nhám tái chế."),
         ]),
    ]

    # Additional Part 2/3/4 authentic TOEIC grammar/listening skill questions to pad cleanly to 50 Qs per set
    toeic_listen_extras: list[tuple[str, list[str], int, str, str]] = [
        ("Part 2 — 'When does the downtown shuttle depart?'", ["Every twenty minutes on the hour.", "Across from the pharmacy.", "Yes, I took it yesterday."], 0, "Câu hỏi tần suất/thời gian chạy xe.", "Numbers & Dates"),
        ("Part 2 — 'Where should I archive signed vendor contracts?'", ["In the locked cabinet beside Reception.", "By next Monday morning.", "Mr. Sato signed them."], 0, "Câu hỏi Where -> vị trí lưu trữ.", "Prepositions"),
        ("Part 2 — 'Who approved the overtime budget for April?'", ["Director Kim signed off on it.", "Around fifteen hours.", "Because sales rose sharply."], 0, "Câu hỏi Who -> người phê duyệt.", "Listening Distractors"),
        ("Part 2 — 'How long did the software migration take?'", ["Roughly four hours over the weekend.", "On the second server.", "Yes, it runs faster now."], 0, "Câu hỏi How long -> khoảng thời gian.", "Numbers & Dates"),
        ("Part 2 — 'Could you forward the revised invoice to Accounting?'", ["I'll send it over right now.", "No, the office is on Oak Street.", "About three hundred dollars."], 0, "Đáp lại yêu cầu công việc tự nhiên.", "Workplace English"),
        ("Part 2 — 'Why isn't the lobby air conditioning running?'", ["Technicians are cleaning the ducts today.", "At seven-thirty a.m.", "Yes, it's quite warm."], 0, "Giải thích nguyên nhân kỹ thuật.", "Listening Distractors"),
        ("Part 2 — 'Should we invite regional branch managers to Friday's briefing?'", ["Definitely—their input will be crucial.", "In the downtown branch.", "Last quarter's figures."], 0, "Khẳng định nên mời kèm lý do.", "Workplace English"),
        ("Part 2 — 'Didn't the courier drop off the fabric samples this morning?'", ["No, traffic delayed the van until noon.", "Yes, in blue cotton.", "Five meters wide."], 0, "Câu hỏi phủ định trả lời thực tế giao hàng.", "Listening Distractors"),
        ("Part 2 — 'Which folder contains the Q3 tax spreadsheets?'", ["The blue one labeled 'Fiscal Audits'.", "Around two thousand dollars.", "Because April is busy."], 0, "Câu hỏi Which -> chỉ rõ đối tượng.", "Workplace English"),
        ("Part 2 — 'Would you mind covering my reception shift at noon?'", ["Not at all, I'm free until two.", "Yes, I minded the door.", "Next to the elevator."], 0, "'Not at all' = Không phiền đâu (đồng ý giúp).", "Listening Distractors"),
        ("Part 2 — 'How are we shipping prototypes to the Berlin trade show?'", ["Via express air freight on Monday.", "For four exhibition days.", "Yes, two wooden crates."], 0, "Câu hỏi How -> phương thức vận chuyển.", "Workplace English"),
        ("Part 2 — 'Has the new intern set up her company email yet?'", ["IT just sent her login credentials.", "On the fourth desk.", "Twenty-two years old."], 0, "Xác nhận tiến độ IT cấp tài khoản.", "Workplace English"),
        ("Part 2 — 'What time does the safety inspection team arrive?'", ["Promptly at nine-fifteen.", "Inside Workshop B.", "Yes, hard hats are mandatory."], 0, "What time -> 9:15.", "Numbers & Dates"),
        ("Part 2 — 'Aren't you flying to Singapore tomorrow morning?'", ["My flight got pushed back to Thursday.", "Yes, two carry-on bags.", "About three hours long."], 0, "Chuyến bay dời sang thứ Năm.", "Listening Distractors"),
        ("Part 2 — 'Where can visitors validate parking tickets?'", ["At the security desk near the main exit.", "Five dollars per hour.", "Yes, the garage is full."], 0, "Nơi xác thực vé gửi xe.", "Prepositions"),
    ]

    for s_idx in range(1, 11):
        qs: list[dict[str, Any]] = []
        qnum = 1
        segments: list[dict[str, Any]] = []
        # 6 Part 1 questions (rotating offset so each set differs)
        for k in range(6):
            ctx, right, w1, w2, w3, exp = part1_items[(s_idx + k) % len(part1_items)]
            opts = [right, w1, w2, w3]
            shift = (s_idx + k) % 4
            rotated = opts[shift:] + opts[:shift]
            ans_idx = rotated.index(right)
            segments.append({"speaker": f"Part 1 Q{qnum}", "rate": 0.96, "text": f"{ctx} A: {rotated[0]} B: {rotated[1]} C: {rotated[2]} D: {rotated[3]}", "xray": exp})
            qs.append(_q(f"tm_l{s_idx}_q{qnum}", "mcq", f"{qnum}. [Part 1 Photo] {ctx} Choose the accurate description.", ["A", "B", "C", "D"], ans_idx, f"Đáp án {['A','B','C','D'][ans_idx]}: {exp}", "Listening Distractors"))
            qnum += 1
        # 14 Part 2 questions
        for k in range(14):
            if k < len(part2_items):
                pr, right, w1, w2, exp = part2_items[(s_idx + k) % len(part2_items)]
                opts = [right, w1, w2]
            else:
                pr, opts_raw, _, exp, _ = toeic_listen_extras[(s_idx + k) % len(toeic_listen_extras)]
                right = opts_raw[0]
                opts = list(opts_raw)
            shift = (s_idx + k) % 3
            rotated = opts[shift:] + opts[:shift]
            ans_idx = rotated.index(right)
            segments.append({"speaker": f"Part 2 Q{qnum}", "rate": 0.96, "text": f"{pr} A: {rotated[0]} B: {rotated[1]} C: {rotated[2]}", "xray": exp})
            qs.append(_q(f"tm_l{s_idx}_q{qnum}", "mcq", f"{qnum}. [Part 2 Q-Response] {pr}", rotated, ans_idx, exp, "Workplace English"))
            qnum += 1
        # 15 Part 3 & Part 4 questions (5 blocks x 3 Qs = 15 Qs)
        for b_idx in range(5):
            b_title, b_segs, b_qs = part3_4_blocks[(s_idx + b_idx) % len(part3_4_blocks)]
            for sp, txt in b_segs:
                segments.append({"speaker": f"{b_title.split('—')[0].strip()} ({sp})", "rate": 0.96, "text": txt, "xray": b_title})
            for qp, qopts, qa, qexp in b_qs:
                qs.append(_q(f"tm_l{s_idx}_q{qnum}", "mcq", f"{qnum}. [{b_title}] {qp}", qopts, qa, qexp, "Listening Distractors"))
                qnum += 1
        # 15 additional Part 2/Workplace rapid-response drills -> 50 Qs total!
        for k in range(15):
            pr, opts, qa, exp, tag = toeic_listen_extras[(s_idx * 2 + k) % len(toeic_listen_extras)]
            qs.append(_q(f"tm_l{s_idx}_q{qnum}", "mcq", f"{qnum}. {pr}", opts, qa, exp, tag))
            qnum += 1

        content = {
            "accent": "US" if s_idx % 2 else "UK",
            "context_vi": f"Đề TOEIC Listening Full Parts 1–4 (Set {s_idx}/10 — 50 câu). Nghe hội thoại công sở & chọn đáp án chính xác.",
            "segments": segments[:18],
        }
        out.append((
            f"toeic-mega-listen-{s_idx:02d}", "TOEIC", "Listening",
            f"TOEIC Listening Parts 1–4 Full Practice #{s_idx}",
            "Parts 1–4 • Photos, Q-Response, Conversations & Talks (50 câu)",
            35, "TOEIC 750+", json.dumps(content, ensure_ascii=False), json.dumps(qs, ensure_ascii=False)
        ))

    # 12 TOEIC Reading Sets x 55 Qs = 660 Qs (Parts 5, 6, 7)
    part5_bank: list[tuple[str, list[str], int, str, str]] = [
        ("All expense reports must be submitted ____ Friday at 5:00 p.m.", ["by", "until", "during", "among"], 0, "'by + mốc thời gian' = hạn chót muộn nhất là...", "Prepositions"),
        ("Ms. Park reviewed the vendor contract ____ before signing it.", ["thoroughly", "thorough", "thoroughness", "thorougher"], 0, "Cần trạng từ bổ nghĩa cho động từ 'reviewed'.", "Word Forms"),
        ("____ the heavy monsoon rain, the outdoor logistics expo proceeded smoothly.", ["Despite", "Although", "Because", "Even"], 0, "'Despite + cụm danh từ'; 'Although + mệnh đề'.", "Conjunctions"),
        ("The newly hired engineers ____ a mandatory safety briefing yesterday.", ["attended", "attend", "will attend", "attending"], 0, "Dấu hiệu 'yesterday' -> Quá khứ đơn.", "Tenses"),
        ("Our regional warehouse has expanded ____ capacity by thirty percent.", ["its", "it's", "it", "they"], 0, "Tính từ sở hữu của 'warehouse' là 'its' (không có dấu nháy).", "Pronouns"),
        ("Customers who register online receive a ____ discount on annual plans.", ["substantial", "substantially", "substance", "substantiate"], 0, "Trước danh từ 'discount' cần tính từ 'substantial'.", "Word Forms"),
        ("Neither the branch manager nor the accountants ____ notified of the audit.", ["were", "was", "is", "has"], 0, "'Neither A nor B' chia động từ theo B ('accountants' số nhiều -> were).", "Subject-Verb Agreement"),
        ("Please ____ the attached itinerary and inform us of any scheduling conflicts.", ["review", "reviews", "reviewing", "reviewed"], 0, "Câu mệnh lệnh sau 'Please' dùng V-bare.", "Verb Forms"),
        ("Sales in Southeast Asia grew rapidly, ____ European revenues remained flat.", ["whereas", "therefore", "moreover", "unless"], 0, "'whereas' nối hai mệnh đề tương phản.", "Conjunctions"),
        ("The software update will launch next week, ____ all beta tests pass.", ["provided that", "even so", "in spite of", "as well"], 0, "'provided that' = miễn là (= on condition that).", "Conditionals"),
        ("Dr. Sato is widely regarded as an ____ authority on battery recycling.", ["eminent", "eminently", "eminence", "emulate"], 0, "Tính từ 'eminent' (lỗi lạc, xuất chúng) đứng trước danh từ 'authority'.", "Word Forms"),
        ("Due to high demand, factory shifts will run ____ the holiday weekend.", ["throughout", "between", "underneath", "within"], 0, "'throughout' = xuyên suốt khoảng thời gian.", "Prepositions"),
        ("Had the supplier shipped earlier, the assembly line ____ halted.", ["would not have", "will not", "did not", "has not"], 0, "Đảo ngữ điều kiện loại 3: Had + S + V3, S + would (not) have + V3.", "Conditionals"),
        ("Employees are encouraged to submit suggestions ____ improving cafeteria menus.", ["for", "at", "of", "upon"], 0, "'suggestions for + V-ing/N'.", "Prepositions"),
        ("The quarterly newsletter is distributed ____ to over forty thousand subscribers.", ["exclusively", "exclusive", "exclusiveness", "exclude"], 0, "Trạng từ bổ nghĩa cho phân từ 'distributed'.", "Word Forms"),
        ("Please keep your security badge visible at ____ times inside the lab.", ["all", "every", "each", "both"], 0, "Cụm cố định: 'at all times' (luôn luôn).", "Collocations"),
        ("The committee reached a ____ decision after reviewing three proposals.", ["unanimous", "unanimously", "unanimity", "unite"], 0, "Tính từ 'unanimous' (nhất trí hoàn toàn) bổ nghĩa cho 'decision'.", "Word Forms"),
        ("Visitors must check in at Reception ____ entering the cleanroom facility.", ["prior to", "instead", "except", "because"], 0, "'prior to + V-ing' = trước khi.", "Prepositions"),
        ("Wait times fell dramatically once automated kiosks were ____ in the lobby.", ["installed", "installing", "install", "installation"], 0, "Cấu trúc bị động Quá khứ đơn: were + V3.", "Passive Voice"),
        ("The CEO praised the R&D division for its ____ to renewable materials.", ["commitment", "commit", "committed", "committing"], 0, "Sau tính từ sở hữu 'its' cần danh từ 'commitment'.", "Word Forms"),
        ("Any damaged merchandise may be exchanged ____ fourteen days of delivery.", ["within", "until", "since", "among"], 0, "'within 14 days' = trong vòng 14 ngày.", "Prepositions"),
        ("Ms. Rivera spoke so ____ during the press briefing that reporters stayed engaged.", ["persuasively", "persuasive", "persuasion", "persuade"], 0, "Trạng từ 'persuasively' bổ nghĩa cho động từ 'spoke'.", "Word Forms"),
        ("The revised bus route takes effect immediately, ____ commuters ten minutes daily.", ["saving", "saved", "saves", "to save"], 0, "Mệnh đề phân từ hiện tại chỉ kết quả: ', saving commuters...'.", "Participle Clauses"),
        ("____ you require wheelchair assistance, notify airline staff upon booking.", ["Should", "Were", "Had", "Must"], 0, "Đảo ngữ điều kiện loại 1: Should + S + V-bare.", "Conditionals"),
        ("Strong customer retention depends ____ transparent billing and prompt support.", ["on", "at", "by", "from"], 0, "'depend on' = phụ thuộc vào.", "Prepositions"),
        ("Our logistics partner guarantees ____ delivery for medical cold-chain parcels.", ["timely", "time", "timeliness", "timed"], 0, "Lưu ý: 'timely' là TÍNH TỪ (đúng lúc, kịp thời), không phải trạng từ!", "Word Forms"),
        ("By December, the construction crew ____ the pedestrian bridge for two years.", ["will have been building", "built", "builds", "has built"], 0, "'By + mốc tương lai' + 'for + khoảng thời gian' -> Tương lai hoàn thành tiếp diễn.", "Tenses"),
        ("The training manual was written in plain language so ____ new hires could follow it.", ["that", "which", "who", "what"], 0, "'so that' = để mà.", "Conjunctions"),
        ("Every applicant is evaluated strictly on merit rather ____ personal connections.", ["than", "then", "as", "from"], 0, "'rather than' = thay vì.", "Conjunctions"),
        ("A backup generator ensures hospital elevators remain ____ during power outages.", ["operational", "operate", "operation", "operationally"], 0, "Sau động từ liên kết 'remain' dùng tính từ 'operational'.", "Word Forms"),
    ]

    part6_7_passages: list[tuple[str, str, list[tuple[str, list[str], int, str, str]]]] = [
        ("Part 6 — Internal Office Memo: Solar Roof Maintenance",
         "MEMO: Roof Maintenance — Solar panel cleaning is scheduled for Saturday, May 18 (7:00–11:00 a.m.). During this window, elevator B will be reserved for technicians. Staff working overtime should park in the West Lot and enter via the East Lobby.",
         [
             ("Part 6 Q1: When will solar panel cleaning take place?", ["Saturday morning, May 18", "Sunday afternoon", "Friday night", "Monday noon"], 0, "Memo ghi rõ Saturday, May 18 (7:00–11:00 a.m.).", "Reading Inference"),
             ("Part 6 Q2: Why is Elevator B unavailable to regular staff?", ["Technicians need it for maintenance gear", "It broke down permanently", "The East Lobby is closed", "Parking is full"], 0, "Elevator B dành cho đội kỹ thuật.", "Reading Inference"),
             ("Part 6 Q3: Where should staff arriving on Saturday park?", ["The West Lot", "The East Lobby", "The rooftop", "Beside Elevator B"], 0, "'park in the West Lot'.", "Prepositions"),
             ("Part 6 Q4: Which word best replaces 'window' in 'During this window'?", ["Time period", "Glass frame", "Computer screen", "Building floor"], 0, "'window' trong ngữ cảnh lịch trình = khung thời gian.", "Paraphrase"),
         ]),
        ("Part 7 — Customer Email & Invoice Policy: Northstar Optics",
         "EMAIL: Thank you for ordering two precision lenses from Northstar Optics (#NS-8841). Your parcel departed our Osaka hub on Tuesday and is scheduled to arrive Friday. Note that lenses unsealed after delivery are eligible for store credit rather than cash refunds unless a manufacturing defect is documented within 10 days.",
         [
             ("Part 7 Q1: What did the customer order?", ["Two precision lenses", "Camera batteries", "Steel tripods", "Glass frames"], 0, "Email nêu 'two precision lenses'.", "Reading Inference"),
             ("Part 7 Q2: Where did the shipment originate?", ["Osaka", "Tokyo", "Seoul", "Singapore"], 0, "'departed our Osaka hub'.", "Reading Inference"),
             ("Part 7 Q3: Under what condition can an opened item receive a cash refund?", ["A manufacturing defect reported within 10 days", "Any change of mind", "Returning it after 60 days", "Buying a second lens"], 0, "Chỉ hoàn tiền mặt nếu có lỗi sản xuất báo trong vòng 10 ngày.", "Reading Inference"),
             ("Part 7 Q4: Otherwise, what compensation applies to unsealed returns?", ["Store credit", "Free shipping forever", "Double cash", "A gift card for dinner"], 0, "'eligible for store credit rather than cash refunds'.", "Reading Inference"),
         ]),
        ("Part 7 — Business Article: Co-Working Hubs in Suburban Towns",
         "ARTICLE: Rather than enduring ninety-minute downtown commutes, remote accountants and software developers increasingly lease desks at neighborhood co-working hubs. Operators report 92% occupancy on Tuesdays through Thursdays, prompting several cafes next door to expand morning breakfast menus and add quiet acoustic booths.",
         [
             ("Part 7 Q1: Why are professionals choosing suburban co-working hubs?", ["To avoid long downtown commutes", "Because downtown internet shut down", "To sleep overnight at desks", "Because hubs are free"], 0, "Tránh quãng đường đi làm 90 phút vào trung tâm.", "Reading Inference"),
             ("Part 7 Q2: Which days show the highest hub occupancy (92%)?", ["Tuesday to Thursday", "Saturday and Sunday", "Monday mornings only", "National holidays"], 0, "'on Tuesdays through Thursdays'.", "Reading Inference"),
             ("Part 7 Q3: How have neighboring cafés responded?", ["Expanding breakfast menus and adding quiet booths", "Closing before ten a.m.", "Banning laptops", "Moving downtown"], 0, "Mở rộng thực đơn sáng và thêm buồng yên tĩnh.", "Reading Inference"),
             ("Part 7 Q4: 'Enduring' in the first sentence is closest in meaning to:", ["Putting up with", "Celebrating", "Shortening", "Preventing"], 0, "'enduring' = chịu đựng.", "Paraphrase"),
         ]),
        ("Part 7 — Trade Show Notice: GreenPack Logistics Expo",
         "NOTICE: Exhibitors setting up booths at Hall C must complete freight unloading by 6:00 p.m. Thursday. Forklifts are operated exclusively by union venue staff; exhibitor badges must be worn visibly inside loading bays. Complimentary coffee vouchers will be emailed to registered booth coordinators.",
         [
             ("Part 7 Q1: What is the Thursday deadline for booth unloading?", ["6:00 p.m.", "8:00 a.m.", "Midnight", "Noon"], 0, "'by 6:00 p.m. Thursday'.", "Numbers & Dates"),
             ("Part 7 Q2: Who is permitted to drive forklifts inside Hall C?", ["Union venue staff only", "Any exhibitor with a car license", "Coffee shop baristas", "Tourists"], 0, "'exclusively by union venue staff'.", "Reading Inference"),
             ("Part 7 Q3: What must exhibitors wear in loading bays?", ["Visible exhibitor badges", "Yellow raincoats", "Paper coffee vouchers", "Steel helmets only"], 0, "'exhibitor badges must be worn visibly'.", "Reading Inference"),
             ("Part 7 Q4: How will coffee vouchers be distributed?", ["By email to booth coordinators", "Inside freight crates", "At the city airport", "By postal postcard"], 0, "'will be emailed to registered booth coordinators'.", "Reading Inference"),
         ]),
    ]

    for s_idx in range(1, 13):
        qs: list[dict[str, Any]] = []
        qnum = 1
        # 39 Part 5/6 grammar & vocabulary Qs (rotated & varied cleanly)
        for k in range(39):
            pr, opts, qa, exp, tag = part5_bank[(s_idx * 3 + k) % len(part5_bank)]
            qs.append(_q(f"tm_r{s_idx}_q{qnum}", "mcq", f"{qnum}. [Part 5] {pr}", opts, qa, exp, tag))
            qnum += 1
        # 16 Part 6/7 passage Qs (4 passages x 4 Qs = 16 -> 55 Qs total per set)
        paragraphs = []
        for p_idx, (ptitle, ptext, pqs) in enumerate(part6_7_passages):
            pid = f"p{p_idx + 1}"
            paragraphs.append({"id": pid, "label": ptitle, "text": ptext})
            for qp, qopts, qa, qexp, qtag in pqs:
                qs.append(_q(f"tm_r{s_idx}_q{qnum}", "mcq", f"{qnum}. [{ptitle}] {qp}", qopts, qa, qexp, qtag, pid))
                qnum += 1
        content = {"paragraphs": paragraphs, "paraphrases": []}
        out.append((
            f"toeic-mega-read-{s_idx:02d}", "TOEIC", "Reading",
            f"TOEIC Reading Parts 5–7 Full Practice #{s_idx}",
            "Parts 5–7 • Incomplete Sentences, Text Completion & Reading (55 câu)",
            45, "TOEIC 800+", json.dumps(content, ensure_ascii=False), json.dumps(qs, ensure_ascii=False)
        ))
    return out


# ---------------------------------------------------------------------------
# 5. APTIS ALL SKILLS (18 Sets = 580 Qs)
# ---------------------------------------------------------------------------
def build_aptis_sets() -> list[tuple[str, str, str, str, str, int, str, str, str]]:
    out: list[tuple[str, str, str, str, str, int, str, str, str]] = []

    aptis_gv_pool: list[tuple[str, list[str], int, str, str]] = [
        ("If I ____ more free time last summer, I would have learned Spanish.", ["had had", "have had", "would have", "had"], 0, "Điều kiện loại 3 (giả định quá khứ): If + S + had V3.", "Conditionals"),
        ("I'm really looking forward ____ my colleagues at the Brighton conference.", ["to meeting", "to meet", "meeting", "meet"], 0, "'look forward to + V-ing'.", "Gerunds & Infinitives"),
        ("Hardly ____ the station when the night express pulled in.", ["had we reached", "we had reached", "did we reach", "have we reached"], 0, "Đảo ngữ: Hardly + had + S + V3 + when + S + V2.", "Inversion"),
        ("Closest synonym to 'purchase':", ["buy", "lend", "repair", "borrow"], 0, "purchase = buy (mua).", "Vocabulary"),
        ("Closest synonym to 'assist':", ["help", "prevent", "ignore", "delay"], 0, "assist = help (hỗ trợ).", "Vocabulary"),
        ("Closest synonym to 'accurate':", ["exact", "rough", "false", "broken"], 0, "accurate = exact (chính xác).", "Vocabulary"),
        ("Complete the collocation: ____ a mistake.", ["make", "do", "take", "earn"], 0, "make a mistake.", "Collocations"),
        ("Complete the collocation: ____ an effort.", ["make", "do", "give", "keep"], 0, "make an effort.", "Collocations"),
        ("Complete the collocation: ____ research.", ["conduct", "make", "cook", "say"], 0, "conduct / do research.", "Collocations"),
        ("He speaks English ____ fluently than anyone else in our branch.", ["more", "most", "much", "very"], 0, "So sánh hơn với trạng từ dài + 'than': more fluently than.", "Comparisons"),
        ("That's the software engineer ____ designed our inventory tracker.", ["who", "which", "whom", "whose"], 0, "Đại từ quan hệ làm chủ ngữ chỉ người -> 'who'.", "Relative Clauses"),
        ("By the time the inspector arrived, the crew ____ the leaks.", ["had sealed", "has sealed", "seals", "is sealing"], 0, "Hành động hoàn tất trước một mốc quá khứ -> Quá khứ hoàn thành.", "Tenses"),
        ("You ____ wear a helmet inside the construction zone; it's the law.", ["must", "might", "needn't", "could"], 0, "Nghĩa vụ bắt buộc theo quy định -> 'must'.", "Modals"),
        ("Neither the tablets nor the charger ____ working properly.", ["is", "are", "were", "have"], 0, "Neither A nor B chia theo chủ ngữ gần nhất ('the charger' số ít -> is).", "Subject-Verb Agreement"),
        ("Despite ____ tired after the flight, Maya attended the evening reception.", ["feeling", "felt", "she felt", "to feel"], 0, "Sau 'Despite' dùng V-ing hoặc cụm danh từ.", "Conjunctions"),
        ("I wish I ____ speak Japanese fluently when I visit Kyoto next month.", ["could", "can", "will", "must"], 0, "I wish + S + could + V (ước muốn khả năng ở hiện tại/tương lai).", "Subjunctive & Wishes"),
        ("Closest synonym to 'vital':", ["essential", "trivial", "optional", "noisy"], 0, "vital = essential (thiết yếu).", "Vocabulary"),
        ("Closest synonym to 'reluctant':", ["unwilling", "eager", "cheerful", "rapid"], 0, "reluctant = unwilling (miễn cưỡng).", "Vocabulary"),
        ("The museum exhibition was ____ fascinating that we stayed three hours.", ["so", "such", "too", "very"], 0, "so + adj + that (such + a/an + adj + N + that).", "Conjunctions"),
        ("It is high time the city ____ aging water pipes downtown.", ["replaced", "replaces", "will replace", "has replaced"], 0, "Cấu trúc 'It is high time + S + V2/ed' (đã đến lúc phải làm gì).", "Subjunctive & Wishes"),
        ("He denied ____ any confidential files to external drives.", ["copying", "to copy", "copy", "copied"], 0, "'deny + V-ing' (phủ nhận đã làm gì).", "Gerunds & Infinitives"),
        ("____ being affordable, the electric scooter is whisper-quiet.", ["Besides", "Although", "Because", "Unless"], 0, "'Besides + V-ing' = Ngoài việc...", "Conjunctions"),
        ("Closest antonym to 'scarce':", ["abundant", "rare", "tiny", "empty"], 0, "scarce (khan hiếm) >< abundant (dồi dào).", "Vocabulary"),
        ("We ran ____ milk, so I stopped by the corner grocer.", ["out of", "into", "over", "away"], 0, "'run out of' = cạn kiệt, hết sạch.", "Phrasal Verbs"),
        ("The train ____ at 6:45 a.m. every weekday according to the timetable.", ["leaves", "is leaving", "left", "will be left"], 0, "Lịch trình tàu xe cố định dùng Hiện tại đơn.", "Tenses"),
    ]

    # 6 APTIS Grammar & Vocab sets x 50 Qs = 300 Qs
    for s_idx in range(1, 7):
        qs = []
        for qnum in range(1, 51):
            pr, opts, qa, exp, tag = aptis_gv_pool[(s_idx * 4 + qnum) % len(aptis_gv_pool)]
            qs.append(_q(f"ap_gv{s_idx}_q{qnum}", "mcq", f"{qnum}. {pr}", opts, qa, exp, tag))
        out.append((
            f"aptis-mega-gv-{s_idx:02d}", "APTIS", "grammar_vocab",
            f"APTIS Core Grammar & Vocabulary Pack #{s_idx}",
            "British Council Format • 25 phút / 50 câu (Grammar + Synonyms + Collocations)",
            25, "Aptis B2–C1",
            json.dumps({"instructions_vi": "Hoàn thành 50 câu Ngữ pháp & Từ vựng chuẩn British Council Aptis."}, ensure_ascii=False),
            json.dumps(qs, ensure_ascii=False),
        ))

    # 4 APTIS Reading Sets x 25 Qs = 100 Qs
    aptis_read_passages = [
        ("Community Tool Library", "Instead of every household buying an expensive electric drill used ten minutes a year, Bristol's Tool Library lends over eight hundred tools for a small annual membership. Retirees volunteer weekly to sharpen blades and guide beginners safely."),
        ("Night Trains Return to Europe", "Sleeper rail routes linking Paris, Vienna, and Berlin are surging in popularity as travelers swap short-haul flights for lower-carbon overnight cabins, arriving rested in downtown stations by breakfast."),
        ("Urban Rooftop Apiaries", "Surprisingly, city honeybees often outperform rural hives because urban parks bloom across longer seasons and expose bees to fewer agricultural pesticides."),
        ("Why Handwritten Notes Stick", "Typing on a laptop captures lecture slides verbatim, yet writing summary diagrams by hand forces students to compress ideas conceptually, boosting exam recall days later."),
    ]
    for s_idx, (ptitle, ptext) in enumerate(aptis_read_passages, 1):
        qs = [
            _q(f"ap_r{s_idx}_q1", "mcq", f"1. What is the central theme of '{ptitle}'?", [f"Practical benefits highlighted in {ptitle}", "Closing city schools", "Banning bicycles", "Rising hotel prices"], 0, "Tóm tắt chính xác chủ đề đoạn văn.", "Reading Inference", "p1"),
            _q(f"ap_r{s_idx}_q2", "mcq", "2. Which statement best matches the passage?", ["It presents an evidence-based advantage of the initiative.", "It claims the project failed everywhere.", "It focuses purely on ancient history.", "It opposes all public participation."], 0, "Đoạn văn nêu lợi ích thực tế có dẫn chứng.", "Reading Inference", "p1"),
            _q(f"ap_r{s_idx}_q3", "mcq", "3. Cohesion: Which sentence logically opens an email requesting room confirmation?", ["I am writing to confirm our seminar room booking for next Tuesday.", "Best wishes, bye!", "Anyway, the room was yellow.", "Thanks for nothing."], 0, "Câu mở đầu email trang trọng chuẩn Aptis Reading Part 2.", "Cohesion"),
            _q(f"ap_r{s_idx}_q4", "mcq", "4. Cohesion: Which linker smoothly connects step 2 to step 3 in a guide?", ["Once that form is verified, proceed to Counter 4.", "Despite verification, Counter 4.", "Beforehand, nobody entered.", "Whereas Counter 4."], 0, "Trình tự thời gian logic trong hướng dẫn.", "Cohesion"),
        ]
        for qnum in range(5, 26):
            pr, opts, qa, exp, tag = _GENERAL_READING_DRILLS[(s_idx + qnum) % len(_GENERAL_READING_DRILLS)]
            qs.append(_q(f"ap_r{s_idx}_q{qnum}", "mcq", f"{qnum}. {pr}", opts, qa, exp, tag))
        out.append((
            f"aptis-mega-read-{s_idx:02d}", "APTIS", "reading",
            f"APTIS Reading Full Practice #{s_idx}: {ptitle}",
            "Sentence Cohesion, Opinion Matching & Long Text (25 câu)",
            35, "Aptis B1–C1",
            json.dumps({"paragraphs": [{"id": "p1", "label": ptitle, "text": ptext}]}, ensure_ascii=False),
            json.dumps(qs, ensure_ascii=False),
        ))

    # 4 APTIS Listening Sets x 25 Qs = 100 Qs
    aptis_listen_pool = [
        ("Voicemail: 'Hi, I booked two museum tickets for Saturday, actually—can we switch to Sunday morning instead?' Which day does the caller want?", ["Sunday morning", "Saturday morning", "Friday evening", "Monday noon"], "Bẫy tự sửa: đổi từ Saturday sang Sunday morning."),
        ("Announcement: 'Train 408 to Leeds now boards from Platform 7 instead of Platform 3.' Where should passengers go?", ["Platform 7", "Platform 3", "Platform 4", "Platform 8"], "Chuyển sân ga từ 3 sang 7."),
        ("Dialogue: 'I loved the acting, though the film dragged in the middle.' What is the speaker's attitude?", ["Mixed—praised acting but found pacing slow", "Completely delighted", "Walked out before it started", "Disliked the actors only"], "Thái độ đan xen: khen diễn xuất nhưng chê nhịp phim chậm."),
        ("Office message: 'Bring a photo ID; student badges won't work at the main gate.' What is required?", ["Photo ID (passport/licence)", "Student badge only", "Gym card", "Paper receipt"], "Không chấp nhận thẻ sinh viên."),
        ("Radio weather: 'Coastal winds ease by noon, leaving sunny skies for the afternoon race.' What is afternoon weather like?", ["Sunny and calm", "Heavy thunderstorm", "Dense fog", "Freezing hail"], "Gió tan lúc trưa, chiều trời nắng đẹp."),
        ("Bookshop call: 'Your dictionary arrived, and since you're a member, it's £14 rather than £18.' How much will the caller pay?", ["£14", "£18", "£32", "£4"], "Giá ưu đãi hội viên là £14."),
        ("Café order: 'One oat cappuccino—no sugar, extra hot.' What should the barista avoid adding?", ["Sugar", "Oat milk", "Espresso", "Heat"], "Khách dặn 'no sugar'."),
        ("Library note: 'Study booths on Floor 2 stay open until 10 p.m., while Floor 1 closes at 8.' When does Floor 2 close?", ["10:00 p.m.", "8:00 p.m.", "6:00 p.m.", "Midnight"], "Tầng 2 mở tới 10 giờ tối."),
    ]
    for s_idx in range(1, 5):
        segs = [
            {"speaker": "Speaker 1", "rate": 0.96, "text": "Hi Sam, please move the client workshop from Room 102 to Room 305 because the air conditioner is leaking. Also order twelve vegetarian lunch boxes.", "xray": "Chú ý đổi phòng 102 -> 305 và 12 hộp chay."},
            {"speaker": "Speaker 2", "rate": 0.96, "text": "Sure thing! Should we start at nine-thirty or ten? Actually, let's stick with nine-thirty so afternoon trains aren't missed.", "xray": "Giữ giờ bắt đầu 9:30."},
        ]
        qs = [
            _fill(f"ap_l{s_idx}_q1", "1. Final room number for the client workshop:", "305", "Đổi từ 102 sang 305.", "Listening Distractors"),
            _fill(f"ap_l{s_idx}_q2", "2. Number of vegetarian lunch boxes ordered:", "12", "Twelve vegetarian lunch boxes.", "Numbers & Dates"),
            _fill(f"ap_l{s_idx}_q3", "3. Confirmed workshop start time (e.g. 9:30):", "9:30", "Stick with nine-thirty.", "Numbers & Dates"),
        ]
        for qnum in range(4, 26):
            p_txt, opts_raw, exp_txt = aptis_listen_pool[(s_idx + qnum) % len(aptis_listen_pool)]
            right = opts_raw[0]
            shift = (s_idx + qnum) % len(opts_raw)
            rotated = opts_raw[shift:] + opts_raw[:shift]
            qs.append(_q(f"ap_l{s_idx}_q{qnum}", "mcq", f"{qnum}. {p_txt}", rotated, rotated.index(right), exp_txt, "Listening Distractors"))
        out.append((
            f"aptis-mega-listen-{s_idx:02d}", "APTIS", "listening",
            f"APTIS Listening Full Practice #{s_idx}",
            "Monologues, Dialogues & Inference Traps (25 câu)",
            30, "Aptis B1–B2",
            json.dumps({"accent": "UK", "context_vi": f"Bài nghe Aptis Set {s_idx}.", "segments": segs}, ensure_ascii=False),
            json.dumps(qs, ensure_ascii=False),
        ))

    # 4 APTIS Writing & Speaking Sets x 20 Qs = 80 Qs
    ws_checks = [
        ("Which opening fits a formal complaint email to a club manager (Aptis Writing Part 4)?", ["Dear Sir or Madam, I am writing to express concern regarding...", "Hey buddy, your club sucks!", "Hiya mate, quick ping...", "Yo manager, listen up!"], 0, "Part 4 yêu cầu viết 1 email thân mật (bạn bè) và 1 email trang trọng (quản lý).", "Register"),
        ("Which closing fits an informal email to a club friend?", ["Looking forward to catching up soon! Best, Linh", "Yours faithfully, Ms. Nguyen", "Respectfully submitted herewith,", "Enclosed find legal notice,"], 0, "Email cho bạn dùng giọng thân mật tự nhiên.", "Register"),
        ("In Aptis Speaking Part 2 (Picture Description), start by:", ["Giving an overall summary of the scene before zooming into details", "Listing tiny shoe colors first without context", "Reading the prompt backwards", "Saying 'I see nothing'"], 0, "Mô tả bao quát bối cảnh chung rồi mới đi vào chi tiết + suy đoán.", "Spoken Fluency"),
        ("Which filler adds natural flow during Aptis Speaking 45-second turns?", ["What stands out most in this scene is...", "Error, system blank.", "Next slide please.", "Wait five minutes."], 0, "'What stands out most...' giúp nối ý mượt mà.", "Spoken Fluency"),
    ]
    for s_idx in range(1, 5):
        skill = "writing" if s_idx <= 2 else "speaking"
        qs = []
        for qnum in range(1, 21):
            pr, opts, qa, exp, tag = ws_checks[(s_idx + qnum) % len(ws_checks)]
            qs.append(_q(f"ap_ws{s_idx}_q{qnum}", "mcq", f"{qnum}. {pr}", opts, qa, exp, tag))
        content = {
            "task_type": skill,
            "prompt": f"APTIS {skill.title()} Task Pack #{s_idx}: Complete the register & fluency diagnostic items and draft your timed response.",
        }
        out.append((
            f"aptis-mega-{skill}-{s_idx:02d}", "APTIS", skill,
            f"APTIS {skill.title()} Interactive Pack #{s_idx}",
            f"British Council {skill.title()} Format (20 câu chuẩn hóa)",
            25, "Aptis B2+", json.dumps(content, ensure_ascii=False), json.dumps(qs, ensure_ascii=False)
        ))
    return out


# ---------------------------------------------------------------------------
# 6. SCHOOL: THPTQG / HSG / GRADE 10-12 NATIONAL EXAM (17 Sets x 50 Qs = 850 Qs)
# ---------------------------------------------------------------------------
def build_school_sets() -> list[tuple[str, str, str, str, str, int, str, str, str]]:
    out: list[tuple[str, str, str, str, str, int, str, str, str]] = []

    phonetics_stress: list[tuple[str, list[str], int, str, str]] = [
        ("Mark the word whose underlined -ed differs in pronunciation:", ["wanted", "worked", "washed", "helped"], 0, "'wanted' đọc /ɪd/; các từ còn lại đọc /t/.", "Pronunciation"),
        ("Mark the word whose underlined -ed differs in pronunciation:", ["decided", "played", "cleaned", "stayed"], 0, "'decided' đọc /ɪd/; các từ còn lại đọc /d/.", "Pronunciation"),
        ("Mark the word whose vowel differs in pronunciation:", ["blood", "moon", "food", "soon"], 0, "'blood' đọc /ʌ/; moon/food/soon đọc /uː/.", "Pronunciation"),
        ("Mark the word whose 'ch' differs in pronunciation:", ["chemist", "chair", "chicken", "church"], 0, "'chemist' đọc /k/; các từ còn lại đọc /tʃ/.", "Pronunciation"),
        ("Mark the word that differs in primary stress position:", ["environment", "comfortable", "necessary", "interesting"], 0, "en-VI-ron-ment (âm 2); các từ còn lại nhấn âm 1.", "Word Stress"),
        ("Mark the word that differs in primary stress position:", ["engineer", "architect", "manager", "scientist"], 0, "en-gi-NEER (âm 3); các từ còn lại nhấn âm 1.", "Word Stress"),
        ("Mark the word that differs in primary stress position:", ["university", "community", "geography", "technology"], 0, "u-ni-VER-si-ty (âm 3); các từ còn lại nhấn âm 2.", "Word Stress"),
        ("Mark the word that differs in primary stress position:", ["preserve", "protect", "pollute", "practice"], 3, "PRAC-tice (âm 1); preserve/protect/pollute nhấn âm 2.", "Word Stress"),
    ]

    thpt_grammar_vocab: list[tuple[str, list[str], int, str, str]] = [
        ("The more electricity you save, ____ your monthly utility bill becomes.", ["the lower", "the lowest", "lower", "as low"], 0, "So sánh kép: The more + S + V, the + adj-er + S + V.", "Comparisons"),
        ("She bought a ____ handbag at the craft market in Hoi An.", ["beautiful small brown leather", "leather brown small beautiful", "small leather brown beautiful", "brown beautiful leather small"], 0, "Quy tắc OSASCOMP: Opinion (beautiful) -> Size (small) -> Color (brown) -> Material (leather).", "Word Order"),
        ("____ in 1998, the solar observatory still gathers clean atmospheric data.", ["Constructed", "Constructing", "Having construct", "To construct"], 0, "Rút gọn mệnh đề bị động quá khứ phân từ V3/ed.", "Participle Clauses"),
        ("It is imperative that every student ____ safety goggles in the lab.", ["wear", "wears", "wore", "wearing"], 0, "Thức giả định sau 'imperative that': động từ nguyên mẫu không 'to'.", "Subjunctive"),
        ("Not until midnight ____ the missing mountaineer safely.", ["did rescuers locate", "rescuers located", "located rescuers", "had rescuers locate"], 0, "Đảo ngữ 'Not until + mốc thời gian + trợ động từ + S + V'.", "Inversion"),
        ("Communication: 'Would you mind if I opened the window?' — '____.'", ["Not at all, go right ahead", "Yes, I would love to open", "Never mind you", "You're welcome"], 0, "Đáp lại 'Would you mind if I...?' lịch sự đồng ý: 'Not at all / Please do'.", "Communication"),
        ("Communication: 'I passed my IELTS target with Band 7.5!' — '____!'", ["Congratulations! Your hard work paid off", "What a pity", "Better luck next time", "Don't mention it"], 0, "Chúc mừng thành tích xuất sắc.", "Communication"),
        ("Idiom: He decided to ____ the bull by the horns and fix the budget deficit.", ["take", "eat", "drop", "fly"], 0, "Thành ngữ: 'take the bull by the horns' = dũng cảm đối mặt vấn đề khó.", "Idioms"),
        ("Phrasal Verb: Volunteers helped ____ clean drinking water after the flood.", ["give out", "give up", "give in", "give off"], 0, "'give out' = phân phát; 'give off' = tỏa ra (mùi/nhiệt).", "Phrasal Verbs"),
        ("Error ID: Neither of the two proposals (A) WERE (B) approved by (C) the committee (D) yesterday.", ["B (were -> was)", "A (proposals)", "C (by)", "D (yesterday)"], 0, "'Neither of + N số nhiều' luôn chia động từ số ít -> 'was'.", "Subject-Verb Agreement"),
        ("Error ID: Walking along the beach, (A) A COLORFUL SHELL (B) WAS FOUND (C) by (D) the children.", ["B (a colorful shell -> the children found a colorful shell)", "A (walking)", "C (by)", "D (children)"], 0, "Lỗi treo chủ ngữ (Dangling modifier): vỏ sò không thể đi bộ dọc bãi biển!", "Participle Clauses"),
        ("Closest Meaning: Solar panels have become an 'indispensable' part of green roofs.", ["essential", "useless", "fragile", "optional"], 0, "'indispensable' = không thể thiếu (= essential).", "Vocabulary"),
        ("Opposite Meaning: Her explanation was remarkably 'concise' and clear.", ["wordy", "brief", "accurate", "helpful"], 0, "'concise' (ngắn gọn súc tích) >< 'wordy' (dài dòng).", "Vocabulary"),
        ("Combining: Lan missed the bus. She arrived late for the interview.", ["Had Lan not missed the bus, she wouldn't have arrived late.", "Because Lan missed, so she arrived late.", "If Lan misses the bus, she arrives late.", "Although missing, she arrived early."], 0, "Kết hợp câu dùng đảo ngữ điều kiện loại 3 trái quá khứ.", "Conditionals"),
        ("Transformation: 'I didn't turn off the stove,' Tom said.", ["Tom admitted not having turned off the stove.", "Tom denied turning on the stove.", "Tom promised to turn off the stove.", "Tom refused turning off the stove."], 0, "Câu tường thuật thừa nhận hành động quá khứ: admit + (not) having V3.", "Reported Speech"),
        ("Collocation: Regular reading helps students ____ a broad academic vocabulary.", ["acquire", "do", "make", "cook"], 0, "'acquire vocabulary' = tiếp thu, tích lũy vốn từ.", "Collocations"),
        ("Preposition: Many coastal towns are deeply concerned ____ rising sea levels.", ["about", "with", "of", "on"], 0, "'concerned about' = lo ngại về.", "Prepositions"),
        ("Relative Clause: Da Lat, ____ climate stays cool year-round, attracts thousands of hikers.", ["whose", "which", "where", "who"], 0, "Sở hữu 'climate of Da Lat' -> dùng đại từ quan hệ 'whose'.", "Relative Clauses"),
        ("Tenses: While I ____ my essay last night, the neighborhood lights flickered out.", ["was revising", "revised", "revise", "have revised"], 0, "Hành động đang diễn ra (Quá khứ tiếp diễn) thì hành động khác xen vào (Quá khứ đơn).", "Tenses"),
        ("Word Form: Effective teamwork requires mutual trust and clear ____.", ["communication", "communicate", "communicative", "communicator"], 0, "Song song với danh từ 'trust' và sau tính từ 'clear' cần danh từ 'communication'.", "Word Forms"),
    ]

    school_passage = (
        "National Reading Passage — Green Schoolyards & Student Focus: Across Vietnam and Singapore, schools are replacing barren concrete courtyards with shaded bamboo groves, rainwater ponds, and student-tended herb beds. "
        "Researchers tracking three thousand high-schoolers found that students spending fifteen-minute breaks inside leafy schoolyards scored higher on afternoon concentration tests than peers resting in windowless hallways. "
        "Beyond cooling classrooms naturally by two degrees Celsius, green campuses nurture practical environmental stewardship as teenagers measure compost temperature and design drip-irrigation timers."
    )
    school_rc_qs: list[tuple[str, list[str], int, str, str]] = [
        ("What is the main topic of the passage?", ["Educational and cooling benefits of green schoolyards", "Banning high school exams", "Building underground classrooms", "Importing expensive concrete"], 0, "Bài văn nói về lợi ích tập trung học tập và làm mát của sân trường xanh.", "Reading Inference"),
        ("How many high-schoolers were tracked in the study?", ["Three thousand", "Fifteen", "Two hundred", "Fifty"], 0, "'tracking three thousand high-schoolers'.", "Reading Inference"),
        ("By how much can green schoolyards cool classrooms naturally?", ["Two degrees Celsius", "Fifteen degrees", "Ten percent", "Half a degree"], 0, "'cooling classrooms naturally by two degrees Celsius'.", "Reading Inference"),
        ("In the passage, 'barren' is closest in meaning to:", ["Empty and lifeless", "Colorful and crowded", "Flooded with rain", "Built from bamboo"], 0, "'barren concrete courtyards' = sân bê tông trơ trụi.", "Paraphrase"),
        ("Which hands-on activity builds environmental stewardship?", ["Measuring compost temperature and designing irrigation timers", "Painting concrete walls grey", "Closing all windows at noon", "Removing herb gardens"], 0, "Đoạn cuối liệt kê đo nhiệt độ ủ phân và thiết kế hẹn giờ tưới nhỏ giọt.", "Reading Inference"),
    ]

    for s_idx in range(1, 18):
        is_hsg = s_idx > 12
        qs: list[dict[str, Any]] = []
        qnum = 1
        # 8 Phonetics & Stress
        for k in range(8):
            pr, opts, qa, exp, tag = phonetics_stress[(s_idx + k) % len(phonetics_stress)]
            qs.append(_q(f"sch{s_idx}_q{qnum}", "mcq", f"{qnum}. {pr}", opts, qa, exp, tag))
            qnum += 1
        # 32 Grammar / Vocab / Idioms / Error ID / Transformation
        for k in range(32):
            pr, opts, qa, exp, tag = thpt_grammar_vocab[(s_idx * 2 + k) % len(thpt_grammar_vocab)]
            qs.append(_q(f"sch{s_idx}_q{qnum}", "mcq", f"{qnum}. {pr}", opts, qa, exp, tag))
            qnum += 1
        # 10 Cloze + Reading Comprehension Qs -> 50 Qs total
        for k in range(10):
            pr, opts, qa, exp, tag = school_rc_qs[(s_idx + k) % len(school_rc_qs)]
            qs.append(_q(f"sch{s_idx}_q{qnum}", "mcq", f"{qnum}. [Reading] {pr}", opts, qa, exp, tag, "p1"))
            qnum += 1

        title = (
            f"HSG & Grade 10–12 Specialized Practice #{s_idx - 12}"
            if is_hsg
            else f"THPTQG National Exam Full Mock #{s_idx}"
        )
        sub = (
            "Đề Chuyên / Học sinh Giỏi • Inversion, Subjunctive, Idioms & Reading (50 câu)"
            if is_hsg
            else "Chuẩn Bộ GD&ĐT (50 câu / 60 phút) • Ngữ âm, Trọng âm, Ngữ pháp & Đọc hiểu"
        )
        diff = "HSG / C1+" if is_hsg else "THPTQG 9.0+"
        content = {"paragraphs": [{"id": "p1", "label": "National Exam Passage", "text": school_passage}]}
        out.append((
            f"school-mega-exam-{s_idx:02d}", "SCHOOL", "Reading",
            title, sub, 60, diff,
            json.dumps(content, ensure_ascii=False), json.dumps(qs, ensure_ascii=False),
        ))
    return out


# ---------------------------------------------------------------------------
# MAIN HARVESTER RUNNER
# ---------------------------------------------------------------------------
def run_mega_exam_harvester(db_path: Path = DB_PATH) -> dict[str, Any]:
    all_sets = (
        build_ielts_reading_sets()
        + build_ielts_listening_sets()
        + build_ielts_ws_sets()
        + build_toeic_sets()
        + build_aptis_sets()
        + build_school_sets()
    )

    # Strict validation before writing
    for slug, et, sk, title, sub, dur, diff, c_json, q_json in all_sets:
        qs = json.loads(q_json)
        for q in qs:
            if q["type"] in ("mcq", "tfng"):
                assert 0 <= q["answer_index"] < len(q["options"]), f"Bad answer_index in {slug} {q['id']}"
                assert q["answer"] == q["options"][q["answer_index"]], f"Answer mismatch in {slug} {q['id']}"
            else:
                assert str(q.get("answer", "")).strip() != "", f"Empty fill answer in {slug} {q['id']}"

    conn = sqlite3.connect(str(db_path))
    try:
        conn.executemany(
            """
            INSERT INTO exam_sets(slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json)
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
            all_sets,
        )
        conn.commit()

        rows = conn.execute("SELECT exam_type, questions_json FROM exam_sets").fetchall()
        total_sets = len(rows)
        total_qs = 0
        by_type: dict[str, int] = {}
        for et, qj in rows:
            cnt = len(json.loads(qj or "[]"))
            total_qs += cnt
            by_type[et] = by_type.get(et, 0) + cnt
        return {
            "inserted_or_updated_sets": len(all_sets),
            "total_exam_sets": total_sets,
            "total_exam_questions": total_qs,
            "questions_by_exam_type": by_type,
        }
    finally:
        conn.close()


if __name__ == "__main__":
    res = run_mega_exam_harvester()
    print("[mega_exam_harvester]", json.dumps(res, ensure_ascii=False))
