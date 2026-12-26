// Presentación de la barra. No conoce la API ni modifica el estado.
import { $, el } from "../shared/dom.js";

let names = new Map();
let cocktails = [];
let glass = "";

export function setCatalog(catalog) {
  cocktails = catalog.cocktails;
  glass = catalog.glass;
  names = new Map(cocktails.map((c) => [c.id, c.name]));
  $("#recipe-select").append(...cocktails.map((c) => el("option", { value: c.id, text: c.name })));
}

const nameOf = (id) => names.get(id) || id;
const time = (iso) => new Date(iso).toLocaleTimeString("es-CO", { hour: "2-digit", minute: "2-digit" });
const summary = (order) => order.items.map((i) => `${i.quantity} × ${nameOf(i.cocktail_id)}`).join(", ");
const button = (action, order, text, extra = {}) =>
  el("button", { type: "button", "data-action": action, "data-order": order.id, text, ...extra });

function header(order) {
  return el("header", { class: "order-heading" },
    el("span", { class: "order-number", text: `#${order.id}` }),
    el("h3", { class: "order-title", text: order.guest_name }),
    el("time", { datetime: order.created_at, text: time(order.created_at) }),
  );
}

function activeOrder(order) {
  if (!order) return [el("p", { class: "empty", text: "No hay comandas pendientes." })];
  const lines = order.items.map((item) => {
    const prepared = (value, label, disabled, aria) => button("prepared", order, label, {
      "data-id": item.cocktail_id, "data-value": value, disabled, "aria-label": aria });
    const complete = item.prepared === item.quantity;
    const name = nameOf(item.cocktail_id);
    return el("li", { class: complete ? "line done" : "line" },
      el("button", { type: "button", "data-action": "prepared", "data-order": order.id,
        class: "prep-check", role: "checkbox",
        "aria-checked": complete ? "true" : item.prepared ? "mixed" : "false",
        "aria-label": `Marcar toda la línea de ${name} como preparada`,
        "data-id": item.cocktail_id, "data-value": complete ? 0 : item.quantity,
      }, el("span", { "aria-hidden": "true", text: complete ? "✓" : item.prepared ? "−" : "" })),
      el("strong", { class: "line-quantity", text: `${item.quantity}×` }),
      el("span", { class: "line-name", text: name }),
      el("span", { class: "stepper" },
        prepared(item.prepared - 1, "−", item.prepared === 0, "Desmarcar una preparada"),
        el("output", { "aria-label": "Cantidad preparada", text: `${item.prepared}/${item.quantity} listas` }),
        prepared(item.prepared + 1, "+", item.prepared === item.quantity, "Marcar una preparada"),
      ),
      button("recipe", order, "Receta", { "data-id": item.cocktail_id }),
    );
  });
  return [
    header(order),
    el("ul", {}, ...lines),
    el("div", { class: "actions" },
      button("deliver", order, "Entregar", { class: "primary", id: "deliver" }),
      button("edit", order, "Corregir"),
      button("cancel", order, "Cancelar pedido", { class: "danger" }),
    ),
  ];
}

function queued(order) {
  return el("li", { class: "order" }, header(order), el("p", { text: summary(order) }),
    el("div", { class: "actions" },
      button("edit", order, "Corregir"),
      button("cancel", order, "Cancelar", { class: "danger" })));
}

function past(order) {
  const served = order.status === "served";
  return el("li", { class: `order ${order.status}` }, header(order),
    el("p", { text: `${served ? "Servido" : "Cancelado"} ${time(order.updated_at)} · ${summary(order)}` }),
    el("div", { class: "actions" },
      button("reopen", order, "Devolver a la cola"),
      served && button("edit", order, "Corregir"),
      served && button("cancel", order, "Anular", { class: "danger" })));
}

function tally(counts) {
  return Object.entries(counts).map(([id, count]) =>
    el("li", { class: count ? "" : "zero" },
      el("span", { text: nameOf(id) }), el("strong", { text: count })));
}

export function render(state) {
  $("#count-queued").textContent = state.counts.queued;
  $("#count-preparing").textContent = state.counts.preparing;
  $("#count-served").textContent = state.served_drinks;
  $("#served-drinks").textContent = state.served_drinks;
  $("#active-order").replaceChildren(...activeOrder(state.active));
  $("#queue").replaceChildren(...state.queue.map(queued));
  $("#queue-empty").hidden = state.queue.length > 0;
  $("#history").replaceChildren(...state.history.map(past));
  $("#history-count").textContent = state.history.length;
  $("#pending-summary").replaceChildren(...tally(state.pending_by_cocktail));
  $("#served-summary").replaceChildren(...tally(state.served_by_cocktail));
}

export function showRecipe(id) {
  const cocktail = cocktails.find((c) => c.id === id);
  if (!cocktail) return;
  $("#recipe-title").textContent = cocktail.name;
  $("#recipe-meta").textContent = `${cocktail.flavor} · ${glass}`;
  $("#recipe-ingredients").replaceChildren(...cocktail.ingredients.map((i) =>
    el("li", { text: [i.amount_ml !== null && `${i.amount_ml} ml`, i.name, i.note && `(${i.note})`]
      .filter(Boolean).join(" ") })));
  $("#recipe-select").closest("details").open = false;
  $("#recipe-dialog").showModal();
}

export function openEditor(order) {
  const quantities = new Map(order.items.map((i) => [i.cocktail_id, i.quantity]));
  const ids = [...new Set([...names.keys(), ...quantities.keys()])];
  const form = $("#edit-form");
  form.dataset.order = order.id;
  form.dataset.version = order.version;
  $("#edit-title").textContent = `Corregir pedido #${order.id}`;
  $("#edit-name").value = order.guest_name;
  $("#edit-items").replaceChildren(...ids.map((id) =>
    el("label", { class: "edit-line" }, el("span", { text: nameOf(id) }),
      el("input", { type: "number", inputmode: "numeric", min: 0, max: 10, step: 1,
                    "data-id": id, value: quantities.get(id) || 0 }))));
  renderEditError("");
  $("#edit-dialog").showModal();
}

export function readEditor() {
  const form = $("#edit-form");
  return {
    orderId: form.dataset.order,
    body: {
      version: Number(form.dataset.version),
      guest_name: $("#edit-name").value,
      items: [...form.querySelectorAll("input[data-id]")]
        .map((input) => ({ cocktail_id: input.dataset.id, quantity: Math.trunc(Number(input.value)) }))
        .filter((item) => item.quantity !== 0),
    },
  };
}

export function renderEditError(message) {
  $("#edit-error").textContent = message;
  $("#edit-error").hidden = !message;
}

export function renderConnection(online) {
  const node = $("#connection");
  node.textContent = online ? "Conectado" : "Sin conexión · reconectando…";
  node.dataset.online = online;
}

export function renderNotice(message) {
  $("#notice").textContent = message;
  $("#notice").hidden = !message;
}

export function renderSound(enabled) {
  $("#sound").textContent = enabled ? "Sonido activo (probar)" : "Activar sonido";
}
