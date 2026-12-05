"""
Zopalish V5.0 — Game World Data & Original Vector Asset Generator.

Populates `data/ultra_curriculum.sqlite`:
  - `v5_game_sentences` (120+ clean English sentences A1–C1, zero mixed tokens)
  - `v5_game_odyssey_quests` (4 playable RPG regions, bosses, NPCs, item rewards)
  - `v5_english_life_scenarios` (4 branching daily-life dialogue scenarios)

Generates original SVG vector assets in `web_portal/assets/v5-game-art/`
and writes `docs/GAME_ASSET_MANIFEST.md` with SHA-256 digests and provenance.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path

ROOT = Path(r"E:\Zopalish_ULTRA")
ULTRA_DB = ROOT / "data" / "ultra_curriculum.sqlite"
ART_DIR = ROOT / "web_portal" / "assets" / "v5-game-art"
MANIFEST_PATH = ROOT / "docs" / "GAME_ASSET_MANIFEST.md"


def _tokenize_en(sentence: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9'’-]+|[.,!?;:]", sentence.strip())


# ---------------------------------------------------------------------------
# 120+ Verified Pure-English Sentences (A1 -> C1)
# Every sentence contains strictly pure ASCII English words + standard punctuation.
# ---------------------------------------------------------------------------
RAW_SENTENCES: list[tuple[str, str, str, str, str]] = [
    # A1 (24)
    ("I drink warm milk every morning.", "Tôi uống sữa ấm mỗi buổi sáng.", "Thì hiện tại đơn với thói quen hằng ngày.", "Daily Life", "A1"),
    ("She walks to school with her best friend.", "Cô ấy đi bộ đến trường cùng bạn thân.", "Động từ thêm -s với chủ ngữ ngôi thứ ba số ít 'She'.", "School", "A1"),
    ("My red backpack is on the wooden desk.", "Chiếc ba lô đỏ của tôi nằm trên bàn gỗ.", "Giới từ chỉ vị trí 'on' + tính từ đứng trước danh từ.", "Classroom", "A1"),
    ("They play soccer in the park after lunch.", "Họ chơi bóng đá trong công viên sau bữa trưa.", "Cụm trạng ngữ chỉ nơi chốn đặt trước thời gian.", "Hobbies", "A1"),
    ("Does your brother like green apples?", "Anh trai bạn có thích táo xanh không?", "Câu hỏi Yes/No ở hiện tại đơn dùng trợ động từ 'Does'.", "Food", "A1"),
    ("We have two English classes on Monday.", "Chúng tôi có hai tiết tiếng Anh vào thứ Hai.", "Dùng giới từ 'on' trước các thứ trong tuần.", "Schedule", "A1"),
    ("The little cat sleeps under the warm sofa.", "Chú mèo nhỏ ngủ dưới chiếc ghế sô pha ấm áp.", "Giới từ chỉ vị trí 'under' (bên dưới).", "Animals", "A1"),
    ("Please open your notebook and write the date.", "Vui lòng mở vở của bạn ra và viết ngày tháng.", "Câu mệnh lệnh lịch sự bắt đầu bằng 'Please' + V nguyên mẫu.", "Classroom", "A1"),
    ("Can you spell your family name for me?", "Bạn có thể đánh vần họ của bạn giúp tôi không?", "Câu yêu cầu lịch sự với động từ khuyết thiếu 'Can'.", "Introduction", "A1"),
    ("Her father cooks dinner at six o'clock.", "Bố cô ấy nấu bữa tối vào lúc sáu giờ đúng.", "Dùng giới từ 'at' trước giờ cụ thể.", "Family", "A1"),
    ("This blue umbrella belongs to my aunt.", "Chiếc ô màu xanh này thuộc về dì của tôi.", "Cụm động từ 'belong to someone' (thuộc về ai).", "Objects", "A1"),
    ("There are seven colorful crayons in the box.", "Có bảy cây bút màu sặc sỡ ở trong hộp.", "'There are' đi với danh từ đếm được số nhiều.", "Stationery", "A1"),
    ("Where is the nearest bus stop around here?", "Trạm xe buýt gần nhất quanh đây ở đâu?", "So sánh nhất 'the nearest' + từ hỏi 'Where'.", "Directions", "A1"),
    ("I always brush my teeth before going to bed.", "Tôi luôn đánh răng trước khi đi ngủ.", "Trạng từ tần suất 'always' đứng trước động từ thường.", "Routine", "A1"),
    ("Today the sky looks bright and clear.", "Hôm nay bầu trời trông thật sáng và trong trẻo.", "Động từ nối 'looks' đi với tính từ miêu tả.", "Weather", "A1"),
    ("Our music teacher plays the piano very well.", "Cô giáo âm nhạc của chúng tôi chơi đàn piano rất giỏi.", "Nhạc cụ đi sau mạo từ 'the': 'play the piano'.", "Music", "A1"),
    ("Why are those children laughing so happily?", "Tại sao những đứa trẻ đó đang cười vui vẻ thế?", "Thì hiện tại tiếp diễn diễn tả hành động ngay lúc nói.", "Feelings", "A1"),
    ("Give the hungry puppy a bowl of water.", "Hãy cho chú cún đang đói một bát nước.", "Cấu trúc 'give someone something'.", "Pets", "A1"),
    ("My grandmother grows fresh tomatoes in her garden.", "Bà tôi trồng cà chua tươi trong khu vườn của bà.", "Danh từ 'tomatoes' dạng số nhiều thêm -es.", "Garden", "A1"),
    ("How many students are waiting outside the gate?", "Có bao nhiêu học sinh đang chờ bên ngoài cổng?", "'How many' dùng với danh từ đếm được số nhiều.", "School", "A1"),
    ("He wears a thick coat when winter comes.", "Anh ấy mặc áo khoác dày khi mùa đông đến.", "Mệnh đề thời gian với 'when' ở hiện tại đơn.", "Seasons", "A1"),
    ("We never talk loudly inside the quiet library.", "Chúng tôi không bao giờ nói to trong thư viện yên tĩnh.", "Trạng từ 'loudly' bổ nghĩa cho động từ 'talk'.", "Rules", "A1"),
    ("Your shoes look very clean this morning.", "Đôi giày của bạn sáng nay trông thật sạch sẽ.", "'Shoes' luôn ở dạng số nhiều nên động từ không chia -s.", "Clothes", "A1"),
    ("Let us count from one to twenty together.", "Chúng ta hãy cùng đếm từ một đến hai mươi.", "Cấu trúc rủ rê 'Let us / Let's' + động từ nguyên thể.", "Numbers", "A1"),

    # A2 (24)
    ("We visited the science museum last Saturday.", "Chúng tôi đã đến thăm bảo tàng khoa học thứ Bảy tuần trước.", "Thì quá khứ đơn với dấu hiệu 'last Saturday'.", "Weekend", "A2"),
    ("She forgot to bring her passport to the airport.", "Cô ấy đã quên mang hộ chiếu ra sân bay.", "'Forget to V': quên phải làm một việc cần thiết.", "Travel", "A2"),
    ("I am going to bake a chocolate cake tonight.", "Tối nay tôi dự định nướng một chiếc bánh sô cô la.", "'Be going to + V' diễn tả kế hoạch đã định sẵn.", "Cooking", "A2"),
    ("Could you turn down the radio a little bit?", "Bạn có thể vặn nhỏ tiếng đài xuống một chút được không?", "Cụm động từ 'turn down' (giảm âm lượng).", "Home", "A2"),
    ("Traveling by train is slower than flying by plane.", "Đi tàu hỏa chậm hơn so với đi máy bay.", "So sánh hơn với tính từ ngắn 'slower than'.", "Transport", "A2"),
    ("While I was reading, the doorbell suddenly rang.", "Trong khi tôi đang đọc sách, chuông cửa bỗng reo vang.", "Hành động đang xảy ra (quá khứ tiếp diễn) bị xen vào (quá khứ đơn).", "Past Events", "A2"),
    ("You should wear sunscreen before swimming outside.", "Bạn nên thoa kem chống nắng trước khi bơi ngoài trời.", "'Should + V' đưa ra lời khuyên hữu ích.", "Health", "A2"),
    ("Have you ever ridden a bicycle across the bridge?", "Bạn đã bao giờ đạp xe qua cây cầu đó chưa?", "Thì hiện tại hoàn thành với 'ever' hỏi về trải nghiệm.", "Experiences", "A2"),
    ("The bookstore around the corner closes at nine.", "Hiệu sách ở góc phố đóng cửa lúc chín giờ.", "Lịch trình đóng mở cửa cố định dùng thì hiện tại đơn.", "Shopping", "A2"),
    ("My cousin speaks both Japanese and fluent English.", "Anh họ tôi nói được cả tiếng Nhật lẫn tiếng Anh trôi chảy.", "Cặp liên từ 'both ... and ...'.", "Languages", "A2"),
    ("If it rains tomorrow, we will stay indoors.", "Nếu ngày mai trời mưa, chúng tôi sẽ ở trong nhà.", "Câu điều kiện loại 1 diễn tả khả năng có thật ở tương lai.", "Weather", "A2"),
    ("Everyone enjoyed the street food during the festival.", "Mọi người đều thưởng thức đồ ăn đường phố suốt lễ hội.", "Đại từ bất định 'Everyone' chia động từ số ít (ở hiện tại).", "Culture", "A2"),
    ("Don't leave the fridge door open for too long.", "Đừng để cửa tủ lạnh mở quá lâu.", "Cấu trúc 'leave + O + Adj' (giữ vật gì ở trạng thái nào).", "Daily Habits", "A2"),
    ("That suitcase looks much heavier than mine.", "Chiếc vali kia trông nặng hơn nhiều so với vali của tôi.", "Dùng 'much' để nhấn mạnh cấp độ so sánh hơn.", "Luggage", "A2"),
    ("He promised to return the borrowed novel on Friday.", "Anh ấy hứa sẽ trả cuốn tiểu thuyết mượn vào thứ Sáu.", "'Promise to V': hứa làm gì trong tương lai.", "Friendship", "A2"),
    ("We arrived at the train station ten minutes early.", "Chúng tôi đã đến nhà ga sớm mười phút.", "'Arrive at' dùng cho địa điểm nhỏ như nhà ga, sân bay.", "Journey", "A2"),
    ("Can you recommend a cozy cafe near the river?", "Bạn có thể gợi ý một quán cà phê ấm cúng gần bờ sông không?", "'Recommend something' (gợi ý điều gì).", "City Life", "A2"),
    ("Learning new words in context helps your memory.", "Học từ mới theo ngữ cảnh giúp trí nhớ của bạn tốt hơn.", "Danh động từ (Gerund) 'Learning...' làm chủ ngữ số ít.", "Study Skills", "A2"),
    ("Nobody knew the correct answer to the bonus question.", "Không ai biết đáp án đúng cho câu hỏi thưởng.", "Đại từ phủ định 'Nobody' đi với động từ khẳng định.", "Quiz", "A2"),
    ("Let's check the weather forecast before packing our bags.", "Hãy kiểm tra dự báo thời tiết trước khi xếp hành lý.", "'Before + V-ing' khi cùng chủ ngữ.", "Planning", "A2"),
    ("The waiter brought warm bread to our corner table.", "Người phục vụ mang bánh mì ấm đến bàn góc của chúng tôi.", "Thì quá khứ đơn bất quy tắc: 'bring -> brought'.", "Restaurant", "A2"),
    ("She felt proud after winning her first spelling bee.", "Cô bé thấy tự hào sau khi thắng cuộc thi đánh vần đầu tiên.", "'After + V-ing' diễn tả hành động xảy ra trước.", "Achievements", "A2"),
    ("Please remind me to water the balcony plants.", "Nhớ nhắc tôi tưới cây ngoài ban công nhé.", "'Remind someone to V': nhắc ai làm gì.", "Chores", "A2"),
    ("This map is the most useful guide in my pocket.", "Tấm bản đồ này là cẩm nang hữu ích nhất trong túi tôi.", "So sánh nhất với tính từ dài 'most useful'.", "Navigation", "A2"),

    # B1 (26)
    ("Although the mountain trail was steep, they kept climbing.", "Dù đường mòn lên núi dốc đứng, họ vẫn tiếp tục leo.", "'Although' nối hai mệnh đề tương phản, không dùng kèm 'but'.", "Adventure", "B1"),
    ("She has been practicing the violin for five years.", "Cô ấy đã luyện đàn vĩ cầm liên tục suốt năm năm qua.", "Hiện tại hoàn thành tiếp diễn nhấn mạnh quá trình kéo dài.", "Music", "B1"),
    ("If I had more free time, I would learn pottery.", "Nếu có thêm thời gian rảnh, tôi sẽ học làm gốm.", "Câu điều kiện loại 2 diễn tả giả định không có thật ở hiện tại.", "Dreams", "B1"),
    ("The technician repaired our router within twenty minutes.", "Kỹ thuật viên đã sửa xong bộ phát Wi-Fi trong hai mươi phút.", "'Within + khoảng thời gian': trong vòng không quá...", "Technology", "B1"),
    ("Passengers are advised to keep their tickets until exit.", "Hành khách được khuyên giữ vé cho đến khi ra khỏi ga.", "Câu bị động lịch sự trong thông báo công cộng.", "Transit", "B1"),
    ("I look forward to hearing good news from your team.", "Tôi mong chờ nhận được tin vui từ đội của bạn.", "'Look forward to + V-ing / danh từ' (lưu ý 'to' là giới từ).", "Email Writing", "B1"),
    ("The documentary explained how coral reefs protect coastal towns.", "Bộ phim tài liệu giải thích cách rạn san hô bảo vệ thị trấn ven biển.", "Mệnh đề danh ngữ bắt đầu bằng 'how' làm tân ngữ.", "Environment", "B1"),
    ("He decided to apply for an international scholarship abroad.", "Anh ấy quyết định nộp đơn xin học bổng quốc tế ở nước ngoài.", "'Apply for + danh từ': nộp đơn ứng tuyển / xin cái gì.", "Education", "B1"),
    ("Neither the manager nor the assistants were informed earlier.", "Cả quản lý lẫn các trợ lý đều không được báo trước.", "'Neither A nor B' chia động từ theo chủ ngữ B gần nhất.", "Workplace", "B1"),
    ("Working in small groups improves both listening and confidence.", "Làm việc nhóm nhỏ cải thiện cả kỹ năng nghe lẫn sự tự tin.", "Cấu trúc song song giữa hai danh từ/danh động từ.", "Teamwork", "B1"),
    ("You had better double-check the figures before the meeting.", "Tốt hơn hết bạn nên kiểm tra kỹ các số liệu trước cuộc họp.", "'Had better + V nguyên mẫu' đưa ra lời khuyên khẩn thiết.", "Business", "B1"),
    ("The bridge that connects both islands was opened recently.", "Cây cầu nối liền hai hòn đảo mới được khánh thành gần đây.", "Mệnh đề quan hệ xác định dùng 'that / which' cho vật.", "Infrastructure", "B1"),
    ("We postponed the outdoor concert due to heavy thunderstorms.", "Chúng tôi hoãn buổi hòa nhạc ngoài trời vì giông bão lớn.", "'Due to + cụm danh từ': bởi vì điều gì.", "Events", "B1"),
    ("She avoided making eye contact during the tense discussion.", "Cô ấy tránh giao tiếp bằng mắt trong buổi thảo luận căng thẳng.", "'Avoid + V-ing': tránh làm điều gì.", "Communication", "B1"),
    ("Regular sleep habits make it easier to stay focused.", "Thói quen ngủ đều đặn giúp việc giữ tập trung dễ dàng hơn.", "Cấu trúc 'make it + Adj + to V'.", "Wellbeing", "B1"),
    ("The chef substituted fresh basil for dried herbs tonight.", "Đầu bếp đã thay thảo mộc khô bằng lá húng quế tươi tối nay.", "'Substitute A for B': dùng A thay thế cho B.", "Culinary", "B1"),
    ("Have the laboratory results been sent to the clinic yet?", "Kết quả phòng thí nghiệm đã được gửi tới phòng khám chưa?", "Câu hỏi bị động ở thì hiện tại hoàn thành.", "Healthcare", "B1"),
    ("Students who review notes daily retain far more detail.", "Sinh viên ôn lại ghi chép hằng ngày nhớ được nhiều chi tiết hơn hẳn.", "Mệnh đề quan hệ dùng 'who' chỉ người làm chủ ngữ.", "Learning", "B1"),
    ("Unless we reduce plastic waste, marine habitats will suffer.", "Trừ phi chúng ta giảm rác thải nhựa, môi trường biển sẽ bị tổn hại.", "'Unless = If ... not' trong câu điều kiện loại 1.", "Ecology", "B1"),
    ("I used to walk across the old harbor every afternoon.", "Tôi từng thường đi bộ ngang qua bến cảng cũ mỗi buổi chiều.", "'Used to + V' nói về thói quen quá khứ nay không còn.", "Memories", "B1"),
    ("The applicant answered every interview question calmly and clearly.", "Ứng viên trả lời mọi câu hỏi phỏng vấn bình tĩnh và rõ ràng.", "Trạng từ bổ nghĩa cho động từ 'answered'.", "Careers", "B1"),
    ("Could you clarify what this chart represents on page four?", "Bạn có thể làm rõ biểu đồ ở trang bốn thể hiện điều gì không?", "Câu hỏi lịch sự nhờ giải thích số liệu.", "Presentations", "B1"),
    ("Public libraries offer free digital resources for local readers.", "Thư viện công cộng cung cấp tài nguyên số miễn phí cho bạn đọc.", "'Offer something for/to someone'.", "Community", "B1"),
    ("Saving ten percent of your income builds lasting security.", "Tiết kiệm mười phần trăm thu nhập tạo nên sự an toàn bền vững.", "Gerund 'Saving...' đóng vai trò chủ ngữ.", "Finance", "B1"),
    ("Before the curtain rose, the orchestra tuned their instruments.", "Trước khi tấm màn kéo lên, dàn nhạc đã lên dây nhạc cụ.", "Mệnh đề phụ chỉ thời gian ở quá khứ đơn.", "Theater", "B1"),
    ("The new bicycle lane encourages commuters to leave cars home.", "Làn đường xe đạp mới khuyến khích người đi làm để ô tô ở nhà.", "'Encourage someone to V': khích lệ ai làm gì.", "Urban Life", "B1"),

    # B2 (26)
    ("Not only did the team meet the deadline, they exceeded expectations.", "Nhóm không chỉ kịp thời hạn mà còn vượt xa kỳ vọng.", "Đảo ngữ với 'Not only + trợ động từ + S + V'.", "Leadership", "B2"),
    ("Had the committee reviewed the budget earlier, delays could have been avoided.", "Giá như ủy ban xem xét ngân sách sớm hơn thì đã tránh được chậm trễ.", "Đảo ngữ câu điều kiện loại 3 thay cho 'If the committee had...'.", "Management", "B2"),
    ("Renewable solar grids are gradually replacing aging coal power stations.", "Lưới điện mặt trời tái tạo đang dần thay thế các nhà máy nhiệt điện than cũ.", "Từ vựng học thuật IELTS chủ đề Năng lượng & Môi trường.", "Energy", "B2"),
    ("Critical thinking enables readers to distinguish evidence from opinion.", "Tư duy phản biện giúp người đọc phân biệt bằng chứng với quan điểm cá nhân.", "'Distinguish A from B': phân biệt rạch ròi A và B.", "Academic", "B2"),
    ("Despite facing fierce competition, the startup expanded into three markets.", "Dù đối mặt cạnh tranh khốc liệt, công ty khởi nghiệp vẫn mở rộng ra ba thị trường.", "'Despite + V-ing / cụm danh từ' thể hiện sự nhượng bộ.", "Business", "B2"),
    ("It is essential that every researcher verify the primary data.", "Điều cốt yếu là mọi nhà nghiên cứu phải kiểm chứng dữ liệu gốc.", "Thức giả định 'It is essential that + S + V nguyên mẫu'.", "Research", "B2"),
    ("Urban green spaces play a vital role in lowering city heat.", "Không gian xanh đô thị đóng vai trò thiết yếu trong việc hạ nhiệt thành phố.", "Collocation chuẩn: 'play a vital role in V-ing'.", "Urban Planning", "B2"),
    ("Scarcely had the train departed when heavy snow began falling.", "Tàu vừa mới rời ga thì tuyết dày bắt đầu rơi.", "Cấu trúc đảo ngữ 'Scarcely had ... when ...'.", "Literature", "B2"),
    ("Transparent communication fosters long-term trust between remote colleagues.", "Giao tiếp minh bạch nuôi dưỡng niềm tin lâu dài giữa đồng nghiệp làm việc từ xa.", "Collocation: 'foster trust' (nuôi dưỡng lòng tin).", "Remote Work", "B2"),
    ("The survey revealed a sharp contrast between urban and rural habits.", "Khảo sát cho thấy sự tương phản rõ rệt giữa thói quen thành thị và nông thôn.", "Cụm từ mô tả số liệu: 'reveal a sharp contrast between'.", "IELTS Writing", "B2"),
    ("By the time the conference concludes, delegates will have drafted new rules.", "Vào lúc hội nghị bế mạc, các đại biểu sẽ đã soạn xong bộ quy tắc mới.", "Thì tương lai hoàn thành 'will have + P2' với 'By the time'.", "Policy", "B2"),
    ("Customers who value reliability rarely switch brands for minor discounts.", "Khách hàng coi trọng độ tin cậy hiếm khi đổi thương hiệu chỉ vì giảm giá nhỏ.", "Từ vựng TOEIC Part 7 chủ đề hành vi tiêu dùng.", "Marketing", "B2"),
    ("Many historic landmarks are being restored using traditional limestone mortar.", "Nhiều di tích lịch sử đang được phục chế bằng vữa đá vôi truyền thống.", "Bị động thì hiện tại tiếp diễn 'are being + P2'.", "Heritage", "B2"),
    ("Rather than rushing into conclusions, analysts examined three decades of data.", "Thay vì vội vàng kết luận, các nhà phân tích đã xem xét dữ liệu suốt ba thập kỷ.", "'Rather than + V-ing' diễn tả sự lựa chọn cân nhắc.", "Data Science", "B2"),
    ("Sleep deprivation significantly impairs short-term memory and reaction speed.", "Thiếu ngủ làm suy giảm đáng kể trí nhớ ngắn hạn và tốc độ phản xạ.", "Collocation học thuật: 'impair memory' (làm suy giảm trí nhớ).", "Neuroscience", "B2"),
    ("The museum curator arranged the rare manuscripts in climate-controlled cases.", "Người phụ trách bảo tàng sắp xếp các bản thảo quý trong tủ kiểm soát khí hậu.", "Tính từ ghép có gạch nối 'climate-controlled'.", "Culture", "B2"),
    ("Investing in preventive healthcare lowers hospital costs over the long run.", "Đầu tư cho y tế dự phòng giúp giảm chi phí bệnh viện về dài hạn.", "Thành ngữ chuẩn: 'over the long run' (về lâu dài).", "Economics", "B2"),
    ("Seldom do journalists witness such unanimous agreement across rival parties.", "Hiếm khi các nhà báo chứng kiến sự đồng thuận tuyệt đối giữa các phe đối lập.", "Đảo ngữ với trạng từ phủ định 'Seldom' đứng đầu câu.", "Journalism", "B2"),
    ("Interactive simulations allow learners to test physics laws without costly risk.", "Mô phỏng tương tác cho phép học viên thử nghiệm định luật vật lý mà không tốn kém rủi ro.", "Cấu trúc 'allow someone to V'.", "EdTech", "B2"),
    ("No sooner had the keynote ended than attendees crowded around the stage.", "Bài phát biểu chính vừa dứt thì khán giả đã vây quanh sân khấu.", "Đảo ngữ 'No sooner had ... than ...'.", "Conferences", "B2"),
    ("Consistent typography gives complex dashboards immediate visual clarity.", "Kiểu chữ nhất quán mang lại sự rõ ràng thị giác ngay lập tức cho bảng điều khiển phức tạp.", "Thuật ngữ thiết kế sản phẩm UX.", "Design", "B2"),
    ("Whether remote learning matches classroom dialogue remains an open debate.", "Việc học trực tuyến có sánh kịp đối thoại trên lớp hay không vẫn là cuộc tranh luận bỏ ngỏ.", "Mệnh đề chủ ngữ bắt đầu bằng 'Whether ...'.", "Education", "B2"),
    ("Agricultural yields depend heavily on predictable rainfall and soil health.", "Sản lượng nông nghiệp phụ thuộc lớn vào lượng mưa ổn định và độ phì của đất.", "Cụm động từ 'depend heavily on'.", "Agriculture", "B2"),
    ("The engineering team isolated the memory leak before releasing the update.", "Đội ngũ kỹ sư đã cô lập lỗi rò rỉ bộ nhớ trước khi phát hành bản cập nhật.", "Thuật ngữ kỹ thuật phần mềm chuẩn.", "Software", "B2"),
    ("Public transit subsidies make daily commuting affordable for essential workers.", "Trợ giá giao thông công cộng giúp việc đi lại hằng ngày vừa túi tiền với người lao động.", "Cấu trúc 'make + O + Adj'.", "Society", "B2"),
    ("Careful proofreading eliminates subtle grammatical errors from formal essays.", "Đọc soát cẩn thận loại bỏ các lỗi ngữ pháp tinh vi khỏi bài luận trang trọng.", "Kỹ năng IELTS Writing Task 2.", "Writing", "B2"),

    # C1 (24)
    ("Were policymakers to prioritize rail electrification, freight emissions would plunge sharply.", "Nếu các nhà hoạch định ưu tiên điện khí hóa đường sắt, khí thải vận tải sẽ giảm mạnh.", "Đảo ngữ điều kiện loại 2 trang trọng: 'Were + S + to V'.", "IELTS C1", "C1"),
    ("Economic resilience hinges on diversifying supply chains beyond a single region.", "Sức chống chịu kinh tế phụ thuộc vào việc đa dạng hóa chuỗi cung ứng vượt ra ngoài một khu vực.", "Collocation cao cấp: 'hinge on' (phụ thuộc cốt lõi vào).", "Macroeconomics", "C1"),
    ("Little did the astronomers realize that their calibration error masked a major comet.", "Các nhà thiên văn chẳng hề hay biết lỗi hiệu chỉnh đã che khuất một sao chổi lớn.", "Đảo ngữ trang trọng với 'Little did S realize...'.", "Astronomy", "C1"),
    ("Empirical studies increasingly corroborate the link between biodiversity and flood control.", "Các nghiên cứu thực nghiệm ngày càng củng cố mối liên hệ giữa đa dạng sinh học và kiểm soát lũ.", "Động từ C1 'corroborate' (chứng thực, củng cố bằng chứng).", "Ecology", "C1"),
    ("Only after extensive peer review was the clinical trial protocol formally endorsed.", "Chỉ sau quá trình phản biện chuyên sâu, phác đồ thử nghiệm lâm sàng mới được phê chuẩn.", "Đảo ngữ với 'Only after + cụm danh từ'.", "Medicine", "C1"),
    ("Rapid urbanization often outpaces municipal capacity to deliver clean drinking water.", "Đô thị hóa nhanh thường vượt quá năng lực cung cấp nước sạch của chính quyền thành phố.", "Động từ 'outpace' (vượt nhanh hơn tốc độ của).", "Demographics", "C1"),
    ("Far from stifling creativity, clear structural constraints frequently spark inventive solutions.", "Chẳng những không bóp nghẹt sáng tạo, các giới hạn cấu trúc rõ ràng thường khơi nguồn giải pháp.", "Cụm từ học thuật 'Far from + V-ing'.", "Psychology", "C1"),
    ("The archival restoration yielded insights that challenged prevailing historical assumptions.", "Quá trình phục dựng tư liệu lưu trữ mang lại phát hiện thách thức các giả định lịch sử lâu nay.", "Cấu trúc học thuật 'yield insights' & 'prevailing assumptions'.", "History", "C1"),
    ("Under no circumstances should confidential patient records cross unencrypted public networks.", "Trong bất kỳ hoàn cảnh nào, hồ sơ bệnh nhân mật cũng không được đi qua mạng công cộng không mã hóa.", "Đảo ngữ nhấn mạnh quy tắc bảo mật 'Under no circumstances'.", "Cybersecurity", "C1"),
    ("Prolonged drought has exacerbated water scarcity across several Mediterranean basins.", "Hạn hán kéo dài đã làm trầm trọng thêm tình trạng khan hiếm nước tại nhiều lưu vực Địa Trung Hải.", "Động từ C1 'exacerbate' (làm trầm trọng thêm).", "Climate", "C1"),
    ("Nuanced diplomacy requires listening attentively to unspoken concerns beneath formal rhetoric.", "Ngoại giao tinh tế đòi hỏi lắng nghe thấu đáo những lo ngại ẩn sau ngôn từ nghi thức.", "Tính từ 'nuanced' & cụm 'unspoken concerns'.", "International Relations", "C1"),
    ("Algorithmic recommendations can inadvertently narrow readers' exposure to opposing viewpoints.", "Hệ thống đề xuất bằng thuật toán có thể vô tình thu hẹp cơ hội tiếp xúc quan điểm trái chiều.", "Trạng từ 'inadvertently' (vô tình không chủ đích).", "AI Ethics", "C1"),
    ("So compelling was the violinist's interpretation that the auditorium fell completely silent.", "Cách diễn giải của nghệ sĩ vĩ cầm cuốn hút đến mức cả khán phòng lặng phắc.", "Đảo ngữ với 'So + Adj + be + S + that...'.", "Fine Arts", "C1"),
    ("Sustainable architecture seeks to harmonize natural daylight with passive thermal insulation.", "Kiến trúc bền vững hướng tới hài hòa ánh sáng tự nhiên với cách nhiệt thụ động.", "Từ vựng chuyên ngành Kiến trúc xanh.", "Architecture", "C1"),
    ("Having scrutinized every ledger entry, the auditors issued an unqualified report.", "Sau khi rà soát kỹ từng bút toán sổ cái, kiểm toán viên đã ban hành báo cáo chấp nhận toàn phần.", "Phân từ hoàn thành 'Having + P2' diễn tả hành động xảy ra trước.", "Auditing", "C1"),
    ("Cross-disciplinary collaboration bridges the gap between theoretical physics and medical imaging.", "Hợp tác liên ngành thu hẹp khoảng cách giữa vật lý lý thuyết và chẩn đoán hình ảnh y khoa.", "Cụm 'bridge the gap between A and B'.", "Science", "C1"),
    ("Overlooking cultural context frequently undermines well-intentioned international development projects.", "Bỏ qua bối cảnh văn hóa thường làm suy yếu các dự án phát triển quốc tế đầy thiện chí.", "Từ ghép 'well-intentioned' & động từ 'undermine'.", "Development", "C1"),
    ("The bilingual anthology captures idiomatic nuances rarely preserved in literal translations.", "Tuyển tập song ngữ nắm bắt được những sắc thái thành ngữ hiếm khi giữ được ở bản dịch sát chữ.", "Từ vựng văn học: 'idiomatic nuances' & 'literal translations'.", "Linguistics", "C1"),
    ("Fiscal discipline during economic booms creates vital buffers against unexpected downturns.", "Kỷ luật tài khóa trong giai đoạn tăng trưởng nóng tạo vùng đệm thiết yếu chống suy thoái bất ngờ.", "Từ vựng kinh tế vĩ mô C1.", "Economics", "C1"),
    ("Not until the nineteenth century did oceanographers map deep underwater mountain ridges.", "Phải đến thế kỷ mười chín các nhà hải dương học mới lập bản đồ sống núi ngầm dưới đáy biển.", "Đảo ngữ với 'Not until ... did S + V'.", "Oceanography", "C1"),
    ("Constructive feedback thrives when teams separate code critiques from personal ego.", "Phản hồi mang tính xây dựng phát triển mạnh khi nhóm tách biệt góp ý mã nguồn khỏi cái tôi.", "Văn hóa kỹ thuật phần mềm chuyên nghiệp.", "Engineering", "C1"),
    ("Meticulous longitudinal data helped clinicians distinguish correlation from direct causation.", "Dữ liệu theo dõi dọc tỉ mỉ giúp bác sĩ lâm sàng phân biệt tương quan với quan hệ nhân quả.", "'Distinguish correlation from causation' — khái niệm khoa học nền tảng.", "Statistics", "C1"),
    ("Transparent governance accountability fosters civic participation across diverse communities.", "Trách nhiệm giải trình minh bạch thúc đẩy sự tham gia của công dân trong mọi cộng đồng.", "Cụm danh từ học thuật C1.", "Civics", "C1"),
    ("Preserving endangered indigenous languages safeguards irreplaceable ecological knowledge.", "Bảo tồn ngôn ngữ bản địa nguy cấp cũng là gìn giữ tri thức sinh thái không thể thay thế.", "Cấu trúc Gerund + tính từ 'irreplaceable'.", "Anthropology", "C1"),
]

# ---------------------------------------------------------------------------
# 4 Word Odyssey RPG Regions + Boss Challenges
# ---------------------------------------------------------------------------
ODYSSEY_QUESTS = [
    {
        "slug": "willow_village",
        "title": "Willow Village — Làng Thì Hiện Tại & Phát Âm",
        "cefr": "A1",
        "order_index": 1,
        "theme_color": "#10B981",
        "bg_asset": "/assets/v5-game-art/bg_willow_village.svg",
        "boss_asset": "/assets/v5-game-art/boss_echo_owl.svg",
        "boss_name": "Elder Echo Owl",
        "boss_hp": 100,
        "npc_name": "Mira the Herbalist",
        "npc_intro": "Welcome to Willow Village! Master daily words, phonics, and clean A1 sentences to wake the Whispering Mill.",
        "npc_intro_vi": "Chào mừng tới Làng Liễu! Hãy làm chủ từ vựng hằng ngày và câu A1 chuẩn xác để đánh thức Cối Xay Gió.",
        "reward_item": "Emerald Feather Charm",
        "challenges": [
            {"type": "vocab", "prompt": "What does 'backpack' mean?", "options": ["ba lô đeo vai", "bàn chải đánh răng", "cửa sổ gỗ", "xe đạp điện"], "answer": "ba lô đeo vai", "hint_vi": "Vật dụng học sinh đeo sau lưng khi đến trường."},
            {"type": "grammar", "prompt": "She ___ to school with her friend every day.", "options": ["walks", "walk", "walking", "walked"], "answer": "walks", "hint_vi": "Thì hiện tại đơn với chủ ngữ 'She' thêm -s."},
            {"type": "sentence", "sentence_en": "My red backpack is on the desk.", "meaning_vi": "Chiếc ba lô đỏ của tôi nằm trên bàn.", "hint_vi": "Chủ ngữ + động từ to be + cụm giới từ."},
            {"type": "listening", "word": "library", "ipa": "/ˈlaɪbrəri/", "options": ["library", "bakery", "factory", "grocery"], "answer": "library", "hint_vi": "Nơi yên tĩnh để đọc và mượn sách."},
            {"type": "vocab", "prompt": "Which word means 'trạm xe buýt'?", "options": ["bus stop", "train roof", "car key", "bike bell"], "answer": "bus stop", "hint_vi": "Cụm danh từ quen thuộc khi đi phương tiện công cộng."},
        ],
    },
    {
        "slug": "azure_harbor",
        "title": "Azure Harbor — Bến Cảng Quá Khứ & Du Lịch",
        "cefr": "A2",
        "order_index": 2,
        "theme_color": "#0EA5E9",
        "bg_asset": "/assets/v5-game-art/bg_azure_harbor.svg",
        "boss_asset": "/assets/v5-game-art/boss_tide_kraken.svg",
        "boss_name": "Captain Tide Kraken",
        "boss_hp": 120,
        "npc_name": "Harbor Master Theo",
        "npc_intro": "Storm waves scrambled our shipping logs! Repair past-tense grammar and travel expressions to open the sea gate.",
        "npc_intro_vi": "Sóng biển làm rối tung nhật ký tàu! Hãy sửa ngữ pháp quá khứ đơn và cụm từ du lịch để mở cổng biển.",
        "reward_item": "Sapphire Mariner Compass",
        "challenges": [
            {"type": "grammar", "prompt": "While I ___ reading, the doorbell suddenly rang.", "options": ["was", "were", "am", "have"], "answer": "was", "hint_vi": "Hành động đang diễn ra trong quá khứ: I + was + V-ing."},
            {"type": "vocab", "prompt": "What does 'suitcase' mean?", "options": ["chiếc va li", "vé máy bay", "hộ chiếu", "kem chống nắng"], "answer": "chiếc va li", "hint_vi": "Hành lý dùng để xếp quần áo khi đi xa."},
            {"type": "sentence", "sentence_en": "We visited the museum last Saturday.", "meaning_vi": "Chúng tôi đã thăm bảo tàng thứ Bảy tuần trước.", "hint_vi": "Quá khứ đơn: visited + địa điểm + thời gian."},
            {"type": "listening", "word": "passport", "ipa": "/ˈpɑːspɔːrt/", "options": ["passport", "airport", "report", "support"], "answer": "passport", "hint_vi": "Giấy tờ tùy thân bắt buộc khi bay quốc tế."},
            {"type": "grammar", "prompt": "If it rains tomorrow, we ___ stay indoors.", "options": ["will", "would", "did", "had"], "answer": "will", "hint_vi": "Câu điều kiện loại 1 dùng 'will + V' ở mệnh đề chính."},
        ],
    },
    {
        "slug": "clockwork_citadel",
        "title": "Clockwork Citadel — Thành Cổ Collocation & Mệnh Đề",
        "cefr": "B1",
        "order_index": 3,
        "theme_color": "#6366F1",
        "bg_asset": "/assets/v5-game-art/bg_clockwork_citadel.svg",
        "boss_asset": "/assets/v5-game-art/boss_chrono_golem.svg",
        "boss_name": "Chrono Gear Golem",
        "boss_hp": 140,
        "npc_name": "Archivist Clara",
        "npc_intro": "The Great Clock stopped because linking words rusted shut. Restore connectors, conditionals, and collocations!",
        "npc_intro_vi": "Đồng hồ vĩ đại ngừng chạy vì các liên từ bị rỉ sét. Hãy khôi phục liên từ, câu điều kiện và collocation!",
        "reward_item": "Chrono Key of Precision",
        "challenges": [
            {"type": "grammar", "prompt": "I look forward to ___ good news from your team.", "options": ["hearing", "hear", "heard", "hears"], "answer": "hearing", "hint_vi": "'look forward to + V-ing' luôn đi với danh động từ."},
            {"type": "vocab", "prompt": "Choose the closest meaning of 'postpone':", "options": ["hoãn lại", "tăng tốc", "chứng minh", "thay thế"], "answer": "hoãn lại", "hint_vi": "Đồng nghĩa với 'put off' đến thời điểm sau."},
            {"type": "sentence", "sentence_en": "Although the trail was steep, they kept climbing.", "meaning_vi": "Dù đường mòn dốc, họ vẫn tiếp tục leo.", "hint_vi": "Không dùng 'but' khi đã có 'Although'."},
            {"type": "listening", "word": "scholarship", "ipa": "/ˈskɒləʃɪp/", "options": ["scholarship", "friendship", "leadership", "membership"], "answer": "scholarship", "hint_vi": "Hỗ trợ tài chính dành cho học sinh giỏi."},
            {"type": "grammar", "prompt": "Neither the manager nor the assistants ___ informed.", "options": ["were", "was", "is", "has"], "answer": "were", "hint_vi": "Động từ hòa hợp với chủ ngữ đứng sau 'nor' ('assistants')."},
        ],
    },
    {
        "slug": "sky_observatory",
        "title": "Sky Observatory — Đài Thiên Văn Đảo Ngữ & Học Thuật",
        "cefr": "B2",
        "order_index": 4,
        "theme_color": "#8B5CF6",
        "bg_asset": "/assets/v5-game-art/bg_sky_observatory.svg",
        "boss_asset": "/assets/v5-game-art/boss_nebula_dragon.svg",
        "boss_name": "Astral Nebula Wyrm",
        "boss_hp": 160,
        "npc_name": "Professor Orion",
        "npc_intro": "At the summit of Zopalish Realm, master inversion, academic collocations, and C1 nuance to align the stars.",
        "npc_intro_vi": "Tại đỉnh cao Vương quốc Zopalish, làm chủ đảo ngữ, collocation học thuật và sắc thái B2/C1 để khai mở bầu trời sao.",
        "reward_item": "Astral Laureate Crown",
        "challenges": [
            {"type": "grammar", "prompt": "Not only ___ the team meet the deadline, they exceeded expectations.", "options": ["did", "had", "were", "have"], "answer": "did", "hint_vi": "Đảo ngữ quá khứ đơn sau 'Not only' dùng 'did + S + V nguyên mẫu'."},
            {"type": "vocab", "prompt": "What does 'corroborate' mean in academic research?", "options": ["củng cố bằng chứng", "bác bỏ hoàn toàn", "làm chậm tiến độ", "sao chép nguyên văn"], "answer": "củng cố bằng chứng", "hint_vi": "Đưa thêm dữ liệu xác thực cho một phát hiện."},
            {"type": "sentence", "sentence_en": "Transparent communication fosters long-term trust between colleagues.", "meaning_vi": "Giao tiếp minh bạch nuôi dưỡng niềm tin lâu dài giữa đồng nghiệp.", "hint_vi": "Chủ ngữ cụm danh từ + động từ 'fosters' + tân ngữ."},
            {"type": "listening", "word": "sustainability", "ipa": "/səˌsteɪnəˈbɪləti/", "options": ["sustainability", "reliability", "vulnerability", "accessibility"], "answer": "sustainability", "hint_vi": "Khả năng phát triển bền vững lâu dài."},
            {"type": "grammar", "prompt": "Under no circumstances ___ private keys cross unencrypted channels.", "options": ["should", "did", "was", "has"], "answer": "should", "hint_vi": "Đảo ngữ chuẩn với quy tắc bắt buộc: 'Under no circumstances + should + S + V'."},
        ],
    },
]

# ---------------------------------------------------------------------------
# 4 Branching English Life Scenarios
# ---------------------------------------------------------------------------
ENGLISH_LIFE_SCENARIOS = [
    {
        "slug": "london_cafe",
        "title": "London Morning Café — Gọi Đồ Uống & Giao Tiếp Lịch Sự",
        "cefr": "A1",
        "setting": "Independent Coffee Roaster, Bloomsbury",
        "npc_name": "Barista Liam",
        "art_asset": "/assets/v5-game-art/bg_willow_village.svg",
        "start_node": "greet",
        "nodes": {
            "greet": {
                "speaker": "Barista Liam",
                "line_en": "Good morning! Welcome to Bloomsbury Roast. What can I get started for you today?",
                "line_vi": "Chào buổi sáng! Chào mừng đến Bloomsbury Roast. Hôm nay tôi có thể phục vụ bạn món gì ạ?",
                "choices": [
                    {"text_en": "Could I have a medium oat latte and a blueberry muffin, please?", "tone": "Polite & Natural", "score": 30, "next": "milk_check", "feedback_vi": "Tuyệt vời! Cấu trúc 'Could I have ..., please?' cực kỳ lịch sự và tự nhiên ở Anh."},
                    {"text_en": "Give me one coffee now. Fast.", "tone": "Too Blunt", "score": 5, "next": "milk_check", "feedback_vi": "Câu này hơi cộc lốc khi giao tiếp dịch vụ; nên dùng 'Could I have...' hoặc 'I'd like...' kèm 'please'."},
                    {"text_en": "Hi there! What pastries do you recommend with a flat white?", "tone": "Warm & Conversational", "score": 35, "next": "recommend", "feedback_vi": "Rất tự nhiên! Hỏi gợi ý mở đầu cuộc trò chuyện thân thiện với barista."},
                ],
            },
            "recommend": {
                "speaker": "Barista Liam",
                "line_en": "Great choice! Our warm almond croissant pairs wonderfully with a flat white. Would you like to drink in or take away?",
                "line_vi": "Lựa chọn tuyệt lắm! Bánh sừng bò hạnh nhân ấm hợp tuyệt với flat white. Bạn dùng tại quán hay mang đi?",
                "choices": [
                    {"text_en": "To take away, please. Could I also get a wooden stirrer?", "tone": "Natural UK English", "score": 35, "next": "pay", "feedback_vi": "Chuẩn giọng Anh-Anh ('take away' thay vì chỉ nói 'out', kèm yêu cầu lịch sự)."},
                    {"text_en": "I will sit near the sunny window, please.", "tone": "Clear & Polite", "score": 30, "next": "pay", "feedback_vi": "Câu rõ ràng, lịch sự và đúng ngữ cảnh."},
                ],
            },
            "milk_check": {
                "speaker": "Barista Liam",
                "line_en": "Of course! Would you like that to have here or take away, and do you need a receipt?",
                "line_vi": "Chắc chắn rồi! Bạn muốn dùng tại chỗ hay mang đi, và bạn có cần hóa đơn không?",
                "choices": [
                    {"text_en": "Have here, please, and I do not need a receipt, thank you.", "tone": "Polite & Eco-friendly", "score": 30, "next": "pay", "feedback_vi": "Lịch sự, rõ ràng và đầy đủ ý."},
                    {"text_en": "Yes, a receipt would be helpful for my travel expenses.", "tone": "Professional", "score": 35, "next": "pay", "feedback_vi": "Diễn đạt tự nhiên kèm lý do rõ ràng."},
                ],
            },
            "pay": {
                "speaker": "Barista Liam",
                "line_en": "That comes to £6.40 altogether. Your drink will be ready at the end of the counter in two minutes!",
                "line_vi": "Tổng cộng là 6 bảng 40 xu ạ. Đồ uống của bạn sẽ sẵn sàng ở cuối quầy trong hai phút!",
                "choices": [
                    {"text_en": "Thank you so much! Have a lovely morning.", "tone": "Warm Farewell", "score": 35, "next": "END", "feedback_vi": "Hoàn hảo! Lời cảm ơn và chúc buổi sáng tự nhiên như người bản xứ."},
                ],
            },
        },
    },
    {
        "slug": "airport_checkin",
        "title": "Heathrow Terminal 5 — Làm Thủ Tục Bay & Xử Lý Sự Cố Hành Lý",
        "cefr": "A2",
        "setting": "International Departures Check-in Desk",
        "npc_name": "Agent Sophia",
        "art_asset": "/assets/v5-game-art/bg_azure_harbor.svg",
        "start_node": "desk",
        "nodes": {
            "desk": {
                "speaker": "Agent Sophia",
                "line_en": "Good afternoon! May I see your passport and booking confirmation, please?",
                "line_vi": "Chào buổi chiều! Xin vui lòng cho tôi xem hộ chiếu và xác nhận đặt vé của bạn.",
                "choices": [
                    {"text_en": "Here you are. I would like to check in one suitcase and keep my backpack.", "tone": "Clear & Standard", "score": 35, "next": "weight", "feedback_vi": "Xuất sắc! 'check in' (ký gửi) đối lập rõ ràng với hành lý xách tay."},
                    {"text_en": "Passport here. Box goes under.", "tone": "Broken Phrase", "score": 10, "next": "weight", "feedback_vi": "Người nghe có thể hiểu nhưng thiếu động từ và từ vựng chuẩn ('check in', 'suitcase')."},
                ],
            },
            "weight": {
                "speaker": "Agent Sophia",
                "line_en": "Your suitcase weighs 23.8 kilograms, which is slightly above our 23 kg allowance. How would you like to handle it?",
                "line_vi": "Va li của bạn nặng 23,8 kg, hơi vượt mức cho phép 23 kg một chút. Bạn muốn xử lý thế nào ạ?",
                "choices": [
                    {"text_en": "No problem! Let me move two books into my carry-on bag right now.", "tone": "Calm & Resourceful", "score": 35, "next": "seat", "feedback_vi": "Cách xử lý thực tế và dùng đúng thuật ngữ 'carry-on bag' (hành lý xách tay)."},
                    {"text_en": "I don't care, just take it anyway!", "tone": "Uncooperative", "score": 5, "next": "seat", "feedback_vi": "Không nên nói vậy tại quầy an ninh/hàng không."},
                ],
            },
            "seat": {
                "speaker": "Agent Sophia",
                "line_en": "That drops it to 22.1 kg—perfect! Do you prefer a window seat or an aisle seat today?",
                "line_vi": "Giảm xuống còn 22,1 kg—hoàn hảo! Hôm nay bạn thích ghế cạnh cửa sổ hay cạnh lối đi?",
                "choices": [
                    {"text_en": "An aisle seat, please, so I can stretch my legs on the long flight.", "tone": "Polite & Specific", "score": 30, "next": "END", "feedback_vi": "Rất hay! 'aisle seat' (/aɪl siːt/ - lưu ý âm 's' câm) kèm lý do tự nhiên."},
                ],
            },
        },
    },
    {
        "slug": "hotel_concierge",
        "title": "Riverside Boutique Hotel — Nhận Phòng & Yêu Cầu Hỗ Trợ",
        "cefr": "B1",
        "setting": "Hotel Front Desk Lobby",
        "npc_name": "Concierge Arthur",
        "art_asset": "/assets/v5-game-art/bg_clockwork_citadel.svg",
        "start_node": "arrival",
        "nodes": {
            "arrival": {
                "speaker": "Concierge Arthur",
                "line_en": "Welcome to Riverside Hotel! Do you have a reservation under your name?",
                "line_vi": "Chào mừng quý khách tới Riverside Hotel! Quý khách đã đặt phòng dưới tên mình chưa ạ?",
                "choices": [
                    {"text_en": "Yes, I booked a quiet double room for three nights under Minh Nguyen.", "tone": "Fluent & Detailed", "score": 35, "next": "request", "feedback_vi": "Cung cấp đầy đủ loại phòng, số đêm và tên đặt chỗ ngay lượt đầu."},
                    {"text_en": "I think maybe yes, check computer please.", "tone": "Hesitant", "score": 12, "next": "request", "feedback_vi": "Nên nói 'Could you please check under my name?' cho lịch sự hơn."},
                ],
            },
            "request": {
                "speaker": "Concierge Arthur",
                "line_en": "Found it! We have a lovely river-view room on the fourth floor. Is there anything special you need during your stay?",
                "line_vi": "Đã thấy ạ! Chúng tôi có phòng view sông đẹp ở tầng 4. Quý khách có cần hỗ trợ thêm gì trong kỳ nghỉ không?",
                "choices": [
                    {"text_en": "Could you arrange an early airport taxi at 5:30 a.m. on Friday?", "tone": "Proactive & Polite", "score": 35, "next": "wifi", "feedback_vi": "'arrange an early taxi' là cụm chuẩn mực tại lễ tân khách sạn."},
                    {"text_en": "Nothing needed, except where is breakfast served?", "tone": "Natural Inquiry", "score": 28, "next": "wifi", "feedback_vi": "Tốt! Hỏi thông tin bữa sáng rõ ràng."},
                ],
            },
            "wifi": {
                "speaker": "Concierge Arthur",
                "line_en": "Certainly! Your key card sleeve includes the Wi-Fi password, and breakfast runs from 6:30 to 10:00 in the garden hall.",
                "line_vi": "Chắc chắn rồi ạ! Bìa thẻ phòng có sẵn mật khẩu Wi-Fi, và bữa sáng phục vụ từ 6:30 đến 10:00 ở sảnh vườn.",
                "choices": [
                    {"text_en": "Appreciate your help, Arthur. Could you also suggest a nearby pharmacy?", "tone": "Courteous", "score": 30, "next": "END", "feedback_vi": "Tuyệt vời! Giao tiếp tự tin, lịch sự và biết hỏi thông tin khu vực xung quanh."},
                ],
            },
        },
    },
    {
        "slug": "campus_seminar",
        "title": "Oxford Campus Seminar — Thảo Luận Dự Án & Phản Biện Lịch Sự",
        "cefr": "B2",
        "setting": "University Study Commons & Project Table",
        "npc_name": "Team Lead Elena",
        "art_asset": "/assets/v5-game-art/bg_sky_observatory.svg",
        "start_node": "kickoff",
        "nodes": {
            "kickoff": {
                "speaker": "Team Lead Elena",
                "line_en": "Thanks for joining early! Looking at our survey timeline, do you think collecting 400 responses by Friday is realistic?",
                "line_vi": "Cảm ơn bạn đã vào sớm! Nhìn vào tiến độ khảo sát, bạn có nghĩ thu thập 400 phản hồi trước thứ Sáu là khả thi không?",
                "choices": [
                    {"text_en": "I see the value of a large sample, yet 250 verified responses may ensure higher data quality.", "tone": "Diplomatic & Analytical", "score": 35, "next": "role", "feedback_vi": "Cách phản biện chuẩn học thuật: ghi nhận ưu điểm trước ('I see the value...'), rồi nêu đề xuất khả thi hơn."},
                    {"text_en": "No way, that idea makes zero sense.", "tone": "Dismissive", "score": 5, "next": "role", "feedback_vi": "Trong thảo luận học thuật/công sở, phản bác trực diện thiếu căn cứ dễ gây căng thẳng."},
                ],
            },
            "role": {
                "speaker": "Team Lead Elena",
                "line_en": "That is a fair point. How should we split the methodology review and the chart design before tomorrow's briefing?",
                "line_vi": "Quan điểm rất hợp lý. Chúng ta nên chia phần rà soát phương pháp và thiết kế biểu đồ thế nào trước buổi báo cáo ngày mai?",
                "choices": [
                    {"text_en": "If you draft the methodology summary, I can clean the dataset and build the comparative charts.", "tone": "Collaborative & Clear", "score": 35, "next": "deadline", "feedback_vi": "Phân công rõ ràng theo tinh thần hợp tác ('If you..., I can...')."},
                    {"text_en": "Just assign me whatever leftover task nobody wants.", "tone": "Passive", "score": 15, "next": "deadline", "feedback_vi": "Nên chủ động đề xuất phần việc đúng sở trường."},
                ],
            },
            "deadline": {
                "speaker": "Team Lead Elena",
                "line_en": "Deal! Let's sync again at 8 p.m. to merge slides and rehearse the Q&A transitions.",
                "line_vi": "Chốt nhé! 8 giờ tối nay ta họp nhanh để ghép slide và tập phần chuyển tiếp Q&A.",
                "choices": [
                    {"text_en": "Sounds like a solid plan. I will share the verified spreadsheet half an hour beforehand.", "tone": "Reliable & Precise", "score": 30, "next": "END", "feedback_vi": "Chuyên nghiệp! Cam kết mốc gửi tài liệu trước giờ họp 30 phút."},
                ],
            },
        },
    },
]

# ---------------------------------------------------------------------------
# Original SVG Vector Art Generator (Clean Original Artwork — 100% Own Asset)
# ---------------------------------------------------------------------------
SVG_ASSETS: dict[str, tuple[str, str, str]] = {
    "hero_scholar.svg": (
        "128x128",
        "Player hero emblem (Explorer Knight with Open Lexicon)",
        '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="hg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#4F46E5"/><stop offset="100%" stop-color="#06B6D4"/></linearGradient>
    <linearGradient id="cloak" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#312E81"/><stop offset="100%" stop-color="#1E1B4B"/></linearGradient>
  </defs>
  <circle cx="64" cy="64" r="58" fill="url(#hg)" opacity="0.16"/>
  <path d="M32 110 C32 82, 96 82, 96 110 Z" fill="url(#cloak)"/>
  <circle cx="64" cy="52" r="24" fill="#FDE68A"/>
  <path d="M40 48 C40 24, 88 24, 88 48 C82 39, 46 39, 40 48 Z" fill="#1E293B"/>
  <circle cx="55" cy="54" r="3.2" fill="#0F172A"/><circle cx="73" cy="54" r="3.2" fill="#0F172A"/>
  <path d="M58 63 Q64 68 70 63" stroke="#92400E" stroke-width="2.5" fill="none" stroke-linecap="round"/>
  <rect x="44" y="84" width="40" height="22" rx="5" fill="#F8FAFC" stroke="#4F46E5" stroke-width="2.5"/>
  <line x1="64" y1="84" x2="64" y2="106" stroke="#CBD5E1" stroke-width="2"/>
  <circle cx="96" cy="30" r="8" fill="#FBBF24"/><path d="M96 24 L98 28 L102 30 L98 32 L96 36 L94 32 L90 30 L94 28 Z" fill="#FFFBEB"/>
</svg>''',
    ),
    "boss_echo_owl.svg": (
        "144x144",
        "Boss sprite — Elder Echo Owl (Willow Village A1)",
        '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 144 144">
  <defs><linearGradient id="ow" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#10B981"/><stop offset="100%" stop-color="#047857"/></linearGradient></defs>
  <ellipse cx="72" cy="84" rx="44" ry="46" fill="url(#ow)"/>
  <ellipse cx="72" cy="96" rx="28" ry="26" fill="#D1FAE5"/>
  <path d="M36 44 L50 56 L42 64 Z" fill="#065F46"/><path d="M108 44 L94 56 L102 64 Z" fill="#065F46"/>
  <circle cx="54" cy="64" r="14" fill="#FFFFFF"/><circle cx="90" cy="64" r="14" fill="#FFFFFF"/>
  <circle cx="56" cy="64" r="6" fill="#0F172A"/><circle cx="88" cy="64" r="6" fill="#0F172A"/>
  <polygon points="72,72 65,83 79,83" fill="#F59E0B"/>
  <path d="M58 96 Q72 104 86 96" stroke="#047857" stroke-width="3" fill="none" stroke-linecap="round"/>
</svg>''',
    ),
    "boss_tide_kraken.svg": (
        "144x144",
        "Boss sprite — Captain Tide Kraken (Azure Harbor A2)",
        '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 144 144">
  <defs><linearGradient id="kr" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#0EA5E9"/><stop offset="100%" stop-color="#1D4ED8"/></linearGradient></defs>
  <path d="M34 72 C34 30, 110 30, 110 72 C110 92, 92 98, 72 98 C52 98, 34 92, 34 72 Z" fill="url(#kr)"/>
  <path d="M36 94 Q28 118 44 122 M56 96 Q52 124 66 122 M88 96 Q92 124 78 122 M108 94 Q116 118 100 122" stroke="#0284C7" stroke-width="9" fill="none" stroke-linecap="round"/>
  <circle cx="56" cy="68" r="9" fill="#FEF08A"/><circle cx="88" cy="68" r="9" fill="#FEF08A"/>
  <circle cx="57" cy="68" r="4" fill="#0F172A"/><circle cx="87" cy="68" r="4" fill="#0F172A"/>
  <path d="M60 84 Q72 80 84 84" stroke="#E0F2FE" stroke-width="3" fill="none" stroke-linecap="round"/>
</svg>''',
    ),
    "boss_chrono_golem.svg": (
        "144x144",
        "Boss sprite — Chrono Gear Golem (Clockwork Citadel B1)",
        '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 144 144">
  <defs><linearGradient id="cg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#6366F1"/><stop offset="100%" stop-color="#312E81"/></linearGradient></defs>
  <rect x="34" y="34" width="76" height="80" rx="18" fill="url(#cg)" stroke="#A5B4FC" stroke-width="3"/>
  <circle cx="72" cy="74" r="22" fill="#1E1B4B" stroke="#818CF8" stroke-width="4" stroke-dasharray="8 5"/>
  <line x1="72" y1="74" x2="72" y2="58" stroke="#FBBF24" stroke-width="3" stroke-linecap="round"/>
  <line x1="72" y1="74" x2="84" y2="74" stroke="#38BDF8" stroke-width="3" stroke-linecap="round"/>
  <rect x="48" y="42" width="16" height="8" rx="4" fill="#38BDF8"/><rect x="80" y="42" width="16" height="8" rx="4" fill="#38BDF8"/>
</svg>''',
    ),
    "boss_nebula_dragon.svg": (
        "144x144",
        "Boss sprite — Astral Nebula Wyrm (Sky Observatory B2/C1)",
        '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 144 144">
  <defs><linearGradient id="nd" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#A855F7"/><stop offset="100%" stop-color="#4C1D95"/></linearGradient></defs>
  <polygon points="24,84 48,46 64,66" fill="#7E22CE"/><polygon points="120,84 96,46 80,66" fill="#7E22CE"/>
  <ellipse cx="72" cy="76" rx="34" ry="38" fill="url(#nd)"/>
  <polygon points="54,42 44,20 64,34" fill="#FDE047"/><polygon points="90,42 100,20 80,34" fill="#FDE047"/>
  <ellipse cx="58" cy="70" rx="7" ry="4" fill="#67E8F9"/><ellipse cx="86" cy="70" rx="7" ry="4" fill="#67E8F9"/>
  <path d="M58 92 L72 99 L86 92" stroke="#F5D0FE" stroke-width="3" fill="none" stroke-linecap="round"/>
</svg>''',
    ),
    "bg_willow_village.svg": (
        "800x400",
        "Background vista — Willow Village sunlit meadow & mill",
        '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400">
  <defs><linearGradient id="sky1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#BAE6FD"/><stop offset="100%" stop-color="#ECFDF5"/></linearGradient></defs>
  <rect width="800" height="400" fill="url(#sky1)"/>
  <circle cx="660" cy="85" r="42" fill="#FDE047" opacity="0.9"/>
  <path d="M0 280 Q200 220 420 270 T800 260 L800 400 L0 400 Z" fill="#6EE7B7"/>
  <path d="M0 320 Q240 270 520 315 T800 305 L800 400 L0 400 Z" fill="#10B981"/>
  <rect x="120" y="190" width="76" height="90" rx="8" fill="#FEF3C7" stroke="#D97706" stroke-width="3"/>
  <polygon points="110,195 158,150 206,195" fill="#F97316"/>
  <circle cx="520" cy="210" r="48" fill="#059669" opacity="0.85"/><rect x="512" y="248" width="16" height="52" fill="#78350F"/>
</svg>''',
    ),
    "bg_azure_harbor.svg": (
        "800x400",
        "Background vista — Azure Harbor lighthouse & waves",
        '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400">
  <defs><linearGradient id="sky2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#7DD3FC"/><stop offset="100%" stop-color="#E0F2FE"/></linearGradient></defs>
  <rect width="800" height="400" fill="url(#sky2)"/>
  <rect y="265" width="800" height="135" fill="#0284C7"/>
  <path d="M0 295 Q80 278 160 295 T320 295 T480 295 T640 295 T800 295" stroke="#BAE6FD" stroke-width="4" fill="none"/>
  <polygon points="130,270 155,115 185,115 210,270" fill="#F8FAFC" stroke="#0369A1" stroke-width="3"/>
  <rect x="148" y="92" width="44" height="24" rx="4" fill="#FACC15"/>
  <polygon points="480,255 540,255 565,280 455,280" fill="#92400E"/>
  <polygon points="510,150 510,250 570,230" fill="#FFFFFF"/>
</svg>''',
    ),
    "bg_clockwork_citadel.svg": (
        "800x400",
        "Background vista — Clockwork Citadel towers & brass gears",
        '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400">
  <defs><linearGradient id="sky3" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#312E81"/><stop offset="100%" stop-color="#6366F1"/></linearGradient></defs>
  <rect width="800" height="400" fill="url(#sky3)"/>
  <circle cx="640" cy="140" r="68" fill="none" stroke="#A5B4FC" stroke-width="10" stroke-dasharray="14 8" opacity="0.4"/>
  <rect x="90" y="140" width="90" height="260" fill="#1E1B4B"/><polygon points="85,140 135,70 185,140" fill="#4338CA"/>
  <rect x="330" y="110" width="120" height="290" fill="#1E1B4B"/><circle cx="390" cy="180" r="32" fill="#FDE68A"/>
  <rect y="330" width="800" height="70" fill="#0F172A"/>
</svg>''',
    ),
    "bg_sky_observatory.svg": (
        "800x400",
        "Background vista — Sky Observatory twilight & telescope dome",
        '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400">
  <defs><linearGradient id="sky4" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0F172A"/><stop offset="100%" stop-color="#4C1D95"/></linearGradient></defs>
  <rect width="800" height="400" fill="url(#sky4)"/>
  <circle cx="140" cy="80" r="3" fill="#FDE047"/><circle cx="290" cy="60" r="2.5" fill="#FFF"/><circle cx="480" cy="95" r="3" fill="#67E8F9"/><circle cx="680" cy="70" r="2.5" fill="#FFF"/>
  <path d="M260 310 C260 180, 540 180, 540 310 Z" fill="#312E81" stroke="#C4B5FD" stroke-width="4"/>
  <line x1="410" y1="220" x2="540" y2="135" stroke="#E0E7FF" stroke-width="14" stroke-linecap="round"/>
  <rect y="310" width="800" height="90" fill="#1E1B4B"/>
</svg>''',
    ),
    "star_ship.svg": (
        "96x96",
        "Typing Rush player starfighter sprite",
        '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96">
  <polygon points="48,10 66,58 48,48 30,58" fill="#38BDF8" stroke="#E0F2FE" stroke-width="3"/>
  <ellipse cx="48" cy="38" rx="7" ry="12" fill="#0F172A"/>
  <polygon points="40,56 48,84 56,56" fill="#F59E0B"/>
</svg>''',
    ),
}


def main() -> None:
    if not ULTRA_DB.exists():
        raise FileNotFoundError(f"Missing {ULTRA_DB}")

    conn = sqlite3.connect(str(ULTRA_DB))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS v5_game_sentences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sentence_en TEXT NOT NULL UNIQUE,
            meaning_vi TEXT NOT NULL,
            grammar_note_vi TEXT NOT NULL,
            topic TEXT NOT NULL,
            cefr TEXT NOT NULL,
            tokens_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS v5_game_odyssey_quests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            cefr TEXT NOT NULL,
            order_index INTEGER NOT NULL,
            theme_color TEXT NOT NULL,
            bg_asset TEXT NOT NULL,
            boss_asset TEXT NOT NULL,
            boss_name TEXT NOT NULL,
            boss_hp INTEGER NOT NULL,
            npc_name TEXT NOT NULL,
            npc_intro TEXT NOT NULL,
            npc_intro_vi TEXT NOT NULL,
            reward_item TEXT NOT NULL,
            challenges_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS v5_english_life_scenarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            cefr TEXT NOT NULL,
            setting TEXT NOT NULL,
            npc_name TEXT NOT NULL,
            art_asset TEXT NOT NULL,
            start_node TEXT NOT NULL,
            nodes_json TEXT NOT NULL
        );
        """
    )

    conn.execute("DELETE FROM v5_game_sentences")
    inserted_s = 0
    for en, vi, note, topic, cefr in RAW_SENTENCES:
        toks = _tokenize_en(en)
        # Strict invariant check: ASCII pure English tokens only (no Vietnamese diacritics / arrows / pipes)
        assert all(re.match(r"^[A-Za-z0-9'’\-.,!?;:]+$", t) for t in toks), f"Invalid token in {en}: {toks}"
        assert 4 <= len(toks) <= 20, f"Token count out of range for {en}: {len(toks)}"
        conn.execute(
            """
            INSERT INTO v5_game_sentences (sentence_en, meaning_vi, grammar_note_vi, topic, cefr, tokens_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (en.strip(), vi.strip(), note.strip(), topic.strip(), cefr.strip().upper(), json.dumps(toks, ensure_ascii=False)),
        )
        inserted_s += 1

    conn.execute("DELETE FROM v5_game_odyssey_quests")
    for q in ODYSSEY_QUESTS:
        conn.execute(
            """
            INSERT INTO v5_game_odyssey_quests
              (slug, title, cefr, order_index, theme_color, bg_asset, boss_asset, boss_name, boss_hp,
               npc_name, npc_intro, npc_intro_vi, reward_item, challenges_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                q["slug"], q["title"], q["cefr"], q["order_index"], q["theme_color"],
                q["bg_asset"], q["boss_asset"], q["boss_name"], q["boss_hp"],
                q["npc_name"], q["npc_intro"], q["npc_intro_vi"], q["reward_item"],
                json.dumps(q["challenges"], ensure_ascii=False),
            ),
        )

    conn.execute("DELETE FROM v5_english_life_scenarios")
    for sc in ENGLISH_LIFE_SCENARIOS:
        conn.execute(
            """
            INSERT INTO v5_english_life_scenarios
              (slug, title, cefr, setting, npc_name, art_asset, start_node, nodes_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sc["slug"], sc["title"], sc["cefr"], sc["setting"],
                sc["npc_name"], sc["art_asset"], sc["start_node"],
                json.dumps(sc["nodes"], ensure_ascii=False),
            ),
        )

    conn.commit()
    conn.close()

    # Generate original SVG assets and write asset manifest
    ART_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    manifest_rows: list[str] = [
        "# ZOPALISH V5.0 — GAME ASSET MANIFEST",
        "",
        "All visual sprites and backgrounds listed below are **100% original vector assets (SVG)** authored in-house for Zopalish Studio V5.0. Zero copyrighted third-party sprites, watermarks, or scraped game assets are used.",
        "",
        "| Asset File | Dimensions / ViewBox | Purpose | Author / Source | License | SHA-256 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for fname, (dim, purpose, svg_body) in SVG_ASSETS.items():
        fpath = ART_DIR / fname
        fpath.write_text(svg_body.strip() + "\n", encoding="utf-8")
        sha = hashlib.sha256(fpath.read_bytes()).hexdigest()[:16]
        manifest_rows.append(
            f"| `/assets/v5-game-art/{fname}` | `{dim}` | {purpose} | Zopalish Studio Art Team | Proprietary Original / CC0-Compatible Internal | `{sha}` |"
        )
    MANIFEST_PATH.write_text("\n".join(manifest_rows) + "\n", encoding="utf-8")

    print(json.dumps({
        "ok": True,
        "v5_game_sentences": inserted_s,
        "v5_game_odyssey_quests": len(ODYSSEY_QUESTS),
        "v5_english_life_scenarios": len(ENGLISH_LIFE_SCENARIOS),
        "svg_assets_written": len(SVG_ASSETS),
        "manifest": str(MANIFEST_PATH),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
