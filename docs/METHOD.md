# Method

How the parser is checked, and every defect the checks have found.

## The problem with a sample

The ground truth covers eight paragraphs of skollagen, read from the statute text. A parser can get all eight right and still lose a paragraph elsewhere, date a wording wrongly or quote a heading as law. Nothing in its output says so: a lost paragraph is simply absent, and a wrong date looks like any other date.

So the parser is also checked with invariants: properties that must hold for every provision of every statute, whatever the statute says. They need no ground truth, so they run on the six pinned statutes and on any text riksdagen serves today.

## The invariants

All ten are in `src/sfs_parser/invariants.py` and run together through `all_violations`. The date-dependent ones are tested on 2026-08-26, 2028-07-01 and 2029-01-01 for the pinned corpus. In `--current` mode they are also tested on the date of the run.

| Invariant | What must hold | What a violation means |
|---|---|---|
| Missing chapters | No chapter number between 1 and the last is missing | Usually a chapter heading the parser did not see, so its paragraphs are filed under the chapter before it |
| Gaps | Within a chapter, no paragraph number between the first and the last is missing | Usually a paragraph marker the parser did not see, so a paragraph is lost |
| Clashes | On any date, an address has at most one wording in force | A citation of that address cannot say which wording it means |
| Repealed in force | No provision whose text opens by saying that it has been repealed or renumbered is in force on any date | A paragraph that no longer exists at the address is reported as law |
| Back matter | No provision contains a line that starts the transitional provisions or an annex | The last paragraph quotes text that is not part of it |
| Headings in text | Every provision ends with a full stop, a colon or a closing parenthesis. None ends with a separate line that closes with `m.m.` or `m.fl.` None holds a `/Rubriken` or `/Kapitlet` marker | A heading is quoted as if it were law |
| Missing headings | Within a chapter, once a provision has a heading, no later provision that begins on or after the same day lacks one | A paragraph has lost the heading it sits under |
| Paragraphs in text | No provision holds a block that opens with another paragraph's marker | A lettered paragraph or a second wording is lost, which the gap check cannot see |
| Markers in text | No provision holds a validity marker, however it is worded | A change of wording was not read, so the dates are wrong or missing |
| Unread acts | Where a provision ends with an act, that act is the one the parser read | The citation leaves out the amending act, as if the wording were the original |

The invariants follow three rules.

- **Looser than the parser.** Where an invariant reads the text itself, it uses a looser pattern than the parser rule it checks. The parser reads a repeal only in the printings it knows, such as `Har upphävts genom lag (2015:73)`. The invariant counts any paragraph whose opening sentence uses the verb, in any form or misspelling, and names an act, so a repeal the parser does not know still shows.
- **Over every provision.** Every invariant checks all provisions: 2,153 in the pinned corpus and 2,224 in the text of 2026-12-21.
- **Shown to fail.** An invariant added or widened because of a defect is run with the fix reverted, and must report that defect on the pinned corpus. Two were added for other reasons. *Markers in text* reports a chapter marker that the first version of the parser in this repository left in socialtjänstlagen 19 kap. 6 §. *Missing chapters* was added for statutes outside the corpus and finds nothing in the pinned texts.

The invariants only find inconsistencies. A wording with the wrong text but consistent dates passes all ten. *Headings in text* lets one case through: a repeal or a renumbering written on a single line, which may lack its full stop.

## The ground truth

`benchmark/ground_truth.yaml` holds eight paragraphs of skollagen, with eleven wordings between them, as amended through SFS 2026:1621. For each it gives the chapter, paragraph and heading, how many wordings exist, the amending act and the dates of each wording, and a phrase each wording must contain. The facts were read from the statute text. Four of the eight paragraphs (5 kap. 12 and 24 §§, 28 kap. 18 § and 1 kap. 4 §) are cited in notes on skollagen written the day before the parser. The file itself was written while the parser was being built. On 2026-12-22 the heading, amending act, dates and phrase given for each wording were compared by hand with the pinned text, and all of them matched.

The chapter list was completed afterwards. The first reading counted 29 chapters; the invariants found the three lettered chapters (6 a, 17 a and 26 a kap.) and the repealed 9 kap. Both corrections were checked by reading the statute text.

## Pinned and current text

Riksdagen serves only the latest consolidation of each statute, so a result recorded on a fetched text cannot be reproduced later. The six statutes are therefore pinned in `benchmark/corpus/` as riksdagen served them in August 2026, gzipped, with a SHA-256 checksum in `manifest.yaml` that the benchmark verifies before every run.

There is a second reason to pin the texts. Riksdagen removes a wording from the consolidated text once it has stopped applying, without changing the SFS number the text is consolidated through. Socialtjänstlagen and arbetsmiljölagen were served in December 2026 under the same numbers as their pinned copies, each with one provision fewer. Only the checksum identifies the text.

`run_benchmark --current` runs the invariants on the text riksdagen serves on the day. It cannot score the ground truth, which describes the pinned consolidation.

## Defects found

