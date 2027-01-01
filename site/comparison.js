// The old and the new text of a paragraph side by side, shared by the pages that list
// changes. A change is a date on which one wording of a paragraph gives way to another,
// begins or ends. The two texts are compared when the reader opens the paragraph.

import { capital, dayBefore, period, spoken, vacated } from "./dates.js";
import { link, noticeParts } from "./notices.js";
import { BREAK, compare, render, splitAct, tokens } from "./text.js";

export function make(tag, ...children) {
  const node = document.createElement(tag);
  node.append(...children);
  return node;
}

export const address = ({ chapter, paragraph }) => `${chapter} kap.${paragraph ? `\u00a0${paragraph}\u00a0§` : ""}`;
export const lookupHash = (statute, { chapter, paragraph }, date) => `./#${[statute.sfs_number, chapter, paragraph, date].map((part) => part.replaceAll(" ", "_")).join("/")}`;
const noticeOf = (statute, { chapter, paragraph }, act) => statute.notices.find((n) => n.chapter === chapter && n.paragraph === paragraph && n.amended_by === act);

export function findChanges(rows, today) {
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

function wordingColumn({ statute, today }, row, change, steps, tags) {
  const column = make("div", make("h4", capital(period(row))));
  const notice = noticeOf(statute, change, row.amended_by);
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

function fill(context, details, change) {
  const { before, after, date } = change;
  const pair = make("div");
  pair.className = "pair";
  if (before && after) {
    const steps = compare(tokens(before), tokens(after));
    const words = steps.filter(([type, word]) => type !== "gone" && word !== BREAK);
    const mostlyNew = words.filter(([type]) => type === "new").length > words.length / 2;
    pair.append(
      wordingColumn(context, before, change, steps.filter(([type]) => type !== "new"), mostlyNew ? {} : { gone: "ins" }),
      wordingColumn(context, after, change, steps.filter(([type]) => type !== "gone"), mostlyNew ? {} : { new: "ins" }),
    );
    details.append(pair);
    if (mostlyNew) details.append(make("p", "Ord som skiljer texterna åt brukar vara markerade. Här är mer än hälften av orden nya, så inget är markerat."));
    else if (steps.every(([type]) => type === "same")) details.append(make("p", "Orden är desamma i de två lydelserna."));
  } else {
    const row = after ?? before;
    pair.append(wordingColumn(context, row, change, tokens(row).map((word) => ["same", word]), {}));
    const notice = after ? null : noticeOf(context.statute, change, null);
    if (notice) {
      const box = make("p", ...noticeParts(notice, null, true));
      box.className = "notice";
      details.append(box);
    }
    details.append(pair);
  }
  const day = after ? date : dayBefore(date);
  const lookup = make("p", link(lookupHash(context.statute, change, day), `Visa hur paragrafen lyder den ${spoken(day)}`));
  lookup.className = "lookup";
  details.append(lookup);
}

// `context` holds the statute from index.json and the day the page is read.
export function paragraphDetails(context, change) {
  const { before, after } = change;
  const type = make("span", kind(change));
  type.className = "kind";
  const details = make("details", make("summary", make("b", address(change)), ` ${(after ?? before).heading ?? ""} `, type));
  details.className = "change";
  details.addEventListener("toggle", () => {
    if (details.open && details.childElementCount === 1) fill(context, details, change);
  });
  return details;
}
