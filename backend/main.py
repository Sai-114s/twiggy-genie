import asyncio
from contextlib import asynccontextmanager
import json
import math
import os
import secrets
from datetime import datetime, timedelta
from typing import Optional
from fastapi import HTTPException, status
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import uuid
from fastapi import Depends
from sqlalchemy import func
from sqlalchemy.orm import Session
from .database import get_db
from .models import (
    Restaurant, Dish, User, Cart, CartItem as CartItemModel,
    Order, OrderItem, GroupOrder, GroupOrderParticipant, GroupOrderItem
)
from .schemas import (
    UserCreate, UserLogin, CartItemCreate, UserProfileUpdate,
    OrderPlaceRequest, EvalTokenRequest,
    GroupOrderCreate, GroupOrderItemAdd, GroupOrderFinalizeRequest
)
from .security import hash_password, verify_password, create_access_token, verify_access_token
from .order_simulator import advance_order_status, cancel_order
from mcp.server.transport_security import TransportSecuritySettings
from mcp_server.server import mcp as mcp_server
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
class UpdateQuantity(BaseModel):
    quantity: int = Field(gt=0, le=50)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    async with mcp_server.session_manager.run():
        yield

app = FastAPI(lifespan=lifespan)
cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id"],
)
oauth2_scheme = HTTPBearer()
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    token = credentials.credentials

    user_id = verify_access_token(token)

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    user = db.query(User).filter(User.id == user_id).first()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    return user
@app.get("/auth/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "email": current_user.email
    }

@app.get("/profile")
def get_profile(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "phone": current_user.phone,
        "city": current_user.city,
        "delivery_address": current_user.delivery_address,
        "dietary_preference": current_user.dietary_preference,
        "allergens": current_user.allergens or [],
        "default_budget": current_user.default_budget,
        "lat": current_user.lat,
        "lng": current_user.lng
    }

@app.put("/profile")
def update_profile(
    profile_data: UserProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    updates = profile_data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(current_user, field, value)

    db.commit()
    db.refresh(current_user)

    return {
        "message": "Profile updated successfully",
        "profile": {
            "id": current_user.id,
            "email": current_user.email,
            "full_name": current_user.full_name,
            "phone": current_user.phone,
            "city": current_user.city,
            "delivery_address": current_user.delivery_address,
            "dietary_preference": current_user.dietary_preference,
            "allergens": current_user.allergens or [],
            "default_budget": current_user.default_budget,
            "lat": current_user.lat,
            "lng": current_user.lng
        }
    }
ORDER_CONFIRMATION_EXPIRE_MINUTES = int(os.getenv("ORDER_CONFIRMATION_EXPIRE_MINUTES", "5"))
@app.get("/")
def home():
    return {"message":"Welcome to Twiggy Ginie"}    
@app.get("/health")
def health():
    return {"status":"healthy"}
@app.get("/restaurants")
def get_restaurants(db: Session = Depends(get_db)):
    return db.query(Restaurant).all()

def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in kilometers between two lat/lng points."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


@app.get("/restaurants/discover")
def discover_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_type: Optional[str] = None,
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    min_rating: Optional[float] = None,
    max_prep_time: Optional[int] = None,
    max_delivery_time: Optional[int] = None,
    user_lat: Optional[float] = None,
    user_lng: Optional[float] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Restaurant).filter(Restaurant.is_open == True)

    if city:
        query = query.filter(Restaurant.city.ilike(city))
    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(cuisine))
    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)

    restaurants = query.all()
    results = []

    for r in restaurants:
        dish_query = db.query(Dish).filter(Dish.restaurant_id == r.id)
        if veg_type:
            dish_query = dish_query.filter(Dish.veg_type.ilike(veg_type))
        if min_price is not None:
            dish_query = dish_query.filter(Dish.price >= min_price)
        if max_price is not None:
            dish_query = dish_query.filter(Dish.price <= max_price)
        if max_prep_time is not None:
            dish_query = dish_query.filter(Dish.prep_minutes <= max_prep_time)

        matching_dishes = dish_query.all()
        if (veg_type or min_price is not None or max_price is not None or max_prep_time is not None) and not matching_dishes:
            continue

        prep_times = [d.prep_minutes for d in matching_dishes if d.prep_minutes is not None]
        avg_prep = round(sum(prep_times) / len(prep_times)) if prep_times else 20

        if user_lat is not None and user_lng is not None and r.lat is not None and r.lng is not None:
            distance_km = round(haversine_km(user_lat, user_lng, r.lat, r.lng), 2)
            # Estimate travel time assuming 25 km/h average city delivery speed (min 5 mins)
            travel_minutes = max(5, round((distance_km / 25.0) * 60))
            eta_source = "haversine"
        else:
            # Fallback when customer coordinates are unavailable (User model has no lat/lng)
            distance_km = None
            travel_minutes = 15
            eta_source = "fallback_default"

        estimated_delivery = avg_prep + travel_minutes
        if max_delivery_time is not None and estimated_delivery > max_delivery_time:
            continue

        results.append({
            "id": r.id,
            "name": r.name,
            "city": r.city,
            "cuisine": r.cuisine,
            "rating": r.rating,
            "is_open": r.is_open,
            "price_band": r.price_band,
            "avg_prep_minutes": avg_prep,
            "distance_km": distance_km,
            "estimated_delivery_minutes": estimated_delivery,
            "eta_source": eta_source,
        })

    return results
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
        Restaurant.cuisine.ilike(cuisine)
    ).all()

    return restaurants
