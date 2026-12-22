// Markdown → HTML: wzory, kod, [[linki]] i obrazy z tego samego folderu.
import { MarkdownIt, katexPlugin, hljs, DOMPurify } from "../vendor/vendor.js";
import { resolve, urlOf, byPath, pathOf } from "./tree.js";

const escape = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

export function highlight(code, language) {
  if (language && hljs.getLanguage(language)) return hljs.highlight(code, { language }).value;
  return escape(code);
}

const md = new MarkdownIt({ html: false, linkify: true, highlight });
md.use(katexPlugin.default || katexPlugin, { output: "html", throwOnError: false });

md.inline.ruler.before("link", "wikilink", (state, silent) => {
  const match = /^\[\[([^[\]|#]+)(#[^[\]|]*)?(?:\|([^[\]]*))?\]\]/.exec(state.src.slice(state.pos));
  if (!match) return false;
  if (!silent) {
    const target = resolve(match[1], state.env.folder);
    const open = state.push("link_open", "a", 1);
    if (target) open.attrs = [["href", urlOf(target.id) + (match[2] ? "#" + slug(match[2]) : "")], ["class", "wiki"]];
    else open.attrs = [["href", "#"], ["class", "wiki missing"], ["data-create", match[1].trim()], ["title", "Nie ma takiej strony – kliknij, żeby utworzyć"]];
    state.push("text", "", 0).content = match[3] || match[1].trim();
    state.push("link_close", "a", -1);
  }
  state.pos += match[0].length;
  return true;
});

md.renderer.rules.image = (tokens, index, options, env, self) => {
  const token = tokens[index], source = token.attrGet("src");
  if (!/^[a-z]+:|^\//i.test(source)) {
    const base = env.folder ? pathOf(env.folder) + "/" : "";
    let name = source;
    try { name = decodeURIComponent(source); } catch { /* zostaje jak jest */ }
    const node = byPath(base + name) || byPath(name) || resolve(name, env.folder);
    if (node) token.attrSet("src", `/api/node/${node.id}/raw`);
  }
  token.attrSet("loading", "lazy");
  token.attrSet("alt", self.renderInlineAsText(token.children, options, env));
  return self.renderToken(tokens, index, options);
};

const slug = (text) => "s-" + text.replace(/^#/, "").trim().toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-");

export function renderInto(box, source, folder) {
  box.innerHTML = DOMPurify.sanitize(md.render(source, { folder }), { ADD_ATTR: ["target", "data-create"] });
  const used = new Set();
  for (const heading of box.querySelectorAll("h1,h2,h3,h4")) {
    let id = slug(heading.textContent), n = 2;
    while (used.has(id)) id = `${slug(heading.textContent)}-${n++}`;
    used.add(id);
    heading.id = id;
  }
  for (const link of box.querySelectorAll("a[href^=http]")) { link.target = "_blank"; link.rel = "noreferrer"; }
  for (const item of box.querySelectorAll("li")) {
    const first = item.firstElementChild?.nodeName === "P" && !item.firstChild.data?.trim() ? item.firstElementChild.firstChild : item.firstChild;
    const match = first?.nodeType === 3 && /^\[([ xX])\]\s+/.exec(first.data);
    if (match) {
      first.data = first.data.slice(match[0].length);
      const mark = document.createElement("input");
      Object.assign(mark, { type: "checkbox", disabled: true, checked: match[1] !== " " });
      first.before(mark, " ");
      item.classList.add("task");
    }
  }
  for (const table of box.querySelectorAll("table")) {
    const wrap = document.createElement("div");
    wrap.className = "scroll";
    table.replaceWith(wrap);
    wrap.append(table);
  }
  for (const pre of box.querySelectorAll("pre")) {
    const copy = document.createElement("button");
    copy.type = "button"; copy.className = "copy"; copy.textContent = "Kopiuj";
    pre.append(copy);
  }
}
