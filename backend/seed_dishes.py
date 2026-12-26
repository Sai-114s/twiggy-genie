import json
from pathlib import Path
from .database import SessionLocal
from .models import Dish

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

with open(DATA_DIR / "dishes.json", encoding="utf-8") as file:
    dishes = json.load(file)

with SessionLocal() as db:
    for dish in dishes:
        db.merge(Dish(**dish))

    db.commit()
    print("Dishes in database:", db.query(Dish).count())