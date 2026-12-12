--liquibase formatted sql

--changeset arsis:0020-activity-role-default-person
--comment Optional default holder of an activity role, proposed in the attendance register.

ALTER TABLE activity_roles ADD COLUMN default_person_id INTEGER
    REFERENCES people(id) ON DELETE RESTRICT;

--rollback ALTER TABLE activity_roles DROP COLUMN default_person_id;
