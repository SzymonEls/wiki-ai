// Różnica wierszami. Wspólny początek i koniec odpadają przed właściwym porównaniem.
export function diffLines(before, after) {
  const a = before.split("\n"), b = after.split("\n");
  let start = 0, end = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;
  while (end < a.length - start && end < b.length - start && a[a.length - 1 - end] === b[b.length - 1 - end]) end++;
  const x = a.slice(start, a.length - end), y = b.slice(start, b.length - end);
  const out = a.slice(0, start).map((line) => [" ", line]);
  if (x.length * y.length > 4e6) out.push(...x.map((l) => ["-", l]), ...y.map((l) => ["+", l]));
  else {
    const table = Array.from({ length: x.length + 1 }, () => new Uint32Array(y.length + 1));
    for (let i = x.length - 1; i >= 0; i--)
      for (let j = y.length - 1; j >= 0; j--)
        table[i][j] = x[i] === y[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1]);
    let i = 0, j = 0;
    while (i < x.length || j < y.length) {
      if (i < x.length && j < y.length && x[i] === y[j]) { out.push([" ", x[i]]); i++; j++; }
      else if (i < x.length && (j === y.length || table[i + 1][j] >= table[i][j + 1])) out.push(["-", x[i++]]);
      else out.push(["+", y[j++]]);
    }
  }
  return out.concat(a.slice(a.length - end).map((line) => [" ", line]));
}

// Zostają zmiany i trzy wiersze wokół nich; null oznacza pominięty fragment.
export function condense(lines, around = 3) {
  const keep = new Set();
  lines.forEach(([kind], i) => { if (kind !== " ") for (let k = i - around; k <= i + around; k++) keep.add(k); });
  const out = [];
  lines.forEach((line, i) => { if (keep.has(i)) out.push(line); else if (out.length ? out.at(-1) : true) out.push(null); });
  return out;
}
