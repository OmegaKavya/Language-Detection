// The page's model must answer as the Python does.
//   node scripts/words/check_browser.mjs MODEL.json ANSWERS.json
import { readFileSync } from "node:fs";
import { label, loadModel } from "../../web/src/words/label.js";

const [modelPath, answersPath] = process.argv.slice(2);
const model = loadModel(JSON.parse(readFileSync(modelPath, "utf8")));
let words = 0, wrong = 0, worst = 0;
for (const { tokens, answers, sure } of JSON.parse(readFileSync(answersPath, "utf8"))) {
  label(model, tokens).forEach((l, i) => {
    words += 1;
    worst = Math.max(worst, Math.abs(l.sure - sure[i]));
    if (l.answer !== answers[i]) {
      wrong += 1;
      if (wrong <= 10) console.log(tokens[i], l.answer, answers[i], l.sure, sure[i]);
    }
  });
}
console.log(JSON.stringify({ words, different: wrong, largestGap: worst }));
process.exit(wrong ? 1 : 0);