### In the feasibility probe, August 2026

The parser was first written as a feasibility probe. Its benchmark passed in full three times while the parser still had defects. Each time, a check over the sample passed and a check over every provision failed. These eight defects were found that way, and each is a regression test in `tests/unit/test_parser.py`.

| Found by | Defect |
|---|---|
| Chapter list | A repealed chapter (9 kap. of skollagen) vanished, because the chapter list was built from provisions and that chapter has none |
| Clashes | Lettered chapters (6 a, 17 a and 26 a kap. of skollagen, 19 a kap. of socialtjänstlagen) were folded into the chapter before, giving two provisions the same address |
| Clashes | Paragraphs that carry only `Har upphävts genom lag (...)` and no validity marker were reported as law in force |
| Clashes | Two marker forms were not read: `/Upphör att gälla U:<date> genom lag (<sfs>)./`, and `/Rubriken träder i kraft I:<date>/`, which dates the heading above the paragraph |
| Other statutes | Förvaltningslagen parsed as empty: it has 49 paragraphs and no chapters, and the parser only read paragraphs inside chapters |
| Other statutes | A chapter heading that wraps after "och" was rejected, because the test for a wrapped cross-reference ran before the lines were joined. This hid 3 kap. of kommunallagen and 34 kap. of socialtjänstlagen |
| Other statutes | A chapter marker directly above its heading hid 19 a kap. of socialtjänstlagen, because the test for a blank line above a heading counted the marker as text |
| Other statutes | `/Ny beteckning ... U:<date>/` (a renumbering) and `/Träder i kraft I:den dag som regeringen bestämmer/` (no date set) were not read. A wording with no date set is treated as not in force |

One diagnosis on the way was wrong. The chapter missing from kommunallagen was first blamed on the filter that keeps chapter numbers in order, on the theory that a false candidate had pushed out the real one after it. Inspection showed that the filter had dropped nothing; the heading had never been detected. The filter was left as it was.

### In this repository

Five times the benchmark passed in full while the parser still had defects:

- **93 of 93.** Five repealed or renumbered paragraphs were reported as law in force. The last paragraph of each statute held its transitional provisions. 1,121 of the 2,146 provisions ended with the heading of the next section.
- **98 of 98.** Seven wordings lay hidden inside the paragraph before them.
- **99 of 99.** 100 provisions still ended with a heading, because the invariant looked only for headings the parser had already found.
- **99 of 99 again.** Three repealed or renumbered paragraphs were still reported as law in force, 726 provisions lacked the heading they sit under, two ended with a heading and one lacked its amending act.
- **103 of 103.** 35 provisions carried a heading that had yet to begin.

Each defect below has an issue, and each fix has a pull request. Each count is what the invariant reports when only that defect is present. The first version of the parser in this repository had all of them at once. On that version the invariants report 15 repealed in force, 6 back matter, 1,121 headings in text, 850 missing headings, 7 paragraphs in text, 1 marker in text and 1 unread act. *Repealed in force* counts once for each of the three dates tested. Where no invariant can see the defect, the table names the test that does.

