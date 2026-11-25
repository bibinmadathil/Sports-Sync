"""
SportSync Database Initialization Utility
Run this script to initialize the SQLite database or verify Oracle connectivity:
    python database/init_db.py
"""
import sys
import os

# Add parent directory to path so imports work cleanly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from database.connection import init_sqlite_db, get_db, Config

def main():
    print("=" * 60)
    print(" SportSync Database Initialization & Connection Check")
    print("=" * 60)
    print(f"Configured DB_TYPE: {Config.DB_TYPE}")
    
    if Config.DB_TYPE == 'oracle':
        print(f"Target Oracle DSN: {Config.ORACLE_DSN}")
        print(f"Target Oracle User: {Config.ORACLE_USER}")
        try:
            conn, db_type = get_db()
            print(f"[SUCCESS] Connected to {db_type.upper()} successfully!")
            conn.close()
        except Exception as e:
            print(f"[NOTICE] Oracle connection could not be established ({e}).")
            print("[INFO] Initializing SQLite local fallback database...")
            init_sqlite_db()
    else:
        print("[INFO] Initializing SQLite local database with schema & sample data...")
        init_sqlite_db()
        print(f"[SUCCESS] SQLite database is ready at: {Config.SQLITE_DB_PATH}")

    print("=" * 60)

if __name__ == '__main__':
    main()
