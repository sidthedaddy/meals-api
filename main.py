"""
Meals API — FastAPI application for an agentic kitchen manager.

Endpoints:
  GET  /recipes              — List recipes with filtering, sorting, pagination
  GET  /recipes/random       — Get random recipe(s)
  GET  /recipes/search       — Full-text search across names, ingredients, tags
  GET  /recipes/by-ingredients — Find recipes matching available ingredients
  GET  /recipes/{id}         — Get a single recipe by ID
  POST /recipes              — Create a new recipe
  PUT  /recipes/{id}         — Update an existing recipe
  DELETE /recipes/{id}       — Delete a recipe

  GET  /cuisines             — List all cuisines with counts
  GET  /meal-types           — List all meal types with counts
  GET  /stats                — Database statistics
  GET  /health               — Health check

Run:
  pip install -r requirements.txt
  python import_csv.py recipes_export.csv
  uvicorn main:app --reload
"""

from fastapi import FastAPI, HTTPException, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, List
import math

from database import init_db, get_db
from schemas import (
    RecipeCreate, RecipeUpdate, RecipeResponse,
    PaginatedResponse, NutritionSummary,
    CuisineCount, MealTypeCount, StatsResponse,
)
import crud

# ----- App Setup -----

app = FastAPI(
    title="Meals API",
    description="A comprehensive recipe API for agentic kitchen management — "
                "search by ingredients, filter by nutrition, discover meals.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()


# ----- Health -----

@app.get("/health", tags=["System"])
def health_check():
    """Health check endpoint."""
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) as cnt FROM recipes")
        row = cur.fetchone()
        cur.close()
        return {"status": "healthy", "recipes_loaded": row["cnt"]}


# ----- Recipes: List & Filter -----

@app.get("/recipes", response_model=PaginatedResponse, tags=["Recipes"])
def list_recipes(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    cuisine: Optional[str] = Query(None, description="Filter by cuisine (e.g., Italian)"),
    meal_type: Optional[str] = Query(None, description="Filter by meal type (e.g., dinner, breakfast)"),
    difficulty: Optional[str] = Query(None, description="Filter by difficulty (easy, medium, hard)"),
    min_calories: Optional[float] = Query(None, ge=0, description="Minimum calories per serving"),
    max_calories: Optional[float] = Query(None, ge=0, description="Maximum calories per serving"),
    max_total_time: Optional[int] = Query(None, ge=0, description="Maximum total time in minutes"),
    min_protein: Optional[float] = Query(None, ge=0, description="Minimum protein in grams"),
    max_carbs: Optional[float] = Query(None, ge=0, description="Maximum carbs in grams"),
    max_fat: Optional[float] = Query(None, ge=0, description="Maximum fat in grams"),
    sort_by: str = Query("name", description="Sort field: name, calories_per_serving, prep_time, cook_time, total_time, protein_g, created_at"),
    sort_order: str = Query("asc", description="Sort order: asc or desc"),
):
    """
    List recipes with optional filtering, sorting, and pagination.

    Great for browsing the catalog or building meal plan views.
    Supports nutritional filtering for dietary goals.
    """
    with get_db() as conn:
        items, total = crud.get_recipes(
            conn,
            page=page, page_size=page_size,
            cuisine=cuisine, meal_type=meal_type, difficulty=difficulty,
            min_calories=min_calories, max_calories=max_calories,
            max_total_time=max_total_time,
            min_protein=min_protein, max_carbs=max_carbs, max_fat=max_fat,
            sort_by=sort_by, sort_order=sort_order,
        )
        return crud.build_paginated_response(items, total, page, page_size)


# ----- Recipes: Search -----

