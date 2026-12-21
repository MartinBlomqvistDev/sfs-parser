# sfs-parser

[![ci](https://github.com/MartinBlomqvistDev/sfs-parser/actions/workflows/ci.yml/badge.svg)](https://github.com/MartinBlomqvistDev/sfs-parser/actions/workflows/ci.yml)

sfs-parser reads the consolidated text of a Swedish statute from riksdagen's open data and returns one row for each wording of each paragraph, with the dates the wording applies.

## Why the text is hard to parse

Riksdagen serves each statute as plain text, structured only by line breaks. Three properties of that text break any parser that splits it on patterns.

- **Paragraph numbers repeat.** Skollagen (2010:800) has a 12 § in 29 of its chapters. Only the chapter tells them apart.
- **Chapter headings cannot be found by pattern.** In skollagen, 95 lines start with a number followed by `kap.`, and 29 of them are chapter headings. The rest are references to other chapters that happen to wrap onto the start of a line.
- **A paragraph can have several wordings at once.** 155 paragraphs in skollagen have more than one wording in the text, each with its own dates. 5 kap. 12 § has two, and they differ by one word: a pupil the rektor moves temporarily may be taught in a *särskild* undervisningsgrupp until 30 June 2028, and in a *mindre* undervisningsgrupp from 1 July 2028.

A parser that gets any of these wrong cites the wrong paragraph or the wrong wording. Nothing in its output shows the error.

## Results

Six statutes, pinned as riksdagen served them in August 2026 and verified by checksum before every run:

| Statute | Consolidated through | Provisions | Paragraphs with several wordings | Invariant violations |
|---|---|---:|---:|---:|
| skollagen (2010:800) | SFS 2026:1621 | 1,203 | 155 | 0 |
| diskrimineringslagen (2008:567) | SFS 2025:736 | 88 | 1 | 0 |
| förvaltningslagen (2017:900) | SFS 2025:582 | 49 | 0 | 0 |
| kommunallagen (2017:725) | SFS 2026:836 | 334 | 0 | 0 |
| socialtjänstlagen (2025:400) | SFS 2026:1652 | 359 | 23 | 0 |
| arbetsmiljölagen (1977:1160) | SFS 2026:1001 | 120 | 2 | 0 |
| **Total** | | **2,153** | | **0** |

A provision is one wording of one paragraph, so a paragraph with two dated wordings counts twice.

Skollagen is also checked against a ground truth. All 103 checks pass: 59 against the ground truth and 44 invariant checks. The ground truth was read from the statute text. It covers eight paragraphs with eleven wordings. Four of the eight are cited in notes on skollagen written the day before the parser. The file itself was written while the parser was being built. Its chapter list was completed later, when the invariants found chapters the first reading had missed.

On the text riksdagen served on 2026-12-21, with skollagen consolidated through SFS 2026:1636, the same invariants find no violations in 2,224 provisions.

All figures, the baseline and the definitions are in [benchmark/RESULTS.md](benchmark/RESULTS.md).

## Method

Eight paragraphs of one statute say little about the other five. Every provision of all six statutes is therefore also checked with invariants, which are properties that must hold whatever the statute says. They need no ground truth, so they also run on the text riksdagen serves today.

- No chapter number is missing.
- No paragraph number is missing inside a chapter. A missing number means a paragraph marker the parser did not see.
- No paragraph has two wordings in force on the same date.
- No provision whose own text says it has been repealed or renumbered is reported as in force.
- No provision contains transitional provisions or an annex.
- No provision contains a section heading.
- No provision lacks a heading when an earlier paragraph in the chapter has one.
- No provision contains the marker of another paragraph.
- No provision contains a validity marker, such as `/Upphör att gälla U:2028-07-01/`.
- No provision ends with an amending act that the parser did not read.

Where an invariant reads the text itself, it uses a looser pattern than the parser, so that it also catches layouts the parser does not know. The last seven were each shown to fail: on the parser as it was before the fix, each one reports a defect in the pinned corpus.

The score reached 100 % seven times before it was true. Three of those were in an earlier feasibility probe in August 2026, where a check over a sample passed while a check over every provision failed. The fourth was the first benchmark in this repository. It passed 93 of 93 checks while the parser still reported five paragraphs that no longer exist as law in force, read each statute's transitional provisions into its last paragraph and ended 1,121 of the 2,146 provisions with the heading of the next section. The fifth passed 98 of 98 while seven wordings lay hidden inside the paragraph before them. The sixth passed 99 of 99 while 98 provisions still ended with a heading, because the invariant looked only for headings the parser had already found. The seventh passed 99 of 99 too. Three paragraphs that had been repealed or renumbered were still reported as law in force, 726 provisions lacked the heading they sit under, and one lacked its amending act. [docs/METHOD.md](docs/METHOD.md) lists every defect found so far and how each one showed.

## Quick start

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/MartinBlomqvistDev/sfs-parser.git && cd sfs-parser
uv sync
uv run sfs-parser lookup 2010:800 "5 kap. 12 §" --date 2028-07-01
```

The lookup downloads skollagen on first use. It prints the wording in force on that date, verbatim, with the act that gave it that wording and the dates it applies. Change the date to 2028-06-30 to see the other wording.

The other commands are `fetch` (download the current text again), `parse` (structure and every invariant, on every date a wording changes) and `export --format jsonl` or `--format parquet` (Parquet needs the `parquet` extra). The export has one row per wording, with `valid_from` as the first day a wording applies and `valid_to` as the first day it no longer does. That is the shape of a type 2 slowly changing dimension, so a statute can be loaded into a table and queried as of a date. Such a query must leave out three kinds of row that are not in force on any date: repealed paragraphs (`repealed_by` is set), addresses whose paragraph has moved (`renumbered_by` is set) and wordings whose first day the government has yet to decide (`valid_from_undetermined` is true).

To run the benchmark: `uv run python -m benchmark.run_benchmark`, or add `--current` to run the invariants on the text riksdagen serves today.

## Limitations

- **Only the current consolidation.** Riksdagen removes a wording from the text once it has stopped applying. The SFS number the text is consolidated through stays the same. A lookup for a date in the past may therefore miss the wording that applied then, and the tool says so for every past date. It quotes no wording for a year before the act that gave it.
- **Repeal dates are unknown.** The text names the act that repealed or renumbered a paragraph but not the date it took effect, so the old address is treated as not in force on any date.
- **Transitional provisions and annexes are not parsed.** The body of the statute ends where they begin, and their content is not available. They matter for which rules apply to a case already under way.
- **One heading per wording.** When a section heading changes on a date, a provision carries the heading nearest above it in the text, which may not be the one in force on the date asked.
- **A small sample.** Six consolidated acts are in the benchmark, and only eight paragraphs of skollagen are checked against a ground truth.
- **Some layouts are not read.** Twelve other acts, as served on 2026-12-21, were parsed without being added to the benchmark. Six pass every invariant: rättegångsbalken, föräldrabalken, miljöbalken, anställningsskyddslagen, säkerhetsskyddslagen and skolförordningen. Upphovsrättslagen, inkomstskattelagen and socialförsäkringsbalken lack 22 paragraph numbers between them, most of them because no blank line stands above the paragraph. Regeringsformen is printed twice, before and after a reprint that takes effect on 2027-04-01, and the parser does not tell the printings apart. Brottsbalken and offentlighets- och sekretesslagen each have one violation, from a marker and an act in an unusual form. `sfs-parser parse` lists the violations of any act and exits with 1 when there are any.
- **Invariants only find inconsistencies.** A wrong text that is consistent with itself passes all of them.
- **Not the authentic text.** The consolidation is Regeringskansliet's. The statute as published in Svensk författningssamling is what applies.

## Possible use

A parent of a child with ADHD or autism could quote the paragraph of skollagen that a school's decision rests on, in the wording in force today or on a coming date, with the act that gave it that wording.

## Licence and source

The code is under the [MIT licence](LICENSE). The statute texts come from Sveriges riksdag's open data, which may be used and shared with the source stated. Source: Sveriges riksdag. Swedish statutes are not protected by copyright (9 § upphovsrättslagen, 1960:729). This project is not affiliated with or endorsed by Sveriges riksdag.
