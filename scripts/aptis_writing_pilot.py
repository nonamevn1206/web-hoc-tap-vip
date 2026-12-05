"""One independently authored writing component for the staging catalog."""
import json

SLUG = "zopalish-aptis-writing-repair-club"
SCENARIO = ("You have joined the Saturday Repair Club. Members meet at the community centre "
            "to help neighbours mend everyday objects. You are planning your first visit.")
PROMPTS = (
    ("What name should we put on your badge?", "Which tool can you bring?",
     "What would you like to repair?", "When can you arrive?", "How will you travel to the centre?"),
    ("The coordinator is matching new members with helpers. Describe something at home that needs "
     "repair and explain what you hope to learn by fixing it.",),
    ("Mai posts: I feel nervous bringing a broken object to strangers. What would make a first visit easier?",
     "Sam posts: Our sign-up list fills quickly. How could we give more neighbours a turn?",
     "Alex posts: Some members want a session for children. Which activity would you suggest, and why?"),
    ("The centre will close on Saturdays for a month. The coordinator suggests meeting on Tuesday "
     "evenings instead. Email a friend in the club about how this change affects you and suggest what you could do together.",
     "Email the coordinator about the same closure. Explain a difficulty the Tuesday schedule could cause "
     "for members, propose an alternative, and ask how members can share their preferences."),
)


def stage_pilot(db, spec, save_form):
    section = next(s for s in spec["sections"] if s["id"] == "writing")
    questions = []
    for part, prompts in zip(section["parts"], PROMPTS, strict=True):
        if len(prompts) != part["responses"]:
            raise ValueError(f"Incorrect response count for {part['id']}")
        for idx, prompt in enumerate(prompts):
            limits = part["word_ranges"][idx] if "word_ranges" in part else [part["min_words"], part["max_words"]]
            questions.append({"id": f"repair-{part['id']}-{idx+1}", "number": part["number"],
                              "question": prompt, "word_range": limits})
    content = {"renderer": "aptis_writing_fields", "prompt": SCENARIO, "volume": "Zopalish · Aptis General",
               "part": "Writing · Parts 1–4", "source_provenance": "Bài luyện viết do Zopalish biên soạn",
               "format_source": spec["references"]["writing"]}
    values = (SLUG, "APTIS", "writing", "Saturday Repair Club · Aptis General Writing",
              "Bốn phần viết về một câu lạc bộ sửa đồ.", section["minutes"], "Luyện tập", "",
              json.dumps(content, ensure_ascii=False), json.dumps(questions, ensure_ascii=False))
    save_form(db, values)
    for slug in ("aptis-official-writing-1", "aptis-official-writing-2"):
        db.execute("""
            INSERT INTO v05_quarantine(source_table,record_id,reason,raw_json,quarantined_at)
            SELECT 'exam_sets',cast(id as text),'Repeated form with inconsistent club scenarios and unsupported official title',
                   json_object('slug',slug),CURRENT_TIMESTAMP FROM exam_sets e
            WHERE slug=? AND NOT EXISTS (SELECT 1 FROM v05_quarantine q
                WHERE q.source_table='exam_sets' AND q.record_id=cast(e.id as text))
        """, (slug,))
