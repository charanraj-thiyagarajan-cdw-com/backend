from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pymongo import MongoClient
import os
from typing import List, Dict, Any
from pydantic import BaseModel

class OrderSummary(BaseModel):
    customer_name: str
    items: List[str]
    total_cost: float

class CustomerOrders(BaseModel):
    customer_name: str
    orders: List[Dict[str, Any]]

class Customer(BaseModel):
    _id: str
    name: str
    email: str

class CustomersResponse(BaseModel):
    customers: List[Customer]

class Item(BaseModel):
    _id: str
    name: str
    price: float

class ItemsResponse(BaseModel):
    items: List[Item]

class ErrorResponse(BaseModel):
    error: str
    message: str

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["ecommerce"]

app = FastAPI(
    title="E-Commerce Order API",
    description="API for managing customer orders and order summaries",
    version="1.0.0"
)

@app.get("/")
async def root():
    return {"message": "E-Commerce Order API is running"}

@app.get("/health")
async def health_check():
    try:
        client.admin.command('ping')
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "database": "disconnected", "error": str(e)}
        )

@app.get("/orders/{order_id}", response_model=OrderSummary)
async def get_order_summary(order_id: str):
    """Get order summary by order ID including customer name, items, and total cost"""
    try:
        order = db.orders.find_one({"_id": order_id})
        if not order:
            raise HTTPException(status_code=404, detail=f"Order with ID '{order_id}' not found")
        
        customer = db.customers.find_one({"_id": order["customer_id"]})
        if not customer:
            raise HTTPException(status_code=404, detail=f"Customer for order '{order_id}' not found")
        
        total = 0
        item_details = []
        for entry in order["items"]:
            item = db.items.find_one({"_id": entry["item_id"]})
            if item:
                subtotal = entry["quantity"] * item["price"]
                total += subtotal
                item_details.append(f"{entry['quantity']}x {item['name']}")
            else:
                item_details.append(f"{entry['quantity']}x Unknown Item")

        return OrderSummary(
            customer_name=customer["name"],
            items=item_details,
            total_cost=total
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/customers/{customer_name}/orders", response_model=CustomerOrders)
async def get_orders_by_customer(customer_name: str):
    """Get all orders for a specific customer by customer name"""
    try:
        customer = db.customers.find_one({"name": customer_name})
        if not customer:
            return CustomerOrders(customer_name=customer_name, orders=[])
        
        orders = list(db.orders.find({"customer_id": customer["_id"]}))
        
        order_list = []
        for order in orders:
            item_names = []
            for entry in order["items"]:
                item = db.items.find_one({"_id": entry["item_id"]})
                if item:
                    item_names.append(f"{entry['quantity']}x {item['name']}")
                else:
                    item_names.append(f"{entry['quantity']}x Unknown Item")
            
            order_list.append({
                "order_id": order["_id"],
                "items": item_names,
                "date": order.get("date", "Unknown")
            })

        return CustomerOrders(
            customer_name=customer["name"], 
            orders=order_list
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/customers", response_model=CustomersResponse)
async def list_customers():
    """Get list of all customers"""
    try:
        customers = list(db.customers.find({}, {"_id": 1, "name": 1, "email": 1}))
        return CustomersResponse(customers=customers)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/items", response_model=ItemsResponse)
async def list_items():
    """Get list of all available items"""
    try:
        items = list(db.items.find({}, {"_id": 1, "name": 1, "price": 1, "category": 1}))
        return ItemsResponse(items=items)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
