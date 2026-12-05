"""Original Core practice material. Answers and explanations are attached to stable item IDs."""
import json

# Sentence, choices, answer, explanation for that sentence.
GRAMMAR = [
    ("Each of the lockers ___ its own key.", ["have", "has", "having"], "has", "Chủ ngữ each là số ít."),
    ("We ___ the last bus yesterday, so we walked home.", ["miss", "have missed", "missed"], "missed", "Yesterday chỉ một thời điểm quá khứ đã kết thúc."),
    ("Please close the window. Rain ___ onto my desk.", ["is dripping", "drip", "has drip"], "is dripping", "Hành động đang xảy ra ngay lúc nói."),
    ("I have known Linh ___ we were children.", ["for", "since", "during"], "since", "Since mở đầu mệnh đề chỉ mốc bắt đầu."),
    ("When the caretaker arrived, the visitors had already ___.", ["leave", "leaving", "left"], "left", "Had already cần quá khứ phân từ của leave."),
    ("If the rain stops, we ___ the chairs outside.", ["will carry", "would have carried", "carried"], "will carry", "Điều kiện tương lai có thể xảy ra dùng if + hiện tại, will + động từ."),
    ("If I ___ your address, I would send you the seeds.", ["know", "knew", "will know"], "knew", "Giả định trái với hiện tại dùng quá khứ đơn trong mệnh đề if."),
    ("The broken tiles ___ by a local builder last week.", ["replaced", "have replacing", "were replaced"], "were replaced", "Gạch là vật nhận tác động. Last week yêu cầu bị động quá khứ."),
    ("We enjoy ___ new paths along the river.", ["exploring", "to explore", "explore"], "exploring", "Enjoy đi với động từ dạng -ing."),
    ("The driver agreed ___ outside the station.", ["waiting", "to wait", "waited"], "to wait", "Agree đi với to + động từ nguyên mẫu."),
    ("Is this the artist ___ painted the blue gate?", ["whose", "which", "who"], "who", "Who làm chủ ngữ và thay cho người nghệ sĩ."),
    ("The cyclist ___ helmet was missing borrowed mine.", ["whose", "whom", "which"], "whose", "Whose diễn tả quan hệ sở hữu với helmet."),
    ("There is very ___ space between the two shelves.", ["few", "little", "many"], "little", "Space với nghĩa khoảng trống là danh từ không đếm được."),
    ("This route is ___ than the one through town.", ["shortest", "as short", "shorter"], "shorter", "Than báo hiệu so sánh hơn."),
    ("You ___ bring a towel. The pool provides one free.", ["mustn't", "don't have to", "can't"], "don't have to", "Khăn đã có sẵn, nên việc mang theo là tùy chọn."),
    ("The box was too wide ___ through the door.", ["to fit", "fitting", "fits"], "to fit", "Cấu trúc too + tính từ + to + động từ."),
    ("The children made the paper boats by ___.", ["them", "their", "themselves"], "themselves", "By themselves có nghĩa là tự làm."),
    ("Could you tell me where ___?", ["does the ferry stop", "the ferry stops", "stops the ferry"], "the ferry stops", "Câu hỏi gián tiếp giữ thứ tự chủ ngữ rồi động từ."),
    ("Despite ___ tired, Nia finished the final page.", ["being", "was", "she is"], "being", "Despite là giới từ, theo sau có thể là động từ dạng -ing."),
    ("My uncle used to ___ letters by hand.", ["wrote", "writing", "write"], "write", "Used to + động từ nguyên mẫu diễn tả thói quen trước đây."),
    ("The parcel hasn't arrived ___, although I ordered it last month.", ["yet", "ever", "still"], "yet", "Yet đứng cuối mệnh đề phủ định và diễn tả điều vẫn đang chờ."),
    ("You left your glasses on ___ kitchen table at home.", ["an", "the", "these"], "the", "Người nói chỉ một chiếc bàn bếp cụ thể trong nhà."),
    ("We saw lightning while we ___ across the bridge.", ["were walking", "have walked", "will walk"], "were walking", "Quá khứ tiếp diễn diễn tả hành động nền khi thấy tia chớp."),
    ("Neither the cakes nor the bread ___ ready to sell yet.", ["are", "have been", "is"], "is", "Trong neither…nor, động từ hòa hợp với bread ở gần nhất."),
    ("Had the gate been locked, we ___ another entrance.", ["will use", "would have used", "would use tomorrow"], "would have used", "Had the gate been locked là đảo ngữ của điều kiện quá khứ trái thực tế."),
]

