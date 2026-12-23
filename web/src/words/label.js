// Which language each word is in: Hindi, Punjabi or English, typed in English
// letters.
//
// Evidence for a word is how often its spelling was seen in each language,
// plus what its letters look like. A forward and a backward pass over the
// sentence then let neighbours settle the words that could go either way.
// scripts/words/model.py is the same thing in Python, and
// scripts/words/check_browser.mjs holds the two together.

export const LANGS = ["hi", "pa", "en"];

const NOT_WORD = /^(?:[@#].*|.*(?::\/\/|www\.|\.com|\.co(?![\p{L}\p{N}_])|@).*|[^A-Za-z]*\p{Nd}.*)$/u;
const WORD = /[a-z]+(?:'[a-z]+)*/g;

function fold(token) {
  return token
    .replace(/[\u2019\u2018\u00b4`]/g, "'")
    .normalize("NFKD")
    .toLowerCase()
    .replace(/\p{M}/gu, "")
    .replace(/(.)\1\1+/gu, "$1$1");
}

// Punctuation between two letters.
const GAP = /(\p{L}[\p{M}\p{Cf}]*)([^\p{L}\p{N}\p{M}\p{Cf}][^\p{L}\p{N}]*)(?=\p{L})/gu;

/** A token cut where punctuation stands between two letters: "nahi,the" is two
 *  words. An apostrophe joins, links and handles stay whole, and so does a run
 *  of single letters such as "U.S.". */
export function pieces(token) {
  if (NOT_WORD.test(token)) return [token];
  const cut = token.replace(GAP, (all, _, gap) => (/^['\u2019\u2018\u00b4`]$/.test(gap) ? all : `${all}\n`)).split("\n");
  return cut.length === (token.match(/\p{L}/gu) || []).length ? [token] : cut;
}

export const tokenise = (text) => text.split(/\s+/).filter(Boolean).flatMap(pieces);

/** The word inside a token, or null for a number, handle, tag or link. */
export function readToken(token) {
  if (NOT_WORD.test(token)) return null;
  const found = fold(token).match(WORD);
  return found ? found.join("") : null;
}

function bytes(base64) {
  const binary = atob(base64);
  const out = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) out[i] = binary.charCodeAt(i);
  return out;
}

export function loadModel(raw) {
  const words = raw.words.split(" ");
  const pick = (list) => new Set(list.split(" ").filter(Boolean).map((i) => words[Number(i)]));
  return {
    s: raw.settings,
    words,
    index: new Map(words.map((w, i) => [w, i])),
    counts: Float64Array.from(bytes(raw.counts), (q) => Math.max(0, Math.exp(q / 11 - 5) - 0.01)),
    shared: pick(raw.shared),
    names: pick(raw.names),
    capital: pick(raw.capital),
    grams: new Map(raw.grams.split(" ").map((g, i) => [g, i])),
    weights: Float64Array.from(new Int8Array(bytes(raw.weights).buffer), (w) => w * raw.step),
    bias: raw.bias,
  };
}

function find(model, word) {
  const at = model.index.get(word);
  if (at !== undefined) return at;
  return model.index.get(word.replace(/(.)\1+/g, "$1"));
}

function letters(model, word) {
  const w = `^${word}$`;
  const score = [...model.bias];
  const seen = new Set();
  for (let n = 1; n <= 5; n += 1) {
    for (let i = 0; i + n <= w.length; i += 1) {
      const g = w.slice(i, i + n);
      if (seen.has(g)) continue;
      seen.add(g);
      const at = model.grams.get(g);
      if (at === undefined) continue;
      for (let k = 0; k < 3; k += 1) score[k] += model.weights[3 * at + k];
    }
  }
  const top = Math.max(...score);
  return normal(score.map((v) => Math.exp(v - top)));
}

function normal(v) {
  const sum = v[0] + v[1] + v[2];
  return [v[0] / sum, v[1] / sum, v[2] / sum];
}

const times = (a, b) => [a[0] * b[0], a[1] * b[1], a[2] * b[2]];

/** One { answer, sure, by, seen } per token. `by` is [Hindi, Punjabi, English]. */
export function label(model, tokens) {
  const { s } = model;
  const words = tokens.map(readToken);
  const out = tokens.map(() => ({ answer: "name", sure: 1, by: null, word: null }));
  const places = words.flatMap((w, i) => (w ? [i] : []));
  if (!places.length) return out;

  const evidence = places.map((i) => {
    const at = find(model, words[i]);
    const shape = letters(model, words[i]);
    return normal(shape.map((v, k) => (at === undefined ? 0 : model.counts[3 * at + k]) + s.alpha * v));
  });
  const { sideways: side, to_english: to, from_english: from } = s;
  const turn = [[1 - side - to, side, to], [side, 1 - side - to, to], [from, from, 1 - 2 * from]];

  const forward = [];
  evidence.forEach((e, t) => {
    const before = forward[t - 1];
    const reach = before
      ? [0, 1, 2].map((k) => before[0] * turn[0][k] + before[1] * turn[1][k] + before[2] * turn[2][k])
      : [1, 1, 1];
    forward.push(normal(times(reach, e)));
  });

  const big = tokens.map((t) => /^\p{Lu}/u.test(t) && !/^.\p{Lu}/u.test(t));
  const mostlySmall = 2 * big.filter(Boolean).length <= tokens.length;
  let back = [1, 1, 1];
  for (let t = places.length - 1; t >= 0; t -= 1) {
    const i = places[t];
    const by = normal(times(forward[t], back));
    const next = times(evidence[t], back);
    back = normal(turn.map((row) => row[0] * next[0] + row[1] * next[1] + row[2] * next[2]));
    const raised = big[i] && mostlySmall && i > 0 && !".!?:".includes(tokens[i - 1].slice(-1));
    out[i] = { ...decide(model, words[i], by, raised), by, word: words[i], known: find(model, words[i]) !== undefined };
  }
  return out;
}

function decide(model, word, by, raised) {
  const at = find(model, word);
  if (at !== undefined) {
    const listed = model.words[at];
    if (model.names.has(listed) || (raised && model.capital.has(listed))) return { answer: "name", sure: 1 };
    if (model.shared.has(listed) && by[0] + by[1] > 0.5) return { answer: "both", sure: by[0] + by[1] };
  }
  const top = by.indexOf(Math.max(...by));
  return { answer: by[top] < model.s.unsure ? "unsure" : LANGS[top], sure: by[top] };
}

/** Where the language changes: { at, from, to }, `at` being the first word after. */
export function switches(labels) {
  const out = [];
  let last = null;
  labels.forEach((l, i) => {
    if (!LANGS.includes(l.answer)) return;
    if (last !== null && labels[last].answer !== l.answer) {
      out.push({ at: i, after: last, from: labels[last].answer, to: l.answer });
    }
    last = i;
  });
  return out;
}
