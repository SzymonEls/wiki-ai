// Strona główna, zmiany, historia, kosz i dostęp.
import { api } from "./api.js";
import { h, icon, iconOf, button, toast, confirmBox, ago, size, author, copy } from "./ui.js";
import { nodes, childrenOf, pathOf, urlOf, dropTarget } from "./tree.js";
import { topbar, table, addButtons, crumbs } from "./node.js";
import { diffLines, condense } from "./diff.js";
import { go, refresh } from "./app.js";

const frame = (main, title, tools, ...content) => {
  document.title = `${title} – Wiki`;
  main.replaceChildren(topbar(h("span"), tools), h("div", { class: "layout wide" }, h("article", {}, h("h1", { class: "title" }, title), content)));
};

const feed = (rows) => h("div", { class: "table" }, rows.map((r) => h("a", { class: "item", href: `/widok/historia?id=${r.id}&v=${r.number}` },
  icon(iconOf(nodes.get(r.id) || r)), h("span", { class: "text" }, h("span", { class: "name" }, r.name), h("span", { class: "note" }, r.path.split("/").slice(0, -1).join(" / "))),
  h("span", { class: "meta" }, author(r.author), " ", ago(r.at)))));

export async function home(main) {
  const all = await api("GET", "/api/changes?limit=60");
  const changes = all.filter((c, i) => all.findIndex((x) => x.id === c.id) === i).slice(0, 8); // każda strona raz
  document.title = "Wiki";
  const rows = childrenOf(null);
  main.replaceChildren(topbar(h("span"), addButtons(null)), h("div", { class: "layout wide" }, h("article", {},
    h("h1", { class: "title" }, "Wiki"),
    rows.length ? table(rows) : h("p", { class: "hint" }, "Zacznij od folderu, np. Mac, Serwer albo Studia. Resztę może dopisywać Claude, gdy dodasz mu dostęp."),
    changes.length > 0 && [h("h2", { class: "sub" }, "Ostatnie zmiany"), feed(changes)])));
  dropTarget(main.querySelector(".layout"), null);
}

export async function changes(main) {
  const rows = await api("GET", "/api/changes?limit=150");
  frame(main, "Zmiany", [], rows.length ? feed(rows) : h("p", { class: "hint" }, "Nie było jeszcze żadnych zmian."));
}

export async function historyView(main, params) {
  const id = Number(params.get("id")), node = nodes.get(id);
  const versions = await api("GET", `/api/node/${id}/versions`);
  const chosen = Number(params.get("v")) || versions[0]?.number;
  const at = versions.findIndex((v) => v.number === chosen);
  if (!node || at < 0) throw new Error("Nie ma takiej wersji.");
  const older = versions[at + 1];
  const [now, before] = await Promise.all([api("GET", `/api/node/${id}/versions/${chosen}`), older ? api("GET", `/api/node/${id}/versions/${older.number}`) : { text: "" }]);
  document.title = `Historia: ${node.name} – Wiki`;
  let body;
  if (now.text == null) body = h("p", { class: "hint" }, `Plik binarny, ${size(versions[at].size)}. `, h("a", { href: `/api/node/${id}/raw?v=${chosen}&download` }, "Pobierz tę wersję"));
  else {
    const lines = older ? condense(diffLines(before.text ?? "", now.text)) : now.text.split("\n").map((l) => ["+", l]);
    body = h("div", { class: "diff" }, lines.map((l) => l ? h("div", { class: l[0] === "+" ? "add" : l[0] === "-" ? "del" : "" }, h("span", { class: "sign" }, l[0]), l[1] || " ") : h("div", { class: "skip" }, "⋯")));
  }
  const restore = async () => {
    await api("POST", `/api/node/${id}/versions/${chosen}/restore`);
    toast(`Przywrócono wersję ${chosen}`);
    await refresh();
    go(urlOf(id));
  };
  main.replaceChildren(
    topbar(crumbs(id), h("a", { class: "button", href: urlOf(id) }, "Wróć do treści"), at > 0 && button("Przywróć tę wersję", () => restore().catch((e) => toast(e.message)), "primary")),
    h("div", { class: "layout" },
      h("article", {}, h("h1", { class: "title" }, node.name),
        h("p", { class: "lead" }, `Wersja ${chosen}, `, author(now.author), `, ${ago(now.created_at)}. `, older ? `Porównanie z wersją ${older.number}.` : "Pierwsza wersja."), body),
      h("aside", { class: "rail" }, h("section", {}, h("h2", {}, "Wersje"), h("ul", { class: "versions" }, versions.map((v) =>
        h("li", {}, h("a", { href: `/widok/historia?id=${id}&v=${v.number}`, "aria-current": v.number === chosen ? "true" : null }, h("b", {}, v.number), h("span", {}, author(v.author), h("br"), ago(v.created_at))))))))));
}

