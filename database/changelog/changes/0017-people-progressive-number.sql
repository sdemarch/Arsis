--liquibase formatted sql

--changeset arsis:0017-people-progressive-number
--comment Progressive number given to each new person; registration date set by the system on insert.

-- Assigned by the application as the highest number in use plus one, starting from 1.
-- People are archived, never deleted, so numbers are never reused.
-- People registered before this change keep a NULL number.
ALTER TABLE people ADD COLUMN progressive_number INTEGER CHECK (progressive_number >= 1);

CREATE UNIQUE INDEX ux_people_progressive_number ON people (progressive_number)
    WHERE progressive_number IS NOT NULL;

-- The registration date is now the insertion date: fill it for existing rows.
UPDATE people SET registration_date = substr(created_at, 1, 10)
WHERE registration_date IS NULL;

--rollback DROP INDEX ux_people_progressive_number;
--rollback ALTER TABLE people DROP COLUMN progressive_number;
