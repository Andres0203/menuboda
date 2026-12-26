// Estado del menú de invitados (sin DOM). El carrito sobrevive a una recarga.
const KEY = "entreviches.cart";
export const MAX_PER_COCKTAIL = 10;
export const MAX_PER_ORDER = 20;

export const browserStorage = {
  get(key) {
    try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
  },
  set(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* modo privado */ }
  },
  remove(key) {
    try { localStorage.removeItem(key); } catch { /* modo privado */ }
  },
};

export function createStore(storage, onChange) {
  const saved = storage.get(KEY) || {};
  const state = { screen: "welcome", quantities: saved.quantities || {}, name: saved.name || "" };
  const persist = () => storage.set(KEY, { quantities: state.quantities, name: state.name });
  const total = () => Object.values(state.quantities).reduce((a, b) => a + b, 0);

  return {
    state,
    total,
    items: () => Object.entries(state.quantities)
      .map(([cocktail_id, quantity]) => ({ cocktail_id, quantity })),
    // Descarta cócteles guardados que ya no estén en la carta.
    prune(validIds) {
      for (const id of Object.keys(state.quantities)) {
        if (!validIds.includes(id)) delete state.quantities[id];
      }
    },
    show(screen) { state.screen = screen; onChange(); },
    setName(name) { state.name = name; persist(); },
    change(id, delta) {
      const current = state.quantities[id] || 0;
      const room = MAX_PER_ORDER - (total() - current);
      const next = Math.max(0, Math.min(current + delta, MAX_PER_COCKTAIL, room));
      if (next) state.quantities[id] = next;
      else delete state.quantities[id];
      persist();
      onChange();
    },
    clear() { state.quantities = {}; state.name = ""; persist(); },
  };
}
