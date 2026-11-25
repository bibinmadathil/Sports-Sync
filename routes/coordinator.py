from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash
from routes.auth import login_required, role_required
from database.connection import query_db, execute_db

coordinator_bp = Blueprint('coordinator', __name__, url_prefix='/coordinator')

@coordinator_bp.route('/dashboard')
@login_required
@role_required(['COORDINATOR', 'ADMIN'])
def dashboard():
    dept_id = session.get('department_id', 1)
    dept = query_db("SELECT * FROM DEPARTMENT WHERE Department_ID = ?", (dept_id,), one=True)

    # Pending Sports Participant Approval Requests for this Department
    pending_participants = query_db("""
        SELECT 
            u.User_ID,
            u.Name,
            u.Email,
            u.Account_Status,
            s.Student_ID,
            s.Register_Number,
            s.Academic_Year,
            d.Department_Name,
            d.Department_Code
        FROM USERS u
        JOIN STUDENT s ON u.User_ID = s.User_ID
        JOIN DEPARTMENT d ON s.Department_ID = d.Department_ID
        WHERE u.Role IN ('PARTICIPANT', 'STUDENT') 
          AND u.Account_Status = 'PENDING'
          AND (s.Department_ID = ? OR ? = 0)
        ORDER BY u.User_ID DESC
    """, (dept_id, 1 if session.get('role') == 'ADMIN' else 0))

    # Requirement 1: Department Teams with Squad Members list
    dept_teams = query_db("""
        SELECT 
            t.Team_ID,
            t.Team_Name,
            t.Event_ID,
            e.Event_Name,
            e.Venue,
            e.Event_Date,
            e.Status AS Event_Status
        FROM TEAM t
        JOIN SPORTS_EVENT e ON t.Event_ID = e.Event_ID
        WHERE t.Department_ID = ?
        ORDER BY t.Team_ID DESC
    """, (dept_id,))

    for tm in dept_teams:
        tm['members'] = query_db("""
            SELECT 
                tm.Team_Member_ID,
                s.Student_ID,
                u.Name,
                s.Register_Number
            FROM TEAM_MEMBER tm
            JOIN STUDENT s ON tm.Student_ID = s.Student_ID
            JOIN USERS u ON s.User_ID = u.User_ID
            WHERE tm.Team_ID = ?
            ORDER BY u.Name ASC
        """, (tm['Team_ID'],))

    # Team Events available for registration with department registration status
    team_events = query_db("""
        SELECT 
            e.Event_ID, 
            e.Event_Name, 
            e.Venue, 
            e.Event_Date, 
            e.Status,
            c.Category_Name,
            s.Start_Time,
            s.End_Time,
            t.Team_ID,
            t.Team_Name,
            (SELECT COUNT(*) FROM TEAM_MEMBER tm WHERE tm.Team_ID = t.Team_ID) AS Member_Count
        FROM SPORTS_EVENT e
        JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
        LEFT JOIN EVENT_SCHEDULE s ON e.Event_ID = s.Event_ID
        LEFT JOIN TEAM t ON e.Event_ID = t.Event_ID AND t.Department_ID = ?
        WHERE e.Event_Type = 'TEAM'
        ORDER BY e.Event_Date ASC
    """, (dept_id,))

    # Active department participants available to join teams
    dept_students = query_db("""
        SELECT s.Student_ID, u.Name, s.Register_Number
        FROM STUDENT s
        JOIN USERS u ON s.User_ID = u.User_ID
        WHERE s.Department_ID = ? AND u.Account_Status = 'ACTIVE'
        ORDER BY u.Name ASC
    """, (dept_id,))

    # All sports events (for result entry)
    events = query_db("""
        SELECT e.*, c.Category_Name
        FROM SPORTS_EVENT e
        JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
        ORDER BY e.Event_Date DESC
    """)

    # Registered participants from coordinator's department
    dept_registrations = query_db("""
        SELECT 
            r.Registration_ID,
            u.Name AS Student_Name,
            s.Register_Number,
            e.Event_Name,
            e.Venue,
            e.Event_Date,
            r.Status AS Reg_Status
        FROM EVENT_REGISTRATION r
        JOIN STUDENT s ON r.Student_ID = s.Student_ID
        JOIN USERS u ON s.User_ID = u.User_ID
        JOIN SPORTS_EVENT e ON r.Event_ID = e.Event_ID
        WHERE s.Department_ID = ?
        ORDER BY e.Event_Date ASC
    """, (dept_id,))

    # Results submitted
    submitted_results = query_db("""
        SELECT 
            er.Result_ID,
            e.Event_Name,
            er.Position,
            er.Performance,
            er.Result_Status,
            CASE 
                WHEN er.Student_ID IS NOT NULL THEN u.Name 
                WHEN er.Team_ID IS NOT NULL THEN t.Team_Name
            END AS Participant_Name,
            d.Department_Code
        FROM EVENT_RESULT er
        JOIN SPORTS_EVENT e ON er.Event_ID = e.Event_ID
        LEFT JOIN STUDENT s ON er.Student_ID = s.Student_ID
        LEFT JOIN USERS u ON s.User_ID = u.User_ID
        LEFT JOIN TEAM t ON er.Team_ID = t.Team_ID
        LEFT JOIN DEPARTMENT d ON (s.Department_ID = d.Department_ID OR t.Department_ID = d.Department_ID)
        ORDER BY er.Result_ID DESC
    """)

    # Approved Active Students list for result dropdown
    registered_students = dept_students

    # All teams in system for result dropdown
    teams = query_db("""
        SELECT t.Team_ID, t.Team_Name, e.Event_Name, d.Department_Code
        FROM TEAM t
        JOIN SPORTS_EVENT e ON t.Event_ID = e.Event_ID
        JOIN DEPARTMENT d ON t.Department_ID = d.Department_ID
    """)

    return render_template(
        'coordinator_dashboard.html',
        dept=dept,
        pending_participants=pending_participants,
        dept_teams=dept_teams,
        team_events=team_events,
        dept_students=dept_students,
        events=events,
        dept_registrations=dept_registrations,
        submitted_results=submitted_results,
        registered_students=registered_students,
        teams=teams
    )

