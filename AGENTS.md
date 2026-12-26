# Decisiones técnicas

Aplicación privada para un solo evento (~90 cócteles). Priorizar simplicidad y estabilidad.

## Fijo
- Python 3.11+, FastAPI, SQLite, WebSockets; HTML/CSS/JS con módulos ES, sin compilación.
- Sin Internet: ningún CDN, fuente o servicio externo (por eso `/docs` está desactivado).
- Sin autenticación ni cuentas. No desplegar en la nube.
- Un solo proceso de servidor (el hub WebSocket está en memoria).

## Invariantes (no romper)
- El pedido se confirma solo después del commit (`synchronous=FULL`, `fullfsync`).
- Idempotencia: `client_request_id` único; mismo id y contenido → 200 con el pedido existente.
- Como máximo una comanda `preparing` (índice único). Si hay cola, el servidor la promueve sola.
- Estados: `queued → preparing → served`; `cancel` desde cualquiera; `reopen` vuelve a `queued`.
- `cancelled` nunca cuenta como servido. Contadores y resúmenes se calculan en el servidor.
- El cliente no decide estados: pinta el último `state` del servidor.
- En el iPad (`http://`) no existe `crypto.randomUUID`, service workers ni Wake Lock.

## Capas
`domain.py` (reglas) → `storage.py` (SQL) → `service.py` (transacciones) → `api.py` / `realtime.py`.
Frontend: `main.js` (controlador) · `store.js` (estado) · `view.js` + HTML + CSS (presentación).
Catálogo: `catalog/cocktails.json`. Gráficos: `web/assets/`.

Antes de entregar cambios: `pytest` y `node --test tests/js/*.test.mjs`.
