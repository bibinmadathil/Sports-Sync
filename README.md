# SportSync: Centralized College Sports Day Management System

> **A Centralized College Sports Day Event, Results and Department-Wise Leaderboard Management System**  
> **Proposed Technology:** Python Flask | Oracle Database | SQL | PL/SQL | JSON | XML | Bootstrap 5 | Chart.js

---

## 📌 Project Overview
**SportSync** digitizes and centralizes college Sports Day operations. It replaces disparate notice boards, spreadsheets, and manual paper tally sheets with a single integrated database system.

### Key Capabilities:
- **Event Scheduling & Announcements:** Publish schedules, track/field events, venues, and live updates.
- **Participation & Rosters:** Individual and team registrations with duplicate registration prevention.
- **Result Recording & Approvals:** Coordinators enter performance records; Administrators review and approve results.
- **Automated Department Points Allocation:** Computes department points (1st: 10 pts, 2nd: 7 pts, 3rd: 5 pts) directly from approved results.
- **Dynamic Leaderboard & Podium:** Real-time department standings with medal tallies, points breakdown, and tie-breaking logic.
- **DBMS Syllabus Demonstration:** Complete relational schema, PL/SQL stored procedures, functions, triggers, JSON metadata, and XML processing scripts.

---

## 📂 Project Directory Structure

```text
SportSync/
├── app.py                      # Flask Application entry point & blueprint registration
├── config.py                   # Configuration loader (.env, Oracle/SQLite parameters)
├── requirements.txt            # Python dependencies (Flask, oracledb, python-dotenv)
├── .env.example                # Environment variables template
├── .env                        # Local environment configuration
│
├── database/                   # Database scripts and connectivity
│   ├── connection.py           # Unified database connector (Oracle DB + SQLite fallback)
│   ├── init_db.py              # Quick DB initialization & connection check utility
│   ├── schema.sql              # Relational DDL schema (18 tables, PK/FK/Unique constraints)
│   ├── procedures.sql          # PL/SQL Stored Procedures (Registration, Result Approval, Scoring)
│   ├── functions.sql           # PL/SQL Functions (Department points, Rank calculation, Winners)
│   ├── triggers.sql            # PL/SQL Triggers (Duplicate check, Status history audit)
│   ├── views.sql               # Database Views (Leaderboard, Published Results, Schedules)
│   ├── json_scripts.sql        # Oracle JSON operations (JSON_VALUE, JSON_TABLE, JSON_OBJECT)
│   └── xml_scripts.sql         # Oracle XML operations (XMLELEMENT, XMLTable, XPath queries)
│
├── routes/                     # Modular Flask Blueprints (10 Functional Modules)
│   ├── __init__.py
│   ├── auth.py                 # Authentication, session control, 1-click demo logins
│   ├── admin.py                # Admin console, event creation, status toggle, result approvals
│   ├── coordinator.py          # Coordinator desk, participant rosters, result submission
│   ├── student.py              # Student portal, event registration, enrolled events
│   ├── events.py               # Upcoming & completed event listings, filters, event details
│   ├── results.py              # Official approved event results and medal winners
│   └── leaderboard.py          # Department standings, podium visual, and Chart.js API
│
├── templates/                  # Jinja2 HTML5 Templates (Bootstrap 5 & FontAwesome)
│   ├── base.html               # Master layout with responsive navbar & role-aware menus
│   ├── login.html              # Sign-in page with 1-click role demo switcher
│   ├── admin_dashboard.html    # Admin management panel & pending approval review
│   ├── coordinator_dashboard.html # Coordinator result submission & participant list
│   ├── student_dashboard.html  # Student registration dashboard & personal medals
│   ├── upcoming_events.html    # Schedules, announcements, and search/filter interface
│   ├── completed_events.html   # Completed events and champion showcase
│   ├── event_results.html      # Filterable published results & medal table
│   ├── event_detail.html       # Event details, JSON metadata, and registered rosters
│   └── leaderboard.html        # Department standings, podium, and interactive charts
│
├── static/
│   ├── css/
│   │   └── style.css           # Custom styling, animations, podium badges
│   ├── js/
│   │   └── main.js             # Client-side scripts and chart setup
│   └── images/                 # Image assets
│
└── reports/                    # Generated export reports and documentation
```

