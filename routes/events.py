import json
from flask import Blueprint, render_template, request, session
from database.connection import query_db

events_bp = Blueprint('events', __name__, url_prefix='/events')

@events_bp.route('/upcoming')
def upcoming():
    category_id = request.args.get('category')
    search_q = request.args.get('q', '').strip()

    sql = """
        SELECT 
            e.Event_ID,
            e.Event_Name,
            e.Event_Type,
            e.Venue,
            e.Event_Date,
            e.Status AS Event_Status,
            c.Category_Name,
            s.Start_Time,
            s.End_Time,
            CASE 
                WHEN e.Event_Type = 'INDIVIDUAL' THEN (SELECT COUNT(*) FROM EVENT_REGISTRATION r WHERE r.Event_ID = e.Event_ID)
                ELSE (SELECT COUNT(*) FROM TEAM t WHERE t.Event_ID = e.Event_ID)
            END AS Total_Registered
        FROM SPORTS_EVENT e
        JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
        LEFT JOIN EVENT_SCHEDULE s ON e.Event_ID = s.Event_ID
        WHERE e.Status IN ('UPCOMING', 'REGISTRATION_OPEN', 'ONGOING')
    """
    params = []

    if category_id:
        sql += " AND e.Category_ID = ?"
        params.append(category_id)

    if search_q:
        sql += " AND (LOWER(e.Event_Name) LIKE ? OR LOWER(e.Venue) LIKE ?)"
        params.extend([f"%{search_q.lower()}%", f"%{search_q.lower()}%"])

    sql += " ORDER BY e.Event_Date ASC"

    events = query_db(sql, params)
    categories = query_db("SELECT * FROM EVENT_CATEGORY")
    announcements = query_db("SELECT * FROM ANNOUNCEMENT WHERE Status = 'PUBLISHED' ORDER BY Announcement_ID DESC")

    return render_template(
        'upcoming_events.html',
        events=events,
        categories=categories,
        announcements=announcements,
        selected_category=category_id,
        search_query=search_q
    )

@events_bp.route('/completed')
def completed():
    completed_events = query_db("""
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
            d.Department_Name AS Winner_Dept,
            d.Department_Code
        FROM SPORTS_EVENT e
        JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
        JOIN EVENT_RESULT er ON e.Event_ID = er.Event_ID AND er.Position = 1 AND er.Result_Status = 'APPROVED'
        LEFT JOIN STUDENT st ON er.Student_ID = st.Student_ID
        LEFT JOIN USERS u ON st.User_ID = u.User_ID
        LEFT JOIN TEAM t ON er.Team_ID = t.Team_ID
        LEFT JOIN DEPARTMENT d ON (st.Department_ID = d.Department_ID OR t.Department_ID = d.Department_ID)
        WHERE e.Status = 'COMPLETED'
        ORDER BY e.Event_Date DESC
    """)

    return render_template('completed_events.html', events=completed_events)

@events_bp.route('/<int:event_id>')
def detail(event_id):
    event = query_db("""
        SELECT e.*, c.Category_Name, s.Start_Time, s.End_Time, s.Schedule_Date
        FROM SPORTS_EVENT e
        JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
        LEFT JOIN EVENT_SCHEDULE s ON e.Event_ID = s.Event_ID
        WHERE e.Event_ID = ?
    """, (event_id,), one=True)

    if not event:
        return "Event not found", 404

    # Fetch JSON metadata if exists
    meta_row = query_db("SELECT Metadata_JSON FROM EVENT_METADATA WHERE Event_ID = ?", (event_id,), one=True)
    metadata = {}
    if meta_row and meta_row.get('Metadata_JSON'):
        try:
            metadata = json.loads(meta_row['Metadata_JSON'])
        except Exception:
            metadata = {}

    # Registrations or Teams
    participants = []
    if event['Event_Type'] == 'INDIVIDUAL':
        participants = query_db("""
            SELECT u.Name, s.Register_Number, d.Department_Code, r.Registration_Date
            FROM EVENT_REGISTRATION r
            JOIN STUDENT s ON r.Student_ID = s.Student_ID
            JOIN USERS u ON s.User_ID = u.User_ID
            JOIN DEPARTMENT d ON s.Department_ID = d.Department_ID
            WHERE r.Event_ID = ?
        """, (event_id,))
    else:
        participants = query_db("""
            SELECT t.Team_Name, d.Department_Name, d.Department_Code
            FROM TEAM t
            JOIN DEPARTMENT d ON t.Department_ID = d.Department_ID
            WHERE t.Event_ID = ?
        """, (event_id,))

    # Results if approved
    results = query_db("""
        SELECT 
            er.Position,
            er.Performance,
            CASE 
                WHEN er.Student_ID IS NOT NULL THEN u.Name 
                WHEN er.Team_ID IS NOT NULL THEN t.Team_Name
            END AS Participant_Name,
            d.Department_Code,
            ds.Points
        FROM EVENT_RESULT er
        LEFT JOIN STUDENT s ON er.Student_ID = s.Student_ID
        LEFT JOIN USERS u ON s.User_ID = u.User_ID
        LEFT JOIN TEAM t ON er.Team_ID = t.Team_ID
        LEFT JOIN DEPARTMENT d ON (s.Department_ID = d.Department_ID OR t.Department_ID = d.Department_ID)
        LEFT JOIN DEPARTMENT_SCORE ds ON er.Result_ID = ds.Result_ID
        WHERE er.Event_ID = ? AND er.Result_Status = 'APPROVED'
        ORDER BY er.Position ASC
    """, (event_id,))

    # For coordinator session, check department registration status
    coord_dept = None
    my_dept_team = None
    dept_students = []
    if session.get('role') in ('COORDINATOR', 'ADMIN'):
        dept_id = session.get('department_id', 1)
        coord_dept = query_db("SELECT * FROM DEPARTMENT WHERE Department_ID = ?", (dept_id,), one=True)
        if event['Event_Type'] == 'TEAM':
            my_dept_team = query_db("SELECT * FROM TEAM WHERE Event_ID = ? AND Department_ID = ?", (event_id, dept_id), one=True)
            if my_dept_team:
                my_dept_team['members'] = query_db("""
                    SELECT tm.Team_Member_ID, s.Student_ID, u.Name, s.Register_Number
                    FROM TEAM_MEMBER tm
                    JOIN STUDENT s ON tm.Student_ID = s.Student_ID
                    JOIN USERS u ON s.User_ID = u.User_ID
                    WHERE tm.Team_ID = ?
                """, (my_dept_team['Team_ID'],))
            dept_students = query_db("""
                SELECT s.Student_ID, u.Name, s.Register_Number
                FROM STUDENT s
                JOIN USERS u ON s.User_ID = u.User_ID
                WHERE s.Department_ID = ? AND u.Account_Status = 'ACTIVE'
                ORDER BY u.Name ASC
            """, (dept_id,))

    return render_template(
        'event_detail.html',
        event=event,
        metadata=metadata,
        participants=participants,
        results=results,
        coord_dept=coord_dept,
        my_dept_team=my_dept_team,
        dept_students=dept_students
    )
