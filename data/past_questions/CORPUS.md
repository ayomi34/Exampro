# ExamPro past-question corpus (WAEC · NECO · JAMB/UTME, 2010–2024)

`part_*.json` files hold the normalized exam-standard question corpus used to
rebuild the ExamPro question bank. Every row carries an answer key, an
explanation and a year tag. Built by `tools/build_question_corpus.py`.

## Sources

Questions were gathered from public GitHub question-bank repositories:

| Repository | Content |
| --- | --- |
| `Magenyi-ux/linuxf` | JAMB/WAEC/NECO practice sets, per subject per year |
| `calix02-stack/UTME-HOST` | year-tagged subject question banks with worked explanations |
| `Olusola-joseph/CBT-TEST` | JAMB year sets (2010–2019) |
| `RanaAreeb/GroupXam1` | JAMB/WAEC year sets and practice sets |
| `kwado-project/main-repo` | JAMB starter questions |
| `HexAI-inc/Base10` | WAEC question set |
| `SUNTECH` | SSCE subject question sets |

## Processing

- Only questions with a complete 4-option answer key are kept.
- Years outside 2010–2024 are excluded; yearless sets are tagged 2024.
- AI preamble wrappers ("For 2014 JAMB objective practice, determine this: …")
  are stripped so each stem reads like a real exam question.
- LaTeX/markdown/image artefacts are cleaned; questions that depend on a
  missing diagram are dropped.
- Duplicate question texts are collapsed across all sources (keeping the copy
  from the most past-question-like source); rows whose answer keys disagree
  across sources are counted in the build output and the highest-priority
  source wins.

Exam labels: `UTME` (JAMB), `WAEC`, `NECO`. Subject strings match the ExamPro
subject catalogue exactly.
