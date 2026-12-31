// Dates and periods, shared by the pages. A row is one wording from the export.

const DAY = 86_400_000;

export const toDays = (iso) => Date.parse(`${iso}T00:00:00Z`) / DAY;
export const toIso = (days) => new Date(days * DAY).toISOString().slice(0, 10);
const longDate = new Intl.DateTimeFormat("sv-SE", { dateStyle: "long", timeZone: "UTC" });
export const spoken = (iso) => longDate.format(new Date(`${iso}T00:00:00Z`)).replaceAll(" ", "\u00a0");
export const dayBefore = (iso) => toIso(toDays(iso) - 1);

// valid_to is the first day a wording no longer applies, so the interval is
// half-open. ISO dates compare correctly as text.
export const vacated = (row) => Boolean(row.repealed_by || row.renumbered_by);

export function inForce(row, date) {
  if (vacated(row) || row.valid_from_undetermined) return false;
  return (!row.valid_from || row.valid_from <= date) && (!row.valid_to || date < row.valid_to);
}

export const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);

export function period(row) {
  if (row.valid_from_undetermined) return "från en dag som regeringen bestämmer";
  if (row.valid_from && row.valid_from === dayBefore(row.valid_to ?? row.valid_from)) return `endast den ${spoken(row.valid_from)}`;
  if (row.valid_from && row.valid_to) return `${spoken(row.valid_from)} till och med ${spoken(dayBefore(row.valid_to))}`;
  if (row.valid_to_undetermined) return `${row.valid_from ? `från ${spoken(row.valid_from)} ` : ""}till en dag som regeringen bestämmer`;
  if (row.valid_from) return `från ${spoken(row.valid_from)}`;
  if (row.valid_to) return `till och med ${spoken(dayBefore(row.valid_to))}`;
  return "utan slutdatum";
}
