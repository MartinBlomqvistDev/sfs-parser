// The demo site's behaviour. It reads the files written by `sfs-parser export`,
// one row per wording, and answers in the browser: which wording applies on a
// date, what the others say, which words differ and whether the wording is applied
// yet. Nothing is sent anywhere.

const DAY = 86_400_000;
const START = { statute: "2010:800", chapter: "5", paragraph: "12" };

const element = (id) => document.getElementById(id);
const toDays = (iso) => Date.parse(`${iso}T00:00:00Z`) / DAY;
const toIso = (days) => new Date(days * DAY).toISOString().slice(0, 10);
const longDate = new Intl.DateTimeFormat("sv-SE", { dateStyle: "long", timeZone: "UTC" });
const spoken = (iso) => longDate.format(new Date(`${iso}T00:00:00Z`)).replaceAll(" ", "\u00a0");
const dayBefore = (iso) => toIso(toDays(iso) - 1);

let index;
const rowsByStatute = new Map();
const state = { statute: "", chapter: "", paragraph: "", date: "", other: null };

// ---- The data -------------------------------------------------------------

async function loadRows(statute) {
  if (!rowsByStatute.has(statute.sfs_number)) {
    const response = await fetch(`data/${statute.file}`);
    if (!response.ok) throw new Error(`${statute.file}: ${response.status}`);
    const lines = (await response.text()).trim().split("\n");
    rowsByStatute.set(statute.sfs_number, lines.map((line) => JSON.parse(line)));
  }
  return rowsByStatute.get(statute.sfs_number);
}

const currentStatute = () => index.statutes.find((s) => s.sfs_number === state.statute);
const chapterRows = () => rowsByStatute.get(state.statute).filter((r) => r.chapter === state.chapter);
const wordings = () => chapterRows().filter((r) => r.paragraph === state.paragraph);

// valid_to is the first day a wording no longer applies, so the interval is
// half-open. ISO dates compare correctly as text.
const vacated = (row) => Boolean(row.repealed_by || row.renumbered_by);

function inForce(row, date) {
  if (vacated(row) || row.valid_from_undetermined) return false;
  return (!row.valid_from || row.valid_from <= date) && (!row.valid_to || date < row.valid_to);
}

// Most wordings have no first day in the text, but an act cannot apply before the
// year in its own number.
const issuedLater = (row, date) => date.slice(0, 4) < (row.amended_by ?? row.sfs_number).split(":")[0];

// ---- The text -------------------------------------------------------------

// The source breaks lines at about 65 characters. Lines are joined with a space,
// except where a word or a range was split at a hyphen.
function joinLines(block) {
  return block.split("\n").map((line) => line.trim()).reduce((text, line) => {
    if (!text.endsWith("-")) return `${text} ${line}`;
    if (/^(och|eller|samt|respektive|till)\b/.test(line)) return `${text} ${line}`;
    if (/^\d/.test(line) || /(^|[\s(])[A-ZÅÄÖ][a-zåäö]?-$/.test(text)) return text + line;
    return text.slice(0, -1) + line;
  });
}

const paragraphsOf = (text) => text.split(/\n\s*\n/).map(joinLines);

// The act printed last, 'Lag (2026:1242).', is a source note and differs between
// any two wordings, so it is kept out of the comparison.
function splitAct(text) {
  const match = text.match(/^([\s\S]*?)\s*((?:Lag|Förordning) \(\d{4}:\d+\)\.)$/);
  return match ? { body: match[1], act: match[2] } : { body: text, act: "" };
}

const BREAK = "\n";
// The words of a wording, without its designation and closing act.
function tokens(row) {
  const body = splitAct(row.text).body.slice(`${row.paragraph} §`.length).trim();
  const blocks = paragraphsOf(body);
  return blocks.flatMap((block, i) => (i ? [BREAK, ...block.split(/\s+/)] : block.split(/\s+/)));
}

// Longest common subsequence over words, after trimming what the ends share.
function compare(before, after) {
  let head = 0;
  while (head < before.length && head < after.length && before[head] === after[head]) head++;
  let tail = 0;
  while (tail < before.length - head && tail < after.length - head
    && before[before.length - 1 - tail] === after[after.length - 1 - tail]) tail++;
  const a = before.slice(head, before.length - tail);
  const b = after.slice(head, after.length - tail);
  const length = Array.from({ length: a.length + 1 }, () => new Uint32Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      length[i][j] = a[i] === b[j] ? length[i + 1][j + 1] + 1 : Math.max(length[i + 1][j], length[i][j + 1]);
    }
  }
  const steps = before.slice(0, head).map((word) => ["same", word]);
  let i = 0;
  let j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { steps.push(["same", a[i]]); i++; j++; }
    else if (j >= b.length || (i < a.length && length[i + 1][j] >= length[i][j + 1])) steps.push(["gone", a[i++]]);
    else steps.push(["new", b[j++]]);
  }
  return steps.concat(before.slice(before.length - tail).map((word) => ["same", word]));
}

