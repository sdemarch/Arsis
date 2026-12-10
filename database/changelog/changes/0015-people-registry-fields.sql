--liquibase formatted sql

--changeset arsis:0015-people-registry-fields
--comment Registry data tracked for every person: card number and the dates of the members' book.

-- Dates are ISO strings (YYYY-MM-DD), like the other dates of the registry.
-- withdrawal_date records either a voluntary withdrawal (recesso) or an exclusion.
ALTER TABLE people ADD COLUMN membership_number TEXT;
ALTER TABLE people ADD COLUMN admission_date TEXT;
ALTER TABLE people ADD COLUMN withdrawal_date TEXT;
ALTER TABLE people ADD COLUMN registration_date TEXT;

CREATE INDEX ix_people_membership_number ON people (membership_number)
    WHERE membership_number IS NOT NULL;

--rollback DROP INDEX ix_people_membership_number;
--rollback ALTER TABLE people DROP COLUMN registration_date;
--rollback ALTER TABLE people DROP COLUMN withdrawal_date;
--rollback ALTER TABLE people DROP COLUMN admission_date;
--rollback ALTER TABLE people DROP COLUMN membership_number;
