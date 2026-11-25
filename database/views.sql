-- ============================================================================
-- SPORTSYNC: Centralized College Sports Day Event, Results & Leaderboard
-- DATABASE VIEWS (DBMS Syllabus Requirement)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- VIEW 1: Upcoming & Open Events with Schedule and Category
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_upcoming_events AS
SELECT 
    e.Event_ID,
    e.Event_Name,
    e.Event_Type,
    e.Venue,
    e.Event_Date,
    e.Status AS Event_Status,
    c.Category_Name,
    s.Schedule_Date,
    s.Start_Time,
    s.End_Time,
    (SELECT COUNT(*) FROM EVENT_REGISTRATION r WHERE r.Event_ID = e.Event_ID) AS Total_Registered
FROM SPORTS_EVENT e
JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
LEFT JOIN EVENT_SCHEDULE s ON e.Event_ID = s.Event_ID
WHERE e.Status IN ('UPCOMING', 'REGISTRATION_OPEN', 'ONGOING');

-- ----------------------------------------------------------------------------
-- VIEW 2: Completed Events with First Place Winners
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_completed_events AS
SELECT 
    e.Event_ID,
    e.Event_Name,
    e.Event_Type,
    c.Category_Name,
    e.Venue,
    e.Event_Date,
    er.Position,
    er.Performance,
    CASE 
        WHEN er.Student_ID IS NOT NULL THEN u.Name
        WHEN er.Team_ID IS NOT NULL THEN t.Team_Name
    END AS Winner_Name,
    d.Department_Name AS Winner_Department,
    d.Department_Code
FROM SPORTS_EVENT e
JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
JOIN EVENT_RESULT er ON e.Event_ID = er.Event_ID AND er.Position = 1 AND er.Result_Status = 'APPROVED'
LEFT JOIN STUDENT st ON er.Student_ID = st.Student_ID
LEFT JOIN USERS u ON st.User_ID = u.User_ID
LEFT JOIN TEAM t ON er.Team_ID = t.Team_ID
LEFT JOIN DEPARTMENT d ON (st.Department_ID = d.Department_ID OR t.Department_ID = d.Department_ID)
WHERE e.Status = 'COMPLETED';

-- ----------------------------------------------------------------------------
-- VIEW 3: Detailed Published Results
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_published_results AS
SELECT 
    er.Result_ID,
    e.Event_ID,
    e.Event_Name,
    c.Category_Name,
    er.Position,
    CASE er.Position
        WHEN 1 THEN 'Gold (1st)'
        WHEN 2 THEN 'Silver (2nd)'
        WHEN 3 THEN 'Bronze (3rd)'
    END AS Medal,
    er.Performance,
    CASE 
        WHEN er.Student_ID IS NOT NULL THEN u.Name
        WHEN er.Team_ID IS NOT NULL THEN t.Team_Name
    END AS Participant_Name,
    CASE 
        WHEN er.Student_ID IS NOT NULL THEN 'Individual'
        ELSE 'Team'
    END AS Participation_Type,
    d.Department_ID,
    d.Department_Name,
    d.Department_Code,
    ds.Points AS Points_Awarded
FROM EVENT_RESULT er
JOIN SPORTS_EVENT e ON er.Event_ID = e.Event_ID
JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
LEFT JOIN STUDENT st ON er.Student_ID = st.Student_ID
LEFT JOIN USERS u ON st.User_ID = u.User_ID
LEFT JOIN TEAM t ON er.Team_ID = t.Team_ID
LEFT JOIN DEPARTMENT d ON (st.Department_ID = d.Department_ID OR t.Department_ID = d.Department_ID)
LEFT JOIN DEPARTMENT_SCORE ds ON er.Result_ID = ds.Result_ID
WHERE er.Result_Status = 'APPROVED';

-- ----------------------------------------------------------------------------
-- VIEW 4: Real-time Department Leaderboard (Points, Medals & Ranks)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_department_leaderboard AS
WITH Medals AS (
    SELECT 
        d.Department_ID,
        COUNT(CASE WHEN er.Position = 1 THEN 1 END) AS Gold_Medals,
        COUNT(CASE WHEN er.Position = 2 THEN 1 END) AS Silver_Medals,
        COUNT(CASE WHEN er.Position = 3 THEN 1 END) AS Bronze_Medals
    FROM DEPARTMENT d
    LEFT JOIN STUDENT s ON d.Department_ID = s.Department_ID
    LEFT JOIN TEAM t ON d.Department_ID = t.Department_ID
    LEFT JOIN EVENT_RESULT er ON (
        (er.Student_ID = s.Student_ID OR er.Team_ID = t.Team_ID) 
        AND er.Result_Status = 'APPROVED'
    )
    GROUP BY d.Department_ID
),
Scores AS (
    SELECT 
        d.Department_ID,
        d.Department_Name,
        d.Department_Code,
        NVL(SUM(ds.Points), 0) AS Total_Points
    FROM DEPARTMENT d
    LEFT JOIN DEPARTMENT_SCORE ds ON d.Department_ID = ds.Department_ID
    GROUP BY d.Department_ID, d.Department_Name, d.Department_Code
)
SELECT 
    s.Department_ID,
    s.Department_Name,
    s.Department_Code,
    s.Total_Points,
    m.Gold_Medals,
    m.Silver_Medals,
    m.Bronze_Medals,
    (m.Gold_Medals + m.Silver_Medals + m.Bronze_Medals) AS Total_Medals,
    DENSE_RANK() OVER (ORDER BY s.Total_Points DESC, m.Gold_Medals DESC, m.Silver_Medals DESC) AS Dept_Rank
FROM Scores s
JOIN Medals m ON s.Department_ID = m.Department_ID;
