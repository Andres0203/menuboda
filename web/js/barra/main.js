// Controlador de la barra: tiempo real + acciones del bartender.
import { loadCatalog, request } from "../shared/api.js";
import { $, bindActions } from "../shared/dom.js";
import { RealtimeClient } from "../shared/realtime.js";
import { chime, enableSound, soundEnabled } from "./sound.js";
import { createStore } from "./store.js";
import * as view from "./view.js";

const DELIVER_GUARD_MS = 1500; // evita entregar la siguiente comanda con un doble toque
const store = createStore();
let lastActive = null;
let guardUntil = 0;
let noticeTimer;

function apply(state) {
  const change = store.apply(state);
  if (!change) return;
  if (change.fresh) chime();
  const active = state.active?.id ?? null;
  if (active !== lastActive) {
    if (lastActive !== null) guardUntil = Date.now() + DELIVER_GUARD_MS;
    lastActive = active;
  }
  view.render(state);
  guardDeliver();
}

function guardDeliver() {
  const button = $("#deliver");
  const wait = guardUntil - Date.now();
  if (!button || wait <= 0) return;
  button.disabled = true;
  setTimeout(() => { button.disabled = false; }, wait);
}

function notify(message) {
  view.renderNotice(message);
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => view.renderNotice(""), 6000);
}

async function send(method, path, body) {
  try {
    apply((await request(method, path, body)).state);
    view.renderNotice("");
    return null;
  } catch (error) {
    notify(error.message);
    return error.message;
  }
}

function confirmCancel({ order }) {
  if (window.confirm(`¿Cancelar el pedido #${order}?`)) send("POST", `/api/orders/${order}/cancel`);
}

bindActions(document.body, {
  deliver: ({ order }) => send("POST", `/api/orders/${order}/deliver`),
  cancel: confirmCancel,
  reopen: ({ order }) => send("POST", `/api/orders/${order}/reopen`),
  prepared: ({ order, id, value }) =>
    send("PUT", `/api/orders/${order}/items/${encodeURIComponent(id)}/prepared`, { prepared: Number(value) }),
  recipe: ({ id }) => view.showRecipe(id),
  edit: ({ order }) => view.openEditor(store.find(order)),
  close: (_data, target) => target.closest("dialog").close(),
  sound: async () => { await enableSound(); view.renderSound(soundEnabled()); },
});

$("#recipe-select").addEventListener("change", (event) => {
  view.showRecipe(event.target.value);
  event.target.value = "";
});

$("#edit-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const { orderId, body } = view.readEditor();
  const error = await send("PATCH", `/api/orders/${orderId}`, body);
  if (error) view.renderEditError(error);
  else $("#edit-dialog").close();
});

view.renderConnection(false);
view.setCatalog(await loadCatalog());

const realtime = new RealtimeClient({
  url: `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`,
  onState: apply,
  onStatus: view.renderConnection,
});
realtime.start();

// Al volver de suspensión o recuperar la red, reconectar de inmediato.
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") realtime.connect();
});
window.addEventListener("online", () => realtime.connect());
