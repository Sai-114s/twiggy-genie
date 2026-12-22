import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

with open(DATA_DIR / "restaurants.json", "r", encoding="utf-8") as file:
    restaurants = json.load(file)

with open(DATA_DIR / "dishes.json", "r", encoding="utf-8") as file:
    dishes = json.load(file)

with open(DATA_DIR / "intents.json", "r", encoding="utf-8") as file:
    intents = json.load(file)

print("Restaurants:", len(restaurants))
print("Dishes:", len(dishes))
print("Intents:", len(intents))
restaurant_ids = []

for restaurant in restaurants:
    restaurant_ids.append(restaurant["id"])

print("Total IDs:", len(restaurant_ids))
print("Unique IDs:", len(set(restaurant_ids)))
dish_ids = []

for dish in dishes:
    dish_ids.append(dish["id"])

print("Total dish IDs:", len(dish_ids))
print("Unique dish IDs:", len(set(dish_ids)))
invalid_dishes = []

for dish in dishes:
    if dish["restaurant_id"] not in restaurant_ids:
        invalid_dishes.append(dish["id"])

print("Invalid dishes:", len(invalid_dishes))