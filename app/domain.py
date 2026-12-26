"""Reglas de negocio puras: estados, transiciones y validación. Sin E/S."""
import hashlib
import json

QUEUED = "queued"
PREPARING = "preparing"
SERVED = "served"
CANCELLED = "cancelled"

# Acción -> {estado de origen: estado de destino}
TRANSITIONS = {
    "deliver": {PREPARING: SERVED},
    "cancel": {QUEUED: CANCELLED, PREPARING: CANCELLED, SERVED: CANCELLED},
    "reopen": {SERVED: QUEUED, CANCELLED: QUEUED},
}
# Estado en el que repetir la acción no hace nada (doble toque, reintento).
ALREADY_DONE = {"deliver": SERVED, "cancel": CANCELLED, "reopen": QUEUED}
EDITABLE = (QUEUED, PREPARING, SERVED)

MAX_PER_COCKTAIL = 10
MAX_PER_ORDER = 20
MAX_NAME_LENGTH = 40


class DomainError(Exception):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def next_status(action: str, current: str):
    """Estado destino, o None si la acción ya estaba aplicada."""
    target = TRANSITIONS[action].get(current)
    if target:
        return target
    if current == ALREADY_DONE[action] or (action == "reopen" and current == PREPARING):
        return None
    raise DomainError("invalid_transition", "Ese cambio no es posible en el estado actual del pedido.", 409)


def normalize_order(guest_name: str, items: list, valid_ids: set) -> tuple:
    name = " ".join(guest_name.split())
    if not name:
        raise DomainError("invalid_name", "Escribe tu nombre.")
    if len(name) > MAX_NAME_LENGTH:
        raise DomainError("invalid_name", f"El nombre admite máximo {MAX_NAME_LENGTH} caracteres.")
    if not items:
        raise DomainError("empty_order", "El pedido está vacío.")
    seen = set()
    for item in items:
        cocktail_id, quantity = item["cocktail_id"], item["quantity"]
        if cocktail_id not in valid_ids:
            raise DomainError("unknown_cocktail", "Ese cóctel no está en la carta.")
        if cocktail_id in seen:
            raise DomainError("duplicate_item", "Hay un cóctel repetido en el pedido.")
        seen.add(cocktail_id)
        if not 1 <= quantity <= MAX_PER_COCKTAIL:
            raise DomainError("invalid_quantity", f"Cantidad permitida: 1 a {MAX_PER_COCKTAIL}.")
    if sum(item["quantity"] for item in items) > MAX_PER_ORDER:
        raise DomainError("order_too_large", f"Máximo {MAX_PER_ORDER} bebidas por pedido.")
    return name, items


def fingerprint(guest_name: str, items: list) -> str:
    """Huella del envío original, para detectar una clave de idempotencia reutilizada."""
    canonical = [guest_name, sorted((i["cocktail_id"], i["quantity"]) for i in items)]
    return hashlib.sha256(json.dumps(canonical, ensure_ascii=False).encode()).hexdigest()
