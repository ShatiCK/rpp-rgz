from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    model_validator,
)


Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=150),
]

Address = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=300),
]


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    quantity: Annotated[int, Field(strict=True, gt=0)]


Items = Annotated[list[Item], Field(min_length=1)]


class OrderData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_name: Name
    delivery_address: Address
    items: Items


class ActionData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str | None = None
    customer_name: Name | None = None
    delivery_address: Address | None = None
    items: Items | None = None
    order_valid: StrictBool | None = None
    stock_available: StrictBool | None = None


class OrderResponse(OrderData):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    number: str
    status: str
    created_at: datetime
    updated_at: datetime
    order_valid: bool | None
    stock_available: bool | None

OrderStatus = Literal[
    "new",
    "on_review",
    "awaiting_correction",
    "packing",
    "ready_for_delivery",
    "delivered",
    "rejected",
    "expired",
]


class OrderFilters(BaseModel):
    status: list[OrderStatus] = Field(default_factory=list)
    created_from: datetime | None = None
    created_to: datetime | None = None
    customer_name: Name | None = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_period(self):
        for field in ("created_from", "created_to"):
            value = getattr(self, field)

            if value is not None and value.tzinfo is None:
                setattr(self, field, value.replace(tzinfo=timezone.utc))

        if (
            self.created_from is not None
            and self.created_to is not None
            and self.created_from > self.created_to
        ):
            raise ValueError("Некорректный интервал дат")

        return self


class OrdersListResponse(BaseModel):
    items: list[OrderResponse]
    total: int


class ActionsResponse(BaseModel):
    actions: list[str]


class OrderHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: UUID
    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime


class HealthResponse(BaseModel):
    status: str
    db: str