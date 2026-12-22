from backend.inspect_data import dishes
from fastapi import HTTPException, status
from fastapi import FastAPI
from pydantic import BaseModel, Field
import uuid
from copy import deepcopy
from fastapi import Depends
from sqlalchemy.orm import Session
from .database import get_db
from .models import Restaurant,Dish
class CartItem(BaseModel):
    restaurant_id:int
    item_id:int
    quantity:int=Field(gt=0)
class UpdateQuantity(BaseModel):
    quantity:int=Field(gt=0)

app=FastAPI()
pending_orders = {}
cart=[]
@app.get("/")
def home():
    return {"message":"Welcome to Twiggy Ginie"}    
@app.get("/health")
def health():
    return {"status":"healthy"}
@app.get("/restaurants")
def get_restaurants(db: Session = Depends(get_db)):
    return db.query(Restaurant).all()
@app.get("/restaurants/{restaurant_id}")
def get_restaurant(restaurant_id: str, db: Session = Depends(get_db)):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    return restaurant
@app.get("/restaurants/cuisine/{cuisine}")
def get_restaurants(cuisine: str, db: Session = Depends(get_db)):

    restaurants = db.query(Restaurant).filter(
        Restaurant.cuisine == cuisine
    ).all()

    return restaurants
@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str, db: Session = Depends(get_db)):

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    dishes = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    ).all()

    return dishes
@app.post("/cart")
def add_to_cart(item: CartItem):

    for restaurant in restaurants:
        if restaurant["id"] == item.restaurant_id:

            for menu_item in restaurant.get("menu", []):
                if menu_item["id"] == item.item_id:

                    # Check for duplicate item
                    for cart_item in cart:
                        if (cart_item["item_id"] == item.item_id
                            and cart_item["restaurant_id"] == item.restaurant_id):

                            cart_item["quantity"] += item.quantity

                            return {
                                "message": "Quantity updated",
                                "cart": cart
                            }

                    # Add new item
                    cart.append({
                        "restaurant_id": restaurant["id"],
                        "item_id": menu_item["id"],
                        "name": menu_item["name"],
                        "price": menu_item["price"],
                        "quantity": item.quantity
                    })

                    return {
                        "message": "Item added to cart",
                        "cart": cart
                    }

    raise HTTPException(
        status_code=404,
        detail="Restaurant or item not found"
    )
@app.get("/cart")
def view_cart():

    total = 0

    for item in cart:

        # Calculate item total
        item_total = item["price"] * item["quantity"]
        total+=item_total
        # Add item total to grand total

    return {
        "cart": cart,
        "total_price": total
    }
@app.put("/cart/{item_id}")
def update_cart(item_id: int, data: UpdateQuantity):

    for item in cart:
        if item["item_id"] == item_id:
            item["quantity"] = data.quantity

            return {
                "message": "Item updated successfully",
                "cart": cart
            }

    raise HTTPException(
        status_code=404,
        detail="Item not found"
    )

@app.delete("/cart/{item_id}")
def delete_item_from_cart(item_id: int):
    for item in cart:
        if item["item_id"] == item_id:
            cart.remove(item)
            return {"message": "Item deleted successfully"}

    raise HTTPException(
        status_code=404,
        detail="Item not found"
    )
@app.post("/orders/preview")
def preview_order():
    if not cart:
        raise HTTPException(
            status_code=400,
            detail="Cart is empty"
        )
    subtotal = sum(item["price"] * item["quantity"] for item in cart)
    delivery_fee = 0 if subtotal >= 500 else 40
    total = subtotal + delivery_fee
    confirmation_id = str(uuid.uuid4())[:8].upper()
    pending_orders[confirmation_id] = {
        "items": deepcopy(cart),
        "total": total
        }
    return {
        "confirmation_id": confirmation_id,
        "items": cart,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total,
        "message": "Please confirm your order."
    }
@app.get("/restaurants/city/{city}")
def get_restaurants_by_city(city:str,db:Session=Depends(get_db)):
    restaurant=db.query(Restaurant).filter(
        Restaurant.city.ilike(city)
    ).all()
    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="city not found"
        )
    return restaurant
@app.get("/restaurants/search/{name}")
def search_function(name:str,db:Session=Depends(get_db)):
    restaurants=db.query(Restaurant).filter(
        Restaurant.name.ilike(f"%{name}%")
    ).all()
    if not restaurants:
        raise HTTPException(
            status_code=404,
            detail="no restaurant found matching your criteria"
        )
    return restaurants
@app.get("/dishes/type/{veg_type}")
def get_dishes_by_type(veg_type: str, db: Session = Depends(get_db)):
    dishes = db.query(Dish).filter(
        Dish.veg_type.ilike(veg_type)
    ).all()

    if not dishes:
        raise HTTPException(
            status_code=404,
            detail="Dish type not found"
        )

    return dishes
@app.get("/dishes/search/{name}")
def search_dishes(name: str, db: Session = Depends(get_db)):
    dishes = db.query(Dish).filter(
        Dish.name.ilike(f"%{name}%")
    ).all()

    if not dishes:
        raise HTTPException(
            status_code=404,
            detail="No dishes found matching your criteria"
        )

    return dishes
    