# Meals API

A FastAPI-powered recipe API built for agentic kitchen management — search by ingredients, filter by nutrition, discover meals across 49,000+ recipes and 123 cuisines.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Import your recipe data
python import_csv.py recipes_export.csv

# Start the API
uvicorn main:app --reload
```

Open **http://localhost:8000/docs** for interactive Swagger documentation.

## Endpoints

### Recipes

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/recipes` | List recipes with filtering, sorting, pagination |
| `GET` | `/recipes/search?q=...` | Full-text search across names, ingredients, tags |
| `GET` | `/recipes/by-ingredients?ingredients=...` | Find recipes by available ingredients |
| `GET` | `/recipes/random` | Get random recipe(s) for meal suggestions |
| `GET` | `/recipes/{id}` | Get a single recipe |
| `GET` | `/recipes/{id}/nutrition` | Nutritional summary |
| `POST` | `/recipes` | Create a new recipe |
| `PUT` | `/recipes/{id}` | Update a recipe |
| `DELETE` | `/recipes/{id}` | Delete a recipe |

### Metadata

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/cuisines` | All cuisines with recipe counts |
| `GET` | `/meal-types` | All meal types with recipe counts |
| `GET` | `/stats` | Database statistics |
| `GET` | `/health` | Health check |

## Key Features for Kitchen Management

### "What can I make with what I have?"
```
GET /recipes/by-ingredients?ingredients=chicken,garlic,lemon&match_all=true
```

### Nutritional filtering
```
GET /recipes?max_calories=500&min_protein=30&meal_type=dinner
```

### Quick meal ideas
```
GET /recipes?max_total_time=30&meal_type=lunch&sort_by=calories_per_serving
```

### Meal suggestions
```
GET /recipes/random?count=5&meal_type=dinner&cuisine=Italian
```

## Filtering Options

The `/recipes` endpoint supports these query parameters:

- `cuisine` — Filter by cuisine (e.g., Italian, Mexican, Thai)
- `meal_type` — breakfast, lunch, dinner, snack, dessert, drink, etc.
- `difficulty` — easy, medium, hard
- `min_calories` / `max_calories` — Calorie range per serving
- `max_total_time` — Maximum prep + cook time in minutes
- `min_protein` — Minimum protein per serving
- `max_carbs` — Maximum carbs per serving
- `max_fat` — Maximum fat per serving
- `sort_by` — name, calories_per_serving, prep_time, total_time, protein_g
- `sort_order` — asc, desc
- `page` / `page_size` — Pagination (default 20 per page, max 100)

## Project Structure

```
├── main.py           # FastAPI app and endpoint definitions
├── database.py       # SQLite connection and schema setup
├── schemas.py        # Pydantic request/response models
├── crud.py           # Database query logic
├── import_csv.py     # CSV-to-SQLite importer
├── requirements.txt  # Python dependencies
└── recipes_export.csv
```

## Data

- **49,474 recipes** across **123 cuisines** and **11 meal types**
- Full-text search powered by SQLite FTS5
- Nutritional data: calories, protein, carbs, fat per serving
- Ingredient lists for ingredient-based recipe discovery

## Scaling

The API uses SQLAlchemy-compatible patterns. To migrate to PostgreSQL:
1. Update `database.py` to use a PostgreSQL connection string
2. Replace FTS5 with PostgreSQL full-text search (`tsvector`/`tsquery`)
3. Deploy with a production ASGI server (e.g., `gunicorn` with `uvicorn` workers)
