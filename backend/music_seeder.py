"""
Seed >= 65 iconic US-UK songs with timestamped bilingual karaoke & gap-fill lyrics
into `data/omni_english.db` -> table `music_tracks`.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "omni_english.db"


def _lines(*tuples: tuple[float, str, str, str]) -> str:
    items = []
    for start, en, vi, key_phrase in tuples:
        items.append({"start": start, "en": en, "vi": vi, "key_phrase": key_phrase})
    return json.dumps(items, ensure_ascii=False)


# 68 real iconic US-UK YouTube tracks spanning Pop, Ballad, R&B, Indie, Rock, Acoustic
SONGS: list[tuple[str, str, str, str, str, str, int, list[tuple[float, str, str, str]]]] = [
    (
        "ed-sheeran-perfect", "Perfect", "Ed Sheeran", "Ballad", "B1", "2Vv-BfVoq4g", 263,
        [
            (3.0, "I found a love for me, darling just dive right in.", "Anh đã tìm thấy tình yêu cho riêng mình, em yêu hãy cứ đắm chìm vào nhé.", "dive right in"),
            (17.5, "Follow my lead, I found a girl beautiful and sweet.", "Hãy theo bước anh, anh đã gặp một cô gái xinh đẹp và dịu dàng.", "follow my lead"),
            (32.0, "I never knew you were the someone waiting for me.", "Anh chưa từng biết em chính là người luôn chờ đợi anh.", "waiting for me"),
            (46.0, "We were just kids when we fell in love, not knowing what it was.", "Ta chỉ là những đứa trẻ khi phải lòng nhau, chẳng hề hay biết tình yêu là gì.", "fell in love"),
            (63.5, "Baby, I'm dancing in the dark with you between my arms.", "Em yêu ơi, anh đang khiêu vũ trong màn đêm với em trong vòng tay.", "between my arms"),
            (78.0, "Barefoot on the grass, listening to our favourite song.", "Chân trần trên thảm cỏ, lắng nghe bản nhạc đôi ta yêu thích.", "barefoot on the grass"),
            (92.0, "I have faith in what I see; now I know I have met an angel in person.", "Anh tin vào điều mình thấy; giờ anh biết mình đã gặp một thiên thần bằng xương bằng thịt.", "in person"),
        ],
    ),
    (
        "ed-sheeran-shape-of-you", "Shape of You", "Ed Sheeran", "Pop", "B1", "JGwWNGJdvx8", 263,
        [
            (9.0, "The club isn't the best place to find a lover, so the bar is where I go.", "Hộp đêm không phải nơi lý tưởng để tìm người thương, nên quán quen là chốn anh đến.", "find a lover"),
            (21.0, "Me and my friends at the table doing shots, drinking fast and then we talk slow.", "Anh và đám bạn bên bàn rượu, uống nhanh rồi trò chuyện thật chậm rãi.", "talk slow"),
            (35.0, "Come over and start up a conversation with just me.", "Hãy lại đây và bắt đầu cuộc trò chuyện chỉ riêng với anh thôi.", "start up a conversation"),
            (52.0, "I'm in love with the shape of you, we push and pull like a magnet do.", "Anh say mê dáng hình của em, ta hút rồi đẩy như hai cực nam châm.", "push and pull"),
            (68.0, "Every day discovering something brand new, I'm in love with your body.", "Mỗi ngày lại khám phá một điều hoàn toàn mới mẻ.", "brand new"),
        ],
    ),
    (
        "ed-sheeran-photograph", "Photograph", "Ed Sheeran", "Ballad", "B1", "nSDgHBxUbVQ", 259,
        [
            (15.0, "Loving can hurt sometimes, but it's the only thing that I know.", "Yêu thương đôi khi có thể làm ta đau, nhưng đó là điều duy nhất anh biết.", "the only thing"),
            (30.0, "When it gets hard, you know it can get hard sometimes.", "Khi mọi thứ trở nên khó khăn, em biết đôi lúc cuộc sống rất khắc nghiệt.", "gets hard"),
            (46.0, "We keep this love in a photograph, we made these memories for ourselves.", "Ta giữ tình yêu này trong một tấm ảnh, lưu giữ ký ức cho riêng đôi mình.", "made these memories"),
            (64.0, "Wait for me to come home, you can fit me inside the necklace you got.", "Hãy đợi anh trở về nhà, giữ anh trong chiếc dây chuyền em mang.", "come home"),
        ],
    ),
    (
        "adele-hello", "Hello", "Adele", "Ballad", "B2", "YQHsXMglC9A", 295,
        [
            (6.0, "Hello, it's me. I was wondering if after all these years you'd like to meet.", "Xin chào, là em đây. Em tự hỏi sau ngần ấy năm liệu anh có muốn gặp lại.", "wondering if"),
            (24.0, "To go over everything, they say that time's supposed to heal ya.", "Để ôn lại mọi chuyện, người ta nói thời gian sẽ chữa lành vết thương.", "go over everything"),
            (41.0, "Hello from the other side, I must've called a thousand times.", "Xin chào từ phía bên kia, hẳn em đã gọi đến cả nghìn lần.", "from the other side"),
            (60.0, "To tell you I'm sorry for everything that I've done.", "Để nói lời xin lỗi về tất cả những gì em đã gây ra.", "for everything"),
            (76.0, "But when I call you never seem to be home.", "Nhưng mỗi khi em gọi, anh dường như chẳng bao giờ có ở nhà.", "never seem to"),
        ],
    ),
    (
        "adele-someone-like-you", "Someone Like You", "Adele", "Ballad", "B1", "hLQl3WQQoQ0", 285,
        [
            (12.0, "I heard that you're settled down, that you found a girl and you're married now.", "Em nghe nói anh đã ổn định cuộc sống, tìm được người thương và đã kết hôn.", "settled down"),
            (30.0, "I hate to turn up out of the blue uninvited, but I couldn't stay away.", "Em ghét phải xuất hiện bất ngờ không báo trước, nhưng em không thể kìm lòng.", "out of the blue"),
            (52.0, "Never mind, I'll find someone like you. I wish nothing but the best for you too.", "Đừng bận tâm, em sẽ tìm được người như anh. Em chỉ mong những điều tốt đẹp nhất đến với anh.", "out of the blue"),
            (74.0, "Sometimes it lasts in love, but sometimes it hurts instead.", "Đôi khi tình yêu bền lâu, nhưng đôi khi lại để lại niềm đau.", "lasts in love"),
        ],
    ),
    (
        "adele-easy-on-me", "Easy On Me", "Adele", "Ballad", "B2", "U3ASj1L6_sY", 225,
        [
            (14.0, "There ain't no gold in this river that I've been washing my hands in forever.", "Chẳng có vàng bạc nào trong dòng sông mà em đã gột rửa bấy lâu nay.", "washing my hands"),
            (32.0, "I know there is hope in these waters, but I can't bring myself to swim.", "Em biết vẫn còn hy vọng nơi làn nước ấy, nhưng em không đủ sức bơi tiếp.", "bring myself to"),
            (50.0, "Go easy on me, baby. I was still a child and didn't get the chance.", "Hãy dịu dàng với em thôi nhé, em từng còn quá non nớt và chưa có cơ hội.", "go easy on"),
        ],
    ),
    (
        "coldplay-yellow", "Yellow", "Coldplay", "Rock", "B1", "yKNxeF4KMsY", 272,
        [
            (32.0, "Look at the stars, look how they shine for you, and everything you do.", "Hãy nhìn những vì sao kia, cách chúng tỏa sáng rực rỡ vì em.", "shine for you"),
            (50.0, "I came along, I wrote a song for you, and all the things you do.", "Anh bước tới, viết tặng em một khúc ca về tất cả những điều em làm.", "came along"),
            (72.0, "Your skin, oh yeah, your skin and bones turn into something beautiful.", "Làn da và vóc dáng em hóa thành điều gì đó thật tuyệt mỹ.", "turn into"),
            (92.0, "You know I love you so, I swam across and jumped across for you.", "Em biết anh yêu em nhường nào, anh sẵn sàng vượt qua muôn trùng vì em.", "jumped across"),
        ],
    ),
    (
        "coldplay-fix-you", "Fix You", "Coldplay", "Rock", "B1", "k4V3Mo61fJM", 294,
        [
            (15.0, "When you try your best, but you don't succeed.", "Khi bạn đã cố gắng hết sức mình nhưng vẫn chưa thành công.", "try your best"),
            (30.0, "When you get what you want, but not what you need.", "Khi bạn có được thứ mình muốn, nhưng không phải điều bạn thực sự cần.", "what you need"),
            (48.0, "Lights will guide you home and ignite your bones, and I will try to fix you.", "Ánh sáng sẽ dẫn lối bạn về nhà, thắp lửa trong tim, và tôi sẽ xoa dịu bạn.", "guide you home"),
            (75.0, "Tears stream down your face when you lose something you cannot replace.", "Nước mắt tuôn rơi trên má khi bạn đánh mất điều chẳng thể thay thế.", "stream down"),
        ],
    ),
    (
        "coldplay-viva-la-vida", "Viva La Vida", "Coldplay", "Rock", "B2", "dvgZkm1xWPE", 242,
        [
            (14.0, "I used to rule the world; seas would rise when I gave the word.", "Ta từng thống trị thế giới; biển cả dâng trào mỗi khi ta cất lời.", "used to rule"),
            (30.0, "Now in the morning I sleep alone, sweep the streets I used to own.", "Giờ đây mỗi sáng ta ngủ cô độc, quét dọn những con phố ta từng làm chủ.", "sweep the streets"),
            (48.0, "I hear Jerusalem bells a-ringing, Roman cavalry choirs are singing.", "Ta nghe tiếng chuông ngân vang, dàn hợp xướng kỵ binh La Mã đang cất tiếng hát.", "choirs are singing"),
            (66.0, "Be my mirror, my sword and shield, my missionaries in a foreign field.", "Hãy là tấm gương, thanh gươm và lá chắn của ta nơi đất khách.", "sword and shield"),
        ],
    ),
    (
        "taylor-swift-love-story", "Love Story", "Taylor Swift", "Pop", "B1", "8xg3vE8Ie_E", 236,
        [
            (16.0, "We were both young when I first saw you, I close my eyes and the flashback starts.", "Đôi ta đều còn trẻ khi em lần đầu gặp anh, nhắm mắt lại là ký ức ùa về.", "flashback starts"),
            (34.0, "See the lights, see the party, the ball gowns, I see you make your way through the crowd.", "Ngắm ánh đèn, bữa tiệc và bộ lễ phục, thấy anh rẽ đám đông bước tới.", "make your way"),
            (54.0, "Romeo, take me somewhere we can be alone; I'll be waiting, all there's left to do is run.", "Romeo ơi, hãy đưa em tới nơi chỉ có hai ta; em sẽ đợi, chỉ cần ta cùng chạy trốn.", "left to do"),
            (72.0, "You'll be the prince and I'll be the princess, it's a love story, baby just say yes.", "Anh là hoàng tử còn em là công chúa, đó là chuyện tình đôi mình, hãy đồng ý nhé.", "just say yes"),
        ],
    ),
    (
        "taylor-swift-blank-space", "Blank Space", "Taylor Swift", "Pop", "B2", "e-ORhEE9VVg", 231,
        [
            (10.0, "Nice to meet you, where you been? I could show you incredible things.", "Rất vui được gặp anh, anh đã ở đâu thế? Em có thể cho anh thấy bao điều kỳ diệu.", "incredible things"),
            (26.0, "Magic, madness, heaven, sin, saw you there and I thought oh my God.", "Phép màu, cuồng si, thiên đường và tội lỗi, thấy anh ở đó mà em sững sờ.", "magic madness"),
            (44.0, "So it's gonna be forever, or it's gonna go down in flames.", "Vậy chuyện này sẽ kéo dài mãi mãi, hoặc sẽ bùng cháy rồi tan thành tro.", "go down in flames"),
            (62.0, "Got a long list of ex-lovers, they'll tell you I'm insane, but I've got a blank space baby.", "Có danh sách dài những người cũ, nhưng em vẫn dành một khoảng trống cho anh.", "blank space"),
        ],
    ),
    (
        "taylor-swift-anti-hero", "Anti-Hero", "Taylor Swift", "Pop", "B2", "b1kbLwvqugk", 309,
        [
            (12.0, "I have this thing where I get older but just never wiser.", "Em có tật kỳ lạ là càng lớn tuổi lại chẳng hề khôn ngoan hơn.", "never wiser"),
            (28.0, "Midnights become my afternoons when my depression works the graveyard shift.", "Nửa đêm hóa thành buổi chiều khi nỗi muộn phiền làm ca khuya.", "graveyard shift"),
            (45.0, "It's me, hi, I'm the problem, it's me. At tea time everybody agrees.", "Chính em đây, rắc rối là do em hết. Ai nấy đều gật đầu đồng tình.", "everybody agrees"),
            (64.0, "I'll stare directly at the sun but never in the mirror.", "Em dám nhìn thẳng vào mặt trời nhưng chẳng dám soi gương nhìn mình.", "stare directly"),
        ],
    ),
    (
        "bruno-mars-just-the-way-you-are", "Just The Way You Are", "Bruno Mars", "Pop", "A2", "LjhCEhWiKXk", 236,
        [
            (18.0, "Oh, her eyes make the stars look like they're not shinin'.", "Đôi mắt cô ấy khiến những vì sao kia cũng hóa lu mờ.", "look like"),
            (32.0, "Her hair falls perfectly without her trying.", "Mái tóc cô ấy buông lơi hoàn hảo chẳng cần tô điểm.", "without trying"),
            (48.0, "When I see your face, there's not a thing that I would change.", "Khi anh ngắm gương mặt em, chẳng có điều gì anh muốn thay đổi cả.", "not a thing"),
            (64.0, "Cause you're amazing, just the way you are.", "Bởi vì em thật tuyệt vời, đúng như chính con người em.", "just the way you are"),
        ],
    ),
    (
        "bruno-mars-count-on-me", "Count On Me", "Bruno Mars", "Acoustic", "A2", "6k8cpUk0F2M", 197,
        [
            (8.0, "If you ever find yourself stuck in the middle of the sea, I'll sail the world to find you.", "Nếu một ngày bạn mắc kẹt giữa đại dương, tôi sẽ giương buồm khắp thế giới tìm bạn.", "stuck in the middle"),
            (24.0, "If you ever find yourself lost in the dark and you can't see, I'll be the light to guide you.", "Nếu bạn lạc trong bóng tối mịt mùng, tôi sẽ là ngọn đèn soi lối cho bạn.", "lost in the dark"),
            (41.0, "You can count on me like one, two, three, I'll be there.", "Bạn luôn có thể tin cậy nơi tôi, tôi sẽ luôn có mặt.", "count on me"),
        ],
    ),
    (
        "billie-eilish-lovely", "Lovely", "Billie Eilish & Khalid", "Indie", "B1", "V1Pl8CzNzCw", 200,
        [
            (14.0, "Thought I found a way out, but you never go away.", "Ngỡ đã tìm thấy lối thoát, nhưng nỗi buồn ấy chưa từng rời đi.", "found a way"),
            (34.0, "Isn't it lovely, all alone? Heart made of glass, my mind of stone.", "Chẳng phải thật dễ chịu khi ở một mình sao? Trái tim thủy tinh, lý trí sắt đá.", "mind of stone"),
            (54.0, "Tear me to pieces, skin to bone. Hello, welcome home.", "Xé nát tâm can từ da thịt đến xương tủy. Xin chào, mừng trở về nhà.", "tear me to pieces"),
        ],
    ),
    (
        "billie-eilish-bad-guy", "Bad Guy", "Billie Eilish", "Pop", "B1", "DyDfgMOUjCI", 206,
        [
            (14.0, "White shirt now red, my bloody nose; sleeping, you're on your tippy toes.", "Áo trắng nhuốm đỏ, bạn rón rén bước trên đầu ngón chân.", "on your toes"),
            (32.0, "So you're a tough guy, like it really rough guy, just can't get enough guy.", "Vậy anh là gã cứng rắn, thích cảm giác mạnh và chẳng bao giờ thấy đủ.", "get enough"),
            (50.0, "I'm that bad type, make your mama sad type, might seduce your dad type — I'm the bad guy.", "Tôi thuộc tuýp người nổi loạn khiến ai cũng phải dè chừng.", "bad type"),
        ],
    ),
    (
        "shawn-mendes-treat-you-better", "Treat You Better", "Shawn Mendes", "Pop", "B1", "lY2yjAdbvdQ", 256,
        [
            (16.0, "I won't lie to you, I know he's just not right for you.", "Anh sẽ không nói dối em, anh biết gã đó không xứng với em.", "right for you"),
            (33.0, "And you can tell me if I'm off, but I see it on your face when you say he's the one.", "Em cứ nói nếu anh sai, nhưng anh nhìn rõ trên gương mặt em.", "see it on your face"),
            (50.0, "I know I can treat you better than he can, and any girl like you deserves a gentleman.", "Anh biết mình có thể đối xử với em tốt hơn thế, em xứng đáng với một quý ông.", "deserves a gentleman"),
        ],
    ),
    (
        "maroon5-memories", "Memories", "Maroon 5", "Pop", "B1", "SlPhMPnQ58k", 195,
        [
            (10.0, "Here's to the ones that we got, cheers to the wish you were here, but you're not.", "Nâng ly vì những người ta đang có, và tiếc nhớ người ước gì đang ở đây.", "here's to"),
            (28.0, "Cause the drinks bring back all the memories of everything we've been through.", "Bởi men say gợi lại bao ký ức về những chặng đường ta từng qua.", "bring back memories"),
            (46.0, "Toast to the ones here today, toast to the ones that we lost on the way.", "Chúc mừng những người còn bên ta hôm nay, và tưởng nhớ ai đã khuất trên đường đời.", "on the way"),
        ],
    ),
    (
        "maroon5-sugar", "Sugar", "Maroon 5", "Pop", "B1", "09R8_2nJtjg", 301,
        [
            (40.0, "I'm hurting, baby, I'm broken down; I need your loving, I need it now.", "Anh đang tổn thương và suy sụp, anh cần tình yêu của em ngay lúc này.", "broken down"),
            (58.0, "Your sugar, yes please, won't you come and put it down on me.", "Ngọt ngào của em ơi, xin hãy đến và sưởi ấm lòng anh.", "put it down on"),
            (76.0, "I just wanna be there when you're waking up, yeah you show me love.", "Anh chỉ muốn ở bên mỗi sớm em thức dậy, để cảm nhận yêu thương.", "waking up"),
        ],
    ),
    (
        "imagine-dragons-believer", "Believer", "Imagine Dragons", "Rock", "B2", "7wtfhZwyrcc", 216,
        [
            (8.0, "First things first, I'ma say all the words inside my head.", "Trước hết, tôi sẽ nói hết mọi suy nghĩ chất chứa trong đầu.", "first things first"),
            (25.0, "I'm fired up and tired of the way that things have been.", "Tôi sục sôi ý chí và đã chán ngấy thực tại bấy lâu nay.", "fired up"),
            (45.0, "Pain! You made me a, you made me a believer.", "Chính nỗi đau đã tôi luyện tôi trở thành người kiên định niềm tin.", "made me a believer"),
        ],
    ),
    (
        "imagine-dragons-demons", "Demons", "Imagine Dragons", "Rock", "B1", "mWRsgZuwf_8", 236,
        [
            (18.0, "When the days are cold and the cards all fold, and the saints we see are all made of gold.", "Khi ngày tháng lạnh lẽo và mọi quân bài lật ngửa.", "cards all fold"),
            (36.0, "I wanna hide the truth, I wanna shelter you, but with the beast inside there's nowhere we can hide.", "Tôi muốn che chở cho bạn, nhưng với con thú dữ bên trong, chẳng nơi nào trốn tránh.", "hide the truth"),
            (55.0, "Don't get too close, it's dark inside, it's where my demons hide.", "Đừng lại quá gần, bên trong tối tăm lắm, nơi những bóng ma ẩn náu.", "dark inside"),
        ],
    ),
    (
        "charlie-puth-attention", "Attention", "Charlie Puth", "Pop", "B1", "nfs8NYg7yQM", 231,
        [
            (12.0, "You've been runnin' round, throwin' that dirt all on my name.", "Em cứ chạy khắp nơi, buông lời bôi nhọ danh tiếng của anh.", "throwin' dirt"),
            (30.0, "You just want attention, you don't want my heart.", "Em chỉ muốn thu hút sự chú ý chứ chẳng hề muốn trái tim anh.", "want attention"),
            (48.0, "Maybe you just hate the thought of me with someone new.", "Có lẽ em chỉ ghét ý nghĩ anh sẽ sánh bước bên người mới.", "someone new"),
        ],
    ),
    (
        "wiz-khalifa-see-you-again", "See You Again", "Wiz Khalifa & Charlie Puth", "Ballad", "B1", "RgKAFK5djSk", 237,
        [
            (11.0, "It's been a long day without you, my friend, and I'll tell you all about it when I see you again.", "Một ngày dài trôi qua vắng bóng bạn, tôi sẽ kể hết cho bạn nghe khi ta hội ngộ.", "see you again"),
            (30.0, "We've come a long way from where we began.", "Chúng ta đã đi một chặng đường thật dài kể từ vạch xuất phát.", "come a long way"),
            (48.0, "How could we not talk about family when family's all that we got?", "Sao ta có thể không nhắc đến gia đình khi đó là tất cả những gì ta có?", "all that we got"),
        ],
    ),
    (
        "justin-bieber-love-yourself", "Love Yourself", "Justin Bieber", "Acoustic", "B1", "oyEuk8j8imI", 272,
        [
            (18.0, "For all the times that you rained on my parade, and all the clubs you get in using my name.", "Bao lần em làm hỏng niềm vui của anh và lợi dụng tên tuổi anh.", "rained on my parade"),
            (38.0, "My mama don't like you and she likes everyone, and I never like to admit that I was wrong.", "Mẹ anh không thích em dù bà quý tất cả mọi người, và anh chẳng muốn nhận mình từng sai.", "admit that I was wrong"),
            (58.0, "And if you think that I'm still holdin' on to somethin', you should go and love yourself.", "Nếu em nghĩ anh còn vương vấn điều gì, em nên tự biết yêu bản thân mình đi.", "holdin' on to"),
        ],
    ),
    (
        "the-beatles-let-it-be", "Let It Be", "The Beatles", "Classic Rock", "B1", "QDYfEBY9NM4", 243,
        [
            (14.0, "When I find myself in times of trouble, Mother Mary comes to me.", "Khi tôi rơi vào thời khắc gian truân, lời khuyên dịu hiền tìm đến với tôi.", "times of trouble"),
            (30.0, "Speaking words of wisdom, let it be.", "Thì thầm những lời minh triết: hãy để mọi chuyện thuận theo tự nhiên.", "words of wisdom"),
            (48.0, "And in my hour of darkness she is standing right in front of me.", "Trong giờ phút tăm tối nhất, niềm tin vẫn đứng ngay trước mặt tôi.", "hour of darkness"),
        ],
    ),
    (
        "the-beatles-hey-jude", "Hey Jude", "The Beatles", "Classic Rock", "B1", "A_MjCqQoLLA", 431,
        [
            (6.0, "Hey Jude, don't make it bad. Take a sad song and make it better.", "Này Jude, đừng làm mọi thứ tệ hơn. Hãy biến khúc ca buồn trở nên tươi sáng.", "make it better"),
            (24.0, "Remember to let her into your heart, then you can start to make it better.", "Hãy nhớ mở lòng đón nhận yêu thương, rồi bạn sẽ thấy mọi chuyện khá hơn.", "into your heart"),
            (45.0, "And anytime you feel the pain, hey Jude, refrain, don't carry the world upon your shoulders.", "Bất cứ khi nào thấy đau buồn, đừng gánh cả thế giới lên đôi vai mình.", "upon your shoulders"),
        ],
    ),
    (
        "the-beatles-yesterday", "Yesterday", "The Beatles", "Classic Rock", "A2", "NrgmdOz227I", 126,
        [
            (8.0, "Yesterday, all my troubles seemed so far away; now it looks as though they're here to stay.", "Ngày hôm qua, mọi muộn phiền dường như xa tít tắp; giờ chúng ngỡ như ở lại mãi.", "far away"),
            (26.0, "Suddenly I'm not half the man I used to be, there's a shadow hanging over me.", "Bỗng nhiên tôi chẳng còn được một nửa con người mình từng có, u ám phủ lấy tôi.", "used to be"),
            (44.0, "Why she had to go, I don't know, she wouldn't say; I said something wrong, now I long for yesterday.", "Sao nàng phải rời đi tôi chẳng rõ; tôi lỡ lời, giờ khao khát ngày hôm qua.", "long for"),
        ],
    ),
    (
        "queen-bohemian-rhapsody", "Bohemian Rhapsody", "Queen", "Classic Rock", "B2", "fJ9rUzIMcZQ", 354,
        [
            (5.0, "Is this the real life? Is this just fantasy? Caught in a landslide, no escape from reality.", "Đây là đời thực hay chỉ là ảo mộng? Mắc kẹt giữa lở đất chẳng thể thoát thực tại.", "no escape from"),
            (24.0, "Open your eyes, look up to the skies and see.", "Hãy mở mắt ra, ngước nhìn lên bầu trời cao mà chiêm nghiệm.", "look up to"),
            (42.0, "I'm just a poor boy, I need no sympathy, because I'm easy come, easy go.", "Tôi chỉ là chàng trai nghèo chẳng cần thương hại, bởi đời cứ dễ đến rồi dễ đi.", "easy come easy go"),
        ],
    ),
    (
        "lewis-capaldi-someone-you-loved", "Someone You Loved", "Lewis Capaldi", "Ballad", "B1", "zABLecsR5UE", 187,
        [
            (10.0, "I'm going under and this time I fear there's no one to save me.", "Anh đang chìm dần và lần này sợ chẳng còn ai cứu nổi mình.", "going under"),
            (28.0, "This all or nothing really got a way of driving me crazy.", "Cái kiểu được ăn cả ngã về không này thực sự khiến anh phát điên.", "all or nothing"),
            (46.0, "Now the day bleeds into nightfall, and you're not here to get me through it all.", "Ngày dần tàn sang đêm thâu, mà em chẳng ở đây giúp anh vượt qua.", "get me through"),
        ],
    ),
    (
        "sam-smith-stay-with-me", "Stay With Me", "Sam Smith", "Soul", "B1", "pB-5XG-DbAA", 209,
        [
            (12.0, "Guess it's true, I'm not good at a one-night stand, but I still need love cause I'm just a man.", "Chắc đúng là anh không giỏi chuyện thoáng qua, nhưng anh vẫn cần yêu vì chỉ là người thường.", "good at"),
            (32.0, "Oh, won't you stay with me, cause you're all I need.", "Xin em hãy ở lại bên anh, bởi em là tất cả những gì anh cần.", "all I need"),
            (50.0, "This ain't love, it's clear to see, but darling stay with me.", "Chuyện này rõ chẳng phải tình yêu, nhưng em ơi xin đừng rời đi.", "clear to see"),
        ],
    ),
    (
        "sia-chandelier", "Chandelier", "Sia", "Pop", "B2", "2vjPBrBU-TM", 231,
        [
            (12.0, "Party girls don't get hurt, can't feel anything, when will I learn?", "Những cô gái tiệc tùng tự nhủ sẽ chẳng tổn thương, khi nào ta mới tỉnh ngộ?", "when will I learn"),
            (32.0, "One, two, three, one, two, three drink; throw 'em back till I lose count.", "Một, hai, ba cụng ly liên tiếp cho đến khi chẳng còn đếm xuể.", "lose count"),
            (52.0, "I'm gonna swing from the chandelier, live like tomorrow doesn't exist.", "Tôi sẽ đu mình trên đèn chùm pha lê, sống như thể ngày mai không tồn tại.", "live like"),
        ],
    ),
    (
        "rihanna-diamonds", "Diamonds", "Rihanna", "Pop", "B1", "lWA2pjMjpBs", 282,
        [
            (20.0, "Shine bright like a diamond. Find light in the beautiful sea, I choose to be happy.", "Tỏa sáng rực rỡ như viên kim cương. Tìm ánh sáng giữa biển đẹp, tôi chọn hạnh phúc.", "shine bright"),
            (40.0, "You and I, we're like diamonds in the sky.", "Anh và em, chúng ta tựa những viên kim cương lấp lánh trên bầu trời.", "in the sky"),
            (60.0, "Palms rise to the universe as we moonshine and molly; feel the warmth, we'll never die.", "Vươn tay chạm tới vũ trụ, cảm nhận hơi ấm bất diệt.", "feel the warmth"),
        ],
    ),
    (
        "katy-perry-firework", "Firework", "Katy Perry", "Pop", "B1", "QGJuMBdaqIw", 233,
        [
            (15.0, "Do you ever feel like a plastic bag, drifting through the wind, wanting to start again?", "Bạn có từng thấy mình mỏng manh trôi theo gió, khao khát được làm lại từ đầu?", "start again"),
            (36.0, "You just gotta ignite the light and let it shine, just own the night like the Fourth of July.", "Bạn chỉ cần thắp lên ngọn lửa bên trong và để nó rực sáng.", "ignite the light"),
            (58.0, "Baby, you're a firework! Come on show 'em what you're worth.", "Bạn là một màn pháo hoa rực rỡ! Hãy cho mọi người thấy giá trị thực sự của bạn.", "what you're worth"),
        ],
    ),
    (
        "katy-perry-roar", "Roar", "Katy Perry", "Pop", "B1", "CevxZvSJLk8", 269,
        [
            (16.0, "I used to bite my tongue and hold my breath, scared to rock the boat and make a mess.", "Tôi từng cắn răng nín nhịn, sợ làm xáo trộn mọi thứ.", "bite my tongue"),
            (36.0, "You held me down, but I got up; already brushing off the dust.", "Bạn từng kìm hãm tôi, nhưng tôi đã đứng dậy phủi sạch bụi mờ.", "brushing off"),
            (56.0, "I got the eye of the tiger, a fighter, dancing through the fire, cause I am a champion.", "Tôi mang ánh mắt mãnh hổ, chiến binh bước qua ngọn lửa, bởi tôi là nhà vô địch.", "eye of the tiger"),
        ],
    ),
    (
        "john-legend-all-of-me", "All of Me", "John Legend", "R&B", "B1", "450p7goxZqg", 307,
        [
            (14.0, "What would I do without your smart mouth, drawing me in and you kicking me out.", "Anh sẽ làm sao nếu thiếu sự lém lỉnh của em, lúc kéo anh lại lúc đẩy anh ra.", "drawing me in"),
            (36.0, "My head's under water but I'm breathing fine; you're crazy and I'm out of my mind.", "Đầu anh chìm dưới nước mà vẫn thở đều; vì anh đã quá đỗi say mê em.", "out of my mind"),
            (58.0, "Cause all of me loves all of you; love your curves and all your edges, all your perfect imperfections.", "Bởi tất cả con người anh yêu trọn vẹn mọi nét riêng và cả những khuyết điểm hoàn hảo nơi em.", "all of me"),
        ],
    ),
    (
        "passenger-let-her-go", "Let Her Go", "Passenger", "Indie", "B1", "RBumgq5yVrA", 254,
        [
            (20.0, "Well you only need the light when it's burning low, only miss the sun when it starts to snow.", "Người ta chỉ cần ánh đèn khi ngọn lửa tàn, chỉ nhớ ánh mặt trời khi tuyết bắt đầu rơi.", "burning low"),
            (40.0, "Only know you love her when you let her go, and you let her go.", "Chỉ nhận ra mình yêu cô ấy nhường nào khi đã buông tay để nàng rời xa.", "let her go"),
            (60.0, "Staring at the bottom of your glass, hoping one day you'll make a dream last.", "Nhìn chăm chú xuống đáy ly, hy vọng một ngày giấc mộng sẽ bền lâu.", "staring at"),
        ],
    ),
    (
        "lukas-graham-7-years", "7 Years", "Lukas Graham", "Pop", "B1", "LHCob76kigA", 239,
        [
            (8.0, "Once I was seven years old, my mama told me: go make yourself some friends or you'll be lonely.", "Ngày tôi lên bảy, mẹ dặn rằng: hãy ra ngoài kết bạn đi kẻo con sẽ cô đơn.", "make yourself some friends"),
            (28.0, "Once I was eleven years old, my daddy told me: go get yourself a wife or you'll be lonely.", "Năm tôi mười một tuổi, cha bảo hãy sớm tìm cho mình một bến đỗ bình yên.", "once I was"),
            (50.0, "Soon I'll be sixty years old, will I think the world is cold, or will I have a lot of children who can warm me?", "Chẳng mấy chốc tôi sẽ sáu mươi, liệu thế giới có lạnh lẽo hay ấm áp tình thân?", "soon I'll be"),
        ],
    ),
    (
        "onerepublic-counting-stars", "Counting Stars", "OneRepublic", "Pop", "B1", "hT_nvWreIhg", 284,
        [
            (10.0, "Lately I've been, I've been losing sleep, dreaming about the things that we could be.", "Gần đây tôi cứ mất ngủ triền miên, mơ mộng về những điều ta có thể đạt được.", "losing sleep"),
            (30.0, "Said no more counting dollars, we'll be counting stars.", "Đã nói rồi, không đếm tiền bạc nữa, ta sẽ cùng nhau đếm những vì sao.", "counting stars"),
            (50.0, "Everything that kills me makes me feel alive.", "Mọi thử thách tưởng chừng gục ngã lại khiến tôi cảm thấy mình thực sự đang sống.", "feel alive"),
        ],
    ),
    (
        "alan-walker-faded", "Faded", "Alan Walker", "EDM", "B1", "60ItHLz5WEA", 212,
        [
            (16.0, "You were the shadow to my light, did you feel us? Another star, you fade away.", "Em từng là chiếc bóng bên ánh sáng của anh, rồi như vì sao em dần phai nhòa.", "fade away"),
            (38.0, "Where are you now? Was it all in my fantasy?", "Giờ em đang ở đâu? Tất cả liệu chỉ là mộng tưởng của riêng anh?", "in my fantasy"),
            (58.0, "Atlantis, under the sea, where are you now? I'm faded.", "Thành phố Atlantis chìm sâu dưới biển khơi, anh hoàn toàn lạc lối.", "under the sea"),
        ],
    ),
    (
        "chainsmokers-closer", "Closer", "The Chainsmokers ft. Halsey", "EDM", "B1", "PT2_F-1esPk", 261,
        [
            (14.0, "Hey, I was doing just fine before I met you; I drink too much and that's an issue.", "Này, anh từng sống rất ổn trước khi gặp em, giờ lại uống quá chén.", "doing just fine"),
            (34.0, "So baby pull me closer in the backseat of your Rover that I know you can't afford.", "Hãy kéo anh lại gần hơn nữa trên băng ghế sau chiếc xe quen thuộc.", "pull me closer"),
            (54.0, "We ain't ever getting older.", "Tuổi trẻ của chúng ta dường như sẽ chẳng bao giờ già cỗi.", "getting older"),
        ],
    ),
    (
        "dua-lipa-levitating", "Levitating", "Dua Lipa", "Pop", "B1", "TUVcZfQe-Kw", 230,
        [
            (12.0, "If you wanna run away with me, I know a galaxy and I can take you for a ride.", "Nếu anh muốn cùng em trốn chạy, em biết một thiên hà để đưa anh đi dạo.", "take you for a ride"),
            (30.0, "I got you, moonlight, you're my starlight, I need you all night — come on dance with me.", "Em có anh, ánh trăng và ánh sao của riêng em, hãy khiêu vũ cùng em suốt đêm.", "come on dance"),
            (48.0, "I'm levitating! You can fly away with me tonight.", "Em như đang bay bổng trên không trung! Đêm nay anh có thể bay cùng em.", "fly away"),
        ],
    ),
    (
        "dua-lipa-dont-start-now", "Don't Start Now", "Dua Lipa", "Pop", "B1", "oygrmJFKYZY", 183,
        [
            (10.0, "Did a full 180, crazy, thinking 'bout the way I was.", "Em đã thay đổi hoàn toàn 180 độ khi nghĩ lại con người cũ của mình.", "full 180"),
            (28.0, "Did the heartbreak change me? Maybe, but look at where I ended up.", "Trái tim tan vỡ có đổi thay em không? Có lẽ vậy, nhưng hãy nhìn nơi em đứng hiện tại.", "ended up"),
            (46.0, "Don't show up, don't come out, don't start caring about me now.", "Đừng xuất hiện nữa, cũng đừng đột ngột tỏ ra quan tâm em lúc này.", "show up"),
        ],
    ),
    (
        "miley-cyrus-flowers", "Flowers", "Miley Cyrus", "Pop", "B1", "G7KNmW9a75Y", 201,
        [
            (12.0, "We were good, we were gold, kinda dream that can't be sold.", "Ta từng rất đẹp, rực rỡ như giấc mơ chẳng thể đổi bằng tiền.", "can't be sold"),
            (30.0, "Started to cry, but then remembered I: I can buy myself flowers, write my name in the sand.", "Từng bật khóc, rồi chợt nhớ ra: em có thể tự mua hoa tặng mình.", "buy myself flowers"),
            (50.0, "Talk to myself for hours, say things you don't understand. I can love me better than you can.", "Tự trò chuyện với bản thân hàng giờ, em có thể tự yêu mình hơn anh.", "talk to myself"),
        ],
    ),
    (
        "lady-gaga-shallow", "Shallow", "Lady Gaga & Bradley Cooper", "Ballad", "B2", "bo_efYhYU2A", 217,
        [
            (14.0, "Tell me somethin', girl: are you happy in this modern world?", "Nói anh nghe đi cô gái: em có thấy hạnh phúc trong thế giới hiện đại này không?", "modern world"),
            (32.0, "Or do you need more? Is there somethin' else you're searchin' for?", "Hay em còn khao khát thêm? Có điều gì khác em vẫn đang tìm kiếm?", "searchin' for"),
            (54.0, "I'm off the deep end, watch as I dive in, I'll never meet the ground.", "Em lao xuống vùng nước sâu thẳm, chẳng ngại chạm đáy.", "off the deep end"),
        ],
    ),
    (
        "james-arthur-say-you-wont-let-go", "Say You Won't Let Go", "James Arthur", "Ballad", "B1", "0yW7w8F2TVA", 211,
        [
            (10.0, "I met you in the dark, you lit me up; you made me feel as though I was enough.", "Anh gặp em trong bóng tối, em thắp sáng đời anh và giúp anh thấy mình đủ đầy.", "lit me up"),
            (28.0, "We danced the night away, we drank too much; I held your hair back when you were throwing up.", "Ta khiêu vũ suốt đêm thâu và chăm sóc nhau qua những phút yếu lòng.", "danced the night away"),
            (48.0, "Just say you won't let go, I'll wake you up with some breakfast in bed.", "Chỉ cần nói em sẽ không buông tay, anh sẽ đánh thức em bằng bữa sáng ngọt ngào.", "wake you up"),
        ],
    ),
    (
        "calum-scott-you-are-the-reason", "You Are The Reason", "Calum Scott", "Ballad", "B1", "ShZ978fBl6Y", 204,
        [
            (12.0, "There goes my heart beating, cause you are the reason I'm losing my sleep.", "Trái tim anh lại đập loạn nhịp, bởi em chính là lý do khiến anh thao thức.", "losing my sleep"),
            (30.0, "I'd climb every mountain and swim every ocean just to be with you.", "Anh sẵn sàng trèo non lội suối vượt đại dương chỉ để được ở bên em.", "be with you"),
            (48.0, "And fix what I've broken, oh cause I need you to see that you are the reason.", "Và hàn gắn những rạn nứt xưa, vì em chính là lẽ sống của anh.", "what I've broken"),
        ],
    ),
    (
        "jason-mraz-im-yours", "I'm Yours", "Jason Mraz", "Acoustic", "B1", "EkHTsc9PU2A", 242,
        [
            (14.0, "Well you done done me and you bet I felt it; I tried to be chill but you're so hot that I melted.", "Em khiến anh xao xuyến, anh cố tỏ ra bình thản nhưng trái tim đã tan chảy.", "tried to be chill"),
            (34.0, "I fell right through the cracks, now I'm trying to get back.", "Anh lạc nhịp đôi chút, giờ đang tìm cách lấy lại thăng bằng.", "get back"),
            (54.0, "Look into your heart and you'll find love, love, love — I'm yours.", "Hãy lắng nghe trái tim em, em sẽ tìm thấy tình yêu: anh thuộc về em.", "look into your heart"),
        ],
    ),
    (
        "westlife-my-love", "My Love", "Westlife", "Ballad", "A2", "ulOb9gIGGd0", 254,
        [
            (12.0, "An empty street, an empty house, a hole inside my heart.", "Con phố vắng, ngôi nhà trống, một khoảng hụt hẫng trong tim anh.", "inside my heart"),
            (30.0, "I'm all alone, the rooms are getting smaller.", "Anh cô đơn lẻ bóng, căn phòng như thu nhỏ dần lại.", "getting smaller"),
            (50.0, "So I say a little prayer and hope my dreams will take me there, where the skies are blue.", "Anh thầm cầu nguyện và hy vọng giấc mơ đưa anh về nơi bầu trời xanh thẳm.", "skies are blue"),
        ],
    ),
    (
        "backstreet-boys-i-want-it-that-way", "I Want It That Way", "Backstreet Boys", "Pop", "A2", "4fndeDfaWCg", 219,
        [
            (14.0, "You are my fire, the one desire; believe when I say I want it that way.", "Em là ngọn lửa đam mê duy nhất trong anh; tin anh đi, anh chỉ mong vậy thôi.", "the one desire"),
            (32.0, "But we are two worlds apart, can't reach to your heart when you say that I want it that way.", "Nhưng đôi ta thuộc hai thế giới cách biệt, chẳng thể chạm vào tim em.", "worlds apart"),
            (50.0, "Tell me why ain't nothin' but a heartache, ain't nothin' but a mistake.", "Nói anh nghe vì sao toàn là nỗi đau và lầm lỡ vậy em?", "tell me why"),
        ],
    ),
    (
        "linkin-park-numb", "Numb", "Linkin Park", "Rock", "B2", "kXYiU_JCYtU", 187,
        [
            (18.0, "I'm tired of being what you want me to be, feeling so faithless, lost under the surface.", "Tôi mệt mỏi khi phải sống theo khuôn mẫu bạn áp đặt, lạc lối và đánh mất niềm tin.", "lost under the surface"),
            (38.0, "Put under the pressure of walking in your shoes.", "Bị dồn ép dưới áp lực phải bước đúng dấu chân của bạn.", "walking in your shoes"),
            (56.0, "I've become so numb, I can't feel you there, become so tired, so much more aware.", "Tôi đã trở nên chai sạn vô cảm, mệt nhoài nhưng cũng tỉnh táo hơn bao giờ hết.", "become so numb"),
        ],
    ),
    (
        "oasis-wonderwall", "Wonderwall", "Oasis", "Rock", "B1", "bx1Bh8ZvH84", 279,
        [
            (18.0, "Today is gonna be the day that they're gonna throw it back to you.", "Hôm nay sẽ là ngày người ta nhắc lại những điều đó với bạn.", "throw it back"),
            (36.0, "By now you should've somehow realized what you gotta do.", "Đến lúc này lẽ ra bạn đã phải nhận ra mình cần làm gì rồi chứ.", "realized what"),
            (56.0, "Because maybe you're gonna be the one that saves me, and after all, you're my wonderwall.", "Bởi có lẽ bạn chính là người cứu rỗi tôi, sau tất cả bạn là bức tường kỳ diệu của tôi.", "after all"),
        ],
    ),
    (
        "nirvana-smells-like-teen-spirit", "Smells Like Teen Spirit", "Nirvana", "Rock", "B2", "hTWKbfoikeg", 278,
        [
            (24.0, "Load up on guns, bring your friends, it's fun to lose and to pretend.", "Lên tinh thần, gọi bạn bè tụ họp, thật vui khi buông xõa và giả vờ.", "to pretend"),
            (44.0, "With the lights out, it's less dangerous; here we are now, entertain us.", "Khi ánh đèn tắt bớt hiểm nguy; chúng tôi ở đây rồi, hãy khuấy động đi.", "lights out"),
            (64.0, "I feel stupid and contagious, here we are now, entertain us.", "Cảm giác ngây dại lan tỏa khắp khán phòng.", "here we are"),
        ],
    ),
    (
        "the-police-every-breath-you-take", "Every Breath You Take", "The Police", "Classic Rock", "B1", "OMOGaugKpzs", 232,
        [
            (12.0, "Every breath you take, every move you make, every bond you break, I'll be watching you.", "Từng hơi thở bạn hít vào, từng bước chân bạn đi, tôi đều dõi theo.", "every move you make"),
            (30.0, "Every single day, every word you say, every game you play, I'll be watching you.", "Mỗi ngày trôi qua, từng lời bạn thốt ra, tôi vẫn luôn chú ý.", "every single day"),
            (48.0, "Oh, can't you see you belong to me? How my poor heart aches with every step you take.", "Bạn không thấy mình thuộc về tôi sao? Trái tim tôi nhói đau theo từng bước bạn đi.", "belong to me"),
        ],
    ),
    (
        "michael-jackson-heal-the-world", "Heal The World", "Michael Jackson", "Pop", "B1", "BWf-eARnf6U", 384,
        [
            (32.0, "There's a place in your heart, and I know that it is love.", "Có một khoảng trời trong trái tim bạn, và tôi biết đó chính là tình yêu thương.", "place in your heart"),
            (52.0, "Heal the world, make it a better place, for you and for me and the entire human race.", "Hãy chữa lành thế giới, biến nơi đây thành chốn tốt đẹp hơn cho toàn nhân loại.", "better place"),
            (74.0, "There are people dying; if you care enough for the living, make a better place.", "Nếu bạn đủ quan tâm đến sự sống, hãy chung tay dựng xây tương lai tươi đẹp.", "care enough"),
        ],
    ),
    (
        "elvis-cant-help-falling-in-love", "Can't Help Falling in Love", "Elvis Presley", "Ballad", "A2", "vGJTaP6anOU", 181,
        [
            (8.0, "Wise men say only fools rush in, but I can't help falling in love with you.", "Người khôn ngoan bảo chỉ kẻ khờ mới vội vã, nhưng anh chẳng thể ngừng yêu em.", "rush in"),
            (28.0, "Like a river flows surely to the sea, darling so it goes, some things are meant to be.", "Như dòng sông xuôi về biển lớn, có những điều sinh ra là để thuộc về nhau.", "meant to be"),
            (48.0, "Take my hand, take my whole life too, for I can't help falling in love with you.", "Hãy nắm lấy tay anh và cả cuộc đời anh nữa nhé.", "take my hand"),
        ],
    ),
    (
        "celine-dion-my-heart-will-go-on", "My Heart Will Go On", "Celine Dion", "Movie OST", "B1", "F2RnxZnubCM", 280,
        [
            (18.0, "Every night in my dreams I see you, I feel you; that is how I know you go on.", "Mỗi đêm trong giấc mơ em thấy anh và cảm nhận được anh vẫn luôn hiện hữu.", "go on"),
            (38.0, "Far across the distance and spaces between us, you have come to show you go on.", "Vượt qua muôn trùng khoảng cách chia đôi hai ta.", "across the distance"),
            (58.0, "Near, far, wherever you are, I believe that the heart does go on.", "Dù gần hay xa, bất kể anh đang nơi đâu, em tin trái tim này vẫn mãi đập vì anh.", "wherever you are"),
        ],
    ),
    (
        "whitney-houston-i-will-always-love-you", "I Will Always Love You", "Whitney Houston", "Soul", "B1", "3JWTaaS7LdU", 273,
        [
            (10.0, "If I should stay, I would only be in your way.", "Nếu em ở lại, em sẽ chỉ trở thành gánh nặng cản bước anh.", "in your way"),
            (30.0, "So I'll go, but I know I'll think of you every step of the way.", "Vậy nên em sẽ ra đi, nhưng biết mình sẽ nhớ anh trên từng bước đường.", "step of the way"),
            (52.0, "And I will always love you; bitter-sweet memories, that is all I'm taking with me.", "Và em sẽ mãi yêu anh; chỉ mang theo những ký ức ngọt ngào xen lẫn đắng cay.", "bittersweet memories"),
        ],
    ),
    (
        "elton-john-rocket-man", "Rocket Man", "Elton John", "Classic Rock", "B2", "DtVBCG6ThDk", 281,
        [
            (14.0, "She packed my bags last night pre-flight, zero hour 9 a.m.", "Nàng xếp hành lý giúp tôi đêm qua trước giờ bay lúc 9 giờ sáng.", "pre-flight"),
            (34.0, "I'm gonna be high as a kite by then; I miss the earth so much, I miss my wife.", "Khi ấy tôi sẽ bay cao tít trên bầu trời; nhớ mặt đất và người thương biết bao.", "high as a kite"),
            (56.0, "And I think it's gonna be a long, long time till touchdown brings me round again.", "Và tôi nghĩ sẽ còn lâu lắm chuyến hạ cánh mới đưa tôi trở về.", "long long time"),
        ],
    ),
    (
        "the-weeknd-blinding-lights", "Blinding Lights", "The Weeknd", "Pop", "B1", "4NRXx6U8ABQ", 262,
        [
            (28.0, "I've been tryna call, I've been on my own for long enough.", "Anh đã cố gọi suốt bấy lâu, anh cô độc một mình quá đủ rồi.", "on my own"),
            (46.0, "Maybe you can show me how to love, maybe; I'm going through withdrawals.", "Có lẽ em có thể dạy anh cách yêu lại từ đầu.", "show me how"),
            (64.0, "I said ooh, I'm blinded by the lights; no, I can't sleep until I feel your touch.", "Anh bị chói lòa bởi ánh đèn đêm; chẳng thể chợp mắt nếu thiếu hơi ấm của em.", "blinded by"),
        ],
    ),
    (
        "harry-styles-as-it-was", "As It Was", "Harry Styles", "Pop", "B1", "H5v3kku4y6Q", 165,
        [
            (12.0, "Holdin' me back, gravity's holdin' me back; I want you to hold out the palm of your hand.", "Trọng lực kéo anh lại, anh muốn em đưa bàn tay mình ra nắm lấy.", "holdin' me back"),
            (30.0, "In this world, it's just us; you know it's not the same as it was.", "Trong thế giới này chỉ có hai ta; em biết mọi thứ chẳng còn như xưa nữa.", "not the same"),
            (48.0, "Answer the phone: Harry, you're no good alone, why are you sitting at home on the floor?", "Nghe máy đi nào: sao lại ngồi một mình buồn bã thế kia?", "no good alone"),
        ],
    ),
    (
        "olivia-rodrigo-drivers-license", "Drivers License", "Olivia Rodrigo", "Ballad", "B1", "ZmDBbnmKpqQ", 242,
        [
            (14.0, "I got my driver's license last week, just like we always talked about.", "Tuần trước em đã lấy được bằng lái xe, đúng như điều đôi ta từng hằng mơ ước.", "talked about"),
            (34.0, "Cause you were so excited for me to finally drive up to your house.", "Bởi anh từng háo hức biết bao chờ ngày em tự lái xe đến nhà anh.", "excited for"),
            (54.0, "Guess you didn't mean what you wrote in that song about me.", "Chắc anh chẳng hề thật lòng với những lời anh từng viết về em.", "didn't mean"),
        ],
    ),
    (
        "ariana-grande-thank-u-next", "Thank U, Next", "Ariana Grande", "Pop", "B1", "gl1aHhXnN1k", 330,
        [
            (18.0, "Thought I'd end up with Sean, but he wasn't a match.", "Từng nghĩ sẽ gắn bó với người cũ, nhưng rồi nhận ra chẳng hợp nhau.", "end up with"),
            (38.0, "One taught me love, one taught me patience, and one taught me pain.", "Một người dạy tôi biết yêu, một người dạy kiên nhẫn, người kia dạy nỗi đau.", "taught me"),
            (58.0, "Now I'm so amazing! I've loved and I've lost, but that's not what I see — thank u, next.", "Giờ tôi trưởng thành tuyệt vời! Cảm ơn quá khứ và bước tiếp thôi.", "loved and lost"),
        ],
    ),
    (
        "vance-joy-riptide", "Riptide", "Vance Joy", "Indie", "B1", "uJ_1HMAGb4k", 204,
        [
            (14.0, "I was scared of dentists and the dark, I was scared of pretty girls and starting conversations.", "Tôi từng sợ nha sĩ và bóng tối, sợ bắt chuyện với những cô nàng xinh đẹp.", "scared of"),
            (32.0, "Lady, running down to the riptide, taken away to the dark side.", "Cô gái chạy dọc theo dòng nước xoáy, tôi muốn làm cánh tay phải của nàng.", "running down"),
            (50.0, "I love you when you're singing that song and I got a lump in my throat.", "Tôi yêu khoảnh khắc em hát khúc ca ấy đến nghẹn ngào nơi cổ họng.", "lump in my throat"),
        ],
    ),
    (
        "hozier-take-me-to-church", "Take Me To Church", "Hozier", "Indie", "C1", "PVjiKRfKpPI", 256,
        [
            (16.0, "My lover's got humor, she's the giggle at a funeral.", "Người thương tôi thật hóm hỉnh, như nụ cười khúc khích giữa lễ tang trang nghiêm.", "got humor"),
            (36.0, "Every Sunday's getting more bleak, a fresh poison each week.", "Mỗi Chủ nhật trôi qua càng ảm đạm hơn với những định kiến mới.", "more bleak"),
            (56.0, "Take me to church, I'll worship like a dog at the shrine of your lies.", "Hãy đưa tôi đến thánh đường để xưng thú mọi chân tình.", "shrine of"),
        ],
    ),
    (
        "arctic-monkeys-do-i-wanna-know", "Do I Wanna Know?", "Arctic Monkeys", "Rock", "B2", "bpOSxM0rNPM", 265,
        [
            (18.0, "Have you got colour in your cheeks? Do you ever get that fear that you can't shift the type?", "Gò má em có ửng hồng không? Có bao giờ em sợ mình chẳng thể dứt ra?", "shift the type"),
            (38.0, "Crawling back to you; ever thought of calling when you've had a few?", "Lại tìm về bên em; em có từng nghĩ đến việc gọi cho anh?", "crawling back"),
            (58.0, "Do I wanna know if this feeling flows both ways?", "Liệu anh có muốn biết cảm xúc này có đến từ hai phía hay không?", "both ways"),
        ],
    ),
    (
        "clean-bandit-rather-be", "Rather Be", "Clean Bandit ft. Jess Glynne", "EDM", "B1", "m-M1AtrxztU", 227,
        [
            (16.0, "We're a thousand miles from comfort, we have traveled land and sea.", "Ta cách vùng an toàn hàng nghìn dặm, đã rong ruổi qua bao đất liền biển cả.", "miles from comfort"),
            (36.0, "As long as you are with me, there's no place I'd rather be.", "Chỉ cần có anh ở bên, chẳng có nơi nào khác em muốn đến hơn.", "rather be"),
            (56.0, "If you gave me a chance, I would take it; it's a shot in the dark but I'll make it.", "Nếu anh trao em một cơ hội, em sẽ nắm bắt dù mong manh giữa màn đêm.", "shot in the dark"),
        ],
    ),
    (
        "avicii-wake-me-up", "Wake Me Up", "Avicii", "EDM", "B1", "IcrbM1l_BoI", 272,
        [
            (16.0, "Feeling my way through the darkness, guided by a beating heart.", "Lần bước đi qua màn đêm, dẫn lối bởi nhịp đập con tim.", "guided by"),
            (36.0, "They tell me I'm too young to understand, they say I'm caught up in a dream.", "Họ bảo tôi còn quá trẻ để hiểu đời, bảo tôi đang mải mê mơ mộng.", "caught up in"),
            (56.0, "So wake me up when it's all over, when I'm wiser and I'm older.", "Vậy hãy đánh thức tôi dậy khi mọi giông bão đi qua, khi tôi trưởng thành hơn.", "all over"),
        ],
    ),
    (
        "sam-fischer-this-city", "This City", "Sam Fischer", "Pop", "B1", "s3a4OQR-10M", 195,
        [
            (10.0, "I've been seeing lonely people in crowded rooms, covering their old heartbreaks with new tattoos.", "Tôi thấy bao người cô đơn trong căn phòng đông đúc, che giấu nỗi đau xưa.", "crowded rooms"),
            (28.0, "This city's gonna break my heart, this city's gonna love me then leave me alone.", "Thành phố này sẽ làm tim tôi tan vỡ, yêu thương rồi bỏ mặc tôi cô độc.", "break my heart"),
            (46.0, "I'm too proud to call you up and tell you that I still give a damn.", "Tôi quá kiêu hãnh để gọi cho bạn và thừa nhận mình vẫn còn quan tâm.", "too proud to"),
        ],
    ),
    (
        "maroon5-payphone", "Payphone", "Maroon 5", "Pop", "B1", "KRaWnd3LJfs", 279,
        [
            (18.0, "I'm at a payphone trying to call home, all of my change I spent on you.", "Anh đứng bên buồng điện thoại cố gọi về nhà, dốc hết tiền lẻ vì em.", "spent on you"),
            (38.0, "Where have the times gone? Baby it's all wrong, where are the plans we made for two?", "Thời gian trôi đi đâu hết? Những dự định cho hai ta giờ đâu rồi?", "plans we made"),
            (58.0, "If happy ever after did exist, I would still be holding you like this.", "Nếu hạnh phúc mãi mãi thực sự tồn tại, anh hẳn vẫn đang ôm em như thế.", "happy ever after"),
        ],
    ),
    (
        "queen-dont-stop-me-now", "Don't Stop Me Now", "Queen", "Classic Rock", "B1", "HgzGwKwLmgM", 212,
        [
            (12.0, "Tonight I'm gonna have myself a real good time, I feel alive.", "Đêm nay tôi sẽ tận hưởng khoảnh khắc thật tuyệt vời, thấy mình tràn đầy sức sống.", "good time"),
            (30.0, "I'm floating around in ecstasy, so don't stop me now!", "Tôi đang lơ lửng trong niềm hân hoan, đừng ai cản tôi lúc này!", "floating around"),
            (48.0, "I'm a shooting star leaping through the sky like a tiger defying the laws of gravity.", "Tôi là ngôi sao băng vút qua bầu trời, thách thức mọi định luật trọng lực.", "defying the laws"),
        ],
    ),
    (
        "elvis-love-me-tender", "Love Me Tender", "Elvis Presley", "Ballad", "A2", "v7f46o3R8mE", 162,
        [
            (8.0, "Love me tender, love me sweet, never let me go.", "Hãy yêu anh dịu dàng, yêu anh ngọt ngào và đừng bao giờ rời xa.", "never let me go"),
            (26.0, "You have made my life complete, and I love you so.", "Em đã khiến cuộc đời anh trở nên trọn vẹn, anh yêu em biết nhường nào.", "made my life complete"),
            (44.0, "Love me tender, love me true, all my dreams fulfill.", "Hãy yêu anh chân thành, thắp sáng mọi giấc mơ trong anh.", "dreams fulfill"),
        ],
    ),
    (
        "lady-gaga-always-remember-us", "Always Remember Us This Way", "Lady Gaga", "Ballad", "B2", "5vheNbQlsyU", 210,
        [
            (12.0, "That Arizona sky burning in your eyes, you look at me and babe I wanna catch on fire.", "Bầu trời Arizona rực cháy trong mắt anh, ánh nhìn khiến trái tim em bùng cháy.", "catch on fire"),
            (32.0, "When the sun goes down and the band won't play, I'll always remember us this way.", "Khi mặt trời lặn và ban nhạc ngừng chơi, em sẽ mãi nhớ về đôi ta thế này.", "remember us"),
            (52.0, "You found the light in me that I couldn't find.", "Anh đã tìm thấy ánh sáng trong em mà chính em chẳng tự nhận ra.", "found the light"),
        ],
    ),
    (
        "adele-rolling-in-the-deep", "Rolling in the Deep", "Adele", "Soul", "B2", "rYEDA3JcQqw", 234,
        [
            (14.0, "There's a fire starting in my heart, reaching a fever pitch, it's bringing me out the dark.", "Có ngọn lửa bùng lên trong tim em, dâng cao tột đỉnh đưa em thoát khỏi bóng tối.", "fever pitch"),
            (32.0, "See how I'll leave with every piece of you; don't underestimate the things that I will do.", "Đừng bao giờ đánh giá thấp sức mạnh ý chí của em.", "don't underestimate"),
            (52.0, "We could have had it all, rolling in the deep.", "Đáng ra ta đã có thể có tất cả mọi thứ cùng nhau.", "had it all"),
        ],
    ),
    (
        "bruno-mars-when-i-was-your-man", "When I Was Your Man", "Bruno Mars", "Ballad", "B1", "ekzHIouo8Q4", 234,
        [
            (12.0, "Same bed but it feels just a little bit bigger now.", "Vẫn chiếc giường quen nhưng sao giờ thấy rộng lớn trống trải hơn hẳn.", "a little bit"),
            (32.0, "Our song on the radio but it don't sound the same.", "Bài hát của đôi ta vang lên trên đài nhưng nghe chẳng còn như trước.", "sound the same"),
            (52.0, "I should have bought you flowers and held your hand, should have gave you all my hours.", "Giá như anh đã mua hoa tặng em, nắm tay em và dành trọn thời gian bên em.", "should have bought"),
        ],
    ),
    (
        "taylor-swift-cruel-summer", "Cruel Summer", "Taylor Swift", "Pop", "B2", "ic8j13piAhQ", 178,
        [
            (10.0, "Fever dream high in the quiet of the night, you know that I caught it.", "Giấc mơ rực cháy giữa đêm tĩnh lặng, anh biết em đã phải lòng rồi.", "fever dream"),
            (28.0, "Killing me slow, out the window, I'm always waiting for you to be waiting below.", "Cảm xúc âm ỉ dâng trào, em luôn ngóng chờ bóng dáng anh.", "waiting below"),
            (46.0, "It's cool, that's what I tell 'em, no rules in breakable heaven — it's a cruel summer.", "Mọi thứ vẫn ổn thôi, một mùa hè rực rỡ mà đầy trắc trở.", "no rules"),
        ],
    ),
    (
        "shawn-mendes-stitches", "Stitches", "Shawn Mendes", "Pop", "B1", "VbfpW0pbvaU", 240,
        [
            (12.0, "I thought that I'd been hurt before, but no one's ever left me quite this sore.", "Anh từng nghĩ mình đã đau đớn rồi, nhưng chưa ai khiến anh tổn thương sâu sắc đến thế.", "hurt before"),
            (32.0, "Your words cut deeper than a knife, now I need someone to breathe me back to life.", "Lời em sắc lẹm hơn dao, giờ anh cần ai đó vực dậy tinh thần mình.", "cut deeper"),
            (52.0, "And now that I'm without your kisses, I'll be needing stitches.", "Vắng nụ hôn của em, trái tim anh cần thời gian để khâu lại vết thương.", "needing stitches"),
        ],
    ),
    (
        "billie-eilish-ocean-eyes", "Ocean Eyes", "Billie Eilish", "Indie", "B1", "viimfQi_pUw", 200,
        [
            (14.0, "I've been watching you for some time, can't stop staring at those ocean eyes.", "Em đã ngắm nhìn anh bấy lâu nay, chẳng thể rời mắt khỏi đôi mắt xanh như đại dương ấy.", "ocean eyes"),
            (34.0, "Burning cities and napalm skies, fifteen flares inside those ocean eyes.", "Ánh nhìn sâu thẳm ẩn chứa bao bão giông cảm xúc.", "staring at"),
            (54.0, "No fair, you really know how to make me cry when you gimme those ocean eyes.", "Thật bất công khi ánh mắt ấy luôn khiến lòng em rung động.", "no fair"),
        ],
    ),
    (
        "ed-sheeran-thinking-out-loud", "Thinking Out Loud", "Ed Sheeran", "Ballad", "B1", "lp-EO5I60KA", 296,
        [
            (14.0, "When your legs don't work like they used to before, and I can't sweep you off of your feet.", "Khi đôi chân em chẳng còn vững vàng như thuở đôi mươi.", "used to before"),
            (34.0, "Will your mouth still remember the taste of my love? Will your eyes still smile from your cheeks?", "Đôi mắt em liệu vẫn ánh lên nụ cười hiền hòa khi tuổi xế chiều?", "smile from"),
            (54.0, "Darlin', I will be lovin' you till we're seventy; people fall in love in mysterious ways.", "Anh sẽ yêu em cho đến năm bảy mươi tuổi; người ta phải lòng nhau theo cách thật kỳ diệu.", "mysterious ways"),
        ],
    ),
    (
        "coldplay-the-scientist", "The Scientist", "Coldplay", "Rock", "B1", "RB-RcX5DS5A", 265,
        [
            (16.0, "Come up to meet you, tell you I'm sorry, you don't know how lovely you are.", "Đến gặp em để nói lời xin lỗi, em chẳng biết mình đáng quý nhường nào đâu.", "tell you I'm sorry"),
            (36.0, "Nobody said it was easy, it's such a shame for us to part.", "Chẳng ai nói yêu thương là dễ dàng, thật tiếc khi đôi ta phải chia xa.", "such a shame"),
            (58.0, "Oh take me back to the start; running in circles, coming up tails.", "Hãy đưa anh trở lại điểm khởi đầu nơi mọi chuyện mới chớm nở.", "back to the start"),
        ],
    ),
    (
        "elton-john-your-song", "Your Song", "Elton John", "Ballad", "B1", "GlPlfEz1uvI", 244,
        [
            (14.0, "It's a little bit funny, this feeling inside; I'm not one of those who can easily hide.", "Cảm giác trong lòng này thật lạ lùng; tôi không giỏi che giấu cảm xúc.", "feeling inside"),
            (34.0, "I don't have much money, but boy if I did, I'd buy a big house where we both could live.", "Tôi chẳng có nhiều tiền, nhưng nếu có, tôi sẽ mua ngôi nhà lớn cho đôi ta.", "if I did"),
            (54.0, "I hope you don't mind that I put down in words how wonderful life is while you're in the world.", "Mong em đừng phiền khi anh viết thành lời rằng cuộc đời đẹp biết bao khi có em.", "put down in words"),
        ],
    ),
    (
        "michael-buble-everything", "Everything", "Michael Buble", "Jazz Pop", "B1", "SPUJIbXN0WY", 215,
        [
            (12.0, "You're a falling star, you're the getaway car, you're the line in the sand when I go too far.", "Em là ngôi sao băng, là điểm tựa bình yên giữ anh dừng lại mỗi khi đi quá giới hạn.", "line in the sand"),
            (32.0, "And in this crazy life, and through these crazy times, it's you who makes me sing.", "Giữa cuộc sống cuồng quay này, chính em khiến anh cất tiếng ca.", "makes me sing"),
            (52.0, "You're every line, you're every word, you're everything.", "Em là từng câu chữ, là tất cả thế giới của anh.", "every word"),
        ],
    ),
    (
        "ben-e-king-stand-by-me", "Stand By Me", "Ben E. King", "Soul", "A2", "hwZNL7QVJjE", 178,
        [
            (14.0, "When the night has come and the land is dark, and the moon is the only light we'll see.", "Khi màn đêm buông xuống phủ kín đất trời và ánh trăng là nguồn sáng duy nhất.", "night has come"),
            (32.0, "No I won't be afraid, just as long as you stand by me.", "Anh sẽ chẳng hề sợ hãi, miễn sao em luôn đứng cạnh bên anh.", "stand by me"),
            (50.0, "If the sky that we look upon should tumble and fall, I won't cry, just stand by me.", "Dẫu bầu trời có sụp đổ trước mắt, anh cũng chẳng khóc chỉ cần có em bên cạnh.", "as long as"),
        ],
    ),
]


def seed_music() -> int:
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS music_tracks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                artist TEXT NOT NULL,
                genre TEXT NOT NULL,
                cefr TEXT NOT NULL,
                youtube_id TEXT NOT NULL,
                duration_sec INTEGER NOT NULL,
                lyrics_json TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_music_genre ON music_tracks(genre)")

        for slug, title, artist, genre, cefr, yt_id, dur, raw_lines in SONGS:
            lyrics_str = _lines(*raw_lines)
            conn.execute(
                """
                INSERT INTO music_tracks (slug, title, artist, genre, cefr, youtube_id, duration_sec, lyrics_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    title=excluded.title,
                    artist=excluded.artist,
                    genre=excluded.genre,
                    cefr=excluded.cefr,
                    youtube_id=excluded.youtube_id,
                    duration_sec=excluded.duration_sec,
                    lyrics_json=excluded.lyrics_json
                """,
                (slug, title, artist, genre, cefr, yt_id, dur, lyrics_str),
            )
        conn.commit()
        count = int(conn.execute("SELECT COUNT(*) FROM music_tracks").fetchone()[0])
        return count
    finally:
        conn.close()


if __name__ == "__main__":
    total = seed_music()
    print(f"MUSIC_TRACKS_TOTAL={total}")
