# ExamPro past-question corpus (WAEC · NECO · JAMB/UTME, 1978–2026)

`part_*.json` files hold the normalized exam-standard question corpus used to
rebuild the ExamPro question bank. Every row carries an answer key, an
explanation and a year tag. Built by `tools/build_question_corpus.py`.

Current build: **27,678 rows** — UTME 25,078 · WAEC 2,129 · NECO 471 — with
year tags from 1978 to 2026 (yearless sets are tagged 2024).

## Sources

Questions were gathered from public GitHub question-bank repositories:

| Repository | Content |
| --- | --- |
| `Magenyi-ux/linuxf` | JAMB/WAEC/NECO practice sets, per subject per year |
| `calix02-stack/UTME-HOST` | year-tagged subject question banks with worked explanations |
| `Olusola-joseph/CBT-TEST` | JAMB year sets (1983–2019) |
| `RanaAreeb/GroupXam1` | JAMB/WAEC year sets and practice sets |
| `kwado-project/main-repo` | JAMB starter questions |
| `HexAI-inc/Base10` | WAEC question set |
| `SUNTECH` | SSCE subject question sets |
| `Ozaveshe/afrotools` | curated JAMB pools 1983+, AI source-checked and content-hashed (7,927 rows kept) |
| `ADEYERINATH/PREPUS` | JAMB past questions 1978+ (mostly Biology, year:question tags) |

## Processing

- Only questions with a complete 4-option answer key are kept.
- Year tags are kept for every decade available (1978 onward); yearless sets
  are tagged 2024. (An earlier build clipped to 2010–2024; that window is
  gone so the bank can hold enough questions.)
- JAMB papers that carry five options (A–E) are kept when the key is A–D —
  the extra distractor is dropped and the keyed answer is preserved. Rows
  keyed to option E cannot be represented and are dropped.
- AI preamble wrappers ("For 2014 JAMB objective practice, determine this: …")
  are stripped so each stem reads like a real exam question.
- LaTeX/markdown/image artefacts are cleaned; questions that depend on a
  missing diagram are dropped.
- Duplicate question texts are collapsed across all sources (keeping the copy
  from the most past-question-like source); rows whose answer keys disagree
  across sources are counted in the build output and the highest-priority
  source wins (1,587 conflicts dropped in the current build).

Exam labels: `UTME` (JAMB), `WAEC`, `NECO`. Subject strings match the ExamPro
subject catalogue exactly.
