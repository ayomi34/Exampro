"""DEPRECATED — superseded by the Supabase question bank (2026).

This script previously generated the local ``data/sample_data/questions.json``
bank. That bank has been retired and replaced with:

* ~24,900 curriculum-syllabus questions hosted in the Supabase ``questions``
  table (all UTME/WAEC/NECO subjects, zero duplicates).
* ``data/sample_data/questions.json`` now contains only the deterministic
  360-row desktop seed subset (20 questions per subject, ``legacy_id`` 1-360)
  that offline mode and the test-suite consume. The sync service re-links
  each seeded row to its cloud counterpart via ``legacy_id``.

Do not regenerate the question bank with this script. All new questions are
authored and deduplicated directly in Supabase.
"""

if __name__ == "__main__":
    raise SystemExit(
        "generate_questions.py is retired: the question bank lives in Supabase. "
        "data/sample_data/questions.json is maintained as a 360-row seed subset."
    )
