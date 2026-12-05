"""Synthesize 80 genuinely distinct English listening & speaking tracks via edge-tts (UK/US/AU)
with deterministic Windows SAPI WAV fallback if any remote TTS call fails.

Outputs playable MP3 (edge-tts) / WAV (SAPI fallback) tracks in web_portal/assets/v43-speech/
and writes web_portal/assets/v43-speech/speech_manifest.json with exact transcripts, voices,
SHA-256 hashes, byte sizes, and honest provenance labels (`synthesized_speech_neural_edge` vs
`synthesized_speech_sapi`).
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

import edge_tts

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "web_portal" / "assets" / "v43-speech"
MANIFEST_PATH = OUT_DIR / "speech_manifest.json"
SAPI_PS = ROOT / "scripts" / "render_v42_speech_audio.ps1"

# 80 genuinely distinct scripts across 4 families (20 Cambridge, 24 IELTS, 20 TOEIC, 16 Aptis/K12)
# Each tuple: (key, voice_id, accent_label, qas: list[(stem, answer, distractors, exp_vi)], text)
TRACK_SPECS = [
    # --- 20 CAMBRIDGE UK / Commonwealth tracks ---
    ("cam_v43_01", "en-GB-SoniaNeural", "UK", [("What day will the school chess tournament now take place?", "Wednesday afternoon.", ["Monday morning.", "Friday evening."], "Thông báo đổi từ thứ Hai sang chiều thứ Tư.")],
     "Attention students: because the sports hall floor is being repainted on Monday, this week's school chess tournament will now be held on Wednesday afternoon in the library annexe."),
    ("cam_v43_02", "en-GB-RyanNeural", "UK", [("How much does Liam pay for a monthly student railcard?", "Fourteen pounds.", ["Twenty-two pounds.", "Nine pounds fifty."], "Thẻ tháng sinh viên giá 14 bảng Anh.")],
     "Hi Sophie, I renewed my student railcard at Kingswood Station today. A single ticket used to cost six pounds, so paying fourteen pounds for the entire month is a huge saving."),
    ("cam_v43_03", "en-GB-SoniaNeural", "UK", [("What should hikers bring to the coastal nature walk?", "Binoculars and sturdy walking boots.", ["Swimming goggles and a tennis racket.", "Formal jackets and dress shoes."], "Cần mang ống nhòm và giày leo núi chắc chắn.")],
     "Welcome to Northbay Coastal Walk. The cliff path can get muddy near the lighthouse, so please wear sturdy walking boots and bring binoculars if you want to spot puffins."),
    ("cam_v43_04", "en-GB-RyanNeural", "UK", [("Where did Olivia leave her blue sketchbook?", "On the bench outside the art studio.", ["Under a table in the cafeteria.", "Inside locker eighteen."], "Olivia để quên tập vẽ trên ghế băng ngoài phòng mỹ thuật.")],
     "Has anyone seen a blue spiral sketchbook? I thought I dropped it in the cafeteria, then remembered setting it down on the wooden bench outside the art studio after pottery club."),
    ("cam_v43_05", "en-GB-SoniaNeural", "UK", [("Why does the train to Oxford terminate early today?", "Signal engineers are inspecting track points near Didcot.", ["Heavy snow blocked the countryside tunnel.", "A music festival closed the central square."], "Kỹ sư tín hiệu kiểm tra đường ray gần Didcot.")],
     "Station announcement: the ten twenty train to Oxford will terminate at Reading today while signal engineers inspect track points near Didcot. Free shuttle coaches wait outside exit two."),
    ("cam_v43_06", "en-GB-RyanNeural", "UK", [("Which dish does Ben recommend at the new noodle cafe?", "Roasted mushroom ramen.", ["Grilled salmon salad.", "Spicy beef tacos."], "Ben khuyên thử món mì ramen nấm nướng.")],
     "Clara, let us try the corner noodle cafe after class! Last Friday I ordered the roasted mushroom ramen and vegetable dumplings, and the broth tasted incredible."),
    ("cam_v43_07", "en-GB-SoniaNeural", "UK", [("When does the weekend pottery workshop finish?", "At four thirty p.m.", ["At eleven fifteen a.m.", "At seven o'clock."], "Khóa gốm kết thúc lúc 4:30 chiều.")],
     "Hello everyone! Our Saturday ceramic bowl workshop starts at one p.m. and wraps up cleanly at four thirty, leaving half an hour to wash brushes and glaze your pieces."),
    ("cam_v43_08", "en-GB-RyanNeural", "UK", [("What happened to Maya's biology notebook?", "She lent it to Dan for revision.", ["She lost it on the bus.", "She left it at home in Bristol."], "Maya cho Dan mượn vở ôn tập.")],
     "Teacher asks: Maya, do you have your microscope sketches today? Sorry Ms. Owen, I lent my biology notebook to Dan yesterday so he could copy the leaf diagrams."),
    ("cam_v43_09", "en-GB-SoniaNeural", "UK", [("Which musical instrument will Grace start learning this term?", "The cello.", ["The trumpet.", "The flute."], "Grace đăng ký học đàn cello.")],
     "Dad, our music school had two spare trumpets, but after listening to the youth orchestra I signed up for cello lessons on Thursday mornings instead."),
    ("cam_v43_10", "en-GB-RyanNeural", "UK", [("How are pupils travelling to Greenwood Farm tomorrow?", "By double-decker coach.", ["By underground train.", "By ferry across the canal."], "Cả lớp đi xe buýt du lịch hai tầng.")],
     "Reminder for Class Six B: please arrive outside the school gates by eight fifteen tomorrow morning. Our double-decker coach to Greenwood Farm departs promptly at eight thirty."),
    ("cam_v43_11", "en-GB-SoniaNeural", "UK", [("What colour jacket did Tom choose at the market?", "Dark olive green.", ["Bright yellow.", "Light grey."], "Tom chọn áo khoác màu xanh ô-liu đậm.")],
     "I tried on a light grey coat and a bright yellow raincoat at Camden Market, yet the dark olive green jacket felt warmest and matched my boots."),
    ("cam_v43_12", "en-GB-RyanNeural", "UK", [("Why was the swimming pool water warmer than usual?", "Solar rooftop heaters were switched on overnight.", ["Maintenance staff replaced the diving board.", "Outdoor air reached thirty-eight degrees."], "Hệ thống sưởi năng lượng mặt trời trên mái đã bật qua đêm.")],
     "Swimmers asked why lane three felt extra comfortable this morning. Our solar rooftop water heaters were activated overnight to hold twenty-eight degrees Celsius."),
    ("cam_v43_13", "en-GB-SoniaNeural", "UK", [("What chore must Leo finish before playing video games?", "Sorting the glass and paper recycling.", ["Mowing the neighbour's back lawn.", "Painting the garden gate."], "Leo phải phân loại rác kính và giấy tái chế.")],
     "Leo, before you switch on your console, please sort the glass jars and folded cardboard boxes into the blue recycling bins by the side porch."),
    ("cam_v43_14", "en-GB-RyanNeural", "UK", [("Which platform serves express trains to Cambridge?", "Platform nine.", ["Platform two.", "Platform eleven."], "Tàu nhanh đi Cambridge xuất phát ở sân ga số 9.")],
     "Excuse me, madam, the slow local service leaves from platform two, whereas the fast non-stop express to Cambridge departs from platform nine in six minutes."),
    ("cam_v43_15", "en-GB-SoniaNeural", "UK", [("What free item does the museum audio guide desk provide?", "Printed gallery trail maps for families.", ["Umbrellas for rainy walks.", "Disposable film cameras."], "Bàn hướng dẫn phát miễn phí bản đồ tham quan cho gia đình.")],
     "Visitors picking up audio headsets at the desk also receive free printed gallery trail maps showing where the dinosaur skeletons and medieval coins are exhibited."),
    ("cam_v43_16", "en-GB-RyanNeural", "UK", [("Where will Year Eight students plant fruit trees?", "Along the south fence beside the football pitch.", ["Inside the indoor science conservatory.", "Next to the bicycle repair shed."], "Học sinh trồng cây dọc hàng rào phía nam gần sân bóng.")],
     "This Friday afternoon our Eco Club will plant twelve apple saplings along the south fence beside the school football pitch. Garden gloves will be handed out at two."),
    ("cam_v43_17", "en-GB-SoniaNeural", "UK", [("Why did Chloe miss the start of the debate meeting?", "Her bicycle chain slipped near Park Street.", ["She had a dentist appointment downtown.", "Her watch stopped working overnight."], "Xích xe đạp của Chloe bị tuột gần phố Park.")],
     "Sorry I am eight minutes late for the debate rehearsal! My bicycle chain slipped halfway up Park Street and I had to stop beside the bakery to fix it."),
    ("cam_v43_18", "en-GB-RyanNeural", "UK", [("What prize will winners of the short story contest receive?", "Bookshop vouchers worth fifty pounds.", ["Cinema passes for twelve months.", "A weekend trip to Edinburgh."], "Người thắng cuộc nhận phiếu mua sách trị giá 50 bảng.")],
     "Submit your five-hundred-word autumn mystery story before October twenty-fifth. First place wins bookshop vouchers worth fifty pounds plus publication in our school magazine."),
    ("cam_v43_19", "en-GB-SoniaNeural", "UK", [("Which floor holds quiet study booths at Civic Library?", "The fourth floor.", ["The ground basement.", "The second mezzanine."], "Tầng bốn dành riêng cho các buồng tự học yên tĩnh.")],
     "If you need group tables with whiteboards, stay on floor two. Quiet solo study booths with desk lamps are located up on the fourth floor."),
    ("cam_v43_20", "en-GB-RyanNeural", "UK", [("When should campers return borrowed lanterns?", "Before nine a.m. on Sunday.", ["Late Friday evening.", "Next Wednesday noon."], "Trả đèn pin cắm trại trước 9 giờ sáng Chủ nhật.")],
     "Thanks for joining Riverside Youth Camp! Please wipe down borrowed battery lanterns and return them to Ranger Ali's tent before nine a.m. this Sunday."),

    # --- 24 IELTS Academic & General Training tracks (UK / US / AU voices) ---
    ("ielts_v43_01", "en-GB-SoniaNeural", "UK", [("What facility requires booking twenty-four hours in advance at Eastgate Sports Club?", "Indoor climbing wall lanes.", ["Open-air running track.", "Locker room showers."], "Bức tường leo núi trong nhà yêu cầu đặt lịch trước 24 giờ."), ("How long is the peak evening slot?", "Ninety minutes.", ["Thirty minutes.", "Three hours."], "Khung giờ cao điểm kéo dài 90 phút.")],
     "Eastgate Sports Club membership desk speaking. While the outdoor track is drop-in, indoor climbing wall lanes require booking twenty-four hours ahead. Evening peak sessions run for ninety minutes from six thirty to eight p.m."),
    ("ielts_v43_02", "en-GB-RyanNeural", "UK", [("Why did harbour engineers widen Lock Gate Four in 1908?", "Steam-powered grain barges had wider hulls.", ["Local fishermen requested sandy beaches.", "Icebergs threatened southern docks."], "Xà lan chở ngũ cốc chạy hơi nước có thân tàu rộng hơn.")],
     "Welcome to Harbour Heritage Audio Guide Stop Six. Although the brick warehouse dates from eighteen seventy-four, harbour engineers widened Lock Gate Four in nineteen zero-eight specifically because newer steam-powered grain barges carried wider steel hulls."),
    ("ielts_v43_03", "en-AU-NatashaNeural", "AU", [("What issue delayed the coral survey drone on Tuesday?", "Strong underwater currents off Heron Reef.", ["Missing solar chargers in Brisbane.", "Dead satellite batteries."], "Dòng chảy ngầm mạnh ngoài rạn san hô Heron làm chậm drone.")],
     "Marine biology fieldwork update from Heron Reef: our waterproof imaging drone captured clear seagrass transects on Monday, yet strong underwater currents forced technicians to pause Tuesday morning dives until slack tide."),
    ("ielts_v43_04", "en-US-JennyNeural", "US", [("Which variable most strongly predicted sidewalk cooling in Phoenix trials?", "Tree canopy density paired with permeable light paving.", ["Billboard height along highways.", "Subway train frequency underground."], "Mật độ tán cây kết hợp lát vỉa hè sáng màu thấm nước.")],
     "In today's urban climate lecture, notice the Phoenix street trial dataset: painting asphalt alone lowered midday warmth slightly, whereas pairing dense desert tree canopies with light permeable pavers cut pedestrian radiant heat by four point two degrees Celsius."),
    ("ielts_v43_05", "en-GB-SoniaNeural", "UK", [("What percentage of hospital textiles were recycled into insulation?", "Thirty-eight percent.", ["Ninety-five percent.", "Twelve percent."], "38% vải bệnh viện được tái chế thành vật liệu cách nhiệt.")],
     "Our circular textile pilot tracked four regional hospitals for eighteen months. Rather than incinerating retired cotton sheets, laundries shredded and sterilized thirty-eight percent of clean cotton offcuts into acoustic building insulation panels."),
    ("ielts_v43_06", "en-US-GuyNeural", "US", [("Why do rural telemetry stations add phase-change ice liners to vaccine fridges?", "To hold steady cooling across four cloudy days without sun.", ["To freeze fresh coffee beans overnight.", "To warm patient waiting benches."], "Giữ lạnh ổn định qua 4 ngày nhiều mây không có nắng.")],
     "Section four seminar on off-grid biomedical refrigeration: oversized lithium battery racks protect clinics for two days, while adding paraffin phase-change ice liners stabilizes cabinet cores below eight degrees across four consecutive overcast days."),
    ("ielts_v43_07", "en-GB-RyanNeural", "UK", [("What mistake did first-year architecture students commonly make in timber bridge models?", "Skipping diagonal bracing at mid-span joints.", ["Using too much waterproof varnish.", "Choosing overly thick concrete blocks."], "Quên thanh giằng chéo tại khớp nối giữa nhịp.")],
     "Professor Lee reviewing semester projects: several basswood truss bridges snapped early not from weak glue, but because teams skipped diagonal bracing at mid-span joints where shear forces peak."),
    ("ielts_v43_08", "en-AU-NatashaNeural", "AU", [("Where should community volunteers meet for Saturday's creek planting?", "At the timber footbridge by Elm Reserve.", ["Outside City Hall marble stairs.", "Inside Westgate Supermarket carpark."], "Tập trung tại cầu gỗ đi bộ khu bảo tồn Elm Reserve.")],
     "Saturday Landcare planting briefing: wear long sleeves and bring reusable water bottles. Team leaders will meet volunteers at eight thirty a.m. beside the timber footbridge at Elm Reserve with trays of native sedge."),
    ("ielts_v43_09", "en-US-JennyNeural", "US", [("How did university librarians make open reading rooms quieter without banning speech?", "Soft ambient sound masking combined with felt desk baffles.", ["Installing heavy steel vault doors.", "Replacing every laptop with chalk slates."], "Kết hợp che âm nền nhẹ và vách nỉ bàn học.")],
     "Acoustic retrofit case study: when Northfield University banned whispering, students simply shifted elsewhere. Installing wool felt desk partitions plus gentle pink-noise sound masking lowered speech distraction scores by forty-one percent."),
    ("ielts_v43_10", "en-GB-SoniaNeural", "UK", [("Which agricultural practice cuts winter nitrate leaching along river valleys?", "Sowing deep-root winter cover crops after autumn harvest.", ["Flooding pastures every January.", "Removing all roadside hedgerows."], "Gieo cây phủ đất rễ sâu vào mùa đông sau vụ thu hoạch thu.")],
     "Watershed agronomy lecture: bare ploughed soil loses heavy nitrogen during January rainstorms. Farmers who drill deep-rooted rye and clover cover crops immediately after autumn harvest trap residual nitrates until spring."),
    ("ielts_v43_11", "en-US-GuyNeural", "US", [("What advantage do electrically assisted cargo trikes show in historic centres?", "Higher parcel speed per kilometre through narrow pedestrian lanes.", ["Double the height of steel crane trucks.", "Ability to cross deep ocean shipping routes."], "Tốc độ giao bưu kiện nhanh hơn qua phố đi bộ hẹp.")],
     "Urban freight seminar: conventional delivery vans waste a third of shift hours searching for kerbside bays. Switching last-mile parcels from suburban micro-hubs onto electric cargo trikes delivers eighty percent of orders faster per kilometre."),
    ("ielts_v43_12", "en-GB-RyanNeural", "UK", [("What requirement must PhD candidates meet to borrow rare botanical folios?", "Reading inside the climate-controlled manuscript vault only.", ["Completing an oral exam in Latin.", "Submitting a five-hundred-pound cash deposit."], "Chỉ đọc tại phòng kho lưu trữ kiểm soát khí hậu.")],
     "Archive induction note: nineteenth-century botanical folios cannot leave the building. Doctoral researchers must present university identification and examine bound plates exclusively inside the climate-controlled manuscript vault."),
    ("ielts_v43_13", "en-AU-NatashaNeural", "AU", [("How much faster did modular cross-laminated timber assemble compared with poured concrete?", "Nearly five weeks ahead of schedule.", ["Two years slower.", "Six hours faster."], "Nhanh hơn gần 5 tuần so với đổ bê tông truyền thống.")],
     "Sustainable architecture review: builders in Vancouver tracked mid-rise apartment blocks using pre-fabricated cross-laminated timber panels. Crane crews enclosed six residential floors nearly five weeks ahead of conventional poured-concrete schedules."),
    ("ielts_v43_14", "en-US-JennyNeural", "US", [("Why did psychologists prefer expanding retrieval spacing over passive re-reading?", "Forced effortful recall rebuilds durable memory pathways.", ["Coloured highlighters damage textbook paper.", "Studying silently prevents eye strain."], "Gợi nhớ chủ động giãn cách củng cố đường dẫn trí nhớ bền vững.")],
     "Cognitive psychology briefing: re-reading highlighted margins builds a misleading illusion of fluency. Testing yourself at expanding gaps of one day, three days, and ten days forces active neural reconstruction."),
    ("ielts_v43_15", "en-GB-SoniaNeural", "UK", [("What change reduced ferry fuel burn along island commuter routes?", "Real-time hull wave sensors trimming engine speed before swells.", ["Removing passenger cabin seating.", "Replacing lifeboats with timber rafts."], "Cảm biến sóng thời gian thực tối ưu tốc độ động cơ.")],
     "Maritime engineering update: fitting real-time bow wave sensors allowed Orkney ferry captains to smooth throttle transitions ahead of deep tidal swells, cutting seasonal marine diesel consumption by eleven percent."),
    ("ielts_v43_16", "en-US-GuyNeural", "US", [("When does the city archive open its Saturday digitization workshop?", "Ten o'clock in the morning.", ["Six thirty in the evening.", "Eight sharp at dawn."], "Xưởng số hóa thứ Bảy mở cửa lúc 10 giờ sáng.")],
     "Public history fellowship announcement: community members learning to scan family letters and glass negatives should sign in at the ground lobby from ten a.m. sharp this Saturday."),
    ("ielts_v43_17", "en-GB-RyanNeural", "UK", [("Why were wind turbines paused briefly during autumn migration?", "Avian radar detected dense flocks approaching coastal ridges.", ["Technicians needed to paint blades bright pink.", "Strong sunshine overheated concrete bases."], "Radar chim phát hiện đàn chim di cư lớn tiến gần dãy tua-bin.")],
     "Renewable grid balance report: automated avian radar mounted near ridge wind farms curtails blade rotation for twenty-minute windows whenever dense flocks of migrating geese fly within two kilometres."),
    ("ielts_v43_18", "en-AU-NatashaNeural", "AU", [("Which nutrient showed a forty-two percent decline after reed-bed restoration?", "Dissolved phosphorus.", ["Pure liquid oxygen.", "Dissolved table salt."], "Phốt pho hòa tan giảm 42% sau khi phục hồi đầm sậy.")],
     "Six-year Severn estuary hydro-ecology summary: reconnecting blocked salt-marsh creeks and planting four kilometres of native reeds lowered dry-season dissolved phosphorus levels by forty-two percent."),
    ("ielts_v43_19", "en-US-JennyNeural", "US", [("What limits full automation in historic watch repair workshops?", "Delicate hand-fitting of century-old brass gear trains.", ["High cost of cardboard shipping labels.", "Shortage of electric wall sockets."], "Lắp chỉnh thủ công các bánh răng đồng cổ rất tinh xảo.")],
     "Craft economics podcast excerpt: while CNC lathes machine uniform replacement screws reliably, restoring century-old pocket watches still depends on master watchmakers adjusting brass gear friction by hand."),
    ("ielts_v43_20", "en-GB-SoniaNeural", "UK", [("Who qualifies for reduced evening theatre tickets on Tuesdays?", "Full-time students and senior pass holders.", ["Only visiting film directors.", "Corporate sponsors exclusively."], "Sinh viên chính quy và người cao tuổi có thẻ ưu đãi.")],
     "Civic Playhouse booking desk: Tuesday evening matinees offer thirty percent seating discounts for valid full-time student cards and municipal senior transit pass holders."),
    ("ielts_v43_21", "en-US-GuyNeural", "US", [("What safety feature shuts down automated warehouse sorters instantly?", "Optical light curtains bordering conveyor zones.", ["Painted yellow parking lines outdoors.", "Loud bell chimes at closing time."], "Màn chắn quang học dọc băng chuyền kích hoạt ngắt tức thì.")],
     "Logistics engineering talk: modern parcel sorting hubs surround high-speed diverters with infrared light curtains that halt belts within forty milliseconds if a gloved hand crosses the threshold."),
    ("ielts_v43_22", "en-GB-RyanNeural", "UK", [("What caused higher indoor humidity in freshly sealed apartments?", "Insufficient trickle ventilation after airtight window upgrades.", ["Too many wool rugs in bedrooms.", "Frequent piano practice at noon."], "Thiếu thông gió nhỏ giọt sau khi làm kín cửa sổ.")],
     "Building physics seminar: sealing historic apartments without adding heat-recovery trickle vents trapped cooking steam indoors, underscoring why airtightness always pairs with controlled ventilation."),
    ("ielts_v43_23", "en-AU-NatashaNeural", "AU", [("Where were the oldest wooden fishing traps discovered?", "Beneath sheltered tidal mudflats at low spring tide.", ["Inside volcanic mountain craters.", "On top of alpine glacier peaks."], "Dưới bãi bùn thủy triều kín gió khi nước ròng.")],
     "Archaeology lecture extract: low oxygen levels beneath sheltered tidal mudflats preserved woven hazel fishing traps for nearly four thousand years until a spring low tide exposed them."),
    ("ielts_v43_24", "en-US-JennyNeural", "US", [("Why do telecom engineers calculate link budgets before mounting rural towers?", "To ensure received signal power stays above path loss and rain fade.", ["To lower copper wiring paint costs.", "To print taller paper posters."], "Đảm bảo công suất thu vượt suy hao đường truyền và suy giảm do mưa.")],
     "Telecom systems tutorial: before deploying microwave backhaul across coastal hills, engineers sum antenna gains against free-space path loss and heavy rain attenuation to guarantee a solid fade margin."),

    # --- 20 TOEIC Workplace US tracks ---
    ("toeic_v43_01", "en-US-JennyNeural", "US", [("Where should signed courier receipts be filed?", "At Ms. Patel's procurement desk on Floor Four.", ["Inside the basement boiler room.", "At the airport baggage counter."], "Nộp biên nhận ở bàn thu mua của cô Patel tầng 4.")],
     "Hi Marcus, once the morning printing crates arrive at reception, please walk the signed courier receipts up to Ms. Patel's procurement desk on Floor Four."),
    ("toeic_v43_02", "en-US-GuyNeural", "US", [("When is the upgraded payroll portal scheduled to reopen?", "Monday at seven a.m.", ["Saturday midnight.", "Thursday at three thirty."], "Cổng lương mở lại lúc 7 giờ sáng thứ Hai.")],
     "Attention staff: IT will run scheduled database indexing on the payroll portal this Sunday evening. Employees can submit travel reimbursements again starting Monday at seven a.m."),
    ("toeic_v43_03", "en-US-JennyNeural", "US", [("Why was Ms. Kim's supplier meeting moved from Boardroom A?", "Acoustic engineers are testing conference microphones inside.", ["Roof leaks flooded carpet tiles.", "Fire alarms lost battery power."], "Kỹ sư âm thanh đang kiểm tra micro hội nghị trong phòng A.")],
     "Good morning everyone. Ms. Kim's two p.m. packaging supplier briefing has shifted from Boardroom A to Studio Room Three while acoustic engineers test our new ceiling microphones."),
    ("toeic_v43_04", "en-US-GuyNeural", "US", [("What discount does Summit Printing offer for orders placed before Friday?", "Fifteen percent off colour brochures.", ["Free international air freight.", "Buy one laser printer get two."], "Giảm 15% cho tờ rơi màu đặt trước thứ Sáu.")],
     "Thank you for calling Summit Commercial Printing. Businesses uploading press-ready PDFs for colour trade-show brochures before Friday five p.m. receive an automatic fifteen percent discount."),
    ("toeic_v43_05", "en-US-JennyNeural", "US", [("Which flight is now boarding through Gate Twelve?", "Flight six four two to Toronto.", ["Flight one zero eight to Tokyo.", "Flight nine three zero to Miami."], "Chuyến bay 642 đi Toronto đang lên máy bay ở cửa 12.")],
     "Final boarding announcement for Pacific Air flight six four two nonstop service to Toronto: passengers holding zones one through three may now proceed down Gate Twelve."),
    ("toeic_v43_06", "en-US-GuyNeural", "US", [("How can office visitors validate their garage parking tickets?", "Scan the paper stub at the lobby security kiosk.", ["Ask bus drivers outside Gate B.", "Mail receipts to accounting on Fridays."], "Quét cuống vé giấy tại quầy an ninh sảnh chính.")],
     "Visitor parking reminder: underground garage gates remain free for two hours when guests scan their paper entry stub at the ground-floor lobby security kiosk before leaving."),
    ("toeic_v43_07", "en-US-JennyNeural", "US", [("What problem did quality inspectors detect in Warehouse Seven?", "Three cartons lacked moisture barrier seals.", ["Delivery vans ran out of windshield wiper fluid.", "Ceiling clocks ran twenty minutes fast."], "Ba thùng hàng thiếu niêm phong chống ẩm.")],
     "Quality control voicemail from Warehouse Seven: please hold shipment batch forty-nine on bay two. Three outer cartons are missing waterproof moisture barrier seals."),
    ("toeic_v43_08", "en-US-GuyNeural", "US", [("Who will lead the cybersecurity compliance workshop next Wednesday?", "Devon Brooks from Cloud Infrastructure.", ["Hannah Cho from Legal Contracts.", "Carlos Diaz from Facilities."], "Devon Brooks thuộc bộ phận Hạ tầng Đám mây sẽ hướng dẫn.")],
     "All regional managers should RSVP for next Wednesday's forty-minute phishing and password rotation workshop, led by Devon Brooks from Cloud Infrastructure."),
    ("toeic_v43_09", "en-US-JennyNeural", "US", [("Why did Oakridge Hardware extend Saturday store hours?", "Spring gardening tools saw record weekend demand.", ["New electric cash registers arrived late.", "Staff scheduled an indoor staff picnic."], "Nhu cầu dụng cụ làm vườn mùa xuân tăng kỷ lục cuối tuần.")],
     "Store manager announcement: following record weekend turnout for lawn tools and outdoor lighting, Oakridge Hardware will remain open until eight p.m. every Saturday through July."),
    ("toeic_v43_10", "en-US-GuyNeural", "US", [("What must new factory apprentices wear before stepping past yellow floor lines?", "Steel-toed boots and safety glasses.", ["Blue cotton ties and blazers.", "Noise-cancelling music headphones."], "Giày mũi thép và kính bảo hộ lao động.")],
     "Floor supervisor safety briefing: visitors and new apprentices must wear certified safety glasses and steel-toed footwear before crossing the painted yellow safety perimeter."),
    ("toeic_v43_11", "en-US-JennyNeural", "US", [("What change helps Crestview Pharmacy process refills faster?", "Automated SMS pickup alerts when prescriptions are boxed.", ["Removing telephone waiting chairs.", "Closing drive-through lanes before noon."], "Tin nhắn SMS tự động báo khi đơn thuốc đã đóng gói xong.")],
     "Crestview Pharmacy service update: patients no longer need to wait at the counter. Our system sends an automated text alert the moment your prescription refill is checked and boxed."),
    ("toeic_v43_12", "en-US-GuyNeural", "US", [("How should staff report broken ergonomic office chairs?", "Open a Facilities ticket through the intranet portal.", ["Phone the municipal bus hotline.", "Leave sticky notes inside kitchen cabinets."], "Mở phiếu Facilities trên cổng nội bộ.")],
     "Please do not leave damaged office chairs in hallway fire exits. Log onto the intranet Facilities portal and submit the asset tag sticker number for same-day repair."),
    ("toeic_v43_13", "en-US-JennyNeural", "US", [("What feature differentiates the ProDesk dual monitor arm?", "Cable management channels hidden inside aluminium joints.", ["Built-in espresso heating plates.", "Wooden wheels for outdoor grass."], "Rãnh giấu dây cáp gọn bên trong khớp nhôm.")],
     "Product launch highlight: unlike bulky plastic stands, our ProDesk dual monitor arm hides HDMI and power cords neatly inside precision aluminium joints."),
    ("toeic_v43_14", "en-US-GuyNeural", "US", [("When does early-bird registration for the Logistics Expo expire?", "On March thirty-first.", ["On January second.", "On December tenth."], "Hạn chót đăng ký sớm là ngày 31 tháng 3.")],
     "Plan ahead for the North American Supply Chain Expo! Register your team before March thirty-first to lock in early-bird exhibition floor pricing and keynote badges."),
    ("toeic_v43_15", "en-US-JennyNeural", "US", [("Why is the east freight elevator unavailable until eleven o'clock?", "Technicians are testing emergency weight sensors.", ["Housekeeping is waxing third-floor carpets.", "Delivery trucks blocked alley shutters."], "Kỹ thuật viên đang kiểm tra cảm biến tải trọng khẩn cấp.")],
     "Morning building notice: the east freight elevator will stay offline between eight and eleven a.m. today while technicians run annual emergency weight sensor checks."),
    ("toeic_v43_16", "en-US-GuyNeural", "US", [("Where can conference attendees join the afternoon coffee networking break?", "At the glass atrium overlooking Harbor Boulevard.", ["Inside Basement Storage Unit B.", "On the rooftop helipad."], "Tại sảnh kính nhìn ra đại lộ Harbor.")],
     "Following Dr. Chen's keynote, please join speakers and exhibitors for fresh espresso and pastries upstairs in the sunlit glass atrium overlooking Harbor Boulevard."),
    ("toeic_v43_17", "en-US-JennyNeural", "US", [("What document should freelance designers attach with monthly invoices?", "Signed project milestone sign-off sheets.", ["Personal passport photographs.", "Restaurant lunch receipts."], "Bảng nghiệm thu cột mốc dự án đã ký.")],
     "Accounts payable reminder for external vendors and freelance designers: always attach signed project milestone sign-off sheets to PDF invoices to avoid thirty-day payment delays."),
    ("toeic_v43_18", "en-US-GuyNeural", "US", [("What saved Maple Bakery twelve hundred dollars quarterly?", "Installing timer switches on display freezer lighting.", ["Stopping morning bread deliveries altogether.", "Printing paper menus on smaller napkins."], "Lắp công tắc hẹn giờ cho đèn tủ đông trưng bày.")],
     "Small business efficiency feature: by installing smart timer switches on display freezer lighting and preheating ovens thirty minutes later, Maple Bakery cut electric bills by twelve hundred dollars per quarter."),
    ("toeic_v43_19", "en-US-JennyNeural", "US", [("Who should handle media interview inquiries during today's product event?", "Elena Ruiz at Communications Desk Two.", ["Security guards at the loading bay.", "Kitchen staff in Hall C."], "Elena Ruiz tại Quầy Truyền thông số 2.")],
     "Event volunteer check-in note: if visiting journalists request interviews with engineering leads, please escort them straight to Elena Ruiz at Communications Desk Two."),
    ("toeic_v43_20", "en-US-GuyNeural", "US", [("What should trainees complete before accessing the staging sandbox?", "Two short modules on customer data privacy.", ["A three-hour marathon swim.", "Handwritten paper tax audits."], "Hoàn thành 2 bài học ngắn về bảo mật dữ liệu khách hàng.")],
     "Welcome to our summer software internship! Before requesting staging database access tokens, please complete both fifteen-minute modules covering customer privacy and access controls."),

    # --- 16 APTIS + K12 Primary Listening tracks ---
    ("aptis_v43_01", "en-GB-SoniaNeural", "UK", [("What will Claire buy for her grandfather's birthday?", "A lightweight wool garden scarf.", ["A heavy steel toolbox.", "An electric kitchen mixer."], "Khăn len nhẹ quàng cổ khi làm vườn.")],
     "I thought about buying Grandpa another garden spade, yet he already owns three, so I ordered a warm lightweight wool scarf in his favourite navy blue instead."),
    ("aptis_v43_02", "en-US-JennyNeural", "US", [("Why do elementary pupils practise sorting recyclable bottles on Fridays?", "To build clean classroom habits and count green points.", ["To sell empty boxes to bus companies.", "To replace math lessons permanently."], "Xây thói quen lớp học xanh và tích điểm thi đua.")],
     "Good morning Grade Three! Every Friday before lunch, our eco monitors count clean plastic bottles and flattened paper cartons to add green points to your class poster."),
    ("aptis_v43_03", "en-GB-RyanNeural", "UK", [("Where does Sam usually read English storybooks before bed?", "On a cosy armchair beside his bedroom lamp.", ["Inside a noisy bus shelter.", "Standing by the kitchen stove."], "Trên ghế bành êm ái cạnh đèn ngủ.")],
     "Each evening after dinner, Sam reads ten pages of an adventure story on the armchair beside his bedroom lamp and records new phrases in a notebook."),
    ("aptis_v43_04", "en-US-GuyNeural", "US", [("How many red apples did Mia put into her picnic basket?", "Five fresh apples.", ["Two green lemons.", "Twelve brown potatoes."], "5 quả táo đỏ tươi.")],
     "Let us pack our Saturday park picnic! Mia washed five crisp red apples, packed cheese sandwiches, and filled two thermos bottles with cool water."),
    ("aptis_v43_05", "en-GB-SoniaNeural", "UK", [("Why did the community choir switch practice evenings to Thursday?", "Their accompanist teaches piano lessons on Mondays.", ["The town hall heating breaks on weekends.", "Members wanted earlier morning jogging."], "Người đệm đàn dạy piano vào các tối thứ Hai.")],
     "Notice for choir singers: starting next week, evening rehearsals move from Monday to Thursday at seven p.m. so our pianist Mrs. Grant can attend after her teaching hours."),
    ("aptis_v43_06", "en-US-JennyNeural", "US", [("What weather advice does the park ranger give families?", "Carry sun hats and refillable bottles along open trails.", ["Wear heavy winter snow boots in July.", "Stay inside cars during sunny mornings."], "Đội mũ che nắng và mang bình nước trên đường mòn thoáng.")],
     "Park ranger morning tip: shaded pine trails stay cool, though south meadow overlooks receive bright midday sun—pack wide sun hats and keep water bottles topped up at spring taps."),
    ("aptis_v43_07", "en-GB-RyanNeural", "UK", [("Which hobby helped Arthur improve his spoken confidence?", "Joining a weekly amateur radio and storytelling club.", ["Deleting every bookmark on his tablet.", "Sleeping late on Saturday mornings."], "Tham gia câu lạc bộ kể chuyện và phát thanh hàng tuần.")],
     "I used to hesitate whenever speaking English aloud, until joining our neighbourhood storytelling club taught me to slow down, breathe steadily, and pause clearly."),
    ("aptis_v43_08", "en-US-GuyNeural", "US", [("What should Grade Five students verify before submitting science fair posters?", "Clear labels under every chart and clean spelling.", ["Gold glitter glue across paragraphs.", "Adding twenty blank extra pages."], "Nhãn rõ dưới mỗi biểu đồ và chính tả chính xác.")],
     "Grade Five science fair checklist: before pinning your poster onto display boards, check that every bar graph carries clear units and every heading is spelled cleanly."),
    ("aptis_v43_09", "en-GB-SoniaNeural", "UK", [("Why did two neighbours build a shared herb planter outside?", "To grow fresh mint and rosemary in limited balcony space.", ["To block delivery scooters on sidewalks.", "To store rusty garden buckets."], "Trồng bạc hà và hương thảo chung vì ban công nhỏ.")],
     "Our building flats have tiny balconies, so Hannah and I built one cedar herb planter along the sunny courtyard wall where neighbours clip fresh basil and rosemary."),
    ("aptis_v43_10", "en-US-JennyNeural", "US", [("What makes morning bicycle commuting safer along Riverside Path?", "Wearing reflective vests and checking front LED lights.", ["Listening to loud concerts with both ears covered.", "Riding fast through blind tunnel corners."], "Mặc áo phản quang và kiểm tra đèn LED phía trước.")],
     "Spring bike safety clinic: mornings start misty beside the river, so check front white LED beams and slip on a reflective strap before rolling onto Riverside Path."),
    ("aptis_v43_11", "en-GB-RyanNeural", "UK", [("What topic do two colleagues disagree on about hybrid work?", "Whether creative brainstorming works better in person or remotely.", ["How much milk to order for office tea.", "Which metro station sits closest to docks."], "Liệu brainstorm sáng tạo hiệu quả hơn khi gặp trực tiếp hay làm từ xa.")],
     "Colleague dialogue: Nora enjoys quiet spreadsheets at home without interruptions, whereas Omar feels quick whiteboard sketches happen far faster when teammates gather around one studio desk."),
    ("aptis_v43_12", "en-US-GuyNeural", "US", [("When can library members borrow portable chess sets?", "At any weekend drop-in session.", ["Only once every five years.", "Strictly after midnight."], "Mượn tại bất kỳ buổi sinh hoạt cuối tuần nào.")],
     "Community notice: families visiting Maple Library on Saturdays and Sundays can check out wooden chess boards and domino trays right at the reception desk."),
    ("aptis_v43_13", "en-GB-SoniaNeural", "UK", [("What simple step keeps houseplants healthy during dry winters?", "Grouping pots away from hot radiators.", ["Watering leaves with boiling tea.", "Sealing curtains closed all week."], "Xếp chậu cây tránh xa lò sưởi nóng.")],
     "Indoor gardening clinic: most ferns turn brown in January not from poor soil, but dry air beside radiators. Move pots two metres back onto bright wooden shelves."),
    ("aptis_v43_14", "en-US-JennyNeural", "US", [("What did Preschool children notice on their colour walk?", "Yellow dandelions, green leaves, and blue painted benches.", ["Pink submarines inside bathtubs.", "Snowmen walking across beaches."], "Hoa bồ công anh vàng, lá xanh và ghế băng xanh lam.")],
     "Preschool story walk! Look around our morning park: one yellow flower by the path, three bright green leaves on a branch, and a cool blue bench waiting for us."),
    ("aptis_v43_15", "en-GB-RyanNeural", "UK", [("How does listening to short audio stories twice help learners?", "The first listen catches main ideas; the second picks out natural phrases.", ["Playing noise deletes battery power faster.", "Skipping transcripts builds guesswork habits."], "Lần đầu nắm ý chính; lần hai bắt cụm từ tự nhiên.")],
     "Study tip for B1 learners: listen to each short clip once without reading, then replay with the transcript open to underline natural collocations and linking sounds."),
    ("aptis_v43_16", "en-US-GuyNeural", "US", [("What goal does Zopalish's daily fifteen-minute habit target?", "Steady long-term recall without last-minute cramming.", ["Memorizing random symbols once a year.", "Avoiding speaking practice entirely."], "Duy trì trí nhớ bền vững mỗi ngày thay vì học nhồi phút chót.")],
     "Fifteen focused minutes each evening reviewing overdue flashcards and listening closely outperforms three stressful hours of last-minute cramming before exam weekend."),
]


def _synth_sapi_wav(text: str, voice_hint: str, out_wav: Path) -> bool:
    sapi_voice = "Microsoft Zira Desktop" if any(n in voice_hint for n in ("Sonia", "Jenny", "Natasha", "Aria", "Zira")) else "Microsoft David Desktop"
    ps_cmd = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.SelectVoice('{sapi_voice}'); "
        "$s.Rate = -1; "
        f"$s.SetOutputToWaveFile('{str(out_wav)}'); "
        f"$s.Speak(@'\n{text}\n'@); "
        "$s.SetOutputToDefaultAudioDevice(); $s.Dispose()"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=False, capture_output=True)
    return res.returncode == 0 and out_wav.is_file() and out_wav.stat().st_size > 4096


async def _synth_edge_batch(specs: list) -> list[dict]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    existing: dict[str, dict] = {}
    if MANIFEST_PATH.is_file():
        try:
            for item in json.loads(MANIFEST_PATH.read_text(encoding="utf-8")):
                fpath = OUT_DIR / item.get("filename", "")
                if fpath.is_file() and fpath.stat().st_size > 4096:
                    existing[item["key"]] = item
        except Exception:
            existing = {}

    sem = asyncio.Semaphore(5)

    async def _one(spec: tuple) -> dict:
        key, voice, accent, qas, text = spec
        if key in existing:
            return existing[key]
        h = hashlib.sha256(f"{key}|{voice}|{text}".encode("utf-8")).hexdigest()[:16]
        mp3_name = f"{key}_{h}.mp3"
        mp3_path = OUT_DIR / mp3_name
        prov = "synthesized_speech_neural_edge"
        fname = mp3_name
        fpath = mp3_path

        async with sem:
            ok = False
            for _attempt in range(2):
                try:
                    comm = edge_tts.Communicate(text, voice, rate="-4%")
                    await comm.save(str(mp3_path))
                    if mp3_path.is_file() and mp3_path.stat().st_size > 4096:
                        ok = True
                        break
                except Exception:
                    await asyncio.sleep(0.6)
            if not ok:
                wav_name = f"{key}_{h}.wav"
                wav_path = OUT_DIR / wav_name
                if mp3_path.exists():
                    mp3_path.unlink()
                if not _synth_sapi_wav(text, voice, wav_path):
                    raise RuntimeError(f"Both edge_tts and SAPI failed for {key}")
                prov = "synthesized_speech_sapi"
                fname = wav_name
                fpath = wav_path

        sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        return {
            "key": key,
            "voice": voice,
            "accent": accent,
            "filename": fname,
            "audio_url": f"/assets/v43-speech/{fname}",
            "audio_provenance": prov,
            "size_bytes": fpath.stat().st_size,
            "sha256": sha,
            "text": text,
            "qas": qas,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    records = await asyncio.gather(*(_one(s) for s in specs))
    return list(records)


def main() -> int:
    records = asyncio.run(_synth_edge_batch(TRACK_SPECS))
    MANIFEST_PATH.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    by_prov = {}
    for r in records:
        by_prov[r["audio_provenance"]] = by_prov.get(r["audio_provenance"], 0) + 1
    print(json.dumps({"total_tracks": len(records), "provenance": by_prov, "dir": str(OUT_DIR)}, indent=2))
    return 0 if len(records) == 80 else 1


if __name__ == "__main__":
    raise SystemExit(main())
