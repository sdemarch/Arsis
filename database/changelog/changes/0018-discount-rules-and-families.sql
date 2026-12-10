--liquibase formatted sql

--changeset arsis:0018-discount-rules-and-families
--comment Family groups of people and configurable discount rules applied to course enrollments.

-- A family groups people (siblings) for the sibling discount. It carries no data of
-- its own: a person belongs to at most one family through people.family_id.
CREATE TABLE families (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER REFERENCES users(id) ON DELETE RESTRICT
);

ALTER TABLE people ADD COLUMN family_id INTEGER REFERENCES families(id) ON DELETE RESTRICT;

CREATE INDEX ix_people_family ON people (family_id) WHERE family_id IS NOT NULL;

-- condition_type: 'sibling' = another family member has an active enrollment in the
-- same period; 'age_under' = the student is younger than max_age on the start date.
-- course_id NULL means the rule applies to every course.
CREATE TABLE discount_rules (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    condition_type TEXT NOT NULL CHECK (condition_type IN ('sibling', 'age_under')),
    max_age INTEGER CHECK (max_age IS NULL OR max_age BETWEEN 1 AND 120),
    discount_type TEXT NOT NULL CHECK (discount_type IN ('fixed', 'percentage')),
    value NUMERIC NOT NULL,
    course_id INTEGER REFERENCES courses(id) ON DELETE RESTRICT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    archived_at TEXT,
    archived_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    CHECK ((condition_type = 'age_under') = (max_age IS NOT NULL)),
    CHECK (
        (discount_type = 'percentage' AND value > 0 AND value <= 100)
        OR (discount_type = 'fixed' AND value > 0)
    )
);

-- Annual fee agreed when the student enrolled: later changes to the course fee
-- do not alter existing enrollments.
ALTER TABLE enrollments ADD COLUMN annual_fee NUMERIC CHECK (annual_fee IS NULL OR annual_fee >= 0);

UPDATE enrollments
SET annual_fee = (SELECT c.annual_fee FROM courses c WHERE c.id = enrollments.course_id);

-- A discount row with rule_id is automatic and follows the rules; one without is a
-- manual override that recalculation never changes. amount is the discount in euro.
ALTER TABLE enrollment_discounts ADD COLUMN rule_id INTEGER
    REFERENCES discount_rules(id) ON DELETE RESTRICT;
ALTER TABLE enrollment_discounts ADD COLUMN amount NUMERIC CHECK (amount IS NULL OR amount >= 0);

--rollback ALTER TABLE enrollment_discounts DROP COLUMN amount;
--rollback ALTER TABLE enrollment_discounts DROP COLUMN rule_id;
--rollback ALTER TABLE enrollments DROP COLUMN annual_fee;
--rollback DROP TABLE discount_rules;
--rollback DROP INDEX ix_people_family;
--rollback ALTER TABLE people DROP COLUMN family_id;
--rollback DROP TABLE families;
