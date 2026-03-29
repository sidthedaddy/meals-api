"""
Database setup and connection management using SQLite.
Easily swappable to PostgreSQL later by changing the connection logic.
"""

import sqlite3
import os
from contextlib import contextmanager

DATABASE_PATH = os.getenv("DATABASE_PATH", "meals.db")


def get_connection() -> sqlite3.Connection:
    """Create a new database connection with optimized settings."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def get_db():
    """Context manager for database connections."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Initialize database tables and indexes."""
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS recipes (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                cuisine TEXT DEFAULT '',
                meal_type TEXT DEFAULT '',
                difficulty TEXT DEFAULT '',
                prep_time INTEGER DEFAULT 0,
                cook_time INTEGER DEFAULT 0,
                total_time INTEGER DEFAULT 0,
                servings INTEGER DEFAULT 1,
                calories_per_serving REAL DEFAULT 0,
                protein_g REAL DEFAULT 0,
                carbs_g REAL DEFAULT 0,
                fat_g REAL DEFAULT 0,
                dietary_tags TEXT DEFAULT '{}',
                tags TEXT DEFAULT '{}',
                ingredients_display TEXT DEFAULT '',
                image_url TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            -- Indexes for common query patterns
            CREATE INDEX IF NOT EXISTS idx_recipes_cuisine ON recipes(cuisine);
            CREATE INDEX IF NOT EXISTS idx_recipes_meal_type ON recipes(meal_type);
            CREATE INDEX IF NOT EXISTS idx_recipes_difficulty ON recipes(difficulty);
            CREATE INDEX IF NOT EXISTS idx_recipes_calories ON recipes(calories_per_serving);
            CREATE INDEX IF NOT EXISTS idx_recipes_total_time ON recipes(total_time);
            CREATE INDEX IF NOT EXISTS idx_recipes_name ON recipes(name);

            -- Full-text search table for ingredient-based lookups
            CREATE VIRTUAL TABLE IF NOT EXISTS recipes_fts USING fts5(
                id UNINDEXED,
                name,
                ingredients_display,
                cuisine,
                tags
            );
        """)
        print("Database initialized successfully.")
