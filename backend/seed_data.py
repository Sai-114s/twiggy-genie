import json
from pathlib import Path
from .database import SessionLocal
from .models import Restaurant

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

with open(DATA_DIR / "restaurants.json", encoding="utf-8") as file:
    restaurants = json.load(file)

with SessionLocal() as db:
    for restaurant in restaurants:
        db.merge(Restaurant(**restaurant))

    db.commit()
    print("Restaurants in database:", db.query(Restaurant).count())