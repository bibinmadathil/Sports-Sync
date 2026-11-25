-- ============================================================================
-- SPORTSYNC: Centralized College Sports Day Event, Results & Leaderboard
-- PL/SQL STORED PROCEDURES (DBMS Syllabus Requirement)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- PROCEDURE 1: Register Student for an Individual Event
-- ----------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_register_participant (
    p_event_id    IN NUMBER,
    p_student_id  IN NUMBER,
    p_status_msg  OUT VARCHAR2
) AS
    v_event_status  SPORTS_EVENT.Status%TYPE;
    v_event_type    SPORTS_EVENT.Event_Type%TYPE;
    v_existing_cnt  NUMBER := 0;
    
    e_invalid_event EXCEPTION;
    e_not_open      EXCEPTION;
    e_not_individual EXCEPTION;
    e_already_reg   EXCEPTION;
BEGIN
    -- 1. Check event exists and retrieve properties
    BEGIN
        SELECT Status, Event_Type 
        INTO v_event_status, v_event_type
        FROM SPORTS_EVENT 
        WHERE Event_ID = p_event_id;
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RAISE e_invalid_event;
    END;

    -- 2. Validate Event Type
    IF v_event_type != 'INDIVIDUAL' THEN
        RAISE e_not_individual;
    END IF;

    -- 3. Check if registration is open
    IF v_event_status NOT IN ('UPCOMING', 'REGISTRATION_OPEN') THEN
        RAISE e_not_open;
    END IF;

    -- 4. Check for duplicate registration
    SELECT COUNT(*) INTO v_existing_cnt
    FROM EVENT_REGISTRATION
    WHERE Event_ID = p_event_id AND Student_ID = p_student_id;

    IF v_existing_cnt > 0 THEN
        RAISE e_already_reg;
    END IF;

    -- 5. Insert registration
    INSERT INTO EVENT_REGISTRATION (Event_ID, Student_ID, Registration_Date, Status)
    VALUES (p_event_id, p_student_id, SYSDATE, 'APPROVED');

    COMMIT;
    p_status_msg := 'SUCCESS: Student registered successfully.';

EXCEPTION
    WHEN e_invalid_event THEN
        ROLLBACK;
        p_status_msg := 'ERROR: Event ID does not exist.';
    WHEN e_not_individual THEN
        ROLLBACK;
        p_status_msg := 'ERROR: Event is a team event. Register via team registration.';
    WHEN e_not_open THEN
        ROLLBACK;
        p_status_msg := 'ERROR: Event registration is closed or event is cancelled.';
    WHEN e_already_reg THEN
        ROLLBACK;
        p_status_msg := 'ERROR: Student is already registered for this event.';
    WHEN OTHERS THEN
        ROLLBACK;
        p_status_msg := 'ERROR: ' || SQLERRM;
END sp_register_participant;
/

-- ----------------------------------------------------------------------------
-- PROCEDURE 2: Submit Event Result (By Coordinator)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_submit_event_result (
    p_event_id    IN NUMBER,
    p_student_id  IN NUMBER,
    p_team_id     IN NUMBER,
    p_position    IN NUMBER,
    p_performance IN VARCHAR2,
    p_result_id   OUT NUMBER,
    p_status_msg  OUT VARCHAR2
) AS
    e_invalid_participant EXCEPTION;
    e_invalid_pos         EXCEPTION;
BEGIN
    -- Validate position
    IF p_position NOT IN (1, 2, 3) THEN
        RAISE e_invalid_pos;
    END IF;

    -- Validate that either student or team is provided, not both or neither
    IF (p_student_id IS NULL AND p_team_id IS NULL) OR 
       (p_student_id IS NOT NULL AND p_team_id IS NOT NULL) THEN
        RAISE e_invalid_participant;
    END IF;

    -- Insert pending result
    INSERT INTO EVENT_RESULT (Event_ID, Student_ID, Team_ID, Position, Performance, Result_Status)
    VALUES (p_event_id, p_student_id, p_team_id, p_position, p_performance, 'PENDING')
    RETURNING Result_ID INTO p_result_id;

    COMMIT;
    p_status_msg := 'SUCCESS: Result submitted for administrator approval.';

EXCEPTION
    WHEN e_invalid_pos THEN
        ROLLBACK;
        p_status_msg := 'ERROR: Position must be 1 (Gold), 2 (Silver), or 3 (Bronze).';
    WHEN e_invalid_participant THEN
        ROLLBACK;
        p_status_msg := 'ERROR: Exactly one of Student_ID or Team_ID must be specified.';
    WHEN DUP_VAL_ON_INDEX THEN
        ROLLBACK;
        p_status_msg := 'ERROR: A result has already been submitted for this event position.';
    WHEN OTHERS THEN
        ROLLBACK;
        p_status_msg := 'ERROR: ' || SQLERRM;
END sp_submit_event_result;
/

