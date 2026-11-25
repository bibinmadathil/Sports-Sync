-- ============================================================================
-- SPORTSYNC: Centralized College Sports Day Event, Results & Leaderboard
-- PL/SQL TRIGGERS (DBMS Syllabus Requirement)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- TRIGGER 1: Audit Event Status Transitions into EVENT_STATUS_HISTORY
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TRIGGER trg_audit_event_status
AFTER UPDATE OF Status ON SPORTS_EVENT
FOR EACH ROW
WHEN (OLD.Status IS DISTINCT FROM NEW.Status)
BEGIN
    INSERT INTO EVENT_STATUS_HISTORY (
        Event_ID,
        Old_Status,
        New_Status,
        Updated_By,
        Updated_Date
    ) VALUES (
        :NEW.Event_ID,
        :OLD.Status,
        :NEW.Status,
        1, -- Default system/admin user ID
        SYSDATE
    );
END trg_audit_event_status;
/

-- ----------------------------------------------------------------------------
-- TRIGGER 2: Prevent Duplicate Student Registration for the Same Event
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TRIGGER trg_prevent_dup_registration
BEFORE INSERT ON EVENT_REGISTRATION
FOR EACH ROW
DECLARE
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count
    FROM EVENT_REGISTRATION
    WHERE Event_ID = :NEW.Event_ID AND Student_ID = :NEW.Student_ID;

    IF v_count > 0 THEN
        RAISE_APPLICATION_ERROR(-20001, 'Student is already registered for this sports event.');
    END IF;
END trg_prevent_dup_registration;
/

-- ----------------------------------------------------------------------------
-- TRIGGER 3: Enforce Participant Integrity on Event Result
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TRIGGER trg_validate_event_result
BEFORE INSERT OR UPDATE ON EVENT_RESULT
FOR EACH ROW
BEGIN
    -- Ensure exactly one participant type is selected
    IF (:NEW.Student_ID IS NULL AND :NEW.Team_ID IS NULL) THEN
        RAISE_APPLICATION_ERROR(-20002, 'Result must link to either a Student or a Team.');
    END IF;

    IF (:NEW.Student_ID IS NOT NULL AND :NEW.Team_ID IS NOT NULL) THEN
        RAISE_APPLICATION_ERROR(-20003, 'Result cannot link to both a Student and a Team simultaneously.');
    END IF;

    -- Validate position
    IF :NEW.Position NOT IN (1, 2, 3) THEN
        RAISE_APPLICATION_ERROR(-20004, 'Event result position must be 1, 2, or 3.');
    END IF;
END trg_validate_event_result;
/

-- ----------------------------------------------------------------------------
-- TRIGGER 4: Auto-update Timestamp on Department Score
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TRIGGER trg_dept_score_timestamp
BEFORE UPDATE ON DEPARTMENT_SCORE
FOR EACH ROW
BEGIN
    :NEW.Updated_Date := SYSDATE;
END trg_dept_score_timestamp;
/
