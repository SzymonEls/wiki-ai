import {
  EditorView, EditorState, keymap, placeholder, drawSelection, lineNumbers, defaultKeymap, history, historyKeymap,
  indentWithTab, syntaxHighlighting, HighlightStyle, LanguageDescription, bracketMatching, markdown, markdownLanguage,
  markdownKeymap, languages, autocompletion, completionKeymap, tags as t,
} from "../vendor/vendor.js";
import { nodes, pathOf, fold } from "./tree.js";

const colors = HighlightStyle.define([
  { tag: t.heading, fontWeight: "600", color: "var(--ink)" },
  { tag: t.strong, fontWeight: "600" },
  { tag: t.emphasis, fontStyle: "italic" },
  { tag: [t.link, t.url], color: "var(--accent)" },
  { tag: [t.processingInstruction, t.meta, t.comment, t.contentSeparator], color: "var(--faint)" },
  { tag: [t.keyword, t.operatorKeyword, t.tagName], color: "var(--code-a)" },
  { tag: [t.string, t.monospace], color: "var(--code-b)" },
  { tag: [t.number, t.bool, t.atom, t.propertyName, t.attributeName], color: "var(--code-c)" },
]);

function linkCompletion(context) {
  const before = context.matchBefore(/\[\[[^\]\n]*/);
  if (!before) return null;
  const typed = fold(before.text.slice(2));
  const names = new Map();
  for (const n of nodes.values()) names.set(n.name, (names.get(n.name) || 0) + 1);
  return {
    from: before.from + 2,
    filter: false,
    options: [...nodes.values()].filter((n) => n.kind !== "folder" && fold(pathOf(n.id)).includes(typed)).slice(0, 12).map((n) => ({
      label: n.name, detail: pathOf(n.parent_id),
      apply: (view, _c, from, to) => {
        const closed = view.state.sliceDoc(to, to + 2) === "]]";
        const text = (names.get(n.name) > 1 ? pathOf(n.id) : n.name) + (closed ? "" : "]]");
        view.dispatch({ changes: { from, to, insert: text }, selection: { anchor: from + text.length + (closed ? 2 : 0) } });
      },
    })),
  };
}

export async function createEditor(parent, { text, name, isPage, onchange, onfiles }) {
  const setup = [
    history(), drawSelection(), bracketMatching(), EditorView.lineWrapping, syntaxHighlighting(colors),
    EditorView.contentAttributes.of({ "aria-label": "Treść", spellcheck: "true", lang: "pl" }),
    EditorView.updateListener.of((u) => u.docChanged && onchange(u.state.doc.toString())),
    EditorView.domEventHandlers({
      paste: (e) => { const files = [...e.clipboardData.files]; if (files.length) { e.preventDefault(); onfiles(files); return true; } },
      drop: (e) => { const files = [...e.dataTransfer.files]; if (files.length) { e.preventDefault(); e.stopPropagation(); onfiles(files); return true; } },
    }),
  ];
  if (isPage) {
    setup.push(markdown({ base: markdownLanguage, codeLanguages: languages }), autocompletion({ override: [linkCompletion], icons: false }),
      placeholder("Pisz w Markdown. [[ wstawia link, $ zaczyna wzór, obraz możesz wkleić."),
      keymap.of([...completionKeymap, ...markdownKeymap]));
  } else {
    setup.push(lineNumbers());
    const language = LanguageDescription.matchFilename(languages, name);
    if (language) setup.push(await language.load());
  }
  setup.push(keymap.of([...defaultKeymap, ...historyKeymap, indentWithTab]));
  return new EditorView({ parent, state: EditorState.create({ doc: text, extensions: setup }) });
}
