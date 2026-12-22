// Drobne klocki: tworzenie elementów, ikony, okna, menu, komunikaty, daty.

export function h(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === false || value == null) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "class") node.className = value;
    else if (key in node && typeof value !== "string") node[key] = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter((c) => c != null && c !== false));
  return node;
}

const ICONS = {
  folder: '<path d="M2.5 5.5a1 1 0 0 1 1-1h3l1.5 1.5h4.5a1 1 0 0 1 1 1v5a1 1 0 0 1-1 1h-9a1 1 0 0 1-1-1z"/>',
  page: '<path d="M4 2.5h5.5L12.5 5.5v8H4z"/><path d="M6 7.5h4.5M6 10h4.5"/>',
  file: '<path d="M4 2.5h5.5L12.5 5.5v8H4z"/><path d="M9.5 2.5v3h3"/>',
  pdf: '<path d="M4 2.5h5.5L12.5 5.5v8H4z"/><path d="M4.6 9h7.3v2.6H4.6z" fill="currentColor"/>',
  image: '<rect x="2.5" y="3.5" width="11" height="9" rx="1"/><path d="M3 11l3-3 2.5 2.5L10.5 8.5l3 3"/>',
  code: '<path d="M5.5 5L2.5 8l3 3M10.5 5l3 3-3 3"/>',
  chevron: '<path d="M6 4l4 4-4 4"/>',
  search: '<circle cx="7" cy="7" r="4"/><path d="M10 10l3.5 3.5"/>',
  plus: '<path d="M8 3v10M3 8h10"/>',
  more: '<circle cx="3.5" cy="8" r=".7"/><circle cx="8" cy="8" r=".7"/><circle cx="12.5" cy="8" r=".7"/>',
  trash: '<path d="M3 4.5h10M6 4.5v-2h4v2M4.5 4.5l.5 9h6l.5-9"/>',
  clock: '<circle cx="8" cy="8" r="5.5"/><path d="M8 5v3l2 1.5"/>',
  key: '<circle cx="5.5" cy="10.5" r="2.5"/><path d="M7.5 8.5l5-5M10.5 5.5l2 2"/>',
  upload: '<path d="M8 10.5V3M5 6l3-3 3 3M3 10.5v2.5h10v-2.5"/>',
  download: '<path d="M8 3v7.5M5 7.5l3 3 3-3M3 11v2h10v-2"/>',
  menu: '<path d="M2.5 4.5h11M2.5 8h11M2.5 11.5h11"/>',
  theme: '<path d="M13 9.5A5.5 5.5 0 0 1 6.5 3a5.5 5.5 0 1 0 6.5 6.5z"/>',
  close: '<path d="M4 4l8 8M12 4l-8 8"/>',
  home: '<path d="M2.5 7.5L8 3l5.5 4.5M4 7v6h8V7"/>',
};

