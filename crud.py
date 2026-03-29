"""
CRUD operations and search logic for recipes.
"""

import uuid
import math
from typing import Optional, List, Tuple


def _clean(d: dict) -> dict:
    """Convert datetime objects to strings and replace None with safe defaults."""
    result = {}
    for k, v in d.items():
        if v is None:
            # Apply safe defaults by field type
            if k in ("prep_time", "cook_time", "total_time", "servings"):
                result[k] = 0
            elif k in ("calories_per_serving", "protein_g", "carbs_g", "fat_g"):
                result[k] = 0.0
            elif k in ("dietary_tags", "tags"):
                result[k] = "{}"
            else:
                result[k] = ""
        elif hasattr(v, "isoformat"):
            result[k] = v.isoformat()
        else:
            result[k] = v
    return result


def _rows_to_dicts(rows) -> List[dict]:
    return [_clean(dict(r)) for r in rows] if rows else []


def _row_to_dict(row) -> Optional[dict]:
    return _clean(dict(row)) if row else None


# ----- CREATE -----

def create_recipe(conn, data: dict) -> dict:
    """Create a new recipe and return it."""
    recipe_id = str(uuid.uuid4())
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO recipes
        (id, name, cuisine, meal_type, difficulty, prep_time, cook_time,
         total_time, servings, calories_per_serving, protein_g, carbs_g,
         fat_g, dietary_tags, tags, ingredients_display, image_url)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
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
    cur.close()
    return get_recipe_by_id(conn, recipe_id)


# ----- READ -----

def get_recipe_by_id(conn, recipe_id: str) -> Optional[dict]:
    cur = conn.cursor()
    cur.execute("SELECT * FROM recipes WHERE id = %s", (recipe_id,))
    row = cur.fetchone()
    cur.close()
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
    conditions = []
    params = []

    if cuisine:
        conditions.append("LOWER(cuisine) = LOWER(%s)")
        params.append(cuisine)
    if meal_type:
        conditions.append("LOWER(meal_type) = LOWER(%s)")
        params.append(meal_type)
    if difficulty:
        conditions.append("LOWER(difficulty) = LOWER(%s)")
        params.append(difficulty)
    if min_calories is not None:
        conditions.append("calories_per_serving >= %s")
        params.append(min_calories)
    if max_calories is not None:
        conditions.append("calories_per_serving <= %s")
        params.append(max_calories)
    if max_total_time is not None:
        conditions.append("total_time <= %s")
        params.append(max_total_time)
    if min_protein is not None:
        conditions.append("protein_g >= %s")
        params.append(min_protein)
    if max_carbs is not None:
        conditions.append("carbs_g <= %s")
        params.append(max_carbs)
    if max_fat is not None:
        conditions.append("fat_g <= %s")
        params.append(max_fat)

    where_clause = " AND ".join(conditions) if conditions else "1=1"

    allowed_sort = {
        "name", "calories_per_serving", "prep_time", "cook_time",
        "total_time", "protein_g", "created_at",
    }
    if sort_by not in allowed_sort:
        sort_by = "name"
    if sort_order not in ("asc", "desc"):
        sort_order = "asc"

    cur = conn.cursor()
    cur.execute(f"SELECT COUNT(*) as cnt FROM recipes WHERE {where_clause}", params)
    total = cur.fetchone()["cnt"]

    offset = (page - 1) * page_size
    cur.execute(
        f"""SELECT * FROM recipes
        WHERE {where_clause}
        ORDER BY {sort_by} {sort_order}
        LIMIT %s OFFSET %s""",
        params + [page_size, offset],
    )
    rows = cur.fetchall()
    cur.close()
    return _rows_to_dicts(rows), total


# ----- SEARCH -----

def search_recipes(conn, query: str, page: int = 1, page_size: int = 20) -> Tuple[List[dict], int]:
    """Full-text search using PostgreSQL tsvector."""
    cur = conn.cursor()
    cur.execute(
        """SELECT COUNT(*) as cnt FROM recipes
        WHERE to_tsvector('english',
            coalesce(name, '') || ' ' ||
            coalesce(ingredients_display, '') || ' ' ||
            coalesce(cuisine, '') || ' ' ||
            coalesce(tags, '')
        ) @@ plainto_tsquery('english', %s)""",
        (query,),
    )
    total = cur.fetchone()["cnt"]

    offset = (page - 1) * page_size
    cur.execute(
        """SELECT *, ts_rank(
            to_tsvector('english',
                coalesce(name, '') || ' ' ||
                coalesce(ingredients_display, '') || ' ' ||
                coalesce(cuisine, '') || ' ' ||
                coalesce(tags, '')
            ),
            plainto_tsquery('english', %s)
        ) as rank
        FROM recipes
        WHERE to_tsvector('english',
            coalesce(name, '') || ' ' ||
            coalesce(ingredients_display, '') || ' ' ||
            coalesce(cuisine, '') || ' ' ||
            coalesce(tags, '')
        ) @@ plainto_tsquery('english', %s)
        ORDER BY rank DESC
        LIMIT %s OFFSET %s""",
        (query, query, page_size, offset),
    )
    rows = cur.fetchall()
    cur.close()
    return _rows_to_dicts(rows), total


def search_by_ingredients(
    conn,
    ingredients: List[str],
    match_all: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> Tuple[List[dict], int]:
    """Find recipes by ingredients using PostgreSQL full-text search."""
    if match_all:
        tsquery = " & ".join(f"'{ing.strip()}'" for ing in ingredients if ing.strip())
        query_fn = "to_tsquery('english', %s)"
    else:
        tsquery = " | ".join(f"'{ing.strip()}'" for ing in ingredients if ing.strip())
        query_fn = "to_tsquery('english', %s)"

    fts_expr = "to_tsvector('english', coalesce(ingredients_display, ''))"

    cur = conn.cursor()
    cur.execute(
        f"SELECT COUNT(*) as cnt FROM recipes WHERE {fts_expr} @@ {query_fn}",
        (tsquery,),
    )
    total = cur.fetchone()["cnt"]

    offset = (page - 1) * page_size
    cur.execute(
        f"""SELECT * FROM recipes
        WHERE {fts_expr} @@ {query_fn}
        ORDER BY name
        LIMIT %s OFFSET %s""",
        (tsquery, page_size, offset),
    )
    rows = cur.fetchall()
    cur.close()
    return _rows_to_dicts(rows), total


def get_random_recipes(conn, count: int = 1, meal_type: Optional[str] = None, cuisine: Optional[str] = None) -> List[dict]:
    conditions = []
    params = []

    if meal_type:
        conditions.append("LOWER(meal_type) = LOWER(%s)")
        params.append(meal_type)
    if cuisine:
        conditions.append("LOWER(cuisine) = LOWER(%s)")
        params.append(cuisine)

    where_clause = " AND ".join(conditions) if conditions else "1=1"
    params.append(max(1, min(count, 50)))

    cur = conn.cursor()
    cur.execute(
        f"SELECT * FROM recipes WHERE {where_clause} ORDER BY RANDOM() LIMIT %s",
        params,
    )
    rows = cur.fetchall()
    cur.close()
    return _rows_to_dicts(rows)


# ----- UPDATE -----

def update_recipe(conn, recipe_id: str, data: dict) -> Optional[dict]:
    existing = get_recipe_by_id(conn, recipe_id)
    if not existing:
        return None

    updates = {k: v for k, v in data.items() if v is not None}
    if not updates:
        return existing

    set_clause = ", ".join(f"{k} = %s" for k in updates)
    set_clause += ", updated_at = CURRENT_TIMESTAMP"
    values = list(updates.values()) + [recipe_id]

    cur = conn.cursor()
    cur.execute(f"UPDATE recipes SET {set_clause} WHERE id = %s", values)
    cur.close()
    return get_recipe_by_id(conn, recipe_id)


# ----- DELETE -----

def delete_recipe(conn, recipe_id: str) -> bool:
    cur = conn.cursor()
    cur.execute("DELETE FROM recipes WHERE id = %s", (recipe_id,))
    deleted = cur.rowcount > 0
    cur.close()
    return deleted


# ----- METADATA / STATS -----

def get_cuisines(conn) -> List[dict]:
    cur = conn.cursor()
    cur.execute(
        "SELECT cuisine, COUNT(*) as count FROM recipes WHERE cuisine != '' GROUP BY cuisine ORDER BY count DESC"
    )
    rows = cur.fetchall()
    cur.close()
    return _rows_to_dicts(rows)


def get_meal_types(conn) -> List[dict]:
    cur = conn.cursor()
    cur.execute(
        "SELECT meal_type, COUNT(*) as count FROM recipes WHERE meal_type != '' GROUP BY meal_type ORDER BY count DESC"
    )
    rows = cur.fetchall()
    cur.close()
    return _rows_to_dicts(rows)


def get_stats(conn) -> dict:
    cur = conn.cursor()
    cur.execute(
        """SELECT
            COUNT(*) as total_recipes,
            COUNT(DISTINCT cuisine) as cuisines,
            COUNT(DISTINCT meal_type) as meal_types,
            ROUND(AVG(calories_per_serving)::numeric, 1) as avg_calories,
            ROUND(AVG(prep_time)::numeric, 1) as avg_prep_time,
            ROUND(AVG(total_time)::numeric, 1) as avg_total_time
        FROM recipes"""
    )
    row = cur.fetchone()
    cur.close()
    return _row_to_dict(row)


# ----- HELPERS -----

def build_paginated_response(items: List[dict], total: int, page: int, page_size: int) -> dict:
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
