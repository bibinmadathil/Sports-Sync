from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash
from routes.auth import login_required, role_required
from database.connection import query_db, execute_db

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

@admin_bp.route('/dashboard')
@login_required
@role_required(['ADMIN'])
def dashboard():
    # Overall metrics from DB
    total_events = query_db("SELECT COUNT(*) AS cnt FROM SPORTS_EVENT", one=True)['cnt']
    completed_events = query_db("SELECT COUNT(*) AS cnt FROM SPORTS_EVENT WHERE Status = 'COMPLETED'", one=True)['cnt']
    active_events = query_db("SELECT COUNT(*) AS cnt FROM SPORTS_EVENT WHERE Status IN ('UPCOMING', 'REGISTRATION_OPEN', 'ONGOING')", one=True)['cnt']
    total_users = query_db("SELECT COUNT(*) AS cnt FROM USERS", one=True)['cnt']
    pending_approvals = query_db("SELECT COUNT(*) AS cnt FROM EVENT_RESULT WHERE Result_Status = 'PENDING'", one=True)['cnt']
    
    # Pending Sports Participant requests (Requirement 4)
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
        WHERE u.Role IN ('PARTICIPANT', 'STUDENT') AND u.Account_Status = 'PENDING'
        ORDER BY u.User_ID DESC
    """)
    pending_participant_count = len(pending_participants)

    # Active system users list preview
    users_list = query_db("""
        SELECT u.User_ID, u.Name, u.Email, u.Role, u.Account_Status,
               st.Student_ID, st.Register_Number, st.Academic_Year,
               COALESCE(sc.Department_ID, st.Department_ID) AS Department_ID,
               d.Department_Code, d.Department_Name
        FROM USERS u
        LEFT JOIN SPORTS_COORDINATOR sc ON u.User_ID = sc.User_ID
        LEFT JOIN STUDENT st ON u.User_ID = st.User_ID
        LEFT JOIN DEPARTMENT d ON (sc.Department_ID = d.Department_ID OR st.Department_ID = d.Department_ID)
        ORDER BY u.User_ID DESC
        LIMIT 10
    """)

    # Pending results needing admin review
    pending_results = query_db("""
        SELECT 
            er.Result_ID,
            e.Event_Name,
            e.Event_Type,
            er.Position,
            er.Performance,
            CASE 
                WHEN er.Student_ID IS NOT NULL THEN u.Name 
                WHEN er.Team_ID IS NOT NULL THEN t.Team_Name
            END AS Participant_Name,
            d.Department_Name,
            d.Department_Code
        FROM EVENT_RESULT er
        JOIN SPORTS_EVENT e ON er.Event_ID = e.Event_ID
        LEFT JOIN STUDENT st ON er.Student_ID = st.Student_ID
        LEFT JOIN USERS u ON st.User_ID = u.User_ID
        LEFT JOIN TEAM t ON er.Team_ID = t.Team_ID
        LEFT JOIN DEPARTMENT d ON (st.Department_ID = d.Department_ID OR t.Department_ID = d.Department_ID)
        WHERE er.Result_Status = 'PENDING'
        ORDER BY er.Result_ID DESC
    """)

    # Events list
    events = query_db("""
        SELECT e.*, c.Category_Name 
        FROM SPORTS_EVENT e
        JOIN EVENT_CATEGORY c ON e.Category_ID = c.Category_ID
        ORDER BY e.Event_Date DESC
    """)

    # Dropdown lists
    departments = query_db("SELECT * FROM DEPARTMENT ORDER BY Department_Name ASC")
    categories = query_db("SELECT * FROM EVENT_CATEGORY")
    sports_days = query_db("SELECT * FROM SPORTS_DAY")

    return render_template(
        'admin_dashboard.html',
        total_events=total_events,
        completed_events=completed_events,
        active_events=active_events,
        total_users=total_users,
        pending_approvals=pending_approvals,
        pending_participants=pending_participants,
        pending_participant_count=pending_participant_count,
        users_list=users_list,
        pending_results=pending_results,
        events=events,
        departments=departments,
        categories=categories,
        sports_days=sports_days
    )

# -----------------------------------------------------------------------------
# Requirement 3: Separate Users Directory for Admin with Search & Sorting
# -----------------------------------------------------------------------------
@admin_bp.route('/users')
@login_required
@role_required(['ADMIN'])
def users_directory():
    search_q = request.args.get('q', '').strip()
    filter_role = request.args.get('role', 'ALL').strip().upper()
    filter_dept = request.args.get('department', 'ALL').strip()
    filter_status = request.args.get('status', 'ALL').strip().upper()
    sort_by = request.args.get('sort', 'id_desc').strip()

    sql = """
        SELECT 
            u.User_ID,
            u.Name,
            u.Email,
            u.Role,
            u.Account_Status,
            st.Register_Number,
            st.Academic_Year,
            COALESCE(sc.Department_ID, st.Department_ID) AS Department_ID,
            d.Department_Name,
            d.Department_Code
        FROM USERS u
        LEFT JOIN STUDENT st ON u.User_ID = st.User_ID
        LEFT JOIN SPORTS_COORDINATOR sc ON u.User_ID = sc.User_ID
        LEFT JOIN DEPARTMENT d ON (st.Department_ID = d.Department_ID OR sc.Department_ID = d.Department_ID)
        WHERE 1=1
    """
    params = []

    # Search filter (Name, Email, Register Number)
    if search_q:
        sql += " AND (LOWER(u.Name) LIKE ? OR LOWER(u.Email) LIKE ? OR LOWER(COALESCE(st.Register_Number, '')) LIKE ?)"
        params.extend([f"%{search_q.lower()}%", f"%{search_q.lower()}%", f"%{search_q.lower()}%"])

    # Role filter
    if filter_role and filter_role != 'ALL':
        if filter_role == 'PARTICIPANT':
            sql += " AND u.Role IN ('PARTICIPANT', 'STUDENT')"
        elif filter_role == 'NORMAL':
            sql += " AND u.Role IN ('NORMAL', 'PUBLIC')"
        else:
            sql += " AND u.Role = ?"
            params.append(filter_role)

    # Department filter
    if filter_dept and filter_dept != 'ALL':
        sql += " AND (st.Department_ID = ? OR sc.Department_ID = ?)"
        params.extend([filter_dept, filter_dept])

    # Account status filter
    if filter_status and filter_status != 'ALL':
        sql += " AND u.Account_Status = ?"
        params.append(filter_status)

    # Sorting mechanism
    sort_clauses = {
        'name_asc': " ORDER BY LOWER(u.Name) ASC",
        'name_desc': " ORDER BY LOWER(u.Name) DESC",
        'role_asc': " ORDER BY u.Role ASC, LOWER(u.Name) ASC",
        'role_desc': " ORDER BY u.Role DESC, LOWER(u.Name) ASC",
        'dept_asc': " ORDER BY d.Department_Code ASC, LOWER(u.Name) ASC",
        'dept_desc': " ORDER BY d.Department_Code DESC, LOWER(u.Name) ASC",
        'status_asc': " ORDER BY u.Account_Status ASC, u.User_ID DESC",
        'id_asc': " ORDER BY u.User_ID ASC",
        'id_desc': " ORDER BY u.User_ID DESC"
    }
    sql += sort_clauses.get(sort_by, " ORDER BY u.User_ID DESC")

    users = query_db(sql, params)

    # Role statistics for summary badges
    total_count = query_db("SELECT COUNT(*) AS cnt FROM USERS", one=True)['cnt']
    admin_count = query_db("SELECT COUNT(*) AS cnt FROM USERS WHERE Role = 'ADMIN'", one=True)['cnt']
    coord_count = query_db("SELECT COUNT(*) AS cnt FROM USERS WHERE Role = 'COORDINATOR'", one=True)['cnt']
    part_count = query_db("SELECT COUNT(*) AS cnt FROM USERS WHERE Role IN ('PARTICIPANT', 'STUDENT')", one=True)['cnt']
    normal_count = query_db("SELECT COUNT(*) AS cnt FROM USERS WHERE Role IN ('NORMAL', 'PUBLIC')", one=True)['cnt']
    pending_count = query_db("SELECT COUNT(*) AS cnt FROM USERS WHERE Account_Status = 'PENDING'", one=True)['cnt']

    departments = query_db("SELECT * FROM DEPARTMENT ORDER BY Department_Name ASC")

    return render_template(
        'admin_users.html',
        users=users,
        total_count=total_count,
        admin_count=admin_count,
        coord_count=coord_count,
        part_count=part_count,
        normal_count=normal_count,
        pending_count=pending_count,
        departments=departments,
        search_q=search_q,
        selected_role=filter_role,
        selected_dept=filter_dept,
        selected_status=filter_status,
        selected_sort=sort_by
    )

# -----------------------------------------------------------------------------
# Edit User Details & Password (Admin)
# -----------------------------------------------------------------------------
@admin_bp.route('/users/edit/<int:user_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def edit_user(user_id):
    user = query_db("SELECT * FROM USERS WHERE User_ID = ?", (user_id,), one=True)
    if not user:
        flash('User not found.', 'danger')
        return redirect(request.referrer or url_for('admin.users_directory'))

    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    role = request.form.get('role', user['Role']).strip().upper()
    status = request.form.get('account_status', user['Account_Status']).strip().upper()
    new_password = request.form.get('password', '').strip()
    department_id = request.form.get('department_id')
    register_number = request.form.get('register_number', '').strip().upper()
    academic_year = request.form.get('academic_year', '2026-2027').strip()

    if not name or not email:
        flash('Name and Email cannot be empty.', 'danger')
        return redirect(request.referrer or url_for('admin.users_directory'))

    # Check email duplicate with another user
    existing = query_db("SELECT User_ID FROM USERS WHERE LOWER(Email) = LOWER(?) AND User_ID != ?", (email, user_id), one=True)
    if existing:
        flash('Another user is already registered with this email address.', 'danger')
        return redirect(request.referrer or url_for('admin.users_directory'))

    try:
        # Update core user information
        if new_password:
            pw_hash = generate_password_hash(new_password)
            execute_db("""
                UPDATE USERS 
                SET Name = ?, Email = ?, Role = ?, Account_Status = ?, Password_Hash = ?
                WHERE User_ID = ?
            """, (name, email, role, status, pw_hash, user_id))
        else:
            execute_db("""
                UPDATE USERS 
                SET Name = ?, Email = ?, Role = ?, Account_Status = ?
                WHERE User_ID = ?
            """, (name, email, role, status, user_id))

        # Handle Role-specific relations
        if role == 'COORDINATOR':
            # Remove student row if previously a student
            execute_db("DELETE FROM STUDENT WHERE User_ID = ?", (user_id,))
            if department_id:
                existing_sc = query_db("SELECT Coordinator_ID FROM SPORTS_COORDINATOR WHERE User_ID = ?", (user_id,), one=True)
                if existing_sc:
                    execute_db("UPDATE SPORTS_COORDINATOR SET Department_ID = ? WHERE User_ID = ?", (department_id, user_id))
                else:
                    execute_db("INSERT INTO SPORTS_COORDINATOR (User_ID, Department_ID) VALUES (?, ?)", (user_id, department_id))

        elif role in ('PARTICIPANT', 'STUDENT'):
            # Remove coordinator row if previously a coordinator
            execute_db("DELETE FROM SPORTS_COORDINATOR WHERE User_ID = ?", (user_id,))
            if department_id:
                existing_st = query_db("SELECT Student_ID FROM STUDENT WHERE User_ID = ?", (user_id,), one=True)
                if existing_st:
                    execute_db("""
                        UPDATE STUDENT 
                        SET Department_ID = ?, 
                            Register_Number = CASE WHEN ? != '' THEN ? ELSE Register_Number END,
                            Academic_Year = CASE WHEN ? != '' THEN ? ELSE Academic_Year END
                        WHERE User_ID = ?
                    """, (department_id, register_number, register_number, academic_year, academic_year, user_id))
                else:
                    reg_num = register_number if register_number else f"REG{user_id:04d}"
                    execute_db("""
                        INSERT INTO STUDENT (User_ID, Department_ID, Register_Number, Academic_Year)
                        VALUES (?, ?, ?, ?)
                    """, (user_id, department_id, reg_num, academic_year))

        else: # ADMIN or NORMAL
            # Clean up coordinator and student references if role was switched to admin or normal
            execute_db("DELETE FROM SPORTS_COORDINATOR WHERE User_ID = ?", (user_id,))
            student = query_db("SELECT Student_ID FROM STUDENT WHERE User_ID = ?", (user_id,), one=True)
            if student:
                execute_db("DELETE FROM TEAM_MEMBER WHERE Student_ID = ?", (student['Student_ID'],))
                execute_db("DELETE FROM STUDENT WHERE Student_ID = ?", (student['Student_ID'],))

        # If current session admin is modifying their own name/email/role
        if user_id == session.get('user_id'):
            session['name'] = name
            session['email'] = email
            session['role'] = role

        flash(f'User "{name}" details updated successfully!', 'success')
    except Exception as e:
        flash(f'Error updating user: {e}', 'danger')

    return redirect(request.referrer or url_for('admin.users_directory'))

# -----------------------------------------------------------------------------
# Delete User (Complete Removal from Database)
# -----------------------------------------------------------------------------
@admin_bp.route('/users/delete/<int:user_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def delete_user(user_id):
    if user_id == session.get('user_id'):
        flash('Security protection: You cannot delete your own currently logged-in administrator account.', 'danger')
        return redirect(request.referrer or url_for('admin.users_directory'))

    user = query_db("SELECT Name, Email FROM USERS WHERE User_ID = ?", (user_id,), one=True)
    if not user:
        flash('User not found.', 'warning')
        return redirect(request.referrer or url_for('admin.users_directory'))

    try:
        # 1. Clean up student dependencies if user is a student/participant
        student = query_db("SELECT Student_ID FROM STUDENT WHERE User_ID = ?", (user_id,), one=True)
        if student:
            sid = student['Student_ID']
            execute_db("DELETE FROM TEAM_MEMBER WHERE Student_ID = ?", (sid,))
            execute_db("DELETE FROM EVENT_REGISTRATION WHERE Student_ID = ?", (sid,))
            execute_db("UPDATE EVENT_RESULT SET Student_ID = NULL WHERE Student_ID = ?", (sid,))
            execute_db("DELETE FROM STUDENT WHERE Student_ID = ?", (sid,))

        # 2. Clean up sports coordinator dependencies
        execute_db("DELETE FROM SPORTS_COORDINATOR WHERE User_ID = ?", (user_id,))

        # 3. Clean up audit & history links
        execute_db("UPDATE EVENT_STATUS_HISTORY SET Updated_By = NULL WHERE Updated_By = ?", (user_id,))
        execute_db("UPDATE RESULT_APPROVAL SET Approved_By = NULL WHERE Approved_By = ?", (user_id,))
        execute_db("DELETE FROM ANNOUNCEMENT WHERE Created_By = ?", (user_id,))

        # 4. Remove completely from USERS table
        execute_db("DELETE FROM USERS WHERE User_ID = ?", (user_id,))
        flash(f'User "{user["Name"]}" ({user["Email"]}) has been permanently deleted from the database.', 'success')
    except Exception as e:
        flash(f'Error deleting user: {e}', 'danger')

    return redirect(request.referrer or url_for('admin.users_directory'))

# -----------------------------------------------------------------------------
# Quick Status Management from Users Directory
# -----------------------------------------------------------------------------
@admin_bp.route('/users/toggle_status/<int:user_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def toggle_user_status(user_id):
    if user_id == session.get('user_id'):
        flash('You cannot modify your own administrator account status.', 'warning')
        return redirect(request.referrer or url_for('admin.users_directory'))

    new_status = request.form.get('new_status')
    if new_status in ('ACTIVE', 'PENDING', 'REJECTED', 'INACTIVE'):
        execute_db("UPDATE USERS SET Account_Status = ? WHERE User_ID = ?", (new_status, user_id))
        flash(f'User #{user_id} account status updated to {new_status}.', 'success')
    return redirect(request.referrer or url_for('admin.users_directory'))

# -----------------------------------------------------------------------------
# Requirement 3: Admin can ONLY create another Admin or Sports Coordinator
# -----------------------------------------------------------------------------
@admin_bp.route('/users/create', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def create_user():
    role = request.form.get('role')
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '').strip()
    department_id = request.form.get('department_id')

    # Enforce policy: Only ADMIN or COORDINATOR can be created by Admin
    if role not in ('ADMIN', 'COORDINATOR'):
        flash('Security policy: Administrators are only permitted to create another Admin or a Sports Coordinator user.', 'danger')
        return redirect(request.referrer or url_for('admin.dashboard'))

    if not name or not email or not password:
        flash('Please fill in name, email, and password.', 'danger')
        return redirect(request.referrer or url_for('admin.dashboard'))

    if role == 'COORDINATOR' and not department_id:
        flash('Please select an assigned Department for the Sports Coordinator.', 'danger')
        return redirect(request.referrer or url_for('admin.dashboard'))

    # Check email duplicate
    existing = query_db("SELECT User_ID FROM USERS WHERE LOWER(Email) = LOWER(?)", (email,), one=True)
    if existing:
        flash('A user with that email already exists.', 'danger')
        return redirect(request.referrer or url_for('admin.dashboard'))

    try:
        pw_hash = generate_password_hash(password)
        new_user_id = execute_db("""
            INSERT INTO USERS (Name, Email, Password_Hash, Role, Account_Status)
            VALUES (?, ?, ?, ?, 'ACTIVE')
        """, (name, email, pw_hash, role), return_id=True)

        if role == 'COORDINATOR':
            execute_db("""
                INSERT INTO SPORTS_COORDINATOR (User_ID, Department_ID)
                VALUES (?, ?)
            """, (new_user_id, department_id))

        flash(f'Successfully created new {role} user: "{name}" ({email})!', 'success')
    except Exception as e:
        flash(f'Error creating user: {e}', 'danger')

    return redirect(request.referrer or url_for('admin.dashboard'))

# -----------------------------------------------------------------------------
# Participant Approval Menu Actions
# -----------------------------------------------------------------------------
@admin_bp.route('/participants/approve/<int:user_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def approve_participant(user_id):
    try:
        execute_db("UPDATE USERS SET Account_Status = 'ACTIVE' WHERE User_ID = ?", (user_id,))
        user = query_db("SELECT Name FROM USERS WHERE User_ID = ?", (user_id,), one=True)
        name = user['Name'] if user else f'User #{user_id}'
        flash(f'Sports Participant "{name}" has been ACCEPTED and activated.', 'success')
    except Exception as e:
        flash(f'Error approving participant: {e}', 'danger')
    return redirect(request.referrer or url_for('admin.dashboard'))

@admin_bp.route('/participants/decline/<int:user_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def decline_participant(user_id):
    try:
        execute_db("UPDATE USERS SET Account_Status = 'REJECTED' WHERE User_ID = ?", (user_id,))
        user = query_db("SELECT Name FROM USERS WHERE User_ID = ?", (user_id,), one=True)
        name = user['Name'] if user else f'User #{user_id}'
        flash(f'Sports Participant request for "{name}" was DECLINED.', 'warning')
    except Exception as e:
        flash(f'Error declining participant: {e}', 'danger')
    return redirect(request.referrer or url_for('admin.dashboard'))

# -----------------------------------------------------------------------------
# Admin direct registration of Sports Participant
# -----------------------------------------------------------------------------
@admin_bp.route('/participants/direct_register', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def direct_register_participant():
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '').strip()
    department_id = request.form.get('department_id')
    register_number = request.form.get('register_number', '').strip().upper()
    academic_year = request.form.get('academic_year', '2026-2027').strip()

    if not name or not email or not password or not department_id or not register_number:
        flash('Please fill in all participant details.', 'danger')
        return redirect(request.referrer or url_for('admin.dashboard'))

    # Check uniqueness
    if query_db("SELECT User_ID FROM USERS WHERE LOWER(Email) = LOWER(?)", (email,), one=True):
        flash('User with this email already exists.', 'danger')
        return redirect(request.referrer or url_for('admin.dashboard'))

    if query_db("SELECT Student_ID FROM STUDENT WHERE Register_Number = ?", (register_number,), one=True):
        flash('Register number is already registered in the system.', 'danger')
        return redirect(request.referrer or url_for('admin.dashboard'))

    try:
        pw_hash = generate_password_hash(password)
        new_uid = execute_db("""
            INSERT INTO USERS (Name, Email, Password_Hash, Role, Account_Status)
            VALUES (?, ?, ?, 'PARTICIPANT', 'ACTIVE')
        """, (name, email, pw_hash), return_id=True)

        execute_db("""
            INSERT INTO STUDENT (User_ID, Department_ID, Register_Number, Academic_Year)
            VALUES (?, ?, ?, ?)
        """, (new_uid, department_id, register_number, academic_year))

        flash(f'Sports Participant "{name}" registered and activated successfully!', 'success')
    except Exception as e:
        flash(f'Error registering participant: {e}', 'danger')

    return redirect(request.referrer or url_for('admin.dashboard'))

# -----------------------------------------------------------------------------
# Sports Events & Result Approvals (Requirement 2 Implemented)
# -----------------------------------------------------------------------------
@admin_bp.route('/events/create', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def create_event():
    event_name = request.form.get('event_name', '').strip()
    category_id = request.form.get('category_id')
    event_type = request.form.get('event_type')
    venue = request.form.get('venue', '').strip()
    event_date = request.form.get('event_date')
    sports_day_id = request.form.get('sports_day_id', 1)
    status = request.form.get('status', 'REGISTRATION_OPEN')

    start_time = request.form.get('start_time', '09:00 AM')
    end_time = request.form.get('end_time', '11:00 AM')

    if not event_name or not category_id or not event_type or not venue or not event_date:
        flash('Please fill in all required event details.', 'danger')
        return redirect(url_for('admin.dashboard'))

    try:
        event_id = execute_db("""
            INSERT INTO SPORTS_EVENT (Sports_Day_ID, Category_ID, Event_Name, Event_Type, Venue, Event_Date, Status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (sports_day_id, category_id, event_name, event_type, venue, event_date, status), return_id=True)

        execute_db("""
            INSERT INTO EVENT_SCHEDULE (Event_ID, Schedule_Date, Start_Time, End_Time)
            VALUES (?, ?, ?, ?)
        """, (event_id, event_date, start_time, end_time))

        flash(f'Sports Event "{event_name}" created successfully in DB!', 'success')
    except Exception as e:
        flash(f'Error creating event: {e}', 'danger')

    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/events/update_status/<int:event_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def update_event_status(event_id):
    new_status = request.form.get('status')
    if new_status in ['UPCOMING', 'REGISTRATION_OPEN', 'REGISTRATION_CLOSED', 'ONGOING', 'COMPLETED', 'CANCELLED']:
        old_event = query_db("SELECT Status FROM SPORTS_EVENT WHERE Event_ID = ?", (event_id,), one=True)
        if old_event:
            old_status = old_event['Status']
            execute_db("UPDATE SPORTS_EVENT SET Status = ? WHERE Event_ID = ?", (new_status, event_id))
            execute_db("""
                INSERT INTO EVENT_STATUS_HISTORY (Event_ID, Old_Status, New_Status, Updated_By)
                VALUES (?, ?, ?, ?)
            """, (event_id, old_status, new_status, session.get('user_id')))
            flash(f'Event status updated to {new_status}.', 'success')
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/results/approve/<int:result_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def approve_result(result_id):
    remarks = request.form.get('remarks', 'Approved by administrator').strip()
    admin_id = session.get('user_id')

    try:
        # 1. Update result status to APPROVED
        execute_db("UPDATE EVENT_RESULT SET Result_Status = 'APPROVED' WHERE Result_ID = ?", (result_id,))
        execute_db("""
            INSERT INTO RESULT_APPROVAL (Result_ID, Approved_By, Approval_Status, Remarks)
            VALUES (?, ?, 'APPROVED', ?)
        """, (result_id, admin_id, remarks))

        result = query_db("""
            SELECT er.*, s.Department_ID AS Student_Dept, t.Department_ID AS Team_Dept
            FROM EVENT_RESULT er
            LEFT JOIN STUDENT s ON er.Student_ID = s.Student_ID
            LEFT JOIN TEAM t ON er.Team_ID = t.Team_ID
            WHERE er.Result_ID = ?
        """, (result_id,), one=True)

        if result:
            dept_id = result['Student_Dept'] if result['Student_ID'] else result['Team_Dept']
            pos = result['Position']
            rule = query_db("SELECT Points FROM SCORING_RULE WHERE Position = ?", (pos,), one=True)
            points = rule['Points'] if rule else (10 if pos == 1 else (7 if pos == 2 else 5))

            # Store department points
            existing_score = query_db("SELECT Score_ID FROM DEPARTMENT_SCORE WHERE Result_ID = ?", (result_id,), one=True)
            if not existing_score:
                execute_db("""
                    INSERT INTO DEPARTMENT_SCORE (Department_ID, Event_ID, Points, Result_ID)
                    VALUES (?, ?, ?, ?)
                """, (dept_id, result['Event_ID'], points, result_id))

            # -------------------------------------------------------------
            # Requirement 2: Once Admin approves a result, immediately finish
            # the event if it is not already marked as COMPLETED.
            # -------------------------------------------------------------
            ev = query_db("SELECT Status, Event_Name FROM SPORTS_EVENT WHERE Event_ID = ?", (result['Event_ID'],), one=True)
            if ev and ev['Status'] != 'COMPLETED':
                execute_db("UPDATE SPORTS_EVENT SET Status = 'COMPLETED' WHERE Event_ID = ?", (result['Event_ID'],))
                execute_db("""
                    INSERT INTO EVENT_STATUS_HISTORY (Event_ID, Old_Status, New_Status, Updated_By)
                    VALUES (?, ?, 'COMPLETED', ?)
                """, (result['Event_ID'], ev['Status'], admin_id))
                flash(f'Result #{result_id} approved! Event "{ev["Event_Name"]}" is now marked as COMPLETED. {points} points credited to department.', 'success')
            else:
                flash(f'Result #{result_id} approved! {points} points credited to department.', 'success')

    except Exception as e:
        flash(f'Error processing approval: {e}', 'danger')

    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/results/reject/<int:result_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def reject_result(result_id):
    remarks = request.form.get('remarks', 'Rejected by administrator').strip()
    admin_id = session.get('user_id')

    try:
        execute_db("UPDATE EVENT_RESULT SET Result_Status = 'REJECTED' WHERE Result_ID = ?", (result_id,))
        execute_db("""
            INSERT INTO RESULT_APPROVAL (Result_ID, Approved_By, Approval_Status, Remarks)
            VALUES (?, ?, 'REJECTED', ?)
        """, (result_id, admin_id, remarks))
        flash(f'Result #{result_id} was rejected.', 'warning')
    except Exception as e:
        flash(f'Error rejecting result: {e}', 'danger')

    return redirect(url_for('admin.dashboard'))
