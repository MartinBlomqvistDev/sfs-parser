// The rules on support for pupils before and after 1 July 2028: a summary of the old
// and the new rule next to each other, and below it the paragraphs with both texts.

import { findChanges, make, paragraphDetails } from "./comparison.js";
import { dayBefore, spoken } from "./dates.js";

const element = (id) => document.getElementById(id);

async function read(file) {
  const response = await fetch(`data/${file}`);
  if (!response.ok) throw new Error(`${file}: ${response.status}`);
  return response.text();
}

function ruleSection(rule, date, changeAt, context) {
  const pair = make("div",
    make("div", make("h3", `Till och med ${spoken(dayBefore(date))}`), make("p", rule.old)),
    make("div", make("h3", `Från och med ${spoken(date)}`), make("p", rule.new)));
  pair.className = "pair";
  const section = make("section", make("h2", rule.heading), pair);
  if (rule.notes.length) section.append(make("h3", "Bra att veta"), ...rule.notes.map((note) => make("p", note)));
  section.append(...rule.paragraphs.map((key) => paragraphDetails(context, changeAt.get(key))));
  return section;
}

async function start() {
  const [index, support] = (await Promise.all([read("index.json"), read("support.json")])).map((text) => JSON.parse(text));
  const { date, rules } = support;
  element("version").textContent = `Lagtexten hämtades den ${spoken(index.fetched)}.`;
  if (rules.length === 0) {
    element("lead").textContent = `Den ${spoken(date)} fick skollagen nya regler om stöd till elever. Jämförelsen med de äldre reglerna visas inte längre, eftersom riksdagens text bara innehåller de nya.`;
    element("about").hidden = true;
    return;
  }
  const statute = index.statutes.find((s) => s.sfs_number === support.statute);
  const rows = (await read(statute.file)).trim().split("\n").map((line) => JSON.parse(line));
  const changeAt = new Map(findChanges(rows, dayBefore(date))
    .filter((change) => change.date === date)
    .map((change) => [`${change.chapter}:${change.paragraph}`, change]));
  const context = { statute, today: new Date().toLocaleDateString("sv-SE") };
  element("rules").replaceChildren(...rules.map((rule) => ruleSection(rule, date, changeAt, context)));
  element("open").addEventListener("click", () => document.querySelectorAll("details.change").forEach((details) => { details.open = true; }));
  element("print").addEventListener("click", () => print());
  element("hint").hidden = element("open").hidden = element("print").hidden = false;
}

start().catch((error) => {
  console.error(error);
  element("status").textContent = "Jämförelsen kunde inte läsas in. Ladda om sidan och försök igen.";
});
