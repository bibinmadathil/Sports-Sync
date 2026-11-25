import os
from flask import Flask, redirect, url_for, session, request
from config import Config
from database.connection import init_sqlite_db

# Initialize Flask Application
app = Flask(__name__)
app.config.from_object(Config)

# Register Blueprints for all Functional Modules
from routes.auth import auth_bp
from routes.admin import admin_bp
from routes.coordinator import coordinator_bp
from routes.student import student_bp
from routes.events import events_bp
from routes.results import results_bp
from routes.leaderboard import leaderboard_bp

app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(coordinator_bp)
app.register_blueprint(student_bp)
app.register_blueprint(events_bp)
app.register_blueprint(results_bp)
app.register_blueprint(leaderboard_bp)

# Gatekeeper: Restrict entire website until successful login
@app.before_request
def enforce_authentication():
    # Endpoints allowed without logging in: login, register, and static assets
    if request.endpoint:
        allowed_endpoints = ['auth.login', 'auth.register', 'static']
        if request.endpoint not in allowed_endpoints and not request.endpoint.startswith('static'):
            if 'user_id' not in session:
                return redirect(url_for('auth.login'))

# Root route: Redirects to login if unauthenticated, or to Admin Dashboard if logged in
@app.route('/')
def home():
    if 'user_id' in session:
        if session.get('role') == 'ADMIN':
            return redirect(url_for('admin.dashboard'))
        return redirect(url_for('events.upcoming'))
    return redirect(url_for('auth.login'))

# Ensure directories and local DB exist on app startup
with app.app_context():
    os.makedirs(Config.REPORTS_DIR, exist_ok=True)
    os.makedirs(os.path.join(Config.BASE_DIR, 'static', 'images'), exist_ok=True)
    if not os.path.exists(Config.SQLITE_DB_PATH):
        init_sqlite_db()

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    print(f"SportSync College Sports Portal starting on http://localhost:{port}")
    app.run(host='0.0.0.0', port=port, debug=Config.DEBUG)
