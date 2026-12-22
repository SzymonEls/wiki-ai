// Rozruch, trasy, pasek boczny i działania wspólne dla wszystkich widoków.
import { api } from "./api.js";
import { h, icon, iconButton, toast, ask, copy, menu } from "./ui.js";
import { nodes, loadTree, drawTree, byPath, pathOf, urlOf, reveal, dropTarget } from "./tree.js";
import { showNode, beforeLeave, current } from "./node.js";
import * as views from "./views.js";
import { openPalette } from "./palette.js";

const main = document.getElementById("main"), side = document.getElementById("side");
const treeBox = h("div", { class: "tree" });
let activeId = null, turn = 0;

const ROUTES = { zmiany: views.changes, kosz: views.trashView, dostep: views.access, historia: views.historyView };

async function route(options = {}) {
  const mine = ++turn;
  await beforeLeave();
  if (mine !== turn) return;
  document.body.classList.remove("side-open");
  const [, kind, ...rest] = location.pathname.split("/");
  const path = rest.map(decodeURIComponent).join("/");
  const node = kind === "w" ? byPath(path) : null;
  activeId = node?.id ?? null;
  if (node) reveal(node.id);
  try {
    if (kind === "w" && path && !node) throw new Error(`Nie ma tu „${path}”. Element mógł zostać przeniesiony – poszukaj go przez ⌘K.`);
    if (node) await showNode(main, node.id, options);
    else if (kind === "widok" && ROUTES[path]) await ROUTES[path](main, new URLSearchParams(location.search));
    else await views.home(main);
  } catch (error) {
    main.replaceChildren(h("div", { class: "layout" }, h("article", {}, h("h1", { class: "title" }, "Nie udało się otworzyć"), h("p", {}, error.message), h("p", {}, h("a", { href: "/" }, "Strona główna")))));
  }
  if (!location.hash) main.scrollTop = 0;
  drawTree(treeBox, activeId);
}

export async function go(url, { edit = false, replace = false } = {}) {
  history[replace ? "replaceState" : "pushState"](null, "", url);
  await route({ edit });
}

export async function refresh() {
  if (await loadTree()) drawTree(treeBox, activeId);
}

const guard = async (work) => { try { return await work(); } catch (error) { toast(error.message); return null; } };

go.create = async (kind, parentId, preset) => {
  const name = preset || await ask(kind === "folder" ? "Nowy folder" : "Nowa strona", { ok: "Utwórz" });
  if (!name) return;
  await guard(async () => {
    const node = await api("POST", "/api/nodes", { kind, name, parent_id: parentId ?? null });
    await refresh();
    await go(urlOf(node.id), { edit: kind === "page" });
  });
};

go.move = (id, folderId) => guard(async () => {
  const node = nodes.get(id);
  if (!node || node.parent_id === (folderId ?? null) || id === folderId) return;
  const here = activeId;
  await api("PATCH", `/api/node/${id}`, { parent_id: folderId ?? null });
  await refresh();
  toast(`Przeniesiono „${node.name}”`);
  if (here) history.replaceState(null, "", urlOf(here));
  if (!current?.dirty?.()) await route();
});

go.upload = async (files, folderId, { stay = false, paste = false } = {}) => {
  if (!files) {
    const input = h("input", { type: "file", multiple: true });
    files = await new Promise((done) => { input.onchange = () => done([...input.files]); input.oncancel = () => done([]); input.click(); });
  }
  const saved = [];
  for (const file of files) await guard(async () => {
    const form = new FormData();
    form.append("file", file);
    if (folderId) form.append("parent_id", folderId);
    // Schowek nazywa każdy obraz "image.png" - bez daty nadpisywałyby się nawzajem.
    if (paste && /^image\.\w+$/.test(file.name)) form.append("name", `obraz ${new Date().toLocaleString("sv").replace(/:/g, "-")}.${file.name.split(".").pop()}`);
    saved.push(await api("POST", "/api/upload", form));
  });
  if (saved.length) {
    await refresh();
    toast(saved.length === 1 ? `Zapisano „${saved[0].name}”` : `Zapisano pliki: ${saved.length}`);
    if (!stay) await go(saved.length === 1 ? urlOf(saved[0].id) : folderId ? urlOf(folderId) : "/");
  }
  return saved;
};

