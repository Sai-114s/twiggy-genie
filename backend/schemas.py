from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)

class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
class CartItemCreate(BaseModel):
    dish_id: str
    quantity: int = Field(gt=0, le=50)

class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    city: Optional[str] = None
    delivery_address: Optional[str] = None
    dietary_preference: Optional[Literal["veg", "nonveg", "jain", "eggetarian"]] = None
    allergens: Optional[list[str]] = None
    default_budget: Optional[int] = Field(default=None, gt=0)
    lat: Optional[float] = None
    lng: Optional[float] = None

class OrderPlaceRequest(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False

class EvalTokenRequest(BaseModel):
    diet: Optional[Literal["veg", "nonveg", "jain", "eggetarian"]] = None
    allergens: Optional[list[str]] = None
    city: Optional[str] = None
    budget: Optional[int] = Field(default=None, gt=0)


class GroupOrderCreate(BaseModel):
    restaurant_id: str


class GroupOrderItemAdd(BaseModel):
    dish_id: str
    quantity: int = Field(gt=0, le=50)


class GroupOrderFinalizeRequest(BaseModel):
    confirm_high_value: bool = False