// Utilidades de presentación. Todo texto entra por textContent (nunca innerHTML).
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "text") node.textContent = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.filter(Boolean));
  return node;
}

export const $ = (selector, root = document) => root.querySelector(selector);

// Delegación: cualquier elemento con data-action invoca actions[nombre](dataset).
export function bindActions(root, actions) {
  root.addEventListener("click", (event) => {
    const target = event.target.closest("[data-action]");
    if (!target || target.disabled || !root.contains(target)) return;
    actions[target.dataset.action]?.(target.dataset, target);
  });
}