@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    jain_friendly: Optional[bool] = None,
    max_spice_level: Optional[int] = None,
    db: Session = Depends(get_db)
):

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    query = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    )
    if jain_friendly is not None:
        query = query.filter(Dish.jain_friendly == jain_friendly)
    if max_spice_level is not None:
        query = query.filter(Dish.spice_level <= max_spice_level)

    return query.all()
def validate_dish_for_user(dish: Dish, restaurant: Restaurant, user: User) -> None:
    """Validate restaurant availability, user allergens, and dietary preference."""
    if not restaurant or not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="Cannot add item: restaurant is currently closed"
        )

    user_allergens = {a.strip().lower() for a in (user.allergens or []) if a}
    dish_allergens = {a.strip().lower() for a in (dish.allergens or []) if a}
    matched_allergens = sorted(user_allergens & dish_allergens)
    if matched_allergens:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot add {dish.name}: contains your registered allergens ({', '.join(matched_allergens)})"
        )

    pref = (user.dietary_preference or "").strip().lower()
    dish_veg = (dish.veg_type or "").strip().lower()

    if pref == "veg" and dish_veg != "veg":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot add {dish.name}: does not match your veg dietary preference"
        )
    elif pref == "eggetarian" and dish_veg not in {"veg", "egg"}:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot add {dish.name}: does not match your eggetarian dietary preference"
        )
    elif pref == "jain" and (not dish.jain_friendly or dish_veg != "veg"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot add {dish.name}: is not Jain-friendly"
        )


@app.post("/cart")
def add_to_cart(
    item: CartItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    dish = db.query(Dish).filter(
        Dish.id == item.dish_id
    ).first()

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found"
        )

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()
    validate_dish_for_user(dish, restaurant, current_user)

    user_cart = get_or_create_cart(current_user.id, db)

    existing_cart_items = db.query(CartItemModel).filter(
        CartItemModel.cart_id == user_cart.id
    ).all()
    if existing_cart_items:
        first_dish = db.query(Dish).filter(Dish.id == existing_cart_items[0].dish_id).first()
        if first_dish and first_dish.restaurant_id != dish.restaurant_id:
            raise HTTPException(
                status_code=400,
                detail="Cart already contains items from another restaurant. Clear your cart or order from the same restaurant."
            )

    existing_item = db.query(CartItemModel).filter(
        CartItemModel.cart_id == user_cart.id,
        CartItemModel.dish_id == dish.id
    ).first()

    if existing_item:
        existing_item.quantity += item.quantity
        message = "Quantity updated"
    else:
        new_item = CartItemModel(
            id=str(uuid.uuid4()),
            cart_id=user_cart.id,
            dish_id=dish.id,
            quantity=item.quantity
        )
        db.add(new_item)
        message = "Item added to cart"

    db.commit()

    return {"message": message}
