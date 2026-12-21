from fastapi import HTTPException
from fastapi import FastAPI
from pydantic import BaseModel, Field
import uuid
from copy import deepcopy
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
restaurants = [
    {
        "id": 1,
        "name": "Spice House",
        "cuisine": "Indian",
        "rating": 4.5,
        "menu": [
            {"id": 101, "name": "Chicken Biryani", "price": 250},
            {"id": 102, "name": "Paneer Biryani", "price": 220}
        ]
    },
    {
        "id": 2,
        "name": "Pizza Corner",
        "cuisine": "Italian",
        "rating": 4.2,
        "menu": [
            {"id": 201, "name": "Margherita Pizza", "price": 200},
            {"id": 202, "name": "Farmhouse Pizza", "price": 300}
        ]
    },
    {
        "id": 3,
        "name": "Dragon Kitchen",
        "cuisine": "Chinese",
        "rating": 4.7,
        "menu": [
            {"id": 301, "name": "Veg Noodles", "price": 180},
            {"id": 302, "name": "Fried Rice", "price": 220}
        ]
    }
]
@app.get("/restaurants")
def get_restaurants():
    return restaurants

@app.get("/restaurants/{restaurant_id}")
def get_restaurants(restaurant_id:int):
    for restaurant in restaurants:
        if restaurant["id"]==restaurant_id:
            return restaurant
    return {"error":"Restaurant not found"}
@app.get("/restaurants/cuisine/{cuisine}")
def get_restaurants(cuisine: str):
    list_out = []
    for restaurant in restaurants:
        if restaurant["cuisine"] == cuisine:
            list_out.append(restaurant)

    return list_out
@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: int):

    for restaurant in restaurants:

        if restaurant["id"]==restaurant_id:
            return restaurant["menu"]
    return []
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