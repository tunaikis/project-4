-- Met Müzesi İslam Sanatı veritabanı (SQLite)
-- Tablolar IF NOT EXISTS ile kurulur: yeniden yüklemede eser tabloları yenilenir,
-- çalıştırma geçmişi, kurallar ve bildirimler korunur.

PRAGMA foreign_keys = ON;

-- ------------------------------------------------------------ Eser verisi

CREATE TABLE IF NOT EXISTS countries (
    country_id INTEGER PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS objects (
    object_id              INTEGER PRIMARY KEY,          -- Met Object ID
    object_number          TEXT,
    title                  TEXT,
    object_name            TEXT,
    link_resource          TEXT,
    classification_main    TEXT,
    classification_sub     TEXT,
    date_text              TEXT,                         -- ham tarih metni
    year_begin             INTEGER,
    year_end               INTEGER,
    met_year_begin         INTEGER,                      -- doğrulama için
    met_year_end           INTEGER,
    date_matches_met       BOOLEAN,
    date_is_approx         BOOLEAN NOT NULL,
    date_is_uncertain      BOOLEAN NOT NULL,
    date_has_hijri         BOOLEAN NOT NULL,
    century                INTEGER,                      -- 19 = 19. yüzyıl, -1 = MÖ 1. yüzyıl
    country_id             INTEGER NOT NULL REFERENCES countries (country_id),
    country_raw            TEXT,
    country_is_uncertain   BOOLEAN NOT NULL,
    medium_raw             TEXT,
    technique              TEXT,
    main_material          TEXT,
    height_cm              REAL CHECK (height_cm > 0),
    width_cm               REAL CHECK (width_cm > 0),
    depth_cm               REAL CHECK (depth_cm > 0),
    diameter_cm            REAL CHECK (diameter_cm > 0),
    length_cm              REAL CHECK (length_cm > 0),
    weight_kg              REAL CHECK (weight_kg > 0),
    dimension_unit_assumed BOOLEAN NOT NULL,             -- birim yazılmamıştı, cm varsayıldı
    gallery_number         TEXT,
    is_on_view             BOOLEAN NOT NULL,             -- VARSAYIM: galeri doluysa sergide
    is_public_domain       BOOLEAN NOT NULL,
    is_highlight           BOOLEAN NOT NULL,
    accession_year         INTEGER,
    metadata_date          TEXT,                         -- YYYY-AA-GG
    CHECK (year_begin <= year_end)
);

-- artist_id: ad + doğum + ölüm yılından üretilir. Met'in Constituent ID'si CSV'de
-- kesik ve birleşik olduğu için anahtar olamaz (bkz. CLEANING_REPORT.md, adım 17).
CREATE TABLE IF NOT EXISTS artists (
    artist_id    INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL,
    nationality  TEXT,
    begin_year   INTEGER,
    end_year     INTEGER,
    gender       TEXT
);

CREATE TABLE IF NOT EXISTS object_artists (
    object_id INTEGER NOT NULL REFERENCES objects (object_id),
    artist_id INTEGER NOT NULL REFERENCES artists (artist_id),
    role      TEXT NOT NULL,
    PRIMARY KEY (object_id, artist_id, role)
);

CREATE TABLE IF NOT EXISTS object_materials (
    object_id INTEGER NOT NULL REFERENCES objects (object_id),
    material  TEXT NOT NULL,
    is_main   BOOLEAN NOT NULL,
    PRIMARY KEY (object_id, material)
);

-- ------------------------------------------------------------ Pipeline kayıtları

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id      INTEGER PRIMARY KEY,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    rows_raw    INTEGER,
    rows_clean  INTEGER,
    rows_loaded INTEGER,
    status      TEXT NOT NULL CHECK (status IN ('success', 'failed')),
    source      TEXT NOT NULL CHECK (source IN ('full', 'api_update')),
    data_as_of  TEXT,                                    -- verinin güncel olduğu tarih
    error       TEXT
);

CREATE TABLE IF NOT EXISTS cleaning_log (
    run_id                INTEGER NOT NULL REFERENCES pipeline_runs (run_id),
    step_no               INTEGER NOT NULL,
    step_name             TEXT NOT NULL,
    columns               TEXT NOT NULL,                 -- JSON
    problem               TEXT NOT NULL,
    fix                   TEXT NOT NULL,
    rows_affected         INTEGER NOT NULL,
    rows_affected_islamic INTEGER NOT NULL,
    examples_before       TEXT NOT NULL,                 -- JSON
    examples_after        TEXT NOT NULL,                 -- JSON
    details               TEXT NOT NULL,                 -- JSON, adıma özel ölçümler
    seconds               REAL,
    PRIMARY KEY (run_id, step_no)
);

-- Rapor ve web sayfalarının kullandığı ölçümler (süreler, ham veri profili, kontroller)
CREATE TABLE IF NOT EXISTS pipeline_metrics (
    run_id INTEGER NOT NULL REFERENCES pipeline_runs (run_id),
    name   TEXT NOT NULL,
    value  TEXT NOT NULL,                                -- JSON
    PRIMARY KEY (run_id, name)
);

-- ------------------------------------------------------------ Bildirimler

CREATE TABLE IF NOT EXISTS alert_rules (
    rule_id    INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    rule_type  TEXT NOT NULL CHECK (
        rule_type IN ('new_object', 'became_public_domain', 'on_view_changed', 'data_quality')
    ),
    params     TEXT NOT NULL DEFAULT '{}',               -- JSON
    is_active  BOOLEAN NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    notification_id INTEGER PRIMARY KEY,
    rule_id         INTEGER REFERENCES alert_rules (rule_id) ON DELETE SET NULL,
    object_id       INTEGER REFERENCES objects (object_id),
    kind            TEXT NOT NULL,
    message         TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    is_read         BOOLEAN NOT NULL DEFAULT 0,
    telegram_sent   BOOLEAN NOT NULL DEFAULT 0
);

-- ------------------------------------------------------------ İndeksler

CREATE INDEX IF NOT EXISTS idx_objects_country ON objects (country_id);
CREATE INDEX IF NOT EXISTS idx_objects_century ON objects (century);
CREATE INDEX IF NOT EXISTS idx_objects_main_material ON objects (main_material);
CREATE INDEX IF NOT EXISTS idx_objects_classification ON objects (classification_main);
CREATE INDEX IF NOT EXISTS idx_object_artists_artist ON object_artists (artist_id);
CREATE INDEX IF NOT EXISTS idx_object_materials_material ON object_materials (material);
CREATE INDEX IF NOT EXISTS idx_notifications_unread ON notifications (is_read);
