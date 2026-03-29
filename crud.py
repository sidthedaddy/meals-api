"""
CRUD operations and search logic for recipes.
"""

import uuid
import math
from typing import Optional, List, Tuple


def _row_to_dict(row) -> dict:
    """Convert a sqlite3.Row to a dictionary."""
    return dict(row) if row else None


def _rows_to_dicts(rows) -> List[dict]:
    """Convert a list of sqlite3.Row to list of dicts."""
    return [dict(r) for r in rows]


# ----- CREATE -----

def create_recipe(conn, data: dict) -> dict:
    """Create a new recipe and return it."""
    recipe_id = str(uuid.uuid4())
    conn.execute(
        """INSERT INTO recipes
        (id, name, cuisine, meal_type, difficulty, prep_time, cook_time,
         total_time, servings, calories_per_serving, protein_g, carbs_g,
         fat_g, dietary_tags, tags, ingredients_display, image_url)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            recipe_id,
            data["name"],
            data.get("cuisine", ""),
            data.get("meal_type", ""),
            data.get("difficulty", ""),
            data.get("prep_time", 0),
            data.get("cook_time", 0),
            data.get("total_time", 0),
            data.get("servings", 1),
            data.get("calories_per_serving", 0),
            data.get("protein_g", 0),
            data.get("carbs_g", 0),
            data.get("fat_g", 0),
            data.get("dietary_tags", "{}"),
            data.get("tags", "{}"),
            data.get("ingredients_display", ""),
            data.get("image_url", ""),
        ),
    )
    # Add to FTS index
    conn.execute(
        """INSERT INTO recipes_fts (id, name, ingredients_display, cuisine, tags)
        VALUES (?, ?, ?, ?, ?)""",
        (
            recipe_id,
            data["name"],
            data.get("ingredients_display", ""),
            data.get("cuisine", ""),
            data.get("tags", "{}"),
        ),
    )
    return get_recipe_by_id(conn, recipe_id)


# ----- READ -----

def get_recipe_by_id(conn, recipe_id: str) -> Optional[dict]:
    """Get a single recipe by ID."""
    row = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    return _row_to_dict(row)


def get_recipes(
    conn,
    page: int = 1,
    page_size: int = 20,
    cuisine: Optional[str] = None,
    meal_type: Optional[str] = None,
    difficulty: Optional[str] = None,
    min_calories: Optional[float] = None,
    max_calories: Optional[float] = None,
    max_total_time: Optional[int] = None,
    min_protein: Optional[float] = None,
    max_carbs: Optional[float] = None,
    max_fat: Optional[float] = None,
    sort_by: str = "name",
    sort_order: str = "asc",
) -> Tuple[List[dict], int]:
    """
    Get recipes with filtering, sorting, and pagination.
    Returns (recipes, total_count).
    """
    conditions = []
    params = []

    if cuisine:
        conditions.append("LOWER(cuisine) = LOWER(?)")
        params.append(cuisine)
    if meal_type:
        conditions.append("LOWER(meal_type) = LOWER(?)")
        params.append(meal_type)
    if difficulty:
        conditions.append("LOWER(difficulty) = LOWER(?)")
        params.append(difficulty)
    if min_calories is not None:
        conditions.append("calories_per_serving >= ?")
        params.append(min_calories)
    if max_calories is not None:
        conditions.append("calories_per_serving <= ?")
        params.append(max_calories)
    if max_total_time is not None:
        conditions.append("total_time <= ?")
        params.append(max_total_time)
    if min_protein is not None:
        conditions.append("protein_g >= ?")
        params.append(min_protein)
    if max_carbs is not None:
        conditions.append("carbs_g <= ?")
        params.append(max_carbs)
    if max_fat is not None:
        conditions.append("fat_g <= ?")
        params.append(max_fat)

    where_clause = " AND ".join(conditions) if conditions else "1=1"

    # Validate sort field
    allowed_sort = {
        "name", "calories_per_serving", "prep_time", "cook_time",
        "total_time", "protein_g", "created_at",
    }
    if sort_by not in allowed_sort:
        sort_by = "name"
    if sort_order not in ("asc", "desc"):
        sort_order = "asc"

    # Count total
    count_row = conn.execute(
        f"SELECT COUNT(*) as cnt FROM recipes WHERE {where_clause}", params
    ).fetchone()
    total = count_row["cnt"]

    # Fetch page
    offset = (page - 1) * page_size
    rows = conn.execute(
        f"""SELECT * FROM recipes
        WHERE {where_clause}
        ORDER BY {sort_by} {sort_order}
        LIMIT ? OFFSET ?""",
        params + [page_size, offset],
    ).fetchall()

    return _rows_to_dicts(rows), total


# ----- SEARCH -----

def search_recipes(conn, query: str, page: int = 1, page_size: int = 20) -> Tuple[List[dict], int]:
    """
    Full-text search across recipe names, ingredients, cuisine, and tags.
    Returns (recipes, total_count).
    """
    # Escape FTS5 special chars and build query
    fts_query = " OR ".join(f'"{word}"' for word in query.strip().split() if word)

    count_row = conn.execute(
        """SELECT COUNT(*) as cnt FROM recipes_fts WHERE recipes_fts MATCH ?""",
        (fts_query,),
    ).fetchone()
    total = count_row["cnt"]

    offset = (page - 1) * page_size
    rows = conn.execute(
        """SELECT r.* FROM recipes r
        JOIN recipes_fts fts ON r.id = fts.id
        WHERE recipes_fts MATCH ?
        ORDER BY rank
        LIMIT ? OFFSET ?""",
        (fts_query, page_size, offset),
    ).fetchall()

    return _rows_to_dicts(rows), total


def search_by_ingredients(
    conn,
    ingredients: List[str],
    match_all: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> Tuple[List[dict], int]:
    """
    Find recipes that use the given ingredients.

    Args:
        ingredients: List of ingredient keywords (e.g., ["chicken", "rice", "garlic"])
        match_all: If True, recipe must contain ALL ingredients. If False, any match.
        page, page_size: Pagination.

    Returns (recipes, total_count).
    """
    if match_all:
        # FTS5 AND query — recipe must match all terms
        fts_query = " AND ".join(f'ingredients_display:"{ing.strip()}"' for ing in ingredients if ing.strip())
    else:
        # FTS5 OR query — recipe matches any term
        fts_query = " OR ".join(f'ingredients_display:"{ing.strip()}"' for ing in ingredients if ing.strip())

    count_row = conn.execute(
        "SELECT COUNT(*) as cnt FROM recipes_fts WHERE recipes_fts MATCH ?",
        (fts_query,),
    ).fetchone()
    total = count_row["cnt"]

    offset = (page - 1) * page_size
    rows = conn.execute(
        """SELECT r.* FROM recipes r
        JOIN recipes_fts fts ON r.id = fts.id
        WHERE recipes_fts MATCH ?
        ORDER BY rank
        LIMIT ? OFFSET ?""",
        (fts_query, page_size, offset),
    ).fetchall()

    return _rows_to_dicts(rows), total


def get_random_recipes(conn, count: int = 1, meal_type: Optional[str] = None, cuisine: Optional[str] = None) -> List[dict]:
    """Get random recipe(s), optionally filtered by meal_type or cuisine."""
    conditions = []
    params = []

    if meal_type:
        conditions.append("LOWER(meal_type) = LOWER(?)")
        params.append(meal_type)
    if cuisine:
        conditions.append("LOWER(cuisine) = LOWER(?)")
        params.append(cuisine)

    where_clause = " AND ".join(conditions) if conditions else "1=1"
    params.append(max(1, min(count, 50)))  # cap at 50

    rows = conn.execute(
        f"""SELECT * FROM recipes
        WHERE {where_clause}
        ORDER BY RANDOM()
        LIMIT ?""",
        params,
    ).fetchall()

    return _rows_to_dicts(rows)


# ----- UPDATE -----

def update_recipe(conn, recipe_id: str, data: dict) -> Optional[dict]:
    """Update a recipe. Only updates fields present in data."""
    existing = get_recipe_by_id(conn, recipe_id)
    if not existing:
        return None

    # Filter out None values
    updates = {k: v for k, v in data.items() if v is not None}
    if not updates:
        return existing

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    set_clause += ", updated_at = CURRENT_TIMESTAMP"
    values = list(updates.values()) + [recipe_id]

    conn.execute(
        f"UPDATE recipes SET {set_clause} WHERE id = ?",
        values,
    )

    # Update FTS index
    conn.execute("DELETE FROM recipes_fts WHERE id = ?", (recipe_id,))
    updated = get_recipe_by_id(conn, recipe_id)
    conn.execute(
        """INSERT INTO recipes_fts (id, name, ingredients_display, cuisine, tags)
        VALUES (?, ?, ?, ?, ?)""",
        (recipe_id, updated["name"], updated["ingredients_display"],
         updated["cuisine"], updated["tags"]),
    )

    return updated


# ----- DELETE -----

def delete_recipe(conn, recipe_id: str) -> bool:
    """Delete a recipe. Returns True if found and deleted."""
    result = conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    if result.rowcount > 0:
        conn.execute("DELETE FROM recipes_fts WHERE id = ?", (recipe_id,))
        return True
    return False


# ----- METADATA / STATS -----

def get_cuisines(conn) -> List[dict]:
    """Get all cuisines with recipe counts."""
    rows = conn.execute(
        """SELECT cuisine, COUNT(*) as count FROM recipes
        WHERE cuisine != ''
        GROUP BY cuisine ORDER BY count DESC"""
    ).fetchall()
    return _rows_to_dicts(rows)


def get_meal_types(conn) -> List[dict]:
    """Get all meal types with recipe counts."""
    rows = conn.execute(
        """SELECT meal_type, COUNT(*) as count FROM recipes
        WHERE meal_type != ''
        GROUP BY meal_type ORDER BY count DESC"""
    ).fetchall()
    return _rows_to_dicts(rows)


def get_stats(conn) -> dict:
    """Get overall database statistics."""
    row = conn.execute(
        """SELECT
            COUNT(*) as total_recipes,
            COUNT(DISTINCT cuisine) as cuisines,
            COUNT(DISTINCT meal_type) as meal_types,
            ROUND(AVG(calories_per_serving), 1) as avg_calories,
            ROUND(AVG(prep_time), 1) as avg_prep_time,
            ROUND(AVG(total_time), 1) as avg_total_time
        FROM recipes"""
    ).fetchone()
    return _row_to_dict(row)


# ----- HELPERS -----

def build_paginated_response(items: List[dict], total: int, page: int, page_size: int) -> dict:
    """Build a standardized paginated response."""
    total_pages = math.ceil(total / page_size) if page_size > 0 else 0
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1,
    }
