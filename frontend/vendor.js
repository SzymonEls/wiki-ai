// Wszystko z npm, czego używa interfejs, w jednym pliku. Budowanie: npm run build.
export { EditorView, keymap, placeholder, drawSelection, lineNumbers, highlightActiveLine } from "@codemirror/view";
export { EditorState, Compartment } from "@codemirror/state";
export { defaultKeymap, history, historyKeymap, indentWithTab } from "@codemirror/commands";
export { syntaxHighlighting, HighlightStyle, LanguageDescription, bracketMatching } from "@codemirror/language";
export { markdown, markdownLanguage, markdownKeymap } from "@codemirror/lang-markdown";
export { languages } from "@codemirror/language-data";
export { autocompletion, completionKeymap } from "@codemirror/autocomplete";
export { tags } from "@lezer/highlight";
export { default as MarkdownIt } from "markdown-it";
export { default as katexPlugin } from "@vscode/markdown-it-katex";
export { default as hljs } from "highlight.js/lib/common";
export { default as DOMPurify } from "dompurify";
