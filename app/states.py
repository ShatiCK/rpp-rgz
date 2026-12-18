from typing import ClassVar

from pydantic import ValidationError

from app.models import Order
from app.schemas import OrderData


class ActionError(Exception):
    def __init__(self, status_code: int, error: str, detail: str):
        self.status_code = status_code
        self.error = error
        self.detail = detail
        super().__init__(detail)


def require_no_data(data):
    if data:
        raise ActionError(
            422,
            "validation_error",
            "Для этого действия дополнительные поля не нужны",
        )


def update_order_data(order, data):
    allowed_fields = {
        "customer_name",
        "delivery_address",
        "items",
    }

    if not data or not set(data).issubset(allowed_fields):
        raise ActionError(
            422,
            "validation_error",
            "Укажите корректные данные заказа для изменения",
        )

    values = {
        "customer_name": order.customer_name,
        "delivery_address": order.delivery_address,
        "items": order.items,
    }
    values.update(data)

    try:
        validated = OrderData.model_validate(values)
    except ValidationError as exc:
        raise ActionError(
            422,
            "validation_error",
            "Некорректные данные заказа",
        ) from exc

    for field, value in validated.model_dump().items():
        setattr(order, field, value)

    order.order_valid = None
    order.stock_available = None
    order.status = "new"


class State:
    actions: ClassVar[dict[str, str]] = {}

    def execute(self, order: Order, action: str, role: str, data: dict):
        if action not in self.actions:
            raise ActionError(
                409,
                "invalid_action",
                "Действие недоступно в текущем состоянии",
            )

        if self.actions[action] != role:
            raise ActionError(
                403,
                "forbidden",
                "Роль не имеет права выполнять это действие",
            )

        getattr(self, action)(order, data)


class NewState(State):
    actions = {
        "update_order": "buyer",
        "submit": "system",
    }

    def update_order(self, order, data):
        update_order_data(order, data)

    def submit(self, order, data):
        require_no_data(data)

        if (
            not order.customer_name.strip()
            or not order.delivery_address.strip()
            or not order.items
        ):
            raise ActionError(
                422,
                "condition_failed",
                "Обязательные поля заказа не заполнены",
            )

        order.status = "on_review"


class OnReviewState(State):
    actions = {
        "check_order": "pharmacist",
        "check_stock": "warehouse",
        "evaluate_checks": "system",
    }

    def check_order(self, order, data):
        if order.order_valid is not None:
            raise ActionError(
                422,
                "condition_failed",
                "Фармацевт уже проверил заказ",
            )

        if set(data) != {"order_valid"} or data["order_valid"] is None:
            raise ActionError(
                422,
                "validation_error",
                "Укажите результат проверки order_valid",
            )

        order.order_valid = data["order_valid"]

    def check_stock(self, order, data):
        if order.stock_available is not None:
            raise ActionError(
                422,
                "condition_failed",
                "Склад уже проверил наличие товаров",
            )

        if (
            set(data) != {"stock_available"}
            or data["stock_available"] is None
        ):
            raise ActionError(
                422,
                "validation_error",
                "Укажите результат проверки stock_available",
            )

        order.stock_available = data["stock_available"]

    def evaluate_checks(self, order, data):
        require_no_data(data)

        if order.order_valid is None or order.stock_available is None:
            raise ActionError(
                422,
                "condition_failed",
                "Необходимо завершить обе проверки",
            )

        if not order.stock_available:
            order.status = "rejected"
        elif not order.order_valid:
            order.status = "awaiting_correction"
        else:
            order.status = "packing"


class AwaitingCorrectionState(State):
    actions = {
        "update_order": "buyer",
        "expire": "system",
    }

    def update_order(self, order, data):
        update_order_data(order, data)

    def expire(self, order, data):
        require_no_data(data)
        order.status = "expired"


class PackingState(State):
    actions = {
        "pack": "warehouse",
    }

    def pack(self, order, data):
        require_no_data(data)
        order.status = "ready_for_delivery"


class ReadyForDeliveryState(State):
    actions = {
        "deliver": "courier",
    }

    def deliver(self, order, data):
        require_no_data(data)
        order.status = "delivered"


class DeliveredState(State):
    pass


class RejectedState(State):
    pass


class ExpiredState(State):
    pass


STATES = {
    "new": NewState,
    "on_review": OnReviewState,
    "awaiting_correction": AwaitingCorrectionState,
    "packing": PackingState,
    "ready_for_delivery": ReadyForDeliveryState,
    "delivered": DeliveredState,
    "rejected": RejectedState,
    "expired": ExpiredState,
}


def get_state(status: str) -> State:
    return STATES[status]()