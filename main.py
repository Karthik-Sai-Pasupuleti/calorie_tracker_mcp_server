# server.py
from fastmcp import FastMCP
import os
import sqlite3
import json
from datetime import date


mcp = FastMCP("CalorieTracker")


def init_db():
    DB_PATH = os.path.join(os.path.dirname(__file__), "caloriesss.db")

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS meals(
                date TEXT PRIMARY KEY,
                meals JSON NOT NULL,
                consumed_calories INTEGER NOT NULL,
                remaining_calories INTEGER NOT NULL
            )
        """)
        conn.commit()
init_db()

@mcp.tool()
def get_or_create_today():
    DB_PATH = os.path.join(os.path.dirname(__file__), "caloriesss.db")
    today = date.today().isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT meals, consumed_calories, remaining_calories FROM meals WHERE date = ?", (today,))
        row = cursor.fetchone()

        if row:
            meals, consumed, remaining = row
            return json.loads(meals), consumed, remaining

        # Create a new record for today
        blank_meals = {"breakfast": {}, "lunch": {}, "dinner": {}}
        consumed, remaining = 0, 2000  # you can customize total calorie goal
        cursor.execute("""
            INSERT INTO meals (date, meals, consumed_calories, remaining_calories)
            VALUES (?, ?, ?, ?)
        """, (today, json.dumps(blank_meals), consumed, remaining))
        conn.commit()
        return blank_meals, consumed, remaining

@mcp.tool()
def calculate_calories_from_ingredients(ingredients_dict):
    """
    Uses LLM reasoning to estimate total calories from ingredient weights.
    For example: {"rice": 200, "chicken": 150, "broccoli": 80}
    Returns: total_calories (int)
    """
    # Common calorie values per 100g
    calorie_database = {
        # Meats
        "chicken": 165, "chicken breast": 165, "chicken thigh": 209,
        "beef": 250, "ground beef": 250, "steak": 271,
        "lamb": 294, "ground lamb": 283,
        "pork": 242, "bacon": 541,
        "turkey": 135,
        "fish": 120, "salmon": 208, "tuna": 144, "cod": 82,
        
        # Grains
        "rice": 130, "white rice": 130, "brown rice": 112,
        "pasta": 131, "bread": 265, "wheat bread": 247,
        "oats": 389, "quinoa": 120,
        
        # Vegetables
        "broccoli": 34, "carrot": 41, "spinach": 23,
        "tomato": 18, "potato": 77, "sweet potato": 86,
        "onion": 40, "bell pepper": 20,
        
        # Dairy
        "milk": 42, "yogurt": 59, "greek yogurt": 73,
        "cheese": 402, "cheddar": 403, "mozzarella": 280,
        "butter": 717, "cream": 340,
        
        # Eggs
        "egg": 155, "egg white": 52,
        
        # Legumes
        "lentils": 116, "chickpeas": 164, "beans": 127,
        
        # Nuts
        "almonds": 579, "peanuts": 567, "cashews": 553,
        
        # Oils
        "olive oil": 884, "vegetable oil": 884,
    }
    
    total_calories = 0
    
    for ingredient, weight_grams in ingredients_dict.items():
        ingredient_lower = ingredient.lower().strip()
        
        # Try to find the calorie value
        cal_per_100g = calorie_database.get(ingredient_lower, 150)  # default 150 if unknown
        
        # Calculate calories for this ingredient
        calories = (cal_per_100g * weight_grams) / 100
        total_calories += calories
    
    return int(round(total_calories))

@mcp.tool()
def create_ingredient_json(ingredients: dict[str, int]):
    """
    Validates and returns a clean ingredient JSON.
    Example: {"rice": 200, "chicken": 150}
    """
    valid_ingredients = {
        k: int(v) for k, v in ingredients.items()
        if isinstance(k, str) and isinstance(v, (int, float))
    }
    return valid_ingredients

@mcp.tool()
def add_meal(meal_type, ingredients_dict, meal_calories):
    DB_PATH = os.path.join(os.path.dirname(__file__), "caloriesss.db")
    today = date.today().isoformat()

    meals, consumed, remaining = get_or_create_today()

    # Update the JSON
    if meal_type not in meals:
        meals[meal_type] = {}
    meals[meal_type].update(ingredients_dict)

    # Update calories
    consumed += meal_calories
    remaining = max(0, 2000 - consumed)  # assuming 2000 kcal target

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE meals
            SET meals = ?, consumed_calories = ?, remaining_calories = ?
            WHERE date = ?
        """, (json.dumps(meals), consumed, remaining, today))
        conn.commit()

    print(f"{meal_type.capitalize()} updated successfully!")


if __name__ == "__main__":
    mcp.run()