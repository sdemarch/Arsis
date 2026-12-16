--liquibase formatted sql

--changeset arsis:0002-role-triggers splitStatements:false
--comment Role checks ported from the SQLite triggers. The services validate first; these are the database backstop. Composite foreign keys already keep each referenced row in the same association.

CREATE FUNCTION arsis_check_person_role_type() RETURNS trigger
    LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM person_roles
        WHERE id = NEW.person_role_id AND role_type = TG_ARGV[0]
    ) THEN
        RAISE EXCEPTION 'person_role_id is not a % role', TG_ARGV[0]
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_musicians_role
    BEFORE INSERT OR UPDATE OF person_role_id ON musicians
    FOR EACH ROW EXECUTE FUNCTION arsis_check_person_role_type('musician');
CREATE TRIGGER trg_students_role
    BEFORE INSERT OR UPDATE OF person_role_id ON students
    FOR EACH ROW EXECUTE FUNCTION arsis_check_person_role_type('student');
CREATE TRIGGER trg_teachers_role
    BEFORE INSERT OR UPDATE OF person_role_id ON teachers
    FOR EACH ROW EXECUTE FUNCTION arsis_check_person_role_type('teacher');

-- Active role of a person on a given day; NULL day means "has any active,
-- non-archived role" without date bounds.
CREATE FUNCTION arsis_has_active_role(p_person_id bigint, p_role text, p_on date)
    RETURNS boolean
    LANGUAGE sql STABLE AS $$
    SELECT EXISTS (
        SELECT 1 FROM person_roles
        WHERE person_id = p_person_id
          AND role_type = p_role
          AND status = 'active'
          AND archived_at IS NULL
          AND (p_on IS NULL OR (start_date <= p_on AND (end_date IS NULL OR end_date >= p_on)))
    )
$$;

CREATE FUNCTION arsis_check_course_teacher() RETURNS trigger
    LANGUAGE plpgsql AS $$
BEGIN
    IF NOT arsis_has_active_role(
        NEW.teacher_person_id, 'teacher', COALESCE(NEW.valid_from, current_date)
    ) THEN
        RAISE EXCEPTION 'teacher_person_id has no active teacher role'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_courses_teacher
    BEFORE INSERT OR UPDATE OF teacher_person_id, valid_from ON courses
    FOR EACH ROW EXECUTE FUNCTION arsis_check_course_teacher();

CREATE FUNCTION arsis_check_enrollment_student() RETURNS trigger
    LANGUAGE plpgsql AS $$
BEGIN
    IF NOT arsis_has_active_role(NEW.student_person_id, 'student', NEW.starts_on) THEN
        RAISE EXCEPTION 'student_person_id has no active student role'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_enrollments_student
    BEFORE INSERT OR UPDATE OF student_person_id, starts_on ON enrollments
    FOR EACH ROW EXECUTE FUNCTION arsis_check_enrollment_student();

-- starts_at is UTC and the local day is only known to the client, so the
-- database checks the role without date bounds; the service checks the date.
CREATE FUNCTION arsis_check_lesson_teacher() RETURNS trigger
    LANGUAGE plpgsql AS $$
BEGIN
    IF NOT arsis_has_active_role(NEW.teacher_person_id, 'teacher', NULL) THEN
        RAISE EXCEPTION 'teacher_person_id has no active teacher role'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_lessons_teacher
    BEFORE INSERT OR UPDATE OF teacher_person_id, starts_at ON lessons
    FOR EACH ROW EXECUTE FUNCTION arsis_check_lesson_teacher();

CREATE FUNCTION arsis_check_attendance_student() RETURNS trigger
    LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM person_roles
        WHERE person_id = NEW.student_person_id
          AND role_type = 'student'
          AND archived_at IS NULL
    ) THEN
        RAISE EXCEPTION 'student_person_id has no student role'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_lesson_attendances_student
    BEFORE INSERT OR UPDATE OF student_person_id ON lesson_attendances
    FOR EACH ROW EXECUTE FUNCTION arsis_check_attendance_student();