| Issue | Defect | How it shows |
|---|---|---|
| [#3](https://github.com/MartinBlomqvistDev/sfs-parser/issues/3) | On Windows, fetched text was written with an extra carriage return on every line | Today's skollagen lost 28 kap.; the pinned texts use LF and never showed it |
| [#4](https://github.com/MartinBlomqvistDev/sfs-parser/issues/4) | A repeal written without parentheses was read as law in force | Repealed in force: 6 (7 kap. 11 a and 11 b §§ of skollagen, on three dates) |
| [#5](https://github.com/MartinBlomqvistDev/sfs-parser/issues/5) | The last paragraph of each statute absorbed the transitional provisions and annexes | Back matter: 6, one per statute |
| [#6](https://github.com/MartinBlomqvistDev/sfs-parser/issues/6) | Each paragraph ended with the heading of the next section | Headings in text: 1,120 provisions |
| [#7](https://github.com/MartinBlomqvistDev/sfs-parser/issues/7) | The citation gave a wording's end date as its last day in force, one day late | A unit test; no invariant reads citations |
| [#8](https://github.com/MartinBlomqvistDev/sfs-parser/issues/8) | A re-issued chapter was folded into the one before it | Today's skollagen: 6 clashes on 2026-12-21 and 1 heading in text |
| [#25](https://github.com/MartinBlomqvistDev/sfs-parser/issues/25) | The export left out that a wording has no date set, so a query on the rows returned it as in force | Socialtjänstlagen 30 kap. 6 a §. A unit test queries the exported rows of all six statutes and compares with the parser |
| [#29](https://github.com/MartinBlomqvistDev/sfs-parser/issues/29) | Two printings of a paragraph marker were not read: a no-break space in the designation, and the validity marker before the section sign | Paragraphs in text: 7 on the parser as it was before the fix, four in skollagen and three in arbetsmiljölagen. Skollagen 10 kap. 16 § took the date of 16 a § and was reported as not in force until 2 July 2028 |
| [#31](https://github.com/MartinBlomqvistDev/sfs-parser/issues/31) | Headings that wrap onto a second line, and the division headings of socialtjänstlagen, were left at the end of the paragraph above them | Headings in text: 98 provisions. The invariant had compared with the headings the parser found, so it missed the same ones. 88 provisions had no heading and now have theirs |
| [#33](https://github.com/MartinBlomqvistDev/sfs-parser/issues/33) | A repeal that opens with a lower-case letter, and a paragraph that holds only a note that it has been renumbered, were read as law in force | Repealed in force: 9 (arbetsmiljölagen 7 kap. 9 § and skollagen 5 kap. 4 e and 21 a §§, on three dates). The invariant had looked only for `Har upphävts` with a capital letter |
| [#35](https://github.com/MartinBlomqvistDev/sfs-parser/issues/35) | Only the first paragraph under a heading carried it, and two headings that end in `m.m.` were left at the end of the paragraph above them | Missing headings: 726 provisions. Headings in text: 2, in diskrimineringslagen 2 kap. |
| [#37](https://github.com/MartinBlomqvistDev/sfs-parser/issues/37) | An amending act printed with a space, `Lag ( 1991:677).`, was not read | Unread acts: 1 (arbetsmiljölagen 3 kap. 10 §) |
| [#37](https://github.com/MartinBlomqvistDev/sfs-parser/issues/37) | An end date the government has yet to set was dropped, so the wording seemed to have no end | Socialtjänstlagen 30 kap. 6 a §. A unit test on the exported rows; no invariant sees a marker that was read and dropped |
| [#39](https://github.com/MartinBlomqvistDev/sfs-parser/issues/39) | A chapter heading with a capital `Kap.`, over three lines or waiting for a date the government has yet to set was not read | Missing chapters: 10, in three statutes outside the corpus |
| [#40](https://github.com/MartinBlomqvistDev/sfs-parser/issues/40), [#45](https://github.com/MartinBlomqvistDev/sfs-parser/issues/45) | A lookup on a past date said that a wording was in force although the text does not state when it began, even in a year before its amending act | Unit tests of the command; the invariants do not run the lookup |
| [#44](https://github.com/MartinBlomqvistDev/sfs-parser/issues/44) | A chapter title over four lines was cut off after the first | Offentlighets- och sekretesslagen 33 kap., outside the corpus. A unit test; no invariant reads chapter titles |
| [#49](https://github.com/MartinBlomqvistDev/sfs-parser/issues/49) | A wording took the heading nearest above it, whatever dates the heading has | 35 provisions, 30 in skollagen and 5 in socialtjänstlagen, carried a heading that had yet to begin. A unit test; no invariant reads the dates of a heading |

Fixing #6 also corrected the date of socialtjänstlagen 34 kap. 12 §. A marker above the heading of the next section had been read as the paragraph's own, so the paragraph was dated from 2027-07-01 instead of being in force now.

## Other statutes

Twelve statutes outside the corpus, as served on 2026-12-21, were parsed to see how far the parser carries: 8,244 provisions. Before [#39](https://github.com/MartinBlomqvistDev/sfs-parser/issues/39), *Missing chapters* reported 12 chapters in five of them. Two remain, and both are explained below. Six pass every invariant: rättegångsbalken, föräldrabalken, miljöbalken, anställningsskyddslagen, säkerhetsskyddslagen and skolförordningen. The other six do not:

- Upphovsrättslagen, inkomstskattelagen and socialförsäkringsbalken together lack 22 paragraph numbers. 17 of them have no blank line above the paragraph, so the marker is not read. The other 5, and 90 kap. of socialförsäkringsbalken, are not in riksdagen's text at all.
- Inkomstskattelagen 42 kap. 48 § and socialförsäkringsbalken 35 kap. 4 § are each printed twice without dates, so both wordings count as in force. Inkomstskattelagen 2 kap. 1 § holds markers that date a part of the paragraph.
- Upphovsrättslagen 7 kap. 53 g § has no space after the section sign and is read into 53 f §.
- Regeringsformen is printed twice, before and after a reprint that takes effect on 2027-04-01. The parser does not tell the printings apart, and *Missing chapters* reports 1 kap.
- Brottsbalken 26 kap. 2 a § has a heading marker where the paragraph's own marker should stand.
- Offentlighets- och sekretesslagen 30 kap. 4 c § ends with `(Lag 2016:441).` and its amending act is not read.

## Adding a statute

1. Fetch it: `uv run sfs-parser fetch <sfs number>`.
2. Pin it: `uv run python -m benchmark.pin_corpus data/sfs/sfs-YYYY-NNN.text` writes the gzipped text to `benchmark/corpus/` and prints its manifest entry, with the checksum. Add `short_title` and `retrieved` (the download date) to the entry and put it in `benchmark/corpus/manifest.yaml`.
3. Run `uv run python -m benchmark.run_benchmark`. Any violation is a defect in the parser or a layout it does not know; neither is fixed by changing the invariant.
