// Reconexión del cliente y reintento idempotente:  node --test tests/js/*.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import { createStore } from "../../web/js/barra/store.js";
import { createSubmitter } from "../../web/js/menu/submission.js";
import { ApiError, NetworkError } from "../../web/js/shared/api.js";
import { RealtimeClient } from "../../web/js/shared/realtime.js";

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const memory = () => {
  const data = new Map();
  return { get: (k) => data.get(k) ?? null, set: (k, v) => data.set(k, v), remove: (k) => data.delete(k) };
};

class FakeSocket {
  static all = [];
  readyState = 1;
  sent = [];
  constructor() { FakeSocket.all.push(this); }
  send(data) { this.sent.push(data); }
  close() { this.readyState = 3; }
}

test("reconecta al cerrarse y cuando la conexión deja de responder", async () => {
  FakeSocket.all = [];
  const statuses = [];
  const client = new RealtimeClient({
    url: "ws://x", WebSocketImpl: FakeSocket, onState: () => {},
    onStatus: (s) => statuses.push(s), pingMs: 20, staleMs: 70, maxDelayMs: 10,
  });
  client.start();
  FakeSocket.all[0].onclose();
  await wait(30);
  assert.equal(FakeSocket.all.length, 2);
  await wait(130); // el segundo socket nunca responde
  assert.ok(FakeSocket.all.length >= 3);
  assert.ok(statuses.includes(false));
  client.stop();
});

test("un envío sin respuesta se reintenta con la misma clave, incluso tras recargar", async () => {
  const storage = memory();
  const sent = [];
  let online = false;
  const make = (onSuccess) => createSubmitter({
    storage, retryMs: 10, onPending: () => {}, onRejected: assert.fail, onSuccess,
    send: async (payload) => {
      sent.push(payload.client_request_id);
      if (!online) throw new NetworkError("sin red");
      return { order: { id: 1 } };
    },
  });
  const first = make(() => {});
  first.submit("Ana", [{ cocktail_id: "lechero", quantity: 1 }]);
  first.submit("Ana", [{ cocktail_id: "lechero", quantity: 1 }]); // doble toque
  const saved = storage.get("entreviches.pending");
  await wait(5);

  let confirmed;
  online = true;
  const reloaded = make((order) => { confirmed = order; });
  await reloaded.resume();
  await wait(30);
  assert.equal(confirmed.id, 1);
  assert.deepEqual([...new Set(sent)], [saved.client_request_id]);
  assert.equal(storage.get("entreviches.pending"), null);
});

test("un rechazo definitivo no se reintenta", async () => {
  let calls = 0;
  let message;
  const submitter = createSubmitter({
    storage: memory(), retryMs: 5, onPending: () => {}, onSuccess: assert.fail,
    onRejected: (m) => { message = m; },
    send: async () => { calls += 1; throw new ApiError(422, "x", "no válido"); },
  });
  submitter.submit("Ana", []);
  await wait(30);
  assert.equal(calls, 1);
  assert.equal(message, "no válido");
});

test("la barra ignora estados antiguos y solo avisa de pedidos nuevos", () => {
  const store = createStore();
  const state = (revision, ids) =>
    ({ epoch: "a", revision, active: null, history: [], queue: ids.map((id) => ({ id })) });
  assert.deepEqual(store.apply(state(1, [1])), { fresh: 0 });
  assert.deepEqual(store.apply(state(3, [1, 2])), { fresh: 1 });
  assert.equal(store.apply(state(2, [1])), null);
  assert.deepEqual(store.apply(state(3, [1, 2])), { fresh: 0 });
});
