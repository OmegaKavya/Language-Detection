import test from "node:test";
import assert from "node:assert";
import { readFileSync } from "node:fs";
import { label, loadModel, switches } from "./label.js";
import { tokenise } from "./read.js";
import { looksMixed } from "./mixed.js";
import { SAMPLES } from "../samples.js";

const model = loadModel(JSON.parse(readFileSync(new URL("./words.json", import.meta.url), "utf8")));
const read = (text) => label(model, tokenise(text, model.index));
const answers = (text) => read(text).map((l) => l.answer).join(" ");

test("each word gets its own language, and shared words get both", () => {
  assert.strictEqual(answers("aaj ka match dekha kya tune"), "hi hi en hi hi hi");
  assert.strictEqual(answers("tussi kithe ja rahe ho"), "pa pa both both both");
  assert.strictEqual(answers("the weather is unusually warm this week"), "en en en en en en en");
});

test("one spelling is read by its neighbours", () => {
  const got = read("mujhe to pata hi nahi, the plan was to go");
  assert.strictEqual(got[1].answer, "hi");
  assert.strictEqual(got[8].answer, "en");
});

test("punctuation between letters parts two words, and an apostrophe does not", () => {
  assert.deepStrictEqual(tokenise("mujhe pata hi nahi,the plan"), ["mujhe", "pata", "hi", "nahi,", "the", "plan"]);
  assert.deepStrictEqual(tokenise(" I'm at U.S. https://a.co/x-y covid-19 "), ["I'm", "at", "U.S.", "https://a.co/x-y", "covid-19"]);
  assert.deepStrictEqual(tokenise("good.come amazon.in, hai...in"), ["good.", "come", "amazon.in,", "hai...", "in"]);
  assert.deepStrictEqual(tokenise("an e-mail on wi-fi, not nahi-the", model.index), ["an", "e-mail", "on", "wi-fi,", "not", "nahi-", "the"]);
  assert.strictEqual(answers("mujhe pata hi nahi,the plan was good"), answers("mujhe pata hi nahi, the plan was good"));
});

test("I'm, I'll, I've and I'd are English, not names", () => {
  assert.strictEqual(answers("yes I'm sure I'll go and I've said I'd wait"), Array(10).fill("en").join(" "));
});

test("people are names whatever their name ends in, and nationalities are not", () => {
  assert.strictEqual(answers("we met Manish and Harish and Brian on Sunday with a Danish friend"), "en en name en name en name en en en en en en");
});

test("numbers, handles, links and other scripts are never given a language", () => {
  assert.strictEqual(answers("12 @you #tag https://a.co/x पानी !!"), "name name name name name name");
  assert.deepStrictEqual(label(model, []), []);
});

test("a switch is counted between languages, not at shared words or names", () => {
  const as = (list) => switches(list.map((answer) => ({ answer })));
  assert.deepStrictEqual(as(["hi", "both", "name", "hi"]), []);
  assert.deepStrictEqual(as(["both", "hi", "both", "en"]), [{ at: 3, after: 1, from: "hi", to: "en" }]);
});

test("the word view is offered for mixed text and for none of the seventeen samples", () => {
  for (const text of ["kya kar raha hai bhai", "mainu nahi pata yaar", "khana kha liya kya", "bro kal ka plan kya hai",
    "bhaiii kyaaa kar rahaaa haiii", "kyā kar rahā hai",
    "Meri behen ka birthday hai Sunday ko, usko kya gift du?"]) {
    assert.ok(looksMixed(text), text);
  }
  for (const { language, text } of SAMPLES) assert.ok(!looksMixed(text), language);
  // Words of other languages, English words, names and brands do not bring it up.
  for (const text of ["El mar es azul", "kar yağıyor", "ik kom je haal", "",
    "Mila and Lena went home", "Evan is a yoga guru", "Raja sank the putt", "Karan uses MATLAB",
    "Diya and Khushi met Mr Sharma", "Jana made us hum", "Apa kabar? Saya mau makan nasi"]) assert.ok(!looksMixed(text), text);
});
