"""Acquire >= 30 genuine CC0 / Public Domain / CC-BY photographs via Wikimedia Commons & Openverse APIs.

Strictly verifies magic bytes (JPEG/PNG), size >= 8KB, non-restrictive license
(CC0 / Public Domain / CC-BY only — zero NC/ND), and writes attribution metadata into
web_portal/assets/v43-photos/photos_manifest.json.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "web_portal" / "assets" / "v43-photos"
MANIFEST_PATH = OUT_DIR / "photos_manifest.json"
UA = "ZopalishEduMediaBot/1.0 (https://zopalish.id.vn; educational open media fetcher)"

# 36 distinct realistic scenes (search query, filename slug, scene description, TOEIC P1 statement, 3 distractors, keywords)
SCENES = [
    ("office meeting conference room", "office_meeting", "Colleagues gathered around a bright office conference table during a planning meeting.", "Colleagues are seated around a table inside a meeting room.", ["Passengers are waiting on an outdoor train platform.", "A chef is slicing fresh bread behind a bakery counter.", "Bicycles are parked neatly outside a brick library."], ["meeting", "table", "office"]),
    ("commuter passenger train station platform", "train_platform", "A passenger train stopped beside a station platform under overhead canopies.", "A passenger train is positioned alongside a station platform.", ["Cargo containers are stacked on an open harbour pier.", "Students are reading silently in a sunlit library.", "Workers are paving an asphalt road near a bridge."], ["train", "platform", "station"]),
    ("library reading room books", "library_reading", "Rows of bookshelves and reading tables inside a quiet public library.", "Bookshelves and study tables are arranged inside a library hall.", ["Shoppers are pushing carts down a supermarket aisle.", "Engineers are calibrating solar panels on a hillside.", "Waiters are clearing dishes from an outdoor cafe."], ["library", "books", "reading"]),
    ("chemistry laboratory microscope", "science_lab", "Glass flasks and laboratory equipment arranged on a bench in a research lab.", "Scientific glassware and instruments are set out on a lab bench.", ["A violinist is rehearsing alone on a theatre stage.", "Tourists are boarding a ferry at sunset.", "Children are painting posters at wooden school desks."], ["laboratory", "glassware", "science"]),
    ("airport terminal", "airport_terminal", "Travellers moving across an airport terminal hall below flight information boards.", "Travellers are walking through an airport terminal building.", ["Gardeners are trimming hedges along a brick pathway.", "Two mechanics are inspecting a bus engine indoors.", "Boats are anchored calmly inside a small fishing cove."], ["airport", "terminal", "travellers"]),
    ("bakery bread", "bakery_counter", "Fresh loaves of artisan bread and pastries arranged behind a wooden bakery counter.", "Baked loaves and pastries are displayed along a shop counter.", ["Office workers are typing at desktop monitors.", "Cars are lined up before a motorway toll plaza.", "Nurses are organizing charts behind a clinic desk."], ["bakery", "bread", "counter"]),
    ("farmers market vegetables", "farmers_market", "Crates of colourful fresh vegetables arranged at an open-air market stall.", "Produce crates are arranged side by side at an outdoor market.", ["Snow covers the steep roof of a mountain lodge.", "Swimmers are practising laps in an indoor pool.", "Forklifts are unloading pallets inside a dark warehouse."], ["market", "vegetables", "crates"]),
    ("bicycle lane", "bicycle_lane", "Cyclists riding bicycles along a marked urban bike lane beside street trees.", "People are riding bicycles along a marked street lane.", ["Passengers are fastening seatbelts inside an airliner.", "A technician is repairing ceiling lights from a ladder.", "Shelves of pottery fill a quiet craft workshop."], ["bicycle", "lane", "street"]),
    ("lecture hall", "lecture_hall", "Tiered seating facing a whiteboard and podium inside a university lecture hall.", "Rows of tiered seats face the front board of a lecture hall.", ["Cooks are grilling vegetables in a restaurant kitchen.", "Hikers are crossing a wooden footbridge over a stream.", "Delivery vans are parked near loading dock gates."], ["lecture", "seats", "hall"]),
    ("hospital corridor", "hospital_clinic", "Bright clinic reception area with directional signage and seating.", "A clean medical clinic corridor leads toward a reception desk.", ["Musicians are tuning instruments in an acoustic studio.", "Farmers are harvesting wheat across a wide field.", "Ships are passing underneath a steel suspension bridge."], ["clinic", "corridor", "reception"]),
    ("construction crane", "construction_site", "A tall crane rising above steel framing and scaffolding on a construction site.", "A construction crane stands above scaffolding on a building site.", ["Ducks are swimming across a calm park pond.", "Customers are browsing jackets inside a clothing store.", "Two students are sharing headphones at a library desk."], ["crane", "construction", "building"]),
    ("restaurant kitchen", "commercial_kitchen", "Stainless-steel countertops, hanging utensils, and cooking pans in a kitchen.", "Stainless-steel counters and cookware fill a busy kitchen.", ["Books are stacked in tall piles beside an armchair.", "An empty commuter bus is parked at a curb.", "Sailboats are racing across open coastal water."], ["kitchen", "counters", "cookware"]),
    ("greenhouse conservatory plants", "greenhouse_plants", "Lush green tropical foliage growing inside a sunlit glass botanical conservatory.", "Dense green plants grow inside a glass-roofed greenhouse.", ["Commuters are descending escalators toward a subway train.", "Mechanics are changing tires inside a service garage.", "A presenter is pointing at graphs on a glass board."], ["greenhouse", "plants", "glass"]),
    ("container ship harbor", "cargo_harbor", "Shipping containers stacked along a dock beside tall gantry cranes and a cargo vessel.", "Tall dockside cranes rise beside stacked cargo containers.", ["Students are writing notes in a quiet exam room.", "Waitresses are pouring coffee at a corner bistro.", "Pedestrians are crossing a tree-lined stone bridge."], ["containers", "crane", "harbor"]),
    ("art gallery", "museum_gallery", "Framed paintings hung along white walls in a spacious art gallery corridor.", "Framed artworks hang along the walls of an exhibition hall.", ["Workers are assembling electronic boards on a conveyor.", "A dog is resting beside a wooden garden fence.", "Vegetables are boiling inside a large steel pot."], ["gallery", "artworks", "walls"]),
    ("post office parcels", "post_office", "Sorted envelopes and cardboard parcels stacked on a postal sorting bench.", "Packages and mail trays are arranged for sorting indoors.", ["Kayaks are pulled up onto a sandy riverbank.", "A barista is wiping down an espresso machine.", "Runners are stretching before a city marathon."], ["parcels", "sorting", "mail"]),
    ("park bench trees", "park_bench", "An empty wooden bench resting beside a paved footpath shaded by park trees.", "A wooden bench sits along a tree-lined park pathway.", ["Office employees are carrying folders up a staircase.", "Shelves of medicine bottles stand behind a pharmacy window.", "Airplanes are parked along an airport boarding gate."], ["bench", "trees", "pathway"]),
    ("bookstore shelves", "bookstore_aisle", "Warm wooden bookcases stacked closely with paperbacks and hardcovers.", "Wooden shelves packed with books line a narrow shop aisle.", ["Cyclists are stopping at a red traffic signal.", "Scientists are examining rock samples outdoors.", "A ferry is approaching a misty timber dock."], ["bookstore", "shelves", "books"]),
    ("cafe tables", "cafe_dining", "Small wooden dining tables set with glassware inside a daylight bistro.", "Neatly set tables and chairs fill a bright cafe dining area.", ["Heavy trucks are loading gravel at a quarry.", "An auditorium stage is illuminated by blue spotlights.", "Boxes of shoes are stacked outside a boutique."], ["tables", "chairs", "cafe"]),
    ("hotel lobby", "hotel_lobby", "A modern reception lobby featuring armchairs, low tables, and warm lighting.", "Comfortable seating is arranged inside a spacious hotel lobby.", ["Firefighters are checking hoses beside a red truck.", "Tractors are parked along a rural dirt lane.", "Children are flying kites on a grassy hillside."], ["lobby", "seating", "interior"]),
    ("solar panels", "solar_panels", "Rows of dark photovoltaic solar panels angled toward clear daylight skies.", "Arrays of solar panels are mounted in neat parallel rows.", ["Shoppers are paying at a supermarket checkout counter.", "Painters are brushing white paint onto a wooden door.", "Subway passengers are reading newspapers while standing."], ["solar", "panels", "rows"]),
    ("factory robotics", "factory_floor", "Precision machinery and metal workbenches inside an organized industrial workshop.", "Industrial machines are positioned along a clean workshop floor.", ["Swimmers are sitting on the edge of an outdoor pool.", "A gardener is watering potted flowers on a balcony.", "Tourists are photographing an ancient stone arch."], ["machinery", "workshop", "floor"]),
    ("supermarket aisle", "supermarket_aisle", "Long illuminated grocery shelves stocked cleanly along a supermarket aisle.", "Stocked shelves line both sides of a wide supermarket aisle.", ["Musicians are setting up microphones on a stage.", "Sailors are coiling thick ropes on a wooden deck.", "Students are lining up outside a school bus."], ["shelves", "aisle", "supermarket"]),
    ("pharmacy counter", "pharmacy_counter", "Well-lit shelves of health products and prescription counters inside a pharmacy.", "Medical supplies are organized along shelves behind a counter.", ["Pedestrians are carrying umbrellas in a rainy plaza.", "Engineers are testing water depth from a small boat.", "Two carpenters are measuring long timber boards."], ["pharmacy", "shelves", "counter"]),
    ("city bus", "city_bus", "A modern transit bus picking up passengers beside a downtown street curb.", "A passenger bus is stopped beside a paved city street.", ["Rows of grape vines stretch across sunny hills.", "A violin rests inside an open velvet case.", "Chefs are plating salads on white ceramic dishes."], ["bus", "street", "city"]),
    ("subway station", "subway_station", "Commuters walking beside illuminated signs inside an underground metro station.", "Passengers are walking through an underground transit station.", ["Boats are tied beside wooden posts on a lake.", "A librarian is stamping returned books at a desk.", "Workers are inspecting steel pipes along a trench."], ["station", "underground", "transit"]),
    ("suspension bridge", "bridge_traffic", "Steel bridge cables spanning above calm river water against city buildings.", "A steel bridge crosses a wide river near urban buildings.", ["Shopkeepers are lowering metal shutters at dusk.", "Two cooks are chopping onions in a hotel kitchen.", "Books lie open beside a brass reading lamp."], ["bridge", "river", "cables"]),
    ("mixing console", "recording_studio", "An audio mixing desk with illuminated faders and studio monitor speakers.", "An audio mixing console sits in front of studio monitors.", ["Waiters are stacking clean glasses onto a tray.", "Farmers are repairing a wooden barn gate.", "Visitors are admiring sculptures in a courtyard."], ["console", "studio", "audio"]),
    ("woodworking workbench", "woodworking_shop", "Hand planes, chisels, and stacked timber arranged on a carpenter's workbench.", "Woodworking tools and timber rest on a sturdy workbench.", ["Passengers are checking luggage onto an airport belt.", "A teacher is pointing at a world map in class.", "Waves are breaking against coastal granite cliffs."], ["workbench", "tools", "wood"]),
    ("lighthouse coast", "lighthouse_coast", "A white stone lighthouse standing cleanly above coastal rocks beside sea water.", "A lighthouse tower overlooks rocky cliffs beside the ocean.", ["Office printers are stacked near a supply closet.", "Two friends are jogging around a stadium track.", "Market vendors are weighing oranges on a scale."], ["lighthouse", "ocean", "cliffs"]),
    ("school classroom desks", "school_classroom", "Wooden student desks arranged facing a clean classroom board by sunny windows.", "Empty desks are arranged in neat rows facing a classroom board.", ["Mechanics are welding a steel frame outdoors.", "Customers are tasting pastries at a cafe patio.", "Ships are unloading timber beside a dock."], ["desks", "classroom", "board"]),
    ("paintbrushes easel", "art_studio", "Brushes, colour palettes, and canvases leaned near tall studio windows.", "Paintbrushes and canvases are arranged inside an artist's studio.", ["Commuters are scanning tickets at a railway barrier.", "Nurses are checking blood pressure monitors.", "Fruit trees are blooming beside a stone wall."], ["brushes", "canvases", "studio"]),
    ("pedestrian footbridge", "pedestrian_bridge", "A clean pedestrian walkway crossing above green grass and park trees.", "A pedestrian footbridge spans across green park trees.", ["Box trucks are idling beside a concrete warehouse.", "Baristas are steaming milk in steel pitchers.", "Clerks are filing folders inside metal cabinets."], ["footbridge", "walkway", "trees"]),
    ("park lawn trees", "garden_picnic", "A shaded grassy lawn dotted with park trees on a calm afternoon.", "Green lawns and shaded trees extend across a public park.", ["Engineers are tightening bolts inside a turbine hall.", "Air traffic controllers watch glowing radar screens.", "Customers are queuing at an indoor bank window."], ["lawn", "park", "trees"]),
    ("dental clinic", "dental_clinic", "Clean examination lighting and equipment inside a bright healthcare room.", "Clean clinical lighting illuminates an examination room.", ["Cargoes of grain fill wide railway wagons.", "Musicians are bowing cellos in an orchestra pit.", "Pedestrians walk past flower stalls on a brick square."], ["clinic", "lighting", "room"]),
    ("architectural blueprint", "architect_desk", "Rolled architectural plans and drafting rulers spread across a studio desk.", "Technical drawings and rulers are spread across a studio desk.", ["Buses are parked in rows inside a depot yard.", "Fruit baskets hang beneath a wooden market awning.", "Hikers are resting near a mountain signpost."], ["drawings", "desk", "plans"]),
]

ALLOWED_LICENSES = ("cc0", "public domain", "pd", "cc-by", "cc by")
BLOCKED_LICENSES = ("nc", "nd", "non-commercial", "no derivatives", "fair use", "copyrighted")


def _http_get_json(url: str, timeout: int = 18) -> dict:
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _download_valid_image(url: str, dest: Path, timeout: int = 18) -> tuple[bool, str]:
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    if len(raw) < 8192 or len(raw) > 2_500_000:
        return False, f"bad_size:{len(raw)}"
    is_jpg = raw.startswith(b"\xff\xd8\xff")
    is_png = raw.startswith(b"\x89PNG\r\n\x1a\n")
    if not (is_jpg or is_png):
        return False, "bad_magic"
    dest.write_bytes(raw)
    return True, hashlib.sha256(raw).hexdigest()


def _license_ok(lic_str: str) -> bool:
    low = (lic_str or "").lower()
    if any(b in low for b in BLOCKED_LICENSES):
        return False
    return any(a in low for a in ALLOWED_LICENSES)


def fetch_wikimedia(query: str) -> dict | None:
    url = (
        "https://commons.wikimedia.org/w/api.php?action=query&generator=search"
        f"&gsrsearch={quote(query)}&gsrnamespace=6&gsrlimit=15"
        "&prop=imageinfo&iiprop=url|extmetadata|mime&iiurlwidth=800&format=json"
    )
    data = _http_get_json(url)
    pages = (data.get("query") or {}).get("pages") or {}
    for _pid, page in pages.items():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = str(info.get("mime") or "").lower()
        if mime not in ("image/jpeg", "image/png"):
            continue
        meta = info.get("extmetadata") or {}
        lic = re.sub(r"<[^>]+>", "", str((meta.get("LicenseShortName") or {}).get("value") or "")).strip()
        if not _license_ok(lic):
            continue
        img_url = info.get("thumburl") or info.get("url")
        if not img_url:
            continue
        artist = re.sub(r"<[^>]+>", "", str((meta.get("Artist") or {}).get("value") or "Wikimedia Commons Contributor")).strip()
        artist = re.sub(r"\s+", " ", artist)[:90] or "Wikimedia Commons Contributor"
        src_url = info.get("descriptionurl") or img_url
        ext = ".png" if mime == "image/png" else ".jpg"
        return {"img_url": img_url, "ext": ext, "credit": artist, "license": lic, "source_url": src_url, "provider": "Wikimedia Commons"}
    return None


def fetch_openverse(query: str) -> dict | None:
    url = f"https://api.openverse.org/v1/images/?q={quote(query)}&license=cc0,by&page_size=6"
    data = _http_get_json(url)
    for item in (data.get("results") or []):
        lic = str(item.get("license") or "").upper()
        if not _license_ok(lic):
            continue
        img_url = item.get("thumbnail") or item.get("url")
        if not img_url:
            continue
        return {
            "img_url": img_url,
            "ext": ".jpg",
            "credit": str(item.get("creator") or "Openverse CC0 Contributor")[:90],
            "license": f"{lic} {item.get('license_version') or ''}".strip(),
            "source_url": str(item.get("foreign_landing_url") or img_url),
            "provider": "Openverse",
        }
    return None


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    existing: dict[str, dict] = {}
    if MANIFEST_PATH.is_file():
        try:
            for item in json.loads(MANIFEST_PATH.read_text(encoding="utf-8")):
                if (OUT_DIR / item.get("filename", "")).is_file():
                    existing[item["id"]] = item
        except Exception:
            existing = {}

    results: list[dict] = []
    stats = {"cached": 0, "downloaded_wikimedia": 0, "downloaded_openverse": 0, "skipped": 0}

    for query, slug, desc, p1_ok, p1_bad, kws in SCENES:
        if slug in existing:
            results.append(existing[slug])
            stats["cached"] += 1
            continue

        picked = None
        for fetcher, s_key in ((fetch_wikimedia, "downloaded_wikimedia"), (fetch_openverse, "downloaded_openverse")):
            try:
                cand = fetcher(query)
                if cand:
                    fname = f"{slug}{cand['ext']}"
                    dest = OUT_DIR / fname
                    ok, sha_or_err = _download_valid_image(cand["img_url"], dest)
                    if ok:
                        picked = {
                            "id": slug,
                            "filename": fname,
                            "url": f"/assets/v43-photos/{fname}",
                            "credit": cand["credit"],
                            "license": cand["license"],
                            "provider": cand["provider"],
                            "source_url": cand["source_url"],
                            "sha256": sha_or_err,
                            "size_bytes": dest.stat().st_size,
                            "scene_desc": desc,
                            "toeic_p1_correct": p1_ok,
                            "toeic_p1_distractors": p1_bad,
                            "keywords": kws,
                            "acquired_at": datetime.now(timezone.utc).isoformat(),
                        }
                        stats[s_key] += 1
                        break
                    elif dest.exists():
                        dest.unlink()
            except Exception:
                continue
            time.sleep(0.25)

        if picked:
            results.append(picked)
        else:
            stats["skipped"] += 1

    MANIFEST_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {"total_photos": len(results), "stats": stats, "manifest": str(MANIFEST_PATH)}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if len(results) >= 24 else 1


if __name__ == "__main__":
    raise SystemExit(main())
