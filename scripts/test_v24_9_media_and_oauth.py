"""
V24.9.1 Independent Media Sync, Preschool Alignment, Listening Content & OAuth Verification Suite.
Covers:
  1. MEDIA_SYNC_E2E (frontend contract & binary search / 9-state machine checks)
  2. TRANSCRIPT_ALIGNMENT_AUDIT (chxQb4YRC2U Baby Bear + DB placeholder zero-tolerance)
  3. MEDIA_CLOCK_REGRESSION (SharedMusicVideoStudio, VideoPodcastPage, ListeningRoom)
  4. LISTENING_CONTENT_MATCH (all 3 exam DBs audio & script integrity)
  5. PRESCHOOL_RECORDING_MATCH (all 52 songs + 20 YouTube videos)
  6. OAUTH_VALIDATION_HEALTH (malformed vs valid Google Client ID handling)
"""
from __future__ import annotations

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ZopaSpeech.zopaspeech.parsers import is_placeholder_transcript


def check_media_sync_e2e_contract() -> dict[str, object]:
    mc = (PROJECT_ROOT / "frontend_next" / "src" / "lib" / "mediaController.ts").read_text(encoding="utf-8")
    for state in ("'IDLE'", "'LOADING'", "'READY'", "'PLAYING'", "'PAUSED'", "'BUFFERING'", "'SEEKING'", "'ENDED'", "'ERROR'"):
        assert state in mc, f"Missing state machine state {state}"
    for badge in ("'CONNECTING'", "'NO_TRANSCRIPT'", "'RECORDING_MISMATCH'", "'UNALIGNED_TEXT'", "'SYNCED_LIVE'", "'PARTIAL_LIVE'", "'PAUSED_SYNCED'", "'ERROR'"):
        assert badge in mc, f"Missing sync badge state {badge}"
    assert "while (lo <= hi)" in mc, "Binary search missing in mediaController.ts"
    assert "UnifiedPlaybackCoordinator" in mc, "Single active engine lock missing"
    assert "Math.min(250" in mc, "Bounded <=250ms interpolation missing"
    return {"ok": True, "binary_search": True, "states_verified": 9, "badges_verified": 8}


def check_transcript_and_preschool_match() -> dict[str, object]:
    cat_path = PROJECT_ROOT / "web_portal" / "assets" / "v5-preschool" / "preschool_catalog.json"
    cat = json.loads(cat_path.read_text(encoding="utf-8"))
    songs = cat.get("songs") or []
    assert len(songs) == 52, f"Expected 52 songs, got {len(songs)}"

    baby_bear = next((s for s in songs if s.get("slug") == "song-05-are-you-sleeping"), None)
    assert baby_bear is not None, "song-05-are-you-sleeping missing"
    assert baby_bear.get("vocal_youtube_id") == "chxQb4YRC2U"
    assert baby_bear.get("timing_status") == "VERIFIED_SYNCED", f"Expected VERIFIED_SYNCED, got {baby_bear.get('timing_status')}"
    yt_lyrics = baby_bear.get("lyrics_youtube") or []
    assert len(yt_lyrics) >= 12, f"Expected >=12 Baby Bear YouTube cues, got {len(yt_lyrics)}"
    joined_yt = " ".join(c.get("en", "").lower() for c in yt_lyrics)
    assert "baby bear" in joined_yt, "Missing 'Baby bear' in chxQb4YRC2U lyrics_youtube"
    assert "brother john" not in joined_yt, "Contaminated 'Brother John' in chxQb4YRC2U lyrics_youtube!"
    assert len(baby_bear.get("instrumental_gaps") or []) >= 2, "Missing instrumental_gaps on Baby Bear"

    prev_s = -1
    for c in yt_lyrics:
        assert c["start_ms"] >= 0 and c["end_ms"] > c["start_ms"]
        assert c["start_ms"] >= prev_s, "Unsorted Baby Bear cues"
        prev_s = c["start_ms"]

    # Ensure NO YouTube song uses 4-line WebAudio beat-grid as lyrics_youtube
    for s in songs:
        if s.get("vocal_youtube_id"):
            assert "lyrics_youtube" in s, f"{s['slug']} missing lyrics_youtube field"
            yt_l = s["lyrics_youtube"] or []
            if yt_l:
                assert s.get("timing_status") == "VERIFIED_SYNCED"
                assert float(s.get("coverage_ratio") or 0) > 0.2

    videos = [v for v in (cat.get("videos") or []) if v.get("youtube_id")]
    for v in videos:
        assert int(v.get("duration_sec") or 0) <= 1200, f"Video duration anomaly remains: {v['slug']} dur={v.get('duration_sec')}"

    return {
        "ok": True,
        "songs_audited": len(songs),
        "youtube_videos_audited": len(videos),
        "baby_bear_cues": len(yt_lyrics),
        "baby_bear_cov": baby_bear.get("coverage_ratio"),
    }


