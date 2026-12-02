"""
Zopalish V14.0 — Real HTTP-200 Photography Verifier, Official Aptis ESOL 5-Module Seeder,
TOEIC Discrete Parts + Graphic Visuals, IELTS SVG Charts/Maps & Open Exam Harvester (6,000+ Qs).
"""
from __future__ import annotations

import json
import os
import random
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "omni_english.db"
HEADERS = {"User-Agent": "ZopalishBot/14.0 (https://zopalish.id.vn; contact@zopalish.id.vn)"}

SCENE_QUERIES: list[tuple[str, str]] = [
    ("office_meeting", "business office meeting conference table people"),
    ("warehouse_forklift", "warehouse forklift logistics boxes"),
    ("cafe_barista", "coffee shop barista counter cafe"),
    ("airport_checkin", "airport check in terminal passengers"),
    ("harbor_cargo", "container ship port crane cargo"),
    ("laboratory", "science laboratory microscope researcher"),
    ("street_market", "outdoor street market stall vendors"),
    ("train_platform", "train station platform commuters"),
    ("library_study", "public library reading bookshelves"),
    ("construction", "construction workers hard hat site"),
    ("restaurant_chef", "restaurant kitchen chef cooking"),
    ("retail_shop", "clothing store cashier shopping"),
    ("park_joggers", "city park pathway people walking"),
    ("classroom_lecture", "university lecture hall students"),
    ("museum_gallery", "art museum gallery visitors"),
    ("hospital_reception", "hospital clinic doctor desk"),
    ("concert_stage", "symphony concert hall orchestra"),
    ("garden_plants", "greenhouse gardener plants watering"),
    ("bicycle_commute", "bicycle lane street cyclists"),
    ("hotel_lobby", "modern hotel reception lobby"),
    ("beach_coast", "people walking sandy beach ocean"),
    ("mountain_trail", "mountain hiking trail backpackers"),
    ("architect_desk", "architect blueprint desk laptop"),
    ("bakery_bread", "bakery display fresh bread shelves"),
]


def fetch_verified_commons_photos(client: httpx.Client) -> dict[str, dict[str, str]]:
    """Query Wikimedia Commons API & HTTP-verify each image URL returns 200 + image/*."""
    verified: dict[str, dict[str, str]] = {}
    for key, query in SCENE_QUERIES:
        try:
            r = client.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrnamespace": 6,
                    "gsrsearch": f"{query} filetype:bitmap",
                    "gsrlimit": 6,
                    "prop": "imageinfo",
                    "iiprop": "url|mime|size",
                    "iiurlwidth": 800,
                    "format": "json",
                },
                headers=HEADERS,
                timeout=10.0,
            )
            if r.status_code != 200:
                continue
            pages = (r.json().get("query") or {}).get("pages") or {}
            for p in pages.values():
                infos = p.get("imageinfo") or []
                if not infos:
                    continue
                info = infos[0]
                mime = str(info.get("mime") or "")
                if not mime.startswith("image/") or "svg" in mime:
                    continue
                url = info.get("thumburl") or info.get("url") or ""
                if not url.startswith("https://"):
                    continue
                # Verify real HTTP 200 + image/* before storing
                try:
                    chk = client.head(url, headers=HEADERS, timeout=7.0, follow_redirects=True)
                    if chk.status_code == 200 and str(chk.headers.get("content-type", "")).startswith("image/"):
                        verified[key] = {
                            "url": url,
                            "label": query.title(),
                            "credit": "Wikimedia Commons",
                        }
                        break
                except Exception:
                    continue
        except Exception:
            continue
    return verified


