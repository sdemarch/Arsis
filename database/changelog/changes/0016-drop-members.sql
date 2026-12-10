--liquibase formatted sql

--changeset arsis:0016-drop-members
--comment Card number and membership dates now live on people (0015): carry over what members holds, then drop it.

-- Each person takes the most recent active membership row; values already set on people win.
UPDATE people
SET membership_number = COALESCE(membership_number, (
        SELECT m.membership_number FROM members m
        JOIN person_roles r ON r.id = m.person_role_id
        WHERE r.person_id = people.id AND m.archived_at IS NULL
        ORDER BY m.membership_start_date DESC, m.id DESC LIMIT 1)),
    admission_date = COALESCE(admission_date, (
        SELECT m.membership_start_date FROM members m
        JOIN person_roles r ON r.id = m.person_role_id
        WHERE r.person_id = people.id AND m.archived_at IS NULL
        ORDER BY m.membership_start_date DESC, m.id DESC LIMIT 1)),
    withdrawal_date = COALESCE(withdrawal_date, (
        SELECT m.membership_end_date FROM members m
        JOIN person_roles r ON r.id = m.person_role_id
        WHERE r.person_id = people.id AND m.archived_at IS NULL
        ORDER BY m.membership_start_date DESC, m.id DESC LIMIT 1))
WHERE EXISTS (
    SELECT 1 FROM members m
    JOIN person_roles r ON r.id = m.person_role_id
    WHERE r.person_id = people.id AND m.archived_at IS NULL
);

DROP TRIGGER trg_members_role_update;
DROP TRIGGER trg_members_role_insert;
DROP INDEX ux_membership_number_active;
DROP TABLE members;

--rollback CREATE TABLE members (
--rollback     id INTEGER PRIMARY KEY,
--rollback     person_role_id INTEGER NOT NULL UNIQUE REFERENCES person_roles(id) ON DELETE RESTRICT,
--rollback     membership_number TEXT,
--rollback     membership_start_date TEXT NOT NULL,
--rollback     membership_end_date TEXT,
--rollback     annual_fee NUMERIC CHECK (annual_fee IS NULL OR annual_fee >= 0),
--rollback     notes TEXT,
--rollback     created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
--rollback     created_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
--rollback     updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
--rollback     updated_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
--rollback     archived_at TEXT,
--rollback     archived_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
--rollback     version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
--rollback     CHECK (membership_end_date IS NULL OR membership_end_date >= membership_start_date)
--rollback );
--rollback CREATE UNIQUE INDEX ux_membership_number_active
--rollback     ON members (membership_number COLLATE NOCASE)
--rollback     WHERE membership_number IS NOT NULL AND archived_at IS NULL;
--rollback CREATE TRIGGER trg_members_role_insert BEFORE INSERT ON members FOR EACH ROW WHEN NOT EXISTS (SELECT 1 FROM person_roles WHERE id = NEW.person_role_id AND role_type = 'member') BEGIN SELECT RAISE(ABORT, 'person_role_id is not a member role'); END;
--rollback CREATE TRIGGER trg_members_role_update BEFORE UPDATE OF person_role_id ON members FOR EACH ROW WHEN NOT EXISTS (SELECT 1 FROM person_roles WHERE id = NEW.person_role_id AND role_type = 'member') BEGIN SELECT RAISE(ABORT, 'person_role_id is not a member role'); END;
