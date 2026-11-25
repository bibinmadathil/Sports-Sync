-- ============================================================================
-- SPORTSYNC: Centralized College Sports Day Event, Results & Leaderboard
-- PL/SQL FUNCTIONS (DBMS Syllabus Requirement)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- FUNCTION 1: Get Total Points for a Department
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_get_department_points (
    p_department_id IN NUMBER
) RETURN NUMBER AS
    v_total_points NUMBER := 0;
BEGIN
    SELECT NVL(SUM(Points), 0)
    INTO v_total_points
    FROM DEPARTMENT_SCORE
    WHERE Department_ID = p_department_id;

    RETURN v_total_points;
EXCEPTION
    WHEN OTHERS THEN
        RETURN 0;
END fn_get_department_points;
/

-- ----------------------------------------------------------------------------
-- FUNCTION 2: Get Department Rank (Applying Points & Gold Medal Tie-Breaker)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_get_department_rank (
    p_department_id IN NUMBER
) RETURN NUMBER AS
    v_rank NUMBER := 0;
BEGIN
    WITH DeptAggregates AS (
        SELECT 
            d.Department_ID,
            NVL(SUM(ds.Points), 0) AS Total_Points,
            COUNT(CASE WHEN er.Position = 1 THEN 1 END) AS Gold_Count
        FROM DEPARTMENT d
        LEFT JOIN DEPARTMENT_SCORE ds ON d.Department_ID = ds.Department_ID
        LEFT JOIN EVENT_RESULT er ON ds.Result_ID = er.Result_ID AND er.Position = 1
        GROUP BY d.Department_ID
    ),
    RankedDepts AS (
        SELECT 
            Department_ID,
            DENSE_RANK() OVER (ORDER BY Total_Points DESC, Gold_Count DESC) AS Dept_Rank
        FROM DeptAggregates
    )
    SELECT Dept_Rank INTO v_rank
    FROM RankedDepts
    WHERE Department_ID = p_department_id;

    RETURN v_rank;
EXCEPTION
    WHEN OTHERS THEN
        RETURN 0;
END fn_get_department_rank;
/

-- ----------------------------------------------------------------------------
-- FUNCTION 3: Get Event Winner Name (Student or Team)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_get_event_winner (
    p_event_id IN NUMBER
) RETURN VARCHAR2 AS
    v_winner_name VARCHAR2(150);
BEGIN
    SELECT 
        CASE 
            WHEN er.Student_ID IS NOT NULL THEN u.Name || ' (' || d.Department_Code || ')'
            WHEN er.Team_ID IS NOT NULL THEN t.Team_Name || ' (' || d.Department_Code || ')'
            ELSE 'No Winner Published'
        END
    INTO v_winner_name
    FROM EVENT_RESULT er
    LEFT JOIN STUDENT s ON er.Student_ID = s.Student_ID
    LEFT JOIN USERS u ON s.User_ID = u.User_ID
    LEFT JOIN TEAM t ON er.Team_ID = t.Team_ID
    LEFT JOIN DEPARTMENT d ON (s.Department_ID = d.Department_ID OR t.Department_ID = d.Department_ID)
    WHERE er.Event_ID = p_event_id AND er.Position = 1 AND er.Result_Status = 'APPROVED';

    RETURN v_winner_name;
EXCEPTION
    WHEN NO_DATA_FOUND THEN
        RETURN 'Pending Result';
    WHEN OTHERS THEN
        RETURN 'N/A';
END fn_get_event_winner;
/

-- ----------------------------------------------------------------------------
-- FUNCTION 4: Get Total Events Registered by a Student
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_get_student_participation_count (
    p_student_id IN NUMBER
) RETURN NUMBER AS
    v_count NUMBER := 0;
BEGIN
    SELECT COUNT(*)
    INTO v_count
    FROM EVENT_REGISTRATION
    WHERE Student_ID = p_student_id;

    RETURN v_count;
EXCEPTION
    WHEN OTHERS THEN
        RETURN 0;
END fn_get_student_participation_count;
/
