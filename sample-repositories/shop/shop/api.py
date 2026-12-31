from fastapi import FastAPI, HTTPException

from shop.services import OrderService

app = FastAPI()
service = OrderService()


@app.post("/orders")
def create_order(name: str, quantity: int):
    try:
        return {"total": service.total(name, quantity)}
    except LookupError:
        raise HTTPException(404, "Unknown product")