export function icon(name) {
  const box = h("span", { class: "icon", "aria-hidden": "true" });
  box.innerHTML = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</svg>`;
  return box;
}

export function iconOf(node) {
  if (node.kind !== "file") return node.kind;
  const mime = node.mime || "";
  if (mime === "application/pdf") return "pdf";
  if (mime.startsWith("image/")) return "image";
  return /\.(sh|py|js|ts|json|ya?ml|toml|conf|ini|css|html|swift|c|cpp|h|java|rs|go|sql|plist|xml|env)$/i.test(node.name) ? "code" : "file";
}

export const button = (label, onclick, cls = "") => h("button", { type: "button", class: cls, onclick }, label);
export const iconButton = (name, label, onclick) =>
  h("button", { type: "button", class: "ghost", "aria-label": label, title: label, onclick }, icon(name));

export function toast(message, action) {
  const box = h("div", { class: "toast" }, message, action && button(action.label, () => { box.remove(); action.run(); }));
  document.getElementById("toasts").append(box);
  setTimeout(() => box.remove(), action ? 8000 : 4000);
}

function modal(build) {
  return new Promise((resolve) => {
    const dialog = h("dialog", { class: "modal" });
    const done = (value) => { dialog.close(); dialog.remove(); resolve(value); };
    dialog.addEventListener("cancel", (e) => { e.preventDefault(); done(null); });
    dialog.addEventListener("mousedown", (e) => e.target === dialog && done(null));
    dialog.append(build(done));
    document.body.append(dialog);
    dialog.showModal();
  });
}

export const ask = (title, { value = "", ok = "Zapisz", label = "Nazwa" } = {}) =>
  modal((done) => {
    const input = h("input", { value, "aria-label": label, autofocus: true, autocomplete: "off" });
    input.value = value;
    setTimeout(() => { const dot = value.lastIndexOf("."); input.setSelectionRange(0, dot > 0 ? dot : value.length); });
    return h("form", { onsubmit: (e) => { e.preventDefault(); if (input.value.trim()) done(input.value.trim()); } },
      h("h2", {}, title), input,
      h("div", { class: "row end" }, button("Anuluj", () => done(null)), h("button", { class: "primary" }, ok)));
  });

export const confirmBox = (title, text, ok) =>
  modal((done) => h("div", {}, h("h2", {}, title), h("p", {}, text),
    h("div", { class: "row end" }, button("Anuluj", () => done(false)), button(ok, () => done(true), "danger"))));

export function menu(anchor, items) {
  document.querySelector(".menu")?.remove();
  const box = h("div", { class: "menu", role: "menu" }, items.filter(Boolean).map((item) =>
    h("button", { type: "button", role: "menuitem", class: item.danger ? "red" : "", onclick: () => { close(); item.run(); } }, item.label)));
  document.body.append(box);
  const at = anchor instanceof Element ? anchor.getBoundingClientRect() : { left: anchor.clientX, right: anchor.clientX, bottom: anchor.clientY };
  const left = Math.max(8, Math.min(at.left, innerWidth - box.offsetWidth - 8));
  const top = Math.min(at.bottom + 4, innerHeight - box.offsetHeight - 8);
  box.style.left = left + "px";
  box.style.top = top + "px";
  box.querySelector("button")?.focus();
  const outside = (e) => { if (!box.contains(e.target)) close(); };
  const keys = (e) => {
    const all = [...box.children], now = all.indexOf(document.activeElement);
    if (e.key === "Escape") { close(); if (anchor instanceof Element) anchor.focus(); }
    if (e.key === "ArrowDown") { e.preventDefault(); all[(now + 1) % all.length].focus(); }
    if (e.key === "ArrowUp") { e.preventDefault(); all[(now - 1 + all.length) % all.length].focus(); }
  };
  function close() { box.remove(); removeEventListener("mousedown", outside, true); removeEventListener("keydown", keys, true); }
  addEventListener("mousedown", outside, true);
  addEventListener("keydown", keys, true);
}

export function ago(stamp) {
  const date = new Date(stamp), minutes = (Date.now() - date) / 60000;
  const time = date.toLocaleTimeString("pl", { hour: "2-digit", minute: "2-digit" });
  if (minutes < 1) return "przed chwilą";
  if (minutes < 60) return `${Math.floor(minutes)} min temu`;
  if (date.toDateString() === new Date().toDateString()) return `dziś, ${time}`;
  if (date.toDateString() === new Date(Date.now() - 864e5).toDateString()) return `wczoraj, ${time}`;
  const year = date.getFullYear() !== new Date().getFullYear() ? "numeric" : undefined;
  return `${date.toLocaleDateString("pl", { day: "numeric", month: "short", year })}, ${time}`;
}

export const size = (n) => (n < 1000 ? `${n} B` : n < 1e6 ? `${Math.round(n / 1000)} kB` : `${(n / 1e6).toFixed(1).replace(".", ",")} MB`);

// Kto napisał: Ty albo nazwa dostępu (Claude, skrypt). Dwa kolory w całej wiki.
export const author = (name) => h("span", { class: name === "Ty" ? "who me" : "who other" }, name);

export async function copy(text) {
  await navigator.clipboard.writeText(text);
  toast("Skopiowano");
}
