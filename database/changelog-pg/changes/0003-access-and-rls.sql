--liquibase formatted sql

--changeset arsis:0003-access-and-rls splitStatements:false
--comment Grants and row-level security. Requires the roles arsis_app and arsis_platform (created by scripts/pg_bootstrap.py). arsis_owner owns the tables and is not subject to RLS; arsis_app sees only the association set in the transaction; arsis_platform sees everything, without needing BYPASSRLS.

DO $$
DECLARE
    t text;
    tenant_tables text[] := ARRAY[
        'app_settings', 'families', 'people', 'role_types', 'person_roles',
        'musicians', 'students', 'teachers', 'associated_contacts',
        'sections', 'instruments', 'musician_instruments',
        'places', 'activity_types', 'activity_series', 'activities',
        'activity_participants', 'activity_roles', 'activity_role_assignments',
        'courses', 'course_installment_templates', 'enrollments',
        'discount_rules', 'enrollment_discounts', 'lessons', 'lesson_attendances',
        'milestones', 'milestone_activity_types', 'milestone_resets',
        'milestone_achievements',
        'accounting_categories', 'accounting_movements', 'accounting_opening_balances'
    ];
BEGIN
    FOREACH t IN ARRAY tenant_tables LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format(
            'CREATE POLICY tenant_isolation ON %I TO arsis_app '
            'USING (association_id = arsis_current_association()) '
            'WITH CHECK (association_id = arsis_current_association())', t);
        EXECUTE format(
            'CREATE POLICY platform_access ON %I TO arsis_platform '
            'USING (true) WITH CHECK (true)', t);
        EXECUTE format(
            'GRANT SELECT, INSERT, UPDATE, DELETE ON %I TO arsis_app, arsis_platform', t);
    END LOOP;
END
$$;

-- Audit is append-only for the application. Rows without association (login,
-- platform events) can be written but are never readable by arsis_app.
ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_read ON audit_events FOR SELECT TO arsis_app
    USING (association_id = arsis_current_association());
CREATE POLICY tenant_write ON audit_events FOR INSERT TO arsis_app
    WITH CHECK (association_id IS NOT DISTINCT FROM arsis_current_association());
CREATE POLICY platform_access ON audit_events TO arsis_platform
    USING (true) WITH CHECK (true);
GRANT SELECT, INSERT ON audit_events TO arsis_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON audit_events TO arsis_platform;

-- Global tables: access decided by the backend, no RLS.
GRANT SELECT, INSERT, UPDATE ON users TO arsis_app;
GRANT SELECT ON associations TO arsis_app;
GRANT SELECT, INSERT, UPDATE ON association_memberships TO arsis_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON refresh_sessions TO arsis_app;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON users, associations, association_memberships, refresh_sessions TO arsis_platform;

GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO arsis_app, arsis_platform;