@app.put("/cart/{dish_id}")
def update_cart(
    dish_id: str,
    data: UpdateQuantity,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user_cart = db.query(Cart).filter(
        Cart.user_id == current_user.id
    ).first()

    if not user_cart:
        raise HTTPException(
            status_code=404,
            detail="Item not found in cart"
        )

    cart_item = db.query(CartItemModel).filter(
        CartItemModel.cart_id == user_cart.id,
        CartItemModel.dish_id == dish_id
    ).first()

    if not cart_item:
        raise HTTPException(
            status_code=404,
            detail="Item not found in cart"
        )

    cart_item.quantity = data.quantity
    db.commit()

    return {
        "message": "Item updated successfully",
        "dish_id": dish_id,
        "quantity": cart_item.quantity
    }
@app.get("/cart")
def view_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user_cart = db.query(Cart).filter(
        Cart.user_id == current_user.id
    ).first()

    if not user_cart:
        return {"cart": [], "total_price": 0}

    items = db.query(CartItemModel).filter(
        CartItemModel.cart_id == user_cart.id
    ).all()

    cart_details = []
    total = 0

    for item in items:
        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        item_total = dish.price * item.quantity
        total += item_total

        cart_details.append({
            "dish_id": dish.id,
            "name": dish.name,
            "price": dish.price,
            "quantity": item.quantity,
            "item_total": item_total
        })

    return {
        "cart": cart_details,
        "total_price": total
    }
@app.delete("/cart/{dish_id}")
def delete_item_from_cart(
    dish_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user_cart = db.query(Cart).filter(
        Cart.user_id == current_user.id
    ).first()

    if not user_cart:
        raise HTTPException(
            status_code=404,
            detail="Item not found in cart"
        )

    cart_item = db.query(CartItemModel).filter(
        CartItemModel.cart_id == user_cart.id,
        CartItemModel.dish_id == dish_id
    ).first()

    if not cart_item:
        raise HTTPException(
            status_code=404,
            detail="Item not found in cart"
        )

    db.delete(cart_item)
    db.commit()

    return {"message": "Item deleted successfully"}
@app.post("/orders/preview")
def preview_order(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user_cart = db.query(Cart).filter(Cart.user_id == current_user.id).first()
    if not user_cart:
        raise HTTPException(status_code=400, detail="Cart is empty")

    cart_items = db.query(CartItemModel).filter(CartItemModel.cart_id == user_cart.id).all()
    if not cart_items:
        raise HTTPException(status_code=400, detail="Cart is empty")

    dishes_by_id = {}
    restaurant_ids = set()
    for ci in cart_items:
        dish = db.query(Dish).filter(Dish.id == ci.dish_id).first()
        if not dish:
            raise HTTPException(status_code=404, detail=f"Dish {ci.dish_id} not found")
        dishes_by_id[ci.dish_id] = dish
        restaurant_ids.add(dish.restaurant_id)

    if len(restaurant_ids) > 1:
        raise HTTPException(
            status_code=400,
            detail="Cart contains items from multiple restaurants. Please order from one restaurant at a time."
        )

    restaurant_id = next(iter(restaurant_ids))
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant or not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed or unavailable"
        )

    if not current_user.delivery_address:
        raise HTTPException(
            status_code=400,
            detail="Delivery address is required in your profile before placing an order"
        )

    warnings = []
    if current_user.default_budget is not None:
        pass  # checked after total calculation

    total_amount = 0
    preview_items = []
    order_id = str(uuid.uuid4())
    confirmation_id = secrets.token_urlsafe(12)
    expires_at = datetime.utcnow() + timedelta(minutes=ORDER_CONFIRMATION_EXPIRE_MINUTES)

    order = Order(
        id=order_id,
        user_id=current_user.id,
        restaurant_id=restaurant.id,
        total_amount=0,
        delivery_address=current_user.delivery_address,
        status="PENDING_CONFIRMATION",
        confirmation_id=confirmation_id,
        confirmation_expires_at=expires_at
    )
    db.add(order)

    for ci in cart_items:
        dish = dishes_by_id[ci.dish_id]
        validate_dish_for_user(dish, restaurant, current_user)
        subtotal = dish.price * ci.quantity
        total_amount += subtotal

        db.add(OrderItem(
            id=str(uuid.uuid4()),
            order_id=order_id,
            dish_id=dish.id,
            dish_name=dish.name,
            quantity=ci.quantity,
            unit_price=dish.price,
            subtotal=subtotal
        ))
        preview_items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": ci.quantity,
            "unit_price": dish.price,
            "subtotal": subtotal
        })

    if current_user.default_budget is not None and total_amount > current_user.default_budget:
        warnings.append(f"Order total ({total_amount}) exceeds your default budget ({current_user.default_budget})")

    requires_extra_confirmation = total_amount > 2000
    if requires_extra_confirmation:
        warnings.append("Order total exceeds ₹2,000. Additional user confirmation is required.")

    order.total_amount = total_amount
    db.commit()

    dish_prep = max((dishes_by_id[ci.dish_id].prep_minutes or 20) for ci in cart_items)
    if current_user.lat is not None and current_user.lng is not None and restaurant.lat is not None and restaurant.lng is not None:
        dist_km = haversine_km(current_user.lat, current_user.lng, restaurant.lat, restaurant.lng)
        travel_mins = max(5, round((dist_km / 25.0) * 60))
    else:
        travel_mins = 15

    return {
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "delivery_address": current_user.delivery_address,
        "estimated_delivery_minutes": dish_prep + travel_mins,
        "items": preview_items,
        "total_amount": total_amount,
        "requires_extra_confirmation": requires_extra_confirmation,
        "warnings": warnings,
        "message": "Order total exceeds ₹2,000; additional user confirmation is required." if requires_extra_confirmation else "Please confirm your order."
    }


