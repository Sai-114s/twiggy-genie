from datetime import datetime
from sqlalchemy import (
    Column, String, Text, Float, Boolean,
    Integer, ForeignKey, JSON, DateTime
)
from sqlalchemy.orm import relationship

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
class User(Base):
    __tablename__="users"
    id=Column(String, primary_key=True)
    email= Column(String, unique=True, index=True)
    hashed_password=Column(String)
    created_at= Column(DateTime, default=datetime.utcnow)
    full_name = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    city = Column(String, nullable=True)
    delivery_address = Column(Text, nullable=True)
    dietary_preference = Column(String, nullable=True)
    allergens = Column(JSON, default=list)
    default_budget = Column(Integer, nullable=True)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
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

class Order(Base):
    __tablename__ = "orders"
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    restaurant_id = Column(String, ForeignKey("restaurants.id"), nullable=False)
    total_amount = Column(Integer, nullable=False)
    delivery_address = Column(Text, nullable=True)
    status = Column(String, nullable=False, default="PENDING_CONFIRMATION")
    confirmation_id = Column(String, unique=True, index=True, nullable=True)
    confirmation_expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(String, primary_key=True)
    order_id = Column(String, ForeignKey("orders.id"), nullable=False, index=True)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    dish_name = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Integer, nullable=False)
    subtotal = Column(Integer, nullable=False)

    order = relationship("Order", back_populates="items")


class GroupOrder(Base):
    __tablename__ = "group_orders"
    id = Column(String, primary_key=True)
    creator_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    restaurant_id = Column(String, ForeignKey("restaurants.id"), nullable=False)
    share_token = Column(String, unique=True, index=True, nullable=False)
    status = Column(String, nullable=False, default="OPEN")
    final_order_id = Column(String, ForeignKey("orders.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class GroupOrderParticipant(Base):
    __tablename__ = "group_order_participants"
    id = Column(String, primary_key=True)
    group_order_id = Column(String, ForeignKey("group_orders.id"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    joined_at = Column(DateTime, default=datetime.utcnow)


class GroupOrderItem(Base):
    __tablename__ = "group_order_items"
    id = Column(String, primary_key=True)
    group_order_id = Column(String, ForeignKey("group_orders.id"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    quantity = Column(Integer, nullable=False)