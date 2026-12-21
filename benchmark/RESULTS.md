# Benchmark results

Two runs are reported, and they answer different questions. The pinned corpus makes the result reproducible: the six texts in [`corpus/`](corpus/manifest.yaml) were retrieved from riksdagen in August 2026 and are verified by checksum before every run. The current text shows whether the parser still holds on what riksdagen serves today.

```bash
uv run python -m benchmark.run_benchmark            # pinned corpus: ground truth and invariants
uv run python -m benchmark.run_benchmark --current  # today's text: invariants only
```

## Pinned corpus, v0.1.0

Recorded 2026-12-21.

### Ground truth: skollagen (2010:800), t.o.m. SFS 2026:1621

| Checks | Passed | Total |
|---|---:|---:|
| Ground truth | 59 | 59 |
| Invariants | 40 | 40 |
| **All** | **99** | **99** |

The 59 ground-truth checks compare the parse with [`ground_truth.yaml`](ground_truth.yaml): the header fields, the chapter list, eight paragraphs read from the statute text (wordings, heading, amending act, validity dates and a phrase from each wording) and four addresses that must not exist. The 40 invariant checks need no ground truth:

- no missing paragraph number in any of the 31 chapters that have paragraphs (31 checks)
- no address with two wordings in force on any of three dates (3)
- no repealed provision in force on any of the same dates (3)
- no transitional provisions or annexes inside a provision (1)
- no section heading inside a provision (1)
- no other paragraph's marker inside a provision (1)

### Invariants over every provision

| Statute | t.o.m. SFS | Chapters | Provisions | Multi-wording | Repealed | Gaps | Clashes | Repealed in force | Back matter | Headings in text | Paragraphs in text |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| skollagen (2010:800) | 2026:1621 | 32 | 1203 | 155 | 17 | 0 | 0 | 0 | 0 | 0 | 0 |
| diskrimineringslagen (2008:567) | 2025:736 | 6 | 88 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| förvaltningslagen (2017:900) | 2025:582 | 1 | 49 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| kommunallagen (2017:725) | 2026:836 | 13 | 334 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| socialtjänstlagen (2025:400) | 2026:1652 | 36 | 359 | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| arbetsmiljölagen (1977:1160) | 2026:1001 | 9 | 120 | 2 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | | | **2153** | | | **0** | **0** | **0** | **0** | **0** | **0** |

Dates tested for clashes and repeals: 2026-08-26, 2028-07-01, 2029-01-01.

- **Provisions** counts one row per wording, so a paragraph with two dated wordings counts twice.
- **Multi-wording** counts addresses with more than one wording.
- **Gaps** counts chapters with a missing paragraph number, the sign of a paragraph marker the parser did not see.
- **Clashes** counts addresses with two wordings in force on the same date.
- **Repealed in force** counts provisions in force whose own text opens with `Har upphävts`.
- **Back matter** counts provisions holding an `Övergångsbestämmelser` or `Bilaga` heading.
- **Headings in text** counts provisions that end with a heading of their chapter or hold a `/Rubriken` or `/Kapitlet` line.
- **Paragraphs in text** counts markers of other paragraphs inside a provision, the sign of a lettered paragraph or a second wording the parser did not see.

## Current text

Fetched 2026-12-21.

| Statute | t.o.m. SFS | Chapters | Provisions | Multi-wording | Repealed | Gaps | Clashes | Repealed in force | Back matter | Headings in text | Paragraphs in text |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| skollagen (2010:800) | 2026:1636 | 35 | 1274 | 175 | 17 | 0 | 0 | 0 | 0 | 0 | 0 |
| diskrimineringslagen (2008:567) | 2025:736 | 6 | 88 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| förvaltningslagen (2017:900) | 2025:582 | 1 | 49 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| kommunallagen (2017:725) | 2026:1991 | 13 | 336 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| socialtjänstlagen (2025:400) | 2026:1652 | 36 | 358 | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| arbetsmiljölagen (1977:1160) | 2026:1001 | 9 | 119 | 1 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | | | **2224** | | | **0** | **0** | **0** | **0** | **0** | **0** |

Dates tested for clashes and repeals: 2026-12-21, 2026-08-26, 2028-07-01, 2029-01-01.

Socialtjänstlagen and arbetsmiljölagen carry the same SFS number as their pinned copies, and each has one provision fewer. Riksdagen has removed the wordings of socialtjänstlagen 10 kap. 2 § and arbetsmiljölagen 1 kap. 4 § that stopped applying on 2026-10-01, without changing the number. The SFS number of a consolidation does not identify its text, which is why the corpus is pinned by checksum. It also means a text fetched today cannot say which wording applied on a date before a removed wording stopped applying.

## Baseline: the parser as ported

Recorded 2026-12-21 on the pinned corpus, before any defect was fixed: **93 of 93** checks passed on skollagen (59 ground truth, 34 invariants), with 2,146 provisions and no gaps or clashes across the six statutes. Only the gap and clash invariants existed then. Run on the parser as ported, the invariants added since find 6 repealed in force, 6 back matter, 997 headings in text and 7 paragraphs in text.

Every check passed, and the parser was still wrong in ways those checks could not see. Each defect below has its issue, its fix and, where it could be measured, the invariant that now catches it. The figures are the invariant's count with that one defect present.

| Issue | Defect | How it shows |
|---|---|---|
| [#3](https://github.com/MartinBlomqvistDev/sfs-parser/issues/3) | On Windows, fetched text was written with an extra carriage return on every line | Today's skollagen lost 28 kap.; the pinned texts use LF and never showed it |
| [#4](https://github.com/MartinBlomqvistDev/sfs-parser/issues/4) | A repeal written without parentheses was read as law in force | Repealed in force: 6 (skollagen 7 kap. 11 a and 11 b §§ on three dates) |
| [#5](https://github.com/MartinBlomqvistDev/sfs-parser/issues/5) | The last paragraph of each statute absorbed the transitional provisions and annexes | Back matter: 6, one per statute |
| [#6](https://github.com/MartinBlomqvistDev/sfs-parser/issues/6) | Each paragraph ended with the heading of the next section | Headings in text: 1,033 provisions |
| [#7](https://github.com/MartinBlomqvistDev/sfs-parser/issues/7) | The citation gave a wording's end date as its last day in force, one day late | A unit test; no invariant reads citations |
| [#8](https://github.com/MartinBlomqvistDev/sfs-parser/issues/8) | A re-issued chapter was folded into the one before it | Today's skollagen: 6 clashes on 2026-12-21 and 3 headings in text |
