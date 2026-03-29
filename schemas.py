"""
Pydantic schemas for request/response validation.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum


# --- Enums ---

class MealType(str, Enum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"
    snack = "snack"
    dessert = "dessert"
    drink = "drink"
    condiment = "condiment"
    sauce = "sauce"
    spice_mix = "spice mix"
    jam_jelly = "jam / jelly"
    ingredient = "ingredient"


class Difficulty(str, Enum):
    easy = "easy"
    medium = "medium"
    hard = "hard"


class SortField(str, Enum):
    name = "name"
    calories = "calories_per_serving"
    prep_time = "prep_time"
    cook_time = "cook_time"
    total_time = "total_time"
    protein = "protein_g"
    created_at = "created_at"


class SortOrder(str, Enum):
    asc = "asc"
    desc = "desc"


# --- Recipe Schemas ---

class RecipeBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=500, description="Recipe name")
    cuisine: str = Field(default="", max_length=100, description="Cuisine type (e.g., Italian, Mexican)")
    meal_type: str = Field(default="", description="Meal category")
    difficulty: str = Field(default="", description="Difficulty level")
    prep_time: int = Field(default=0, ge=0, description="Prep time in minutes")
    cook_time: int = Field(default=0, ge=0, description="Cook time in minutes")
    total_time: int = Field(default=0, ge=0, description="Total time in minutes")
    servings: int = Field(default=1, ge=1, description="Number of servings")
    calories_per_serving: float = Field(default=0, ge=0, description="Calories per serving")
    protein_g: float = Field(default=0, ge=0, description="Protein in grams")
    carbs_g: float = Field(default=0, ge=0, description="Carbohydrates in grams")
    fat_g: float = Field(default=0, ge=0, description="Fat in grams")
    dietary_tags: str = Field(default="{}", description="Dietary tags as JSON string (e.g., vegan, gluten-free)")
    tags: str = Field(default="{}", description="General tags as JSON string")
    ingredients_display: str = Field(default="", description="Ingredients as display text, newline-separated")
    image_url: str = Field(default="", description="URL to recipe image")


class RecipeCreate(RecipeBase):
    """Schema for creating a new recipe."""
    pass


class RecipeUpdate(BaseModel):
    """Schema for updating a recipe — all fields optional."""
    name: Optional[str] = Field(None, min_length=1, max_length=500)
    cuisine: Optional[str] = Field(None, max_length=100)
    meal_type: Optional[str] = None
    difficulty: Optional[str] = None
    prep_time: Optional[int] = Field(None, ge=0)
    cook_time: Optional[int] = Field(None, ge=0)
    total_time: Optional[int] = Field(None, ge=0)
    servings: Optional[int] = Field(None, ge=1)
    calories_per_serving: Optional[float] = Field(None, ge=0)
    protein_g: Optional[float] = Field(None, ge=0)
    carbs_g: Optional[float] = Field(None, ge=0)
    fat_g: Optional[float] = Field(None, ge=0)
    dietary_tags: Optional[str] = None
    tags: Optional[str] = None
    ingredients_display: Optional[str] = None
    image_url: Optional[str] = None


class RecipeResponse(RecipeBase):
    """Schema for recipe responses."""
    id: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    class Config:
        from_attributes = True


class PaginatedResponse(BaseModel):
    """Wrapper for paginated results."""
    items: List[RecipeResponse]
    total: int = Field(description="Total number of matching recipes")
    page: int = Field(description="Current page number")
    page_size: int = Field(description="Number of items per page")
    total_pages: int = Field(description="Total number of pages")
    has_next: bool = Field(description="Whether there are more pages")
    has_prev: bool = Field(description="Whether there are previous pages")


class NutritionSummary(BaseModel):
    """Nutritional summary for a recipe."""
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    servings: int
    total_calories: float = Field(description="calories × servings")


class CuisineCount(BaseModel):
    """Cuisine with recipe count."""
    cuisine: str
    count: int


class MealTypeCount(BaseModel):
    """Meal type with recipe count."""
    meal_type: str
    count: int


class StatsResponse(BaseModel):
    """API statistics."""
    total_recipes: int
    cuisines: int
    meal_types: int
    avg_calories: float
    avg_prep_time: float
    avg_total_time: float
