import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Sequence,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


ORDER_STATUSES = (
    "new",
    "on_review",
    "awaiting_correction",
    "packing",
    "ready_for_delivery",
    "delivered",
    "rejected",
    "expired",
)

STATUS_VALUES = ", ".join(
    f"'{status}'" for status in ORDER_STATUSES
)

order_number_seq = Sequence(
    "order_number_seq",
    metadata=Base.metadata,
)


class Order(Base):
    __tablename__ = "orders"

    __table_args__ = (
        CheckConstraint(
            f"status IN ({STATUS_VALUES})",
            name="ck_orders_status",
        ),
        CheckConstraint(
            "CASE WHEN jsonb_typeof(items) = 'array' "
            "THEN jsonb_array_length(items) > 0 ELSE false END",
            name="ck_orders_nonempty_items",
        ),
        CheckConstraint(
            "length(btrim(customer_name)) > 0",
            name="ck_orders_customer_name",
        ),
        CheckConstraint(
            "length(btrim(delivery_address)) > 0",
            name="ck_orders_delivery_address",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    number: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        nullable=False,
        server_default=text(
            "'ORD-' || nextval('order_number_seq')::text"
        ),
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        default="new",
        server_default=text("'new'"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    customer_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    delivery_address: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
    )

    items: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
    )

    order_valid: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    stock_available: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )


class OrderHistory(Base):
    __tablename__ = "order_history"

    __table_args__ = (
        CheckConstraint(
            f"from_status IS NULL OR from_status IN ({STATUS_VALUES})",
            name="ck_order_history_from_status",
        ),
        CheckConstraint(
            f"to_status IN ({STATUS_VALUES})",
            name="ck_order_history_to_status",
        ),
        CheckConstraint(
            "(action = 'create' AND from_status IS NULL AND to_status = 'new') "
            "OR (action <> 'create' AND from_status IS NOT NULL)",
            name="ck_order_history_create",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    action: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    from_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    to_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    actor_role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    actor: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    comment: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )