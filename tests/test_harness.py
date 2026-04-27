"""
Automated test harness for VibeFinder 1.0.

Runs predefined test cases end-to-end and prints a structured
pass/fail summary with confidence ratings. Exit code 1 if any
case fails.

Run with:
    python -m tests.test_harness
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.recommender import load_songs, recommend_songs
from src.guardrails import validate_preferences, confidence_score, ValidationError

SONGS_PATH = "data/songs.csv"

# ---------------------------------------------------------------------------
# Test cases
# Each case has: name, prefs, expected_top_genre (or None), min_confidence,
# expect_valid (True = should pass validation, False = should raise)
# ---------------------------------------------------------------------------
TEST_CASES = [
    {
        "name": "TC-01: High-Energy Pop Fan",
        "prefs": {"genre": "pop", "mood": "happy", "energy": 0.9},
        "expected_top_genre": "pop",
        "min_confidence": 0.7,
        "expect_valid": True,
    },
    {
        "name": "TC-02: Chill Lofi Listener",
        "prefs": {"genre": "lofi", "mood": "chill", "energy": 0.35},
        "expected_top_genre": "lofi",
        "min_confidence": 0.7,
        "expect_valid": True,
    },
    {
        "name": "TC-03: Deep Rock",
        "prefs": {"genre": "rock", "mood": "intense", "energy": 0.92},
        "expected_top_genre": "rock",
        "min_confidence": 0.7,
        "expect_valid": True,
    },
    {
        "name": "TC-04: Unknown Genre (cold-start)",
        "prefs": {"genre": "hip-hop", "mood": "happy", "energy": 0.8},
        "expected_top_genre": None,  # no expectation — genre won't match
        "min_confidence": 0.0,       # confidence will be low, that's expected
        "expect_valid": True,
    },
    {
        "name": "TC-05: Conflicting preferences (high energy + chill mood)",
        "prefs": {"genre": "ambient", "mood": "chill", "energy": 0.95},
        "expected_top_genre": None,
        "min_confidence": 0.0,
        "expect_valid": True,
    },
    {
        "name": "TC-06: GUARDRAIL - energy out of range",
        "prefs": {"genre": "pop", "mood": "happy", "energy": 1.5},
        "expected_top_genre": None,
        "min_confidence": 0.0,
        "expect_valid": False,
    },
    {
        "name": "TC-07: GUARDRAIL - missing mood field",
        "prefs": {"genre": "pop", "energy": 0.8},
        "expected_top_genre": None,
        "min_confidence": 0.0,
        "expect_valid": False,
    },
    {
        "name": "TC-08: GUARDRAIL - empty genre string",
        "prefs": {"genre": "", "mood": "chill", "energy": 0.5},
        "expected_top_genre": None,
        "min_confidence": 0.0,
        "expect_valid": False,
    },
]


def run_harness(songs: list) -> None:
    passed = 0
    failed = 0
    results = []

    for tc in TEST_CASES:
        name = tc["name"]
        prefs = tc["prefs"]
        expect_valid = tc["expect_valid"]

        # --- validation check ---
        try:
            validate_preferences(prefs)
            validation_ok = True
        except ValidationError as exc:
            validation_ok = False
            validation_msg = str(exc)

        if not expect_valid:
            # We expected a ValidationError
            if not validation_ok:
                results.append((name, "PASS", f"Correctly rejected: {validation_msg}", None))
                passed += 1
            else:
                results.append((name, "FAIL", "Expected ValidationError but none raised", None))
                failed += 1
            continue

        if not validation_ok:
            results.append((name, "FAIL", f"Unexpected ValidationError: {validation_msg}", None))
            failed += 1
            continue

        # --- confidence check ---
        conf, conf_note = confidence_score(prefs, songs)

        # --- recommendation check ---
        recs = recommend_songs(prefs, songs, k=5)
        top_song, top_score, _ = recs[0]

        genre_check = True
        genre_msg = ""
        if tc["expected_top_genre"] is not None:
            if top_song["genre"].lower() != tc["expected_top_genre"].lower():
                genre_check = False
                genre_msg = (f"expected top genre '{tc['expected_top_genre']}' "
                             f"but got '{top_song['genre']}' ({top_song['title']})")

        conf_check = conf >= tc["min_confidence"]
        conf_msg = f"confidence {conf:.2f} (required >= {tc['min_confidence']:.2f})"

        if genre_check and conf_check:
            note = f"top='{top_song['title']}' score={top_score:.2f} | {conf_msg} | {conf_note}"
            results.append((name, "PASS", note, conf))
            passed += 1
        else:
            issues = []
            if not genre_check:
                issues.append(genre_msg)
            if not conf_check:
                issues.append(conf_msg)
            results.append((name, "FAIL", " | ".join(issues), conf))
            failed += 1

    # --- print report ---
    print("\n" + "=" * 70)
    print("  VIBEFINDER 1.0 — TEST HARNESS REPORT")
    print("=" * 70)
    for name, status, note, conf in results:
        icon = "+" if status == "PASS" else "x"
        conf_str = f"  [conf={conf:.2f}]" if conf is not None else ""
        print(f"  {icon} [{status}]{conf_str}  {name}")
        print(f"         {note}")
    print("-" * 70)
    total = passed + failed
    avg_conf = sum(r[3] for r in results if r[3] is not None)
    n_conf = sum(1 for r in results if r[3] is not None)
    avg_str = f"{avg_conf/n_conf:.2f}" if n_conf else "N/A"
    print(f"  Results: {passed}/{total} passed  |  Average confidence: {avg_str}")
    print("=" * 70 + "\n")

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    songs = load_songs(SONGS_PATH)
    run_harness(songs)