@app.post("/orders/place")
def place_order(
    payload: OrderPlaceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.confirmation_id == payload.confirmation_id,
        Order.user_id == current_user.id
    ).with_for_update().first()

    if not order:
        raise HTTPException(status_code=404, detail="Invalid confirmation ID")

    if order.status != "PENDING_CONFIRMATION":
        raise HTTPException(status_code=400, detail="Confirmation has already been used")

    if order.confirmation_expires_at and datetime.utcnow() > order.confirmation_expires_at:
        raise HTTPException(status_code=400, detail="Confirmation has expired")

    if order.total_amount > 2000 and not payload.confirm_high_value:
        raise HTTPException(
            status_code=400,
            detail="Order total exceeds ₹2,000. Set confirm_high_value=true to confirm."
        )

    if order.delivery_address != current_user.delivery_address:
        raise HTTPException(
            status_code=400,
            detail="Delivery address has changed since preview. Please preview your order again."
        )

    restaurant = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
    if not restaurant or not restaurant.is_open:
        raise HTTPException(status_code=400, detail="Restaurant is currently closed or unavailable")

    user_cart = db.query(Cart).filter(Cart.user_id == current_user.id).first()
    if not user_cart:
        raise HTTPException(status_code=400, detail="Cart is empty")

    cart_items = db.query(CartItemModel).filter(CartItemModel.cart_id == user_cart.id).all()
    if not cart_items:
        raise HTTPException(status_code=400, detail="Cart is empty")

    current_cart_snapshot = {(ci.dish_id, ci.quantity) for ci in cart_items}
    preview_snapshot = {(oi.dish_id, oi.quantity) for oi in order.items}
    if current_cart_snapshot != preview_snapshot:
        raise HTTPException(
            status_code=400,
            detail="Cart has changed since preview. Please preview your order again."
        )

    current_total = 0
    for oi in order.items:
        dish = db.query(Dish).filter(Dish.id == oi.dish_id).first()
        if not dish:
            raise HTTPException(status_code=404, detail=f"Dish {oi.dish_id} not found")
        validate_dish_for_user(dish, restaurant, current_user)
        current_total += dish.price * oi.quantity

    if current_total != order.total_amount:
        raise HTTPException(
            status_code=400,
            detail="Dish prices have changed since preview. Please preview your order again."
        )

    order.status = "PLACED"
    order.updated_at = datetime.utcnow()

    db.query(CartItemModel).filter(CartItemModel.cart_id == user_cart.id).delete()

    db.commit()
    db.refresh(order)

    return {
        "order_id": order.id,
        "status": order.status,
        "restaurant_id": order.restaurant_id,
        "delivery_address": order.delivery_address,
        "total_amount": order.total_amount,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.subtotal
            }
            for item in order.items
        ]
    }


