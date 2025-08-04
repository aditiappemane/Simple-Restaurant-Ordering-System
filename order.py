
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, validator
from enum import Enum
from typing import List, Optional
from decimal import Decimal
import re

app = FastAPI()

# ----- ENUMS & DBs -----
class FoodCategory(str, Enum):
    appetizer = "appetizer"
    main_course = "main_course"
    dessert = "dessert"
    beverage = "beverage"

menu_db = {}
orders_db = {}
menu_counter = 1
order_counter = 1

# ----- MODELS -----
class FoodItem(BaseModel):
    id: Optional[int] = None
    name: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=10, max_length=500)
    category: FoodCategory
    price: Decimal = Field(..., gt=0, max_digits=5, decimal_places=2)
    is_available: bool = True
    preparation_time: int = Field(..., ge=1, le=120)
    ingredients: List[str]
    calories: Optional[int] = Field(None, gt=0)
    is_vegetarian: bool = False
    is_spicy: bool = False

    @validator("name")
    def name_only_letters(cls, v):
        if not re.fullmatch(r"[A-Za-z ]+", v):
            raise ValueError("Name should only contain letters and spaces")
        return v

    @validator("price")
    def valid_price_range(cls, v):
        if not (1.00 <= float(v) <= 100.00):
            raise ValueError("Price must be between $1.00 and $100.00")
        return round(v, 2)

    @validator("is_spicy")
    def no_spicy_dessert_beverage(cls, v, values):
        if v and values.get("category") in {"dessert", "beverage"}:
            raise ValueError("Desserts and beverages cannot be spicy")
        return v

    @validator("calories")
    def calories_check_for_veg(cls, v, values):
        if v and values.get("is_vegetarian") and v >= 800:
            raise ValueError("Vegetarian items must have < 800 calories")
        return v

    @validator("preparation_time")
    def prep_time_for_beverage(cls, v, values):
        if values.get("category") == "beverage" and v > 10:
            raise ValueError("Beverage prep time must be ≤ 10 minutes")
        return v

    @validator("ingredients")
    def at_least_one_ingredient(cls, v):
        if not v or len(v) < 1:
            raise ValueError("At least one ingredient is required")
        return v

    @property
    def price_category(self):
        if self.price < 10:
            return "Budget"
        elif self.price <= 25:
            return "Mid-range"
        return "Premium"

    @property
    def dietary_info(self):
        info = []
        if self.is_vegetarian:
            info.append("Vegetarian")
        if self.is_spicy:
            info.append("Spicy")
        return info

class Customer(BaseModel):
    name: str
    phone: str
    address: str

class OrderItem(BaseModel):
    item_id: int
    quantity: int = Field(..., ge=1)

class Order(BaseModel):
    id: Optional[int] = None
    customer: Customer
    items: List[OrderItem]
    status: str = "pending"

    @validator("items")
    def must_have_items(cls, v):
        if not v:
            raise ValueError("Order must have at least one item")
        return v

# ----- MENU ENDPOINTS -----
@app.get("/menu")
def get_all_items():
    return list(menu_db.values())

@app.get("/menu/{item_id}")
def get_item(item_id: int):
    if item_id not in menu_db:
        raise HTTPException(status_code=404, detail="Item not found")
    return menu_db[item_id]

@app.get("/menu/category/{category}")
def get_by_category(category: FoodCategory):
    return [item for item in menu_db.values() if item["category"] == category]

@app.post("/menu", status_code=201)
def add_item(item: FoodItem):
    global menu_counter
    item.id = menu_counter
    menu_db[menu_counter] = item.dict()
    menu_counter += 1
    return item.dict()

@app.put("/menu/{item_id}")
def update_item(item_id: int, updated: FoodItem):
    if item_id not in menu_db:
        raise HTTPException(status_code=404, detail="Item not found")
    updated.id = item_id
    menu_db[item_id] = updated.dict()
    return updated.dict()

@app.delete("/menu/{item_id}", status_code=204)
def delete_item(item_id: int):
    if item_id not in menu_db:
        raise HTTPException(status_code=404, detail="Item not found")
    del menu_db[item_id]

# ----- ORDER ENDPOINTS -----
@app.post("/orders", status_code=201)
def create_order(order: Order):
    global order_counter
    for item in order.items:
        if item.item_id not in menu_db:
            raise HTTPException(status_code=400, detail=f"Invalid item_id: {item.item_id}")
    order.id = order_counter
    orders_db[order_counter] = order.dict()
    order_counter += 1
    return order.dict()

@app.get("/orders")
def get_all_orders():
    return list(orders_db.values())

@app.get("/orders/{order_id}")
def get_order(order_id: int):
    if order_id not in orders_db:
        raise HTTPException(status_code=404, detail="Order not found")
    return orders_db[order_id]

@app.put("/orders/{order_id}/status")
def update_order_status(order_id: int, status: str):
    if order_id not in orders_db:
        raise HTTPException(status_code=404, detail="Order not found")
    orders_db[order_id]["status"] = status
    return {"message": "Order status updated", "order_id": order_id, "status": status}
