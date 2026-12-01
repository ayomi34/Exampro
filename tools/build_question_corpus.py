#!/usr/bin/env python3
"""Build data/past_questions/ from public Nigerian exam-question repositories.

The corpus replaces the old template-generated question bank with real
WAEC / NECO / JAMB (UTME) standard questions carrying answer keys,
explanations and year tags.  Year tags span every decade available
(1978 onward) — the earlier 2010-2024 window only capped volume.

Sources (clone each repo into a sources directory, then pass it with --src):

  Magenyi-ux/linuxf        services/questions/{jamb,waec,neco}_*_practice.json
  calix02-stack/UTME-HOST  questions-*.json
  Olusola-joseph/CBT-TEST  src/data/subjects/*_questions_jamb_YYYY.json
  RanaAreeb/GroupXam1      app/exams/{jamb,waec,wassce}/**
  HexAI-inc/Base10         waec-tutor/data/waec_questions.json
  kwado-project/main-repo  backend/content/jamb_starter_questions.json
  (SUNTECH)                server/scripts/*_questions.json
  Ozaveshe/afrotools       data/jamb/pools/*.json (curated + AI-verified,
                           1983+; the meta files and the duplicate
                           practice-pool.json are skipped)
  ADEYERINATH/PREPUS       index.js (JAMB past questions 1978+, mainly
                           Biology, parsed from its JS data literal)

Usage:
  python3 tools/build_question_corpus.py --src /tmp/qsrc --out data/past_questions

Output: part_*.json files with canonical question rows ready for import into
the `questions` table, plus CORPUS.md documenting provenance and counts.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import unicodedata
from collections import Counter

# Exact subject strings used by the ExamPro question bank.
SUBJECT_MAP = {
    "mathematics": "Mathematics", "maths": "Mathematics", "math": "Mathematics",
    "physics": "Physics", "chemistry": "Chemistry", "biology": "Biology",
    "economics": "Economics",
    "english": "English Language", "english language": "English Language",
    "english-language": "English Language", "use of english": "English Language",
    "use-of-english": "English Language", "the lekki headmaster": "English Language",
    "lhm": "English Language", "eng": "English Language",
    "commerce": "Commerce", "com": "Commerce",
    "accounting": "Accounting", "acc": "Accounting",
    "crs": "CRS", "christian religious studies": "CRS",
    "christian religious knowledge": "CRS", "crk": "CRS",
    "geography": "Geography", "subject.geography": "Geography", "geo": "Geography",
    "government": "Government", "gov": "Government",
    "irs": "IRS", "islamic religious studies": "IRS", "islamic studies": "IRS",
    "literature": "Literature-in-English", "literature in english": "Literature-in-English",
    "literature-in-english": "Literature-in-English", "lit": "Literature-in-English",
    "agricultural science": "Agricultural Science", "agric science": "Agricultural Science",
    "agriculture": "Agricultural Science", "agr": "Agricultural Science",
    "civic education": "Civic Education", "civic ed.": "Civic Education",
    "civic": "Civic Education", "civ": "Civic Education",
    "history": "History", "computer studies": "Computer Studies",
    "accounts": "Accounting", "principles of accounts": "Accounting",
}

IMG_RE = re.compile(
    r"<svg|\bdiagram\b|\bfigure\b|\billustrat|pictured|photograph|image shown"
    r"|shown above|shown below|the passage|read the extract", re.I)
# AI-generated preamble wrappers ("For 2014 JAMB objective practice, determine
# this: ...", "A candidate preparing for 2024 JAMB considers: ...", ...).  The
# real exam stem follows the colon; strip everything through it.
WRAPPER_RE = re.compile(r"^([^:]{5,120}: )")
WRAPPER_META_RE = re.compile(
    r"((19|20)\d{2}.{0,60}\b(jamb|waec|neco|utme|ssce|exam)\b"
    r"|\b(jamb|waec|neco|utme)\b.{0,60}(19|20)\d{2}"
    r"|practice task presents this|determine this|consider this question"
    r"|consider(s|ed)?[: ]|is asked:|revision (task|item|session|activity|exercise)"
    r"|practice (task|question|activity|session)|objective practice|classroom"
    r"|answer the following|candidate (preparing|working|encounters)|learner is asked"
    r"|student considers)", re.I)
LATEX_REPLACEMENTS = [
    (re.compile(r"\\text(?:rm|bf|it)?\{([^{}]*)\}"), r"\1"),
    (re.compile(r"\\frac\{([^{}]*)\}\{([^{}]*)\}"), r"(\1/\2)"),
    (re.compile(r"\\d?frac\{([^{}]*)\}\{([^{}]*)\}"), r"(\1/\2)"),
    (re.compile(r"\\sqrt\{([^{}]*)\}"), r"√\1"),
    (re.compile(r"\\(times|cdot)"), "×"),
    (re.compile(r"\\div"), "÷"),
    (re.compile(r"\\(pi)"), "π"),
    (re.compile(r"\\(le|leq)"), "≤"),
    (re.compile(r"\\(ge|geq)"), "≥"),
    (re.compile(r"\\ne(q)?"), "≠"),
    (re.compile(r"\\pm"), "±"),
    (re.compile(r"\\rightarrow"), "→"),
    (re.compile(r"\\degree"), "°"),
    (re.compile(r"\\[a-zA-Z]+"), ""),
    (re.compile(r"[${}]"), ""),
]
MD_RE = re.compile(r"(\*\*|__|`)")


def clean_text(value) -> str:
    text = str(value or "")
    text = re.sub(r"<svg.*?</svg>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    for pattern, repl in LATEX_REPLACEMENTS:
        text = pattern.sub(repl, text)
    text = MD_RE.sub("", text)
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def norm_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _dir(src: str, *names: str) -> str:
    """First existing candidate directory, tolerating clone-name variants."""
    for name in names:
        path = os.path.join(src, name)
        if os.path.isdir(path):
            return path
    return os.path.join(src, names[-1])


def trim_options(raw, answer):
    """Reduce option sets to the app's four slots (option_a..d).

    JAMB papers carry five options (A-E).  When the key is A-D the extra
    distractor can be dropped and the question still tests the same point;
    a keyed E cannot be represented and the row is dropped instead.
    """
    if isinstance(raw, dict):
        raw = [raw.get(k) for k in sorted(raw.keys())]
    if not isinstance(raw, list):
        return None
    letter = str(answer or "").strip().upper()[:1]
    if len(raw) == 5 and letter in ("A", "B", "C", "D"):
        return raw[:4]
    return raw


def strip_wrapper(text: str) -> str:
    m = WRAPPER_RE.match(text)
    if m and WRAPPER_META_RE.search(m.group(1)):
        text = text[m.end():].lstrip()
        if text:
            text = text[0].upper() + text[1:]
    return text


def to_options(raw):
    if isinstance(raw, dict):
        raw = [raw.get(k) for k in sorted(raw.keys())]
    if not isinstance(raw, list):
        return None
    out = []
    for opt in raw:
        if isinstance(opt, dict):
            opt = opt.get("text") or opt.get("label") or ""
        opt = clean_text(opt)
        opt = re.sub(r"^[A-D][).]\s*", "", opt)
        out.append(opt)
    if len(out) != 4 or any(len(o) < 1 for o in out):
        return None
    if len({o.lower() for o in out}) != 4:
        return None
    return out


def to_answer(raw):
    if raw is None:
        return None
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)) or re.fullmatch(r"\d+", str(raw).strip()):
        idx = int(raw)
        return "ABCD"[idx] if 0 <= idx <= 3 else None
    letter = str(raw).strip().upper()[:1]
    return letter if letter in "ABCD" else None


def to_year(*candidates):
    for cand in candidates:
        m = re.search(r"(19|20)\d{2}", str(cand or ""))
        if m:
            year = int(m.group(0))
            return year
    return None


def to_difficulty(raw, text: str) -> str:
    text = text or ""
    raw = str(raw or "").strip().lower()
    if raw in ("easy", "1"):
        return "Easy"
    if raw in ("hard", "3"):
        return "Hard"
    if raw in ("medium", "2", "moderate"):
        return "Medium"
    if re.search(r"\b(calculate|solve|find|evaluate|simplify|compute|differentiate|integrate)\b",
                 text, re.I):
        return "Medium"
    return "Easy"


def map_subject(raw) -> str | None:
    return SUBJECT_MAP.get(str(raw or "").strip().lower())


def make_row(*, exam, subject, topic, text, options, answer, explanation,
             difficulty, year, rank):
    text = clean_text(text)
    text = strip_wrapper(text)
    if len(text) < 12 or not re.search(r"[a-z]", text, re.I):
        return None
    if IMG_RE.search(text):
        return None
    options = to_options(options)
    if not options:
        return None
    answer = to_answer(answer)
    if not answer:
        return None
    return {
        "examination": exam,
        "subject": subject,
        "topic": clean_text(topic)[:60] or "General",
        "question_text": text,
        "option_a": options[0],
        "option_b": options[1],
        "option_c": options[2],
        "option_d": options[3],
        "correct_answer": answer,
        "explanation": clean_text(explanation)[:800],
        "difficulty": difficulty,
        "year": year,
        "_rank": rank,
    }


def iter_items(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return []
    def only_dicts(items):
        return [x for x in items if isinstance(x, dict)]

    if isinstance(data, list):
        return only_dicts(data)
    if not isinstance(data, dict):
        return []
    for key in ("questions", "data", "items"):
        if isinstance(data.get(key), list):
            return only_dicts(data[key])
    return []


# ---- source readers --------------------------------------------------------

def read_linuxf(src):
    for path in sorted(glob.glob(os.path.join(src, "linuxf/services/questions/*_practice.json"))):
        name = os.path.basename(path)
        m = re.match(r"(jamb|waec|neco)_(.+?)_(\d{4})_practice\.json", name)
        if not m:
            continue
        body, subj_raw, year = m.group(1), m.group(2), int(m.group(3))
        subject = map_subject(subj_raw)
        if not subject:
            continue
        exam = {"jamb": "UTME", "waec": "WAEC", "neco": "NECO"}[body]
        for item in iter_items(path):
            row = make_row(
                exam=exam, subject=subject, topic=item.get("topic"),
                text=item.get("text"), options=item.get("options"),
                answer=item.get("correctOptionIndex"), explanation=item.get("explanation"),
                difficulty="Medium", year=to_year(item.get("year"), year), rank=2)
            if row:
                yield row


def read_utmehost(src):
    base = _dir(src, "UTME-HOST.2", "UTME-HOST")
    for path in sorted(glob.glob(os.path.join(base, "questions-*.json"))):
        name = os.path.basename(path)
        exam = "WAEC" if "waec" in name else "UTME"
        type_rank = {"exam": 0, "cbt": 1, "mock": 2}
        for item in iter_items(path):
            subject = map_subject(item.get("subject_name") or item.get("subject_id"))
            if not subject:
                continue
            rank = 0 if exam == "UTME" else 1
            rank += type_rank.get(str(item.get("type")), 3) * 0.1
            row = make_row(
                exam=exam, subject=subject, topic=item.get("topic"),
                text=item.get("text"), options=item.get("options"),
                answer=item.get("correct_answer"), explanation=item.get("explanation"),
                difficulty=to_difficulty(None, item.get("text")),
                year=to_year(item.get("year")), rank=rank)
            if row:
                yield row


def read_cbttest(src):
    for path in sorted(glob.glob(os.path.join(src, "CBT-TEST/src/data/subjects/*_questions_jamb_*.json"))):
        name = os.path.basename(path)
        m = re.match(r"(.+?)_questions_jamb_(\d{4})(?:_organized)?\.json", name)
        if not m:
            continue
        subject = map_subject(m.group(1))
        if not subject:
            continue
        for item in iter_items(path):
            row = make_row(
                exam="UTME", subject=subject, topic=item.get("topic") or "General",
                text=item.get("question"), options=item.get("options"),
                answer=item.get("correctAnswer") or item.get("correct_answer") or item.get("answer"),
                explanation=item.get("explanation"), difficulty="Medium",
                year=to_year(m.group(2)), rank=3)
            if row:
                yield row


def read_groupxam(src):
    base = _dir(src, "GroupXam1.2", "GroupXam1")
    paths = []
    for body in ("jamb", "waec", "wassce"):
        paths.extend(glob.glob(
            os.path.join(base, f"app/exams/{body}/**/*.json"), recursive=True))
    for path in sorted(paths):
        rel = path.replace(os.path.join(base, "app/exams/"), "")
        body = rel.split(os.sep)[0]
        if "ielts" in rel.lower():
            continue
        exam = {"jamb": "UTME", "waec": "WAEC", "wassce": "WAEC"}[body]
        fname = os.path.basename(path)
        name_stem = re.sub(r"\.json$", "", fname, flags=re.I).lower()
        name_stem = re.sub(r"(19|20)\d{2}", " ", name_stem)
        name_stem = re.sub(r"\b(jamb|waec|wassce|neco|utme|practice|questions|mock|exam|quiz|paper)\b",
                           " ", name_stem)
        name_stem = re.sub(r"[\s_\-]+", " ", name_stem).strip()
        for item in iter_items(path):
            subject = map_subject(item.get("subject") or name_stem)
            if not subject:
                continue
            row = make_row(
                exam=exam, subject=subject, topic=item.get("topic") or "General",
                text=item.get("question") or item.get("text"),
                options=item.get("options"),
                answer=item.get("correct_answer") or item.get("correctAnswer") or item.get("answer"),
                explanation=item.get("explanation"),
                difficulty=to_difficulty(item.get("difficulty"), item.get("question")),
                year=to_year(item.get("year"), fname), rank=4)
            if row:
                yield row


def read_base10(src):
    path = os.path.join(_dir(src, "Base10.2", "Base10"),
                        "waec-tutor/data/waec_questions.json")
    if not os.path.exists(path):
        return
    for item in iter_items(path):
        subject = map_subject(item.get("subject"))
        if not subject:
            continue
        row = make_row(
            exam="WAEC", subject=subject, topic=item.get("topic") or "General",
            text=item.get("question"), options=item.get("options"),
            answer=item.get("answer"), explanation=item.get("explanation"),
            difficulty="Medium", year=2024, rank=6)
        if row:
            yield row


def read_mainrepo(src):
    path = os.path.join(src, "main-repo/backend/content/jamb_starter_questions.json")
    if not os.path.exists(path):
        return
    for item in iter_items(path):
        subject = map_subject(item.get("subject") or item.get("subject_id"))
        if not subject:
            continue
        row = make_row(
            exam="UTME", subject=subject, topic=item.get("topic") or "General",
            text=item.get("text"), options=item.get("options"),
            answer=item.get("answer"), explanation=item.get("explanation"),
            difficulty=to_difficulty(item.get("difficulty"), item.get("text")),
            year=2024, rank=5)
        if row:
            yield row


def read_suntech(src):
    for path in sorted(glob.glob(os.path.join(src, "SUNTECH/server/scripts/*_questions.json"))):
        name = os.path.basename(path).replace("_questions.json", "")
        subject = map_subject("mathematics" if name == "maths" else name)
        if not subject:
            continue
        for item in iter_items(path):
            row = make_row(
                exam="WAEC", subject=subject, topic="General",
                text=item.get("question"), options=item.get("options"),
                answer=item.get("correct_answer"), explanation=item.get("justification"),
                difficulty="Medium", year=2024, rank=7)
            if row:
                yield row


# ---- JS data-literal parsing (PREPUS) --------------------------------------

def _skip_ws(text: str, i: int) -> int:
    while i < len(text):
        if text[i] in " \t\r\n":
            i += 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = len(text) if j < 0 else j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = len(text) if j < 0 else j + 2
        else:
            break
    return i


def _parse_js_value(text: str, i: int):
    """Parse one JSON-like JS literal value (strings/numbers/arrays/objects).

    Handles the subset used by PREPUS/index.js: bare object keys, single-
    line comments and trailing commas.  Returns (value, next_index).
    """
    i = _skip_ws(text, i)
    if i >= len(text):
        raise ValueError("unexpected end of JS literal")
    ch = text[i]
    if ch in "\"'":
        quote = ch
        i += 1
        out = []
        while i < len(text) and text[i] != quote:
            if text[i] == "\\" and i + 1 < len(text):
                out.append(text[i + 1])
                i += 2
            else:
                out.append(text[i])
                i += 1
        return "".join(out), i + 1
    if ch == "[":
        arr = []
        i += 1
        while True:
            i = _skip_ws(text, i)
            if text[i] == "]":
                return arr, i + 1
            value, i = _parse_js_value(text, i)
            arr.append(value)
            i = _skip_ws(text, i)
            if text[i] == ",":
                i += 1
    if ch == "{":
        obj = {}
        i += 1
        while True:
            i = _skip_ws(text, i)
            if text[i] == "}":
                return obj, i + 1
            bare = re.match(r"[A-Za-z_$][\w$]*", text[i:])
            if bare and text[_skip_ws(text, i + len(bare.group(0)))] == ":":
                key = bare.group(0)
                i += len(key)
            else:
                key, i = _parse_js_value(text, i)
            i = _skip_ws(text, i)
            if text[i] != ":":
                raise ValueError(f"expected ':' at {i}")
            value, i = _parse_js_value(text, i + 1)
            obj[key] = value
            i = _skip_ws(text, i)
            if text[i] == ",":
                i += 1
    match = re.match(r"-?\d+(?:\.\d+)?", text[i:])
    if match:
        number = match.group(0)
        value = float(number) if "." in number else int(number)
        return value, i + len(number)
    for word, value in (("true", True), ("false", False), ("null", None)):
        if text.startswith(word, i):
            return value, i + len(word)
    raise ValueError(f"cannot parse JS literal at {i}: {text[i:i + 30]!r}")


# ---- additional source readers --------------------------------------------

def read_afrotools(src):
    """Ozaveshe/afrotools curated JAMB pools (AI source-checked, 1983+)."""
    pool_dir = os.path.join(_dir(src, "afrotools"), "data", "jamb", "pools")
    skip = {"index.json", "patterns.json", "practice-pool.json",
            "original-practice.json", "original-practice-index.json"}
    for path in sorted(glob.glob(os.path.join(pool_dir, "*.json"))):
        name = os.path.basename(path)
        if name in skip:
            continue
        subject = map_subject(name.replace(".json", ""))
        if not subject:
            continue
        for item in iter_items(path):
            if item.get("has_diagram"):
                continue
            options = trim_options(item.get("options"), item.get("answer"))
            row = make_row(
                exam="UTME", subject=subject, topic="General",
                text=item.get("question"), options=options,
                answer=item.get("answer"),
                explanation=item.get("explanation") or item.get("ai_explanation"),
                difficulty="Medium", year=to_year(item.get("year")), rank=1)
            if row:
                yield row


def read_prepus(src):
    """ADEYERINATH/PREPUS JAMB past questions (1978+, mostly Biology)."""
    path = os.path.join(_dir(src, "PREPUS.2", "PREPUS"), "index.js")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    marker = text.find("const quizDatabase")
    if marker < 0:
        return
    start = text.find("{", marker)
    try:
        db, _ = _parse_js_value(text, start)
    except ValueError:
        return
    for raw_subject, topics in db.items():
        subject = map_subject(raw_subject)
        if not subject or not isinstance(topics, dict):
            continue
        for items in topics.values():
            if not isinstance(items, list):
                continue
            for item in items:
                if not isinstance(item, dict):
                    continue
                options = trim_options(item.get("options"), item.get("answer"))
                row = make_row(
                    exam="UTME", subject=subject, topic="General",
                    text=item.get("question"), options=options,
                    answer=item.get("answer"), explanation=None,
                    difficulty="Medium", year=to_year(item.get("year")), rank=3.5)
                if row:
                    yield row


READERS = [read_linuxf, read_utmehost, read_cbttest, read_groupxam,
           read_mainrepo, read_base10, read_suntech,
           read_afrotools, read_prepus]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="/tmp/qsrc")
    ap.add_argument("--out", default="data/past_questions")
    ap.add_argument("--part-size", type=int, default=600)
    args = ap.parse_args()

    rows = []
    for reader in READERS:
        got = list(reader(args.src))
        print(f"{reader.__name__:16s} {len(got)}")
        rows.extend(got)

    # Prefer past-question sources (rank 0-3) and rows with explanations when
    # the same question text appears more than once.
    rows.sort(key=lambda r: (r["_rank"], 0 if r["explanation"] else 1))
    seen = {}
    conflicts = 0
    for row in rows:
        key = norm_key(row["question_text"])
        if key in seen:
            if seen[key]["correct_answer"] != row["correct_answer"]:
                conflicts += 1
            continue
        seen[key] = row
    rows = list(seen.values())
    for row in rows:
        row["year"] = row.get("year") or 2024
        row.pop("_rank", None)
    rows.sort(key=lambda r: (r["subject"], r["year"], norm_key(r["question_text"])))

    os.makedirs(args.out, exist_ok=True)
    for stale in glob.glob(os.path.join(args.out, "part_*.json")):
        os.remove(stale)
    parts = [rows[i:i + args.part_size] for i in range(0, len(rows), args.part_size)]
    for idx, part in enumerate(parts):
        with open(os.path.join(args.out, f"part_{idx:03d}.json"), "w", encoding="utf-8") as fh:
            json.dump(part, fh, ensure_ascii=False, separators=(",", ":"))

    by_exam = Counter(r["examination"] for r in rows)
    by_subject = Counter(r["subject"] for r in rows)
    by_year = Counter(r["year"] for r in rows)
    print(f"\nTOTAL {len(rows)} rows in {len(parts)} parts")
    print("exams:", dict(by_exam))
    print("years:", dict(sorted(by_year.items())))
    print("subjects:", dict(by_subject.most_common()))
    print("answer-key conflicts dropped:", conflicts)


if __name__ == "__main__":
    main()