def check_media_clock_regression_sources() -> dict[str, object]:
    smvs = (PROJECT_ROOT / "frontend_next" / "src" / "components" / "SharedMusicVideoStudio.tsx").read_text(encoding="utf-8")
    assert "origin: safeOrigin" in smvs, "Origin missing in SharedMusicVideoStudio YT playerVars"
    assert "onPlaybackRateChange:" in smvs, "onPlaybackRateChange missing in SharedMusicVideoStudio"
    assert "resolveMediaSyncBadge" in smvs, "Sync badge helper missing in SharedMusicVideoStudio"
    assert "findActiveWordIndex" in smvs, "Binary word index missing in SharedMusicVideoStudio"
    assert "unifiedPlaybackCoordinator" in smvs, "Coordinator lock missing in SharedMusicVideoStudio"

    vp = (PROJECT_ROOT / "frontend_next" / "src" / "pages" / "VideoPodcastPage.tsx").read_text(encoding="utf-8")
    assert "origin: safeOrigin" in vp, "Origin missing in VideoPodcastPage YT playerVars"
    assert "findActiveLyricIndex(timedVideoLinesRef.current" in vp, "Binary search missing in VideoPodcastPage"
    assert "onPlaybackRateChange:" in vp, "onPlaybackRateChange missing in VideoPodcastPage"

    lr = (PROJECT_ROOT / "frontend_next" / "src" / "components" / "ListeningRoom.tsx").read_text(encoding="utf-8")
    assert "el.pause()" in lr and "loadedRecKeyRef" in lr, "True pause/resume missing in ListeningRoom"
    assert "isPracticeMode &&" in lr, "Strict mode transcript hiding missing in ListeningRoom"
    return {"ok": True}


