// Controlador del menú: conecta estado, envío y presentación.
import { loadCatalog, request } from "../shared/api.js";
import { $, bindActions } from "../shared/dom.js";
import { browserStorage, createStore } from "./store.js";
import { createSubmitter } from "./submission.js";
import { render, renderConfirmation, renderError, renderSending } from "./view.js";

const CONFIRMATION_MS = 15000;
const MENU_IDLE_MS = 15000;
let catalog = { cocktails: [] };
let returnTimer;
let menuIdleTimer;

const store = createStore(browserStorage, () => render(catalog, store.state, store.total()));

const submitter = createSubmitter({
  send: (payload) => request("POST", "/api/orders", payload),
  storage: browserStorage,
  onPending: (_payload, attempts) => {
    renderSending(attempts);
    if (store.state.screen !== "sending") store.show("sending");
  },
  onSuccess: (order) => {
    store.clear();
    $("#guest-name").value = "";
    renderConfirmation(order);
    store.show("confirmation");
    returnTimer = setTimeout(backToMenu, CONFIRMATION_MS);
  },
  onRejected: (message) => {
    renderError(message);
    store.show("cart");
  },
});

function resetMenuIdleTimer() {
  clearTimeout(menuIdleTimer);
  if (store.state.screen !== "menu") return;
  menuIdleTimer = setTimeout(() => {
    if (store.state.screen === "menu") store.show("welcome");
  }, MENU_IDLE_MS);
}

function backToMenu() {
  clearTimeout(returnTimer);
  renderError("");
  store.show("menu");
  window.scrollTo(0, 0);
  resetMenuIdleTimer();
}

bindActions(document.body, {
  start: backToMenu,
  menu: backToMenu,
  cart: () => { store.show("cart"); window.scrollTo(0, 0); },
  add: ({ id }) => store.change(id, 1),
  remove: ({ id }) => store.change(id, -1),
  delete: ({ id }) => store.change(id, -Infinity),
});

for (const event of ["pointerdown", "click", "keydown", "scroll"]) {
  window.addEventListener(event, resetMenuIdleTimer, { passive: true });
}

$("#guest-name").addEventListener("input", (event) => store.setName(event.target.value));
$("#order-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const name = $("#guest-name").value.trim();
  if (!name) return renderError("Escribe tu nombre.");
  if (!store.total()) return renderError("El pedido está vacío.");
  renderError("");
  submitter.submit(name, store.items());
});

catalog = await loadCatalog();
store.prune(catalog.cocktails.map((c) => c.id));
$("#guest-name").value = store.state.name;
$("#loading").hidden = true;
store.show("welcome");
submitter.resume();
