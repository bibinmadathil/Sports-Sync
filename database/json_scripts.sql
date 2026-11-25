-- ============================================================================
-- SPORTSYNC: Centralized College Sports Day Event, Results & Leaderboard
-- ORACLE JSON PROCESSING SCRIPTS (DBMS Syllabus Requirement)
-- ============================================================================

-- 1. Insert Event Configuration and Metadata as JSON
INSERT INTO EVENT_METADATA (Event_ID, Metadata_JSON)
VALUES (
    2,
    '{
        "track_type": "Synthetic 8-lane",
        "stagger_meters": 3.5,
        "wind_assistance": "-0.4 m/s",
        "equipment": ["Laser Finish Detector", "Digital Stopwatches"],
        "officials": [
            {"role": "Starter", "name": "Mr. Joseph"},
            {"role": "Timekeeper", "name": "Ms. Anita"}
        ],
        "weather": {
            "temperature_celsius": 25,
            "humidity_percent": 60,
            "condition": "Clear Sky"
        }
    }'
);

-- 2. JSON_VALUE: Extract scalar attributes from JSON metadata
SELECT 
    e.Event_ID,
    e.Event_Name,
    JSON_VALUE(m.Metadata_JSON, '$.track_type') AS Track_Type,
    JSON_VALUE(m.Metadata_JSON, '$.weather.condition') AS Weather_Condition,
    JSON_VALUE(m.Metadata_JSON, '$.weather.temperature_celsius') AS Temperature_C
FROM SPORTS_EVENT e
JOIN EVENT_METADATA m ON e.Event_ID = m.Event_ID;

-- 3. JSON_QUERY / JSON_EXISTS: Find events with specific equipment or conditions
SELECT 
    e.Event_ID,
    e.Event_Name
FROM SPORTS_EVENT e
JOIN EVENT_METADATA m ON e.Event_ID = m.Event_ID
WHERE JSON_EXISTS(m.Metadata_JSON, '$.equipment?(@ == "Electronic Timing Gate")');

-- 4. JSON_TABLE: Project JSON arrays into relational rows (Officials list)
SELECT 
    e.Event_Name,
    jt.Official_Role,
    jt.Official_Name
FROM SPORTS_EVENT e
JOIN EVENT_METADATA m ON e.Event_ID = m.Event_ID,
JSON_TABLE(
    m.Metadata_JSON, '$.officials[*]'
    COLUMNS (
        Official_Role VARCHAR2(50) PATH '$.role',
        Official_Name VARCHAR2(100) PATH '$.name'
    )
) jt;

-- 5. JSON_OBJECT / JSON_ARRAYAGG: Generate complete department JSON summary
SELECT 
    JSON_OBJECT(
        'department_code' VALUE d.Department_Code,
        'department_name' VALUE d.Department_Name,
        'total_score'     VALUE NVL(SUM(ds.Points), 0),
        'results_count'   VALUE COUNT(ds.Score_ID)
    ) AS Department_Summary_JSON
FROM DEPARTMENT d
LEFT JOIN DEPARTMENT_SCORE ds ON d.Department_ID = ds.Department_ID
GROUP BY d.Department_Code, d.Department_Name;