// Write steps as paragraphs, with runs of changed words in one element each and
// the designation in bold.
function render(target, steps, tags, designation, act) {
  let paragraph = document.createElement("p");
  const blocks = [paragraph];
  let run = null;
  let runKind = "same";
  for (const [kind, word] of steps) {
    if (word === BREAK) {
      if (paragraph.childNodes.length) blocks.push(paragraph = document.createElement("p"));
      runKind = "same";
      continue;
    }
    const continues = kind === runKind && paragraph.childNodes.length > 0;
    if (!continues && paragraph.childNodes.length) paragraph.append(" ");
    if (!tags[kind]) paragraph.append(continues ? ` ${word}` : word);
    else if (continues) run.append(` ${word}`);
    else {
      run = document.createElement(tags[kind]);
      run.append(word);
      paragraph.append(run);
    }
    runKind = kind;
  }
  if (act) paragraph.append(` ${act}`);
  const number = document.createElement("b");
  number.append(designation);
  blocks[0].prepend(number, " ");
  target.replaceChildren(...blocks);
}

// ---- What the page says ---------------------------------------------------

const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);

function period(row) {
  if (row.valid_from_undetermined) return "från en dag som regeringen bestämmer";
  if (row.valid_from && row.valid_from === dayBefore(row.valid_to ?? row.valid_from)) return `endast den ${spoken(row.valid_from)}`;
  if (row.valid_from && row.valid_to) return `${spoken(row.valid_from)} till och med ${spoken(dayBefore(row.valid_to))}`;
  if (row.valid_to_undetermined) return `${row.valid_from ? `från ${spoken(row.valid_from)} ` : ""}till en dag som regeringen bestämmer`;
  if (row.valid_from) return `från ${spoken(row.valid_from)}`;
  if (row.valid_to) return `till och med ${spoken(dayBefore(row.valid_to))}`;
  return "utan slutdatum";
}

function liveText(row) {
  const act = row.amended_by ? `Lydelse enligt lag (${row.amended_by}).` : "Texten nämner ingen ändringslag.";
  const dated = row.valid_from || row.valid_to || row.valid_to_undetermined;
  const moves = row.renumbered_to ? ` Därefter får paragrafen beteckningen ${row.renumbered_to}.` : "";
  return `${act} ${dated ? `I kraft ${period(row)}.` : "Inget slutdatum är angivet."}${moves}`;
}

function notLiveText(rows) {
  if (rows.some((r) => inForce(r, state.date))) {
    return `Texten innehåller ingen lydelse som var i kraft den ${spoken(state.date)}. Lydelserna här kommer från senare år.`;
  }
  const next = rows.filter((r) => r.valid_from && r.valid_from > state.date).map((r) => r.valid_from).sort()[0];
  const repealed = rows.find((r) => r.repealed_by);
  if (repealed) {
    const start = `Upphävd genom lag (${repealed.repealed_by}).`;
    if (next) return `${start} En ny paragraf med samma nummer träder i kraft den ${spoken(next)}.`;
    return `${start} Texten anger inte vilken dag paragrafen upphörde att gälla.`;
  }
  const moved = rows.find((r) => r.renumbered_by);
  if (moved) return `Paragrafen har fått beteckningen ${moved.renumbered_to} genom lag (${moved.renumbered_by}).`;
  const denial = `Paragrafen är inte i kraft den ${spoken(state.date)}.`;
  if (next) return `${denial} Den träder i kraft den ${spoken(next)}.`;
  const last = rows.filter((r) => r.valid_to && r.valid_to <= state.date).map((r) => r.valid_to).sort().at(-1);
  if (last) return `${denial} Den var i kraft till och med den ${spoken(dayBefore(last))}.`;
  return `${denial} Regeringen har inte beslutat när den ska träda i kraft.`;
}

