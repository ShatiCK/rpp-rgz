from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Order, OrderHistory
from app.schemas import ActionData, OrderData, OrderFilters
from app.states import ActionError, get_state


def create_order(db: Session, data: OrderData, role: str, actor: str):
    if role != "buyer":
        raise ActionError(
            403,
            "forbidden",
            "Создавать заказ может только покупатель",
        )

    with db.begin():
        order = Order(**data.model_dump(), status="new")

        db.add(order)
        db.flush()

        db.add(
            OrderHistory(
                order_id=order.id,
                action="create",
                from_status=None,
                to_status=order.status,
                actor_role=role,
                actor=actor,
            )
        )

    return order


def perform_action(
    db: Session,
    order_id: UUID,
    action: str,
    role: str,
    actor: str,
    data: ActionData,
):
    with db.begin():
        order = db.scalar(
            select(Order)
            .where(Order.id == order_id)
            .with_for_update()
        )

        if order is None:
            raise ActionError(
                404,
                "not_found",
                "Заказ не найден",
            )

        old_status = order.status
        state = get_state(order.status)

        action_data = data.model_dump(
            exclude_unset=True,
            exclude={"comment"},
        )

        state.execute(order, action, role, action_data)

        order.updated_at = datetime.now(timezone.utc)

        db.add(
            OrderHistory(
                order_id=order.id,
                action=action,
                from_status=old_status,
                to_status=order.status,
                actor_role=role,
                actor=actor,
                comment=data.comment,
            )
        )

    return order

def get_order(db: Session, order_id: UUID):
    order = db.get(Order, order_id)

    if order is None:
        raise ActionError(
            404,
            "not_found",
            "Заказ не найден",
        )

    return order


def list_orders(db: Session, filters: OrderFilters):
    conditions = []

    if filters.status:
        conditions.append(Order.status.in_(filters.status))

    if filters.created_from is not None:
        conditions.append(Order.created_at >= filters.created_from)

    if filters.created_to is not None:
        conditions.append(Order.created_at <= filters.created_to)

    if filters.customer_name:
        conditions.append(
            Order.customer_name.icontains(
                filters.customer_name,
                autoescape=True,
            )
        )

    total = db.scalar(
        select(func.count())
        .select_from(Order)
        .where(*conditions)
    )

    orders = db.scalars(
        select(Order)
        .where(*conditions)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(filters.limit)
        .offset(filters.offset)
    ).all()

    return {
        "items": orders,
        "total": total,
    }


def get_available_actions(
    db: Session,
    order_id: UUID,
    role: str,
):
    order = get_order(db, order_id)
    state = get_state(order.status)

    return {
        "actions": [
            action
            for action, allowed_role in state.actions.items()
            if allowed_role == role
        ]
    }


def get_history(db: Session, order_id: UUID):
    get_order(db, order_id)

    return db.scalars(
        select(OrderHistory)
        .where(OrderHistory.order_id == order_id)
        .order_by(
            OrderHistory.occurred_at.asc(),
            OrderHistory.id.asc(),
        )
    ).all()