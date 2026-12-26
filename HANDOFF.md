# Handoff para Codex: implementación gráfica

El comportamiento está completo. Tu trabajo es la presentación.

## Qué tocar
| Archivo | Contenido |
|---|---|
| `web/css/base.css` | Tokens (`:root`), botones, steppers |
| `web/css/menu.css`, `web/css/barra.css` | Layout de cada interfaz |
| `web/menu.html`, `web/barra.html` | Estructura semántica |
| `web/js/menu/view.js`, `web/js/barra/view.js` | Marcado dinámico |
| `web/assets/` | Imágenes y fuentes **locales** |
| `catalog/cocktails.json` | Textos, recetas e `image` de cada cóctel |

No necesitas tocar `app/`, `web/js/shared/`, `main.js`, `store.js`, `submission.js` ni `sound.js`.

## Contrato entre marcado y controladores (conservar)
- `data-action` (clics delegados) con sus `data-id`, `data-order`, `data-value`:
  - menú: `start`, `menu`, `cart`, `add`, `remove`, `delete`
  - barra: `deliver`, `edit`, `cancel`, `reopen`, `prepared`, `recipe`, `close`, `sound`
- `data-screen` en el menú: `welcome`, `menu`, `cart`, `sending`, `confirmation` (una visible con `hidden`).
- IDs menú: `loading cocktail-list cart-list cart-empty cart-total open-cart order-form guest-name form-error
  submit-order sending-status sending-help confirm-number confirm-name`
- IDs barra: `connection sound recipe-select notice count-queued count-preparing count-served active-order
  deliver pending-summary queue queue-empty served-drinks served-summary history history-count
  recipe-dialog recipe-title recipe-meta recipe-ingredients edit-dialog edit-form edit-title edit-name
  edit-items edit-error` (los inputs de `edit-items` llevan `data-id`).
- Mantén `[hidden]{display:none !important}`, áreas táctiles ≥ 44 px y el texto vía `textContent`.
- El atributo `disabled` de `#deliver` lo controla `main.js` (protección contra doble toque).

## Componentes
Menú: bienvenida, tarjeta de cóctel, stepper, barra de carrito, carrito, envío, confirmación.
Barra: estado de conexión, contadores, comanda activa, resumen pendiente, cola, servidos,
historial (`<details>`), diálogo de receta, diálogo de corrección.

## API (JSON)
| Método y ruta | Cuerpo | Respuesta |
|---|---|---|
| `GET /api/catalog` | | `{glass, cocktails:[{id,name,flavor,phrase,phrase_provisional,image,ingredients:[{name,amount_ml,note}]}]}` |
| `GET /api/state` | | `State` |
| `GET /api/health` | | `{ok:true}` |
| `POST /api/orders` | `{client_request_id (8–80), guest_name, items:[{cocktail_id,quantity}]}` | 201 `{order,duplicate:false}` · 200 `{order,duplicate:true}` |
| `PATCH /api/orders/{id}` | `{version, guest_name, items}` | `{state}` |
| `POST /api/orders/{id}/deliver` \| `cancel` \| `reopen` | | `{state}` (repetir la acción no hace nada) |
| `PUT /api/orders/{id}/items/{cocktail_id}/prepared` | `{prepared}` (valor absoluto) | `{state}` |

Errores: `{error:{code,message}}`; `message` se puede mostrar tal cual. 404 `not_found`/`unknown_item`;
409 `idempotency_conflict`/`invalid_transition`/`stale_order`; 422 `invalid_name`/`empty_order`/
`unknown_cocktail`/`duplicate_item`/`invalid_quantity`/`order_too_large`/`invalid_request`.
Límites: 10 por cóctel, 20 bebidas por pedido, nombre de 40 caracteres.

```
Order = {id, guest_name, status, version, created_at, updated_at,
         items:[{cocktail_id, quantity, prepared}]}
State = {epoch, revision, active: Order|null, queue: Order[], history: Order[],
         counts:{queued,preparing,served,cancelled}   // pedidos
         served_drinks, pending_by_cocktail:{id:n}, served_by_cocktail:{id:n}}  // bebidas
```
Fechas en UTC ISO 8601.

## WebSocket `/ws`
| Dirección | Mensaje | Cuándo |
|---|---|---|
| servidor → cliente | `{"type":"state","state":State}` | al conectar y tras cada cambio |
| cliente → servidor | texto `ping` | cada 5 s |
| servidor → cliente | `{"type":"pong"}` | respuesta |

El cliente reconecta solo (0,5 s hasta 5 s; también si pasa 12 s sin recibir nada). Cada mensaje
es el estado completo, así que no hay eventos que reproducir. Solo lo usa `/barra`; el menú usa
HTTP y reintenta el envío pendiente cada 2,5 s.
