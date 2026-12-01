PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS vocabulary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word TEXT NOT NULL,
    pos TEXT NOT NULL DEFAULT 'noun',
    cefr TEXT NOT NULL DEFAULT 'B2',
    source TEXT NOT NULL DEFAULT 'cefr',
    tags TEXT NOT NULL DEFAULT '',
    ipa_uk TEXT NOT NULL DEFAULT '',
    ipa_us TEXT NOT NULL DEFAULT '',
    audio_url TEXT NOT NULL DEFAULT '',
    definition_en TEXT NOT NULL DEFAULT '',
    meaning_vi TEXT NOT NULL DEFAULT '',
    example_en TEXT NOT NULL DEFAULT '',
    synonyms_json TEXT NOT NULL DEFAULT '[]',
    enriched INTEGER NOT NULL DEFAULT 0,
    UNIQUE(word, pos)
);

CREATE VIRTUAL TABLE IF NOT EXISTS vocab_fts USING fts5(
    word,
    definition_en,
    meaning_vi,
    tags,
    synonyms_json,
    content='vocabulary',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS vocabulary_ai AFTER INSERT ON vocabulary BEGIN
    INSERT INTO vocab_fts(rowid, word, definition_en, meaning_vi, tags, synonyms_json)
    VALUES (new.id, new.word, new.definition_en, new.meaning_vi, new.tags, new.synonyms_json);
END;

CREATE TRIGGER IF NOT EXISTS vocabulary_ad AFTER DELETE ON vocabulary BEGIN
    INSERT INTO vocab_fts(vocab_fts, rowid, word, definition_en, meaning_vi, tags, synonyms_json)
    VALUES ('delete', old.id, old.word, old.definition_en, old.meaning_vi, old.tags, old.synonyms_json);
END;

CREATE TRIGGER IF NOT EXISTS vocabulary_au AFTER UPDATE ON vocabulary BEGIN
    INSERT INTO vocab_fts(vocab_fts, rowid, word, definition_en, meaning_vi, tags, synonyms_json)
    VALUES ('delete', old.id, old.word, old.definition_en, old.meaning_vi, old.tags, old.synonyms_json);
    INSERT INTO vocab_fts(rowid, word, definition_en, meaning_vi, tags, synonyms_json)
    VALUES (new.id, new.word, new.definition_en, new.meaning_vi, new.tags, new.synonyms_json);
END;

CREATE TABLE IF NOT EXISTS user_decks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS user_cards (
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
    FOREIGN KEY (vocab_id) REFERENCES vocabulary(id) ON DELETE CASCADE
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

CREATE TABLE IF NOT EXISTS youtube_lessons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    channel_name TEXT NOT NULL DEFAULT '',
    thumbnail_url TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Daily Conversation',
    cefr TEXT NOT NULL DEFAULT 'B1',
    duration_sec INTEGER NOT NULL DEFAULT 0,
    sentences_json TEXT NOT NULL DEFAULT '[]',
    sentence_count INTEGER NOT NULL DEFAULT 0,
    last_sentence_idx INTEGER NOT NULL DEFAULT 0,
    best_dictation_score INTEGER NOT NULL DEFAULT 0,
    best_shadowing_score INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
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

CREATE TABLE IF NOT EXISTS user_profile (
    id INTEGER PRIMARY KEY,
    streak_days INTEGER NOT NULL DEFAULT 1,
    xp INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 1,
    last_study_date TEXT NOT NULL DEFAULT (date('now', 'localtime')),
    total_minutes INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS study_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    study_date TEXT NOT NULL DEFAULT (date('now', 'localtime')),
    skill TEXT NOT NULL DEFAULT 'general',
    minutes_spent INTEGER NOT NULL DEFAULT 0,
    cards_reviewed INTEGER NOT NULL DEFAULT 0,
    xp_earned INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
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

CREATE INDEX IF NOT EXISTS idx_vocabulary_cefr ON vocabulary(cefr);
CREATE INDEX IF NOT EXISTS idx_vocabulary_tags ON vocabulary(tags);
CREATE INDEX IF NOT EXISTS idx_user_cards_status_due ON user_cards(status, next_review_date);
CREATE INDEX IF NOT EXISTS idx_study_log_date ON study_log(study_date);
CREATE INDEX IF NOT EXISTS idx_grammar_cefr_order ON grammar_modules(cefr, order_num);
CREATE INDEX IF NOT EXISTS idx_exam_sets_type_skill ON exam_sets(exam_type, skill);
