--liquibase formatted sql

--changeset arsis:0021-activity-types
--comment Activity types become a configurable catalogue with a colour; refund amounts and attendance milestones follow it.

-- The three former fixed types keep their codes, so existing activities, refund rules
-- and milestones stay valid. Comments stay outside statements: Liquibase strips them,
-- the bundled migrator keeps them, and stored DDL must match.
CREATE TABLE activity_types (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE CHECK (
        length(code) BETWEEN 1 AND 50
        AND code GLOB '[a-z]*'
        AND code NOT GLOB '*[^a-z0-9-]*'
    ),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    plural_name TEXT NOT NULL CHECK (length(trim(plural_name)) > 0),
    color TEXT NOT NULL CHECK (
        length(color) = 7 AND color GLOB '#[0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F]'
    ),
    display_order INTEGER NOT NULL DEFAULT 0 CHECK (display_order >= 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    archived_at TEXT,
    archived_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)
);

CREATE UNIQUE INDEX ux_activity_types_name_active ON activity_types (lower(name))
    WHERE archived_at IS NULL;

INSERT INTO activity_types (code, name, plural_name, color, display_order)
VALUES
    ('rehearsal', 'Prova', 'Prove', '#1D9E75', 10),
    ('concert', 'Concerto', 'Concerti', '#378ADD', 20),
    ('event', 'Processione', 'Processioni', '#BA7517', 30);

-- activities: the CHECK on type becomes a foreign key to activity_types(code).
-- Rebuilt without renaming, so the tables referencing activities stay valid; ids are kept.
CREATE TABLE _activities_0021 AS SELECT * FROM activities;
DROP TABLE activities;

CREATE TABLE activities (
    id INTEGER PRIMARY KEY,
    type TEXT NOT NULL REFERENCES activity_types(code) ON DELETE RESTRICT,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT,
    starts_at TEXT NOT NULL,
    ends_at TEXT,
    location TEXT,
    status TEXT NOT NULL DEFAULT 'planned' CHECK (
        status IN ('planned', 'confirmed', 'cancelled', 'completed')
    ),
    reference_person_id INTEGER REFERENCES people(id) ON DELETE RESTRICT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    archived_at TEXT,
    archived_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    place_id INTEGER REFERENCES places(id) ON DELETE RESTRICT,
    series_id INTEGER REFERENCES activity_series(id) ON DELETE RESTRICT,
    CHECK (ends_at IS NULL OR ends_at > starts_at)
);

INSERT INTO activities (
    id, type, title, description, starts_at, ends_at, location, status, reference_person_id,
    notes, created_at, created_by, updated_at, updated_by, archived_at, archived_by, version,
    place_id, series_id
)
SELECT
    id, type, title, description, starts_at, ends_at, location, status, reference_person_id,
    notes, created_at, created_by, updated_at, updated_by, archived_at, archived_by, version,
    place_id, series_id
FROM _activities_0021;
DROP TABLE _activities_0021;

CREATE INDEX ix_activities_starts_at ON activities (starts_at);
CREATE INDEX ix_activities_type_date ON activities (type, starts_at);
CREATE INDEX ix_activities_status_date ON activities (status, starts_at);
CREATE INDEX ix_activities_archived ON activities (archived_at);
CREATE INDEX ix_activities_place ON activities (place_id);
CREATE INDEX ix_activities_series ON activities (series_id, starts_at);

-- Refund rules: the flat amounts move under "amounts", keyed by activity type code.
-- The mileage block is unchanged; a missing one (saved before 0010) keeps its former
-- default of mileage on processions only.
UPDATE app_settings
SET value = json_object(
        'amounts', json_object(
            'rehearsal', coalesce(json_extract(value, '$.rehearsal'), '0.00'),
            'concert', coalesce(json_extract(value, '$.concert'), '0.00'),
            'event', coalesce(json_extract(value, '$.event'), '0.00')
        ),
        'mileage', json(coalesce(json_extract(value, '$.mileage'), '{"enabled_types":["event"]}'))
    ),
    description = 'Importo del rimborso per presenza registrata, per tipologia di attività, e rimborso chilometrico'
WHERE key = 'activities.refund_rules';

-- Milestones: one attendance metric, optionally limited to a set of activity types
-- (no rows: every type counts). The former per-type metrics become a one-type set.
CREATE TABLE milestone_activity_types (
    milestone_id INTEGER NOT NULL REFERENCES milestones(id) ON DELETE RESTRICT,
    activity_type TEXT NOT NULL REFERENCES activity_types(code) ON DELETE RESTRICT,
    PRIMARY KEY (milestone_id, activity_type)
);

INSERT INTO milestone_activity_types (milestone_id, activity_type)
SELECT id, CASE metric
        WHEN 'rehearsal_count' THEN 'rehearsal'
        WHEN 'concert_count' THEN 'concert'
        ELSE 'event'
    END
FROM milestones
WHERE metric IN ('rehearsal_count', 'concert_count', 'event_count');

CREATE TABLE _milestones_0021 AS SELECT * FROM milestones;
DROP TABLE milestones;

CREATE TABLE milestones (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    metric TEXT NOT NULL CHECK (metric IN ('attendance_count', 'reimbursement_total')),
    threshold NUMERIC NOT NULL CHECK (threshold > 0),
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    archived_at TEXT,
    archived_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)
);

INSERT INTO milestones (
    id, name, metric, threshold, notes, created_at, created_by, updated_at, updated_by,
    archived_at, archived_by, version
)
SELECT
    id, name,
    CASE WHEN metric = 'reimbursement_total' THEN metric ELSE 'attendance_count' END,
    threshold, notes, created_at, created_by, updated_at, updated_by,
    archived_at, archived_by, version
FROM _milestones_0021;
DROP TABLE _milestones_0021;

CREATE UNIQUE INDEX ux_milestones_name_active ON milestones (lower(name))
    WHERE archived_at IS NULL;

-- No automatic rollback: restore the pre-migration backup to undo the table rebuilds.