// A wording can be in force before it is applied, and a repealed paragraph can go
// on being applied. The build lists both, from the transitional provisions.
function noticeFor(live) {
  return currentStatute().notices.find((n) => n.chapter === state.chapter
    && n.paragraph === state.paragraph
    && state.date < n.applies_from
    && (live ? n.amended_by && n.amended_by === live.amended_by : !n.amended_by && state.date >= n.in_force));
}

function link(href, text) {
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.append(text);
  return anchor;
}

function showNotice(notice, live) {
  element("notice").hidden = !notice;
  if (!notice) return;
  const applies = notice.applies.replace(/(\d+) (\S+) (\d{4})/g, "$1\u00a0$2\u00a0$3");
  const lead = document.createElement("strong");
  const text = [];
  if (!live) {
    lead.append(state.paragraph ? "Paragrafen gäller fortfarande." : "Kapitlet gäller fortfarande.");
    text.push(` ${state.paragraph ? "Den är upphävd" : "Det är upphävt"} men ska följas ${applies}.`);
  } else if (notice.part) {
    lead.append("En del av lydelsen används inte än.");
    text.push(` Paragrafen har ändrats av flera lagar. Ändringen i lag (${notice.act}) ska börja användas först ${applies}. ${notice.older} i den delen. Sidan kan inte visa vilken del det är.`);
  } else {
    const unused = live.valid_to && live.valid_to <= notice.applies_from;
    const end = live.valid_to === notice.applies_from ? "samma dag" : `redan den ${spoken(live.valid_to ?? notice.applies_from)}`;
    lead.append(unused ? "Lydelsen kommer aldrig att användas." : "Lydelsen används inte än.");
    text.push(unused
      ? ` Den skulle ha börjat användas först ${applies} men upphör ${end}. ${notice.older}.`
      : ` Den har trätt i kraft men ska börja användas först ${applies}. ${notice.older}.`);
  }
  if (notice.older_missing) {
    text.push(` ${live && !notice.part ? "Den" : live ? "Den äldre texten" : "Texten"} finns inte längre på riksdagens webbplats`);
    text.push(...(notice.older_url ? [", men du kan ", link(notice.older_url, "läsa den på lagen.nu"), "."] : ["."]));
  }
  element("notice").replaceChildren(lead, ...text);
}

// Verbatim, one folded text per act. A provision printed in two wordings is shown
// in the one that is in force on the date.
function showTransitional(live, notice) {
  const provisions = currentStatute().transitional;
  const acts = [...new Set([live?.amended_by, notice?.act])].filter((act) => provisions[act]);
  element("transitional").replaceChildren(...acts.map((act) => {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.append(`När och för vem ändringen gäller: övergångsbestämmelser till lag (${act})`);
    details.append(summary);
    const marker = /\/(Träder i kraft|Upphör att gälla) [IU]:(\d{4}-\d{2}-\d{2})\/\s*/;
    for (const block of provisions[act].split(/\n\s*\n/)) {
      const [, kind, day] = block.match(marker) ?? [];
      if (day && (kind === "Träder i kraft") !== (state.date >= day)) continue;
      const paragraph = document.createElement("p");
      paragraph.append(joinLines(block.replace(marker, "")));
      details.append(paragraph);
    }
    return details;
  }));
}

function showAddress(rows, live) {
  const chapter = state.chapter ? `${state.chapter} kap. ` : "";
  const paragraph = rows.length ? `${state.paragraph} § ` : "";
  element("address").textContent = `${chapter}${paragraph}${currentStatute().short_title}`;
  element("date").value = state.date;
  const { title } = currentStatute().chapters.find((c) => c.designation === state.chapter) ?? {};
  element("status").textContent = live ? liveText(live) : rows.length ? notLiveText(rows) : title;
  element("status").classList.toggle("off", !live);
  element("past").hidden = state.date >= index.fetched;
}

