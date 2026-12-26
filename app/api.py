"""Capa HTTP: valida la forma de la petición, llama al servicio y publica el estado."""
from typing import List

from fastapi import APIRouter, Request, Response, WebSocket
from pydantic import BaseModel, Field, StrictInt, StrictStr

router = APIRouter()


class Item(BaseModel):
    cocktail_id: StrictStr
    quantity: StrictInt


class NewOrder(BaseModel):
    client_request_id: StrictStr = Field(min_length=8, max_length=80)
    guest_name: StrictStr = Field(max_length=200)
    items: List[Item] = Field(max_length=50)


class OrderEdit(BaseModel):
    version: StrictInt
    guest_name: StrictStr = Field(max_length=200)
    items: List[Item] = Field(max_length=50)


class Prepared(BaseModel):
    prepared: StrictInt


def _publish(request: Request) -> dict:
    snapshot = request.app.state.service.snapshot()
    request.app.state.hub.publish(snapshot)
    return {"state": snapshot}


# Los endpoints son async a propósito: las escrituras quedan serializadas en el
# event loop y los estados se publican en el mismo orden en que se guardan.


@router.get("/api/health")
async def health():
    return {"ok": True}


@router.get("/api/catalog")
async def catalog(request: Request):
    return request.app.state.catalog


@router.get("/api/state")
async def state(request: Request):
    return request.app.state.service.snapshot()


@router.post("/api/orders", status_code=201)
async def create_order(body: NewOrder, request: Request, response: Response):
    order, duplicate = request.app.state.service.create(
        body.client_request_id, body.guest_name, [i.model_dump() for i in body.items]
    )
    if duplicate:
        response.status_code = 200
    else:
        _publish(request)
    return {"order": order, "duplicate": duplicate}


@router.patch("/api/orders/{order_id}")
async def edit_order(order_id: int, body: OrderEdit, request: Request):
    request.app.state.service.edit(order_id, body.version, body.guest_name, [i.model_dump() for i in body.items])
    return _publish(request)


@router.post("/api/orders/{order_id}/deliver")
async def deliver(order_id: int, request: Request):
    request.app.state.service.transition(order_id, "deliver")
    return _publish(request)


@router.post("/api/orders/{order_id}/cancel")
async def cancel(order_id: int, request: Request):
    request.app.state.service.transition(order_id, "cancel")
    return _publish(request)


@router.post("/api/orders/{order_id}/reopen")
async def reopen(order_id: int, request: Request):
    request.app.state.service.transition(order_id, "reopen")
    return _publish(request)


@router.put("/api/orders/{order_id}/items/{cocktail_id}/prepared")
async def set_prepared(order_id: int, cocktail_id: str, body: Prepared, request: Request):
    request.app.state.service.set_prepared(order_id, cocktail_id, body.prepared)
    return _publish(request)


@router.websocket("/ws")
async def websocket(socket: WebSocket):
    await socket.app.state.hub.serve(socket, socket.app.state.service.snapshot)
