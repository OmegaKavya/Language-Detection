// Reading typed text as words, the same way for the labels and for the offer.
// scripts/words/common.py is the same thing in Python.

const NOT_WORD = /^(?:[@#].*|.*(?::\/\/|[wW]{3}\.|[\p{L}\p{N}_]\.(?:com|co|in|org|net|COM|CO|IN|ORG|NET)(?![\p{L}\p{N}_])|@).*|[^A-Za-z]*\p{Nd}.*)$/u;
const WORD = /[a-z]+(?:'[a-z]+)*/g;
// Punctuation between two letters.
const GAP = /(\p{L}[\p{M}\p{Cf}]*)([^\p{L}\p{N}\p{M}\p{Cf}][^\p{L}\p{N}]*)(?=\p{L})/gu;

function fold(token) {
  return token
    .replace(/[\u2019\u2018\u00b4`]/g, "'")
    .normalize("NFKD")
    .toLowerCase()
    .replace(/\p{M}/gu, "")
    .replace(/(.)\1\1+/gu, "$1$1");
}

/** The word inside a token, or null for a number, handle, tag or link. */
export function readToken(token) {
  if (NOT_WORD.test(token)) return null;
  const found = fold(token).match(WORD);
  return found ? found.join("") : null;
}

const letters = (part) => (part.match(/\p{L}/gu) || []).length;

/** A token cut where punctuation stands between two letters: "nahi,the" is two
 *  words. An apostrophe joins, links and handles stay whole, and so does a run
 *  of single letters such as "U.S.". A hyphen joins when either side is one
 *  letter, as in "x-ray", or when `known` has the joined spelling. */
export function pieces(token, known) {
  if (NOT_WORD.test(token)) return [token];
  const gaps = [];
  const parts = token.replace(GAP, (all, _, gap) => {
    if (/^['\u2019\u2018\u00b4`]$/.test(gap)) return all;
    gaps.push(gap);
    return `${all}\n`;
  }).split("\n");
  if (parts.length === letters(token)) return [token];
  const out = [parts[0]];
  gaps.forEach((gap, i) => {
    const before = parts[i], part = parts[i + 1];
    const joins = /^[-\u2010\u2011]$/.test(gap)
      && (letters(before) === 1 || letters(part) === 1 || known?.has(readToken(before + part)));
    if (joins) out[out.length - 1] += part;
    else out.push(part);
  });
  return out;
}

export const tokenise = (text, known) => text.split(/\s+/).filter(Boolean).flatMap((t) => pieces(t, known));