---

## 🛠️ Prerequisites & Setup

### 1. Python Environment
Ensure Python 3.10+ is installed on your system.

### 2. Activate Virtual Environment & Install Dependencies
The virtual environment has been created and packages installed:
```powershell
# Activate venv on Windows PowerShell:
.\venv\Scripts\Activate.ps1

# (Optional) Reinstall dependencies if needed:
pip install -r requirements.txt
```

### 3. Database Configuration (`.env`)
By default, `.env` is configured to run with `DB_TYPE=sqlite` for instant local testing without requiring an active Oracle Database service:
```ini
DB_TYPE=sqlite
SQLITE_DB_PATH=database/sportsync.db
```

#### To connect to Oracle Database (e.g., Oracle XE 21c / 19c / 23ai):
Edit `.env`:
```ini
DB_TYPE=oracle
ORACLE_USER=sportsync
ORACLE_PASSWORD=sportsync_pass
ORACLE_HOST=localhost
ORACLE_PORT=1521
ORACLE_SERVICE_NAME=XEPDB1
```

Run the initialization script:
```powershell
python database/init_db.py
```

---

## 🚀 Running the Web Application

Start the Flask development server:
```powershell
python app.py
```
Open your browser and navigate to:
👉 **[http://localhost:5000](http://localhost:5000)**

---

## 👥 4 User Roles & Access Architecture

SportSync manages 4 distinct user types stored in the database:

| Role | Access Level & Landing Page | Registration & Creation Workflow |
| :--- | :--- | :--- |
| **Admin** | **Highest Privilege** (`/admin/dashboard`)<br>Full system control, event management, and approvals | Only an existing Admin can create another Admin or Sports Coordinator |
| **Sports Coordinator** | **Coordinator Desk** (`/coordinator/dashboard`)<br>Department participant management & score submission | Created exclusively by an Admin with department assignment |
| **Sports Participant** | **Participant Portal** (`/student/dashboard`)<br>Event participation & medal tally | Registers on the `/register` page with `PENDING` status. Activated once an Admin or Coordinator **Accepts** the request |
| **Normal User** | **Public Portal** (`/events/upcoming`)<br>View upcoming events, completed events, and leaderboards | Direct self-registration on the `/register` page with immediate `ACTIVE` access |

---

## 🔐 Initial Root Administrator Credentials

The database comes pre-seeded with the initial Administrator account:
* **Username**: `admin` *(or `admin@sportsync.edu`)*
* **Password**: `Admin@2026`
* **Role**: `ADMIN`
* **Landing Portal**: `/admin/dashboard`

---

## 🎓 DBMS Syllabus Mapping Checklist

| Syllabus Topic | File & Implementation Detail |
| :--- | :--- |
| **DDL, DML, TCL** | `database/schema.sql` (Tables with PK, FK, Unique, Check constraints, Commit/Rollback) |
| **PL/SQL Procedures** | `database/procedures.sql` (`sp_register_participant`, `sp_submit_event_result`, `sp_calculate_points`, `sp_approve_result`) |
| **PL/SQL Functions** | `database/functions.sql` (`fn_get_department_points`, `fn_get_department_rank`, `fn_get_event_winner`) |
| **Triggers** | `database/triggers.sql` (`trg_audit_event_status`, `trg_prevent_dup_registration`, `trg_validate_event_result`) |
| **Views & CTEs** | `database/views.sql` (`vw_upcoming_events`, `vw_published_results`, `vw_department_leaderboard` using `DENSE_RANK()`, `WITH` CTEs) |
| **JSON Support** | `database/json_scripts.sql` (JSON metadata extraction using `JSON_VALUE`, `JSON_TABLE`, `JSON_OBJECT`, `JSON_EXISTS`) |
| **XML Support** | `database/xml_scripts.sql` (Result documents using `XMLELEMENT`, `XMLAGG`, `XMLTable`, and XPath extraction) |
| **Python Connectivity** | `database/connection.py` (Using `python-oracledb` thin/thick mode and connection abstraction) |
