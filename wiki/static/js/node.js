// Widok strony, pliku i folderu.
import { api } from "./api.js";
import { h, icon, iconOf, button, iconButton, toast, menu, ago, size, author } from "./ui.js";
import { nodes, chain, childrenOf, pathOf, urlOf, markSeen, dropTarget } from "./tree.js";
import { renderInto, highlight } from "./md.js";
import { go, actions, refresh } from "./app.js";
import { hljs } from "../vendor/vendor.js";

let leave = null; // sprzątanie po poprzednim widoku (zapis, edytor)
export const beforeLeave = async () => { const last = leave; leave = null; await last?.(); };
export let current = null;

export const crumbs = (id) => h("nav", { class: "crumbs", "aria-label": "Ścieżka" },
  h("a", { href: "/", "aria-label": "Strona główna" }, icon("home")),
  chain(id).slice(0, -1).map((n) => [h("span", { class: "sep" }, "/"), h("a", { href: urlOf(n.id) }, n.name)]));

export const topbar = (left, ...right) => h("header", { class: "top" },
  iconButton("menu", "Pokaż drzewo", () => document.body.classList.toggle("side-open")), left, h("div", { class: "tools" }, right));

function heading(data) {
  const title = h("h1", { class: "title", contenteditable: "plaintext-only", spellcheck: false, role: "textbox", "aria-label": "Nazwa" }, data.name);
  const save = async (changes) => {
    try { Object.assign(data, pick(await api("PATCH", `/api/node/${data.id}`, changes))); await refresh(); return true; }
    catch (e) { toast(e.message); return false; }
  };
  title.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); title.blur(); }
    if (e.key === "Escape") { title.textContent = data.name; title.blur(); }
  });
  title.addEventListener("blur", async () => {
    const name = title.textContent.trim();
    if (name === data.name) return;
    if (name && await save({ name })) history.replaceState(null, "", urlOf(data.id));
    title.textContent = data.name;
  });

  const description = h("textarea", { class: "description", rows: 1, placeholder: "Dodaj opis – po nim najłatwiej będzie to znaleźć", "aria-label": "Opis" });
  description.value = data.description;
  description.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); description.blur(); } });
  description.addEventListener("blur", () => description.value.trim() !== data.description && save({ description: description.value }));

  const tags = h("div", { class: "tags" });
  const drawTags = () => {
    const input = h("input", { placeholder: data.tags.length ? "+ tag" : "+ dodaj tag", "aria-label": "Nowy tag", size: 9 });
    const add = async () => { const tag = input.value.trim(); if (tag && await save({ tags: [...data.tags, tag] })) drawTags(); };
    input.addEventListener("keydown", async (e) => {
      if (e.key === "Enter" || e.key === ",") { e.preventDefault(); await add(); tags.querySelector("input").focus(); }
      if (e.key === "Backspace" && !input.value && data.tags.length) { await save({ tags: data.tags.slice(0, -1) }); drawTags(); tags.querySelector("input").focus(); }
    });
    input.addEventListener("change", add);
    tags.replaceChildren(...data.tags.map((tag) => h("span", { class: "tag" }, tag,
      h("button", { type: "button", "aria-label": `Usuń tag ${tag}`, onclick: async () => { await save({ tags: data.tags.filter((x) => x !== tag) }); drawTags(); } }, "×"))), input);
  };
  drawTags();
  return h("div", { class: "heading" }, title, description, tags);
}
const pick = ({ name, description, tags, rev, updated_at, updated_by }) => ({ name, description, tags, rev, updated_at, updated_by });

