--liquibase formatted sql

--changeset arsis:0019-activity-roles
--comment Special roles held in an activity (Maestro, Capobanda, ...) with an optional reimbursement bonus.

-- A configurable special role. bonus_type/bonus_value is the optional rule on the
-- reimbursement of whoever holds the role: 'percentage' is applied to the flat
-- attendance amount, 'fixed' adds an amount in euro. Both NULL: no bonus.
CREATE TABLE activity_roles (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    description TEXT,
    bonus_type TEXT CHECK (bonus_type IS NULL OR bonus_type IN ('fixed', 'percentage')),
    bonus_value NUMERIC,
    display_order INTEGER NOT NULL DEFAULT 0 CHECK (display_order >= 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    archived_at TEXT,
    archived_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    CHECK ((bonus_type IS NULL) = (bonus_value IS NULL)),
    CHECK (
        bonus_value IS NULL
        OR (bonus_value > 0 AND (bonus_type = 'fixed' OR bonus_value <= 1000))
    )
);

CREATE UNIQUE INDEX ux_activity_roles_name_active ON activity_roles (lower(name))
    WHERE archived_at IS NULL;

INSERT INTO activity_roles (name, description, display_order)
VALUES
    ('Maestro', 'Dirige la banda nell''attività.', 10),
    ('Capobanda', 'Guida la banda durante la sfilata.', 20),
    ('Presentatore', 'Presenta il programma al pubblico.', 30);

-- Who holds each role in an activity: at most one person per role.
CREATE TABLE activity_role_assignments (
    id INTEGER PRIMARY KEY,
    activity_id INTEGER NOT NULL REFERENCES activities(id) ON DELETE RESTRICT,
    role_id INTEGER NOT NULL REFERENCES activity_roles(id) ON DELETE RESTRICT,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE RESTRICT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    UNIQUE (activity_id, role_id)
);

CREATE INDEX ix_activity_role_assignments_person
    ON activity_role_assignments (person_id, activity_id);

-- Bonus snapshot of the roles held, like the other reimbursement amounts (RB-18).
ALTER TABLE activity_participants ADD COLUMN refund_role_bonus_amount NUMERIC
    CHECK (refund_role_bonus_amount IS NULL OR refund_role_bonus_amount >= 0);

--rollback ALTER TABLE activity_participants DROP COLUMN refund_role_bonus_amount;
--rollback DROP TABLE activity_role_assignments;
--rollback DROP TABLE activity_roles;
