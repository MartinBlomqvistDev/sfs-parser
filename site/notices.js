// What the pages say about a wording that is in force before it is applied, and
// the transitional provisions behind it.

import { spoken } from "./dates.js";
import { joinLines } from "./text.js";

export function link(href, text) {
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.append(text);
  return anchor;
}

// The parts of a notice, for one element. `row` is the wording, or nothing when the
// paragraph or chapter is repealed. `coming` is set where the change lies ahead.
export function noticeParts(notice, row, coming = false) {
  const applies = notice.applies.replace(/(\d+) (\S+) (\d{4})/g, "$1\u00a0$2\u00a0$3");
  const lead = document.createElement("strong");
  const text = [];
  if (!row) {
    const [name, pronoun, state] = notice.paragraph ? ["Paragrafen", "Den", "upphävd"] : ["Kapitlet", "Det", "upphävt"];
    lead.append(coming ? `${name} används en tid till.` : `${name} gäller fortfarande.`);
    text.push(coming ? ` ${pronoun} upphävs men fortsätter att gälla ${applies}.` : ` ${pronoun} är ${state} men ska följas ${applies}.`);
  } else if (notice.part) {
    lead.append(coming ? "En del av lydelsen börjar användas senare." : "En del av lydelsen används inte än.");
    text.push(` Paragrafen har ändrats av flera lagar. Ändringen i lag (${notice.act}) ska börja användas först ${applies}. ${notice.older} i den delen. Sidan kan inte visa vilken del det är.`);
  } else if (row.valid_to && row.valid_to <= notice.applies_from) {
    const end = row.valid_to === notice.applies_from ? "samma dag" : `redan den ${spoken(row.valid_to)}`;
    lead.append("Lydelsen kommer aldrig att användas.");
    text.push(` Den skulle ha börjat användas först ${applies} men upphör ${end}. ${notice.older}.`);
  } else {
    lead.append(coming ? "Den nya texten börjar användas senare." : "Lydelsen används inte än.");
    text.push(coming
      ? ` Den träder i kraft det här datumet men används bara ${applies}. ${notice.older}.`
      : ` Den har trätt i kraft men ska börja användas först ${applies}. ${notice.older}.`);
  }
  if (notice.older_missing) {
    text.push(` ${row && !notice.part ? "Den" : row ? "Den äldre texten" : "Texten"} finns inte längre på riksdagens webbplats`);
    text.push(...(notice.older_url ? [", men du kan ", link(notice.older_url, "läsa den på lagen.nu"), "."] : ["."]));
  }
  return [lead, ...text];
}

// Verbatim and folded. A provision printed in two wordings is shown in the one that
// is in force on the date.
export function transitionalDetails(act, provisions, date) {
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.append(`När och för vem ändringen gäller: övergångsbestämmelser till lag (${act})`);
  details.append(summary);
  const marker = /\/(Träder i kraft|Upphör att gälla) [IU]:(\d{4}-\d{2}-\d{2})\/\s*/;
  for (const block of provisions.split(/\n\s*\n/)) {
    const [, kind, day] = block.match(marker) ?? [];
    if (day && (kind === "Träder i kraft") !== (date >= day)) continue;
    const paragraph = document.createElement("p");
    paragraph.append(joinLines(block.replace(marker, "")));
    details.append(paragraph);
  }
  return details;
}
