from datetime import datetime
from fastapi import HTTPException
from sqlalchemy.orm import Session
from .models import Order

ORDER_FLOW = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]

TERMINAL_STATES = {"DELIVERED", "CANCELLED"}
CANCELLABLE_STATES = {"PLACED", "ACCEPTED", "PREPARING"}


def get_user_order(db: Session, order_id: str, user_id: str) -> Order:
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user_id,
        Order.status != "PENDING_CONFIRMATION",
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


def advance_order_status(db: Session, order_id: str, user_id: str) -> Order:
    order = get_user_order(db, order_id, user_id)

    if order.status in TERMINAL_STATES:
        raise HTTPException(
            status_code=400,
            detail=f"Order cannot advance from terminal state {order.status}",
        )

    if order.status not in ORDER_FLOW:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid current order status: {order.status}",
        )

    current_idx = ORDER_FLOW.index(order.status)
    if current_idx + 1 >= len(ORDER_FLOW):
        raise HTTPException(
            status_code=400,
            detail="Order is already in final state",
        )

    order.status = ORDER_FLOW[current_idx + 1]
    order.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(order)
    return order


def cancel_order(db: Session, order_id: str, user_id: str) -> Order:
    order = get_user_order(db, order_id, user_id)

    if order.status in TERMINAL_STATES:
        raise HTTPException(
            status_code=400,
            detail=f"Order is already in terminal state {order.status}",
        )

    if order.status not in CANCELLABLE_STATES:
        raise HTTPException(
            status_code=400,
            detail=f"Order cannot be cancelled once it is {order.status}",
        )

    order.status = "CANCELLED"
    order.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(order)
    return order
