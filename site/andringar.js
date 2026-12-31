// The coming changes to skollagen, from the same files as the lookup page. A change
// is a date on which one wording of a paragraph gives way to another, begins or
// ends. The two texts are compared when the reader opens the paragraph.

import { capital, dayBefore, inForce, period, spoken, vacated } from "./dates.js";
import { link, noticeParts, transitionalDetails } from "./notices.js";
import { BREAK, compare, render, splitAct, tokens } from "./text.js";

const STATUTE = "2010:800";
const element = (id) => document.getElementById(id);

let statute;
let rows;
let changes;
let today;

function make(tag, ...children) {
  const node = document.createElement(tag);
  node.append(...children);
  return node;
}

const address = ({ chapter, paragraph }) => `${chapter} kap.${paragraph ? `\u00a0${paragraph}\u00a0§` : ""}`;
const lookupHash = ({ chapter, paragraph }, date) => `./#${[STATUTE, chapter, paragraph, date].map((part) => part.replaceAll(" ", "_")).join("/")}`;
const noticeOf = ({ chapter, paragraph }, act) => statute.notices.find((n) => n.chapter === chapter && n.paragraph === paragraph && n.amended_by === act);

// ---- The changes ----------------------------------------------------------

function findChanges() {
  const paragraphs = Map.groupBy(rows.filter((row) => !vacated(row)), (row) => `${row.chapter}/${row.paragraph}`);
  return [...paragraphs.values()].flatMap((wordings) => {
    const dates = new Set(wordings.flatMap((row) => [row.valid_from, row.valid_to]).filter((date) => date > today));
    return [...dates].map((date) => {
      const before = wordings.find((row) => row.valid_to === date);
      const after = wordings.find((row) => row.valid_from === date);
      const { chapter, paragraph } = after ?? before;
      return { date, chapter, paragraph, before, after };
    });
  });
}

function kind({ before, after }) {
  if (before && after) return "ändras";
  if (after) return "ny";
  return before.renumbered_to ? `får beteckningen ${before.renumbered_to}` : "upphör";
}

// Wordings that are in force today and begin to be applied on a later date, and
// repealed paragraphs that are applied until then. A wording that ends before it is
// applied is left out.
function appliedFrom(date) {
  const waiting = statute.notices.filter((n) => n.applies_from === date && n.in_force <= today);
  const begins = waiting.filter((n) => n.amended_by && rows.some((row) => row.chapter === n.chapter
    && row.paragraph === n.paragraph && row.amended_by === n.amended_by && inForce(row, date)));
  return { begins, ends: waiting.filter((n) => !n.amended_by) };
}

// ---- One paragraph --------------------------------------------------------

function wordingColumn(row, change, steps, tags) {
  const column = make("div", make("h4", capital(period(row))));
  const notice = noticeOf(change, row.amended_by);
  if (notice) {
    const box = make("p", ...noticeParts(notice, row, notice.in_force > today));
    box.className = "notice";
    column.append(box);
  }
  if (row.heading) column.append(make("h5", row.heading));
  const text = make("div");
  text.className = "text";
  render(text, steps, tags, `${row.paragraph} §`, splitAct(row.text).act);
  column.append(text);
  return column;
}

function fill(details, change) {
  const { before, after, date } = change;
  const pair = make("div");
  pair.className = "pair";
  if (before && after) {
    const steps = compare(tokens(before), tokens(after));
    const words = steps.filter(([type, word]) => type !== "gone" && word !== BREAK);
    const mostlyNew = words.filter(([type]) => type === "new").length > words.length / 2;
    pair.append(
      wordingColumn(before, change, steps.filter(([type]) => type !== "new"), mostlyNew ? {} : { gone: "ins" }),
      wordingColumn(after, change, steps.filter(([type]) => type !== "gone"), mostlyNew ? {} : { new: "ins" }),
    );
    details.append(pair);
    if (mostlyNew) details.append(make("p", "Ord som skiljer texterna åt brukar vara markerade. Här är mer än hälften av orden nya, så inget är markerat."));
    else if (steps.every(([type]) => type === "same")) details.append(make("p", "Orden är desamma i de två lydelserna."));
  } else {
    const row = after ?? before;
    pair.append(wordingColumn(row, change, tokens(row).map((word) => ["same", word]), {}));
    const notice = after ? null : noticeOf(change, null);
    if (notice) {
      const box = make("p", ...noticeParts(notice, null, true));
      box.className = "notice";
      details.append(box);
    }
    details.append(pair);
  }
  const day = after ? date : dayBefore(date);
  details.append(make("p", link(lookupHash(change, day), `Visa hur paragrafen lyder den ${spoken(day)}`)));
}

function paragraphDetails(change) {
  const { before, after } = change;
  const type = make("span", kind(change));
  type.className = "kind";
  const details = make("details", make("summary", make("b", address(change)), ` ${(after ?? before).heading ?? ""} `, type));
  details.className = "change";
  details.addEventListener("toggle", () => {
    if (details.open && details.childElementCount === 1) fill(details, change);
  });
  return details;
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
  items.forEach((item, i) => list.append(i ? ", " : "", link(lookupHash(item, date), address(item))));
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
    section.append(make("h3", `${designation} kap. ${title}`), ...items.map(paragraphDetails));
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
  changes = findChanges();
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
