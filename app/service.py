"""Casos de uso. Cada operación es una única transacción."""
from app import domain, storage
from app.domain import CANCELLED, PREPARING, QUEUED, SERVED, DomainError
from app.storage import Storage


class OrderService:
    def __init__(self, store: Storage, catalog: dict):
        self.store = store
        self.cocktail_ids = [c["id"] for c in catalog["cocktails"]]
        with store.transaction() as tx:
            if storage.promote_next(tx):
                storage.bump_revision(tx)

    def create(self, client_request_id: str, guest_name: str, items: list) -> tuple:
        """Devuelve (pedido, es_duplicado)."""
        name = " ".join(guest_name.split())
        digest = domain.fingerprint(name, items)
        with self.store.transaction() as tx:
            # La idempotencia se resuelve antes de validar: un reintento de un pedido
            # ya aceptado debe responder igual aunque el catálogo haya cambiado.
            previous = storage.find_request(tx, client_request_id)
            if previous:
                if previous["fingerprint"] != digest:
                    raise DomainError("idempotency_conflict", "Ese envío ya se usó para otro pedido.", 409)
                return storage.get_order(tx, previous["id"]), True
            name, items = domain.normalize_order(guest_name, items, set(self.cocktail_ids))
            order_id = storage.insert_order(tx, client_request_id, digest, name, items)
            storage.promote_next(tx)
            storage.bump_revision(tx)
            order = storage.get_order(tx, order_id)
        return order, False  # el commit ya ocurrió: es seguro confirmar

    def transition(self, order_id: int, action: str) -> None:
        with self.store.transaction() as tx:
            order = self._require(tx, order_id)
            target = domain.next_status(action, order["status"])
            if target is None:
                return
            storage.update_order(tx, order_id, status=target)
            storage.promote_next(tx)
            storage.bump_revision(tx)

    def edit(self, order_id: int, version: int, guest_name: str, items: list) -> None:
        with self.store.transaction() as tx:
            order = self._require(tx, order_id)
            if order["version"] != version:
                raise DomainError("stale_order", "El pedido cambió. Ábrelo de nuevo antes de corregirlo.", 409)
            if order["status"] not in domain.EDITABLE:
                raise DomainError("invalid_transition", "Un pedido cancelado no se puede corregir.", 409)
            # Los cócteles que ya estaban en el pedido siguen siendo válidos aunque salgan de la carta.
            valid = set(self.cocktail_ids) | {i["cocktail_id"] for i in order["items"]}
            name, items = domain.normalize_order(guest_name, items, valid)
            prepared = {i["cocktail_id"]: i["prepared"] for i in order["items"]}
            items = [
                {**i, "prepared": min(prepared.get(i["cocktail_id"], 0), i["quantity"])} for i in items
            ]
            storage.replace_items(tx, order_id, items)
            storage.update_order(tx, order_id, guest_name=name)
            storage.bump_revision(tx)

    def set_prepared(self, order_id: int, cocktail_id: str, prepared: int) -> None:
        with self.store.transaction() as tx:
            order = self._require(tx, order_id)
            if order["status"] != PREPARING:
                raise DomainError("invalid_transition", "Solo se marca la comanda activa.", 409)
            item = next((i for i in order["items"] if i["cocktail_id"] == cocktail_id), None)
            if not item:
                raise DomainError("unknown_item", "Ese cóctel no está en el pedido.", 404)
            if not 0 <= prepared <= item["quantity"]:
                raise DomainError("invalid_quantity", "Cantidad preparada fuera de rango.")
            if prepared == item["prepared"]:
                return
            storage.set_prepared(tx, order_id, cocktail_id, prepared)
            storage.update_order(tx, order_id)
            storage.bump_revision(tx)

    def snapshot(self) -> dict:
        """Estado completo de la barra, con todos los contadores ya calculados."""
        with self.store.transaction(write=False) as tx:
            orders = storage.all_orders(tx)
            revision = int(storage.meta(tx, "revision"))
            epoch = storage.meta(tx, "epoch")
        by_status = {s: [o for o in orders if o["status"] == s] for s in (QUEUED, PREPARING, SERVED, CANCELLED)}
        pending = dict.fromkeys(self.cocktail_ids, 0)
        served = dict.fromkeys(self.cocktail_ids, 0)
        for order in by_status[QUEUED] + by_status[PREPARING]:
            for item in order["items"]:
                key = item["cocktail_id"]
                pending[key] = pending.get(key, 0) + item["quantity"] - item["prepared"]
        for order in by_status[SERVED]:
            for item in order["items"]:
                key = item["cocktail_id"]
                served[key] = served.get(key, 0) + item["quantity"]
        history = sorted(
            by_status[SERVED] + by_status[CANCELLED], key=lambda o: (o["updated_at"], o["id"]), reverse=True
        )
        return {
            "epoch": epoch,
            "revision": revision,
            "active": by_status[PREPARING][0] if by_status[PREPARING] else None,
            "queue": by_status[QUEUED],
            "history": history,
            "counts": {status: len(found) for status, found in by_status.items()},
            "served_drinks": sum(served.values()),
            "pending_by_cocktail": pending,
            "served_by_cocktail": served,
        }

    @staticmethod
    def _require(tx, order_id: int) -> dict:
        order = storage.get_order(tx, order_id)
        if not order:
            raise DomainError("not_found", "No existe ese pedido.", 404)
        return order
