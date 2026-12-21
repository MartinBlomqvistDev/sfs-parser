# Benchmark results

## Baseline: the parser as ported, pinned corpus

Recorded 2026-12-21 on the six consolidations pinned in [`corpus/`](corpus/manifest.yaml), retrieved from riksdagen in August 2026. Reproduce with:

```bash
uv run python -m benchmark.run_benchmark
```

### Ground truth: skollagen (2010:800), t.o.m. SFS 2026:1621

| Checks | Passed | Total |
|---|---:|---:|
| Ground truth | 59 | 59 |
| Invariants | 34 | 34 |
| **All** | **93** | **93** |

The 59 ground-truth checks compare the parse with [`ground_truth.yaml`](ground_truth.yaml): the header fields, the chapter list, eight provisions read by hand (wordings, heading, amending act, validity dates and a phrase from each wording) and four addresses that must not exist. The 34 invariant checks need no ground truth: no missing paragraph number in any of the 31 chapters that have paragraphs, and no address with two wordings in force on any of three probe dates.

### Invariants over every provision

| Statute | t.o.m. SFS | Chapters | Provisions | Multi-wording | Repealed | Gaps | Clashes |
|---|---|---:|---:|---:|---:|---:|---:|
| skollagen (2010:800) | 2026:1621 | 32 | 1199 | 152 | 16 | 0 | 0 |
| diskrimineringslagen (2008:567) | 2025:736 | 6 | 88 | 1 | 0 | 0 | 0 |
| förvaltningslagen (2017:900) | 2025:582 | 1 | 49 | 0 | 0 | 0 | 0 |
| kommunallagen (2017:725) | 2026:836 | 13 | 334 | 0 | 1 | 0 | 0 |
| socialtjänstlagen (2025:400) | 2026:1652 | 36 | 359 | 23 | 0 | 0 | 0 |
| arbetsmiljölagen (1977:1160) | 2026:1001 | 9 | 117 | 2 | 4 | 0 | 0 |
| **Total** | | | **2146** | | | **0** | **0** |

- **Provisions** counts one row per wording, so a paragraph with two dated wordings counts twice.
- **Multi-wording** counts addresses with more than one wording.
- **Gaps** counts chapters with a missing paragraph number, the signature of a paragraph marker the parser did not see.
- **Clashes** counts addresses with two wordings in force on the same date, summed over 2026-08-26, 2028-07-01 and 2029-01-01.

### What this baseline does not show

Every check passes, and the parser still has defects that none of these checks can see. Each has its own issue: [#3](https://github.com/MartinBlomqvistDev/sfs-parser/issues/3), [#4](https://github.com/MartinBlomqvistDev/sfs-parser/issues/4), [#5](https://github.com/MartinBlomqvistDev/sfs-parser/issues/5), [#6](https://github.com/MartinBlomqvistDev/sfs-parser/issues/6), [#7](https://github.com/MartinBlomqvistDev/sfs-parser/issues/7) and [#8](https://github.com/MartinBlomqvistDev/sfs-parser/issues/8). The result is recorded here before they are fixed, so the change can be measured.