@app.get("/orders")
def list_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    orders = db.query(Order).filter(
        Order.user_id == current_user.id,
        Order.status != "PENDING_CONFIRMATION"
    ).order_by(Order.created_at.desc()).all()

    return [
        {
            "order_id": o.id,
            "restaurant_id": o.restaurant_id,
            "status": o.status,
            "total_amount": o.total_amount,
            "delivery_address": o.delivery_address,
            "created_at": o.created_at.isoformat() if o.created_at else None,
            "items_count": len(o.items)
        }
        for o in orders
    ]


@app.get("/orders/{order_id}")
def get_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id,
        Order.status != "PENDING_CONFIRMATION"
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    return {
        "order_id": order.id,
        "restaurant_id": order.restaurant_id,
        "status": order.status,
        "total_amount": order.total_amount,
        "delivery_address": order.delivery_address,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.subtotal
            }
            for item in order.items
        ]
    }


@app.post("/orders/{order_id}/advance")
def advance_order_endpoint(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = advance_order_status(db, order_id, current_user.id)
    return {
        "order_id": order.id,
        "status": order.status,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
    }


@app.post("/orders/{order_id}/cancel")
def cancel_order_endpoint(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = cancel_order(db, order_id, current_user.id)
    return {
        "order_id": order.id,
        "status": order.status,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
    }


@app.get("/orders/{order_id}/stream")
async def stream_order_status(
    order_id: str,
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    user_id = verify_access_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user_id,
        Order.status != "PENDING_CONFIRMATION",
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    async def event_gen():
        last_status = None
        for _ in range(120):
            db.expire_all()
            current = db.query(Order).filter(Order.id == order_id).first()
            if not current:
                break
            if current.status != last_status:
                last_status = current.status
                yield f"data: {json.dumps({'order_id': current.id, 'status': current.status})}\n\n"
            if current.status in ("DELIVERED", "CANCELLED"):
                break
            await asyncio.sleep(1.5)

    return StreamingResponse(event_gen(), media_type="text/event-stream")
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
@app.post("/auth/register", status_code=201)
def register_user(user_data: UserCreate, db: Session = Depends(get_db)):

    existing_user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    new_user = User(
        id=str(uuid.uuid4()),
        email=user_data.email,
        hashed_password=hash_password(user_data.password)
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "User registered successfully",
        "user": {
            "id": new_user.id,
            "email": new_user.email
        }
    }
@app.post("/auth/login")
def user_login(
    user_data: UserLogin,
    db: Session = Depends(get_db)
):
    # Find user by email
    user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    # Check if user exists
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # Verify password
    if not verify_password(
        user_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )
    token = create_access_token({
        "sub": user.id
    })
    return {
        "access_token": token,
        "token_type": "bearer"
    }

@app.post("/api/eval/token")
def create_eval_token(
    payload: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    user_id = str(uuid.uuid4())
    new_user = User(
        id=user_id,
        email=f"eval_{user_id[:8]}@twiggy.local",
        hashed_password=hash_password(str(uuid.uuid4())),
        city=payload.city,
        delivery_address=f"Eval Delivery Address, {payload.city}" if payload.city else "Eval Delivery Address",
        dietary_preference=payload.diet,
        allergens=payload.allergens or [],
        default_budget=payload.budget,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token({"sub": new_user.id})
    return {
        "token": token,
        "access_token": token,
        "token_type": "bearer",
        "user_id": new_user.id
    }
def get_or_create_cart(user_id: str, db: Session):
    user_cart = db.query(Cart).filter(
        Cart.user_id == user_id
    ).first()

    if not user_cart:
        user_cart = Cart(
            id=str(uuid.uuid4()),
            user_id=user_id
        )

        db.add(user_cart)
        db.commit()
        db.refresh(user_cart)

    return user_cart

def _require_group_participant(db: Session, group_id: str, user_id: str) -> GroupOrder:
    group = db.query(GroupOrder).filter(GroupOrder.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group order not found")
    part = db.query(GroupOrderParticipant).filter(
        GroupOrderParticipant.group_order_id == group_id,
        GroupOrderParticipant.user_id == user_id,
    ).first()
    if not part:
        raise HTTPException(status_code=403, detail="You are not a participant in this group order")
    return group


@app.post("/group-orders", status_code=201)
def create_group_order(
    payload: GroupOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    restaurant = db.query(Restaurant).filter(Restaurant.id == payload.restaurant_id).first()
    if not restaurant or not restaurant.is_open:
        raise HTTPException(status_code=400, detail="Restaurant is closed or not found")

    group_id = str(uuid.uuid4())
    share_token = secrets.token_urlsafe(12)
    group = GroupOrder(
        id=group_id,
        creator_id=current_user.id,
        restaurant_id=restaurant.id,
        share_token=share_token,
        status="OPEN",
    )
    db.add(group)
    db.add(GroupOrderParticipant(
        id=str(uuid.uuid4()),
        group_order_id=group_id,
        user_id=current_user.id,
    ))
    db.commit()
    return {
        "group_order_id": group.id,
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "share_token": share_token,
        "invite_path": f"/?group={share_token}",
        "status": group.status,
    }


@app.post("/group-orders/join/{share_token}")
def join_group_order(
    share_token: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = db.query(GroupOrder).filter(GroupOrder.share_token == share_token).first()
    if not group:
        raise HTTPException(status_code=404, detail="Invalid group order link")
    if group.status != "OPEN":
        raise HTTPException(status_code=400, detail=f"Group order is already {group.status}")

    existing = db.query(GroupOrderParticipant).filter(
        GroupOrderParticipant.group_order_id == group.id,
        GroupOrderParticipant.user_id == current_user.id,
    ).first()
    if not existing:
        db.add(GroupOrderParticipant(
            id=str(uuid.uuid4()),
            group_order_id=group.id,
            user_id=current_user.id,
        ))
        db.commit()
    return {"group_order_id": group.id, "status": group.status, "joined": True}


@app.get("/group-orders/{group_order_id}")
def get_group_order(
    group_order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = _require_group_participant(db, group_order_id, current_user.id)
    restaurant = db.query(Restaurant).filter(Restaurant.id == group.restaurant_id).first()
    participants = db.query(GroupOrderParticipant).filter(
        GroupOrderParticipant.group_order_id == group.id
    ).all()
    items = db.query(GroupOrderItem).filter(
        GroupOrderItem.group_order_id == group.id
    ).all()

    user_map = {
        u.id: (u.full_name or u.email)
        for u in db.query(User).filter(User.id.in_([p.user_id for p in participants])).all()
    }
    dish_map = {
        d.id: d
        for d in db.query(Dish).filter(Dish.id.in_([i.dish_id for i in items])).all()
    } if items else {}

    subtotals: dict[str, int] = {p.user_id: 0 for p in participants}
    item_list = []
    total_amount = 0
    for it in items:
        d = dish_map.get(it.dish_id)
        if not d:
            continue
        sub = d.price * it.quantity
        total_amount += sub
        subtotals[it.user_id] = subtotals.get(it.user_id, 0) + sub
        item_list.append({
            "dish_id": d.id,
            "dish_name": d.name,
            "unit_price": d.price,
            "quantity": it.quantity,
            "subtotal": sub,
            "user_id": it.user_id,
            "added_by": user_map.get(it.user_id, "Participant"),
            "is_mine": it.user_id == current_user.id,
        })

    return {
        "group_order_id": group.id,
        "restaurant_id": group.restaurant_id,
        "restaurant_name": restaurant.name if restaurant else group.restaurant_id,
        "share_token": group.share_token,
        "status": group.status,
        "final_order_id": group.final_order_id,
        "is_creator": group.creator_id == current_user.id,
        "participants": [
            {
                "user_id": p.user_id,
                "name": user_map.get(p.user_id, "Participant"),
                "subtotal": subtotals.get(p.user_id, 0),
            }
            for p in participants
        ],
        "items": item_list,
        "total_amount": total_amount,
        "requires_extra_confirmation": total_amount > 2000,
    }


@app.post("/group-orders/{group_order_id}/items")
def add_group_order_item(
    group_order_id: str,
    payload: GroupOrderItemAdd,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = _require_group_participant(db, group_order_id, current_user.id)
    if group.status != "OPEN":
        raise HTTPException(status_code=400, detail=f"Cannot modify group order in status {group.status}")

    dish = db.query(Dish).filter(Dish.id == payload.dish_id).first()
    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found")
    if dish.restaurant_id != group.restaurant_id:
        raise HTTPException(status_code=400, detail="Dish must belong to the group order's restaurant")

    restaurant = db.query(Restaurant).filter(Restaurant.id == group.restaurant_id).first()
    validate_dish_for_user(dish, restaurant, current_user)

    existing = db.query(GroupOrderItem).filter(
        GroupOrderItem.group_order_id == group.id,
        GroupOrderItem.user_id == current_user.id,
        GroupOrderItem.dish_id == dish.id,
    ).first()
    if existing:
        existing.quantity = payload.quantity
    else:
        db.add(GroupOrderItem(
            id=str(uuid.uuid4()),
            group_order_id=group.id,
            user_id=current_user.id,
            dish_id=dish.id,
            quantity=payload.quantity,
        ))
    db.commit()
    return {"message": "Group cart updated"}


@app.delete("/group-orders/{group_order_id}/items/{dish_id}")
def remove_group_order_item(
    group_order_id: str,
    dish_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = _require_group_participant(db, group_order_id, current_user.id)
    if group.status != "OPEN":
        raise HTTPException(status_code=400, detail=f"Cannot modify group order in status {group.status}")

    item = db.query(GroupOrderItem).filter(
        GroupOrderItem.group_order_id == group.id,
        GroupOrderItem.user_id == current_user.id,
        GroupOrderItem.dish_id == dish_id,
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found in your group items")

    db.delete(item)
    db.commit()
    return {"message": "Item removed from group order"}


@app.post("/group-orders/{group_order_id}/finalize")
def finalize_group_order(
    group_order_id: str,
    payload: GroupOrderFinalizeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = db.query(GroupOrder).filter(GroupOrder.id == group_order_id).with_for_update().first()
    if not group:
        raise HTTPException(status_code=404, detail="Group order not found")
    if group.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the group creator can finalize the order")
    if group.status != "OPEN":
        raise HTTPException(status_code=400, detail=f"Group order is already {group.status}")
    if not current_user.delivery_address:
        raise HTTPException(status_code=400, detail="Delivery address is required in your profile")

    restaurant = db.query(Restaurant).filter(Restaurant.id == group.restaurant_id).first()
    if not restaurant or not restaurant.is_open:
        raise HTTPException(status_code=400, detail="Restaurant is currently closed")

    items = db.query(GroupOrderItem).filter(GroupOrderItem.group_order_id == group.id).all()
    if not items:
        raise HTTPException(status_code=400, detail="Group cart is empty")

    total_amount = 0
    order_id = str(uuid.uuid4())
    order_items_to_add = []
    for it in items:
        dish = db.query(Dish).filter(Dish.id == it.dish_id).first()
        participant = db.query(User).filter(User.id == it.user_id).first()
        if not dish or not participant:
            raise HTTPException(status_code=400, detail="Invalid dish or participant in group order")
        validate_dish_for_user(dish, restaurant, participant)
        sub = dish.price * it.quantity
        total_amount += sub
        order_items_to_add.append(OrderItem(
            id=str(uuid.uuid4()),
            order_id=order_id,
            dish_id=dish.id,
            dish_name=dish.name,
            quantity=it.quantity,
            unit_price=dish.price,
            subtotal=sub,
        ))

    if total_amount > 2000 and not payload.confirm_high_value:
        raise HTTPException(
            status_code=400,
            detail="Order total exceeds ₹2,000. Set confirm_high_value=true to confirm."
        )

    order = Order(
        id=order_id,
        user_id=current_user.id,
        restaurant_id=restaurant.id,
        total_amount=total_amount,
        delivery_address=current_user.delivery_address,
        status="PLACED",
        confirmation_id=secrets.token_urlsafe(12),
    )
    db.add(order)
    for oi in order_items_to_add:
        db.add(oi)
    group.status = "PLACED"
    group.final_order_id = order_id
    db.commit()

    return {
        "order_id": order.id,
        "group_order_id": group.id,
        "status": order.status,
        "total_amount": order.total_amount,
    }


@app.post("/group-orders/{group_order_id}/cancel")
def cancel_group_order(
    group_order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = db.query(GroupOrder).filter(GroupOrder.id == group_order_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group order not found")
    if group.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the group creator can cancel the group order")
    if group.status != "OPEN":
        raise HTTPException(status_code=400, detail=f"Group order is already {group.status}")

    group.status = "CANCELLED"
    db.commit()
    return {"group_order_id": group.id, "status": group.status}


app.mount(
    "/",
    mcp_server.streamable_http_app(
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False)
    ),
)