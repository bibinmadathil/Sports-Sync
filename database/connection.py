import os
import sqlite3
from config import Config

# Try importing oracledb
try:
    import oracledb
    ORACLE_AVAILABLE = True
except ImportError:
    ORACLE_AVAILABLE = False


def get_db_type():
    """Determine effective database type."""
    if Config.DB_TYPE == 'oracle' and ORACLE_AVAILABLE:
        return 'oracle'
    return 'sqlite'


def get_oracle_connection():
    """Create and return an Oracle Database connection."""
    if not ORACLE_AVAILABLE:
        raise RuntimeError("oracledb package is not installed.")
    
    return oracledb.connect(
        user=Config.ORACLE_USER,
        password=Config.ORACLE_PASSWORD,
        dsn=Config.ORACLE_DSN
    )


def get_sqlite_connection():
    """Create and return a SQLite connection with row dictionary factory."""
    os.makedirs(os.path.dirname(Config.SQLITE_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(Config.SQLITE_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    """Get active database connection based on configuration."""
    db_type = get_db_type()
    if db_type == 'oracle':
        try:
            return get_oracle_connection(), 'oracle'
        except Exception as e:
            print(f"[SportSync DB Warning] Could not connect to Oracle ({e}). Falling back to SQLite local database.")
            return get_sqlite_connection(), 'sqlite'
    return get_sqlite_connection(), 'sqlite'


def query_db(query, args=(), one=False):
    """
    Execute a SELECT query and return rows as list of dicts (or single dict).
    Automatically handles Oracle vs SQLite cursor mapping.
    """
    conn, db_type = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(query, args)
        if db_type == 'oracle':
            # Map column names to dict
            cols = [col[0].lower() for col in cursor.description]
            rows = [dict(zip(cols, row)) for row in cursor.fetchall()]
        else:
            rows = [dict(row) for row in cursor.fetchall()]
        
        return (rows[0] if rows else None) if one else rows
    finally:
        cursor.close()
        conn.close()


def execute_db(query, args=(), return_id=False):
    """
    Execute an INSERT/UPDATE/DELETE statement and commit.
    Optionally returns the newly inserted ID.
    """
    conn, db_type = get_db()
    cursor = conn.cursor()
    last_id = None
    try:
        cursor.execute(query, args)
        if return_id:
            if db_type == 'sqlite':
                last_id = cursor.lastrowid
            else:
                last_id = cursor.lastrowid
        conn.commit()
        return last_id
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()
        conn.close()


def init_sqlite_db():
    """
    Initializes SQLite with SportSync schema and sample data for offline testing.
    """
    conn = get_sqlite_connection()
    cursor = conn.cursor()

    # Create tables compatible with SQLite
    cursor.executescript("""
    CREATE TABLE IF NOT EXISTS DEPARTMENT (
        Department_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Department_Name TEXT NOT NULL,
        Department_Code TEXT NOT NULL UNIQUE
    );

    CREATE TABLE IF NOT EXISTS USERS (
        User_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Name TEXT NOT NULL,
        Email TEXT NOT NULL UNIQUE,
        Password_Hash TEXT NOT NULL,
        Role TEXT NOT NULL CHECK (Role IN ('ADMIN', 'COORDINATOR', 'PARTICIPANT', 'NORMAL', 'STUDENT', 'PUBLIC')),
        Account_Status TEXT DEFAULT 'ACTIVE' CHECK (Account_Status IN ('ACTIVE', 'PENDING', 'REJECTED', 'INACTIVE'))
    );

    CREATE TABLE IF NOT EXISTS STUDENT (
        Student_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        User_ID INTEGER NOT NULL UNIQUE REFERENCES USERS(User_ID) ON DELETE CASCADE,
        Department_ID INTEGER NOT NULL REFERENCES DEPARTMENT(Department_ID),
        Register_Number TEXT NOT NULL UNIQUE,
        Academic_Year TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS SPORTS_COORDINATOR (
        Coordinator_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        User_ID INTEGER NOT NULL UNIQUE REFERENCES USERS(User_ID) ON DELETE CASCADE,
        Department_ID INTEGER NOT NULL REFERENCES DEPARTMENT(Department_ID)
    );

    CREATE TABLE IF NOT EXISTS EVENT_CATEGORY (
        Category_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Category_Name TEXT NOT NULL UNIQUE,
        Description TEXT
    );

    CREATE TABLE IF NOT EXISTS SPORTS_DAY (
        Sports_Day_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Academic_Year TEXT NOT NULL UNIQUE,
        Start_Date TEXT NOT NULL,
        End_Date TEXT NOT NULL,
        Status TEXT DEFAULT 'ACTIVE' CHECK (Status IN ('UPCOMING', 'ACTIVE', 'COMPLETED'))
    );

    CREATE TABLE IF NOT EXISTS SPORTS_EVENT (
        Event_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Sports_Day_ID INTEGER NOT NULL REFERENCES SPORTS_DAY(Sports_Day_ID) ON DELETE CASCADE,
        Category_ID INTEGER NOT NULL REFERENCES EVENT_CATEGORY(Category_ID),
        Event_Name TEXT NOT NULL,
        Event_Type TEXT NOT NULL CHECK (Event_Type IN ('INDIVIDUAL', 'TEAM')),
        Venue TEXT NOT NULL,
        Event_Date TEXT NOT NULL,
        Status TEXT DEFAULT 'UPCOMING'
    );

    CREATE TABLE IF NOT EXISTS EVENT_SCHEDULE (
        Schedule_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Event_ID INTEGER NOT NULL REFERENCES SPORTS_EVENT(Event_ID) ON DELETE CASCADE,
        Schedule_Date TEXT NOT NULL,
        Start_Time TEXT NOT NULL,
        End_Time TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS EVENT_REGISTRATION (
        Registration_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Event_ID INTEGER NOT NULL REFERENCES SPORTS_EVENT(Event_ID) ON DELETE CASCADE,
        Student_ID INTEGER NOT NULL REFERENCES STUDENT(Student_ID) ON DELETE CASCADE,
        Registration_Date TEXT DEFAULT CURRENT_TIMESTAMP,
        Status TEXT DEFAULT 'APPROVED',
        UNIQUE(Event_ID, Student_ID)
    );

    CREATE TABLE IF NOT EXISTS TEAM (
        Team_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Event_ID INTEGER NOT NULL REFERENCES SPORTS_EVENT(Event_ID) ON DELETE CASCADE,
        Department_ID INTEGER NOT NULL REFERENCES DEPARTMENT(Department_ID),
        Team_Name TEXT NOT NULL,
        UNIQUE(Event_ID, Department_ID, Team_Name)
    );

    CREATE TABLE IF NOT EXISTS TEAM_MEMBER (
        Team_Member_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Team_ID INTEGER NOT NULL REFERENCES TEAM(Team_ID) ON DELETE CASCADE,
        Student_ID INTEGER NOT NULL REFERENCES STUDENT(Student_ID) ON DELETE CASCADE,
        UNIQUE(Team_ID, Student_ID)
    );

    CREATE TABLE IF NOT EXISTS SCORING_RULE (
        Rule_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Position INTEGER NOT NULL UNIQUE,
        Points INTEGER NOT NULL,
        Effective_From TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS EVENT_RESULT (
        Result_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Event_ID INTEGER NOT NULL REFERENCES SPORTS_EVENT(Event_ID) ON DELETE CASCADE,
        Student_ID INTEGER REFERENCES STUDENT(Student_ID) ON DELETE SET NULL,
        Team_ID INTEGER REFERENCES TEAM(Team_ID) ON DELETE SET NULL,
        Position INTEGER NOT NULL CHECK (Position IN (1, 2, 3)),
        Performance TEXT,
        Result_Status TEXT DEFAULT 'PENDING' CHECK (Result_Status IN ('PENDING', 'APPROVED', 'REJECTED')),
        UNIQUE(Event_ID, Position)
    );

    CREATE TABLE IF NOT EXISTS RESULT_APPROVAL (
        Approval_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Result_ID INTEGER NOT NULL REFERENCES EVENT_RESULT(Result_ID) ON DELETE CASCADE,
        Approved_By INTEGER NOT NULL REFERENCES USERS(User_ID),
        Approval_Status TEXT NOT NULL,
        Approved_Date TEXT DEFAULT CURRENT_TIMESTAMP,
        Remarks TEXT
    );

    CREATE TABLE IF NOT EXISTS DEPARTMENT_SCORE (
        Score_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Department_ID INTEGER NOT NULL REFERENCES DEPARTMENT(Department_ID) ON DELETE CASCADE,
        Event_ID INTEGER NOT NULL REFERENCES SPORTS_EVENT(Event_ID) ON DELETE CASCADE,
        Points INTEGER NOT NULL,
        Result_ID INTEGER NOT NULL UNIQUE REFERENCES EVENT_RESULT(Result_ID) ON DELETE CASCADE,
        Updated_Date TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS ANNOUNCEMENT (
        Announcement_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Title TEXT NOT NULL,
        Description TEXT NOT NULL,
        Created_By INTEGER NOT NULL REFERENCES USERS(User_ID),
        Created_Date TEXT DEFAULT CURRENT_TIMESTAMP,
        Status TEXT DEFAULT 'PUBLISHED'
    );

    CREATE TABLE IF NOT EXISTS EVENT_STATUS_HISTORY (
        History_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Event_ID INTEGER NOT NULL REFERENCES SPORTS_EVENT(Event_ID) ON DELETE CASCADE,
        Old_Status TEXT,
        New_Status TEXT NOT NULL,
        Updated_By INTEGER REFERENCES USERS(User_ID),
        Updated_Date TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS EVENT_METADATA (
        Metadata_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Event_ID INTEGER NOT NULL UNIQUE REFERENCES SPORTS_EVENT(Event_ID) ON DELETE CASCADE,
        Metadata_JSON TEXT
    );
    """)

    # Initial baseline configuration seed
    cursor.execute("SELECT COUNT(*) FROM DEPARTMENT")
    if cursor.fetchone()[0] == 0:
        cursor.executescript("""
        -- Participating College Departments
        INSERT INTO DEPARTMENT (Department_ID, Department_Name, Department_Code) VALUES (1, 'Computer Science & Engineering', 'CSE');
        INSERT INTO DEPARTMENT (Department_ID, Department_Name, Department_Code) VALUES (2, 'Electronics & Communication', 'ECE');
        INSERT INTO DEPARTMENT (Department_ID, Department_Name, Department_Code) VALUES (3, 'Mechanical Engineering', 'MECH');
        INSERT INTO DEPARTMENT (Department_ID, Department_Name, Department_Code) VALUES (4, 'Civil Engineering', 'CIVIL');
        INSERT INTO DEPARTMENT (Department_ID, Department_Name, Department_Code) VALUES (5, 'Information Technology', 'IT');
        INSERT INTO DEPARTMENT (Department_ID, Department_Name, Department_Code) VALUES (6, 'Electrical & Electronics', 'EEE');

        -- Official Scoring Rules (1st: 10 pts, 2nd: 7 pts, 3rd: 5 pts)
        INSERT INTO SCORING_RULE (Rule_ID, Position, Points) VALUES (1, 1, 10);
        INSERT INTO SCORING_RULE (Rule_ID, Position, Points) VALUES (2, 2, 7);
        INSERT INTO SCORING_RULE (Rule_ID, Position, Points) VALUES (3, 3, 5);

        -- Event Categories
        INSERT INTO EVENT_CATEGORY (Category_ID, Category_Name, Description) VALUES
        (1, 'Track Events', 'Sprint races, hurdles, distance and relay events'),
        (2, 'Field Events', 'Jumping and throwing events such as long jump, high jump and shot put'),
        (3, 'Team Sports', 'Football, basketball, volleyball and relay events'),
        (4, 'Indoor Games', 'Badminton, table tennis, chess and carrom');

        -- Academic Year Sports Day Edition
        INSERT INTO SPORTS_DAY (Sports_Day_ID, Academic_Year, Start_Date, End_Date, Status) VALUES
        (1, '2026-2027', '2026-11-20', '2026-11-25', 'ACTIVE');

        -- Default Root System Administrator (admin / Admin@2026)
        INSERT INTO USERS (User_ID, Name, Email, Password_Hash, Role, Account_Status) VALUES
        (1, 'System Administrator', 'admin@sportsync.edu', 'scrypt:32768:8:1$RTWbBxzZJlQkfw2d$34cd1cf88478b5fec3be58c27ef935668390a4d9c8bdb81abad3924bb8341ae0e95b8bb8a508207e7303cab762ba21555f1deabf2bffdc1cba1c6eae660253e8', 'ADMIN', 'ACTIVE');
        """)

    conn.commit()
    conn.close()
    print("[SportSync DB] Database schema and initial baseline ready.")
    print("[SportSync DB] Local database initialized successfully with schema and sample data.")
