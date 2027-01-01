// The coming changes to skollagen, from the same files as the lookup page. A change
// is a date on which one wording of a paragraph gives way to another, begins or
// ends. The two texts are compared when the reader opens the paragraph.

import { address, findChanges, lookupHash, make, paragraphDetails } from "./comparison.js";
import { dayBefore, inForce, spoken } from "./dates.js";
import { link, transitionalDetails } from "./notices.js";

const STATUTE = "2010:800";
const element = (id) => document.getElementById(id);

let statute;
let rows;
let changes;
let today;

// ---- The changes ----------------------------------------------------------

// Wordings that are in force today and begin to be applied on a later date, and
// repealed paragraphs that are applied until then. A wording that ends before it is
// applied is left out.
function appliedFrom(date) {
  const waiting = statute.notices.filter((n) => n.applies_from === date && n.in_force <= today);
  const begins = waiting.filter((n) => n.amended_by && rows.some((row) => row.chapter === n.chapter
    && row.paragraph === n.paragraph && row.amended_by === n.amended_by && inForce(row, date)));
  return { begins, ends: waiting.filter((n) => !n.amended_by) };
}

// ---- One date -------------------------------------------------------------

function actPart(act, date) {
  const { topic, used } = statute.coming.find((entry) => entry.act === act) ?? {};
  const part = make("div", make("p", make("strong", topic ?? `Lag (${act})`), topic ? `, lag (${act}).` : ".", used ? ` ${used}` : ""));
  if (statute.transitional[act]) part.append(transitionalDetails(act, statute.transitional[act], date));
  return part;
}

function linkList(items, date) {
  const list = make("p");
  items.forEach((item, i) => list.append(i ? ", " : "", link(lookupHash(statute, item, date), address(item))));
  return list;
}

function appliedPart(date, chapter) {
  const { begins, ends } = appliedFrom(date);
  const inChapter = (n) => !chapter || n.chapter === chapter;
  const nodes = [];
  const started = begins.filter(inChapter);
  if (started.length) {
    const many = started.length > 1;
    nodes.push(make("details", make("summary", `Börjar användas: ny text i ${started.length} ${many ? "paragrafer" : "paragraf"} som redan har trätt i kraft`), linkList(started, date)));
  }
  const ended = ends.filter(inChapter);
  if (ended.length) {
    nodes.push(make("details", make("summary", "Slutar användas: äldre regler som har upphävts men gällt en tid till"), linkList(ended, dayBefore(date))));
  }
  return nodes;
}

function dateSection(date, chapter) {
  const found = changes.filter((c) => c.date === date && (!chapter || c.chapter === chapter));
  const applied = appliedPart(date, chapter);
  if (found.length === 0 && applied.length === 0) return null;
  const section = make("section", make("h2", spoken(date)));
  const acts = [...new Set(found.map((c) => c.after?.amended_by).filter(Boolean))].sort((a, b) => a.localeCompare(b, "sv", { numeric: true }));
  section.append(...acts.map((act) => actPart(act, date)), ...applied);
  for (const [designation, items] of Map.groupBy(found, (c) => c.chapter)) {
    const { title } = statute.chapters.find((c) => c.designation === designation);
    section.append(make("h3", `${designation} kap. ${title}`), ...items.map((change) => paragraphDetails({ statute, today }, change)));
  }
  return section;
}

// ---- The page -------------------------------------------------------------

function show() {
  const [date, chapter] = [element("date").value, element("chapter").value];
  const dates = [...element("date").options].map((option) => option.value).filter((value) => value && (!date || value === date));
  const sections = dates.map((value) => dateSection(value, chapter)).filter(Boolean);
  element("dates").replaceChildren(...sections);
  const shown = changes.filter((c) => (!date || c.date === date) && (!chapter || c.chapter === chapter));
  const count = new Set(shown.map((c) => `${c.chapter}/${c.paragraph}`)).size;
  element("status").textContent = count
    ? `${count} ${count === 1 ? "paragraf" : "paragrafer"} ändras, tillkommer eller upphör.`
    : sections.length ? "Ingen paragraf ändras, men regler börjar användas." : "Inget är beslutat för det datumet och kapitlet.";
  element("open").hidden = element("print").hidden = count === 0;
  history.replaceState(null, "", date || chapter ? `#${date}/${chapter.replaceAll(" ", "_")}` : location.pathname);
}

function fromHash() {
  const [date = "", chapter = ""] = decodeURIComponent(location.hash.slice(1)).replaceAll("_", " ").split("/");
  element("date").value = date;
  element("chapter").value = chapter;
  for (const id of ["date", "chapter"]) if (element(id).selectedIndex < 0) element(id).value = "";
  show();
}

async function read(file) {
  const response = await fetch(`data/${file}`);
  if (!response.ok) throw new Error(`${file}: ${response.status}`);
  return response.text();
}

async function start() {
  const index = JSON.parse(await read("index.json"));
  statute = index.statutes.find((s) => s.sfs_number === STATUTE);
  rows = (await read(statute.file)).trim().split("\n").map((line) => JSON.parse(line));
  today = new Date().toLocaleDateString("sv-SE");
  changes = findChanges(rows, today);
  const waiting = statute.notices.filter((n) => n.in_force <= today && n.applies_from > today).map((n) => n.applies_from);
  const dates = [...new Set([...changes.map((c) => c.date), ...waiting])].sort();
  const chapters = statute.chapters.filter((c) => changes.some((change) => change.chapter === c.designation)
    || statute.notices.some((n) => n.chapter === c.designation && waiting.includes(n.applies_from)));
  element("date").replaceChildren(new Option("Alla datum", ""), ...dates.map((date) => new Option(spoken(date), date)));
  element("chapter").replaceChildren(new Option("Alla kapitel", ""), ...chapters.map((c) => new Option(`${c.designation} kap. ${c.title}`, c.designation)));
  element("version").textContent = `Texten hämtades den ${spoken(index.fetched)} och är konsoliderad till och med SFS ${statute.amended_through}.`;
  element("controls").addEventListener("submit", (event) => event.preventDefault());
  element("controls").addEventListener("change", show);
  element("open").addEventListener("click", () => document.querySelectorAll("details.change").forEach((details) => { details.open = true; }));
  element("print").addEventListener("click", () => print());
  addEventListener("hashchange", fromHash);
  fromHash();
}

start().catch((error) => {
  console.error(error);
  element("status").textContent = "Ändringarna kunde inte läsas in. Ladda om sidan och försök igen.";
});
