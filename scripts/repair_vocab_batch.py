"""Build verified Vietnamese meaning overlay DB (data/vocab_vi_overlay.sqlite) for missing/identical vocab entries."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
CURRICULUM_DB = ROOT / ".cache" / "v09" / "curriculum.db"
OVERLAY_DB = ROOT / "data" / "vocab_vi_overlay.sqlite"

# Verified human-curated sense-aligned Vietnamese meanings for actual missing/identical rows in curriculum.db
VERIFIED_REPAIRS = [
    (3093, "acidify", "verb", "B2", "axit hóa, làm cho có tính axit", "/əˈsɪdɪfaɪ/", "/əˈsɪdɪfaɪ/", "acidify soil / ocean water", "Excess carbon dioxide can slowly acidify ocean surface waters."),
    (3094, "arrest", "verb/noun", "B1", "bắt giữ; sự bắt giữ; ngăn chặn", "/əˈrest/", "/əˈrest/", "under arrest / cardiac arrest", "Police officers made an arrest near the harbor warehouse."),
    (3100, "applicant", "noun", "B2", "ứng viên, người nộp đơn", "/ˈæplɪkənt/", "/ˈæplɪkənt/", "job applicant / successful applicant", "Every applicant must submit a portfolio before Friday."),
    (3105, "accomplishing", "verb", "B1", "đang hoàn thành, đạt được", "/əˈkʌmplɪʃɪŋ/", "/əˈkʌmplɪʃɪŋ/", "accomplishing a goal", "She felt proud of accomplishing the marathon in under four hours."),
    (3111, "apparently", "adverb", "A2", "hình như, có vẻ như, rõ ràng là", "/əˈpærəntli/", "/əˈperəntli/", "apparently simple", "Apparently, the express train was delayed by heavy fog."),
    (3112, "agonizing", "adjective", "B2", "đau đớn dữ dội, dằn vặt", "/ˈæɡənaɪzɪŋ/", "/ˈæɡənaɪzɪŋ/", "an agonizing choice", "Choosing between two equally qualified finalists was an agonizing decision."),
    (3113, "admirably", "adverb", "C2", "một cách đáng ngưỡng mộ, xuất sắc", "/ˈædmərəbli/", "/ˈædmərəbli/", "perform admirably", "The student team handled the live Q&A admirably."),
    (3114, "appetizing", "adjective", "C2", "ngon miệng, hấp dẫn (món ăn)", "/ˈæpɪtaɪzɪŋ/", "/ˈæpɪtaɪzɪŋ/", "an appetizing aroma", "Fresh herbs gave the soup an appetizing aroma."),
    (3115, "admissibility", "noun", "C2", "tính hợp lệ, khả năng được chấp nhận", "/ədˌmɪsəˈbɪləti/", "/ədˌmɪsəˈbɪləti/", "admissibility of evidence", "The committee reviewed the admissibility of the submitted records."),
    (3116, "advantages", "noun", "A2", "những lợi thế, ưu điểm", "/ədˈvɑːntɪdʒɪz/", "/ədˈvæntɪdʒɪz/", "clear advantages", "Solar rooftops offer both financial and environmental advantages."),
    (3126, "arresting", "adjective/verb", "B1", "gây chú ý mạnh mẽ, ấn tượng; đang bắt giữ", "/əˈrestɪŋ/", "/əˈrestɪŋ/", "an arresting photograph", "The exhibition opened with an arresting black-and-white portrait."),
    (3127, "alkalinity", "noun", "C2", "độ kiềm", "/ˌælkəˈlɪnəti/", "/ˌælkəˈlɪnəti/", "soil alkalinity", "Gardeners test soil alkalinity before planting blueberries."),
    (3138, "adding", "verb", "A1", "đang thêm vào, cộng thêm", "/ˈædɪŋ/", "/ˈædɪŋ/", "adding sugar / adding notes", "Try adding a short example after your topic sentence."),
    (3173, "animals", "noun", "A1", "các loài động vật", "/ˈænɪməlz/", "/ˈænɪməlz/", "wild animals / farm animals", "Children learn to care for farm animals in Grade 2."),
    (3697, "arrives", "verb", "A1", "đến nơi (ngôi thứ 3 số ít)", "/əˈraɪvz/", "/əˈraɪvz/", "train arrives at", "The morning ferry arrives at Platform 2 at 7:30."),
    (3867, "actions", "noun", "A1", "các hành động, việc làm", "/ˈækʃənz/", "/ˈækʃənz/", "everyday actions", "Small daily actions can cut household electricity waste."),
    (3869, "aging", "noun/adjective", "A1", "sự lão hóa; đang già đi", "/ˈeɪdʒɪŋ/", "/ˈeɪdʒɪŋ/", "aging population", "Accessible pavements support an aging urban population."),
    (3889, "americans", "noun", "A1", "người Mỹ (số nhiều)", "/əˈmerɪkənz/", "/əˈmerɪkənz/", "North Americans", "Many Americans commute to work by train or car."),
    (4189, "airplanes", "noun", "A1", "những chiếc máy bay", "/ˈeəpleɪnz/", "/ˈerpleɪnz/", "passenger airplanes", "Modern passenger airplanes use lighter composite wings."),
    (4285, "agreed", "adjective/verb", "A1", "đã đồng ý, nhất trí", "/əˈɡriːd/", "/əˈɡriːd/", "agreed schedule", "Both teams met at the agreed time on Monday morning."),
    (4307, "americanize", "verb", "A1", "Mỹ hóa (theo phong cách Mỹ)", "/əˈmerɪkənaɪz/", "/əˈmerɪkənaɪz/", "americanize spelling", "Some editors americanize British spelling for US readers."),
    (4310, "answering", "verb", "A1", "đang trả lời, giải đáp", "/ˈɑːnsərɪŋ/", "/ˈænsərɪŋ/", "answering emails", "She spent the morning answering customer inquiries."),
    (4416, "antibody", "noun", "A1", "kháng thể", "/ˈæntɪbɒdi/", "/ˈæntɪbɑːdi/", "produce an antibody", "The immune system produces an antibody to fight infection."),
    (4480, "antibodies", "noun", "A1", "các kháng thể", "/ˈæntɪbɒdiz/", "/ˈæntɪbɑːdiz/", "protective antibodies", "Blood tests measure protective antibodies after vaccination."),
    (4528, "adds", "verb", "A1", "thêm vào, cộng thêm", "/ædz/", "/ædz/", "adds value", "A clear diagram adds clarity to a scientific report."),
    (4958, "added", "verb", "A1", "đã thêm vào", "/ˈædɪd/", "/ˈædɪd/", "added sugar", "The baker added a pinch of salt to the dough."),
    (5122, "albums", "noun", "A1", "các tập ảnh / đĩa nhạc", "/ˈælbəmz/", "/ˈælbəmz/", "photo albums", "My grandparents kept family photographs in thick albums."),
    (5506, "activities", "noun", "A1", "các hoạt động", "/ækˈtɪvətiz/", "/ækˈtɪvətiz/", "outdoor activities", "Weekend outdoor activities help students relax after exams."),
    (6419, "arts", "noun", "A1", "nghệ thuật, các môn nghệ thuật", "/ɑːts/", "/ɑːrts/", "visual arts / liberal arts", "The community centre hosts music and visual arts classes."),
    (6926, "apples", "noun", "A1", "những quả táo", "/ˈæpəlz/", "/ˈæpəlz/", "fresh apples", "We bought six crisp apples at the farmers' market."),
    # Identical headword=meaning scientific terms repaired with clear Vietnamese definitions
    (27084, "carborundum", "noun", "C2", "hợp chất silic cacbua (vật liệu mài siêu cứng)", "/ˌkɑːbəˈrʌndəm/", "/ˌkɑːrbəˈrʌndəm/", "carborundum grit", "Carborundum powder is used to polish stone and metal."),
    (34000, "cutin", "noun", "C2", "chất sáp cutin (lớp màng chống thấm trên lá cây)", "/ˈkjuːtɪn/", "/ˈkjuːtɪn/", "plant cutin layer", "Cutin forms a protective waxy barrier on plant leaves."),
    (50178, "hemoglobin", "noun", "C1", "huyết sắc tố (protein vận chuyển oxy trong hồng cầu)", "/ˌhiːməˈɡləʊbɪn/", "/ˌhiːməˈɡloʊbɪn/", "blood hemoglobin level", "Hemoglobin carries oxygen from the lungs to body tissues."),
    (59025, "fibroin", "noun", "C2", "protein sợi tơ tằm (fibroin)", "/ˈfaɪbrəʊɪn/", "/ˈfaɪbroʊɪn/", "silk fibroin", "Natural silk threads consist largely of structural fibroin."),
    (66862, "keratin", "noun", "C1", "chất sừng keratin (cấu tạo tóc, móng và da)", "/ˈkerətɪn/", "/ˈkerətɪn/", "keratin protein", "Human hair and fingernails are composed mostly of keratin."),
    (92808, "papain", "noun", "C2", "enzyme papain (chiết xuất từ nhựa đu đủ giúp phân giải đạm)", "/pəˈpeɪɪn/", "/pəˈpeɪɪn/", "papain enzyme", "Papain from unripe papaya breaks down proteins in food."),
    (118093, "peptone", "noun", "C2", "pepton (chuỗi axit amin hòa tan từ thủy phân protein)", "/ˈpeptəʊn/", "/ˈpeptəʊn/", "peptone medium", "Microbiologists use peptone broth to nourish cultured bacteria."),
]


def main():
    with closing(sqlite3.connect(CURRICULUM_DB.as_uri() + "?mode=ro", uri=True)) as src, closing(
        sqlite3.connect(OVERLAY_DB)
    ) as dst:
        dst.execute(
            """
            CREATE TABLE IF NOT EXISTS vocab_vi_repairs (
                vocab_id INTEGER PRIMARY KEY,
                word TEXT NOT NULL,
                pos TEXT NOT NULL,
                cefr TEXT NOT NULL,
                meaning_vi TEXT NOT NULL,
                ipa_uk TEXT DEFAULT '',
                ipa_us TEXT DEFAULT '',
                collocations_vi TEXT DEFAULT '',
                example_en TEXT DEFAULT '',
                provenance TEXT NOT NULL,
                verified INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        dst.execute("CREATE INDEX IF NOT EXISTS idx_vocab_vi_word ON vocab_vi_repairs(lower(word))")
        verified_rows = 0
        for vid, word, pos, cefr, mvi, iuk, ius, coll, ex in VERIFIED_REPAIRS:
            row = src.execute("SELECT word FROM vocab WHERE id=?", (vid,)).fetchone()
            assert row is not None and row[0].strip().lower() == word.lower(), f"Mismatch on vocab id={vid}: {row}"
            dst.execute(
                """
                INSERT INTO vocab_vi_repairs
                (vocab_id, word, pos, cefr, meaning_vi, ipa_uk, ipa_us, collocations_vi, example_en, provenance, verified)
                VALUES (?,?,?,?,?,?,?,?,?,?,1)
                ON CONFLICT(vocab_id) DO UPDATE SET
                    meaning_vi=excluded.meaning_vi, pos=excluded.pos, ipa_uk=excluded.ipa_uk,
                    ipa_us=excluded.ipa_us, collocations_vi=excluded.collocations_vi, example_en=excluded.example_en
                """,
                (vid, word, pos, cefr, mvi, iuk, ius, coll, ex, "zopalish_verified_batch_01"),
            )
            verified_rows += 1
        dst.commit()
        print(json.dumps({"overlay_db": str(OVERLAY_DB), "verified_repairs": verified_rows, "integrity": dst.execute("PRAGMA integrity_check;").fetchone()[0]}))


if __name__ == "__main__":
    main()
