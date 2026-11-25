import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    BASE_DIR = BASE_DIR
    SECRET_KEY = os.getenv('SECRET_KEY', 'default-sportsync-secret-key-12345')
    
    # Database mode: 'oracle' or 'sqlite'
    DB_TYPE = os.getenv('DB_TYPE', 'oracle').lower()
    
    # Oracle Configuration
    ORACLE_USER = os.getenv('ORACLE_USER', 'sportsync')
    ORACLE_PASSWORD = os.getenv('ORACLE_PASSWORD', 'sportsync_pass')
    ORACLE_HOST = os.getenv('ORACLE_HOST', 'localhost')
    ORACLE_PORT = os.getenv('ORACLE_PORT', '1521')
    ORACLE_SERVICE_NAME = os.getenv('ORACLE_SERVICE_NAME', 'XEPDB1')
    ORACLE_DSN = os.getenv('ORACLE_DSN') or f"{ORACLE_HOST}:{ORACLE_PORT}/{ORACLE_SERVICE_NAME}"
    
    # SQLite fallback configuration
    SQLITE_DB_PATH = os.path.join(BASE_DIR, os.getenv('SQLITE_DB_PATH', 'database/sportsync.db'))
    
    # Application settings
    REPORTS_DIR = os.path.join(BASE_DIR, 'reports')
    DEBUG = os.getenv('FLASK_DEBUG', '1') == '1'
