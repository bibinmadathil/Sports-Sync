from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps
from database.connection import query_db, execute_db

auth_bp = Blueprint('auth', __name__)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this section.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in first.', 'warning')
                return redirect(url_for('auth.login'))
            user_role = session.get('role')
            if user_role not in allowed_roles:
                flash('Access denied: You do not have permission for this section.', 'danger')
                if user_role == 'ADMIN':
                    return redirect(url_for('admin.dashboard'))
                elif user_role == 'COORDINATOR':
                    return redirect(url_for('coordinator.dashboard'))
                elif user_role in ('PARTICIPANT', 'STUDENT'):
                    return redirect(url_for('student.dashboard'))
                else:
                    return redirect(url_for('events.upcoming'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    # If already logged in, redirect to appropriate role portal
    if 'user_id' in session:
        role = session.get('role')
        if role == 'ADMIN':
            return redirect(url_for('admin.dashboard'))
        elif role == 'COORDINATOR':
            return redirect(url_for('coordinator.dashboard'))
        elif role in ('PARTICIPANT', 'STUDENT'):
            return redirect(url_for('student.dashboard'))
        else:
            return redirect(url_for('events.upcoming'))

    if request.method == 'POST':
        login_input = request.form.get('username', '').strip()
        if not login_input:
            login_input = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        # Query user from DB matching Email or admin username alias
        user = query_db("""
            SELECT * FROM USERS 
            WHERE LOWER(Email) = LOWER(?) 
               OR LOWER(Email) = LOWER(?) || '@sportsync.edu'
               OR (LOWER(?) = 'admin' AND Role = 'ADMIN')
        """, (login_input, login_input, login_input), one=True)

        if user:
            # Check Account Status
            if user['Account_Status'] == 'PENDING':
                flash('Your sports participant registration is PENDING approval by an Administrator or Sports Coordinator. Please wait for approval before logging in.', 'warning')
                return render_template('login.html')

            if user['Account_Status'] == 'REJECTED':
                flash('Your account registration request was declined. Please contact the sports department administrator.', 'danger')
                return render_template('login.html')

            if user['Account_Status'] == 'INACTIVE':
                flash('Your account has been deactivated. Please contact support.', 'danger')
                return render_template('login.html')

            # Verify password against DB hash
            valid = False
            if user['Password_Hash'].startswith(('scrypt:', 'pbkdf2:')):
                try:
                    valid = check_password_hash(user['Password_Hash'], password)
                except Exception:
                    valid = False
            else:
                valid = (user['Password_Hash'] == password)

            if valid:
                session.clear()
                session['user_id'] = user['User_ID']
                session['name'] = user['Name']
                session['email'] = user['Email']
                session['role'] = user['Role']

                # Attach role specific records from DB
                if user['Role'] in ('PARTICIPANT', 'STUDENT'):
                    st = query_db("SELECT * FROM STUDENT WHERE User_ID = ?", (user['User_ID'],), one=True)
                    if st:
                        session['student_id'] = st['Student_ID']
                        session['department_id'] = st['Department_ID']
                elif user['Role'] == 'COORDINATOR':
                    coord = query_db("SELECT * FROM SPORTS_COORDINATOR WHERE User_ID = ?", (user['User_ID'],), one=True)
                    if coord:
                        session['coordinator_id'] = coord['Coordinator_ID']
                        session['department_id'] = coord['Department_ID']

                flash(f"Welcome back, {user['Name']}! Logged in as {user['Role']}.", 'success')

                # Redirect dynamically based on role (Requirement 1)
                if user['Role'] == 'ADMIN':
                    return redirect(url_for('admin.dashboard'))
                elif user['Role'] == 'COORDINATOR':
                    return redirect(url_for('coordinator.dashboard'))
                elif user['Role'] in ('PARTICIPANT', 'STUDENT'):
                    return redirect(url_for('student.dashboard'))
                else: # NORMAL user
                    return redirect(url_for('events.upcoming'))
            else:
                flash('Invalid credentials. Please verify your password.', 'danger')
        else:
            flash('No user account found matching those credentials.', 'danger')

    return render_template('login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    departments = query_db("SELECT * FROM DEPARTMENT ORDER BY Department_Name ASC")

    if request.method == 'POST':
        user_type = request.form.get('user_type') # 'NORMAL' or 'PARTICIPANT'
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        if not name or not email or not password:
            flash('Please complete all required fields.', 'danger')
            return render_template('register.html', departments=departments)

        # Check if email already registered in DB
        existing_user = query_db("SELECT User_ID FROM USERS WHERE LOWER(Email) = LOWER(?)", (email,), one=True)
        if existing_user:
            flash('An account with this email address already exists. Please sign in.', 'danger')
            return render_template('register.html', departments=departments)

        password_hash = generate_password_hash(password)

        if user_type == 'NORMAL':
            # Direct registration for Normal User
            try:
                execute_db("""
                    INSERT INTO USERS (Name, Email, Password_Hash, Role, Account_Status)
                    VALUES (?, ?, ?, 'NORMAL', 'ACTIVE')
                """, (name, email, password_hash))
                flash('Registration successful! You can now log in to view events, results, and leaderboards.', 'success')
                return redirect(url_for('auth.login'))
            except Exception as e:
                flash(f'Error registering user: {e}', 'danger')
                return render_template('register.html', departments=departments)

        elif user_type == 'PARTICIPANT':
            # Sports Participant registration: requires admin/coordinator approval
            department_id = request.form.get('department_id')
            register_number = request.form.get('register_number', '').strip().upper()
            academic_year = request.form.get('academic_year', '2026-2027').strip()

            if not department_id or not register_number:
                flash('Department and College Register Number are required for sports participants.', 'danger')
                return render_template('register.html', departments=departments)

            # Check if register number already used in STUDENT table
            existing_reg = query_db("SELECT Student_ID FROM STUDENT WHERE Register_Number = ?", (register_number,), one=True)
            if existing_reg:
                flash('This college register number is already registered.', 'danger')
                return render_template('register.html', departments=departments)

            try:
                # 1. Insert into USERS with PENDING status
                new_user_id = execute_db("""
                    INSERT INTO USERS (Name, Email, Password_Hash, Role, Account_Status)
                    VALUES (?, ?, ?, 'PARTICIPANT', 'PENDING')
                """, (name, email, password_hash), return_id=True)

                # 2. Insert into STUDENT table
                execute_db("""
                    INSERT INTO STUDENT (User_ID, Department_ID, Register_Number, Academic_Year)
                    VALUES (?, ?, ?, ?)
                """, (new_user_id, department_id, register_number, academic_year))

                flash('Your Sports Participant registration has been submitted! It is now pending approval by an Administrator or Sports Coordinator. You can log in once approved.', 'info')
                return redirect(url_for('auth.login'))
            except Exception as e:
                flash(f'Error registering sports participant: {e}', 'danger')
                return render_template('register.html', departments=departments)

    return render_template('register.html', departments=departments)

@auth_bp.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('auth.login'))