export async function showNode(main, id, { edit = false } = {}) {
  const data = await api("GET", `/api/node/${id}`);
  current = data;
  document.title = `${data.name} – Wiki`;
  markSeen(data);
  if (data.kind === "folder") return showFolder(main, data);
  const editable = data.text != null;
  const isPage = data.kind === "page";
  const state = h("span", { class: "state", role: "status" });
  const content = h("div", { class: "content" });
  const rail = h("aside", { class: "rail" });
  const reading = button("Czytaj", () => setMode(false)), writing = button("Pisz", () => setMode(true));
  const toggle = editable && h("div", { class: "switch", title: "⌘E" }, reading, writing);

  main.replaceChildren(
    topbar(crumbs(id), state, toggle,
      !isPage && h("a", { class: "button", href: `/api/node/${id}/raw?download`, title: "Pobierz oryginał", "aria-label": "Pobierz oryginał" }, icon("download")),
      iconButton("more", "Działania", (e) => menu(e.currentTarget, actions(nodes.get(id) || data)))),
    h("div", { class: "layout" }, h("article", {}, heading(data), content), rail));

  let editor = null, preview = null, pending = null, timer = null, saving = Promise.resolve(), blocked = false, mode = null;

  function save() {
    clearTimeout(timer);
    saving = saving.then(async () => {
      if (pending == null || blocked) return;
      const text = pending;
      pending = null;
      try {
        Object.assign(data, await api("PUT", `/api/node/${id}/text`, { text, rev: data.rev }), { text });
        markSeen(data);
        state.textContent = pending == null ? "Zapisano" : "Zapisuję…";
        drawRail();
      } catch (e) {
        pending ??= text;
        if (e.status === 409) conflict(e.data);
        else { state.textContent = "Nie zapisano – ponawiam"; timer = setTimeout(save, 5000); }
      }
    });
    return saving;
  }
  function changed(text) {
    pending = text;
    if (blocked) return;
    state.textContent = "Zapisuję…";
    clearTimeout(timer);
    timer = setTimeout(save, 700);
    clearTimeout(preview?.timer);
    if (preview) preview.timer = setTimeout(() => renderInto(preview.box, text, data.parent_id), 120);
  }
  function conflict({ rev, updated_by }) {
    blocked = true;
    state.textContent = "Wstrzymano zapis";
    const box = h("div", { class: "conflict", role: "alert" },
      h("p", {}, "W międzyczasie tę treść zmienił ktoś inny: ", author(updated_by), ". Twoja wersja nie jest jeszcze zapisana."),
      h("div", { class: "row" },
        button("Zapisz moją (tamta zostanie w historii)", async () => { blocked = false; data.rev = rev; box.remove(); editor?.focus(); await save(); }, "primary"),
        button("Odrzuć moją i wczytaj tamtą", () => { blocked = false; pending = null; leave = null; go(urlOf(id), { edit: true, replace: true }); })));
    content.before(box);
  }

  async function setMode(write) {
    if (mode === write) return;
    if (write && !editable) return;
    mode = write;
    await save();
    editor?.destroy();
    editor = preview = null;
    reading.setAttribute("aria-pressed", String(!write));
    writing.setAttribute("aria-pressed", String(write));
    document.body.classList.toggle("writing", write);
    const text = pending ?? data.text;
    if (write) {
      const { createEditor } = await import("./editor.js");
      const pane = h("div", { class: "editor" });
      const box = isPage && h("div", { class: "prose preview" });
      content.replaceChildren(...[h("div", { class: isPage ? "split" : "" }, pane, box)]);
      if (box) { preview = { box }; renderInto(box, text, data.parent_id); }
      editor = await createEditor(pane, {
        text, name: data.name, isPage, onchange: changed,
        onfiles: async (files) => {
          for (const node of await go.upload(files, data.parent_id, { stay: true, paste: true })) {
            const link = (node.mime || "").startsWith("image/") ? `![](${encodeURI(node.name)})` : `[[${node.name}]]`;
            editor.dispatch(editor.state.replaceSelection(link + "\n"));
          }
        },
      });
      editor.focus();
    } else drawContent(content, data);
    drawRail();
  }
  function drawRail() {
    const parts = [];
    if (!mode && isPage) {
      const heads = [...content.querySelectorAll("h1,h2,h3")];
      if (heads.length > 1) parts.push(section("Na tej stronie", h("ul", { class: "outline" }, heads.map((x) =>
        h("li", { class: x.tagName.toLowerCase() }, h("a", { href: "#" + x.id }, x.textContent))))));
    }
    if (data.backlinks.length) parts.push(section("Linkują tutaj", h("ul", {}, data.backlinks.map((b) => h("li", {}, h("a", { href: urlOf(b.id), title: b.path }, b.name))))));
    parts.push(section("Ostatnia zmiana", h("p", {}, author(data.updated_by), h("br"), ago(data.updated_at)),
      !isPage && h("p", {}, size(data.size), data.pages ? `, stron: ${data.pages}` : ""),
      h("button", { type: "button", class: "link", onclick: () => go(`/widok/historia?id=${id}`) }, "Historia zmian")));
    rail.replaceChildren(...parts);
  }
  const section = (title, ...rest) => h("section", {}, h("h2", {}, title), rest);

  data.toggle = () => editable && setMode(!mode);
  data.save = save;
  data.dirty = () => pending != null || mode;
  leave = async () => { await save(); clearTimeout(timer); editor?.destroy(); document.body.classList.remove("writing"); };
  await setMode(edit);
  if (!edit && location.hash) document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView();
}

