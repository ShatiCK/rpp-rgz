from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app.database import get_db
from app.schemas import (
    ActionData,
    ActionsResponse,
    HealthResponse,
    OrderData,
    OrderFilters,
    OrderHistoryResponse,
    OrderResponse,
    OrdersListResponse,
)
from app.services import (
    create_order,
    get_available_actions,
    get_history,
    get_order,
    list_orders,
    perform_action,
)
from app.states import ActionError


app = FastAPI(title="Интернет-аптека")


ROLES = {
    "buyer",
    "pharmacist",
    "warehouse",
    "courier",
    "system",
}


def get_actor(
    role: Annotated[str, Header(alias="X-Role")],
    actor: Annotated[str, Header(alias="X-Actor", max_length=150)],
):
    if role not in ROLES:
        raise ActionError(403, "forbidden", "Неизвестная роль")

    if not actor.strip():
        raise ActionError(
            422,
            "validation_error",
            "Имя исполнителя не указано",
        )

    return role, actor.strip()


@app.exception_handler(ActionError)
async def action_error_handler(request: Request, exc: ActionError):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.error,
            "detail": exc.detail,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
):
    detail = "; ".join(
        f"{'.'.join(map(str, error['loc']))}: {error['msg']}"
        for error in exc.errors()
    )

    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "detail": detail,
        },
    )


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "http_error",
            "detail": str(exc.detail),
        },
    )


@app.exception_handler(Exception)
async def internal_error_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_error",
            "detail": "Внутренняя ошибка сервера",
        },
    )


Database = Annotated[Session, Depends(get_db)]
Actor = Annotated[tuple[str, str], Depends(get_actor)]


@app.post(
    "/api/v1/orders",
    response_model=OrderResponse,
    status_code=201,
)
def add_order(
    data: OrderData,
    db: Database,
    actor: Actor,
):
    return create_order(db, data, actor[0], actor[1])


@app.post(
    "/api/v1/orders/{id}/actions/{action}",
    response_model=OrderResponse,
)
def execute_action(
    id: UUID,
    action: str,
    data: ActionData,
    db: Database,
    actor: Actor,
):
    return perform_action(
        db,
        id,
        action,
        actor[0],
        actor[1],
        data,
    )

@app.get(
    "/api/v1/orders/{id}",
    response_model=OrderResponse,
)
def read_order(id: UUID, db: Database):
    return get_order(db, id)


@app.get(
    "/api/v1/orders",
    response_model=OrdersListResponse,
)
def read_orders(
    filters: Annotated[OrderFilters, Query()],
    db: Database,
):
    return list_orders(db, filters)


@app.get(
    "/api/v1/orders/{id}/actions",
    response_model=ActionsResponse,
)
def available_actions(
    id: UUID,
    db: Database,
    role: Annotated[str, Header(alias="X-Role")],
):
    if role not in ROLES:
        raise ActionError(
            403,
            "forbidden",
            "Неизвестная роль",
        )

    return get_available_actions(db, id, role)


@app.get(
    "/api/v1/orders/{id}/history",
    response_model=list[OrderHistoryResponse],
)
def read_history(id: UUID, db: Database):
    return get_history(db, id)


@app.get("/health", response_model=HealthResponse)
def health(db: Database):
    try:
        db.execute(text("SELECT 1")).scalar_one()
    except SQLAlchemyError as exc:
        raise ActionError(
            503,
            "db_unavailable",
            "База данных недоступна",
        ) from exc

    return {
        "status": "ok",
        "db": "ok",
    }