@app.get("/recipes/search", response_model=PaginatedResponse, tags=["Search"])
def search_recipes(
    q: str = Query(..., min_length=1, description="Search query (searches name, ingredients, cuisine, tags)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """
    Full-text search across recipe names, ingredients, cuisine, and tags.

    Example: /recipes/search?q=chicken pasta
    """
    with get_db() as conn:
        items, total = crud.search_recipes(conn, q, page, page_size)
        return crud.build_paginated_response(items, total, page, page_size)


@app.get("/recipes/by-ingredients", response_model=PaginatedResponse, tags=["Search"])
def search_by_ingredients(
    ingredients: str = Query(..., description="Comma-separated list of ingredients (e.g., chicken,rice,garlic)"),
    match_all: bool = Query(False, description="If true, recipe must contain ALL listed ingredients"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """
    Find recipes that use the given ingredients.

    Perfect for "what can I make with what I have?" scenarios.

    - **match_all=false** (default): returns recipes containing ANY of the ingredients
    - **match_all=true**: returns only recipes containing ALL of the ingredients

    Example: /recipes/by-ingredients?ingredients=chicken,garlic,lemon&match_all=true
    """
    ingredient_list = [i.strip() for i in ingredients.split(",") if i.strip()]
    if not ingredient_list:
        raise HTTPException(status_code=400, detail="At least one ingredient is required")

    with get_db() as conn:
        items, total = crud.search_by_ingredients(
            conn, ingredient_list, match_all=match_all, page=page, page_size=page_size
        )
        return crud.build_paginated_response(items, total, page, page_size)


# ----- Recipes: Random -----

@app.get("/recipes/random", response_model=List[RecipeResponse], tags=["Discovery"])
def random_recipes(
    count: int = Query(1, ge=1, le=50, description="Number of random recipes to return"),
    meal_type: Optional[str] = Query(None, description="Optionally filter by meal type"),
    cuisine: Optional[str] = Query(None, description="Optionally filter by cuisine"),
):
    """
    Get random recipe(s). Great for meal suggestions and discovery.

    Example: /recipes/random?count=5&meal_type=dinner
    """
    with get_db() as conn:
        return crud.get_random_recipes(conn, count=count, meal_type=meal_type, cuisine=cuisine)


# ----- Recipes: Single -----

@app.get("/recipes/{recipe_id}", response_model=RecipeResponse, tags=["Recipes"])
def get_recipe(recipe_id: str):
    """Get a single recipe by its ID."""
    with get_db() as conn:
        recipe = crud.get_recipe_by_id(conn, recipe_id)
        if not recipe:
            raise HTTPException(status_code=404, detail="Recipe not found")
        return recipe


# ----- Recipes: Nutrition -----

@app.get("/recipes/{recipe_id}/nutrition", response_model=NutritionSummary, tags=["Nutrition"])
def get_nutrition(recipe_id: str):
    """
    Get nutritional summary for a recipe.
    Includes per-serving and total (per-serving × servings) values.
    """
    with get_db() as conn:
        recipe = crud.get_recipe_by_id(conn, recipe_id)
        if not recipe:
            raise HTTPException(status_code=404, detail="Recipe not found")
        return {
            "calories": recipe["calories_per_serving"],
            "protein_g": recipe["protein_g"],
            "carbs_g": recipe["carbs_g"],
            "fat_g": recipe["fat_g"],
            "servings": recipe["servings"],
            "total_calories": recipe["calories_per_serving"] * recipe["servings"],
        }


# ----- Recipes: Create / Update / Delete -----

@app.post("/recipes", response_model=RecipeResponse, status_code=201, tags=["Recipes"])
def create_recipe(recipe: RecipeCreate):
    """Create a new recipe."""
    with get_db() as conn:
        created = crud.create_recipe(conn, recipe.model_dump())
        return created


@app.put("/recipes/{recipe_id}", response_model=RecipeResponse, tags=["Recipes"])
def update_recipe(recipe_id: str, recipe: RecipeUpdate):
    """Update an existing recipe. Only provided fields are updated."""
    with get_db() as conn:
        updated = crud.update_recipe(conn, recipe_id, recipe.model_dump(exclude_unset=True))
        if not updated:
            raise HTTPException(status_code=404, detail="Recipe not found")
        return updated


@app.delete("/recipes/{recipe_id}", tags=["Recipes"])
def delete_recipe(recipe_id: str):
    """Delete a recipe by ID."""
    with get_db() as conn:
        deleted = crud.delete_recipe(conn, recipe_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Recipe not found")
        return {"detail": "Recipe deleted", "id": recipe_id}


# ----- Metadata -----

@app.get("/cuisines", response_model=List[CuisineCount], tags=["Metadata"])
def list_cuisines():
    """List all cuisines with their recipe counts. Useful for building filter UIs."""
    with get_db() as conn:
        return crud.get_cuisines(conn)


@app.get("/meal-types", response_model=List[MealTypeCount], tags=["Metadata"])
def list_meal_types():
    """List all meal types with their recipe counts."""
    with get_db() as conn:
        return crud.get_meal_types(conn)


@app.get("/stats", response_model=StatsResponse, tags=["Metadata"])
def get_stats():
    """Get overall database statistics — recipe count, averages, etc."""
    with get_db() as conn:
        return crud.get_stats(conn)
