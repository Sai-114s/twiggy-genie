from .database import engine, Base
from . import models

print("Models registered:", Base.metadata.tables.keys())

Base.metadata.create_all(bind=engine)

print("Database tables created successfully!")