export async function trashView(main) {
  const rows = await api("GET", "/api/trash");
  const act = async (method, url, message) => { try { await api(method, url); toast(message); await refresh(); trashView(main); } catch (e) { toast(e.message); } };
  frame(main, "Kosz", [], rows.length ? h("div", { class: "table" }, rows.map((r) => h("div", { class: "item" }, icon(iconOf(r)),
    h("span", { class: "text" }, h("span", { class: "name" }, r.name), h("span", { class: "note" }, `${r.path} · usunięto ${ago(r.trashed_at)}`)),
    h("span", { class: "row" }, button("Przywróć", () => act("POST", `/api/trash/${r.id}/restore`, `Przywrócono „${r.name}”`)),
      button("Usuń trwale", async () => {
        if (await confirmBox(`Usunąć trwale „${r.name}”?`, "Zniknie razem z zawartością i całą historią. Tego nie da się cofnąć.", "Usuń trwale")) act("DELETE", `/api/trash/${r.id}`, "Usunięto trwale");
      }, "red")))))
    : h("p", { class: "hint" }, "Kosz jest pusty."));
}

export async function access(main) {
  const rows = await api("GET", "/api/tokens");
  const name = h("input", { id: "t-name", placeholder: "np. Claude Code", required: true, autocomplete: "off" });
  const folders = [...nodes.values()].filter((n) => n.kind === "folder").map((n) => [n.id, pathOf(n.id)]).sort((a, b) => a[1].localeCompare(b[1], "pl"));
  const scope = h("select", { id: "t-scope" }, h("option", { value: "" }, "Cała wiki"), folders.map(([id, path]) => h("option", { value: String(id) }, path)));
  const write = h("select", { id: "t-write" }, h("option", { value: "1" }, "Odczyt i zapis"), h("option", { value: "" }, "Tylko odczyt"));
  const result = h("div");
  const form = h("form", { class: "grid", onsubmit: async (e) => {
    e.preventDefault();
    try {
      const { secret, base } = await api("POST", "/api/tokens", { name: name.value, scope_id: scope.value ? Number(scope.value) : null, can_write: Boolean(write.value) });
      const line = (label, text) => h("div", { class: "secret" }, h("span", {}, label), h("code", {}, text), button("Kopiuj", () => copy(text)));
      await access(main);
      main.querySelector(".result").replaceChildren(h("div", { class: "created" },
        h("p", {}, h("b", {}, "Dostęp gotowy. "), "Skopiuj to, czego potrzebujesz, bo sekretu nie da się wyświetlić drugi raz."),
        line("Konektor claude.ai", `${base}/mcp/${secret}`),
        line("Claude Code", `claude mcp add --scope user --transport http wiki ${base}/mcp --header "Authorization: Bearer ${secret}"`),
        line("Skrypty (WIKI_TOKEN)", secret)));
    } catch (error) { toast(error.message); }
  } }, h("label", { for: "t-name" }, "Nazwa", name), h("label", { for: "t-scope" }, "Co widzi", scope), h("label", { for: "t-write" }, "Uprawnienia", write), h("button", { class: "primary" }, "Utwórz dostęp"));
  result.className = "result";
  frame(main, "Dostęp", [],
    h("p", { class: "lead" }, "Każdy Claude i każdy skrypt dostaje własny dostęp. Jego nazwa pojawia się potem w historii zmian."),
    form, result,
    rows.length > 0 && h("div", { class: "table" }, rows.map((r) => h("div", { class: "item" }, icon("key"),
      h("span", { class: "text" }, h("span", { class: "name" }, r.name), h("span", { class: "note" }, `${r.scope || "Cała wiki"} · ${r.can_write ? "odczyt i zapis" : "tylko odczyt"} · ${r.last_used_at ? "ostatnio " + ago(r.last_used_at) : "jeszcze nieużyty"}`)),
      button("Odbierz", async () => {
        if (await confirmBox(`Odebrać dostęp „${r.name}”?`, "Przestanie działać od razu. Zapisane przez niego treści zostaną.", "Odbierz")) { await api("DELETE", `/api/tokens/${r.id}`); access(main); }
      }, "red")))));
}
