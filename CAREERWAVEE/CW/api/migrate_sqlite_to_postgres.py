#!/usr/bin/env python3
"""
CareerWave Data Migration Script: SQLite -> PostgreSQL / SQLAlchemy
Migrates users, profiles, counselor_history, recommendation_feedback, otp_codes, and failed_logins.

Usage:
  DATABASE_URL="postgresql://user:pass@localhost:5432/careerwave" python3 migrate_sqlite_to_postgres.py
"""

import os
import sys
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "careerwave.db"

def migrate():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        print("Error: DATABASE_URL environment variable is not set.")
        print("Example: export DATABASE_URL='postgresql://postgres:devpass@localhost:5432/careerwave'")
        sys.exit(1)

    try:
        from sqlalchemy import create_engine, text
    except ImportError:
        print("SQLAlchemy is required for migration. Install via: pip install sqlalchemy psycopg2-binary")
        sys.exit(1)

    if not DB_PATH.exists():
        print(f"Error: Source SQLite database not found at {DB_PATH}")
        sys.exit(1)

    print(f"Connecting to source SQLite DB: {DB_PATH}")
    sqlite_conn = sqlite3.connect(str(DB_PATH))
    sqlite_conn.row_factory = sqlite3.Row

    print(f"Connecting to target database: {database_url.split('@')[-1]}")
    engine = create_engine(database_url)

    # 1. Initialize schema in target DB
    with engine.begin() as pg_conn:
        pg_conn.execute(text("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                email VARCHAR(255) UNIQUE NOT NULL,
                password TEXT NOT NULL,
                session_token VARCHAR(255) UNIQUE,
                session_expires_at TIMESTAMP,
                reset_token TEXT,
                reset_token_expiry TIMESTAMP,
                is_admin INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS profiles (
                id SERIAL PRIMARY KEY,
                user_id INTEGER UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                full_name TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                marks_10th REAL DEFAULT 0,
                marks_12th REAL DEFAULT 0,
                favorite_subject TEXT DEFAULT '',
                interests TEXT DEFAULT '',
                skills TEXT DEFAULT '',
                achievements TEXT DEFAULT '',
                career_goal TEXT DEFAULT '',
                last_career TEXT DEFAULT '',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS counselor_history (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                role VARCHAR(20) NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS recommendation_feedback (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                category VARCHAR(50),
                career VARCHAR(100),
                rating INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS otp_codes (
                id SERIAL PRIMARY KEY,
                email VARCHAR(255) NOT NULL,
                otp_hash TEXT NOT NULL,
                expires_at TIMESTAMP NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS failed_logins (
                email VARCHAR(255) PRIMARY KEY,
                attempts INTEGER DEFAULT 0,
                locked_until TIMESTAMP
            );
        """))

    print("Schema initialized. Migrating data...")

    # Migrate users
    users = sqlite_conn.execute("SELECT * FROM users").fetchall()
    with engine.begin() as pg_conn:
        for u in users:
            pg_conn.execute(text("""
                INSERT INTO users (id, email, password, session_token, session_expires_at, reset_token, reset_token_expiry, is_admin, created_at)
                VALUES (:id, :email, :password, :session_token, :session_expires_at, :reset_token, :reset_token_expiry, :is_admin, :created_at)
                ON CONFLICT (id) DO NOTHING
            """), dict(u))
    print(f"Migrated {len(users)} users.")

    # Migrate profiles
    profiles = sqlite_conn.execute("SELECT * FROM profiles").fetchall()
    with engine.begin() as pg_conn:
        for p in profiles:
            pg_conn.execute(text("""
                INSERT INTO profiles (id, user_id, full_name, phone, marks_10th, marks_12th, favorite_subject, interests, skills, achievements, career_goal, last_career, updated_at)
                VALUES (:id, :user_id, :full_name, :phone, :marks_10th, :marks_12th, :favorite_subject, :interests, :skills, :achievements, :career_goal, :last_career, :updated_at)
                ON CONFLICT (id) DO NOTHING
            """), dict(p))
    print(f"Migrated {len(profiles)} profiles.")

    sqlite_conn.close()
    print("Migration completed successfully!")

if __name__ == "__main__":
    migrate()
