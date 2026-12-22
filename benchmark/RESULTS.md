# Benchmark results

Two runs are reported. The pinned corpus makes the result reproducible: the six texts in [`corpus/`](corpus/manifest.yaml) were retrieved from riksdagen in August 2026 and are verified by checksum before every run. The current text shows whether the parser still holds on what riksdagen serves today.

```bash
uv run python -m benchmark.run_benchmark            # pinned corpus: ground truth and invariants
uv run python -m benchmark.run_benchmark --current  # today's text: invariants only
```

## Pinned corpus, v0.1.0

Recorded 2026-12-22.

### Ground truth: skollagen (2010:800), consolidated through SFS 2026:1621

| Checks | Passed | Total |
|---|---:|---:|
| Ground truth | 59 | 59 |
| Invariants | 44 | 44 |
| **All** | **103** | **103** |

The 59 ground-truth checks compare the parse with [`ground_truth.yaml`](ground_truth.yaml): the header fields, the chapter list, eight paragraphs read from the statute text (wordings, heading, amending act, validity dates and a phrase from each wording) and four addresses that must not exist. The 44 invariant checks need no ground truth:

- no missing chapter number (1)
- no missing paragraph number in any of the 31 chapters that have paragraphs (31 checks)
- no address with two wordings in force on any of three dates (3)
- no repealed or renumbered provision in force on any of the same dates (3)
- no transitional provisions or annexes inside a provision (1)
- no section heading inside a provision (1)
- no provision without the heading it sits under (1)
- no other paragraph's marker inside a provision (1)
- no validity marker inside a provision (1)
- no provision that ends with an amending act the parser did not read (1)

### Invariants over every provision

| Statute | Consolidated through | Chapters | Provisions | Several wordings | Repealed | Missing chapters | Gaps | Clashes | Repealed in force | Back matter | Headings in text | Missing headings | Paragraphs in text | Markers in text | Unread acts |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| skollagen (2010:800) | 2026:1621 | 32 | 1203 | 155 | 17 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| diskrimineringslagen (2008:567) | 2025:736 | 6 | 88 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| förvaltningslagen (2017:900) | 2025:582 | 1 | 49 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| kommunallagen (2017:725) | 2026:836 | 13 | 334 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| socialtjänstlagen (2025:400) | 2026:1652 | 36 | 359 | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| arbetsmiljölagen (1977:1160) | 2026:1001 | 9 | 120 | 2 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | | | **2153** | | | **0** | **0** | **0** | **0** | **0** | **0** | **0** | **0** | **0** | **0** |

Dates tested for clashes and repeals: 2026-08-26, 2028-07-01, 2029-01-01.

- **Provisions** counts one row per wording, so a paragraph with two dated wordings counts twice.
- **Several wordings** counts addresses with more than one wording.
- **Missing chapters** counts chapter numbers between 1 and the last that the parser found no heading for.
- **Gaps** counts chapters with a missing paragraph number, the sign of a paragraph marker the parser did not see.
- **Clashes** counts addresses with two wordings in force on the same date, once for each date tested.
- **Repealed in force** counts provisions in force whose own text opens by saying that they have been repealed or renumbered, once for each date tested. Five such paragraphs on three dates count as 15.
- **Back matter** counts provisions holding an `Övergångsbestämmelser` or `Bilaga` heading.
- **Headings in text** counts provisions that do not end as a paragraph does, or that hold a `/Rubriken` or `/Kapitlet` line.
- **Missing headings** counts provisions without a heading although an earlier one in the chapter, which begins no later, has one.
- **Paragraphs in text** counts markers of other paragraphs inside a provision, the sign of a lettered paragraph or a second wording the parser did not see.
- **Markers in text** counts provisions whose text holds a validity marker.
- **Unread acts** counts provisions that end with an act the parser did not read.

## Current text

Fetched 2026-12-21.

| Statute | Consolidated through | Chapters | Provisions | Several wordings | Repealed | Missing chapters | Gaps | Clashes | Repealed in force | Back matter | Headings in text | Missing headings | Paragraphs in text | Markers in text | Unread acts |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| skollagen (2010:800) | 2026:1636 | 35 | 1274 | 175 | 17 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| diskrimineringslagen (2008:567) | 2025:736 | 6 | 88 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| förvaltningslagen (2017:900) | 2025:582 | 1 | 49 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| kommunallagen (2017:725) | 2026:1991 | 13 | 336 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| socialtjänstlagen (2025:400) | 2026:1652 | 36 | 358 | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| arbetsmiljölagen (1977:1160) | 2026:1001 | 9 | 119 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | | | **2224** | | | **0** | **0** | **0** | **0** | **0** | **0** | **0** | **0** | **0** | **0** |

Dates tested for clashes and repeals: 2026-12-21, 2026-08-26, 2028-07-01, 2029-01-01.

Socialtjänstlagen and arbetsmiljölagen carry the same SFS number as their pinned copies, and each has one provision fewer. Riksdagen has removed the wordings of socialtjänstlagen 10 kap. 2 § and arbetsmiljölagen 1 kap. 4 § that stopped applying on 2026-10-01, without changing the number. The SFS number of a consolidation does not identify its text, which is why the corpus is pinned by checksum. For the same reason, a text fetched today may lack the wording that applied on a past date.

## Baseline: the first version of the parser in this repository

Recorded 2026-12-21 on the pinned corpus, before any defect was fixed: **93 of 93** checks passed on skollagen (59 ground truth, 34 invariants), with 2,146 provisions and no gaps or clashes across the six statutes. Only the gap and clash invariants existed then. Run on that version, the invariants added since find 15 repealed in force, 6 back matter, 1,121 headings in text, 850 missing headings, 7 paragraphs in text, 1 marker in text and 1 unread act.

None of the 93 checks covered these defects. [docs/METHOD.md](../docs/METHOD.md#in-this-repository) lists each defect with its issue and how it shows.