export const actions = (node) => [
  node.kind === "folder" && { label: "Nowa strona w środku", run: () => go.create("page", node.id) },
  node.kind === "folder" && { label: "Nowy folder w środku", run: () => go.create("folder", node.id) },
  node.kind === "folder" && { label: "Wrzuć pliki", run: () => go.upload(null, node.id) },
  { label: "Zmień nazwę", run: async () => {
    const name = await ask("Zmień nazwę", { value: node.name });
    if (name && name !== node.name) await guard(async () => {
      const here = activeId;
      await api("PATCH", `/api/node/${node.id}`, { name });
      await refresh();
      if (here) { history.replaceState(null, "", urlOf(here)); await route(); }
    });
  } },
  { label: "Przenieś…", run: async () => {
    const path = await ask("Przenieś do folderu", { value: pathOf(node.parent_id), ok: "Przenieś", label: "Ścieżka folderu" });
    if (path == null) return;
    const folder = byPath(path);
    if (!folder || folder.kind !== "folder") return toast(`Nie ma folderu „${path}”`);
    go.move(node.id, folder.id);
  } },
  { label: "Kopiuj ścieżkę", run: () => copy(pathOf(node.id)) },
  node.kind !== "folder" && { label: "Historia zmian", run: () => go(`/widok/historia?id=${node.id}`) },
  node.kind !== "folder" && { label: "Pobierz", run: () => { location.href = `/api/node/${node.id}/raw?download`; } },
  { label: "Do kosza", danger: true, run: () => guard(async () => {
    const inside = activeId && (activeId === node.id || pathOf(activeId).startsWith(pathOf(node.id) + "/"));
    const parent = node.parent_id;
    if (inside) await beforeLeave();
    await api("DELETE", `/api/node/${node.id}`);
    await refresh();
    toast(`„${node.name}” jest w koszu`, { label: "Cofnij", run: () => guard(async () => { await api("POST", `/api/trash/${node.id}/restore`); await refresh(); await go(urlOf(node.id)); }) });
    if (inside) await go(parent ? urlOf(parent) : "/"); else await route();
  }) },
];

const here = () => { const node = nodes.get(activeId); return node ? (node.kind === "folder" ? node.id : node.parent_id) : null; };

function toggleTheme() {
  const dark = document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = dark ? "light" : "dark";
  localStorage.setItem("wiki-theme", document.documentElement.dataset.theme);
}

export const commands = () => [
  { icon: "page", label: `Nowa strona w: ${pathOf(here()) || "Wiki"}`, run: () => go.create("page", here()) },
  { icon: "folder", label: `Nowy folder w: ${pathOf(here()) || "Wiki"}`, run: () => go.create("folder", here()) },
  { icon: "upload", label: `Wrzuć pliki do: ${pathOf(here()) || "Wiki"}`, run: () => go.upload(null, here()) },
  { icon: "clock", label: "Zmiany", run: () => go("/widok/zmiany") },
  { icon: "key", label: "Dostęp", run: () => go("/widok/dostep") },
  { icon: "trash", label: "Kosz", run: () => go("/widok/kosz") },
  { icon: "theme", label: "Przełącz jasny i ciemny motyw", run: toggleTheme },
];

side.append(
  h("div", { class: "brand" }, h("a", { href: "/" }, h("img", { src: "/static/icon.svg", alt: "" }), "Wiki"),
    iconButton("plus", "Dodaj", (e) => menu(e.currentTarget, [
      { label: "Nowa strona", run: () => go.create("page", here()) },
      { label: "Nowy folder", run: () => go.create("folder", here()) },
      { label: "Wrzuć pliki", run: () => go.upload(null, here()) },
    ]))),
  h("button", { type: "button", class: "find", onclick: openPalette }, icon("search"), "Szukaj", h("kbd", {}, "⌘K")),
  treeBox,
  h("nav", { class: "foot", "aria-label": "Widoki" },
    h("a", { href: "/widok/zmiany" }, icon("clock"), "Zmiany"), h("a", { href: "/widok/dostep" }, icon("key"), "Dostęp"), h("a", { href: "/widok/kosz" }, icon("trash"), "Kosz"),
    iconButton("theme", "Przełącz motyw", toggleTheme)));
dropTarget(treeBox, null);
document.getElementById("shade").onclick = () => document.body.classList.remove("side-open");

document.addEventListener("click", (e) => {
  const code = e.target.closest(".copy");
  if (code) return copy(code.parentElement.querySelector("code").textContent);
  const link = e.target.closest("a");
  if (!link || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || link.target) return;
  if (link.dataset.create) { e.preventDefault(); return go.create("page", here(), link.dataset.create.split("/").pop()); }
  const url = new URL(link.href);
  if (url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  if (url.pathname === location.pathname && url.hash) return;
  e.preventDefault();
  go(url.pathname + url.search + url.hash);
});

addEventListener("popstate", () => route());
addEventListener("keydown", (e) => {
  if (!(e.metaKey || e.ctrlKey) || e.altKey) return;
  const key = e.key.toLowerCase();
  if (key === "k") { e.preventDefault(); openPalette(); }
  if (key === "e" && activeId && !document.querySelector("dialog")) { e.preventDefault(); current?.toggle?.(); }
  if (key === "s") { e.preventDefault(); current?.save?.(); }
}, true);
addEventListener("beforeunload", (e) => { if (document.querySelector(".state")?.textContent.match(/^(Zapisuję|Nie zapisano|Wstrzymano)/)) { current?.save?.(); e.preventDefault(); } });

// Claude pisze w tle: drzewo odświeża się samo, a otwarta strona - gdy jej nie edytujesz.
async function poll() {
  if (document.hidden || !(await loadTree().catch(() => false))) return;
  const node = nodes.get(activeId);
  if (node && !current?.dirty?.() && current?.id === activeId && node.rev !== current.rev && !document.activeElement?.closest(".heading")) {
    const top = main.scrollTop;
    await route();
    main.scrollTop = top;
  } else drawTree(treeBox, activeId);
}
setInterval(poll, 15000);
document.addEventListener("visibilitychange", poll);

await loadTree();
await route();
