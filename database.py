"""
Database setup and connection management using PostgreSQL.
"""

import os
from contextlib import contextmanager
import psycopg2
import psycopg2.extras

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is not set")


def get_connection():
    """Create a new database connection."""
    conn = psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor)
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
        cur = conn.cursor()
        cur.execute("""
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

            CREATE INDEX IF NOT EXISTS idx_recipes_cuisine ON recipes(cuisine);
            CREATE INDEX IF NOT EXISTS idx_recipes_meal_type ON recipes(meal_type);
            CREATE INDEX IF NOT EXISTS idx_recipes_difficulty ON recipes(difficulty);
            CREATE INDEX IF NOT EXISTS idx_recipes_calories ON recipes(calories_per_serving);
            CREATE INDEX IF NOT EXISTS idx_recipes_total_time ON recipes(total_time);
            CREATE INDEX IF NOT EXISTS idx_recipes_name ON recipes(name);

            CREATE INDEX IF NOT EXISTS idx_recipes_fts ON recipes
                USING gin(to_tsvector('english',
                    coalesce(name, '') || ' ' ||
                    coalesce(ingredients_display, '') || ' ' ||
                    coalesce(cuisine, '') || ' ' ||
                    coalesce(tags, '')
                ));
        """)
        cur.close()
    print("Database initialized successfully.")
