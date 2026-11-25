from flask import Blueprint, render_template, request
from database.connection import query_db

results_bp = Blueprint('results', __name__, url_prefix='/results')

@results_bp.route('/')
def list_results():
    event_id = request.args.get('event_id')
    department_id = request.args.get('department_id')

    sql = """
        SELECT 
            er.Result_ID,
            e.Event_ID,
            e.Event_Name,
            e.Event_Type,
            c.Category_Name,
            er.Position,
            CASE er.Position
                WHEN 1 THEN 'Gold'
                WHEN 2 THEN 'Silver'
                WHEN 3 THEN 'Bronze'
            END AS Medal,
            er.Performance,
            CASE 
                WHEN er.Student_ID IS NOT NULL THEN u.Name 
                WHEN er.Team_ID IS NOT NULL THEN t.Team_Name
            END AS Participant_Name,
            d.Department_ID,
            d.Department_Name,
            d.Department_Code,
            NVL(ds.Points, 0) AS Points
        FROM EVENT_RESULT er
        JOIN SPORTS_EVENT e ON er.Event_ID = e.Event_ID
        JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
        LEFT JOIN STUDENT s ON er.Student_ID = s.Student_ID
        LEFT JOIN USERS u ON s.User_ID = u.User_ID
        LEFT JOIN TEAM t ON er.Team_ID = t.Team_ID
        LEFT JOIN DEPARTMENT d ON (s.Department_ID = d.Department_ID OR t.Department_ID = d.Department_ID)
        LEFT JOIN DEPARTMENT_SCORE ds ON er.Result_ID = ds.Result_ID
        WHERE er.Result_Status = 'APPROVED'
    """
    # Replace NVL with COALESCE for ANSI/SQLite compatibility
    sql = sql.replace("NVL(ds.Points, 0)", "COALESCE(ds.Points, 0)")

    params = []
    if event_id:
        sql += " AND e.Event_ID = ?"
        params.append(event_id)

    if department_id:
        sql += " AND d.Department_ID = ?"
        params.append(department_id)

    sql += " ORDER BY e.Event_ID ASC, er.Position ASC"

    results = query_db(sql, params)
    events = query_db("SELECT Event_ID, Event_Name FROM SPORTS_EVENT ORDER BY Event_Name ASC")
    departments = query_db("SELECT Department_ID, Department_Name, Department_Code FROM DEPARTMENT ORDER BY Department_Name ASC")

    return render_template(
        'event_results.html',
        results=results,
        events=events,
        departments=departments,
        selected_event=event_id,
        selected_dept=department_id
    )
