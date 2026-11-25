from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from routes.auth import login_required, role_required
from database.connection import query_db, execute_db

student_bp = Blueprint('student', __name__, url_prefix='/student')

@student_bp.route('/dashboard')
@login_required
@role_required(['PARTICIPANT', 'STUDENT', 'ADMIN'])
def dashboard():
    student_id = session.get('student_id')
    if not student_id and session.get('user_id'):
        st = query_db("SELECT Student_ID FROM STUDENT WHERE User_ID = ?", (session.get('user_id'),), one=True)
        if st:
            student_id = st['Student_ID']
            session['student_id'] = student_id
    
    # Student details
    student = query_db("""
        SELECT s.*, u.Name, u.Email, d.Department_Name, d.Department_Code
        FROM STUDENT s
        JOIN USERS u ON s.User_ID = u.User_ID
        JOIN DEPARTMENT d ON s.Department_ID = d.Department_ID
        WHERE s.Student_ID = ?
    """, (student_id,), one=True)

    # My registrations
    my_events = query_db("""
        SELECT 
            r.Registration_ID,
            r.Registration_Date,
            r.Status AS Reg_Status,
            e.Event_ID,
            e.Event_Name,
            e.Event_Type,
            e.Venue,
            e.Event_Date,
            e.Status AS Event_Status,
            c.Category_Name,
            s.Start_Time,
            s.End_Time
        FROM EVENT_REGISTRATION r
        JOIN SPORTS_EVENT e ON r.Event_ID = e.Event_ID
        JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
        LEFT JOIN EVENT_SCHEDULE s ON e.Event_ID = s.Event_ID
        WHERE r.Student_ID = ?
        ORDER BY e.Event_Date ASC
    """, (student_id,))

    registered_event_ids = [row['Event_ID'] for row in my_events]

    # Available events currently open for registration
    open_events = query_db("""
        SELECT e.*, c.Category_Name, s.Start_Time, s.End_Time
        FROM SPORTS_EVENT e
        JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
        LEFT JOIN EVENT_SCHEDULE s ON e.Event_ID = s.Event_ID
        WHERE e.Status IN ('UPCOMING', 'REGISTRATION_OPEN')
        ORDER BY e.Event_Date ASC
    """)

    # My personal results / medals won
    my_results = query_db("""
        SELECT 
            er.Result_ID,
            e.Event_Name,
            er.Position,
            er.Performance,
            c.Category_Name,
            ds.Points
        FROM EVENT_RESULT er
        JOIN SPORTS_EVENT e ON er.Event_ID = e.Event_ID
        JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
        LEFT JOIN DEPARTMENT_SCORE ds ON er.Result_ID = ds.Result_ID
        WHERE er.Student_ID = ? AND er.Result_Status = 'APPROVED'
        ORDER BY er.Position ASC
    """, (student_id,))

    return render_template(
        'student_dashboard.html',
        student=student,
        my_events=my_events,
        registered_event_ids=registered_event_ids,
        open_events=open_events,
        my_results=my_results
    )

@student_bp.route('/register/<int:event_id>', methods=['POST'])
@login_required
@role_required(['PARTICIPANT', 'STUDENT', 'ADMIN'])
def register_event(event_id):
    student_id = session.get('student_id', 1)

    # 1. Verify event status
    event = query_db("SELECT * FROM SPORTS_EVENT WHERE Event_ID = ?", (event_id,), one=True)
    if not event:
        flash('Selected event does not exist.', 'danger')
        return redirect(url_for('student.dashboard'))

    if event['Status'] not in ('UPCOMING', 'REGISTRATION_OPEN'):
        flash('Registration is currently closed for this event.', 'warning')
        return redirect(url_for('student.dashboard'))

    # 2. Check for duplicate registration
    existing = query_db("SELECT Registration_ID FROM EVENT_REGISTRATION WHERE Event_ID = ? AND Student_ID = ?", (event_id, student_id), one=True)
    if existing:
        flash('You are already registered for this event!', 'warning')
        return redirect(url_for('student.dashboard'))

    # 3. Insert registration
    try:
        execute_db("""
            INSERT INTO EVENT_REGISTRATION (Event_ID, Student_ID, Status)
            VALUES (?, ?, 'APPROVED')
        """, (event_id, student_id))
        flash(f'Successfully registered for "{event["Event_Name"]}"!', 'success')
    except Exception as e:
        flash(f'Registration failed: {e}', 'danger')

    return redirect(url_for('student.dashboard'))

@student_bp.route('/unregister/<int:event_id>', methods=['POST'])
@login_required
@role_required(['PARTICIPANT', 'STUDENT', 'ADMIN'])
def unregister_event(event_id):
    student_id = session.get('student_id', 1)
    try:
        execute_db("DELETE FROM EVENT_REGISTRATION WHERE Event_ID = ? AND Student_ID = ?", (event_id, student_id))
        flash('Registration cancelled successfully.', 'info')
    except Exception as e:
        flash(f'Could not cancel registration: {e}', 'danger')

    return redirect(url_for('student.dashboard'))