def check_listening_content_and_db_placeholders() -> dict[str, object]:
    omni_db = PROJECT_ROOT / "data" / "omni_english.db"
    ultra_db = PROJECT_ROOT / "data" / "ultra_exam_bank.sqlite"
    aptis_db = PROJECT_ROOT / "data" / "aptis_practice.sqlite"

    unquarantined_missing_audio = 0
    checked_exams = 0
    for dbp in (omni_db, ultra_db, aptis_db):
        if not dbp.is_file():
            continue
        with closing(sqlite3.connect(f"file:{dbp.resolve().as_posix()}?mode=ro", uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            cols = {r[1] for r in conn.execute("PRAGMA table_info(exam_sets)").fetchall()}
            sel_audio = "audio_url," if "audio_url" in cols else ""
            rows = conn.execute(
                f"SELECT id, {sel_audio} content_json FROM exam_sets WHERE LOWER(skill) LIKE '%listening%' OR LOWER(exam_type) = 'listening'"
            ).fetchall()
            for r in rows:
                c = json.loads(r["content_json"] or "{}")
                if c.get("quarantined"):
                    continue
                checked_exams += 1
                recs = c.get("recordings") or []
                row_audio = str(r["audio_url"] or "").strip() if "audio_url" in r.keys() else ""
                urls = [row_audio, str(c.get("audio_url") or "").strip()] + [
                    str(x.get("url") or "").strip() for x in recs if isinstance(x, dict)
                ]
                has_static_asset = any(
                    u.startswith("/assets/") and (PROJECT_ROOT / "web_portal" / u.lstrip("/")).is_file()
                    and (PROJECT_ROOT / "web_portal" / u.lstrip("/")).stat().st_size > 200
                    for u in urls if u
                )
                has_dynamic_endpoint_with_script = any(u.startswith("/api/exams/listening-audio/") for u in urls if u) and bool(
                    c.get("transcript") or c.get("audio_script") or any(isinstance(x, dict) and x.get("text") for x in recs)
                )
                if not has_static_asset and not has_dynamic_endpoint_with_script and not any(isinstance(x, dict) and x.get("text") for x in recs):
                    unquarantined_missing_audio += 1

    assert unquarantined_missing_audio == 0, f"Found {unquarantined_missing_audio} unquarantined missing-audio listening exams!"

    # Verify zero fake placeholders in omni_english.db videos & music_tracks
    placeholders = 0
    with closing(sqlite3.connect(f"file:{omni_db.resolve().as_posix()}?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        v_rows = conn.execute("SELECT id, title FROM videos WHERE has_transcript = 1").fetchall()
        for vr in v_rows:
            segs = [dict(x) for x in conn.execute("SELECT text FROM video_segments WHERE video_ref_id = ?", (vr["id"],)).fetchall()]
            if is_placeholder_transcript(segs, title=vr["title"] or ""):
                placeholders += 1
    assert placeholders == 0, f"Found {placeholders} placeholder video transcripts!"
    return {"ok": True, "checked_listening_exams": checked_exams, "placeholders": placeholders}


def check_oauth_validation_and_health() -> dict[str, object]:
    from fastapi.testclient import TestClient
    import backend.server as srv

    assert not srv._is_valid_google_client_id("://broken.apps.googleusercontent.com")
    assert not srv._is_valid_google_client_id("short_invalid_string")
    assert srv._is_valid_google_client_id("123456789012-abcDEF123456xyz.apps.googleusercontent.com")

    old_cid = os.environ.get("GOOGLE_CLIENT_ID")
    old_sec = os.environ.get("GOOGLE_CLIENT_SECRET")
    old_oauth = srv.ALLOW_THIRD_PARTY_OAUTH
    try:
        # Verify default-OFF Zero-PII OAuth lock first
        srv.ALLOW_THIRD_PARTY_OAUTH = False
        with TestClient(srv.app) as client_off:
            st_off = client_off.get("/api/auth/google/start", follow_redirects=False)
            assert st_off.status_code == 302
            assert "oauth_disabled=zero_pii" in (st_off.headers.get("location") or "")

        # Enable explicitly only for client-ID format validation assertions
        srv.ALLOW_THIRD_PARTY_OAUTH = True
        os.environ["GOOGLE_CLIENT_ID"] = "://broken.googleusercontent.com"
        os.environ["GOOGLE_CLIENT_SECRET"] = "dummy-secret"
        with TestClient(srv.app) as client:
            h = client.get("/api/auth/oauth/health")
            assert h.status_code == 200
            hj = h.json()
            assert hj["google_client_id_valid"] is False
            assert hj["google_oauth_enabled"] is False
            assert hj["error"] == "invalid_google_client_id_format"

            st = client.get("/api/auth/google/start", follow_redirects=False)
            assert st.status_code == 302
            assert "google_client_misconfigured" in (st.headers.get("location") or "")

            me = client.get("/api/auth/me").json()
            assert me["google_oauth_enabled"] is False

        os.environ["GOOGLE_CLIENT_ID"] = "123456789012-abcDEF123456xyz.apps.googleusercontent.com"
        with TestClient(srv.app) as client2:
            hj2 = client2.get("/api/auth/oauth/health").json()
            assert hj2["google_client_id_valid"] is True
            assert hj2["google_oauth_enabled"] is True
            assert hj2["error"] is None
    finally:
        srv.ALLOW_THIRD_PARTY_OAUTH = old_oauth
        if old_cid is None:
            os.environ.pop("GOOGLE_CLIENT_ID", None)
        else:
            os.environ["GOOGLE_CLIENT_ID"] = old_cid
        if old_sec is None:
            os.environ.pop("GOOGLE_CLIENT_SECRET", None)
        else:
            os.environ["GOOGLE_CLIENT_SECRET"] = old_sec

    return {"ok": True}


def main() -> None:
    report = {
        "MEDIA_SYNC_E2E": check_media_sync_e2e_contract(),
        "PRESCHOOL_AND_TRANSCRIPT_ALIGNMENT": check_transcript_and_preschool_match(),
        "MEDIA_CLOCK_REGRESSION": check_media_clock_regression_sources(),
        "LISTENING_AND_DB_AUDIT": check_listening_content_and_db_placeholders(),
        "OAUTH_VALIDATION_HEALTH": check_oauth_validation_and_health(),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
