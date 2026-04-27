"""
Guardrails and confidence scoring for VibeFinder 1.0.

Validates user input before it reaches the recommender and produces a
confidence score (0.0–1.0) that communicates how well a recommendation
session is likely to perform given the current catalog.
"""

import logging
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

# Valid values drawn from data/songs.csv
KNOWN_GENRES = {"pop", "lofi", "rock", "ambient", "jazz", "synthwave", "indie pop", "folk", "electronic"}
KNOWN_MOODS = {"happy", "chill", "intense", "relaxed", "focused", "moody"}


class ValidationError(ValueError):
    """Raised when a user preference dict fails validation."""


def validate_preferences(prefs: Dict) -> None:
    """
    Raise ValidationError if any required field is missing or out of range.

    Required keys: genre (str), mood (str), energy (float 0–1).
    """
    missing = [k for k in ("genre", "mood", "energy") if k not in prefs]
    if missing:
        raise ValidationError(f"Missing required preference fields: {missing}")

    energy = prefs["energy"]
    try:
        energy = float(energy)
    except (TypeError, ValueError):
        raise ValidationError(f"'energy' must be a number, got {energy!r}")
    if not 0.0 <= energy <= 1.0:
        raise ValidationError(f"'energy' must be between 0.0 and 1.0, got {energy}")

    if not isinstance(prefs["genre"], str) or not prefs["genre"].strip():
        raise ValidationError("'genre' must be a non-empty string")

    if not isinstance(prefs["mood"], str) or not prefs["mood"].strip():
        raise ValidationError("'mood' must be a non-empty string")

    logger.debug("Preferences validated: genre=%s mood=%s energy=%s",
                 prefs["genre"], prefs["mood"], prefs["energy"])


def confidence_score(prefs: Dict, songs: List[Dict]) -> Tuple[float, str]:
    """
    Return (score, explanation) where score is 0.0–1.0.

    Confidence reflects how well the catalog can serve this preference profile:
      - 0.4 if the requested genre exists in the catalog
      - 0.3 if the requested mood exists in the catalog
      - 0.3 based on how many songs have an energy within 0.2 of the target

    A score near 1.0 means the catalog covers this profile well.
    A score below 0.5 is a warning that results may be poor.
    """
    score = 0.0
    parts = []

    genre = prefs["genre"].lower()
    mood = prefs["mood"].lower()
    energy = float(prefs["energy"])

    genre_songs = [s for s in songs if s["genre"].lower() == genre]
    if genre_songs:
        score += 0.4
        parts.append(f"genre '{genre}' found ({len(genre_songs)} songs)")
    else:
        parts.append(f"genre '{genre}' NOT in catalog (cold-start)")
        logger.warning("Cold-start: genre '%s' has no songs in catalog.", genre)

    mood_songs = [s for s in songs if s["mood"].lower() == mood]
    if mood_songs:
        score += 0.3
        parts.append(f"mood '{mood}' found ({len(mood_songs)} songs)")
    else:
        parts.append(f"mood '{mood}' NOT in catalog")
        logger.warning("Cold-start: mood '%s' has no songs in catalog.", mood)

    energy_nearby = [s for s in songs if abs(float(s["energy"]) - energy) <= 0.2]
    energy_ratio = len(energy_nearby) / max(len(songs), 1)
    energy_contribution = round(0.3 * energy_ratio, 3)
    score += energy_contribution
    parts.append(f"{len(energy_nearby)}/{len(songs)} songs within energy +/-0.2")

    score = round(min(score, 1.0), 3)
    explanation = "; ".join(parts)
    logger.info("Confidence score %.2f for profile genre=%s mood=%s energy=%s | %s",
                score, genre, mood, energy, explanation)
    return score, explanation
