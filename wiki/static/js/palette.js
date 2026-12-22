// ⌘K: strony po nazwie od razu, treść z serwera chwilę później, komendy na końcu.
import { api } from "./api.js";
import { h, icon, iconOf } from "./ui.js";
import { nodes, pathOf, urlOf, fold } from "./tree.js";
import { go, commands } from "./app.js";

export function openPalette() {
  if (document.querySelector(".palette")) return;
  const input = h("input", { placeholder: "Szukaj w wiki albo wpisz komendę", "aria-label": "Szukaj", autocomplete: "off", role: "combobox", "aria-expanded": "true", "aria-controls": "hits" });
  const list = h("div", { id: "hits", role: "listbox", class: "hits" });
  const dialog = h("dialog", { class: "palette" }, h("div", { class: "field" }, icon("search"), input), list);
  let items = [], at = 0, turn = 0, timer;

  const close = () => { clearTimeout(timer); dialog.close(); dialog.remove(); };
  const pick = (item) => { close(); item.run(); };

  function show(found) {
    items = found;
    at = Math.min(at, Math.max(0, items.length - 1));
    list.replaceChildren(...items.map((item, i) => h("div", {
      class: "hit", role: "option", id: `hit-${i}`, "aria-selected": String(i === at),
      onclick: () => pick(item), onmousemove: () => i !== at && select(i),
    }, icon(item.icon), h("div", { class: "text" },
      h("div", { class: "line" }, h("span", { class: "title" }, item.title), item.where && h("span", { class: "where" }, item.where)),
      item.note && h("div", { class: "note" }, mark(item.note, input.value))))));
    if (!items.length) list.append(h("p", { class: "hint" }, "Nic nie pasuje. Spróbuj innego słowa."));
    input.setAttribute("aria-activedescendant", items.length ? `hit-${at}` : "");
  }
  function select(i) {
    list.children[at]?.setAttribute("aria-selected", "false");
    at = i;
    list.children[at]?.setAttribute("aria-selected", "true");
    list.children[at]?.scrollIntoView({ block: "nearest" });
    input.setAttribute("aria-activedescendant", `hit-${at}`);
  }

  const entry = (node, note) => ({ key: node.id, icon: iconOf(node), title: node.name, where: pathOf(node.parent_id), note: note || node.description, run: () => go(urlOf(node.id)) });
  const asCommands = (query) => commands().filter((c) => !query || fold(c.label).includes(query)).map((c) => ({ icon: c.icon, title: c.label, run: c.run }));

  // Długi PDF: najpierw strony, na których jest trafienie.
  const noteOf = (f) => (f.pages?.length ? `s. ${f.pages.join(", ")}${f.pages_total > f.pages.length ? "…" : ""} · ` : "") + f.snippet;

  function update() {
    const query = fold(input.value.trim()), mine = ++turn;
    at = 0;
    clearTimeout(timer);
    if (!query) {
      const recent = [...nodes.values()].filter((n) => n.kind !== "folder").sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 6);
      return show([...recent.map((n) => entry(n)), ...asCommands("")]);
    }
    const words = query.split(/\s+/);
    const local = [...nodes.values()].filter((n) => words.every((w) => fold(pathOf(n.id)).includes(w)))
      .sort((a, b) => fold(b.name).includes(words[0]) - fold(a.name).includes(words[0]) || a.name.length - b.name.length).slice(0, 6).map((n) => entry(n));
    show([...local, ...asCommands(query)]);
    timer = setTimeout(async () => {
      const found = await api("GET", "/api/search?q=" + encodeURIComponent(input.value)).catch(() => []);
      if (mine !== turn || !dialog.isConnected) return;
      const have = new Map(found.filter((f) => nodes.has(f.id)).map((f) => [f.id, noteOf(f)]));
      const top = local.map((item) => ({ ...item, note: have.get(item.key) || item.note }));
      const rest = found.filter((f) => nodes.has(f.id) && !local.some((l) => l.key === f.id)).map((f) => entry(nodes.get(f.id), noteOf(f)));
      show([...top, ...rest, ...asCommands(query)]);
    }, 120);
  }

  input.addEventListener("input", update);
  dialog.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); if (items.length) select((at + 1) % items.length); }
    if (e.key === "ArrowUp") { e.preventDefault(); if (items.length) select((at - 1 + items.length) % items.length); }
    if (e.key === "Enter" && items[at]) { e.preventDefault(); pick(items[at]); }
  });
  dialog.addEventListener("cancel", (e) => { e.preventDefault(); close(); });
  dialog.addEventListener("mousedown", (e) => e.target === dialog && close());
  document.body.append(dialog);
  dialog.showModal();
  input.focus();
  update();
}

// Tak samo jak stem() w store.py.
const stem = (w) => (/\d/.test(w) ? w : w.slice(0, Math.max(4, w.length - (w.length > 8 ? 3 : w.length > 6 ? 2 : 1))));

function mark(text, query) {
  const words = fold(query).split(/[^\p{L}\p{N}]+/u).filter((w) => w.length > 1).map(stem);
  if (!words.length) return text;
  return text.split(/([\p{L}\p{N}]+)/u).map((part) => (words.some((w) => fold(part).startsWith(w)) ? h("mark", {}, part) : part));
}