# -----------------------------------------------------------------------------
# Requirement 1: Coordinator Register Department Team and Add Members
# -----------------------------------------------------------------------------
@coordinator_bp.route('/teams/register', methods=['POST'])
@login_required
@role_required(['COORDINATOR', 'ADMIN'])
def register_team():
    dept_id = session.get('department_id', 1)
    event_id = request.form.get('event_id')
    team_name = request.form.get('team_name', '').strip()
    member_ids = request.form.getlist('member_ids')

    if not event_id or not team_name:
        flash('Please select a team event and provide a team name.', 'danger')
        return redirect(request.referrer or url_for('coordinator.dashboard'))

    # Verify event is a TEAM event
    event = query_db("SELECT * FROM SPORTS_EVENT WHERE Event_ID = ?", (event_id,), one=True)
    if not event or event['Event_Type'] != 'TEAM':
        flash('Teams can only be registered for Team Events.', 'danger')
        return redirect(request.referrer or url_for('coordinator.dashboard'))

    # Check if this department already registered a team for this event
    existing_dept_team = query_db("""
        SELECT Team_ID, Team_Name FROM TEAM 
        WHERE Event_ID = ? AND Department_ID = ?
    """, (event_id, dept_id), one=True)
    if existing_dept_team:
        flash(f'Your department already has a registered team ("{existing_dept_team["Team_Name"]}") for {event["Event_Name"]}. You can add or manage squad members in the Teams section.', 'warning')
        return redirect(request.referrer or url_for('coordinator.dashboard'))

    try:
        # Insert Team
        team_id = execute_db("""
            INSERT INTO TEAM (Event_ID, Department_ID, Team_Name)
            VALUES (?, ?, ?)
        """, (event_id, dept_id, team_name), return_id=True)

        added_members_count = 0
        # Add selected members from department
        for mid in member_ids:
            # Verify student belongs to this department
            st = query_db("SELECT Student_ID FROM STUDENT WHERE Student_ID = ? AND Department_ID = ?", (mid, dept_id), one=True)
            if st:
                execute_db("""
                    INSERT INTO TEAM_MEMBER (Team_ID, Student_ID)
                    VALUES (?, ?)
                """, (team_id, mid))
                added_members_count += 1

        flash(f'Team "{team_name}" registered successfully for {event["Event_Name"]} with {added_members_count} department member(s)!', 'success')
    except Exception as e:
        flash(f'Error registering team: {e}', 'danger')

    return redirect(request.referrer or url_for('coordinator.dashboard'))

