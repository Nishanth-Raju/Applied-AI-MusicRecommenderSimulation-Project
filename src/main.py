"""
Command line runner for the Music Recommender Simulation.

Run from the project root with:
    python -m src.main
"""

import logging
import sys

from src.recommender import load_songs, recommend_songs
from src.guardrails import validate_preferences, confidence_score, ValidationError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("recommender.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

SONGS_PATH = "data/songs.csv"
TOP_K = 5

# --- Standard profiles ---
USER_PROFILES = [
    {
        "name": "High-Energy Pop Fan",
        "prefs": {"genre": "pop", "mood": "happy", "energy": 0.9},
    },
    {
        "name": "Chill Lofi Listener",
        "prefs": {"genre": "lofi", "mood": "chill", "energy": 0.35},
    },
    {
        "name": "Deep Rock",
        "prefs": {"genre": "rock", "mood": "intense", "energy": 0.92},
    },
]

# --- Adversarial / edge-case profiles ---
ADVERSARIAL_PROFILES = [
    {
        "name": "ADVERSARIAL: High Energy + Chill Mood (conflicting)",
        "prefs": {"genre": "ambient", "mood": "chill", "energy": 0.95},
    },
    {
        "name": "ADVERSARIAL: Unknown Genre (no genre bonus ever fires)",
        "prefs": {"genre": "hip-hop", "mood": "happy", "energy": 0.8},
    },
]


def print_divider(char: str = "-", width: int = 60) -> None:
    print(char * width)


def print_recommendations(profile_name: str, recs: list, conf: float, conf_note: str) -> None:
    print_divider("=")
    print(f"  Profile: {profile_name}")
    print(f"  Confidence: {conf:.2f}  ({conf_note})")
    print_divider("=")

    for rank, (song, score, explanation) in enumerate(recs, start=1):
        print(f"  #{rank}  {song['title']}  --  {song['artist']}")
        print(
            f"       Genre: {song['genre']}  |  Mood: {song['mood']}  |  Energy: {song['energy']}"
        )
        print(f"       Score: {score:.2f}")
        print(f"       Why:   {explanation}")
        print_divider(width=60)


def run_profile(profile: dict, songs: list, k: int = TOP_K) -> None:
    name = profile["name"]
    prefs = profile["prefs"]

    try:
        validate_preferences(prefs)
    except ValidationError as exc:
        logger.error("Invalid preferences for profile '%s': %s", name, exc)
        print(f"  [SKIPPED] {name}: {exc}")
        return

    conf, conf_note = confidence_score(prefs, songs)
    if conf < 0.5:
        logger.warning("Low confidence (%.2f) for profile '%s' — results may be poor.", conf, name)

    logger.info("Running recommendations for profile: %s", name)
    recs = recommend_songs(prefs, songs, k=k)
    print_recommendations(name, recs, conf, conf_note)
    logger.info("Completed profile: %s | top result: %s (score %.2f)",
                name, recs[0][0]["title"], recs[0][1])


def main() -> None:
    logger.info("VibeFinder 1.0 starting up.")
    songs = load_songs(SONGS_PATH)
    logger.info("Loaded %d songs from %s", len(songs), SONGS_PATH)
    print(f"\nLoaded {len(songs)} songs from catalog.\n")

    print("\n=== STANDARD PROFILES ===\n")
    for profile in USER_PROFILES:
        run_profile(profile, songs, k=TOP_K)

    print("\n=== ADVERSARIAL / EDGE CASE PROFILES ===\n")
    for profile in ADVERSARIAL_PROFILES:
        run_profile(profile, songs, k=3)

    print()
    logger.info("VibeFinder 1.0 finished.")


if __name__ == "__main__":
    main()
