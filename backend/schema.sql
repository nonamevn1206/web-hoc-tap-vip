PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS vocab (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word TEXT NOT NULL,
    ipa_uk TEXT NOT NULL DEFAULT '',
    ipa_us TEXT NOT NULL DEFAULT '',
    syllables TEXT NOT NULL DEFAULT '',
    phonics_breakdown TEXT NOT NULL DEFAULT '',
    pos TEXT NOT NULL DEFAULT 'noun',
    cefr TEXT NOT NULL DEFAULT 'B2',
    meaning_vi TEXT NOT NULL DEFAULT '',
    meaning_en TEXT NOT NULL DEFAULT '',
    example TEXT NOT NULL DEFAULT '',
    audio_uk_url TEXT NOT NULL DEFAULT '',
    audio_us_url TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '',
    enriched INTEGER NOT NULL DEFAULT 0,
    UNIQUE(word, pos)
);

CREATE VIRTUAL TABLE IF NOT EXISTS vocab_fts USING fts5(
    word,
    ipa_uk,
    ipa_us,
    syllables,
    phonics_breakdown,
    pos,
    cefr,
    meaning_vi,
    meaning_en,
    example,
    tags,
    content='vocab',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS vocab_ai AFTER INSERT ON vocab BEGIN
    INSERT INTO vocab_fts(rowid, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, tags)
    VALUES (new.id, new.word, new.ipa_uk, new.ipa_us, new.syllables, new.phonics_breakdown, new.pos, new.cefr, new.meaning_vi, new.meaning_en, new.example, new.tags);
END;

CREATE TRIGGER IF NOT EXISTS vocab_ad AFTER DELETE ON vocab BEGIN
    INSERT INTO vocab_fts(vocab_fts, rowid, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, tags)
    VALUES ('delete', old.id, old.word, old.ipa_uk, old.ipa_us, old.syllables, old.phonics_breakdown, old.pos, old.cefr, old.meaning_vi, old.meaning_en, old.example, old.tags);
END;

CREATE TRIGGER IF NOT EXISTS vocab_au AFTER UPDATE ON vocab BEGIN
    INSERT INTO vocab_fts(vocab_fts, rowid, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, tags)
    VALUES ('delete', old.id, old.word, old.ipa_uk, old.ipa_us, old.syllables, old.phonics_breakdown, old.pos, old.cefr, old.meaning_vi, old.meaning_en, old.example, old.tags);
    INSERT INTO vocab_fts(rowid, word, ipa_uk, ipa_us, syllables, phonics_breakdown, pos, cefr, meaning_vi, meaning_en, example, tags)
    VALUES (new.id, new.word, new.ipa_uk, new.ipa_us, new.syllables, new.phonics_breakdown, new.pos, new.cefr, new.meaning_vi, new.meaning_en, new.example, new.tags);
END;

CREATE TABLE IF NOT EXISTS ipa_phonemes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL,
    name_vi TEXT NOT NULL,
    mouth_diagram_svg TEXT NOT NULL DEFAULT '',
    tongue_lip_guide_vi TEXT NOT NULL DEFAULT '',
    spelling_patterns_json TEXT NOT NULL DEFAULT '[]',
    minimal_pairs_json TEXT NOT NULL DEFAULT '[]',
    example_words_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS user_decks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS srs_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    deck_id INTEGER NOT NULL,
    vocab_id INTEGER NOT NULL UNIQUE,
    ease_factor REAL NOT NULL DEFAULT 2.5,
    interval INTEGER NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    next_review_date TEXT NOT NULL DEFAULT (date('now', 'localtime')),
    status TEXT NOT NULL DEFAULT 'learning',
    last_reviewed_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (deck_id) REFERENCES user_decks(id) ON DELETE CASCADE,
    FOREIGN KEY (vocab_id) REFERENCES vocab(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    channel_name TEXT NOT NULL DEFAULT '',
    thumbnail_url TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '',
    cefr TEXT NOT NULL DEFAULT 'B1',
    duration_sec INTEGER NOT NULL DEFAULT 0,
    has_transcript INTEGER NOT NULL DEFAULT 0,
    sentence_count INTEGER NOT NULL DEFAULT 0,
    last_sentence_idx INTEGER NOT NULL DEFAULT 0,
    best_dictation_score REAL NOT NULL DEFAULT 0,
    best_shadowing_score REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS video_segments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_ref_id INTEGER NOT NULL,
    idx INTEGER NOT NULL,
    start_sec REAL NOT NULL DEFAULT 0,
    duration_sec REAL NOT NULL DEFAULT 2.5,
    text TEXT NOT NULL,
    cefr TEXT NOT NULL DEFAULT 'B1',
    UNIQUE(video_ref_id, idx),
    FOREIGN KEY (video_ref_id) REFERENCES videos(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS grammar_modules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    cefr TEXT NOT NULL,
    order_num INTEGER NOT NULL,
    title_vi TEXT NOT NULL,
    title_en TEXT NOT NULL,
    summary_vi TEXT NOT NULL,
    formula TEXT NOT NULL,
    explanation_vi TEXT NOT NULL,
    traps_vi TEXT NOT NULL,
    examples_json TEXT NOT NULL DEFAULT '[]',
    exercises_json TEXT NOT NULL DEFAULT '[]',
    completed INTEGER NOT NULL DEFAULT 0,
    best_score INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS skill_tracks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    skill TEXT NOT NULL,
    unit_number INTEGER NOT NULL,
    phase_vi TEXT NOT NULL,
    title_vi TEXT NOT NULL,
    subtitle_vi TEXT NOT NULL DEFAULT '',
    duration_mins INTEGER NOT NULL DEFAULT 15,
    guide_vi TEXT NOT NULL DEFAULT '',
    cloze_template_json TEXT NOT NULL DEFAULT '{}',
    frameworks_json TEXT NOT NULL DEFAULT '[]',
    fillers_json TEXT NOT NULL DEFAULT '[]',
    exercise_json TEXT NOT NULL DEFAULT '{}',
    completed INTEGER NOT NULL DEFAULT 0,
    best_score REAL NOT NULL DEFAULT 0,
    UNIQUE(skill, unit_number)
);

CREATE TABLE IF NOT EXISTS exam_sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    exam_type TEXT NOT NULL,
    skill TEXT NOT NULL,
    title TEXT NOT NULL,
    subtitle_vi TEXT NOT NULL DEFAULT '',
    duration_mins INTEGER NOT NULL DEFAULT 20,
    difficulty_label TEXT NOT NULL DEFAULT 'Band 7.0+',
    content_json TEXT NOT NULL DEFAULT '{}',
    questions_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS exam_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_id INTEGER NOT NULL,
    exam_type TEXT NOT NULL,
    skill TEXT NOT NULL,
    score_raw REAL NOT NULL DEFAULT 0,
    score_converted REAL NOT NULL DEFAULT 0,
    max_score REAL NOT NULL DEFAULT 0,
    duration_sec INTEGER NOT NULL DEFAULT 0,
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (exam_id) REFERENCES exam_sets(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS weak_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tag TEXT NOT NULL UNIQUE,
    label_vi TEXT NOT NULL,
    miss_count INTEGER NOT NULL DEFAULT 0,
    total_attempts INTEGER NOT NULL DEFAULT 0,
    last_missed_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS study_activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    study_date TEXT NOT NULL DEFAULT (date('now', 'localtime')),
    skill TEXT NOT NULL DEFAULT 'general',
    minutes_spent INTEGER NOT NULL DEFAULT 0,
    cards_reviewed INTEGER NOT NULL DEFAULT 0,
    xp_earned INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS user_profile (
    id INTEGER PRIMARY KEY,
    streak_days INTEGER NOT NULL DEFAULT 1,
    xp INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 1,
    last_study_date TEXT NOT NULL DEFAULT (date('now', 'localtime')),
    total_minutes INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS roadmap_days (
    day_number INTEGER PRIMARY KEY,
    phase_vi TEXT NOT NULL,
    title_vi TEXT NOT NULL,
    focus_skill TEXT NOT NULL,
    description_vi TEXT NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_vocab_word_lower ON vocab(lower(word));
CREATE INDEX IF NOT EXISTS idx_vocab_cefr ON vocab(cefr);
CREATE INDEX IF NOT EXISTS idx_vocab_tags ON vocab(tags);
CREATE INDEX IF NOT EXISTS idx_srs_cards_status_due ON srs_cards(status, next_review_date);
CREATE INDEX IF NOT EXISTS idx_videos_tags ON videos(tags);
CREATE INDEX IF NOT EXISTS idx_videos_cefr ON videos(cefr);
CREATE INDEX IF NOT EXISTS idx_videos_has_tr ON videos(has_transcript, id);
CREATE INDEX IF NOT EXISTS idx_video_segments_ref ON video_segments(video_ref_id, idx);
CREATE INDEX IF NOT EXISTS idx_grammar_cefr_order ON grammar_modules(cefr, order_num);
CREATE INDEX IF NOT EXISTS idx_skill_tracks_skill_unit ON skill_tracks(skill, unit_number);
CREATE INDEX IF NOT EXISTS idx_exam_sets_type_skill ON exam_sets(exam_type, skill);
CREATE INDEX IF NOT EXISTS idx_study_activity_date ON study_activity(study_date);
