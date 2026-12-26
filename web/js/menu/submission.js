// Envío idempotente: la clave y el contenido se guardan ANTES de enviar y se
// reintentan sin cambios hasta que el servidor responda (aunque Safari recargue).
import { ApiError } from "../shared/api.js";

const KEY = "entreviches.pending";

// crypto.randomUUID no existe en http:// sobre la red local; getRandomValues sí.
export function newRequestId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

export function createSubmitter({ send, storage, onPending, onSuccess, onRejected,
                                  retryMs = 2500, generateId = newRequestId }) {
  let pending = storage.get(KEY);
  let busy = false;
  let attempts = 0;

  async function attempt() {
    if (!pending || busy) return;
    busy = true;
    onPending(pending, attempts);
    try {
      const result = await send(pending);
      finish();
      onSuccess(result.order);
    } catch (error) {
      // Un 4xx es un rechazo definitivo; red caída o 5xx se reintentan.
      if (error instanceof ApiError && error.status < 500) {
        const rejected = pending;
        finish();
        onRejected(error.message, rejected);
      } else {
        attempts += 1;
        onPending(pending, attempts);
        setTimeout(attempt, retryMs);
      }
    } finally {
      busy = false;
    }
  }

  function finish() {
    pending = null;
    attempts = 0;
    storage.remove(KEY);
  }

  return {
    get pending() { return pending; },
    submit(guestName, items) {
      if (pending) return;
      pending = { client_request_id: generateId(), guest_name: guestName, items };
      storage.set(KEY, pending);
      attempt();
    },
    resume: attempt,
  };
}
