import { cpSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
const out = "../wiki/static/vendor/";
mkdirSync(out + "fonts", { recursive: true });
let css = readFileSync("node_modules/katex/dist/katex.min.css", "utf8");
css = css.replace(/,url\([^)]*\.(woff|ttf)\) format\("[a-z]+"\)/g, "");
writeFileSync(out + "katex.css", css);
for (const m of css.matchAll(/url\(fonts\/([^)]+)\)/g))
  cpSync("node_modules/katex/dist/fonts/" + m[1], out + "fonts/" + m[1]);
const ranges = {
  latin: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
  "latin-ext": "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+1E00-1E9F,U+1EF2-1EFF,U+20A0-20AB,U+20AD-20C0",
};
let fonts = "";
for (const [family, file, weights] of [
  ["IBM Plex Sans", "ibm-plex-sans", [["400", "normal"], ["400", "italic"], ["500", "normal"], ["600", "normal"]]],
  ["IBM Plex Mono", "ibm-plex-mono", [["400", "normal"], ["500", "normal"]]],
]) for (const [w, s] of weights) for (const [sub, range] of Object.entries(ranges)) {
  const name = `${file}-${sub}-${w}-${s}.woff2`;
  cpSync(`node_modules/@fontsource/${file}/files/${name}`, out + "fonts/" + name);
  fonts += `@font-face{font-family:"${family}";font-style:${s};font-weight:${w};font-display:swap;src:url(fonts/${name}) format("woff2");unicode-range:${range}}\n`;
}
writeFileSync(out + "fonts.css", fonts);