@coordinator_bp.route('/teams/<int:team_id>/add_member', methods=['POST'])
@login_required
@role_required(['COORDINATOR', 'ADMIN'])
def add_team_member(team_id):
    dept_id = session.get('department_id', 1)
    student_id = request.form.get('student_id')

    if not student_id:
        flash('Please select a student to add.', 'danger')
        return redirect(url_for('coordinator.dashboard'))

    # Verify team belongs to coordinator's department
    team = query_db("SELECT * FROM TEAM WHERE Team_ID = ? AND Department_ID = ?", (team_id, dept_id), one=True)
    if not team:
        flash('Team not found or unauthorized.', 'danger')
        return redirect(url_for('coordinator.dashboard'))

    # Verify student belongs to coordinator's department
    student = query_db("SELECT * FROM STUDENT WHERE Student_ID = ? AND Department_ID = ?", (student_id, dept_id), one=True)
    if not student:
        flash('Selected participant must belong to your department.', 'danger')
        return redirect(url_for('coordinator.dashboard'))

    # Check if student is already in this team
    existing = query_db("SELECT Team_Member_ID FROM TEAM_MEMBER WHERE Team_ID = ? AND Student_ID = ?", (team_id, student_id), one=True)
    if existing:
        flash('This student is already a member of this team.', 'warning')
        return redirect(url_for('coordinator.dashboard'))

    try:
        execute_db("INSERT INTO TEAM_MEMBER (Team_ID, Student_ID) VALUES (?, ?)", (team_id, student_id))
        flash('Team member added successfully!', 'success')
    except Exception as e:
        flash(f'Error adding team member: {e}', 'danger')

    return redirect(url_for('coordinator.dashboard'))

@coordinator_bp.route('/teams/remove_member/<int:team_member_id>', methods=['POST'])
@login_required
@role_required(['COORDINATOR', 'ADMIN'])
def remove_team_member(team_member_id):
    dept_id = session.get('department_id', 1)
    try:
        # Check team belongs to this department
        member_record = query_db("""
            SELECT tm.Team_Member_ID 
            FROM TEAM_MEMBER tm
            JOIN TEAM t ON tm.Team_ID = t.Team_ID
            WHERE tm.Team_Member_ID = ? AND (t.Department_ID = ? OR ? = 1)
        """, (team_member_id, dept_id, 1 if session.get('role') == 'ADMIN' else 0), one=True)

        if member_record:
            execute_db("DELETE FROM TEAM_MEMBER WHERE Team_Member_ID = ?", (team_member_id,))
            flash('Member removed from team.', 'info')
        else:
            flash('Unauthorized or record not found.', 'danger')
    except Exception as e:
        flash(f'Error removing member: {e}', 'danger')

    return redirect(url_for('coordinator.dashboard'))

@coordinator_bp.route('/teams/delete/<int:team_id>', methods=['POST'])
@login_required
@role_required(['COORDINATOR', 'ADMIN'])
def delete_team(team_id):
    dept_id = session.get('department_id', 1)
    try:
        execute_db("DELETE FROM TEAM WHERE Team_ID = ? AND (Department_ID = ? OR ? = 1)", 
                   (team_id, dept_id, 1 if session.get('role') == 'ADMIN' else 0))
        flash('Team deleted successfully.', 'info')
    except Exception as e:
        flash(f'Error deleting team: {e}', 'danger')

    return redirect(url_for('coordinator.dashboard'))

# -----------------------------------------------------------------------------
# Coordinator Participant Approval (Accept or Decline)
# -----------------------------------------------------------------------------
@coordinator_bp.route('/participants/approve/<int:user_id>', methods=['POST'])
@login_required
@role_required(['COORDINATOR', 'ADMIN'])
def approve_participant(user_id):
    try:
        execute_db("UPDATE USERS SET Account_Status = 'ACTIVE' WHERE User_ID = ?", (user_id,))
        user = query_db("SELECT Name FROM USERS WHERE User_ID = ?", (user_id,), one=True)
        name = user['Name'] if user else f'User #{user_id}'
        flash(f'Participant "{name}" registration ACCEPTED and activated!', 'success')
    except Exception as e:
        flash(f'Error approving participant: {e}', 'danger')
    return redirect(url_for('coordinator.dashboard'))

