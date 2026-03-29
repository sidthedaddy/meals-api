"""
Import recipes from CSV into the SQLite database.

Usage:
    python import_csv.py <path_to_csv>
    python import_csv.py                  # defaults to recipes_export.csv
"""

import csv
import sys
import os
from database import init_db, get_db

DEFAULT_CSV = "recipes_export.csv"


def parse_int(value: str, default: int = 0) -> int:
    """Safely parse integer from CSV value."""
    try:
        return int(float(value)) if value.strip() else default
    except (ValueError, TypeError):
        return default


def parse_float(value: str, default: float = 0.0) -> float:
    """Safely parse float from CSV value."""
    try:
        return float(value) if value.strip() else default
    except (ValueError, TypeError):
        return default


def import_csv(csv_path: str):
    """Import recipes from a CSV file into the database."""
    if not os.path.exists(csv_path):
        print(f"Error: File not found: {csv_path}")
        sys.exit(1)

    # Initialize DB schema
    init_db()

    imported = 0
    skipped = 0
    errors = 0

    with get_db() as conn:
        # Clear existing FTS data for re-import
        conn.execute("DELETE FROM recipes_fts")
        conn.execute("DELETE FROM recipes")

        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)

            batch = []
            fts_batch = []

            for i, row in enumerate(reader):
                try:
                    recipe_id = row.get("id", "").strip()
                    name = row.get("name", "").strip()

                    if not recipe_id or not name:
                        skipped += 1
                        continue

                    recipe = (
                        recipe_id,
                        name,
                        row.get("cuisine", "").strip(),
                        row.get("meal_type", "").strip(),
                        row.get("difficulty", "").strip(),
                        parse_int(row.get("prep_time", "0")),
                        parse_int(row.get("cook_time", "0")),
                        parse_int(row.get("total_time", "0")),
                        parse_int(row.get("servings", "1"), default=1),
                        parse_float(row.get("calories_per_serving", "0")),
                        parse_float(row.get("protein_g", "0")),
                        parse_float(row.get("carbs_g", "0")),
                        parse_float(row.get("fat_g", "0")),
                        row.get("dietary_tags", "{}").strip(),
                        row.get("tags", "{}").strip(),
                        row.get("ingredients_display", "").strip(),
                        row.get("image_url", "").strip(),
                    )
                    batch.append(recipe)

                    fts_batch.append((
                        recipe_id,
                        name,
                        row.get("ingredients_display", "").strip(),
                        row.get("cuisine", "").strip(),
                        row.get("tags", "{}").strip(),
                    ))

                    # Insert in batches of 1000
                    if len(batch) >= 1000:
                        conn.executemany(
                            """INSERT OR REPLACE INTO recipes
                            (id, name, cuisine, meal_type, difficulty, prep_time,
                             cook_time, total_time, servings, calories_per_serving,
                             protein_g, carbs_g, fat_g, dietary_tags, tags,
                             ingredients_display, image_url)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            batch,
                        )
                        conn.executemany(
                            """INSERT INTO recipes_fts (id, name, ingredients_display, cuisine, tags)
                            VALUES (?, ?, ?, ?, ?)""",
                            fts_batch,
                        )
                        imported += len(batch)
                        batch = []
                        fts_batch = []

                        if imported % 10000 == 0:
                            print(f"  Imported {imported} recipes...")

                except Exception as e:
                    errors += 1
                    if errors <= 5:
                        print(f"  Error on row {i + 1}: {e}")

            # Insert remaining batch
            if batch:
                conn.executemany(
                    """INSERT OR REPLACE INTO recipes
                    (id, name, cuisine, meal_type, difficulty, prep_time,
                     cook_time, total_time, servings, calories_per_serving,
                     protein_g, carbs_g, fat_g, dietary_tags, tags,
                     ingredients_display, image_url)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    batch,
                )
                conn.executemany(
                    """INSERT INTO recipes_fts (id, name, ingredients_display, cuisine, tags)
                    VALUES (?, ?, ?, ?, ?)""",
                    fts_batch,
                )
                imported += len(batch)

    print(f"\nImport complete:")
    print(f"  Imported: {imported}")
    print(f"  Skipped:  {skipped}")
    print(f"  Errors:   {errors}")


if __name__ == "__main__":
    csv_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CSV
    print(f"Importing from: {csv_path}")
    import_csv(csv_path)