function showSource() {
  const slug = state.statute.replace(":", "-");
  const chapter = state.chapter ? `K${state.chapter.replace(" ", "")}` : "";
  const paragraph = state.paragraph ? `P${state.paragraph.replace(" ", "")}` : "";
  element("source").href = `https://www.riksdagen.se/sv/dokument-och-lagar/dokument/svensk-forfattningssamling/_sfs-${slug}/#${chapter}${paragraph}`;
  element("source").textContent = `Läs ${state.paragraph ? "paragrafen" : "kapitlet"} på riksdagen.se`;
}

// ---- The time axis --------------------------------------------------------

function mark(kind, left, label = "") {
  const span = document.createElement("span");
  span.className = kind;
  span.style.left = `${left}%`;
  span.append(label);
  return span;
}

function showRuler(rows, live) {
  const changes = [...new Set(rows.flatMap((r) => [r.valid_from, r.valid_to]).filter(Boolean))].sort().map(toDays);
  element("ruler").hidden = changes.length === 0;
  if (changes.length === 0) return;

  const first = Math.min(toDays(index.fetched), changes[0] - 30);
  const last = changes.at(-1) + Math.round(Math.max(changes.at(-1) - first, 60) / 2);
  const place = (day) => (100 * (Math.min(Math.max(day, first), last) - first)) / (last - first);
  const marks = [];
  if (live) {
    const from = place(live.valid_from ? toDays(live.valid_from) : first);
    const band = mark("live", from);
    band.style.width = `${Math.max(place(live.valid_to ? toDays(live.valid_to) : last) - from, 0.5)}%`;
    marks.push(band);
  }
  marks.push(...changes.map((day) => mark("change", place(day))));
  const firstYear = Number(toIso(first).slice(0, 4)) + 1;
  const lastYear = Number(toIso(last).slice(0, 4));
  const step = Math.ceil((lastYear - firstYear + 1) / 6);
  for (let year = firstYear; year <= lastYear; year += step) {
    const left = place(toDays(`${year}-01-01`));
    if (left < 84) marks.push(mark("year", left, year));
  }
  element("marks").replaceChildren(...marks);
  const slider = element("slider");
  slider.min = first;
  slider.max = last;
  slider.value = toDays(state.date);
  slider.setAttribute("aria-valuetext", spoken(state.date));
}

function showWordings(rows, live) {
  const dated = rows.filter((r) => !vacated(r));
  element("wordings").hidden = dated.length < 2;
  element("wordings").lastElementChild.replaceChildren(...dated.map((row) => {
    const label = document.createElement("label");
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "wording";
    radio.checked = row === live;
    radio.disabled = row.valid_from_undetermined;
    radio.addEventListener("change", () => setDate(row.valid_from ?? (row.valid_to ? dayBefore(row.valid_to) : index.fetched)));
    label.append(radio, capital(period(row)));
    return label;
  }));
}

// ---- The wording and what differs -----------------------------------------

function showLaw(rows, live) {
  const shown = live ?? (rows.length === 1 ? rows[0] : null);
  element("law").hidden = !shown;
  element("compare").hidden = true;
  if (!shown) return;
  element("law").classList.toggle("off", !live);
  element("heading").hidden = !shown.heading;
  element("heading").textContent = shown.heading ?? "";

  const { act } = splitAct(shown.text);
  const others = rows.filter((r) => r !== shown && !vacated(r));
  if (others.length === 0) return render(element("text"), tokens(shown).map((word) => ["same", word]), {}, shown.paragraph + " §", act);

  const select = element("other");
  const position = rows.indexOf(shown);
  const wanted = others.includes(rows[state.other]) ? rows[state.other] : rows[position - 1] ?? rows[position + 1];
  select.replaceChildren(...others.map((r) => new Option(period(r), rows.indexOf(r), false, r === wanted)));

  const steps = compare(tokens(wanted), tokens(shown));
  const words = steps.filter(([, word]) => word !== BREAK);
  const added = words.filter(([kind]) => kind === "new").length;
  const gone = words.filter(([kind]) => kind === "gone").length;
  const withRemoved = element("removed").checked;
  const mostlyNew = added > tokens(shown).length / 2 && !withRemoved;
  render(
    element("text"),
    withRemoved ? steps : steps.filter(([kind]) => kind !== "gone"),
    mostlyNew ? {} : { new: "ins", gone: "del" },
    shown.paragraph + " §",
    act,
  );
  element("compare").hidden = false;
  element("note").textContent = added + gone === 0
    ? "Orden är desamma i de två lydelserna."
    : mostlyNew ? "Mer än hälften av orden skiljer sig, så inget är markerat." : "";
  element("note").hidden = !element("note").textContent;
}

