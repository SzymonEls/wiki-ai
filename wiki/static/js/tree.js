// Całe drzewo w pamięci: ścieżki, rozwiązywanie [[linków]], pasek boczny.
import { api } from "./api.js";
import { h, icon, iconOf, iconButton, menu } from "./ui.js";
import { go, actions } from "./app.js";

export const nodes = new Map();
let children = new Map();
let signature = "";
const open = new Set(JSON.parse(localStorage.getItem("wiki-open") || "[]"));
const seen = JSON.parse(localStorage.getItem("wiki-seen") || "null") || {};
const firstVisit = !localStorage.getItem("wiki-seen");

export async function loadTree() {
  const list = await api("GET", "/api/tree");
  const fresh = list.map((n) => `${n.id}:${n.rev}`).join();
  if (fresh === signature) return false;
  signature = fresh;
  nodes.clear();
  children = new Map();
  for (const node of list) {
    nodes.set(node.id, node);
    if (!children.has(node.parent_id)) children.set(node.parent_id, []);
    children.get(node.parent_id).push(node);
    if (firstVisit && !(node.id in seen)) seen[node.id] = node.updated_at;
  }
  return true;
}

export const childrenOf = (id) => children.get(id ?? null) || [];

export function chain(id) {
  const out = [];
  for (let node = nodes.get(id); node; node = nodes.get(node.parent_id)) out.unshift(node);
  return out;
}
export const pathOf = (id) => chain(id).map((n) => n.name).join("/");
export const urlOf = (id) => "/w/" + chain(id).map((n) => encodeURIComponent(n.name)).join("/");

export const fold = (text) => text.toLowerCase().replace(/ł/g, "l").normalize("NFD").replace(/\p{M}/gu, "");

export function byPath(path) {
  let id = null, node = null;
  for (const part of path.split("/").filter(Boolean)) {
    node = childrenOf(id).find((n) => n.name === part.normalize("NFC"));
    if (!node) return null;
    id = node.id;
  }
  return node;
}

// [[nazwa]] albo [[folder/nazwa]]; przy powtórzonej nazwie wygrywa ten sam folder.
export function resolve(target, fromFolder) {
  const wanted = fold(target.trim().replace(/^\/|\/$/g, ""));
  let best = null;
  for (const node of nodes.values()) {
    const name = fold(node.name);
    const hit = wanted.includes("/") ? fold(pathOf(node.id)) === wanted : name === wanted || name === wanted + ".md";
    if (hit && (!best || node.parent_id === fromFolder)) best = node;
  }
  return best;
}

export function markSeen(node) {
  seen[node.id] = node.updated_at;
  localStorage.setItem("wiki-seen", JSON.stringify(seen));
}
const isNews = (node) => node.kind !== "folder" && node.updated_by !== "Ty" && (seen[node.id] || "") < node.updated_at;
const hasNews = (node) => isNews(node) || childrenOf(node.id).some(hasNews);

export function reveal(id) {
  for (const node of chain(id).slice(0, -1)) open.add(node.id);
  if (nodes.get(id)?.kind === "folder") open.add(id);
  saveOpen();
}
const saveOpen = () => localStorage.setItem("wiki-open", JSON.stringify([...open].filter((id) => nodes.has(id))));

export function drawTree(box, activeId) {
  const top = box.scrollTop;
  const draw = (parent, depth) => childrenOf(parent).map((node) => {
    const folder = node.kind === "folder", isOpen = folder && open.has(node.id);
    const row = h("div", {
      class: "node" + (node.id === activeId ? " active" : ""), style: `--depth:${depth}`, draggable: true,
      oncontextmenu: (e) => { e.preventDefault(); menu(e, actions(node)); },
      ondragstart: (e) => { e.dataTransfer.setData("wiki/node", node.id); e.dataTransfer.effectAllowed = "move"; },
    },
      folder
        ? h("button", {
            type: "button", class: "twist" + (isOpen ? " open" : ""), "aria-label": isOpen ? "Zwiń" : "Rozwiń", "aria-expanded": String(isOpen),
            onclick: () => { isOpen ? open.delete(node.id) : open.add(node.id); saveOpen(); drawTree(box, activeId); },
          }, icon("chevron"))
        : h("span", { class: "twist" }),
      h("a", { href: urlOf(node.id), draggable: false, title: node.description || node.name, "aria-current": node.id === activeId ? "page" : null },
        icon(iconOf(node)), h("span", { class: "name" }, node.name),
        (isNews(node) || (folder && !isOpen && hasNews(node))) && h("span", { class: "news", title: "Nowe zmiany, których nie widziałeś", role: "img", "aria-label": "Nowe zmiany" })),
      iconButton("more", `Działania: ${node.name}`, (e) => menu(e.currentTarget, actions(node))));
    dropTarget(row, folder ? node.id : node.parent_id);
    return isOpen ? [row, draw(node.id, depth + 1)] : row;
  });
  box.replaceChildren(...draw(null, 0).flat(Infinity));
  if (!nodes.size) box.append(h("p", { class: "hint" }, "Jeszcze nic tu nie ma. Utwórz pierwszy folder albo stronę."));
  box.scrollTop = top;
}

export function dropTarget(element, folderId) {
  const accepts = (e) => e.dataTransfer.types.includes("wiki/node") || e.dataTransfer.types.includes("Files");
  element.addEventListener("dragover", (e) => { if (accepts(e)) { e.preventDefault(); e.stopPropagation(); element.classList.add("drop"); } });
  element.addEventListener("dragleave", (e) => { if (!element.contains(e.relatedTarget)) element.classList.remove("drop"); });
  element.addEventListener("drop", (e) => {
    if (!accepts(e)) return;
    e.preventDefault(); e.stopPropagation();
    element.classList.remove("drop");
    if (e.dataTransfer.files.length) go.upload([...e.dataTransfer.files], folderId);
    else go.move(Number(e.dataTransfer.getData("wiki/node")), folderId);
  });
}