@coordinator_bp.route('/participants/decline/<int:user_id>', methods=['POST'])
@login_required
@role_required(['COORDINATOR', 'ADMIN'])
def decline_participant(user_id):
    try:
        execute_db("UPDATE USERS SET Account_Status = 'REJECTED' WHERE User_ID = ?", (user_id,))
        user = query_db("SELECT Name FROM USERS WHERE User_ID = ?", (user_id,), one=True)
        name = user['Name'] if user else f'User #{user_id}'
        flash(f'Participant request for "{name}" was DECLINED.', 'warning')
    except Exception as e:
        flash(f'Error declining participant: {e}', 'danger')
    return redirect(url_for('coordinator.dashboard'))

# -----------------------------------------------------------------------------
# Coordinator Direct Registration of Sports Participant
# -----------------------------------------------------------------------------
@coordinator_bp.route('/participants/direct_register', methods=['POST'])
@login_required
@role_required(['COORDINATOR', 'ADMIN'])
def direct_register_participant():
    dept_id = session.get('department_id', 1)
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '').strip()
    register_number = request.form.get('register_number', '').strip().upper()
    academic_year = request.form.get('academic_year', '2026-2027').strip()

    if not name or not email or not password or not register_number:
        flash('Please fill in all participant details.', 'danger')
        return redirect(url_for('coordinator.dashboard'))

    # Check duplicates in DB
    if query_db("SELECT User_ID FROM USERS WHERE LOWER(Email) = LOWER(?)", (email,), one=True):
        flash('User with this email already exists in DB.', 'danger')
        return redirect(url_for('coordinator.dashboard'))

    if query_db("SELECT Student_ID FROM STUDENT WHERE Register_Number = ?", (register_number,), one=True):
        flash('College register number is already registered in DB.', 'danger')
        return redirect(url_for('coordinator.dashboard'))

    try:
        pw_hash = generate_password_hash(password)
        new_uid = execute_db("""
            INSERT INTO USERS (Name, Email, Password_Hash, Role, Account_Status)
            VALUES (?, ?, ?, 'PARTICIPANT', 'ACTIVE')
        """, (name, email, pw_hash), return_id=True)

        execute_db("""
            INSERT INTO STUDENT (User_ID, Department_ID, Register_Number, Academic_Year)
            VALUES (?, ?, ?, ?)
        """, (new_uid, dept_id, register_number, academic_year))

        flash(f'Sports Participant "{name}" registered and activated successfully in your department!', 'success')
    except Exception as e:
        flash(f'Error registering participant: {e}', 'danger')

    return redirect(url_for('coordinator.dashboard'))

# -----------------------------------------------------------------------------
# Submit Result
# -----------------------------------------------------------------------------
@coordinator_bp.route('/results/submit', methods=['POST'])
@login_required
@role_required(['COORDINATOR', 'ADMIN'])
def submit_result():
    event_id = request.form.get('event_id')
    participant_type = request.form.get('participant_type') # 'student' or 'team'
    student_id = request.form.get('student_id') if participant_type == 'student' else None
    team_id = request.form.get('team_id') if participant_type == 'team' else None
    position = request.form.get('position')
    performance = request.form.get('performance', '').strip()

    if not event_id or not position:
        flash('Event and finishing position are required.', 'danger')
        return redirect(url_for('coordinator.dashboard'))

    if participant_type == 'student' and not student_id:
        flash('Please select a student participant.', 'danger')
        return redirect(url_for('coordinator.dashboard'))

    if participant_type == 'team' and not team_id:
        flash('Please select a team participant.', 'danger')
        return redirect(url_for('coordinator.dashboard'))

    existing = query_db("SELECT Result_ID FROM EVENT_RESULT WHERE Event_ID = ? AND Position = ?", (event_id, position), one=True)
    if existing:
        flash(f'A result for position {position} has already been submitted for this event.', 'warning')
        return redirect(url_for('coordinator.dashboard'))

    try:
        execute_db("""
            INSERT INTO EVENT_RESULT (Event_ID, Student_ID, Team_ID, Position, Performance, Result_Status)
            VALUES (?, ?, ?, ?, ?, 'PENDING')
        """, (event_id, student_id, team_id, position, performance))

        flash(f'Position {position} result submitted successfully. Awaiting Administrator approval.', 'success')
    except Exception as e:
        flash(f'Error submitting result: {e}', 'danger')

    return redirect(url_for('coordinator.dashboard'))
