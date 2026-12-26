// Estado de la barra (sin DOM): último estado del servidor y detección de novedades.
export function createStore() {
  let state = null;
  const seen = new Set();

  return {
    get state() { return state; },
    // Devuelve null si el estado es antiguo; si no, cuántos pedidos son nuevos.
    apply(next) {
      if (state && state.epoch === next.epoch && next.revision < state.revision) return null;
      const first = state === null;
      if (state && state.epoch !== next.epoch) seen.clear();
      state = next;
      let fresh = 0;
      for (const order of [next.active, ...next.queue, ...next.history]) {
        if (!order || seen.has(order.id)) continue;
        seen.add(order.id);
        if (!first) fresh += 1;
      }
      return { fresh };
    },
    find(id) {
      if (!state) return null;
      return [state.active, ...state.queue, ...state.history].find((o) => o && o.id === Number(id));
    },
  };
}