-- ----------------------------------------------------------------------------
-- PROCEDURE 3: Calculate and Allocate Department Points
-- ----------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_calculate_points (
    p_result_id  IN NUMBER,
    p_status_msg OUT VARCHAR2
) AS
    v_event_id    NUMBER;
    v_student_id  NUMBER;
    v_team_id     NUMBER;
    v_position    NUMBER;
    v_dept_id     NUMBER;
    v_points      NUMBER := 0;
    v_score_count NUMBER := 0;
    
    e_no_result   EXCEPTION;
    e_no_rule     EXCEPTION;
    e_dup_score   EXCEPTION;
BEGIN
    -- 1. Fetch result details
    BEGIN
        SELECT Event_ID, Student_ID, Team_ID, Position
        INTO v_event_id, v_student_id, v_team_id, v_position
        FROM EVENT_RESULT
        WHERE Result_ID = p_result_id AND Result_Status = 'APPROVED';
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RAISE e_no_result;
    END;

    -- 2. Check if score already exists for this result
    SELECT COUNT(*) INTO v_score_count
    FROM DEPARTMENT_SCORE
    WHERE Result_ID = p_result_id;

    IF v_score_count > 0 THEN
        RAISE e_dup_score;
    END IF;

    -- 3. Determine Department ID
    IF v_student_id IS NOT NULL THEN
        SELECT Department_ID INTO v_dept_id
        FROM STUDENT
        WHERE Student_ID = v_student_id;
    ELSE
        SELECT Department_ID INTO v_dept_id
        FROM TEAM
        WHERE Team_ID = v_team_id;
    END IF;

    -- 4. Get Points from Scoring Rule
    BEGIN
        SELECT Points INTO v_points
        FROM SCORING_RULE
        WHERE Position = v_position;
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RAISE e_no_rule;
    END;

    -- 5. Insert Department Score
    INSERT INTO DEPARTMENT_SCORE (Department_ID, Event_ID, Points, Result_ID, Updated_Date)
    VALUES (v_dept_id, v_event_id, v_points, p_result_id, SYSDATE);

    -- 6. Mark Event as COMPLETED if positions 1, 2, 3 are all approved
    DECLARE
        v_approved_count NUMBER;
    BEGIN
        SELECT COUNT(*) INTO v_approved_count
        FROM EVENT_RESULT
        WHERE Event_ID = v_event_id AND Result_Status = 'APPROVED';

        IF v_approved_count >= 3 THEN
            UPDATE SPORTS_EVENT SET Status = 'COMPLETED' WHERE Event_ID = v_event_id;
        END IF;
    END;

    COMMIT;
    p_status_msg := 'SUCCESS: ' || v_points || ' points allocated to Department ' || v_dept_id;

EXCEPTION
    WHEN e_no_result THEN
        ROLLBACK;
        p_status_msg := 'ERROR: Result not found or not in APPROVED status.';
    WHEN e_dup_score THEN
        ROLLBACK;
        p_status_msg := 'ERROR: Department score already allocated for this result.';
    WHEN e_no_rule THEN
        ROLLBACK;
        p_status_msg := 'ERROR: No scoring rule defined for position ' || v_position;
    WHEN OTHERS THEN
        ROLLBACK;
        p_status_msg := 'ERROR: ' || SQLERRM;
END sp_calculate_points;
/

-- ----------------------------------------------------------------------------
-- PROCEDURE 4: Approve Submitted Result & Trigger Point Allocation
-- ----------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_approve_result (
    p_result_id   IN NUMBER,
    p_admin_id    IN NUMBER,
    p_decision    IN VARCHAR2, -- 'APPROVED', 'REJECTED'
    p_remarks     IN VARCHAR2,
    p_status_msg  OUT VARCHAR2
) AS
    v_calc_msg    VARCHAR2(255);
    e_bad_decision EXCEPTION;
BEGIN
    IF p_decision NOT IN ('APPROVED', 'REJECTED') THEN
        RAISE e_bad_decision;
    END IF;

    -- 1. Update Result Status
    UPDATE EVENT_RESULT
    SET Result_Status = p_decision
    WHERE Result_ID = p_result_id;

    -- 2. Insert into Approval Audit
    INSERT INTO RESULT_APPROVAL (Result_ID, Approved_By, Approval_Status, Approved_Date, Remarks)
    VALUES (p_result_id, p_admin_id, p_decision, SYSDATE, p_remarks);

    -- 3. If approved, calculate department points
    IF p_decision = 'APPROVED' THEN
        sp_calculate_points(p_result_id, v_calc_msg);
        p_status_msg := 'SUCCESS: Result approved. ' || v_calc_msg;
    ELSE
        COMMIT;
        p_status_msg := 'SUCCESS: Result rejected.';
    END IF;

EXCEPTION
    WHEN e_bad_decision THEN
        ROLLBACK;
        p_status_msg := 'ERROR: Decision must be APPROVED or REJECTED.';
    WHEN OTHERS THEN
        ROLLBACK;
        p_status_msg := 'ERROR: ' || SQLERRM;
END sp_approve_result;
/
