from datetime import datetime
from sqlalchemy import (
    Column, String, Text, Float, Boolean,
    Integer, ForeignKey, JSON,DateTime, null
)

from .database import Base

class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True)
    name = Column(String)
    rating = Column(Float)
    is_open = Column(Boolean)
    price_band = Column(Integer)
    city = Column(String)
    cuisine = Column(String)
    description = Column(Text)
    lat = Column(Float)
    lng = Column(Float)
    open_hours = Column(String)


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True)
    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id"),
        nullable=False
    )
    name = Column(String)
    veg_type = Column(String)
    jain_friendly = Column(Boolean)
    spice_level = Column(Integer)
    allergens = Column(JSON, default=list)
    price = Column(Integer)
    prep_minutes = Column(Integer)
    rating = Column(Float)
class UserModel(Base):
    __tablename__="users"
    id=Column(String, primary_key=True)
    email= Column(String, unique=True, index=True)
    hashed_password=Column(String)
    created_at= Column(DateTime, default=datetime.utcnow)
class Cart(Base):
    __tablename__ = "carts"
    id =Column(String, primary_key=True)
    user_id= Column(String, ForeignKey("users.id"), unique=True)
    created_at=Column(DateTime, default=datetime.utcnow)
class CartItem(Base):
    __tablename__="cart_items"
    id=Column(String, primary_key=True)
    cart_id=Column(String,ForeignKey("carts.id"),nullable=False)
    dish_id	=Column(String,ForeignKey("dishes.id"),nullable=False)
    quantity=Column(Integer, default=1,nullable=False)