# Shared ten-option pools. The same option may be selected independently in each field.
GROUPS = [
    ("definition_matching", "Chọn từ phù hợp với định nghĩa.",
     "receipt,ladder,harbour,apron,compass,curtain,helmet,envelope,kettle,blanket",
     [("A paper showing that you have paid for something", "receipt", "biên lai"),
      ("Equipment with rungs that you climb", "ladder", "cái thang"),
      ("A sheltered place where ships can stay", "harbour", "bến cảng"),
      ("Something tied over clothes to protect them while cooking", "apron", "tạp dề"),
      ("An instrument that shows which direction is north", "compass", "la bàn")]),
    ("synonym_matching", "Chọn từ gần nghĩa nhất.",
     "brief,wealthy,calm,accurate,vacant,loyal,rough,eager,fragile,steep",
     [("short in duration", "brief", "ngắn ngủi"), ("rich", "wealthy", "giàu có"),
      ("relaxed and untroubled", "calm", "bình tĩnh"), ("correct and precise", "accurate", "chính xác"),
      ("unoccupied", "vacant", "còn trống")]),
    ("context_choice", "Chọn động từ hoàn thành từng câu.",
     "borrow,seal,whisper,fold,stir,skate,polish,carve,kneel,harvest",
     [("May I ___ your pen? I will give it straight back.", "borrow", "mượn rồi trả lại"),
      ("Use the adhesive strip to ___ the envelope before posting it.", "seal", "dán kín phong bì"),
      ("Please ___ so that we do not wake the baby.", "whisper", "nói thầm"),
      ("___ the sheet in half so that the opposite edges meet.", "fold", "gấp tờ giấy"),
      ("Use a spoon to ___ the soup while it heats.", "stir", "khuấy súp")]),
    ("collocation_matching", "Ghép từ bên trái với danh từ để tạo cụm từ thông dụng.",
     "traffic,attention,permission,effort,temperature,luggage,clothing,furniture,postage,scenery",
     [("heavy ___ on the city roads", "traffic", "heavy traffic là giao thông đông đúc"),
      ("pay ___ to the safety instructions", "attention", "pay attention to là chú ý đến"),
      ("ask for ___ to enter a private building", "permission", "ask for permission là xin phép"),
      ("make an ___ to arrive on time", "effort", "make an effort là cố gắng"),
      ("take a patient's ___ with a thermometer", "temperature", "take a temperature là đo nhiệt độ")]),
    ("definition_matching", "Chọn động từ phù hợp với định nghĩa.",
     "donate,postpone,unpack,apologise,repair,divide,boil,measure,whistle,sweep",
     [("To give something to help a charity", "donate", "quyên góp"),
      ("To arrange for an event to happen later", "postpone", "hoãn lại"),
      ("To take things out of a suitcase after a trip", "unpack", "lấy đồ ra khỏi hành lý"),
      ("To say you are sorry for something you did", "apologise", "xin lỗi"),
      ("To make a broken object work again", "repair", "sửa chữa")]),
]


def stage_core(db, spec, save):
    section = next(s for s in spec["sections"] if s["id"] == "core")
    grammar, vocab = section["parts"]
    if len(GRAMMAR) != grammar["responses"] or len(GROUPS) != vocab["groups"]:
        raise ValueError("Core form does not match v0.9")
    questions = []
    for idx, (prompt, options, answer, reason) in enumerate(GRAMMAR, 1):
        if options.count(answer) != 1 or len(set(options)) != grammar["options_per_question"]:
            raise ValueError(prompt)
        questions.append(dict(id=f"core-g{idx:02}", screen=idx, part="Grammar", question=prompt,
                              options=options, answer=answer, explanation_vi=reason, topic_tag="Aptis Grammar"))
    for idx, (kind, instruction, pool, entries) in enumerate(GROUPS, 1):
        options = pool.split(",")
        if len(set(options)) != vocab["options_per_group"] or len(entries) != vocab["targets_per_group"]:
            raise ValueError(kind)
        # Interleave distractors so target order never discloses the key.
        options = [options[k] for k in (8, 2, 6, 0, 9, 4, 1, 7, 3, 5)]
        for pos, (prompt, answer, reason) in enumerate(entries, 1):
            if answer not in options:
                raise ValueError(prompt)
            questions.append(dict(id=f"core-v{idx}-{pos}", screen=grammar["responses"] + idx, part="Vocabulary",
                                  item_type=kind, instruction=instruction, question=prompt, options=options,
                                  answer=answer, explanation_vi=reason, topic_tag="Aptis Vocabulary"))
    content = {"renderer": "aptis_core_groups", "volume": "Zopalish · Aptis General", "part": "Core",
               "source_provenance": "Bài luyện ngữ pháp và từ vựng do Zopalish biên soạn",
               "format_source": spec["references"]["core"]}
    save(db, ("zopalish-aptis-core-01", "APTIS", "grammar_vocab", "Aptis General · Grammar & Vocabulary",
              "25 câu ngữ pháp và 5 nhóm từ vựng.", section["minutes"], "Luyện tập", "",
              json.dumps(content, ensure_ascii=False), json.dumps(questions, ensure_ascii=False)))