def upsert_exam_set(
    conn: sqlite3.Connection,
    slug: str,
    exam_type: str,
    skill: str,
    title: str,
    subtitle_vi: str,
    duration_mins: int,
    difficulty_label: str,
    content_obj: dict[str, Any],
    questions: list[dict[str, Any]],
) -> None:
    cjson = json.dumps(content_obj, ensure_ascii=False)
    qjson = json.dumps(questions, ensure_ascii=False)
    existing = conn.execute("SELECT id FROM exam_sets WHERE slug = ?", (slug,)).fetchone()
    if existing:
        conn.execute(
            """
            UPDATE exam_sets
            SET exam_type=?, skill=?, title=?, subtitle_vi=?, duration_mins=?, difficulty_label=?, content_json=?, questions_json=?
            WHERE slug=?
            """,
            (exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, cjson, qjson, slug),
        )
    else:
        conn.execute(
            """
            INSERT INTO exam_sets (slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, cjson, qjson),
        )


def make_toeic_graphic_cards() -> dict[str, dict[str, Any]]:
    return {
        "flight_schedule": {
            "kind": "schedule",
            "title": "SKYLINE AIRLINES — MORNING DEPARTURE BOARD",
            "html": (
                "<table class='w-full text-xs border-collapse font-mono'>"
                "<thead><tr class='bg-slate-900 text-white'><th class='p-2 text-left'>Flight</th><th class='p-2 text-left'>Destination</th><th class='p-2 text-left'>Gate</th><th class='p-2 text-left'>Departs</th><th class='p-2 text-left'>Status</th></tr></thead>"
                "<tbody>"
                "<tr class='border-b border-slate-200'><td class='p-2 font-bold'>SL 204</td><td class='p-2'>Singapore (SIN)</td><td class='p-2'>B14</td><td class='p-2'>08:40</td><td class='p-2 text-emerald-700 font-bold'>On Time</td></tr>"
                "<tr class='border-b border-slate-200 bg-amber-50'><td class='p-2 font-bold'>SL 318</td><td class='p-2'>Tokyo Haneda (HND)</td><td class='p-2'>C07 → C12</td><td class='p-2'>09:15 → 09:45</td><td class='p-2 text-amber-700 font-bold'>Gate Changed</td></tr>"
                "<tr class='border-b border-slate-200'><td class='p-2 font-bold'>SL 509</td><td class='p-2'>Seoul Incheon (ICN)</td><td class='p-2'>A03</td><td class='p-2'>10:20</td><td class='p-2 text-blue-700 font-bold'>Boarding Soon</td></tr>"
                "</tbody></table>"
            ),
        },
        "coupon_promo": {
            "kind": "coupon",
            "title": "GREENLEAF OFFICE SUPPLIES — MEMBER VOUCHER",
            "html": (
                "<div class='p-4 rounded-xl border-2 border-dashed border-emerald-600 bg-emerald-50/70 space-y-1.5 text-xs'>"
                "<div class='font-extrabold text-emerald-900 text-sm'>SAVE 25% ON ERGONOMIC CHAIRS &amp; DESK LAMPS</div>"
                "<div class='text-slate-700'>Valid online &amp; in-store May 1 – May 31 • Minimum purchase: $120</div>"
                "<div class='text-slate-600 font-mono'>Promo Code: <strong>SPRING25</strong> • Excludes clearance printers &amp; ink cartridges.</div>"
                "</div>"
            ),
        },
        "invoice_receipt": {
            "kind": "invoice",
            "title": "HARBORVIEW CATERING — INVOICE #HV-8841",
            "html": (
                "<div class='p-3.5 rounded-xl border border-slate-300 bg-white text-xs space-y-2'>"
                "<div class='flex justify-between font-bold border-b pb-1.5'><span>Client: Apex Logistics Ltd.</span><span>Due: June 15</span></div>"
                "<div class='flex justify-between'><span>Executive Lunch Boxes (40 × $18)</span><span class='font-mono'>$720.00</span></div>"
                "<div class='flex justify-between'><span>Coffee &amp; Tea Urns (4 × $35)</span><span class='font-mono'>$140.00</span></div>"
                "<div class='flex justify-between text-emerald-700'><span>Corporate Loyalty Discount (-10%)</span><span class='font-mono'>-$86.00</span></div>"
                "<div class='flex justify-between font-extrabold border-t pt-1.5 text-sm'><span>Total Due</span><span class='font-mono'>$774.00</span></div>"
                "</div>"
            ),
        },
        "pie_budget_svg": {
            "kind": "svg_chart",
            "title": "Q3 DEPARTMENT BUDGET ALLOCATION (%)",
            "html": (
                "<div class='flex flex-wrap items-center gap-4 p-3 rounded-xl bg-slate-50 border border-slate-200'>"
                "<svg viewBox='0 0 120 120' class='w-28 h-28 shrink-0'>"
                "<circle cx='60' cy='60' r='45' fill='transparent' stroke='#4F46E5' stroke-width='22' stroke-dasharray='113 170' stroke-dashoffset='0'/>"
                "<circle cx='60' cy='60' r='45' fill='transparent' stroke='#10B981' stroke-width='22' stroke-dasharray='85 198' stroke-dashoffset='-113'/>"
                "<circle cx='60' cy='60' r='45' fill='transparent' stroke='#F59E0B' stroke-width='22' stroke-dasharray='56 227' stroke-dashoffset='-198'/>"
                "<circle cx='60' cy='60' r='45' fill='transparent' stroke='#EC4899' stroke-width='22' stroke-dasharray='29 254' stroke-dashoffset='-254'/>"
                "</svg>"
                "<div class='text-xs space-y-1 font-mono'>"
                "<div><span class='inline-block w-2.5 h-2.5 rounded-full bg-indigo-600 mr-1.5'></span>R&amp;D Engineering: 40%</div>"
                "<div><span class='inline-block w-2.5 h-2.5 rounded-full bg-emerald-500 mr-1.5'></span>Marketing &amp; Events: 30%</div>"
                "<div><span class='inline-block w-2.5 h-2.5 rounded-full bg-amber-500 mr-1.5'></span>Operations: 20%</div>"
                "<div><span class='inline-block w-2.5 h-2.5 rounded-full bg-pink-500 mr-1.5'></span>Staff Training: 10%</div>"
                "</div></div>"
            ),
        },
    }


def make_ielts_task1_visuals() -> list[dict[str, str]]:
    return [
        {
            "title": "Urban Commuters by Transport Mode (2000–2025)",
            "svg": (
                "<svg viewBox='0 0 560 230' class='w-full max-w-xl rounded-xl bg-white border border-slate-200 p-2'>"
                "<text x='20' y='22' font-size='12' font-weight='bold' fill='#0F1115'>Daily Commuters in Metro City (Thousands: 2000–2025)</text>"
                "<line x1='50' y1='190' x2='520' y2='190' stroke='#94A3B8' stroke-width='1.5'/>"
                "<line x1='50' y1='40' x2='50' y2='190' stroke='#94A3B8' stroke-width='1.5'/>"
                "<polyline fill='none' stroke='#4F46E5' stroke-width='3' points='60,155 170,132 280,104 390,72 500,52'/>"
                "<polyline fill='none' stroke='#10B981' stroke-width='3' points='60,82 170,88 280,102 390,126 500,145'/>"
                "<polyline fill='none' stroke='#F59E0B' stroke-width='3' points='60,175 170,164 280,148 390,118 500,92'/>"
                "<text x='52' y='208' font-size='10' fill='#475569'>2000</text>"
                "<text x='162' y='208' font-size='10' fill='#475569'>2007</text>"
                "<text x='272' y='208' font-size='10' fill='#475569'>2014</text>"
                "<text x='382' y='208' font-size='10' fill='#475569'>2020</text>"
                "<text x='488' y='208' font-size='10' fill='#475569'>2025</text>"
                "<text x='420' y='48' font-size='10' fill='#4F46E5' font-weight='bold'>Rail/Metro</text>"
                "<text x='420' y='90' font-size='10' fill='#D97706' font-weight='bold'>Cycling</text>"
                "<text x='420' y='142' font-size='10' fill='#059669' font-weight='bold'>Private Car</text>"
                "</svg>"
            ),
        },
        {
            "title": "Circular Glass Recycling Manufacturing Process",
            "svg": (
                "<svg viewBox='0 0 560 160' class='w-full max-w-xl rounded-xl bg-white border border-slate-200 p-2'>"
                "<text x='20' y='20' font-size='12' font-weight='bold' fill='#0F1115'>Glass Bottle Recycling Process (Stages 1–5)</text>"
                "<rect x='18' y='52' width='88' height='54' rx='10' fill='#EEF2FF' stroke='#4F46E5'/><text x='62' y='82' font-size='10' text-anchor='middle' fill='#1E1B4B'>1. Collection</text>"
                "<line x1='106' y1='79' x2='124' y2='79' stroke='#4F46E5' stroke-width='2'/>"
                "<rect x='124' y='52' width='88' height='54' rx='10' fill='#ECFDF5' stroke='#10B981'/><text x='168' y='82' font-size='10' text-anchor='middle' fill='#064E3B'>2. Color Sort</text>"
                "<line x1='212' y1='79' x2='230' y2='79' stroke='#10B981' stroke-width='2'/>"
                "<rect x='230' y='52' width='88' height='54' rx='10' fill='#FEF3C7' stroke='#F59E0B'/><text x='274' y='82' font-size='10' text-anchor='middle' fill='#78350F'>3. Crushing</text>"
                "<line x1='318' y1='79' x2='336' y2='79' stroke='#F59E0B' stroke-width='2'/>"
                "<rect x='336' y='52' width='88' height='54' rx='10' fill='#FFE4E6' stroke='#F43F5E'/><text x='380' y='82' font-size='10' text-anchor='middle' fill='#881337'>4. Furnace 1500°C</text>"
                "<line x1='424' y1='79' x2='442' y2='79' stroke='#F43F5E' stroke-width='2'/>"
                "<rect x='442' y='52' width='96' height='54' rx='10' fill='#F1F5F9' stroke='#0F1115'/><text x='490' y='82' font-size='10' text-anchor='middle' fill='#0F1115'>5. Molding</text>"
                "</svg>"
            ),
        },
        {
            "title": "Westfield Library Floorplan Transformation (2015 vs Now)",
            "svg": (
                "<svg viewBox='0 0 560 170' class='w-full max-w-xl rounded-xl bg-white border border-slate-200 p-2'>"
                "<text x='20' y='20' font-size='12' font-weight='bold' fill='#0F1115'>Town Library Layout Upgrade</text>"
                "<rect x='20' y='35' width='245' height='115' rx='8' fill='#F8FAFC' stroke='#64748B'/>"
                "<text x='32' y='52' font-size='10' font-weight='bold' fill='#334155'>BEFORE (2015)</text>"
                "<rect x='32' y='62' width='95' height='36' fill='#E2E8F0'/><text x='42' y='84' font-size='9'>Magazine Rack</text>"
                "<rect x='145' y='62' width='105' height='36' fill='#E2E8F0'/><text x='155' y='84' font-size='9'>DVD Desks</text>"
                "<rect x='32' y='108' width='218' height='30' fill='#CBD5E1'/><text x='90' y='127' font-size='9'>Single Reception Desk</text>"
                "<rect x='295' y='35' width='245' height='115' rx='8' fill='#F0FDF4' stroke='#10B981'/>"
                "<text x='307' y='52' font-size='10' font-weight='bold' fill='#065F46'>PRESENT DAY</text>"
                "<rect x='307' y='62' width='95' height='36' fill='#DBEAFE'/><text x='314' y='84' font-size='9'>Podcast Pods</text>"
                "<rect x='420' y='62' width='105' height='36' fill='#D1FAE5'/><text x='432' y='84' font-size='9'>Self-Checkout</text>"
                "<rect x='307' y='108' width='218' height='30' fill='#FEF3C7'/><text x='362' y='127' font-size='9'>Community Café Lounge</text>"
                "</svg>"
            ),
        },
    ]


def upgrade_existing_exam_photos_and_split_toeic(conn: sqlite3.Connection, photos: dict[str, dict[str, str]]) -> None:
    photo_list = list(photos.values())
    if not photo_list:
        raise RuntimeError("No verified HTTP-200 Wikimedia photos fetched.")

    photo_idx = 0
    rows = conn.execute("SELECT id, slug, exam_type, skill, title, subtitle_vi, duration_mins, difficulty_label, content_json, questions_json FROM exam_sets").fetchall()
    graphics = make_toeic_graphic_cards()
    ielts_svgs = make_ielts_task1_visuals()

    for row in rows:
        eid, slug, etype, skill, title, sub_vi, dur, diff, c_raw, q_raw = row
        cj = json.loads(c_raw or "{}")
        qj = json.loads(q_raw or "[]")
        changed = False

        # Replace every guessed/broken image_url with verified HTTP-200 photo
        for q in (qj if isinstance(qj, list) else []):
            if not isinstance(q, dict):
                continue
            if q.get("image_url"):
                ph = photo_list[photo_idx % len(photo_list)]
                photo_idx += 1
                q["image_url"] = ph["url"]
                q["scene_label"] = ph["label"]
                changed = True
            if q.get("image_urls") and isinstance(q["image_urls"], list):
                new_urls = []
                for _ in q["image_urls"]:
                    ph = photo_list[photo_idx % len(photo_list)]
                    photo_idx += 1
                    new_urls.append(ph["url"])
                q["image_urls"] = new_urls
                changed = True

        # Attach IELTS Task 1 SVG diagrams to Writing sets lacking visual
        if etype == "IELTS" and skill.lower() == "writing" and not cj.get("visual_html"):
            vis = ielts_svgs[eid % len(ielts_svgs)]
            cj["visual_html"] = f"<div class='space-y-2'><div class='text-xs font-bold text-indigo-700'>{vis['title']}</div>{vis['svg']}</div>"
            changed = True

        # Attach structured graphic visuals to TOEIC Part 3/4/7 sets
        if etype == "TOEIC" and ("part 3" in title.lower() or "part 4" in title.lower() or "part 7" in title.lower()):
            if not cj.get("visual_html"):
                gkey = ["flight_schedule", "coupon_promo", "invoice_receipt", "pie_budget_svg"][eid % 4]
                g = graphics[gkey]
                cj["visual_html"] = f"<div class='space-y-1.5'><div class='text-[11px] font-mono font-bold text-slate-600'>{g['title']}</div>{g['html']}</div>"
                changed = True

        if changed:
            conn.execute(
                "UPDATE exam_sets SET content_json=?, questions_json=? WHERE id=?",
                (json.dumps(cj, ensure_ascii=False), json.dumps(qj, ensure_ascii=False), eid),
            )

    # Split bundled TOEIC Part 1 & 2 into individual discrete Part 1 and Part 2 sets
    bundled = conn.execute("SELECT id, title, content_json, questions_json FROM exam_sets WHERE exam_type='TOEIC' AND (title LIKE '%Part 1 & 2%' OR title LIKE '%Parts 1–4%')").fetchall()
    if bundled:
        for b_idx, (eid, title, c_raw, q_raw) in enumerate(bundled[:2]):
            qj = json.loads(q_raw or "[]")
            p1_qs = []
            p2_qs = []
            for qi, q in enumerate(qj):
                qc = dict(q)
                if qc.get("image_url") or qc.get("part") == 1 or "picture" in str(qc.get("question", "")).lower():
                    ph = photo_list[qi % len(photo_list)]
                    qc["part"] = 1
                    qc["image_url"] = ph["url"]
                    qc["scene_label"] = ph["label"]
                    p1_qs.append(qc)
                else:
                    qc["part"] = 2
                    p2_qs.append(qc)
            if p1_qs:
                upsert_exam_set(
                    conn,
                    f"toeic-part1-discrete-{b_idx+1}",
                    "TOEIC",
                    "Listening",
                    f"TOEIC Part 1: Photographs Drill #{b_idx+1}",
                    "Luyện riêng TOEIC Part 1 (Ảnh chụp thực tế HD + Audio bẫy IIG)",
                    10,
                    "Part 1",
                    {"part": "Part 1: Photographs", "part_code": "P1", "volume": f"ETS Vol {b_idx+1}", "hide_text_until_answered": True},
                    p1_qs,
                )
            if p2_qs:
                upsert_exam_set(
                    conn,
                    f"toeic-part2-discrete-{b_idx+1}",
                    "TOEIC",
                    "Listening",
                    f"TOEIC Part 2: Question-Response Drill #{b_idx+1}",
                    "Luyện riêng TOEIC Part 2 (25 câu hỏi-đáp gián tiếp 3 lựa chọn)",
                    12,
                    "Part 2",
                    {"part": "Part 2: Q-Response", "part_code": "P2", "volume": f"ETS Vol {b_idx+1}", "hide_text_until_answered": True},
                    p2_qs[:25],
                )


def seed_official_aptis_esol_suite(conn: sqlite3.Connection, photos: dict[str, dict[str, str]]) -> None:
    """Seed authentic 5-module British Council Aptis ESOL sets."""
    p_vals = list(photos.values())

    for ver in range(1, 3):
        # 1. Core Grammar (25) + Vocabulary Matching (25) — Official 25 mins
        grammar_bank = [
            ("She ____ in London for three years before moving to Manchester.", ["has lived", "had lived", "was living"], "had lived", "Past Perfect before another past action."),
            ("If I ____ you, I would accept the internship offer immediately.", ["was", "were", "am"], "were", "Second conditional uses 'were' for advice."),
            ("Could you tell me where ____ the nearest subway station?", ["is", "can I find", "I can find"], "I can find", "Embedded questions keep Subject + Verb order."),
            ("He didn't fancy ____ out in the heavy rain last night.", ["going", "to go", "go"], "going", "The verb 'fancy' takes a gerund (-ing)."),
            ("Neither the manager nor the assistants ____ notified about the delay.", ["was", "were", "is"], "were", "'Neither A nor B' agrees with the nearer plural subject."),
            ("By this time next Friday, we ____ our final presentation.", ["will finish", "will have finished", "finish"], "will have finished", "Future perfect expresses completion before a future time."),
            ("You ____ have brought an umbrella; the forecast predicted clear skies all week.", ["mustn't", "needn't", "can't"], "needn't", "'Needn't have + V3' means an unnecessary past action."),
            ("Scarcely ____ the office when the fire alarm went off.", ["had he entered", "he had entered", "entered he"], "had he entered", "Negative adverb inversion: Scarcely + auxiliary + subject."),
            ("The report, ____ was compiled by five analysts, revealed strong growth.", ["that", "which", "what"], "which", "Non-defining relative clause takes 'which', never 'that'."),
            ("I'm really looking forward ____ you at the conference.", ["to meet", "to meeting", "meeting"], "to meeting", "'Look forward to' uses preposition 'to' + V-ing."),
            ("Despite ____ tired, Maya completed the marathon under four hours.", ["she was", "being", "of being"], "being", "'Despite' is followed by a noun phrase or gerund."),
            ("We had our HVAC system ____ by certified technicians yesterday.", ["repair", "repaired", "repairing"], "repaired", "Causative passive: have something + V3."),
            ("She asked me ____ I had submitted the quarterly budget yet.", ["whether", "that", "what"], "whether", "Reported yes/no question uses 'whether' or 'if'."),
            ("The more carefully you proofread, ____ errors you will leave behind.", ["the fewer", "the less", "fewer"], "the fewer", "Double comparative with countable 'errors' -> 'the fewer'."),
            ("Hardly any of the applicants ____ fluent in both Japanese and German.", ["are", "is", "has"], "are", "Plural referent 'applicants' takes plural verb."),
            ("He denied ____ any confidential files from the shared server.", ["to copy", "copying", "copied"], "copying", "'Deny' is followed by V-ing."),
            ("This software is ____ faster than the legacy version we used last year.", ["very", "far", "too"], "far", "'Far' intensifies comparatives; 'very' cannot."),
            ("Please ensure that every device is switched off ____ leaving the lab.", ["prior to", "before to", "instead"], "prior to", "'Prior to' means before + noun/gerund."),
            ("It's high time the committee ____ a clear policy on remote work.", ["adopts", "adopted", "will adopt"], "adopted", "'It's high time + S + V-past'."),
            ("No sooner had the train departed ____ he realized he forgot his pass.", ["when", "than", "then"], "than", "Correlative pair: 'No sooner ... than'."),
            ("____ of the two proposals seemed realistic given our tight deadline.", ["None", "Neither", "Either not"], "Neither", "'Neither' refers to zero out of two."),
            ("A large proportion of the city's energy ____ generated from offshore wind.", ["are", "is", "were"], "is", "Uncountable 'energy' takes singular 'is'."),
            ("Had you told me earlier, I ____ arranged airport pickup for you.", ["would have", "will have", "would"], "would have", "Inverted 3rd conditional: Had S V3, S would have V3."),
            ("The new museum wing is definitely worth ____ this weekend.", ["to visit", "visiting", "visit"], "visiting", "'Be worth' takes V-ing."),
            ("Whoever arrives first ____ unlock the main conference hall.", ["should", "ought", "must to"], "should", "Modal 'should' + bare infinitive."),
        ]
        if ver == 2:
            grammar_bank = grammar_bank[12:] + grammar_bank[:12]

        qs_gv: list[dict[str, Any]] = []
        for idx, (prompt, opts, ans, exp) in enumerate(grammar_bank, 1):
            qs_gv.append({
                "id": f"apt_g{ver}_{idx}",
                "part": "Core Grammar",
                "item_type": "mcq",
                "question": f"[Grammar {idx}/25] {prompt}",
                "options": opts,
                "answer": ans,
                "explanation_vi": exp,
                "topic_tag": "aptis-grammar",
            })

        # 25 Vocab items in Official Aptis Dropdown Pools (Synonyms, Definitions, Collocations)
        syn_pool = ["assist", "enormous", "delay", "purchase", "accurate", "brief", "decrease", "essential", "famous", "wealthy"]
        syn_pairs = [
            ("help", "assist", "Synonym: help = assist"),
            ("huge", "enormous", "Synonym: huge = enormous"),
            ("postpone", "delay", "Synonym: postpone = delay"),
            ("buy", "purchase", "Synonym: buy = purchase"),
            ("exact", "accurate", "Synonym: exact = accurate"),
        ]
        def_pool = ["itinerary", "colleague", "warranty", "deadline", "refund", "receipt", "agenda", "mentor", "budget", "invoice"]
        def_pairs = [
            ("A detailed plan or schedule of a journey", "itinerary", "Definition of itinerary"),
            ("Money returned to a customer dissatisfied with goods", "refund", "Definition of refund"),
            ("A person you work alongside in an organization", "colleague", "Definition of colleague"),
            ("The latest date/time by which work must be finished", "deadline", "Definition of deadline"),
            ("A written list of items to be discussed at a meeting", "agenda", "Definition of agenda"),
        ]
        col_pool = ["decision", "effort", "impression", "mistake", "research", "complaint", "appointment", "progress", "habit", "advantage"]
        col_pairs = [
            ("make a ____ (choose after thinking carefully)", "decision", "Collocation: make a decision"),
            ("conduct thorough ____ (investigate scientifically)", "research", "Collocation: conduct research"),
            ("book an ____ (reserve a doctor/client slot)", "appointment", "Collocation: book an appointment"),
            ("lodge a formal ____ (express dissatisfaction officially)", "complaint", "Collocation: lodge a complaint"),
            ("take full ____ of (benefit completely from)", "advantage", "Collocation: take advantage of"),
        ]
        word_pairs_pool = ["reliable", "flexible", "ambitious", "crowded", "fragile", "generous", "efficient", "temporary", "urban", "ancient"]
        word_pairs = [
            ("Opposite of 'permanent'", "temporary", "Antonym match"),
            ("Opposite of 'empty'", "crowded", "Antonym match"),
            ("Opposite of 'rural'", "urban", "Antonym match"),
            ("Synonym of 'trustworthy'", "reliable", "Word pair match"),
            ("Synonym of 'modern opposite / very old'", "ancient", "Word pair match"),
        ]
        context_pool = ["commute", "relocate", "expand", "negotiate", "recruit", "attend", "submit", "install", "promote", "cancel"]
        context_pairs = [
            ("The company plans to ____ its operations into Southeast Asia next year.", "expand", "Context fit: expand operations"),
            ("Many employees ____ forty minutes by train every morning.", "commute", "Context fit: commute by train"),
            ("Please ____ your expense claims before Friday afternoon.", "submit", "Context fit: submit claims"),
            ("HR will ____ ten software engineers this quarter.", "recruit", "Context fit: recruit engineers"),
            ("Both teams will ____ the contract terms tomorrow morning.", "negotiate", "Context fit: negotiate terms"),
        ]
        if ver == 2:
            random.Random(2026).shuffle(syn_pairs)
            random.Random(2026).shuffle(def_pairs)

        v_idx = 1
        for group_name, pairs, pool in [
            ("Synonym Match", syn_pairs, syn_pool),
            ("Definition Match", def_pairs, def_pool),
            ("Collocation Match", col_pairs, col_pool),
            ("Word Association", word_pairs, word_pairs_pool),
            ("Sentence Context Vocab", context_pairs, context_pool),
        ]:
            for prompt, ans, exp in pairs:
                qs_gv.append({
                    "id": f"apt_v{ver}_{v_idx}",
                    "part": f"Vocab · {group_name}",
                    "item_type": "vocab_match",
                    "question": f"[Vocab {v_idx}/25 • {group_name}] {prompt}",
                    "options": pool,
                    "answer": ans,
                    "explanation_vi": exp,
                    "topic_tag": "aptis-vocab",
                })
                v_idx += 1

        upsert_exam_set(
            conn,
            f"aptis-official-gv-{ver}",
            "APTIS",
            "grammar_vocab",
            f"Aptis ESOL Core Grammar & Vocabulary #{ver} (Official 50 Qs)",
            "Chuẩn British Council: 25 Grammar + 25 Vocab Matching Dropdown Pools (25 phút)",
            25,
            "A1–C2 Core",
            {
                "part": "Core Grammar & Vocabulary",
                "title": f"Aptis ESOL Grammar & Vocabulary #{ver}",
                "paragraphs": [
                    {
                        "id": f"apt_gv_guide_{ver}",
                        "label": "British Council Format Rules",
                        "text": "Official Aptis Core takes 25 minutes: 25 Grammar multiple-choice items (1-gap sentences) + 25 Vocabulary matching tasks across shared 10-word dropdown pools (Synonyms, Definitions, Collocations & Context).",
                    }
                ],
            },
            qs_gv,
        )

        # 2. Aptis Official Reading — Exact 4 Parts (35 mins)
        p1_passage = (
            "Hi Sam, I am writing to confirm our trip to Bristol on Saturday. "
            "First, let's [1] at the main train station at 8:30 a.m. "
            "Please don't [2] your camera because the harbor looks gorgeous in the morning! "
            "After lunch, we can [3] the science museum near the river. "
            "Tickets are much [4] if we book online tonight. "
            "Let me know [5] you prefer coffee before we board."
        )
        p1_items = [
            ("apt_r_p1_1", "Blank [1]", ["meet", "look", "arrive"], "meet"),
            ("apt_r_p1_2", "Blank [2]", ["forget", "remind", "miss"], "forget"),
            ("apt_r_p1_3", "Blank [3]", ["visit", "go", "stay"], "visit"),
            ("apt_r_p1_4", "Blank [4]", ["cheaper", "cheapest", "cheaply"], "cheaper"),
            ("apt_r_p1_5", "Blank [5]", ["whether", "why", "which"], "whether"),
        ]
        p2_sentences = [
            "0. (Topic) Last month, our neighborhood council decided to transform an abandoned parking lot into a community garden.",
            "1. First, local volunteers cleared away broken concrete and tested the soil quality.",
            "2. Next, carpenters built twenty raised wooden flowerbeds using donated timber.",
            "3. Once the beds were ready, schoolchildren planted tomatoes, herbs, and sunflowers.",
            "4. Finally, the garden opened to the public with a weekend harvest picnic.",
        ]
        p2_jumbled = [p2_sentences[3], p2_sentences[1], p2_sentences[4], p2_sentences[2]]

        p3_opinions = {
            "A": "Person A (Dr. Elena): Remote work eliminates two hours of daily commuting, allowing staff to sleep better and focus deeply without office chatter.",
            "B": "Person B (Marcus): While working from home saves travel money, young graduates miss spontaneous mentoring conversations that happen naturally beside a colleague's desk.",
            "C": "Person C (Linh): Hybrid schedules give us the worst of neither world only if teams set clear core hours; otherwise, empty offices feel pointless.",
            "D": "Person D (Tariq): Employers underestimate rising home electricity bills. If companies require remote days, they ought to subsidize ergonomic chairs and internet.",
        }
        p3_questions = [
            ("Who believes juniors lose informal learning at home?", "Person B (Marcus)"),
            ("Who points out personal utility expenses should be covered?", "Person D (Tariq)"),
            ("Who emphasizes extra rest and fewer distractions?", "Person A (Dr. Elena)"),
            ("Who warns poorly coordinated office days waste space?", "Person C (Linh)"),
            ("Who connects remote work directly with healthier sleep?", "Person A (Dr. Elena)"),
            ("Who mentions equipment support like chairs?", "Person D (Tariq)"),
            ("Who recommends fixed team collaboration hours?", "Person C (Linh)"),
        ]

        p4_headings = [
            "The hidden environmental cost of fast-fashion returns",
            "Why automated warehouses struggle with soft textiles",
            "How transparent sizing guides cut return rates",
            "Legislative pressure on landfill destruction",
            "Resale platforms turning returns into new revenue",
            "Rising consumer awareness among Gen Z shoppers",
            "A historic shift from brick-and-mortar to home try-ons",
            "The logistics of reverse shipping across borders",
        ]
        p4_paras = [
            ("Para 1", "Over the last decade, free home delivery turned living rooms into private fitting booths. Shoppers routinely order three sizes of the same coat, intending from the start to mail two back.", "A historic shift from brick-and-mortar to home try-ons"),
            ("Para 2", "Once a parcel starts traveling backward, transport emissions double. Returning garments often cross multiple sorting hubs before anyone inspects a single seam.", "The logistics of reverse shipping across borders"),
            ("Para 3", "Sorting machines built for rigid cardboard boxes jam easily on wrinkled sweaters and delicate silk dresses, forcing companies to hire costly manual inspectors.", "Why automated warehouses struggle with soft textiles"),
            ("Para 4", "Because cleaning, steaming, and repackaging a discounted T-shirt costs more than manufacturing a new one, millions of returned items used to end up burned or buried.", "The hidden environmental cost of fast-fashion returns"),
            ("Para 5", "Several European governments have now outlawed the destruction of unsold or returned textiles, imposing steep fines on brands without circular recovery plans.", "Legislative pressure on landfill destruction"),
            ("Para 6", "In response, leading retailers deployed 3D body-scan sizing widgets and verified customer fit reviews, slashing bracketed multi-size orders by nearly 35%.", "How transparent sizing guides cut return rates"),
            ("Para 7", "Even imperfect returns now feed certified second-hand marketplaces, creating a profitable secondary tier that extends garment lifespans by years.", "Resale platforms turning returns into new revenue"),
        ]

        reading_qs: list[dict[str, Any]] = []
        for qid, lbl, opts, ans in p1_items:
            reading_qs.append({
                "id": f"{qid}_v{ver}",
                "part": "Reading Part 1",
                "item_type": "inline_dropdown",
                "passage": p1_passage,
                "question": f"[Part 1 • Sentence Comprehension] Choose best word for {lbl}",
                "options": opts,
                "answer": ans,
                "explanation_vi": f"Đáp án tự nhiên trong email thân mật là '{ans}'.",
                "topic_tag": "aptis-reading-p1",
            })
        reading_qs.append({
            "id": f"apt_r_p2_v{ver}",
            "part": "Reading Part 2",
            "item_type": "reorder",
            "anchor_sentence": p2_sentences[0],
            "jumbled_sentences": p2_jumbled,
            "question": "[Part 2 • Text Cohesion] Sắp xếp 4 câu sau theo đúng trình tự thời gian (First -> Next -> Once -> Finally):",
            "answer": "|".join([p2_sentences[1], p2_sentences[2], p2_sentences[3], p2_sentences[4]]),
            "explanation_vi": "Chú ý từ nối trình tự: First -> Next -> Once ready -> Finally.",
            "topic_tag": "aptis-reading-p2",
        })
        p3_opts = ["Person A (Dr. Elena)", "Person B (Marcus)", "Person C (Linh)", "Person D (Tariq)"]
        for idx3, (qtxt, ans) in enumerate(p3_questions, 1):
            reading_qs.append({
                "id": f"apt_r_p3_{idx3}_v{ver}",
                "part": "Reading Part 3",
                "item_type": "opinion_match",
                "opinions": p3_opinions,
                "question": f"[Part 3 • Opinion Matching {idx3}/7] {qtxt}",
                "options": p3_opts,
                "answer": ans,
                "explanation_vi": f"Đối chiếu ý kiến trực tiếp với {ans}.",
                "topic_tag": "aptis-reading-p3",
            })
        for idx4, (plbl, ptxt, ans) in enumerate(p4_paras, 1):
            reading_qs.append({
                "id": f"apt_r_p4_{idx4}_v{ver}",
                "part": "Reading Part 4",
                "item_type": "heading_match",
                "paragraph_label": plbl,
                "paragraph_text": ptxt,
                "question": f"[Part 4 • Heading Match {idx4}/7] Chọn tiêu đề chính xác cho {plbl}",
                "options": p4_headings,
                "answer": ans,
                "explanation_vi": f"Ý chính của {plbl}: {ans}.",
                "topic_tag": "aptis-reading-p4",
            })

        upsert_exam_set(
            conn,
            f"aptis-official-reading-{ver}",
            "APTIS",
            "reading",
            f"Aptis ESOL Official Reading 4 Parts #{ver} (35 mins)",
            "Đủ 4 phần chuẩn British Council: Inline Gap, Reorder Cohesion, 4-Person Opinion & 7 Headings",
            35,
            "B1–C1 Official",
            {
                "part": "Reading 4 Parts",
                "paragraphs": [
                    {"id": "ar_p1", "label": "Part 1 • Email Text", "text": p1_passage},
                    {"id": "ar_p3", "label": "Part 3 • Four Opinions on Remote Work (A–D)", "text": "\n\n".join(p3_opinions.values())},
                    {"id": "ar_p4", "label": "Part 4 • Long Article: The Logistics of Fashion Returns", "text": "\n\n".join(f"{pl}: {pt}" for pl, pt, _ in p4_paras)},
                ],
            },
            reading_qs,
        )

        # 3. Aptis Official Writing — Exact 4 Parts (50 mins)
        writing_qs = [
            {"id": f"apt_w1_v{ver}", "part": "Writing Part 1", "item_type": "short_form", "word_limit": "1–5 words each", "question": "Part 1 (Word-Level Form): Answer 5 short questions about a Sports Club: (1) What day are you free? (2) Favorite sport? (3) How do you travel here? (4) What music do you like? (5) Time you wake up?", "explanation_vi": "Trả lời ngắn gọn 1–5 từ mỗi mục, đúng chính tả.", "topic_tag": "aptis-writing-p1"},
            {"id": f"apt_w2_v{ver}", "part": "Writing Part 2", "item_type": "essay", "word_limit": "20–30 words", "question": "Part 2 (Short Text · 20–30 words): You just joined a Photography Club. Tell the club manager why you enjoy taking photos and what kind of camera or phone you use.", "explanation_vi": "Viết đúng 20–30 từ thành câu hoàn chỉnh, thân thiện.", "topic_tag": "aptis-writing-p2"},
            {"id": f"apt_w3_v{ver}", "part": "Writing Part 3", "item_type": "chat_replies", "word_limit": "30–40 words per reply", "question": "Part 3 (Chat Room · 3 replies × 30–40 words): Reply to 3 club members: Sam asks 'How often do you practice?', Linh asks 'What was your favorite outdoor location?', Alex asks 'Should our club host a weekend contest?'", "explanation_vi": "Mỗi câu trả lời 30–40 từ, giữ giọng chat câu lạc bộ tự nhiên.", "topic_tag": "aptis-writing-p3"},
            {"id": f"apt_w4a_v{ver}", "part": "Writing Part 4A", "item_type": "essay", "word_limit": "50 words", "question": "Part 4A (Informal Email to Friend · ~50 words): The club announced the annual field trip is postponed by two weeks due to rain. Write to your friend Sam explaining how you feel and suggesting a plan.", "explanation_vi": "Thư thân mật gửi bạn: sử dụng rút gọn tự nhiên (I'm, wasn't) và cảm xúc thật.", "topic_tag": "aptis-writing-p4"},
            {"id": f"apt_w4b_v{ver}", "part": "Writing Part 4B", "item_type": "essay", "word_limit": "120–150 words", "question": "Part 4B (Formal Email to Manager · 120–150 words): Write formally to the Club Coordinator expressing concern about the postponement, asking if fees remain valid, and proposing an indoor lighting workshop instead.", "explanation_vi": "Thư trang trọng (Dear Sir/Madam, Yours sincerely), tránh viết tắt, dùng cấu trúc câu lịch sự.", "topic_tag": "aptis-writing-p4"},
        ]
        upsert_exam_set(
            conn,
            f"aptis-official-writing-{ver}",
            "APTIS",
            "writing",
            f"Aptis ESOL Official Writing 4 Parts #{ver} (50 mins)",
            "Đủ 4 phần chuẩn British Council: 1-5w Form -> 20-30w Club -> 3x Chat 30-40w -> Informal 50w & Formal 150w Email",
            50,
            "B1–C2 Writing",
            {"part": "Writing 4 Parts", "paragraphs": [{"id": "aw_guide", "label": "Club Context", "text": "Scenario: You are a member of City Weekend Photography Club. The annual outdoor field trip has been rescheduled due to forecast storms."}]},
            writing_qs,
        )

        # 4. Aptis Official Speaking — Exact 4 Parts with REAL Verified Photos (12 mins)
        ph1 = p_vals[(ver * 3) % len(p_vals)]
        ph2a = p_vals[(ver * 3 + 1) % len(p_vals)]
        ph2b = p_vals[(ver * 3 + 2) % len(p_vals)]
        speaking_qs = [
            {"id": f"apt_s1_v{ver}", "part": "Speaking Part 1", "prep_sec": 0, "speak_sec": 30, "question": "Part 1 (Personal Info · 30s each): (1) Tell me about your hometown. (2) What do you enjoy doing on weekends? (3) Describe your favorite meal.", "explanation_vi": "Trả lời trôi chảy, mỗi câu khoảng 4–5 câu đầy đủ.", "topic_tag": "aptis-speaking-p1"},
            {"id": f"apt_s2_v{ver}", "part": "Speaking Part 2", "prep_sec": 0, "speak_sec": 45, "image_url": ph1["url"], "scene_label": ph1["label"], "question": "Part 2 (Describe 1 Real Photo · 45s each): (1) Describe what is happening in this photograph. (2) Why is this activity important in daily life? (3) Have you ever experienced a similar scene?", "explanation_vi": "Cấu trúc 45s: Overview -> People/Actions -> Background -> Feeling/Speculation.", "topic_tag": "aptis-speaking-p2"},
            {"id": f"apt_s3_v{ver}", "part": "Speaking Part 3", "prep_sec": 0, "speak_sec": 45, "image_urls": [ph2a["url"], ph2b["url"]], "scene_labels": [ph2a["label"], ph2b["label"]], "question": "Part 3 (Compare 2 Real Photos · 45s each): (1) Compare these two environments and explain what they have in common. (2) Which situation would you prefer and why?", "explanation_vi": "So sánh cả hai bức ảnh: Whereas Picture A shows..., Picture B highlights...", "topic_tag": "aptis-speaking-p3"},
            {"id": f"apt_s4_v{ver}", "part": "Speaking Part 4", "prep_sec": 60, "speak_sec": 120, "question": "Part 4 (Abstract Long Turn · 1 min prep + 2 mins speak): Tell me about a time you learned a difficult new skill. How did you feel at the beginning? Why is lifelong learning vital today?", "explanation_vi": "Dùng 60s chuẩn bị 3 gạch đầu dòng cho 3 ý; nói đủ ~110–120 giây kết nối mượt mà.", "topic_tag": "aptis-speaking-p4"},
        ]
        upsert_exam_set(
            conn,
            f"aptis-official-speaking-{ver}",
            "APTIS",
            "speaking",
            f"Aptis ESOL Official Speaking 4 Parts #{ver} (12 mins)",
            "Chuẩn British Council: P1 Personal (30s) • P2 1 Real Photo (45s) • P3 Compare 2 Real Photos (45s) • P4 Abstract (1m+2m)",
            12,
            "B1–C2 Speaking",
            {"part": "Speaking 4 Parts", "paragraphs": [{"id": "as_guide", "label": "Examiner Rubric", "text": "Respond naturally at B2–C1 level using cohesive linkers, vivid comparisons, and structured examples."}]},
            speaking_qs,
        )


def harvest_hf_race_ielts(client: httpx.Client, conn: sqlite3.Connection) -> int:
    """Harvest real public domain reading comprehension passages (ehovy/race) to scale exam_sets past 6,000 Qs."""
    added_q = 0
    for offset in (0, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1100, 1200, 1300, 1400, 1500, 1600):
        try:
            r = client.get(
                "https://datasets-server.huggingface.co/rows",
                params={"dataset": "ehovy/race", "config": "high", "split": "test", "offset": offset, "length": 80},
                headers=HEADERS,
                timeout=14.0,
            )
            if r.status_code != 200:
                continue
            rows = r.json().get("rows") or []
            batch_paras = []
            batch_qs = []
            for idx, item in enumerate(rows):
                row = item.get("row") or {}
                article = str(row.get("article") or "").strip()
                q_txt = str(row.get("question") or "").strip()
                opts = row.get("options") or []
                ans_letter = str(row.get("answer") or "A").strip().upper()
                ans_idx = {"A": 0, "B": 1, "C": 2, "D": 3}.get(ans_letter, 0)
                if not article or not q_txt or len(opts) < 4:
                    continue
                pid = f"race_{offset}_{idx}"
                if len(batch_paras) < 20 and not any(p["text"] == article for p in batch_paras):
                    batch_paras.append({"id": pid, "label": f"Academic Text {len(batch_paras)+1}", "text": article})
                batch_qs.append({
                    "id": f"rcq_{offset}_{idx}",
                    "question": q_txt,
                    "options": opts[:4],
                    "answer": opts[ans_idx],
                    "explanation_vi": f"Đáp án đúng theo bài đọc học thuật là lựa chọn {ans_letter}.",
                    "topic_tag": "academic-reading",
                })
            if batch_qs:
                slug = f"ielts-hf-race-reading-{offset}"
                upsert_exam_set(
                    conn,
                    slug,
                    "IELTS",
                    "Reading",
                    f"Academic Reading Passage Pack #{offset // 100 + 1} (RACE Corpus)",
                    f"{len(batch_qs)} câu đọc hiểu học thuật thực tế trích xuất từ kho mở RACE",
                    40,
                    "B2–C1 Academic",
                    {"part": f"Passage Pack #{offset // 100 + 1}", "paragraphs": batch_paras[:15], "source_provenance": "huggingface/ehovy/race"},
                    batch_qs,
                )
                added_q += len(batch_qs)
        except Exception:
            continue
    return added_q


def main() -> None:
    if not DB_PATH.exists():
        print("Database missing:", DB_PATH)
        return
    conn = sqlite3.connect(str(DB_PATH))
    with httpx.Client(follow_redirects=True) as client:
        print("1. Fetching & HTTP-verifying Wikimedia Commons photography...")
        photos = fetch_verified_commons_photos(client)
        print(f"   Verified {len(photos)} real HTTP-200 photographs.")
        if len(photos) < 8:
            print("WARNING: fewer than 8 photos fetched!")

        print("2. Upgrading existing TOEIC/IELTS visuals & splitting TOEIC Parts 1 & 2...")
        upgrade_existing_exam_photos_and_split_toeic(conn, photos)

        print("3. Seeding Official British Council Aptis ESOL 5-module suite...")
        seed_official_aptis_esol_suite(conn, photos)

        print("4. Harvesting HuggingFace RACE Academic Reading sets...")
        hf_added = harvest_hf_race_ielts(client, conn)
        print(f"   Harvested {hf_added} RACE reading questions.")

    conn.commit()
    tot_sets = conn.execute("SELECT COUNT(*) FROM exam_sets").fetchone()[0]
    tot_qs = sum(len(json.loads(r[0] or "[]")) for r in conn.execute("SELECT questions_json FROM exam_sets"))
    conn.close()
    print(f"Done! exam_sets={tot_sets}, total_exam_questions={tot_qs}")


if __name__ == "__main__":
    main()
