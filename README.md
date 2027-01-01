# sfs-parser

[![ci](https://github.com/MartinBlomqvistDev/sfs-parser/actions/workflows/ci.yml/badge.svg)](https://github.com/MartinBlomqvistDev/sfs-parser/actions/workflows/ci.yml)

sfs-parser reads Swedish statutes from the open data of riksdagen, the Swedish parliament. It works on the consolidated text, which has all amendments worked in. A paragraph (§) can have several wordings, each in force between different dates. The parser returns one row per wording, with the act that introduced it and the dates the text states.

Ten checks run over all 2,153 wordings in six statutes and find no errors. Eight paragraphs of skollagen, the Education Act, match a ground truth read from the statute text. Of twelve other statutes tried, six pass every check.

The demo is in Swedish and has three pages:

- [Look up a paragraph](https://martinblomqvistdev.github.io/sfs-parser/): choose a paragraph and a date to read the wording in force that day. If the paragraph has several wordings, the demo marks the words that differ between them. When more than half of the words are new, it marks nothing.
- [Coming changes to skollagen](https://martinblomqvistdev.github.io/sfs-parser/andringar.html): every change that is decided but not yet in force, by date, with the old and the new text of each paragraph.
- [Support for pupils](https://martinblomqvistdev.github.io/sfs-parser/stod.html): the rules in skollagen before and after 1 July 2028, summarised side by side in plain Swedish. The statute text is below each summary. For three paragraphs, riksdagen's open data no longer has the text that schools follow until 1 July 2028. The page shows a newer text there. It says so, and links to the text schools follow on lagen.nu, another website with Swedish statutes.

## Why the text is hard to parse

Riksdagen serves each statute as plain text, structured only by line breaks. There is also an HTML version with a link anchor on each paragraph, but the dates are still plain text inside it, and 10 of the 1,274 wordings in skollagen through SFS 2026:1636 lack an anchor of their own. This parser reads the plain text. Three properties of it break a parser that relies on patterns alone.

- **Paragraph numbers repeat.** Skollagen (2010:800) has a 12 § in 29 of its chapters. Only the chapter tells them apart.
- **Chapter headings look like references.** In skollagen, 101 lines start with a chapter number and `kap.`, and 32 of them are chapter headings. The rest are references that happen to wrap onto the start of a line.
- **A paragraph can have several wordings at once.** 155 paragraphs in skollagen have more than one wording in the text, each with its own dates. 5 kap. 12 § has two, which differ by one word. Until 30 June 2028, a pupil the rektor moves temporarily may be taught in a *särskild* (special) undervisningsgrupp. From 1 July 2028 the word is *mindre* (smaller).

A parser that gets any of these wrong cites the wrong paragraph or the wrong wording. Nothing in its output shows the error.

## How it parses

The parser finds candidates for chapters and paragraphs with patterns and tests each one against the structure of the document. A chapter heading must open a new block, its number must come after the last accepted chapter, and its title must not read as a piece of a reference. A paragraph marker must also open a new block. Each paragraph ends where the headings of the next one begin, and the markers directly after its number date that wording. The rules are in [parser.py](src/sfs_parser/parser.py) and the patterns in [patterns.py](src/sfs_parser/patterns.py).

## Results

A provision is one wording of one paragraph, so a paragraph with two dated wordings counts twice. An invariant is a property that must hold whatever the statute says, for example that no paragraph number is missing in a chapter. The six statutes are pinned as riksdagen served them in August 2026 and verified by checksum before every run.

| Statute | Consolidated through | Provisions | Paragraphs with several wordings | Invariant violations |
|---|---|---:|---:|---:|
| skollagen (2010:800) | SFS 2026:1621 | 1,203 | 155 | 0 |
| diskrimineringslagen (2008:567) | SFS 2025:736 | 88 | 1 | 0 |
| förvaltningslagen (2017:900) | SFS 2025:582 | 49 | 0 | 0 |
| kommunallagen (2017:725) | SFS 2026:836 | 334 | 0 | 0 |
| socialtjänstlagen (2025:400) | SFS 2026:1652 | 359 | 23 | 0 |
| arbetsmiljölagen (1977:1160) | SFS 2026:1001 | 120 | 2 | 0 |
| **Total** | | **2,153** | | **0** |

Skollagen is also checked against a ground truth of eight paragraphs with eleven wordings, read from the statute text while the parser was being built. All 59 checks against it pass. The eight paragraphs were compared by hand with the statute text on 2026-12-22. [docs/METHOD.md](docs/METHOD.md#the-ground-truth) says how the ground truth was made.

On the text riksdagen served on 2026-12-21, with skollagen consolidated through SFS 2026:1636, the same invariants find no violations in 2,224 provisions. All figures and definitions are in [benchmark/RESULTS.md](benchmark/RESULTS.md).

## How it is checked

Eight paragraphs of one statute are a small sample. Every provision of all six statutes is therefore also checked with ten invariants. They look for lost chapters and paragraphs, for two wordings in force on the same date, for repealed paragraphs reported as law, and for headings, markers or transitional provisions read into a paragraph. They need no ground truth, so they also run on the text riksdagen serves today. [docs/METHOD.md](docs/METHOD.md#the-invariants) defines each one.

The benchmark has passed in full eight times while the parser still had defects. Three of those were in a feasibility probe in August 2026, where a check over a sample passed and a check over every provision failed. The first benchmark in this repository passed 93 of 93 checks while the parser reported five repealed or renumbered paragraphs as law in force and ended 1,121 of 2,146 provisions with the heading of the next section. Each of them has been fixed and has a test. Where an invariant could have caught the defect, one was added or widened. [docs/METHOD.md](docs/METHOD.md#defects-found) lists them all.

## Quick start

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/MartinBlomqvistDev/sfs-parser.git && cd sfs-parser
uv sync
uv run sfs-parser lookup 2010:800 "5 kap. 12 §" --date 2028-07-01
```

The lookup downloads skollagen on first use. It prints the wording in force on that date, verbatim, with its amending act and the dates the text states. Change the date to 2028-06-30 to see the other wording.

There are three more commands:

- `fetch` downloads the current text again.
- `parse` counts chapters and provisions, and checks every invariant on each date a wording changes.
- `export --format jsonl` or `--format parquet` writes one row per wording. Parquet needs the `parquet` extra.

In the export, `valid_from` is the first day a wording is in force and `valid_to` is the first day it is no longer in force. That is the shape of a type 2 slowly changing dimension, so a statute can be loaded into a table and queried as of today or a future date. The export does not hold the history of the statute, because riksdagen removes old wordings from the text. An empty `valid_from` means that the text states no first day. Three kinds of row are not in force on any date. Leave them out when you query by date:

- repealed paragraphs, where `repealed_by` is set
- paragraphs that have been renumbered, where `renumbered_by` is set
- wordings whose first day the government has yet to decide, where `valid_from_undetermined` is true

Count any other row with an empty `valid_from` as already in force, or a query by date will miss it.

To run the benchmark: `uv run python -m benchmark.run_benchmark`, or add `--current` to run the invariants on the text riksdagen serves today.

The demo is plain HTML, CSS and JavaScript in [site/](site). It reads the parser's own export, which GitHub Actions builds from riksdagen's current text every week.

## Limitations

- **Not the authentic text and not legal advice.** The consolidation is made by Regeringskansliet, and the split into wordings and dates by this parser. What applies is the statute as published in Svensk författningssamling.
- **Made for today and future dates.** Riksdagen removes a wording from the text once it is no longer in force, and the text seldom states when the present wording entered into force. A lookup for a past date can therefore show a wording that was not in force on that date. The tool warns about this for every past date. If the date falls in a year before the act behind the wording was issued, the tool shows no text.
- **Lookup by address only.** It does not search the text or answer questions about it.
- **Repeal dates are unknown.** The text names the act that repealed or renumbered a paragraph but not the date it took effect, so the old address is treated as not in force on any date.
- **A wording can be in force before it is applied.** An amending act can enter into force on one date and say, in its transitional provisions, that its changes are applied from a later date. Until then, the older wording is followed, but riksdagen has already removed it from the text, so the tool cannot show it. One example is SFS 2025:729, which amends skollagen (the Education Act). It entered into force on 1 July 2026, but most of it is applied to education from 1 July 2028.
- **`lookup` and `export` only go by the dates in force.** They can return a wording that is not applied yet. They also treat a repealed paragraph as no longer in force, although the act that repealed it may say that it still applies for a time. Neither command warns in either case. `transitional_provisions` returns the transitional provisions of each act as text, without interpreting them.
- **Only skollagen has warnings in the demo.** The demo warns when a wording is in force but not applied yet, and it does so for no other statute. The acts behind these wordings are listed by hand in [scripts/application_dates.yaml](scripts/application_dates.yaml), from the transitional provisions as they stood on 31 December 2026. On that day, skollagen had 1,002 wordings in force, and the demo warned about 102 of them. A newer act gets no warning until someone adds it to the file. Some changes start in different school years for different year groups. They are not in the file, so the demo gives no warning about them.
- **The notes on coming changes are written by hand.** For each amending act listed in [scripts/coming_acts.yaml](scripts/coming_acts.yaml), the page of coming changes says in a few words what the act is about. A note is added when an act is applied later than the day it enters into force, or when the act keeps the older rules for certain cases. The notes are based on the transitional provisions as they stood on 31 December 2026. A newer act is listed with its number and the changed texts, but has no description or note until someone adds it to the file.
- **The summaries of the support rules were written with AI.** No lawyer has reviewed them. They are shorter than the statute text, so exceptions can be missing. Each summary has a fingerprint in [scripts/support_rules.yaml](scripts/support_rules.yaml), a short code calculated from the statute text. When riksdagen changes a paragraph that a summary is based on, the fingerprint no longer matches and the site build fails. Somebody then has to read the paragraph again, correct the summary if needed, and replace the fingerprint. One summary, of the old rule on early support, is based on the text on lagen.nu. The fingerprint does not cover that text, so a change there would not be noticed. Meanwhile the whole demo stays at the last version that was built, so it can be out of date.
- **Annexes are not parsed.** The text of the annexes is missing from the output.
- **One heading per wording.** A wording carries the section heading in force on its first day, or today when the text states no first day. In 17 paragraphs of skollagen and two of socialtjänstlagen the heading changes on a later date while the wording stays the same. A lookup after that date shows the old heading.
- **Some layouts are not read.** Of twelve other statutes, as served on 2026-12-21, six pass every invariant. The other six, among them brottsbalken, inkomstskattelagen and regeringsformen, have violations, described in [docs/METHOD.md](docs/METHOD.md#other-statutes). `sfs-parser parse` lists the violations of any statute and exits with 1 when there are any.
- **Invariants only find inconsistencies.** A wrong text that is consistent with itself passes all of them.

## Possible use

The rows can feed a tool that has to quote the right paragraph in the right wording. One example is a tool for parents preparing for a school meeting about a child with a neurodevelopmental condition, such as ADHD or autism.

## Licence and source

The code is under the [MIT licence](LICENSE). The statute texts come from Sveriges riksdag's open data, which may be used and shared with the source stated. Source: Sveriges riksdag. Swedish statutes are not protected by copyright (9 § upphovsrättslagen, 1960:729). The demo uses the typeface Archivo under the [SIL Open Font License](site/fonts/OFL.txt). This project is not affiliated with or endorsed by Sveriges riksdag.