function drawContent(box, data) {
  if (data.kind === "page") {
    const prose = h("div", { class: "prose" });
    if (data.text.trim()) renderInto(prose, data.text, data.parent_id);
    else prose.append(h("p", { class: "hint" }, "Ta strona jest pusta. Naciśnij ⌘E, żeby zacząć pisać."));
    return box.replaceChildren(prose);
  }
  if (data.pages) {
    return box.replaceChildren(h("div", { class: "pdf" }, Array.from({ length: data.pages }, (_, i) =>
      h("figure", {}, h("img", { src: `/api/node/${data.id}/page/${i + 1}.png?v=${data.number}`, loading: "lazy", alt: `Strona ${i + 1}` }),
        h("figcaption", {}, `${i + 1} / ${data.pages}`)))));
  }
  if (/^image\/(png|jpeg|gif|webp)$/.test(data.mime))
    return box.replaceChildren(h("img", { class: "picture", src: `/api/node/${data.id}/raw?v=${data.number}`, alt: data.name }));
  if (data.text != null) {
    const code = h("code"), extension = data.name.split(".").pop().toLowerCase();
    code.innerHTML = highlight(data.text, hljs.getLanguage(extension) ? extension : "");
    return box.replaceChildren(h("div", { class: "prose" }, h("pre", { class: "source" }, code, button("Kopiuj", null, "copy"))));
  }
  box.replaceChildren(h("p", { class: "hint" }, "Podglądu tego typu pliku nie ma. Możesz pobrać oryginał przyciskiem u góry."));
}

export const table = (rows) => h("div", { class: "table" }, rows.map((node) => {
  const row = h("a", { class: "item", href: urlOf(node.id) }, icon(iconOf(node)),
    h("span", { class: "text" }, h("span", { class: "name" }, node.name), node.description && h("span", { class: "note" }, node.description)),
    h("span", { class: "tagline" }, node.tags.map((t) => h("span", { class: "tag" }, t))),
    h("span", { class: "meta" }, node.kind === "folder" ? count(childrenOf(node.id).length) : [author(node.updated_by), " ", ago(node.updated_at)]));
  dropTarget(row, node.kind === "folder" ? node.id : node.parent_id);
  return row;
}));
function count(n) {
  const few = n % 10 >= 2 && n % 10 <= 4 && !(n % 100 >= 12 && n % 100 <= 14);
  return n === 0 ? "pusty" : `${n} ${n === 1 ? "element" : few ? "elementy" : "elementów"}`;
}

export const addButtons = (folderId) => [
  h("button", { type: "button", onclick: () => go.upload(null, folderId) }, icon("upload"), "Wrzuć pliki"),
  h("button", { type: "button", onclick: () => go.create("folder", folderId) }, icon("folder"), "Nowy folder"),
  h("button", { type: "button", class: "primary", onclick: () => go.create("page", folderId) }, icon("plus"), "Nowa strona"),
];

async function showFolder(main, data) {
  const rows = childrenOf(data.id);
  const readme = rows.find((n) => n.kind === "page" && /^readme(\.md)?$/i.test(n.name));
  const article = h("article", {}, heading(data));
  main.replaceChildren(
    topbar(crumbs(data.id), addButtons(data.id), iconButton("more", "Działania", (e) => menu(e.currentTarget, actions(nodes.get(data.id))))),
    h("div", { class: "layout wide" }, article));
  dropTarget(main.querySelector(".layout"), data.id);
  article.append(rows.length ? table(rows) : h("p", { class: "hint" }, "Pusty folder. Przeciągnij tu pliki albo utwórz stronę."));
  if (readme) {
    const prose = h("div", { class: "prose" });
    renderInto(prose, (await api("GET", `/api/node/${readme.id}`)).text, data.id);
    article.append(h("section", { class: "readme" }, h("h2", {}, h("a", { href: urlOf(readme.id) }, readme.name), h("span", {}, "Claude dostaje to razem z listą plików")), prose));
  }
  leave = null;
}
