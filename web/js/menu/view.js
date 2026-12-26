// Presentación del menú. No conoce la API ni modifica el estado.
import { $, el } from "../shared/dom.js";

function stepper(id, quantity, name) {
  return el("div", { class: "stepper" },
    el("button", { type: "button", "data-action": "remove", "data-id": id,
                   "aria-label": `Quitar ${name}`, disabled: !quantity, text: "−" }),
    el("output", { class: "quantity", text: quantity }),
    el("button", { type: "button", "data-action": "add", "data-id": id,
                   "aria-label": `Agregar ${name}`, text: "+" }),
  );
}

let displayedCatalog;

function renderCocktails(list, catalog) {
  if (displayedCatalog === catalog) return;
  list.replaceChildren(...catalog.cocktails.map((c) =>
    el("li", { class: "cocktail", "data-cocktail": c.id },
      el("div", { class: "cocktail-media" },
        c.image
          ? el("img", { class: "cocktail-image", src: c.image, alt: "" })
          : el("div", { class: "photo-placeholder" },
              el("span", { class: "glass", "aria-hidden": "true" }),
              el("span", { class: "photo-label", text: "Foto pendiente" }),
            ),
      ),
      el("h2", { text: c.name }),
      el("p", { class: "flavor", text: c.flavor }),
      el("p", { class: "phrase", text: c.phrase }),
      stepper(c.id, 0, c.name),
    )));
  displayedCatalog = catalog;
}

export function render(catalog, { screen, quantities }, total) {
  for (const section of document.querySelectorAll("[data-screen]")) {
    section.hidden = section.dataset.screen !== screen;
  }
  const list = $("#cocktail-list");
  renderCocktails(list, catalog);
  for (const card of list.children) {
    const quantity = quantities[card.dataset.cocktail] || 0;
    const output = $(".quantity", card);
    if (output.textContent !== String(quantity)) output.textContent = quantity;
    $('[data-action="remove"]', card).disabled = !quantity;
  }


  const inCart = catalog.cocktails.filter((c) => quantities[c.id]);
  $("#cart-list").replaceChildren(...inCart.map((c) =>
    el("li", { class: "cart-line", "data-cocktail": c.id },
      el("span", { class: "cart-name", text: c.name }),
      stepper(c.id, quantities[c.id], c.name),
      el("button", { type: "button", "data-action": "delete", "data-id": c.id, class: "danger", text: "Eliminar" }),
    )));
  $("#cart-empty").hidden = inCart.length > 0;
  $("#submit-order").disabled = !inCart.length;
  $("#open-cart").disabled = !total;
  $("#cart-total").textContent = total;
  $("#order-total").textContent = total;
}

export function renderSending(attempts) {
  $("#sending-status").textContent = attempts
    ? "Sin conexión con la barra. Reintentando… no cierres esta página."
    : "Enviando tu pedido…";
  $("#sending-help").hidden = attempts < 3;
}

export function renderConfirmation(order) {
  $("#confirm-number").textContent = order.id;
  $("#confirm-name").textContent = order.guest_name;
}

export function renderError(message) {
  const box = $("#form-error");
  box.textContent = message;
  box.hidden = !message;
}