function show() {
  const rows = wordings();
  const live = rows.find((row) => inForce(row, state.date) && !issuedLater(row, state.date));
  const notice = noticeFor(live);
  showAddress(rows, live);
  showNotice(notice, live);
  showTransitional(live, notice);
  showSource();
  showRuler(rows, live);
  showWordings(rows, live);
  showLaw(rows, live);
  const parts = [state.statute, state.chapter, state.paragraph, state.date].map((part) => part.replaceAll(" ", "_"));
  history.replaceState(null, "", `#${parts.join("/")}`);
}

// ---- The menus ------------------------------------------------------------

function fillChapters() {
  const { chapters } = currentStatute();
  element("chapter-field").hidden = chapters.length === 0;
  element("chapter").replaceChildren(...chapters.map((c) => new Option(`${c.designation} kap. ${c.title}`, c.designation)));
  if (!chapters.some((c) => c.designation === state.chapter)) state.chapter = chapters[0]?.designation ?? "";
  element("chapter").value = state.chapter;
}

function fillParagraphs() {
  const groups = Map.groupBy(chapterRows(), (row) => row.paragraph);
  element("paragraph").replaceChildren(...[...groups].map(([paragraph, rows]) => {
    const heading = rows.find((row) => row.heading)?.heading ?? "";
    const count = rows.length > 1 ? ` (${rows.length} lydelser)` : "";
    return new Option(`${paragraph} § ${heading}${count}`, paragraph);
  }));
  if (!groups.has(state.paragraph)) state.paragraph = groups.keys().next().value ?? "";
  element("paragraph").disabled = groups.size === 0;
  element("paragraph").value = state.paragraph;
}

function setDate(iso) {
  state.date = iso;
  show();
}

async function choose(change) {
  Object.assign(state, { other: null }, change);
  await loadRows(currentStatute());
  element("statute").value = state.statute;
  fillChapters();
  fillParagraphs();
  show();
}

// An address such as '#2010:800/5/12/2028-07-01' opens that paragraph and date.
function fromHash() {
  const [statute, chapter, paragraph, date] = decodeURIComponent(location.hash.slice(1)).replaceAll("_", " ").split("/");
  const known = index.statutes.some((s) => s.sfs_number === statute);
  const valid = /^\d{4}-\d{2}-\d{2}$/.test(date ?? "") && !Number.isNaN(toDays(date));
  const today = new Date().toLocaleDateString("sv-SE");
  return { ...(known ? { statute, chapter, paragraph } : START), date: valid ? date : today };
}

async function start() {
  const response = await fetch("data/index.json");
  if (!response.ok) throw new Error(`index.json: ${response.status}`);
  index = await response.json();
  element("statute").replaceChildren(...index.statutes.map((s) => new Option(capital(s.short_title), s.sfs_number)));
  const versions = index.statutes.map((s) => `${s.short_title} SFS ${s.amended_through}`);
  element("version").textContent = `Texten hämtades den ${spoken(index.fetched)} och är konsoliderad till och med dessa ändringar: ${versions.join(", ")}.`;

  element("controls").addEventListener("submit", (event) => event.preventDefault());
  const on = (id, event, action) => element(id).addEventListener(event, (e) => action(e.target.value));
  on("statute", "change", (statute) => choose({ statute, chapter: "", paragraph: "" }));
  on("chapter", "change", (chapter) => choose({ chapter, paragraph: "" }));
  on("paragraph", "change", (paragraph) => choose({ paragraph }));
  on("date", "change", (date) => date && setDate(date));
  on("slider", "input", (day) => setDate(toIso(Number(day))));
  on("other", "change", (other) => { state.other = Number(other); show(); });
  on("removed", "change", show);
  addEventListener("hashchange", () => choose(fromHash()));
  await choose(fromHash());
}

start().catch((error) => {
  console.error(error);
  element("status").textContent = "Lagtexten kunde inte läsas in. Ladda om sidan och försök igen.";
});
